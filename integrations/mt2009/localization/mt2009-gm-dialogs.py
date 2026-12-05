import chat
import chr
import constInfo
import net
import player
import ui
import uiCommon
import uiScriptLocale


def Confirm(text, callback):
    dialog = uiCommon.QuestionDialog()
    dialog.SetWidth(410)
    dialog.SetText(text)
    dialog.SAFE_SetAcceptEvent(callback)
    dialog.SetDefaultCancelEvent()
    dialog.Open()
    return dialog


class GameMasterTargetPlayerDialog(ui.ScriptWindow):
    def __init__(self):
        ui.ScriptWindow.__init__(self)
        self.pid = 0
        self.playerName = ""
        self.banDialog = None
        self.kickDialog = None
        ui.PythonScriptLoader().LoadScriptFile(self, "uiscript/gamemaster_targetplayer.py")
        self.playerLabel = self.GetChild("PlayerName")
        self.accountLabel = self.GetChild("AccountName")
        self.GetChild("CloseButton").SAFE_SetEvent(self.Close)
        self.GetChild("ViewPlayerButton").SAFE_SetEvent(self.__ViewPlayer)
        self.GetChild("KickButton").SAFE_SetEvent(self.__Kick)
        self.GetChild("BanButton").SAFE_SetEvent(self.__Ban)
        self.GetChild("CaptchaButton").SAFE_SetEvent(self.__Captcha)

    def __del__(self):
        ui.ScriptWindow.__del__(self)

    @ui.WindowDestroy
    def Destroy(self):
        self.Close()
        self.ClearDictionary()

    def __CloseActions(self):
        if self.banDialog:
            self.banDialog.Close()
            self.banDialog = None
        if self.kickDialog:
            self.kickDialog.Close()
            self.kickDialog = None

    def __ViewPlayer(self):
        if not constInfo.IS_GAMEMASTER or not self.pid:
            return

        vid = player.GetTargetVID()
        if not vid or chr.GetNameByVID(vid) != self.playerName:
            chat.AppendChat(chat.CHAT_TYPE_INFO, uiScriptLocale.GM_TARGET_CHANGED)
            return
        net.SendChatPacket("/view_equip %d" % vid)

    def __Ban(self):
        if not constInfo.IS_GAMEMASTER or not self.pid:
            return
        self.__CloseActions()
        self.banDialog = GameMasterBanDialog()
        self.banDialog.Open(self.playerName, self.pid)

    def __Kick(self):
        if not constInfo.IS_GAMEMASTER or not self.pid:
            return
        self.__CloseActions()
        self.kickDialog = Confirm(uiScriptLocale.GM_KICK_CONFIRM % self.playerName, self.__ConfirmKick)

    def __ConfirmKick(self):
        if not self.kickDialog or not self.kickDialog.IsShow():
            return
        self.kickDialog.Close()
        self.kickDialog = None
        if constInfo.IS_GAMEMASTER and self.pid:
            net.SendChatPacket("/dc %s" % self.playerName)

    def __Captcha(self):
        if constInfo.IS_GAMEMASTER and self.pid:
            chat.AppendChat(chat.CHAT_TYPE_INFO, uiScriptLocale.GM_CAPTCHA_UNAVAILABLE)

    def Open(self, pid, name, aid, login, is_premium):
        if not constInfo.IS_GAMEMASTER or pid <= 0 or not name:
            return
        self.__CloseActions()
        self.pid = pid
        self.playerName = name
        text = uiScriptLocale.GM_PLAYER_NAME % (name, pid)
        if is_premium:
            text += "|cffffa600*|r"
        self.playerLabel.SetText(text)
        self.accountLabel.SetText(uiScriptLocale.GM_ACCOUNT_NAME % (login, aid))
        self.Show()

    def Close(self):
        self.__CloseActions()
        self.pid = 0
        self.playerName = ""
        self.Hide()

    def OnPressEscapeKey(self):
        self.Close()
        return True


class GameMasterBanDialog(ui.ScriptWindow):
    def __init__(self):
        ui.ScriptWindow.__init__(self)
        self.pid = 0
        self.playerName = ""
        self.isPerm = False
        self.isInstant = False
        self.confirmDialog = None
        self.pendingCommand = None
        ui.PythonScriptLoader().LoadScriptFile(self, "uiscript/gamemasterbandialog.py")
        self.titleLabel = self.GetChild("TitleName")
        self.durationSlot = self.GetChild("DurationSlot")
        self.durationInput = self.GetChild("DurationInput")
        self.reasonInput = self.GetChild("ReasonInput")
        self.GetChild("TitleBar").SetCloseEvent(ui.__mem_func__(self.Close))
        self.GetChild("BanButton").SAFE_SetEvent(self.__Ban)

        permanent = self.GetChild("PermToggleButton")
        permanent.SetToggleDownEvent(self.__OnPermToggleDown)
        permanent.SetToggleUpEvent(self.__OnPermToggleUp)
        instant = self.GetChild("InstantToggleButton")
        instant.SetToggleDownEvent(self.__OnInstantToggleDown)
        instant.SetToggleUpEvent(self.__OnInstantToggleUp)

    def __del__(self):
        ui.ScriptWindow.__del__(self)

    @ui.WindowDestroy
    def Destroy(self):
        self.Close()
        self.ClearDictionary()

    def __OnPermToggleDown(self):
        self.isPerm = True
        self.durationSlot.Hide()

    def __OnPermToggleUp(self):
        self.isPerm = False
        self.durationSlot.Show()

    def __OnInstantToggleDown(self):
        self.isInstant = True

    def __OnInstantToggleUp(self):
        self.isInstant = False

    def __Ban(self):
        if not constInfo.IS_GAMEMASTER or not self.pid:
            return
        reason = " ".join(self.reasonInput.GetText().split())
        if len(reason.replace(" ", "")) < 3:
            chat.AppendChat(chat.CHAT_TYPE_INFO, uiScriptLocale.GM_BAN_BAD_REASON)
            return

        days = 365
        if not self.isPerm:
            value = self.durationInput.GetText().strip()
            if not value.isdigit() or not (1 <= int(value) <= 364):
                chat.AppendChat(chat.CHAT_TYPE_INFO, uiScriptLocale.GM_BAN_BAD_DAYS)
                return
            days = int(value)

        if self.confirmDialog:
            self.confirmDialog.Close()
        command = "/block_player" if self.isInstant else "/block_pool"
        self.pendingCommand = "%s %d %d %s" % (command, self.pid, days * 86400, reason.replace(" ", "_"))
        label = uiScriptLocale.GM_BAN_CONFIRM_NOW if self.isInstant else uiScriptLocale.GM_BAN_CONFIRM_QUEUE
        self.confirmDialog = Confirm(label % self.playerName, self.__ConfirmBan)

    def __ConfirmBan(self):
        if not self.confirmDialog or not self.confirmDialog.IsShow():
            return
        command = self.pendingCommand
        self.Close()
        if constInfo.IS_GAMEMASTER and command:
            net.SendChatPacket(command)

    def Open(self, name, pid):
        if not constInfo.IS_GAMEMASTER or pid <= 0:
            return
        self.pid = pid
        self.playerName = name
        self.titleLabel.SetText(uiScriptLocale.GM_BAN_TITLE % (name, pid))
        self.SetCenterPosition()
        self.SetTop()
        self.Show()

    def Close(self):
        if self.confirmDialog:
            self.confirmDialog.Close()
            self.confirmDialog = None
        self.pendingCommand = None
        self.pid = 0
        self.Hide()

    def OnPressEscapeKey(self):
        self.Close()
        return True
