import app
import item
import net
import ui
import uiCommon
import uiToolTip


ART = "d:/ymir work/ui/game/privatesearch/"
RACES = ("Tüm sınıflar", "Savaşçı", "Ninja", "Sura", "Şaman")
CATEGORIES = ("Tüm eşyalar", "Silah", "Ekipman", "Kostüm", "Kitap", "Yoldaş", "Diğer")
SUBTYPES = {
    0: ("Kılıç", "Hançer", "Yay", "Çift el", "Çan", "Yelpaze"),
    1: ("Zırh", "Kask", "Kalkan", "Bilezik", "Ayakkabı", "Kolye", "Küpe", "Kemer"),
    2: ("Kostüm", "Saç", "Binek", "Kuşak", "Silah görünümü"),
}
LIMITS = (("minLevel",0,255),("maxLevel",255,255),("minRefine",0,255),("maxRefine",255,255),
          ("minYang",0,1999999999),("maxYang",1999999999,1999999999))


def text(parent, x, y, value):
    line = ui.TextLine()
    line.SetParent(parent)
    line.SetPosition(x,y)
    line.SetText(value)
    line.AddFlag("not_pick")
    line.Show()
    return line


def yang(value):
    return format(value, ",d").replace(",", ".")


class Result(ui.ImageBox):
    def __init__(self, parent, index):
        super().__init__()
        self.owner = parent
        self.index = index
        self.SetParent(parent.GetChild("ListBox"))
        self.SetPosition(0, index*56)
        self.LoadImage(ART+"item_0.tga")
        self.checkbox = ui.ImageBox()
        self.checkbox.SetParent(self)
        self.checkbox.SetPosition(9,17)
        self.checkbox.AddFlag("not_pick")
        self.checkbox.Show()
        self.icon = ui.GridSlotWindow()
        self.icon.SetParent(self)
        self.icon.SetPosition(30,9)
        self.icon.ArrangeSlot(0,1,1,32,32,0,0)
        self.icon.SetSelectItemSlotEvent(ui.__mem_func__(self.SelectIcon))
        self.icon.SetOverInItemEvent(ui.__mem_func__(self.HoverIcon))
        self.icon.SetOverOutItemEvent(ui.__mem_func__(self.LeaveIcon))
        self.icon.Show()
        self.fields = tuple(text(self,x,19,"") for x in (73,230,322,448))
        self.pm = ui.MakeButton(self,205,16,"Fısılda",ART,"pm_0.tga","pm_1.tga","pm_1.tga")
        self.pm.SetEvent(ui.__mem_func__(self.Whisper))

    def Draw(self, entry, selected):
        self.icon.ClearSlot(0)
        if not entry:
            self.Hide()
            return
        _,vnum,price,count,seller,_,_,access = entry
        self.LoadImage(ART+("item_1.tga" if selected else "item_0.tga"))
        self.checkbox.LoadImage(ART+("selected.tga" if selected else "not_selected.tga"))
        self.icon.SetItemSlot(0,vnum,0)
        self.icon.RefreshSlot()
        item.SelectItem(vnum)
        for line,value in zip(self.fields,(item.GetItemName()[:25],"Pazarım" if access==2 else seller[:14],str(count),yang(price))):
            line.SetText(value)
        (self.pm.Hide if access==2 else self.pm.Show)()
        self.Show()

    def SelectIcon(self, slot):
        return self.OnMouseLeftButtonUp()

    def HoverIcon(self, slot):
        self.owner.Hover(self.index)

    def LeaveIcon(self):
        self.owner.tooltip.HideToolTip()

    def Whisper(self):
        if self.owner.whisper and self.index<len(self.owner.results):
            self.owner.whisper(self.owner.results[self.index][4])

    def OnMouseLeftButtonUp(self):
        self.owner.Select(self.index)
        return True


