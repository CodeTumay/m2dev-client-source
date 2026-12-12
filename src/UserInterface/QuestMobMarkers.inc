namespace
{
PyObject* chrGetQuestMobMarkers(PyObject*, PyObject* args)
{
	unsigned int race;
	if (!PyArg_ParseTuple(args, "I", &race))
		return nullptr;

	auto& characters = CPythonCharacterManager::Instance();
	auto* player = characters.GetMainInstancePtr();
	PyObject* markers = PyList_New(0);
	if (!markers || !player || player->IsDead() || !race)
		return markers;

	TPixelPosition origin;
	player->NEW_GetPixelPosition(&origin);
	std::vector<std::pair<float, CInstanceBase*>> nearby;
	for (auto it = characters.CharacterInstanceBegin(); it != characters.CharacterInstanceEnd(); ++it)
	{
		auto* actor = *it;
		if ((!actor->IsEnemy() && !actor->IsStone()) || actor->IsDead() || actor->GetRace() != race)
			continue;
		const float distance = actor->CalculateDistanceSq3d(origin);
		if (distance <= 1800.0f * 1800.0f)
			nearby.emplace_back(distance, actor);
	}
	std::sort(nearby.begin(), nearby.end(), [](const auto& a, const auto& b) {
		if (a.first != b.first)
			return a.first < b.first;
		return a.second->GetVirtualID() < b.second->GetVirtualID();
	});

	for (const auto& candidate : nearby)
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
}
