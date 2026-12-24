# -*- coding: utf-8 -*-
"""物品获取来源解析：游戏配置 → 来源条目。

境界突破材料页与道具来源页共用；纯函数，不依赖任何业务模块。
"""
from collections import defaultdict

from meta_update import _int, _plain, _rows, _text, build_spaces

SOURCE_RANK = {"official": 0, "quest": 1, "monster": 2, "auction": 3, "tournament": 4,
               "worldboss": 5, "explore": 6, "shop": 7, "event": 8, "steal": 9,
               "unknown": 10}
CONF_RANK = {"none": 0, "mechanic": 1, "derived": 2, "official": 3}


def _pct(value):
    """把配置里的 0~1 概率转成百分数；字段缺失或换成字符串时也不会中断构建。"""
    try:
        return int(round(float(value) * 100))
    except (TypeError, ValueError):
        return 0


def drop_index(tables):
    drops = {str(_int(row.get("id"))): row
             for row in _rows(tables.get("tbrewarddrop")) if isinstance(row, dict)}
    memo = {}

    def resolve(drop_id, stack=()):
        key = str(_int(drop_id))
        if key in memo:
            return memo[key]
        if key in stack:
            return set()
        row = drops.get(key) or {}
        found = set()
        for variant in row.get("variants") or []:
            if not isinstance(variant, dict):
                continue
            for entry in variant.get("dropList") or []:
                if isinstance(entry, dict) and entry.get("itemId"):
                    found.add(_int(entry.get("itemId")))
            for entry in variant.get("rewardDropList") or []:
                if isinstance(entry, dict) and entry.get("rewardDropId"):
                    found |= resolve(entry.get("rewardDropId"), stack + (key,))
        memo[key] = found
        return found

    return resolve


def route_data(tables):
    pois = {str(_int(row.get("id"))): _text(row.get("showName"))
            for row in _rows(tables.get("tbmappoi")) if isinstance(row, dict)}
    # trackType=2 指向丹方，取丹方名；取不到就只说「炼丹配方」，不外露配方编号。
    recipes = {str(_int(row.get("id"))): _text(row.get("name"))
               for row in _rows(tables.get("tbpillrecipe")) if isinstance(row, dict)}
    routes = {}
    for row in _rows(tables.get("tbsourceroute")):
        if not isinstance(row, dict):
            continue
        track_type = _int(row.get("trackType"))
        track_param = _int(row.get("trackParam"))
        detail = ""
        if track_type == 1:
            detail = pois.get(str(track_param), "")
        elif track_type == 2:
            detail = recipes.get(str(track_param), "") or "炼丹配方"
        routes[str(_int(row.get("id")))] = {
            "label": _plain(row.get("des")), "detail": detail}
    return routes


def venue_names(tables):
    out = defaultdict(list)
    for row in _rows(tables.get("tbauctionvenue")):
        if not isinstance(row, dict):
            continue
        realm = _int(row.get("realm_id"))
        name = _text(row.get("venue_name"))
        if realm and name and name not in out[realm]:
            out[realm].append(name)
    return {realm: names[0] for realm, names in out.items()}


def dungeon_names(tables):
    out = {}
    for row in _rows(tables.get("tbworldbossdungeon")):
        if isinstance(row, dict):
            out[str(_int(row.get("id")))] = _text(row.get("name"))
    return out


def _call_args(spec, key="arguments"):
    out = []
    for arg in spec.get(key) or []:
        if not isinstance(arg, list) or not arg:
            continue
        if arg[0] == "int":
            out.append(_int(arg[1].get("value")))
        elif arg[0] == "list":
            for element in arg[1].get("elements") or []:
                if isinstance(element, list) and element and element[0] == "int":
                    out.append(_int(element[1].get("value")))
    return out


def _call_name(spec):
    head = spec.get("func") or []
    if not head:
        return ""
    if head[0] == "variable":
        return str((head[1] or {}).get("name") or "")
    if head[0] == "index":
        owner = head[1].get("target") or []
        owner_name = owner[1].get("name") if isinstance(owner, list) and len(owner) > 1 else ""
        index = head[1].get("index") or []
        key = index[1].get("value") if isinstance(index, list) and len(index) > 1 else ""
        return ("%s.%s" % (owner_name, key)) if owner_name else str(key or "")
    return ""


