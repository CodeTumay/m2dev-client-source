# -*- coding: utf-8 -*-
import app
import item
import mouseModule
import net
import player
import skill
import ui
import os
import binascii
import json


def words(turkish, english):
	path = app.GetLocalePath().replace('\\', '/').lower().rstrip('/')
	return turkish if path.endswith(('/tr', '/turkey')) else english


VIP_HUNT_BENEFIT = {
	'icon': 'icon/item/origins_autohunt_pack.tga',
	'desc': words(u'Oto Av[ENTER]Oto Toplama ve Yang Toplama dahil.', 'Auto Hunt[ENTER]Includes Auto Loot and Yang collection.'),
	'is_only_sub': True,
}


class HuntCheckBox(ui.Window):
	def __init__(self, title, value, click):
		ui.Window.__init__(self)
		self.border = self.Piece(0, 1, 14, 14, 0xff8f7650)
		self.field = self.Piece(1, 2, 12, 12, 0xff13100d)
		self.tick = [self.Piece(3 + x, 5 + y, 2, 2, 0xffe5c086)
			for x, y in ((0, 3), (1, 4), (2, 5), (3, 4), (4, 3), (5, 2), (6, 1), (7, 0))]
		self.text = ui.MakeText(self, title, 18, 0, None)
		self.text.AddFlag('not_pick')
		self.SetSize(20 + self.text.GetTextSize()[0], 16)
		self.BindStateFunc(value, click)

	def Piece(self, x, y, width, height, color):
		bar = ui.Bar()
		bar.SetParent(self)
		bar.AddFlag('not_pick')
		bar.SetPosition(x, y)
		bar.SetSize(width, height)
		bar.SetColor(color)
		bar.Show()
		return bar

	def BindStateFunc(self, value, click):
		self.value = value
		self.click = click
		self.SetState(value())

	def SetState(self, active):
		if getattr(self, 'checked', None) == bool(active):
			return
		self.checked = bool(active)
		for mark in self.tick:
			mark.Show() if active else mark.Hide()

	def IsChecked(self):
		return self.checked

	def OnMouseLeftButtonDown(self):
		self.click()
		self.SetState(self.value())
		return True


class AutoHuntShortcut(ui.Button):
	# A gold tracking reticle with a diagonal arrow on the taskbar's metal frame.
	GLYPH = (
		'.......+........',
		'....+++@+++.....',
		'...+...+...+....',
		'..+........+++..',
		'.+.........+++..',
		'.+........++.+..',
		'.+.......++..+..',
		'++......++...++.',
		'.+.....++....+..',
		'.+....++.....+..',
		'.+...++......+..',
		'..+.++......+...',
		'...+.......+....',
		'....+++@+++.....',
		'.......+........',
	)

	def __init__(self, attack):
		ui.Button.__init__(self, 'TOP_MOST')
		self.SetUpVisual(attack.GetUpVisualFileName())
		self.SetOverVisual(attack.GetOverVisualFileName())
		self.SetDownVisual(attack.GetDownVisualFileName())
		self.tiles = []
		self.Tile(6, 5, 20, 21, 0xff554120)
		self.Tile(7, 6, 18, 19, 0xff191712)
		for row, line in enumerate(self.GLYPH):
			for column, point in enumerate(line):
				if point != '.':
					self.Tile(8 + column, 8 + row, 1, 1, 0xffffe7a0 if point == '@' else 0xffd3ab61)
		self.indicator = self.Tile(24, 6, 3, 3, 0xff82ce66)
		self.indicator.Hide()

	def Tile(self, x, y, width, height, color):
		bar = ui.Bar()
		bar.SetParent(self)
		bar.AddFlag('not_pick')
		bar.SetPosition(x, y)
		bar.SetSize(width, height)
		bar.SetColor(color)
		bar.Show()
		self.tiles.append(bar)
		return bar

	def SetHunting(self, active):
		if getattr(self, 'hunting', None) == active:
			return
		self.hunting = active
		self.indicator.Show() if active else self.indicator.Hide()
		self.SetToolTipText(
			words(u'Oto Av etkin (K)', 'Auto Hunt active (K)') if active else words(u'Oto Av (K)', 'Auto Hunt (K)'),
			0, -16)


