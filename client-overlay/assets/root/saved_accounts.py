import weakref

import app
import ui
import uiCommon
import wndMgr


SLOT_KEYS = (app.DIK_F1, app.DIK_F2, app.DIK_F3)
ROW_HEIGHT = 30


def placeChild(child, parent, x, y):
    child.SetParent(parent)
    child.SetPosition(x, y)
    return child


def makeButton(parent, x, y, size, text, tooltip, handler, *args):
    button = placeChild(ui.Button(), parent, x, y)
    visual = "d:/ymir work/ui/public/" + size + "_button_0%d.sub"
    button.SetUpVisual(visual % 1)
    button.SetOverVisual(visual % 2)
    button.SetDownVisual(visual % 3)
    button.SetText(text)
    button.SetToolTipText(tooltip)
    button.SetEvent(ui.__mem_func__(handler), *args)
    return button


class AccountSlot(ui.Window):
    NORMAL = 0xE01B2225
    HOVER = 0xEE2A3437
    BORDER = 0xFF635C50
    GOLD = 0xFFD8BA88
    TEXT = 0xFFE1D6C4
    MUTED = 0xFFAEA497

    def __init__(self, panel, index):
        super().__init__()
        self.panel = weakref.proxy(panel)
        self.index = index
        self.account = None
        self.SetParent(panel)
        self.SetPosition(6, 6 + index * ROW_HEIGHT)
        self.SetSize(238, 27)
        self.border = self._bar(0, 0, 238, 27, self.BORDER)
        self.background = self._bar(1, 1, 236, 25, self.NORMAL)
        self.key = self._text(7, "F%d" % (index + 1), self.GOLD)
        self.name = self._text(36, "", self.TEXT)
        self.saveButton = makeButton(self, 189, 3, "small", "+", panel.labels["save"], panel.Save, index)
        self.deleteButton = makeButton(self, 189, 3, "small", "×", panel.labels["delete"], panel.Delete, index)
        self.saveButton.SetTextColor(self.GOLD)
        self.deleteButton.SetTextColor(self.GOLD)
        self.Show()

    def _bar(self, x, y, width, height, color):
        bar = placeChild(ui.Bar(), self, x, y)
        bar.SetSize(width, height)
        bar.SetColor(color)
        bar.AddFlag("not_pick")
        bar.Show()
        return bar

    def _text(self, x, text, color):
        label = placeChild(ui.TextLine(), self, x, 6)
        label.AddFlag("not_pick")
        label.SetPackedFontColor(color)
        label.SetText(text)
        label.Show()
        return label

    def SetAccount(self, account):
        self.account = account
        self.name.SetText(account or self.panel.labels["empty"])
        self.name.SetPackedFontColor(self.TEXT if account else self.MUTED)
        if account:
            self.saveButton.Hide()
            self.deleteButton.Show()
        else:
            self.deleteButton.Hide()
            self.saveButton.Show()

    def OnMouseOverIn(self):
        self.background.SetColor(self.HOVER)

    def OnMouseOverOut(self):
        self.background.SetColor(self.NORMAL)

    def OnMouseLeftButtonUp(self):
        return self.panel.SignIn(self.index)

    def Destroy(self):
        self.Hide()
        self.saveButton.SetEvent(None)
        self.deleteButton.SetEvent(None)


