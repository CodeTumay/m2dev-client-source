import app
import chat
import item
import io
import json
import net
import ui
import uiCommon

from classic_suite_ui import DUNGEONS, time_text


ART = 'd:/ymir work/ui/game/teleport_window/dungeon/'
COMMON = 'd:/ymir work/ui/game/common/'
DUNGEON_IMAGES = {66:'tour.png',216:'azrael.png',208:'beran.png',351:'raza.png',352:'nemere.png'}
SETTINGS='config/anka_dungeon_view.json'
BEIGE = 0xffb1a085
TITLE = 0xffc9c3bc
VALUE = 0xffcccac8


def image(parent, path, x, y):
    widget = ui.ImageBox()
    widget.SetParent(parent)
    widget.LoadImage(path)
    widget.SetPosition(x, y)
    widget.AddFlag('not_pick')
    widget.Show()
    return widget


def text(parent, x, y, content='', color=BEIGE, align='left', size=None):
    widget = ui.TextLine()
    widget.SetParent(parent)
    widget.SetPosition(x, y)
    widget.SetPackedFontColor(color)
    if align == 'right':
        widget.SetHorizontalAlignRight()
    elif align == 'center':
        widget.SetHorizontalAlignCenter()
    if size:
        widget.SetFontName(size)
    widget.SetText(content)
    widget.AddFlag('not_pick')
    widget.Show()
    return widget


def button(parent, x, y, stem, action, label='', names=('norm','hover','select')):
    widget = ui.Button()
    widget.SetParent(parent)
    widget.SetPosition(x,y)
    for setter, name in zip((widget.SetUpVisual,widget.SetOverVisual,widget.SetDownVisual), names):
        setter(stem + name + '.png')
    widget.SetEvent(action)
    if label:
        widget.SetText(label)
    widget.Show()
    return widget


