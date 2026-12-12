import re

import app
import atlasnavigation
import chr
import event
import grp
import localeInfo
import miniMap
import nonplayer
import quest
import quest_titles
import questnavigation
import player
import systemSetting
import ui
import wndMgr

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
CATEGORY_ACCENTS = {
    1: 0xffc78655, 5: 0xffd2aa67, 2: 0xffb5c978, 4: 0xff82b2b0,
    3: 0xffbb8fc0, 6: 0xffd6b986, 7: 0xff8eafcd, 8: 0xff85b7dc,
}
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
NPC_DESTINATIONS = {
    'Find the City Guard': 20354,
    '\xdeehir Muhaf\xfdz\xfdn\xfd Bul': 20354,
}
active = None
notifications = []


def label(en, tr):
    return tr if systemSetting.GetLanguage() == 'tr' else en


def reset():
    global active
    active = None
    questnavigation.reset_stage()


def set_notifications(buttons):
    notifications[:] = [(button.index, quest_titles.Translate(button.name).strip()) for button in buttons]


def get_objective(title, counter, remaining, include_completed=False):
    hunt = HUNT_TITLE.match(title)
    target = MOB_TOKEN.match(counter.strip())
    if hunt and target:
        race = int(target.group(1))
        total = HUNT_TOTALS.get((int(hunt.group(1)), race), 0)
        if total and 0 <= remaining <= total and (remaining or include_completed):
            return race, total - remaining, total
    main = MAIN_OBJECTIVES.get(title)
    if main:
        race, total = main
        if not counter:
            return race, 0, total
        if total and 0 <= remaining <= total and (remaining or include_completed):
            return race, total - remaining, total
    book = BOOK_OBJECTIVES.get(title)
    if book and counter:
        race, total = book
        if total and 0 <= remaining <= total and (remaining or include_completed):
            return race, total - remaining, total
    return None


def read_quests():
    rows = []
    for slot in xrange(quest.GetQuestCount()):
        if quest.IsExist(slot):
            title, _, counter, remaining = quest.GetQuestData(slot)
            rows.append((quest.GetQuestIndex(slot), quest_titles.Translate(title).strip(), counter, remaining, slot))
    return rows


def journal_rows():
    rows = read_quests()
    titles = {row[1] for row in rows}
    rows.extend((index, title, '', 0, -1) for index, title in notifications if title not in titles)
    return rows


def open_entry(row):
    index, _, _, _, slot = row
    event.QuestButtonClick(index if slot < 0 else -2147483648 + index)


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
    return '(%d)' % objective[1] if objective[2] is None else '%d/%d' % (objective[1], objective[2])


def compact_progress_text(row):
    _, title, counter, remaining, slot = row
    if slot < 0:
        return ''
    objective = get_objective(title, counter, remaining, include_completed=True)
    if objective:
        return '%d/%d' % (objective[2], objective[1])
    if remaining > 0 and MOB_TOKEN.match(counter.strip()):
        return '(%d)' % remaining
    return ''


def track_objective(row):
    _, title, counter, remaining, slot = row
    if slot < 0:
        return None
    known = get_objective(title, counter, remaining)
    if known:
        return known
    target = MOB_TOKEN.match(counter.strip())
    if target and remaining > 0:
        return int(target.group(1)), remaining, None
    return None


def current_objective(rows):
    if active is None:
        return None
    for row in rows:
        if row[:2] == active:
            return track_objective(row)
    return None


def line(parent, x, y, color=0xffead8ad):
    text = ui.TextLine()
    text.SetParent(parent)
    text.AddFlag('not_pick')
    text.SetPosition(x, y)
    text.SetPackedFontColor(color)
    text.SetOutline()
    return text


def make_button(parent, caption, action, size='small'):
    button = ui.Button()
    button.SetParent(parent)
    image = 'd:/ymir work/ui/public/%s_button_0' % size
    button.SetUpVisual(image + '1.sub')
    button.SetOverVisual(image + '2.sub')
    button.SetDownVisual(image + '3.sub')
    button.SetText(caption)
    button.SetEvent(action)
    return button


