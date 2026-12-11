#!/usr/bin/env python3
"""Publish an Metin2 Origins client update to the client-origins-stable release.

Usage:
  python publish-origins.py --exe Metin2_Release.exe --launcher Metin2-Origins-Golden-Age-Launcher.exe
                           --runtime-pack-dir <dizin>   # pack/ klasörü (Index, *.data, *.index içerir)
                           --repo CodeTumay/m2dev-client-source
                           --dry-run   (opsiyonel: sadece manifesti yazdır, yükleme yapma)
"""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

TAG = 'client-origins-stable'
MANIFEST_NAME = 'client-update-origins.json'
NOTES_NAME = 'client-release-notes-origins.json'
EXE_PATH = 'Metin2_Release.exe'
LAUNCHER_PATH = 'Launcher.exe'
PACK_PREFIX = 'pack/'


def fail(message):
    print(f'Error: {message}', file=sys.stderr)
    sys.exit(1)


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def download_manifest(repo):
    url = f'https://github.com/{repo}/releases/download/{TAG}/{MANIFEST_NAME}'
    request = urllib.request.Request(url, headers={'User-Agent': 'publish-origins'})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            raw = response.read()
    except urllib.error.HTTPError as exc:
        fail(f'Failed to download the previous manifest ({url}): HTTP {exc.code} {exc.reason}')
    except urllib.error.URLError as exc:
        fail(f'Failed to download the previous manifest ({url}): {exc.reason}')
    try:
        manifest = json.loads(raw.decode('utf-8'))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        fail(f'The downloaded manifest is not valid JSON: {exc}')
    if not isinstance(manifest, dict) or not isinstance(manifest.get('files'), list):
        fail('The downloaded manifest has an unexpected format (missing "files" list)')
    return manifest


def find_notes_file():
    script_dir = Path(__file__).resolve().parent
    candidates = (
        script_dir / NOTES_NAME,
        Path.cwd() / 'integrations' / 'origins' / NOTES_NAME,
        Path.cwd() / NOTES_NAME,
    )
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    fail(f'Release notes file not found: {NOTES_NAME}')


def include_notes(manifest, notes):
    number = re.fullmatch(r'client-origins-(\d+)', manifest.get('version', ''))
    if number is None:
        fail('Release notes require a numbered client manifest')
    version = int(number[1])
    if not isinstance(notes, list) or not notes:
        fail('The release notes file is empty or invalid')
    try:
        newest = max(note['version'] for note in notes)
    except (KeyError, TypeError):
        fail('The release notes file is invalid (missing "version" fields)')
    if newest != version:
        fail(f'The newest release note (version {newest}) does not match the new manifest version ({version})')
    notes = sorted(notes, key=lambda note: note['version'], reverse=True)[:20]
    numbers = [note['version'] for note in notes]
    if numbers != list(range(version, max(0, version - 20), -1)):
        fail('The notes must cover the latest 20 consecutive releases')
    for note in notes:
        for field, limit in (('titleTr', 95), ('titleEn', 95), ('descriptionTr', 1800), ('descriptionEn', 1800)):
            value = note.get(field)
            if not isinstance(value, str) or not value.strip() or len(value) > limit:
                fail(f'Invalid note {note["version"]}: {field}')
    manifest['releaseNotes'] = notes
    return notes


def update_entry(entry, local_file):
    if not local_file.is_file():
        fail(f'File not found for {entry.get("path")}: {local_file}')
    sha256 = sha256_of(local_file)
    entry['sha256'] = sha256
    entry['size'] = local_file.stat().st_size
    entry['asset'] = f"{entry['path'].replace('/', '-')}-{sha256[:16]}"
    return {
        'path': entry['path'],
        'local': local_file,
        'asset': entry['asset'],
        'sha256': sha256,
        'size': entry['size'],
    }


