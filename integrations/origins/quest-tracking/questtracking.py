import re

import app
import chr
import event
import grp
import localeInfo
import nonplayer
import quest
import quest_titles
import systemSetting
import ui

from questtrackingdata import BOOK_OBJECTIVES, HUNT_TOTALS, MAIN_TITLES


FILTERS = (
    ('All', 'T\xfcm\xfc'),
    ('Main', 'Ana'),
    ('Hunting', 'Av'),
    ('Biologist', 'Biyolog'),
    ('Events', 'Etkinlik'),
    ('Other', 'Di\xf0er'),
)
HUNT_TITLE = re.compile(r"^(?:Hunting Mission|Av G\xf6revi)\s+(\d+)$", re.I)
MOB_TOKEN = re.compile(r"^\{m(\d+)\}$")
MAIN_OBJECTIVES = {
    'First Assignment': (101, 9),
    '\xddlk G\xf6rev': (101, 9),
    'Kill 10 Alpha Grey Wolves': (107, 10),
    'Defeat 10 Alpha Grey Wolves': (107, 10),
    '10 Grey Alfa Kurtlar \xd6ld\xaar': (107, 10),
    '10 Gri Alfa Kurt Yen': (107, 10),
}
active = None


def label(en, tr):
    return tr if systemSetting.GetLanguage() == 'tr' else en


def reset():
    global active
    active = None


def get_objective(title, counter, remaining):
    hunt = HUNT_TITLE.match(title)
    target = MOB_TOKEN.match(counter.strip())
    if hunt and target:
        race = int(target.group(1))
        total = HUNT_TOTALS.get((int(hunt.group(1)), race), 0)
        if 0 < remaining <= total:
            return race, total - remaining, total
    main = MAIN_OBJECTIVES.get(title)
    if main:
        race, total = main
        if not counter:
            return race, 0, total
        if 0 < remaining <= total:
            return race, total - remaining, total
    book = BOOK_OBJECTIVES.get(title)
    if book and counter:
        race, total = book
        if 0 < remaining <= total:
            return race, total - remaining, total
    return None


def read_quests():
    rows = []
    for slot in xrange(quest.GetQuestCount()):
        if quest.IsExist(slot):
            title, _, counter, remaining = quest.GetQuestData(slot)
            rows.append((quest.GetQuestIndex(slot), quest_titles.Translate(title).strip(), counter, remaining, slot))
    return rows


def classify(title, main_titles):
    if HUNT_TITLE.match(title) or title in BOOK_OBJECTIVES:
        return 2
    words = title.lower().replace('\xdd', 'i').replace('\xfd', 'i')
    if any(word in words for word in ('biolog', 'biyolog', 'biyolo\xf0', 'seon-pyeong')):
        return 3
    if any(word in words for word in ('event', 'etkinlik', 'festival', 'ramazan', 'easter', 'halloween')):
        return 4
    if title in main_titles or title in MAIN_OBJECTIVES or words.startswith(('main quest', 'ana g\xf6rev')):
        return 1
    return 5


def progress_text(objective):
    return '%d/%d' % (objective[1], objective[2])


def current_objective(rows):
    if active is None:
        return None
    for index, title, counter, remaining, _ in rows:
        if (index, title) == active:
            return get_objective(title, counter, remaining)
    return None


def line(parent, x, y, color=0xffead8ad):
    text = ui.TextLine()
    text.SetParent(parent)
    text.AddFlag('not_pick')
    text.SetPosition(x, y)
    text.SetPackedFontColor(color)
    text.SetOutline()
    return text


