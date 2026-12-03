import chat

from classic_suite_ui import NOTICES, Window as Guide
from visual_original_dungeon import Dungeon
from visual_dungeon_stats import DungeonStats
from visual_original_rank import Ranking
from visual_original_whisper import Messenger
from visual_original_wiki import Wiki
from visual_original_options import Options
from visual_original_guild import GuildDirectory
from visual_original_bio import Biologist


class Window(Guide):
    def __init__(self,interface=None):
        super().__init__(interface)
        self.ranking=None
        self.dungeon_stats=None
        self.dungeon=None
        self.messenger=None
        self.original_wiki=None
        self.options=None
        self.guild_directory=None
        self.biologist=None
        self.response_kind=None

    def OpenGuide(self):
        super().OpenSection(0)

    def OpenSection(self,section=0):
        if section==0:
            if self.original_wiki is None:
                self.original_wiki=Wiki()
            self.Hide()
            self.original_wiki.Open()
        elif section==6:
            if self.messenger is None:
                self.messenger=Messenger(self.DefaultWhisper,self.OpenChatLog)
                self.messenger.sent=lambda name,line:self.RecordWhisper('out',name,line)
            self.Hide()
            self.messenger.Open(self.whispers)
        elif section==4:
            if self.options is None:
                self.options=Options(self)
            self.Hide()
            self.options.Open()
        elif section==3:
            if self.biologist is None:
                self.biologist=Biologist()
            self.Hide()
            self.biologist.Open()
        elif section==5:
            if self.guild_directory is None:
                self.guild_directory=GuildDirectory(self)
            self.Hide()
            self.guild_directory.Open()
        elif section==7:
            if self.ranking is None:
                self.ranking=Ranking()
            self.Hide()
            self.ranking.dungeon_map=None
            self.ranking.Open()
        elif section==1:
            if self.dungeon is None:
                self.dungeon=Dungeon(self.DungeonRank,self.DungeonWiki,self.DungeonMap)
            self.Hide()
            self.dungeon.Open()
        elif section==2 and self.interface and self.interface.wndInventory:
            self.Hide()
            inventory=self.interface.wndInventory
            inventory.Show()
            inventory.SetTop()
            if not inventory.originalManage.shown:
                inventory.originalManage.Toggle()
        else:
            super().OpenSection(section)

    def DungeonWiki(self,map_id):
        self.OpenSection(0)
        boss={66:1093,216:2597,208:2493,351:6091,352:6191}.get(map_id)
        if boss in self.original_wiki.Data().MOBS:
            self.original_wiki.SelectWiki('mobs',boss)

    def DungeonRank(self,map_id,page=0):
        if self.dungeon_stats is None:
            self.dungeon_stats=DungeonStats()
            self.dungeon_stats.game_interface=self.interface
        self.dungeon_stats.Open(map_id,page)

    def DungeonMap(self):
        if self.interface and self.interface.wndMiniMap:
            self.interface.wndMiniMap.ToggleAtlasWindow()

    def DefaultWhisper(self,name):
        if self.interface:
            self.interface.OpenWhisperDialogWithoutTarget() if name is None else self.interface.OpenWhisperDialog(name)

    def OpenChatLog(self):
        if self.interface:
            self.interface.ToggleChatLogWindow()

    def RecordWhisper(self,mode,name,line):
        super().RecordWhisper(mode,name,line)
        if self.messenger and self.messenger.IsShow():
            self.messenger.Load(self.whispers)

    def Close(self):
        super().Close()
        if self.ranking:
            self.ranking.Close()
        if self.dungeon:
            self.dungeon.Close()
        if self.dungeon_stats:
            self.dungeon_stats.Close()
        if self.original_wiki:
            self.original_wiki.Close()
        if self.messenger:
            self.messenger.Close()
        if self.options:
            self.options.Close()
        if self.guild_directory:
            self.guild_directory.Close()
        if self.biologist:
            self.biologist.Close()

    def ServerBegin(self,kind,page,total):
        self.response_kind=kind
        if kind=='dungeon' and self.dungeon:
            self.dungeon.Begin()
        elif self.dungeon_stats and kind.startswith('dstat'):
            self.dungeon_stats.Begin(kind)
        elif self.ranking and (kind in ('level','guild','dungeonrank') or kind.startswith('act')):
            self.ranking.Begin(kind)
        elif kind in ('guilds','applicants') and self.guild_directory:
            self.guild_directory.Begin(kind,page,total)
        elif kind=='bio' and self.biologist:
            self.biologist.Begin()
        else:
            super().ServerBegin(kind,page,total)

    def ServerRank(self,rank,name,primary,extra):
        if self.ranking:
            self.ranking.Add(self.response_kind,rank,name,primary,extra)
        else:
            super().ServerRank(rank,name,primary,extra)

    def ServerDungeonRankRow(self,name,level,value,job):
        if self.dungeon_stats and self.response_kind and self.response_kind.startswith('dstat'):
            self.dungeon_stats.Add(self.response_kind,name,level,value,job)

    def ServerDungeon(self,*row):
        if self.dungeon:
            self.dungeon.Add(*row)
        else:
            super().ServerDungeon(*row)

    def ServerGuild(self,*row):
        if self.guild_directory:
            if self.guild_directory.mode=='guilds':
                self.guild_directory.Add(*row)
        else:
            super().ServerGuild(*row)

    def ServerApplicant(self,*row):
        if self.guild_directory:
            if self.guild_directory.mode=='applicants':
                self.guild_directory.Add(*row)
        else:
            super().ServerApplicant(*row)

    def ServerBio(self,*row):
        if self.biologist:
            self.biologist.Add(*row)
        else:
            super().ServerBio(*row)

    def ServerEnd(self,kind):
        if kind=='dungeon' and self.dungeon:
            self.dungeon.End()
        elif self.dungeon_stats and kind.startswith('dstat'):
            self.dungeon_stats.End(kind)
        elif self.ranking and (kind in ('level','guild','dungeonrank') or kind.startswith('act')):
            self.ranking.End(kind)
        elif kind in ('guilds','applicants') and self.guild_directory:
            self.guild_directory.End(kind)
        elif kind=='bio' and self.biologist:
            self.biologist.End()
        else:
            super().ServerEnd(kind)

    def Notice(self,code):
        super().Notice(code)
        if self.dungeon and code.startswith('dungeon_'):
            labels={
                'dungeon_level':'Seviyen bu zindanın giriş koşulunu karşılamıyor.',
                'dungeon_ticket':'Gerekli giriş eşyası eksik.',
                'dungeon_wait':'Bekleme süresi henüz dolmadı.',
                'dungeon_check':'Seviye, bilet ve bekleme kontrolleri başarılı.',
                'dungeon_travel_busy':'Şu anda giriş noktasına gidemezsin.',
                'dungeon_gate':'Giriş görevlisiyle konuşarak devam et.',
                'dungeon_no_sale':'Bu zindan için satılık bilet yok.',
                'dungeon_ticket_bought':'Bilet envantere eklendi.',
                'dungeon_ticket_unavailable':'Bilet alınamadı. Yangını ve envanterini kontrol et.',
            }
            self.dungeon.status.SetText(labels.get(code,''))
        if code in ('sorted','merged','no_stacks','inventory_busy','inventory_space'):
            chat.AppendChat(chat.CHAT_TYPE_INFO,NOTICES[code])
        if self.guild_directory and self.guild_directory.IsShow() and code.startswith('guild_'):
            self.guild_directory.status.SetText(NOTICES.get(code,''))
