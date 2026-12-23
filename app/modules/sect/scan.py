# -*- coding: utf-8 -*-
"""宗门扫描：当前职位、贡献、声望、宗门委托与晋升。

宗门委托走游戏现行「委托」系统：
    存档 questComponent.commission_task_component.force_records[<force_id>]
    - task_ids            本期挂出的委托（每期刷新 9 条）
    - accepted_task_ids   已接的委托
    - accepted_times      接取时间（90 天不做会失效）
    - refresh_time        上次刷新时间（按游戏日历跨月刷新）

任务进度从任务日志 questComponent.quests 里按 quest_id 关联；
旧执事堂的 sectComponent.task_component（委托板/灵材征收）已不再展示。
"""
import os

from app.game_data.inventory import bag_slots
from app.game_data.calendar import day_index, next_month
from app.game_data.records import READY_TO_SUBMIT, TERMINAL_QUEST_STATES, integer_keys as _key_map


def _int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _bag_counts(bag):
    """玩家背包 → {物品 id: 数量}；兼容 [[槽位, {item_id, count}]] 与平铺字典。"""
    counts = {}

    def add(item_id, count):
        item_id = _int(item_id)
        if item_id:
            counts[item_id] = counts.get(item_id, 0) + _int(count)

    items = (bag or {}).get("items") if isinstance(bag, dict) else None
    for key, value in bag_slots(items):
        if isinstance(value, dict):
            fallback = key if isinstance(items, dict) else None
            add(value.get("item_id") or fallback, value.get("count") or value.get("num") or 0)
        else:
            add(key, value)
    return counts


def _realm_for_layer(phases, layer):
    best, realm = -1, 0
    for raw, realm_id in (phases or {}).items():
        phase = _int(raw)
        if phase <= _int(layer) and phase > best:
            best, realm = phase, _int(realm_id)
    return realm


def _time_text(value):
    if not isinstance(value, dict):
        return ""
    year, month, day = _int(value.get("year")), _int(value.get("month")), _int(value.get("day"))
    if not (year or month or day):
        return ""
    return "%d年%d月%d日" % (year, month, day)


def _time_days(value, month_days):
    """按配置的月长换算游戏日期。"""
    if not isinstance(value, dict):
        return None
    year, month, day = (_int(value.get(key)) for key in ("year", "month", "day"))
    return day_index(year, month, day, month_days)


def _next_refresh(value, month_days):
    if _time_days(value, month_days) is None:
        return {}
    year, month = _int(value["year"]), _int(value["month"])
    year, month = next_month(year, month, month_days)
    return {"year": year, "month": month, "day": 1}


def _quest_log(player):
    """任务日志 → {quest_id: entry}。兼容 int / str 键与 questId 字段。"""
    out = {}
    log = ((player.get("questComponent") or {}).get("quests") or {})
    if not isinstance(log, dict):
        return out
    for key, entry in log.items():
        if not isinstance(entry, dict):
            continue
        quest_id = _int(entry.get("questId") or key)
        if quest_id:
            out[quest_id] = entry
    return out


def _quest_progress(entry):
    progresses = (entry or {}).get("objectiveProgresses") or []
    if progresses and isinstance(progresses[0], dict):
        return _int(progresses[0].get("currentValue")), _int(progresses[0].get("targetValue"))
    return 0, 0


def _state_text(state):
    if state in READY_TO_SUBMIT:
        return "待提交"
    return {0: "可接取", 1: "进行中", 3: "已提交"}.get(
        state, "状态未知")


def _task_view(task):
    """委托池配置 → 界面任务卡基础字段。"""
    return {
        "id": task.get("id", 0),
        "quest": task.get("quest", 0),
        "name": task.get("name") or "未识别委托",
        "type": task.get("type", 0),
        "type_name": task.get("type_name") or "委托",
        "difficulty": task.get("difficulty", 1),
        "objective": task.get("objective", ""),
        "location": task.get("location", ""),
        "target": task.get("target", ""),
        "count": task.get("count", 0),
        "quality": task.get("quality", ""),
        "position_text": task.get("position_text", ""),
        "position_ids": task.get("position_ids") or [],
        "contribution": task.get("contribution", 0),
        "reputation": task.get("reputation", 0),
        "stones": task.get("stones", 0),
        "other": task.get("other") or [],
    }


def meta(metadata):
    return metadata.get("sect") or {
        "schema": 1, "sects": [], "positions": [], "career": [], "realms": {"0": "凡人"},
        "phases": {}, "constants": {}, "commission_constants": {},
        "commission_types": {}, "warnings": [],
    }


def prepare(game_dir):
    return None