def run_upload(repo, local_file):
    command = ['gh', 'release', 'upload', TAG, str(local_file), '--repo', repo, '--clobber']
    print('+ ' + ' '.join(command))
    try:
        result = subprocess.run(command, capture_output=True, text=True)
    except FileNotFoundError:
        fail('The "gh" CLI was not found in PATH; install the GitHub CLI and run "gh auth login" first')
    if result.returncode != 0:
        fail(f'Upload failed (stopped): {" ".join(command)}\n{result.stderr.strip()}')


def print_summary(new_version, changed, manifest_path, dry_run, stream):
    print(f'New version: {new_version}', file=stream)
    print(f'Manifest written: {manifest_path}', file=stream)
    if changed:
        print('Files that would be uploaded:' if dry_run else 'Changed files:', file=stream)
        for item in changed:
            print(f"  {item['path']} -> {item['asset']} sha256[:12]={item['sha256'][:12]} size={item['size']}", file=stream)
    else:
        print('Changed files: none', file=stream)


def main():
    parser = argparse.ArgumentParser(description='Publish an Metin2 Origins client update to the client-origins-stable release.')
    parser.add_argument('--exe', type=Path, help='New Metin2_Release.exe')
    parser.add_argument('--launcher', type=Path, help='New Launcher.exe (previous entry is kept when omitted)')
    parser.add_argument('--runtime-pack-dir', type=Path, help='pack/ folder containing Index, *.data and *.index')
    parser.add_argument('--repo', default='CodeTumay/m2dev-client-source', help='GitHub repository (owner/name)')
    parser.add_argument('--dry-run', action='store_true', help='Only print/write the new manifest, do not upload')
    args = parser.parse_args()

    manifest = download_manifest(args.repo)
    previous_version = manifest.get('version')
    match = re.fullmatch(r'client-origins-(\d+)', previous_version) if isinstance(previous_version, str) else None
    if match is None:
        fail(f'Unexpected previous manifest version: {previous_version!r} (expected client-origins-<number>)')
    new_version = f'client-origins-{int(match[1]) + 1}'
    manifest['version'] = new_version

    if args.runtime_pack_dir is not None and not args.runtime_pack_dir.is_dir():
        fail(f'Runtime pack directory not found: {args.runtime_pack_dir}')

    changed = []
    seen = set()
    for entry in manifest['files']:
        path = entry.get('path')
        local_file = None
        if path == EXE_PATH and args.exe is not None:
            local_file = args.exe
        elif path == LAUNCHER_PATH and args.launcher is not None:
            local_file = args.launcher
        elif isinstance(path, str) and path.startswith(PACK_PREFIX) and args.runtime_pack_dir is not None:
            local_file = args.runtime_pack_dir / path[len(PACK_PREFIX):]
        if local_file is not None:
            changed.append(update_entry(entry, local_file))
            seen.add(path)

    if args.exe is not None and EXE_PATH not in seen:
        fail(f'The previous manifest has no {EXE_PATH} entry to update')
    if args.launcher is not None and LAUNCHER_PATH not in seen:
        fail(f'The previous manifest has no {LAUNCHER_PATH} entry to update')

    notes_path = find_notes_file()
    try:
        notes = json.loads(notes_path.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError) as exc:
        fail(f'Could not read the release notes file ({notes_path}): {exc}')
    include_notes(manifest, notes)

    manifest_path = Path.cwd() / MANIFEST_NAME
    text = json.dumps(manifest, indent=2, ensure_ascii=False) + '\n'
    try:
        manifest_path.write_text(text, encoding='utf-8')
    except (OSError, UnicodeEncodeError) as exc:
        fail(f'Could not write {manifest_path}: {exc}')

    if args.dry_run:
        print(text, end='')
        print_summary(new_version, changed, manifest_path, True, sys.stderr)
        return

    with tempfile.TemporaryDirectory(prefix='publish-origins-') as staging:
        staging_dir = Path(staging)
        for item in changed:
            staged = staging_dir / item['asset']
            shutil.copyfile(item['local'], staged)
            run_upload(args.repo, staged)
    run_upload(args.repo, manifest_path)

    print_summary(new_version, changed, manifest_path, False, sys.stdout)


if __name__ == '__main__':
    main()