def _walk_calls(node, out):
    if isinstance(node, dict):
        if "target" in node and "arguments" in node:
            name = _call_name(node)
            if name:
                out.append((name, _call_args(node)))
        if isinstance(node.get("func"), list):
            name = _call_name(node)
            if name:
                out.append((name, _call_args(node)))
        for value in node.values():
            _walk_calls(value, out)
    elif isinstance(node, list):
        for value in node:
            _walk_calls(value, out)


def quest_flow_drops(flows, start, resolve):
    """跟随任务流水，取出「获得奖励」引用的掉落表。"""
    seen, queue, drops = set(), [_int(start)], set()
    while queue and len(seen) < 80:
        flow_id = queue.pop(0)
        if flow_id in seen:
            continue
        seen.add(flow_id)
        flow = flows.get(flow_id) or {}
        calls = []
        _walk_calls(flow.get("action"), calls)
        for name, args in calls:
            if name.rsplit(".", 1)[-1] == "获得奖励" and args:
                drops.add(_int(args[0]))
        for nxt in flow.get("nextIds") or []:
            queue.append(_int(nxt))
    return drops


def monster_catalog(tables, material_ids, resolve):
    """妖兽队伍 → 掉落材料与候选刷新地点；只保留会掉突破材料的队伍。"""
    monsters = {}
    for row in _rows(tables.get("tbmonster")):
        if isinstance(row, dict) and row.get("id") is not None:
            monsters[_int(row.get("id"))] = _plain(row.get("name")) or "未识别妖兽"
    weights = {}
    team_rows = [row for row in _rows(tables.get("tbmonsterteam")) if isinstance(row, dict)]
    for row in team_rows:
        # RandomOneMonsterTeam 取 max(0, refresh_weight)，权重 0 的队伍仅在全 0 池里参与等概率兜底。
        weights[_int(row.get("id"))] = max(0, _int(row.get("refresh_weight")))
    out = {}
    for row in team_rows:
        mats = sorted(resolve(row.get("drop")) & material_ids)
        if not mats:
            continue
        names = [monsters.get(_int(mid)) for mid in row.get("monsters") or [] if monsters.get(_int(mid))]
        name = "、".join(names) or "未识别妖兽队伍"
        out[str(_int(row.get("id")))] = {
            "id": _int(row.get("id")), "name": name,
            "rare": bool(row.get("isRare")), "boss": bool(row.get("isBoss")),
            "realm": _int(row.get("realm_id")), "phase": _int(row.get("phase")),
            "weight": weights.get(_int(row.get("id")), 0), "mats": mats, "places": [],
        }
    places = defaultdict(list)
    for space in _rows(tables.get("tbspace")):
        if not isinstance(space, dict):
            continue
        cands = [_int(x) for x in space.get("scene_monsters") or [] if _int(x)]
        if not cands:
            continue
        pos_sum = sum(weights.get(tid, 0) for tid in cands)
        space_id = _int(space.get("id"))
        if not space_id:
            continue
        by_team = {}
        for tid in cands:
            chance = (100.0 * weights.get(tid, 0) / pos_sum) if pos_sum > 0 else (100.0 / len(cands))
            by_team[tid] = by_team.get(tid, 0.0) + chance
        for tid, chance in by_team.items():
            key = str(tid)
            if key in out:
                places[key].append({"space": space_id, "chance": round(chance, 1)})
    for key, rows in places.items():
        rows.sort(key=lambda p: (-p["chance"], p["space"]))
        out[key]["places"] = rows
    return out


def space_names(tables):
    out = {}
    for space_id, info in build_spaces(tables).items():
        name = info.get("name") or "未识别地点"
        region = info.get("region") or ""
        out[space_id] = ("%s·%s" % (region, name)) if region and region != name else name
    return out


