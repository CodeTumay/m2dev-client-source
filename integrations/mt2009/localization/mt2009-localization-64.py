from collections import defaultdict
from pathlib import Path
import re
import sys

stage = Path(sys.argv[1])
catalogs = defaultdict(dict)
item_columns = {'item_names.txt':{1}, 'mob_names.txt':{1}, 'itemdesc.txt':{1,2}}
for line in Path(__file__).with_suffix('.txt').read_text(encoding='utf8').splitlines():
    if line.startswith('['):
        filename = line[1:-1]
    elif line:
        key,tr,en = line.split(' <> ')
        key,sep,field = key.partition(':')
        column = int(field) if sep else 1
        assert (filename in item_columns)==bool(sep),(filename,key)
        if sep:
            assert key.isdigit() and column in item_columns[filename],(filename,key,column)
        assert (key,column) not in catalogs[filename],(filename,key,column)
        catalogs[filename][key,column] = (tr,en)

formats = re.compile(r'%%|%[-+ #0]*\d*(?:\.\d*)?[dfsiu]|\|c[0-9a-fA-F]{8}|\|r|\{[^}]*\}|\[ENTER\]')
for language,codec,index in (('tr','cp1254',0),('en','cp1252',1)):
    for filename,entries in catalogs.items():
        path = stage/'locale/locale'/language/filename
        pending = set(entries)
        output = []
        for line in path.read_bytes().splitlines(keepends=True):
            body = line.rstrip(b'\r\n')
            fields = body.split(b'\t')
            key = fields[0].decode('ascii',errors='replace')
            for column in item_columns.get(filename,{1}):
                entry = (key,column)
                if entry not in entries:
                    continue
                pending.remove(entry)
                previous = fields[column].decode(codec)
                updated = entries[entry][index]
                if filename not in item_columns:
                    assert formats.findall(previous)==formats.findall(updated),(path,key,previous,updated)
                fields[column] = updated.encode(codec)
            output.append(b'\t'.join(fields)+line[len(body):])
        assert not pending,(path,pending)
        path.write_bytes(b''.join(output))

print(f'Validated {sum(map(len,catalogs.values()))} bilingual entries.')

path = stage/'root/uirefine.py'
if path.is_file():
    source = path.read_bytes()
    original = b'\t\tif 5 == self.type:'
    revised = (b'\t\tif 5 == self.type or (self.percentage == 100 and '
               b'(28530 <= self.vnum <= 28543 or self.vnum in (28500, 28504, 28508, 28512))):')
    if revised not in source:
        assert source.count(original) == 1
        path.write_bytes(source.replace(original,revised))
