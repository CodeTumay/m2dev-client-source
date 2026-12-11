from collections import defaultdict
from pathlib import Path
import re
import sys

stage = Path(sys.argv[1])
catalogs = defaultdict(dict)
for line in Path(__file__).with_suffix('.txt').read_text(encoding='utf8').splitlines():
    if line.startswith('['):
        filename = line[1:-1]
    elif line:
        key,tr,en = line.split(' <> ')
        assert key not in catalogs[filename],(filename,key)
        catalogs[filename][key] = (tr,en)

formats = re.compile(r'%%|%[-+ #0]*\d*(?:\.\d*)?[dfsiu]|\|c[0-9a-fA-F]{8}|\|r|\{[^}]*\}|\[ENTER\]')

def signature(text):
    parts = formats.findall(text)
    return [part for part in parts if part != '%%'], parts.count('%%')

for language,codec,index in (('tr','cp1254',0),('en','cp1252',1)):
    for filename,entries in catalogs.items():
        path = stage/'locale/locale'/language/filename
        pending = set(entries)
        output = []
        for line in path.read_bytes().splitlines(keepends=True):
            body = line.rstrip(b'\r\n')
            fields = body.split(b'\t')
            key = fields[0].decode('ascii',errors='replace')
            if key in entries:
                pending.remove(key)
                previous = fields[1].decode(codec)
                updated = entries[key][index]
                if key == 'TOOLTIP_SKILL_COOL_TIME':
                    # The tooltip appends the time directly after this label.
                    updated += ' '
                assert signature(previous)==signature(updated),(path,key,previous,updated)
                fields[1] = updated.encode(codec)
            output.append(b'\t'.join(fields)+line[len(body):])
        assert not pending,(path,pending)
        path.write_bytes(b''.join(output))

print(f'Validated {sum(map(len,catalogs.values()))} bilingual entries.')