def scan(obj, meta_obj, state=None):
    player = (obj or {}).get("playerModel") or {}
    sect_id = _int(player.get("current_sect_id"))
    position_id = _int(player.get("current_sect_position_id"))
    behavior = player.get("behavior_value") or {}
    sect_reputes = _key_map(behavior.get("sect_reputes"))
    bag = _bag_counts(player.get("bag"))

    positions = {_int(item.get("id")): item for item in meta_obj.get("positions") or []}
    sects = {_int(item.get("id")): item for item in meta_obj.get("sects") or []}
    realm_names = meta_obj.get("realms") or {}
    layer = _int((player.get("combat") or {}).get("cultivate_layer_id"))
    realm = _realm_for_layer(meta_obj.get("phases"), layer)
    warnings = []

    position = positions.get(position_id) or {}
    if sect_id and not position:
        warnings.append("存档职位未在职位表中找到（可能已随游戏版本调整）")
    if sect_id and sect_id not in sects:
        warnings.append("存档宗门未在宗门表中找到（可能已随游戏版本调整）")
    if sect_id == 0 and _int(((player.get("sectComponent") or {}).get(
            "progression_component") or {}).get("applied_sect_id")):
        warnings.append("存档未入宗，但仍有任职申请记录")

    sect = sects.get(sect_id) or {}
    exchange = sect.get("exchange") or []
    constants = meta_obj.get("constants") or {}
    commission_constants = meta_obj.get("commission_constants") or {}

    # ---------- 宗门委托 ----------
    now_time = (obj or {}).get("currentGameTime") or {}
    force_id = _int((sect.get("commission") or {}).get("force"))
    commission_cfg = sect.get("commission") or {}
    month_days = tuple(_int(value) for _, value in sorted(
        (meta_obj.get("month_days") or {}).items(), key=lambda entry: _int(entry[0])))
    if any(days <= 0 for days in month_days):
        month_days = ()
    completion_days = _int(commission_constants.get("COMMISSION_TASK_COMPLETION_DAYS"), 90)
    limit = _int(commission_constants.get("max_accepted"), 10)
    catalog = {_int(task.get("id")): task for task in commission_cfg.get("tasks") or []}
    quest_log = _quest_log(player)
    records = _key_map(((player.get("questComponent") or {}).get(
        "commission_task_component") or {}).get("force_records"))
    record = (records.get(force_id) or {}) if force_id else {}

    offered_ids = []
    for value in record.get("task_ids") or []:
        value = _int(value)
        if value and value not in offered_ids:
            offered_ids.append(value)
    accepted_ids = []
    for value in record.get("accepted_task_ids") or []:
        value = _int(value)
        if value and value not in accepted_ids:
            accepted_ids.append(value)
    accepted_times = _key_map(record.get("accepted_times"))

    available, accepted, submitted = [], [], []
    now_days = _time_days(now_time, month_days)

    def make_card(pool_id):
        task = catalog.get(pool_id)
        if not task:
            return None
        card = _task_view(task)
        pos_ids = card["position_ids"]
        card["position_ok"] = (not pos_ids) or (position_id in pos_ids)
        card["locked"] = not card["position_ok"]
        return card

    for pool_id in accepted_ids:
        card = make_card(pool_id)
        if not card:
            warnings.append("有已接委托未在当前宗门委托池中（可能已刷新轮换）")
            continue
        entry = quest_log.get(_int(card["quest"])) or {}
        if not entry:
            warnings.append("委托「%s」在任务日志中找不到进度" % card["name"])
        state_code = _int(entry.get("state")) if entry else -1
        progress_now, progress_target = _quest_progress(entry)
        card.update({
            "state": state_code,
            "state_text": _state_text(state_code) if entry else "状态未知",
            "progress_now": progress_now,
            "progress_target": progress_target,
            "locked": False,
        })
        # TryGetAcceptedTaskRemainingDays / RemoveExpiredAcceptedTasks 只对
        # IsAcceptedTaskInProgress（state==1）做失效倒计时；待提交任务不自动失效。
        accepted_at = accepted_times.get(pool_id)
        accepted_days = _time_days(accepted_at, month_days)
        if state_code == 1 and accepted_days is not None and now_days is not None:
            card["remaining_days"] = max(0, completion_days - (now_days - accepted_days))
        else:
            card["remaining_days"] = None
        if state_code == 3:
            card["state_text"] = "已提交"
            submitted.append(card)
        elif state_code in TERMINAL_QUEST_STATES:
            # 状态 4/5 也是终态：AddDisplayItem 对已接列表同样跳过，不占展示与名额。
            continue
        else:
            accepted.append(card)

    pending = [item for item in accepted if item["state"] in READY_TO_SUBMIT]
    active = [item for item in accepted if item["state"] not in READY_TO_SUBMIT]
    pending.sort(key=lambda item: item["name"])
    active.sort(key=lambda item: (
        item["remaining_days"] if item.get("remaining_days") is not None else 999, item["name"]))
    accepted = pending + active

    # GetActiveAcceptedTaskCount：只统计任务状态不在 {3,4,5} 的 accepted_task_ids，
    # 终态任务保留到下期刷新前仍留在存档列表里，但不再占用可接上限（ValidateCanAccept）。
    active_slot_count = 0
    for pool_id in accepted_ids:
        task = catalog.get(pool_id) or {}
        entry = quest_log.get(_int(task.get("quest"))) if task else None
        if entry and _int(entry.get("state")) in TERMINAL_QUEST_STATES:
            continue
        active_slot_count += 1

    for pool_id in offered_ids:
        if pool_id in accepted_ids:
            continue
        card = make_card(pool_id)
        if not card:
            warnings.append("有本期委托未在当前宗门委托池中（可能已刷新轮换）")
            continue
        available.append(card)
    available.sort(key=lambda item: (item["locked"], item["difficulty"], item["type"], item["name"]))

    # 顺路：本期可接且职位可达的委托，与已接任务同地点/同目标，或彼此同地点/同目标的优先。
    active_locs = {item["location"] for item in accepted if item.get("location")}
    active_targets = {item["target"] for item in accepted if item.get("target")}
    groups, target_groups = {}, {}
    for card in available:
        if card["locked"]:
            continue
        loc = card.get("location") or ""
        if loc:
            group = groups.setdefault(loc, {
                "location": loc, "count": 0, "contribution": 0, "reputation": 0,
                "names": [], "shared_active": loc in active_locs})
            group["count"] += 1
            group["contribution"] += _int(card["contribution"])
            group["reputation"] += _int(card["reputation"])
            group["names"].append(card["name"])
        target = card.get("target") or ""
        if target:
            group = target_groups.setdefault(target, {
                "target": target, "count": 0, "contribution": 0,
                "names": [], "shared_active": target in active_targets})
            group["count"] += 1
            group["contribution"] += _int(card["contribution"])
            group["names"].append(card["name"])
    group_list = sorted(groups.values(), key=lambda item: (
        -int(item["shared_active"]), -item["count"], -item["contribution"], item["location"]))
    target_list = sorted(
        (item for item in target_groups.values() if item["count"] > 1 or item["shared_active"]),
        key=lambda item: (-int(item["shared_active"]), -item["count"], -item["contribution"], item["target"]))

    last_refresh = record.get("refresh_time")
    next_refresh = _next_refresh(last_refresh, month_days)
    next_days = _time_days(next_refresh, month_days)
    refresh = {
        "last": _time_text(last_refresh),
        "next": _time_text(next_refresh),
        "days_left": (max(0, next_days - now_days)
                      if next_days is not None and now_days is not None else None),
    }
    commission = {
        "force": force_id,
        "enabled": bool(commission_cfg.get("enabled")),
        "scene": _int(commission_cfg.get("entry_scene")),
        "scene_name": commission_cfg.get("entry_scene_name", ""),
        "npc": _int(commission_cfg.get("entry_npc")),
        "npc_name": commission_cfg.get("entry_npc_name", ""),
        "refresh_count": _int(commission_cfg.get("refresh_count")),
        "refresh": refresh,
        "completion_days": completion_days,
        "limit": limit,
        "offered": len(offered_ids),
        "accepted_count": active_slot_count,
        "remaining": max(0, limit - active_slot_count),
        "available": available,
        "accepted": accepted,
        "pending": pending,
        "active": active,
        "submitted": submitted,
        "groups": group_list,
        "target_groups": target_list,
        "locked_count": sum(1 for card in available if card["locked"]),
        "available_contribution": sum(_int(card["contribution"]) for card in available if not card["locked"]),
        "available_reputation": sum(_int(card["reputation"]) for card in available if not card["locked"]),
        "accepted_contribution": sum(_int(card["contribution"]) for card in accepted),
        "accepted_reputation": sum(_int(card["reputation"]) for card in accepted),
        "catalog_size": len(catalog),
    }
    if sect_id and force_id and not catalog:
        warnings.append("本宗门的委托任务池为空（不影响其它模块）")
    if commission_cfg.get("enabled") and not record:
        warnings.append("存档还没有本宗门的委托刷新记录，进一次游戏或过一天后再同步")

    # 晋升：职位链中下一个可晋升职位；条件取职位表（声望、境界）与晋升任务。
    career = sorted((item for item in meta_obj.get("career") or []
                     if _int(item.get("level")) > _int(position.get("level"))),
                    key=lambda item: (_int(item.get("level")), _int(item.get("id"))))
    next_position = career[0] if career else None
    promotion = None
    if sect_id and next_position:
        reputation = sect_reputes.get(sect_id, 0)
        promo_meta = {}
        for item in sect.get("promotions") or []:
            if _int(item.get("position")) == _int(next_position.get("id")):
                promo_meta = item
                break
        promotion = {
            "position": next_position.get("id"),
            "name": next_position.get("name"),
            "level": next_position.get("level"),
            "reputation": _int(next_position.get("reputation")),
            "reputation_now": reputation,
            "reputation_ok": reputation >= _int(next_position.get("reputation")),
            "realm": _int(next_position.get("realm")),
            "realm_name": realm_names.get(str(_int(next_position.get("realm"))), ""),
            "realm_now": realm,
            "realm_now_name": realm_names.get(str(realm), ""),
            "realm_ok": realm >= _int(next_position.get("realm")) if _int(next_position.get("realm")) else True,
            "quest": promo_meta.get("quest", 0),
            "quest_name": promo_meta.get("quest_name", ""),
            "salary": _int(next_position.get("salary")),
            "task_limit": _int(next_position.get("task_limit")),
            "targets": _key_map(((player.get("sectComponent") or {}).get(
                "progression_component") or {}).get("promotion_quest_targets")),
        }

    # 优先用快照里的道具 id（build 从 tbitem 名称派生），旧快照缺字段时回退。
    contribution_id = _int(constants.get("SECT_CONTRIBUTION_ITEM_ID"), 50002)
    stone_id = _int(constants.get("STONE_ITEM_ID"), 50000)
    contribution = bag.get(contribution_id, 0)
    affordable = sum(1 for entry in exchange
                     if _int(entry.get("price")) <= contribution
                     and _int(entry.get("position")) <= _int(position.get("level"))
                     and _int(entry.get("realm")) <= realm)
    return {
        "in_sect": bool(sect_id),
        "sect_id": sect_id,
        "sect_name": sect.get("name") or "",
        "position_id": position_id,
        "position_name": position.get("name") or "",
        "position_level": _int(position.get("level")),
        "realm": realm,
        "realm_name": realm_names.get(str(realm), ""),
        "layer": layer,
        "contribution": contribution,
        "contribution_total": _int(player.get("sect_contribution_total")),
        "stones": bag.get(stone_id, 0),
        "reputation": sect_reputes.get(sect_id, 0),
        "reputations": [{"sect": key, "name": (sects.get(key) or {}).get("name", ""), "value": _int(value)}
                        for key, value in sorted(sect_reputes.items()) if _int(value)],
        "commission": commission,
        "salary": {
            "next_time": _time_text(((player.get("sectComponent") or {}).get(
                "progression_component") or {}).get("next_salary_grant_time")),
            "amount": _int(((player.get("sectComponent") or {}).get(
                "progression_component") or {}).get("next_salary_grant_amount")),
            "annual": _int(position.get("salary")),
        },
        "promotion": promotion,
        "exchange_affordable": affordable,
        "exchange_total": len(exchange),
        "warnings": warnings,
    }


