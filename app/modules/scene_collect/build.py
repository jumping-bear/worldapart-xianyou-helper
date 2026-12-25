# -*- coding: utf-8 -*-
"""场景收集：配置表 -> 模块快照。

只收纳普通子场景（SpaceType.SUB = 2）里的两类点位：
1. 房间探索摆件：tbspaceinteractarea.target_exploration -> tbsceneexploration.bonus；
   同一 (spaceId, target_exploration) 可能有多条 areaType 行，按探索 id 去重。
2. 灵材采集点：tbspaceinteractarea.target_harvest -> tbsceneharvest.items / refresh_units / staminaCost；
   存档冷却键是房间内槽位 subId，因此必须保留每槽 subId。

副本（SpaceType.DUNGEON_SUB = 11 等）走 DungeonManager 会话逻辑，首版不混入普通房间。
掉落保留全部 variants（含境界层区间与 type=1/2/4/5 结构），由 scan 按玩家当前层选池。
免费采集窗口效果（NpcTalentUtilityKind=70，FreeGatherAfterRefresh）从 NPC 天赋配置动态反查。
"""
from app.game_data.cultivation import realm_maps
from meta_update import SCHEMA, _int, _plain, _rows

SUB_SPACE_TYPE = 2  # LubanDatas.SpaceType.SUB（SpaceType.cs）
# Luban 表达式里「NPC天赋功能」命名空间绑定 NpcTalentUtilityEffects.Expressions
# （CreateExpressionResolver -> ExprObjectBinder.BindNamespace）；其 FreeGatherAfterRefresh 产 kind=70。
FREE_GATHER_EXPR_NAMES = frozenset({"采集刷新额外一次", "FreeGatherAfterRefresh"})


def _has_free_gather_expr(node):
    if isinstance(node, dict):
        if str(node.get("value") or "") in FREE_GATHER_EXPR_NAMES or node.get("name") == "FreeGatherAfterRefresh":
            return True
        return any(_has_free_gather_expr(v) for v in node.values())
    if isinstance(node, (list, tuple)):
        return any(_has_free_gather_expr(v) for v in node)
    return False


def _rows_of(tables, key):
    value = tables.get(key)
    if isinstance(value, dict):
        value = value.get("rows")
    return [row for row in _rows(value) if isinstance(row, dict)]


def _clean_name(value):
    return _plain(value)


def _space_tables(tables):
    raw_rows = {}
    father_of = {}
    for row in _rows_of(tables, "tbspace"):
        sid = _int(row.get("id"))
        if not sid:
            continue
        father = row.get("fatherSpace")
        if isinstance(father, dict):
            father = father.get("id")
        raw_rows[sid] = row
        father_of[sid] = _int(father)
    names = {sid: _clean_name(row.get("spaceName")) or "未识别地点"
              for sid, row in raw_rows.items()}

    def path_names(sid):
        chain, seen, cur = [], set(), sid
        while cur in names and cur not in seen:
            seen.add(cur)
            chain.append(names[cur])
            cur = father_of.get(cur, 0)
        chain.reverse()
        out = []
        for name in chain:
            if not out or out[-1] != name:
                out.append(name)
        return out or ["未识别地点"]

    paths = {}
    for sid in raw_rows:
        path = path_names(sid)
        father_id = father_of.get(sid, 0)
        parent_name = names.get(father_id) or path[0] or names[sid]
        paths[sid] = {
            "name": names[sid],
            "region": path[0],
            "group": parent_name,
            "group_id": str(father_id) if father_id else str(sid),
            "path_text": " / ".join(path),
            "type": _int(raw_rows[sid].get("spaceType")),
            "realm_req": _int(raw_rows[sid].get("realm_id")) or None,
        }
    return raw_rows, names, paths


def _space_groups(raw_rows, space_meta):
    """任意 space（含 type 3 内部场景）→ 最近 SUB 房间所属分组键（父地图 id）。"""
    group_of_sub = {str(sid): str(info.get("group_id") or "")
                    for sid, info in space_meta.items() if info.get("group_id")}
    out = {}
    for sid in raw_rows:
        cur, seen = sid, set()
        while cur and cur not in seen:
            seen.add(cur)
            key = group_of_sub.get(str(cur))
            if key:
                out[str(sid)] = key
                break
            father = raw_rows.get(cur, {}).get("fatherSpace")
            if isinstance(father, dict):
                father = father.get("id")
            cur = _int(father)
    return out


def _always_true(expr):
    """解锁条件为空或字面量 true 时视为无额外条件，其余留给玩家核对。"""
    if expr in (None, "", [], {}):
        return True
    if isinstance(expr, bool):
        return expr
    if (isinstance(expr, list) and len(expr) == 2 and expr[0] == "bool"
            and isinstance(expr[1], dict)):
        return bool(expr[1].get("value"))
    return False


def _variant(v):
    items = []
    for entry in v.get("dropList") or []:
        if not isinstance(entry, dict):
            continue
        iid = _int(entry.get("itemId"))
        if not iid:
            continue
        lo = max(0, _int(entry.get("itemCountMin"), 1))
        hi = max(lo, _int(entry.get("itemCountMax"), lo))
        items.append([iid, lo, hi, max(0, _int(entry.get("dropWeight"), 1))])
    subs = []
    for entry in v.get("rewardDropList") or []:
        if not isinstance(entry, dict) or not _int(entry.get("rewardDropId")):
            continue
        rmin = max(1, _int(entry.get("rollCountMin"), 1))
        rmax = max(rmin, _int(entry.get("rollCountMax"), rmin))
        subs.append([_int(entry.get("rewardDropId")), rmin, rmax,
                     max(0, _int(entry.get("dropWeight"), 1))])
    min_l = v.get("cultivateLayerMin")
    max_l = v.get("cultivateLayerMax")
    return {
        "min": _int(min_l) if min_l is not None and min_l != "" else None,
        "max": _int(max_l) if max_l is not None and max_l != "" else None,
        "type": _int(v.get("type"), 1),
        "items": items,
        "subs": subs,
    }


