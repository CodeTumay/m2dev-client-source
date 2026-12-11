from collections import defaultdict
from pathlib import Path
import re
import sys

root = Path(sys.argv[1])
catalog = Path(__file__).with_suffix('.txt')
fields = defaultdict(dict)
for line in catalog.read_text(encoding='utf-8').splitlines():
    if line.startswith('['):
        filename = line[1:-1]
    elif line:
        key, tr, en = line.split(' <> ')
        field = key.split('.',1)
        row = field[0]
        col = int(field[1]) if len(field)==2 else 1
        assert (row,col) not in fields[filename]
        fields[filename][row,col] = tr,en

def format_tokens(text):
    return re.findall(r'%%|%(?:[+ #0-])*\d*(?:\.\d*)?[dfsiu]',text)

for language,codec,index in (('tr','cp1254',0),('en','cp1252',1)):
    for filename,updates in fields.items():
        path = root/'locale/locale'/language/filename
        untouched = set(updates)
        changed = []
        for line in path.read_bytes().splitlines(keepends=True):
            text = line.rstrip(b'\r\n')
            cols = text.split(b'\t')
            key = cols[0].decode('ascii',errors='replace')
            for col in range(1,len(cols)):
                field = key,col
                if field not in updates:
                    continue
                assert field in untouched,(language,filename,field)
                untouched.remove(field)
                previous = cols[col].decode(codec)
                value = updates[field][index]
                if filename=='skilldesc.txt':
                    assert col in (2,3,4,5,6,7,8,17,20,23)
                if filename!='skilldesc.txt' or col in (17,20,23):
                    if filename=='skilldesc.txt' and field==('156',17) and previous.endswith('%.' ):
                        assert format_tokens(value)==['%.0f','%%']
                    else:
                        assert format_tokens(previous)==format_tokens(value),(language,filename,field,previous,value)
                cols[col] = value.encode(codec)
            changed.append(b'\t'.join(cols)+line[len(text):])
        assert not untouched,(language,filename,untouched)
        path.write_bytes(b''.join(changed))
print('Updated',sum(map(len,fields.values())),'client text fields in both languages.')
