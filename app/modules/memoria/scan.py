# -*- coding: utf-8 -*-
"""留影石扫描：存档里的忆海收录、已看标记与故交往事时间线。"""
import datetime
import json
import os
import re
from functools import lru_cache

# 头像快照由 avatars.py 单独导出；缺失时页面退回首字头像
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
_AVATARS_FILE = os.path.join(_ROOT, "memoria_avatars_meta.json")

# 存档 stats 的键 → 展示文案（对应 tbmemoriabondtype.stat）
STAT_LABELS = {"1": "传音", "2": "切磋", "3": "赠礼", "4": "托付", "5": "买卖", "6": "受赠"}

# 存档 questComponent.quests[id].state：与 acquire._QUEST_STATE_LABELS 同源，未知状态不显示裸数字
QUEST_STATES = {1: "进行中", 2: "已完成", 3: "已提交", 5: "已放弃", 6: "待提交"}

# {0} 无法解析时的降级名词，避免出现「」空壳
FALLBACK_ARG = {
    1: "一件物品", 2: "一桩事", 3: "某个交情", 4: "一段留影", 5: "一场胜负",
    6: "一场赛事", 7: "一场劫难", 8: "一门功法", 9: "旧事", 10: "新的境界",
    11: "一头妖兽",
}

_DATE_BASE = datetime.datetime(1, 1, 1)
_MAX_TICKS = 3000000000000000000  # 约公元 9500 年，超出视为异常值


