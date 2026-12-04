import weakref

import app
import ui
import wndMgr


class AccountRow(ui.ListBoxEx.Item):
    def __init__(self, name):
        super().__init__()
        self.name = name
        self.text = ui.TextLine()
        self.text.SetParent(self)
        self.text.AddFlag("not_pick")
        self.text.SetPosition(5, 1)
        self.text.SetText(name)
        self.text.Show()


class SavedAccounts(ui.ThinBoard):
    WIDTH = 238
    HEIGHT = 166

    def __init__(self, loginWindow):
        super().__init__()
        self.loginWindow = weakref.proxy(loginWindow)
        self.SetParent(loginWindow)
        self.SetSize(self.WIDTH, self.HEIGHT)
        turkish = app.GetLocalePath().rstrip("/").split("/")[-1] == "tr"
        self.labels = (
            ("Kayıtlı Hesaplar", "Kaydet", "Sil", "Giriş Yap", "Kullanıcı adı ve şifre gir.",
             "Hesap kaydedildi.", "Hesap silindi.", "Hesap kaydedilemedi.",
             "Hesap silinemedi.", "Kayıt okunamadı.")
            if turkish else
            ("Saved Accounts", "Save", "Delete", "Sign In", "Enter username and password.",
             "Account saved.", "Account deleted.", "Could not save the account.",
             "Could not delete the account.", "Could not load the account.")
        )
        self.title = self._label(self.labels[0], 12, 7)
        self.title.SetPackedFontColor(0xFFE7CC91)
        self.status = self._label("", 12, 146)
        self.accounts = ui.ListBoxEx()
        self.accounts.SetParent(self)
        self.accounts.SetPosition(13, 26)
        self.accounts.SetViewItemCount(5)
        self.accounts.SetItemStep(17)
        self.accounts.SetItemSize(188, 17)
        self.accounts.SetSelectEvent(ui.__mem_func__(self._onSelect))
        self.accounts.Show()
        self.scroll = ui.ScrollBar()
        self.scroll.SetParent(self)
        self.scroll.SetPosition(211, 25)
        self.scroll.SetScrollBarSize(87)
        self.accounts.SetScrollBar(self.scroll)
        self.saveButton = self._button(self.labels[1], 12, self.Save)
        self.deleteButton = self._button(self.labels[2], 87, self.Delete)
        self.loginButton = self._button(self.labels[3], 162, self.SignIn)
        self.Refresh()

    def _label(self, text, x, y):
        label = ui.TextLine()
        label.SetParent(self)
        label.SetPosition(x, y)
        label.SetText(text)
        label.AddFlag("not_pick")
        label.Show()
        return label

    def _button(self, text, x, action):
        button = ui.Button()
        button.SetParent(self)
        button.SetPosition(x, 118)
        resource = "d:/ymir work/ui/public/middle_button_0%d.sub"
        button.SetUpVisual(resource % 1)
        button.SetOverVisual(resource % 2)
        button.SetDownVisual(resource % 3)
        button.SetText(text)
        button.SetEvent(ui.__mem_func__(action))
        button.Show()
        return button

    def Place(self, loginBoard):
        x, y = loginBoard.GetLocalPosition()
        right = x + loginBoard.GetWidth() + 12
        keyboard = self.loginWindow.virtualKeyboard
        if keyboard:
            _, keyboardTop = keyboard.GetLocalPosition()
            keyboardLimit = keyboardTop - self.HEIGHT - 8
        if right + self.WIDTH <= wndMgr.GetScreenWidth():
            self.SetPosition(right, max(0, min(y, keyboardLimit)) if keyboard else y)
        else:
            top = max(0, y - self.HEIGHT - 42) if keyboard else y + loginBoard.GetHeight() + 8
            self.SetPosition((wndMgr.GetScreenWidth() - self.WIDTH) // 2, top)

    def _onSelect(self, row):
        if row:
            self.deleteButton.Enable()
            self.loginButton.Enable()
        else:
            self.deleteButton.Disable()
            self.loginButton.Disable()

    def Refresh(self, selected=None):
        self.accounts.RemoveAllItems()
        names = sorted(set(app.ListSavedGameAccounts()), key=str.casefold)
        for name in names:
            self.accounts.AppendItem(AccountRow(name))
        if len(names) > 5:
            self.scroll.Show()
        else:
            self.scroll.Hide()
        if selected in names:
            index = names.index(selected)
            self.accounts.SelectIndex(index)
            if index >= 5:
                self.scroll.SetPos(min(index, len(names) - 5) / (len(names) - 5))
        self._onSelect(self.accounts.GetSelectedItem())

    def Save(self):
        login = self.loginWindow.idEditLine.GetText().strip()
        password = self.loginWindow.pwdEditLine.GetText()
        if not login or not password:
            self.status.SetText(self.labels[4])
        elif app.SaveGameAccount(login, password):
            self.Refresh(login.lower())
            self.status.SetText(self.labels[5])
        else:
            self.status.SetText(self.labels[7])

    def Delete(self):
        row = self.accounts.GetSelectedItem()
        if not row:
            return
        deleted = app.DeleteSavedGameAccount(row.name)
        self.Refresh()
        self.status.SetText(self.labels[6 if deleted else 8])

    def SignIn(self):
        row = self.accounts.GetSelectedItem()
        if not row:
            return
        try:
            password = app.ReadSavedGamePassword(row.name)
        except UnicodeError:
            password = None
        if not password:
            self.Refresh()
            self.status.SetText(self.labels[9])
            return
        self.loginWindow.idEditLine.SetText(row.name)
        self.loginWindow.pwdEditLine.SetText("")
        self.loginWindow.Connect(row.name, password)

    def Destroy(self):
        self.Hide()
        self.accounts.RemoveAllItems()
        for button in (self.saveButton, self.deleteButton, self.loginButton):
            button.SetEvent(None)