def pointer_inside(window):
    mouse_x, mouse_y = wndMgr.GetMousePosition()
    left, top = window.GetGlobalPosition()
    return (left <= mouse_x < left + window.GetWidth() and
            top <= mouse_y < top + window.GetHeight())


class HoverBar(ui.Bar):
    def __init__(self):
        ui.Bar.__init__(self)
        self.hover_in = None
        self.hover_out = None

    def OnMouseOverIn(self):
        if self.hover_in is not None:
            self.hover_in()

    def OnMouseOverOut(self):
        if self.hover_out is not None:
            self.hover_out()


def toggle(row):
    global active
    index, title = row[:2]
    if track_objective(row):
        active = None if active == (index, title) else (index, title)


def track_caption(row):
    return label('Untrack', 'B\xfdrak') if active == row[:2] else label('Track', 'Takip Et')


def walk_destination(row):
    if row[1] in NPC_DESTINATIONS:
        return NPC_DESTINATIONS[row[1]], True
    if row[4] >= 0:
        objective = get_objective(row[1], row[2], row[3])
        if objective:
            return objective[0], False
        target = MOB_TOKEN.match(row[2].strip())
        if target and row[3] > 0:
            return int(target.group(1)), False
    return None


def compact_title(row):
    _, title, counter, remaining, slot = row
    objective = get_objective(title, counter, remaining, include_completed=True) if slot >= 0 else None
    destination = (objective[0], False) if objective else walk_destination(row)
    if destination and not destination[1]:
        name = nonplayer.GetMonsterName(destination[0])
        if name:
            return label('Kill %s', '%s \xf6ld\xfcr') % name
    return row[1]


def walk_to_quest(row):
    global active
    questnavigation.cancel_pending()
    if player.IsAutoHuntRunning():
        atlasnavigation.notify("Y\xfcr\xfcy\xfc\xfe i\xe7in Oto Av\xfd durdurun.", "Stop Auto Hunt before walking.")
        return True
    destination = walk_destination(row)
    if questnavigation.has_position(row[0]) and questnavigation.walk_to_catalogue(row, destination):
        if track_objective(row):
            active = row[:2]
        return True
    targets = (destination,) if destination else questnavigation.stage_targets(row[0])
    for race, npc in targets:
        px, py, _ = player.GetMainCharacterPosition()
        for mx, my in chr.GetQuestWalkTargets(race, npc):
            dx, dy = px - mx, py - my
            length = (dx * dx + dy * dy) ** 0.5
            if length <= 220:
                if not npc:
                    active = row[:2]
                atlasnavigation.notify("G\xf6rev hedefine zaten yak\xfdns\xfdn.", "You are already near the quest target.")
                return True
            forward_x, forward_y = dx / length, dy / length
            for side in (0, 160, -160):
                x = int(mx + 200 * forward_x + side * forward_y)
                y = int(my + 200 * forward_y - side * forward_x)
                points = miniMap.FindAtlasRoute(x, y)
                if points and questnavigation.distance(points[-1], mx, my) <= 360 ** 2:
                    if not npc:
                        active = row[:2]
                    atlasnavigation.walk.start_route(points)
                    return True
    if questnavigation.walk_to_catalogue(row, destination):
        if track_objective(row):
            active = row[:2]
        return True
    return False


class JournalDecoration(ui.Window):
    def __init__(self, parent):
        ui.Window.__init__(self)
        self.SetParent(parent)
        self.SetPosition(0, 0)
        self.SetSize(209, 36)
        self.AddFlag('not_pick')

    def OnRender(self):
        x, y = self.GetGlobalPosition()
        if self.category:
            grp.SetColor(0xff725840)
            grp.RenderLine(x + 3, y + 1, 201, 0)
            grp.SetColor(0xff20160f)
            grp.RenderLine(x + 2, y + 20, 203, 0)
            grp.SetColor(CATEGORY_ACCENTS[self.category])
            if self.expanded:
                grp.RenderLine(x + 191, y + 9, 4, 4)
                grp.RenderLine(x + 195, y + 13, 4, -4)
            else:
                grp.RenderLine(x + 193, y + 7, 4, 4)
                grp.RenderLine(x + 197, y + 11, -4, 4)
        else:
            grp.SetColor(0xff9bbd75 if self.pending else 0xff947650)
            grp.RenderBar(x + 9, y + 8, 3, 3)
            grp.SetColor(0x8a625140)
            grp.RenderLine(x + 7, y + 35, 195, 0)


