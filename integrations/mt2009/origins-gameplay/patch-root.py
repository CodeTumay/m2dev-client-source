import csv
from collections import defaultdict
from pathlib import Path
import shutil
import sys


work = Path(__file__).resolve().parent


def patch(root, name, replacements):
    file = root / name
    raw = file.read_bytes()
    eol = b'\r\n' if b'\r\n' in raw else b'\n'
    source = raw.replace(b'\r\n', b'\n').decode('latin1')
    for old, new in replacements:
        assert source.count(old) == 1, (name, old, source.count(old))
        source = source.replace(old, new)
    file.write_bytes(source.encode('latin1').replace(b'\n', eol))


def snapshot(root):
    prepared = work / 'originswikidata.py'
    if prepared.is_file():
        shutil.copy2(prepared, root / prepared.name)
        return
    reports = work.parent / 'outputs' / 'Metin2-Origins-Wiki'
    with (reports / 'mob-exp-loot.tsv').open(encoding='utf-8-sig', newline='') as source:
        mobs = {int(row[0]): tuple(map(int, (row[i] for i in (2, 5, 6, 7, 8, 9))))
                for row in list(csv.reader(source, delimiter='\t'))[1:] if row[0].isdigit() and row[12]}
    drops = defaultdict(set)
    with (reports / 'dusme-kurallari.tsv').open(encoding='utf-8-sig', newline='') as source:
        for row in list(csv.reader(source, delimiter='\t'))[1:]:
            if row[2].isdigit() and int(row[2]) in mobs and row[7].isdigit() and row[16] == 'evet' and not row[13]:
                drops[int(row[2])].add(int(row[7]))
    with (root / 'originswikidata.py').open('w', encoding='ascii', newline='\n') as output:
        output.write('# Golden Age open-map balance snapshots.\nMOBS = {\n')
        for code, values in sorted(mobs.items()):
            output.write('    %d: %r,\n' % (code, values))
        output.write('}\nDROPS = {\n')
        for code, values in sorted(drops.items()):
            output.write('    %d: %r,\n' % (code, tuple(sorted(values))))
        output.write('}\n')


