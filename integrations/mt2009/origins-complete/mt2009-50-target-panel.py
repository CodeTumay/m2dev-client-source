import app
import chr
import grp
import item
import localeitemnames
import net
import nonplayer
import pack
import player
import ui
import wndMgr
from originsautohunt import words
from originsshortcutwidgets import button as base_button, text as base_text


def button(parent, x, y, label, event):
    control = base_button(parent, x, y, label, event)
    control.ButtonText.AddFlag('not_pick')
    return control


def text(parent, x, y, value):
    control = base_text(parent, x, y, value)
    control.AddFlag('not_pick')
    return control


LABELS = {
    'attack': ('Sald\xfdr\xfd de\xf0eri', 'Attack rating'),
    'weapon': ('Silah\xfdn rastgele hasar\xfd', 'Weapon damage roll'),
    'accuracy': ('\xddsabet ve ka\xe7\xfdnma', 'Accuracy and evasion'),
    'refine': ('Silah ve d\xfcz bonuslar', 'Weapon and flat bonuses'),
    'party': ('Grup sald\xfdr\xfd bonusu', 'Party attack bonus'),
    'bonuses': ('Birle\xfeik sald\xfdr\xfd bonuslar\xfd', 'Combined attack bonuses'),
    'defense': ('Hedef savunmas\xfd', 'Target defence'),
    'minimum': ('Alt hasar s\xfdn\xfdr\xfd', 'Minimum damage'),
    'range': ('Menzilli sald\xfdr\xfd de\xf0eri', 'Ranged attack rating'),
    'distance': ('Menzil etkisi', 'Distance modifier'),
    'input': ('Hasar\xfdn ilk de\xf0eri', 'Incoming damage'),
    'critical': ('Kritik vuru\xfe', 'Critical hit'),
    'modifiers': ('Etkin hasar \xe7arpanlar\xfd', 'Active damage modifiers'),
    'cap': ('Metin darbe s\xfdn\xfdr\xfd', 'Metin hit cap'),
    'health': ('Hedeften d\xfc\xfen can', 'Health removed'),
}


def rarity(rate):
    if rate < 0.1:
        return words('\xc7ok nadir', 'Very rare'), 0xffbe96ed
    if rate < 1.0:
        return words('Nadir', 'Rare'), 0xff8eabe4
    if rate < 10.0:
        return words('Seyrek', 'Uncommon'), 0xff99c7a0
    return words('Yayg\xfdn', 'Common'), 0xffc7cebd


