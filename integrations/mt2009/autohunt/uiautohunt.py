# -*- coding: utf-8 -*-
import app
import mouseModule
import net
import player
import skill
import ui


def words(turkish, english):
	path = app.GetLocalePath().replace('\\', '/').lower().rstrip('/')
	return turkish if path.endswith(('/tr', '/turkey')) else english


class AutoHuntPanel(ui.BoardWithTitleBar):
	RANGES = (800, 1500, 2300)
	POTION_CODES = ((27001, 27002, 27003), (27004, 27005, 27006))
	SKILL_COUNT = 8

	def __init__(self, minimap):
		ui.BoardWithTitleBar.__init__(self)
		self.SetSize(354, 270)
		self.AddFlag('movable')
		self.AddFlag('float')
		self.SetTitleName(words(u'Oto Av', 'Auto Hunt'))
		self.SetCloseEvent(self.Hide)
		self.SetCenterPosition()
		self.targets = 3
		self.rangeIndex = 1
		self.skillSlots = [None] * self.SKILL_COUNT
		self.potionSlots = [None, None]
		self.nextAction = 0
		self.nextSkill = 0
		self.nextPotion = [0, 0]
		self.lastState = None
		self.minimap = minimap
		self.openButton = self.Button(None, 0, 0, words(u'Oto Av', 'Auto Hunt'), self.Toggle)
		self.openButton.Hide()
		self.openButton.SetToolTipText(words(u'Oto Av panelini aç', 'Open the Auto Hunt panel'))
		self.monsters = self.Button(self, 14, 36, '', lambda: self.ToggleTarget(1))
		self.stones = self.Button(self, 116, 36, '', lambda: self.ToggleTarget(2))
		self.rangeButton = self.Button(self, 220, 36, '', self.NextRadius)
		self.skillTitle = self.Text(15, 70, words(u'Becerileri sürükle · Sağ tıkla kaldır', 'Drag skills here. Right-click to remove.'))
		self.skills = self.Slots(16, 88, self.SKILL_COUNT, self.SelectSkill, self.ClearSkill)
		self.potionTitle = self.Text(15, 133, words(u'Kırmızı ve mavi iksirleri sürükle', 'Drag red and blue potions here.'))
		self.potions = self.Slots(16, 151, 2, self.SelectPotion, self.ClearPotion)
		self.threshold = self.Text(96, 158, words(u'HP %55 · SP %40', 'HP 55% / SP 40%'))
		self.status = self.Text(15, 200, '')
		self.start = self.Button(self, 54, 229, words(u'Başlat', 'Start'), self.Start)
		self.stop = self.Button(self, 195, 229, words(u'Durdur', 'Stop'), self.Stop)
		self.RefreshControls()
		self.Hide()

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

	def Slots(self, x, y, count, select, clear):
		window = ui.GridSlotWindow()
		window.SetParent(self)
		window.SetPosition(x, y)
		window.ArrangeSlot(0, count, 1, 32, 32, 6, 0)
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
			self.RefreshSlots()
			self.RefreshControls()
			self.Show()
			self.SetTop()

	def ToggleTarget(self, mask):
		if not player.IsAutoHuntRunning():
			self.targets ^= mask
			self.RefreshControls()

	def NextRadius(self):
		if not player.IsAutoHuntRunning():
			self.rangeIndex = (self.rangeIndex + 1) % len(self.RANGES)
			self.RefreshControls()

	def RefreshControls(self):
		self.monsters.SetText(('+ ' if self.targets & 1 else '- ') + words(u'Canavar', 'Monsters'))
		self.stones.SetText(('+ ' if self.targets & 2 else '- ') + words(u'Metin', 'Stones'))
		self.rangeButton.SetText((words(u'Mesafe %s', 'Range %s')) % self.RANGES[self.rangeIndex])
		running = player.IsAutoHuntRunning()
		for button in (self.start, self.monsters, self.stones, self.rangeButton):
			if running:
				button.Disable()
			else:
				button.Enable()
		if running:
			self.stop.Enable()
		else:
			self.stop.Disable()
		self.openButton.SetText(words(u'Oto Av: Açık', 'Hunt: On') if running else words(u'Oto Av', 'Auto Hunt'))
		if not running:
			self.status.SetText(words(u'Oto av kapalı', 'Auto hunt is off'))
		elif player.HasAutoHuntTarget():
			self.status.SetText(words(u'Avlanıyor', 'Hunting'))
		else:
			self.status.SetText(words(u'Yakında hedef aranıyor', 'Looking for a nearby target'))

	def Start(self):
		if not self.targets:
			self.status.SetText(words(u'Bir hedef türü seç.', 'Select a target type.'))
			return
		if player.StartAutoHunt(self.targets, self.RANGES[self.rangeIndex]):
			self.RefreshControls()
		else:
			self.status.SetText(words(u'Bu konumda oto av başlatılamıyor.', 'Auto hunt cannot start here.'))

	def Stop(self):
		player.StopAutoHunt()
		self.RefreshControls()

	def Destroy(self):
		self.Stop()
		self.Hide()
		self.openButton.SetEvent(lambda: None)
		self.openButton.Hide()
		self.openButton = None
		self.minimap = None
		self.SetCloseEvent(lambda: None)
		for grid in (self.skills, self.potions):
			grid.SetSelectEmptySlotEvent(lambda _: None)
			grid.SetSelectItemSlotEvent(lambda _: None)
			grid.SetUnselectItemSlotEvent(lambda _: None)
		for button in (self.start, self.stop, self.monsters, self.stones, self.rangeButton):
			button.SetEvent(lambda: None)

	def OnPressEscapeKey(self):
		self.Hide()
		return True

	def SelectSkill(self, position):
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
		else:
			self.status.SetText(words(u'Kullanılabilir bir savaş becerisi seç.', 'Choose an active combat skill.'))

	def SelectPotion(self, position):
		mouse = mouseModule.mouseController
		if not mouse.isAttached() or mouse.GetAttachedType() != player.SLOT_TYPE_INVENTORY:
			return
		index = mouse.GetAttachedSlotNumber()
		vnum = player.GetItemIndex(index)
		if vnum in self.POTION_CODES[position]:
			self.potionSlots[position] = (index, vnum)
			mouse.DeattachObject()
			self.RefreshSlots()
		else:
			self.status.SetText(words(u'Bu yuvaya uygun iksiri seç.', 'Select the matching red or blue potion.'))

	def ClearSkill(self, position):
		self.skillSlots[position] = None
		self.RefreshSlots()

	def ClearPotion(self, position):
		self.potionSlots[position] = None
		self.RefreshSlots()

	def RefreshSlots(self):
		for slot, saved in enumerate(self.skillSlots):
			if saved and player.GetSkillIndex(saved[0]) == saved[1]:
				index, vnum = saved
				self.skills.SetSkillSlotNew(slot, vnum, player.GetSkillGrade(index), player.GetSkillLevel(index))
			else:
				self.skills.ClearSlot(slot)
		for slot, saved in enumerate(self.potionSlots):
			if saved and player.GetItemIndex(saved[0]) == saved[1]:
				self.potions.SetItemSlot(slot, saved[1], player.GetItemCount(saved[0]))
			else:
				self.potions.ClearSlot(slot)
		self.skills.RefreshSlot()
		self.potions.RefreshSlot()

	def Tick(self):
		now = app.GetTime()
		if now < self.nextAction:
			return
		self.nextAction = now + 0.35
		if self.minimap.IsShow():
			x, y = self.minimap.GetGlobalPosition()
			self.openButton.SetPosition(x + 25, y + 208)
			self.openButton.Show()
		else:
			self.openButton.Hide()
		running = player.IsAutoHuntRunning()
		state = (running, player.HasAutoHuntTarget())
		if state != self.lastState:
			self.lastState = state
			self.RefreshControls()
		if self.IsShow():
			self.RefreshSlots()
		if not running:
			return
		for slot, (value, maximum, threshold) in enumerate(((player.HP, player.MAX_HP, 55), (player.SP, player.MAX_SP, 40))):
			saved = self.potionSlots[slot]
			if saved and now >= self.nextPotion[slot] and player.GetItemIndex(saved[0]) == saved[1] and player.GetItemCount(saved[0]) > 0:
				cap = player.GetStatus(maximum)
				if cap > 0 and player.GetStatus(value) * 100 < cap * threshold:
					net.SendItemUsePacket(saved[0])
					self.nextPotion[slot] = now + 1.25
		if not state[1] or now < self.nextSkill:
			return
		for saved in self.skillSlots:
			if saved and player.GetSkillIndex(saved[0]) == saved[1] and player.GetSkillLevel(saved[0]) > 0 and not player.IsSkillCoolTime(saved[0]):
				player.ClickSkillSlot(saved[0])
				self.nextSkill = now + 0.85
				break
