from classic_suite_ui import DUNGEONS, time_text


dungeonData={map_id:{'name':name,'listIndex':index} for index,(map_id,name) in enumerate(DUNGEONS.items())}
FormatTime=time_text
DUNGEON_STAT_TITLE='Zindan İstatistikleri'
DUNGEON_STAT_TAB_RANKING='Sıralama'
DUNGEON_STAT_TAB_MISSIONS='Görevler'
DUNGEON_STAT_RANK_COMPLETED='Tamamlama'
DUNGEON_STAT_RANK_FASTEST='En İyi Süre'
DUNGEON_STAT_RANK_DPS='Boss DPS'
DUNGEON_STAT_VALUE_COMPLETED='Tamamlama'
DUNGEON_STAT_VALUE_TIME='Süre'
DUNGEON_STAT_VALUE_DPS='DPS'
DUNGEON_STAT_RACE_0='Tüm Sınıflar'
DUNGEON_STAT_RACE_1='Savaşçı'
DUNGEON_STAT_RACE_2='Ninja'
DUNGEON_STAT_RACE_3='Sura'
DUNGEON_STAT_RACE_4='Şaman'
JOB_WOLFMAN='Lycan'
DUNGEON_STAT_COL_NAME='İsim'
DUNGEON_STAT_COL_LEVEL='Seviye'
DUNGEON_STAT_COL_RACE='Sınıf'
DUNGEON_STAT_RANK_EMPTY='Sıralamada kayıt yok.'
DUNGEON_STAT_MISSION_EMPTY='Bu zindan için ödüllü görev bulunmuyor.'
DUNGEON_STAT_SELECT_DUNGEON='Zindan Seç'
DUNGEON_STAT_MISSION_CLAIM='Ödülü Al'
DUNGEON_STAT_MISSION_TIME='%s içinde tamamla'
DUNGEON_STAT_MISSION_DPS='%s DPS değerine ulaş'
DUNGEON_STAT_MISSION_COMPLETED='%s kez tamamla'
DUNGEON_STAT_MISSION_PROGRESS='%s / %s'
DUNGEON_STAT_MISSION_RESULT_0='Görev ödülü envantere eklendi.'
DUNGEON_STAT_MISSION_RESULT_1='Görevin hedefi henüz tamamlanmadı.'
DUNGEON_STAT_MISSION_RESULT_2='Bu ödül daha önce alındı.'
DUNGEON_STAT_MISSION_RESULT_3='Ödülü almak için envanterinde yer aç ve diğer işlemlerini kapat.'
DUNGEON_STAT_MISSION_RESULT_4='Ödül işlenemedi.'


def NumberToDecimalString(value):
    return format(int(value),',d').replace(',','.')
