"""Compare TR/EN keys and format arguments without changing the archive."""
import ast
import io
import re
from pathlib import Path

base=Path(__file__).resolve().parent
tr,en=[base/'localization'/lang for lang in ('tr','en')]
files={p.name for p in tr.glob('*.txt')}
assert files=={p.name for p in en.glob('*.txt')}
count=0
def rows(path):
    return {l.split(b'\t',1)[0]:l.split(b'\t',1)[1] for l in path.read_bytes().splitlines()
            if b'\t' in l and not l.startswith(b'#')}
def placeholders(text):
    return re.findall(rb'%[-+0-9.]*[sufdi]',text.replace(b'%%',b''))
for name in sorted(files):
    a,b=rows(tr/name),rows(en/name)
    assert a.keys()==b.keys(),name
    assert (tr/name).stat().st_size and (en/name).stat().st_size
    for key in a:
        assert placeholders(a[key])==placeholders(b[key]),(name,key)
        assert bool(a[key].strip())==bool(b[key].strip()),(name,key)
    count+=len(a)
module=ast.parse((base.parents[1]/'client-overlay/assets/root/localeinfo.py').read_bytes())
module.body=[n for n in module.body if isinstance(n,ast.FunctionDef) and n.name=='LoadLocaleFile']
env={'pack_open':lambda *args:io.StringIO('FIRST\tvalue\r\nLAST\tson')}
exec(compile(module,'localeinfo','exec'),env)
result={}
env['LoadLocaleFile']('dummy',result)
assert result=={'FIRST':'value','LAST':'son'}
print(len(files),'file pairs and',count,'keys verified, including unterminated final line')
