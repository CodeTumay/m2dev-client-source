from pathlib import Path
import shutil
import subprocess
import re
import sys
import struct

base = Path(r"D:\CodexBuild\mt2009-aervyron")
stage = base / "localize"
out = stage / "repack"
out.mkdir(exist_ok=True)
source = stage / "locale/locale"
destination = out / "locale/locale"
map_art = Path(r"D:\CodexBuild\marty58-client\overlay\pack\locale\locale")
tool = Path(r"D:\CodexBuild\marty58-client\sources\source-client\Srcs\Tools\PackMakerLite\PackMakerLite.exe")
config = stage / "PackMakerLite.json"
shutil.copy2(config, out / config.name)

# Both client languages share the same map and UI graphics. Language tables stay separate.
for language in ("en", "tr"):
    target = destination / language
    shutil.copytree(source / "pl", target, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("locale_game_marty.txt"))
    shutil.copytree(stage / "translated-client" / language, target, dirs_exist_ok=True)
    localized_titles = map_art / language / "ui/mapname"
    for original in (source / "pl/ui/mapname").glob("*.tga"):
        shutil.copy2(localized_titles / original.name, target / "ui/mapname" / original.name)
    for folder, files in (("select", ("select.dds", "name_wolfman.tga")), ("empire", ("empire.dds", "title.sub"))):
        localized_dir = map_art / language / "ui" / folder
        for filename in files:
            shutil.copy2(localized_dir / filename, target / "ui" / folder / filename)
    for original in (source / "pl/ui/select").rglob("name_*.sub"):
        relative = original.relative_to(source / "pl/ui/select")
        shutil.copy2(map_art / language / "ui/select" / relative, target / "ui/select" / relative)
    windows = target / "ui/windows"
    translated_windows = map_art / language / "ui/windows"
    shutil.copy2(translated_windows / "windows.dds", windows / "aervyron-character.dds")
    for prefix in ("tab_", "label_"):
        for descriptor in windows.glob(prefix + "*.sub"):
            translated = translated_windows / descriptor.name
            if translated.is_file() and b'"windows.dds"' in translated.read_bytes():
                descriptor.write_bytes(translated.read_bytes().replace(b'"windows.dds"', b'"aervyron-character.dds"'))

shutil.copytree(source / "common", destination / "common", dirs_exist_ok=True,
                ignore=shutil.ignore_patterns("locale_game_*.txt", "locale_interface_*.txt"))
shutil.copytree(stage / "root", out / "root", dirs_exist_ok=True)
subprocess.run([sys.executable, str(Path(__file__).with_name("mt2009-localize-gm-panel.py")),
                str(out / "root")], check=True)

target_window = out / "root/uitarget.py"
target_source = target_window.read_bytes()
target_lines = target_source.splitlines(keepends=True)
target_debug = next(index for index, line in enumerate(target_lines) if b'if constInfo.IS_GAMEMASTER and vnum > 10:' in line)
assert b'(vnum: %d)' in target_lines[target_debug + 1]
assert target_lines[target_debug - 1].strip() == b'text = ""'
del target_lines[target_debug - 1:target_debug + 4]
target_window.write_bytes(b"".join(target_lines))

effect_script = out / "root/localeinfo_point.py"
effects = effect_script.read_bytes()
newline = b"\r\n" if b"\r\n" in effects else b"\n"
effect_anchor = b"AFFECT_DICT = {" + newline
assert effects.count(effect_anchor) == 1
effect_codes = (
    b"\t# EPointTypes codes used by item_proto and not exported by the native player module.\n"
    b"\t51: localeInfo.TOOLTIP_APPLY_ATTBONUS_ICE,  # POINT_ATTBONUS_ICE\n"
    b"\t127: localeInfo.TOOLTIP_RAMADAN_CANDY_BONUS_EXP,  # POINT_RAMADAN_CANDY_BONUS_EXP\n"
).replace(b"\n", newline)
effect_script.write_bytes(effects.replace(effect_anchor, effect_anchor + effect_codes).replace(
    b'"UNKNOWN_TYPE[%s] %s" % (affectType, affectValue)',
    b'localeInfo.TOOLTIP_UNKNOWN_EFFECT % (affectType, affectValue)'
))

