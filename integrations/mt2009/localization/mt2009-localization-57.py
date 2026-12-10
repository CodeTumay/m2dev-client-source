from collections import defaultdict
from pathlib import Path
import re
import sys

stage = Path(sys.argv[1])
tables = defaultdict(dict)
additions = {}
for line in Path(__file__).with_suffix('.txt').read_text(encoding='utf-8').splitlines():
    if line.startswith('['):
        section = line[1:-1]
    elif line:
        key,tr,en = line.split(' <> ')
        if section == 'add:locale_game.txt':
            assert key not in additions,key
            additions[key] = (tr,en)
            continue
        key,separator,column = key.partition(':')
        assert (section in ('itemdesc.txt','guildbuildinglist.txt')) == bool(separator),(section,key)
        column = int(column) if separator else 1
        assert column in {'itemdesc.txt':(1,2),'guildbuildinglist.txt':(3,)}.get(section,(1,)),(section,column)
        fields = tables[section].setdefault(key,{})
        assert column not in fields,(key,column)
        fields[column] = (tr,en)

tokens = re.compile(r'%%|%[-+ #0]*\d*(?:\.\d*)?[dfsiu]|\|c[0-9a-fA-F]{8}|\|r|\{[^}]*\}|\[ENTER\]')
for lang,codec,index in (('tr','cp1254',0),('en','cp1252',1)):
    for filename,entries in tables.items():
        path = stage/'locale/locale'/lang/filename
        source = path.read_bytes()
        pending = set(entries)
        to_add = dict(additions) if filename == 'locale_game.txt' else {}
        output = []
        for line in source.splitlines(keepends=True):
            value = line.rstrip(b'\r\n')
            fields = value.split(b'\t')
            key = fields[0].decode('ascii',errors='replace')
            if key in entries:
                pending.remove(key)
                for column,translations in entries[key].items():
                    previous = fields[column].decode(codec)
                    updated = translations[index]
                    if key == 'REFINE_BONUS_100_CHANCE':
                        # The legacy static label contains a stray "% s" and is never interpolated.
                        assert not tokens.findall(updated),updated
                    else:
                        assert tokens.findall(previous)==tokens.findall(updated),(path,key,previous,updated)
                    fields[column] = updated.encode(codec)
            if key in to_add:
                assert fields[1] == to_add.pop(key)[index].encode(codec),key
            output.append(b'\t'.join(fields)+line[len(value):])
        assert not pending,(path,pending)
        if to_add:
            newline = b'\r\n' if b'\r\n' in source else b'\n'
            if not output[-1].endswith(b'\n'):
                output[-1] += newline
            for key,translations in to_add.items():
                assert tokens.findall(translations[0]) == tokens.findall(translations[1]),key
                output.append(f'{key}\t{translations[index]}'.encode(codec)+newline)
        path.write_bytes(b''.join(output))

edits = {
    'localeinfo.py': (
        (b'NumberToString(sellItemPrice)',b'NumberToMoneyString(sellItemPrice)',2),
    ),
    'uishop.py': (
        (b'elif itemCheque <= 0 and itemPrice > 0:\n\t\t\t\titemBuyQuestionDialog.SetText(localeInfo.DO_YOU_BUY_ITEM(itemName, itemCount, localeInfo.NumberToGoldNotText(itemPrice)))',
         b'elif itemCheque <= 0 and itemPrice > 0:\n\t\t\t\titemBuyQuestionDialog.SetText(localeInfo.DO_YOU_BUY_ITEM(itemName, itemCount, localeInfo.NumberToMoneyString(itemPrice)))',1),
    ),
    'offlineshopguest.py': (
        (b'localeInfo.DO_YOU_BUY_ITEM2 % (str(data["count"]) + "x", item.GetItemName(), localeInfo.NumberToMoneyString(data["price"]))',
         b'localeInfo.DO_YOU_BUY_ITEM(item.GetItemName(), data["count"], localeInfo.NumberToMoneyString(data["price"]))',1),
        (b'countString = "%dx (po %d)" % (totalCount, data["count"])',
         b'countString = localeInfo.SHOP_BUY_STACK_COUNT % (totalCount, data["count"])',1),
        (b'DO_YOU_BUY_ITEM2 % (countString, item.GetItemName(),',
         b'DO_YOU_BUY_ITEM2 % (item.GetItemName(), countString,',1),
    ),
}
for filename,replacements in edits.items():
    path = stage/'root'/filename
    source = path.read_bytes()
    newline = b'\r\n' if b'\r\n' in source else b'\n'
    for before,after,count in replacements:
        before,after = before.replace(b'\n',newline),after.replace(b'\n',newline)
        assert source.count(before)+source.count(after)==count,(filename,before)
        source = source.replace(before,after)
    path.write_bytes(source)

print(f'Validated {len(additions)+sum(len(fields) for entries in tables.values() for fields in entries.values())} bilingual text fields and purchase formatting.')
