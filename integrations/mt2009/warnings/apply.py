"""Apply reviewed bilingual warnings to unpacked root and locale packs."""

from collections import defaultdict
from pathlib import Path
import re
import sys

printf = re.compile(r"%(?:%|[-+#0 ]*\d*(?:\.\d+)?(?:ll|l|hh|h)?[diouxXfFeEgGcs])")
brace = re.compile(r"\{[^{}]*\}")


def format_args(text):
    return tuple(x for x in printf.findall(text) if x != "%%"), tuple(brace.findall(text))


def write_tables(locale, edits):
    rows = defaultdict(dict)
    for line in edits.read_text(encoding="utf8").splitlines():
        filename, key, english, turkish = line.split("\t")
        assert format_args(english) == format_args(turkish), key
        assert key not in rows[filename], key
        rows[filename][key] = (english, turkish)
    for filename, translations in rows.items():
        for number, (language, codec) in enumerate((("en", "cp1252"), ("tr", "cp1254"))):
            path = locale / language / filename
            original = path.read_bytes()
            line_ending = b"\r\n" if b"\r\n" in original else b"\n"
            lines = []
            found = set()
            for line in original.splitlines(keepends=True):
                text = line.rstrip(b"\r\n")
                key, *fields = text.split(b"\t")
                key = key.decode(codec)
                if key in translations and fields:
                    assert key not in found, key
                    value = translations[key][number]
                    assert not fields[0] or format_args(fields[0].decode(codec)) == format_args(value), key
                    found.add(key)
                    fields[0] = value.encode(codec)
                    lines.append(b"\t".join((key.encode(codec), *fields)) + line[len(text):])
                else:
                    lines.append(line)
            data = b"".join(lines)
            for key in translations.keys() - found:
                if data and not data.endswith(line_ending):
                    data += line_ending
                data += key.encode("ascii") + b"\t" + translations[key][number].encode(codec) + line_ending
            path.write_bytes(data)


def patch_scripts(root):
    replacements = {
        "uiweb.py": [
            (b"import uiScriptLocale", b"import uiScriptLocale\nimport localeInfo"),
            (b'"Nesne Market penceresi acilamadi."', b"localeInfo.ITEMSHOP_WINDOW_OPEN_FAILED"),
        ],
        "game.py": [
            (b'"Cinematic mode ON!"', b"localeInfo.CINEMATIC_MODE_ON"),
            (b'"Cinematic mode OFF!"', b"localeInfo.CINEMATIC_MODE_OFF"),
            (b'"Reset camera waypoints."', b"localeInfo.CAMERA_WAYPOINTS_RESET"),
            (b'"Added camera waypoint (%d) x: %d, y: %d, z: %d, distance: %d, pitch: %d, rotation: %d"',
             b"localeInfo.CAMERA_WAYPOINT_ADDED"),
        ],
    }
    for filename, changes in replacements.items():
        path = root / filename
        source = path.read_bytes()
        for old, new in changes:
            assert source.count(old) == 1, (filename, old)
            if b"\r\n" in source:
                new = new.replace(b"\n", b"\r\n")
            source = source.replace(old, new)
        path.write_bytes(source)


if __name__ == "__main__":
    root, locale = (Path(path) for path in sys.argv[1:3])
    edits = Path(sys.argv[3]) if len(sys.argv) > 3 else Path(__file__).with_name("warnings.tsv")
    write_tables(locale, edits)
    patch_scripts(root)
