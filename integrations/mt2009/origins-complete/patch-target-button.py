from pathlib import Path
import sys


def change(root, name, changes):
    path = root / name
    raw = path.read_bytes()
    newline = b'\r\n' if b'\r\n' in raw else b'\n'
    raw = raw.replace(b'\r\n', b'\n')
    for old, new in changes:
        assert raw.count(old) == 1, (name, old, raw.count(old))
        raw = raw.replace(old, new)
    path.write_bytes(raw.replace(b'\n', newline))


def apply(root):
    change(root, 'uitarget.py', [
        (b'\tEXCHANGE_LIMIT_RANGE = 3000', br'''	EXCHANGE_LIMIT_RANGE = 3000
	# TYPE_STONE is 2 in the actor protocol and has no Python constant in this client.
	INFO_TARGET_TYPES = (chr.INSTANCE_TYPE_ENEMY, 2)
	INFO_GAP = 8
	HEALTH_GAUGE_RIGHT = 175'''),
        (br'''		self.originsInfo.SetWindowHorizontalAlignRight()
		self.originsInfo.SetPosition(2, 33)''',
         br'''		self.originsInfo.SetWindowHorizontalAlignLeft()'''),
        (b'\t\tself.eventWhisper = None\n\t\tself.closeButton = None',
         b'\t\tself.eventWhisper = None\n\t\tself.originsInfo.ClearEvent()\n\t\tself.closeButton = None'),
        (br'''		if vnum:
			self.originsInfo.Show()''',
         br'''		if vnum > 0 and chr.GetInstanceType(vid) in self.INFO_TARGET_TYPES:
			self.originsInfo.Show()
		else:
			self.originsInfo.Hide()'''),
        (br'''			self.SetSize(200 + 7*self.nameLength, self.GetHeight())
			self.name.SetPosition(23, 13)

			self.name.SetWindowHorizontalAlignLeft()
			self.name.SetHorizontalAlignLeft()
			self.hpGauge.Show()''', br'''			left = 23
			self.name.SetWindowHorizontalAlignLeft()
			self.name.SetHorizontalAlignLeft()
			self.name.SetPosition(left, 13)

			width = 200 + 7 * self.nameLength
			if self.originsInfo.IsShow():
				buttonX = left + self.name.GetTextSize()[0] + self.INFO_GAP
				buttonY = (self.GetHeight() - self.originsInfo.GetHeight()) // 2
				self.originsInfo.SetPosition(buttonX, buttonY)
				width = max(width, buttonX + self.originsInfo.GetWidth() + self.INFO_GAP + self.HEALTH_GAUGE_RIGHT)
			self.SetSize(width, self.GetHeight())
			self.hpGauge.Show()'''),
    ])
    change(root, 'game.py', [
        (br'''	def OpenOriginsTargetWiki(self):
		vid = self.targetBoard.GetTargetVID()
		if self.interface and vid:
			vnum = nonplayer.GetVnumByVID(vid)
			if vnum:
				self.interface.originsWiki.OpenMob(vnum, vid)''', br'''	def OpenOriginsTargetWiki(self):
		vid = self.targetBoard.GetTargetVID()
		if not self.interface or not vid or not self.targetBoard.originsInfo.IsShow():
			return
		vnum = nonplayer.GetVnumByVID(vid)
		if vnum > 0:
			info = self.interface.originsWiki
			if info.IsShow() and info.target_vid == vid:
				info.Close()
			else:
				info.OpenMob(vnum, vid)'''),
    ])
    change(root, 'originsshortcuts.py', [
        (b'    def Search(self):\n        self.target_vid = 0',
         b"    def Search(self):\n        self.SetTitleName('Golden Age Wiki')\n        self.target_vid = 0"),
        (b'    def OpenMob(self, vnum, vid=0):\n        self.ShowMob(vnum)',
         br'''    def OpenMob(self, vnum, vid=0):
        self.SetTitleName(words('Hedef Bilgisi', 'Target Info') if vid else 'Golden Age Wiki')
        self.ShowMob(vnum)'''),
    ])


if __name__ == '__main__':
    apply(Path(sys.argv[1]))
