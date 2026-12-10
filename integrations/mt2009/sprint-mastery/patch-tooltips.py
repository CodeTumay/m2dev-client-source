from pathlib import Path
import sys


def replace_one(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def edit(path, transform):
    raw = path.read_bytes()
    ending = b'\r\n' if b'\r\n' in raw else b'\n'
    text = raw.replace(b'\r\n', b'\n').decode('latin1')
    path.write_bytes(transform(text).encode('latin1').replace(b'\n', ending))


def game(text):
    start = text.index('\tdef __SprintMastery(')
    end = text.index('\tdef SprintOnboarding(', start)
    return text[:start] + '''	def __SprintMastery(self, rank):
		import sprintmastery
		chat.AppendChat(chat.CHAT_TYPE_INFO, sprintmastery.rank_message(int(rank)))

''' + text[end:]


def character(text):
    start = text.index('\t\tif skillIndex == 132:', text.index('\tdef OverInItem('))
    end = text.index('\t\tskillType = skill.GetSkillType(skillIndex)', start)
    text = text[:start] + text[end:]
    return replace_one(text, 'import originsautohunt\n', '')


def tooltip(text):
    text = replace_one(text, 'import localeInfo\n', 'import localeInfo\nimport sprintmastery\n')
    anchor = '\t\t### Skill Book ###\n\t\telif 50300 == itemVnum:'
    text = replace_one(text, anchor, '''		elif itemVnum == sprintmastery.BOOK_VNUM:
			self.SetTitle(name)
			self.AppendDescription(item.GetItemDescription(), 30)
			sprintmastery.append_ranks(self)
			self.__AppendSealInformation(window_type, slotIndex)
			self.AdditionalTips(window_type, itemVnum, metinSlot, slotIndex)
			self.ShowToolTip()
			return

''' + anchor)
    for signature in ('SetSkill(self, skillIndex, skillLevel = -1)',
                      'SetSkillNew(self, slotIndex, skillIndex, skillGrade, skillLevel)',
                      'SetSkillOnlyName(self, slotIndex, skillIndex, skillGrade)'):
        anchor = '\tdef ' + signature + ':\n'
        text = replace_one(text, anchor, anchor + '''		if skillIndex == skill.SKILL_SPRINT:
			sprintmastery.show_skill(self)
			return

''')
    return text


TOKENS = {
    'tr': {
        'name': 'Koşu Ustalığı',
        'book': 'Koşu Ustalığı Kitabı',
        'description': 'Sol Shift ile koşuyu aç veya kapat. Koşu dayanıklılık harcar. Koşu Ustalığı Kitabı ile geliştirilebilir.',
        'onboarding': 'Beceriler penceresinde Koşu Ustalığına bak!',
        'affect': 'Koşu etkin. Hareket hızın arttı.',
        'shortcut': '|Eshortcut/shift|e Koşu',
    },
    'en': {
        'name': 'Sprint Mastery',
        'book': 'Sprint Mastery Book',
        'description': 'Press Left Shift to toggle sprint. Sprinting uses stamina. Read a Sprint Mastery Book to improve this skill.',
        'onboarding': 'See Sprint Mastery in the Skills window.',
        'affect': 'Sprint is active. Movement speed is increased.',
        'shortcut': '|Eshortcut/shift|e Sprint',
    },
}


def apply_locale(root):
    for language, labels in TOKENS.items():
        folder = root / language
        codec = 'cp1254' if language == 'tr' else 'cp1252'
        def localized(key):
            return labels[key].encode(codec)

        for name, targets in (
            ('skilldesc.txt', {b'132': None}),
            ('locale_interface.txt', {b'SPRINT_ONBOARDING': 'onboarding'}),
            ('locale_game.txt', {b'SKILL_SPRINT_AFFECT': 'affect', b'TOOLTIP_SPRINT': 'shortcut'}),
        ):
            path = folder / name
            rows = path.read_bytes().splitlines(keepends=True)
            seen = set()
            for i, row in enumerate(rows):
                key = row.partition(b'\t')[0]
                if key not in targets:
                    continue
                assert key not in seen, (name, key)
                seen.add(key)
                ending = row[len(row.rstrip(b'\r\n')):]
                fields = row.rstrip(b'\r\n').split(b'\t')
                if key == b'132':
                    assert fields[1] == b'SUPPORT'
                    fields[2] = localized('name')
                    fields[5] = localized('description')
                else:
                    fields[1] = b' ' + localized(targets[key])
                rows[i] = b'\t'.join(fields) + ending
            assert seen == targets.keys(), (name, seen)
            path.write_bytes(b''.join(rows))

        names = folder / 'item_names.txt'
        raw = names.read_bytes()
        ending = b'\r\n' if b'\r\n' in raw else b'\n'
        rows = raw.splitlines(keepends=True)
        book_row = b'72351\t' + localized('book') + ending
        matches = [i for i, row in enumerate(rows) if row.partition(b'\t')[0] == b'72351']
        if matches:
            assert len(matches) == 1
            rows[matches[0]] = book_row
            names.write_bytes(b''.join(rows))
        else:
            names.write_bytes(raw + (b'' if raw.endswith(b'\n') else ending) + book_row)


def apply(root, module_path=None):
    for filename, transform in {'game.py': game, 'uicharacter.py': character, 'uitooltip.py': tooltip}.items():
        edit(root / filename, transform)
    if module_path is None:
        module_path = Path(__file__).with_name('mt2009-sprintmastery.py')
        if not module_path.exists():
            module_path = Path(__file__).with_name('sprintmastery.py')
    (root / 'sprintmastery.py').write_bytes(module_path.read_bytes())


if __name__ == '__main__':
    apply(Path(sys.argv[1]))
    apply_locale(Path(sys.argv[2]))
