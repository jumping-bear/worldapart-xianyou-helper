# -*- coding: utf-8 -*-
"""议事厅扫描：按游戏内日期定位当前/下一个节日，并读取本轮状态与洞府加成。

前置口径：
- 存档 playerModel.homestead.topic.fest 保存 done（TOPIC@year）、cur、house、pendingRewards、kiteWisdom；
- homestead.levels 按建筑编号保存等级；
- 日期换算与 GameTime.ToTotalDays 一致：年份从 1 起、每月天数取 tbgametimemonth、day 从 1 起；
- HallFestCalendar.At 在多个节日窗口重叠时取开始更晚的那个，因此前一个节日的有效窗口
  会被后开启的节日截断（如春节 1/1 持续 15 日，但 1/15 元宵开启后春节实际只到 1/14）。
"""
import os

from meta_update import _int, _plain


def _pick(mapping, *keys, default=None):
    if not isinstance(mapping, dict):
        return default
    for key in keys:
        if key in mapping and mapping.get(key) is not None:
            return mapping.get(key)
    return default


def _day_index(year, month, day, month_days):
    if year < 1 or not month_days or month < 1 or month > len(month_days):
        return None
    if day < 1 or day > month_days[month - 1]:
        return None
    return (year - 1) * sum(month_days) + sum(month_days[:month - 1]) + day - 1


def _done_index(done):
    by_topic = {}
    for key in done or []:
        text = str(key or "")
        if "@" not in text:
            continue
        topic_id, year_text = text.rsplit("@", 1)
        try:
            year = int(year_text)
        except (TypeError, ValueError):
            continue
        if topic_id and year > 0:
            by_topic.setdefault(topic_id, []).append(year)
    return by_topic


def _names_from_participants(raw, npcs):
    ids = raw if isinstance(raw, list) else []
    names = []
    for value in ids:
        name = (npcs or {}).get(str(_int(value)))
        if name and name not in names:
            names.append(name)
    return len(ids), names


def _pending_counts(raw):
    groups = 0
    items = 0
    if not isinstance(raw, dict):
        return groups, items
    for bucket in raw.values():
        if not isinstance(bucket, dict):
            continue
        groups += 1
        for value in bucket.values():
            items += max(0, _int(value))
    return groups, items


def _month_day(day_of_year, month_days):
    if not month_days:
        return None, None
    total = sum(month_days)
    if total <= 0:
        return None, None
    offset = day_of_year % total
    for index, count in enumerate(month_days, 1):
        if offset < count:
            return index, offset + 1
        offset -= count
    return None, None


def meta(metadata):
    data = metadata.get("hall") or {}
    if isinstance(data, dict) and data.get("topics") is not None:
        return data
    return {"schema": 2, "topics": [], "month_days": [], "default_days": 0,
            "npcs": {}, "hall_building": None}


def prepare(game_dir):
    return None


