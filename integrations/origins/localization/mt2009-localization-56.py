from collections import defaultdict
from pathlib import Path
import re
import sys

stage = Path(sys.argv[1])
tables = defaultdict(dict)
for line in Path(__file__).with_suffix('.txt').read_text(encoding='utf-8').splitlines():
    if line.startswith('['):
        section = line[1:-1]
    elif line:
        key,tr,en = line.split(' <> ')
        key,separator,column = key.partition(':')
        assert (section == 'skilldesc.txt') == bool(separator), (section,key)
        assert (not separator) or 2 <= int(column) <= 9, (key,column)
        fields = tables[section].setdefault(key,{})
        column = int(column) if separator else 1
        assert column not in fields, (key,column)
        fields[column] = (tr,en)

tokens = re.compile(r'%%|%[-+ #0]*\d*(?:\.\d*)?[dfsiu]|\|c[0-9a-fA-F]{8}|\|r|\{\}|\[ENTER\]')
for lang,codec,index in (('tr','cp1254',0),('en','cp1252',1)):
    for filename,entries in tables.items():
        path = stage/'locale/locale'/lang/filename
        pending = set(entries)
        output = []
        for line in path.read_bytes().splitlines(keepends=True):
            value = line.rstrip(b'\r\n')
            fields = value.split(b'\t')
            key = fields[0].decode('ascii',errors='replace')
            if key in entries:
                pending.remove(key)
                for column,translations in entries[key].items():
                    previous = fields[column].decode(codec)
                    updated = translations[index]
                    assert tokens.findall(previous)==tokens.findall(updated), (path,key,previous,updated)
                    fields[column] = updated.encode(codec)
            output.append(b'\t'.join(fields)+line[len(value):])
        assert not pending, (path,pending)
        path.write_bytes(b''.join(output))
print(f'Validated {sum(len(fields) for entries in tables.values() for fields in entries.values())} bilingual text fields.')
