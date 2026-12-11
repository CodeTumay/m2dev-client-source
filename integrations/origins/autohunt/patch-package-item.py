from pathlib import Path
import sys

FILE = "GameLib/ItemManager.cpp"


def item_manager(text):
    anchor = "\n\treturn true;\n}\n\nvoid CItemManager::Destroy()"
    assert text.count(anchor) == 1
    text = text.replace('#include "StdAfx.h"', '#include "StdAfx.h"\n#include "../UserInterface/Locale.h"', 1)
    code = '''
	// The server's shop delivers this account-bound consumable like an ordinary item.
	constexpr DWORD huntPackVnum = 72350;
	std::string localePath = LocaleService_GetLocalePath();
	const auto separator = localePath.find_last_of("/\\\\");
	const auto language = localePath.substr(separator == std::string::npos ? 0 : separator + 1);
	const bool isTurkish = _stricmp(language.c_str(), "tr") == 0 || _stricmp(language.c_str(), "turkey") == 0;
	const char* name = isTurkish ? "Oto Av Paketi (7 G\xfc" "n)" : "Auto Hunt Pack (7 Days)";
	CItemData::TItemTable huntPack{};
	huntPack.dwVnum = huntPackVnum;
	huntPack.bType = ITEM_QUEST;
	huntPack.bSize = 1;
	huntPack.dwMaxStack = 1;
	huntPack.dwAntiFlags = 384;
	strncpy_s(huntPack.szName, "Origins Auto Hunt Pack", _TRUNCATE);
	strncpy_s(huntPack.szLocaleName, name, _TRUNCATE);
	auto resolved = m_ItemMap.find(huntPackVnum);
	CItemData* huntPackData = resolved == m_ItemMap.end() ? CItemData::New() : resolved->second;
	if (resolved == m_ItemMap.end())
		m_ItemMap.emplace(huntPackVnum, huntPackData);
	huntPackData->SetDefaultItemData("icon/item/origins_autohunt_pack.tga");
	huntPackData->SetItemTableData(&huntPack);
	huntPackData->SetLocaleName(name);
	huntPackData->SetDescription(isTurkish ?
		"Sa\xf0" " t\xfd" "kla. Oto Av, Oto Toplama ve Yang Toplama i\xe7" "in 7 g\xfc" "n ekler." :
		"Right-click to add seven days of Auto Hunt, Auto Loot and Yang collection.");
'''
    return text.replace(anchor, "\n" + code + anchor, 1)


CHANGES = {FILE: item_manager}

def apply(root):
    path = root / FILE
    raw = path.read_bytes()
    changed = item_manager(raw.decode("latin1").replace("\r\n", "\n"))
    path.write_bytes(changed.replace("\n", "\r\n" if b"\r\n" in raw else "\n").encode("latin1"))


if __name__ == "__main__":
    apply(Path(sys.argv[1]))
