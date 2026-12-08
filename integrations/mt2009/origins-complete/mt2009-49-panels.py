import app
import chrmgr
import net
import ui
from originsshortcuts import button, text
from originsautohunt import words
from originscountries import COUNTRIES


class ModelPreview(ui.Window):
    def __init__(self, parent):
        ui.Window.__init__(self)
        self.SetParent(parent)
        self.SetPosition(435, 77)
        self.SetSize(160, 248)
        self.AddFlag('not_pick')
        self.model = (0, 0)
        self.draws = 0
        self.Hide()

    def Load(self, kind, code):
        self.model = (kind, code)
        if chrmgr.SetOriginsPreview(kind, code):
            self.Show()
        else:
            self.Hide()

    def Close(self):
        self.Hide()
        self.model = (0, 0)
        chrmgr.SetOriginsPreview(0, 0)

    def OnRender(self):
        if self.IsShow():
            x, y = self.GetGlobalPosition()
            if chrmgr.RenderOriginsPreview(x, y, self.GetWidth(), self.GetHeight(), int(app.GetTime() * 20)):
                self.draws += 1


class RankingFilters(object):
    def BuildRankingFilters(self):
        categories = (
            ('level', words('Seviye', 'Level')), ('guild', words('Lonca Puan\xfd', 'Guild Points')),
            ('monster', words('Canavar', 'Monsters')), ('metin', words('Metin', 'Metin')),
            ('boss', words('Patron', 'Bosses')), ('dungeon', words('Zindan', 'Dungeons')),
            ('fish', words('Bal\xfdk', 'Fishing')), ('mine', words('Maden', 'Mining')),
        )
        self.period = 'total'
        self.actor = 'player'
        self.rank_buttons = []
        for i, (key, title) in enumerate(categories):
            control = button(self, 14 + (i % 4) * 94, 39 + (i // 4) * 24, title, self.Open)
            control.SAFE_SetEvent(self.Request, key)
            self.rank_buttons.append(control)
        self.period_toggle = button(self, 14, 93, words('Genel', 'Overall'), ui.__mem_func__(self.TogglePeriod))
        self.actor_toggle = button(self, 108, 93, words('Oyuncu', 'Player'), ui.__mem_func__(self.ToggleActor))
        self.result_heading = text(self, 204, 99, '')
        self.category_titles = dict(categories)

    def TogglePeriod(self):
        if app.GetTime() < self.next_request:
            return
        self.period = 'week' if self.period == 'total' else 'total'
        self.period_toggle.SetText(words('Haftal\xfdk', 'Weekly') if self.period == 'week' else words('Genel', 'Overall'))
        if self.category in ('level', 'guild') and self.period == 'week':
            self.Request('monster')
        else:
            self.Request(self.category)

    def ToggleActor(self):
        if app.GetTime() < self.next_request:
            return
        self.actor = 'guild' if self.actor == 'player' else 'player'
        self.actor_toggle.SetText(words('Lonca', 'Guild') if self.actor == 'guild' else words('Oyuncu', 'Player'))
        if self.category in ('level', 'guild'):
            self.Request('monster')
        else:
            self.Request(self.category)

    def RefreshRankHeading(self, category):
        if category in ('level', 'guild'):
            self.result_heading.SetText(self.category_titles[category] + '  ' + words('(Genel)', '(Overall)'))
        else:
            period = words('Haftal\xfdk', 'Weekly') if self.period == 'week' else words('Genel', 'Overall')
            owner = words('Lonca', 'Guild') if self.actor == 'guild' else words('Oyuncu', 'Player')
            self.result_heading.SetText('%s / %s / %s' % (self.category_titles[category], period, owner))


class CountrySearch(object):
    def BuildCountrySearch(self):
        self.country_label = text(self, 16, 91, words('\xdclke ad\xfd veya kodu ile ara', 'Search by country name or code'))
        self.country_box = ui.SlotBar()
        self.country_box.SetParent(self)
        self.country_box.SetPosition(16, 108)
        self.country_box.SetSize(290, 21)
        self.country_box.Show()
        self.country_input = ui.EditLine()
        self.country_input.SetParent(self.country_box)
        self.country_input.SetPosition(5, 3)
        self.country_input.SetSize(277, 16)
        self.country_input.SetMax(28)
        self.country_input.SetReturnEvent(ui.__mem_func__(self.SearchCountries))
        self.country_input.SetEscapeEvent(ui.__mem_func__(self.Close))
        self.country_input.Show()
        self.country_rows = []
        for i in xrange(6):
            row = ui.Button()
            row.SetParent(self)
            row.SetPosition(17, 139 + 22 * i)
            for setter, state in ((row.SetUpVisual, '01'), (row.SetOverVisual, '02'), (row.SetDownVisual, '03')):
                setter('d:/ymir work/ui/public/large_button_%s.sub' % state)
            label = text(self, 113, 144 + 22 * i, '')
            self.country_rows.append((row, label))
        self.country_page = 0
        self.country_prev = button(self, 15, 281, words('Geri', 'Previous'), ui.__mem_func__(self.PreviousCountries))
        self.country_next = button(self, 214, 281, words('\xddleri', 'Next'), ui.__mem_func__(self.NextCountries))
        self.country_page_label = text(self, 143, 287, '')
        self.SearchCountries()

    def SearchCountries(self):
        query = self.country_input.GetText().strip().lower()
        self.country_matches = [(code, words(*names)) for code, names in sorted(COUNTRIES.items())
                                if not query or query in code or query in words(*names).lower()]
        self.country_matches.sort(key=lambda row: row[1].lower())
        self.country_page = 0
        self.ShowCountries()

    def SelectCountry(self, code):
        if code in COUNTRIES:
            net.SendChatPacket('/origins_country ' + code)

    def ShowCountries(self):
        offset = self.country_page * len(self.country_rows)
        for i, (button_widget, label) in enumerate(self.country_rows):
            if offset + i >= len(self.country_matches):
                button_widget.Hide()
                label.Hide()
                continue
            code, name = self.country_matches[offset + i]
            button_widget.SetText('|Eoriginsflags/%s|e  %s' % (code, code.upper()))
            button_widget.SAFE_SetEvent(self.SelectCountry, code)
            button_widget.Show()
            label.SetText(name)
            label.Show()
        pages = max(1, (len(self.country_matches) + len(self.country_rows) - 1) // len(self.country_rows))
        self.country_page_label.SetText('%d / %d' % (self.country_page + 1, pages))

    def PreviousCountries(self):
        if self.country_page:
            self.country_page -= 1
            self.ShowCountries()

    def NextCountries(self):
        if (self.country_page + 1) * len(self.country_rows) < len(self.country_matches):
            self.country_page += 1
            self.ShowCountries()

    def ResolveCountry(self, value):
        if value == 0:
            return words('Oyun dili', 'Game language')
        if value in (1, 2):
            code = 'tr' if value == 1 else 'gb'
        elif 1000 <= value < 1676:
            value -= 1000
            code = chr(ord('a') + value // 26) + chr(ord('a') + value % 26)
        else:
            return ''
        names = COUNTRIES.get(code)
        return '|Eoriginsflags/%s|e  %s' % (code, words(*names)) if names else ''
