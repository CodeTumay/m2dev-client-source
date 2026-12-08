from pathlib import Path
import csv
import shutil
import sys

work=Path(__file__).resolve().parent


def edit(root,name,patches):
    p=root/name
    raw=p.read_bytes()
    end=b'\r\n' if b'\r\n' in raw else b'\n'
    source=raw.replace(b'\r\n',b'\n').decode('latin1')
    for old,new in patches:
        assert source.count(old)==1,(name,old,source.count(old))
        source=source.replace(old,new)
    p.write_bytes(source.encode('latin1').replace(b'\n',end))


def country_assets(root):
    assets=root/'icon/originsflags'
    assets.mkdir(exist_ok=True,parents=True)
    prepared=work/'flags'
    with (work/'mt2009-49-countries.tsv').open(encoding='utf-8') as stream:
        rows=list(csv.reader(stream,delimiter='\t'))
    out=root/'originscountries.py'
    with out.open('w',encoding='ascii',newline='\n') as stream:
        stream.write('COUNTRIES = {\n')
        for code,tr,en in rows:
            if prepared.is_dir():
                shutil.copy2(prepared/(code+'.png'),assets)
            else:
                from PIL import Image
                original=work/'refs-Country-Flag-System/02. Client/d_/ymir work/ui/language_system/flags'/(code+'.png')
                with Image.open(original) as image:
                    image.convert('RGBA').resize((16,10),Image.Resampling.LANCZOS).save(assets/(code+'.png'))
            tr=repr(tr.encode('cp1254',errors='replace'))[1:]
            en=repr(en.encode('cp1252',errors='replace'))[1:]
            stream.write('    %r: (%s, %s),\n' % (code,tr,en))
        stream.write('}\n')


