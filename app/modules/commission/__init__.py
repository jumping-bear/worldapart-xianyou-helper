"""委托攻略，按配置组和入口聚合。"""
from .build import build
from .scan import scan, summary

KEY, LABEL, LABEL_EN = "commission", "委托攻略", "Commissions"
ORDER, SELECT, SCHEMA = 31, "latest", 1
SNAPSHOT = "commission_meta.json"
TABLES = frozenset({
    "tbquest", "tbquesttype", "tbcommissiontaskpool", "tbcommissionforcetaskrefresh",
    "tbspace", "tbrewarddrop", "tbitem", "tbnpcbasecfg", "tbgameactionflow",
})


def empty():
    return {"schema": SCHEMA, "tasks": [], "pools": {}}


def builtin_ok(data):
    return isinstance(data, dict) and bool(data.get("tasks")) and isinstance(data.get("pools"), dict)
