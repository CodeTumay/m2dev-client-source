import item
import net
import player
import ui
import uiCommon

from classic_suite_ui import normalize


ART = 'd:/ymir work/ui/game/inventory/manage/'


class SearchLine(ui.EditLine):
    changed = None

    def OnIMEUpdate(self):
        super().OnIMEUpdate()
        if self.changed:
            self.changed()


class Controls:
    OFFSET=24

    def __init__(self,inventory):
        self.inventory=inventory
        self.board=inventory.GetChild('board')
        self.closed_height=inventory.GetHeight()
        self.shown=False
        self.dialog=None
        self.moved=[]
        names=['Equipment_Base','ItemSlot','Money_Slot']
        names.extend('Inventory_Tab_%02d'%(index+1) for index in range(player.INVENTORY_PAGE_COUNT))
        for name in names:
            widget=inventory.GetChild(name)
            self.moved.append((widget,widget.GetLocalPosition()))
        inventory.GetChild('TitleBar').SetPosition(46,7)
        inventory.GetChild('TitleBar').SetWidth(inventory.GetWidth()-53)
        inventory.GetChild('TitleName').SetPosition((inventory.GetWidth()-53)//2,3)
        self.settings=self.Button(8,7,'settings','Envanter seçenekleri',self.Toggle)
        self.sort=self.Button(10,30,'sort','Envanteri sırala',lambda:self.Confirm('sort','Envanter sıralansın mı?'))
        self.stack=self.Button(35,30,'stack','Yığınları birleştir',lambda:self.Confirm('merge','Yığınlar birleştirilsin mi?'))
        self.background=ui.ExpandedImageBox()
        self.background.SetParent(self.board)
        self.background.LoadImage(ART+'input.png')
        self.background.SetPosition(60,30)
        available=self.background.GetWidth()
        self.search=SearchLine()
        self.search.SetParent(self.background)
        self.search.SetPosition(5,4)
        self.search.SetSize(available-10,18)
        self.search.SetMax(55)
        self.search.changed=self.Apply
        self.search.SetEscapeEvent(self.Clear)
        self.search.Show()
        self.Display()

    def Button(self,x,y,name,hint,action):
        button=ui.MakeButton(self.board,x,y,hint,ART,*('btn-%s-%d.png'%(name,state) for state in (1,2,3)))
        button.SetEvent(action)
        return button

    def Toggle(self):
        self.shown=not self.shown
        x,y=self.inventory.GetLocalPosition()
        self.inventory.SetPosition(x,max(0,y-self.OFFSET) if self.shown else y+self.OFFSET)
        if not self.shown:
            self.Clear()
        self.Display()

    def Display(self):
        offset=self.OFFSET if self.shown else 0
        for widget,(x,y) in self.moved:
            widget.SetPosition(x,y+offset)
        for widget in (self.sort,self.stack,self.background):
            (widget.Show if self.shown else widget.Hide)()
        self.inventory.SetSize(self.inventory.GetWidth(),self.closed_height+offset)
        self.board.SetSize(self.inventory.GetWidth(),self.closed_height+offset)
        if self.inventory.wndBelt:
            self.inventory.wndBelt.AdjustPositionAndSize()

    def Confirm(self,action,label):
        self.CloseDialog()
        self.dialog=uiCommon.QuestionDialog()
        self.dialog.SetText(label)
        self.dialog.SetAcceptEvent(lambda:self.Send(action))
        self.dialog.SetCancelEvent(self.CloseDialog)
        self.dialog.Open()

    def CloseDialog(self):
        if self.dialog:
            self.dialog.Close()
            self.dialog.SetAcceptEvent(None)
            self.dialog.SetCancelEvent(None)
            self.dialog=None

    def Destroy(self):
        self.CloseDialog()
        self.search.KillFocus()
        self.search.changed=None
        self.search.SetEscapeEvent(None)
        for button in (self.settings,self.sort,self.stack):
            button.SetEvent(None)
        self.moved.clear()
        self.board=None
        self.inventory=None

    def Send(self,action):
        self.CloseDialog()
        net.SendChatPacket('/classic '+action)

    def Clear(self):
        self.search.SetText('')
        self.search.KillFocus()
        self.Apply()

    def Apply(self):
        query=normalize(self.search.GetText().strip().lstrip('#'))
        slot_window=self.inventory.wndItem
        for index in range(player.INVENTORY_PAGE_SIZE):
            vnum=player.GetItemIndex(self.inventory.inventoryPageIndex*player.INVENTORY_PAGE_SIZE+index)
            matches=True
            if query and vnum:
                item.SelectItem(vnum)
                matches=query==str(vnum) or query in normalize(item.GetItemName())
            (slot_window.EnableSlot if matches else slot_window.DisableSlot)(index)
        slot_window.RefreshSlot()
