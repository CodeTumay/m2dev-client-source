from pathlib import Path
import runpy
import sys
from types import ModuleType, SimpleNamespace


folder = Path(__file__).resolve().parent
sys.path.insert(0, str(folder))
for name in ("app", "atlasnavigation", "background", "chr", "event", "grp", "localeInfo", "miniMap", "nonplayer", "player", "quest", "quest_titles", "systemSetting", "wndMgr"):
    sys.modules[name] = ModuleType(name)
sys.modules["ui"] = SimpleNamespace(Window=object, Bar=object)
module = runpy.run_path(str(folder / "questtracking.py"))
objective = module["get_objective"]
category = module["classify"]
destination = module["walk_destination"]
compact_progress = module["compact_progress_text"]
for title in ("Hunting Mission 2", "Av G\xf6revi 2"):
    for defeated in (0, 1, 2, 3, 10):
        assert compact_progress((0, title, "{m171}", 10 - defeated, 1)) == "10/%d" % defeated
assert compact_progress((0, "A\xe7 Yabani K\xf6pek", "{m171}", 7, 1)) == "(7)"
assert compact_progress((0, "Find the City Guard", "", 0, 1)) == ""
assert objective("Hunting Mission 2", "{m171}", 7) == (171, 3, 10)
assert objective("Av G\xf6revi 2", "{m172}", 2) == (172, 3, 5)
assert objective("Av G\xf6revi 2", "{m172}", 0) is None
assert objective("Av G\xf6revi 2", "{m172}", 10) is None
assert objective("Av G\xf6revi 2", "{m101}", 5) is None
assert objective("First Assignment", "Remaining", 4) == (101, 5, 9)
assert objective("First Assignment", "Remaining", 0) is None
assert objective("First Assignment", "", 0) == (101, 0, 9)
assert objective("Destroy the Metin of Combat", "Remaining", 1) == (8002, 1, 2)
assert category("Biologist's Research", ()) == 3
assert category("Biyolo\xf0un \xddste\xf0i", ()) == 3
assert category("Event: Harvest Festival", ()) == 4
assert category("Find the City Guard", module["MAIN_TITLES"]) == 1
assert category("Destroy the Metin of Combat", ()) == 7
assert category("Daily Quests", ()) == 8
assert destination((0, "Av G\xf6revi 2", "{m171}", 7, 3)) == (171, False)
assert destination((0, "Find the City Guard", "", 0, 3)) == (20354, True)
assert destination((0, "A\xe7 Yabani K\xf6pek", "{m171}", 7, 3)) == (171, False)
assert destination((0, "A\xe7 Yabani K\xf6pek", "{m171}", 0, 3)) is None
assert destination((0, "Av G\xf6revi 2", "{m171}", 7, -1)) is None
assert destination((0, "Unknown quest", "", 0, 3)) is None
compact_title = module["compact_title"]
sys.modules["systemSetting"].GetLanguage = lambda: "tr"
sys.modules["nonplayer"].GetMonsterName = lambda race: "A\xe7 Yabani K\xf6pek" if race == 171 else ""
assert compact_title((0, "Av G\xf6revi 2", "{m171}", 10, 3)) == "A\xe7 Yabani K\xf6pek \xf6ld\xfcr"
sys.modules["systemSetting"].GetLanguage = lambda: "en"
sys.modules["nonplayer"].GetMonsterName = lambda race: "Hungry Wild Dog" if race == 171 else ""
assert compact_title((0, "Hunting Mission 2", "{m171}", 10, 3)) == "Kill Hungry Wild Dog"
assert compact_title((0, "Hunting Mission 2", "{m171}", 0, 3)) == "Kill Hungry Wild Dog"
assert compact_title((0, "Hunting Mission 2", "{m172}", 5, 3)) == "Hunting Mission 2"
assert compact_title((0, "Find the City Guard", "", 0, 3)) == "Find the City Guard"

HoverBar = module["HoverBar"]
events = []
bar = HoverBar()
bar.hover_in = lambda: events.append("in")
bar.hover_out = lambda: events.append("out")
bar.OnMouseOverIn()
bar.OnMouseOverOut()
assert events == ["in", "out"]


class FakeButton(object):
    def __init__(self):
        self.shown = False

    def Show(self):
        self.shown = True

    def Hide(self):
        self.shown = False


