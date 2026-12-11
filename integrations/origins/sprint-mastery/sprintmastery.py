import player
import skill

from originsautohunt import words


BOOK_VNUM = 72351
MAX_RANK = 10


def get_rank():
    slot = player.GetSkillSlotIndex(skill.SKILL_SPRINT)
    if slot < 0 or player.GetSkillIndex(slot) != skill.SKILL_SPRINT:
        return 0
    return min(MAX_RANK, max(0, player.GetSkillLevel(slot)))


def rank_message(rank):
    return words(b"Ko\xfeu Ustal\xfd\xf0\xfd %d/10. Ko\xfeu dayan\xfdkl\xfdl\xfdk t\xfcketimi %%%d azald\xfd.",
                "Sprint Mastery %d/10. Sprint stamina consumption reduced by %d%%.") % (rank, 8 * rank)


def append_rank(tooltip, rank, title, color):
    tooltip.AppendSpace(5)
    tooltip.AppendTextLine(title % (rank, MAX_RANK), color)
    tooltip.AppendTextLine(words(b"Ko\xfeu dayan\xfdkl\xfdl\xfdk t\xfcketimi: -%%%d", "Sprint stamina use: -%d%%") % (8 * rank), color)
    whole, half = divmod(rank, 2)
    tooltip.AppendTextLine(words(b"Toplam hareket h\xfdz\xfd: +%%%d,%d", "Total movement speed: +%d.%d%%")
                           % (whole, half * 5), color)


def append_ranks(tooltip):
    rank = get_rank()
    append_rank(tooltip, rank, words(b"Mevcut kademe %d/%d", "Current rank %d/%d"), tooltip.NORMAL_COLOR)
    if rank < MAX_RANK:
        append_rank(tooltip, rank + 1, words(b"Sonraki kademe %d/%d", "Next rank %d/%d"), tooltip.POSITIVE_COLOR)
    else:
        tooltip.AppendSpace(5)
        tooltip.AppendTextLine(words(b"En y\xfcksek kademeye ula\xfet\xfdn.", "Maximum rank reached."), tooltip.POSITIVE_COLOR)


def show_skill(tooltip):
    tooltip.ClearToolTip()
    tooltip.SetTitle(words(b"Ko\xfeu Ustal\xfd\xf0\xfd", "Sprint Mastery"))
    tooltip.AppendTextLine(words(b"Sol Shift: Ko\xfeuyu a\xe7 veya kapat.", "Left Shift: Toggle sprint."))
    tooltip.AppendDescription(words(b"Ko\xfeu dayan\xfdkl\xfdl\xfdk harcar. Ko\xfeu Ustal\xfd\xf0\xfd Kitab\xfd ile geli\xfetirilir.",
                                    "Sprinting uses stamina. Read a Sprint Mastery Book to improve this skill."), 30)
    append_ranks(tooltip)
    tooltip.ShowToolTip()
