import weakref

import app
import ui
import uiCommon
import wndMgr


SLOT_KEYS = (app.DIK_F1, app.DIK_F2, app.DIK_F3, app.DIK_F4, app.DIK_F5, app.DIK_F6)
ROW_HEIGHT = 30
VISIBLE_ROWS = 5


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
    NORMAL = 0xE3221A15
    HOVER = 0xEE3A2B1C

    def __init__(self, panel, index):
        super().__init__()
        self.panel = weakref.proxy(panel)
        self.index = index
        self.account = None
        self.SetParent(panel)
        self.SetSize(238, 27)
        self.border = self._bar(0, 0, 238, 27, 0xFF766040)
        self.background = self._bar(1, 1, 236, 25, self.NORMAL)
        if index < len(SLOT_KEYS):
            self.key = self._text(7, "F%d" % (index + 1), 0xFFE6C792)
        self.name = self._text(36, "", 0xFFEBDBC0)
        self.saveButton = makeButton(self, 189, 3, "small", "+", panel.labels["save"], panel.Save, index)
        self.deleteButton = makeButton(self, 189, 3, "small", "×", panel.labels["delete"], panel.Delete, index)
        self.saveButton.SetTextColor(0xFFBBDF9B)
        self.deleteButton.SetTextColor(0xFFF3AE9A)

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
        self.name.SetPackedFontColor(0xFFEBDBC0 if account else 0xFFB49A75)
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
    WIDTH = 274
    HEIGHT = VISIBLE_ROWS * ROW_HEIGHT + 12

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
        self.rows = []
        self.offset = 0
        self.question = None
        self.scroll = placeChild(ui.ThinScrollBar(), self, 251, 6)
        self.scroll.SetScrollBarSize(VISIBLE_ROWS * ROW_HEIGHT)
        self.scroll.SetScrollEvent(ui.__mem_func__(self._scrollChanged))
        self.scroll.Show()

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
            if number and not slots[number - 1]:
                slots[number - 1] = login
            else:
                unassigned.append(login)
        for login in unassigned:
            if None in slots:
                slots[slots.index(None)] = login
            else:
                slots.append(login)
        while len(self.rows) < len(slots):
            self.rows.append(AccountSlot(self, len(self.rows)))
        while len(self.rows) > len(slots):
            self.rows.pop().Destroy()
        for row, name in zip(self.rows, slots):
            row.SetAccount(name)
        self.scroll.SetMiddleBarSize(VISIBLE_ROWS / len(self.rows))
        self.scroll.SetScrollStep(1.0 / (len(self.rows) - VISIBLE_ROWS))
        self.scroll.SetPos(self.scroll.GetPos())

    def _scrollChanged(self):
        self.offset = round(self.scroll.GetPos() * (len(self.rows) - VISIBLE_ROWS))
        for index, row in enumerate(self.rows):
            if self.offset <= index < self.offset + VISIBLE_ROWS:
                row.SetPosition(6, 6 + (index - self.offset) * ROW_HEIGHT)
                row.Show()
            else:
                row.Hide()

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
        self.scroll.Destroy()
        if self.keyboardButton:
            self.keyboardButton.SetEvent(None)
        for row in self.rows:
            row.Destroy()
        self.rows.clear()
