import runpy
import tempfile
import unittest
import zipfile
from pathlib import Path

from origins_package import LAUNCHER_PATH, MANIFEST_NAME, SITE_LAUNCHER, SITE_ZIP, build_zip, sha256_of


PUBLISHER = runpy.run_path(str(Path(__file__).with_name('publish-origins.py')))
GitHubRelease = PUBLISHER['GitHubRelease']
publish = PUBLISHER['publish']
NOTES_NAME = PUBLISHER['NOTES_NAME']


class ReleaseFixture:
    verify_asset = staticmethod(GitHubRelease.verify_asset)

    def __init__(self):
        self.assets = {}
        self.moves = []
        self.fail_after_move = None
        self.next_id = 1

    def list_assets(self):
        return {asset['name']: dict(asset) for asset in self.assets.values()}

    def upload(self, path, name, reuse=True):
        existing = self.list_assets().get(name)
        if existing and reuse:
            return self.verify_asset(existing, path.stat().st_size, sha256_of(path), name)
        if existing:
            raise RuntimeError('Already locked')
        fingerprint = sha256_of(path)
        asset = dict(id=self.next_id, name=name, size=path.stat().st_size, digest=f'sha256:{fingerprint}', state='uploaded')
        self.assets[self.next_id] = asset
        self.next_id += 1
        return dict(asset)

    def rename(self, asset_id, name):
        other = self.list_assets().get(name)
        if other and other['id'] != asset_id:
            raise RuntimeError(f'Name already used: {name}')
        self.assets[asset_id]['name'] = name
        self.moves.append(name)
        if name == self.fail_after_move:
            self.fail_after_move = None
            raise TimeoutError('Simulated lost response after GitHub accepted the rename')

    def delete_lock(self, asset_id):
        self.assets.pop(asset_id)


class PublishOriginsTest(unittest.TestCase):
    def test_rejects_incompatible_native_game_executable(self):
        verify = PUBLISHER['verify_game_executable']
        binary = self.folder / 'game.exe'
        binary.write_bytes(b'M2O_LOOPBACK_%u\0')
        with self.assertRaisesRegex(ValueError, 'UnprotectSavedAccount.*ShowAutoHuntRange'):
            verify(binary)
        binary.write_bytes(b'M2O_LOOPBACK_%u\0ProtectSavedAccount\0UnprotectSavedAccount\0ShowAutoHuntRange\0')
        verify(binary)

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.release = ReleaseFixture()

    def write(self, name, content):
        target = self.folder / name
        target.write_bytes(content)
        return target

    def prep_release(self):
        names = (SITE_LAUNCHER, SITE_ZIP, NOTES_NAME, MANIFEST_NAME)
        for name in names:
            self.release.upload(self.write('old-' + name, name.encode()), name)
        previous = self.release.list_assets()
        changes = {name: self.write('updated-' + name, name.encode() + (b' v75' if name != SITE_LAUNCHER else b'')) for name in names}
        return previous, changes

    def test_build_zip_overrides_patch_files_and_has_one_launcher(self):
        base = self.folder / 'base.zip'
        with zipfile.ZipFile(base, 'w') as archive:
            for name in ('pack/locale.data', 'pack/item.data', 'lib/test.dll', 'granny2.dll'):
                archive.writestr(name, b'base')
        launcher = self.write('launcher.exe', b'new-launcher')
        manifest = self.write('manifest.json', b'{"version":"client-origins-75"}')
        overlay = self.write('locale.data', b'patched-locale')
        result = self.folder / 'result.zip'
        build_zip(result, [base], {LAUNCHER_PATH: launcher, 'pack/locale.data': overlay}, launcher, manifest, {})
        with zipfile.ZipFile(result) as archive:
            self.assertEqual(archive.namelist().count(SITE_LAUNCHER), 1)
            self.assertNotIn(LAUNCHER_PATH, archive.namelist())
            self.assertEqual(archive.read(SITE_LAUNCHER), b'new-launcher')
            self.assertEqual(archive.read('pack/locale.data'), b'patched-locale')
            self.assertEqual(archive.read('pack/item.data'), b'base')
            self.assertEqual(archive.read(MANIFEST_NAME), manifest.read_bytes())

    def test_publish_reuses_unchanged_launcher_and_switches_manifest_last(self):
        previous, changes = self.prep_release()
        publish(self.release, previous, changes, {}, 75, self.folder)
        current = self.release.list_assets()
        self.assertEqual(current[SITE_LAUNCHER]['id'], previous[SITE_LAUNCHER]['id'])
        self.assertEqual(self.release.moves[-1], MANIFEST_NAME)
        for name, path in changes.items():
            self.assertEqual(current[name]['digest'], 'sha256:' + sha256_of(path))
        self.assertNotIn(PUBLISHER['LOCK'], current)

    def test_rolls_back_if_response_is_lost_after_zip_switch(self):
        previous, changes = self.prep_release()
        self.release.fail_after_move = SITE_ZIP
        with self.assertRaises(TimeoutError):
            publish(self.release, previous, changes, {}, 75, self.folder)
        current = self.release.list_assets()
        for name, asset in previous.items():
            self.assertEqual(current[name], asset)
        self.assertNotIn(PUBLISHER['LOCK'], current)


if __name__ == '__main__':
    unittest.main()
