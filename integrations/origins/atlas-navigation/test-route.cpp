#include "AtlasRoute.h"
#include <cassert>
#include <iostream>

using namespace atlas_route;

static void VerifyPath(const Grid& grid, Point start, Point goal)
{
	const auto path = Find(grid, start, goal);
	assert(!path.empty() && path.back() == goal);
	for (auto point : path)
	{
		assert(grid.Walkable(point) && ClearSegment(grid, start, point));
		start = point;
	}
}

int main()
{
	Grid grid{1024, 769, std::vector<std::uint8_t>(1024 * 769)};
	const Point start{4, 12}, goal{1000, 16};
	assert(Find(grid, start, goal).size() == 1);
	for (int y = 0; y < 730; ++y)
		grid.blocked[grid.Index({512, y})] = 1;
	assert(!ClearSegment(grid, start, goal));
	VerifyPath(grid, start, goal);
	for (int y = 730; y < grid.height; ++y)
		grid.blocked[grid.Index({512, y})] = 1;
	assert(Find(grid, start, goal).empty());
	assert(Find(grid, start, {-1, 0}).empty());
	assert(Find(grid, start, {512, 0}).empty());

	const Grid corners{2, 2, {0,1,1,0}};
	assert(Find(corners, {0,0}, {1,1}).empty());
	assert(!ClearSegment(corners, {0,0}, {1,1}));

	Grid dungeon{24, 18, std::vector<std::uint8_t>(24 * 18, 1)};
	for (int x = 1; x < 20; ++x)
		dungeon.blocked[dungeon.Index({x,2})] = dungeon.blocked[dungeon.Index({x,15})] = 0;
	for (int y = 2; y <= 15; ++y)
		dungeon.blocked[dungeon.Index({19,y})] = 0;
	VerifyPath(dungeon, {1,2}, {1,15});
	std::cout << "PASS direct path, cross-chunk wall detour, sealed wall, invalid target, diagonal corner and narrow dungeon corridor\n";
}