class MarketLens(ui.ScriptWindow):
    PAGE_SIZE = 6
    NOTICES = {
        "gold":"Yeterli Yang yok.","stale":"İlan değişti veya satıldı.","mall_full":"Nesne Market Deposu dolu.",
        "busy":"Pazar şu anda kullanılamıyor.","query":"Arama filtrelerini kontrol et.","page":"Sayfa geçersiz.",
    }

    def __init__(self, whisper=None):
        super().__init__()
        ui.PythonScriptLoader().LoadScriptFile(self,"UIScript/AnkaPrivateShopSearch.py")
        self.GetChild("board").SetCloseEvent(ui.__mem_func__(self.Close))
        self.whisper = whisper
        self.tooltip = uiToolTip.ItemToolTip()
        self.status = text(self.GetChild("board_bg"), 210, 391, "")
        self.queryInput = self.GetChild("searchItemName")
        self.queryInput.SetReturnEvent(ui.__mem_func__(self.SearchFromInput))
        self.GetChild("searchBtn").SetEvent(ui.__mem_func__(self.SearchFromInput))
        self.GetChild("searchClearBtn").SetEvent(ui.__mem_func__(self.ClearQuery))
        self.GetChild("buyBtn").SetEvent(ui.__mem_func__(self.Confirm))
        for name,action in (("first_prev_button",lambda: self.Request(1)),("prev_button",lambda: self.Request(self.page-1)),
                            ("next_button",lambda: self.Request(self.page+1)),("last_next_button",lambda: self.Request(self.pages))):
            self.GetChild(name).SetEvent(action)
        self.pagination = [self.GetChild("page%d_button"%i) for i in range(1,6)]
        self.results = []
        self.details = {}
        self.selected = -1
        self.page = self.pages = 1
        self.pending = 0
        self.dialog = None
        self.category = self.subtype = self.race = -1
        self.raceBox = self.Dropdown(21,70,RACES,self.SetRace)
        self.categoryBox = self.Dropdown(21,137,CATEGORIES,self.SetCategory)
        self.subtypeBox = self.Dropdown(21,166,("Tüm alt türler",),self.SetSubtype)
        self.widgets = [Result(self,i) for i in range(self.PAGE_SIZE)]
        self.SetCenterPosition()

    def Dropdown(self,x,y,labels,action):
        box = ui.ComboBox()
        box.SetParent(self.GetChild("board"))
        box.SetPosition(x,y)
        box.SetSize(170,22)
        for index,name in enumerate(labels):
            box.InsertItem(index,name)
        box.SetCurrentItem(labels[0])
        box.SetEvent(lambda index:self.Choose(box,labels,action,index))
        box.Show()
        return box

    def Choose(self,box,labels,action,index):
        box.SetCurrentItem(labels[index])
        action(index)

    def SetRace(self,value):
        self.race=value-1

    def SetCategory(self,value):
        self.category=value-1
        self.subtype=-1
        self.subtypeBox.ClearItem()
        labels=("Tüm alt türler",)+SUBTYPES.get(self.category,())
        for index,label in enumerate(labels):
            self.subtypeBox.InsertItem(index,label)
        self.subtypeBox.SetEvent(lambda index:self.Choose(self.subtypeBox,labels,self.SetSubtype,index))
        self.subtypeBox.SetCurrentItem("Tüm alt türler")

    def SetSubtype(self,value):
        self.subtype=value-1

    def ClearQuery(self):
        self.queryInput.SetText("")
        self.SearchFromInput()

    def Open(self):
        self.Show()
        self.SetTop()
        self.SearchFromInput()

    def Close(self):
        self.Cancel()
        self.tooltip.HideToolTip()
        self.queryInput.KillFocus()
        self.pending=0
        self.Hide()

    def OnPressEscapeKey(self):
        self.Close()
        return True

    def OnUpdate(self):
        if self.pending and app.GetTime()>self.pending:
            self.pending=0
            self.status.SetText("Sunucu yanıt vermedi.")

    def SearchFromInput(self):
        return self.Request(1)

    def Request(self,page):
        if self.pending or not 1<=page<=self.pages:
            return True
        values=[]
        for name,default,limit in LIMITS:
            value=self.GetChild(name).GetText()
            values.append(min(int(value),limit) if value.isascii() and value.isdecimal() else default)
        if any(values[i]>values[i+1] for i in (0,2,4)):
            self.Notice("query")
            return True
        name=" ".join(self.queryInput.GetText().replace("|"," ").split()) or "*"
        filters=(self.category,self.subtype,self.race,*values,0)
        self.pending=app.GetTime()+8
        self.status.SetText("Aranıyor…")
        net.SendChatPacket("/marketui_query %s | %d %s"%(name,page," ".join(map(str,filters))))
        return True

    def BeginResults(self,page,total):
        self.results=[]
        self.details={}
        self.selected=-1
        self.GetChild("buyBtn").SetText("Satın Al")
        self.page=int(page)
        self.pages=max(1,min(25,(int(total)+self.PAGE_SIZE-1)//self.PAGE_SIZE))

    def AddResult(self,listing,vnum,price,count,seller,channel="1",marketMap="0",canBuy="1"):
        if len(self.results)<self.PAGE_SIZE:
            self.results.append((int(listing),int(vnum),int(price),int(count),seller,int(channel),int(marketMap),int(canBuy)))

    def Details(self,listing,encoded):
        values=tuple(map(int,encoded.split(",")))
        if len(values)==17:
            self.details[int(listing)]=(values[:3],tuple(zip(values[3::2],values[4::2])))

    def EndResults(self):
        self.pending=0
        self.Render()
        self.status.SetText("Eşleşen ilan yok." if not self.results else "")
        first=max(1,min(self.page-2,self.pages-4))
        for index,button in enumerate(self.pagination):
            page=first+index
            if page>self.pages:
                button.Hide()
                continue
            button.SetText(str(page))
            button.SetEvent(lambda p=page:self.Request(p))
            button.Show()
            (button.Down if page==self.page else button.SetUp)()

    def Render(self):
        for i,widget in enumerate(self.widgets):
            widget.Draw(self.results[i] if i<len(self.results) else None,self.selected==i)

    def Select(self,index):
        if index<len(self.results):
            self.selected=index
            self.GetChild("buyBtn").SetText("Pazarımı Aç" if self.results[index][7]==2 else "Satın Al")
            self.Render()

    def Hover(self,index):
        if index>=len(self.results):
            return
        listing,vnum,price=self.results[index][:3]
        sockets,attributes=self.details.get(listing,((0,0,0),((0,0),)*7))
        self.tooltip.ClearToolTip()
        self.tooltip.AddItemData(vnum,sockets,attributes)
        self.tooltip.AppendPrice(price)
        self.tooltip.ShowToolTip()

    def Confirm(self):
        if self.pending or self.selected<0 or self.selected>=len(self.results):
            return
        listing,vnum,price,count,_,_,_,buyable=self.results[self.selected]
        if buyable==2:
            net.SendChatPacket("/offline_manage list")
            return
        if not buyable:
            self.status.SetText("Bu ilan uzakta.")
            return
        self.Cancel()
        item.SelectItem(vnum)
        self.dialog=uiCommon.QuestionDialog2()
        self.dialog.SetText1("%d × %s"%(count,item.GetItemName()))
        self.dialog.SetText2("%s Yang karşılığında satın al?"%yang(price))
        self.dialog.SetAcceptEvent(lambda:self.Buy(listing,price,count))
        self.dialog.SetCancelEvent(ui.__mem_func__(self.Cancel))
        self.dialog.Open()

    def Cancel(self):
        if self.dialog:
            self.dialog.Close()
            self.dialog=None

    def Buy(self,listing,price,count):
        self.Cancel()
        self.pending=app.GetTime()+8
        net.SendChatPacket("/marketui_buy %d %d %d"%(listing,price,count))

    def RemoveResult(self,listing,message):
        self.pending=0
        self.results=[entry for entry in self.results if entry[0]!=int(listing)]
        self.selected=-1
        self.Render()
        self.status.SetText(message)

    def Bought(self,listing):
        self.RemoveResult(listing,"Satın alındı. Eşya envanterine geldi.")

    def BoughtMall(self,listing):
        self.RemoveResult(listing,"Satın alındı. Eşya Nesne Market Deposuna geldi.")

    def Notice(self,code):
        self.pending=0
        self.status.SetText(self.NOTICES.get(code,"İşlem tamamlanamadı."))
