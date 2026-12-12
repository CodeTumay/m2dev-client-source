from pathlib import Path
import runpy
import sys
from types import SimpleNamespace


folder = Path(__file__).resolve().parent
state = SimpleNamespace()


def find_route(x, y):
    state.lookups.append((x, y))
    return state.route


sys.modules.update(
    app=SimpleNamespace(GetTime=lambda: state.time, GetLocalePath=lambda: "locale/tr"),
    background=SimpleNamespace(GetCurrentMapName=lambda: "village"),
    chat=SimpleNamespace(CHAT_TYPE_INFO=0, AppendChat=lambda _, message: state.messages.append(message)),
    grp=SimpleNamespace(),
    miniMap=SimpleNamespace(
        FindAtlasRoute=find_route,
        SetAtlasWaypoints=lambda points: None,
        SetAtlasWaypointIndex=lambda index: None,
        MoveAtlasWaypoint=lambda x, y: state.moves.append((x, y)) or True,
        ClearAtlasWaypoints=lambda: None,
        StopAtlasWalk=lambda: None,
    ),
    player=SimpleNamespace(
        IsAutoHuntRunning=lambda: False,
        IsMountingHorse=lambda: state.mounted,
        GetMainCharacterIndex=lambda: 1,
        GetMainCharacterPosition=lambda: state.position,
    ),
)
AtlasWalk = runpy.run_path(str(folder / "atlasnavigation.py"))["AtlasWalk"]


def setup(points, mounted=True):
    state.time, state.position, state.mounted = 0, (0, 0, 0), mounted
    state.lookups, state.moves, state.messages = [], [], []
    state.route = points
    route = AtlasWalk()
    assert route.start(*points[-1])
    route.update()
    return route


def step(route, time, x, y=0):
    state.time, state.position = time, (x, y, 0)
    route.update()


route = setup([(100, 0)])
step(route, 0.5, 65)
step(route, 0.7, 136)
assert route.waypoints is None and not state.messages

route = setup([(100, 0), (100, 200)])
step(route, 0.5, 65)
state.route = [(150, 100), (100, 200)]
step(route, 0.7, 136)
step(route, 0.8, 136)
assert state.lookups == [(100, 200)] * 2
assert state.moves[-1] == (150, 100)
step(route, 1.1, 150, 100)
step(route, 1.4, 100, 200)
assert route.waypoints is None and not state.messages

route = setup([(100, 0)])
step(route, 0.5, 65)
step(route, 2.1, 65)
step(route, 2.2, 65)
assert state.moves == [(100, 0)] * 2
step(route, 2.4, 98)
assert route.waypoints is None and not state.messages

route = setup([(100, 0)])
for when in (1.6, 1.7, 3.3, 3.4, 5.0, 6.0):
    step(route, when, 0)
assert state.lookups == [(100, 0)] * 3
assert route.waypoints is None and len(state.messages) == 1

route = setup([(100, 0)], mounted=False)
step(route, 0.5, 65)
step(route, 0.7, 136)
assert route.waypoints is not None and len(state.lookups) == 1
step(route, 0.9, 98)
assert route.waypoints is None

route = setup([(100, 0)])
step(route, 0.5, 60, 30)
step(route, 0.7, 136, 30)
assert route.waypoints is not None
print("PASS mounted overshoot, corner replanning, stop recovery, bounded timeout, off-route rejection and walking")
