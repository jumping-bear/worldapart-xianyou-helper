# -*- coding: utf-8 -*-
"""议事厅：配置表 → 内置快照 hall_meta.json。

口径均按 2026-12-23 反编译确认：
- 节日条目：tbhometopic（kind=1）由 HallFestival.tick → HallFestCalendar.At 读取；
  month/day 是游戏内日期，days 为 0 时使用 tbconstants.housing.HOME_FEST_DAYS（当前 15）。
- 活动玩法：HallFestival..cctor 把 play 1..5 映射为
  FestHongbao / FestRiddle / FestKite / FestDebate / FestCouplet；
  步骤标题与提示来自 tbstrconfig.housing 的 HOME_{HB,RD,KT,DB,CP}_STEP_N(_TIP) 键。
- 奖励说明：按各类 Fest*.Gain 的 String.Format 参数顺序填入配置值；
  模板缺失或新玩法未登记时留空，不回退显示带占位符的原文。
- 攻略数据：tbhomefestline 按 topic/kind 提供灯谜（kind=2）与对句（kind=7）素材；
  纸鸢（kind=4）局内会按姓名线索改写模板，不把静态表当固定答案。
- 历法：tbgametimemonth 给每月天数；GameTime.ToTotalDays 用 (year-1) 年 + 已过月 + (day-1)，
  与存档 hall.seat.day / 洞府 Buff.until 的绝对天数同一基准。
"""
import re

from meta_update import _int, _plain, _rows, _text

SNAPSHOT_SCHEMA = 2

# HallFestival..cctor: play 枚举 → FestPlay 实现类；仅用于取配置文案前缀，不是玩法白名单。
_PLAY_PREFIX = {1: "HB", 2: "RD", 3: "KT", 4: "DB", 5: "CP"}
_GAIN_KEY = {
    1: "HOME_FEST_GAIN_HB",
    2: "HOME_FEST_GAIN_RD",
    3: "HOME_FEST_GAIN_KT",
    4: "HOME_FEST_GAIN_DB",
    5: "HOME_FEST_GAIN_CP",
}
_STEP_RE = re.compile(r"^HOME_([A-Z]+)_STEP_(\d+)$")


def _rows_of(tables, key):
    value = tables.get(key)
    if isinstance(value, dict):
        value = value.get("rows") or value.get("data") or []
    return [row for row in _rows(value) if isinstance(row, dict)]


def _merge_constants(tables):
    merged = {}
    for key in sorted(tables):
        if key != "tbconstants" and not str(key).startswith("tbconstants."):
            continue
        for row in _rows_of(tables, key):
            merged.update(row)
    return merged


def _merge_strings(tables):
    merged = {}
    for key in sorted(tables):
        if key != "tbstrconfig" and not str(key).startswith("tbstrconfig."):
            continue
        for row in _rows_of(tables, key):
            for name, value in row.items():
                text = _text(value)
                if text:
                    merged[name] = text
    return merged


def _first_text(row, *keys):
    for key in keys:
        value = _text(row.get(key))
        if value:
            return value
    return ""


def _favor_tiers(constants):
    values = constants.get("HOME_FEST_GRADE_FAVOR")
    if isinstance(values, list) and values:
        return "/".join(str(_int(value)) for value in values)
    return ""


def _int_list(value):
    if not isinstance(value, list):
        return []
    return [_int(item) for item in value]


def _favor_list(constants):
    return _int_list(constants.get("HOME_FEST_GRADE_FAVOR"))


def _split_alts(text):
    return [part.strip() for part in re.split(r"[、,，/;；|]+", text or "") if part.strip()]


def _npc_name(raw, npcs):
    npc_id = _int(raw.get("npc"))
    return (npcs or {}).get(str(npc_id), "") if npc_id else ""


