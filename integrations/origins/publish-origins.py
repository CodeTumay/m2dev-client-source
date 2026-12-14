#!/usr/bin/env python3
"""Publish the Origins patch and its two website downloads together."""

import argparse
import os
import json
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path
from urllib.request import Request, urlopen

from origins_package import (
    BASE_CATALOG, LAUNCHER_PATH, MANIFEST_NAME, RUNTIME_REQUIRED, SITE_LAUNCHER, SITE_ZIP,
    build_zip, matches, sha256_of,
)


TAG = 'client-origins-stable'
NOTES_NAME = 'client-release-notes-origins.json'
EXE_PATH = 'Metin2_Release.exe'
LOCK = 'origins-publish.lock'
CONFIG_NAMES = ('config-tr.exe-2c93120fdc524877', 'config-en.exe-825a5e0a2df66d9a')
VALID_PATH = re.compile(r'(?:Launcher\.exe|Metin2_Release\.exe|D3DCompiler_43\.dll|D3DX9_43\.dll|pack/Index|pack/[a-z0-9_-]{1,80}\.(?:index|data))', re.IGNORECASE)
VALID_TAG = re.compile(r'client-origins-[a-z0-9-]{1,68}')


def version_number(version):
    match = re.fullmatch(r'client-origins-(\d+)', version)
    if not match:
        raise ValueError(f'Invalid Origins version: {version!r}')
    return int(match[1])


def load_notes(version):
    paths = (Path(__file__).with_name(NOTES_NAME), Path.cwd() / 'integrations' / 'origins' / NOTES_NAME, Path.cwd() / NOTES_NAME)
    path = next((candidate for candidate in paths if candidate.is_file()), None)
    if path is None:
        raise ValueError(f'Release notes file not found: {NOTES_NAME}')
    notes = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(notes, list) or not notes:
        raise ValueError('Expected a nonempty list of release notes')
    notes = sorted(notes, key=lambda note: note['version'], reverse=True)[:20]
    if [note['version'] for note in notes] != list(range(version, max(0, version - 20), -1)):
        raise ValueError(f'Release notes must start at v{version} and cover the latest 20 consecutive releases')
    for note in notes:
        for field, maximum in (('titleTr', 95), ('titleEn', 95), ('descriptionTr', 1800), ('descriptionEn', 1800)):
            value = note.get(field)
            if not isinstance(value, str) or not value.strip() or len(value) > maximum:
                raise ValueError(f'Invalid note {note["version"]}: {field}')
    return notes


def asset_name(path, digest):
    return f"{path.replace('/', '-')}-{digest[:16]}"


def verify_game_executable(path):
    raw = path.read_bytes()
    required = (b'ProtectSavedAccount', b'UnprotectSavedAccount', b'ShowAutoHuntRange', b'M2O_LOOPBACK_%u')
    missing = [name.decode('ascii') for name in required if name + b'\0' not in raw]
    if missing:
        raise ValueError(f'Golden Age game executable is missing: {", ".join(missing)}')


def runtime_files(manifest, args, release, cache):
    paths = [entry['path'] for entry in manifest['files']]
    if (manifest.get('schema') != 1 or len(paths) > 120
            or len({path.casefold() for path in paths}) != len(paths) or not RUNTIME_REQUIRED.issubset(paths)):
        raise ValueError('Incomplete or duplicate entries in the patch manifest')
    runtime, uploads = {}, {}
    for entry in manifest['files']:
        path = entry['path']
        if not VALID_PATH.fullmatch(path) or not VALID_TAG.fullmatch(entry['tag']):
            raise ValueError(f'Invalid patch path or tag: {path}')
        if not re.fullmatch(r'[a-f0-9]{64}', entry['sha256']) or entry['asset'] != asset_name(path, entry['sha256']):
            raise ValueError(f'Invalid patch checksum or asset: {path}')
        local = None
        if path == LAUNCHER_PATH:
            local = args.launcher
        elif path == EXE_PATH:
            local = args.exe
            if local is not None:
                verify_game_executable(local)
        elif args.runtime_pack_dir and path.startswith('pack/'):
            local = args.runtime_pack_dir / path.split('/', 1)[1]
        if local is None:
            local = release.download(cache, entry['tag'], entry['asset'], entry['size'], entry['sha256'])
        else:
            digest = sha256_of(local)
            size = local.stat().st_size
            if (size, digest) != (entry['size'], entry['sha256']):
                name = asset_name(path, digest)
                entry.update(sha256=digest, size=size, tag=TAG, asset=name)
                uploads[name] = local
        if not 0 < entry['size'] <= 200 * 1024 * 1024:
            raise ValueError(f'Patch file outside launcher limits: {path}')
        runtime[path] = local
    return runtime, uploads


