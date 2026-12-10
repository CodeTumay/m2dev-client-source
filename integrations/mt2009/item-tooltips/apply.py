"""Apply the item-tooltip fix to an unpacked MT2009 root pack."""

from pathlib import Path
import shutil
import sys


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise RuntimeError("Unexpected tooltip source near " + repr(old[:80]))
    return source.replace(old, new)


def patch(root, names_module):
    path = root / "uitooltip.py"
    raw = path.read_bytes()
    newline = b"\r\n" if b"\r\n" in raw else b"\n"
    source = raw.replace(b"\r\n", b"\n").decode("latin1")
    source = replace_once(source, "import item\n", "import item\nimport localeitemnames\n")
    source = replace_once(
        source,
        "\tdef ClearToolTip(self):\n\t\tself.toolTipHeight = 12\n",
        "\tdef ClearToolTip(self):\n\t\tfor child in getattr(self, \"childrenList\", ()):\n"
        "\t\t\tchild.Hide()\n\t\tself.toolTipHeight = 12\n",
    )
    start = source.index("\tdef __SetPolymorphItemTitle(")
    end = source.index("\tdef __IsAttr(", start)
    source = source[:start] + """\
\tdef __SetItemTitle(self, itemVnum, metinSlot, attrSlot):
\t\tname = localeitemnames.GetTitle(itemVnum) or localeitemnames.UnknownTitle(itemVnum)
\t\tif self.__IsPolymorphItem(itemVnum) and metinSlot:
\t\t\tmonsterName = nonplayer.GetMonsterName(metinSlot[0])
\t\t\tif localeInfo.IsVIETNAM():
\t\t\t\tname = name + " " + monsterName
\t\t\telse:
\t\t\t\tname = monsterName + " " + name
\t\t\tself.SetTitle(name)
\t\telif self.__IsAttr(attrSlot):
\t\t\tself.AppendTextLine(name, self.SPECIAL_TITLE_COLOR)
\t\telse:
\t\t\tself.SetTitle(name)

""" + source[end:]
    source = replace_once(
        source,
        "\tdef AddItemData_Offline(self, itemVnum, itemDesc, itemSummary, metinSlot, attrSlot):\n",
        "\tdef AddItemData_Offline(self, itemVnum, itemDesc, itemSummary, metinSlot, attrSlot):\n"
        "\t\tself.itemVnum = itemVnum\n"
        "\t\titem.SelectItem(itemVnum)\n",
    )
    source = replace_once(
        source,
        "\t\tself.itemVnum = itemVnum\n\t\titem.SelectItem(itemVnum)\n\t\titemType = item.GetItemType()\n"
        "\t\titemSubType = item.GetItemSubType()\n\n\n\t\tif 50026 == itemVnum:",
        "\t\tself.itemVnum = itemVnum\n"
        "\t\tname = localeitemnames.GetTitle(itemVnum)\n"
        "\t\tif not name:\n"
        "\t\t\tToolTip.AppendTextLine(self, localeitemnames.UnknownTitle(itemVnum), self.TITLE_COLOR)\n"
        "\t\t\tself.ShowToolTip()\n"
        "\t\t\treturn\n"
        "\t\titem.SelectItem(itemVnum)\n\t\titemType = item.GetItemType()\n"
        "\t\titemSubType = item.GetItemSubType()\n\n\t\tif 50026 == itemVnum:",
    )
    source = replace_once(
        source,
        "\t\t\tif 0 != metinSlot:\n\t\t\t\tname = item.GetItemName()\n\t\t\t\tif metinSlot[0] > 0:\n"
        "\t\t\t\t\tname += \" \"\n\t\t\t\t\tname += localeInfo.NumberToMoneyString(metinSlot[0])\n",
        "\t\t\tif metinSlot and metinSlot[0] > 0:\n"
        "\t\t\t\tname += \" \" + localeInfo.NumberToMoneyString(metinSlot[0])\n",
    )
    path.write_bytes(source.encode("latin1").replace(b"\n", newline))
    shutil.copyfile(names_module, root / "localeitemnames.py")


if __name__ == "__main__":
    source = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).with_name("localeitemnames.py")
    patch(Path(sys.argv[1]), source)
