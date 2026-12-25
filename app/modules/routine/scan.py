"""Read-only evaluation of current save windows."""

import hashlib
import operator
from collections import defaultdict

from app.tablekit import _int

from .build import (AUCTION, PREVIEW_ALERT_DAYS, ROGUELIKE, SECT, TOURNAMENT, TOWN,
                    WORLD_BOSS)
from app.game_data.calendar import Calendar, cron_window, next_month
from app.game_data.records import READY_TO_SUBMIT, TERMINAL_QUEST_STATES

COMPARISONS = {
    "<": operator.lt, "<=": operator.le, ">": operator.gt,
    ">=": operator.ge, "==": operator.eq, "!=": operator.ne,
}


def _dict(value):
    return value if isinstance(value, dict) else {}


def _key_map(value):
    return {str(key): item for key, item in value.items()} if isinstance(value, dict) else {}


def _alert_days(data):
    return _int(data.get("preview_alert_days")) or PREVIEW_ALERT_DAYS


def _condition(spec, realm, version, quests):
    """Return True, False, or None for an unsupported or unavailable expression."""
    def evaluate(node):
        if not isinstance(node, list) or len(node) != 2 or not isinstance(node[1], dict):
            return None
        kind, info = node
        if kind in ("int", "bool", "string"):
            return info.get("value")
        if kind == "variable":
            return info.get("name")
        if kind == "index":
            target = evaluate(info.get("target"))
            index = evaluate(info.get("index"))
            if (target, index) == ("玩家", "境界"):
                return realm
            if (target, index) == ("条件", "大版本"):
                return version
            return None
        if kind != "call":
            return None
        name = info.get("name")
        args = [evaluate(arg) for arg in info.get("arguments") or ()]
        if name == "任务进行中" and len(args) == 1 and type(args[0]) is int:
            if quests is not None:
                # GlobalExprTopLevel.QuestInProgress checks exactly state 1.
                return (_dict(quests.get(str(args[0]))).get("state") == 1)
        if len(args) == 2:
            if name in ("&&", "||"):
                decisive = name == "||"
                if any(value is decisive for value in args):
                    return decisive
                if all(value is not None for value in args):
                    return not decisive
            if name in COMPARISONS and all(type(value) is int for value in args):
                return COMPARISONS[name](*args)
        return None

    if not spec or (isinstance(spec, dict) and not spec.get("func")):
        return True
    if not isinstance(spec, dict):
        return None
    result = evaluate(spec["func"])
    return result if type(result) is bool else None


def _closed_requirement(spec, realms):
    # Only describe a direct realm gate. Complex alternatives keep the generic label.
    match _dict(spec).get("func"):
        case ["call", {"name": ">=" | "==", "arguments": [
            ["index", {"target": ["variable", {"name": "玩家"}],
                       "index": ["string", {"value": "境界"}]}],
            ["int", {"value": realm}],
        ]}]:
            return realms.get(str(realm)) or ""
    return ""


