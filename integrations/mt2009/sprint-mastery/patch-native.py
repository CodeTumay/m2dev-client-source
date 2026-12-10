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
	sprintBookData->SetDefaultItemData("icon/item/50061.tga");
	sprintBookData->SetItemTableData(&sprintBook);
	sprintBookData->SetLocaleName(sprintBookName);
	sprintBookData->SetDescription(isTurkish ?
		"Bu kitap Ko\xfe" "u Ustal\xfd" "\xf0\xfd" " becerisini bir kademe geli\xfe" "tirir. Okumak i\xe7" "in sa\xf0" " t\xfd" "kla. Okudu\xf0" "unda bir kitap harcan\xfd" "r." :
		"Read this book to raise Sprint Mastery by one rank. Right-click to read. One book is consumed on use.");
'''.replace(br'\t',b'\t')
    path.write_bytes(text.replace(anchor,code+anchor).replace(b'\n',ending))


if __name__ == '__main__':
    apply(Path(sys.argv[1]))
