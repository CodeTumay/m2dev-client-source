import net
import ui

from classic_suite_ui import decode, normalize
from visual_original_dungeon import button, image, text


ART='d:/ymir work/ui/game/guild_application/'
EMPIRES=('Tümü','Shinsoo','Chunjo','Jinno')


class GuildDirectory(ui.Window):
    def __init__(self,guide):
        super().__init__()
        self.guide=guide
        self.SetSize(652,335)
        self.SetCenterPosition()
        self.AddFlag('movable')
        self.AddFlag('float')
        self.board=ui.BoardWithTitleBar()
        self.board.SetParent(self)
        self.board.SetPosition(30,0)
        self.board.SetSize(622,335)
        self.board.SetTitleName('Lonca Başvuruları')
        self.board.SetCloseEvent(self.Close)
        self.board.titleBar.SetPosition(42,7)
        self.board.titleBar.SetWidth(573)
        self.board.Show()
        self.decor=[button(self,2,30,ART+'tab_guild_',lambda:self.Open('guilds')),
                    button(self,2,64,ART+'tab_apply_',lambda:self.Open('applicants'))]
        self.filter=image(self.board,ART+'bg_filter.png',8,31)
        self.list_panel=image(self.board,ART+'bg_list.png',131,31)
        self.app_panel=image(self.board,ART+'bg_list_application.png',129,29)
        self.details=image(self.board,ART+'details_bg.png',439,31)
        self.decor.extend((image(self.list_panel,ART+'title_list.png',2,28),image(self.app_panel,ART+'car_title_application.png',4,29),
                           image(self.filter,ART+'editline_bg.png',4,49),text(self.filter,60,5,'Filtreler',align='center'),
                           text(self.filter,9,32,'Lonca adı'),text(self.list_panel,153,5,'Lonca Listesi',align='center'),
                           text(self.app_panel,242,7,'Başvuru Listesi',align='center')))
        for x,caption in ((49,'Adı'),(141,'Seviye'),(206,'Puan'),(267,'Bayrak')):
            self.decor.append(text(self.list_panel,x,33,caption,align='center'))
        self.decor.extend((text(self.app_panel,55,33,'Karakter',align='center'),text(self.app_panel,166,33,'Seviye',align='center')))
        self.input=ui.EditLine()
        self.input.SetParent(self.filter)
        self.input.SetPosition(10,53)
        self.input.SetSize(95,16)
        self.input.SetMax(24)
        self.input.SetReturnEvent(self.Render)
        self.input.SetEscapeEvent(self.Close)
        self.input.Show()
        self.empire=0
        self.decor.append(text(self.filter,9,140,'İmparatorluk'))
        self.empire_control=button(self.filter,4,158,ART+'select_input_',self.ToggleEmpire,EMPIRES[0])
        self.decor.append(self.empire_control)
        self.empire_choices=[button(self.filter,4,181+22*index,ART+'select_input_',lambda i=index:self.SelectEmpire(i),name)
                             for index,name in enumerate(EMPIRES)]
        for choice in self.empire_choices:
            choice.Hide()
        self.detail_title=text(self.details,87,37,'',align='center')
        self.detail_value=text(self.details,87,63,'',align='center')
        self.detail_members=text(self.details,87,122,'',align='center')
        self.flag=ui.ImageBox()
        self.flag.SetParent(self.details)
        self.flag.SetPosition(106,88)
        self.apply=button(self.details,39,261,ART+'btn_apply_',self.Apply,'Başvur')
        self.table=[]
        self.rows=[]
        self.mode='guilds'
        self.selected=None
        self.total=0
        self.page=1
        self.offset=0
        self.status=text(self.board,144,319,'')
        public='d:/ymir work/ui/public/'
        for x,title,callback in ((143,'Önceki',lambda:self.Step(-1)),(240,'Sonraki',lambda:self.Step(1)),
                                 (10,'Loncam',self.OwnGuild)):
            widget=ui.MakeButton(self.board,x,303,title,public,'large_button_01.sub','large_button_02.sub','large_button_03.sub')
            widget.SetText(title)
            widget.SetEvent(callback)
            self.decor.append(widget)

    def Open(self,mode='guilds'):
        self.Show()
        self.SetTop()
        self.mode=mode
        self.offset=0
        self.Request(1)

    def Request(self,page):
        self.page=page
        self.selected=None
        self.rows=[]
        self.Render()
        self.status.SetText('Veriler alınıyor…')
        net.SendChatPacket('/classic %s %d'%('guilds' if self.mode=='guilds' else 'applications',page))

    def Close(self):
        self.input.KillFocus()
        self.Hide()

    def ToggleEmpire(self):
        visible=self.empire_choices[0].IsShow()
        for choice in self.empire_choices:
            (choice.Hide if visible else choice.Show)()

    def SelectEmpire(self, selected):
        self.empire=selected
        self.empire_control.SetText(EMPIRES[self.empire])
        for choice in self.empire_choices:
            choice.Hide()
        self.offset=0
        self.Render()

    def OnPressEscapeKey(self):
        self.Close()
        return True

    def Begin(self,kind,page,total):
        if kind==self.mode:
            self.rows=[]
            self.page=int(page)
            self.total=int(total)

    def Add(self,*data):
        self.rows.append(data)

    def End(self,kind):
        if kind==self.mode:
            self.status.SetText('' if self.rows else 'Kayıt bulunamadı')
            self.Render()

    def Step(self,direction):
        if self.mode=='applicants':
            self.offset=max(0,min(self.offset+7*direction,max(0,len(self.rows)-7)))
            self.Render()
            return
        offset=self.offset+7*direction
        if 0<=offset<len(self.rows):
            self.offset=offset
            self.Render()
        elif direction>0 and self.page*10<self.total:
            self.offset=0
            self.Request(self.page+1)
        elif direction<0 and self.page>1:
            self.offset=0
            self.Request(self.page-1)

    def Render(self):
        for widget in self.table:
            widget.Hide()
        self.table=[]
        (self.decor[0].Down if self.mode=='guilds' else self.decor[0].SetUp)()
        (self.decor[1].Down if self.mode=='applicants' else self.decor[1].SetUp)()
        (self.list_panel.Show if self.mode=='guilds' else self.list_panel.Hide)()
        (self.details.Show if self.mode=='guilds' else self.details.Hide)()
        (self.app_panel.Show if self.mode=='applicants' else self.app_panel.Hide)()
        (self.empire_control.Show if self.mode=='guilds' else self.empire_control.Hide)()
        self.apply.Hide()
        self.flag.Hide()
        for line in (self.detail_title,self.detail_value,self.detail_members):
            line.SetText('')
        query=normalize(self.input.GetText().strip())
        rows=[data for data in self.rows if not query or query in normalize(decode(data[1]))]
        if self.mode=='guilds' and self.empire:
            rows=[data for data in rows if int(data[4])==self.empire]
        for idx,data in enumerate(rows[self.offset:self.offset+7]):
            if self.mode=='guilds':
                row=button(self.list_panel,2,54+idx*28,ART+'list_item',lambda d=data:self.Select(d),names=('','_hover','_select'))
                self.table.extend((row,text(row,44,7,decode(data[1]),align='center'),text(row,138,7,data[2],align='center'),
                                   text(row,203,7,data[3],align='center')))
                if data[4] in ('1','2','3'):
                    self.table.append(image(row,ART+'empire_'+data[4]+'.png',255,7))
            else:
                row=image(self.app_panel,ART+'list_item_application.png',2,54+idx*28)
                self.table.extend((row,text(row,20,7,decode(data[1])),text(row,155,7,data[2]),
                    button(row,320,0,ART+'btn_apply_',lambda d=data:self.guide.GuildApplicant(int(d[0]),decode(d[1])),'Yönet')))
        return True

    def Select(self,data):
        self.selected=data
        self.detail_title.SetText(decode(data[1]))
        self.detail_value.SetText('Seviye '+data[2])
        self.detail_members.SetText(data[5]+' üye')
        if data[4] in ('1','2','3'):
            self.flag.LoadImage(ART+'empire_'+data[4]+'.png')
            self.flag.Show()
        self.apply.Show()

    def Apply(self):
        if self.selected:
            self.guide.GuildApply(int(self.selected[0]),decode(self.selected[1]))

    def OwnGuild(self):
        interface=self.guide.interface
        if interface and interface.wndGuild:
            interface.wndGuild.Show()
            interface.wndGuild.SetTop()
