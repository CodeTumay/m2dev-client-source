from pathlib import Path
import re
import sys

stage = Path(sys.argv[1])
base = Path(__file__).with_name('mt2009-localization-62.py')
exec(compile(base.read_bytes(),str(base),'exec'))


def replace(path, before, after):
    source = path.read_bytes()
    if after and after in source and before not in source:
        return
    assert source.count(before)==1,(path,before)
    path.write_bytes(source.replace(before,after))


website = b'https://metin2origins.online/'
for name, old in (
    ('itemshop_subscriptionwindow.py',b'https://mt2009.pl/'),
    ('uiitemshop.py',b'https://mt2009.pl/'),
    ('uisystem.py',b'https://mt2009.pl/Identity/Account/Manage/Support'),
):
    replace(stage/'root'/name,old,website)

login = stage/'root/intrologin.py'
raw = login.read_bytes()
pattern = rb'(?m)^\t\tif not app\.DEBUG_BUILD and not app\.INTERNAL_BUILD:\r?\n\t\t\tif not constInfo\.GATEKEEPER_CHECK and app\.RestPOSTRequest\("logon\.mt2009\.pl", "80", "/gatekeeper\.php"\):\r?\n\t\t\t\tprint "success!"\r?\n\r?\n\t\t\tconstInfo\.GATEKEEPER_CHECK = True\r?\n\r?\n'
if b'logon.mt2009.pl' in raw:
    updated,count = re.subn(pattern,b'',raw)
    assert count==1
    login.write_bytes(updated)

replace(stage/'root/prototype.py',b'dbg.LogBox("Metin2.%s" % msg)',
        b'dbg.LogBox("%s: %s" % (localeInfo.APP_TITLE, msg))')

refine = stage/'root/uirefine.py'
replace(refine,
        b'\t\tif 5 == self.type or (self.percentage > 0 and (28530 <= self.vnum <= 28543 or self.vnum in (28500, 28504, 28508, 28512))):',
        b'\t\tif 5 == self.type:')
raw = refine.read_bytes()
ending = b'\r\n' if b'\r\n' in raw else b'\n'
old = b'\t\tif 3 == self.type:'
new = ending.join((
    b'\t\tif self.percentage > 0 and (28530 <= self.vnum <= 28543 or self.vnum in (28500, 28504, 28508, 28512)):',
    b'\t\t\tdlgQuestion.SetText1(localeInfo.REFINE_HEAVEN_DESTROY_WARNING)',
    b'\t\telif 3 == self.type:',
))
replace(refine,old,new)

for lang, encoding, warning in (
    ('tr','cp1254','Yükseltme başarısız olursa Zihin Taşı yok olur.'),
    ('en','cp1252','The Spirit Stone will be destroyed if the upgrade fails.'),
):
    path = stage/'locale/locale'/lang/'locale_game.txt'
    raw = path.read_bytes()
    line = b'REFINE_HEAVEN_DESTROY_WARNING\t'+warning.encode(encoding)
    if line not in raw:
        marker, = re.findall(rb'(?m)^REFINE_DESTROY_WARNING\t[^\n]+\n',raw)
        ending = b'\r\n' if marker.endswith(b'\r\n') else b'\n'
        path.write_bytes(raw.replace(marker,marker+line+ending,1))