# The base login texture contains two Polish labels. Keep its frame and input fields.
for language in ("en", "tr"):
    login_texture = destination / language / "ui/login/login.dds"
    pixels = bytearray(login_texture.read_bytes())
    if (pixels[:4] != b"DDS " or struct.unpack_from("<III", pixels, 12) != (155, 512, 512 * 155 * 4)
            or struct.unpack_from("<I", pixels, 88)[0] != 32):
        raise RuntimeError(f"Unknown login texture format: {login_texture}")
    stride = (len(pixels) - 128) // 155
    for top, bottom, left, right in ((16, 32, 5, 70), (43, 59, 5, 70), (64, 89, 5, 196)):
        for y in range(top, bottom):
            row = 128 + y * stride
            fill = pixels[row + right * 4:row + (right + 1) * 4]
            pixels[row + left * 4:row + right * 4] = fill * (right - left)
    login_texture.write_bytes(pixels)

login_layout = out / "root/uiscript/loginwindow.py"
layout = login_layout.read_bytes()
for field, key, y in ((b"ID_EditLine", b"AERVYRON_LOGIN_ACCOUNT", 17),
                      (b"Password_EditLine", b"AERVYRON_LOGIN_PASSWORD", 44)):
    mark = b'\t\t\t\t{\n\t\t\t\t\t"name" : "' + field + b'",'
    newline = b"\r\n" if b"\r\n" in layout else b"\n"
    mark = mark.replace(b"\n", newline)
    if layout.count(mark) != 1:
        raise RuntimeError(f"Missing login layout field {field!r}")
    label = b'\t\t\t\t{"name": "' + field + b'Label", "type": "text", "x": 8, "y": ' + str(y).encode() + b', "text": uiScriptLocale.' + key + b'},' + newline
    layout = layout.replace(mark, label + mark)
login_layout.write_bytes(layout)

login_script = out / "root/intrologin.py"
login_data = login_script.read_bytes()
old_load = (
    b'\t\tdata = SAVED_CREDENTIALS[str(self.index)]\n'
    b'\t\tself.parent.idEditLine.SetText(str(data["login"]))\n'
    b'\t\tself.parent.pwdEditLine.SetText(decrypt_password(str(data["password"])))\n'
)
safe_load = (
    b'\t\ttry:\n'
    b'\t\t\tdata = SAVED_CREDENTIALS[str(self.index)]\n'
    b'\t\t\tlogin = str(data["login"])\n'
    b'\t\t\tpassword = decrypt_password(str(data["password"]))\n'
    b'\t\t\tif not login or not password:\n'
    b'\t\t\t\traise ValueError("Empty saved credentials")\n'
    b'\t\texcept (KeyError, TypeError, ValueError, IndexError, binascii.Error):\n'
    b'\t\t\tself.parent.PopupNotifyMessage(localeInfo.AERVYRON_CREDENTIALS_INVALID)\n'
    b'\t\t\treturn\n'
    b'\t\tself.parent.idEditLine.SetText(login)\n'
    b'\t\tself.parent.pwdEditLine.SetText(password)\n'
)
if b"\r\n" in login_data:
    old_load = old_load.replace(b"\n", b"\r\n")
    safe_load = safe_load.replace(b"\n", b"\r\n")
if login_data.count(old_load) != 1:
    raise RuntimeError("Unexpected quick login implementation")
old_cache = b'\t\tSAVED_CREDENTIALS = json.loads(stringData)'
cache_load = (
    b'\t\ttry:\n'
    b'\t\t\tcredentials = json.loads(stringData)\n'
    b'\t\texcept (ValueError, TypeError):\n'
    b'\t\t\treturn\n'
    b'\t\tif isinstance(credentials, dict):\n'
    b'\t\t\tSAVED_CREDENTIALS = dict((index, entry) for index, entry in credentials.items()\n'
    b'\t\t\t\tif isinstance(entry, dict) and "login" in entry and "password" in entry)'
)
newline = b"\r\n" if b"\r\n" in login_data else b"\n"
login_script.write_bytes(login_data.replace(old_load, safe_load).replace(
    old_cache, cache_load.replace(b"\n", newline)
).replace(b"import hash_utils" + newline, b"import binascii" + newline + b"import hash_utils" + newline, 1))

