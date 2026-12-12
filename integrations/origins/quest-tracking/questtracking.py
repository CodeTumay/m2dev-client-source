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

from questtrackingdata import BOOK_OBJECTIVES, BOOK_TITLES, HUNT_TOTALS, MAIN_TITLES


CATEGORIES = (
    (1, 'Main Quests', 'Ana G\xf6revler'),
    (5, 'Side Quests', 'Yan G\xf6revler'),
    (2, 'Hunting Missions', 'Av G\xf6revleri'),
    (4, 'Events', 'Etkinlikler'),
    (3, 'Biologist', 'Biyolog'),
    (6, 'Game Missions', 'Oyun G\xf6revleri'),
    (7, 'Mission Books', 'G\xf6rev Kitaplar\xfd'),
    (8, 'Daily Quests', 'G\xfcnl\xfck G\xf6revler'),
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
    if HUNT_TITLE.match(title):
        return 2
    if title in BOOK_TITLES:
        return 7
    words = title.lower().replace('\xdd', 'i').replace('\xfd', 'i')
    if words.startswith(('daily', 'g\xfcnl\xfck')):
        return 8
    if any(word in words for word in ('biolog', 'biyolog', 'biyolo\xf0', 'seon-pyeong')):
        return 3
    if any(word in words for word in ('event', 'etkinlik', 'festival', 'ramazan', 'easter', 'halloween')):
        return 4
    if title in main_titles or title in MAIN_OBJECTIVES or words.startswith(('main quest', 'ana g\xf6rev')):
        return 1
    if words.startswith(('game mission', 'oyun g\xf6revi', 'horse training', 'at e\xf0itimi')):
        return 6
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


def make_button(parent, caption, action):
    button = ui.Button()
    button.SetParent(parent)
    image = 'd:/ymir work/ui/public/small_button_0'
    button.SetUpVisual(image + '1.sub')
    button.SetOverVisual(image + '2.sub')
    button.SetDownVisual(image + '3.sub')
    button.SetText(caption)
    button.SetEvent(action)
    return button


def toggle(row):
    global active
    index, title, counter, remaining, _ = row
    if get_objective(title, counter, remaining):
        active = None if active == (index, title) else (index, title)


def track_caption(row):
    return label('Untrack', 'B\xfdrak') if active == row[:2] else label('Track', 'Takip Et')


class Page(ui.Window):
    HEIGHT = 292

    def __init__(self, parent):
        ui.Window.__init__(self)
        self.SetParent(parent)
        self.SetSize(250, 304)
        self.main_titles = {quest_titles.Translate(title).strip() for title in MAIN_TITLES}
        self.expanded = {1, 2}
        self.offset = 0
        self.rows = []
        self.entries = []
        self.last_offset = 0
        self.visible = []
        self.next_clock = 0
        self.slots = []
        for i in xrange(self.HEIGHT // 22):
            band = ui.Bar()
            band.SetParent(self)
            band.SetEvent("MOUSE_LEFT_BUTTON_UP", lambda i=i: self.activate(i))
            name = line(band, 8, 4)
            name.SetLimitWidth(195)
            detail = line(band, 12, 19, 0xffbfa880)
            detail.SetLimitWidth(145)
            track_button = make_button(band, '', lambda i=i: self.toggle_tracking(i))
            track_button.SetPosition(167, 16)
            self.slots.append((band, name, detail, track_button))
        self.scroll = ui.ScrollBar()
        self.scroll.SetParent(self)
        self.scroll.SetPosition(225, 6)
        self.scroll.SetScrollBarSize(self.HEIGHT)
        self.scroll.SetScrollEvent(ui.__mem_func__(self.on_scroll))
        self.scroll.SAFE_SetOnWheelEvent(self)
        self.Show()

    def refresh(self):
        self.rows = read_quests()
        grouped = {category: [] for category, _, _ in CATEGORIES}
        for row in self.rows:
            grouped[classify(row[1], self.main_titles)].append(row)
        self.entries = []
        for category, en, tr in CATEGORIES:
            children = grouped[category]
            self.entries.append((22, (category, label(en, tr), len(children))))
            if category in self.expanded:
                self.entries.extend((36, row) for row in children)
        height = 0
        self.last_offset = 0
        for position in xrange(len(self.entries) - 1, -1, -1):
            height += self.entries[position][0]
            if height > self.HEIGHT:
                self.last_offset = position + 1
                break
        self.offset = min(self.offset, self.last_offset)
        if self.last_offset:
            content_height = sum(height for height, _ in self.entries)
            self.scroll.SetMiddleBarSize(float(self.HEIGHT) / content_height)
            self.scroll.Show()
            self.scroll.SetPos(float(self.offset) / self.last_offset)
        else:
            self.scroll.Hide()
        self.draw()

    def refresh_clock(self):
        now = app.GetTime()
        if now >= self.next_clock:
            self.next_clock = now + 1.0
            self.draw()

    def on_scroll(self):
        self.offset = int(round(self.scroll.GetPos() * self.last_offset))
        self.draw()

    def draw(self):
        self.visible = []
        y = 6
        for band, _, _, _ in self.slots:
            band.Hide()
        for (height, data), (band, name, detail, track_button) in zip(self.entries[self.offset:], self.slots):
            if y + height > self.HEIGHT + 6:
                break
            self.visible.append(data)
            band.SetPosition(11, y)
            band.SetSize(209, height - 1)
            band.Show()
            name.Show()
            if height == 22:
                category, title, count = data
                expanded = category in self.expanded
                name.SetText('%s  %s  (%d)' % ('-' if expanded else '+', title, count))
                name.SetPackedFontColor(0xffffd889 if count else 0xffc6b69b)
                band.SetColor(0xff4d3220 if expanded else 0xff36271c)
                detail.Hide()
                track_button.Hide()
            else:
                index, title, counter, remaining, slot = data
                band.SetColor(0xff291e15 if active == (index, title) else 0x6530261d)
                name.SetText('  ' + title)
                name.SetPackedFontColor(0xffffe2a9 if active == (index, title) else 0xffead8ad)
                detail.SetText(self.details(title, counter, remaining, slot) or label('No time limit', 'S\xfcre s\xfdn\xfdr\xfd yok'))
                detail.Show()
                if get_objective(title, counter, remaining):
                    track_button.SetText(track_caption(data))
                    track_button.Show()
                else:
                    track_button.Hide()
            y += height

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

    def activate(self, slot):
        if slot >= len(self.visible):
            return
        row = self.visible[slot]
        if len(row) == 3:
            self.expanded.symmetric_difference_update((row[0],))
            self.refresh()
        else:
            event.QuestButtonClick(-2147483648 + row[0])

    def toggle_tracking(self, slot):
        if slot < len(self.visible) and len(self.visible[slot]) == 5:
            toggle(self.visible[slot])
            self.draw()


class Compact(ui.Bar):
    def __init__(self, open_page, open_letter):
        ui.Bar.__init__(self)
        self.SetColor(0xd52c2119)
        self.open_letter = open_letter
        self.letters = []
        self.rows = []
        self.next_update = 0
        self.title = line(self, 7, 4)
        self.more = make_button(self, label('List', 'Liste'), open_page)
        self.more.SetPosition(160, 2)
        self.widgets = []
        for i in xrange(4):
            stripe = ui.Bar()
            stripe.SetParent(self)
            stripe.SetPosition(4, 23 + i * 20)
            stripe.SetSize(196, 19)
            stripe.SetColor(0xa33b2b1e)
            stripe.SetEvent("MOUSE_LEFT_BUTTON_UP", lambda i=i: self.activate(i))
            caption = line(stripe, 5, 3)
            caption.SetLimitWidth(112)
            count = line(stripe, 118, 3)
            action = make_button(stripe, '', lambda i=i: self.track(i))
            action.SetPosition(151, 0)
            self.widgets.append((stripe, caption, count, action))
        self.Hide()

    def update_letters(self, buttons):
        self.letters = list(buttons)
        self.refresh()

    def refresh(self):
        rows = read_quests()
        known = {row[1] for row in rows}
        active_titles = [(row, None) for row in rows]
        active_titles.sort(key=lambda entry: entry[0][:2] != active)
        for button in self.letters:
            title = quest_titles.Translate(button.name).strip()
            if title not in known:
                active_titles.append(((None, title, '', 0, -1), button))
        self.rows = active_titles[:len(self.widgets)]
        self.SetSize(204, 27 + 20 * len(self.rows))
        self.title.SetText('%s (%d)' % (label('Quests', 'G\xf6revler'), len(active_titles)))
        self.title.Show()
        self.more.Show()
        for i, (stripe, caption, count, action) in enumerate(self.widgets):
            if i >= len(self.rows):
                stripe.Hide()
                continue
            row, _ = self.rows[i]
            objective = get_objective(row[1], row[2], row[3]) if row[0] is not None else None
            stripe.Show()
            caption.SetText(row[1])
            caption.Show()
            if objective:
                count.SetText(progress_text(objective))
                count.Show()
                action.SetText(track_caption(row))
                action.Show()
            else:
                count.Hide()
                action.Hide()

    def OnUpdate(self):
        now = app.GetTime()
        if now >= self.next_update:
            self.next_update = now + 0.5
            self.refresh()

    def activate(self, slot):
        if slot < len(self.rows):
            row, letter = self.rows[slot]
            if letter is not None:
                self.open_letter(letter)
            else:
                event.QuestButtonClick(-2147483648 + row[0])

    def track(self, slot):
        if slot < len(self.rows):
            row, _ = self.rows[slot]
            if row[0] is not None:
                toggle(row)
                self.refresh()

    def clear(self):
        self.Hide()
        self.rows = []
        self.letters = []
        self.open_letter = None
        self.more.ClearEvent()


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
