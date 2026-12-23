# -*- coding: utf-8 -*-
"""拍卖会：从存档快照里整理本场拍品与寄售记录。"""

from bisect import bisect_right

from app.game_data.calendar import Calendar, cron_window

MARGIN = 0.2  # 建议出价上限 = 参考价值 × (1 - MARGIN)
_MISSING = object()


def _int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _realm_of(phases, layer):
    current = 0
    for item in phases or []:
        if layer >= _int(item.get("start")):
            current = _int(item.get("realm"))
    return current


def _loan_for(loans, layer):
    best, value = -1, 0
    for raw, amount in (loans or {}).items():
        try:
            start = int(raw)
        except (TypeError, ValueError):
            continue
        if start <= layer and start > best:
            best, value = start, _int(amount)
    return value


def _calendar(meta):
    try:
        return Calendar(meta.get("month_days") or {}, _int(meta.get("unit_count")))
    except (TypeError, ValueError, KeyError):
        return None


def _format_units(cal, units):
    """GameTime.ToTotalUnits -> 年/月/日（totalDays*units + (unit-1)）。"""
    if cal is None or units is None or units <= 0:
        return ""
    day_idx = units // cal.units
    year_idx, doy = divmod(day_idx, cal.year_days)
    m_idx = bisect_right(cal.offsets, doy) - 1
    m_idx = max(0, min(m_idx, len(cal.months) - 1))
    day = doy - cal.offsets[m_idx] + 1
    return "%d年%d月%d日" % (year_idx + 1, m_idx + 1, day)


def _cron_label(cron):
    """把简单四段 cron（时辰 日 月 年）转成玩家可读周期，复杂表达式留空。"""
    parts = str(cron or "").split()
    if len(parts) != 4:
        return ""
    _, day, month, _ = parts
    day_txt = "月末" if day == "L" else ("%d日" % int(day) if day.isdigit() else "")
    if not day_txt:
        return ""
    if month == "*":
        return "每月" + day_txt
    if month.isdigit():
        return "每年%d月%s" % (int(month), day_txt)
    return ""


def _group_key(venue, venue_id):
    """GameplayContestGroup.ResolveKey(contest_group_id, venue.id)。"""
    group_id = _int((venue or {}).get("contest_group_id"))
    if group_id > 0:
        return group_id
    return -max(1, _int(venue_id))


def _group_finished(finished_map, group_key, occurrence):
    value = finished_map.get(str(group_key), _MISSING)
    if value is _MISSING:
        value = finished_map.get(group_key, _MISSING)
    if value is _MISSING or value is None:
        return False
    return _int(value, -1) == _int(occurrence, -2)


def _cell(row, items, notes, pos=0):
    item_id = row.get("item_id")
    has_item = bool(row.get("has_item")) if "has_item" in row else bool(item_id)
    info = items.get(str(item_id)) or {} if item_id is not None else {}
    if has_item and item_id and not info:
        notes["unknown_items"].add(str(item_id))
    raw_name = info.get("name") or "" if has_item else ""
    name = (raw_name or "未识别物品") if has_item else "空"
    return {
        "index": _int(row.get("index"), pos),
        "item_id": item_id,
        "has_item": has_item,
        "name": name,
        "raw_name": raw_name,
        "type": info.get("type") or "",
        "quality": info.get("quality"),
        "count": _int(row.get("item_count"), 1),
        "revealed": bool(row.get("revealed")),
        "show_quality": bool(row.get("show_quality")),
        "show_type": bool(row.get("show_type")),
    }


