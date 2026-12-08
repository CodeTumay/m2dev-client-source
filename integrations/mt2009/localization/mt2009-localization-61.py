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

for filename in ('uispecialshop.py','uihorseinventory.py'):
    path = stage/'root'/filename
    source = path.read_bytes()
    old = b'("%dx " + item.GetItemName() + " (%d na %d)") % (count, countInInventory, count)'
    new = b'localeInfo.SPECIAL_SHOP_ITEM_REQUIREMENT % (count, item.GetItemName(), countInInventory, count)'
    assert source.count(old)+source.count(new)==1,filename
    path.write_bytes(source.replace(old,new))

print(f'Validated {sum(map(len,tables.values()))+sum(map(len,additions.values()))} bilingual entries and two requirement displays.')
