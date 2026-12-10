from pathlib import Path
import sys

stage = Path(sys.argv[1])
locale_only = sys.argv[2:] == ["--locale-only"]


def edit(path, replacements):
    original = path.read_bytes()
    updated = original
    for old, new in replacements:
        if old not in updated and new not in updated:
            raise ValueError(f"{path}: missing expected brand text {old!r}")
        updated = updated.replace(old, new)
    if updated != original:
        path.write_bytes(updated)


if not locale_only:
    edit(stage/"root/localeinfo.py", [(b'APP_TITLE = "Mt2009"',b'APP_TITLE = "Metin2 Origins | Golden Age"')])
    edit(stage/"root/serverinfo.py", [(b'TextColor("Mt2009",',b'TextColor("Golden Age",')])

locale = stage if locale_only else stage/"locale/locale"
edit(locale/"tr/rules.txt", [(b"Aervyron sunucusuna",b"Golden Age sunucusuna")])
edit(locale/"en/rules.txt", [(b"Aervyron server",b"Golden Age server"),(b"outside Aervyron",b"outside Metin2 Origins")])
for language in ("tr","en"):
    edit(locale/language/"item_names.txt", [(b"\n2\tMt2009",b"\n2\tMetin2 Origins")])