shop_labels = {
    "uiscript/itemshopwindow.py": {
        "Sklep z przedmiotami": "ITEM_MALL", "Stan Konta": "AERVYRON_MALL_BALANCE",
        "Kategorie": "AERVYRON_MALL_CATEGORIES", "Potwierdzenie zakupu": "AERVYRON_MALL_CONFIRM_PURCHASE",
        "SM": "AERVYRON_MALL_COINS", "SZ": "AERVYRON_MALL_MARKS", "Kup 1": "AERVYRON_MALL_BUY_ONE",
        "Kup 5": "AERVYRON_MALL_BUY_FIVE", "Kup 10": "AERVYRON_MALL_BUY_TEN",
        "ITEM_NAME": None, "ITEM_COUNT": None,
    },
    "uiscript/itemshopitem.py": {"Wyprzedano.": "AERVYRON_MALL_SOLD_OUT",
                                "Zaczarowanie Przedmiotu (Paczka 4x)": None, "Koniec za xxx": None},
    "uiitemshop.py": {"SM": "AERVYRON_MALL_COINS", "SZ": "AERVYRON_MALL_MARKS", "Sztuk: %d": "AERVYRON_MALL_QUANTITY"},
    "itemshop_shopwindow.py": {"Sztuk: %d | ": "AERVYRON_MALL_LIST_QUANTITY", "Cena: ": "AERVYRON_MALL_PRICE",
                              "Zaczyna się za %s  ": "AERVYRON_MALL_STARTS", "Koniec za %s  ": "AERVYRON_MALL_ENDS",
                              "Koniec promocji za %s | ": "AERVYRON_MALL_PROMO_ENDS"},
}
for filename, labels in shop_labels.items():
    path = out / "root" / filename
    ui = path.read_bytes()
    for label, key in labels.items():
        literal = b'"' + label.encode("utf-8") + b'"'
        if ui.count(literal) != 1:
            raise RuntimeError(f"Unexpected shop label {label!r} in {filename}")
        ui = ui.replace(literal, b'""' if key is None else b"uiScriptLocale." + key.encode("ascii"))
    if not re.search(rb"(?m)^import\s+uiScriptLocale\b", ui):
        first_import = re.search(rb"(?m)^import\s+", ui)
        if first_import is None:
            raise RuntimeError(f"Missing imports in {filename}")
        ui = ui[:first_import.start()] + b"import uiScriptLocale\r\n" + ui[first_import.start():]
    path.write_bytes(ui)

system_dialog = out / "root/uiscript/systemdialog.py"
menu = system_dialog.read_bytes()
support = b'"text" : "Support",'
if menu.count(support) != 2:
    raise RuntimeError("Unexpected system dialog support field")
system_dialog.write_bytes(menu.replace(support, b'"text" : uiScriptLocale.AERVYRON_SUPPORT,', 1).replace(support, b""))

system_script = out / "root/uisystem.py"
menu_logic = system_script.read_bytes()
version_label = b'"Wersja: %d.%d.%d%s"'
if menu_logic.count(version_label) != 1:
    raise RuntimeError("Unexpected system menu version label")
if b"import uiScriptLocale" not in menu_logic:
    menu_logic = b"import uiScriptLocale\r\n" + menu_logic
system_script.write_bytes(menu_logic.replace(
    version_label, b'(uiScriptLocale.AERVYRON_VERSION + ": %d.%d.%d%s")'
))

