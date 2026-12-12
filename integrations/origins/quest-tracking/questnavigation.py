from collections import deque

import app
import atlasnavigation
import background
import miniMap
import player

from questnavigationdata import MAPS, PORTALS, SPAWNS


MAP_IDS = {value[0].lower(): key for key, value in MAPS.items()}
positions = {}
stages = {}
pending = None


def register_position(quest_id, target_id, map_id, x, y):
    positions[int(target_id)] = (int(quest_id), int(map_id), int(x), int(y))


def remove_position(target_id):
    positions.pop(int(target_id), None)


def register_stage(quest_id, npcs, mobs):
    def ids(value):
        return tuple(int(token) for token in value.split(',') if token.isdigit())
    stages[int(quest_id)] = ids(npcs), ids(mobs)


def has_position(quest_id):
    return any(index == quest_id for index, _, _, _ in positions.values())


def stage_targets(quest_id):
    npcs, mobs = stages.get(quest_id, ((), ()))
    return tuple((race, False) for race in mobs) + tuple((race, True) for race in npcs)


def reset_stage():
    positions.clear()
    stages.clear()


def current_map():
    name = background.GetCurrentMapName().replace(chr(92), '/').rsplit('/', 1)[-1]
    return MAP_IDS.get(name.lower())


def distance(point, x, y):
    return (point[0] - x) ** 2 + (point[1] - y) ** 2


def portal_path(source, destinations):
    seen = {source}
    queue = deque()
    x, y, _ = player.GetMainCharacterPosition()
    for destination, px, py in sorted(PORTALS.get(source, ()), key=lambda row: distance(row[1:], x, y)):
        queue.append((destination, (destination, px, py)))
    while queue:
        map_id, first = queue.popleft()
        if map_id in seen:
            continue
        if map_id in destinations:
            yield first
            continue
        seen.add(map_id)
        for destination, _, _ in PORTALS.get(map_id, ()):
            if destination not in seen:
                queue.append((destination, first))


def start_position(x, y, tolerance):
    points = miniMap.FindAtlasRoute(x, y)
    if points and distance(points[-1], x, y) <= tolerance ** 2:
        atlasnavigation.walk.start_route(points)
        return True
    return False


def walk_to_catalogue(row, destination):
    global pending
    map_id = current_map()
    if map_id is None:
        return False
    quest_id = row[0]
    px, py, _ = player.GetMainCharacterPosition()
    exact = [(target_map, x, y) for index, target_map, x, y in positions.values()
             if quest_id == index and target_map in MAPS]
    for target_map, x, y in sorted(exact, key=lambda entry: distance(entry[1:], px, py)):
        if target_map == map_id:
            _, left, top = MAPS[map_id]
            if distance((x - left, y - top), px, py) <= 160 ** 2:
                atlasnavigation.notify("G\xf6rev hedefine ula\xfet\xfdn.", "You have reached the quest target.")
                return True
            if start_position(x - left, y - top, 160):
                return True

    npcs, mobs = stages.get(quest_id, ((), ()))
    if destination:
        race, npc = destination
        candidates = (race,)
        if npc:
            candidates += tuple(value for value in npcs if value != race)
    else:
        candidates = mobs or npcs

    nearby_spawns = SPAWNS.get(map_id, {})
    if not exact:
        local = {point for race in candidates for point in nearby_spawns.get(race, ())}
        for x, y in sorted(local, key=lambda point: distance(point, px, py))[:12]:
            if distance((x, y), px, py) <= 160 ** 2:
                atlasnavigation.notify("G\xf6rev alan\xfdna ula\xfet\xfdn.", "You have reached the quest area.")
                return True
            if start_position(x, y, 240):
                return True

    destinations = {entry[0] for entry in exact}
    if not destinations:
        destinations = {key for key, spawns in SPAWNS.items() if any(race in spawns for race in candidates)}
    destinations.discard(map_id)
    for next_map, x, y in portal_path(map_id, destinations):
        if start_position(x, y, 180):
            pending = (player.GetName(), row[:2], next_map, app.GetTime() + 180)
            return True
    return False


def cancel_pending():
    global pending
    pending = None


def continue_after_portal(read_quests, start):
    global pending
    if pending is None:
        return
    character, quest_key, expected, expires = pending
    if app.GetTime() > expires or (player.GetName() and player.GetName() != character):
        pending = None
        return
    if current_map() != expected:
        return
    row = next((row for row in read_quests() if row[:2] == quest_key), None)
    if row is not None:
        pending = None
        start(row)
