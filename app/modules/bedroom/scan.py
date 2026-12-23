# -*- coding: utf-8 -*-
"""仙居楼互动（成就「十八摸」）扫描。"""
import json
import os
from functools import lru_cache

from ... import common

# 头像快照由留影石（memoria/avatars.py）导出；模块间禁止 import，这里直接读快照文件，
# 文件缺失或格式变化时静默退回首字头像。
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
_AVATARS_FILE = os.path.join(_ROOT, "memoria_avatars_meta.json")

# 旧版快照未导出成就档位时的过渡兜底；快照重建后完全由 tbachievement 派生。
_LEGACY_GOALS = [
    {"name": "十八摸Ⅰ", "target": 1}, {"name": "十八摸Ⅱ", "target": 3},
    {"name": "十八摸Ⅲ", "target": 5}, {"name": "十八摸Ⅳ", "target": 10},
]
_DEFAULT_SEG = 6
_BAREHAND_SLOTS = frozenset({"Face", "Waist", "Foot", "Leg", "Armpit"})
_MAX_PARTS = 3  # NpcBedroomTouchFeedbackProgress 要求 3 个计反馈动作


def _actions_for(info):
    """新快照已按游戏规则只留 3 个动作；兼容旧快照混入道具动作时退回前 3 个徒手部位。"""
    actions = [a for a in (info.get("actions") or []) if isinstance(a, dict) and a.get("id") is not None]
    if len(actions) <= _MAX_PARTS:
        return actions
    ordered = sorted(actions, key=lambda a: (
        0 if a.get("slot") in _BAREHAND_SLOTS else 1, a.get("order") or 0, a.get("id") or 0))
    return ordered[:_MAX_PARTS]


def _as_int(value):
    if isinstance(value, bool) or value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _normalize_meta(meta_obj):
    """统一快照/元数据入口为 {npcs: {cfg: row}, goals, seg}，兼容旧版 list / cfg 字典。"""
    rows, goals, seg = {}, None, _DEFAULT_SEG
    if isinstance(meta_obj, dict) and ("npcs" in meta_obj or "goals" in meta_obj):
        seg = _as_int(meta_obj.get("seg")) or _DEFAULT_SEG
        if isinstance(meta_obj.get("goals"), list) and meta_obj.get("goals"):
            goals = meta_obj["goals"]
        source = meta_obj.get("npcs") or []
        iterable = source.values() if isinstance(source, dict) else source
    elif isinstance(meta_obj, dict):
        iterable = meta_obj.values()
    else:
        iterable = meta_obj if isinstance(meta_obj, list) else []
    for row in iterable:
        if not isinstance(row, dict):
            continue
        cfg = _as_int(row.get("cfg"))
        if cfg is not None:
            rows[cfg] = row
    return {"npcs": rows, "goals": goals or list(_LEGACY_GOALS), "seg": seg}


def _stage_values(raw, seg):
    if not isinstance(raw, (list, tuple, set)):
        return set()
    out = set()
    for value in raw:
        num = _as_int(value)
        if num is not None and 0 <= num < seg:
            out.add(num)
    return out


def _resident_lookup(obj):
    """按 NpcHousingState.IsResident 口径：npc_housing.residents 的值即已入住 npcId。"""
    player = (obj or {}).get("playerModel") or {}
    if not isinstance(player, dict):
        return set(), False
    housing = player.get("npc_housing")
    if not isinstance(housing, dict) or not isinstance(housing.get("residents"), dict):
        return set(), False
    ids = set()
    for value in housing["residents"].values():
        nid = _as_int(value)
        if nid is not None:
            ids.add(nid)
    return ids, True


def _lookup_completed(completed, action_id):
    if not isinstance(completed, dict):
        return None
    if action_id in completed:
        return completed[action_id]
    return completed.get(str(action_id))


def _build_parts(info, got_map, seg):
    parts, total = [], 0
    for action in _actions_for(info):
        action_id = _as_int(action.get("id"))
        got = sorted(got_map.get(action_id, set()))
        total += len(got)
        parts.append({
            "id": action_id, "label": action.get("label") or "未识别部位",
            "labelRaw": bool(action.get("labelRaw")),
            "got": got, "miss": [i for i in range(seg) if i not in got],
        })
    target = int(info.get("target") or (len(parts) * seg))
    return parts, total, target


@lru_cache(maxsize=1)
def _load_avatars():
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
    return (images.get(key, "") if key else "") or images.get(str(npc_id), "")


