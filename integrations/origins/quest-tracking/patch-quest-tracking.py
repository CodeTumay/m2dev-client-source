from pathlib import Path
import re
import shutil
import sys


folder = Path(__file__).resolve().parent


def edit(path, change):
    raw = path.read_bytes()
    source = raw.decode("latin1").replace("\r\n", "\n")
    output = change(source)
    assert output != source, path
    path.write_bytes(output.replace("\n", "\r\n" if b"\r\n" in raw else "\n").encode("latin1"))


def once(source, old, new):
    assert source.count(old) == 1, old
    return source.replace(old, new)


def native(source):
    interface = source / "UserInterface"
    header = folder.parents[2] / "src/UserInterface/QuestMobMarkers.inc"
    if header.resolve() != (interface / header.name).resolve():
        shutil.copyfile(header, interface / header.name)
    def update(text):
        text = once(text, '#include "PythonCharacterManager.h"\n',
                    '#include "PythonCharacterManager.h"\n#include "PythonApplication.h"\n#include "QuestMobMarkers.inc"\n')
        start = text.index('\t\t{ "GetProjectPosition"')
        return text[:start] + (
            '\t\t{ "GetQuestMobMarkers", chrGetQuestMobMarkers, METH_VARARGS },\n'
            '\t\t{ "GetQuestWalkTargets", chrGetQuestWalkTargets, METH_VARARGS },\n'
        ) + text[start:]
    edit(interface / "PythonCharacterModule.cpp", update)


def generate_catalog(lua, destination, translations):
    def lua_text(raw):
        return re.sub(r"\\(\d{1,3})", lambda match: chr(int(match.group(1))), raw)

    body = lua.read_text(encoding="latin1").split("HUNTING_QUEST_DATA = {", 1)[1]
    entry = re.compile(r"^\s*\{reqLvl\s*=\s*(\d+),\s*mobData\s*=\s*\{(\{[^\n]+?)\}\s*,\s*gold=")
    lines = []
    for row in body.splitlines():
        match = entry.match(row)
        if not match:
            continue
        level = int(match.group(1))
        options = re.findall(r"\{(\d+),\s*(\d+)\}", match.group(2))
        assert options, row
        lines.extend("    (%d, %s): %s,\n" % (level, race, count) for race, count in options)
    assert len(lines) >= 100 and len(set(lines)) == len(lines), len(lines)
    scripts = translations.read_text(encoding="latin1")
    quest_root = lua.parents[2]
    main_sources = quest_root / "quest/story/mainstory"
    letter_keys = {
        key for path in main_sources.glob("*.quest")
        for key in re.findall(r'\bsend_letter\s*\(\s*(gameforge\.main_quest_\w+\.\w+)',
                              path.read_text(encoding="latin1"))
    }
    titles = set()
    for line in scripts.splitlines():
        match = re.match(r'^\s*(?:\["(gameforge\.main_quest_\w+\.\w+)"\]|(gameforge\.main_quest_\w+\.\w+))\s*=\s*"([^"]+)"', line)
        if match:
            key = match.group(1) or match.group(2)
            if key in letter_keys or key.endswith("_sendLetter"):
                titles.add(ascii(lua_text(match.group(3))))
    assert len(titles) > 100, len(titles)
    books = (quest_root / "libs/quest_book/quest_book_data.lua").read_text(encoding="latin1")
    book_translations = (quest_root / "libs/translate/translate.lua").read_text(encoding="latin1")
    objectives = {}
    for key, targets in re.findall(r'title_key\s*=\s*"(\w+)"[^}]*?mobs\s*=\s*\{([\d,\s]+)\}', books):
        values = tuple(map(int, re.findall(r"\d+", targets)))
        for title in re.findall(r'^\s*translate\.quest_book\.' + key + r'\s*=\s*"([^"]+)"', book_translations, re.M):
            objectives.setdefault(lua_text(title), set()).add(values)
    book_titles = []
    for title, matches in sorted(objectives.items()):
        if len(matches) == 1:
            values, = matches
            if len(values) == 2:
                book_titles.append("    %s: %r,\n" % (ascii(title), values))
    assert len(book_titles) >= 20, len(book_titles)
    destination.write_text("# Generated from Golden Age hunting_data.lua and translate.lua.\nHUNT_TOTALS = {\n" +
                           "".join(lines) + "}\n\nMAIN_TITLES = (\n" +
                           "".join("    " + title + ",\n" for title in sorted(titles)) +
                           ")\n\nBOOK_OBJECTIVES = {\n" + "".join(book_titles) +
                           "}\n\nBOOK_TITLES = {\n" +
                           "".join("    " + ascii(title) + ",\n" for title in sorted(objectives)) + "}\n",
                           encoding="ascii")


