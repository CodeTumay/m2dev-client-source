from pathlib import Path
import shutil
import sys

work=Path(__file__).resolve().parent


def edit(root,name,changes):
    path=root/name
    original=path.read_bytes()
    end=b'\r\n' if b'\r\n' in original else b'\n'
    data=original.replace(b'\r\n',b'\n')
    for before,after in changes:
        assert data.count(before)==1,(name,before,data.count(before))
        data=data.replace(before,after)
    path.write_bytes(data.replace(b'\n',end))


def make_icons(root):
    root.mkdir(parents=True,exist_ok=True)
    ready=work/'target-icons'
    for state,outline,fill,ink in (
        ('normal','#826d53','#342b22','#ebdcc2'),
        ('hover','#d2a66f','#514031','#fff2d7'),
        ('down','#a88055','#221b15','#e3c29a'),
    ):
        name='info-'+state+'.png'
        if (ready/name).is_file():
            shutil.copy2(ready/name,root)
            continue
        from PIL import Image, ImageDraw
        image=Image.new('RGBA',(19,19),(0,0,0,0))
        canvas=ImageDraw.Draw(image)
        canvas.rounded_rectangle((1,1,17,17),radius=6,fill=fill,outline=outline)
        canvas.line((6,6,7,5,11,5,12,6,12,8,10,10,9,10,9,11),fill=ink,width=1)
        canvas.rectangle((9,13,10,14),fill=ink)
        image.save(root/name)


def apply(root):
    make_icons(root/'icon/origins_target')
    shutil.copy2(work/'mt2009-50-target-panel.py',root/'originstargetpanel.py')
    edit(root,'uitarget.py',[
        (b'd:/ymir work/ui/public/small_thin_button_01.sub")\n\t\tself.originsInfo',b'icon/origins_target/info-normal.png")\n\t\tself.originsInfo'),
        (b'd:/ymir work/ui/public/small_thin_button_02.sub")\n\t\tself.originsInfo',b'icon/origins_target/info-hover.png")\n\t\tself.originsInfo'),
        (b'd:/ymir work/ui/public/small_thin_button_03.sub")\n\t\tself.originsInfo',b'icon/origins_target/info-down.png")\n\t\tself.originsInfo'),
        (b'\t\tself.originsInfo.SetText("?")\n',b''),
    ])
    edit(root,'game.py',[
        (b'import uiTarget\n',b'import uiTarget\nimport originstargetpanel\n'),
        (b'\t\tself.targetBoard = uiTarget.TargetBoard()\n',b'\t\tself.targetBoard = uiTarget.TargetBoard()\n\t\tself.targetInfoPanel = originstargetpanel.TargetInspect(self.targetBoard)\n'),
        (b'\t\t\tself.targetBoard.Destroy()',b'\t\t\tself.targetInfoPanel.Close()\n\t\t\tself.targetInfoPanel = None\n\t\t\tself.targetBoard.Destroy()'),
        (b'\t\t\tinfo = self.interface.originsWiki',b'\t\t\tinfo = self.targetInfoPanel'),
        (b'\t\t\t\tinfo.OpenMob(vnum, vid)',b'\t\t\t\tinfo.Open(vid, vnum)'),
        (br'''		if self.interface and getattr(self.interface, 'originsWiki', None):
			self.interface.originsWiki.RefreshTarget(self.targetBoard.GetTargetVID(), net.SendChatPacket)''',br'''		if getattr(self, 'targetInfoPanel', None):
			self.targetInfoPanel.RefreshTarget(self.targetBoard.GetTargetVID())'''),
        (b'\t\tserverCommandList["OriginsTargetDamage"] = self.OriginsTargetDamage',br'''		serverCommandList["OriginsTargetDamage"] = self.OriginsTargetDamage
		serverCommandList["OriginsTargetHealth"] = self.OriginsTargetHealth
		serverCommandList["OriginsTraceBegin"] = self.OriginsTraceBegin
		serverCommandList["OriginsTraceRow"] = self.OriginsTraceRow
		serverCommandList["OriginsTraceEnd"] = self.OriginsTraceEnd'''),
        (b'self.interface.originsWiki.TargetStats(*fields)',b'self.targetInfoPanel.TargetStats(*fields)'),
        (b'self.interface.originsWiki.TargetDamage(*fields)',b'self.targetInfoPanel.TargetDamage(*fields)'),
        (b'self.interface.originsWiki.BeginLiveDrops(vid)',b'self.targetInfoPanel.BeginLiveDrops(vid)'),
        (b'self.interface.originsWiki.AddLiveDrop(vid, vnum, count, probability, source)',b'self.targetInfoPanel.AddLiveDrop(vid, vnum, count, probability, source)'),
        (b'self.interface.originsWiki.EndLiveDrops(vid, count)',b'self.targetInfoPanel.EndLiveDrops(vid, count)'),
        (b'\tdef OriginsCountryChoice(self, choice):',br'''	def OriginsTargetHealth(self, vid, hp, maximum):
		if self.targetInfoPanel:
			self.targetInfoPanel.Health(vid, hp, maximum)

	def OriginsTraceBegin(self, vid):
		if self.targetInfoPanel:
			self.targetInfoPanel.BeginTrace(vid)

	def OriginsTraceRow(self, vid, key, before, after):
		if self.targetInfoPanel:
			self.targetInfoPanel.AddTrace(vid, key, before, after)

	def OriginsTraceEnd(self, vid, amount):
		if self.targetInfoPanel:
			self.targetInfoPanel.EndTrace(vid, amount)

	def OriginsCountryChoice(self, choice):'''),
    ])

if __name__=='__main__':
    apply(Path(sys.argv[1]))
