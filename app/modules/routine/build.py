"""整理游戏历法、活动排期及委托索引。"""

from app.game_data.cultivation import layer_maps
from app.tablekit import _int, _plain, _rows
from meta_update import build_spaces

TABLES = frozenset({
    "tblimitedgameplayinteract", "tbtournament", "tbstage", "tbhometopic",
    "tbgametimemonth", "tbgametimeunit", "tbcultivatelayer", "tbcultivatephase",
    "tbcultivaterealm", "tbcommissionforce", "tbcommissionforcetaskrefresh",
    "tbcommissiontaskpool", "tbconstants", "tbconstants.housing", "tbconstants.ainpc",
    "tbspace",
})

CONSTANTS = (
    "HOME_FEST_DAYS",
    "COMMISSION_TASK_MAX_ACCEPTED_PER_FORCE",
    "AINPC_HAGGLE_CYCLE_DAYS", "AINPC_HAGGLE_CYCLE_TOTAL_COUNT",
    "AINPC_CHAT_REWARD_CYCLE_DAYS", "AINPC_CHAT_REWARD_CYCLE_TOTAL_COUNT",
)

# 助手提醒偏好。游戏自己的预告窗口仍使用配置里的 preview_days。
PREVIEW_ALERT_DAYS = 14
TOURNAMENT, AUCTION, WORLD_BOSS, ROGUELIKE = 1, 2, 3, 4
FESTIVAL = 1
TOWN, SECT = 1, 2


def _space_index(tables):
    """地点 id -> 名称/地区/路径/顶层地区 id，供存档当前场景定位用。"""
    raw = build_spaces(tables)
    out = {}
    for space_id, info in raw.items():
        root, cur, seen = space_id, space_id, set()
        while cur in raw and cur not in seen:
            seen.add(cur)
            root = cur
            cur = str(raw[cur].get("father_id") or "")
        path = [part for part in (info.get("path") or []) if part]
        out[str(space_id)] = {
            "name": info.get("name") or "未识别地点",
            "region": info.get("region") or (path[0] if path else ""),
            "path": path,
            "group": root,
        }
    return out


def build(tables):
    def rows(key):
        return _rows(tables.get(key))

    missing = TABLES - tables.keys()
    constants = {}
    for key in sorted(tables):
        if key == "tbconstants" or key.startswith("tbconstants."):
            for row in rows(key):
                if isinstance(row, dict):
                    constants.update({name: _int(row[name]) for name in CONSTANTS if name in row})

    realms = {str(row["id"]): _plain(row.get("realm_name")) for row in rows("tbcultivaterealm")}
    _, layer_realms, _ = layer_maps(tables, realms)

    # 阶段枚举中的 2 为 Roguelike，ValidateRoguelikeInstance 只接受该类型。
    rogue_stages = {row["id"] for row in rows("tbstage") if row.get("dungeon_type") == 2}
    schedule_fields = (
        "id", "gameplay_type", "gameplay_instance_id", "display_mutex_group_id",
        "display_mutex_priority", "cron_schedule", "preview_days", "duration_days",
        "schedule_revision", "open_condition", "quest_task_id", "cooldown_days",
    )
    activities = [
        {**{key: row.get(key) for key in schedule_fields},
         "name": _plain(row.get("name")),
         "action": _plain(row.get("active_desc")),
         "instance_valid": (row.get("gameplay_type") != ROGUELIKE
                            or row.get("gameplay_instance_id") in rogue_stages)}
        for row in rows("tblimitedgameplayinteract") if row.get("enabled")
    ]
    tournaments = {
        str(row["id"]): row.get("contest_group_id") or row["id"]
        for row in rows("tbtournament")
    }
    festivals = [
        {"id": str(row["id"]), "name": _plain(row.get("name")),
         "play_name": _plain(row.get("playName")), "month": _int(row.get("month")),
         "day": _int(row.get("day")), "days": _int(row.get("days"))}
        for row in rows("tbhometopic") if row.get("kind") == FESTIVAL
    ]

    forces = {row["force_id"] for row in rows("tbcommissionforcetaskrefresh") if row.get("enabled")}
    commission = {
        str(row["id"]): {"type": row["force_type"], "owner": row["parameter_id"], "pool": {}}
        for row in rows("tbcommissionforce") if row["id"] in forces
    }
    for row in rows("tbcommissiontaskpool"):
        force = commission.get(str(row.get("force_id")))
        if force is not None:
            force["pool"][str(row["id"])] = [row["quest_id"], row.get("sect_position_id") or []]

    return {
        "schema": 2,
        "month_days": {str(row["id"]): _int(row.get("dayCnt")) for row in rows("tbgametimemonth")},
        "unit_count": len(rows("tbgametimeunit")),
        "preview_alert_days": PREVIEW_ALERT_DAYS,
        "layer_realms": layer_realms, "realms": realms, "constants": constants,
        "activities": activities, "tournaments": tournaments, "festivals": festivals,
        "commission": commission, "spaces": _space_index(tables), "missing": len(missing),
    }
