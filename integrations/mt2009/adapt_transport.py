from pathlib import Path
import re
import shutil

root=Path(r'D:\CodexBuild\mt2009-aervyron\mt2009 - FULL SOURCE\Source\Source Client')
common = root.parent/'Server/common'
if not common.is_dir():
    shutil.copytree(root.parent.parent/'Server Source/Server/common', common)
for file in (root/'UserInterface/UserInterface.vcxproj',root/'UserInterface/metin2client.exe.manifest'):
    data=file.read_bytes().replace(b'RequireAdministrator',b'AsInvoker').replace(b'requireAdministrator',b'asInvoker')
    file.write_bytes(data)
file=root/'EterLib/NetStream.cpp'
data=file.read_bytes()
anchor=rb'(\bm_addr\s*=\s*c_rkNetAddr;)'
marker=b'// Aervyron Mt2009 loopback bridge'
if marker not in data:
    match=re.search(anchor,data)
    if not match: raise RuntimeError('Cannot find Mt2009 TCP stream address')
    newline=b'\r\n' if b'\r\n' in data else b'\n'
    snippet=newline.join([
        b'\t'+marker,
        b'\tconst int gamePort = m_addr.GetPort();',
        b'\tif (gamePort == 17105 || gamePort == 13088 || gamePort == 13098 || gamePort == 13099 ||',
        b'\t    (gamePort >= 28000 && gamePort <= 28002) || (gamePort >= 28100 && gamePort <= 28102) ||',
        b'\t    (gamePort >= 28200 && gamePort <= 28202) || (gamePort >= 28300 && gamePort <= 28302))',
        b'\t\tm_addr.Set("127.0.0.1", gamePort);',
    ])
    file.write_bytes(data[:match.end()]+newline+snippet+data[match.end():])

from runpy import run_path
run_path(str(Path(__file__).with_name("port-routing.py")))["apply"](root)
run_path(str(Path(__file__).with_name("saved-account-native.py")))["apply"](root)
shutil.copy2(Path(__file__).with_name("Launcher.ico"), root / "UserInterface/metin2.ico")
run_path(str(Path(__file__).with_name("patch-yang-limit.py")))["apply_native"](root)