def _activities(obj, data, cal, now, player, quests, warnings):
    states = _key_map(obj.get("limitedGameplayStates"))
    component = _dict(player.get("tournament_component"))
    participation = _key_map(component.get("participation_by_group"))
    layer = _dict(player.get("combat")).get("cultivate_layer_id")
    layer_realms = _dict(data.get("layer_realms"))
    realm = layer_realms.get(str(layer))
    version = obj.get("contentVersion")
    tournaments = _dict(data.get("tournaments"))
    alert_days = _alert_days(data)
    groups = defaultdict(list)
    excluded = defaultdict(list)
    completed = []
    for entry in data.get("activities") or []:
        kind = entry["gameplay_type"]
        name = entry["name"] or "未识别活动"
        if not entry["instance_valid"]:
            warnings.add(f"「{name}」的入口待识别")
            continue
        if entry["quest_task_id"] or entry["cooldown_days"]:
            warnings.add(f"「{name}」的排期方式待识别")
            continue
        try:
            anchor, upcoming = cron_window(cal, entry["cron_schedule"], now)
        except (ValueError, TypeError):
            warnings.add(f"「{name}」的活动排期待识别")
            continue
        duration = _int(entry["duration_days"])
        if duration <= 0:
            warnings.add(f"「{name}」的活动时长待识别")
            continue

        allowed = _condition(entry["open_condition"], realm, version, quests)
        group_id = entry["display_mutex_group_id"]
        group = ("group", group_id) if group_id else ("activity", entry["id"])
        if allowed is None:
            warnings.add(f"「{name}」的准入条件待识别")
            continue
        if not allowed:
            if upcoming is not None:
                days = cal.days_between(now, upcoming)
                if days <= min(alert_days, _int(entry["preview_days"])):
                    need = _closed_requirement(entry["open_condition"], _dict(data.get("realms")))
                    excluded[group].append((days, _int(entry["display_mutex_priority"]), name, need))
            continue

        record = _dict(states.get(str(entry["id"])))
        current_revision = record.get("scheduleRevision") in (None, entry["schedule_revision"])
        contest_group = tournaments.get(str(entry["gameplay_instance_id"])) if kind == TOURNAMENT else None
        joined = _dict(participation.get(str(contest_group))).get("edition_key")
        if isinstance(joined, dict):
            joined = cal.time(joined)
        end = anchor + duration * cal.units if anchor is not None else None
        if end is not None and now < end:
            done = (kind in (TOURNAMENT, AUCTION, WORLD_BOSS) and current_revision
                    and cal.time(record.get("completedOpenTime")) == anchor)
            attended = kind == TOURNAMENT and joined is not None and joined == anchor
            if done or attended:
                completed.append({"name": name, "info": "本届已完成" if done else "本届已参赛"})
                continue
            status, days = "active", cal.days_between(now, end)
        elif upcoming is not None:
            days = cal.days_between(now, upcoming)
            if days > _int(entry["preview_days"]):
                continue
            status = "preview"
        else:
            continue

        action = entry["action"]
        if kind == WORLD_BOSS:
            action = "请到游戏内舆图确认当前场次和入口。"
        groups[group].append({
            "name": name, "status": status, "days": days, "end_in": days + duration, "id": entry["id"],
            "priority": _int(entry["display_mutex_priority"]),
            "info": action, "target": "auction" if kind == AUCTION else "",
            "needle": str(entry["gameplay_instance_id"]) if kind == AUCTION else "",
        })

    active, preview = [], []
    for candidates in groups.values():
        # 与 ApplyGroupFilterAndSort 一致先分进行中/预告（进行中不能被高优先级预告顶掉），
        # 同状态再按互斥优先级挑档、同级按配置编号升序。
        item = min(candidates, key=lambda row: (
            0 if row["status"] == "active" else 1, -row["priority"], row["id"]))
        result = {key: item[key] for key in ("name", "days", "info", "target", "needle")}
        if item["status"] == "active":
            active.append(result)
        elif item["days"] <= alert_days:
            result["info"] = ""
            result["end_in"] = item["end_in"]
            preview.append(result)
    for group, entries in excluded.items():
        if group not in groups:
            days, _, name, need = min(entries)
            item = {
                "name": name, "days": days,
                "info": "境界参考" if need else "当前未达准入条件",
                "locked": True,
            }
            if need:
                item["raw"] = need
            preview.append(item)
    active.sort(key=lambda item: item["days"])
    return active, preview, completed


