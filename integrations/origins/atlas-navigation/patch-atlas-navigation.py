from pathlib import Path
import shutil
import sys


FILES = Path(__file__).resolve().parent


def replace(path, edits):
    before = path.read_bytes()
    text = before.decode("latin1").replace("\r\n", "\n")
    for old, new in edits:
        if text.count(old) != 1:
            raise ValueError(f"Expected a single atlas integration point in {path}: {old!r}")
        text = text.replace(old, new, 1)
    if b"\r\n" in before:
        text = text.replace("\n", "\r\n")
    path.write_bytes(text.encode("latin1"))


def apply_native(source):
    interface = source / "UserInterface"
    for filename in ("AtlasRoute.h", "AtlasRouteBindings.inc",
                     "AtlasRoutePresentation.h", "AtlasRouteWorld.inc"):
        shutil.copyfile(FILES / filename, interface / filename)
    replace(interface / "PythonMiniMapModule.cpp", [
        ('#include "PythonMiniMap.h"\n', '#include "PythonMiniMap.h"\n#include "AtlasRouteBindings.inc"\n'),
        ('\tstatic PyMethodDef s_methods[] =\n\t{\n', '''\tstatic PyMethodDef s_methods[] =
\t{
\t\t{ "FindAtlasRoute", miniMapFindAtlasRoute, METH_VARARGS },
\t\t{ "MoveAtlasWaypoint", miniMapMoveAtlasWaypoint, METH_VARARGS },
\t\t{ "SetAtlasWaypoints", miniMapSetAtlasWaypoints, METH_VARARGS },
\t\t{ "SetAtlasWaypointIndex", miniMapSetAtlasWaypointIndex, METH_VARARGS },
\t\t{ "ClearAtlasWaypoints", miniMapClearAtlasWaypoints, METH_VARARGS },
\t\t{ "StopAtlasWalk", miniMapStopAtlasWalk, METH_VARARGS },
\t\t{ "GetAtlasTerrainPreview", miniMapAtlasTerrainPreview, METH_VARARGS },
'''),
    ])
    replace(interface / "InstanceBaseBattle.cpp", [
        ('#include "StdAfx.h"\n', '#include "StdAfx.h"\n#include "AtlasRoutePresentation.h"\n'),
        ("\tBOOL bUsingSkill = m_GraphicThingInstance.IsUsingSkill();\n",
         "\tBOOL bUsingSkill = m_GraphicThingInstance.IsUsingSkill();\n"
         "\tconst bool passAtlasMonsters = atlas_presentation::IsWalking(this) && IsWalking() && !bUsingSkill;\n"),
        ("\t\tif( bUsingSkill && !rkActorEach.IsDoor() )\n",
         "\t\tif (passAtlasMonsters && pkInstEach->IsEnemy() && !pkInstEach->IsDoor() && !pkInstEach->IsStone())\n"
         "\t\t\tcontinue;\n\n\t\tif( bUsingSkill && !rkActorEach.IsDoor() )\n"),
    ])
    replace(interface / "PythonApplication.cpp", [
        ("bool PERF_CHECKER_RENDER_GAME = false;\n",
         '#include "AtlasRouteWorld.inc"\n\nbool PERF_CHECKER_RENDER_GAME = false;\n'),
        ("\t\tm_pyBackground.RenderEffect();\n\n\t\tm_pyBackground.EndEnvironment();",
         "\t\tm_pyBackground.RenderEffect();\n\n\t\tm_pyBackground.EndEnvironment();\n\t\tRenderAtlasRouteWorld();"),
        ("\tDWORD t13=ELTimer_GetMSec();\n\tm_pyBackground.EndEnvironment();",
         "\tDWORD t13=ELTimer_GetMSec();\n\tm_pyBackground.EndEnvironment();\n\tRenderAtlasRouteWorld();"),
    ])


