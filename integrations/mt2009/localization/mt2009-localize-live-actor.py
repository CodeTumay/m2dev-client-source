from pathlib import Path


SOURCE = Path(r"D:\CodexBuild\mt2009-aervyron\mt2009 - FULL SOURCE\Source\Source Client")
path = SOURCE / "UserInterface/InstanceBase.cpp"
data = path.read_bytes()
newline = b"\r\n" if b"\r\n" in data else b"\n"
start = data.index(b"void CInstanceBase::__Create_SetName(")
end = data.index(b"void CInstanceBase::__Create_SetWarpName(", start)
original = data[start:end]
if b"localizedName" not in original:
    anchor = b"#if defined(WJ_SHOW_MOB_INFO) && defined(ENABLE_SHOW_MOBAIFLAG)"
    setup = b"""
    const auto& originalName = c_rkCreateData.m_stName;
    const char* localizedName = nullptr;
    auto& nonPlayer = CPythonNonPlayer::Instance();
    const auto* prototype = nonPlayer.GetTable(c_rkCreateData.m_dwRace);
    const bool usesPrototypeName = prototype && originalName == prototype->szLocaleName;
    const bool shouldLocalize = IsEnemy() || IsStone() || (IsNPC() && usesPrototypeName);
    if (shouldLocalize)
        nonPlayer.GetName(c_rkCreateData.m_dwRace, &localizedName);
    const std::string displayName = localizedName && *localizedName ? localizedName : originalName;
""".replace(b"\n", newline)
    corrected = original.replace(b"c_rkCreateData.m_stName", b"displayName").replace(anchor, setup + anchor, 1)
    assert corrected != original and corrected.count(b"const std::string displayName") == 1
    path.write_bytes(data[:start] + corrected + data[end:])
