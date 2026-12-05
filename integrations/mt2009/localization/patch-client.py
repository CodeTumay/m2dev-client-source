from pathlib import Path
import re
import sys

base = Path(r"D:\CodexBuild\mt2009-aervyron")
native = base / "mt2009 - FULL SOURCE/Source/Source Client/UserInterface"
stage = base / "localize"
root = stage / "root"


def change(path, original, replacement):
    contents = path.read_bytes()
    if replacement in contents:
        return
    if contents.count(original) != 1:
        raise ValueError(f"Could not locate unique edit in {path.name}")
    path.write_bytes(contents.replace(original, replacement))


locale = native / "Locale.cpp"
data = locale.read_bytes()
start = data.index(b"void LocaleService_LoadConfig(")
end = data.index(b"unsigned LocaleService_GetLastExp", start)
load = br'''void LocaleService_LoadConfig(const char* fileName)
{
    const char* path = fileName && *fileName ? fileName : "game1.cfg";
    const char* language = "tr";
    FILE* config = fopen(path, "rt");
    if (config)
    {
        char line[256], key[64], value[32];
        while (fgets(line, sizeof(line), config))
        {
            if (sscanf(line, "%63s %31s", key, value) == 2 && !_stricmp(key, "LANGUAGE"))
                language = !_stricmp(value, "en") ? "en" : "tr";
        }
        fclose(config);
    }
    MULTI_LOCALE_REPORT_PORT = 10012;
    MULTI_LOCALE_CODE = strcmp(language, "en") == 0 ? 1252 : 1254;
    strcpy(MULTI_LOCALE_NAME, language);
    snprintf(MULTI_LOCALE_PATH, sizeof(MULTI_LOCALE_PATH), "locale/%s", language);
}

'''
locale.write_bytes(data[:start] + load.replace(b"\n", b"\r\n") + data[end:])
system = native / "PythonSystem.cpp"
change(system, b'm_Config.language = std::string("pl");', b'm_Config.language = std::string("tr");')
change(system, b'm_Config.language = value;', b'm_Config.language = !_stricmp(value, "en") ? "en" : "tr";')
change(system, b'm_Config.language = language;', b'm_Config.language = !_stricmp(language, "en") ? "en" : "tr";')

if "--native-only" in sys.argv:
    raise SystemExit()

change(root / "localeinfo.py", b'% "pl"', b'% "en"')
change(root / "localeinfo.py", b'systemSetting.GetLanguage() != "pl"', b'systemSetting.GetLanguage() != "en"')
change(root / "uiscriptlocale.py", b'DEFAULT_LANGUAGE = "pl"', b'DEFAULT_LANGUAGE = "en"')
for filename in ("intrologin.py", "uiscript/loginwindow.py"):
    path = root / filename
    path.write_bytes(path.read_bytes().replace(b"locale/pl/ui/", b"locale/en/ui/"))
change(root / "configmain.py", b'return "pl"', b'return "tr"')
change(root / "game.py", b'\tnet.SendEnterGamePacket()', b'\tnet.SendEnterGamePacket()\r\n\t\tnet.SendChatPacket("/client_language " + systemSetting.GetLanguage())')
change(root / "intrologin.py", b'"https://mt2009.pl/"', b'"https://panel.droopshipping.com.tr/"')
change(root / "intrologin.py", b'version_string = "Wersja: %d.%d.%d%s" % (',
       b'version_string = (uiScriptLocale.AERVYRON_VERSION + ": %d.%d.%d%s") % (')
change(root / "uiscript/loginwindow.py", b'"text" : "Ustawienia"', b'"text" : uiScriptLocale.AERVYRON_SETTINGS')
change(root / "uiscript/loginwindow.py", b'"text" : "Zasady"', b'"text" : uiScriptLocale.AERVYRON_RULES')
change(root / "uiscript/loginwindow.py", b'"text" : "Wersja: xxx"', b'"text" : uiScriptLocale.AERVYRON_VERSION')
serverinfo = root / "serverinfo.py"
text = serverinfo.read_bytes()
text = text.replace(b'"host":"217.182.201.101"', b'"host":"127.0.0.1"')
text = text.replace(b'"channel_port_increment": 10,', b'"channel_port_increment": 100,')
text = text.replace(b'"channel_count": 8,', b'"channel_count": 4,').replace(b'"premium_channels": (8,),', b'"premium_channels": (),')
serverinfo.write_bytes(text)
change(root / "localeinfo.py", b'TryLoadLocaleFile("locale/common/locale_game_ikashop.txt")',
       b'TryLoadLocaleFile("locale/%s/locale_game_ikashop.txt" % systemSetting.GetLanguage())')
change(root / "uiscriptlocale.py", b'TryLoadLocaleFile("locale/common/locale_interface_ex.txt")',
       b'# The additional interface table is stored in the selected language.')
