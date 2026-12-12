import app
import background
import chat
import miniMap
import player


def text(tr, en):
    return tr if app.GetLocalePath().lower().endswith("/tr") else en


def notify(tr, en):
    chat.AppendChat(chat.CHAT_TYPE_INFO, text(tr, en))


class AtlasWalk(object):
    def __init__(self):
        self.waypoints = None

    def cancel(self, stop=False):
        if self.waypoints is not None:
            self.waypoints = None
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
        self.cancel(True)
        self.map_name = background.GetCurrentMapName()
        self.character = player.GetMainCharacterIndex()
        self.waypoints = points
        self.index = 0
        self.sent = False
        self.deadline = app.GetTime() + 6.0
        return True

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
        if distance <= 25 ** 2:
            self.index += 1
            if self.index == len(self.waypoints):
                self.cancel(True)
                return
            goal_x, goal_y = self.waypoints[self.index]
            distance = (x - goal_x) ** 2 + (y - goal_y) ** 2
            self.sent = False
            self.deadline = now + 6.0
        remaining = distance ** 0.5
        if not self.sent and miniMap.MoveAtlasWaypoint(goal_x, goal_y):
            self.sent = True
            self.closest = remaining
        if self.sent and remaining + 12.0 < self.closest:
            self.closest = remaining
            self.deadline = now + 6.0
        if now >= self.deadline:
            self.cancel(True)
            notify("Y\xfcr\xfcy\xfc\xfe durdu. Haritadan ba\xfeka bir hedef se\xe7in.",
                   "Walking stopped. Choose another point on the map.")


walk = AtlasWalk()
