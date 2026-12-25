# -*- coding: utf-8 -*-
"""场景收集：普通子场景房间探索摆件（一次性）与灵材采集点（冷却循环）。"""
from meta_update import SCHEMA as DATA_SCHEMA

from .build import build
from .scan import scan, summary

KEY, LABEL = "scene_collect", "场景收集"
KEY, LABEL_EN = "scene_collect", "Scene Collect"
ORDER, SELECT, SCHEMA = 36, "latest", 5  # 模块自有缓存版本，改数据结构时只递增这里
SNAPSHOT = "scene_collect_meta.json"
TABLES = frozenset({
    "tbspace", "tbspaceinteractarea", "tbsceneexploration", "tbsceneharvest",
    "tbrewarddrop", "tbitem", "tbgametimemonth", "tbgametimeunit",
    "tbnpctalent", "tbexploreleveloutgameeffect",
    "tbcultivaterealm", "tbcultivatephase", "tbcultivatelayer",
})


def builtin_ok(data):
    return (isinstance(data, dict) and isinstance(data.get("explorations"), dict)
            and isinstance(data.get("harvest_rooms"), dict)
            and isinstance(data.get("drops"), dict))


def empty():
    return {
        "schema": DATA_SCHEMA, "explorations": {}, "harvest_rooms": {},
        "spaces": {}, "space_names": {}, "drops": {}, "item_names": {},
        "month_days": [30] * 12, "unit_names": [], "free_harvest_talents": [],
        "realm_names": {}, "layer_realms": {}, "space_groups": {},
    }