for filename in ("characterwindow.py", "characterwindownew.py", "characterwindownewae.py"):
    path = out / "root/uiscript" / filename
    ui = path.read_bytes()
    if filename != "characterwindow.py":
        for tab in range(1, 5):
            old = f'ROOT_PATH+"char_tab_0{tab}.sub"'.encode("ascii")
            assert ui.count(old) == 1
            ui = ui.replace(old, f'LOCALE_PATH+"tab_{tab}.sub"'.encode("ascii"))
    ui = ui.replace(b'"text" : "Atrybuty"', b'"text" : uiScriptLocale.AERVYRON_CHARACTER_ATTRIBUTES')
    for original, key in ((b"Group1", b"AERVYRON_SKILL_GROUP_1"), (b"Group2", b"AERVYRON_SKILL_GROUP_2"), (b"Active", b"AERVYRON_ACTIVE_SKILLS")):
        ui = ui.replace(b'"text" : "' + original + b'"', b'"text" : uiScriptLocale.' + key)
    ui = re.sub(rb'("name"\s*:\s*"Quest_(?:Name|LastTime|LastCount)_\d+"[^\r\n]*?"text"\s*:\s*)"[^"\r\n]*"', rb'\1""', ui)
    path.write_bytes(ui)

# Some legacy quests send pretranslated or Polish titles. Only replace exact known labels.
titles = {"en": {}, "tr": {}}
for line in Path(__file__).with_name("mt2009-live-quest-titles.tsv").read_text(encoding="utf-8").splitlines():
    aliases, english, turkish = line.split("\t")
    for language, value, encoding in (("en", english, "cp1252"), ("tr", turkish, "cp1254")):
        for alias in aliases.split("|"):
            for source_encoding in (encoding, "cp1250"):
                try:
                    key = alias.encode(source_encoding)
                except UnicodeEncodeError:
                    continue
                encoded = value.encode(encoding)
                if titles[language].setdefault(key, encoded) != encoded:
                    raise RuntimeError(f"Conflicting quest title: {alias}")
quest_titles = out / "root/quest_titles.py"
quest_titles.write_text(
    "import systemSetting\n\nQUEST_TITLES = " + repr(titles) + "\n\n"
    "def Translate(title):\n"
    "    return QUEST_TITLES.get(systemSetting.GetLanguage(), {}).get(title.strip(), title)\n",
    encoding="ascii",
)
for filename, old, new in (
    ("interfacemodule.py", b'btn.SetToolTipText(name, -20, 35)', b'btn.SetToolTipText(quest_titles.Translate(name), -20, 35)'),
    ("uicharacter.py", b'.SetText(questName)', b'.SetText(quest_titles.Translate(questName))'),
    ("uicharacternew.py", b'.SetText(questName)', b'.SetText(quest_titles.Translate(questName))'),
):
    path = out / "root" / filename
    payload = path.read_bytes()
    if payload.count(old) != 1:
        raise RuntimeError(f"Unexpected quest title call in {filename}")
    path.write_bytes(b"import quest_titles\r\n" + payload.replace(old, new))

literal_keys = {
    "b3b2c0ba20bdc3b0a320c0d4b4cfb4d9": "AERVYRON_TIME_LEFT",
    "b3b2c0ba20b0b3bcf620c0d4b4cfb4d9": "AERVYRON_COUNT_LEFT",
    "53746174757320706f7374616369": "AERVYRON_CHARACTER_STATUS",
    "c7d5bcbabfa120bcbab0f820c7dfbdc0b4cfb4d9": "AERVYRON_CUBE_SUCCESS",
    "b9b0b0edb1e220c0ccb8a7": "AERVYRON_FISH_NAME",
    "b3acbdc3": "AERVYRON_FISHING",
    "2d20b0a1b3aab4d9b6f3b8b6b9d9bbe7203031": "AERVYRON_HELP_ONE",
    "2d20b0a1b3aab4d9b6f3b8b6b9d9bbe7203032": "AERVYRON_HELP_TWO",
    "bdbac5b3c6f7c0cec6ae20b8aebcc2": "AERVYRON_SKILL_RESET",
    "576572736a613a20312e302e30": "AERVYRON_SYSTEM_VERSION",
}
for path in out.rglob("*.py"):
    data = path.read_bytes()
    updated = data.replace(b"locale/pl/", b"locale/en/").replace(b"locale\\pl\\", b"locale\\en\\")
    localized = False
    for raw, key in literal_keys.items():
        literal = bytes.fromhex(raw)
        for quote in (b'"', b"'"):
            value = quote + literal + quote
            if value in updated:
                updated = updated.replace(value, b"uiScriptLocale." + key.encode("ascii"))
                localized = True
    if localized and not re.search(rb"(?m)^import\s+uiScriptLocale\b", updated):
        first_import = re.search(rb"(?m)^import\s+", updated)
        header = re.match(rb"^(?:\xef\xbb\xbf)?(?:#[^\r\n]*\r?\n){0,2}", updated)
        pos = first_import.start() if first_import else header.end()
        newline = b"\r\n" if b"\r\n" in updated else b"\n"
        updated = updated[:pos] + b"import uiScriptLocale" + newline + updated[pos:]
    if data != updated:
        path.write_bytes(updated)

