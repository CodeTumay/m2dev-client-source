#include "AtlasRoute.h"
#include "AtlasRoutePresentation.h"
#include "InstanceBase.h"
#include "PythonBackground.h"
#include "PythonPlayer.h"
#include "../EterPack/EterPackManager.h"

namespace
{
const int AtlasCellSize = CTerrainImpl::HALF_CELLSCALE;

atlas_route::Grid* GetAtlasWalkGrid()
{
	auto& background = CPythonBackground::Instance();
	if (!background.IsMapOutdoor() || !background.IsMapReady())
		return nullptr;
	auto& map = background.GetMapOutdoorRef();
	short chunksX = 0, chunksY = 0;
	map.GetTerrainCount(&chunksX, &chunksY);
	if (chunksX <= 0 || chunksY <= 0 || chunksX > 32 || chunksY > 32 ||
		static_cast<int>(chunksX) * chunksY > 256)
		return nullptr;

	const auto& directory = map.GetMapDataDirectory();
	constexpr int tileWidth = CTerrainImpl::ATTRMAP_XSIZE;
	constexpr int tileHeight = CTerrainImpl::ATTRMAP_YSIZE;
	static std::string loadedDirectory;
	static atlas_route::Grid grid;
	static bool hasTerrain = false;
	if (directory == loadedDirectory && grid.width == chunksX * tileWidth &&
		grid.height == chunksY * tileHeight)
		return hasTerrain ? &grid : nullptr;

	loadedDirectory = directory;
	grid.width = chunksX * tileWidth;
	grid.height = chunksY * tileHeight;
	grid.blocked.assign(grid.width * grid.height, 1);
	hasTerrain = false;
	for (int chunkX = 0; chunkX < chunksX; ++chunkX)
	{
		for (int chunkY = 0; chunkY < chunksY; ++chunkY)
		{
			char suffix[24];
			snprintf(suffix, sizeof(suffix), "\\%06d\\attr.atr", chunkX * 1000 + chunkY);
			const std::string path = directory + suffix;
			CMappedFile mapped;
			LPCVOID data = nullptr;
			if (!CEterPackManager::Instance().Get(mapped, path.c_str(), &data) ||
				mapped.Size() != 6 + tileWidth * tileHeight)
				continue;
			const auto* attrs = static_cast<const unsigned char*>(data);
			const auto word = [attrs](int index) { return attrs[index] | (attrs[index + 1] << 8); };
			if (word(0) != 2634 || word(2) != tileWidth || word(4) != tileHeight)
				continue;
			hasTerrain = true;
			for (int row = 0; row < tileHeight; ++row)
			{
				const int target = (chunkY * tileHeight + row) * grid.width + chunkX * tileWidth;
				for (int column = 0; column < tileWidth; ++column)
					grid.blocked[target + column] = (attrs[6 + row * tileWidth + column] & CTerrainImpl::ATTRIBUTE_BLOCK) != 0;
			}
		}
	}
	return hasTerrain ? &grid : nullptr;
}

PyObject* miniMapFindAtlasRoute(PyObject*, PyObject* args)
{
	int x, y;
	if (!PyArg_ParseTuple(args, "ii", &x, &y))
		return nullptr;
	auto* actor = CPythonPlayer::Instance().NEW_GetMainActorPtr();
	auto* grid = GetAtlasWalkGrid();
	if (!actor || actor->IsDead() || !grid || x < 0 || y < 0 ||
		x >= grid->width * AtlasCellSize || y >= grid->height * AtlasCellSize)
		return Py_BuildNone();

	TPixelPosition position;
	actor->NEW_GetPixelPosition(&position);
	if (position.x < 0 || position.y < 0)
		return Py_BuildNone();
	const atlas_route::Point start{static_cast<int>(position.x) / AtlasCellSize,
		static_cast<int>(position.y) / AtlasCellSize};
	const auto path = atlas_route::Find(*grid, start, {x / AtlasCellSize, y / AtlasCellSize});
	if (path.empty())
		return Py_BuildNone();
	auto* result = PyList_New(path.size());
	if (!result)
		return nullptr;
	for (std::size_t i = 0; i < path.size(); ++i)
	{
		const auto cell = path[i];
		auto* waypoint = Py_BuildValue("(ii)", cell.x * AtlasCellSize + AtlasCellSize / 2,
			cell.y * AtlasCellSize + AtlasCellSize / 2);
		if (!waypoint)
		{
			Py_DECREF(result);
			return nullptr;
		}
		PyList_SET_ITEM(result, i, waypoint);
	}
	return result;
}

PyObject* miniMapMoveAtlasWaypoint(PyObject*, PyObject* args)
{
	int x, y;
	if (!PyArg_ParseTuple(args, "ii", &x, &y))
		return nullptr;
	auto& player = CPythonPlayer::Instance();
	auto* actor = player.NEW_GetMainActorPtr();
	if (!actor || actor->IsDead() || actor->IsAttacking() || player.IsAutoHuntRunning())
		Py_RETURN_FALSE;
	auto* grid = GetAtlasWalkGrid();
	if (!grid || x < 0 || y < 0 || !grid->Walkable({x / AtlasCellSize, y / AtlasCellSize}))
		Py_RETURN_FALSE;
	player.NEW_CancelFishing();
	const TPixelPosition destination(x, y, 0);
	const bool moving = actor->NEW_MoveToDestPixelPositionDirection(destination);
	if (moving && actor->IsMountingHorse())
	{
		// Prevent mounted root motion from carrying the actor along the old
		// heading while it turns onto the new atlas segment.
		TPixelPosition current;
		actor->NEW_GetPixelPosition(&current);
		if (current.x != destination.x || current.y != destination.y)
		{
			const float rotation = actor->NEW_GetAdvancingRotationFromDestPixelPosition(destination);
			actor->SetRotation(rotation);
			actor->SetAdvancingRotation(rotation);
		}
	}
	if (moving && atlas_presentation::next < atlas_presentation::waypoints.size())
		atlas_presentation::walkingActor = actor;
	return PyBool_FromLong(moving);
}

PyObject* miniMapSetAtlasWaypoints(PyObject*, PyObject* args)
{
	PyObject* list;
	if (!PyArg_ParseTuple(args, "O!", &PyList_Type, &list))
		return nullptr;
	std::vector<atlas_route::Point> points;
	const auto count = PyList_GET_SIZE(list);
	points.reserve(count);
	for (Py_ssize_t i = 0; i < count; ++i)
	{
		int x, y;
		if (!PyArg_ParseTuple(PyList_GET_ITEM(list, i), "ii", &x, &y))
			return nullptr;
		points.push_back({x, y});
	}
	atlas_presentation::Clear();
	atlas_presentation::waypoints.swap(points);
	return Py_BuildNone();
}

PyObject* miniMapSetAtlasWaypointIndex(PyObject*, PyObject* args)
{
	int index;
	if (!PyArg_ParseTuple(args, "i", &index))
		return nullptr;
	if (index < 0 || static_cast<std::size_t>(index) >= atlas_presentation::waypoints.size())
	{
		PyErr_SetString(PyExc_ValueError, "Invalid atlas waypoint index");
		return nullptr;
	}
	atlas_presentation::next = index;
	return Py_BuildNone();
}

PyObject* miniMapClearAtlasWaypoints(PyObject*, PyObject*)
{
	atlas_presentation::Clear();
	return Py_BuildNone();
}

PyObject* miniMapStopAtlasWalk(PyObject*, PyObject*)
{
	CPythonPlayer::Instance().NEW_Stop();
	return Py_BuildNone();
}

PyObject* miniMapAtlasTerrainPreview(PyObject*, PyObject*)
{
	const auto* grid = GetAtlasWalkGrid();
	if (!grid)
		return Py_BuildNone();
	const int reference = (std::max)(grid->width, grid->height);
	const int columns = (std::max)(1, grid->width * 72 / reference);
	const int rows = (std::max)(1, grid->height * 72 / reference);
	std::string pixels;
	pixels.reserve(columns * rows);
	for (int y = 0; y < rows; ++y)
		for (int x = 0; x < columns; ++x)
			pixels.push_back(grid->Walkable({(2*x+1)*grid->width/(2*columns),
				(2*y+1)*grid->height/(2*rows)}) ? '1' : '0');
	return Py_BuildValue("(iiiis#)", columns, rows, grid->width * AtlasCellSize,
		grid->height * AtlasCellSize, pixels.data(), static_cast<int>(pixels.size()));
}
}
