from pathlib import Path
import re
import sys

stage=Path(sys.argv[1])


def update(path, edits):
    raw=path.read_bytes()
    ending=b'\r\n' if b'\r\n' in raw else b'\n'
    source=raw.replace(b'\r\n',b'\n')
    for old,new in edits:
        if new in source:
            continue
        assert source.count(old)==1,(path,old)
        source=source.replace(old,new,1)
    path.write_bytes(source.replace(b'\n',ending))


update(stage/'root/prototype.py',(
    (b'\theight = systemSetting.GetHeight()\n\tif systemSetting.IsScaleMode():',
     b'''\theight = systemSetting.GetHeight()
\tif (width, height) == (800, 600):
\t\tsystemSetting.SetWindowed(1)
\t\tsystemSetting.SetCustomResolution(0, 0)
\t\tsystemSetting.SetResolution(1024, 768, 32)
\t\tsystemSetting.SaveConfig()
\t\twidth, height = systemSetting.GetWidth(), systemSetting.GetHeight()
\tif (width, height) == (800, 600):
\t\tdbg.LogBox(localeInfo.CONFIG_BLOCKED_DISPLAY_SIZE)
\t\treturn
\tif systemSetting.IsScaleMode():'''),
))

update(stage/'root/configmain.py',(
    (b'\t\t\t\tif width == 0 or height == 0:\n\t\t\t\t\tbreak\n',
     b'\t\t\t\tif width == 0 or height == 0:\n\t\t\t\t\tbreak\n'
     b'\t\t\t\tif (width, height) == (800, 600):\n\t\t\t\t\tcontinue\n'),
    (b'\tdef OnSaveButtonClick(self):\n\t\tself.needs_restart = False',
     b'''\tdef OnSaveButtonClick(self):
\t\tif self.GetResolution() == (800, 600):
\t\t\tpopup = uiCommon.PopupDialog()
\t\t\tpopup.SetText(localeInfo.CONFIG_BLOCKED_DISPLAY_SIZE)
\t\t\tpopup.Open()
\t\t\tself.questionDialog = popup
\t\t\treturn
\t\tself.needs_restart = False'''),
))

messages=dict(line.split('\t',1) for line in Path(__file__).with_suffix('.txt').read_text(encoding='utf8').splitlines())
assert messages.keys()=={'tr','en'}
for language, encoding in (('tr','cp1254'),('en','cp1252')):
    path=stage/'locale/locale'/language/'locale_game.txt'
    raw=path.read_bytes()
    entry=b'CONFIG_BLOCKED_DISPLAY_SIZE\t'+messages[language].encode(encoding)
    if entry not in raw:
        before,=re.findall(rb'(?m)^CONFIG_NEED_RESTART\t[^\n]+\n',raw)
        ending=b'\r\n' if before.endswith(b'\r\n') else b'\n'
        path.write_bytes(raw.replace(before,before+entry+ending,1))
