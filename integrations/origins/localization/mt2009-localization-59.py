from collections import defaultdict
from pathlib import Path
import re
import sys

stage = Path(sys.argv[1])
tables = defaultdict(dict)
additions = defaultdict(dict)
for line in Path(__file__).with_suffix('.txt').read_text(encoding='utf8').splitlines():
    if line.startswith('['):
        section = line[1:-1]
    elif line:
        key,tr,en = line.split(' <> ')
        group = additions[section[4:]] if section.startswith('add:') else tables[section]
        assert key not in group,key
        group[key] = (tr,en)

tokens = re.compile(r'%%|%[-+ #0]*\d*(?:\.\d*)?[dfsiu]|\|c[0-9a-fA-F]{8}|\|r|\{[^}]*\}|\[ENTER\]')
for language,codec,index in (('tr','cp1254',0),('en','cp1252',1)):
    for filename,entries in tables.items():
        path = stage/'locale/locale'/language/filename
        source = path.read_bytes()
        newline = b'\r\n' if b'\r\n' in source else b'\n'
        pending = set(entries)
        to_add = dict(additions[filename])
        output = []
        for line in source.splitlines(keepends=True):
            value = line.rstrip(b'\r\n')
            fields = value.split(b'\t')
            key = fields[0].decode('ascii',errors='replace')
            if key in entries:
                pending.remove(key)
                previous = fields[1].decode(codec)
                updated = entries[key][index]
                assert tokens.findall(previous)==tokens.findall(updated),(path,key,previous,updated)
                fields[1] = updated.encode(codec)
            if key in to_add:
                assert fields[1] == to_add.pop(key)[index].encode(codec),key
            output.append(b'\t'.join(fields)+line[len(value):])
        assert not pending,(path,pending)
        if to_add:
            if not output[-1].endswith(b'\n'):
                output[-1] += newline
            for key,(tr,en) in to_add.items():
                assert tokens.findall(tr)==tokens.findall(en),key
                output.append(f'{key}\t{(tr,en)[index]}'.encode(codec)+newline)
        path.write_bytes(b''.join(output))

category_lookup = br'''# Translate the shipped categories while preserving administrator-defined names.
SERVER_CATEGORY_LOCALE_KEYS = {
    (1, u"Ekipman"): "ITEMSHOP_CATEGORY_EQUIPMENT",
    (2, u"Geli\u015ftirme"): "ITEMSHOP_CATEGORY_REFINE",
    (4, u"Sa\xe7 Stilleri"): "ITEMSHOP_CATEGORY_HAIR",
    (5, u"Par\u015f\xf6men ve Kitaplar"): "ITEMSHOP_CATEGORY_SCROLLS_AND_BOOKS",
    (6, u"Ejderha Markas\u0131"): "ITEMSHOP_CATEGORY_DRAGON_MARK",
    (7, u"Ejderha Paras\u0131 Kuponlar\u0131"): "ITEMSHOP_CATEGORY_DRAGON_VOUCHERS",
}

def GetServerCategoryTitle(category_id, name_hex):
    payload = "".join(chr(int(name_hex[i:i+2], 16)) for i in xrange(0, len(name_hex), 2))
    name = category_codecs.utf_8_decode(payload, "replace", True)[0]
    key = SERVER_CATEGORY_LOCALE_KEYS.get((category_id, name))
    if key:
        return getattr(localeInfo, key)
    code_page = app.GetDefaultCodePage()
    if code_page == 65001:
        return category_codecs.utf_8_encode(name)[0]
    fallback = 1254 if app.GetLocalePath().endswith("/tr") else 1252
    return category_codecs.charmap_encode(name, "replace", SERVER_CATEGORY_CODE_PAGES.get(
        code_page, SERVER_CATEGORY_CODE_PAGES[fallback]))[0]

'''
# The client ships only a subset of Python's encoding modules.
# Generate the Windows mappings here so category packets do not depend on those modules.
code_page_tables = []
for code_page in (1250,1252,1254):
    characters = bytes(range(256)).decode(f'cp{code_page}','replace').replace('\ufffd','\ufffe')
    code_page_tables.append(f'    {code_page}: category_codecs.charmap_build(u{ascii(characters)}),')
category_lookup = (b'import _codecs as category_codecs\n\nSERVER_CATEGORY_CODE_PAGES = {\n'
                   +'\n'.join(code_page_tables).encode('ascii')+b'\n}\n\n'+category_lookup)

original_category = b'''		name = nameHex.decode("hex").decode("utf-8")
		codePage = app.GetDefaultCodePage()
		if codePage and codePage != 65001:
			name = name.encode("cp%d" % codePage, "replace")
		else:
			name = name.encode("utf-8")
		self.itemShopCategorySnapshot.append((int(categoryId), name, []))'''
translated_category = b'''		categoryId = int(categoryId)
		name = uiItemShop.GetServerCategoryTitle(categoryId, nameHex)
		self.itemShopCategorySnapshot.append((categoryId, name, []))'''

root_edits = {
    'game.py': (
        (b'"Rozpoczeto z kodem |cffffa826%s|r"',b'uiScriptLocale.GM_CAPTCHA_STARTED'),
        (original_category,translated_category),
    ),
    'uiitemshop.py': (
        (b'"Kategori %d/%d" % (',b'localeInfo.ITEMSHOP_CATEGORY_PAGE % ('),
    ),
    'uitooltip.py': (
        (b'self.AppendTextLine("BLEND_POTION_NO_INFO")',b'self.AppendTextLine(localeInfo.BLEND_POTION_NO_INFO)'),
        (b'timeString += str(minute) + localeInfo.TOOLTIP_POTION_MIN',
         b'timeString += " %d %s" % (minute, localeInfo.TOOLTIP_POTION_MIN)'),
        (b'timeString += " " + str(second) + localeInfo.TOOLTIP_POTION_SEC',
         b'timeString += " %d %s" % (second, localeInfo.TOOLTIP_POTION_SEC)'),
    ),
    'uireputation.py': (
        (b'return "NONAME"',b'return localeInfo.UI_NONAME'),
    ),
}
for filename,edits in root_edits.items():
    path = stage/'root'/filename
    source = path.read_bytes()
    newline = b'\r\n' if b'\r\n' in source else b'\n'
    if filename == 'uiitemshop.py' and b'def GetServerCategoryTitle(' not in source:
        anchor = b'ITEMSHOP_CATEGORY_FEATURED_INDEX = 10'
        assert source.count(anchor)==1
        source = source.replace(anchor,category_lookup.replace(b'\n',newline)+anchor)
    for before,after in edits:
        before,after = before.replace(b'\n',newline),after.replace(b'\n',newline)
        expected_count = 2 if filename=='uitooltip.py' and before.startswith(b'timeString +=') else 1
        assert source.count(before)+source.count(after)==expected_count,(filename,before)
        source = source.replace(before,after)
    path.write_bytes(source)

print(f'Validated {sum(map(len,tables.values()))+sum(map(len,additions.values()))} bilingual entries and {len(root_edits)} client modules.')
