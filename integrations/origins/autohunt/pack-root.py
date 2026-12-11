from pathlib import Path
import ast
import re
import runpy
import shutil
import subprocess
import sys
import tempfile


def replace(text, anchor, value):
    if text.count(anchor)!=1:
        raise ValueError(f'Expected one root anchor for {anchor[:80]}')
    return text.replace(anchor,value,1)


def install_ui(root, panel):
    interface=root/'interfacemodule.py'
    raw=interface.read_bytes()
    text=raw.decode('latin1').replace('\r\n','\n')
    if 'import originsautohunt\n' not in text:
        text=replace(text,'import uiMiniMap\n','import uiMiniMap\nimport originsautohunt\n')
        text=replace(text,'\t\tself.wndMiniMap = None\n','\t\tself.wndMiniMap = None\n\t\tself.wndAutoHunt = None\n')
        text=replace(text,'\t\tself.wndMiniMap = wndMiniMap\n','\t\tself.wndMiniMap = wndMiniMap\n\t\tself.wndAutoHunt = originsautohunt.AutoHuntPanel(wndMiniMap)\n')
        text=replace(text,'\tdef Close(self):\n','''\tdef Close(self):
\t\tif self.wndAutoHunt:
\t\t\tself.wndAutoHunt.Destroy()
\t\t\tself.wndAutoHunt = None
''')
    if '.BindAttackMenu(self.wndTaskBar)' in text:
        text=replace(text,'.BindAttackMenu(self.wndTaskBar)','.BindTaskBar(self.wndTaskBar)')
    if '.BindTaskBar(self.wndTaskBar)' not in text:
        anchor='\t\tself.wndTaskBar = wndTaskBar\n'
        text=replace(text,anchor,anchor+'\t\tself.wndAutoHunt.BindTaskBar(self.wndTaskBar)\n')
    interface.write_bytes(text.replace('\n','\r\n').encode('latin1') if b'\r\n' in raw else text.encode('latin1'))
    game=root/'game.py'
    raw=game.read_bytes()
    text=raw.decode('latin1').replace('\r\n','\n')
    if 'self.interface.wndAutoHunt.Tick()' not in text:
        text=replace(text,'\tdef OnUpdate(self):\n\t\tapp.UpdateGame()\n','''\tdef OnUpdate(self):
\t\tapp.UpdateGame()
\t\tif self.interface and self.interface.wndAutoHunt:
\t\t\tself.interface.wndAutoHunt.Tick()
''')
    if 'def __ToggleOriginsHunt(self):' not in text:
        text=replace(text,'\t\t# CUBE_TEST\n','\t\tonPressKeyDict[app.DIK_K] = self.__ToggleOriginsHunt\n\n\t\t# CUBE_TEST\n')
        text=replace(text,'\t\tserverCommandList={\n','\t\tserverCommandList={\n\t\t\t"OriginsHuntAccess": self.__OriginsHuntAccess,\n')
        text=replace(text,'\tdef BINARY_ServerCommand_Run(self, line):\n','''\tdef __ToggleOriginsHunt(self):
\t\tif self.interface and self.interface.wndAutoHunt:
\t\t\tself.interface.wndAutoHunt.Toggle()

\tdef __OriginsHuntAccess(self, sequence, lease, remaining, paid, status):
\t\tif self.interface and self.interface.wndAutoHunt:
\t\t\tself.interface.wndAutoHunt.Access(sequence, lease, remaining, paid, status)

\tdef BINARY_ServerCommand_Run(self, line):
''')
    if 'def __OriginsHuntBenefits(self,' not in text:
        text=replace(text,'\t\t\t"OriginsHuntAccess": self.__OriginsHuntAccess,\n','''\t\t\t"OriginsHuntAccess": self.__OriginsHuntAccess,
\t\t\t"OriginsHuntBenefits": self.__OriginsHuntBenefits,
\t\t\t"OriginsHuntRefresh": self.__OriginsHuntRefresh,
''')
        text=replace(text,'\tdef BINARY_ServerCommand_Run(self, line):\n','''\tdef __OriginsHuntBenefits(self, vip, pack):
\t\tif self.interface and self.interface.wndAutoHunt:
\t\t\tself.interface.wndAutoHunt.Benefits(vip, pack)

\tdef __OriginsHuntRefresh(self):
\t\tif self.interface and self.interface.wndAutoHunt:
\t\t\tself.interface.wndAutoHunt.RefreshEntitlements()

\tdef BINARY_ServerCommand_Run(self, line):
''')
    game.write_bytes(text.replace('\n','\r\n').encode('latin1') if b'\r\n' in raw else text.encode('latin1'))
    benefit=root/'itemshop_subscriptionwindow.py'
    raw=benefit.read_bytes()
    text=raw.decode('latin1').replace('\r\n','\n')
    if 'VIP_HUNT_BENEFIT' not in text:
        text=replace(text,'BENEFITS = {\n','import originsautohunt\n\nBENEFITS = {\n')
        text=replace(text,'class ItemShopSubscriptionContent','BENEFITS[len(BENEFITS) + 1] = originsautohunt.VIP_HUNT_BENEFIT\n\nclass ItemShopSubscriptionContent')
    old_benefit = 'BENEFITS[len(BENEFITS) + 1] = originsautohunt.VIP_HUNT_BENEFIT'
    if old_benefit in text:
        text=replace(text,old_benefit,'AUTO_HUNT_BENEFIT_INDEX = len(BENEFITS) + 1\nBENEFITS[AUTO_HUNT_BENEFIT_INDEX] = originsautohunt.VIP_HUNT_BENEFIT')
    if 'mainBenefits = [1,2,3]' in text:
        text=replace(text,'\t\tmainBenefits = [1,2,3]\n\t\tfor i in mainBenefits:\n\t\t\tbenefit = self.BenefitItem(self, i, 15, 125 + (i-1) * 32, True)',
            '''\t\tmainBenefits = [1, 2, 3, AUTO_HUNT_BENEFIT_INDEX]
\t\tspots = ((15, 125), (15, 157), (15, 189), (self.GetWidth() // 2, 189))
\t\tfor index, (x, y) in zip(mainBenefits, spots):
\t\t\tbenefit = self.BenefitItem(self, index, x, y, True)''')
        text=replace(text,'\t\telementCount = len(BENEFITS) - len(mainBenefits)',
            '\t\textraBenefits = [index for index in sorted(BENEFITS) if index not in mainBenefits]\n\t\telementCount = len(extraBenefits)')
        text=replace(text,'\t\t\tbenefitIndex = len(mainBenefits) + 1 + i','\t\t\tbenefitIndex = extraBenefits[i]')
    benefit.write_bytes(text.replace('\n','\r\n').encode('latin1') if b'\r\n' in raw else text.encode('latin1'))
    shop=root/'uiitemshop.py'
    raw=shop.read_bytes()
    text=raw.decode('latin1')
    old='"items": [999, 101,102,103,104,105,106,107,108,109,110,111,112,113],'
    if old in text:
        text=replace(text,old,old.replace('112,113]','112,113,114]'))
        shop.write_bytes(text.encode('latin1'))
    icon=root/'icon/item/origins_autohunt_pack.tga'
    icon.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(panel.with_name('item-autohunt-pack.tga'),icon)
    authored=panel.read_text(encoding='utf-8')
    ast.parse(authored)
    client=re.sub(r"(?<!\w)u'(?:[^'\\]|\\.)*'",lambda match:repr(ast.literal_eval(match[0]).encode('cp1254')),authored)
    client=client.removeprefix('# -*- coding: utf-8 -*-\n')
    (root/'originsautohunt.py').write_bytes(client.encode('ascii'))
    timer = Path(__file__).with_name('affect-timer.py')
    if not timer.is_file():
        timer = Path(__file__).with_name('mt2009-autohunt-affect-timer.py')
    runpy.run_path(str(timer))['apply'](root)