def sources(tables, material_ids, monster_teams=None):
    resolve = drop_index(tables)
    routes = route_data(tables)
    venues = venue_names(tables)
    dungeons = dungeon_names(tables)
    items = {_int(row.get("id")): row for row in _rows(tables.get("tbitem")) if isinstance(row, dict)}
    npc_names = {_int(row.get("id")): _text(row.get("npcName"))
                 for row in _rows(tables.get("tbnpcbasecfg")) if isinstance(row, dict)}
    sources = defaultdict(list)
    seen = set()

    def add(item_id, kind, label, detail="", conf="derived", extra=None):
        if item_id not in material_ids or not label:
            return
        key = (item_id, kind, label, detail)
        if key in seen:
            return
        seen.add(key)
        entry = {"kind": kind, "label": label, "detail": detail, "conf": conf}
        if extra:
            entry.update(extra)
        sources[item_id].append(entry)

    # 1) 游戏自带的物品获取途径
    for item_id in material_ids:
        row = items.get(item_id) or {}
        for route_id in row.get("sourceRoutes") or []:
            info = routes.get(str(_int(route_id))) or {}
            label = info.get("label") or "未识别途径"
            detail = info.get("detail") or ""
            if detail and detail in label:
                detail = ""
            add(item_id, "official", label, detail, "official")

    # 2) 拍卖会：按境界池 → 掉落表
    realm_names = {_int(r.get("id")): _plain(r.get("realm_name"))
                   for r in _rows(tables.get("tbcultivaterealm")) if isinstance(r, dict)}
    for row in _rows(tables.get("tbauctionitempool")):
        if not isinstance(row, dict) or _int(row.get("generate_type")) != 2:
            continue
        realm = _int(row.get("realm_id"))
        rname = realm_names.get(realm) or "未识别境界"
        venue = venues.get(realm) or ("%s拍卖会" % rname)
        for item_id in resolve(row.get("type_param1")):
            add(item_id, "auction", venue, "%s 拍品" % rname)

    # 3) 赛事排名奖励
    for row in _rows(tables.get("tbtournamentreward")):
        if not isinstance(row, dict):
            continue
        label = _plain(row.get("display_name")) or ("第%s名奖励" % row.get("reward_rank"))
        for item_id in resolve(row.get("reward_drop_id")):
            add(item_id, "tournament", "赛事排名奖励", label)

    # 4) 镇劫之役奖励
    for row in _rows(tables.get("tbworldbossrewardtier")):
        if not isinstance(row, dict):
            continue
        dungeon = dungeons.get(str(_int(row.get("dungeon_id")))) or "镇劫之役"
        label = _plain(row.get("label")) or ""
        detail = label or ("第%s名" % row.get("rank_min"))
        for item_id in resolve(row.get("reward_drop_id")):
            add(item_id, "worldboss", "镇劫之役 · %s" % dungeon, detail)

    # 5) 诸天开藏的“大秘宝”
    for row in _rows(tables.get("tbsceneexploration")):
        if not isinstance(row, dict):
            continue
        name = _plain(row.get("explorationName")) or "探索点"
        for drop_id in row.get("treasure_drops") or []:
            for item_id in resolve(drop_id):
                add(item_id, "explore", "诸天开藏 · 大秘宝",
                    "" if name in "诸天开藏 · 大秘宝" else name)

    # 6) 商店供应
    for row in _rows(tables.get("tbnpcbagrule")):
        if not isinstance(row, dict):
            continue
        npc = npc_names.get(_int(row.get("npcId"))) or ""
        for entry in row.get("supplyItemList") or []:
            if not isinstance(entry, dict):
                continue
            item_id = _int(entry.get("itemId"))
            if item_id in material_ids:
                add(item_id, "shop", "商店供应", npc)

    # 7) 奇遇结局（带上奇遇名，材料页可以直接跳到奇遇页对应卡片）
    quest_table = tables.get("tbquest")
    quest_rows = quest_table.get("rows") if isinstance(quest_table, dict) else quest_table
    quest_names = {_int(row.get("id")): _plain(row.get("name"))
                   for row in _rows(quest_rows) if isinstance(row, dict)
                   and row.get("id") is not None}
    for row in _rows(tables.get("tbrandomeventending")):
        if not isinstance(row, dict):
            continue
        title = _plain(row.get("title")) or "未记录结局"
        event_id = _int(row.get("event_quest_id"))
        event_name = quest_names.get(event_id) or ""
        for item_id in resolve(row.get("reward_drop_id")):
            add(item_id, "event", "奇遇结局 · %s" % title, "", "derived",
                {"quest": event_id, "quest_name": event_name,
                 "link": bool(event_name), "link_module": "event"})

    # 8) 具体任务：主线 / 支线 / 红尘 / 隐藏 / 委托 等
    quest_types = {}
    for row in _rows(tables.get("tbquesttype")):
        if isinstance(row, dict) and row.get("id") is not None:
            quest_types[_int(row.get("id"))] = _plain(row.get("text")).strip("[]【】 ")
    flows = {_int(row.get("id")): row
             for row in _rows(tables.get("tbgameactionflow")) if isinstance(row, dict)}
    for row in _rows(quest_rows):
        if not isinstance(row, dict):
            continue
        found = set()
        if row.get("rewardId"):
            found |= resolve(row.get("rewardId"))
        for objective in row.get("objectives") or []:
            if isinstance(objective, dict) and objective.get("rewardId"):
                found |= resolve(objective.get("rewardId"))
        for field in ("questSubmitFlowId", "questAcqFlowId"):
            if row.get(field):
                for drop_id in quest_flow_drops(flows, row.get(field), resolve):
                    found |= resolve(drop_id)
        rewards = found & material_ids
        if not rewards:
            continue
        kind = quest_types.get(_int(row.get("type"))) or "任务"
        name = _plain(row.get("name")) or "未识别任务"
        module = "hongchen" if "红尘" in kind else ("quest" if "支线" in kind else "")
        for item_id in rewards:
            add(item_id, "quest", "%s · %s" % (kind, name), "", "derived",
                {"quest": _int(row.get("id")), "quest_name": name, "link": bool(module),
                 "link_module": module})

    # 9) 妖兽：具体哪些怪物队伍会掉（稀有 / 普通）
    for team in (monster_teams or {}).values():
        for item_id in team.get("mats") or []:
            add(item_id, "monster", team.get("name"),
                "稀有妖兽" if team.get("rare") else "普通妖兽", "derived",
                {"team": team.get("id"), "rare": bool(team.get("rare"))})

    # 10) 偷窃机制：任何材料都可能从持有它的 NPC 身上偷到
    steals = {str(_int(row.get("id"))): row
              for row in _rows(tables.get("tbsteal")) if isinstance(row, dict)}
    for item_id in material_ids:
        row = steals.get(str(item_id))
        if not row:
            continue
        rate = _pct(row.get("rate_base"))
        add(item_id, "steal", "可偷窃", "基础成功率 %d%%（需 NPC 持有）" % rate, "mechanic")

    # 9) 官方只写了「任务获得」但任务表找不到具体奖励的，补一句提示，避免玩家空找
    for item_id in material_ids:
        rows = sources.get(item_id) or []
        if any(row.get("kind") == "quest" for row in rows):
            continue
        for row in rows:
            if row.get("kind") == "official" and "任务" in (row.get("label") or "") \
                    and not row.get("detail"):
                row["detail"] = "任务表未找到具体奖励"

    # 10) 没有“正常玩法来源”的，明确提示，避免玩家白找（只剩偷窃不算稳定来源）
    for item_id in material_ids:
        rows = sources.get(item_id) or []
        if not any(row.get("conf") in ("official", "derived") for row in rows):
            sources[item_id].append({
                "kind": "unknown", "label": "游戏未标注来源",
                "detail": "当前配置里没有可获取途径，可能尚未投放", "conf": "none"})

    for item_id, rows in sources.items():
        rows.sort(key=lambda s: (SOURCE_RANK.get(s["kind"], 8), s["label"]))
    return sources
