from collections import defaultdict
from pathlib import Path
import re
import sys

root = Path(sys.argv[1])/'locale/locale'
phrases = defaultdict(dict)
for line in Path(__file__).with_suffix('.txt').read_text(encoding='utf-8').splitlines():
    if line.startswith('['):
        filename = line[1:-1]
        continue
    if not line:
        continue
    key,tr,en = line.split(' <> ')
    row,separator,col = key.partition('.')
    column = int(col) if separator else 1
    keys = [row]
    if span := re.fullmatch(r'(\d+)-(\d+)',row):
        keys = [str(n) for n in range(int(span[1]),int(span[2])+1)]
    for row_key in keys:
        field = row_key,column
        assert field not in phrases[filename],(filename,field)
        phrases[filename][field] = tr,en

placeholder = re.compile(r'%%|%[-+ #0]*\d*(?:\.\d*)?[dfsiu]|\|c[0-9a-fA-F]{8}|\|r')
def rewrite(path,updates,codec,index):
    pending = set(updates)
    output = []
    for line in path.read_bytes().splitlines(keepends=True):
        value = line.rstrip(b'\r\n')
        columns = value.split(b'\t')
        key = columns[0].decode('ascii',errors='replace')
        for column in range(1,len(columns)):
            field = key,column
            if field not in updates:
                continue
            original = columns[column].decode(codec)
            text = updates[field][index]
            if path.name.startswith('locale_'):
                assert placeholder.findall(original)==placeholder.findall(text),(path.name,key,original,text)
                assert original.count(';')==text.count(';'),(path.name,key)
            pending.remove(field)
            columns[column] = text.encode(codec)
        output.append(b'\t'.join(columns)+line[len(value):])
    assert not pending,(path,pending)
    path.write_bytes(b''.join(output))

for index,(lang,codec) in enumerate((('tr','cp1254'),('en','cp1252'))):
    for file,updates in phrases.items():
        rewrite(root/lang/file,updates,codec,index)
print(f'Validated and updated {sum(map(len,phrases.values()))} text fields per language.')
