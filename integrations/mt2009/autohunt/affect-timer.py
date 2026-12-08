from pathlib import Path
import sys


IMAGE = '''class AutoHuntPackageImage(BarItem):
	def __init__(self):
		BarItem.__init__(self)
		self.expires = 0.0
		self.lastSeconds = -1
		self.tooltipTime = None
		self.LoadImage("icon/item/origins_autohunt_pack.tga")
		size = AFFECT_IMAGE_SIZE * AFFECT_IMAGE_SCALE
		self.shortTime = ui.MakeText(self, "", int(size / 2), max(0, int(size) - 12), None)
		self.shortTime.AddFlag("not_pick")
		self.shortTime.SetHorizontalAlignCenter()
		self.shortTime.SetOutline()
		self.shortTime.SetPackedFontColor(0xfff6dda0)
		self.Hide()

	def SetDuration(self, seconds):
		self.expires = app.GetTime() + max(0, int(seconds))
		return self.UpdateTimer()

	def GetLeftTime(self):
		return max(0, int(self.expires - app.GetTime() + 0.999))

	def UpdateTimer(self):
		seconds = self.GetLeftTime()
		visible = self.IsShow()
		if not seconds:
			if visible:
				self.HideToolTip()
				self.Hide()
			self.lastSeconds = -1
			return bool(visible)

		if seconds != self.lastSeconds:
			self.lastSeconds = seconds
			if seconds >= 86400:
				label = originsautohunt.words("%dg", "%dd") % ((seconds + 86399) // 86400)
			elif seconds >= 3600:
				label = originsautohunt.words("%dsa", "%dh") % (seconds // 3600)
			elif seconds >= 60:
				label = originsautohunt.words("%ddk", "%dm") % (seconds // 60)
			else:
				label = originsautohunt.words("%dsn", "%ds") % seconds
			self.shortTime.SetText(label)
			if self.tooltipTime:
				self.tooltipTime.SetText(localeInfo.SecondToSmartDHMS(seconds))
		if not visible:
			self.Show()
		return not visible

	def ShowToolTip(self):
		seconds = self.GetLeftTime()
		if not self.tooltip or not seconds:
			return
		self.tooltip.ClearToolTip()
		self.tooltip.AppendTextLine(originsautohunt.words("Oto Av", "Auto Hunt"))
		self.tooltip.AppendSpace(5)
		self.tooltipTime = self.tooltip.AppendTextLine(localeInfo.SecondToSmartDHMS(seconds))
		self.tooltip.ShowToolTip()

	def HideToolTip(self):
		if self.tooltipTime:
			self.tooltip.HideToolTip()
			self.tooltipTime = None


'''


def replace_one(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"Expected one match for {old[:75]!r}")
    return source.replace(old, new, 1)


def remove_legacy_timer(panel):
    if "\tdef UpdatePackageTimer(self, now):\n" not in panel:
        return panel
    start = panel.index("\t\tself.packageTimer = ui.Bar()\n")
    end = panel.index("\t\tfor y, height in", start)
    panel = panel[:start] + panel[end:]
    start = panel.index("\tdef UpdatePackageTimer(self, now):\n")
    end = panel.index("\tdef Request(self, action):\n", start)
    panel = panel[:start] + panel[end:]
    for line in ("\t\tself.packageExpires = 0\n", "\t\tself.packageExpires = now + int(pack)\n",
                 "\t\tself.minimap = minimap\n", "\t\tself.packageTimer.Hide()\n",
                 "\t\tself.minimap = None\n", "\t\tself.UpdatePackageTimer(now)\n"):
        panel = panel.replace(line, "")
    assert "packageTimer" not in panel and "packageExpires" not in panel
    return panel


def patch_bar(source):
    if "class AutoHuntPackageImage(" in source:
        return source.replace('originsautohunt.words("Oto Av Paketi", "Auto Hunt Pack"))',
                              'originsautohunt.words("Oto Av", "Auto Hunt"))')
    source = replace_one(source, "import itemshop_subscriptionwindow\n",
                         "import itemshop_subscriptionwindow\nimport originsautohunt\n")
    source = replace_one(source, "class AffectShower(ui.Window):\n",
                         IMAGE + "class AffectShower(ui.Window):\n")
    source = replace_one(source, '\t\tself.AddCustomItem("love").Hide()\n',
                         '\t\tself.AddCustomItem("love").Hide()\n\t\tself.AddCustomItem("auto_hunt_package").Hide()\n')
    source = replace_one(source, "\tdef AddCustomItem(self, type):\n", '''		if self.GetItem("auto_hunt_package").UpdateTimer():
			self.__ArrangeAffectImage()

	def SetAutoHuntPackageTime(self, seconds):
		if self.GetItem("auto_hunt_package").SetDuration(seconds):
			self.__ArrangeAffectImage()

	def AddCustomItem(self, type):
''')
    return replace_one(source, '\t\telif type == "love":\n\t\t\titem = LoveImage()\n',
                       '\t\telif type == "love":\n\t\t\titem = LoveImage()\n'
                       '\t\telif type == "auto_hunt_package":\n\t\t\titem = AutoHuntPackageImage()\n')


def patch_game(source):
    callback = "\tdef __OriginsHuntBenefits(self, vip, pack):\n"
    guarded = callback + "\t\tif self.affectBar:\n"
    old = guarded + "\t\t\tself.affectBar.SetAutoHuntPackageTime(pack)\n"
    updated = guarded + "\t\t\tself.affectBar.SetAutoHuntPackageTime(max(int(vip), int(pack)))\n"
    if updated in source:
        return source
    return replace_one(source, old if old in source else callback, updated)


def apply(root):
    transforms = {"originsautohunt.py": remove_legacy_timer, "uiaffectbar.py": patch_bar, "game.py": patch_game}
    files = {root/name: function for name, function in transforms.items()}
    updates = {}
    for path, function in files.items():
        raw = path.read_bytes()
        normalized = raw.decode("latin1").replace("\r\n", "\n")
        new = function(normalized)
        if new != normalized:
            updated = new.replace("\n", "\r\n") if b"\r\n" in raw else new
            updates[path] = updated.encode("latin1")
    for path, value in updates.items():
        path.write_bytes(value)


if __name__ == "__main__":
    apply(Path(sys.argv[1]))
