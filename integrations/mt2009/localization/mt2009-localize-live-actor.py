from pathlib import Path
import sys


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


# Locale mob_names already contains the complete display label, without server coordinates.
data = path.read_bytes()
old_warp_name = b'''		std::string strName = c_szName;
		int iFindingPos = strName.find_first_of(" ", 0);
		if (iFindingPos > 0)
		{
			strName.resize(iFindingPos);
		}
		SetNameString(strName.c_str(), strName.length());'''.replace(b"\n", newline)
new_warp_name = b"		SetNameString(c_szName, strlen(c_szName));"
if old_warp_name in data:
    assert data.count(old_warp_name) == 1
    path.write_bytes(data.replace(old_warp_name, new_warp_name))
else:
    assert new_warp_name in data

data = path.read_bytes()
old_name_test = b"    const bool usesPrototypeName = prototype && originalName == prototype->szLocaleName;"
new_name_test = b"""    const bool usesPrototypeName = prototype && (
        originalName == prototype->szLocaleName ||
        originalName == std::to_string(c_rkCreateData.m_dwRace) ||
        originalName.empty());""".replace(b"\n", newline)
if old_name_test in data:
    assert data.count(old_name_test) == 1
    path.write_bytes(data.replace(old_name_test, new_name_test))
else:
    assert new_name_test in data

data = path.read_bytes()
old_localization_rule = b"    const bool shouldLocalize = IsEnemy() || IsStone() || (IsNPC() && usesPrototypeName);"
npc_localization_rule = b"""    const DWORD race = c_rkCreateData.m_dwRace;
    const bool isVillageVendor = race >= 9001 && race <= 9013;
    const bool isVillageGuard = (race >= 11000 && race <= 11005) ||
        (race >= 11100 && race <= 11105);
    const bool shouldLocalize = IsEnemy() || IsStone() ||
        (IsNPC() && (usesPrototypeName || isVillageVendor || isVillageGuard));""".replace(b"\n", newline)
if old_localization_rule in data:
    assert data.count(old_localization_rule) == 1
    path.write_bytes(data.replace(old_localization_rule, npc_localization_rule))
else:
    assert npc_localization_rule in data


# Line breaks are ASCII delimiters, even in the supported DBCS encodings.
# An accented byte can be the last byte of a name in Windows-1254 or Windows-1252.
def fix_line_loader(loader_path):
    loader = loader_path.read_bytes()
    loader_newline = b"\r\n" if b"\r\n" in loader else b"\n"
    skip_following_byte = (
        b"\t\telse if (c < 0)\n"
        b"\t\t{\n"
        b"\t\t\tstLine.append(c_pcBuf + (pos-1), 2);\n"
        b"\t\t\t++pos;\n"
        b"\t\t}\n"
    ).replace(b"\n", loader_newline)
    if skip_following_byte in loader:
        assert loader.count(skip_following_byte) == 1
        loader_path.write_bytes(loader.replace(skip_following_byte, b"", 1))


fix_line_loader(SOURCE / "EterBase/FileLoader.cpp")
if "--publish-source" in sys.argv:
    fix_line_loader(SOURCE.parents[2] / "client-source-publish/src/EterBase/FileLoader.cpp")
