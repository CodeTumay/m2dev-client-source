import ui
import wndMgr


ART='d:/ymir work/ui/game/taskbarnew/'


def attach(expanded,open_section,open_hunt):
    wiki=ui.MakeButton(expanded,36,0,'Vikipedi',ART,'wiki_1.tga','wiki_2.tga','wiki_3.tga')
    wiki.SetEvent(open_section,0)
    expanded.toggleButtonDict[8]=wiki
    hunting=ui.MakeButton(expanded,72,0,'Otomatik Av','d:/ymir work/ui/game/taskbar/','btn_eq_1.png','btn_eq_2.png','btn_eq_3.png')
    hunting.SetEvent(open_hunt)
    expanded.toggleButtonDict[9]=hunting
    biologist=ui.MakeButton(expanded,108,0,'Biyolog',ART,'taskbar_button_normal.sub','taskbar_button_hover.sub','taskbar_button_down.sub')
    biologist.SetEvent(open_section,3)
    expanded.toggleButtonDict[10]=biologist
    count=4
    position=wndMgr.GetScreenWidth()//2+33-36*(count//2)
    if not count%2:
        position+=18
    expanded.SetPosition(position,wndMgr.GetScreenHeight()-74)
    expanded.SetSize(count*36+1,37)
