from collections import defaultdict
from pathlib import Path
from string import Formatter
import sys

work = Path(__file__).resolve().parent
stage = Path(sys.argv[1]) if len(sys.argv) > 1 else work/'mt2009-51-localization'
revisions = defaultdict(dict)
for line in (work/'mt2009-localization-51.txt').read_text(encoding='utf-8').splitlines():
    if line.startswith('['):
        filename = line[1:-1]
    elif line:
        key, tr, en = line.split(' <> ')
        assert key not in revisions[filename]
        revisions[filename][key] = tr, en

def placeholders(value):
    return [specifier for _, field, specifier, _ in Formatter().parse(value) if field is not None]

def edit_table(path, changes, encoding, allow_additions=False):
    source = path.read_bytes()
    remaining = dict(changes)
    lines = []
    for line in source.splitlines(keepends=True):
        key, separator, rest = line.partition(b'\t')
        name = key.decode('ascii', errors='replace')
        if name in changes:
            assert name in remaining, (path, name)
            revised = remaining.pop(name)
            previous = rest.decode(encoding, errors='replace').rstrip('\r\n')
            assert placeholders(previous) == placeholders(revised), (name, previous, revised)
            if '|c' in revised:
                assert revised.count('|c') == revised.count('|r'), (name, revised)
            newline = b'\r\n' if line.endswith(b'\r\n') else b'\n' if line.endswith(b'\n') else b''
            old_columns = rest.rstrip(b'\r\n').split(b'\t')
            lines.append(separator.join((key, revised.encode(encoding), *old_columns[1:])) + newline)
        else:
            lines.append(line)
    assert allow_additions or not remaining, (path, remaining)
    if remaining:
        if lines and not lines[-1].endswith(b'\n'):
            lines[-1] += b'\n'
        lines.extend(f'{key}\t{value}\n'.encode(encoding) for key,value in remaining.items())
    path.write_bytes(b''.join(lines))

skill_replacements = (
    {
        64: {5:'Rakibin saldırı gücünü düşürür.',6:'Rakibin saldırı gücü azalır.',
             7:'Rakibin saldırısının ıskalama ihtimali artar.',8:'Yalnızca darbe aldığında etkili olur.',
             17:'Rakibin saldırı gücü -%.0f%%',20:'Rakibin ıskalama ihtimali %.0f%%'},
        78: {2:'Ateş Hayaleti',3:'Ateş Dizisi',4:'Alev Patlaması',5:'Bir ateş ruhu çağırır.',
             6:'Uzaktan saldırı',7:'Seçili veya rastgele hedef',8:'Birden fazla canavarı hedef alabilir.',
             17:'Büyü saldırı gücü %.0f-%.0f'},
    },
    {
        64: {5:'Weakens enemy attacks.',6:'Reduces the opponent\'s attack power.',
             7:'Increases the chance the opponent will miss.',8:'Only takes effect when you are hit.',
             17:'Opponent Attack Power -%.0f%%',20:'Opponent Miss Chance %.0f%%'},
        78: {5:'Summons a flame spirit.',6:'Ranged attack',7:'Selected or random target',
             8:'Can target multiple monsters.',17:'Magic Attack Power %.0f-%.0f'},
    },
)

for index,(language,encoding) in enumerate((('tr','cp1254'),('en','cp1252'))):
    locale = stage/'locale/locale'/language
    for filename,phrases in revisions.items():
        edit_table(locale/filename,{key: values[index] for key,values in phrases.items()},
                   encoding,allow_additions=filename=='locale_game.txt')
    table = locale/'skilldesc.txt'
    rows = []
    affected = set()
    for line in table.read_bytes().splitlines(keepends=True):
        columns = line.rstrip(b'\r\n').split(b'\t')
        if columns[0] in (b'64',b'78'):
            vnum = int(columns[0])
            affected.add(vnum)
            for entry,value in skill_replacements[index][vnum].items():
                assert columns[entry].count(b'%') == value.count('%'), (vnum,entry)
                columns[entry] = value.encode(encoding)
            line = b'\t'.join(columns)+line[len(line.rstrip(b'\r\n')):]
        rows.append(line)
    assert affected == {64,78}
    table.write_bytes(b''.join(rows))

root = stage/'root'
craft = root/'uicraft.py'
script = craft.read_bytes()
for original,revised in {
    'Niehandlowalne':'CRAFT_UNTRADEABLE', 'Handlowalne':'CRAFT_TRADEABLE',
    'Bronie':'CRAFT_WEAPONS', 'Pancerze':'CRAFT_ARMOR', 'Inne':'CRAFT_OTHER',
    'Zwoje i Marmury':'CRAFT_SCROLLS_AND_MARBLES', 'Wymiany':'CRAFT_EXCHANGES',
}.items():
    token = b'"name": "'+original.encode()+b'"'
    translated = b'"name": localeInfo.'+revised.encode()
    assert token in script or translated in script, token
    script = script.replace(token,translated)
craft.write_bytes(script)

shop = root/'uiitemshop.py'
script = shop.read_bytes()
for old,key,number in (
    ('30 dni','ITEMSHOP_DURATION_DAYS',30),('7 dni','ITEMSHOP_DURATION_DAYS',7),
    ('30 godzin','ITEMSHOP_DURATION_HOURS',30),('Paczka 25','ITEMSHOP_PACK_OF',25),
):
    token = f'"$ITEM_NAME ({old})"'.encode()
    translated = f'"$ITEM_NAME (" + (localeInfo.{key} % {number}) + ")"'.encode()
    assert token in script or translated in script, token
    script = script.replace(token,translated)
shop.write_bytes(script)

print('Localized %d TR/EN keys plus two skill rows; craft and item shop display hooked up.' %
      sum(map(len,revisions.values())))
