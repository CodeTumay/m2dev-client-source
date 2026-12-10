from pathlib import Path
from types import SimpleNamespace
import re
import binascii

build = Path(r"D:\CodexBuild\mt2009-aervyron\localize")
root = build / "repack/root"
locale = build / "repack/locale/locale"


def extract(path, name, class_body=False):
    source = (root / path).read_text(encoding="cp1250")
    indent = "\t" if class_body else ""
    start = source.index(f"\n{indent}def {name}(") + 1
    lines = source[start:].splitlines()
    result = [lines[0][len(indent):]]
    for line in lines[1:]:
        if line and not line.startswith(indent + "\t"):
            break
        result.append(line[len(indent):] if line.startswith(indent) else line)
    return "\n".join(result)


guard_target = SimpleNamespace(name=SimpleNamespace(SetText=lambda value: None))
target_context = {}
exec(extract("uitarget.py", "SetTargetName", class_body=True), target_context)
for npc_name in ("Köy Gardiyanı", "Village Guard"):
    target_context["SetTargetName"](guard_target, npc_name, 11005)
    assert guard_target.nameString == npc_name
    assert guard_target.nameLength == len(npc_name)

for language, encoding, expected in (
    ("tr", "cp1254", "22 Yang kazandın."),
    ("en", "cp1252", "You received 22 Yang."),
):
    game_text = dict(line.split("\t", 2)[:2] for line in
                     (locale / language / "locale_game.txt").read_text(encoding=encoding).splitlines()
                     if "\t" in line)
    effects = {}
    for line in (Path(__file__).with_name("mt2009-effect-labels.tsv")).read_text(encoding="utf-8").splitlines():
        key, english, turkish = line.split("\t")
        effects[key] = english if language == "en" else turkish
    mapping = dict(re.findall(r"(?m)^\s*player\.(POINT_\w+): localeInfo\.(\w+),", (root / "localeinfo_point.py").read_text(encoding="cp1250")))
    for point, key in mapping.items():
        assert game_text[key] == effects[key], (language, point, key)
        fields = re.findall(r"%%|%[+\-\d.]*[dfs]", effects[key])
        args = tuple({"d": 15, "f": 1.5, "s": "fixture"}[field[-1]] for field in fields if field != "%%")
        if args:
            assert effects[key] % args
        if fields and fields[0].endswith("d") and "%+d" in effects[key]:
            assert "+-" not in effects[key] % (-15,)
    effects_code = (root / "localeinfo_point.py").read_text(encoding="cp1250")
    assert "51: localeInfo.TOOLTIP_APPLY_ATTBONUS_ICE" in effects_code
    assert "127: localeInfo.TOOLTIP_RAMADAN_CANDY_BONUS_EXP" in effects_code
    runtime_effects = {
        "player": SimpleNamespace(POINT_POLYMORPH=-1, POINT_LEARN_CHANCE=158),
        "localeInfo": SimpleNamespace(**game_text),
        "POINT_1000PCT_Tuple": (142,),
        "AFFECT_DICT": {
            code: (lambda value, label=game_text[key]: label % value)
            for code, key in (
                (51, "TOOLTIP_APPLY_ATTBONUS_ICE"),
                (127, "TOOLTIP_RAMADAN_CANDY_BONUS_EXP"),
                (121, "TOOLTIP_SKILL_DAMAGE_BONUS"),
                (142, "TOOLTIP_RESIST_MONSTER_1000PCT"),
            )
        },
    }
    for function in ("Is1000PCT", "GetApplyString"):
        exec(extract("localeinfo_point.py", function), runtime_effects)
    render_effect = runtime_effects["GetApplyString"]
    assert render_effect(51, 15) == game_text["TOOLTIP_APPLY_ATTBONUS_ICE"] % 15
    assert render_effect(127, 20) == game_text["TOOLTIP_RAMADAN_CANDY_BONUS_EXP"] % 20
    assert render_effect(121, -15) == game_text["TOOLTIP_SKILL_DAMAGE_BONUS"] % -15
    assert render_effect(142, 15) == game_text["TOOLTIP_RESIST_MONSTER_1000PCT"] % 1.5
    assert render_effect(203, -15) == game_text["TOOLTIP_UNKNOWN_EFFECT"] % (203, -15)
    interface = dict(line.split("\t", 2)[:2] for line in
                     (locale / language / "locale_interface.txt").read_text(encoding=encoding).splitlines()
                     if "\t" in line)
    overlay = dict(line.split("\t", 2)[:2] for line in
                   (locale / language / "locale_interface_ex.txt").read_text(encoding=encoding).splitlines()
                   if "\t" in line)
    interface.update(overlay)
    expected_fields = ("Hesap adı", "Şifre") if language == "tr" else ("Account", "Password")
    assert tuple(interface[k] for k in ("AERVYRON_LOGIN_ACCOUNT", "AERVYRON_LOGIN_PASSWORD")) == expected_fields
    expected_controls = ("Destek", "At Envanteri", "Nesne Market Deposu") if language == "tr" else (
        "Support", "Horse Inventory", "Item Shop Storage"
    )
    assert tuple(interface[key] for key in ("AERVYRON_SUPPORT", "HORSE_INVENTORY", "POCKET_DEPOSIT")) == expected_controls
    character_layout = (root / "uiscript/characterwindownew.py").read_bytes()
    assert all(f'LOCALE_PATH+"tab_{tab}.sub"'.encode("ascii") in character_layout for tab in range(1, 5))
    assert b'uiScriptLocale.AERVYRON_SUPPORT' in (root / "uiscript/systemdialog.py").read_bytes()
    version_code = (root / "uisystem.py").read_bytes()
    assert b'uiScriptLocale.AERVYRON_VERSION' in version_code and b'"Wersja:' not in version_code
    assert interface["AERVYRON_VERSION"] == ("Sürüm" if language == "tr" else "Version")
    shop_interface = (root / "uiscript/itemshopwindow.py").read_bytes()
    assert not any(label in shop_interface for label in (b"Stan Konta", b"Sklep z przedmiotami", b'"SM"', b'"SZ"'))
    market_labels = tuple(interface[key] for key in (
        "ITEM_MALL", "AERVYRON_MALL_BALANCE", "AERVYRON_MALL_COINS", "AERVYRON_MALL_MARKS"
    ))
    assert market_labels == (("Nesne Market", "Hesap Bakiyesi", "EP", "EM") if language == "tr"
                             else ("Item Shop", "Account Balance", "DC", "DM"))
    assert game_text["ITEMSHOP_TIME_PROGRESS_TOOLTIP"] % 41
    assert b"LOCALE_PATH+\"name_warrior.sub\"" in (root / "uiscript/selectcharacterwindow.py").read_bytes()
    assert (locale / language / "ui/select/select.dds").is_file()
    translated_quests = {}
    import sys
    sys.modules["systemSetting"] = SimpleNamespace(GetLanguage=lambda: language)
    exec((root / "quest_titles.py").read_text(encoding="ascii"), translated_quests)
    assert translated_quests["Translate"](b"Czat Handlowy").decode(encoding) == (
        "Ticaret Sohbeti" if language == "tr" else "Trade Chat"
    )
    assert translated_quests["Translate"](b"Unlisted quest") == b"Unlisted quest"
    assert all(interface[k] == interface[k].strip() for k in ("CREDENTIALS_SAVE", "CREDENTIALS_LOAD", "CREDENTIALS_DELETE"))
    enter_keys = [59, 60, 61]
    for index, key in enumerate(enter_keys):
        hints = []
        button = SimpleNamespace(index=index, tooltip=SimpleNamespace(
            ClearToolTip=hints.clear, AppendTextLine=hints.append, ShowToolTip=lambda: None
        ))
        tooltip_source = extract("intrologin.py", "__MouseOverIn", class_body=True)
        tooltips = {"localeInfo": SimpleNamespace(**game_text)}
        exec(tooltip_source, tooltips)
        tooltips["__MouseOverIn"](button)
        formatted = re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", hints[0])
        expected_hint = f"Hızlı giriş (F{index + 1})" if language == "tr" else f"Quick login (F{index + 1})"
        assert formatted == expected_hint, formatted
        selected = []
        slots = [SimpleNamespace(IsSaved=lambda: True, Load=lambda slot=slot: selected.append(slot)) for slot in range(3)]
        login = SimpleNamespace(save_credential_items=slots, __OnClickSelectServerButton=lambda: None)
        keys = {"app": SimpleNamespace(DIK_F1=enter_keys[0]), "xrange": range, "MAX_CREDENTIALS_SAVE": 3}
        exec(extract("intrologin.py", "OnKeyDown", class_body=True), keys)
        keys["OnKeyDown"](login, key)
        assert selected == [index], selected
    def corrupt_password(_value):
        raise binascii.Error("invalid encoding")

    notices = []
    result = []
    parent = SimpleNamespace(PopupNotifyMessage=notices.append, OnClickLoginButton=lambda: result.append("login"),
                             idEditLine=SimpleNamespace(SetText=lambda value: result.append(value)),
                             pwdEditLine=SimpleNamespace(SetText=lambda value: result.append(value)))
    saved = {"binascii": binascii, "localeInfo": SimpleNamespace(**game_text),
             "SAVED_CREDENTIALS": {"0": {"login": "test_user", "password": "bad"}},
             "decrypt_password": corrupt_password}
    exec(extract("intrologin.py", "Load", class_body=True), saved)
    saved["Load"](SimpleNamespace(index=0, parent=parent))
    assert notices == [game_text["AERVYRON_CREDENTIALS_INVALID"]] and not result
    saved["decrypt_password"] = lambda _value: "fixture"
    saved["Load"](SimpleNamespace(index=0, parent=parent))
    assert result == ["test_user", "fixture", "login"]
    options = [interface[key] for key in ("OPTION_TILING", "OPTION_TILING_CPU", "OPTION_TILING_GPU", "OPTION_TILING_APPLY")]
    assert options == (["Arazi işleme", "CPU", "GPU", "Uygula"] if language == "tr"
                       else ["Terrain rendering", "CPU", "GPU", "Apply"]), options
    mobs = dict(line.split("\t", 2)[:2] for line in
                (locale / language / "mob_names.txt").read_text(encoding=encoding).splitlines()
                if "\t" in line)
    assert mobs["101"] == ("Yabani Köpek" if language == "tr" else "Wild Dog")
    assert mobs["11004"] == ("Köy Gardiyanı" if language == "tr" else "Village Guard")
    assert mobs["11005"] == ("Savaş Sorumlusu" if language == "tr" else "Battle Officer")
    assert tuple(mobs[key] for key in ("9001", "9002", "9003")) == (
        ("Silahçı", "Zırhçı", "Satıcı") if language == "tr" else
        ("Weapon Dealer", "Armour Dealer", "General Store Merchant")
    )
    desc_rows = {row[0]: row[1:3] for line in
                 (locale / language / "itemdesc.txt").read_text(encoding=encoding).splitlines()
                 if len(row := line.split("\t")) >= 3}
    for ring_id in ("70005", "71015"):
        assert desc_rows[ring_id] == (["Tecrübe Yüzüğü", "Savaşırken %50 daha fazla tecrübe kazanırsın."]
                                      if language == "tr" else
                                      ["Experience Ring", "Gain 50% more experience in combat."])
    assert interface["PLAYER_STATS_RESET_SESSION"] == ("Oturumu sıfırla" if language == "tr" else "Reset session")
    if language == "tr":
        skill_rows = {fields[0]: fields for line in
                      (locale / language / "skilldesc.txt").read_text(encoding=encoding).splitlines()
                      if (fields := line.split("\t"))[0] in ("49", "110")}
        assert skill_rows["49"][17] % 15 == "Hareket Hızı +15"
        assert skill_rows["110"][17] % 15 == "Hareket Hızı +15%"
    assert interface["SHOP_GET_YANG"] == ("Yang çek" if language == "tr" else "Withdraw Yang")
    assert interface["SHOP_YANG_QUEST"] % ("50", "fixture")

    env = {
        "MONETARY_UNIT0": "Yang",
        "localeInfo": SimpleNamespace(**game_text),
        "chat": SimpleNamespace(CHAT_TYPE_INFO=0, AppendChat=lambda _, value: notices.append(value)),
    }
    exec(extract("localeinfo.py", "NumberToMoneyString"), env)
    env["localeInfo"].NumberToMoneyString = env["NumberToMoneyString"]
    notices = []
    exec(extract("game.py", "OnPickMoney", class_body=True), env)
    env["OnPickMoney"](None, 22)
    assert notices == [expected], notices

    visible = []
    env.update(
        app=SimpleNamespace(ENABLE_EMOJI_SYSTEM=False),
        item=SimpleNamespace(SelectItem=lambda vnum: None, GetItemType=lambda: 1, GetItemSubType=lambda: 0),
        chr=SimpleNamespace(IsGameMaster=lambda index: True),
    )
    exec(extract("uitooltip.py", "AdditionalTips", class_body=True), env)
    widget = SimpleNamespace(AppendSpace=lambda amount: None,
                             AppendTextLine=lambda value, color: visible.append(value))
    env["AdditionalTips"](widget, 1, 40, [0, 2, 0], 0)
    assert len(visible) == 3 and "40" in visible[0] and "0, 2, 0" in visible[2]
    print(f"{language}: settings, Wild Dog, Yang notification and GM item tooltip verified.")
