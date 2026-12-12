#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <queue>
#include <vector>

namespace atlas_route
{
struct Point
{
	int x, y;
	bool operator==(const Point& other) const { return x == other.x && y == other.y; }
};

struct Grid
{
	int width = 0;
	int height = 0;
	std::vector<std::uint8_t> blocked;

	int Index(Point point) const { return point.y * width + point.x; }
	Point At(int index) const { return {index % width, index / width}; }
	bool Contains(Point point) const
	{
		return point.x >= 0 && point.y >= 0 && point.x < width && point.y < height;
	}
	bool Walkable(Point point) const
	{
		return Contains(point) && !blocked[Index(point)];
	}
};

inline bool ClearSegment(const Grid& grid, Point from, Point to)
{
	const int xDistance = std::abs(to.x - from.x);
	const int yDistance = std::abs(to.y - from.y);
	const int xDirection = to.x > from.x ? 1 : -1;
	const int yDirection = to.y > from.y ? 1 : -1;
	int xSteps = 0, ySteps = 0;
	while (xSteps < xDistance || ySteps < yDistance)
	{
		const int xCross = (1 + 2 * xSteps) * yDistance;
		const int yCross = (1 + 2 * ySteps) * xDistance;
		if (xCross == yCross)
		{
			if (!grid.Walkable({from.x + xDirection, from.y}) ||
				!grid.Walkable({from.x, from.y + yDirection}))
				return false;
			from.x += xDirection;
			from.y += yDirection;
			++xSteps;
			++ySteps;
		}
		else if (xCross < yCross)
		{
			from.x += xDirection;
			++xSteps;
		}
		else
		{
			from.y += yDirection;
			++ySteps;
		}
		if (!grid.Walkable(from))
			return false;
	}
	return true;
}

inline std::vector<Point> Find(const Grid& grid, Point start, Point goal)
{
	if (!grid.Contains(start) || !grid.Walkable(goal))
		return {};
	if (start == goal)
		return {goal};

	const auto estimate = [goal](Point point)
	{
		const int dx = std::abs(goal.x - point.x);
		const int dy = std::abs(goal.y - point.y);
		return 10 * (std::max)(dx, dy) + 4 * (std::min)(dx, dy);
	};
	struct Node
	{
		int index, distance, estimate;
		bool operator<(const Node& other) const
		{
			const int score = distance + estimate;
			const int otherScore = other.distance + other.estimate;
			return score == otherScore ? estimate > other.estimate : score > otherScore;
		}
	};

	if (ClearSegment(grid, start, goal))
		return {goal};

	const int first = grid.Index(start), last = grid.Index(goal);
	std::vector<int> distance(grid.blocked.size(), -1);
	std::vector<int> parent(grid.blocked.size(), -1);
	std::priority_queue<Node> frontier;
	distance[first] = 0;
	frontier.push({first, 0, estimate(start)});
	constexpr Point directions[] = {{1,0},{0,1},{-1,0},{0,-1},{1,1},{-1,1},{-1,-1},{1,-1}};

	while (!frontier.empty())
	{
		const Node node = frontier.top();
		frontier.pop();
		if (node.index == last)
			break;
		if (distance[node.index] != node.distance)
			continue;
		const auto current = grid.At(node.index);
		for (const auto step : directions)
		{
			const Point next{current.x + step.x, current.y + step.y};
			if (!grid.Walkable(next))
				continue;
			const bool diagonal = step.x && step.y;
			if (diagonal && (!grid.Walkable({next.x, current.y}) || !grid.Walkable({current.x, next.y})))
				continue;
			const int index = grid.Index(next);
			const int cost = node.distance + (diagonal ? 14 : 10);
			if (distance[index] >= 0 && distance[index] <= cost)
				continue;
			distance[index] = cost;
			parent[index] = node.index;
			frontier.push({index, cost, estimate(next)});
		}
	}
	if (parent[last] < 0)
		return {};
	std::vector<Point> cells;
	for (int index = last; index != first; index = parent[index])
		cells.push_back(grid.At(index));
	std::reverse(cells.begin(), cells.end());

	std::vector<Point> waypoints;
	for (std::size_t index = 0; index < cells.size();)
	{
		auto next = index + 1;
		while (next < cells.size() && next <= index + 12 && ClearSegment(grid, start, cells[next]))
			++next;
		start = cells[next - 1];
		waypoints.push_back(start);
		index = next;
	}
	return waypoints;
}
}
