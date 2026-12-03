import item
import net
import ui
import uiCommon
import uiToolTip


class MarketWindow(ui.BoardWithTitleBar):
    COLUMNS = 5
    ROWS = 8

    def __init__(self, title, helpText):
        super().__init__()
        self.AddFlag("movable")
        self.AddFlag("float")
        self.SetSize(364, 396)
        self.SetCenterPosition()
        self.SetTitleName(title)
        self.SetCloseEvent(self.Close)
        self.rows = {}
        self.placed = {}
        self.dialog = None
        self.tooltip = uiToolTip.ItemToolTip()
        self.headline = self.Label(18, 38, "")
        self.help = self.Label(18, 325, helpText)
        self.message = self.Label(18, 370, "")
        self.grid = ui.GridSlotWindow()
        self.grid.SetParent(self)
        self.grid.SetPosition(18, 62)
        self.grid.ArrangeSlot(0, self.COLUMNS, self.ROWS, 32, 32, 0, 0)
        self.grid.SetSlotBaseImage("d:/ymir work/ui/public/Slot_Base.sub", 1.0, 1.0, 1.0, 1.0)
        self.grid.SetOverInItemEvent(ui.__mem_func__(self.OverItem))
        self.grid.SetOverOutItemEvent(ui.__mem_func__(self.HideTooltip))
        self.grid.SetSelectItemSlotEvent(ui.__mem_func__(self.SelectItem))
        self.grid.Show()

    def Label(self, x, y, text):
        label = ui.TextLine()
        label.SetParent(self)
        label.SetPosition(x, y)
        label.SetText(text)
        label.AddFlag("not_pick")
        label.Show()
        return label

    def Button(self, x, y, title, event):
        button = ui.MakeButton(self, x, y, title, "d:/ymir work/ui/public/", "large_button_01.sub", "large_button_02.sub", "large_button_03.sub")
        button.SetText(title)
        button.SetEvent(event)
        return button

    def BeginItems(self):
        self.rows.clear()

    def Row(self, listing, vnum, price, count):
        self.rows[int(listing)] = (int(vnum), int(price), int(count), -1, (), ())

    def Details(self, listing, position, details):
        listing = int(listing)
        values = tuple(map(int, details.split(",")))
        if listing in self.rows and len(values) == 17:
            attributes = tuple(zip(values[3::2], values[4::2]))
            self.rows[listing] = self.rows[listing][:3] + (int(position), values[:3], attributes)

    def RenderItems(self):
        self.placed.clear()
        cells = self.COLUMNS * self.ROWS
        for slot in range(cells):
            self.grid.ClearSlot(slot)
        used = set()
        # Preserve the builder's layout. Older stock gets the first empty position.
        for listing, entry in sorted(self.rows.items(), key=lambda pair: pair[1][3] < 0):
            vnum, _, count, pos, _, _ = entry
            item.SelectItem(vnum)
            height = item.GetItemSize()[1]
            candidates = ([pos] if pos >= 0 else []) + list(range(cells))
            for choice in candidates:
                footprint = range(choice, choice + self.COLUMNS * height, self.COLUMNS)
                if height > 0 and footprint[-1] < cells and used.isdisjoint(footprint):
                    used.update(footprint)
                    self.placed[choice] = listing
                    self.grid.SetItemSlot(choice, vnum, count if count > 1 else 0)
                    break
        self.grid.RefreshSlot()

    def OverItem(self, slot):
        listing = self.placed.get(slot)
        if listing is None:
            return
        vnum, price, _, _, sockets, attributes = self.rows[listing]
        self.tooltip.ClearToolTip()
        self.tooltip.AddItemData(vnum, sockets or (0, 0, 0), attributes or ((0, 0),) * 7)
        self.tooltip.AppendPrice(price)
        self.tooltip.ShowToolTip()

    def Confirm(self, message, accept):
        self.CancelDialog()
        self.dialog = uiCommon.QuestionDialog2()
        self.dialog.SetText1(message[0])
        self.dialog.SetText2(message[1])
        self.dialog.SetAcceptEvent(accept)
        self.dialog.SetCancelEvent(ui.__mem_func__(self.CancelDialog))
        self.dialog.Open()

    def CancelDialog(self):
        if self.dialog:
            self.dialog.Close()
            self.dialog = None

    def HideTooltip(self):
        self.tooltip.HideToolTip()

    def Close(self):
        self.HideTooltip()
        self.CancelDialog()
        self.Hide()

    def OnPressEscapeKey(self):
        self.Close()
        return True

    @staticmethod
    def Yang(value):
        return format(value, ",d").replace(",", ".") + " Yang"


