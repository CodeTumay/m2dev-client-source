import chr
import textTail
import ui
import wndMgr


CODES=('tr','en','de','fr','es','it','pl','pt','br','ru','ro','nl','cz','dk','gr','hu','ae')
PATH='d:/ymir work/ui/intro/login/server_flag_%s.sub'
FLAG_WIDTH = 14
FLAG_HEIGHT = 9


class PlayerFlags:
    def __init__(self, parent):
        self.parent=parent
        self.flags={}

    def Set(self, vid, language):
        if language not in CODES:
            return
        vid=int(vid)
        current=self.flags.get(vid)
        if current and current[0]==language:
            return
        if current:
            current[1].Hide()
        image=ui.ExpandedImageBox()
        image.SetParent(self.parent)
        image.AddFlag('not_pick')
        image.LoadImage(PATH % language)
        image.SetScale(float(FLAG_WIDTH)/max(1,image.GetWidth()),float(FLAG_HEIGHT)/max(1,image.GetHeight()))
        image.Hide()
        self.flags[vid]=(language,image)

    def Update(self):
        width,height=wndMgr.GetScreenWidth(),wndMgr.GetScreenHeight()
        name_line_position = getattr(textTail, "GetNameLinePosition", None)
        expired=[]
        for vid,(_,image) in self.flags.items():
            if not chr.HasInstance(vid):
                image.Hide()
                expired.append(vid)
                continue
            position = name_line_position(vid) if name_line_position else None
            if position is None:
                image.Hide()
                continue
            left, baseline = position
            if not 0 < left < width or not 0 < baseline < height:
                image.Hide()
                continue
            image.SetPosition(int(left) - FLAG_WIDTH, int(baseline) - FLAG_HEIGHT)
            image.Show()
        for vid in expired:
            self.flags.pop(vid,None)

    def Clear(self):
        for _,image in self.flags.values():
            image.Hide()
        self.flags.clear()
