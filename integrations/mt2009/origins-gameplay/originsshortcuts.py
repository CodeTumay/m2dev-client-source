import app
import item
import nonplayer
import net
import ui
import wndMgr
import localeitemnames
from originsautohunt import words
from originswikidata import MOBS, DROPS


def button(parent, x, y, label, callback):
    control = ui.Button()
    control.SetParent(parent)
    control.SetPosition(x, y)
    for set_image, suffix in ((control.SetUpVisual, '01'), (control.SetOverVisual, '02'), (control.SetDownVisual, '03')):
        set_image('d:/ymir work/ui/public/large_button_%s.sub' % suffix)
    control.SetText(label)
    control.SetEvent(callback)
    control.Show()
    return control


def text(parent, x, y, value):
    line = ui.TextLine()
    line.SetParent(parent)
    line.SetPosition(x, y)
    line.SetText(value)
    line.Show()
    return line


class Wiki(ui.BoardWithTitleBar):
    PAGE_SIZE = 13

    def __init__(self):
        ui.BoardWithTitleBar.__init__(self)
        self.SetSize(440, 372)
        self.SetCenterPosition()
        self.AddFlag('float')
        self.AddFlag('movable')
        self.SetTitleName(words('Golden Age Wiki', 'Golden Age Wiki'))
        self.SetCloseEvent(ui.__mem_func__(self.Close))
        self.category = 'mob'
        self.page = 0
        self.rows = []
        self.target_vid = 0
        self.damage_rows = []
        self.target_rows = []
        self.next_refresh = 0
        self.bar = ui.SlotBar()
        self.bar.SetParent(self)
        self.bar.SetPosition(16, 72)
        self.bar.SetSize(400, 21)
        self.bar.Show()
        self.entry = ui.EditLine()
        self.entry.SetParent(self.bar)
        self.entry.SetPosition(4, 3)
        self.entry.SetSize(388, 16)
        self.entry.SetMax(40)
        self.entry.SetReturnEvent(ui.__mem_func__(self.Search))
        self.entry.SetEscapeEvent(ui.__mem_func__(self.Close))
        self.entry.Show()
        self.tabs = []
        for index, (category, label) in enumerate((('mob', words('Canavarlar', 'Monsters')), ('item', words('E\xfeyalar', 'Items')), ('guide', words('Rehber', 'Guide')))):
            control = button(self, 16 + 94 * index, 38, label, ui.__mem_func__(self.Select))
            control.SAFE_SetEvent(self.Select, category)
            self.tabs.append(control)
        self.lines = [text(self, 18, 109 + i * 16, '') for i in xrange(self.PAGE_SIZE)]
        self.previous = button(self, 16, 336, words('Geri', 'Previous'), ui.__mem_func__(self.Previous))
        self.next = button(self, 329, 336, words('\xddleri', 'Next'), ui.__mem_func__(self.Next))
        self.page_label = text(self, 202, 343, '')
        self.Select('mob')
        self.Hide()

    def Toggle(self):
        if self.IsShow():
            self.Close()
        else:
            self.Show()
            self.SetTop()

    def Close(self):
        self.target_vid = 0
        self.entry.KillFocus()
        self.Hide()
        return True

    OnPressEscapeKey = Close

    def Select(self, category):
        self.target_vid = 0
        self.category = category
        self.entry.SetText('')
        self.entry.SetPlaceholder(words('Ad veya kod yaz, Enter tu\xfeuna bas', 'Enter a name or ID, then press Enter'))
        self.Search()

    def Search(self):
        query = self.entry.GetText().strip()
        if self.category == 'guide':
            self.ShowRows([
                words('1\x969  Birinci k\xf6y: yabani k\xf6pek, kurt ve ba\xfelang\xfd\xe7 g\xf6revleri.', '1\x969  First village: wild dogs, wolves and starter quests.'),
                words('10\x9620  Birinci k\xf6y: ay\xfd, kaplan ve yaban domuzu.', '10\x9620  First village: bears, tigers and wild boars.'),
                words('20+  \xddkinci k\xf6y, Vad\xfd, \xc7\xf6l, Tap\xfdnak ve \xd6r\xfcmcek Zindan\xfd.', '20+  Second village, Valley, Desert, Temple and Spider Dungeon.'),
                words('Geli\xfeim ve biyolog g\xf6revlerini g\xf6rev listesinden takip et.', 'Follow progression and biologist quests in the quest log.'),
                words('Pazar ve Pazar Arama pencereleri alt k\xfdsayol sat\xfdr\xfdndad\xfdr.', 'Use the shortcut row below to open Shop or Market Search.'),
            ])
        elif self.category == 'item':
            if not query:
                self.ShowRows([words('E\xfeya ad\xfd veya kodu ile ara.', 'Search by item name or ID.')])
                return
            vnums = [int(query)] if query.isdigit() and len(query) <= 9 else localeitemnames.FindVnumsByTitle(query, 52)
            rows = ['%s  #%d' % (name, vnum) for vnum in vnums for name in [localeitemnames.GetTitle(vnum)] if name]
            self.ShowRows(rows)
        elif query.isdigit() and len(query) <= 9 and int(query) in MOBS:
            self.ShowMob(int(query))
        else:
            vnums = sorted(MOBS) if not query else [vnum for vnum in sorted(MOBS) if query.lower() in (nonplayer.GetMonsterName(vnum) or '').lower()]
            self.ShowRows(['%s  #%d' % (name, vnum) for vnum in vnums for name in [nonplayer.GetMonsterName(vnum)] if name])

    def ShowMob(self, vnum):
        self.category = 'mob'
        self.entry.SetText(str(vnum))
        values = MOBS.get(vnum)
        if not values:
            self.ShowRows([words('Bu hedef i\xe7in veri yok.', 'No data for this target.')])
            return
        level, exp, hp, defence, low, high = values
        rows = [(nonplayer.GetMonsterName(vnum) or '') + '  #%d' % vnum,
                words('Seviye %d | HP %d | Savunma %d', 'Level %d | HP %d | Defence %d') % (level, hp, defence),
                words('Baz EXP %d | Baz Yang %d\x96%d', 'Base EXP %d | Base Yang %d\x96%d') % (exp, low, high)]
        if DROPS.get(vnum):
            rows.append(words('Kay\xfdtl\xfd e\xfeya d\xfc\xfe\xfc\xfeleri', 'Documented item drops'))
            rows.extend('%s  #%d' % (name, code) for code in DROPS[vnum] for name in [localeitemnames.GetTitle(code)] if name)
        self.ShowRows(rows)

    def OpenMob(self, vnum, vid=0):
        self.ShowMob(vnum)
        self.target_vid = vid
        self.next_refresh = 0
        self.Show()
        self.SetTop()

    def RefreshTarget(self, current_vid, request):
        if self.target_vid and self.IsShow():
            if current_vid != self.target_vid:
                self.target_vid = 0
            elif app.GetTime() >= self.next_refresh:
                self.next_refresh = app.GetTime() + 3.0
                request('/origins_target_details')

    def TargetStats(self, vid, vnum, level, hp, defence, critical, pierce, fire, lightning, magic, wind, poison):
        if not self.IsShow() or int(vid) != self.target_vid:
            return
        self.target_rows = [
            (nonplayer.GetMonsterName(int(vnum)) or '') + '  #' + vnum,
            words('Seviye %s | HP %s | Savunma %s', 'Level %s | HP %s | Defence %s') % (level, hp, defence),
            words('Kritik %s%% | Delici %s%%', 'Critical %s%% | Piercing %s%%') % (critical, pierce),
            words('Ate\xfe %s | \xd9im\xfeek %s | B\xfcy\xfc %s | R\xfczg\xe2r %s | Zehir %s',
                  'Fire %s | Lightning %s | Magic %s | Wind %s | Poison %s') % (fire, lightning, magic, wind, poison),
            words('Hasar D\xf6k\xfcm\xfc', 'Damage Breakdown'),
        ]
        self.damage_rows = []
        self.SyncTargetRows(vnum)

    def TargetDamage(self, vid, damage, player_name):
        if not self.IsShow() or int(vid) != self.target_vid:
            return
        if len(self.damage_rows) < 10:
            self.damage_rows.append('%s   %s' % (player_name, damage))
        self.SyncTargetRows(self.entry.GetText())

    def SyncTargetRows(self, vnum):
        rows = self.target_rows + self.damage_rows
        drops = DROPS.get(int(vnum)) if vnum.isdigit() else None
        if drops:
            rows.append(words('Kay\xfdtl\xfd e\xfeya d\xfc\xfe\xfc\xfeleri', 'Documented item drops'))
            rows.extend('%s  #%d' % (name, code) for code in drops for name in [localeitemnames.GetTitle(code)] if name)
        self.rows = rows
        self.page = min(self.page, (len(rows) - 1) // self.PAGE_SIZE)
        self.RefreshRows()

    def ShowRows(self, rows):
        self.rows = rows or [words('Sonu\xe7 bulunamad\xfd.', 'No results found.')]
        self.page = 0
        self.RefreshRows()

    def RefreshRows(self):
        offset = self.page * self.PAGE_SIZE
        for i, line in enumerate(self.lines):
            line.SetText(self.rows[offset + i][:68] if offset + i < len(self.rows) else '')
        self.page_label.SetText('%d / %d' % (self.page + 1, max(1, (len(self.rows) + self.PAGE_SIZE - 1) // self.PAGE_SIZE)))

    def Previous(self):
        if self.page:
            self.page -= 1
            self.RefreshRows()

    def Next(self):
        if (self.page + 1) * self.PAGE_SIZE < len(self.rows):
            self.page += 1
            self.RefreshRows()


class Rankings(ui.BoardWithTitleBar):
    def __init__(self):
        ui.BoardWithTitleBar.__init__(self)
        self.SetSize(332, 366)
        self.SetCenterPosition()
        self.SetTitleName(words('K\xfcresel S\xfdralama', 'Global Rankings'))
        self.SetCloseEvent(ui.__mem_func__(self.Close))
        self.AddFlag('float')
        self.AddFlag('movable')
        self.category = 'level'
        self.pending = []
        self.next_request = 0
        self.lines = [text(self, 18, 82 + index * 17, '') for index in xrange(15)]
        self.level = button(self, 18, 41, words('Seviye', 'Level'), ui.__mem_func__(self.Level))
        self.guild = button(self, 112, 41, words('Lonca Puan\xfd', 'Guild Points'), ui.__mem_func__(self.Guild))
        self.Hide()

    def Open(self):
        self.Show()
        self.SetTop()
        self.Request(self.category)

    def Close(self):
        self.Hide()
        return True

    OnPressEscapeKey = Close

    def Level(self):
        self.Request('level')

    def Guild(self):
        self.Request('guild')

    def Request(self, category):
        if app.GetTime() < self.next_request:
            return
        self.next_request = app.GetTime() + 2.25
        self.category = category
        self.pending = []
        self.ShowRows([words('S\xfdralama y\xfckleniyor...', 'Loading rankings...')])
        net.SendChatPacket('/origins_rankings ' + category)

    def ShowRows(self, rows):
        for index, line in enumerate(self.lines):
            line.SetText(rows[index] if index < len(rows) else '')

    def AddRow(self, category, index, name, score):
        if category == self.category and len(self.pending) < len(self.lines):
            try:
                self.pending.append('%s.   %s   %s' % (index, name.decode('hex'), score))
            except (TypeError, ValueError):
                pass

    def Finish(self, category, valid):
        if category == self.category:
            self.ShowRows(self.pending or [words('Kay\xfdt bulunamad\xfd.', 'No entries found.') if valid == '1'
                                           else words('S\xfdralama kullan\xfdlam\xfdyor.', 'Rankings unavailable.')])


class Country(ui.BoardWithTitleBar):
    def __init__(self):
        ui.BoardWithTitleBar.__init__(self)
        self.SetSize(318, 118)
        self.SetCenterPosition()
        self.SetTitleName(words('\xdclke Bayra\xf0\xfd', 'Country Flag'))
        self.SetCloseEvent(ui.__mem_func__(self.Close))
        self.AddFlag('float')
        self.AddFlag('movable')
        self.status = text(self, 18, 81, '')
        self.automatic = button(self, 14, 43, words('Otomatik', 'Automatic'), ui.__mem_func__(self.Automatic))
        self.turkey = button(self, 108, 43, words('T\xfcrkiye', 'Turkey'), ui.__mem_func__(self.Turkey))
        self.britain = button(self, 202, 43, words('Birle\xfeik Krall\xfdk', 'United Kingdom'), ui.__mem_func__(self.Britain))
        self.Hide()

    def Open(self):
        self.Show()
        self.SetTop()
        self.status.SetText('')
        net.SendChatPacket('/origins_country')

    def Close(self):
        self.Hide()
        return True

    OnPressEscapeKey = Close

    def Automatic(self):
        net.SendChatPacket('/origins_country auto')

    def Turkey(self):
        net.SendChatPacket('/origins_country tr')

    def Britain(self):
        net.SendChatPacket('/origins_country gb')

    def UpdateChoice(self, choice):
        flag = {'0': words('Oyun dili', 'Game language'), '1': words('T\xfcrkiye', 'Turkey'),
                '2': words('Birle\xfeik Krall\xfdk', 'United Kingdom')}.get(choice)
        if flag:
            self.status.SetText(words('Ge\xe7erli se\xe7im: ', 'Current selection: ') + flag)


class ShortcutRow(ui.Window):
    WIDTH = 88
    GAP = 4
    HEIGHT = 27

    def __init__(self, interface, wiki):
        ui.Window.__init__(self)
        self.AddFlag('float')
        actions = [
            ('Wiki', wiki.Toggle),
            (words('Oto Av', 'Auto Hunt'), interface.wndAutoHunt.Toggle),
            (words('Pazar', 'Offline Shop'), interface.OpenPrivateShopManage),
            (words('Pazar Arama', 'Market Search'), interface.offlineShopSearch.Open),
            (words('Pazar Ge\xe7mi\xfei', 'Shop History'), interface.offlineShopHistory.Toggle),
            (words('Nesne Market', 'Item Shop'), interface.wndItemShop.Open),
            (words('Lonca', 'Guild'), interface.ToggleGuildWindow),
            (words('\xd6zellikler', 'Stats'), interface.wndPlayerStat.Open),
            (words('S\xfdralama', 'Rankings'), interface.originsRankings.Open),
            (words('Bayrak', 'Flag'), interface.originsCountry.Open),
        ]
        self.columns = max(1, min(len(actions), (wndMgr.GetScreenWidth() - 12) // (self.WIDTH + self.GAP)))
        height = ((len(actions) + self.columns - 1) // self.columns) * self.HEIGHT
        width = self.columns * (self.WIDTH + self.GAP) - self.GAP
        self.SetPosition((wndMgr.GetScreenWidth() - width) // 2, wndMgr.GetScreenHeight() - 39 - height)
        self.SetSize(width, height)
        self.controls = []
        for index, (label, action) in enumerate(actions):
            x = index % self.columns * (self.WIDTH + self.GAP)
            y = index // self.columns * self.HEIGHT
            self.controls.append(button(self, x, y, label, ui.__mem_func__(action)))

    def Release(self):
        self.Hide()
        for control in self.controls:
            control.ClearEvent()
            control.Hide()
        self.controls = []