def apply_pack(root):
    shutil.copyfile(FILES / "atlasnavigation.py", root / "atlasnavigation.py")
    minimap = root / "uiminimap.py"
    text = minimap.read_bytes().decode("latin1").replace("\r\n", "\n")
    begin = text.index("\tdef CanOpenMap(self):\n")
    finish = text.index("\tdef OnScaleButton(self):\n", begin)
    replace(minimap, [
        ("import miniMap\n", "import miniMap\nimport atlasnavigation\nimport grp\n"),
        ("\tdef SetMapName(self, mapName):\n\t\tself.mapName = mapName\n",
         "\tdef SetMapName(self, mapName):\n\t\tif mapName != self.mapName and self.AtlasMainWindow:\n"
         "\t\t\tself.Hide()\n\t\t\tself.AtlasMainWindow.terrain = None\n\t\tself.mapName = mapName\n"),
        ('\t\t\tself.AddFlag("not_pick")\n\n\t\tdef OnUpdate(self):',
         '\t\t\tself.AddFlag("not_pick")\n\t\t\tself.terrain = None\n\n\t\tdef OnUpdate(self):'),
        ("\t\t\tminiMap.UpdateAtlas()\n", "\t\t\tif not self.terrain:\n\t\t\t\tminiMap.UpdateAtlas()\n"),
        ("\t\t\tminiMap.RenderAtlas(fx, fy)\n", '''\t\t\tif not self.terrain:
\t\t\t\tminiMap.RenderAtlas(fx, fy)
\t\t\t\tready, width, height = miniMap.GetAtlasSize()
\t\t\t\tif ready:
\t\t\t\t\tready, worldX, worldY = miniMap.GetAtlasMaxSize()
\t\t\t\t\tif ready:
\t\t\t\t\t\tatlasnavigation.walk.draw_atlas(x, y, width, height, worldX, worldY)
\t\t\t\treturn
\t\t\tcolumns, rows, worldX, worldY, spans = self.terrain
\t\t\twidth, height = self.GetWidth(), self.GetHeight()
\t\t\tgrp.SetColor(grp.GenerateColor(0.10, 0.09, 0.08, 1.0))
\t\t\tgrp.RenderBar(x, y, width, height)
\t\t\tgrp.SetColor(grp.GenerateColor(0.35, 0.30, 0.21, 1.0))
\t\t\tfor row, first, last in spans:
\t\t\t\tleft = first * width // columns
\t\t\t\ttop = row * height // rows
\t\t\t\tgrp.RenderBar(x + left, y + top, last * width // columns - left,
\t\t\t\t              (row + 1) * height // rows - top)
\t\t\tpx, py, unused = player.GetMainCharacterPosition()
\t\t\tif 0 <= px < worldX and 0 <= py < worldY:
\t\t\t\tgrp.SetColor(grp.GenerateColor(1.0, 0.88, 0.35, 1.0))
\t\t\t\tgrp.RenderBar(x + int(px * width / worldX) - 2,
\t\t\t\t              y + int(py * height / worldY) - 2, 5, 5)
\t\t\tatlasnavigation.walk.draw_atlas(x, y, width, height, worldX, worldY)
'''),
        ('self.board.SAFE_SetEvent("MOUSE_LEFT_BUTTON", self.__WarpForGM)',
         'self.board.SAFE_SetEvent("MOUSE_LEFT_BUTTON", self.__WalkToClick)'),
        (text[begin:finish], '''\tdef __WalkToClick(self):
\t\tx, y = self.AtlasMainWindow.GetMouseLocalPosition()
\t\tif self.AtlasMainWindow.terrain:
\t\t\twidth, height = self.AtlasMainWindow.GetWidth(), self.AtlasMainWindow.GetHeight()
\t\t\tworldX, worldY = self.AtlasMainWindow.terrain[2:4]
\t\telse:
\t\t\tready, width, height = miniMap.GetAtlasSize()
\t\t\tif not ready:
\t\t\t\treturn
\t\t\tready, worldX, worldY = miniMap.GetAtlasMaxSize()
\t\t\tif not ready:
\t\t\t\treturn
\t\tif 0 <= x < width and 0 <= y < height:
\t\t\tatlasnavigation.walk.start(int(x * float(worldX) / width),
\t\t\t                           int(y * float(worldY) / height))

\tdef __LoadTerrainPreview(self):
\t\tpreview = miniMap.GetAtlasTerrainPreview()
\t\tif not preview:
\t\t\treturn False
\t\tcolumns, rows, worldX, worldY, pixels = preview
\t\tspans = []
\t\tfor row in xrange(rows):
\t\t\tfirst = None
\t\t\tfor column in xrange(columns + 1):
\t\t\t\tif column < columns and pixels[row * columns + column] == "1":
\t\t\t\t\tif first is None:
\t\t\t\t\t\tfirst = column
\t\t\t\telif first is not None:
\t\t\t\t\tspans.append((row, first, column))
\t\t\t\t\tfirst = None
\t\tself.AtlasMainWindow.terrain = (columns, rows, worldX, worldY, spans)
\t\treturn True

'''),
        ("\t\t(_, atlasSizeX, atlasSizeY) = miniMap.GetAtlasSize()\n",
         '''\t\tif self.AtlasMainWindow.terrain:
\t\t\tcolumns, rows = self.AtlasMainWindow.terrain[:2]
\t\t\tcell = 288.0 * scale / max(columns, rows)
\t\t\tatlasSizeX, atlasSizeY = int(columns * cell), int(rows * cell)
\t\t\tself.AtlasMainWindow.SetSize(atlasSizeX, atlasSizeY)
\t\telse:
\t\t\t(_, atlasSizeX, atlasSizeY) = miniMap.GetAtlasSize()
'''),
        ("\t\tminiMap.RenderAtlas(fx, fy)\n\n\tdef __ToggleScale", "\t\tif not self.AtlasMainWindow.terrain:\n\t\t\tminiMap.RenderAtlas(fx, fy)\n\n\tdef __ToggleScale"),
        ("\t\tif False == self.board.IsIn():\n", "\t\tif self.AtlasMainWindow.terrain or not self.board.IsIn():\n"),
        ('''\t\t(miniMapMousePosX, miniMapMousePosY) = self.AtlasMainWindow.GetMouseLocalPosition()
\t\t(bGet, atlasSizeX, atlasSizeY) = miniMap.GetAtlasSize()
\t\t(bGet, maxSizeX, maxSizeY) = miniMap.GetAtlasMaxSize()
\t\tmaxSizeX /= 100
\t\tmaxSizeY /= 100

\t\tsizeX = float(maxSizeX) / atlasSizeX
\t\tsizeY = float(maxSizeY) / atlasSizeY
\t\tlocalMapPosX = miniMapMousePosX * sizeX
\t\tlocalMapPosY = miniMapMousePosY * sizeY
\t\tself.warp_pos = (localMapPosX, localMapPosY)
''', ""),
        ("\t\tself.warp_pos = (0, 0)\n", ""),
        ("\t\tif not self.CanOpenMap():\n\t\t\treturn\n\n\t\tif self.AtlasMainWindow:", '''\t\tself.AtlasMainWindow.terrain = None
\t\tif not miniMap.IsAtlas() and not self.__LoadTerrainPreview():
\t\t\tatlasnavigation.notify("Bu haritan\\xfdn g\\xf6r\\xfcn\\xfcm\\xfc kullan\\xfdlam\\xfdyor.", "This map has no available atlas.")
\t\t\treturn

\t\tif self.AtlasMainWindow:'''),
        ("\t\tself.__RefreshScale()\n\t\tui.ScriptWindow.Show(self)", "\t\tself.AtlasMainWindow.Show()\n\t\tself.__RefreshScale()\n\t\tui.ScriptWindow.Show(self)"),
        ("\tdef ShowAtlas(self):\n\t\tif not miniMap.IsAtlas():\n\t\t\treturn\n", "\tdef ShowAtlas(self):\n"),
        ("\tdef ToggleAtlasWindow(self):\n\t\tif not miniMap.IsAtlas():\n\t\t\treturn\n", "\tdef ToggleAtlasWindow(self):\n"),
    ])
    replace(root / "game.py", [
        ("import uiGameMaster\n", "import uiGameMaster\nimport atlasnavigation\n"),
        ("\tdef Close(self):\n", "\tdef Close(self):\n\t\tatlasnavigation.walk.cancel()\n"),
        ("\tdef OnMouseLeftButtonDown(self):\n", "\tdef OnMouseLeftButtonDown(self):\n\t\tatlasnavigation.walk.cancel()\n"),
        ("\t\tapp.UpdateGame()\n", "\t\tapp.UpdateGame()\n\t\tatlasnavigation.walk.update()\n"),
        ("\t\tif self.onPressKeyDict:\n", '''\t\tif key in (app.DIK_W, app.DIK_A, app.DIK_S, app.DIK_D, app.DIK_UP,
\t\t           app.DIK_DOWN, app.DIK_LEFT, app.DIK_RIGHT, app.DIK_SPACE, app.DIK_ESC):
\t\t\tatlasnavigation.walk.cancel(True)
\t\tif self.onPressKeyDict:
'''),
    ])


if __name__ == "__main__":
    {"native": apply_native, "pack": apply_pack}[sys.argv[1]](Path(sys.argv[2]))