class GitHubRelease:
    def __init__(self, repo):
        if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repo):
            raise ValueError('Invalid GitHub repository name')
        self.repo = repo
        self.endpoint = f'repos/{repo}/releases'
        self.release_id = self.gh('api', f'{self.endpoint}/tags/{TAG}')['id']

    def gh(self, *args, json_output=True):
        response = subprocess.run(['gh', *args], capture_output=True, encoding='utf-8', timeout=1800)
        if response.returncode:
            raise RuntimeError(f'GitHub operation failed: {response.stderr.strip()}')
        return json.loads(response.stdout) if json_output else response.stdout

    def list_assets(self):
        pages = self.gh('api', f'{self.endpoint}/{self.release_id}/assets?per_page=100', '--paginate', '--slurp')
        return {asset['name']: asset for page in pages for asset in page}

    @staticmethod
    def verify_asset(asset, size, digest, name):
        if not asset or (asset['size'], asset.get('digest'), asset.get('state')) != (size, 'sha256:' + digest, 'uploaded'):
            raise ValueError(f'GitHub asset did not match the expected bytes: {name}')
        return asset

    def download(self, cache, tag, name, size, digest):
        if not VALID_TAG.fullmatch(tag) or not re.fullmatch(r'[A-Za-z0-9_.-]+', name) or not re.fullmatch(r'[a-f0-9]{64}', digest):
            raise ValueError('Invalid GitHub asset identifier')
        if not isinstance(size, int) or not 0 < size <= 1024 * 1024 * 1024:
            raise ValueError(f'Invalid size for {name}')
        path = cache / name
        if matches(path, size, digest):
            return path
        request = Request(f'https://github.com/{self.repo}/releases/download/{tag}/{name}', headers={'User-Agent': 'publish-origins'})
        with tempfile.NamedTemporaryFile(dir=cache, delete=False) as temporary:
            pending = Path(temporary.name)
        try:
            with urlopen(request, timeout=120) as response, pending.open('wb') as output:
                for chunk in iter(lambda: response.read(1024 * 1024), b''):
                    if output.tell() + len(chunk) > size:
                        raise ValueError(f'Download exceeded expected size: {name}')
                    output.write(chunk)
            if not matches(pending, size, digest):
                raise ValueError(f'Download checksum mismatch: {name}')
            pending.replace(path)
        finally:
            pending.unlink(missing_ok=True)
        return path

    def release_file(self, assets, cache, name):
        asset = assets[name]
        return self.download(cache, TAG, name, asset['size'], asset['digest'].removeprefix('sha256:'))

    def upload(self, source, name, *, reuse=True):
        size, digest = source.stat().st_size, sha256_of(source)
        present = self.list_assets().get(name)
        if present and reuse:
            return self.verify_asset(present, size, digest, name)
        if present:
            raise RuntimeError('Another publication holds the release lock')
        with tempfile.TemporaryDirectory(dir=source.parent, prefix='upload-') as staging:
            candidate = Path(staging) / name
            shutil.copyfile(source, candidate)
            self.gh('release', 'upload', TAG, str(candidate), '--repo', self.repo, json_output=False)
        return self.verify_asset(self.list_assets().get(name), size, digest, name)

    def rename(self, asset_id, name):
        return self.gh('api', '--method', 'PATCH', f'{self.endpoint}/assets/{asset_id}', '-f', f'name={name}')

    def delete_lock(self, asset_id):
        self.gh('api', '--method', 'DELETE', f'{self.endpoint}/assets/{asset_id}', json_output=False)


