from pathlib import Path
import sys


FILE = 'GameLib/ItemManager.cpp'


def apply(root):
    path = root/FILE
    raw = path.read_bytes()
    ending = b'\r\n' if b'\r\n' in raw else b'\n'
    text = raw.replace(b'\r\n', b'\n')
    anchor = b'\n\treturn true;\n}\n\nvoid CItemManager::Destroy()'
    assert text.count(anchor) == 1 and b'Origins Auto Hunt Pack' in text
    code = br'''
	constexpr DWORD sprintBookVnum = 72351;
	const char* sprintBookName = isTurkish ? "Ko\xfe" "u Ustal\xfd" "\xf0\xfd" " Kitab\xfd" : "Sprint Mastery Book";
	CItemData::TItemTable sprintBook{};
	sprintBook.dwVnum = sprintBookVnum;
	sprintBook.bType = ITEM_QUEST;
	sprintBook.bSize = 1;
	sprintBook.dwMaxStack = 10;
	sprintBook.dwFlags = 4;
	strncpy_s(sprintBook.szName, "Sprint Mastery Book", _TRUNCATE);
	strncpy_s(sprintBook.szLocaleName, sprintBookName, _TRUNCATE);
	auto sprintEntry = m_ItemMap.find(sprintBookVnum);
	CItemData* sprintBookData = sprintEntry == m_ItemMap.end() ? CItemData::New() : sprintEntry->second;
	if (sprintEntry == m_ItemMap.end())
		m_ItemMap.emplace(sprintBookVnum, sprintBookData);
	sprintBookData->SetDefaultItemData("icon/item/book_01.tga");
	sprintBookData->SetItemTableData(&sprintBook);
	sprintBookData->SetLocaleName(sprintBookName);
	sprintBookData->SetDescription(isTurkish ?
		"Sa\xf0" " t\xfd" "kla. Her kademe Sprint dayan\xfd" "kl\xfd" "l\xfd" "k t\xfc" "ketimini %8 azalt\xfd" "r ve hareket h\xfd" "z\xfd" "n\xfd" " %0,5 art\xfd" "r\xfd" "r. En fazla 10 kademe." :
		"Right-click. Each rank reduces Sprint stamina use by 8% and increases total movement speed by 0.5%. Maximum 10 ranks.");
'''.replace(br'\t',b'\t')
    path.write_bytes(text.replace(anchor,code+anchor).replace(b'\n',ending))


if __name__ == '__main__':
    apply(Path(sys.argv[1]))
