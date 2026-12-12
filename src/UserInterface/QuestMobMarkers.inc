namespace
{
auto FindQuestActors(unsigned int race, bool npc, float limit)
{
	std::vector<std::pair<float, CInstanceBase*>> nearby;
	auto& characters = CPythonCharacterManager::Instance();
	auto* player = characters.GetMainInstancePtr();
	if (!player || player->IsDead() || !race)
		return nearby;

	TPixelPosition origin;
	player->NEW_GetPixelPosition(&origin);
	for (auto it = characters.CharacterInstanceBegin(); it != characters.CharacterInstanceEnd(); ++it)
	{
		auto* actor = *it;
		const bool matchingType = npc ? actor->IsNPC() : (actor->IsEnemy() || actor->IsStone());
		if (!matchingType || actor->IsDead() || actor->GetRace() != race)
			continue;
		const float distance = actor->CalculateDistanceSq3d(origin);
		if (distance <= limit * limit)
			nearby.emplace_back(distance, actor);
	}
	std::sort(nearby.begin(), nearby.end(), [](const auto& a, const auto& b) {
		if (a.first != b.first)
			return a.first < b.first;
		return a.second->GetVirtualID() < b.second->GetVirtualID();
	});
	return nearby;
}

PyObject* chrGetQuestMobMarkers(PyObject*, PyObject* args)
{
	unsigned int race;
	if (!PyArg_ParseTuple(args, "I", &race))
		return nullptr;
	PyObject* markers = PyList_New(0);
	if (!markers)
		return nullptr;
	for (const auto& candidate : FindQuestActors(race, false, 1800.0f))
	{
		auto* actor = candidate.second;
		TPixelPosition position;
		actor->NEW_GetPixelPosition(&position);
		float x, y, depth;
		CPythonGraphic::Instance().ProjectPosition(position.x, -position.y,
			position.z + actor->GetGraphicThingInstanceRef().GetHeight() + 30.0f, &x, &y, &depth);
		if (!(depth >= 0.0f && depth < 1.0f && x >= 12.0f && y >= 35.0f &&
			x < CPythonApplication::Instance().GetWidth() - 12.0f &&
			y < CPythonApplication::Instance().GetHeight()))
			continue;
		PyObject* point = Py_BuildValue("(ii)", static_cast<int>(x), static_cast<int>(y));
		const int result = point ? PyList_Append(markers, point) : -1;
		Py_XDECREF(point);
		if (result < 0)
		{
			Py_DECREF(markers);
			return nullptr;
		}
		if (PyList_GET_SIZE(markers) == 8)
			break;
	}
	return markers;
}

PyObject* chrGetQuestWalkTargets(PyObject*, PyObject* args)
{
	unsigned int race;
	int npc;
	if (!PyArg_ParseTuple(args, "Ii", &race, &npc))
		return nullptr;
	auto nearby = FindQuestActors(race, npc != 0, 6000.0f);
	const auto count = (std::min)(nearby.size(), std::size_t{6});
	PyObject* targets = PyList_New(count);
	if (!targets)
		return nullptr;
	for (std::size_t i = 0; i < count; ++i)
	{
		TPixelPosition position;
		nearby[i].second->NEW_GetPixelPosition(&position);
		PyObject* point = Py_BuildValue("(ii)", static_cast<int>(position.x), static_cast<int>(position.y));
		if (!point)
		{
			Py_DECREF(targets);
			return nullptr;
		}
		PyList_SET_ITEM(targets, i, point);
	}
	return targets;
}
}