def scan(obj, meta_obj, state=None):
    obj = obj or {}
    meta_obj = meta_obj or {}
    player = obj.get("playerModel") or {}
    homestead = player.get("homestead") or {}
    fest = ((homestead.get("topic") or {}).get("fest") or {})
    hall = homestead.get("hall") or {}
    now = obj.get("currentGameTime") or {}
    warnings = []

    year = _int(now.get("year"))
    month = _int(now.get("month"))
    day = _int(now.get("day"))
    month_days = [max(1, _int(value)) for value in (meta_obj.get("month_days") or [])]
    year_days = sum(month_days) if month_days else 0
    today = _day_index(year, month, day, month_days) if year and month_days else None
    if today is None:
        warnings.append("尚未读取到游戏内日期，无法计算节日倒计时")
    game = None
    if year or month or day:
        game = {"year": year, "month": month, "day": day,
                "total_day": today, "date_text": "%d年%d月%d日" % (year, month, day)}

    done_set = {str(value) for value in (fest.get("done") or []) if value is not None}
    done_by_topic = _done_index(fest.get("done") or [])
    default_days = _int(meta_obj.get("default_days"))
    npcs = meta_obj.get("npcs") or {}

    cur = fest.get("cur") if isinstance(fest.get("cur"), dict) else None
    cur_topic = str(_pick(cur, "topicId", "TopicId", "topic_id", "tid", default="") or "")
    if not cur_topic and cur:
        cur_topic = str(_pick(cur, "id", "Id", default="") or "").split("@", 1)[0]
    cur_id, cur_names = _names_from_participants(
        _pick(cur, "participants", "Participants", default=[]), npcs) if cur else (0, [])
    cur_summary = _plain(_pick(cur, "sum", "Sum", "summary", "Summary", default="")) if cur else ""
    cur_done = bool(_pick(cur, "done", "Done", default=False)) if cur else False

    pending_groups, pending_items = _pending_counts(fest.get("pendingRewards"))
    kite_raw = _pick(fest, "kiteWisdom", "pendingKiteWisdom", "KiteWisdom", default={})
    kite_count = 0
    kite_total = 0
    kite_names = []
    if isinstance(kite_raw, dict):
        for key, value in kite_raw.items():
            amount = _int(value)
            if amount <= 0:
                continue
            kite_count += 1
            kite_total += amount
            name = (npcs or {}).get(str(_int(key)))
            if name and name not in kite_names:
                kite_names.append(name)

    rows = []
    for topic in meta_obj.get("topics") or []:
        if not isinstance(topic, dict):
            continue
        topic_id = str(topic.get("id") or "")
        if not topic_id:
            continue
        row = dict(topic)
        t_month = _int(topic.get("month"))
        t_day = _int(topic.get("day"))
        t_days = _int(topic.get("days")) or default_days
        start = _day_index(year, t_month, t_day, month_days) if today is not None else None
        nominal_end = start + t_days if start is not None else None
        next_start = (_day_index(year + 1, t_month, t_day, month_days)
                      if today is not None else None)
        done_this_year = bool(year) and ("%s@%d" % (topic_id, year)) in done_set
        row.update({
            "start": start, "nominal_end": nominal_end, "next_start": next_start,
            "_span_days": t_days,
            "done_this_year": done_this_year,
            "last_done_year": max(done_by_topic.get(topic_id) or []) if done_by_topic.get(topic_id) else None,
        })
        row["_start"] = start if start is not None else 10 ** 9
        if cur_topic == topic_id and cur:
            row["cur"] = {
                "done": cur_done,
                "participant_count": cur_id,
                "participants": cur_names,
                "summary": cur_summary,
            }
        rows.append(row)

    # 后开启且与前一节日窗口重叠的节日会把前一节日顶掉：有效结束日取更早的截断点。
    spans = []
    for row in rows:
        if row.get("start") is not None and row.get("nominal_end") is not None:
            spans.append((row["start"], row["nominal_end"]))
        if row.get("next_start") is not None:
            spans.append((row["next_start"], row["next_start"] + row["_span_days"]))
    for row in rows:
        start = row.get("start")
        nominal_end = row.get("nominal_end")
        if start is None or nominal_end is None:
            row["end"] = None
            row["effective_days"] = row["_span_days"]
            row["effective_end_month"] = _int(row.get("month"))
            row["effective_end_day"] = _int(row.get("day"))
            row["_raw_active"] = False
            continue
        cuts = [other_start for other_start, _other_end in spans
                if start < other_start < nominal_end]
        end = min([nominal_end] + cuts)
        effective_days = max(1, end - start)
        start_offset = sum(month_days[:max(0, _int(row.get("month")) - 1)]) + max(0, _int(row.get("day")) - 1)
        end_month, end_day = _month_day(start_offset + effective_days - 1, month_days)
        if end_month is None:
            end_month, end_day = _int(row.get("month")), _int(row.get("day"))
        row["end"] = end
        row["effective_days"] = effective_days
        row["effective_end_month"] = end_month
        row["effective_end_day"] = end_day
        row["_raw_active"] = bool(start <= today < end)

    # 同一时刻只保留 HallFestCalendar.At 选中的窗口：多个重叠时开始更晚者优先。
    active_rows = [row for row in rows if row.get("_raw_active")]
    active_row = max(active_rows, key=lambda item: item["_start"]) if active_rows else None

    for row in rows:
        if row is not active_row:
            row["active"] = False
        else:
            row["active"] = True
        if today is None or row["start"] is None:
            status = "unknown"
            days_left = 0
            days_until = 0
            next_year = False
        else:
            start, end = row["start"], row["end"]
            if row["active"]:
                days_left = max(0, end - today)
            else:
                days_left = 0
            if today < start:
                days_until = start - today
                next_year = False
            else:
                days_until = max(0, (row["next_start"] if row["next_start"] is not None else start) - today)
                next_year = True
            if row["done_this_year"]:
                status = "done"
            elif row["active"]:
                status = "active"
            elif today < start:
                status = "upcoming"
            else:
                status = "past"
        row["status"] = status
        row["days_left"] = days_left
        row["days_until"] = days_until
        row["next_year"] = next_year
        row.pop("_raw_active", None)
        row.pop("_start", None)
        row.pop("_span_days", None)
        row.pop("start", None)
        row.pop("nominal_end", None)
        row.pop("end", None)
        row.pop("next_start", None)
        play = _int(row.get("play"))
        reminders = []
        if play == 3 and kite_count:
            reminders.append({"type": "kite_wisdom", "count": kite_count,
                              "total": kite_total, "names": kite_names})
        if play == 5 and pending_items:
            reminders.append({"type": "pending_rewards", "groups": pending_groups,
                              "items": pending_items})
        if reminders:
            row["reminders"] = reminders

    # rows 中元素与循环里的 row 是同一批字典，已带上计算后的状态。
    rows.sort(key=lambda item: (_int(item.get("month")), _int(item.get("day")), str(item.get("id") or "")))

    upcoming = [row for row in rows if row["status"] == "upcoming"]
    next_row = min(upcoming, key=lambda item: item["days_until"]) if upcoming else None
    if next_row is None and today is not None:
        later = [row for row in rows if not row["active"] and row["status"] != "unknown"]
        next_row = min(later, key=lambda item: item["days_until"]) if later else None

    current = None
    if active_row is not None:
        current = {
            "topic_id": active_row.get("id"), "name": active_row.get("name"),
            "play_name": active_row.get("play_name"), "status": active_row.get("status"),
            "days_left": active_row.get("days_left"), "done_this_year": active_row.get("done_this_year"),
        }
        if active_row.get("cur"):
            current.update(active_row.get("cur"))
    next_info = None
    if next_row is not None:
        next_info = {
            "topic_id": next_row.get("id"), "name": next_row.get("name"),
            "play_name": next_row.get("play_name"), "month": next_row.get("month"),
            "day": next_row.get("day"), "days_until": next_row.get("days_until"),
            "next_year": next_row.get("next_year"),
        }

    house_raw = fest.get("house") if isinstance(fest.get("house"), dict) else None
    house = None
    if house_raw:
        until = _int(_pick(house_raw, "until", "Until", "u"))
        mult = _int(_pick(house_raw, "mult", "Mult", "m"))
        topic_text = _plain(_pick(house_raw, "topic", "Topic", default=""))
        topic_id = str(_pick(house_raw, "topicId", "TopicId", "topic_id", "tid", default="") or "")
        name = topic_text
        for row in rows:
            house_cfg = row.get("house") or {}
            if (topic_id and str(row.get("id")) == topic_id) \
                    or (topic_text and (str(row.get("id")) == topic_text
                                        or house_cfg.get("name") == topic_text)):
                name = house_cfg.get("name") or row.get("name") or name
                if not mult:
                    mult = _int(house_cfg.get("mult"))
                break
        days_left = max(0, until - today) if until and today is not None else 0
        if days_left > 0:
            house = {"name": name or "洞府加成", "mult": round(mult / 1000.0, 3),
                     "days_left": days_left, "until": until}

    stats = {
        "total": len(rows),
        "done_this_year": len([row for row in rows if row["done_this_year"]]),
        "active": len([row for row in rows if row["active"]]),
        "upcoming": len([row for row in rows if row["status"] == "upcoming"]),
        "past": len([row for row in rows if row["status"] == "past"]),
        "pending_groups": pending_groups,
        "pending_items": pending_items,
    }
    hall_level = None
    building = meta_obj.get("hall_building")
    levels = homestead.get("levels") if isinstance(homestead.get("levels"), dict) else {}
    if building is not None:
        value = levels.get(building, levels.get(str(building)))
        if value is not None:
            hall_level = _int(value)
    if cur and cur_topic and not any(str(row.get("id")) == cur_topic for row in rows):
        warnings.append("当前节日活动不在配置的节日列表中，可能已随游戏版本调整")

    return {
        "schema": 1,
        "game": game,
        "hall_level": hall_level,
        "topics": rows,
        "current": current,
        "next": next_info,
        "house": house,
        "pending": {"groups": pending_groups, "items": pending_items,
                    "kite_wisdom_count": kite_count, "kite_wisdom_total": kite_total,
                    "kite_wisdom_names": kite_names},
        "stats": stats,
        "warnings": warnings,
        "default_days": default_days,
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
    stats = rows.get("stats") or {}
    total = _int(stats.get("total"))
    done = _int(stats.get("done_this_year"))
    parts = ["议事厅：%d 个节日，今年已过节 %d/%d" % (total, done, total)]
    current = rows.get("current") or {}
    nxt = rows.get("next") or {}
    if current.get("name"):
        tail = "（已过节）" if current.get("done_this_year") or current.get("status") == "done" else ""
        parts.append("当前 %s%s，活动期还剩 %d 日" % (
            current.get("name"), tail, _int(current.get("days_left"))))
    elif nxt.get("name"):
        parts.append("下一个 %s（%d 天后）" % (nxt.get("name"), _int(nxt.get("days_until"))))
    house = rows.get("house") or {}
    if house.get("name"):
        parts.append("洞府效果「%s」剩 %d 日" % (house.get("name"), _int(house.get("days_left"))))
    pending = _int((rows.get("pending") or {}).get("items"))
    if pending:
        parts.append("待领奖励 %d 件" % pending)
    kite_total = _int((rows.get("pending") or {}).get("kite_wisdom_total"))
    if kite_total:
        parts.append("待结算悟性 %d 点" % kite_total)
    return "；".join(parts)