def compact(root):
    def interface(text):
        text = once(text, "import quest_titles\n", "import quest_titles\nimport questtracking\n")
        marker = "\t\tself.questButtonList = []\n\t\tself.whisperButtonList = []\n"
        start = text.index(marker)
        text = text[:start] + text[start:].replace(marker, marker + (
            "\t\tself.compactQuests = None\n\t\tself.compactQuestsAllowed = True\n"
        ), 1)
        text = once(text, "\t\tself.wndChatLog.Destroy()\n\t\tfor btn in self.questButtonList:",
                    "\t\tself.wndChatLog.Destroy()\n\t\tif self.compactQuests:\n"
                    "\t\t\tself.compactQuests.clear()\n\t\t\tself.compactQuests = None\n"
                    "\t\tfor btn in self.questButtonList:")
        text = once(text, "\tdef RefreshQuest(self):\n\t\tself.wndCharacter.RefreshQuest()\n",
                    "\tdef RefreshQuest(self):\n\t\tself.wndCharacter.RefreshQuest()\n"
                    "\t\tself.__ArrangeQuestButton()\n")
        start = text.index("\tdef __ArrangeQuestButton(self):")
        end = text.index("\tdef __StartQuest(", start)
        text = text[:start] + (
            "\tdef __ArrangeQuestButton(self):\n"
            "\t\tfor button in self.questButtonList:\n"
            "\t\t\tbutton.Hide()\n"
            "\t\tif not self.compactQuestsAllowed or IsQBHide:\n"
            "\t\t\tif self.compactQuests:\n"
            "\t\t\t\tself.compactQuests.Hide()\n"
            "\t\t\treturn\n"
            "\t\tif not self.compactQuests:\n"
            "\t\t\tself.compactQuests = questtracking.Compact(self.OpenCharacterWindowQuestPage, self.__StartQuest, self.wndCharacter)\n"
            "\t\tself.compactQuests.update_letters(self.questButtonList)\n"
            "\t\tif self.compactQuests.rows:\n"
            "\t\t\tself.compactQuests.base_x = 130 if self.wndParty and self.wndParty.IsShow() else 20\n"
            "\t\t\tself.compactQuests.align()\n"
            "\t\t\tself.compactQuests.Show()\n"
            "\t\telse:\n"
            "\t\t\tself.compactQuests.Hide()\n\n"
        ) + text[end:]
        start = text.index("\tdef HideAllQuestButton(self):")
        end = text.index("\t####", start)
        return text[:start] + (
            "\tdef HideAllQuestButton(self):\n"
            "\t\tself.compactQuestsAllowed = False\n"
            "\t\tself.__ArrangeQuestButton()\n\n"
            "\tdef ShowAllQuestButton(self):\n"
            "\t\tself.compactQuestsAllowed = True\n"
            "\t\tself.__ArrangeQuestButton()\n"
        ) + text[end:]
    edit(root / "interfacemodule.py", interface)


def journal_notifications(root):
    def interface(text):
        text = once(text, "\tdef RefreshQuest(self):\n\t\tself.wndCharacter.RefreshQuest()\n\t\tself.__ArrangeQuestButton()\n",
                    "\tdef RefreshQuest(self):\n\t\tself.__ArrangeQuestButton()\n")
        text = once(text, "\tdef __ArrangeQuestButton(self):\n\t\tfor button in self.questButtonList:",
                    "\tdef __ArrangeQuestButton(self):\n"
                    "\t\tquesttracking.set_notifications(self.questButtonList)\n"
                    "\t\tif self.wndCharacter:\n\t\t\tself.wndCharacter.RefreshQuest()\n"
                    "\t\tfor button in self.questButtonList:")
        old_ctor = "\t\t\tself.compactQuests = questtracking.Compact(self.OpenCharacterWindowQuestPage, self.__StartQuest)\n"
        if old_ctor in text:
            text = once(text, old_ctor, old_ctor.rstrip("\n").rstrip(")") + ", self.wndCharacter)\n")
            text = once(text, "\t\t\tx = 130 if self.wndParty and self.wndParty.IsShow() else 20\n"
                        "\t\t\tself.compactQuests.SetPosition(x, wndMgr.GetScreenHeight() * 170 // 600)\n",
                        "\t\t\tself.compactQuests.base_x = 130 if self.wndParty and self.wndParty.IsShow() else 20\n"
                        "\t\t\tself.compactQuests.align()\n")
        return once(text, "\t\tself.wndChatLog.Destroy()\n\t\tif self.compactQuests:\n",
                    "\t\tself.wndChatLog.Destroy()\n\t\tquesttracking.set_notifications([])\n"
                    "\t\tif self.compactQuests:\n")
    edit(root / "interfacemodule.py", interface)