class AutoHuntPanel(ui.BoardWithTitleBar):
	RANGES = tuple(range(500, 5001, 100))
	POTION_CODES = ((27001, 27002, 27003), (27004, 27005, 27006))
	SLOT_COUNT = 12

	def __init__(self, minimap):
		ui.BoardWithTitleBar.__init__(self)
		self.SetSize(282, 554)
		self.AddFlag('movable')
		self.AddFlag('float')
		self.SetTitleName(words(u'Otomatik Av', 'Auto Hunt'))
		self.SetCloseEvent(self.Hide)
		self.SetCenterPosition(0, -19)
		self.targets = 7
		self.rangeIndex = 10
		self.skillSlots = [None] * self.SLOT_COUNT
		self.potionSlots = [None] * self.SLOT_COUNT
		self.skillDelay = [0] * self.SLOT_COUNT
		self.potionDelay = [50] * self.SLOT_COUNT
		self.profile = None
		self.leaseUntil = 0
		self.renewAt = 0
		self.sequence = 0
		self.pending = None
		self.queuedStart = False
		self.requestAt = 0
		self.paid = False
		self.vipExpires = 0
		self.packageExpires = 0
		self.nextStatusAt = 0
		self.remaining = None
		self.accessAt = 0
		self.sessionActive = False
		self.rangePreview = False
		self.skillsEnabled = True
		self.potionsEnabled = True
		self.resurrect = False
		self.collectItems = False
		self.collectYang = False
		self.deathAt = None
		self.nextRevive = 0
		self.nextAction = 0
		self.nextLoot = 0
		self.nextSkill = 0
		self.nextPotion = [0] * self.SLOT_COUNT
		self.nextSkillSlot = [0] * self.SLOT_COUNT
		self.lastState = None
		self.minimap = minimap
		self.attackShortcut = None
		self.packageTimer = ui.Bar()
		self.packageTimer.AddFlag('not_pick')
		self.packageTimer.SetSize(145, 18)
		self.packageTimer.SetColor(0xcf18130e)
		self.packageTimer.Hide()
		self.packageTimeLabel = ui.MakeText(self.packageTimer, '', 72, 2, None)
		self.packageTimeLabel.AddFlag('not_pick')
		self.packageTimeLabel.SetHorizontalAlignCenter()
		self.packageTimeLabel.SetPackedFontColor(0xffe6c482)
		for y, height in ((30, 127), (161, 127), (292, 212)):
			self.Frame(y, height)
		self.skillTitle = self.Caption(20, 35, words(u'Beceriler', 'Skills'))
		self.skillSwitch = self.Check(179, 36, words(u'Kullan', 'Use skills'), lambda: self.paid and self.skillsEnabled, lambda: self.ToggleOption('skillsEnabled'))
		self.skills = self.Slots(20, 53, self.SLOT_COUNT, self.SelectSkill, self.ClearSkill)
		self.skillEdits = [self.Number(23 + 39 * (i % 6), 85 + 52 * (i // 6), 3, 0) for i in range(self.SLOT_COUNT)]
		self.potionTitle = self.Caption(20, 166, words(u'İksirler', 'Potions'))
		self.potionSwitch = self.Check(179, 167, words(u'Kullan', 'Use potions'), lambda: self.paid and self.potionsEnabled, lambda: self.ToggleOption('potionsEnabled'))
		self.potions = self.Slots(20, 184, self.SLOT_COUNT, self.SelectPotion, self.ClearPotion)
		self.potionEdits = [self.Number(23 + 39 * (i % 6), 216 + 52 * (i // 6), 4, 50) for i in range(self.SLOT_COUNT)]
		self.settingsTitle = self.Caption(20, 298, words(u'Ayarlar', 'Settings'))
		self.monsters = self.Check(20, 320, words(u'Canavar', 'Monsters'), lambda: bool(self.targets & 1), lambda: self.ToggleTarget(1))
		self.stones = self.Check(108, 320, 'Metin', lambda: bool(self.targets & 2), lambda: self.ToggleTarget(2))
		self.bosses = self.Check(190, 320, 'Boss', lambda: bool(self.targets & 4), lambda: self.ToggleTarget(4))
		self.levelTitle = self.Text(20, 345, words(u'Seviye farkı (-/+)', 'Level difference (-/+)'))
		self.lowEdit = self.Number(166, 345, 3, 15)
		self.highEdit = self.Number(220, 345, 3, 15)
		self.rangeText = self.Caption(20, 369, '')
		self.slider = ui.SliderBar()
		self.slider.SetParent(self)
		self.slider.SetPosition(91, 371)
		self.slider.SetSliderPos(float(self.rangeIndex) / (len(self.RANGES) - 1))
		self.slider.SetEvent(self.ChangeRadius)
		self.slider.Show()
		self.preview = self.Check(20, 394, words(u'Çemberi göster', 'Show range ring'), lambda: self.rangePreview, self.TogglePreview)
		self.resurrection = self.Check(20, 419, words(u'Canlandırma', 'Revive'), lambda: self.paid and self.resurrect, lambda: self.ToggleOption('resurrect'))
		self.collectItemsBox = self.Check(20, 444, words(u'Oto Toplama', 'Auto Loot'), lambda: self.paid and self.collectItems, lambda: self.ToggleOption('collectItems'))
		self.collectYangBox = self.Check(143, 444, words(u'Yang Toplama', 'Collect Yang'), lambda: self.paid and self.collectYang, lambda: self.ToggleOption('collectYang'))
		self.package = self.Button(self, 20, 473, words(u'Market', 'Item Shop'), self.OpenPackage)
		self.package.SetToolTipText(words(u'Oto Av Paketi · VIP kategorisi', 'Auto Hunt Pack - VIP category'))
		self.status = self.Text(20, 507, '')
		self.saveButton = self.Button(self, 20, 523, words(u'Kaydet', 'Save'), self.Save)
		self.start = self.Button(self, 112, 523, words(u'Başlat', 'Start'), self.Start)
		self.stop = self.Button(self, 204, 523, words(u'Durdur', 'Stop'), self.Stop)
		self.RefreshControls()
		self.Hide()

	def BindTaskBar(self, taskbar):
		menu = taskbar.mouseModeButtonList[taskbar.MOUSE_BUTTON_LEFT]
		mouseButton = taskbar.GetChild('LeftMouseButton')
		shortcut = AutoHuntShortcut(menu.GetChild('button_auto_attack'))
		shortcut.SetParent(taskbar)
		x, y = mouseButton.GetLocalPosition()
		left = x - shortcut.GetWidth() - 2
		shortcut.SetPosition(left, y)
		expGauge = taskbar.GetChild('EXP_Gauge_Board')
		expX, expY = expGauge.GetLocalPosition()
		if left < expX + expGauge.GetWidth() and expX < x:
			expGauge.SetPosition(expX, y - expGauge.GetHeight() - 2)
		shortcut.SetEvent(self.Toggle)
		shortcut.SetHunting(self.sessionActive)
		shortcut.Show()
		self.attackShortcut = shortcut

	def Button(self, parent, x, y, caption, callback):
		control = ui.Button()
		if parent:
			control.SetParent(parent)
		control.SetPosition(x, y)
		control.SetUpVisual('d:/ymir work/ui/public/middle_button_01.sub')
		control.SetOverVisual('d:/ymir work/ui/public/middle_button_02.sub')
		control.SetDownVisual('d:/ymir work/ui/public/middle_button_03.sub')
		control.SetText(caption)
		control.SetEvent(callback)
		control.Show()
		return control

	def Text(self, x, y, caption):
		return ui.MakeText(self, caption, x, y, None)

	def Caption(self, x, y, caption):
		label = self.Text(x, y, caption)
		label.SetPackedFontColor(0xffe3bd7d)
		return label

	def Check(self, x, y, title, value, click):
		control = HuntCheckBox(title, value, click)
		control.SetParent(self)
		control.SetPosition(x, y)
		control.Show()
		return control

	def Frame(self, y, height):
		if not hasattr(self, 'frames'):
			self.frames = []
		for x, top, width, size, tone in ((12, y, 258, height, 0xff72593c), (13, y + 1, 256, height - 2, 0xff211c17)):
			bar = ui.Bar()
			bar.SetParent(self)
			bar.AddFlag('not_pick')
			bar.SetPosition(x, top)
			bar.SetSize(width, size)
			bar.SetColor(tone)
			bar.Show()
			self.frames.append(bar)

	def Number(self, x, y, digits, value):
		edit = ui.EditLine()
		edit.SetParent(self)
		edit.SetPosition(x, y)
		edit.SetSize(33, 15)
		edit.SetMax(digits)
		edit.SetNumberMode()
		edit.SetText(str(value))
		edit.Show()
		return edit

	def Values(self, edit, default, maximum):
		try:
			return min(maximum, max(0, int(edit.GetText())))
		except ValueError:
			return default

	def ToggleOption(self, name):
		if not self.paid:
			self.VipNotice()
			return
		setattr(self, name, not getattr(self, name))
		self.RefreshControls()
		self.Save()

	def TogglePreview(self):
		self.rangePreview = not self.rangePreview
		player.ShowAutoHuntRange(self.RANGES[self.rangeIndex] if self.rangePreview else 0)

	def VipNotice(self):
		import uicommon
		dialog = getattr(self, 'vipDialog', None)
		if dialog:
			dialog.Close()
		self.vipDialog = uicommon.PopupDialog()
		self.vipDialog.SetText(words(u'Bu seçenek için VIP veya Oto Av paketi gerekir.', 'This feature requires VIP or an Auto Hunt Pack.'))
		self.vipDialog.Open()

	def CharacterFile(self):
		name = player.GetName()
		return os.path.join('UserData', 'OriginsHunt-' + binascii.hexlify(name) + '.json') if name else None

	def Load(self):
		path = self.CharacterFile()
		if not path or self.profile:
			return
		self.profile = path
		try:
			with open(path, 'r') as stream:
				data = json.load(stream)
			self.targets = int(data['targets']) & 7
			self.rangeIndex = max(0, min(len(self.RANGES) - 1, int(data['range'])))
			for name in ('skillSlots', 'potionSlots'):
				loaded = data[name]
				if len(loaded) == self.SLOT_COUNT:
					setattr(self, name, [tuple(int(value) for value in entry) if entry and len(entry) == 2 else None for entry in loaded])
			self.slider.SetSliderPos(float(self.rangeIndex) / (len(self.RANGES) - 1))
			for name in ('skillsEnabled', 'potionsEnabled', 'resurrect', 'collectItems', 'collectYang'):
				setattr(self, name, bool(data.get(name, getattr(self, name))))
			for fields, values in (([self.lowEdit, self.highEdit], data['levels']),
				(self.skillEdits, data['skillDelay']), (self.potionEdits, data['potionDelay'])):
				for edit, value in zip(fields, values):
					edit.SetText(str(int(value)))
		except (ValueError, KeyError, IOError, TypeError, AttributeError):
			pass

	def Save(self):
		if not self.profile:
			return
		self.skillDelay = [self.Values(edit, 0, 999) for edit in self.skillEdits]
		self.potionDelay = [self.Values(edit, 50, 3600) for edit in self.potionEdits]
		data = dict(targets=self.targets, range=self.rangeIndex, skillSlots=self.skillSlots,
			potionSlots=self.potionSlots, skillDelay=self.skillDelay, potionDelay=self.potionDelay,
			levels=[self.Values(self.lowEdit, 15, 999), self.Values(self.highEdit, 15, 999)],
			skillsEnabled=self.skillsEnabled, potionsEnabled=self.potionsEnabled, resurrect=self.resurrect,
			collectItems=self.collectItems, collectYang=self.collectYang)
		try:
			if not os.path.isdir('UserData'):
				os.mkdir('UserData')
			with open(self.profile + '.tmp', 'w') as stream:
				json.dump(data, stream)
			if not player.ReplaceAutoHuntProfile(self.profile + '.tmp', self.profile):
				raise IOError('profile replace failed')
		except (IOError, OSError):
			self.status.SetText(words(u'Ayarlar kaydedilemedi.', 'Settings could not be saved.'))
	def Slots(self, x, y, count, select, clear):
		window = ui.GridSlotWindow()
		window.SetParent(self)
		window.SetPosition(x, y)
		window.ArrangeSlot(0, 6, count // 6, 32, 32, 7, 20)
		window.SetSlotBaseImage('d:/ymir work/ui/public/slot_base.sub', 1.0, 1.0, 1.0, 1.0)
		window.SetSelectEmptySlotEvent(select)
		window.SetSelectItemSlotEvent(select)
		window.SetUnselectItemSlotEvent(clear)
		window.Show()
		return window

	def Toggle(self):
		if self.IsShow():
			self.Hide()
		else:
			self.Load()
			if not self.sessionActive and not self.pending:
				self.Request('status')
			self.RefreshSlots()
			self.RefreshControls()
			self.Show()
			self.SetTop()

	def Hide(self):
		self.Save()
		if not self.sessionActive:
			self.rangePreview = False
			player.ShowAutoHuntRange(0)
		ui.BoardWithTitleBar.Hide(self)

	def ToggleTarget(self, mask):
		if not self.sessionActive:
			self.targets ^= mask
			self.RefreshControls()
			self.Save()

	def ChangeRadius(self):
		if not self.sessionActive:
			self.rangeIndex = int(round(self.slider.GetSliderPos() * (len(self.RANGES) - 1)))
			self.rangeIndex = max(0, min(len(self.RANGES) - 1, self.rangeIndex))
			self.rangePreview = True
			player.ShowAutoHuntRange(self.RANGES[self.rangeIndex])
			self.RefreshControls()

	def RefreshControls(self):
		self.rangeText.SetText(words(u'Odak %s m', 'Focus %s m') % (self.RANGES[self.rangeIndex] // 100))
		for check, selected in ((self.monsters, self.targets & 1), (self.stones, self.targets & 2),
			(self.bosses, self.targets & 4), (self.preview, self.rangePreview),
			(self.skillSwitch, self.paid and self.skillsEnabled), (self.potionSwitch, self.paid and self.potionsEnabled),
			(self.resurrection, self.paid and self.resurrect), (self.collectItemsBox, self.paid and self.collectItems),
			(self.collectYangBox, self.paid and self.collectYang)):
			if check.IsChecked() != bool(selected):
				check.SetState(bool(selected))
		running = self.sessionActive
		if self.attackShortcut:
			self.attackShortcut.SetHunting(running)
		if running:
			self.start.Disable()
			self.slider.Disable()
			self.stop.Enable()
			self.package.Disable()
		else:
			self.start.Enable()
			self.slider.Enable()
			self.stop.Disable()
			self.package.Enable()
		if self.remaining is None:
			access = words(u'Süre bilgisi bekleniyor', 'Waiting for time allowance')
		elif self.paid:
			access = words(u'VIP Oto Av etkin', 'VIP Auto Hunt active') if self.vipExpires > app.GetTime() else words(u'Oto Av Paketi etkin', 'Auto Hunt Pack active')
		else:
			elapsed = int(app.GetTime() - self.accessAt) if running else 0
			hours, minutes = divmod((max(0, self.remaining - elapsed) + 59) // 60, 60)
			access = words(u'Ücretsiz kalan %02d:%02d', 'Free time left %02d:%02d') % (hours, minutes)
		if self.deathAt is not None:
			state = words(u'Canlandırma bekleniyor', 'Waiting to revive')
		elif not running:
			state = words(u'Kapalı', 'Off')
		elif player.HasAutoHuntTarget():
			state = words(u'Avlanıyor', 'Hunting')
		else:
			state = words(u'Hedef aranıyor', 'Looking for a target')
		self.status.SetText(access + '  |  ' + state)

	def OpenPackage(self):
		import eventManager
		import uiItemShop
		self.Hide()
		eventManager.EventManager().send_event(uiItemShop.EVENT_OPEN_ITEMSHOP)

	def Benefits(self, vip, pack):
		now = app.GetTime()
		self.vipExpires = now + int(vip)
		self.packageExpires = now + int(pack)
		self.paid = bool(int(vip) or int(pack))
		self.UpdatePackageTimer(now)

	def RefreshEntitlements(self):
		self.nextStatusAt = 0

	def UpdatePackageTimer(self, now):
		timeLeft = max(0, int(self.packageExpires - now + 0.999))
		if not timeLeft or not self.minimap.IsShow():
			self.packageTimer.Hide()
			return
		days, rest = divmod(timeLeft, 86400)
		hours, rest = divmod(rest, 3600)
		minutes, seconds = divmod(rest, 60)
		x, y = self.minimap.GetGlobalPosition()
		self.packageTimer.SetPosition(x + self.minimap.GetWidth() - self.packageTimer.GetWidth(), y + 207)
		self.packageTimeLabel.SetText(words(u'Oto Av %dg %02d:%02d:%02d', 'Auto Hunt %dd %02d:%02d:%02d')
			% (days, hours, minutes, seconds))
		self.packageTimer.Show()

	def Request(self, action):
		self.sequence += 1
		self.requestAt = app.GetTime()
		self.pending = (self.sequence, action, self.requestAt + 4.0)
		self.nextStatusAt = self.requestAt + 30
		net.SendChatPacket('/origins_hunt %s %d' % (action, self.sequence))

	def Access(self, sequence, lease, remaining, paid, outcome):
		if not self.pending or int(sequence) != self.pending[0]:
			return
		action = self.pending[1]
		self.pending = None
		if int(outcome) == 3:
			self.End()
			self.status.SetText(words(u'Oto Av süresi doğrulanamadı.', 'Could not verify Auto Hunt access.'))
			return
		now = app.GetTime()
		self.paid = int(paid) > 0
		self.accessAt = now
		self.remaining = int(remaining) + (int(lease) if not self.paid else 0)
		if action == 'lease':
			if not int(lease):
				self.End()
				self.status.SetText(words(u'Ücretsiz av süren doldu veya başka karakter kullanıyor.', 'Free time expired or another character is using it.'))
				return
			self.leaseUntil = now + int(lease) - 0.4
			self.renewAt = now + max(0.8, int(lease) - 2.0)
			if not self.sessionActive:
				if not self.BeginHunt():
					self.Stop()
					self.status.SetText(words(u'Bu konumda oto av başlatılamıyor.', 'Auto Hunt cannot start here.'))
					return
				self.sessionActive = True
		self.RefreshControls()

	def BeginHunt(self):
		return player.StartAutoHunt(self.targets, self.RANGES[self.rangeIndex],
			self.Values(self.lowEdit, 15, 999), self.Values(self.highEdit, 15, 999))

	def Start(self):
		if self.sessionActive or (self.pending and self.pending[1] == 'lease'):
			return
		if not self.targets:
			self.status.SetText(words(u'Bir hedef türü seç.', 'Select a target type.'))
			return
		if self.pending or (self.requestAt and app.GetTime() < self.requestAt + 0.5):
			self.queuedStart = True
			return
		self.queuedStart = False
		self.Save()
		self.Request('lease')

	def Stop(self):
		self.queuedStart = False
		if self.sessionActive or self.leaseUntil or (self.pending and self.pending[1] == 'lease'):
			self.Request('stop')
		self.End()

	def End(self):
		player.StopAutoHunt()
		if not self.IsShow():
			self.rangePreview = False
			player.ShowAutoHuntRange(0)
		self.sessionActive = False
		self.leaseUntil = 0
		self.deathAt = None
		self.RefreshControls()

	def Destroy(self):
		self.Stop()
		self.Hide()
		if getattr(self, 'vipDialog', None):
			self.vipDialog.Close()
			self.vipDialog = None
		self.packageTimer.Hide()
		self.minimap = None
		if self.attackShortcut:
			self.attackShortcut.ClearEvent()
			self.attackShortcut.Hide()
			self.attackShortcut = None
		self.SetCloseEvent(lambda: None)
		for grid in (self.skills, self.potions):
			grid.SetSelectEmptySlotEvent(lambda _: None)
			grid.SetSelectItemSlotEvent(lambda _: None)
			grid.SetUnselectItemSlotEvent(lambda _: None)
		for button in (self.start, self.stop, self.saveButton, self.package):
			button.SetEvent(lambda: None)
		self.slider.SetEvent(None)
		for check in (self.monsters, self.stones, self.bosses, self.preview, self.skillSwitch,
			self.potionSwitch, self.resurrection, self.collectItemsBox, self.collectYangBox):
			check.BindStateFunc(lambda: False, lambda: None)

	def OnPressEscapeKey(self):
		self.Hide()
		return True

	def SelectSkill(self, position):
		if not self.paid:
			self.VipNotice()
			return
		mouse = mouseModule.mouseController
		if not mouse.isAttached() or mouse.GetAttachedType() != player.SLOT_TYPE_SKILL:
			return
		index = mouse.GetAttachedSlotNumber()
		vnum = player.GetSkillIndex(index)
		if vnum > 0 and skill.GetSkillType(vnum) == skill.SKILL_TYPE_ACTIVE and skill.CanUseSkill(vnum):
			for slot, saved in enumerate(self.skillSlots):
				if saved and saved[1] == vnum:
					self.skillSlots[slot] = None
			self.skillSlots[position] = (index, vnum)
			mouse.DeattachObject()
			self.RefreshSlots()
			self.Save()
		else:
			self.status.SetText(words(u'Kullanılabilir bir savaş becerisi seç.', 'Choose an active combat skill.'))

	def SelectPotion(self, position):
		if not self.paid:
			self.VipNotice()
			return
		mouse = mouseModule.mouseController
		if not mouse.isAttached() or mouse.GetAttachedType() != player.SLOT_TYPE_INVENTORY:
			return
		index = mouse.GetAttachedSlotNumber()
		vnum = player.GetItemIndex(index)
		if self.PotionKind(vnum) is not None:
			self.potionSlots[position] = (index, vnum)
			mouse.DeattachObject()
			self.RefreshSlots()
			self.Save()
		else:
			self.status.SetText(words(u'Uygun bir iksir veya sarf malzemesi seç.', 'Choose a supported potion or consumable.'))

	def PotionKind(self, vnum):
		if vnum in self.POTION_CODES[0]:
			return 0
		if vnum in self.POTION_CODES[1]:
			return 1
		if vnum:
			item.SelectItem(vnum)
			if item.GetItemType() == item.ITEM_TYPE_USE and item.GetItemSubType() in (
				item.USE_POTION, item.USE_POTION_NODELAY, item.USE_ABILITY_UP, item.USE_AFFECT):
				return 2
		return None

	def ClearSkill(self, position):
		self.skillSlots[position] = None
		self.RefreshSlots()
		self.Save()

	def ClearPotion(self, position):
		self.potionSlots[position] = None
		self.RefreshSlots()
		self.Save()

	def RefreshSlots(self):
		for slot, saved in enumerate(self.skillSlots):
			if saved and player.GetSkillIndex(saved[0]) == saved[1]:
				index, vnum = saved
				self.skills.SetSkillSlotNew(slot, vnum, player.GetSkillGrade(index), player.GetSkillLevel(index))
				self.skillEdits[slot].Show()
			else:
				self.skills.ClearSlot(slot)
				self.skillEdits[slot].Hide()
		for slot, saved in enumerate(self.potionSlots):
			if saved and player.GetItemIndex(saved[0]) == saved[1]:
				self.potions.SetItemSlot(slot, saved[1], player.GetItemCount(saved[0]))
				self.potionEdits[slot].Show()
			else:
				self.potions.ClearSlot(slot)
				self.potionEdits[slot].Hide()
		self.skills.RefreshSlot()
		self.potions.RefreshSlot()

	def Tick(self):
		now = app.GetTime()
		if now < self.nextAction:
			return
		self.nextAction = now + 0.35
		self.UpdatePackageTimer(now)
		if self.pending and now >= self.pending[2]:
			action = self.pending[1]
			self.pending = None
			if action == 'lease':
				self.End()
				self.status.SetText(words(u'Sunucu süreyi doğrulamadı.', 'The server did not confirm the time allowance.'))
		if self.queuedStart and not self.pending and now >= self.requestAt + 0.5:
			self.Start()
		if not self.sessionActive and not self.pending and now >= self.nextStatusAt and player.GetName():
			self.Request('status')
		running = player.IsAutoHuntRunning()
		if self.sessionActive:
			if self.deathAt is None and player.GetStatus(player.HP) <= 0 and self.resurrect and self.paid:
				self.deathAt = now
			if now >= self.leaseUntil:
				self.End()
			elif self.deathAt is not None:
				if player.GetStatus(player.HP) > 0:
					self.deathAt = None
					if not self.BeginHunt():
						self.Stop()
				elif now - self.deathAt >= 180 and now >= self.nextRevive:
					net.SendChatPacket('/restart_here')
					self.nextRevive = now + 10
			elif not running:
				self.Stop()
			if self.sessionActive and not self.pending and now >= self.renewAt:
				self.Request('lease')
		state = (self.sessionActive, player.HasAutoHuntTarget(), self.deathAt is not None)
		if state != self.lastState:
			self.lastState = state
			self.RefreshControls()
		if self.IsShow():
			self.RefreshSlots()
		if not self.sessionActive or not running or not self.paid or self.deathAt is not None:
			return
		loot = (1 if self.collectItems else 0) | (2 if self.collectYang else 0)
		if loot and now >= self.nextLoot:
			player.PickAutoHuntLoot(loot)
			self.nextLoot = now + 0.7
		for slot in range(self.SLOT_COUNT) if self.potionsEnabled else ():
			saved = self.potionSlots[slot]
			if saved and now >= self.nextPotion[slot] and player.GetItemIndex(saved[0]) == saved[1] and player.GetItemCount(saved[0]) > 0:
				kind = self.PotionKind(saved[1])
				delay = self.potionDelay[slot]
				if kind in (0, 1):
					value, maximum = ((player.HP, player.MAX_HP), (player.SP, player.MAX_SP))[kind]
					cap = player.GetStatus(maximum)
					if cap <= 0 or player.GetStatus(value) * 100 >= cap * min(100, delay):
						continue
				if kind is not None:
					net.SendItemUsePacket(saved[0])
					self.nextPotion[slot] = now + (max(1.5, delay) if kind == 2 else 1.25)
					break
		if not self.skillsEnabled or not state[1] or now < self.nextSkill:
			return
		for slot, saved in enumerate(self.skillSlots):
			if saved and now >= self.nextSkillSlot[slot] and player.GetSkillIndex(saved[0]) == saved[1] and player.GetSkillLevel(saved[0]) > 0 and not player.IsSkillCoolTime(saved[0]):
				player.ClickSkillSlot(saved[0])
				self.nextSkillSlot[slot] = now + self.skillDelay[slot]
				self.nextSkill = now + 0.85
				break
