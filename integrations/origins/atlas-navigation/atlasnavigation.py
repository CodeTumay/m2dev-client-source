import app
import background
import chat
import grp
import miniMap
import player


def text(tr, en):
    return tr if app.GetLocalePath().lower().endswith("/tr") else en


def notify(tr, en):
    chat.AppendChat(chat.CHAT_TYPE_INFO, text(tr, en))


def passed_waypoint(previous, x, y, goal_x, goal_y):
    if previous is None:
        return False
    dx, dy = x - previous[0], y - previous[1]
    step_squared = dx * dx + dy * dy
    if not 0 < step_squared <= 200 ** 2:
        return False
    sx, sy = goal_x - previous[0], goal_y - previous[1]
    along = float(sx * dx + sy * dy) / step_squared
    if not 0 < along < 1:
        return False
    return (sx - along * dx) ** 2 + (sy - along * dy) ** 2 <= 25 ** 2


class AtlasWalk(object):
    def __init__(self):
        self.waypoints = None

    def cancel(self, stop=False):
        if self.waypoints is not None:
            self.waypoints = None
            miniMap.ClearAtlasWaypoints()
            if stop:
                miniMap.StopAtlasWalk()

    def start(self, x, y):
        if player.IsAutoHuntRunning():
            notify("Y\xfcr\xfcy\xfc\xfe\xfc ba\xfelatmak i\xe7in Oto Av\xfd durdurun.",
                   "Stop Auto Hunt before starting atlas navigation.")
            return False
        points = miniMap.FindAtlasRoute(x, y)
        if not points:
            notify("Bu konuma y\xfcr\xfcyerek ula\xfe\xfdlam\xfdyor.", "No walking route to that location.")
            return False
        self.start_route(points)
        return True

    def start_route(self, points):
        self.cancel(True)
        self.map_name = background.GetCurrentMapName()
        self.character = player.GetMainCharacterIndex()
        self.destination = points[-1]
        self.retries = 2
        self.set_route(points)
        self.deadline = app.GetTime() + 6.0

    def set_route(self, points):
        miniMap.SetAtlasWaypoints(points)
        self.waypoints = points
        self.index = 0
        self.sent = False
        self.previous = None

    def update(self):
        if self.waypoints is None:
            return
        if (self.map_name != background.GetCurrentMapName() or
                self.character != player.GetMainCharacterIndex()):
            self.cancel()
            return
        if player.IsAutoHuntRunning():
            self.cancel()
            return
        now = app.GetTime()
        x, y, _ = player.GetMainCharacterPosition()
        goal_x, goal_y = self.waypoints[self.index]
        distance = (x - goal_x) ** 2 + (y - goal_y) ** 2
        mounted = player.IsMountingHorse()
        crossed = (mounted and distance <= 65 ** 2 and
                   passed_waypoint(self.previous, x, y, goal_x, goal_y))
        self.previous = (x, y)
        if crossed:
            if self.index + 1 == len(self.waypoints):
                self.cancel(True)
                return
            points = miniMap.FindAtlasRoute(*self.destination)
            if points:
                self.set_route(points)
                self.deadline = now + 6.0
                return
        if distance <= 25 ** 2:
            self.index += 1
            if self.index == len(self.waypoints):
                self.cancel(True)
                return
            miniMap.SetAtlasWaypointIndex(self.index)
            goal_x, goal_y = self.waypoints[self.index]
            distance = (x - goal_x) ** 2 + (y - goal_y) ** 2
            self.sent = False
            self.deadline = now + 6.0
        remaining = distance ** 0.5
        if not self.sent and miniMap.MoveAtlasWaypoint(goal_x, goal_y):
            self.sent = True
            self.closest = remaining
            self.last_progress = now
        if self.sent and remaining + 12.0 < self.closest:
            self.closest = remaining
            self.last_progress = now
            self.deadline = now + 6.0
        if mounted and self.sent and self.retries and now - self.last_progress >= 1.5:
            self.retries -= 1
            self.last_progress = now
            points = miniMap.FindAtlasRoute(*self.destination)
            if points:
                self.set_route(points)
                return
        if now >= self.deadline:
            self.cancel(True)
            notify("Y\xfcr\xfcy\xfc\xfe durdu. Haritadan ba\xfeka bir hedef se\xe7in.",
                   "Walking stopped. Choose another point on the map.")

    def draw_atlas(self, x, y, width, height, world_x, world_y):
        if not self.waypoints or not world_x or not world_y:
            return
        if self.map_name != background.GetCurrentMapName():
            return
        px, py, unused = player.GetMainCharacterPosition()
        if not (0 <= px < world_x and 0 <= py < world_y):
            return
        scale_x, scale_y = float(width) / world_x, float(height) / world_y
        points = [(x + int(px * scale_x), y + int(py * scale_y))]
        points.extend((x + int(wx * scale_x), y + int(wy * scale_y))
                      for wx, wy in self.waypoints[self.index:])
        segments = zip(points, points[1:])
        for shadow, color in ((1, (0.20, 0.10, 0.04, 0.90)), (0, (0.99, 0.76, 0.35, 1.0))):
            grp.SetColor(grp.GenerateColor(*color))
            for (start_x, start_y), (end_x, end_y) in segments:
                grp.RenderLine(start_x + shadow, start_y + shadow, end_x - start_x, end_y - start_y)
        end_x, end_y = points[-1]
        for offset_x, offset_y, dx, dy in ((0,-4,4,4),(4,0,-4,4),(0,4,-4,-4),(-4,0,4,-4)):
            grp.RenderLine(end_x + offset_x, end_y + offset_y, dx, dy)


walk = AtlasWalk()