def build(tables):
    realm_names, layer_realms = realm_maps(
        _rows_of(tables, "tbcultivaterealm"), _rows_of(tables, "tbcultivatephase"),
        _rows_of(tables, "tbcultivatelayer"), _clean_name)
    _raw_rows, space_names, space_meta = _space_tables(tables)
    spaces = {str(sid): info for sid, info in space_meta.items()
              if info["type"] == SUB_SPACE_TYPE}

    explorations_raw = {_int(e.get("id")): e for e in _rows_of(tables, "tbsceneexploration")}
    harvests_raw = {_int(h.get("id")): h for h in _rows_of(tables, "tbsceneharvest")}

    # 同一 (spaceId, explorationId) 优先取 areaType=0 的常规摆件行。
    exp_picked = {}
    har_picked = {}
    for row in _rows_of(tables, "tbspaceinteractarea"):
        sid = _int(row.get("spaceId"))
        if not sid or str(sid) not in spaces:
            continue
        priority = 0 if _int(row.get("areaType")) == 0 else 1
        sub_id = _int(row.get("subId"))
        eid = _int(row.get("target_exploration"))
        if eid:
            key = (sid, eid)
            rank = (priority, sub_id)
            if key not in exp_picked or rank < exp_picked[key][0]:
                exp_picked[key] = (rank, sub_id, row)
        hid = _int(row.get("target_harvest"))
        if hid:
            key = (sid, sub_id)
            rank = (priority, hid)
            if key not in har_picked or rank < har_picked[key][0]:
                har_picked[key] = (rank, hid, row)

    needed_drops = set()
    needed_items = set()
    explorations = {}
    for (sid, eid), (_rank, sub_id, row) in sorted(exp_picked.items()):
        ex = explorations_raw.get(eid)
        if not ex:
            continue
        bonus = [_int(b) for b in (ex.get("bonus") or []) if _int(b)]
        needed_drops.update(bonus)
        explorations["%d:%d" % (sid, eid)] = {
            "space": sid, "sub": sub_id, "name": _clean_name(ex.get("explorationName")) or "探索点",
            "bonus": bonus, "cond": not _always_true(row.get("unlockCondition")),
        }

    harvest_rooms = {}
    for (sid, sub_id), (_rank, hid, _row) in sorted(har_picked.items()):
        har = harvests_raw.get(hid)
        if not har:
            continue
        items = [_int(i) for i in (har.get("items") or []) if _int(i)]
        needed_drops.update(items)
        room = harvest_rooms.setdefault(str(sid), {"space": sid, "slots": []})
        room["slots"].append({
            "sub": sub_id, "items": items,
            "stamina": max(0, _int(har.get("staminaCost"))),
            "refresh": max(0, _int(har.get("refresh_units"))),
        })

    drops_src = {_int(d.get("id")): d for d in _rows_of(tables, "tbrewarddrop")}
    drops = {}
    seen_drops = set(needed_drops)
    queue = list(needed_drops)
    while queue:
        did = queue.pop()
        if did not in seen_drops and did in drops_src:
            seen_drops.add(did)
        row = drops_src.get(did)
        if not row:
            continue
        variants = [_variant(v) for v in (row.get("variants") or []) if isinstance(v, dict)]
        drops[str(did)] = variants
        for v in variants:
            for item in v["items"]:
                needed_items.add(item[0])
            for sub in v["subs"]:
                sub_id = sub[0]
                if sub_id not in seen_drops:
                    seen_drops.add(sub_id)
                    queue.append(sub_id)

    item_names = {}
    for row in _rows_of(tables, "tbitem"):
        iid = _int(row.get("id"))
        if iid in needed_items:
            item_names[str(iid)] = _clean_name(row.get("itemName")) or "未识别物品"

    month_rows = {_int(m.get("id")): m for m in _rows_of(tables, "tbgametimemonth")}
    month_days = [max(1, _int((month_rows.get(m) or {}).get("dayCnt"), 30)) for m in range(1, 13)]
    unit_rows = sorted(_rows_of(tables, "tbgametimeunit"), key=lambda r: _int(r.get("id")))
    # ToTotalUnits 机器码固定乘 12（一天十二时辰），名称按 tbgametimeunit.id 对齐。
    unit_by_id = {_int(u.get("id")): _clean_name(u.get("textName")) for u in unit_rows}
    unit_names = [unit_by_id.get(i) or "" for i in range(1, 13)]

    free_effect_ids = {
        _int(r.get("id")) for r in _rows_of(tables, "tbexploreleveloutgameeffect")
        if _has_free_gather_expr(r.get("effectExprs")) and _int(r.get("id"))
    }
    free_harvest_talents = sorted({
        _int(t.get("id")) for t in _rows_of(tables, "tbnpctalent")
        if _int(t.get("id")) and any(_int(e) in free_effect_ids for e in (t.get("effect_ids") or []))
    })

    return {
        "schema": SCHEMA,
        "explorations": explorations,
        "harvest_rooms": harvest_rooms,
        "spaces": spaces,
        "space_names": {str(sid): name for sid, name in space_names.items()},
        "space_groups": _space_groups(_raw_rows, spaces),
        "drops": drops,
        "item_names": item_names,
        "month_days": month_days,
        "unit_names": unit_names,
        "free_harvest_talents": free_harvest_talents,
        "realm_names": realm_names,
        "layer_realms": layer_realms,
    }