def apply(root):
    country_assets(root)
    shutil.copy2(work/'mt2009-49-panels.py',root/'originsadvancedpanels.py')
    start=(root/'originsshortcuts.py').read_bytes().replace(b'\r\n',b'\n').decode('latin1')
    a=start.index('def button(')
    b=start.index('class Wiki(',a)
    helpers=start[a:b]
    (root/'originsshortcutwidgets.py').write_text('import ui\n\n\n'+helpers.rstrip()+'\n',encoding='ascii',newline='\n')
    (root/'originsadvancedpanels.py').write_bytes((root/'originsadvancedpanels.py').read_bytes().replace(b'from originsshortcuts import',b'from originsshortcutwidgets import'))
    edit(root,'originsshortcuts.py',[
        (helpers,'from originsshortcutwidgets import button, text\nfrom originsadvancedpanels import ModelPreview, RankingFilters, CountrySearch\n\n\n'),
        ("        self.SetSize(440, 372)","        self.SetSize(610, 372)"),
        ("        self.target_rows = []\n        self.next_refresh = 0", "        self.target_rows = []\n        self.live_drops = []\n        self.live_drop_count = None\n        self.drop_request = False\n        self.next_refresh = 0\n        self.preview = ModelPreview(self)"),
        ("('guide', words('Rehber', 'Guide')))):", "('guide', words('Rehber', 'Guide')), ('dungeon', words('Zindanlar', 'Dungeons')))):") ,
        ("            self.Close()\n        else:\n            self.Show()\n            self.SetTop()", "            self.Close()\n        else:\n            self.Search()\n            self.Show()\n            self.SetTop()"),
        ("        self.target_vid = 0\n        self.entry.KillFocus()", "        self.target_vid = 0\n        self.preview.Close()\n        self.entry.KillFocus()"),
        ("        query = self.entry.GetText().strip()\n        if self.category == 'guide':", r'''        self.target_vid = 0
        query = self.entry.GetText().strip()
        self.preview.Close()
        if self.category == 'dungeon':
            self.ShowRows([
                words('Maymun Zindanlar\xfd  /  At Madalyonu', 'Monkey Dungeons  /  Horse Medal'),
                words('\xd6r\xfcmcek Zindan\xfd 1 ve 2  /  Eklem b\xf6lgesi ve silah d\xfc\xfe\xfc\xfeleri', 'Spider Dungeon Floors 1 and 2  /  Upgrade and weapon drops'),
                words('\xdeeytan Kulesi  /  Kat g\xf6revleri ve Demirci', 'Demon Tower  /  Floor objectives and Blacksmith'),
                words('Buz Zindan\xfd  /  Sohan Da\xf0\xfd taraf\xfdndan eri\xfeim', 'Ice Dungeon  /  Access through Mount Sohan'),
            ])
        elif self.category == 'guide':'''),
        ("            self.ShowRows(rows)\n        elif query.isdigit()", "            self.ShowRows(rows)\n            if len(rows) == 1 and len(vnums) == 1:\n                self.preview.Load(2, vnums[0])\n        elif query.isdigit()"),
        ("        level, exp, hp, defence, low, high = values", "        self.preview.Load(1, vnum)\n        level, exp, hp, defence, low, high = values"),
        ("        self.target_vid = vid\n        self.next_refresh = 0", "        self.target_vid = vid\n        self.live_drops = []\n        self.live_drop_count = None\n        self.drop_request = False\n        self.next_refresh = 0"),
        ("                request('/origins_target_details')", "                request('/origins_target_details' if self.drop_request else '/origins_target_details 1')\n                self.drop_request = True"),
        ("    def SyncTargetRows(self, vnum):\n        rows = self.target_rows + self.damage_rows\n        drops = DROPS.get(int(vnum)) if vnum.isdigit() else None", r'''    def BeginLiveDrops(self, vid):
        if int(vid) == self.target_vid:
            self.live_drops = []
            self.live_drop_count = 0

    def AddLiveDrop(self, vid, vnum, count, probability, source):
        if int(vid) != self.target_vid or self.live_drop_count is None:
            return
        rate = int(probability) / 10000000.0
        if rate < 0.1:
            rarity = words('\xc7ok nadir', 'Very rare')
        elif rate < 1.0:
            rarity = words('Nadir', 'Rare')
        elif rate < 10.0:
            rarity = words('Seyrek', 'Uncommon')
        else:
            rarity = words('Yayg\xfdn', 'Common')
        name = localeitemnames.GetTitle(int(vnum)) or localeitemnames.UnknownTitle(int(vnum))
        chance = ('%.7f' % rate).rstrip('0').rstrip('.')
        if words('tr', 'en') == 'tr':
            chance = chance.replace('.', ',')
        self.live_drops.append('%s x%s   %s%%   %s' % (name[:36], count, chance, rarity))

    def EndLiveDrops(self, vid, count):
        if int(vid) == self.target_vid:
            self.live_drop_count = int(count)
            self.SyncTargetRows(self.entry.GetText())

    def SyncTargetRows(self, vnum):
        rows = self.target_rows + self.damage_rows
        if self.live_drop_count is not None:
            rows.append(words('Bu karakter i\xe7in canl\xfd d\xfc\xfe\xfc\xfe olas\xfdl\xfdklar\xfd', 'Live drop odds for this character'))
            rows.extend(self.live_drops)
            if self.live_drop_count > len(self.live_drops):
                rows.append(words('Bir k\xfdsm\xfd g\xf6steriliyor.', 'Showing part of the drop table.'))
            drops = None
        else:
            drops = DROPS.get(int(vnum)) if vnum.isdigit() else None'''),
        ('class Rankings(ui.BoardWithTitleBar):','class Rankings(ui.BoardWithTitleBar, RankingFilters):'),
        ('        self.SetSize(332, 366)','        self.SetSize(402, 405)'),
        (r'''        self.lines = [text(self, 18, 82 + index * 17, '') for index in xrange(15)]
        self.level = button(self, 18, 41, words('Seviye', 'Level'), ui.__mem_func__(self.Level))
        self.guild = button(self, 112, 41, words('Lonca Puan\xfd', 'Guild Points'), ui.__mem_func__(self.Guild))''','''        self.lines = [text(self, 18, 128 + index * 17, '') for index in xrange(15)]
        self.BuildRankingFilters()'''),
        ("        self.category = category\n        self.pending = []", "        self.category = category\n        self.RefreshRankHeading(category)\n        self.pending = []"),
        ("        net.SendChatPacket('/origins_rankings ' + category)", "        net.SendChatPacket('/origins_rankings %s %s %s' % (category, self.period, self.actor))"),
        ('class Country(ui.BoardWithTitleBar):','class Country(ui.BoardWithTitleBar, CountrySearch):'),
        ('        self.SetSize(318, 118)','        self.SetSize(335, 322)'),
        ("        self.britain = button(self, 202, 43, words('Birle\\xfeik Krall\\xfdk', 'United Kingdom'), ui.__mem_func__(self.Britain))\n        self.Hide()", "        self.britain = button(self, 202, 43, words('Birle\\xfeik Krall\\xfdk', 'United Kingdom'), ui.__mem_func__(self.Britain))\n        self.BuildCountrySearch()\n        self.Hide()"),
        ("        self.status = text(self, 18, 81, '')", "        self.status = text(self, 18, 71, '')"),
        ("    def UpdateChoice(self, choice):\n        flag = {'0': words('Oyun dili', 'Game language'), '1': words('T\\xfcrkiye', 'Turkey'),\n                '2': words('Birle\\xfeik Krall\\xfdk', 'United Kingdom')}.get(choice)", "    def UpdateChoice(self, choice):\n        flag = self.ResolveCountry(int(choice))"),
    ])
    edit(root,'game.py',[
        ('\t\tserverCommandList["OriginsTargetDamage"] = self.OriginsTargetDamage','''		serverCommandList["OriginsTargetDamage"] = self.OriginsTargetDamage
		serverCommandList["OriginsCountryActor"] = self.OriginsCountryActor
		serverCommandList["OriginsDropsBegin"] = self.OriginsDropsBegin
		serverCommandList["OriginsDropRow"] = self.OriginsDropRow
		serverCommandList["OriginsDropsEnd"] = self.OriginsDropsEnd'''),
        ('\tdef OriginsCountryChoice(self, choice):','''	def OriginsCountryActor(self, vid, code):
		textTail.SetOriginsCountry(int(vid), code)

	def OriginsDropsBegin(self, vid):
		if self.interface:
			self.interface.originsWiki.BeginLiveDrops(vid)

	def OriginsDropRow(self, vid, vnum, count, probability, source):
		if self.interface:
			self.interface.originsWiki.AddLiveDrop(vid, vnum, count, probability, source)

	def OriginsDropsEnd(self, vid, count):
		if self.interface:
			self.interface.originsWiki.EndLiveDrops(vid, count)

	def OriginsCountryChoice(self, choice):'''),
        ('\t\tchat.AppendWhisper(mode, name, line)\n\t\tself.interface.RecvWhisper(name, mode)', '''		prefix = name + " : |Eoriginsflags/"
		where = line.find(prefix)
		if where >= 0:
			where += len(prefix)
			code = line[where:where + 2]
			if line[where + 2:where + 5] == "|e ":
				self.interface.SetOriginsWhisperFlag(name, code)
		chat.AppendWhisper(mode, name, line)
		self.interface.RecvWhisper(name, mode)'''),
    ])
    edit(root,'interfacemodule.py',[
        ('\t\tself.whisperDialogDict = {}\n\t\tself.privateShopAdvertisementBoardDict = ',
         '\t\tself.whisperDialogDict = {}\n\t\tself.originsWhisperFlags = {}\n\t\tself.privateShopAdvertisementBoardDict = '),
        ('\tdef RecvWhisper(self, name, mode=chat.WHISPER_TYPE_NORMAL):', '''	def SetOriginsWhisperFlag(self, name, code):
		if len(code) != 2 or not all('a' <= letter <= 'z' for letter in code):
			return
		self.originsWhisperFlags[name] = code
		whisper = self.__GetWhisper(name)
		if whisper and whisper["dialog"]:
			whisper["dialog"].SetOriginsWhisperFlag(name, code)

	def RecvWhisper(self, name, mode=chat.WHISPER_TYPE_NORMAL):'''),
    ])
    edit(root,'uiwhisper.py',[
        ('\tdef OpenWithTarget(self, targetName, targetEmpire=0):', '''	def SetOriginsWhisperFlag(self, name, code):
		self.titleName.SetText('|Eoriginsflags/%s|e  %s' % (code, name) if code else name)

	def OpenWithTarget(self, targetName, targetEmpire=0):'''),
        ('\t\tself.titleName.SetText(targetName)','\t\tself.SetOriginsWhisperFlag(targetName, self.interface.originsWhisperFlags.get(targetName))'),
    ])


if __name__=='__main__':
    apply(Path(sys.argv[1]))