def _int(value, default=None):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _date(ticks):
    ticks = _int(ticks)
    if not ticks or ticks <= 0 or ticks >= _MAX_TICKS:
        return ""
    try:
        return (_DATE_BASE + datetime.timedelta(microseconds=ticks // 10)).strftime("%Y-%m-%d")
    except (OverflowError, ValueError):
        return ""


def _int_map(raw):
    result = {}
    if not isinstance(raw, dict):
        return result
    for key, value in raw.items():
        key_int = _int(key)
        value_int = _int(value)
        if key_int is None or value_int is None:
            continue
        result[key_int] = value_int
    return result


def _int_set(raw):
    result = set()
    for value in raw or []:
        value_int = _int(value)
        if value_int is not None:
            result.add(value_int)
    return result


@lru_cache(maxsize=1)
def _load_avatars():
    """读导出阶段生成的头像快照；文件缺失或损坏时静默退回首字头像。"""
    try:
        with open(_AVATARS_FILE, encoding="utf-8-sig") as handle:
            raw = json.load(handle)
    except (OSError, ValueError):
        return {}, {}
    if not isinstance(raw, dict):
        return {}, {}
    images = raw.get("avatars") if isinstance(raw.get("avatars"), dict) else {}
    icons = raw.get("icons") if isinstance(raw.get("icons"), dict) else {}
    clean_images = {str(key): value for key, value in images.items()
                    if isinstance(value, str) and value.startswith("data:image/")}
    clean_icons = {str(key): str(value) for key, value in icons.items()}
    return clean_images, clean_icons


def _avatar_for(npc_id):
    images, icons = _load_avatars()
    key = icons.get(str(npc_id))
    if key:
        return images.get(key, "")
    # 兼容旧版「NPC id 直接作 key」的头像快照
    return images.get(str(npc_id), "")


def _resolve_arg(kind, arg, names):
    """把 bond 记录的 arg 还原成可读名称；解析不到返回空串。"""
    key = str(_int(arg, arg))
    if kind in (1, 8):
        return (names.get("item") or {}).get(key) or ""
    if kind == 2:
        return (names.get("quest") or {}).get(key) or ""
    if kind == 3:
        return (names.get("intimacy") or {}).get(key) or ""
    if kind == 6:
        return (names.get("tournament") or {}).get(key) or ""
    if kind == 9:
        return (names.get("npc") or {}).get(key) or ""
    if kind == 10:
        return ((names.get("realm") or {}).get(key)
                or (names.get("phase") or {}).get(key) or "")
    if kind == 11:
        return (names.get("monster") or {}).get(key) or ""
    return ""


def _bond_text(bond_type, npc_name, arg, names):
    text = (bond_type.get("text") or "").strip()
    if not text:
        return ""
    text = text.replace("{ta}", npc_name)
    if "{0}" in text:
        value = _resolve_arg(_int(bond_type.get("arg"), 0), arg, names)
        if not value:
            value = FALLBACK_ARG.get(_int(bond_type.get("arg"), 0), "此事")
        text = text.replace("{0}", value)
    text = re.sub(r"[，、]{2,}", "，", text).strip(" ，、。")
    return text


def _day_text(day):
    return ("第 %d 天" % day) if day and day > 0 else "往昔某日"


def _friend_rows(mem, meta_obj):
    names = (meta_obj.get("names") or {})
    bond_types = (meta_obj.get("bond_types") or {})
    cast = (meta_obj.get("cast") or {})
    logs = mem.get("bond_logs") or {}
    rows = []
    for key, slot in logs.items():
        npc_id = _int(key)
        if npc_id is None or not isinstance(slot, dict):
            continue
        npc_key = str(npc_id)
        name = ((names.get("npc") or {}).get(npc_key)
                or (cast.get(npc_key) or {}).get("name") or "未识别角色")
        grouped, total = {}, 0
        for record in slot.get("records") or []:
            if not isinstance(record, dict):
                continue
            type_id = _int(record.get("type"))
            bond_type = bond_types.get(str(type_id))
            if not bond_type:
                continue
            text = _bond_text(bond_type, name, record.get("arg"), names)
            if not text:
                continue
            day = _int(record.get("day"), 0)
            merge_key = (type_id, str(record.get("arg")), day)
            if merge_key in grouped:
                grouped[merge_key]["n"] += 1
            else:
                grouped[merge_key] = {"day": day, "text": text, "n": 1}
            total += 1
        if not grouped:
            continue
        records = sorted(grouped.values(), key=lambda item: (-item["day"], item["text"]))
        for record in records:
            record["day_text"] = _day_text(record["day"])
        stats = []
        raw_stats = slot.get("stats") if isinstance(slot.get("stats"), dict) else {}
        for stat_key, label in STAT_LABELS.items():
            count = _int(raw_stats.get(stat_key), 0) or 0
            if count > 0:
                stats.append({"key": stat_key, "label": label, "value": count})
        latest = max((record["day"] for record in records), default=0)
        rows.append({
            "npc": npc_id, "name": name,
            "title": (cast.get(npc_key) or {}).get("title", ""),
            "avatar": _avatar_for(npc_id),
            "count": total, "merged": len(records),
            "latest": latest, "latest_text": _day_text(latest),
            "stats": stats, "records": records,
        })
    rows.sort(key=lambda row: (-row["latest"], row["name"]))
    return rows


def _quest_states(player):
    saved = (player.get("questComponent") or {}).get("quests") or {}
    states = {}
    if isinstance(saved, dict):
        for key, value in saved.items():
            key_int = _int(key)
            if key_int is None or not isinstance(value, dict):
                continue
            state = _int(value.get("state"), None)
            if state is not None:
                states[key_int] = state
    return states


def _quest_cg_module(meta_obj, player, unlocked, viewed):
    """「红尘」（cat=4）扫描：收录/未看直接读 memoria.unlocked / viewed（游戏 SyncQuestCgs 写入）。"""
    qc_meta = meta_obj.get("quest_cg") or {}
    labels = qc_meta.get("labels") or {}
    cast = meta_obj.get("cast") or {}
    npc_names = (meta_obj.get("names") or {}).get("npc") or {}
    qstates = _quest_states(player)
    chains_out = []
    for chain in qc_meta.get("chains") or []:
        if not isinstance(chain, dict):
            continue
        npc_id = _int(chain.get("npc"), 0) or 0
        npc_key = str(npc_id)
        profile = cast.get(npc_key) or {}
        npc_name = profile.get("name") or npc_names.get(npc_key) or "未识别角色"
        raw_nodes = chain.get("nodes") or []
        by_id = {n.get("id"): n for n in raw_nodes if isinstance(n, dict)}
        nodes_out = []
        for node in raw_nodes:
            if not isinstance(node, dict):
                continue
            node_id = node.get("id")
            got = node_id in unlocked
            seen = bool(got) and node_id in viewed
            quest_id = _int(node.get("quest"), 0) or 0
            quest_name = node.get("quest_name") or ""
            hint = ""
            if not got:
                if quest_name:
                    state_label = (QUEST_STATES.get(qstates.get(quest_id), "")
                                   if quest_id in qstates else "未接取")
                    # 标题本身已是任务名时不再重复「任务「同名」」，只保留进度状态
                    title = node.get("title") or ""
                    if title and title != quest_name:
                        hint = "任务「%s」%s" % (
                            quest_name, "· " + state_label if state_label else "")
                    else:
                        hint = state_label
                elif (node.get("option_label") or node.get("dlg_only")) and by_id.get(node.get("parent")):
                    parent_title = (by_id.get(node.get("parent")) or {}).get("title") or ""
                    if parent_title:
                        hint = "出自「%s」" % parent_title
            nodes_out.append({
                "id": node_id,
                "parent": _int(node.get("parent"), 0) or 0,
                "title": node.get("title") or "未识别剧情",
                "option_label": node.get("option_label") or "",
                "summary": node.get("summary") or "",
                "quote": node.get("quote") or "",
                "got": got,
                "viewed": seen,
                "date": _date(unlocked.get(node_id)) if got else "",
                "hint": hint,
            })
        total = len(nodes_out)
        got_count = sum(1 for item in nodes_out if item["got"])
        viewed_count = sum(1 for item in nodes_out if item["viewed"])
        terminal_quest = _int(chain.get("terminal_quest"), 0) or 0
        # 对齐 BuildChain：terminal_quest_id 任务 state==3（已提交）即「此篇已终」
        done = bool(terminal_quest and qstates.get(terminal_quest) == 3)
        chains_out.append({
            "id": chain.get("id"),
            "title": chain.get("title") or "未识别篇章",
            "sub_group": _int(chain.get("sub_group"), 0) or 0,
            "npc": npc_id,
            "npc_name": npc_name,
            "npc_title": profile.get("title") or "",
            "avatar": _avatar_for(npc_id),
            "sort": _int(chain.get("sort"), 0) or 0,
            "done": done,
            "started": got_count > 0,
            "got": got_count,
            "total": total,
            "viewed": viewed_count,
            "unseen": max(0, got_count - viewed_count),
            "nodes": nodes_out,
        })
    stats = {
        "got": sum(row["got"] for row in chains_out),
        "total": sum(row["total"] for row in chains_out),
        "viewed": sum(row["viewed"] for row in chains_out),
        "unseen": sum(row["unseen"] for row in chains_out),
        "done_chains": sum(1 for row in chains_out if row["done"]),
        "started_chains": sum(1 for row in chains_out if row["started"]),
        "total_chains": len(chains_out),
    }
    return {"labels": labels, "chains": chains_out}, stats


def scan_memoria(obj, meta_obj):
    meta_obj = meta_obj or {}
    player = (obj or {}).get("playerModel") or {}
    mem = player.get("memoria") or {}
    unlocked = _int_map(mem.get("unlocked"))
    viewed = _int_set(mem.get("viewed"))
    dao = _int_set(((player.get("npc_dao_ally") or {}).get("npc_ids")))
    cast = meta_obj.get("cast") or {}
    # NPC 每月只保留一个“特殊互动入口”，留影石也是其中之一。
    # special_sub_id 就是当前激活入口的 subId；worldStatus==2（已退隐/寿元已尽）无可用入口。
    runtime = {}
    records = (obj or {}).get("npcs")
    for record in records.values() if isinstance(records, dict) else ():
        if not isinstance(record, dict):
            continue
        npc_id = _int(record.get("npcCfgId"))
        if not npc_id or _int(record.get("worldStatus")) == 2:
            continue
        runtime[npc_id] = record

    # 官方是否给该角色做了结缘影像（cat=2）；有留影不等于有结缘动画，需由配置派生
    bond_npcs = {entry.get("npc") for entry in (meta_obj.get("entries") or [])
                 if isinstance(entry, dict) and entry.get("cat") == 2}
    shooting, bonds, adventure = {}, [], []
    for entry in meta_obj.get("entries") or []:
        if not isinstance(entry, dict):
            continue
        entry_id = entry.get("id")
        npc_id = entry.get("npc") or 0
        got = entry_id in unlocked
        seen = bool(got) and entry_id in viewed
        row = {
            "id": entry_id, "cat": entry.get("cat"), "npc": npc_id,
            "title": entry.get("title") or "", "hint": entry.get("hint") or "",
            "sort": entry.get("sort") or 0,
            "unlock": entry.get("unlock") or {},
            "got": got, "viewed": seen, "date": _date(unlocked.get(entry_id)) if got else "",
        }
        category = entry.get("cat")
        if category == 1:
            npc_key = str(npc_id)
            profile = cast.get(npc_key) or {}
            card = shooting.get(npc_key)
            if card is None:
                card = shooting[npc_key] = {
                    "npc": npc_id,
                    "name": profile.get("name") or "未识别角色",
                    "title": profile.get("title", ""),
                    "avatar": _avatar_for(npc_id),
                    "gender": profile.get("gender", 0),
                    "pet": bool(profile.get("pet")),
                    "bond": npc_id in bond_npcs,
                    "layer": profile.get("layer", ""),
                    "segs": [], "total": 0, "got": 0, "viewed": 0, "last": "",
                    "reachable": 0, "blocked": 0,
                    "active_sub": _int((((runtime.get(npc_id) or {}).get("npc_interaction_runtime"))
                                        or {}).get("special_sub_id"), 0) or 0,
                }
            card["segs"].append(row)
        elif category == 2:
            npc_key = str(npc_id)
            profile = cast.get(npc_key) or {}
            row.update({
                "name": profile.get("name") or "未识别角色",
                "npc_title": profile.get("title", ""),
                "avatar": _avatar_for(npc_id),
                "dao": npc_id in dao,
            })
            bonds.append(row)
        elif category == 3:
            row.update({
                "quest": entry.get("quest") or 0,
                "name": entry.get("event_name") or "未识别奇遇",
                "desc": entry.get("event_desc") or "",
                "realm": entry.get("realm") or 0,
                "realm_name": entry.get("realm_name") or "未知境界",
            })
            adventure.append(row)

    for card in shooting.values():
        card["segs"].sort(key=lambda seg: (seg.get("sort") or 0, seg.get("id") or 0))
        active_sub = _int(card.get("active_sub"), 0) or 0
        active_seg = None
        for seg in card["segs"]:
            hit = bool(active_sub and _int((seg.get("unlock") or {}).get("sub")) == active_sub)
            seg["active"] = hit
            if hit and active_seg is None:
                active_seg = seg
        card["active_title"] = (active_seg or {}).get("title") or ""
        card["active_other"] = bool(active_sub and active_seg is None)
        # 对齐 NpcLogicManager.TryGetActiveSpecialEntry → MeetsSpecialEntryRequirements：
        # 好感不足、前置小游玩次未达成或 maxSuccessCount 已用完时，游戏会判该特殊入口不可用并清除。
        reasons = []
        if active_seg is not None:
            u = active_seg.get("unlock") or {}
            need_intimacy = _int(u.get("intimacy"), 0) or 0
            npc_rec = runtime.get(card.get("npc")) or {}
            if need_intimacy > 0 and (_int(npc_rec.get("intimacy"), 0) or 0) < need_intimacy:
                reasons.append("好感未达 %d" % need_intimacy)
            mini_raw = npc_rec.get("mini_game_statistics")
            if not isinstance(mini_raw, dict):
                mini_raw = npc_rec.get("miniGameStatistics")
            if isinstance(mini_raw, dict):
                mini_stats = _int_map(mini_raw)
                dep = _int(u.get("dep"), 0) or 0
                max_success = _int(u.get("max_success"), None)
                if dep and mini_stats.get(dep, 0) <= 0:
                    reasons.append("前置留影互动未完成")
                if max_success and mini_stats.get(active_sub, 0) >= max_success:
                    reasons.append("该留影次数已用完")
        card["active_ready"] = not reasons
        card["active_note"] = " · ".join(reasons)
        card["total"] = len(card["segs"])
        card["got"] = sum(1 for seg in card["segs"] if seg["got"])
        card["viewed"] = sum(1 for seg in card["segs"] if seg["viewed"])
        card["reachable"] = sum(1 for seg in card["segs"]
                                if (seg.get("unlock") or {}).get("reachable"))
        card["blocked"] = card["total"] - card["reachable"]
        dates = [seg["date"] for seg in card["segs"] if seg["date"]]
        card["last"] = max(dates) if dates else ""
    shooting_rows = sorted(shooting.values(),
                           key=lambda card: (card["got"] - card["total"], card["name"]))

    adventure.sort(key=lambda row: (row.get("realm") or 0, row.get("sort") or 0, row.get("id") or 0))
    bonds.sort(key=lambda row: (0 if row["got"] else 1, row.get("sort") or 0))

    friends = _friend_rows(mem, meta_obj)
    quest_cg_obj, quest_cg_stats = _quest_cg_module(meta_obj, player, unlocked, viewed)
    totals = {
        "shooting": {"got": sum(card["got"] for card in shooting_rows),
                     "total": sum(card["total"] for card in shooting_rows),
                     "viewed": sum(card["viewed"] for card in shooting_rows),
                     "reachable": sum(card["reachable"] for card in shooting_rows),
                     "blocked": sum(card["blocked"] for card in shooting_rows)},
        "bond": {"got": sum(1 for row in bonds if row["got"]),
                 "total": len(bonds),
                 "viewed": sum(1 for row in bonds if row["viewed"])},
        "adventure": {"got": sum(1 for row in adventure if row["got"]),
                      "total": len(adventure),
                      "viewed": sum(1 for row in adventure if row["viewed"])},
        "quest_cg": quest_cg_stats,
        "friends": {"count": len(friends),
                    "records": sum(row["count"] for row in friends)},
    }
    totals["unseen"] = (totals["shooting"]["got"] - totals["shooting"]["viewed"]
                        + totals["bond"]["got"] - totals["bond"]["viewed"]
                        + totals["adventure"]["got"] - totals["adventure"]["viewed"]
                        + quest_cg_stats["unseen"])
    totals["unlocked"] = (totals["shooting"]["got"] + totals["bond"]["got"]
                          + totals["adventure"]["got"] + quest_cg_stats["got"])
    totals["entries"] = (totals["shooting"]["total"] + totals["bond"]["total"]
                         + totals["adventure"]["total"] + quest_cg_stats["total"])
    return {
        "shooting": shooting_rows, "bonds": bonds,
        "adventure": adventure, "friends": friends,
        "quest_cg": quest_cg_obj,
        "stats": totals,
        "character": {"name": player.get("playerName") or "未命名"},
        "hint": "" if mem else "该存档尚未产生忆海数据，以下均为未收录状态。",
    }


def meta(metadata):
    return metadata.get("memoria") or {"entries": [], "cast": {}, "bond_types": {},
                                       "names": {}, "stats": {}}


def prepare(game_dir):
    return None


def scan(obj, meta_obj, state=None):
    return scan_memoria(obj, meta_obj)


def post(rows, state, original, path):
    return rows


def enrich(module, meta_obj, state=None):
    return module


def summary(module):
    stats = (module.get("rows") or {}).get("stats") or {}
    shooting = stats.get("shooting") or {}
    bond = stats.get("bond") or {}
    adventure = stats.get("adventure") or {}
    quest_cg = stats.get("quest_cg") or {}
    friends = stats.get("friends") or {}
    return ("留影石：留影 %d/%d 段（当前可达 %d），结缘 %d/%d 位，奇遇留影 %d/%d 桩，红尘 %d/%d 段，故交 %d 人；未看 %d 条" % (
        shooting.get("got", 0), shooting.get("total", 0), shooting.get("reachable", 0),
        bond.get("got", 0), bond.get("total", 0),
        adventure.get("got", 0), adventure.get("total", 0),
        quest_cg.get("got", 0), quest_cg.get("total", 0),
        friends.get("count", 0), stats.get("unseen", 0)))
