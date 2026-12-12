#pragma once

#include "AtlasRoute.h"

class CInstanceBase;

namespace atlas_presentation
{
inline std::vector<atlas_route::Point> waypoints;
inline std::size_t next = 0;
inline const CInstanceBase* walkingActor = nullptr;

inline void Clear()
{
	waypoints.clear();
	next = 0;
	walkingActor = nullptr;
}

inline bool IsWalking(const CInstanceBase* actor)
{
	return actor && walkingActor == actor && next < waypoints.size();
}
}
