import chr
import textTail
import ui
import wndMgr


CODES=('tr','en','de','fr','es','it','pl','pt','br','ru','ro','nl','cz','dk','gr','hu','ae')
PATH='d:/ymir work/ui/intro/login/server_flag_%s.sub'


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
        image.SetScale(14.0/max(1,image.GetWidth()),9.0/max(1,image.GetHeight()))
        image.Hide()
        self.flags[vid]=(language,image)

    def Update(self):
        width,height=wndMgr.GetScreenWidth(),wndMgr.GetScreenHeight()
        expired=[]
        for vid,(_,image) in self.flags.items():
            if not chr.HasInstance(vid):
                image.Hide()
                expired.append(vid)
                continue
            x,y,z=textTail.GetPosition(vid)
            if not 0<x<width or not 0<y<height:
                image.Hide()
                continue
            label=chr.GetNameByVID(vid)
            image.SetPosition(int(x)-min(75,len(label)*3)-17,int(y)-9)
            image.Show()
        for vid in expired:
            self.flags.pop(vid,None)

    def Clear(self):
        for _,image in self.flags.values():
            image.Hide()
        self.flags.clear()
