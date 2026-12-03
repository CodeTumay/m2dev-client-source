import app
import grp
import item
import net
import ui
import uiCommon


class MarketLens(ui.BoardWithTitleBar):
    PAGE_SIZE = 6
    WIDTH = 652
    HEIGHT = 332
    TEXT = {
        "busy": "Pazarı kullanmak için açık işlem pencerelerini kapatıp tekrar dene.",
        "page": "Bu sayfa açılamadı.",
        "query": "Eşya adı veya #eşya kodu yaz.",
        "gold": "Bu ilan için yeterli Yang yok.",
        "inventory": "Envanterde boş yer yok.",
        "seller_limit": "Satıcının Yang limiti dolu.",
        "stale": "İlan değişti veya satıldı. Listeyi yenileyebilirsin.",
        "mall_full": "Nesne Market Deposu dolu. Yer açıp tekrar dene.",
    }

    def __init__(self):
        super().__init__()
        self.AddFlag("movable")
        self.AddFlag("float")
        self.SetSize(self.WIDTH, self.HEIGHT)
        self.SetCenterPosition()
        self.SetTitleName("Ticaret Camı")
        self.SetCloseEvent(self.Close)
        self.dialog = None
        self.pending = 0
        self.page = 1
        self.total = 0
        self.query = "*"
        self.rows = []

        self._text(23, 40, "Tüm harita ve kanallardaki açık oyuncu pazarları")
        self.inputBox = ui.Bar()
        self.inputBox.SetParent(self)
        self.inputBox.SetPosition(22, 59)
        self.inputBox.SetSize(510, 27)
        self.inputBox.SetColor(grp.GenerateColor(0.05, 0.12, 0.15, 0.96))
        self.inputBox.Show()
        self.queryInput = ui.EditLine()
        self.queryInput.SetParent(self.inputBox)
        self.queryInput.SetPosition(8, 5)
        self.queryInput.SetSize(494, 18)
        self.queryInput.SetMax(48)
        self.queryInput.SetReturnEvent(self.SearchFromInput)
        self.queryInput.SetEscapeEvent(self.Close)
        self.queryInput.Show()
        self.searchButton = self._button(548, 61, "Ara", self.SearchFromInput)
        self.ownerButton = ui.MakeButton(self, 513, 34, "Açık Pazarlarım", "d:/ymir work/ui/public/",
                                         "large_button_01.sub", "large_button_02.sub", "large_button_03.sub")
        self.ownerButton.SetText("Açık Pazarlarım")
        self.ownerButton.SetEvent(lambda: net.SendChatPacket("/offline_manage list"))

        self._text(24, 99, "Eşya")
        self._text(257, 99, "Adet")
        self._text(306, 99, "Toplam Yang")
        self._text(408, 99, "Satıcı")
        self._text(495, 99, "Konum")
        for index in range(self.PAGE_SIZE):
            y = 120 + index * 26
            stripe = ui.Bar()
            stripe.SetParent(self)
            stripe.SetPosition(21, y)
            stripe.SetSize(610, 24)
            stripe.SetColor(grp.GenerateColor(0.22, 0.32, 0.34, 0.37 if index % 2 else 0.18))
            stripe.AddFlag("not_pick")
            stripe.Show()
            fields = [self._text(x, y + 5, "") for x in (24, 257, 306, 408, 495)]
            buy = self._button(564, y + 1, "Al", lambda i=index: self.Confirm(i))
            buy.Hide()
            self.rows.append((stripe, fields, buy, None))
        self.previous = self._button(21, 283, "Önceki", lambda: self.Search(self.query, self.page - 1))
        self.next = self._button(109, 283, "Sonraki", lambda: self.Search(self.query, self.page + 1))
        self.pageLabel = self._text(209, 288, "")
        self.status = self._text(23, 312, "Eşya adını veya #eşya kodunu yaz.")

    def _text(self, x, y, value):
        text = ui.TextLine()
        text.SetParent(self)
        text.SetPosition(x, y)
        text.SetText(value)
        text.AddFlag("not_pick")
        text.Show()
        if not hasattr(self, "labels"):
            self.labels = []
        self.labels.append(text)
        return text

    def _button(self, x, y, title, action):
        button = ui.MakeButton(self, x, y, title, "d:/ymir work/ui/public/",
                               "middle_button_01.sub", "middle_button_02.sub", "middle_button_03.sub")
        button.SetText(title)
        button.SetEvent(action)
        return button

    def Open(self):
        self.Show()
        self.SetTop()
        self.queryInput.SetFocus()
        if not self.pending:
            self.SearchFromInput()

    def Close(self):
        self._closeDialog()
        self.pending = 0
        self.queryInput.KillFocus()
        self.Hide()

    def OnPressEscapeKey(self):
        self.Close()
        return True

    def OnUpdate(self):
        if self.pending and app.GetTime() > self.pending:
            self.pending = 0
            self.status.SetText("Sunucu yanıt vermedi. Tekrar deneyebilirsin.")

    def SearchFromInput(self):
        query = " ".join(self.queryInput.GetText().replace("|", " ").split()) or "*"
        self.Search(query, 1)
        return True

    def Search(self, query, page):
        if self.pending or not 1 <= page <= 25:
            return
        self.query = query
        self.pending = app.GetTime() + 8
        self.status.SetText("Pazarlar aranıyor…")
        net.SendChatPacket("/marketui_query %s | %d" % (query, page))

    def BeginResults(self, page, total):
        self.buffer = []
        self.page = int(page)
        self.total = int(total)

    def AddResult(self, listing, vnum, price, count, seller, channel="1", marketMap="0", canBuy="1"):
        if hasattr(self, "buffer") and len(self.buffer) < self.PAGE_SIZE:
            self.buffer.append((int(listing), int(vnum), int(price), int(count), seller, int(channel), int(marketMap), canBuy=="1"))

    def EndResults(self):
        results = getattr(self, "buffer", [])
        for i, (stripe, fields, buy, _) in enumerate(self.rows):
            entry = results[i] if i < len(results) else None
            if entry:
                _, vnum, price, count, seller, channel, marketMap, canBuy = entry
                item.SelectItem(vnum)
                name = item.GetItemName()
                for field, text in zip(fields, (name[:31], str(count), self._formatYang(price), seller[:12], "CH%d · %d" % (channel, marketMap))):
                    field.SetText(text)
                if canBuy:
                    buy.SetText("Al")
                    buy.Enable()
                else:
                    buy.SetText("Uzak")
                    buy.Disable()
                buy.Show()
            else:
                for field in fields:
                    field.SetText("")
                buy.Hide()
            self.rows[i] = (stripe, fields, buy, entry)
        pages = min(25, max(1, (self.total + self.PAGE_SIZE - 1) // self.PAGE_SIZE))
        self.pageLabel.SetText("Sayfa %d / %d   •   %d ilan" % (self.page, pages, self.total))
        (self.previous.Enable if self.page > 1 else self.previous.Disable)()
        (self.next.Enable if self.page < pages else self.next.Disable)()
        self.status.SetText("Eşleşen ilan yok." if not results else "Uzak ilanlar listelenir. Al düğmesi kullanılabilen ilanlar doğrudan satın alınır.")
        self.pending = 0

    def Confirm(self, index):
        entry = self.rows[index][3]
        if self.dialog and not self.dialog.IsShow():
            self.dialog = None
        if self.pending or self.dialog or not entry or not entry[7]:
            return
        listing, vnum, price, count = entry[:4]
        item.SelectItem(vnum)
        self.dialog = uiCommon.QuestionDialog2()
        self.dialog.SetText1("%d × %s" % (count, item.GetItemName()))
        self.dialog.SetText2("%s Yang ödeyerek al?" % self._formatYang(price))
        self.dialog.SetAcceptEvent(lambda: self.Buy(listing, price, count))
        self.dialog.SetCancelEvent(self._closeDialog)
        self.dialog.Open()

    def Buy(self, listing, price, count):
        self._closeDialog()
        self.pending = app.GetTime() + 8
        self.status.SetText("Satın alma bekleniyor…")
        net.SendChatPacket("/marketui_buy %d %d %d" % (listing, price, count))

    def Bought(self, listing):
        self.pending = 0
        for index, (stripe, fields, buy, entry) in enumerate(self.rows):
            if entry and entry[0] == int(listing):
                fields[1].SetText("")
                fields[2].SetText("Satıldı")
                buy.Hide()
                self.rows[index] = (stripe, fields, buy, None)
                break
        self.status.SetText("Satın alındı. Eşya envanterine geldi.")

    def BoughtMall(self, listing):
        self.Bought(listing)
        self.status.SetText("Satın alındı. Eşya Nesne Market Deposuna geldi.")

    def Notice(self, code):
        self.pending = 0
        self.status.SetText(self.TEXT.get(code, "Pazar işlemi tamamlanamadı."))

    def _closeDialog(self):
        if self.dialog:
            self.dialog.Close()
            self.dialog = None

    @staticmethod
    def _formatYang(value):
        return format(value, ",d").replace(",", ".")
