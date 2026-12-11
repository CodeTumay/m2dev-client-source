from pathlib import Path
import sys


stage = Path(sys.argv[1])
table = Path(__file__).with_name("gathering-and-ui.tsv")


def substitute(path, changes):
    data = path.read_bytes()
    for old, new in changes:
        old = old.encode("ascii")
        new = new.encode("ascii")
        if new in data and (old not in data or old in new):
            continue
        if data.count(old) != 1:
            raise ValueError(f"{path}: expected one {old!r}")
        data = data.replace(old, new, 1)
    path.write_bytes(data)


def replace_rows(path, updates):
    raw = path.read_bytes()
    newline = b"\r\n" if b"\r\n" in raw else b"\n"
    lines = raw.splitlines()
    for key, value in updates.items():
        prefix = key.encode("ascii") + b"\t"
        row = prefix + value
        indexes = [i for i, line in enumerate(lines) if line.startswith(prefix)]
        if len(indexes) > 1:
            raise ValueError(f"{path}: duplicate {key}")
        if indexes:
            lines[indexes[0]] = row
        else:
            lines.append(row)
    path.write_bytes(newline.join(lines) + newline)


def update_item_descriptions(path, encoding, descriptions, tags):
    raw = path.read_bytes()
    newline = b"\r\n" if b"\r\n" in raw else b"\n"
    result = []
    found = set()
    for line in raw.splitlines():
        fields = line.split(b"\t")
        key = fields[0]
        if key in descriptions and len(fields) >= 3:
            fields[1:3] = descriptions[key]
            found.add(key)
        if len(fields) > 3:
            tag = fields[3].strip().decode(encoding, errors="replace")
            if tag in tags:
                fields[3] = tags[tag].encode(encoding)
        result.append(b"\t".join(fields))
    if found != descriptions.keys():
        raise ValueError(f"{path}: missing item descriptions {descriptions.keys() - found}")
    path.write_bytes(newline.join(result) + newline)


changes = {
    "uibusyaction.py": [
        ("import colorinfo", "import colorinfo\nimport localeInfo"),
        ('"Zbieranie"', "localeInfo.BUSY_ACTION_GATHER"),
        ('"Trwa akcja"', "localeInfo.BUSY_ACTION_PROGRESS"),
        ('"Przerwano"', "localeInfo.BUSY_ACTION_INTERRUPTED"),
        ('"Niepowodzenie"', "localeInfo.BUSY_ACTION_FAILED"),
        ('"Sukces"', "localeInfo.BUSY_ACTION_SUCCESS"),
    ],
    "uiscript/dialog_busy_action.py": [('"Zbieranie..."', '""')],
    "uireport.py": [('"Wybierz"', "localeInfo.REPORT_PLAYER_PICK_REASON")],
    "uiscript/captchadialog.py": [
        ('"Podaj kod CAPTCHA"', "uiScriptLocale.CAPTCHA_TITLE"),
        ('"Podaj Kod:"', "uiScriptLocale.CAPTCHA_CODE_INPUT"),
        ('"Pozostalo: 45s"', '""'),
        ('"Pozostalo prob: 3"', '""'),
    ],
    "uiscript/privateshopbuilder.py": [
        ('"Podaj nazwe sklepu..."', "uiScriptLocale.PRIVATE_SHOP_NAME_PROMPT"),
    ],
    "uiscript/privateshopmanage.py": [('"Pozostalo 23:59:59"', '""')],
    "uiscript/shopdialog.py": [('"Pozostalo 23:59:59"', '""')],
    "game.py": [('"[Sklep]"', "localeInfo.MYSHOP_WHISPER_NAME")],
    "uiaffectbar.py": [
        ('"Nieaktywny"', "localeInfo.AFFECT_INACTIVE"),
        ("\t\tself.createTime = int(app.GetGlobalTimeStamp())\n\t\tself.AddPoint", "\t\tself.AddPoint"),
        ("def SetDuration(self, duration):\n\t\tself.duration = duration", "def SetDuration(self, duration):\n\t\tself.createTime = int(app.GetGlobalTimeStamp())\n\t\tself.duration = duration"),
        ("if self.duration >= 365*24*3600:", "if self.duration >= 365*24*3600 and (self.affect != chr.NEW_AFFECT_SUBSCRIPTION or chr.IsGameMaster(0)):"),
    ],
}

locale_only = sys.argv[2:] == ["--locale-only"]
if not locale_only:
    for relative, replacements in changes.items():
        path = stage / "root" / relative
        newline = "\r\n" if b"\r\n" in path.read_bytes() else "\n"
        substitute(path, [(old.replace("\n", newline), new.replace("\n", newline)) for old, new in replacements])

rows = [line.split("\t") for line in table.read_text(encoding="utf-8").splitlines()]
locale = stage if locale_only else stage / "locale" / "locale"
for language, column, encoding in (("en", 2, "cp1252"), ("tr", 3, "cp1254")):
    for section in ("game", "interface"):
        updates = {row[1]: row[column].encode(encoding) for row in rows if row[0] == section}
        replace_rows(locale / language / f"locale_{section}.txt", updates)
    descriptions = {
        row[1].encode("ascii"): row[column].encode(encoding).split(b"|", 1)
        for row in rows if row[0] == "itemdesc"
    }
    tags = {row[1]: row[column] for row in rows if row[0] == "itemdesc-tag"}
    update_item_descriptions(locale / language / "itemdesc.txt", encoding, descriptions, tags)