def _festivals(player, data, cal, now, warnings):
    today = now // cal.units
    year = today // cal.year_days + 1
    fest = _dict(_dict(_dict(player.get("homestead")).get("topic")).get("fest"))
    done = {str(value) for value in (fest.get("done") or []) if value is not None} \
        if isinstance(fest.get("done"), (list, tuple, set)) else set()
    cur = _dict(fest.get("cur"))
    windows = []
    festivals = data.get("festivals") or []
    by_id = {row["id"]: row for row in festivals}
    default_days = _int(_dict(data.get("constants")).get("HOME_FEST_DAYS"))
    alert_days = _alert_days(data)
    for row in festivals:
        name = row["name"] or "未识别节日"
        days = row["days"] if row["days"] > 0 else default_days
        for candidate in range(max(1, year - 1), year + 2):
            start = cal.day(candidate, row["month"], row["day"])
            if not days or start is None:
                warnings.add(f"「{name}」的节日窗口待识别")
                break
            windows.append((start, start + days, candidate, row))

    # HallFestCalendar.At：起始日 <= today < 名义结束日的窗口中后开幕者胜出（同 start 取先枚举者）；
    # 短节结束后长节恢复生效，DaysLeft = max(0, Cur.End - Today) 按名义结束日不永久截断。
    running = max((w for w in windows if w[0] <= today < w[1]),
                  key=lambda window: window[0], default=None)
    active, preview, reminders, completed = [], [], [], []
    if running:
        start, end, edition, row = running
        # 此刻指引回答「还能做几天」：取名义结束前、today 之后最近的下一开幕日（接替即换页），
        # 避免短节结束长节恢复后仍拿已过去的旧 next_start 截出负天数。
        cutoff = min([end] + [w[0] for w in windows if today < w[0] < end])
        name = row["name"] or "未识别节日"
        item = {"name": name, "target": "hall", "days": max(0, cutoff - today), "info": "回议事厅"}
        if row["play_name"]:
            item["raw"] = row["play_name"]
        cur_topic = str(cur.get("topicId") or cur.get("TopicId") or cur.get("topic_id")
                        or cur.get("id") or "").split("@", 1)[0]
        cur_year = _int(cur.get("year"), None)
        if (f"{row['id']}@{edition}" in done
                or (cur_topic == row["id"] and cur.get("done") is True
                    and (cur_year is None or cur_year == edition))):
            completed.append({"name": name, "info": "本届已完成"})
        else:
            active.append(item)

    for start, end, _, row in windows:
        if 0 < start - today <= alert_days:
            item = {"name": row["name"] or "未识别节日", "days": start - today,
                    "end_in": max(0, end - today), "target": "hall", "info": ""}
            if row["play_name"]:
                item["raw"] = row["play_name"]
            preview.append(item)
    house = _dict(fest.get("house"))
    buff_days = _int(house.get("until")) - today
    multiplier = _int(house.get("mult"))
    if buff_days > 0 and multiplier > 0:
        topic = (by_id.get(str(house.get("topic")))
                 or by_id.get(str(house.get("topicId"))) or {})
        reminders.append({"name": "飞台派遣增益", "info": f"×{multiplier / 1000:g} · 剩 {buff_days} 天",
                          "target": "hall", "kind": "buff", "topic": topic.get("name", "")})
    kite = fest.get("pendingKiteWisdom")
    if kite is None:
        kite = fest.get("kiteWisdom")
    if any(_int(value) > 0 for value in _key_map(kite).values()):
        reminders.append({"name": "纸鸢悟性待结算", "info": "回议事厅查看", "target": "hall"})
    if fest.get("pendingRewards"):
        reminders.append({"name": "节日奖励待发放", "info": "回议事厅查看", "target": "hall"})
    return active, preview, reminders, completed