def _riddle_items(tables, topic_id, npcs):
    items, seen = [], set()
    for raw in _rows_of(tables, "tbhomefestline"):
        if str(raw.get("topic") or "") != topic_id or _int(raw.get("kind")) != 2:
            continue
        text = _plain(raw.get("text"))
        answer = _plain(raw.get("answer"))
        if not text or not answer:
            continue
        key = (text, answer)
        if key in seen:
            continue
        seen.add(key)
        alts = [item for item in _split_alts(_plain(raw.get("alts"))) if item != answer]
        item = {
            "text": text,
            "answer": answer,
            "alts": alts,
            "hint": _plain(raw.get("hint")),
            "npc": _npc_name(raw, npcs),
        }
        answer2 = _plain(raw.get("answer2"))
        if answer2:
            item["answer2"] = answer2
        items.append(item)
    return items


def _couplet_items(tables, topic_id, npcs):
    items, seen = [], set()
    for raw in _rows_of(tables, "tbhomefestline"):
        if str(raw.get("topic") or "") != topic_id or _int(raw.get("kind")) != 7:
            continue
        text = _plain(raw.get("text"))
        refs = [ref for ref in (_plain(raw.get("answer")), _plain(raw.get("answer2"))) if ref]
        if not text or not refs:
            continue
        key = (text, tuple(refs))
        if key in seen:
            continue
        seen.add(key)
        items.append({"text": text, "refs": refs, "npc": _npc_name(raw, npcs)})
    return items


def _guide(play, raw, tables, npcs, constants):
    """给攻略视图用的结构化数据；数值全部来自配置，不写死档位或收益。"""
    if play == 1:
        return {
            "type": "hongbao",
            "small": _int(raw.get("hbSmall")),
            "big": _int(raw.get("hbBig")),
            "tiers": [value for value in _int_list(raw.get("hbTiers")) if value > 0],
            "favors": _int_list(constants.get("HOME_FEST_HB_FAVOR")),
        }
    if play == 2:
        return {
            "type": "riddle",
            "tries": _int(constants.get("HOME_FEST_TRIES")),
            "exp_percent": _int(raw.get("npcExpPercent")),
            "favor": _favor_list(constants),
            "items": _riddle_items(tables, str(raw.get("id") or ""), npcs),
        }
    if play == 3:
        return {
            "type": "kite",
            "wisdom": _int_list(raw.get("wisdom")),
            "favor": _favor_list(constants),
        }
    if play == 4:
        return {
            "type": "debate",
            "agree_favor": _int(raw.get("agreeFavor")),
            "both_favor": _int(constants.get("HOME_FEST_DB_BOTH_FAVOR")),
            "rounds": _int(raw.get("debateRounds")),
        }
    if play == 5:
        return {
            "type": "couplet",
            "favor": _favor_list(constants),
            "items": _couplet_items(tables, str(raw.get("id") or ""), npcs),
        }
    return {}


def _format(template, args):
    """按 String.Format 的参数顺序填值；模板不完整时不返回带 {n} 的原文。"""
    if not template:
        return ""
    try:
        return template.format(*args)
    except (IndexError, KeyError, ValueError):
        return ""


def _steps(prefix, strings, topic, constants):
    numbered = []
    for key in strings:
        match = _STEP_RE.match(key)
        if match and match.group(1) == prefix:
            numbered.append(int(match.group(2)))
    out = []
    for index in sorted(numbered):
        title = strings.get("HOME_%s_STEP_%d" % (prefix, index), "")
        if not title:
            continue
        tip = strings.get("HOME_%s_STEP_%d_TIP" % (prefix, index), "")
        if tip:
            args = []
            if prefix == "HB":
                tiers = topic.get("hbTiers") or []
                if index == 2:
                    args = [_int(topic.get("hbSmall"))]
                elif index == 3:
                    args = [tiers[0] if len(tiers) > 0 else "",
                            tiers[1] if len(tiers) > 1 else ""]
            elif prefix == "RD" and index == 2:
                args = [_int(constants.get("HOME_FEST_TRIES"))]
            if args:
                tip = _format(tip, args)
            if re.search(r"\{\d+\}", tip):
                tip = ""
        out.append({"title": title, "tip": tip})
    return out


