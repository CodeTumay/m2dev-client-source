from pathlib import Path
import sys


def replace(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def update_search(text):
    text = replace(text, 'import localeInfo\n', 'import localeInfo\nimport localeitemnames\nfrom originsautohunt import words\n')
    anchor = '\t\tself.isSearchAttr = False'
    text = replace(text, anchor, anchor+'\n\t\tself.lastTextSearch = None')
    anchor = '\t\t\tself.searchAttrToggle = self.GetChild("SearchAttrToggle")'
    text = replace(text, anchor, anchor+r'''
			self.textSearch = self.GetChild("TextSearch")
			self.textSearch.SetPlaceholder(words("E\xfeya ad\xfd, =Tam E\xfeya Ad\xfd veya @Sat\xfdc\xfd", "Item name, =Exact Item Name, or @Seller"))
			self.textSearch.SetReturnEvent(ui.__mem_func__(self.__OnTextSearch))
			self.textSearch.SetEscapeEvent(ui.__mem_func__(self.Close))
			self.textSearchButton = self.GetChild("TextSearchButton")
			self.textSearchButton.SetText(words("Adla Ara", "Search Name"))
			self.textSearchButton.SAFE_SetEvent(self.__OnTextSearch)
			self.repeatSearchButton = self.GetChild("RepeatSearchButton")
			self.repeatSearchButton.SetText(words("Son Arama", "Last Search"))
			self.repeatSearchButton.SAFE_SetEvent(self.__OnRepeatSearch)
			self.repeatSearchButton.Disable()''')
    anchor = '\tdef __OnClear(self):'
    text = replace(text, anchor, r'''	def __OnTextSearch(self):
		query = self.textSearch.GetText().strip()
		if not query or query in ('@', '='):
			return
		wire = query
		if not query.startswith('@'):
			title = query[1:] if query.startswith('=') else query
			vnum = localeitemnames.GetUniqueVnumByTitle(title)
			if vnum:
				wire = '=#%d' % vnum
		if len(wire) > 31:
			chat.AppendChat(chat.CHAT_TYPE_INFO, words("Arama metni en fazla 31 karakter olabilir.", "Search text can contain at most 31 characters."))
			return
		ikashop.ClearFoundShopMap()
		uiPrivateShopBuilder.ClearViews()
		ikashop.SendFilterRequest(wire, 0, 0, (0, 0), (0, 0), ((0, 0),) * ikashop.FILTER_ATTRIBUTE_NUM, (0, 0))
		self.lastTextSearch = query
		self.repeatSearchButton.Enable()
		self.textSearch.KillFocus()

	def __OnRepeatSearch(self):
		if self.lastTextSearch:
			self.textSearch.SetText(self.lastTextSearch)
			self.__OnTextSearch()

'''+anchor)
    anchor = '\tdef Close(self):\n\t\tself.Hide()'
    return replace(text, anchor, '\tdef Close(self):\n\t\tself.textSearch.KillFocus()\n\t\tself.Hide()')


def update_layout(text):
    assert text.count('"height": WINDOW_HEIGHT,') == 2
    text = text.replace('"height": WINDOW_HEIGHT,', '"height": WINDOW_HEIGHT + 29,')
    for y in ('31',):
        anchor = '"y": '+y+',\n\n\t\t\t\t\t\t"text": uiScriptLocale.SHOP_SEARCH'
        assert text.count(anchor) == 2
        text = text.replace(anchor, anchor.replace('31', '60'))
    anchor = '\t\t\t\t\t## Title'
    return replace(text, anchor, r'''					{
						"name": "TextSearchBar", "type": "slotbar", "x": 12, "y": 398, "width": 389, "height": 18,
						"children": (
							{"name": "TextSearch", "type": "editline", "x": 5, "y": 2, "width": 379, "height": 15, "input_limit": 31},
						),
					},
					{
						"name": "TextSearchButton", "type": "button", "x": 419, "y": 396,
						"default_image": "d:/ymir work/ui/public/large_button_01.sub",
						"over_image": "d:/ymir work/ui/public/large_button_02.sub",
						"down_image": "d:/ymir work/ui/public/large_button_03.sub",
					},
					{
						"name": "RepeatSearchButton", "type": "button", "x": 511, "y": 396,
						"default_image": "d:/ymir work/ui/public/large_button_01.sub",
						"over_image": "d:/ymir work/ui/public/large_button_02.sub",
						"down_image": "d:/ymir work/ui/public/large_button_03.sub",
					},
'''+anchor)


def apply(root):
    for relative, update in (('offlineshopsearch.py', update_search), ('uiscript/shopsearchwindow.py', update_layout)):
        path = root / relative
        raw = path.read_bytes()
        ending = b'\r\n' if b'\r\n' in raw else b'\n'
        fixed = update(raw.replace(b'\r\n', b'\n').decode('latin1'))
        path.write_bytes(fixed.encode('latin1').replace(b'\n', ending))
    with (root / 'localeitemnames.py').open('ab') as stream:
        stream.write(br'''


def GetUniqueVnumByTitle(title):
    path = app.GetLocalePath().replace("\\", "/").lower().rstrip("/")
    if path not in _catalogs:
        _catalogs[path] = _load(path, path.rsplit("/", 1)[-1])
    target = title.strip()
    if not target:
        return None
    if path.endswith("/tr"):
        upper = "ABCDEFGHJKLMNOPQRSTUVWXYZI\xc7\xd0\xdd\xd6\xde\xdc"
        lower = "abcdefghjklmnopqrstuvwxyz\xfd\xe7\xf0i\xf6\xfe\xfc"
    else:
        upper = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        lower = "abcdefghijklmnopqrstuvwxyz"
    case_map = ''.join(lower[upper.index(chr(i))] if chr(i) in upper else chr(i) for i in xrange(256))
    target = target.translate(case_map)
    matching = [vnum for vnum, name in _catalogs[path].items()
                if name.translate(case_map) == target]
    return matching[0] if len(matching) == 1 else None
''')


if __name__ == '__main__':
    apply(Path(sys.argv[1]))
