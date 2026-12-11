from pathlib import Path
import sys


def replace_one(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def game(text):
    text = replace_one(text, '\t\t\t"SprintOnboarding": self.SprintOnboarding,',
                       '\t\t\t"SprintOnboarding": self.SprintOnboarding,\n'
                       '\t\t\t"SprintSpeed": self.__SprintSpeed,\n'
                       '\t\t\t"SprintMastery": self.__SprintMastery,')
    return replace_one(text, '\tdef SprintOnboarding(self):', r'''	def __SprintSpeed(self, speed):
		if self.interface and self.interface.wndCharacter:
			self.interface.wndCharacter.SetSprintSpeed(int(speed))

	def __SprintMastery(self, rank):
		import originsautohunt
		message = originsautohunt.words(u"Ko\u015fu Ustal\u0131\u011f\u0131 %d/10. Sprint dayan\u0131kl\u0131l\u0131k t\u00fcketimi %%%d azald\u0131.",
			"Sprint Mastery %d/10. Sprint stamina consumption reduced by %d%%.")
		rank = int(rank)
		chat.AppendChat(chat.CHAT_TYPE_INFO, message % (rank, 8 * rank))

	def SprintOnboarding(self):'''.replace(r'\t','\t'))


def character(text):
    text = replace_one(text,'import localeInfo\n','import localeInfo\nimport originsautohunt\n')
    text = replace_one(text,'\tdef RefreshStatus(self):', '''	sprintSpeed = 0

	def SetSprintSpeed(self, speed):
		self.sprintSpeed = speed
		if self.isLoaded:
			self.GetChild("MSPD_Value").SetText(str(self.GetDisplayedMoveSpeed()))

	def GetDisplayedMoveSpeed(self):
		return self.sprintSpeed or player.GetStatus(player.MOVING_SPEED)

	def RefreshStatus(self):''')
    text = replace_one(text,'self.GetChild("MSPD_Value").SetText(str(player.GetStatus(player.MOVING_SPEED)))',
                       'self.GetChild("MSPD_Value").SetText(str(self.GetDisplayedMoveSpeed()))')
    start = text.index('\tdef OverInItem(')
    end = text.index('\tdef OverOutItem(',start)
    anchor = '\t\tskillType = skill.GetSkillType(skillIndex)'
    changed = replace_one(text[start:end], anchor, r'''		if skillIndex == 132:
			tip = self.toolTipSkill
			tip.ClearToolTip()
			tip.SetTitle(originsautohunt.words(u"Ko\u015fu Ustal\u0131\u011f\u0131", "Sprint Mastery"))
			tip.AppendTextLine(originsautohunt.words(u"Sol Shift: Ko\u015fuyu a\u00e7 / kapat.", "Left Shift: Toggle sprint."))
			tip.AppendTextLine(originsautohunt.words(u"Kademe: %d/10", "Rank: %d/10") % skillLevel)
			tip.AppendTextLine(originsautohunt.words(u"Dayan\u0131kl\u0131l\u0131k tasarrufu: %%%d", "Stamina savings: %d%%") % (8 * skillLevel))
			tip.AppendTextLine(originsautohunt.words(u"Hareket h\u0131z\u0131: +%%%.1f", "Movement speed: +%.1f%%") % (0.5 * skillLevel))
			tip.ShowToolTip()
			return

		skillType = skill.GetSkillType(skillIndex)'''.replace(r'\t','\t'))
    return text[:start] + changed + text[end:]


def apply(root):
    for filename, patch in {'game.py':game,'uicharacter.py':character}.items():
        path = root/filename
        raw = path.read_bytes()
        ending = b'\r\n' if b'\r\n' in raw else b'\n'
        result = patch(raw.replace(b'\r\n',b'\n').decode('latin1')).encode('latin1')
        path.write_bytes(result.replace(b'\n',ending))


if __name__ == '__main__':
    apply(Path(sys.argv[1]))