def navigation(root):
    for name in ("questnavigation.py", "questnavigationdata.py"):
        shutil.copyfile(folder / name, root / name)

    def game(text):
        text = once(text, "import questtracking\n", "import questtracking\nimport questnavigation\n")
        text = once(text, "\t\tserverCommandList={\n", (
            "\t\tserverCommandList={\n"
            '\t\t\t"OriginsQuestStage": self.__OriginsQuestStage,\n'
            '\t\t\t"OriginsQuestTarget": self.__OriginsQuestTarget,\n'
            '\t\t\t"OriginsQuestTargetRemove": self.__OriginsQuestTargetRemove,\n'
        ))
        return once(text, "\tdef __ToggleOriginsHunt(self):\n", (
            "\tdef __OriginsQuestStage(self, questId, npcs, mobs):\n"
            "\t\tquestnavigation.register_stage(questId, npcs, mobs)\n\n"
            "\tdef __OriginsQuestTarget(self, questId, targetId, mapId, x, y):\n"
            "\t\tquestnavigation.register_position(questId, targetId, mapId, x, y)\n\n"
            "\tdef __OriginsQuestTargetRemove(self, targetId):\n"
            "\t\tquestnavigation.remove_position(targetId)\n\n"
            "\tdef __ToggleOriginsHunt(self):\n"
        ))

    edit(root / "game.py", game)


def update_v84(root):
    journal_notifications(root)
    navigation(root)
    shutil.copyfile(folder / "questtracking.py", root / "questtracking.py")
    shutil.copyfile(folder.parent / "atlas-navigation/atlasnavigation.py", root / "atlasnavigation.py")


def pack(root, hunting_data=None):
    shutil.copyfile(folder / "questtracking.py", root / "questtracking.py")
    if hunting_data:
        generate_catalog(hunting_data, root / "questtrackingdata.py", hunting_data.parents[3] / "translate.lua")
    else:
        shutil.copyfile(folder / "questtrackingdata.py", root / "questtrackingdata.py")

    def character(text):
        text = once(text, "import quest\n", "import quest\nimport questtracking\n")
        start = text.index("\t\tself.questShowingStartIndex = 0", text.index("\t\tself.__SetEmotionSlot()"))
        end = text.index("\t\tself.__HideSprintOnboarding()", start)
        text = text[:start] + (
            '\t\tself.GetChild("Quest_Slot").Hide()\n'
            '\t\tself.GetChild("Quest_ScrollBar").Hide()\n'
            '\t\tself.questPage = questtracking.Page(self.pageDict["QUEST"])\n\n'
        ) + text[end:]
        text = once(text, "\t\tself.questSlot.SetSelectItemSlotEvent(ui.__mem_func__(self.__SelectQuest))\n", "")
        start = text.index("\t## Quest\n\tdef __SelectQuest")
        end = text.index("\tdef __GetStatMinusPoint", start)
        text = text[:start] + (
            "\tdef RefreshQuest(self):\n"
            "\t\tif self.isLoaded and self.questPage:\n"
            "\t\t\tself.questPage.refresh()\n\n"
        ) + text[end:]
        text = once(text, "\tdef OnUpdate(self):\n\t\tself.__UpdateQuestClock()\n",
                    "\tdef OnUpdate(self):\n\t\tif self.state == \"QUEST\" and self.questPage:\n"
                    "\t\t\tself.questPage.refresh_clock()\n")
        text = once(text, "\t\tself.pageDict[stateKey].Show()\n",
                    "\t\tself.pageDict[stateKey].Show()\n\t\tif stateKey == 'QUEST':\n\t\t\tself.RefreshQuest()\n")
        start = text.index("\tdef OnQuestScroll(")
        end = text.index("\tdef __HideSprintOnboarding", start)
        text = text[:start] + text[end:]
        start = text.index("\t\tself.questShowingStartIndex = 0")
        end = text.index("\n\n", start)
        return text[:start] + "\t\tself.questPage = None" + text[end:]

    def game(text):
        text = once(text, "import quest\n", "import quest\nimport questtracking\n")
        text = once(text, "\t\tself.__ServerCommand_Build()\n",
                    "\t\tself.__ServerCommand_Build()\n\t\tself.questMarkers = questtracking.WorldMarkers(self)\n")
        text = once(text, "\t\tquest.Clear()\n",
                    "\t\tquest.Clear()\n\t\tquesttracking.reset()\n\t\tself.questMarkers.hide()\n")
        text = once(text, "\t\tgrp.PopState()\n\t\tgrp.SetInterfaceRenderState()\n\n\t\ttextTail.Render()",
                    "\t\tquestMarkers = self.questMarkers.project()\n"
                    "\t\tgrp.PopState()\n\t\tgrp.SetInterfaceRenderState()\n\n\t\ttextTail.Render()")
        return once(text, "\t\ttextTail.HideAllTextTail()\n",
                    "\t\ttextTail.HideAllTextTail()\n\t\tself.questMarkers.draw(*questMarkers)\n")

    edit(root / "uicharacter.py", character)
    edit(root / "game.py", game)
    def window(text):
        start = text.index('"name" : "Quest_Page"')
        end = text.index('"children"', start)
        return text[:start] + once(text[start:end], '"width" : 282', '"width" : 250') + text[end:]
    edit(root / "uiscript/characterwindow.py", window)
    compact(root)
    journal_notifications(root)
    navigation(root)


if __name__ == "__main__":
    if sys.argv[1] == "native":
        native(Path(sys.argv[2]))
    elif sys.argv[1] == "update-v84":
        update_v84(Path(sys.argv[2]))
    else:
        pack(Path(sys.argv[2]), Path(sys.argv[3]) if len(sys.argv) > 3 else None)
