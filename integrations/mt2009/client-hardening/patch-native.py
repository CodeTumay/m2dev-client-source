from pathlib import Path
import runpy
import re

CHANGES=('EterPack/EterPack.cpp',)


def apply(root):
    work=Path(__file__).resolve().parent
    sprint=work/'mt2009-sprint-mastery-native.py'
    if not sprint.is_file():
        sprint=work.parent/'sprint-mastery/patch-native.py'
    runpy.run_path(str(sprint))['apply'](root)
    path=root/CHANGES[0]
    raw=path.read_bytes()
    line_end=b'\r\n' if b'\r\n' in raw else b'\n'
    data=raw.replace(b'\r\n',b'\n')
    old=rb'(?m)^[ \t]*strncpy\(m_dbName, dbname, DBNAME_MAX_LEN\);\s*strncpy\(m_indexFileName, dbname, MAX_PATH\);\s*strcat\(m_indexFileName, "\.index"\);'
    new=b'''\tif (!dbname || strlen(dbname) >= sizeof(m_dbName) ||
\t\tstrlen(dbname) > sizeof(m_indexFileName) - sizeof(".index"))
\t\treturn false;
\tstrncpy_s(m_dbName, dbname, _TRUNCATE);
\tsnprintf(m_indexFileName, sizeof(m_indexFileName), "%s.index", dbname);'''.replace(br'\t',b'\t')
    result,count=re.subn(old,lambda _:new,data)
    assert count==1,count
    path.write_bytes(result.replace(b'\n',line_end))
