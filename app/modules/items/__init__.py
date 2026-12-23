# -*- coding: utf-8 -*-
"""NPC 物品。"""
from meta_update import SCHEMA as DATA_SCHEMA

from .build import build
from .scan import enrich, meta, post, prepare, scan, summary

KEY, LABEL = "items", "NPC物品"
KEY, LABEL_EN = "items", "NPC Items"
ORDER, SELECT, SCHEMA = 60, "latest", 36  # 模块自有缓存版本，改数据结构时只递增这里
SNAPSHOT = "items_meta.json"
TABLES = frozenset({
    "tbnpcbasecfg", "tbspace", "tbcultivaterealm", "tbitem", "tbsteal", "tbitemtype",
    "tbnpcbagrule", "tbnpcitemdemandholdtemplate", "tbnpcintimacy",
    "tbnpcinteractaffinitycostrule", "tbinteractaction", "tbcultivatelayer",
    "tbcultivatephase", "tbgametimemonth", "tbtalentpathnode", "tbexploreleveloutgameeffect",
    "tbelement", "tbalchemymaterial", "tbpillherb", "tbalchemyprototype",
    "tbskill", "tbpassiveskill", "tbattribute", "tbconditionexpr",
    # 常量分片由共享层按 tbconstants / tbconstants.* 原名全量保留，无需逐个登记；
    # 只声明主表，避免游戏未来增减分片时触发「缺少配置表」。
    "tbconstants", "tbrewarddrop", "tbsourceroute", "tbsignatureartifact", "tbmappoi", "tbpillrecipe",
    "tbauctionvenue", "tbauctionitempool", "tbtournamentreward", "tbworldbossrewardtier",
    "tbworldbossdungeon", "tbsceneexploration", "tbmonster", "tbmonsterteam",
    "tbrandomeventending", "tbquest", "tbquesttype", "tbgameactionflow", "tbspecialbattle",
})


def builtin_ok(data):
    return isinstance(data, dict) and isinstance(data.get("items"), dict)


def empty():
    return {"schema": DATA_SCHEMA, "items": {}, "npcs": {}, "spaces": {},
            "realms": {"0": "凡人"}, "gift_pools": {}, "gift_bucket_limits": [],
            "gift_cycle_days": 0, "gift_total_count": 0, "gift_per_npc_count": 0}
