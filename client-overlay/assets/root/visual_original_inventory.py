import item
import net
import player
import ui
import uiCommon

from classic_suite_ui import normalize, tr_en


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
        self.hidden=set()
        self.shift=0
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
        self.settings=self.Button(8,7,'settings',tr_en('Envanter seçenekleri','Inventory options'),self.Toggle)
        self.sort=self.Button(10,30,'sort',tr_en('Envanteri sırala','Sort inventory'),lambda:self.Confirm('sort',tr_en('Envanter sıralansın mı?','Sort your inventory?')))
        self.stack=self.Button(35,30,'stack',tr_en('Yığınları birleştir','Merge stacks'),lambda:self.Confirm('merge',tr_en('Yığınlar birleştirilsin mi?','Merge identical stacks?')))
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
        self.search.changed=self.FindFirst
        self.search.SetReturnEvent(self.FindFirst)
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
        if self.shown:
            self.shift=min(max(0,y),self.OFFSET)
        self.inventory.SetPosition(x,max(0,y-self.shift) if self.shown else y+self.shift)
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
        self.search.SetReturnEvent(None)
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
        self.hidden.clear()
        self.inventory.RefreshBagSlotWindow()
        return True

    def Query(self):
        return normalize(self.search.GetText().strip().lstrip('#'))

    def Matches(self,vnum,query):
        if query==str(vnum):
            return True
        item.SelectItem(vnum)
        return query in normalize(item.GetItemName() or '')

    def FindFirst(self):
        query=self.Query()
        if query:
            size=player.INVENTORY_PAGE_SIZE
            for cell in range(size*player.INVENTORY_PAGE_COUNT):
                vnum=player.GetItemIndex(cell)
                if vnum and self.Matches(vnum,query):
                    self.inventory.SetInventoryPage(cell//size)
                    return True
        self.inventory.RefreshBagSlotWindow()
        return True

    def Apply(self):
        # Filter only the view. Preserve original cell numbers and block drops
        # into all cells occupied by a filtered, multi-row item.
        self.hidden.clear()
        query=self.Query()
        slots=self.inventory.wndItem
        size=player.INVENTORY_PAGE_SIZE
        if query:
            for index in range(size):
                vnum=player.GetItemIndex(self.inventory.inventoryPageIndex*size+index)
                if vnum and not self.Matches(vnum,query):
                    height=max(1,item.GetItemSize()[1])
                    self.hidden.update(range(index,min(size,index+height*5),5))
                    slots.ClearSlot(index)
        slots.RefreshSlot()