def publish(release, original, candidates, uploads, version, output):
    for name, source in uploads.items():
        release.upload(source, name)

    staged = {}
    for name, source in candidates.items():
        old = original[name]
        digest = sha256_of(source)
        if old.get('digest') != 'sha256:' + digest:
            name_for_upload = f'pending-v{version}-{digest[:16]}-{name}'
            staged[name] = release.upload(source, name_for_upload)

    with tempfile.TemporaryDirectory(dir=output, prefix='lock-') as scratch:
        path = Path(scratch) / LOCK
        path.write_text(f'{version} {uuid.uuid4().hex}\n', encoding='ascii')
        lock = release.upload(path, LOCK, reuse=False)
        moved = []
        try:
            current = release.list_assets()
            for name in candidates:
                old = original[name]
                now = current.get(name)
                if not now or (now['id'], now.get('digest')) != (old['id'], old.get('digest')):
                    raise RuntimeError(f'Concurrent publication changed {name}; rerun with the current manifest')
            # The patch manifest switches last, after both public downloads are ready.
            for name, ready in staged.items():
                old = original[name]
                moved.append((old['id'], name))
                release.rename(old['id'], f'previous-{old["id"]}-{name}')
                moved.append((ready['id'], ready['name']))
                release.rename(ready['id'], name)
            current = release.list_assets()
            for name, source in candidates.items():
                release.verify_asset(current.get(name), source.stat().st_size, sha256_of(source), name)
        except Exception:
            failures = []
            for asset_id, name in reversed(moved):
                try:
                    current = release.list_assets().get(name)
                    if not current or current['id'] != asset_id:
                        release.rename(asset_id, name)
                except Exception as error:
                    failures.append(f'{asset_id} -> {name}: {error}')
            if failures:
                raise RuntimeError('Rollback needs attention: ' + '; '.join(failures))
            raise
        finally:
            release.delete_lock(lock['id'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path, help='New Metin2_Release.exe')
    parser.add_argument('--launcher', type=Path, help='New launcher EXE')
    parser.add_argument('--runtime-pack-dir', type=Path, help='Complete updated patch pack directory')
    parser.add_argument('--repo', default='CodeTumay/m2dev-client-source')
    parser.add_argument('--output-dir', type=Path, default=Path.cwd())
    parser.add_argument('--cache-dir', type=Path, help='Directory for SHA-256-verified downloaded inputs')
    parser.add_argument('--dry-run', action='store_true', help='Build and verify all files without uploading')
    args = parser.parse_args()
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    cache = (args.cache_dir or output / '.asset-cache').resolve()
    cache.mkdir(parents=True, exist_ok=True)

    release = GitHubRelease(args.repo)
    assets = release.list_assets()
    manifest = json.loads(release.release_file(assets, cache, MANIFEST_NAME).read_text(encoding='utf-8'))
    version = version_number(manifest['version']) + 1
    manifest['version'] = f'client-origins-{version}'
    manifest['releaseNotes'] = load_notes(version)
    runtime, uploads = runtime_files(manifest, args, release, cache)
    manifest_path = output / MANIFEST_NAME
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    notes = output / NOTES_NAME
    notes.write_text(json.dumps(manifest['releaseNotes'], ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    catalog = json.loads(release.release_file(assets, cache, BASE_CATALOG).read_text(encoding='utf-8'))
    if catalog['schema'] != 1 or catalog['version'] != 'origins-base-2-5' or not 1 <= len(catalog['bundles']) <= 12:
        raise ValueError('Unsupported clean-install catalog')
    bundles = [release.download(cache, TAG, entry['asset'], entry['size'], entry['sha256']) for entry in catalog['bundles']]
    extra = {name + '.exe': release.release_file(assets, cache, name) for name in CONFIG_NAMES}
    launcher = output / SITE_LAUNCHER
    if runtime[LAUNCHER_PATH].resolve() != launcher:
        shutil.copyfile(runtime[LAUNCHER_PATH], launcher)
    zip_path = output / SITE_ZIP
    build_zip(zip_path, bundles, runtime, launcher, manifest_path, extra)
    candidates = {SITE_LAUNCHER: launcher, SITE_ZIP: zip_path, NOTES_NAME: notes, MANIFEST_NAME: manifest_path}
    for name, path in candidates.items():
        print(f'{name}: {path.stat().st_size} bytes, SHA-256 {sha256_of(path)}', flush=True)
    if args.dry_run:
        print(f'v{version} dry run verified; no assets uploaded.')
        return
    # Verify the exact game and launcher binaries used to build the package.
    thumbprint = os.getenv('ORIGINS_PUBLISHER_THUMBPRINT', '').strip()
    if not re.fullmatch(r'[0-9A-Fa-f]{40}', thumbprint):
        raise ValueError('Set ORIGINS_PUBLISHER_THUMBPRINT to the trusted release certificate thumbprint')
    subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-File',
                    str(Path(__file__).with_name('Verify-ReleaseSignatures.ps1')),
                    '-Launcher', str(launcher), '-Game', str(runtime[EXE_PATH]),
                    '-PublisherThumbprint', thumbprint], check=True)
    for entry in manifest['files']:
        if sha256_of(runtime[entry['path']]) != entry['sha256']:
            raise ValueError('Release file changed during verification: ' + entry['path'])
    if sha256_of(launcher) != sha256_of(runtime[LAUNCHER_PATH]):
        raise ValueError('Website launcher differs from patch launcher')
    publish(release, assets, candidates, uploads, version, output)
    release.gh('release', 'edit', TAG, '--repo', args.repo, '--title', f'Metin2 Origins · Golden Age · v{version}', json_output=False)
    print(f'Published Metin2 Origins v{version} and synchronized the website downloads.')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError) as error:
        print(f'Publication stopped: {error}', file=sys.stderr)
        sys.exit(1)