def build(stage, active_pack, tool, config, panel):
    stage.mkdir(exist_ok=True)
    scratch=Path(tempfile.mkdtemp(prefix='autohunt-root-',dir=stage))
    for name in ('root.index','root.data'):
        shutil.copy2(active_pack/name,scratch/name)
    shutil.copy2(config,scratch/'PackMakerLite.json')
    subprocess.run([str(tool),'--nolog','--parallel','-u','root'],cwd=scratch,check=True)
    install_ui(scratch/'root',panel)
    subprocess.run([str(tool),'--nolog','--parallel','-p','root'],cwd=scratch,check=True)
    roundtrip=Path(tempfile.mkdtemp(prefix='autohunt-verify-',dir=stage))
    for name in ('root.index','root.data','PackMakerLite.json'):
        shutil.copy2(scratch/name,roundtrip/name)
    subprocess.run([str(tool),'--nolog','--parallel','-u','root'],cwd=roundtrip,check=True)
    for name in ('game.py','interfacemodule.py','originsautohunt.py','uiaffectbar.py','itemshop_subscriptionwindow.py','uiitemshop.py','icon/item/origins_autohunt_pack.tga'):
        assert (scratch/'root'/name).read_bytes()==(roundtrip/'root'/name).read_bytes()
    for name in ('root.index','root.data'):
        shutil.copy2(scratch/name,stage/name)
    print(f'Root candidate and round-trip validation: {scratch}',flush=True)


if __name__=='__main__':
    if len(sys.argv)==6:
        build(*map(Path,sys.argv[1:]))
    else:
        work=Path(__file__).resolve().parent
        root=Path(r'D:\CodexBuild\mt2009-aervyron')
        build(work/'mt2009-autohunt',root/'Aervyron-Mt2009/pack',Path(r'D:\CodexBuild\marty58-client\sources\source-client\Srcs\Tools\PackMakerLite\PackMakerLite.exe'),root/'localize/PackMakerLite.json',work/'mt2009-uiautohunt.py')