compact = object.__new__(module["Compact"])
go = FakeButton()
compact.rows = [((0, "Av G\xf6revi 2", "{m171}", 7, 3), None)]
caption = SimpleNamespace(SetLimitWidth=lambda width: None)
count, action = FakeButton(), FakeButton()
count.Show()
compact.widgets = [(None, caption, count, None, go, action)]
compact.hovered = 0
compact.apply_hover()
assert go.shown and action.shown and count.shown
compact.hovered = -1
compact.apply_hover()
assert not go.shown and not action.shown and count.shown

journal = object.__new__(module["Page"])
track = FakeButton()
go = FakeButton()
journal.visible = [(0, "Av G\xf6revi 2", "{m171}", 7, 3)]
journal.slots = [(None, None, None, None, None, track, go)]
journal.hovered = 0
journal.apply_hover()
assert go.shown and not track.shown
journal.hovered = -1
journal.apply_hover()
assert not go.shown and track.shown

walk = module["walk_to_quest"]
sys.modules["player"].IsAutoHuntRunning = lambda: False
sys.modules["player"].GetMainCharacterPosition = lambda: (800, 1000, 0)
sys.modules["chr"].GetQuestWalkTargets = (
    lambda race, npc: [(1600, 1000)] if (race, npc) == (171, 0) else [])
sys.modules["miniMap"].FindAtlasRoute = lambda x, y: [(800, 1000), (1400, 1000)]
started = []
sys.modules["atlasnavigation"].walk = SimpleNamespace(start_route=started.append)
sys.modules["atlasnavigation"].notify = lambda tr, en: None
walk((0, "Av G\xf6revi 2", "{m171}", 7, 3))
assert started and started[0][-1] == (1400, 1000)
calls = []
def find_visible_npc(race, npc):
    calls.append((race, npc))
    return [(1600, 1000)] if (race, npc) == (20354, True) else []
sys.modules["chr"].GetQuestWalkTargets = find_visible_npc
compact.rows = [((1, "Find the City Guard", "", 0, 4), None)]
compact.refresh = lambda: None
compact.go(0)
assert calls == [(20354, True)] and len(started) == 2
assert started[-1][-1] == (1400, 1000)
print("PASS quest categories, walk destinations, hover actions, routes and supported server counters")

navigation = module["questnavigation"]
assert module["track_objective"]((0, "Mob objective", "{m171}", 7, 0)) == (171, 7, None)
assert module["progress_text"]((171, 7, None)) == "(7)"

# A distant target remains routable when no entity has been replicated.
sys.modules["player"].GetName = lambda: "QueueTest"
sys.modules["app"].GetTime = lambda: 0.5
sys.modules["background"].GetCurrentMapName = lambda: navigation.MAPS[41][0]
sys.modules["chr"].GetQuestWalkTargets = lambda *_: []
sys.modules["miniMap"].FindAtlasRoute = lambda x, y: [(x, y)]
started[:] = []
row = (0, "Hunting Mission 2", "{m171}", 7, 0)
assert walk(row) and started
assert started[-1][-1] in navigation.SPAWNS[41][171]

# A server quest stage can identify an NPC even without an instance or title lookup.
started[:] = []
navigation.register_stage("32", "20354", "-")
assert walk((32, "NPC selection", "", 0, 0)) and started
assert started[-1][-1] in navigation.SPAWNS[41][20354]

# An authored objective can route through an actual map portal and then resume.
from_map = next(key for key, links in navigation.PORTALS.items() if links)
to_map, portal_x, portal_y = navigation.PORTALS[from_map][0]
_, base_x, base_y = navigation.MAPS[to_map]
sys.modules["background"].GetCurrentMapName = lambda: navigation.MAPS[from_map][0]
row = (37, "Visit the named place", "", 0, 0)
navigation.register_position("37", "99", to_map, base_x + 8000, base_y + 10000)
assert walk(row)
assert started[-1][-1] in {(x, y) for dest, x, y in navigation.PORTALS[from_map] if dest == to_map}
sys.modules["background"].GetCurrentMapName = lambda: navigation.MAPS[to_map][0]
navigation.continue_after_portal(lambda: [row], walk)
assert started[-1][-1] == (8000, 10000)
assert navigation.pending is None
navigation.remove_position("99")
assert not navigation.has_position(37)
print("PASS distant spawn fallback, stage NPC, physical portal and resumed destination")