def post(rows, state, original, path):
    if isinstance(rows, dict):
        rows["src"] = os.path.basename(original) if original else os.path.basename(path or "")
    return rows


def enrich(module, meta_obj, state=None):
    module["meta"] = meta_obj or {}
    return module


def summary(module):
    rows = module.get("rows") or {}
    if not rows.get("in_sect"):
        return "宗门：尚未入宗"
    commission = rows.get("commission") or {}
    refresh = commission.get("refresh") or {}
    days_left = refresh.get("days_left")
    refresh_text = "刷新时间未知"
    if days_left is not None:
        refresh_text = "%d 天后刷新" % days_left if days_left else "已到刷新日"
    return ("宗门：%s · %s；可接委托 %d 条（贡献 %d / 声望 %d），已接 %d/%d，"
            "待提交 %d，%s；贡献 %d，宗门声望 %d" % (
                rows.get("sect_name") or "未知宗门", rows.get("position_name") or "未知职位",
                len([card for card in commission.get("available") or [] if not card.get("locked")]),
                _int(commission.get("available_contribution")),
                _int(commission.get("available_reputation")),
                _int(commission.get("accepted_count")), _int(commission.get("limit")),
                len(commission.get("pending") or []), refresh_text,
                _int(rows.get("contribution")), _int(rows.get("reputation"))))