def _commission(player, data, cal, now, clock, quests, warnings):
    today = now // cal.units
    year, month = clock["year"], clock["month"]
    until_month = cal.day(*next_month(year, month, cal.months), 1) - today
    constants = _dict(data.get("constants"))
    quest_component = _dict(player.get("questComponent"))
    records = _key_map(_dict(quest_component.get("commission_task_component")).get("force_records"))
    sect_id = _int(player.get("current_sect_id"))
    position = _int(player.get("current_sect_position_id"))
    limit = constants.get("COMMISSION_TASK_MAX_ACCEPTED_PER_FORCE")
    totals = {kind: defaultdict(int) for kind in (TOWN, SECT)}
    for force_id, force in (data.get("commission") or {}).items():
        force = _dict(force)
        kind = force.get("type")
        if kind not in totals or (kind == SECT and force.get("owner") != sect_id):
            continue
        tally = totals[kind]
        record = _dict(records.get(force_id))
        refresh = _dict(record.get("refresh_time"))
        year_r, month_r, day_r = (_int(refresh.get(k), None) for k in ("year", "month", "day"))
        stamp = (year_r, month_r)
        if cal.day(year_r, month_r, day_r) is None:
            tally["missing"] += 1
            continue
        if stamp > (year, month):
            warnings.add("有委托刷新记录晚于存档日期")
            continue

        pool = force["pool"]
        accepted = {str(item) for item in record.get("accepted_task_ids") or []}
        offered = {str(item) for item in record.get("task_ids") or []}
        if (accepted | offered) - pool.keys():
            warnings.add("有委托记录在当前配置中待识别")
        pending = live = 0
        for task_id in accepted & pool.keys():
            quest, _ = pool[task_id]
            quest_state = _dict((quests or {}).get(str(quest))).get("state")
            pending += quest_state in READY_TO_SUBMIT
            # GetActiveAcceptedTaskCount only drops terminal quests from the recorded list.
            live += quest_state not in TERMINAL_QUEST_STATES
        tally["pending"] += pending

        # CommissionTaskManager.NeedsRefresh compares calendar year/month.
        if stamp < (year, month):
            tally["refresh_due"] += 1
            continue
        taking = sum(not pool[task_id][1] or position in pool[task_id][1]
                     for task_id in (offered - accepted) & pool.keys())
        if limit is not None:
            taking = min(taking, max(0, limit - live))
        tally["available"] += taking
        tally["places"] += bool(taking)

    cards = []
    for kind, name, target in ((TOWN, "城镇声望委托", "reputation"), (SECT, "宗门委托", "sect")):
        totals_for = totals[kind]
        if kind == SECT and not sect_id:
            continue
        available, pending = totals_for["available"], totals_for["pending"]
        due, missing = totals_for["refresh_due"], totals_for["missing"]
        parts = []
        if available:
            parts.append(f"{totals_for['places']} 处可接" if kind == TOWN else f"可接 {available} 条")
        if pending:
            parts.append(f"待提交 {pending} 条")
        if due:
            parts.append(f"{due} 处已到刷新期" if kind == TOWN else "已到刷新期")
        elif available:
            parts.append(f"距下月 {until_month} 天")
        if missing:
            parts.append(f"{missing} 处暂无委托记录" if kind == TOWN else "暂无本宗委托记录")
        if parts:
            cards.append({"name": name, "info": " · ".join(parts), "target": target, "needle": "委托",
                          "refresh_in": until_month if available else None,
                          "actionable": bool(available or pending or due)})
    return cards


def _quotas(player, data, today, warnings):
    constants = _dict(data.get("constants"))
    cards = []
    for component, days_key, cap_key, name, note, target in (
        ("ainpc_haggle", "AINPC_HAGGLE_CYCLE_DAYS", "AINPC_HAGGLE_CYCLE_TOTAL_COUNT",
         "议价", "折扣仅议价当天有效", ""),
        ("ainpc_chat_reward", "AINPC_CHAT_REWARD_CYCLE_DAYS", "AINPC_CHAT_REWARD_CYCLE_TOTAL_COUNT",
         "仙友赠礼", "按需使用", "items"),
    ):
        state = player.get(component)
        days, cap = constants.get(days_key, 0), constants.get(cap_key, 0)
        if not isinstance(state, dict) or "cycle_index" not in state:
            continue
        if days <= 0 or cap <= 0:
            warnings.add(f"「{name}」的配额规则待识别")
            continue
        cycle, elapsed = divmod(today, days)
        used = state.get("total_used_count") if state["cycle_index"] == cycle else 0
        if type(used) is int and 0 <= used <= cap:
            cards.append({"name": name, "info": f"剩 {cap - used}/{cap} 次 · {days - elapsed} 天后重置 · {note}",
                          "target": target})
        else:
            warnings.add(f"「{name}」的配额记录待识别")
    return cards


