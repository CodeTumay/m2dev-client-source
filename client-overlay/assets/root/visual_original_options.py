import ui
import snd
import systemSetting

from classic_suite_ui import OPTIONS, NOTIFICATIONS, normalize
from visual_original_dungeon import button, image, text


ART='d:/ymir work/ui/game/advanced_game_options/'
CATEGORIES=(('Arayüz','interface'),('Oyun','game'),('Çevre','environment'),('Ses','sound'),('Dil','language'),('Performans','performance'))


class Options(ui.BoardWithTitleBar):
    def __init__(self,guide):
        super().__init__()
        self.guide=guide
        self.decor=[]
        self.controls=[]
        self.category=0
        self.background=image(self,ART+'background.png',10,33)
        self.SetSize(self.background.GetWidth()+21,self.background.GetHeight()+44)
        self.SetCenterPosition()
        self.SetTitleName('Gelişmiş Oyun Seçenekleri')
        self.SetCloseEvent(self.Close)
        self.AddFlag('movable')
        self.AddFlag('float')
        for widget,name in ((self.titleBar.imgLeft,'left'),(self.titleBar.imgCenter,'center'),(self.titleBar.imgRight,'right')):
            widget.LoadImage(ART+'panel_skin/titlebar_'+name+'.tga')
        self.titleBar.SetWidth(self.GetWidth()-15)
        self.decor.append(image(self,ART+'search_bg.png',16,37))
        self.input=ui.EditLine()
        self.input.SetParent(self)
        self.input.SetPosition(26,43)
        self.input.SetSize(145,16)
        self.input.SetMax(50)
        self.input.SetReturnEvent(self.Render)
        self.input.SetEscapeEvent(self.Close)
        self.input.Show()
        self.decor.append(button(self,182,39,ART+'panel_skin/search_',self.Render))
        self.decor.append(button(self,165,39,ART+'search_btn_x_',self.Clear,names=('0','1','2')))
        self.tabs=[]
        for index,(title,icon) in enumerate(CATEGORIES):
            tab=button(self,16,69+index*43,ART+'btn_cat_',lambda i=index:self.Select(i),names=('1','2','3'))
            self.decor.extend((image(tab,ART+'category_icons/'+icon+'.png',0,0),text(tab,53,12,title)))
            self.tabs.append(tab)
        self.decor.append(image(self,ART+'option_category.png',230,69))
        self.heading=text(self,245,75,'',0xffcab5a4,size='Tahoma:14b')

    def Select(self,index):
        self.category=index
        self.Clear()

    def Clear(self):
        self.input.SetText('')
        self.Render()

    def Open(self):
        self.Show()
        self.SetTop()
        self.Render()

    def Close(self):
        self.input.KillFocus()
        self.Hide()

    def OnPressEscapeKey(self):
        self.Close()
        return True

    def Render(self):
        for widget in self.controls:
            widget.Hide()
        self.controls=[]
        query=normalize(self.input.GetText().strip())
        self.heading.SetText('Arama Sonuçları' if query else CATEGORIES[self.category][0])
        for index,tab in enumerate(self.tabs):
            (tab.Down if index==self.category else tab.SetUp)()
        choices=[]
        for index,(name,getter,_) in enumerate(OPTIONS):
            choices.append((0 if index in (1,3) else 1,name,bool(getter()),lambda i=index:self.Toggle(i)))
        for name,category in NOTIFICATIONS:
            key=str(category)
            choices.append((0,name,self.guide.preferences.get(key,True),lambda k=key:self.TogglePreference(k,True)))
        choices.append((0,'Oyun Rehberi büyük yazı',self.guide.preferences.get('large_text',False),
                        lambda:self.TogglePreference('large_text',False)))
        filtered=[(name,enabled,event) for group,name,enabled,event in choices
                  if (query and query in normalize(name)) or (not query and group==self.category)]
        for index,(name,enabled,event) in enumerate(filtered):
            y=111+36*index
            self.controls.append(text(self,245,y+4,name,0xffcab5a4))
            toggle=ui.MakeButton(self,459,y,'','d:/ymir work/ui/public/','large_button_01.sub','large_button_02.sub','large_button_03.sub')
            toggle.SetText('Açık' if enabled else 'Kapalı')
            toggle.SetEvent(event)
            self.controls.append(toggle)
        if self.category==3 and not query:
            self.Volume('Müzik sesi',111,systemSetting.GetMusicVolume,systemSetting.SetMusicVolume,snd.SetMusicVolume)
            self.Volume('Efekt sesi',151,systemSetting.GetSoundVolume,systemSetting.SetSoundVolume,snd.SetSoundVolume)
        elif not filtered:
            self.controls.append(text(self,245,116,'Bu kategoride ayar bulunamadı.',0xffcab5a4))
        return True

    def Volume(self,label,y,getter,setter,apply):
        self.controls.append(text(self,245,y+4,label,0xffcab5a4))
        slider=ui.SliderBar()
        slider.SetParent(self)
        slider.SetPosition(400,y+4)
        slider.SetSliderPos(getter())
        slider.SetEvent(lambda:self.ChangeVolume(slider,setter,apply))
        slider.Show()
        self.controls.append(slider)

    def ChangeVolume(self,slider,setter,apply):
        value=slider.GetSliderPos()
        setter(value)
        apply(value)
        systemSetting.SaveConfig()

    def Toggle(self,index):
        self.guide.ToggleOption(index)
        self.Render()

    def TogglePreference(self,key,default):
        self.guide.TogglePreference(key,default)
        self.Render()
