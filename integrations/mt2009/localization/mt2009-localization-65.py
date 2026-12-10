from pathlib import Path
import sys

stage = Path(sys.argv[1])
base = Path(__file__).with_name('mt2009-localization-62.py')
exec(compile(base.read_bytes(),str(base),'exec'))

path = stage/'root/uirefine.py'
raw = path.read_bytes()
ending = b'\r\n' if b'\r\n' in raw else b'\n'
source = raw.replace(b'\r\n',b'\n')
predicate = b'28530 <= self.vnum <= 28543 or self.vnum in (28500, 28504, 28508, 28512)'
old = b'\t\tif 5 == self.type or (self.percentage == 100 and (' + predicate + b')):'
new = b'\t\tif 5 == self.type or (self.percentage > 0 and (' + predicate + b')):'
anchor = b'\t\tself.probText.SetText(localeInfo.REFINE_SUCCESS_PROBALITY % (self.percentage))'
show_chance = (anchor+b'\n\t\tif constInfo.ENABLE_REFINE_PCT or (self.percentage > 0 and ('+predicate+
               b')):\n\t\t\tself.probText.Show()\n\t\telse:\n\t\t\tself.probText.Hide()')
if new not in source:
    assert source.count(old)==1 and source.count(anchor)==1
    source = source.replace(old,new).replace(anchor,show_chance)
    path.write_bytes(source.replace(b'\n',ending))
