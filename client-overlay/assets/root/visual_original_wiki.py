import ui

from classic_suite_ui import Window as DataView, tr_en
from visual_original_dungeon import button, image, text


ART='d:/ymir work/ui/game/wiki/'


class Wiki(ui.BoardWithTitleBar):
    RESULTS=10
    Data=DataView.Data
    Search=DataView.Search
    Wiki=DataView.Wiki
    SelectWiki=DataView.SelectWiki
    WikiDetail=DataView.WikiDetail
    BackWiki=DataView.BackWiki
    ActOnRow=DataView.ActOnRow

    def __init__(self):
        super().__init__()
        self.SetSize(792,516)
        self.SetTitleName(tr_en('Oyun Wiki','Game Wiki'))
        self.SetCloseEvent(self.Close)
        self.SetCenterPosition()
        self.AddFlag('float')
        self.AddFlag('movable')
        self.wikiType='items'
        self.selected=None
        self.query=''
        self.wiki=None
        self.page=1
        self.last=1
        self.actions=[]
        self.decor=[image(self,ART+name,x,y) for name,x,y in (('bg.png',5,56),('banner.png',222,59),('search.png',15,69))]
        self.input=ui.EditLine()
        self.input.SetParent(self)
        self.input.SetPosition(21,74)
        self.input.SetSize(139,18)
        self.input.SetMax(55)
        self.input.SetReturnEvent(self.Search)
        self.input.SetEscapeEvent(self.Close)
        self.input.Show()
        self.decor.append(button(self,165,69,ART+'x_btn_',self.Clear,names=('default','hover','down')))
        self.decor.append(button(self,182,67,ART+'btn_search_',self.Search))
        self.categories=[]
        for index,(name,kind) in enumerate(((tr_en('Eşyalar','Items'),'items'),(tr_en('Canavarlar','Monsters'),'mobs'),(tr_en('Metin Taşları','Metin stones'),'stones'),(tr_en('Patronlar','Bosses'),'bosses'))):
            selector=button(self,11,132+38*index,ART+'category/btn_',lambda value=kind:self.Change(value))
            self.decor.append(text(selector,17,13,name))
            self.categories.append(selector)
        self.heading=text(self,240,126,'',0xffe9deca,size='Tahoma:14b')
        self.labels=[text(self,247,158+i*27,'',0xffe2d8c4) for i in range(self.RESULTS)]
        public='d:/ymir work/ui/public/'
        self.row_buttons=[]
        for index in range(self.RESULTS):
            widget=ui.MakeButton(self,645,154+index*27,'',public,'large_button_01.sub','large_button_02.sub','large_button_03.sub')
            widget.SetEvent(self.ActOnRow,index)
            self.row_buttons.append(widget)
        self.back=ui.MakeButton(self,244,446,tr_en('Önceki','Previous'),public,'large_button_01.sub','large_button_02.sub','large_button_03.sub')
        self.back.SetText(tr_en('Önceki','Previous'))
        self.back.SetEvent(self.Goto,-1)
        self.next=ui.MakeButton(self,353,446,tr_en('Sonraki','Next'),public,'large_button_01.sub','large_button_02.sub','large_button_03.sub')
        self.next.SetText(tr_en('Sonraki','Next'))
        self.next.SetEvent(self.Goto,1)
        self.number=text(self,488,452,'',0xffe2d8c4)

    def Clear(self):
        self.input.SetText('')
        self.Search()

    def Change(self,kind):
        self.wikiType=kind
        self.selected=None
        self.Search()

    def RefreshPage(self,page):
        self.Wiki(page)

    def Goto(self,delta):
        page=self.page+delta
        if 1<=page<=self.last:
            self.Wiki(page)

    def Open(self):
        self.Show()
        self.SetTop()
        self.Wiki(self.page)

    def Close(self):
        self.input.KillFocus()
        self.Hide()

    def OnPressEscapeKey(self):
        self.Close()
        return True

    def Render(self,title,rows,page,total):
        self.page=page
        self.last=max(1,(total+self.RESULTS-1)//self.RESULTS)
        self.heading.SetText(title)
        self.number.SetText('%d / %d'%(page,self.last))
        self.actions=[entry[1] for entry in rows]
        for index,(line,action) in enumerate(zip(self.labels,self.row_buttons)):
            if index<len(rows):
                value,callback,label=rows[index]
                line.SetText(value)
                action.SetText(label)
                (action.Show if callback else action.Hide)()
            else:
                line.SetText('')
                action.Hide()
        (self.back.Enable if page>1 else self.back.Disable)()
        (self.next.Enable if page<self.last else self.next.Disable)()