class HitTable(ui.BoardWithTitleBar):
    WIDTH = 398
    HEIGHT = 352
    PAGE_SIZE = 12

    def __init__(self, close):
        ui.BoardWithTitleBar.__init__(self)
        self.AddFlag('float')
        self.SetSize(self.WIDTH, self.HEIGHT)
        self.SetTitleName(words('Vuru\xfe Hesab\xfd', 'Damage Calculation'))
        self.SetCloseEvent(close)
        self.frozen = False
        self.rows = []
        self.ready = []
        self.page = 0
        self.value = None
        self.headings = [text(self, x, 37, words(*title)) for x,title in (
            (17, ('Hesaplama a\xfeamas\xfd', 'Calculation step')), (215, ('\xd6nce', 'Before')),
            (274, ('De\xf0i\xfeim', 'Change')), (342, ('Sonra', 'After')))]
        self.lines = [tuple(text(self, x, 59+row*18, '') for x in (17,219,279,346)) for row in xrange(self.PAGE_SIZE)]
        self.total = text(self, 17, 283, '')
        self.freeze = button(self, 16, 310, words('Dondur', 'Freeze'), ui.__mem_func__(self.ToggleFreeze))
        self.previous = button(self, 204, 310, words('Geri', 'Previous'), ui.__mem_func__(self.Previous))
        self.next = button(self, 295, 310, words('\xddleri', 'Next'), ui.__mem_func__(self.Next))
        self.Refresh()
        self.Hide()

    def Reset(self):
        self.frozen = False
        self.freeze.SetText(words('Dondur', 'Freeze'))
        self.rows = []
        self.ready = []
        self.value = None
        self.page = 0
        self.Refresh()

    def ToggleFreeze(self):
        self.frozen = not self.frozen
        self.freeze.SetText(words('Devam et', 'Resume') if self.frozen else words('Dondur', 'Freeze'))

    def Begin(self):
        self.ready = []

    def Add(self, key, before, after):
        self.ready.append((key, int(before), int(after)))

    def Finish(self, amount):
        if not self.frozen:
            self.rows = self.ready
            self.value = int(amount)
            self.page = min(self.page, max(0, (len(self.rows)-1)//self.PAGE_SIZE))
            self.Refresh()

    def Previous(self):
        if self.page:
            self.page -= 1
            self.Refresh()

    def Next(self):
        if (self.page+1)*self.PAGE_SIZE < len(self.rows):
            self.page += 1
            self.Refresh()

    def Refresh(self):
        offset = self.page*self.PAGE_SIZE
        for index, fields in enumerate(self.lines):
            if offset+index >= len(self.rows):
                for control in fields:
                    control.SetText('')
                continue
            label,before,after = self.rows[offset+index]
            change = after-before
            values = (words(*LABELS.get(label, ('Hasar ayar\xfd', 'Damage adjustment'))), str(before), '%+d' % change, str(after))
            for control,value in zip(fields,values):
                control.SetText(value)
            fields[2].SetPackedFontColor(0xffa9cd91 if change>=0 else 0xffe7978b)
        if self.value is None:
            self.total.SetText(words('Tabloyu doldurmak i\xe7in hedefe vur.', 'Hit the selected target to fill the table.'))
        else:
            self.total.SetText(words('Toplam Hasar: %d', 'Total Damage: %d') % self.value)


class TargetInspect(ui.BoardWithTitleBar):
    WIDTH = 346
    HEIGHT = 490
    PAGE_SIZE = 5

    def __init__(self, anchor):
        from _weakref import proxy
        ui.BoardWithTitleBar.__init__(self)
        self.anchor = proxy(anchor)
        self.AddFlag('float')
        self.SetSize(self.WIDTH, self.HEIGHT)
        self.SetTitleName(words('Hedef Bilgisi', 'Target Info'))
        self.SetCloseEvent(ui.__mem_func__(self.Close))
        self.target_vid = 0
        self.race = 0
        self.hp = 0
        self.max_hp = 0
        self.drop_count = None
        self.next_refresh = 0
        self.records = []
        self.drops = []
        self.page = 0
        self.stats = [text(self, 16, y, '') for y in (37,57,76,95,114,133,152,170)]
        self.trace_button = button(self, 16, 192, words('Hasar Takibi', 'Damage Trace'), ui.__mem_func__(self.ToggleTrace))
        self.group = text(self, 16, 225, '')
        self.drops_title = text(self, 16, 251, '')
        self.drop_rows = []
        for index in xrange(self.PAGE_SIZE):
            y = 273 + index*34
            icon = ui.ExpandedImageBox()
            icon.SetParent(self)
            icon.SetPosition(18,y)
            name = text(self, 56, y, '')
            probability = text(self, 56, y+15, '')
            self.drop_rows.append((icon,name,probability))
        self.scroll = ui.ThinScrollBar()
        self.scroll.SetParent(self)
        self.scroll.SetPosition(self.WIDTH - 22, 270)
        self.scroll.SetScrollBarSize(169)
        self.scroll.SetScrollEvent(ui.__mem_func__(self.ScrollDrops))
        self.scroll.Hide()
        self.previous = button(self, 16, 453, words('Geri', 'Previous'), ui.__mem_func__(self.Previous))
        self.next = button(self, 243, 453, words('\xddleri', 'Next'), ui.__mem_func__(self.Next))
        self.drop_page = text(self, 153, 460, '')
        self.hit = HitTable(ui.__mem_func__(self.HideTrace))
        self.Hide()

    def Open(self, vid, race):
        self.target_vid, self.race = vid, race
        self.drops = []
        self.page = 0
        self.drop_count = None
        self.next_refresh = 0
        self.hit.Reset()
        self.hit.Hide()
        self.SetTitleName(words('Hedef Bilgisi', 'Target Info'))
        self.stats[0].SetText(nonplayer.GetMonsterName(race) or str(race))
        for field in self.stats[1:]:
            field.SetText('')
        self.group.SetText('')
        self.drops_title.SetText(words('D\xfc\xfe\xfc\xfe olas\xfdl\xfdklar\xfd', 'Drop chances'))
        self.RefreshDrops()
        self.MovePanels()
        self.Show()
        self.SetTop()

    def Close(self):
        self.HideTrace()
        self.target_vid = 0
        self.Hide()
        return True

    OnPressEscapeKey = Close

    def HideTrace(self):
        if self.hit.IsShow():
            net.SendChatPacket('/origins_trace off')
            self.hit.Hide()
            self.MovePanels()
        return True

    def ToggleTrace(self):
        if self.hit.IsShow():
            self.HideTrace()
        elif self.target_vid:
            self.hit.Reset()
            self.hit.Show()
            self.MovePanels()
            self.hit.SetTop()
            net.SendChatPacket('/origins_trace on')

    def MovePanels(self):
        if not self.target_vid:
            return
        anchor_x, anchor_y = self.anchor.GetGlobalPosition()
        x = max(4, min(anchor_x, wndMgr.GetScreenWidth()-self.WIDTH-4))
        y = anchor_y+self.anchor.GetHeight()+4
        if self.hit.IsShow():
            combined = self.WIDTH+self.hit.WIDTH+8
            x = max(4, min(x, wndMgr.GetScreenWidth()-combined-4))
            self.hit.SetPosition(x+self.WIDTH+8, y)
        self.SetPosition(x,y)

    def RefreshTarget(self, current_vid):
        if not self.IsShow():
            return
        if current_vid != self.target_vid or not self.anchor.IsShow():
            self.Close()
            return
        self.MovePanels()
        now = app.GetTime()
        if now >= self.next_refresh:
            self.next_refresh = now+3.0
            net.SendChatPacket('/origins_target_details 1' if self.drop_count is None else '/origins_target_details')
            if self.hit.IsShow():
                net.SendChatPacket('/origins_trace on')

    def Health(self, vid, hp, maximum):
        if int(vid)==self.target_vid:
            self.hp,self.max_hp=int(hp),int(maximum)
            self.stats[1].SetText(words('Can %d / %d', 'HP %d / %d') % (self.hp,self.max_hp))
            if chr.GetInstanceType(self.target_vid)==2 and self.max_hp>0:
                self.stats[5].SetText(words('Metin hasar s\xfdn\xfdr\xfd: %d / vuru\xfe', 'Metin damage cap: %d per hit') % max(1,self.max_hp//10))
                self.stats[5].SetPackedFontColor(0xffebad79)

    def TargetStats(self, vid, vnum, level, hp, defence, critical, pierce, fire, lightning, magic, wind, poison):
        if int(vid)!=self.target_vid:
            return
        self.stats[0].SetText('Lv. %s  %s' % (level, nonplayer.GetMonsterName(int(vnum)) or vnum))
        self.stats[2].SetText(words('Savunma %s   Kritik %s%%   Delici %s%%', 'Defence %s   Critical %s%%   Piercing %s%%') % (defence,critical,pierce))
        self.stats[3].SetText(words('Ate\xfe %s  \xdeim\xfeek %s  B\xfcy\xfc %s', 'Fire %s  Lightning %s  Magic %s') % (fire,lightning,magic))
        self.stats[4].SetText(words('R\xfczg\xe2r %s   Zehir %s', 'Wind %s   Poison %s') % (wind,poison))
        self.stats[6].SetText(words('Kritik bonusun %d%%   Delici bonusun %d%%', 'Your critical bonus %d%%   Piercing %d%%') % (
            player.GetStatus(player.POINT_CRITICAL_PCT), player.GetStatus(player.POINT_PENETRATE_PCT)))
        self.stats[7].SetText(words('Ortalama hasar %d%%   Beceri hasar\xfd %d%%', 'Average damage %d%%   Skill damage %d%%') % (
            player.GetStatus(player.POINT_NORMAL_HIT_DAMAGE_BONUS), player.GetStatus(player.POINT_SKILL_DAMAGE_BONUS)))
        self.records = []
        self.group.SetText(words('Hasar kayd\xfd bekleniyor', 'Waiting for damage'))

    def TargetDamage(self, vid, damage, name):
        if int(vid)==self.target_vid and len(self.records)<2:
            self.records.append('%s %s' % (name,damage))
            self.group.SetText(words('En y\xfcksek: ', 'Top damage: ') + '  |  '.join(self.records))

    def BeginLiveDrops(self, vid):
        if int(vid)==self.target_vid:
            self.drops = []

    def AddLiveDrop(self, vid, vnum, count, probability, source):
        if int(vid)==self.target_vid:
            self.drops.append((int(vnum),int(count),int(probability)/10000000.0))

    def EndLiveDrops(self, vid, count):
        if int(vid)==self.target_vid:
            self.drop_count = int(count)
            self.RefreshDrops()

    def BeginTrace(self, vid):
        if self.hit.IsShow() and int(vid)==self.target_vid:
            self.hit.Begin()

    def AddTrace(self, vid, key, before, after):
        if self.hit.IsShow() and int(vid)==self.target_vid:
            self.hit.Add(key,before,after)

    def EndTrace(self, vid, value):
        if self.hit.IsShow() and int(vid)==self.target_vid:
            self.hit.Finish(value)

    def Previous(self):
        if self.page:
            self.page -= 1
            self.RefreshDrops()

    def Next(self):
        if (self.page+1)*self.PAGE_SIZE<len(self.drops):
            self.page += 1
            self.RefreshDrops()

    def ScrollDrops(self):
        pages = (len(self.drops)+self.PAGE_SIZE-1)//self.PAGE_SIZE
        page = int(self.scroll.GetPos()*max(0,pages-1)+0.5)
        if page != self.page:
            self.page = page
            self.RefreshDrops()

    def RefreshDrops(self):
        self.drops_title.SetText(words('Canl\xfd d\xfc\xfe\xfc\xfe olas\xfdl\xfdklar\xfd', 'Live drop chances'))
        if self.drop_count==0:
            self.drops_title.SetText(words('Bu hedef i\xe7in d\xfc\xfe\xfc\xfe yok.', 'No drop entries for this target.'))
        offset=self.page*self.PAGE_SIZE
        for i,(icon,label,rate_label) in enumerate(self.drop_rows):
            icon.Hide()
            label.SetText('')
            rate_label.SetText('')
            if offset+i>=len(self.drops):
                continue
            vnum,count,rate=self.drops[offset+i]
            label.SetText('%s  x%d' % ((localeitemnames.GetTitle(vnum) or localeitemnames.UnknownTitle(vnum))[:35],count))
            rating,color=rarity(rate)
            chance=('%.7f' % rate).rstrip('0').rstrip('.')
            chance=chance.replace('.',',') if words('tr','en')=='tr' else chance
            rate_label.SetText('%s  /  %s%%' % (rating,chance))
            rate_label.SetPackedFontColor(color)
            item.SelectItem(vnum)
            path=item.GetIconImageFileName()
            if path and pack.Exist(path):
                icon.LoadImage(path)
                icon.SetScale(1.0,1.0)
                scale=24.0/max(24,icon.GetWidth(),icon.GetHeight())
                icon.SetScale(scale,scale)
                icon.Show()
        pages=max(1,(len(self.drops)+self.PAGE_SIZE-1)//self.PAGE_SIZE)
        self.drop_page.SetText('%d / %d' % (self.page+1,pages))
        if pages>1:
            self.scroll.SetMiddleBarSize(1.0/pages)
            self.scroll.SetPos(float(self.page)/(pages-1))
            self.scroll.Show()
        else:
            self.scroll.Hide()
