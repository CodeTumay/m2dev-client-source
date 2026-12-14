import app
import chat
import io
import item
import json
import net
import nonplayer
import player
import systemSetting
import ui
import uiCommon
import uiToolTip


PUBLIC="d:/ymir work/ui/public/"
ART="d:/ymir work/ui/game/"
SECTIONS=("Wiki","Zindan","Envanter","Biyolog","Seçenekler","Lonca","Sohbet","Sıralama")
DUNGEONS={66:"Şeytan Kulesi",216:"Şeytan Katakombu",208:"Ejderha Odası",351:"Razador",352:"Nemere"}
PAGE_ART={0:"wiki/layout/button_wiki_small_norm.png",6:"whisper/player_icon_mini.png",7:"ranking/subcategory_norm.png"}
NOTICES={"slow":"Biraz bekleyip tekrar dene.","unavailable":"Veri alınamadı.","sorted":"Envanter sıralandı.","merged":"Uyumlu yığınlar birleştirildi.",
         "no_stacks":"Birleştirilebilecek yığın bulunamadı.","inventory_busy":"İşlem pencerelerini kapat veya kilitli eşyaları kontrol et.",
         "inventory_space":"Sıralama için yeterli yerleşim alanı bulunamadı.","guild_applied":"Lonca başvurusu kaydedildi.",
         "guild_denied":"Lonca başvurusu işlenemedi.","guild_member":"Bu işlem loncasız karakterlere açık.","guild_withdrawn":"Başvuru geri çekildi.",
         "guild_leader":"Bu işlem lonca liderine açık.","guild_online":"Davet için başvuran aynı oyun bölümünde çevrimiçi olmalı.",
         "guild_rejected":"Başvuru reddedildi."}
BIO_STATES={"waiting":"Kilitli","active":"Teslim aşaması","complete":"Tamamlandı","key":"Ruh taşı aşaması","reward":"Ödül hazır"}
RANKS=("Piyon","Güçlü Piyon","Şövalye","Güçlü Şövalye","Boss","Kral")
OPTIONS=(
    ("Hasar yazıları",systemSetting.IsShowDamage,systemSetting.SetShowDamageFlag),
    ("Karakter adları",systemSetting.IsAlwaysShowName,systemSetting.SetAlwaysShowNameFlag),
    ("Pazar tabelaları",systemSetting.IsShowSalesText,systemSetting.SetShowSalesTextFlag),
    ("Sohbeti göster",systemSetting.IsViewChat,systemSetting.SetViewChatFlag),
)
NOTIFICATIONS=(("Sistem bildirimleri",chat.CHAT_TYPE_INFO),("Duyurular",chat.CHAT_TYPE_NOTICE),("Bağırma",chat.CHAT_TYPE_SHOUT))
PREFERENCES="config/classic_options.json"


def preferences():
    try:
        with io.open(PREFERENCES,"r",encoding="utf-8") as settings:
            data=json.load(settings)
        return data if isinstance(data,dict) else {}
    except (OSError,ValueError):
        return {}


def apply_notifications(settings):
    for _,mode in NOTIFICATIONS:
        if settings.get(str(mode),True):
            chat.EnableChatMode(chat.CHAT_SET_CHAT_WINDOW,mode)
        else:
            chat.DisableChatMode(chat.CHAT_SET_CHAT_WINDOW,mode)


def decode(value):
    return bytes.fromhex(value).decode("utf-8","replace")


