from pathlib import Path
import runpy
import sys
from types import ModuleType, SimpleNamespace


folder = Path(__file__).resolve().parent
sys.path.insert(0, str(folder))
for name in ("app", "atlasnavigation", "chr", "event", "grp", "localeInfo", "miniMap", "nonplayer", "player", "quest", "quest_titles", "systemSetting", "wndMgr"):
    sys.modules[name] = ModuleType(name)
sys.modules["ui"] = SimpleNamespace(Window=object, Bar=object)
module = runpy.run_path(str(folder / "questtracking.py"))
objective = module["get_objective"]
category = module["classify"]
destination = module["walk_destination"]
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
assert destination((0, "Av G\xf6revi 2", "{m171}", 7, -1)) is None
assert destination((0, "Unknown quest", "", 0, 3)) is None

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
compact.widgets = [(None, None, None, (None, None), go, None)]
compact.hovered = 0
compact.apply_hover()
assert go.shown
compact.hovered = -1
compact.apply_hover()
assert not go.shown
print("PASS quest categories, walk destinations, hover actions and supported server counters")
