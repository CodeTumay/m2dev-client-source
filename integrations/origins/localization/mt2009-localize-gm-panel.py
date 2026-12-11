from pathlib import Path
import sys

root = Path(sys.argv[1])

def patch(name, replacements, header=""):
    path = root / name
    raw = path.read_bytes()
    newline = b"\r\n" if b"\r\n" in raw else b"\n"
    content = raw.decode("latin1").replace("\r\n", "\n")
    for before, after in replacements:
        if content.count(before) != 1:
            raise ValueError(f"{name}: expected one occurrence of {before!r}")
        content = content.replace(before, after, 1)
    if header and header.strip() not in content:
        content = header + content
    path.write_bytes(content.encode("latin1").replace(b"\n", newline))

patch("uiscript/gamemaster_targetplayer.py", [
    ('"GM: Podglad Gracza"', 'uiScriptLocale.GM_PLAYER_PANEL'),
    ('"Nick: PLAYER_NAME"', '""'),
    ('"Konto: ACCOUNT_NAME)"', '""'),
    ('"Podglad"', 'uiScriptLocale.GM_VIEW_PLAYER'),
    ('"Captcha"', 'uiScriptLocale.GM_CAPTCHA'),
    ('"Ban"', 'uiScriptLocale.GM_BAN'),
    ('"Kick"', 'uiScriptLocale.GM_KICK'),
], "import uiScriptLocale\n\n")

patch("uiscript/gamemasterbandialog.py", [
    ('"Ban (12345678901234 pid: 12345)"', 'uiScriptLocale.GM_BAN_WINDOW'),
    ('"PERM"', 'uiScriptLocale.GM_BAN_PERMANENT'),
    ('"INSTANT",', 'uiScriptLocale.GM_BAN_INSTANT,\n\t\t\t\t\t\t"tooltip_text": uiScriptLocale.GM_BAN_INSTANT_HINT,'),
    ('"Czas blokady"', 'uiScriptLocale.GM_BAN_DAYS'),
    ('"w dniach"', 'uiScriptLocale.GM_BAN_DAYS'),
    ('"DLACZEGO?!"', 'uiScriptLocale.GM_BAN_REASON'),
    ('"Podaj powod..."', 'uiScriptLocale.GM_BAN_REASON_HINT'),
    ('"Blokuj"', 'uiScriptLocale.GM_BAN'),
], "import uiScriptLocale\n\n")

patch("uiscript/gamemaster_captchadialog.py", [
    ('"GM: Captcha"', 'uiScriptLocale.GM_CAPTCHA_TITLE'),
    ('"Pozostalo czasu: 30s"', 'uiScriptLocale.GM_CAPTCHA_TIME % 0'),
    ('"Nick: NAZWA_GRACZA (pid: |cff5af22c99999|r)"', '""'),
    ('"Kod: |cffffa826KOD_CAPTCHA|r"', '""'),
])

patch("uicaptcha.py", [
    ('"Nick: %s (pid: |cff5af22c%d|r)"', 'uiScriptLocale.GM_PLAYER_NAME'),
    ('"Kod: |cffffa826%s|r"', 'uiScriptLocale.GM_CAPTCHA_CODE'),
    ('"Pozostaly czas: %ds"', 'uiScriptLocale.GM_CAPTCHA_TIME'),
    ('"Poprawnie podany kod. Zajelo to %d sekund."', 'uiScriptLocale.GM_CAPTCHA_COMPLETE'),
    ('"Wykorzystano wszystkie proby wpisania kodu. (|cffffa826%s|r)"', 'uiScriptLocale.GM_CAPTCHA_NO_ATTEMPTS'),
    ('"Niepoprawny kod (|cffffa826%s|r)"', 'uiScriptLocale.GM_CAPTCHA_WRONG_CODE'),
    ('"Czas minal."', 'uiScriptLocale.GM_CAPTCHA_EXPIRED'),
    ('"Zmiana kodu (|cffffa826%s|r)"', 'uiScriptLocale.GM_CAPTCHA_CHANGED'),
    ('"Gracz sie wylogowal."', 'uiScriptLocale.GM_CAPTCHA_DISCONNECTED'),
], "import uiScriptLocale\n")

patch("game.py", [
    ('"Sprawdzam gracza %s (pid %s) kod: %s"', 'uiScriptLocale.GM_CAPTCHA_CHECK'),
], "import uiScriptLocale\n")

dialog = Path(__file__).with_name("mt2009-gm-dialogs.py")
(root / "uigamemaster.py").write_bytes(dialog.read_bytes())
