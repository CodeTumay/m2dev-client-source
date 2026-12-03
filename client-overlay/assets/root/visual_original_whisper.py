from collections import OrderedDict
from textwrap import wrap

import net
import ui

from classic_suite_ui import normalize
from visual_original_dungeon import button, image, text


ART='d:/ymir work/ui/game/whisper/'


class Messenger(ui.BoardWithTitleBar):
    def __init__(self,default_whisper,chat_log):
        super().__init__()
        self.SetSize(637,427)
        self.SetTitleName('Mesajlaşma')
        self.SetCloseEvent(self.Close)
        self.SetCenterPosition()
        self.AddFlag('movable')
        self.AddFlag('float')
        self.default_whisper=default_whisper
        self.conversations=OrderedDict()
        self.active=None
        self.last_offset=0
        self.scroll=0
        self.list_widgets=[]
        self.messages=[]
        self.decor=[image(self,ART+name,x,y) for name,x,y in (
            ('background_left.png',5,28),('background_right.png',191,28),('input_search.png',10,34),
            ('header_right.png',193,30),('input_msg_bg.png',199,354),('player_icon_mini.png',199,36))]
        self.name=text(self,235,42,'',0xffffffff,size='Tahoma:14b')
        self.search=self.Edit(18,41,130,24,self.RefreshList)
        self.composer=self.Edit(211,374,270,200,self.Send)
        self.decor.extend((button(self,156,38,ART+'btn_search_',self.RefreshList),
                           button(self,12,380,ART+'btn_create_',lambda:self.default_whisper(None),'Yeni mesaj'),
                           button(self,526,366,ART+'btn_send_',self.Send),
                           button(self,12,348,ART+'btn_create_',chat_log,'Sohbet kaydı')))
        self.scroller=ui.ScrollBar()
        self.scroller.SetParent(self)
        self.scroller.SetPosition(616,72)
        self.scroller.SetScrollBarSize(276)
        self.scroller.SetScrollEvent(self.Scroll)
        self.scroller.Hide()

    def Edit(self,x,y,width,limit,event):
        edit=ui.EditLine()
        edit.SetParent(self)
        edit.SetPosition(x,y)
        edit.SetSize(width,18)
        edit.SetMax(limit)
        edit.SetReturnEvent(event)
        edit.SetEscapeEvent(self.Close)
        edit.Show()
        return edit

    def Close(self):
        self.composer.KillFocus()
        self.search.KillFocus()
        self.Hide()

    def OnPressEscapeKey(self):
        self.Close()
        return True

    def Open(self,history):
        self.Load(history)
        self.Show()
        self.SetTop()

    def Load(self,history):
        self.conversations.clear()
        for name,line,outgoing in history:
            self.conversations.setdefault(name,[]).append((line,outgoing))
            self.conversations.move_to_end(name)
        if self.active not in self.conversations:
            self.active=next(iter(reversed(self.conversations)),None)
        self.RefreshList()
        self.RefreshMessages()

    def RefreshList(self):
        for widget in self.list_widgets:
            widget.Hide()
        self.list_widgets=[]
        query=normalize(self.search.GetText().strip())
        names=[name for name in reversed(self.conversations) if not query or query in normalize(name)]
        start=min(self.last_offset,max(0,len(names)-4))
        for index,name in enumerate(names[start:start+4]):
            row=button(self,10,60+74*index,ART+'conv_item_',lambda n=name:self.Choose(n))
            if name==self.active:
                row.Down()
            self.list_widgets.extend((row,text(row,12,15,name,0xffffffff,size='Tahoma:14b'),
                                      text(row,12,42,self.conversations[name][-1][0][:23],0xff9a9a9a)))
        return True

    def Choose(self,name):
        self.active=name
        self.scroll=0
        self.RefreshList()
        self.RefreshMessages()

    def RefreshMessages(self):
        for widget in self.messages:
            widget.Hide()
        self.messages=[]
        self.name.SetText(self.active or 'Fısıltılar')
        if not self.active:
            self.scroller.Hide()
            return
        all_lines=self.conversations.get(self.active,())
        finish=max(0,len(all_lines)-self.scroll)
        self.scroller.Show() if len(all_lines)>8 else self.scroller.Hide()
        bottom=340
        for line,outgoing in reversed(all_lines[:finish]):
            parts=wrap(line,38) or ['']
            height=15*len(parts)+12
            y=bottom-height
            if y<74:
                break
            width=min(268,max(54,8*max(map(len,parts))+16))
            x=604-width if outgoing else 203
            block=ui.Bar()
            block.SetParent(self)
            block.SetPosition(x,y)
            block.SetSize(width,height)
            block.SetColor(0xff20574a if outgoing else 0xff2b2e33)
            block.AddFlag('not_pick')
            block.Show()
            self.messages.append(block)
            for index,part in enumerate(parts):
                self.messages.append(text(block,8,4+15*index,part,0xffe8e8e8))
            bottom=y-5

    def OnMouseWheel(self,delta):
        if app_mouse_x() < self.GetGlobalPosition()[0]+191:
            self.last_offset=max(0,self.last_offset+(-1 if delta>0 else 1))
            self.RefreshList()
        else:
            length=len(self.conversations.get(self.active,()))
            self.scroll=max(0,min(length-1,self.scroll+(1 if delta>0 else -1)))
            self.RefreshMessages()
        return True

    def Scroll(self):
        length=len(self.conversations.get(self.active,()))
        self.scroll=max(0,int((1-self.scroller.GetPos())*(length-1)))
        self.RefreshMessages()

    def Send(self):
        message=self.composer.GetText().strip()
        if not self.active or not message or net.IsInsultIn(message):
            return True
        net.SendWhisperPacket(self.active,message)
        self.composer.SetText('')
        self.sent(self.active,message)
        return True


def app_mouse_x():
    import wndMgr
    return wndMgr.GetMousePosition()[0]
