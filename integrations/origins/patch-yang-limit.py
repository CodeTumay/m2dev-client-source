from pathlib import Path


def apply_native(source):
    edits = {
        source.parent / "Server/common/length.h": (
            b"GOLD_MAX = 2000000000LL,", b"GOLD_MAX = 10000000000LL,",
        ),
        source / "UserInterface/PythonPlayerModule.cpp": (
            b'PyModule_AddIntConstant(poModule, "GOLD_MAX", GOLD_MAX);',
            b'PyModule_AddObject(poModule, "GOLD_MAX", PyLong_FromLongLong(GOLD_MAX));',
        ),
    }
    for path, (old, new) in edits.items():
        data = path.read_bytes()
        if old in data:
            assert data.count(old) == 1, path
            path.write_bytes(data.replace(old, new))
        else:
            assert new in data, path


def apply(root):
    replacements = {
        "uicommon.py": [
            (b"GOLD_MAX = 2000000000", b"GOLD_MAX = player.GOLD_MAX"),
            (b"self.SetMaxLength(9)", b"self.SetMaxLength(len(str(player.GOLD_MAX)))"),
            (b"length = min(9, length)", b"length = min(len(str(player.GOLD_MAX)), length)"),
        ],
        "uiikashop.py": [(b"yangmax = 2**31", b"yangmax = player.GOLD_MAX")],
        "offlineshopbuilder.py": [(b"SetMaxLength(10)", b"SetMaxLength(len(str(player.GOLD_MAX)))")],
        "offlineshopmanage.py": [(b"SetMaxLength(10)", b"SetMaxLength(len(str(player.GOLD_MAX)))")],
    }
    for filename, changes in replacements.items():
        path = root / filename
        data = path.read_bytes()
        assert b"import player" in data, filename
        for old, new in changes:
            if old in data:
                data = data.replace(old, new)
            else:
                assert new in data, (filename, old)
        path.write_bytes(data)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Apply the Golden Age Yang limit to a client source or unpacked root")
    parser.add_argument("--native-source", type=Path)
    parser.add_argument("--unpacked-root", type=Path)
    args = parser.parse_args()
    if not (args.native_source or args.unpacked_root):
        parser.error("provide at least one client source directory")
    if args.native_source:
        apply_native(args.native_source)
    if args.unpacked_root:
        apply(args.unpacked_root)
