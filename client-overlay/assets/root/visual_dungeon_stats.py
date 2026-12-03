import app
import net

from anka_dungeon_stats_layout import DungeonStatWindow, PAGE_RANKING, RANK_DPS, RANK_FASTEST


class DungeonStats(DungeonStatWindow):
    request_at=None
    deadline=None
    dataset=None

    def SelectPage(self,page):
        self.request_at=None
        self.deadline=None
        self.dataset=None
        super().SelectPage(page)

    def Close(self):
        self.request_at=None
        self.deadline=None
        self.dataset=None
        super().Close()

    def RequestServerRank(self):
        self.request_at=None
        self.deadline=None
        self.dataset=None
        self.select_code=self.bossIdx*10+(2 if self.rankIdx==RANK_DPS else int(self.rankIdx!=RANK_FASTEST))
        self.dataset='dstat%d'%self.select_code
        self.request_at=app.GetTime()+0.5

    def Begin(self,kind):
        if kind==self.dataset:
            self.response=[]

    def Add(self,kind,name,level,value,job):
        if kind==self.dataset:
            self.response.append('%s|%s|%s|%s'%(bytes.fromhex(name).decode('utf-8','replace'),value,level,job))

    def End(self,kind):
        if kind==self.dataset:
            self.rankEmpty.SetText('Sıralamada kayıt yok.')
            self.OnRanking(self.bossIdx,self.rankIdx,self.raceIdx,'#'.join(self.response))
            self.deadline=None

    def OnUpdate(self):
        now=app.GetTime()
        if self.pageIdx==PAGE_RANKING and self.request_at is not None and now>=self.request_at:
            self.request_at=None
            self.deadline=now+7
            net.SendChatPacket('/classic dstat %d %d'%(self.select_code,self.raceIdx))
        if self.deadline is not None and now>=self.deadline:
            self.deadline=None
            self.rankEmpty.SetText('Sıralama verisi alınamadı.')
            if self.pageIdx==PAGE_RANKING:
                self.rankEmpty.Show()
