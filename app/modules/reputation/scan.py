# -*- coding: utf-8 -*-
"""城镇声望扫描：当前声望、称号、已接/可接委托、顺路进度与货架物品解锁。

口径核对（ISIL CommissionTaskManager / ReputationManager / NpcDealPanel）：
- TryAcceptCommissionTask 接取后从 task_ids 移除并加入 accepted_task_ids；
  所以可接委托看 task_ids，已接委托必须遍历 accepted_task_ids 并查 questComponent.quests 状态。
- IsAcceptedTaskActive：任务状态为 1（进行中）、2 或 6（待提交）计入同时接取上限；
  AddDisplayItem 对 accepted 项跳过状态 4、5；状态 3 为已提交（不再产生后续声望收益）。
- after 取保底收益（掉落 min 值）计算，after_high 取 max 值用于提示「有机会跨档」。
"""
import os

from app.game_data.cultivation import current_realm_id
from app.game_data.inventory import bag_slots, item_id as _entry_item_id
from app.game_data.records import READY_TO_SUBMIT, integer_keys as _key_map

_ACTIVE_ACCEPT_STATES = frozenset((1, 2, 6))


def _int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _time_text(value):
    if not isinstance(value, dict):
        return ""
    year, month, day = _int(value.get("year")), _int(value.get("month")), _int(value.get("day"))
    if not (year or month or day):
        return ""
    return "%d年%d月%d日" % (year, month, day)


def _quest_log(player):
    out = {}
    log = ((player.get("questComponent") or {}).get("quests") or {})
    if isinstance(log, dict):
        for key, entry in log.items():
            if isinstance(entry, dict):
                quest_id = _int(entry.get("questId") or key)
                if quest_id:
                    out[quest_id] = entry
    return out


def _quest_progress(entry):
    progresses = (entry or {}).get("objectiveProgresses") or []
    if progresses and isinstance(progresses[0], dict):
        return _int(progresses[0].get("currentValue")), _int(progresses[0].get("targetValue"))
    return 0, 0


def _bag_counts(bag):
    counts = {}
    items = (bag or {}).get("items") if isinstance(bag, dict) else None
    for key, value in bag_slots(items):
        if isinstance(value, dict):
            iid = _int(_entry_item_id(value, key))
            count = _int(value.get("count") or value.get("num") or 0)
        else:
            iid = _int(key)
            count = _int(value)
        if iid and count:
            counts[iid] = counts.get(iid, 0) + count
    return counts


def _pick_title(titles, reputation):
    current = None
    for title in titles or []:
        if _int(title.get("min")) <= reputation <= _int(title.get("max")):
            current = title
        elif _int(title.get("min")) <= reputation:
            current = current or title
    return current


def _next_title(titles, reputation):
    for title in titles or []:
        if _int(title.get("min")) > reputation:
            return title
    return None


def _gate_title(town, threshold):
    for title in town.get("titles") or []:
        if _int(title.get("min")) == threshold:
            return title.get("name") or ""
    return ""


def _gate_label(town, threshold):
    parts = []
    if threshold in (town.get("shelf") or {}).get("gates", []):
        parts.append("货架 %d" % threshold)
    title_name = _gate_title(town, threshold)
    if title_name:
        parts.append("称号 %d · %s" % (threshold, title_name))
    return " / ".join(parts) or ("门槛 %d" % threshold)


def _gates(town):
    values = set()
    for threshold in (town.get("shelf") or {}).get("gates") or []:
        values.add(_int(threshold))
    for title in town.get("titles") or []:
        if _int(title.get("min")) > 0:
            values.add(_int(title.get("min")))
    return sorted(values)