class MarketOwner(MarketWindow):
    MESSAGES = {
        "opened": "Pazar üç bayrağın birinci köyünde açıldı.",
        "denied": "Pazar açılamadı. Eşyaları ve yuvaları kontrol et.",
        "has_stock": "Yeni pazar kurmadan önce mevcut eşyaları geri al.",
        "close_first": "Eşyayı geri almadan önce pazarı kapat.",
        "claimed": "Satış geliri Yang bakiyene aktarıldı.",
        "returned": "Eşya Nesne Market Deposuna gönderildi.",
        "mall_full": "Nesne Market Deposunda boş alan yok.",
        "no_yang": "Alınacak gelir yok veya Yang bakiyesi dolu.",
    }

    def __init__(self):
        super().__init__("Pazarlarım", "Eşyanın üzerine gelerek fiyatına bakabilirsin.")
        self.open = False
        self.balance = 0
        self.wallet = self.Label(198, 66, "")
        self.take = self.Button(198, 95, "Yang Al", lambda: self.Send("claim"))
        self.stop = self.Button(198, 125, "Pazarı Kapat", ui.__mem_func__(self.AskClose))
        self.refresh = self.Button(198, 155, "Yenile", lambda: self.Send("list"))
        self.returnHelp = self.Label(18, 345, "Pazar kapalıyken eşyaya tıklayıp geri al.")

    def Begin(self, opened, balance):
        self.BeginItems()
        self.open = opened == "1"
        self.balance = int(balance)

    def End(self):
        self.RenderItems()
        self.headline.SetText("Pazar satışa açık" if self.open else "Pazar kapalı")
        self.wallet.SetText(self.Yang(self.balance))
        (self.stop.Enable if self.open else self.stop.Disable)()
        (self.take.Enable if self.balance else self.take.Disable)()
        self.Show()
        self.SetTop()

    def Notice(self, code):
        self.message.SetText(self.MESSAGES.get(code, "Pazar işlemi tamamlanamadı."))
        if not self.IsShow():
            import chat
            chat.AppendChat(chat.CHAT_TYPE_INFO, self.messageText(code))

    def messageText(self, code):
        return self.MESSAGES.get(code, "Pazar işlemi tamamlanamadı.")

    def AskClose(self):
        if self.open:
            self.Confirm(("Pazar üç köyde de kapatılsın mı?", "Biriken Yang'ı daha sonra alabilirsin."), lambda: self.Send("close"))

    def SelectItem(self, slot):
        listing = self.placed.get(slot)
        if self.open or listing is None:
            return
        item.SelectItem(self.rows[listing][0])
        self.Confirm((item.GetItemName()[:30], "Nesne Market Deposuna geri al?"), lambda: self.Send("return %d" % listing))

    def Send(self, action):
        self.CancelDialog()
        net.SendChatPacket("/offline_manage " + action)


class VillageMarket(MarketWindow):
    NOTICES = {
        "distance": "Pazara yaklaş ve tekrar dene.",
        "closed": "Bu pazar kapandı.",
        "stale": "İlan satılmış veya kaldırılmış.",
        "gold": "Yeterli Yang yok.",
        "mall_full": "Nesne Market Deposunda boş alan yok.",
    }

    def __init__(self):
        super().__init__("Çevrimdışı Pazar", "Fiyatı görmek için eşyanın üzerine gel.")
        self.vid = 0
        self.canBuy = False
        self.refresh = self.Button(198, 62, "Yenile", ui.__mem_func__(self.Refresh))
        self.howToBuy = self.Label(18, 345, "Satın almak için eşyaya tıkla.")

    def Begin(self, vid, canBuy, title):
        self.BeginItems()
        self.vid = int(vid)
        self.canBuy = canBuy == "1"
        self.headline.SetText(bytes.fromhex(title).decode("utf-8", "replace"))
        self.howToBuy.SetText("Satın almak için eşyaya tıkla." if self.canBuy else "Bu pazar senin hesabına ait.")

    def End(self):
        self.RenderItems()
        self.Show()
        self.SetTop()

    def Refresh(self):
        if self.vid:
            net.SendOnClickPacket(self.vid)

    def SelectItem(self, slot):
        listing = self.placed.get(slot)
        if not self.canBuy or listing is None:
            return
        vnum, price, count, _, _, _ = self.rows[listing]
        item.SelectItem(vnum)
        self.Confirm((item.GetItemName()[:30], "%s karşılığında satın al?" % self.Yang(price)), lambda: self.Buy(listing, price, count))

    def Buy(self, listing, price, count):
        self.CancelDialog()
        net.SendChatPacket("/village_buy %d %d %d %d" % (self.vid, listing, price, count))

    def Bought(self, listing):
        self.rows.pop(int(listing), None)
        self.HideTooltip()
        self.RenderItems()
        self.message.SetText("Eşya Nesne Market Deposuna gönderildi.")

    def Notice(self, code):
        message = self.NOTICES.get(code, "Pazar işlemi tamamlanamadı.")
        if code == "closed":
            self.rows.clear()
            self.HideTooltip()
            self.RenderItems()
        if self.IsShow():
            self.message.SetText(message)
        else:
            import chat
            chat.AppendChat(chat.CHAT_TYPE_INFO, message)
