from collections import defaultdict
from pathlib import Path
import re
import sys

stage = Path(sys.argv[1])
tables = defaultdict(dict)
aliases = {}
for line in Path(__file__).with_suffix('.txt').read_text(encoding='utf-8').splitlines():
    if line.startswith('['):
        section = line[1:-1]
    elif line:
        values = line.split(' <> ')
        key = values[0]
        if section=='atlas_aliases':
            for name in values[1].split(' | '):
                assert name not in aliases, name
                aliases[name] = key
        else:
            assert key not in tables[section],key
            tables[section][key] = values[1:]
assert set(aliases.values()) <= tables['locale_game.txt'].keys()

tokens = re.compile(r'%%|%[-+ #0]*\d*(?:\.\d*)?[dfsiu]|\|c[0-9a-fA-F]{8}|\|r')
for lang,codec,index in (('tr','cp1254',0),('en','cp1252',1)):
    for file,pairs in tables.items():
        path = stage/'locale/locale'/lang/file
        original = path.read_bytes()
        pending = set(pairs)
        output = []
        for line in original.splitlines(keepends=True):
            value = line.rstrip(b'\r\n')
            columns = value.split(b'\t')
            key = columns[0].decode('ascii',errors='replace')
            if key in pairs:
                pending.remove(key)
                previous = columns[1].decode(codec)
                text = pairs[key][index]
                assert tokens.findall(previous)==tokens.findall(text),(path.name,key,previous,text)
                columns[1] = text.encode(codec)
            output.append(b'\t'.join(columns)+line[len(value):])
        newline = b'\r\n' if b'\r\n' in original else b'\n'
        if pending:
            assert file=='locale_game.txt' and all(k.startswith('ATLAS_DEST_') for k in pending),pending
            if output and not output[-1].endswith(b'\n'):
                output[-1] += newline
            output.extend(f'{k}\t{pairs[k][index]}'.encode(codec)+newline for k in sorted(pending))
        path.write_bytes(b''.join(output))

minimap = stage/'root/uiminimap.py'
source = minimap.read_bytes()
nl = b'\r\n' if b'\r\n' in source else b'\n'
anchor = b'class AtlasWindow(ui.ScriptWindow):'
assert source.count(anchor)==1
if b'def AtlasMarkerLabel(' not in source:
    rows = [b'ATLAS_PORTAL_LABELS = {']
    for label,key in aliases.items():
        rows.append(('    '+repr(label.encode('cp1254'))+': localeInfo.'+key+',').encode('ascii'))
    rows.extend((b'}',b'',b'def AtlasMarkerLabel(label):',
                 b'    return ATLAS_PORTAL_LABELS.get(label, label)',b'',b''))
    source = source.replace(anchor,nl.join(rows)+anchor)
    old = nl+b'\t\tself.tooltipInfo.SetText("%s(%d, %d)" % (sName, iPosX, iPosY))'
    assert source.count(old)==1
    source = source.replace(old,nl.join((
        b'',b'\t\tif dwGuildID == 0:',
        b'\t\t\tsName = AtlasMarkerLabel(sName)',
        b'\t\tself.tooltipInfo.SetText("%s (%d, %d)" % (sName, iPosX, iPosY))',
    )))
    minimap.write_bytes(source)

for filename in ('uicharacter.py','uicharacternew.py'):
    path = stage/'root'/filename
    blob = path.read_bytes()
    old = b'nameList.get(group, "Noname")'
    new = b'nameList.get(group, localeInfo.UI_NONAME)'
    assert blob.count(old)+blob.count(new)==2, filename
    path.write_bytes(blob.replace(old,new))
print(f'Validated {sum(map(len,tables.values()))} UI entries and {len(aliases)} display-only atlas aliases.')