def _goods_catalog(tiers):
    """跨档位按物品去重：物品在最低门槛档位解锁，高门槛同池物品不算新的未解锁物品。"""
    goods = {}
    for tier in sorted(tiers or [], key=lambda t: _int(t.get("threshold"))):
        threshold = _int(tier.get("threshold"))
        for item in tier.get("items") or []:
            iid = _int(item.get("item"))
            if not iid:
                continue
            entry = goods.get(iid)
            if entry is None:
                entry = dict(item)
                entry["min_threshold"] = threshold
                entry["thresholds"] = []
                goods[iid] = entry
            entry["min_threshold"] = min(entry["min_threshold"], threshold)
            if threshold not in entry["thresholds"]:
                entry["thresholds"].append(threshold)
    result = sorted(goods.values(), key=lambda g: (g["min_threshold"], _int(g.get("price")), str(g.get("name"))))
    return result


def meta(metadata):
    return metadata.get("reputation") or {
        "schema": 1, "towns": [], "active_count": 0, "shelf_count": 0, "warnings": [],
    }


def prepare(game_dir):
    return None


def scan(obj, meta_obj, state=None):
    obj = obj or {}
    player = obj.get("playerModel") or {}
    behavior = player.get("behavior_value") or {}
    city_reputes = _key_map(behavior.get("city_reputes"))
    seen_ids = {_int(v) for v in behavior.get("seen_city_reputation_unlocks") or []}
    component = player.get("questComponent") or {}
    force_records = _key_map((component.get("commission_task_component") or {}).get("force_records"))
    quest_log = _quest_log(player)
    bag_counts = _bag_counts(player.get("bag"))
    constants = meta_obj.get("constants") or {}
    stone_item = _int(constants.get("stone_item"))
    stone_name = constants.get("stone_name") or "灵石"
    stones_balance = bag_counts.get(stone_item) if stone_item else None
    max_accepted = _int(constants.get("max_accepted"), 10) or 10

    now_time = obj.get("currentGameTime") or {}
    now_ym = (_int(now_time.get("year")), _int(now_time.get("month")))
    warnings = []
    realm_names = meta_obj.get("realm_names") or {}
    cur_realm_id = current_realm_id(obj, meta_obj.get("layer_realms"))
    cur_realm_name = realm_names.get(str(cur_realm_id)) or ""
    spaces = obj.get("spaces") if isinstance(obj.get("spaces"), dict) else {}
    cur_rec = spaces.get(obj.get("currentSavedSpaceUuid")) if spaces else None
    cur_space = _int((cur_rec or {}).get("spaceId")) if isinstance(cur_rec, dict) else 0
    cur_town_id = _int((meta_obj.get("space_towns") or {}).get(str(cur_space))) if cur_space else 0
    town_names = {_int(t.get("id")): t.get("name") or "" for t in meta_obj.get("towns") or []}
    cur_town_name = town_names.get(cur_town_id) or ""
    known_towns = {_int(town.get("id")) for town in meta_obj.get("towns") or []}
    unknown_rep_count = sum(1 for town_id in city_reputes if town_id and town_id not in known_towns)
    if unknown_rep_count:
        warnings.append("有 %d 个存档城镇声望未在城镇表中找到（可能已随游戏版本调整）" % unknown_rep_count)

    rows = []
    global_goods = {}
    for town in meta_obj.get("towns") or []:
        town_id = _int(town.get("id"))
        reputation = _int(city_reputes.get(town_id), _int(town.get("initial_reputation")))
        max_rep = _int(town.get("max_reputation"))
        force_id = _int(town.get("force"))
        record = force_records.get(force_id) or {}
        task_ids, accepted_ids = [], []
        for value in record.get("task_ids") or []:
            tid = _int(value)
            if tid and tid not in task_ids:
                task_ids.append(tid)
        for value in record.get("accepted_task_ids") or []:
            tid = _int(value)
            if tid and tid not in accepted_ids:
                accepted_ids.append(tid)
        pool = {_int(task.get("id")): task for task in town.get("pool") or []}
        missing_offered = sum(1 for tid in task_ids if tid not in pool and tid not in accepted_ids)
        missing_accepted = sum(1 for tid in accepted_ids if tid not in pool)
        town_name = town.get("name") or "未识别城镇"
        if missing_offered:
            warnings.append("%s 有 %d 条本期委托不在当前委托池中（可能已轮换）" % (town_name, missing_offered))
        if missing_accepted:
            warnings.append("%s 有 %d 条已接委托不在当前委托池中" % (town_name, missing_accepted))

        available_offers, accepted_offers, submitted = [], [], []
        for tid in accepted_ids:
            task = pool.get(tid)
            if not task:
                continue
            quest = quest_log.get(_int(task.get("quest"))) or {}
            state_code = _int(quest.get("state"), -1) if quest else 0
            if state_code in (4, 5):
                continue  # AddDisplayItem 跳过失败/放弃状态
            entry = dict(task)
            entry["accepted"] = True
            entry["state"] = state_code
            progress_now, progress_target = _quest_progress(quest)
            entry["progress_now"] = progress_now
            entry["progress_target"] = progress_target
            count = _int(task.get("count"))
            if state_code == 3:
                entry["ready"] = False
                entry["state_text"] = "已提交"
                entry["remaining"] = 0
                submitted.append(entry)
                continue
            if state_code in READY_TO_SUBMIT:
                entry["ready"] = True
                entry["state_text"] = "待提交"
            elif state_code == 1:
                entry["ready"] = False
                entry["state_text"] = "进行中"
            else:
                entry["ready"] = False
                entry["state_text"] = "进行中" if state_code in _ACTIVE_ACCEPT_STATES else "状态未知"
            # 待提交任务物品/目标已完成，不再计入顺路需收集数量
            if entry["ready"]:
                entry["remaining"] = 0
            elif count:
                entry["remaining"] = max(0, count - progress_now) if progress_target else count
            else:
                entry["remaining"] = 0
            accepted_offers.append(entry)

        accepted_id_set = set(accepted_ids)
        for tid in task_ids:
            if tid in accepted_id_set or tid not in pool:
                continue
            task = pool[tid]
            entry = dict(task)
            entry.update({
                "accepted": False,
                "ready": False,
                "state": 0,
                "state_text": "可接取",
                "progress_now": 0,
                "progress_target": 0,
                "remaining": _int(task.get("count")),
            })
            available_offers.append(entry)

        active_accepted = [e for e in accepted_offers if _int(e.get("state")) in _ACTIVE_ACCEPT_STATES]
        ready_offers = [e for e in accepted_offers if e.get("ready")]
        available_offers.sort(key=lambda e: (
            _int(e.get("difficulty")), -_int(e.get("reputation")), str(e.get("name"))))
        offers = sorted(accepted_offers, key=lambda e: (
            0 if e.get("ready") else 1, 0 if e.get("state") == 1 else 1,
            _int(e.get("difficulty")), -_int(e.get("reputation")), str(e.get("name")))) + available_offers

        available_gain = sum(_int(e.get("reputation")) for e in available_offers)
        available_gain_max = sum(_int(e.get("reputation_max"), _int(e.get("reputation"))) for e in available_offers)
        accepted_gain = sum(_int(e.get("reputation")) for e in active_accepted)
        accepted_gain_max = sum(_int(e.get("reputation_max"), _int(e.get("reputation"))) for e in active_accepted)
        available_stones = sum(_int(e.get("stones")) for e in available_offers)
        available_stones_max = sum(_int(e.get("stones_max"), _int(e.get("stones"))) for e in available_offers)

        after = reputation + accepted_gain + available_gain
        after_high = reputation + accepted_gain_max + available_gain_max
        if max_rep > 0:
            after = min(max_rep, after)
            after_high = min(max_rep, after_high)
        after_high = max(after_high, after)
        gates = _gates(town)
        next_gate = next((value for value in gates if value > reputation), 0)
        crossed = [value for value in gates if reputation < value <= after]
        crossed_maybe = [value for value in gates if after < value <= after_high]

        tiers_raw = (town.get("shelf") or {}).get("tiers") or []
        goods = _goods_catalog(tiers_raw)
        for g in goods:
            entry = global_goods.setdefault(g["item"], {
                "item": g["item"], "name": g.get("name"), "quality": g.get("quality"),
                "price": g.get("price"), "total_towns": 0, "unlocked_towns": 0,
                "after_towns": 0, "best_threshold": None, "best_town": "", "best_gap": None,
            })
            entry["total_towns"] += 1
            unlocked = reputation >= g["min_threshold"]
            after_ok = after >= g["min_threshold"]
            if unlocked:
                entry["unlocked_towns"] += 1
            if after_ok:
                entry["after_towns"] += 1
            gap = max(0, g["min_threshold"] - reputation)
            if entry["best_gap"] is None or gap < entry["best_gap"] or (
                    gap == entry["best_gap"] and g["min_threshold"] < entry["best_threshold"]):
                entry["best_gap"] = gap
                entry["best_threshold"] = g["min_threshold"]
                entry["best_town"] = town.get("name") or ""

        goods_unlocked = sum(1 for g in goods if reputation >= g["min_threshold"])
        goods_after = sum(1 for g in goods if after >= g["min_threshold"])
        locked_goods = [g for g in goods if reputation < g["min_threshold"]]
        next_goods_threshold = min((g["min_threshold"] for g in locked_goods), default=0)
        next_goods = [g["name"] for g in locked_goods if g["min_threshold"] == next_goods_threshold]

        tier_states = []
        lower_items = set()
        for tier in sorted(tiers_raw, key=lambda t: _int(t.get("threshold"))):
            threshold = _int(tier.get("threshold"))
            items = tier.get("items") or []
            ids = {_int(item.get("item")) for item in items if _int(item.get("item"))}
            new_count = len(ids - lower_items)
            lower_items |= ids
            tier_states.append({
                "threshold": threshold,
                "unlocked": reputation >= threshold,
                "after": after >= threshold,
                "pools": _int(tier.get("pools")),
                "slots": _int(tier.get("slots")),
                "price": _int(tier.get("price")),
                "price_max": _int(tier.get("price_max"), _int(tier.get("price"))),
                "new_count": new_count,
                "items": items,
            })

        active_count = len(active_accepted)
        slots_left = max(0, max_accepted - active_count) if max_accepted > 0 else len(available_offers)
        refresh_time = record.get("refresh_time") or {}
        refresh_ym = (_int(refresh_time.get("year")), _int(refresh_time.get("month")))
        refresh_due = bool(refresh_ym[0] and now_ym[0] and refresh_ym < now_ym)
        has_offers = bool(offers)
        state_label = ("未开放" if not town.get("active")
                       else ("已跨月待刷新" if refresh_due
                             else ("本期未刷新" if not has_offers else "可接取")))
        current_title = _pick_title(town.get("titles") or [], reputation)
        next_title = _next_title(town.get("titles") or [], reputation)

        rows.append({
            "id": town_id,
            "name": town.get("name") or "",
            "active": bool(town.get("active")),
            "reputation": reputation,
            "reputation_id": _int(town.get("reputation_id")),
            "title": (current_title or {}).get("name") or "尚无称号",
            "title_desc": (current_title or {}).get("desc") or "",
            "next_title": ({"min": _int(next_title.get("min")),
                            "name": next_title.get("name") or ""} if next_title else None),
            "force": force_id,
            "offers": offers,
            "available_offers": available_offers,
            "accepted_offers": accepted_offers,
            "submitted": submitted,
            "submitted_count": len(submitted),
            "available": len(available_offers),
            "accepted": active_count,
            "pending": len(ready_offers),
            "slots_left": slots_left,
            "max_accepted": max_accepted,
            "reputation_gain": accepted_gain + available_gain,
            "accepted_gain": accepted_gain,
            "available_gain": available_gain,
            "stones_gain": sum(_int(e.get("stones")) for e in active_accepted) + available_stones,
            "available_stones": available_stones,
            "available_stones_max": available_stones_max,
            "after": after,
            "after_high": after_high,
            "crossed": [{"rep": value, "label": _gate_label(town, value),
                         "title": _gate_title(town, value)} for value in crossed],
            "crossed_maybe": [{"rep": value, "label": _gate_label(town, value),
                               "title": _gate_title(town, value)} for value in crossed_maybe],
            "next_gate": ({"rep": next_gate, "label": _gate_label(town, next_gate),
                           "title": _gate_title(town, next_gate)} if next_gate else None),
            "goods_total": len(goods),
            "goods_unlocked": goods_unlocked,
            "goods_after": goods_after,
            "goods_locked": len(goods) - goods_unlocked,
            "next_goods_threshold": next_goods_threshold,
            "next_goods": next_goods,
            "tier_states": tier_states,
            "seen": town_id in seen_ids,
            "refresh": _time_text(record.get("refresh_time")),
            "refresh_due": refresh_due,
            "scene_name": town.get("scene_name") or "",
            "entry_label": town.get("entry_label") or "委托",
            "realm_req": _int(town.get("realm_req")) or None,
            "realm_req_name": (realm_names.get(str(_int(town.get("realm_req"))))
                               or ("未识别境界" if _int(town.get("realm_req")) else "")),
            "realm_locked": bool(_int(town.get("realm_req")) and cur_realm_id
                                 and _int(town.get("realm_req")) > cur_realm_id),
            "state": state_label,
        })

    active = [row for row in rows if row["active"]]
    shelf_rows = [row for row in rows if row["goods_total"]]
    highest = max(active, key=lambda row: row["reputation"]) if active else None
    locked_global = [g for g in global_goods.values() if g["unlocked_towns"] == 0]
    unlock_after_global = [g for g in locked_global if g["after_towns"] > 0]
    easiest = min(locked_global, key=lambda g: (g["best_gap"] or 0, g["best_threshold"] or 0)) if locked_global else None
    totals = {
        "towns": len(active),
        "total_reputation": sum(row["reputation"] for row in active),
        "available_gain": sum(row["available_gain"] for row in active),
        "accepted_gain": sum(row["accepted_gain"] for row in active),
        "available_stones": sum(row["available_stones"] for row in active),
        "available_tasks": sum(row["available"] for row in active),
        "accepted_tasks": sum(row["accepted"] for row in active),
        "pending_tasks": sum(row["pending"] for row in active),
        "slots_left": sum(row["slots_left"] for row in active),
        "unlocked_shelf": sum(1 for row in active
                              if any(tier["unlocked"] for tier in row["tier_states"])),
        "cross_towns": sum(1 for row in active if row["crossed"]),
        "goods_total": len(global_goods),
        "goods_locked": len(locked_global),
        "goods_unlock_after": len(unlock_after_global),
        "goods_easiest": ({"name": easiest["name"], "threshold": easiest["best_threshold"],
                           "gap": easiest["best_gap"], "town": easiest["best_town"]}
                          if easiest else None),
        "stones": stones_balance,
        "stone_name": stone_name,
        "seen": len(seen_ids & known_towns),
        "highest": ({"name": highest["name"], "reputation": highest["reputation"]}
                    if highest else None),
        "realm_locked": sum(1 for row in active if row["realm_locked"]),
        "cur_realm_name": cur_realm_name,
    }
    return {"towns": rows, "totals": totals, "warnings": warnings,
            "seen": sorted(seen_ids),
            "cur_realm_id": cur_realm_id, "cur_realm_name": cur_realm_name,
            "cur_town_id": cur_town_id, "cur_town_name": cur_town_name,
            "stone_item": stone_item, "stone_name": stone_name, "stones": stones_balance}


def post(rows, state, original, path):
    if isinstance(rows, dict):
        rows["src"] = os.path.basename(original) if original else os.path.basename(path or "")
    return rows


def enrich(module, meta_obj, state=None):
    module["meta"] = meta_obj or {}
    return module


def summary(module):
    rows = module.get("rows") or {}
    totals = rows.get("totals") or {}
    highest = totals.get("highest") or {}
    return "声望：%d 个城镇，合计 %d，本期可获 %d 声望；最高 %s %d" % (
        _int(totals.get("towns")), _int(totals.get("total_reputation")),
        _int(totals.get("available_gain")), highest.get("name") or "-",
        _int(highest.get("reputation")))
