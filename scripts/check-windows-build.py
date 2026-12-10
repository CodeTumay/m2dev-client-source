"""Check the local structure of freshly built Windows artifacts."""

from pathlib import Path
import struct
import sys


def machine_type(path):
    with path.open("rb") as stream:
        header = stream.read(64)
        if len(header) != 64 or not header.startswith(b"MZ"):
            raise ValueError(f"invalid DOS header: {path.name}")
        stream.seek(struct.unpack_from("<I", header, 60)[0])
        header = stream.read(6)
        if len(header) != 6 or not header.startswith(b"PE\0\0"):
            raise ValueError(f"invalid PE header: {path.name}")
        return struct.unpack_from("<H", header, 4)[0]


root = Path(sys.argv[1])
for name in ("Metin2_Release.exe", "assets/PackMaker.exe", "D3DCompiler_43.dll", "D3DX9_43.dll"):
    if machine_type(root / name) != 0x8664:
        sys.exit(f"Not an x64 Windows binary: {name}")
if machine_type(root / "Launcher.exe") not in (0x14C, 0x8664):
    sys.exit("Unexpected launcher machine type")
if (root / "pack/root.pck").stat().st_size <= 0:
    sys.exit("Missing root pack")
print("Windows PE headers and root pack are present")