class Page(ui.Window):
    PAGE_SIZE = 5

    def __init__(self, parent):
        ui.Window.__init__(self)
        self.SetParent(parent)
        self.SetSize(280, 306)
        self.main_titles = {quest_titles.Translate(title).strip() for title in MAIN_TITLES}
        self.filter = 0
        self.offset = 0
        self.rows = []
        self.next_clock = 0
        self.filters = [
            self.make_button(10 + i % 3 * 88, 7 + i // 3 * 24, label(en, tr),
                             lambda i=i: self.change_filter(i), 'middle')
            for i, (en, tr) in enumerate(FILTERS)
        ]
        self.slots = []
        for i in xrange(self.PAGE_SIZE):
            y = 60 + 43 * i
            band = ui.Bar()
            band.SetParent(self)
            band.AddFlag('not_pick')
            band.SetPosition(10, y)
            band.SetSize(240, 40)
            band.SetColor(0x79352b1e if i % 2 == 0 else 0x7932291e)
            name = line(band, 5, 3)
            name.SetLimitWidth(225)
            detail = line(band, 5, 20, 0xffc1aa82)
            detail.SetLimitWidth(124)
            open_button = self.make_button(137, y + 20, label('Open', 'A\xe7'),
                                           lambda i=i: self.open_quest(i))
            track_button = self.make_button(190, y + 20, '',
                                            lambda i=i: self.toggle_tracking(i))
            self.slots.append((band, name, detail, open_button, track_button))
        self.scroll = ui.ScrollBar()
        self.scroll.SetParent(self)
        self.scroll.SetPosition(253, 60)
        self.scroll.SetScrollBarSize(212)
        self.scroll.SetScrollEvent(ui.__mem_func__(self.on_scroll))
        self.scroll.SAFE_SetOnWheelEvent(self)
        self.empty = line(self, 13, 69)
        self.empty.SetText(label('No quests in this category.', 'Bu kategoride g\xf6rev yok.'))
        self.Show()

    def make_button(self, x, y, caption, action, size='small'):
        button = ui.Button()
        button.SetParent(self)
        button.SetPosition(x, y)
        image = 'd:/ymir work/ui/public/%s_button_0' % size
        button.SetUpVisual(image + '1.sub')
        button.SetOverVisual(image + '2.sub')
        button.SetDownVisual(image + '3.sub')
        button.SetText(caption)
        button.SetEvent(action)
        button.Show()
        return button

    def change_filter(self, category):
        self.filter = category
        self.offset = 0
        self.refresh()
        self.scroll.SetPos(0.0)

    def refresh(self):
        self.rows = [row for row in read_quests() if not self.filter or classify(row[1], self.main_titles) == self.filter]
        self.offset = min(self.offset, max(0, len(self.rows) - self.PAGE_SIZE))
        for i, button in enumerate(self.filters):
            button.SetTextColor(0xffffd684 if self.filter == i else 0xffffffff)
        if len(self.rows) > self.PAGE_SIZE:
            self.scroll.SetMiddleBarSize(float(self.PAGE_SIZE) / len(self.rows))
            self.scroll.Show()
        else:
            self.scroll.Hide()
        self.draw()

    def refresh_clock(self):
        now = app.GetTime()
        if now >= self.next_clock:
            self.next_clock = now + 1.0
            self.draw()

    def on_scroll(self):
        self.offset = int(round(self.scroll.GetPos() * max(0, len(self.rows) - self.PAGE_SIZE)))
        self.draw()

    def draw(self):
        if self.rows:
            self.empty.Hide()
        else:
            self.empty.Show()
        for i, (band, name, detail, open_button, track_button) in enumerate(self.slots):
            if self.offset + i >= len(self.rows):
                band.Hide()
                open_button.Hide()
                track_button.Hide()
                continue
            index, title, counter, remaining, slot = self.rows[self.offset + i]
            band.Show()
            name.SetText(title)
            name.Show()
            detail.SetText(self.details(title, counter, remaining, slot))
            detail.Show()
            open_button.Show()
            if get_objective(title, counter, remaining):
                track_button.SetText(label('Untrack', 'B\xfdrak') if active == (index, title)
                                     else label('Track', 'Takip Et'))
                track_button.Show()
            else:
                track_button.Hide()

    def details(self, title, counter, remaining, slot):
        objective = get_objective(title, counter, remaining)
        if objective:
            return '%s %s' % (nonplayer.GetMonsterName(objective[0]), progress_text(objective))
        clock, time_left = quest.GetQuestLastTime(slot)
        if clock:
            return localeInfo.SecondToDHMS(time_left, True) if time_left > 0 else localeInfo.QUEST_TIMEOVER
        target = MOB_TOKEN.match(counter.strip())
        if target:
            counter = nonplayer.GetMonsterName(int(target.group(1)))
        return '%s: %d' % (counter, remaining) if counter else ''

    def open_quest(self, row):
        if self.offset + row < len(self.rows):
            event.QuestButtonClick(-2147483648 + self.rows[self.offset + row][0])

    def toggle_tracking(self, row):
        global active
        if self.offset + row < len(self.rows):
            index, title, counter, remaining, _ = self.rows[self.offset + row]
            if get_objective(title, counter, remaining):
                active = None if active == (index, title) else (index, title)
        self.draw()


class WorldMarkers(object):
    def __init__(self, parent):
        self.selection = None
        self.objective = None
        self.next_update = 0
        self.captions = [line(parent, 0, 0, 0xffffd684) for _ in xrange(8)]
        for caption in self.captions:
            caption.SetHorizontalAlignCenter()
            caption.Hide()

    def hide(self):
        for caption in self.captions:
            caption.Hide()

    def project(self):
        if active is None:
            return (), ''
        now = app.GetTime()
        if active != self.selection or now >= self.next_update:
            self.selection = active
            self.objective = current_objective(read_quests())
            self.next_update = now + 0.15
        objective = self.objective
        if objective is None:
            reset()
            return (), ''
        return chr.GetQuestMobMarkers(objective[0]), progress_text(objective)

    def draw(self, positions, text):
        for i, caption in enumerate(self.captions):
            if i >= len(positions):
                caption.Hide()
                continue
            x, y = positions[i]
            caption.SetPosition(x, y - 22)
            caption.SetText(text)
            caption.Show()
            for width, color in ((7, 0xff23160b), (5, 0xffffc66a)):
                grp.SetColor(color)
                grp.RenderLine(x - width, y - 8, width, 8)
                grp.RenderLine(x, y, width, -8)