def apply(root):
    code = work / 'originsshortcuts.py'
    if not code.is_file():
        code = work / 'mt2009-origins-shortcuts.py'
    shutil.copy2(code, root / 'originsshortcuts.py')
    flags = root / 'icon/originsflags'
    flags.mkdir(parents=True, exist_ok=True)
    for country in ('tr', 'gb'):
        path = work / 'flags'
        if not path.is_dir():
            path = work / 'refs-Country-Flag-System/02. Client/d_/ymir work/ui/language_system/flags'
        shutil.copy2(path / (country + '.png'), flags)
    snapshot(root)
    patch(root, 'interfacemodule.py', [
        ('import uiTaskBar\n', 'import uiTaskBar\nimport originsshortcuts\n'),
        ('\t\tself.__InitializeWindows()\n', '''		self.__InitializeWindows()
		self.originsWiki = originsshortcuts.Wiki()
		self.originsCountry = originsshortcuts.Country()
		self.originsRankings = originsshortcuts.Rankings()
		self.originsShortcuts = originsshortcuts.ShortcutRow(self, self.originsWiki)
		chat_x, chat_y = self.wndChat.GetGlobalPosition()
		self.wndChat.SetPosition(chat_x, chat_y - self.originsShortcuts.GetHeight())
'''),
        ('\tdef Close(self):\n', '''	def Close(self):
		if getattr(self, 'originsShortcuts', None):
			self.originsShortcuts.Release()
			self.originsShortcuts = None
			self.originsWiki.Close()
			self.originsWiki = None
			self.originsRankings.Close()
			self.originsRankings = None
			self.originsCountry.Close()
			self.originsCountry = None
'''),
        ('\t\tself.wndTaskBar.Show()\n\t\tself.wndMiniMap.Show()', '\t\tself.wndTaskBar.Show()\n\t\tself.originsShortcuts.Show()\n\t\tself.wndMiniMap.Show()'),
        ('\tdef ShowAllWindows(self):\n\t\tself.wndTaskBar.Show()', '\tdef ShowAllWindows(self):\n\t\tself.wndTaskBar.Show()\n\t\tself.originsShortcuts.Show()'),
        ('\tdef HideAllWindows(self):\n', '\tdef HideAllWindows(self):\n\t\tself.originsShortcuts.Hide()\n'),
        ('\tdef ToggleTaskbarVisibility(self):\n\t\tif self.wndTaskBar.IsShow():\n\t\t\tself.wndTaskBar.Hide()\n\t\telse:\n\t\t\tself.wndTaskBar.Show()', '''	def ToggleTaskbarVisibility(self):
		if self.wndTaskBar.IsShow():
			self.wndTaskBar.Hide()
			self.originsShortcuts.Hide()
		else:
			self.wndTaskBar.Show()
			self.originsShortcuts.Show()'''),
        ('hideWindows = self.wndTaskBar,\\', 'hideWindows = self.wndTaskBar, self.originsShortcuts, self.originsWiki, self.originsCountry, self.originsRankings,\\'),
    ])
    patch(root, 'uitarget.py', [
        ('\t\tself.buttonDict = {}\n', '''		self.originsInfo = ui.Button()
		self.originsInfo.SetParent(self)
		self.originsInfo.SetUpVisual("d:/ymir work/ui/public/small_thin_button_01.sub")
		self.originsInfo.SetOverVisual("d:/ymir work/ui/public/small_thin_button_02.sub")
		self.originsInfo.SetDownVisual("d:/ymir work/ui/public/small_thin_button_03.sub")
		self.originsInfo.SetWindowHorizontalAlignRight()
		self.originsInfo.SetPosition(2, 33)
		self.originsInfo.SetText("?")
		self.originsInfo.Hide()
		self.buttonDict = {}
'''),
        ('\tdef __Initialize(self):\n', '\tdef __Initialize(self):\n\t\tself.originsInfo.Hide()\n'),
        ('\t\tself.SetTargetName(nameFront + name, nonplayer.GetVnumByVID(vid))', '''		vnum = nonplayer.GetVnumByVID(vid)
		self.SetTargetName(nameFront + name, vnum)
		if vnum:
			self.originsInfo.Show()'''),
    ])
    patch(root, 'game.py', [
        ('import uiTarget\n', 'import uiTarget\nimport nonplayer\n'),
        ('\tdef SetPCTargetBoard(self, vid, name):', '''	def OpenOriginsTargetWiki(self):
		vid = self.targetBoard.GetTargetVID()
		if self.interface and vid:
			vnum = nonplayer.GetVnumByVID(vid)
			if vnum:
				self.interface.originsWiki.OpenMob(vnum, vid)

	def SetPCTargetBoard(self, vid, name):'''),
        ('\t\tself.targetBoard = uiTarget.TargetBoard()\n', '\t\tself.targetBoard = uiTarget.TargetBoard()\n\t\tself.targetBoard.originsInfo.SetEvent(ui.__mem_func__(self.OpenOriginsTargetWiki))\n'),
        ('\tdef OnUpdate(self):\n', '''	def OnUpdate(self):
		if self.interface and getattr(self.interface, 'originsWiki', None):
			self.interface.originsWiki.RefreshTarget(self.targetBoard.GetTargetVID(), net.SendChatPacket)
'''),
        ('\t\tserverCommandList["GlobalRankingWipe"]', '''		serverCommandList["OriginsTargetStats"] = self.OriginsTargetStats
		serverCommandList["OriginsTargetDamage"] = self.OriginsTargetDamage
		serverCommandList["OriginsRankRow"] = self.OriginsRankRow
		serverCommandList["OriginsRankDone"] = self.OriginsRankDone
		serverCommandList["OriginsCountryChoice"] = self.OriginsCountryChoice
		serverCommandList["GlobalRankingWipe"]'''),
        ('\tdef __Global_Ranking__RecvWipe', '''	def OriginsTargetStats(self, *fields):
		if self.interface and len(fields) == 12:
			self.interface.originsWiki.TargetStats(*fields)

	def OriginsTargetDamage(self, *fields):
		if self.interface and len(fields) == 3:
			self.interface.originsWiki.TargetDamage(*fields)

	def OriginsRankRow(self, *fields):
		if self.interface and len(fields) == 4:
			self.interface.originsRankings.AddRow(*fields)

	def OriginsRankDone(self, *fields):
		if self.interface and len(fields) == 2:
			self.interface.originsRankings.Finish(*fields)

	def OriginsCountryChoice(self, choice):
		if self.interface:
			self.interface.originsCountry.UpdateChoice(choice)

	def __Global_Ranking__RecvWipe'''),
    ])
    with (root / 'localeitemnames.py').open('ab') as output:
        output.write(b'''


def FindVnumsByTitle(title, limit):
    path = app.GetLocalePath().replace("\\\\", "/").lower().rstrip("/")
    if path not in _catalogs:
        _catalogs[path] = _load(path, path.rsplit("/", 1)[-1])
    query = title.strip().lower()
    if not query:
        return []
    return [vnum for vnum, name in sorted(_catalogs[path].items()) if query in name.lower()][:limit]
''')


if __name__ == '__main__':
    apply(Path(sys.argv[1]))
