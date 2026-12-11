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
        assert key not in tables[section],key
        tables[section][key] = (tr,en)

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
        assert not pending,(path,pending)
        path.write_bytes(b''.join(output))

path = stage/'root/intrologin.py'
blob = path.read_bytes()
old = b'loginFailureMsg = localeInfo.LOGIN_FAILURE_UNKNOWN + error'
new = b'loginFailureMsg = "%s %s" % (localeInfo.LOGIN_FAILURE_UNKNOWN, error)'
assert blob.count(old)+blob.count(new)==1
path.write_bytes(blob.replace(old,new))
print(f'Validated {sum(map(len,tables.values()))} bilingual entries and login fallback.')