def time_text(seconds):
    seconds=int(seconds)
    return "%02d:%02d:%02d"%(seconds//3600,seconds//60%60,seconds%60) if seconds else "Hazır"


def item_name(vnum):
    item.SelectItem(int(vnum))
    return item.GetItemName() or "#%s"%vnum


def tr_en(tr,en):
    return en if app.GetLocalePath().rstrip("/").split("/")[-1].lower()=="en" else tr


_SEARCH_MAP=str.maketrans("ışçğöü","iscgou")

def normalize(value):
    return value.replace("İ","i").casefold().translate(_SEARCH_MAP)


class Window(ui.BoardWithTitleBar):
    WIDTH=667
    HEIGHT=442
    RESULTS=10

    def __init__(self, interface=None):
        super().__init__()
        self.interface=interface
        self.SetSize(self.WIDTH,self.HEIGHT)
        self.SetCenterPosition()
        self.SetTitleName("Oyun Rehberi")
        self.SetCloseEvent(self.Close)
        self.AddFlag("movable")
        self.AddFlag("float")
        self.section=0
        self.page=1
        self.last=1
        self.total=0
        self.dataset=""
        self.expected=""
        self.responsePage=1
        self.rows=[]
        self.actions=[]
        self.selected=None
        self.wikiType="items"
        self.rankType="level"
        self.guildType="guilds"
        self.applicants=[]
        self.query=""
        self.wiki=None
        self.inventory=False
        self.whispers=[]
        self.pending=None
        self.preferences=preferences()
        self.tooltip=uiToolTip.ItemToolTip()
        self.dialog=None
        self.tabs=[self.Button(16+(i%4)*161,35+(i//4)*24,name,lambda section=i:self.OpenSection(section)) for i,name in enumerate(SECTIONS)]
        self.input=ui.EditLine()
        self.input.SetParent(self)
        self.input.SetPosition(24,94)
        self.input.SetSize(235,20)
        self.input.SetMax(50)
        self.input.SetReturnEvent(ui.__mem_func__(self.Search))
        self.input.SetEscapeEvent(ui.__mem_func__(self.Close))
        self.input.Hide()
        self.find=self.Button(245,88,"Ara",self.Search)
        self.modeButtons=[self.Button(348+i*99,88,"",lambda index=i:self.Mode(index)) for i in range(3)]
        self.heading=self.Line(22,121,"")
        self.pageArt=ui.ExpandedImageBox()
        self.pageArt.SetParent(self)
        self.pageArt.SetPosition(587,117)
        self.pageArt.AddFlag("not_pick")
        self.labels=[self.Line(27,144+i*21,"") for i in range(self.RESULTS)]
        self.rowButtons=[self.Button(533,140+i*21,"Aç",lambda row=i:self.ActOnRow(row)) for i in range(self.RESULTS)]
        self.previous=self.Button(23,366,"Önceki",lambda:self.Goto(self.page-1))
        self.next=self.Button(127,366,"Sonraki",lambda:self.Goto(self.page+1))
        self.pageLabel=self.Line(238,372,"")
        self.status=self.Line(22,412,"")
        self.back=None
        self.ApplyTextSize()

    def Line(self,x,y,value):
        line=ui.TextLine()
        line.SetParent(self)
        line.SetPosition(x,y)
        line.SetText(value)
        line.AddFlag("not_pick")
        line.Show()
        return line

    def Button(self,x,y,title,event):
        button=ui.MakeButton(self,x,y,title,PUBLIC,"large_button_01.sub","large_button_02.sub","large_button_03.sub")
        button.SetText(title)
        button.SetEvent(event)
        return button

    def Close(self):
        self.input.KillFocus()
        self.tooltip.HideToolTip()
        self.CloseDialog()
        self.Hide()

    def OnPressEscapeKey(self):
        self.Close()
        return True

    def OnUpdate(self):
        if self.pending and app.GetTime()>self.pending:
            self.pending=None
            self.status.SetText("Sunucu yanıt vermedi.")

    def OpenSection(self,section=0):
        self.section=section
        self.query=""
        self.selected=None
        self.input.SetText("")
        self.input.KillFocus()
        self.status.SetText("")
        self.Show()
        self.SetTop()
        self.RefreshPage(1)

    def RefreshPage(self,page):
        self.page=page
        self.expected=""
        self.pending=None
        self.pageArt.Hide()
        if self.section in PAGE_ART:
            self.pageArt.LoadImage(ART+PAGE_ART[self.section])
            width=max(1,self.pageArt.GetWidth())
            height=max(1,self.pageArt.GetHeight())
            scale=min(54.0/width,19.0/height,1.0)
            self.pageArt.SetScale(scale,scale)
            self.pageArt.Show()
        showSearch=self.section in (0,2,6)
        for widget in (self.input,self.find):
            (widget.Show if showSearch else widget.Hide)()
        for index,button in enumerate(self.modeButtons):
            modes={0:("Eşya","Canavar","Metin"),1:("Yenile",),2:("Sırala","Birleştir","Envanter"),3:("Yenile",),
                   4:("Sistem",),5:("Loncalar","Başvurular","Loncam"),6:("Sohbet Logu","Fısıltılar"),7:("Seviye","Lonca","Zindan")}.get(self.section,())
            if index<len(modes):
                button.SetText(modes[index])
                button.Show()
            else:
                button.Hide()
        if self.section==0:
            self.Wiki(page)
        elif self.section==2:
            self.Inventory(page)
        elif self.section==4:
            self.ShowOptions()
        elif self.section==6:
            self.Whispers(page)
        else:
            kind={1:"dungeon",3:"bio",5:self.guildType,7:self.rankType}[self.section]
            self.expected="applicants" if kind=="applications" else kind
            self.Render(SECTIONS[self.section],[],1,0)
            self.Request(kind,page)

    def Request(self,action,argument=1):
        self.pending=app.GetTime()+7
        net.SendChatPacket("/classic %s %d"%(action,argument))

    def Search(self):
        self.query=self.input.GetText().strip()
        self.selected=None
        self.RefreshPage(1)
        return True

    def Mode(self,index):
        if self.section==0:
            self.wikiType=("items","mobs","stones")[index]
            self.selected=None
            self.RefreshPage(1)
        elif self.section in (1,3):
            self.RefreshPage(1)
        elif self.section==2:
            if index==2:
                if self.interface and self.interface.wndInventory:
                    self.interface.wndInventory.Show()
                    self.interface.wndInventory.SetTop()
            else:
                self.Confirm("Envanter %s?"%("sıralansın mı" if index==0 else "yığınları birleştirilsin mi"),lambda:self.Request("sort" if index==0 else "merge"))
        elif self.section==4 and self.interface:
            self.interface.OpenSystemDialog()
        elif self.section==5:
            if index==2:
                if self.interface and self.interface.wndGuild:
                    self.interface.wndGuild.Show()
                    self.interface.wndGuild.SetTop()
            else:
                self.guildType="guilds" if index==0 else "applications"
                self.RefreshPage(1)
        elif self.section==6:
            if index==0 and self.interface and self.interface.wndChatLog:
                self.interface.wndChatLog.Show()
                self.interface.wndChatLog.SetTop()
            else:
                self.Whispers(1)
        elif self.section==7:
            self.rankType=("level","guild","dungeonrank")[index]
            self.RefreshPage(1)

    def Goto(self,page):
        if 1<=page<=self.last and page!=self.page:
            if self.section==5 and self.expected=="applicants":
                self.RenderApplicants(page)
            else:
                self.RefreshPage(page)

    def Render(self,heading,rows,page,total):
        self.heading.SetText(heading)
        self.actions=[entry[1] for entry in rows[:self.RESULTS]]
        self.page=int(page)
        limit=25 if self.expected in ("guilds","level","guild","dungeonrank") else 1000
        self.last=max(1,min(limit,(int(total)+self.RESULTS-1)//self.RESULTS))
        self.pageLabel.SetText("%d / %d"%(self.page,self.last))
        for index,(line,button) in enumerate(zip(self.labels,self.rowButtons)):
            if index>=len(rows):
                line.SetText("")
                button.Hide()
                continue
            value,action,title=rows[index]
            line.SetText(value)
            if action:
                button.SetText(title)
                button.Show()
            else:
                button.Hide()
        (self.previous.Enable if self.page>1 else self.previous.Disable)()
        (self.next.Enable if self.page<self.last else self.next.Disable)()

    def ActOnRow(self,index):
        if index<len(self.actions) and self.actions[index]:
            self.actions[index]()

    def Confirm(self,title,event):
        self.CloseDialog()
        self.dialog=uiCommon.QuestionDialog()
        self.dialog.SetText(title)
        self.dialog.SetAcceptEvent(lambda:self.Accept(event))
        self.dialog.SetCancelEvent(ui.__mem_func__(self.CloseDialog))
        self.dialog.Open()

    def Accept(self,event):
        self.CloseDialog()
        event()

    def CloseDialog(self):
        if self.dialog:
            self.dialog.Close()
            self.dialog=None

    def Data(self):
        if self.wiki is None:
            import classic_wiki_data
            self.wiki=classic_wiki_data
            if tr_en(False,True):
                # Copy only translated rows. Do not mutate the shared data module.
                self.wiki=type("LocalizedWiki",(),{k:v for k,v in vars(classic_wiki_data).items() if k.isupper()})()
                self.wiki.MOBS={k:(nonplayer.GetMonsterName(k) or row[0],)+row[1:]
                                for k,row in classic_wiki_data.MOBS.items()}
                self.wiki.ITEMS={k:(item_name(k),)+row[1:] for k,row in classic_wiki_data.ITEMS.items()}
        return self.wiki

    def Wiki(self,page):
        data=self.Data()
        if self.selected:
            self.WikiDetail(page)
            return
        query=normalize(self.query.lstrip('#'))
        catalog=data.ITEMS if self.wikiType=="items" else data.MOBS
        rows=[]
        for vnum,details in catalog.items():
            if self.wikiType=="stones" and details[3]!=2 or self.wikiType=="mobs" and details[3]!=0:
                continue
            if self.wikiType=="bosses" and (details[3]!=0 or details[2]<4):
                continue
            label=details[0]
            if query and query not in normalize(label) and query!=str(vnum):
                continue
            rows.append(("%s   #%s"%(label,vnum),lambda category=self.wikiType,value=vnum:self.SelectWiki(category,value),tr_en('İncele','View')))
        offset=(page-1)*self.RESULTS
        self.Render(tr_en('Eşya, yaratık ve Metin rehberi','Items, monsters and Metin stones'),rows[offset:offset+self.RESULTS],page,len(rows))

    def SelectWiki(self,category,vnum):
        self.selected=(category,vnum)
        self.WikiDetail(1)

    def WikiDetail(self,page):
        data=self.Data()
        category,vnum=self.selected
        entries=[(tr_en('Arama sonuçları','Search results'),lambda:self.BackWiki(),tr_en('Geri','Back'))]
        if category=="items":
            name,kind,sub,size,refine,upgrade=data.ITEMS[vnum]
            heading="%s  ·  #%d"%(name,vnum)
            if upgrade and upgrade in data.ITEMS:
                recipe=data.REFINES.get(refine,())
                if recipe:
                    chance,cost,*materials=recipe
                    entries.append((tr_en('Yükseltme  %s  ·  %s Yang  ·  Taban başarı %%%d','Upgrade  %s  ·  %s Yang  ·  Success %d%%')%(item_name(upgrade),format(cost,','),chance),lambda:self.SelectWiki("items",upgrade),tr_en('İncele','View')))
                    for material,count in zip(materials[::2],materials[1::2]):
                        if material in data.ITEMS and count:
                            entries.append((tr_en('Gerekli   %dx %s','Required   %dx %s')%(count,item_name(material)),lambda m=material:self.SelectWiki("items",m) if m in data.ITEMS else None,tr_en('İncele','View')))
            for mob in data.ITEM_DROPS.get(vnum,()):
                if mob not in data.MOBS:
                    continue
                entries.append((tr_en('Düşüren   %s','Dropped by   %s')%data.MOBS[mob][0],lambda m=mob:self.SelectWiki("mobs",m),tr_en('İncele','View')))
            for rank,low,high in data.COMMON_BY_ITEM.get(vnum,()):
                if not 0<=rank<len(RANKS):
                    continue
                entries.append((tr_en('Genel ganimet   %s  ·  Oyuncu seviyesi %d–%d','Common loot   %s  ·  Player level %d–%d')%(tr_en(RANKS[rank],("Pawn","Elite pawn","Knight","Elite knight","Boss","King")[rank]),low,high),None,""))
        else:
            name,level,rank,kind,exp,hp,_=data.MOBS[vnum]
            heading=tr_en('%s   Seviye %d  ·  HP %s  ·  Taban EXP %s','%s   Level %d  ·  HP %s  ·  Base EXP %s')%(name,level,format(hp,','),format(exp,','))
            for drop in data.MOB_DROPS.get(vnum,()):
                if drop not in data.ITEMS:
                    continue
                entries.append((tr_en('Ganimet   %s','Loot   %s')%data.ITEMS[drop][0],lambda d=drop:self.SelectWiki("items",d),tr_en('İncele','View')))
            for drop,low,high in data.COMMON_BY_RANK.get(rank,()):
                if drop not in data.ITEMS:
                    continue
                entries.append((tr_en('Genel   %s  ·  Oyuncu seviyesi %d–%d','Common   %s  ·  Player level %d–%d')%(data.ITEMS[drop][0],low,high),lambda d=drop:self.SelectWiki("items",d),tr_en('İncele','View')))
        offset=(page-1)*self.RESULTS
        self.Render(heading,entries[offset:offset+self.RESULTS],page,len(entries))

    def BackWiki(self):
        self.selected=None
        self.Wiki(1)

    def Inventory(self,page):
        query=normalize(self.query.lstrip('#'))
        rows=[]
        for cell in range(player.INVENTORY_PAGE_SIZE*player.INVENTORY_PAGE_COUNT):
            vnum=player.GetItemIndex(cell)
            if not vnum:
                continue
            name=item_name(vnum)
            if query and query not in normalize(name) and query!=str(vnum):
                continue
            count=player.GetItemCount(cell)
            rows.append(("%02d   %s  ×%d"%(cell+1,name,count),lambda cell=cell:self.OpenInventoryCell(cell),tr_en('Konum','Locate')))
        offset=(page-1)*self.RESULTS
        self.Render(tr_en('Envanter arama','Inventory search'),rows[offset:offset+self.RESULTS],page,len(rows))

    def OpenInventoryCell(self,cell):
        if self.interface and self.interface.wndInventory:
            inventory=self.interface.wndInventory
            inventory.Show()
            inventory.SetInventoryPage(cell//player.INVENTORY_PAGE_SIZE)
            inventory.SetTop()
        self.tooltip.SetInventoryItem(cell)

    def ShowOptions(self):
        rows=[]
        for index,(name,getter,setter) in enumerate(OPTIONS):
            enabled=bool(getter())
            rows.append(("%s   %s"%(name,"Açık" if enabled else "Kapalı"),lambda i=index:self.ToggleOption(i),"Değiştir"))
        for name,mode in NOTIFICATIONS:
            key=str(mode)
            value="Açık" if self.preferences.get(key,True) else "Kapalı"
            rows.append(("%s   %s"%(name,value),lambda k=key:self.TogglePreference(k,True),"Değiştir"))
        size="Büyük" if self.preferences.get("large_text",False) else "Normal"
        rows.append(("Oyun Rehberi yazıları   %s"%size,lambda:self.TogglePreference("large_text",False),"Değiştir"))
        self.Render("Görünüm ve bildirim seçenekleri",rows,1,len(rows))

    def ApplyTextSize(self):
        for line in (self.heading,*self.labels,self.pageLabel,self.status):
            if self.preferences.get("large_text",False):
                line.SetFontName("Arial:16")
            else:
                line.SetDefaultFontName()

    def TogglePreference(self,key,default):
        self.preferences[key]=not self.preferences.get(key,default)
        self.ApplyTextSize()
        if self.interface:
            apply_notifications(self.preferences)
        try:
            with io.open(PREFERENCES,"w",encoding="utf-8") as settings:
                json.dump(self.preferences,settings)
        except OSError:
            self.status.SetText("Ayar bu oturum boyunca uygulanacak.")
        self.ShowOptions()

    def ToggleOption(self,index):
        _,getter,setter=OPTIONS[index]
        setter(not getter())
        if hasattr(systemSetting,"SaveConfig"):
            systemSetting.SaveConfig()
        self.ShowOptions()

    def RecordWhisper(self,mode,name,line):
        self.whispers.append((name,line.replace("\n"," "),mode=="out"))
        self.whispers=self.whispers[-200:]
        if self.section==6 and self.IsShow():
            self.Whispers(1)

    def Whispers(self,page):
        query=normalize(self.query)
        rows=[("%s %s  ·  %s"%("→" if outgoing else "←",name,line[:65]),lambda n=name:self.Whisper(n),"Fısılda") for name,line,outgoing in reversed(self.whispers)
              if not query or query in normalize(name+" "+line)]
        offset=(page-1)*self.RESULTS
        self.Render("Bu oturumun fısıltı geçmişi",rows[offset:offset+self.RESULTS],page,len(rows))

    def Whisper(self,name):
        if self.interface:
            self.interface.OpenWhisperDialog(name)

    def ServerBegin(self,kind,page,total):
        self.dataset=kind
        self.rows=[]
        self.responsePage=int(page)
        self.total=int(total)

    def ServerRank(self,rank,name,primary,extra):
        self.rows.append(("%s.   %s   %s   ·   %s"%(rank,decode(name),primary,extra),None,""))

    def ServerBio(self,level,vnum,amount,key,count,owned,left,state):
        target=item_name(key if state=="key" and int(key) else vnum)
        value="Seviye %s  ·  %s  ·  %s/%s  ·  Çantada %s  ·  %s"%(level,target,count,amount,owned,time_text(left))
        if state in ("key","complete","reward","waiting"):
            value="Seviye %s  ·  %s  ·  %s"%(level,target,BIO_STATES[state])
        self.rows.append((value,None,""))

    def ServerDungeon(self,dungeon,level,ticket,count,left,clears,best):
        requirement="Seviye %s"%level if int(level) else "Görev girişi"
        if int(ticket) and int(count):
            requirement+="  ·  %s× %s"%(count,item_name(ticket))
        value="%s  ·  %s  ·  %s"%(DUNGEONS.get(int(dungeon),dungeon),requirement,time_text(left))
        self.rows.append((value,lambda c=clears,b=best:self.SetDungeonStats(c,b),"İstatistik"))

    def SetDungeonStats(self,clears,best):
        self.status.SetText("Tamamlama %s   ·   En iyi süre %s"%(clears,time_text(best) if int(best) else "—"))

    def ServerGuild(self,guild,name,level,score,empire,members):
        label=decode(name)
        value="%s   ·   Seviye %s   ·   %s üye   ·   %s puan"%(label,level,members,score)
        self.rows.append((value,lambda id=int(guild),n=label:self.GuildApply(id,n),"Başvur"))

    def GuildApply(self,id,name):
        self.Confirm("%s loncasına başvurulsun mu?"%name,lambda:self.Request("apply",id))

    def ServerApplicant(self,pid,name,level,stamp):
        label=decode(name)
        self.rows.append(("%s   ·   Seviye %s"%(label,level),lambda id=int(pid),n=label:self.GuildApplicant(id,n),"Yönet"))

    def GuildApplicant(self,id,name):
        self.CloseDialog()
        self.dialog=uiCommon.QuestionDialog()
        self.dialog.SetText("%s için başvuru işlemi"%name)
        self.dialog.SetAcceptText("Davet et")
        self.dialog.SetCancelText("Reddet")
        self.dialog.SetAcceptEvent(lambda:self.Accept(lambda:self.Request("invite",id)))
        self.dialog.SetCancelEvent(lambda:self.Accept(lambda:self.Request("reject",id)))
        self.dialog.Open()

    def ServerEnd(self,kind):
        if kind!=self.dataset or kind!=self.expected:
            return
        self.pending=None
        if kind=="applicants":
            self.applicants=self.rows[:]
            self.RenderApplicants(1)
        else:
            self.Render(SECTIONS[self.section],self.rows,self.responsePage,self.total)
        if not self.rows:
            self.status.SetText("Gösterilecek kayıt yok.")

    def RenderApplicants(self,page):
        offset=(page-1)*self.RESULTS
        self.Render("Lonca başvuruları",self.applicants[offset:offset+self.RESULTS],page,len(self.applicants))

    def Notice(self,code):
        self.pending=None
        self.status.SetText(NOTICES.get(code,"İşlem tamamlanamadı."))
        if self.section==2 and code in ("sorted","merged"):
            self.Inventory(1)