class Page(ui.Window):
    HEIGHT = 292

    def __init__(self, parent):
        ui.Window.__init__(self)
        self.SetParent(parent)
        self.SetSize(250, 304)
        self.SetPosition(0, 0)
        self.main_titles = {quest_titles.Translate(title).strip() for title in MAIN_TITLES}
        self.expanded = {1, 2, 5}
        self.offset = 0
        self.rows = []
        self.entries = []
        self.last_offset = 0
        self.visible = []
        self.next_clock = 0
        self.hovered = -1
        backdrop = ui.Bar()
        backdrop.SetParent(self)
        backdrop.SetPosition(8, 4)
        backdrop.SetSize(232, 296)
        backdrop.SetColor(0x9e110e0c)
        backdrop.AddFlag('not_pick')
        backdrop.Show()
        frame = ui.Box()
        frame.SetParent(self)
        frame.SetPosition(7, 3)
        frame.SetSize(234, 298)
        frame.SetColor(0xff514332)
        frame.AddFlag('not_pick')
        frame.Show()
        self.frame = (backdrop, frame)
        self.slots = []
        for i in xrange(self.HEIGHT // 22):
            band = HoverBar()
            band.SetParent(self)
            band.SetEvent("MOUSE_LEFT_BUTTON_UP", lambda i=i: self.activate(i))
            band.hover_in = lambda i=i: self.hover(i, True)
            band.hover_out = lambda i=i: self.hover(i, False)
            decoration = JournalDecoration(band)
            icon = ui.ExpandedImageBox()
            icon.SetParent(band)
            icon.AddFlag('not_pick')
            icon.LoadImage('d:/ymir work/ui/game/quest/questicon/scroll_close.tga')
            icon.SetScale(0.55, 0.55)
            icon.SetPosition(5, 3)
            name = line(band, 23, 4)
            name.SetLimitWidth(163)
            detail = line(band, 19, 19, 0xffc9b9a2)
            detail.SetLimitWidth(145)
            track_button = make_button(band, '', lambda i=i: self.toggle_tracking(i))
            track_button.SetPosition(167, 16)
            go_button = make_button(band, label('Go to Quest', 'G\xf6reve Git'),
                                    lambda i=i: self.go_to(i), 'middle')
            go_button.SetPosition(147, 16)
            go_button.Hide()
            self.slots.append((band, decoration, icon, name, detail, track_button, go_button))
        self.scroll = ui.ScrollBar()
        self.scroll.SetParent(self)
        self.scroll.SetPosition(225, 6)
        self.scroll.SetScrollBarSize(self.HEIGHT)
        self.scroll.SetScrollEvent(ui.__mem_func__(self.on_scroll))
        self.scroll.SAFE_SetOnWheelEvent(self)
        self.Show()

    def refresh(self):
        self.rows = journal_rows()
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
        for band, _, _, _, _, _, _ in self.slots:
            band.Hide()
        for (height, data), (band, decoration, icon, name, detail, track_button, _) in zip(self.entries[self.offset:], self.slots):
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
                name.SetText('%s  (%d)' % (title, count))
                name.SetPosition(23, 4)
                name.SetPackedFontColor(0xfff0dbb7 if count else 0xffb9a48c)
                band.SetColor(0xff503627 if expanded else 0xff38281e)
                decoration.category = category
                decoration.expanded = expanded
                icon.Show()
                detail.Hide()
                track_button.Hide()
            else:
                index, title, counter, remaining, slot = data
                band.SetColor(0xca36291c if active == (index, title) else 0x601c1915)
                name.SetText(title)
                name.SetPosition(19, 4)
                name.SetPackedFontColor(0xffffe2a9 if active == (index, title) else 0xffead8ad)
                decoration.category = 0
                decoration.pending = slot < 0
                icon.Hide()
                detail.SetText(self.details(title, counter, remaining, slot))
                detail.Show()
                if track_objective(data):
                    track_button.SetText(track_caption(data))
                    track_button.Show()
                else:
                    track_button.Hide()
            decoration.Show()
            y += height
        self.apply_hover()

    def apply_hover(self):
        for i, (_, _, _, _, _, track_button, go_button) in enumerate(self.slots):
            if (i < len(self.visible) and self.hovered == i and
                    len(self.visible[i]) == 5):
                go_button.Show()
                track_button.Hide()
                continue
            go_button.Hide()
            if i < len(self.visible) and len(self.visible[i]) == 5:
                if track_objective(self.visible[i]):
                    track_button.Show()

    def hover(self, slot, entered):
        if entered:
            self.hovered = slot
            self.draw()
        elif self.hovered == slot and slot < len(self.slots) and not pointer_inside(self.slots[slot][0]):
            self.hovered = -1
            self.draw()

    def go_to(self, slot):
        if slot < len(self.visible) and len(self.visible[slot]) == 5:
            row = self.visible[slot]
            if not walk_to_quest(row):
                open_entry(row)

    def details(self, title, counter, remaining, slot):
        if slot < 0:
            return label('New quest', 'Yeni g\xf6rev')
        objective = get_objective(title, counter, remaining)
        if objective:
            return '%s %s' % (nonplayer.GetMonsterName(objective[0]), progress_text(objective))
        clock, time_left = quest.GetQuestLastTime(slot)
        if clock:
            return localeInfo.SecondToDHMS(time_left, True) if time_left > 0 else localeInfo.QUEST_TIMEOVER
        target = MOB_TOKEN.match(counter.strip())
        if target:
            counter = nonplayer.GetMonsterName(int(target.group(1)))
        return '%s: %d' % (counter, remaining) if counter else label('No time limit', 'S\xfcre s\xfdn\xfdr\xfd yok')

    def activate(self, slot):
        if slot >= len(self.visible):
            return
        row = self.visible[slot]
        if len(row) == 3:
            self.expanded.symmetric_difference_update((row[0],))
            self.refresh()
        else:
            open_entry(row)

    def toggle_tracking(self, slot):
        if slot < len(self.visible) and len(self.visible[slot]) == 5 and self.visible[slot][4] >= 0:
            toggle(self.visible[slot])
            self.draw()


class Compact(ui.Bar):
    def __init__(self, open_page, open_letter, journal):
        ui.Bar.__init__(self)
        self.SetColor(0x001b1713)
        self.open_letter = open_letter
        self.journal = journal
        self.base_x = 20
        self.letters = []
        self.rows = []
        self.next_update = 0
        self.hovered = -1
        self.heading = ui.Bar()
        self.heading.SetParent(self)
        self.heading.SetPosition(2, 2)
        self.heading.SetSize(286, 20)
        self.heading.SetColor(0x48332a20)
        self.heading.AddFlag('not_pick')
        self.heading.Show()
        self.icon = ui.ExpandedImageBox()
        self.icon.SetParent(self.heading)
        self.icon.AddFlag('not_pick')
        self.icon.LoadImage('d:/ymir work/ui/game/quest/questicon/scroll_close.tga')
        self.icon.SetScale(0.50, 0.50)
        self.icon.SetPosition(5, 3)
        self.icon.Show()
        self.title = line(self.heading, 21, 4, 0xffeedaba)
        self.more = make_button(self, label('List', 'Liste'), open_page)
        self.more.SetPosition(246, 2)
        self.widgets = []
        for i in xrange(4):
            stripe = HoverBar()
            stripe.SetParent(self)
            stripe.SetPosition(2, 25 + i * 23)
            stripe.SetSize(286, 20)
            stripe.SetEvent("MOUSE_LEFT_BUTTON_UP", lambda i=i: self.activate(i))
            stripe.hover_in = lambda i=i: self.hover(i, True)
            stripe.hover_out = lambda i=i: self.hover(i, False)
            caption = line(stripe, 25, 4, 0xfff4e6d4)
            caption.SetLimitWidth(218)
            count = line(stripe, 279, 4, 0xfff4e6d4)
            count.SetHorizontalAlignRight()
            action = make_button(stripe, '', lambda i=i: self.track(i))
            action.SetPosition(143, 1)
            go = make_button(stripe, label('Go to Quest', 'G\xf6reve Git'), lambda i=i: self.go(i), 'middle')
            go.SetPosition(191, 1)
            icon = ui.ExpandedImageBox()
            icon.SetParent(stripe)
            icon.AddFlag('not_pick')
            icon.LoadImage('d:/ymir work/ui/game/quest/questicon/scroll_close.tga')
            icon.SetScale(0.52, 0.52)
            icon.SetPosition(6, 3)
            icon.Show()
            self.widgets.append((stripe, caption, count, icon, go, action))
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
                active_titles.append(((button.index, title, '', 0, -1), button))
        self.rows = active_titles[:len(self.widgets)]
        height = 25 + 23 * len(self.rows)
        self.SetSize(288, height)
        self.title.SetText('%s (%d)' % (label('Quests', 'G\xf6revler'), len(active_titles)))
        self.title.Show()
        self.more.Show()
        for i, (stripe, caption, count, _, go, action) in enumerate(self.widgets):
            if i >= len(self.rows):
                stripe.Hide()
                continue
            row, _ = self.rows[i]
            stripe.SetColor(0xb0483725 if active == row[:2] else 0xa323211b)
            stripe.Show()
            caption.SetText(compact_title(row))
            caption.Show()
            progress = compact_progress_text(row)
            count.SetText(progress)
            if progress:
                count.Show()
            else:
                count.Hide()
            action.SetText(track_caption(row))
        self.apply_hover()

    def apply_hover(self):
        for i, (_, caption, _, _, go, action) in enumerate(self.widgets):
            if i >= len(self.rows):
                continue
            row, _ = self.rows[i]
            hovered = self.hovered == i
            walkable = hovered
            trackable = bool(track_objective(row))
            caption.SetLimitWidth(114 if hovered and trackable else 162 if walkable else 218)
            if walkable:
                go.Show()
            else:
                go.Hide()
            if hovered and trackable:
                action.Show()
            else:
                action.Hide()

    def hover(self, slot, entered):
        if entered:
            self.hovered = slot
            self.apply_hover()
        elif self.hovered == slot and slot < len(self.widgets) and not pointer_inside(self.widgets[slot][0]):
            self.hovered = -1
            self.apply_hover()

    def OnUpdate(self):
        now = app.GetTime()
        if now >= self.next_update:
            self.next_update = now + 0.5
            self.refresh()
            self.align()

    def align(self):
        x = self.base_x
        y = wndMgr.GetScreenHeight() * 170 // 600
        if self.journal and self.journal.IsShow() and self.journal.GetState() == "QUEST":
            left, top = self.journal.GetGlobalPosition()
            right = left + self.journal.GetWidth()
            bottom = top + self.journal.GetHeight()
            overlap = x < right and x + self.GetWidth() > left and y < bottom and y + self.GetHeight() > top
            if overlap and right + 8 + self.GetWidth() <= wndMgr.GetScreenWidth():
                x = right + 8
            elif overlap and left - 8 >= self.GetWidth():
                x = left - 8 - self.GetWidth()
        self.SetPosition(x, y)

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

    def go(self, slot):
        if slot < len(self.rows):
            row, letter = self.rows[slot]
            if not walk_to_quest(row):
                if letter is not None:
                    self.open_letter(letter)
                else:
                    open_entry(row)
            self.refresh()

    def clear(self):
        self.Hide()
        self.rows = []
        self.letters = []
        self.hovered = -1
        self.open_letter = None
        self.journal = None
        self.more.ClearEvent()


class WorldMarkers(object):
    def __init__(self, parent):
        self.selection = None
        self.objective = None
        self.next_update = 0
        self.captions = [line(parent, 0, 0, 0xffffd684) for _ in xrange(32)]
        for caption in self.captions:
            caption.SetHorizontalAlignCenter()
            caption.Hide()

    def hide(self):
        for caption in self.captions:
            caption.Hide()

    def project(self):
        questnavigation.continue_after_portal(read_quests, walk_to_quest)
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
