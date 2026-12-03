import app
import ui
import net
import anka_rank_text
from anka_ranking_layout import RankingWindow, ROW_COUNT, PAGE_GUILD, PAGE_PLAYER, FormatValue
from classic_suite_ui import DUNGEONS, time_text

TRACKED=(2,3,4,5,7,8,9,10,11,12,13,14,15,16,27,28,29,30,31,32,33,34,35,40,41,42,43)


class Ranking(RankingWindow):
    def __init__(self):
        super().__init__()
        self.dataset = None
        self.row_index = 0
        self.request_time = None
        self.deadline = None
        self.dungeon_map=None
        self.dungeon_sort=0
        self.command=None
        self.weekly_reset=None

    def OpenDungeon(self,map_id):
        if self.IsShow():
            self.Close()
        self.dungeon_map=map_id
        self.dungeon_sort=0
        self.Open()
        self.SetPage(PAGE_PLAYER)
        self.SetTitleName(DUNGEONS[map_id]+' · Zindan Sıralaması')

    def SetFilter(self,index,request=True):
        super().SetFilter(index,request)

    def RequestLoadRank(self):
        if self.category <= 0:
            return
        supported = {(PAGE_PLAYER, 1): 'level', (PAGE_PLAYER, 7): 'dungeonrank',
                     (PAGE_GUILD, 1): 'guild'}
        self.dataset = supported.get((self.page, self.category))
        self.command=None
        if self.dungeon_map:
            self.dungeon_sort=int(self.category==7)
            selector=self.dungeon_map*10+self.dungeon_sort
            self.dataset='dstat%d'%selector
            self.command='dstat %d %d'%(selector,self.filter)
        elif self.category in TRACKED and (self.category!=7 or self.dataset is None):
            selector=self.page*100+self.category
            self.dataset='act%d'%selector
            self.command='activity %d %d'%(selector,self.filter)
        elif self.dataset:
            self.command='%s 1 %d'%(self.dataset,self.filter)
        self.ClearActualRank()
        self.SetLoadingStatus(False)
        self.deadline = None
        self.weekly_reset=None
        self.request_time = None
        if self.dataset is None:
            self.timeText.SetText('Bu etkinlik sunucuda ölçülmüyor')
            return
        self.timeText.SetText(('Tamamlama' if self.dungeon_sort else 'En iyi süre') if self.dungeon_map else 'Genel sıralama')
        self.request_time = app.GetTime() + 0.5

    def Begin(self, kind):
        if kind == self.dataset:
            self.ClearActualRank()
            self.row_index = 0

    def Add(self, kind, rank, name, primary, extra):
        if kind != self.dataset or self.row_index >= ROW_COUNT:
            return
        row = self.rows[self.row_index]
        level, value = (primary, extra) if kind=='level' or kind.startswith(('act','dstat')) else ('', primary)
        display=time_text(int(value)) if kind.startswith('dstat') and not self.dungeon_sort else FormatValue(self.category,int(value))
        self._RankingWindow__SetRow(row, rank, bytes.fromhex(name).decode('utf-8', 'replace'),
                                   level, 0, display)
        self.row_index += 1

    def End(self, kind):
        if kind == self.dataset:
            self.SetLoadingStatus(False)
            self.deadline = None

    def SetWeeklyReset(self,kind,seconds):
        if kind==self.dataset:
            self.weekly_reset=app.GetTime()+max(0,int(seconds))

    def OnUpdate(self):
        now = app.GetTime()
        if self.weekly_reset is not None:
            left=max(0,int(self.weekly_reset-now))
            self.timeText.SetText(anka_rank_text.GLOBAL_RANK_RESET%(left//86400,left%86400//3600,left%3600//60))
        if self.request_time is not None and now >= self.request_time:
            self.request_time = None
            self.deadline = now + 7
            self.SetLoadingStatus(True)
            net.SendChatPacket('/classic '+self.command)
        if self.deadline is not None and now >= self.deadline:
            self.deadline = None
            self.SetLoadingStatus(False)
            self.timeText.SetText('Veri alınamadı')

    def Close(self):
        self.request_time = None
        super().Close()
