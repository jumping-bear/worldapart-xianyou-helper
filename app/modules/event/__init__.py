# -*- coding: utf-8 -*-
"""奇遇：结局、奖励与剧情树。"""
from meta_update import SCHEMA as DATA_SCHEMA

from .build import EVENT_GRADE_NAMES, build
from .scan import enrich, meta, post, prepare, scan, summary

KEY, LABEL = "event", "奇遇"
KEY, LABEL_EN = "event", "Encounters"
ORDER, SELECT, SCHEMA = 40, "latest", 60  # 模块自有缓存版本，数据结构或统计口径变化时递增
SNAPSHOT = "event_meta.json"
# rows.character 是全局角色摘要（页面顶栏/导航使用），由共享层按声明提取。
PROFILE = "character"
TABLES = frozenset({
    "tbrandomeventending", "tbrewarddrop", "tbquest", "tbitem", "tbitemtype",
    "tbspace", "tbcultivaterealm", "tbcultivatephase", "tbcultivatelayer",
    "tbrandomeventteleportentry",
    "tbspaceactiveevent", "tbinteractaction", "tbspaceinteractui", "tbdialogue",
    "tbgameactionflow", "tbinteractattribute", "tbconditionexpr", "tbpillherb",
    "tbpillrecipe", "tbalchemymaterial", "tbnpcitemdemandholdtemplate",
    "tbmemoriaentry", "tbnpcbasecfg", "tbinitialspacenpc", "tbsect", "tbconstants",
    "tbsignatureartifactrefine",
})


def builtin_ok(data):
    return isinstance(data, dict) and isinstance(data.get("events"), list)


def empty():
    return {"schema": DATA_SCHEMA, "events": [], "realms": {"0": "凡人"},
            "grades": EVENT_GRADE_NAMES, "stats": {"events": 0, "endings": 0}}
