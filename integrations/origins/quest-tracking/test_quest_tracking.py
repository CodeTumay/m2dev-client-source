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
print("PASS quest categories and supported server counters")