def meta(metadata):
    return metadata.get("routine") or {}


def _current_place(obj, data):
    """存档当前场景：spaces[currentSavedSpaceUuid].spaceId -> 地点名/地区/路径。"""
    spaces_meta = _dict(data.get("spaces"))
    save_spaces = obj.get("spaces") if isinstance(obj.get("spaces"), dict) else {}
    uuid = obj.get("currentSavedSpaceUuid")
    record = None
    if uuid is not None:
        record = save_spaces.get(uuid)
        if not isinstance(record, dict):
            record = save_spaces.get(str(uuid))
    space_id = _int((record or {}).get("spaceId")) if isinstance(record, dict) else 0
    info = spaces_meta.get(str(space_id)) if space_id else None
    path = [str(part) for part in ((info or {}).get("path") or []) if part] if isinstance(info, dict) else []
    if not space_id or not isinstance(info, dict) or not path:
        return {"known": False, "space": space_id, "group": 0, "name": "", "region": "", "path": []}
    return {
        "known": True, "space": space_id, "group": _int(info.get("group")) or space_id,
        "name": str(info.get("name") or path[-1]), "region": str(info.get("region") or path[0]),
        "path": path,
    }


def builtin_ok(data):
    return (isinstance(data, dict) and data.get("schema") == 2
            and isinstance(data.get("month_days"), dict) and bool(data.get("month_days"))
            and isinstance(data.get("spaces"), dict) and bool(data.get("spaces"))
            and _int(data.get("unit_count")) > 0 and not data.get("missing")
            and all(isinstance(data.get(key), list) for key in ("activities", "festivals"))
            and all(isinstance(data.get(key), dict)
                    for key in ("tournaments", "layer_realms", "constants", "commission")))


def empty():
    return {"available": False, "warnings": ["还没有可用存档。"]}


def scan(obj, data, state=None):
    obj = _dict(obj)
    data = _dict(data)
    player = _dict(obj.get("playerModel"))
    clock = _dict(obj.get("currentGameTime"))
    try:
        cal = Calendar(data.get("month_days") or {}, data.get("unit_count", 0))
    except (ValueError, KeyError, TypeError):
        return {"available": False, "warnings": ["游戏历法待识别，暂无法计算本期窗口。"]}
    now = cal.time(clock)
    if not player or now is None:
        return empty()

    warnings = set()
    if data.get("missing"):
        warnings.add(f"有 {data['missing']} 张配置表待识别，部分事项可能缺失")
    quest_log = _dict(player.get("questComponent")).get("quests")
    quests = _key_map(quest_log) if isinstance(quest_log, dict) else None
    active, preview, completed = _activities(obj, data, cal, now, player, quests, warnings)
    festivals, next_festivals, reminders, done_festivals = _festivals(player, data, cal, now, warnings)
    commission = _commission(player, data, cal, now, clock, quests, warnings)
    upcoming = sorted(next_festivals + preview, key=lambda item: (item["days"], bool(item.get("locked"))))
    return {
        "available": True,
        "profile": hashlib.sha256(str(player["entityId"]).encode()).hexdigest()[:24]
        if player.get("entityId") else "",
        "date": {key: clock[key] for key in ("year", "month", "day")},
        "place": _current_place(obj, data),
        "actions": sorted(
            festivals + active + [row for row in commission if row["actionable"]],
            key=lambda item: item.get("days") != 1,
        ),
        "other_commission": [row for row in commission if not row["actionable"]],
        "upcoming": upcoming,
        "completed": done_festivals + completed,
        "reminders": reminders,
        "quotas": _quotas(player, data, now // cal.units, warnings),
        "warnings": sorted(warnings),
    }


def summary(module):
    rows = module.get("rows") or {}
    if not rows.get("available"):
        return "此刻指引：暂无可用存档"
    return f"此刻指引：{len(rows['actions'])} 项可行动"