def _chest(raw, config_id, chests, items, notes):
    config = chests.get(str(config_id))
    if config is None:
        notes["unknown_chests"].add(str(config_id))
        config = {}
    raw_cells = raw.get("cells")
    if not isinstance(raw_cells, list):
        if "cells" not in raw:
            notes["chest_no_cells"] += 1
        raw_cells = []
    detail = [_cell(cell, items, notes, idx)
              for idx, cell in enumerate(raw_cells) if isinstance(cell, dict)]
    total_cells = _int(raw.get("total_cell_count")) or _int(config.get("cells"))
    cap = _int(raw.get("reveal_cap_ratio"), _int(config.get("reveal_cap")))
    # AuctionChestRuntime.ComputeRevealCap: min(cellCount, max(0, cellCount*ratio//100))
    cap_cells = min(total_cells, max(0, (total_cells * cap) // 100)) if total_cells > 0 and cap > 0 else 0
    raw_name = config.get("name") or ""
    return {
        "config_id": config_id,
        "name": raw_name or "未识别珍匣",
        "raw_name": raw_name,
        "cells": total_cells,
        "start_price": _int(raw.get("start_price")),
        "expected": _int(raw.get("expected_total_price"), _int(config.get("expected"))),
        "true_total": _int(raw.get("total_true_value")),
        "reveal_per_bid": _int(raw.get("reveal_per_bid"), _int(config.get("reveal_per_bid"))),
        "init_reveal": _int(raw.get("init_reveal_count"), _int(config.get("init_reveal"))),
        "cap": cap,
        "cap_cells": cap_cells,
        "detail": detail,
    }


def _item(raw, items, chests, notes):
    item_id = raw.get("item_id")
    info = items.get(str(item_id)) or {} if item_id is not None else {}
    if item_id and not info:
        notes["unknown_items"].add(str(item_id))
    chest = _chest(raw["chest"], raw.get("chest_config_id"), chests, items, notes) \
        if isinstance(raw.get("chest"), dict) else None
    if "true_value" not in raw or "base_price" not in raw:
        notes["missing_value"] += 1
    true_value = _int(raw.get("true_value"))
    base_price = _int(raw.get("base_price"))
    raw_name = (chest or {}).get("raw_name") or ("" if chest else (info.get("name") or ""))
    name = (chest or {}).get("name") or (info.get("name") or "未识别物品")
    return {
        "pool_entry_id": raw.get("pool_entry_id"),
        "item_id": item_id,
        "name": name,
        "raw_name": raw_name,
        "type": "珍匣" if chest else (info.get("type") or "未分类"),
        "quality": info.get("quality"),
        "quantity": _int(raw.get("quantity"), 1),
        "value_known": "true_value" in raw and "base_price" in raw,
        "true_value": true_value,
        "base_price": base_price,
        "ratio": round(float(true_value) / base_price, 2) if base_price else 0,
        "suggest_max": int(true_value * (1 - MARGIN)),
        "gap": true_value - base_price,
        "rarity": raw.get("item_rarity"),
        "finale": bool(raw.get("is_finale")),
        "sort_hint": _int(raw.get("sort_hint")),
        "chest": chest,
    }


def _note(has_player, has_component):
    if not has_player:
        return "还没有可用存档。"
    if not has_component:
        return "此存档没有拍卖会数据，可能游戏版本较旧或该功能尚未开放。"
    return ""


def _issues(notes, has_player, has_component, has_sessions):
    out = []
    if not has_player:
        return out
    if not has_component:
        out.append("未找到拍卖会数据字段，可能游戏版本较旧或该功能尚未开放。")
        return out
    if notes["unknown_venues"]:
        out.append("有 %d 个拍卖行未在配置中找到，名称显示为「未识别拍卖行」，配置可能已更新。"
                   % len(notes["unknown_venues"]))
    if notes["unknown_chests"]:
        out.append("有 %d 个珍匣配置未识别，名称显示为「未识别珍匣」，配置可能已更新。"
                   % len(notes["unknown_chests"]))
    if notes["unknown_items"]:
        out.append("有 %d 个物品未在配置中找到，名称显示为「未识别物品」，配置可能已更新。"
                   % len(notes["unknown_items"]))
    if notes["missing_value"]:
        out.append("有 %d 件拍品缺少参考价值字段，未给出出价建议。" % notes["missing_value"])
    if notes["empty_sessions"]:
        out.append("有 %d 个场次没有拍品数据，存档结构可能已更新。" % notes["empty_sessions"])
    return out


def _session_rank(s):
    # 同组同届的正本实例优先于保底/预览实例；有拍品数据优先。
    return (1 if s["items"] else 0, 1 if s["activity_id"] > 0 else 0)


def _schedule(venues, player_realm, cal, now):
    by_group = {}
    for v in venues:
        if not isinstance(v, dict):
            continue
        gid = _group_key(v, v.get("id"))
        cur = by_group.get(gid)
        if cur is None or (bool(v.get("cron")) and not cur.get("cron")):
            by_group[gid] = v
    out = []
    for gid, v in by_group.items():
        level = _int(v.get("realm_id"))
        cron = v.get("cron") or ""
        duration = _int(v.get("duration_days"))
        open_now, next_date, days = False, "", None
        if cal is not None and now is not None and cron and duration > 0:
            try:
                anchor, nxt = cron_window(cal, cron, now)
            except (ValueError, TypeError):
                anchor, nxt = None, None
            if anchor is not None:
                open_now = now < anchor + duration * cal.units
            if nxt is not None:
                next_date = _format_units(cal, nxt)
                days = cal.days_between(now, nxt)
        raw_name = v.get("name") or ""
        out.append({
            "group_key": gid,
            "venue_id": _int(v.get("id")),
            "venue_name": raw_name or "未识别拍卖行",
            "raw_name": raw_name,
            "venue_realm": level,
            "realm_name": "",
            "attend": level <= player_realm if level > 0 else True,
            "cron_label": _cron_label(cron),
            "duration_days": duration,
            "open_now": open_now,
            "next_date": next_date,
            "days": days,
        })
    out.sort(key=lambda s: (s["venue_realm"], s["venue_id"]))
    return out


def scan_auction(obj, meta, state=None):
    obj = obj if isinstance(obj, dict) else {}
    meta = meta if isinstance(meta, dict) else {}
    pm = obj.get("playerModel") if isinstance(obj.get("playerModel"), dict) else {}
    has_player = bool(pm)
    has_component = isinstance(pm.get("auction_component"), dict)
    auction = pm.get("auction_component") if has_component else {}
    notes = {"unknown_venues": set(), "unknown_chests": set(), "unknown_items": set(),
             "missing_value": 0, "empty_sessions": 0, "chest_no_cells": 0, "bad_keys": 0}
    combat = pm.get("combat") if isinstance(pm.get("combat"), dict) else {}
    layer = _int(combat.get("cultivate_layer_id"))
    player_realm = _realm_of(meta.get("phases"), layer)
    venue_list = meta.get("venues") if isinstance(meta.get("venues"), list) else []
    venues = {str(v.get("id")): v for v in venue_list if isinstance(v, dict)}
    chest_list = meta.get("chests") if isinstance(meta.get("chests"), list) else []
    chests = {str(c.get("id")): c for c in chest_list if isinstance(c, dict)}
    items_meta = meta.get("items") if isinstance(meta.get("items"), dict) else {}
    last_settle = _int(auction.get("last_settlement_time_units"))
    finished_map = auction.get("finished_by_group") \
        if isinstance(auction.get("finished_by_group"), dict) else {}
    cal = _calendar(meta)
    clock = obj.get("currentGameTime") if isinstance(obj.get("currentGameTime"), dict) else {}
    now = None
    if cal is not None and clock:
        clock_in = dict(clock)
        if clock_in.get("unit") is None:
            clock_in["unit"] = 1
        now = cal.time(clock_in)

    snaps = auction.get("generated_session_snapshots")
    snaps = snaps if isinstance(snaps, dict) else {}
    dedup, warnings = {}, []
    for key, snap in sorted(snaps.items(), key=lambda kv: str(kv[0])):
        if not isinstance(snap, dict):
            notes["bad_keys"] += 1
            continue
        venue_part, sep, occurrence_part = str(key).partition(":")
        try:
            if not sep:
                raise ValueError("missing separator")
            venue_id, occurrence = int(venue_part), int(occurrence_part)
        except (TypeError, ValueError):
            notes["bad_keys"] += 1
            continue
        venue = venues.get(str(venue_id))
        if venue is None:
            notes["unknown_venues"].add(str(venue_id))
            venue = {}
        group_key = _group_key(venue, venue_id)
        duration_days = _int(venue.get("duration_days"))
        window_end = (occurrence + duration_days * cal.units) \
            if (cal is not None and occurrence > 0 and duration_days > 0) else None
        expired = window_end is not None and now is not None and now >= window_end
        state_label = "finished" if (_group_finished(finished_map, group_key, occurrence) or expired) \
            else "current"
        level = _int(venue.get("realm_id"))
        raw_items = snap.get("items") if isinstance(snap.get("items"), list) else []
        raws = [raw for raw in raw_items if isinstance(raw, dict)]
        if not raws:
            notes["empty_sessions"] += 1
        items = [_item(raw, items_meta, chests, notes) for raw in raws]
        items.sort(key=lambda i: (i["sort_hint"], i["base_price"]))
        v_raw_name = venue.get("name") or ""
        session = {
            "key": str(key),
            "venue_id": venue_id,
            "venue_name": v_raw_name or "未识别拍卖行",
            "venue_raw_name": v_raw_name,
            "activity_id": _int(venue.get("activity_id")),
            "venue_realm": level,
            "occurrence": occurrence,
            "occurrence_date": _format_units(cal, occurrence),
            "group_key": group_key,
            "state": state_label,
            "attend": level <= player_realm if level > 0 else True,
            "same_realm": level == player_realm,
            "items": items,
            "worth": sum(1 for i in items if i["value_known"] and i["ratio"] >= 1.2),
            "total_value": sum(i["true_value"] for i in items if i["value_known"]),
            "total_start": sum(i["base_price"] for i in items if i["value_known"]),
        }
        dedup_key = (group_key, occurrence)
        prev = dedup.get(dedup_key)
        if prev is None or _session_rank(session) > _session_rank(prev):
            dedup[dedup_key] = session
    if notes["bad_keys"]:
        warnings.append("部分拍卖场次记录无法识别，已略过")
    sessions = sorted(dedup.values(),
                      key=lambda s: (s["state"] != "current", -s["occurrence"], s["venue_id"]))
    pending = auction.get("pending_consignments")
    pending_count = len(pending) if isinstance(pending, (dict, list)) else 0
    loans = meta.get("loans") if isinstance(meta.get("loans"), dict) else {}
    warnings.extend(_issues(notes, has_player, has_component, bool(sessions)))
    ban_until = _int(auction.get("ban_until_time_units"))
    ban_days = cal.days_between(now, ban_until) \
        if (cal is not None and now is not None and ban_until > now) else 0
    realms = meta.get("realms") or {}
    schedule = _schedule(venue_list, player_realm, cal, now)
    for row in schedule:
        row["realm_name"] = realms.get(str(row["venue_realm"])) or ""
    return {
        "available": has_component,
        "note": _note(has_player, has_component),
        "date_text": _format_units(cal, now) if now is not None else "",
        "character": {
            "name": pm.get("playerName") or "未命名",
            "layer": layer,
            "realm": player_realm,
            "realm_name": realms.get(str(player_realm)) or "未知境界",
        },
        "sessions": sessions,
        "current": [s for s in sessions if s["state"] == "current"],
        "history": [s for s in sessions if s["state"] == "finished"],
        "schedule": schedule,
        "ban": {"days": ban_days},
        "consign": {
            "earnings": _int(auction.get("last_consign_earnings")),
            "sold": _int(auction.get("last_consign_sold_count")),
            "unsold": _int(auction.get("last_consign_unsold_count")),
            "pending": pending_count,
            "last_settle": last_settle,
        },
        "loan": {"layer": layer, "max": _loan_for(loans, layer)},
        "warnings": warnings,
    }


scan = scan_auction


def meta(metadata):
    return metadata.get("auction") or {}


def enrich(module, meta_obj, state=None):
    module["venues"] = meta_obj.get("venues") or []
    module["chests"] = meta_obj.get("chests") or []
    module["tactics"] = meta_obj.get("tactics") or []
    module["hermits"] = meta_obj.get("hermits") or []
    module["loans"] = meta_obj.get("loans") or {}
    module["realms"] = meta_obj.get("realms") or {}
    module["phases"] = meta_obj.get("phases") or []
    module["pool"] = meta_obj.get("pool") or []
    return module


def summary(module):
    rows = module.get("rows") or {}
    if rows.get("available") is False:
        return "拍卖会：此存档暂无拍卖数据"
    current = rows.get("current") or []
    count = sum(len(s.get("items") or []) for s in current)
    worth = sum(s.get("worth") or 0 for s in current)
    return "拍卖会：本场 %d 场、%d 件拍品，值得跟 %d 件" % (len(current), count, worth)


def empty():
    return {
        "available": False,
        "note": "还没有可用存档。",
        "date_text": "",
        "character": {"name": "未命名", "layer": 0, "realm": 0, "realm_name": "凡人"},
        "sessions": [], "current": [], "history": [],
        "schedule": [], "ban": {"days": 0},
        "consign": {"earnings": 0, "sold": 0, "unsold": 0, "pending": 0, "last_settle": 0},
        "loan": {"layer": 0, "max": 0}, "warnings": [],
    }


def builtin_ok(data):
    return (isinstance(data, dict) and isinstance(data.get("venues"), list)
            and isinstance(data.get("items"), dict))
