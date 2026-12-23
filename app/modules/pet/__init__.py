# -*- coding: utf-8 -*-
"""灵宠：结契指引、培养与被动二选一、随行、御兽道途与灵宠派遣。"""
from .build import build
from .scan import builtin_ok, empty, scan, summary

KEY, LABEL = "pet", "灵宠"
LABEL_EN = "Spirit Pets"
# 页签顺序：宗门(94) 之后、声望(96) 之前。灵宠是当前持有与养成状态，按最新存档。
ORDER, SELECT, SCHEMA = 95, "latest", 3
SNAPSHOT = "pet_meta.json"

# 注意：tbconstants.* / tbstrconfig.* 必须写完整分片名。
# meta_update.resolve_table 对 _known_tables() 中的名字精确匹配优先，
# 显式声明完整分片名即可避免被折叠进主表 tbconstants / tbstrconfig，
# 无需修改 meta_update.py。
TABLES = frozenset({
    "tbpetbase", "tbpetstage", "tbpassiveskill",
    "tbitem", "tbitemtype", "tbsourceroute", "tbnpcbasecfg", "tbnpcrace",
    "tbspace", "tbelement", "tbinitialspacenpc",
    "tbtracktarget", "tbquest",
    "tbtalentpath", "tbtalentpathnode", "tbexploreleveloutgameeffect",
    "tbhomedispatch", "tbmemoriabondtype",
    "tbnpcinteractaffinitycostrule", "tbinteractaction",
    "tbnpcbagrule", "tbnpcitemdemandholdtemplate",
    "tbcultivatelayer", "tbcultivatephase", "tbmessagetip",
    "tbtournamentreward", "tbrewarddrop",
    "tbconstants", "tbconstants.pet", "tbconstants.feitai",
    "tbstrconfig.battlepet", "tbstrconfig.feitai",
    # 精确声明全部配置分片：meta_update.resolve_table 对 _known_tables() 精确匹配优先，
    # 避免未声明分片被折叠进主表 tbconstants / tbstrconfig 抢占主表 17 个基础常量
    # （如 SPIRIT_STONE_ITEM_ID / INITIAL_MAX_INTIMACY / NPC_DIALOGUE_ITEM_DEMAND_INTERACT_ACTION_ID）。
    "tbconstants.ainpc", "tbconstants.alchemy", "tbconstants.auction",
    "tbconstants.difficulty", "tbconstants.dragonascent", "tbconstants.guide",
    "tbconstants.housing", "tbconstants.memoria", "tbconstants.npccultivation",
    "tbconstants.parlor", "tbconstants.quickbattle", "tbconstants.randomevent",
    "tbconstants.roleinteract", "tbconstants.sect", "tbconstants.sectdisciple",
    "tbconstants.shooting", "tbconstants.spring", "tbconstants.story",
    "tbconstants.tournament", "tbconstants.version", "tbconstants.worldboss",
    "tbstrconfig.alchemy", "tbstrconfig.auction", "tbstrconfig.bagtrade",
    "tbstrconfig.difficulty", "tbstrconfig.dragonascent", "tbstrconfig.dungeon",
    "tbstrconfig.encounter", "tbstrconfig.gamblestone", "tbstrconfig.gongfainsight",
    "tbstrconfig.housing", "tbstrconfig.map", "tbstrconfig.memoria",
    "tbstrconfig.npccultivation", "tbstrconfig.npctalent", "tbstrconfig.oneclickwait",
    "tbstrconfig.parlor", "tbstrconfig.playerinfo", "tbstrconfig.quest",
    "tbstrconfig.randomevent", "tbstrconfig.roleinteract", "tbstrconfig.sect",
    "tbstrconfig.settings", "tbstrconfig.spring",
    "tbstrconfig.talent", "tbstrconfig.tournament", "tbstrconfig.ugc",
    "tbstrconfig.worldboss",
})
