"""Create and verify SHA-256 evidence for an isolated build."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def hash_file(path):
    with path.open("rb") as stream:
        digest = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def entry(root, name):
    path = root / name
    relative = path.resolve().relative_to(root)
    if relative.as_posix() != name or not path.is_file():
        raise ValueError(f"not a regular artifact path: {name}")
    return {"path": name, "size": path.stat().st_size, "sha256": hash_file(path)}


def write_report(path, report):
    path.write_bytes((json.dumps(report, sort_keys=True, indent=2) + "\n").encode("utf-8"))


def record(args):
    if git("rev-parse", "HEAD") != args.commit:
        raise ValueError("checkout commit does not match the build request")
    root = args.root.resolve(strict=True)
    names = set(args.file)
    for name in args.tree:
        directory = root / name
        if not directory.is_dir() or directory.resolve().relative_to(root).as_posix() != name:
            raise ValueError(f"invalid artifact directory: {name}")
        children = [path.relative_to(root).as_posix() for path in directory.rglob("*") if path.is_file()]
        if not children:
            raise ValueError(f"no artifacts in {name}")
        names.update(children)
    artifacts = [entry(root, name) for name in sorted(names)]
    if not artifacts or any(item["size"] == 0 for item in artifacts):
        raise ValueError("missing or empty build artifacts")
    metadata = dict(value.split("=", 1) for value in args.input)
    if len(metadata) != len(args.input) or any(not key or not value for key, value in metadata.items()):
        raise ValueError("invalid or repeated build input")
    write_report(args.report, {
        "schema": 1, "commit": args.commit, "kind": args.kind,
        "tree": git("rev-parse", "HEAD^{tree}"), "inputs": metadata, "files": artifacts,
    })


def verify(args):
    report = json.loads(args.report.read_text(encoding="utf-8"))
    if report["schema"] != 1 or report["commit"] != args.commit or not report["files"]:
        raise ValueError("report does not describe the requested commit")
    root = args.root.resolve(strict=True)
    for item in report["files"]:
        if entry(root, item["path"]) != item:
            raise ValueError(f"artifact digest changed: {item['path']}")
    print(f"Verified {len(report['files'])} SHA-256 records for {args.commit}")


def archive(args):
    if git("rev-parse", "HEAD") != args.commit:
        raise ValueError("checkout commit does not match the archive request")
    command = ["git", "-c", "tar.umask=0022", "archive", "--format=tar", args.commit]
    with tempfile.TemporaryDirectory(dir=args.output.parent) as scratch:
        second = Path(scratch) / "second.tar"
        for target in (args.output, second):
            with target.open("xb") as stream:
                subprocess.run(command, stdout=stream, check=True)
        if hash_file(args.output) != hash_file(second):
            raise ValueError("same commit produced different source archives")
    print("Two Git source archives have identical SHA-256 digests")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for action in (record, verify, archive):
        command = commands.add_parser(action.__name__)
        command.set_defaults(action=action)
        command.add_argument("--commit", required=True)
        if action is archive:
            command.add_argument("--output", type=Path, required=True)
        else:
            command.add_argument("--root", type=Path, required=True)
            command.add_argument("--report", type=Path, required=True)
        if action is record:
            command.add_argument("--kind", required=True)
            command.add_argument("--input", action="append", default=[])
            command.add_argument("--file", action="append", default=[])
            command.add_argument("--tree", action="append", default=[])
    args = parser.parse_args()
    try:
        args.action(args)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"build evidence: {error}\n")


if __name__ == "__main__":
    main()
