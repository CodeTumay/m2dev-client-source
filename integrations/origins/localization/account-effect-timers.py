from pathlib import Path
import sys

target = Path(sys.argv[1]) / "uiaffectbar.py"
data = target.read_bytes()
newline = b"\r\n" if b"\r\n" in data else b"\n"
anchor = b"\tdef GetAffectCategory(self, affect):" + newline
updated = anchor + b"\t\tif IsVIPAffect(affect):" + newline + b'\t\t\treturn "other"' + newline
if updated not in data:
    if data.count(anchor) != 1:
        raise ValueError("Expected exactly one GetAffectCategory method")
    target.write_bytes(data.replace(anchor, updated, 1))