def scan_bedroom(obj, meta_obj):
    info_meta = _normalize_meta(meta_obj)
    npc_map, seg_default = info_meta["npcs"], info_meta["seg"]
    resident_ids, housing_known = _resident_lookup(obj)
    records = (obj or {}).get("npcs") or {}
    iterable = records.values() if isinstance(records, dict) else (records or [])
    acc = {}
    for npc in list(iterable):
        if not isinstance(npc, dict):
            continue
        cfg = _as_int(npc.get("npcCfgId"))
        info = npc_map.get(cfg) if cfg is not None else None
        if not info or not (info.get("actions") or []):
            continue
        bedroom = npc.get("bedroom") if isinstance(npc.get("bedroom"), dict) else {}
        completed = bedroom.get("completed_touch_feedbacks") or {}
        item = acc.get(cfg)
        if item is None:
            item = {"info": info, "got_map": {}, "resident": None}
            acc[cfg] = item
        if housing_known:
            is_res = cfg in resident_ids
            item["resident"] = is_res if item["resident"] is None else (item["resident"] or is_res)
        seg = _as_int(info.get("seg")) or seg_default
        for action in _actions_for(info):
            aid = _as_int(action.get("id"))
            stages = _stage_values(_lookup_completed(completed, aid), seg)
            item["got_map"].setdefault(aid, set()).update(stages)
    rows = []
    for cfg, item in acc.items():
        info = item["info"]
        seg = _as_int(info.get("seg")) or seg_default
        parts, total, target = _build_parts(info, item["got_map"], seg)
        rows.append({
            "cfg": cfg, "who": info.get("npcName") or "未识别角色",
            "bed": info.get("bedroom") or "", "total": total, "target": target,
            "seg": seg, "parts": parts, "resident": item["resident"],
            "avatar": _avatar_for(cfg),
        })
    rows.sort(key=lambda r: (-r["total"], str(r["who"])))
    return rows


def meta(metadata):
    return _normalize_meta((metadata or {}).get("bedroom"))


def prepare(game_dir):
    return None


def scan(obj, meta_obj, state=None):
    return scan_bedroom(obj, meta_obj)


def post(rows, state, original, path):
    return rows


def score(rows):
    return sum(row.get("total", 0) for row in (rows or []))


def merge_rows(rows_list):
    """跨槽位合并同一角色「曾经获得过」的段：每个仙友、每个部位取并集。

    成就「十八摸」按历史累计判定，旧槽位里拿到过的段不能因为换档就消失；
    合并后进度只增不减，新互动会立刻反映出来。
    """
    merged = {}
    for rows in rows_list or []:
        for row in rows or []:
            cfg = _as_int(row.get("cfg"))
            if cfg is None:
                continue
            seg = _as_int(row.get("seg")) or _DEFAULT_SEG
            item = merged.get(cfg)
            if item is None:
                item = {"cfg": cfg, "who": "", "bed": "", "labels": {}, "raw_labels": {},
                        "order": [], "got": {}, "resident": None, "avatar": "",
                        "seg": seg, "target": _as_int(row.get("target"))}
                merged[cfg] = item
            if row.get("who"):
                item["who"] = row["who"]
            if row.get("bed"):
                item["bed"] = row["bed"]
            if row.get("avatar"):
                item["avatar"] = row["avatar"]
            if row.get("resident") is True:
                item["resident"] = True
            elif row.get("resident") is False and item["resident"] is None:
                item["resident"] = False
            if _as_int(row.get("target")):
                item["target"] = _as_int(row["target"])
            for part in row.get("parts") or []:
                action_id = _as_int(part.get("id")) if isinstance(part, dict) else None
                if action_id is None:
                    continue
                if action_id not in item["order"]:
                    item["order"].append(action_id)
                if part.get("label"):
                    item["labels"][action_id] = part["label"]
                item["raw_labels"][action_id] = bool(part.get("labelRaw"))
                item["got"].setdefault(action_id, set()).update(
                    _stage_values(part.get("got"), item["seg"]))
    out = []
    for item in merged.values():
        parts, total = [], 0
        seg = item["seg"]
        for action_id in item["order"] or sorted(item["got"]):
            got = sorted(item["got"].get(action_id, set()))
            total += len(got)
            parts.append({
                "id": action_id, "label": item["labels"].get(action_id, "未识别部位"),
                "labelRaw": item["raw_labels"].get(action_id, False),
                "got": got, "miss": [i for i in range(seg) if i not in got],
            })
        target = item["target"] or (len(parts) * seg)
        out.append({"cfg": item["cfg"], "who": item["who"] or "未识别角色",
                    "bed": item["bed"], "total": total, "target": target, "seg": seg,
                    "parts": parts, "resident": item["resident"], "avatar": item["avatar"]})
    out.sort(key=lambda row: (-row["total"], str(row["who"])))
    return out


def enrich(module, meta_obj, state=None):
    if isinstance(module, dict):
        norm = _normalize_meta(meta_obj)
        module["goals"] = norm["goals"]
        module["seg"] = norm["seg"]
    return module


def summary(module):
    rows = (module.get("rows") if isinstance(module, dict) else module) or []
    target = next((r.get("target") for r in rows if r.get("target")), 18)
    return "仙居楼互动：%d 位仙友，已满 %d/%d：%d 位" % (
        len(rows), target, target, sum(1 for r in rows if r.get("total", 0) >= target))


def scan_legacy(path, meta_obj):
    """兼容旧调用：读取一个副本并返回仙居楼互动进度。"""
    with open(path, "rb") as f:
        return scan_bedroom(common.unpack(f.read()), meta_obj)