# The shop search works even when the optional rankings window is not registered.
game = out / "root/game.py"
game_data = game.read_bytes()
ranking_call = b'\t\tself.interface.GetInterfaceWindow("GlobalRankingsManager").Open()'
line_end = b"\r\n" if b"\r\n" in game_data else b"\n"
guarded_call = line_end.join((
    b'\t\trankings = self.interface.GetInterfaceWindow("GlobalRankingsManager")',
    b"\t\tif rankings is not None:",
    b"\t\t\trankings.Open()",
))
if game_data.count(ranking_call) != 1:
    raise RuntimeError("Unexpected MT2009 F5 handler")
game.write_bytes(game_data.replace(ranking_call, guarded_call, 1))

subprocess.run([sys.executable, str(Path(__file__).with_name("apply-localization.py")), str(out)], check=True)

subprocess.run([sys.executable, str(Path(__file__).parent.parent / "apply-brand.py"), str(out)], check=True)

subprocess.run([sys.executable, str(Path(__file__).with_name("mt2009-localization-51.py")), str(out)], check=True)

subprocess.run([sys.executable, str(Path(__file__).with_name("mt2009-localization-52.py")), str(out)], check=True)

subprocess.run([sys.executable, str(Path(__file__).with_name("mt2009-localization-53.py")), str(out)], check=True)

subprocess.run([sys.executable, str(Path(__file__).with_name("mt2009-localization-54.py")), str(out)], check=True)

subprocess.run([sys.executable, str(Path(__file__).with_name("mt2009-localization-55.py")), str(out)], check=True)

subprocess.run([sys.executable, str(Path(__file__).with_name("mt2009-localization-56.py")), str(out)], check=True)

subprocess.run([sys.executable, str(Path(__file__).with_name("mt2009-localization-57.py")), str(out)], check=True)

subprocess.run([sys.executable, str(Path(__file__).with_name("mt2009-localization-58.py")), str(out)], check=True)

subprocess.run([sys.executable, str(Path(__file__).with_name("mt2009-localization-59.py")), str(out)], check=True)

subprocess.run([sys.executable, str(Path(__file__).with_name("mt2009-localization-60.py")), str(out)], check=True)

subprocess.run([sys.executable, str(Path(__file__).with_name("mt2009-localization-61.py")), str(out)], check=True)

subprocess.run([sys.executable, str(Path(__file__).with_name("mt2009-localization-62.py")), str(out)], check=True)

subprocess.run([sys.executable, str(Path(__file__).with_name("mt2009-localization-63.py")), str(out)], check=True)

subprocess.run([sys.executable, str(Path(__file__).with_name("mt2009-localization-64.py")), str(out)], check=True)

subprocess.run([sys.executable, str(Path(__file__).with_name("mt2009-localization-65.py")), str(out)], check=True)

subprocess.run([sys.executable, str(Path(__file__).with_name("mt2009-localization-66.py")), str(out)], check=True)

subprocess.run([sys.executable, str(Path(__file__).with_name("mt2009-localization-67.py")), str(out)], check=True)

subprocess.run([sys.executable, str(Path(__file__).with_name("mt2009-localization-68.py")), str(out)], check=True)

subprocess.run([sys.executable, str(Path(__file__).with_name("mt2009-localization-70.py")), str(out)], check=True)

for name in ("root", "locale"):
    subprocess.run([str(tool), "--nolog", "--parallel", "-p", name], cwd=out, check=True)
    for ext in (".index", ".data"):
        path = out / (name + ext)
        if not path.is_file() or path.stat().st_size == 0:
            raise RuntimeError(f"Packed file missing: {path}")
print("Localized game packs built.", flush=True)