def _gain_text(play, topic, strings, constants, favor):
    template = strings.get(_GAIN_KEY.get(play, ""), "")
    if not template:
        return ""
    if play == 1:
        favor_values = constants.get("HOME_FEST_HB_FAVOR")
        tiers = topic.get("hbTiers")
        if isinstance(favor_values, list) and len(favor_values) >= 3 \
                and isinstance(tiers, list) and len(tiers) >= 2:
            return _format(template, [
                favor_values[0], favor_values[1], favor_values[2], tiers[0], tiers[1],
            ])
    elif play == 2:
        return _format(template, [_int(topic.get("npcExpPercent")), favor])
    elif play == 3:
        wisdom = topic.get("wisdom")
        if isinstance(wisdom, list) and len(wisdom) >= 2:
            return _format(template, [wisdom[0], wisdom[1], favor])
    elif play == 4:
        return _format(template, [_int(topic.get("agreeFavor")),
                                  _int(constants.get("HOME_FEST_DB_BOTH_FAVOR"))])
    elif play == 5:
        mult = _int(topic.get("houseMult")) / 1000.0
        mult_text = ("%.2f" % mult).rstrip("0").rstrip(".")
        return _format(template, [
            _text(topic.get("houseBuff")), _int(topic.get("houseDays")), mult_text, favor,
        ])
    return ""


def _month_days(tables):
    pairs = {}
    for row in _rows_of(tables, "tbgametimemonth"):
        month = _int(row.get("id"))
        days = _int(row.get("dayCnt"))
        if month > 0 and days > 0:
            pairs[month] = days
    if not pairs:
        return []
    out = []
    for month in range(1, max(pairs) + 1):
        out.append(pairs.get(month, 30))
    return out


def _hall_building(tables, strings):
    hall_name = strings.get("HOME_NAME_HALL") or "议事厅"
    space_ids = {
        _int(row.get("id")) for row in _rows_of(tables, "tbspace")
        if _text(row.get("spaceName")) == hall_name and _int(row.get("id"))
    }
    if not space_ids:
        return None
    for row in _rows_of(tables, "tbhomebuilding"):
        if _int(row.get("space")) in space_ids and _int(row.get("building")):
            return _int(row.get("building"))
    return None


def build(tables):
    strings = _merge_strings(tables)
    constants = _merge_constants(tables)
    default_days = _int(constants.get("HOME_FEST_DAYS"))
    favor = _favor_tiers(constants)
    month_days = _month_days(tables)
    npcs = {}
    for row in _rows_of(tables, "tbnpcbasecfg"):
        npc_id = _int(row.get("id"))
        name = _text(row.get("npcName"))
        if npc_id and name:
            npcs[str(npc_id)] = name

    topics = []
    for raw in _rows_of(tables, "tbhometopic"):
        if _int(raw.get("kind"), 1) != 1:
            continue
        topic_id = str(raw.get("id") or "").strip()
        if not topic_id:
            continue
        play = _int(raw.get("play"))
        name = _first_text(raw, "name", "seal") or "未命名节日"
        play_name = _first_text(raw, "playName") or ""
        prefix = _PLAY_PREFIX.get(play, "")
        house_name = _text(raw.get("houseBuff"))
        house_days = _int(raw.get("houseDays"))
        house_mult = _int(raw.get("houseMult"))
        days = _int(raw.get("days"))
        effective_days = days if days > 0 else default_days
        topics.append({
            "id": topic_id,
            "name": name,
            "seal": _text(raw.get("seal")) or name,
            "brief": _plain(raw.get("brief")),
            "theme": _plain(raw.get("theme")),
            "month": _int(raw.get("month")),
            "day": _int(raw.get("day")),
            "days": effective_days,
            "play": play,
            "play_name": play_name or "节日活动",
            "steps": _steps(prefix, strings, raw, constants) if prefix else [],
            "gain": _gain_text(play, raw, strings, constants, favor),
            "guide": _guide(play, raw, tables, npcs, constants) if prefix else {},
            "house": ({"name": house_name, "days": house_days, "mult": house_mult}
                      if house_name or house_days or house_mult else None),
        })
    topics.sort(key=lambda item: (item["month"], item["day"], item["id"]))

    return {
        "schema": SNAPSHOT_SCHEMA,
        "default_days": default_days,
        "month_days": month_days,
        "hall_building": _hall_building(tables, strings),
        "topics": topics,
        "npcs": npcs,
    }
