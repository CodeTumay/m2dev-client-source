"""Build and verify a clean installer from the same inputs as the patcher."""

import hashlib
import re
import shutil
import stat
import zipfile
from contextlib import ExitStack
from pathlib import PurePosixPath


MANIFEST_NAME = 'client-update-origins.json'
LAUNCHER_PATH = 'Launcher.exe'
SITE_LAUNCHER = 'Metin2-Origins-Golden-Age-Launcher.exe'
SITE_ZIP = 'Metin2-Origins-Golden-Age.zip'
BASE_CATALOG = 'client-base-origins.json'
BASE_REQUIRED = {'pack/locale.data', 'pack/item.data', 'granny2.dll'}
RUNTIME_REQUIRED = {LAUNCHER_PATH, 'Metin2_Release.exe', 'pack/Index', 'pack/root.index', 'pack/root.data'}


def sha256_of(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def matches(path, size, digest):
    return path.is_file() and path.stat().st_size == size and sha256_of(path) == digest


def safe_path(name):
    path = PurePosixPath(name)
    if (not path.parts or path.is_absolute() or path.as_posix() != name or '..' in path.parts
            or any(part.endswith(('.', ' ')) or re.search(r'[\x00-\x1f\\:<>"|?*]', part) for part in path.parts)):
        raise ValueError(f'Unsafe installer path: {name!r}')
    return name.casefold()


def verify_file(stream, size, expected):
    if hashlib.file_digest(stream, 'sha256').hexdigest() != expected or stream.tell() != size:
        raise ValueError('ZIP entry differs from its release input')


def build_zip(destination, bundles, runtime, launcher, manifest_path, extra):
    """Write a clean archive and verify its patch files and CRCs before publishing."""
    with ExitStack() as sources:
        base = {}
        for bundle in bundles:
            archive = sources.enter_context(zipfile.ZipFile(bundle))
            for entry in archive.infolist():
                key = safe_path(entry.filename)
                if (key in base or entry.is_dir() or stat.S_ISLNK(entry.external_attr >> 16)
                        or key in {LAUNCHER_PATH.casefold(), SITE_LAUNCHER.casefold(), 'metin2_release.exe', MANIFEST_NAME}):
                    raise ValueError(f'Unexpected entry in clean base: {entry.filename}')
                base[key] = (archive, entry)
        if not BASE_REQUIRED.issubset(base) or not any(key.startswith('lib/') for key in base):
            raise ValueError('The clean-install base is incomplete')

        files = {name: path for name, path in runtime.items() if name != LAUNCHER_PATH}
        files.update({SITE_LAUNCHER: launcher, MANIFEST_NAME: manifest_path, **extra})
        overlays = {safe_path(name): (name, path) for name, path in files.items()}
        if len(overlays) != len(files):
            raise ValueError('Duplicate installation paths')

        with zipfile.ZipFile(destination, 'w', zipfile.ZIP_DEFLATED, compresslevel=1) as archive:
            for key in sorted(base.keys() | overlays.keys()):
                if key in overlays:
                    name, file = overlays[key]
                    source = file.open('rb')
                else:
                    bundle, entry = base[key]
                    name, source = entry.filename, bundle.open(entry)
                with source, archive.open(name, 'w', force_zip64=True) as target:
                    shutil.copyfileobj(source, target, length=1024 * 1024)

    with zipfile.ZipFile(destination) as archive:
        broken = archive.testzip()
        if broken:
            raise ValueError(f'Invalid ZIP CRC for {broken}')
        for name, path in files.items():
            with archive.open(name) as entry:
                verify_file(entry, path.stat().st_size, sha256_of(path))
