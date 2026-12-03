import app
import chat
import item
import mouseModule
import net
import player
import shop
import ui
import uiCommon
import uiToolTip

from anka_lens import text, yang


ART="d:/ymir work/ui/game/offlineshop/"
MARKET_NOTICES={
    "shop_busy":"Pazar açmak için açık işlem pencerelerini kapat.",
    "no_items":"Pazara en az bir eşya ekle.",
    "bad_title":"Geçerli bir pazar adı yaz.",
    "bad_price":"Fiyat 1 ile 1.999.999.999 Yang arasında olmalı.",
    "item_location":"Eşyayı envanterine alıp tekrar seç.",
    "item_restricted":"Eşya takılı, kilitli veya satışa kapalı. Envanterindeki bir eşyayı seç.",
    "no_slot":"Bu eşyanın sığacağı boş pazar yuvası yok.",
    "retry_open":"Pazar kaydedilemedi. Eşyalar envanterinde. Tekrar deneyebilirsin.",
    "has_stock":"Zaten bir pazarın var. Mini haritanın solundaki Pazarlarım’dan yönet.",
    "inventory_full":"Envanterinde yer yok. Eşya pazarında duruyor.",
    "returned_inventory":"Eşya envanterine geri verildi.",
}


class ShopWindow(ui.ScriptWindow):
    def __init__(self, layout):
        super().__init__()
        ui.PythonScriptLoader().LoadScriptFile(self,"UIScript/"+layout+".py")
        self.GetChild("Board").SetCloseEvent(ui.__mem_func__(self.Close))
        self.tooltip=uiToolTip.ItemToolTip()
        self.dialog=None
        self.rows={}
        self.placed={}
        self.grids=[self.GetChild("ItemSlot"),self.GetChild("ItemSlot2")]
        self.stallPreview=ui.ImageBox()
        self.stallPreview.SetParent(self.GetChild("RenderTarget"))
        self.stallPreview.SetPosition(36,44)
        self.stallPreview.AddFlag("not_pick")
        self.SetPreview(0)
        for page,grid in enumerate(self.grids):
            grid.SetSelectItemSlotEvent(lambda slot,p=page:self.Select(slot+p*40))
            grid.SetUnselectItemSlotEvent(lambda slot,p=page:self.Unselect(slot+p*40))
            grid.SetSelectEmptySlotEvent(lambda slot,p=page:self.Empty(slot+p*40))
            grid.SetOverInItemEvent(lambda slot,p=page:self.Tooltip(slot+p*40))
            grid.SetOverOutItemEvent(ui.__mem_func__(self.HideTooltip))
        self.status=text(self,20,379,"")
        self.SetCenterPosition()

    def SetPreview(self,design):
        self.stallPreview.LoadImage(ART+"stall_preview_%d.tga"%(1 if int(design)==1 else 0))
        self.stallPreview.Show()

    def Clear(self):
        self.rows.clear()

    def Row(self,listing,vnum,price,count):
        self.rows[int(listing)]=(int(vnum),int(price),int(count),-1,(),())

    def Details(self,listing,position,encoded):
        listing=int(listing)
        values=tuple(map(int,encoded.split(",")))
        if listing in self.rows and len(values)==17:
            self.rows[listing]=self.rows[listing][:3]+(int(position),values[:3],tuple(zip(values[3::2],values[4::2])))

    def Render(self):
        self.placed.clear()
        used=set()
        for grid in self.grids:
            for index in range(40):
                grid.ClearSlot(index)
        for listing,data in sorted(self.rows.items(),key=lambda entry:entry[1][3]<0):
            vnum,_,count,position,_,_=data
            item.SelectItem(vnum)
            height=item.GetItemSize()[1]
            if not height:
                continue
            for pos in ([position] if 0<=position<80 else [])+list(range(80)):
                footprint=range(pos,pos+5*height,5)
                if footprint[-1]//40==pos//40 and used.isdisjoint(footprint):
                    used.update(footprint)
                    self.placed[pos]=listing
                    self.grids[pos//40].SetItemSlot(pos%40,vnum,count if count>1 else 0)
                    break
        for grid in self.grids:
            grid.RefreshSlot()

    def End(self):
        self.Render()
        self.Show()
        self.SetTop()

    def Tooltip(self,pos):
        listing=self.placed.get(pos)
        if listing is None:
            return
        vnum,price,_,_,sockets,affixes=self.rows[listing]
        self.tooltip.ClearToolTip()
        self.tooltip.AddItemData(vnum,sockets or (0,0,0),affixes or ((0,0),)*7)
        self.tooltip.AppendPrice(price)
        self.tooltip.ShowToolTip()

    def HideTooltip(self):
        self.tooltip.HideToolTip()

    def Confirm(self,title,message,action):
        self.CancelDialog()
        self.dialog=uiCommon.QuestionDialog2()
        self.dialog.SetText1(title)
        self.dialog.SetText2(message)
        self.dialog.SetAcceptEvent(action)
        self.dialog.SetCancelEvent(ui.__mem_func__(self.CancelDialog))
        self.dialog.Open()

    def PriceDialog(self,default,action):
        self.CancelDialog()
        self.dialog=uiCommon.MoneyInputDialog()
        self.dialog.SetTitle("Satış fiyatı")
        self.dialog.SetAcceptEvent(lambda:self.AcceptPrice(action))
        self.dialog.SetCancelEvent(ui.__mem_func__(self.CancelDialog))
        self.dialog.Open()
        if default:
            self.dialog.SetValue(default)

    def AcceptPrice(self,action):
        value=self.dialog.GetText()
        if value.isascii() and value.isdecimal() and 0<int(value)<2000000000:
            self.CancelDialog()
            action(int(value))
        return True

    def CancelDialog(self):
        if self.dialog:
            self.dialog.Close()
            self.dialog=None

    def Close(self):
        self.HideTooltip()
        self.CancelDialog()
        self.Hide()

    def OnPressEscapeKey(self):
        self.Close()
        return True

    def Select(self,pos):
        pass

    def Unselect(self,pos):
        self.Select(pos)

    def Empty(self,pos):
        pass

    def DraggedInventory(self):
        mouse=mouseModule.mouseController
        if not mouse.isAttached() or mouse.GetAttachedType()!=player.SLOT_TYPE_INVENTORY:
            return None
        slot=mouse.GetAttachedSlotNumber()
        mouse.DeattachObject()
        return slot

    def FindPlacement(self,preferred,vnum,ignore=None):
        item.SelectItem(vnum)
        height=item.GetItemSize()[1]
        if not height:
            return None
        used=set()
        for position,listing in self.placed.items():
            if listing==ignore:
                continue
            item.SelectItem(self.rows[listing][0])
            used.update(range(position,position+5*item.GetItemSize()[1],5))
        first=0 if preferred<40 else 40
        second=40-first
        for position in [preferred]+list(range(first,first+40))+list(range(second,second+40)):
            footprint=range(position,position+5*height,5)
            if footprint[-1]//40==position//40 and used.isdisjoint(footprint):
                return position
        return None

    def DraggedListing(self,pos,ignore=None):
        cell=self.DraggedInventory()
        if cell is None:
            return None
        vnum=player.GetItemIndex(player.INVENTORY,cell)
        if not vnum:
            return None
        item.SelectItem(vnum)
        if item.IsAntiFlag(item.ANTIFLAG_GIVE) or item.IsAntiFlag(item.ANTIFLAG_MYSHOP):
            self.status.SetText(MARKET_NOTICES["item_restricted"])
            return None
        fit=self.FindPlacement(pos,vnum,ignore)
        if fit is None:
            self.status.SetText(MARKET_NOTICES["no_slot"])
            return None
        if fit!=pos:
            self.status.SetText("Eşya sığabileceği ilk boş yuvaya yerleştirilecek.")
        return fit,cell


class MarketOwner(ShopWindow):
    NOTICES={"opened":"Pazar açıldı.","added":"Eşya pazara eklendi.","denied":"Eşyayı, yuvayı ve fiyatı kontrol et.",
             "has_stock":"Kalan eşyalar için mevcut pazarı aç.","claimed":"Yang bakiyene aktarıldı.","returned":"Eşya Nesne Market Deposuna gönderildi.",
             "mall_full":"Nesne Market Deposunda yer yok.","no_yang":"Alınacak Yang yok veya bakiye dolu.",
             "extended":"Pazar 12 saat uzatıldı.","extend_denied":"Süre sınırını ve Yang bakiyeni kontrol et.","history_cleared":"Satış geçmişi temizlendi."}

    def __init__(self):
        super().__init__("AnkaOfflineShopPanel")
        self.open=False
        self.balance=0
        self.deadline=0
        self.design=0
        self.history=False
        self.historyPage=self.historyPages=1
        self.historyRows=[]
        self.GetChild("LogsWindow").Hide()
        self.GetChild("MoneyInput").SetEvent(lambda:self.Send("claim"))
        self.GetChild("RefreshTitle").SetEvent(ui.__mem_func__(self.Rename))
        self.GetChild("RefillButton").SetEvent(ui.__mem_func__(self.Extend))
        self.GetChild("FirstButton").SetEvent(ui.__mem_func__(self.FirstAction))
        self.GetChild("SecondButton").SetEvent(ui.__mem_func__(self.ToggleHistory))
        for name, event in (("ShopBackButton",self.ChangeDesign),("ShopNextButton",self.ChangeDesign),
                            ("TitleBackButton",self.Rename),("TitleNextButton",self.Rename)):
            self.GetChild(name).SetEvent(ui.__mem_func__(event))
        self.historyPrevious=ui.MakeButton(self,240,350,"Önceki",ART,"prev_norm.tga","prev_hover.tga","prev_down.tga")
        self.historyNext=ui.MakeButton(self,290,350,"Sonraki",ART,"next_norm.tga","next_hover.tga","next_down.tga")
        self.historyPrevious.SetEvent(lambda:self.OpenHistory(self.historyPage-1))
        self.historyNext.SetEvent(lambda:self.OpenHistory(self.historyPage+1))
        self.historyPrevious.Hide()
        self.historyNext.Hide()

    def Begin(self,opened,balance):
        self.Clear()
        self.open=opened=="1"
        self.balance=int(balance)

    def Meta(self,remaining,title,design,views):
        self.deadline=app.GetTime()+int(remaining)
        self.GetChild("NameLine").SetText(bytes.fromhex(title).decode("utf-8","replace"))
        self.design=int(design)
        self.SetPreview(self.design)
        self.GetChild("Views").SetText(views)

    def End(self):
        self.GetChild("Money").SetText(yang(self.balance))
        (self.GetChild("RefillButton").Enable if self.open else self.GetChild("RefillButton").Disable)()
        super().End()

    def OnUpdate(self):
        seconds=max(0,int(self.deadline-app.GetTime())) if self.open else 0
        self.GetChild("Time").SetText("%d:%02d:%02d"%(seconds//3600,seconds//60%60,seconds%60))

    def Notice(self,code):
        message=MARKET_NOTICES.get(code,self.NOTICES.get(code,"Pazar işlemi tamamlanamadı."))
        self.status.SetText(message)
        if not self.IsShow():
            chat.AppendChat(chat.CHAT_TYPE_INFO,message)

    def Send(self,action):
        self.CancelDialog()
        net.SendChatPacket("/offline_manage "+action)

    def Rename(self):
        name=self.GetChild("NameLine").GetText().strip().encode("utf-8")[:27].decode("utf-8","ignore")
        if name:
            self.Send("rename "+name)

    def Extend(self):
        if self.open:
            self.Confirm("Pazar süresini 12 saat uzat","20.000.000 Yang ödensin mi?",lambda:self.Send("extend"))

    def ChangeDesign(self):
        if self.open:
            self.Send("design %d"%(1-self.design))

    def Empty(self,pos):
        if not self.open:
            return
        listing=self.DraggedListing(pos)
        if listing is not None:
            fit,cell=listing
            self.PriceDialog(0,lambda price:self.Send("add %d %d %d"%(fit,cell,price)))

    def Select(self,pos):
        if mouseModule.mouseController.isAttached():
            self.Empty(pos)
            return
        listing=self.placed.get(pos)
        if listing is not None:
            if self.open:
                self.PriceDialog(self.rows[listing][1],lambda price:self.Send("price %d %d"%(listing,price)))
            else:
                self.Unselect(pos)

    def Unselect(self,pos):
        listing=self.placed.get(pos)
        if listing is not None:
            self.Confirm("Eşyayı pazardan al","Envanterine geri alınsın mı?",lambda:self.Send("return %d"%listing))

    def FirstAction(self):
        if self.history:
            self.Confirm("Satış geçmişi temizlensin mi?","Bu işlem satış bakiyeni etkilemez.",self.ClearHistory)
        elif self.open:
            self.Confirm("Pazar kapatılsın mı?","Tezgâh üç köyde de kapanır.",lambda:self.Send("close"))

    def ShowHistory(self,state):
        self.history=state
        for child in ("MainWindow","NameInput","MoneyInput"):
            widget=self.GetChild(child)
            (widget.Hide if state else widget.Show)()
        for widget in (self.GetChild("LogsWindow"),self.historyPrevious,self.historyNext):
            (widget.Show if state else widget.Hide)()
        first=self.GetChild("FirstButton")
        second=self.GetChild("SecondButton")
        prefix="remove_history_button" if state else "close_button"
        for button, art in ((first,prefix),(second,"history_button")):
            button.SetUpVisual(ART+art+"_norm.tga")
            button.SetOverVisual(ART+art+"_hover.tga")
            button.SetDownVisual(ART+art+"_down.tga")

    def ClearHistory(self):
        self.Send("history_clear")
        self.ShowHistory(False)

    def ToggleHistory(self):
        if self.history:
            self.ShowHistory(False)
        else:
            self.OpenHistory(1)

    def OpenHistory(self,page):
        if 1<=page<=self.historyPages:
            self.Send("history %d"%page)

    def HistoryBegin(self,page,total):
        self.historyPage=int(page)
        self.historyPages=max(1,min(25,(int(total)+6)//7))
        self.historyRows=[]

    def HistoryRow(self,vnum,count,price,stamp,buyer):
        import time
        box=ui.ImageBox()
        box.SetParent(self.GetChild("ListBox"))
        box.SetPosition(0,len(self.historyRows)*36)
        box.LoadImage(ART+"logs_table.tga")
        box.Show()
        if int(vnum):
            item.SelectItem(int(vnum))
        values=(item.GetItemName()[:24] if int(vnum) else "Eski satış",count,yang(int(price)),
                bytes.fromhex(buyer).decode("utf-8","replace"),time.strftime("%d.%m %H:%M",time.localtime(int(stamp))))
        self.historyRows.append((box,[text(box,x,10,label) for x,label in zip((12,166,217,335,445),values)]))

    def HistoryEnd(self):
        self.ShowHistory(True)


class VillageMarket(ShopWindow):
    NOTICES={"distance":"Pazara yaklaş.","closed":"Pazar kapandı.","stale":"İlan değişti veya satıldı.","gold":"Yeterli Yang yok.","mall_full":"Nesne Market Deposu dolu."}

    def __init__(self):
        super().__init__("AnkaOfflineShopDialog")
        self.vid=0
        self.canBuy=False

    def Begin(self,vid,canBuy,title):
        self.CancelDialog()
        self.Clear()
        self.vid=int(vid)
        self.canBuy=canBuy=="1"
        self.GetChild("Board").SetTitleName(bytes.fromhex(title).decode("utf-8","replace"))

    def Meta(self,views,design):
        self.GetChild("Views").SetText(views)
        self.SetPreview(design)

    def Select(self,pos):
        listing=self.placed.get(pos)
        if self.canBuy and listing is not None:
            vnum,price,count,_,_,_=self.rows[listing]
            item.SelectItem(vnum)
            self.Confirm(item.GetItemName()[:30],"%s Yang karşılığında satın al?"%yang(price),lambda:self.Buy(listing,price,count))

    def Buy(self,listing,price,count):
        self.CancelDialog()
        net.SendChatPacket("/village_buy %d %d %d %d"%(self.vid,listing,price,count))

    def Bought(self,listing):
        self.rows.pop(int(listing),None)
        self.HideTooltip()
        self.Render()
        self.status.SetText("Eşya Nesne Market Deposuna gönderildi.")

    def Notice(self,code):
        message=self.NOTICES.get(code,"Pazar işlemi tamamlanamadı.")
        if code=="closed":
            self.Close()
        if self.IsShow():
            self.status.SetText(message)
        else:
            chat.AppendChat(chat.CHAT_TYPE_INFO,message)


class PrivateShopBuilder(ShopWindow):
    def __init__(self):
        super().__init__("AnkaOfflineShopBuilder")
        self.title=""
        self.stock={}
        self.pending=0
        self.selectedDesign=0
        self.inventoryTooltip=None
        self.GetChild("FirstButton").SetEvent(ui.__mem_func__(self.AskOpen))
        self.GetChild("SecondButton").SetEvent(ui.__mem_func__(self.Close))
        for name in ("shop_back_btn","shop_next_btn"):
            self.GetChild(name).SetEvent(ui.__mem_func__(self.SwitchDesign))
        for name in ("title_back_btn","title_next_btn"):
            self.GetChild(name).SetEvent(ui.__mem_func__(self.FocusTitle))

    def SwitchDesign(self):
        if not self.pending:
            self.selectedDesign=1-self.selectedDesign
            self.SetPreview(self.selectedDesign)

    def FocusTitle(self):
        self.GetChild("NameLine").SetFocus()

    def Open(self,title):
        import uiPrivateShopBuilder
        uiPrivateShopBuilder.g_isBuildingPrivateShop=True
        self.title=title
        self.pending=0
        self.status.SetText("")
        self.stock.clear()
        self.Clear()
        shop.ClearPrivateShopStock()
        self.GetChild("NameLine").SetText(title)
        self.End()

    def Close(self):
        import uiPrivateShopBuilder
        uiPrivateShopBuilder.g_isBuildingPrivateShop=False
        shop.ClearPrivateShopStock()
        self.stock.clear()
        self.pending=0
        super().Close()

    def Destroy(self):
        self.Close()
        self.ClearDictionary()

    def SetItemToolTip(self,tooltip):
        self.inventoryTooltip=tooltip

    def Refresh(self):
        if self.IsShow():
            self.Render()

    def Empty(self,pos):
        if self.pending:
            return
        mouse=mouseModule.mouseController
        existing=next((slot for slot,cell in self.stock.items() if mouse.isAttached() and mouse.GetAttachedSlotNumber()==cell),None)
        listing=self.DraggedListing(pos,existing)
        if listing is not None:
            fit,cell=listing
            self.PriceDialog(0,lambda price:self.Add(fit,cell,price))

    def Add(self,pos,cell,price):
        vnum=player.GetItemIndex(player.INVENTORY,cell)
        count=player.GetItemCount(player.INVENTORY,cell)
        if not vnum or not count:
            return
        existing=next((slot for slot,source in self.stock.items() if source==cell),None)
        fit=self.FindPlacement(pos,vnum,existing)
        if fit is None:
            self.status.SetText(MARKET_NOTICES["no_slot"])
            return
        pos=fit
        for other,existing in list(self.stock.items()):
            if existing==cell or other==pos:
                self.Remove(other)
        shop.AddPrivateShopItemStock(player.INVENTORY,cell,pos,price)
        self.stock[pos]=cell
        self.rows[pos]=(vnum,price,count,pos,(),())
        self.Render()

    def Remove(self,pos):
        if pos in self.stock:
            shop.DelPrivateShopItemStock(player.INVENTORY,self.stock.pop(pos))
            self.rows.pop(pos,None)

    def Select(self,pos):
        if self.pending:
            return
        if mouseModule.mouseController.isAttached():
            self.Empty(pos)
            return
        listing=self.placed.get(pos)
        if listing is not None:
            self.Remove(listing)
            self.Render()

    def Tooltip(self,pos):
        listing=self.placed.get(pos)
        if listing is not None and self.inventoryTooltip:
            self.inventoryTooltip.SetPrivateShopBuilderItem(player.INVENTORY,self.stock[listing],listing)

    def HideTooltip(self):
        super().HideTooltip()
        if self.inventoryTooltip:
            self.inventoryTooltip.HideToolTip()

    def AskOpen(self):
        if self.stock and not self.pending:
            self.Confirm("Çevrimdışı pazarı aç","Tezgâh üç bayrağın birinci köyüne kurulur.",self.OpenShop)

    def OpenShop(self):
        title=self.GetChild("NameLine").GetText().strip().encode("utf-8")[:27].decode("utf-8","ignore")
        self.CancelDialog()
        if title and self.stock and not self.pending:
            self.pending=app.GetTime()+8
            self.status.SetText("Pazar kuruluyor…")
            shop.BuildPrivateShop("[OFF]"+title)
        elif not title:
            self.status.SetText(MARKET_NOTICES["bad_title"])

    def HandleOpenNotice(self,notice):
        if not self.pending:
            return False
        self.pending=0
        if notice=="opened":
            self.Close()
            net.SendChatPacket("/offline_manage design %d"%self.selectedDesign)
            return False
        self.status.SetText(MARKET_NOTICES.get(notice,"Pazar açılamadı. Eşyalarını kontrol et."))
        return True

    def OnUpdate(self):
        if self.pending and app.GetTime()>self.pending:
            self.pending=0
            self.status.SetText("Sunucu yanıtı gecikti. Pazarlarım ekranını kontrol et.")