class SavedAccounts(ui.ThinBoard):
    WIDTH = 250
    HEIGHT = len(SLOT_KEYS) * ROW_HEIGHT + 9

    def __init__(self, loginWindow):
        super().__init__()
        self.loginWindow = weakref.proxy(loginWindow)
        self.SetParent(loginWindow)
        self.SetSize(self.WIDTH, self.HEIGHT)
        turkish = app.GetLocalePath().rstrip("/").split("/")[-1] == "tr"
        self.labels = dict(zip(
            ("title", "empty", "save", "delete", "keyboard", "missing", "saved", "deleted", "saveError",
             "deleteError", "readError", "confirm"),
            ("Kayıtlı Hesaplar", "Boş yuva", "Kaydet", "Sil", "Klavye",
             "Kullanıcı adı ve şifre gir.", "Hesap kaydedildi.", "Hesap silindi.",
             "Hesap kaydedilemedi.", "Hesap silinemedi.", "Kayıt okunamadı.", "Bu hesap kaydı silinsin mi?")
            if turkish else
            ("Saved Accounts", "Empty slot", "Save", "Delete", "Keyboard",
             "Enter username and password.", "Account saved.", "Account deleted.",
             "Could not save the account.", "Could not delete the account.", "Could not load the account.",
             "Delete this saved account?")
        ))
        self.SetWindowName(self.labels["title"])
        self.rows = [AccountSlot(self, index) for index in range(len(SLOT_KEYS))]
        self.question = None

        self.keyboardButton = None
        if loginWindow.virtualKeyboard:
            self.keyboardButton = makeButton(loginWindow, 0, 0, "middle", self.labels["keyboard"],
                                             self.labels["keyboard"], self.ToggleKeyboard)
        self.Refresh()

    def Place(self, loginBoard):
        x, y = loginBoard.GetLocalPosition()
        self.SetPosition((wndMgr.GetScreenWidth() - self.WIDTH) // 2, y + loginBoard.GetHeight() + 10)
        if self.keyboardButton:
            self.keyboardButton.SetPosition(x + loginBoard.GetWidth() + 8, y + loginBoard.GetHeight() - 22)

    def ShowForLogin(self):
        if self.keyboardButton:
            self.loginWindow.virtualKeyboard.Hide()
            self.keyboardButton.Show()
        self.Show()

    def HideForLogin(self):
        self.Hide()
        self._closeQuestion()
        if self.keyboardButton:
            self.keyboardButton.Hide()
            self.loginWindow.virtualKeyboard.Hide()

    def ToggleKeyboard(self):
        keyboard = self.loginWindow.virtualKeyboard
        if keyboard.IsShow():
            keyboard.Hide()
            self.Show()
        else:
            self.Hide()
            keyboard.Show()

    def Refresh(self):
        slots = [None] * len(SLOT_KEYS)
        unassigned = []
        for login, number in sorted(app.ListSavedGameAccounts(True)):
            if 0 < number <= len(slots) and not slots[number - 1]:
                slots[number - 1] = login
            else:
                unassigned.append(login)
        free = (index for index, login in enumerate(slots) if login is None)
        for index, login in zip(free, unassigned):
            slots[index] = login
        for row, name in zip(self.rows, slots):
            row.SetAccount(name)

    def OnAccountKey(self, key):
        if self.IsShow() and key in SLOT_KEYS:
            self.SignIn(SLOT_KEYS.index(key))
            return True
        return False

    def _notify(self, label):
        self.loginWindow.PopupNotifyMessage(self.labels[label])

    def Save(self, index):
        if self.rows[index].account:
            return
        login = self.loginWindow.idEditLine.GetText().strip()
        password = self.loginWindow.pwdEditLine.GetText()
        if not login or not password:
            self._notify("missing")
            return
        if not app.SaveGameAccount(login, password, index + 1):
            self._notify("saveError")
            return
        self.Refresh()
        self._notify("saved")

    def Delete(self, index):
        login = self.rows[index].account
        if not login:
            return
        self._closeQuestion()
        self.question = uiCommon.QuestionDialog()
        self.question.SetText(self.labels["confirm"])
        self.question.SetAcceptEvent(lambda: self._deleteConfirmed(login))
        self.question.SAFE_SetCancelEvent(self._closeQuestion)
        self.question.Open()

    def _closeQuestion(self):
        if self.question:
            self.question.Close()
            self.question = None

    def _deleteConfirmed(self, login):
        self._closeQuestion()
        deleted = app.DeleteSavedGameAccount(login)
        self.Refresh()
        self._notify("deleted" if deleted else "deleteError")

    def SignIn(self, index):
        login = self.rows[index].account
        if not login:
            return False
        try:
            password = app.ReadSavedGamePassword(login)
        except UnicodeError:
            password = None
        if not password:
            self.Refresh()
            self._notify("readError")
            return False
        self.loginWindow.idEditLine.SetText(login)
        self.loginWindow.pwdEditLine.SetText("")
        self.loginWindow.Connect(login, password)
        return True

    def Destroy(self):
        self.HideForLogin()
        if self.keyboardButton:
            self.keyboardButton.SetEvent(None)
        for row in self.rows:
            row.Destroy()
        self.rows.clear()
