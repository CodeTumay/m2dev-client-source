from pathlib import Path
from types import ModuleType, SimpleNamespace
import ast
import re
import sys

build = Path(r"D:\CodexBuild\mt2009-aervyron")
root = build / "localize/repack/root"
locale = build / "localize/repack/locale/locale"
server = build / "mt2009 - FULL SOURCE/Server Source/Server/game/src"
sent, feedback = [], []

class Widget:
    def __init__(self):
        self.visible = False
        self.text = ""
        self.children = {}
    def __del__(self): pass
    def SetText(self, message): self.text = message
    def GetText(self): return self.text
    def GetChild(self, name): return self.children[name]
    def SAFE_SetEvent(self, function): self.activate = function
    def SetToggleDownEvent(self, function): self.down = function
    def SetToggleUpEvent(self, function): self.up = function
    def SetCloseEvent(self, function): self.close = function
    def ClearDictionary(self): self.children.clear()
    def Show(self): self.visible = True
    def Hide(self): self.visible = False
    def IsShow(self): return self.visible
    def SetCenterPosition(self): pass
    def SetTop(self): pass

class Dialog(Widget):
    def SetWidth(self, width): assert width >= 300
    def SAFE_SetAcceptEvent(self, action): self.accept = action
    def SetDefaultCancelEvent(self): self.cancel = self.Close
    def Open(self): self.Show()
    def Close(self): self.Hide()

class Loader:
    def LoadScriptFile(self, target, name):
        layout = {"SCREEN_WIDTH": 1024, "SCREEN_HEIGHT": 768}
        exec(compile((root / name).read_bytes(), name, "exec"), layout)
        def walk(node):
            if "name" in node:
                widget = Widget()
                widget.text = node.get("text", "")
                target.children[node["name"]] = widget
            for child in node.get("children", ()):
                walk(child)
        walk(layout["window"])

def install(name, **attrs):
    module = ModuleType(name)
    vars(module).update(attrs)
    sys.modules[name] = module
    return module

install("ui", ScriptWindow=Widget, PythonScriptLoader=Loader,
        WindowDestroy=lambda fn: fn, __mem_func__=lambda fn: fn)
gm = install("constInfo", IS_GAMEMASTER=True)
target = install("player", GetTargetVID=lambda: 17)
install("chr", GetNameByVID=lambda vid: "Fixture")
install("chat", CHAT_TYPE_INFO=1, AppendChat=lambda _, message: feedback.append(message))
install("net", SendChatPacket=sent.append)
install("uiCommon", QuestionDialog=Dialog)
locale_module = install("uiScriptLocale")
source = (root / "uigamemaster.py").read_bytes()
assert "utils.open_url" not in source.decode("ascii")
tr_en = (
    ("tr", "cp1254", "GM: Oyuncu paneli", "Ekipman", "Bu sunucuda CAPTCHA devre dışı."),
    ("en", "cp1252", "GM: Player panel", "Equipment", "CAPTCHA is disabled on this server."),
)
for language, encoding, title, view, unavailable in tr_en:
    table = (locale / language / "locale_interface.txt").read_text(encoding=encoding)
    labels = dict(line.split("\t", 1) for line in table.splitlines() if line.startswith("GM_"))
    vars(locale_module).update(labels)
    for path in ("uiscript/gamemaster_targetplayer.py", "uiscript/gamemasterbandialog.py",
                 "uiscript/gamemaster_captchadialog.py", "uicaptcha.py"):
        compiled = ast.parse((root / path).read_bytes(), filename=path)
        for node in ast.walk(compiled):
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                if node.value.id == "uiScriptLocale" and node.attr.startswith("GM_"):
                    assert node.attr in labels, (language, path, node.attr)
    runtime = {}
    exec(compile(source, "uigamemaster.py", "exec"), runtime)
    panel = runtime["GameMasterTargetPlayerDialog"]()
    assert panel.GetChild("TitleName").text == title
    assert panel.GetChild("ViewPlayerButton").text == view
    gm.IS_GAMEMASTER = False
    panel.Open(42, "Fixture", 7, "fixture_account", False)
    assert not panel.IsShow() and not panel.pid
    gm.IS_GAMEMASTER = True
    panel.Open(42, "Fixture", 7, "fixture_account", True)
    assert panel.IsShow() and "Fixture" in panel.playerLabel.text and "fixture_account" in panel.accountLabel.text

    sent.clear()
    panel.GetChild("CaptchaButton").activate()
    assert feedback[-1] == unavailable and not sent
    target.GetTargetVID = lambda: 0
    panel.GetChild("ViewPlayerButton").activate()
    assert feedback[-1] == labels["GM_TARGET_CHANGED"] and not sent
    target.GetTargetVID = lambda: 17
    panel.GetChild("ViewPlayerButton").activate()
    assert sent.pop() == "/view_equip 17"

    panel.GetChild("KickButton").activate()
    pending = panel.kickDialog
    pending.cancel()
    pending.accept()
    assert not sent
    panel.GetChild("KickButton").activate()
    stale = panel.kickDialog
    panel.Open(43, "Other", 8, "other_account", False)
    stale.accept()
    assert not sent
    panel.Open(42, "Fixture", 7, "fixture_account", False)
    panel.GetChild("KickButton").activate()
    panel.kickDialog.accept()
    assert sent.pop() == "/dc Fixture"

    panel.GetChild("BanButton").activate()
    ban = panel.banDialog
    assert not ban.isPerm and not ban.isInstant
    ban.GetChild("BanButton").activate()
    assert feedback[-1] == labels["GM_BAN_BAD_REASON"] and not sent
    ban.reasonInput.SetText("   Bot use\nreported ")
    for invalid in ("", "0", "365", "abc"):
        ban.durationInput.SetText(invalid)
        ban.GetChild("BanButton").activate()
        assert feedback[-1] == labels["GM_BAN_BAD_DAYS"] and not sent
    ban.durationInput.SetText("2")
    ban.GetChild("BanButton").activate()
    canceled = ban.confirmDialog
    canceled.cancel()
    canceled.accept()
    assert not sent
    ban.GetChild("BanButton").activate()
    ban.confirmDialog.accept()
    assert sent.pop() == "/block_pool 42 172800 Bot_use_reported"

    panel.GetChild("BanButton").activate()
    ban = panel.banDialog
    ban.reasonInput.SetText("Bot use")
    ban.GetChild("PermToggleButton").down()
    ban.GetChild("InstantToggleButton").down()
    assert ban.isPerm and ban.isInstant
    ban.GetChild("BanButton").activate()
    ban.confirmDialog.accept()
    assert sent.pop() == "/block_player 42 31536000 Bot_use"
    panel.Destroy()
    assert not panel.IsShow()
    print(f"{language}: GM labels, equipment, kick confirmation, ban queue, immediate ban and disabled CAPTCHA passed.")

commands = (server / "cmd.cpp").read_text(encoding="latin1")
for command, role in {"dc": "GM_WIZARD", "view_equip": "GM_IMPLEMENTOR",
                      "block_player": "GM_HIGH_WIZARD", "block_pool": "GM_WIZARD",
                      "block_flush": "GM_HIGH_WIZARD"}.items():
    assert re.search(r'\{\s*"' + command + r'"[^\r\n]*\b' + role + r'\b', commands)
print("Server command table preserves GM permission checks.")