class Dungeon(ui.Window):
    def __init__(self, rank_action, wiki_action, map_action=None):
        super().__init__()
        self.rank_action = rank_action
        self.wiki_action = wiki_action
        self.map_action = map_action
        self.timing={}
        self.dps={}
        self.autoBuy=False
        self.alarms=set()
        self.dialog=None
        self.alert=None
        self.SetSize(720,570)
        self.AddFlag('movable')
        self.AddFlag('float')
        self.SetCenterPosition()
        self.board = ui.BoardWithTitleBar()
        self.board.SetParent(self)
        self.board.SetPosition(30,0)
        self.board.SetSize(690,570)
        self.board.SetTitleName('Zindan Bilgisi')
        self.board.SetCloseEvent(self.Close)
        self.board.AddFlag('not_pick')
        self.board.Show()
        self.decor = []
        self.rows = {}
        self.rowActions={}
        self.order=[]
        self.hidden=set()
        self.LoadPreferences()
        self.data = {}
        self.selected = None
        self.deadline = None
        self.last_rows = ()
        self.Build()

    def Build(self):
        self.decor.append(button(self,53,9,ART+'btn_refresh_',self.ResetHidden))
        map_tab = button(self,0,30,ART+'btn_map_',self.Map)
        map_tab.SetToolTipText('Büyük harita')
        self.decor.append(map_tab)
        dungeon_tab = button(self,0,64,ART+'btn_dungeon_',self.Request)
        dungeon_tab.Down()
        self.decor.append(dungeon_tab)
        self.title = text(self,592,41,'Zindan Bilgisi',TITLE,'center','Tahoma:14b')
        self.decor.extend(image(self,ART+name,x,y) for name,x,y in (
            ('header_title.png',475,30),('desc2_bg.png',475,66),('header_title.png',475,190),
            ('ticket_bg.png',475,226),('header_title.png',475,310),('desc_bg.png',475,346),('action_bg.png',475,469)))
        self.title.SetTop()
        self.decor.extend((text(self,592,201,'Zindan Bileti',TITLE,'center','Tahoma:14b'),
                           text(self,592,321,'İstatistiklerim',TITLE,'center','Tahoma:14b')))
        self.fields=[]
        for index,label in enumerate(('Gerekli Seviye','Bekleme Süresi','Günlük Sınır','Ortalama Süre','En İyi Süre')):
            y=80+20*index
            self.decor.append(text(self,490,y,label,BEIGE,size='Tahoma:14'))
            self.fields.append(text(self,697,y,'—',VALUE,'right','Tahoma:14'))
        self.ticket_icon=ui.ImageBox()
        self.ticket_icon.SetParent(self)
        self.ticket_icon.SetPosition(502,252)
        self.ticket_text=text(self,545,261,'—',VALUE)
        self.autoBuyBox=ui.Button()
        self.autoBuyBox.SetParent(self)
        self.autoBuyBox.SetPosition(563,275)
        self.autoBuyBox.SetToolTipText('Eksik zindan biletlerini otomatik satın al')
        self.autoBuyBox.SetEvent(self.ToggleAutoBuy)
        self.autoBuyBox.Show()
        self.RefreshAutoBuy()
        self.shop=button(self,660,253,ART+'shop_btn',self.OpenTicketShop,names=('','',''))
        self.shop.SetToolTipText('Bilet Mağazası')
        self.stats=[]
        for index,(label,icon) in enumerate((('Tamamlama','icon_completed.png'),('En İyi Süre','icon_time.png'),('En İyi DPS','icon_dmg.png'))):
            center=517+75*index
            self.decor.extend((text(self,center,361,label,BEIGE,'center'),image(self,ART+icon,498+75*index,376)))
            self.stats.append(text(self,center-2,411,'—',VALUE,'center'))
        self.decor.append(button(self,499,434,ART+'warp_btn_',self.Ranking,'Sıralama'))
        self.decor.append(button(self,605,434,ART+'warp_btn_',self.Missions,'Görevler'))
        self.decor.append(button(self,483,37,COMMON+'button_wiki_',self.Wiki,names=('norm','hover','down')))
        self.decor.append(button(self,499,516,ART+'warp_btn_',self.Go,'Giriş'))
        self.decor.append(button(self,605,516,ART+'warp_btn_',self.Check,'Kontrol'))
        self.alarmButton=ui.Button()
        self.alarmButton.SetParent(self)
        self.alarmButton.SetPosition(490,480)
        self.alarmButton.SetEvent(self.ToggleAlarm)
        self.alarmButton.Show()
        self.decor.append(text(self,514,482,'Hazır olunca bildir',VALUE))
        self.status=text(self,482,548,'',VALUE)
        self.SyncAlarm()

    def Open(self):
        self.Show()
        self.SetTop()
        self.Request()

    def Request(self):
        self.status.SetText('Veriler alınıyor…')
        self.deadline=app.GetTime()+7
        net.SendChatPacket('/classic dungeon 1')

    def Close(self):
        self.deadline=None
        self.CloseConfirm()
        self.Hide()

    def OnPressEscapeKey(self):
        self.Close()
        return True

    def Begin(self):
        self.last_rows=tuple(self.data)
        self.data={}
        self.timing={}
        self.dps={}

    def Add(self, map_id, level, ticket, quantity, left, clears, best):
        mid=int(map_id)
        if mid in DUNGEON_IMAGES:
            self.data[mid]=(int(level),int(ticket),int(quantity),app.GetTime()+int(left),int(clears),int(best))

    def Timing(self,map_id,average,best):
        self.timing[int(map_id)]=(int(average),int(best))

    def End(self):
        self.deadline=None
        self.status.SetText('' if self.data else 'Zindan bilgisi bulunamadı')
        if self.last_rows!=tuple(self.data):
            for row, _, _, _ in self.rows.values():
                row.Hide()
            self.rows={}
            self.rowActions={}
            for index,mid in enumerate(self.data):
                row=ui.Button()
                row.SetParent(self)
                row.SetPosition(40,30+75*index)
                row.SetEvent(self.Select,mid)
                icon=image(row,ART+'dungeon/'+DUNGEON_IMAGES[mid],2,4)
                title=text(row,108,19,DUNGEONS[mid],TITLE,size='Tahoma:14b')
                status=text(row,108,43,'',BEIGE)
                self.rows[mid]=(row,icon,title,status)
                self.rowActions[mid]=[
                    button(row,402,6,ART+'btn_up_',lambda value=mid:self.Move(value,-1),names=('norm','norm','norm')),
                    button(row,402,31,ART+'btn_hide_',lambda value=mid:self.HideDungeon(value),names=('1','2','3')),
                    button(row,402,54,ART+'btn_down_',lambda value=mid:self.Move(value,1),names=('norm','norm','norm')),
                ]
                row.Show()
        self.order=[mid for mid in self.order if mid in self.data]+[mid for mid in self.data if mid not in self.order]
        self.PlaceRows()
        if self.selected not in self.data or self.selected in self.hidden:
            self.selected=next((mid for mid in self.order if mid not in self.hidden),None)
        self.UpdateRows()

    def UpdateRows(self):
        now=app.GetTime()
        for mid,(row,_,_,line) in self.rows.items():
            level,_,_,end,_,_=self.data[mid]
            left=max(0,int(end-now+0.99))
            color='red' if left else 'green'
            row.SetUpVisual(ART+('bg_select_' if mid==self.selected else 'btn_dj_')+color+'.png')
            row.SetOverVisual(ART+'bg_hover_'+color+'.png')
            row.SetDownVisual(ART+'bg_select_'+color+'.png')
            line.SetText('Lv. %s   |   %s'%(level or '—',time_text(left)))
        if self.selected is not None:
            self.RefreshSelected()
        else:
            self.title.SetText('Zindan Bilgisi')
            for label in self.fields+self.stats:
                label.SetText('—')
            self.ticket_icon.Hide()
            self.ticket_text.SetText('—')

    def RefreshSelected(self):
        level,ticket,quantity,end,clears,best=self.data[self.selected]
        self.title.SetText(DUNGEONS[self.selected])
        self.fields[0].SetText(str(level) if level else 'Görev girişi')
        self.fields[1].SetText(time_text(max(0,int(end-app.GetTime()+0.99))))
        average,server_best=self.timing.get(self.selected,(0,0))
        self.fields[3].SetText(time_text(average) if average else '—')
        self.fields[4].SetText(time_text(server_best) if server_best else '—')
        self.stats[0].SetText(str(clears))
        self.stats[1].SetText(time_text(best) if best else '—')
        self.stats[2].SetText(format(self.dps[self.selected],',d').replace(',','.') if self.dps.get(self.selected) else '—')
        self.ticket_icon.Hide()
        self.ticket_text.SetText('—')
        if ticket and quantity:
            item.SelectItem(ticket)
            self.ticket_icon.LoadImage(item.GetIconImageFileName())
            self.ticket_icon.Show()
            self.ticket_text.SetText('%d × %s'%(quantity,item.GetItemName()))
        self.SyncAlarm()

    def Select(self, mid):
        self.selected=mid
        self.UpdateRows()

    def LoadPreferences(self):
        try:
            with io.open(SETTINGS,'r',encoding='utf-8') as saved:
                data=json.load(saved)
            self.order=list(dict.fromkeys(mid for mid in data.get('order',[]) if mid in DUNGEON_IMAGES))
            self.hidden={mid for mid in data.get('hidden',[]) if mid in DUNGEON_IMAGES}
        except (OSError,ValueError,TypeError,AttributeError):
            self.order=[]
            self.hidden=set()

    def SavePreferences(self):
        try:
            with io.open(SETTINGS,'w',encoding='utf-8') as saved:
                json.dump({'order':self.order,'hidden':sorted(self.hidden)},saved)
        except OSError:
            pass

    def PlaceRows(self):
        y=30
        for mid in self.order:
            row=self.rows[mid][0]
            if mid in self.hidden:
                row.Hide()
            else:
                row.SetPosition(40,y)
                row.Show()
                y+=75

    def Move(self,mid,direction):
        visible=[row for row in self.order if row not in self.hidden]
        position=visible.index(mid)
        target=position+direction
        if 0<=target<len(visible):
            first,second=self.order.index(mid),self.order.index(visible[target])
            self.order[first],self.order[second]=self.order[second],self.order[first]
            self.PlaceRows()
            self.SavePreferences()

    def HideDungeon(self,mid):
        self.hidden.add(mid)
        self.PlaceRows()
        if self.selected==mid:
            self.selected=next((row for row in self.order if row not in self.hidden),None)
            self.UpdateRows()
        self.SavePreferences()

    def ResetHidden(self):
        self.hidden.clear()
        self.PlaceRows()
        if self.selected is None:
            self.selected=next(iter(self.order),None)
        self.UpdateRows()
        self.SavePreferences()
        self.Request()

    def Wiki(self):
        if self.selected is not None:
            self.wiki_action(self.selected)

    def Map(self):
        if self.map_action:
            self.map_action()

    def Ranking(self):
        if self.selected is not None:
            self.rank_action(self.selected)

    def Missions(self):
        if self.selected is not None:
            self.rank_action(self.selected,1)

    def Check(self):
        if self.selected is not None:
            net.SendChatPacket('/classic dungeoncheck %d'%self.selected)

    def Go(self):
        if self.selected is None:
            return
        self.CloseConfirm()
        self.dialog=uiCommon.QuestionDialog()
        self.dialog.SetText('Eksik biletleri satın alıp girişe gidilsin mi?' if self.autoBuy and self.data[self.selected][1]
                            else '%s giriş görevlisine gidilsin mi?'%DUNGEONS[self.selected])
        self.dialog.SetAcceptEvent(self.Travel)
        self.dialog.SetCancelEvent(self.CloseConfirm)
        self.dialog.Open()

    def CloseConfirm(self):
        if self.dialog:
            self.dialog.Close()
            self.dialog=None

    def Travel(self):
        self.CloseConfirm()
        if self.selected is not None:
            net.SendChatPacket('/classic dungeongate %d %d'%(self.selected,int(self.autoBuy)))

    def ToggleAutoBuy(self):
        self.autoBuy=not self.autoBuy
        self.RefreshAutoBuy()

    def RefreshAutoBuy(self):
        icon=COMMON+('checkbox2_check.png' if self.autoBuy else 'checkbox2_no.png')
        self.autoBuyBox.SetUpVisual(icon)
        self.autoBuyBox.SetOverVisual(icon)
        self.autoBuyBox.SetDownVisual(icon)

    def OpenTicketShop(self):
        if self.selected is not None:
            net.SendChatPacket('/classic ticket %d'%self.selected)

    def ShowTicket(self,mid,ticket,price):
        if mid!=self.selected or not self.IsShow():
            return
        self.CloseConfirm()
        item.SelectItem(ticket)
        name=item.GetItemName()
        self.dialog=uiCommon.QuestionDialog2()
        self.dialog.SetText1('%s satın al'%name)
        self.dialog.SetText2('%s Yang · 1 adet'%format(price,',d').replace(',','.'))
        self.dialog.SetAcceptEvent(lambda:self.BuyTicket(mid))
        self.dialog.SetCancelEvent(self.CloseConfirm)
        self.dialog.Open()

    def BuyTicket(self,mid):
        self.CloseConfirm()
        net.SendChatPacket('/classic ticketbuy %d 1'%mid)

    def ToggleAlarm(self):
        if self.selected is None:
            return
        if self.selected in self.alarms:
            self.alarms.remove(self.selected)
        else:
            self.alarms.add(self.selected)
        self.SyncAlarm()

    def SyncAlarm(self):
        path=COMMON+('checkbox2_check.png' if self.selected in self.alarms else 'checkbox2_no.png')
        self.alarmButton.SetUpVisual(path)
        self.alarmButton.SetOverVisual(path)
        self.alarmButton.SetDownVisual(path)

    def PollAlarms(self):
        now=app.GetTime()
        ready=[mid for mid in self.alarms if mid in self.data and self.data[mid][3]<=now]
        for mid in ready:
            self.alarms.remove(mid)
            chat.AppendChat(chat.CHAT_TYPE_INFO,'%s giriş bekleme süresi tamamlandı.'%DUNGEONS[mid])

    def OnUpdate(self):
        if self.deadline is not None and app.GetTime()>self.deadline:
            self.deadline=None
            self.status.SetText('Veri alınamadı')
        second=int(app.GetTime())
        if second!=getattr(self,'last_second',None) and self.deadline is None:
            self.last_second=second
            self.UpdateRows()
