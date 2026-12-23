# -*- coding: utf-8 -*-
"""灵宠：结契指引、培养与被动二选一、随行、御兽道途与灵宠派遣。"""
from .build import build
from .scan import builtin_ok, empty, scan, summary

KEY, LABEL = "pet", "灵宠"
LABEL_EN = "Spirit Pets"
# 页签顺序：宗门(94) 之后、声望(96) 之前。灵宠是当前持有与养成状态，按最新存档。
ORDER, SELECT, SCHEMA = 95, "latest", 4
SNAPSHOT = "pet_meta.json"

# resolve_table 对 tbconstants.* / tbstrconfig.* 保留完整分片名，_extract_tables 会提取全部分片，
# 这里只声明主表与稳定核心表做缺表校验，不逐个写死分片名（避免分片增删导致误报「缺少配置表」）。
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
    "tbconstants", "tbstrconfig.battlepet",
})
