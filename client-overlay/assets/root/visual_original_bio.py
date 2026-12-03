import app
import chr
import item
import net
import ui

from classic_suite_ui import BIO_STATES, time_text


class NpcPreview(ui.Window):
    def __init__(self,parent):
        super().__init__()
        self.SetParent(parent)
        self.SetPosition(220,30)
        self.SetSize(160,360)
        self.AddFlag('not_pick')
        self.model=None
        self.started=0.0
        self.frames=0
        self.faces=0

    def Open(self):
        self.model=chr.CreateBiologistPreview()
        self.started=app.GetTime()
        self.Show()

    def Close(self):
        self.Hide()
        self.model=None

    def OnRender(self):
        if self.model:
            x,y=self.GetGlobalPosition()
            angle=180.0+(app.GetTime()-self.started)*10.0
            faces=chr.DrawBiologistPreview(self.model,x,y,160,360,angle%360)
            if faces:
                self.frames+=1
                self.faces=faces


class Biologist(ui.ScriptWindow):
    def __init__(self):
        super().__init__()
        ui.PythonScriptLoader().LoadScriptFile(self,'uiscript/anka_biyolog_layout.py')
        self.GetChild('TitleBar').SetCloseEvent(self.Close)
        self.GetChild('GiveButton').SetText('Biyolog ile konuş')
        self.GetChild('GiveButton').SetEvent(self.Explain)
        self.GetChild('GiftButton').Hide()
        self.GetChild('tab01').Hide()
        self.SetSize(self.GetWidth(),381)
        self.GetChild('board').SetSize(self.GetWidth()-2,396)
        self.GetChild('BlackBoard').SetSize(self.GetWidth()-28,323)
        self.GetChild('itemSlot02').SetPosition(210,239)
        self.GetChild('itemSlotImage04').SetPosition(210,239)
        self.GetChild('itemSlotImage05').SetPosition(210,285)
        self.GetChild('GiveButton').SetPosition(15,241)
        self.GetChild('yazi1').SetText('')
        self.GetChild('yazi2').SetText('')
        self.grid=self.GetChild('itemSlot01')
        self.rows=[]
        self.selected=None
        self.deadline=None
        self.notice=ui.TextLine()
        self.notice.SetParent(self.GetChild('board'))
        self.notice.SetPosition(30,276)
        self.notice.SetText('')
        self.notice.Show()
        self.preview_base=ui.ExpandedImageBox()
        self.preview_base.SetParent(self.GetChild('board'))
        self.preview_base.LoadImage('d:/ymir work/ui/game/bestwork/render_oval2.tga')
        self.preview_base.SetPosition(220,30)
        self.preview_base.SetScale(160.0/self.preview_base.GetWidth(),360.0/self.preview_base.GetHeight())
        self.preview_base.AddFlag('not_pick')
        self.preview_base.Show()
        self.preview=NpcPreview(self.GetChild('board'))
        self.SetCenterPosition()

    def Open(self):
        self.Show()
        self.SetTop()
        self.preview.Open()
        self.notice.SetText('Görev bilgisi alınıyor…')
        self.deadline=app.GetTime()+7
        net.SendChatPacket('/classic bio 1')

    def Begin(self):
        self.rows=[]

    def Add(self,level,vnum,amount,key,count,owned,left,state):
        self.rows.append((level,int(vnum),amount,int(key),count,owned,int(left),state))

    def End(self):
        self.deadline=None
        self.selected=next((row for row in self.rows if row[7] in ('active','key','reward')),None)
        if self.selected is None:
            self.selected=next((row for row in self.rows if row[7]=='waiting'),None)
        if self.selected is None:
            self.notice.SetText('Gösterilecek görev bulunamadı')
            return
        level,vnum,amount,key,count,owned,left,state=self.selected
        self.GetChild('GivenCount').SetText(count)
        self.GetChild('NeedCount').SetText(amount)
        self.GetChild('yazi1').SetText('Envanterde %s adet'%owned)
        self.notice.SetText('Seviye %s   ·   %s'%(level,BIO_STATES[state]))
        target=key if state=='key' and key else vnum
        for index in range(3):
            self.grid.ClearSlot(index)
        self.grid.SetItemSlot(0,target,0)
        if key and key!=target:
            self.grid.SetItemSlot(1,key,0)
        item.SelectItem(target)
        self.GetChild('yazi2').SetText(item.GetItemName())
        self.grid.RefreshSlot()
        self.cooldown=app.GetTime()+left
        self.UpdateTimer()

    def UpdateTimer(self):
        if self.selected:
            wait=max(0,int(self.cooldown-app.GetTime()+0.99))
            self.GetChild('LeftTime').SetText(time_text(wait))

    def Explain(self):
        self.notice.SetText('Teslimat için oyundaki Biyolog NPC’siyle konuş.')

    def Close(self):
        self.deadline=None
        self.preview.Close()
        self.Hide()

    def OnPressEscapeKey(self):
        self.Close()
        return True

    def OnUpdate(self):
        if self.deadline is not None and app.GetTime()>self.deadline:
            self.deadline=None
            self.notice.SetText('Görev bilgisi alınamadı')
        self.UpdateTimer()
