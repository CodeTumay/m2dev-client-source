import net
import ui


ART="auto_hunt/"
BUTTONS="d:/ymir work/ui/public/"


class HuntWindow(ui.BoardWithTitleBar):
    MESSAGES={"started":"Oto av çalışıyor.","stopped":"Oto av durduruldu.","interrupted":"Karakterin durumu değişti. Oto av durdu.",
              "denied":"Bir hedef türü seç ve açık işlem pencerelerini kapat."}

    def __init__(self):
        super().__init__()
        self.AddFlag("movable")
        self.AddFlag("float")
        self.SetTitleName("Otomatik Av")
        self.SetCloseEvent(self.Hide)
        self.SetSize(260,314)
        self.SetCenterPosition()
        self.active=False
        self.options={"mobs":True,"stones":False,"potions":True}
        self.background=ui.ImageBox()
        self.background.SetParent(self)
        self.background.SetPosition(8,31)
        self.background.LoadImage(ART+"bg.tga")
        self.background.AddFlag("not_pick")
        self.background.Show()
        self.rangeLabel=self.Label(27,52,"")
        self.range=ui.SliderBar()
        self.range.SetParent(self)
        self.range.SetPosition(29,75)
        self.range.SetSliderPos(.50)
        self.range.SetEvent(ui.__mem_func__(self.Refresh))
        self.range.Show()
        self.checks={}
        self.labels=[]
        for row,(key,label) in enumerate((("mobs","Canavarları avla"),("stones","Metin taşlarını avla"),("potions","Mevcut otomatik potları aç"))):
            y=104+row*27
            check=ui.Button()
            check.SetParent(self)
            check.SetPosition(31,y)
            check.SetEvent(lambda option=key:self.Toggle(option))
            check.Show()
            self.checks[key]=check
            self.labels.append(self.Label(52,y+1,label))
        self.start=self.Button(22,209,"Başlat",self.Start)
        self.stop=self.Button(132,209,"Durdur",self.Stop)
        self.stateLabel=self.Label(23,251,"Oto av kapalı.")
        self.hint=self.Label(23,275,"Av, başlattığın noktanın çevresinde kalır.")
        self.Refresh()

    def Label(self,x,y,value):
        label=ui.TextLine()
        label.SetParent(self)
        label.SetPosition(x,y)
        label.SetText(value)
        label.AddFlag("not_pick")
        label.Show()
        return label

    def Button(self,x,y,label,event):
        button=ui.MakeButton(self,x,y,label,BUTTONS,"large_button_01.sub","large_button_02.sub","large_button_03.sub")
        button.SetText(label)
        button.SetEvent(event)
        return button

    def Radius(self):
        return 10+int(round(self.range.GetSliderPos()*50))

    def Toggle(self,key):
        if not self.active:
            self.options[key]=not self.options[key]
            self.Refresh()

    def Refresh(self):
        self.rangeLabel.SetText("Av menzili  %d"%self.Radius())
        for key,check in self.checks.items():
            picture=ART+("selected.tga" if self.options[key] else "unselected.tga")
            check.SetUpVisual(picture)
            check.SetOverVisual(picture)
            check.SetDownVisual(picture)
        (self.stop.Enable if self.active else self.stop.Disable)()
        (self.start.Disable if self.active else self.start.Enable)()

    def Open(self):
        self.Show()
        self.SetTop()
        net.SendChatPacket("/auto_hunt status")

    def Start(self):
        if not (self.options["mobs"] or self.options["stones"]):
            self.stateLabel.SetText("En az bir hedef türü seç.")
            return
        net.SendChatPacket("/auto_hunt start %d %d %d %d"%(self.Radius(),self.options["mobs"],self.options["stones"],self.options["potions"]))

    def Stop(self):
        net.SendChatPacket("/auto_hunt end")

    def SetState(self,active,code):
        self.active=active=="1"
        self.stateLabel.SetText(self.MESSAGES.get(code,"Oto av çalışıyor." if self.active else "Oto av kapalı."))
        self.Refresh()

    def OnPressEscapeKey(self):
        self.Hide()
        return True
