# -*- coding: utf-8 -*-
"""议事厅：节日日历、活动玩法与当前洞府状态。"""
from meta_update import SCHEMA as DATA_SCHEMA

from .build import build
from .scan import enrich, meta, post, prepare, scan, summary

KEY, LABEL = "hall", "议事厅"
KEY, LABEL_EN = "hall", "Council Hall"
ORDER, SELECT, SCHEMA = 97, "latest", 2  # 模块自有缓存版本，改数据结构时只递增这里
SNAPSHOT = "hall_meta.json"
TABLES = frozenset({
    "tbhometopic", "tbhomefestline", "tbconstants", "tbstrconfig", "tbgametimemonth",
    "tbnpcbasecfg", "tbspace", "tbhomebuilding",
})


def builtin_ok(data):
    return (isinstance(data, dict) and isinstance(data.get("topics"), list)
            and isinstance(data.get("month_days"), list))


def empty():
    return {"schema": DATA_SCHEMA, "topics": [], "month_days": [], "default_days": 0,
            "npcs": {}, "hall_building": None}
