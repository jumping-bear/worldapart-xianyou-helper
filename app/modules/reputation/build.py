# -*- coding: utf-8 -*-
"""城镇声望：配置表 → 模块快照。

数据来源（均已核对）：
    tbtown / tbcityreputation  城镇、声望初始值与上下限
    tbreputationtitle          城镇称号档位（titleType=2）
    tbnpcbagrule               城镇货架（带 CITY_<城镇>_REP_GE_<阈值> 条件）
                               每个 rotationGroup 为独立轮换组，每期每组抽 1 件上架
                               （NpcBagModel.Initialize / NpcLogicManager.RefreshRotationGroup）
    tbconditionexpr            货架门槛（玩家["城镇声望至少"](townId, value)）
    tbcommissionforce          委托势力（force_type=1 → 城镇）
    tbcommissionforcetaskrefresh 可刷新委托的城镇、入口场景与刷新条数
    tbcommissiontaskpool       委托池、难度、奖励掉落
    tbrewarddrop / tbitem       灵石与城镇声望奖励（variant type=1 全掉、数量 min~max 随机）
    tbquest                    委托名称与目标
    tbinteractaction / tbspaceinteractui / tbspace  场景委托入口按钮与场景名
    tbconstants                SPIRIT_STONE_ITEM_ID、委托上限与周期常量
"""
import json
import re

from app.game_data.cultivation import realm_maps
from meta_update import _int, _plain, _rows, _text


def _rows_of(tables, key):
    value = tables.get(key)
    if isinstance(value, dict):
        value = value.get("rows") or []
    return [row for row in _rows(value) if isinstance(row, dict)]


def _space_towns(tables):
    """tbspace 任意空间 → 沿 fatherSpace 命中 tbtown 的城镇 id（用于定位当前所在城镇）。"""
    town_ids = {_int(row.get("id")) for row in _rows_of(tables, "tbtown") if _int(row.get("id"))}
    father_of = {}
    for row in _rows_of(tables, "tbspace"):
        sid = _int(row.get("id"))
        if not sid:
            continue
        father = row.get("fatherSpace")
        if isinstance(father, dict):
            father = father.get("id")
        father_of[sid] = _int(father)
    out = {}
    for sid in father_of:
        cur, seen = sid, set()
        while cur and cur not in seen:
            seen.add(cur)
            if cur in town_ids:
                out[str(sid)] = cur
                break
            cur = father_of.get(cur, 0)
    return out


def _quest_index(tables, npcs):
    """委托详情：名称、目标文本、地点、目标物/怪物/NPC、数量与动作类型。"""
    index = {}
    for row in _rows_of(tables, "tbquest"):
        quest_id = _int(row.get("id"))
        if not quest_id:
            continue
        raw_texts, submit_npc = [], 0
        for objective in row.get("objectives") or []:
            if not isinstance(objective, dict):
                continue
            raw = _text(objective.get("description"))
            if raw:
                raw_texts.append(raw)
            if _int(objective.get("submitNpcID")):
                submit_npc = _int(objective.get("submitNpcID"))
        raw = raw_texts[0] if raw_texts else ""
        highlights = [_plain(match) for match in
                      re.findall(r"<color=[^>]+>(.*?)</color>", raw, re.S)]
        places = [text for text in highlights if "." in text or "·" in text]
        location = "、".join(places)
        target = next((text for text in highlights if text not in places), "")
        if not places and highlights:
            location, target = highlights[0], (highlights[-1] if len(highlights) > 1 else "")
        objective = "；".join(_plain(text) for text in raw_texts)
        count = 0
        match = re.search(r"(?:采集|收集|击败|击杀|讨伐|交付|护送|寻找)[^0-9，。；]{0,12}?(\d+)\s*(?:个|只|名|位|株|份|张|块|颗|枚|瓶|根|朵)", objective)
        if match:
            count = int(match.group(1))
        quality = ""
        quality_match = re.search(r"[（(]([^）)]+品质)[）)]", objective)
        if quality_match:
            quality = quality_match.group(1)
        action = "其他"
        for keyword, label in (("采集", "采集"), ("采药", "采集"), ("收集", "收集"),
                               ("击败", "讨伐"), ("击杀", "讨伐"), ("讨伐", "讨伐"), ("除患", "讨伐"),
                               ("切磋", "切磋"), ("交谈", "访谈"), ("访谈", "访谈"),
                               ("打听", "访谈"), ("询问", "访谈"),
                               ("疏经导脉", "行医"), ("行医", "行医"),
                               ("赠礼", "赠礼"), ("亲密度", "赠礼"),
                               ("炼制", "炼制"), ("筹备", "筹备"),
                               ("交付", "交付"), ("送达", "交付"), ("护送", "交付")):
            if keyword in objective:
                action = label
                break
        if action == "切磋" and not count:
            count = 1
        index[quest_id] = {
            "name": _plain(row.get("name")) or "未识别任务",
            "objective": objective,
            "location": location,
            "target": target,
            "count": count,
            "quality": quality,
            "action": action,
            "submit_npc": submit_npc,
            "submit_npc_name": npcs.get(submit_npc, ""),
        }
    return index


def _npc_names(tables):
    names = {}
    for row in _rows_of(tables, "tbnpcbasecfg"):
        npc_id = _int(row.get("id"))
        if npc_id:
            names[npc_id] = _text(row.get("npcName")) or "未识别角色"
    return names


def _item_index(tables):
    items = {}
    for row in _rows_of(tables, "tbitem"):
        item_id = _int(row.get("id"))
        if item_id:
            items[item_id] = {
                "name": _plain(row.get("itemName")) or "未识别物品",
                "type": _int(row.get("itemType")),
                "quality": _int(row.get("quality")),
                "price": _int(row.get("price")),
            }
    return items


def _drops(tables):
    """奖励掉落 → {drop_id: [(item_id, count_min, count_max)]}（取首个 variant，避免多层变体重复累加）。"""
    drops = {}
    for row in _rows_of(tables, "tbrewarddrop"):
        drop_id = _int(row.get("id"))
        if not drop_id:
            continue
        variants = [v for v in row.get("variants") or [] if isinstance(v, dict)]
        variant = variants[0] if variants else {}
        entries = []
        for entry in variant.get("dropList") or []:
            if isinstance(entry, dict) and _int(entry.get("itemId")):
                entries.append((_int(entry.get("itemId")),
                                _int(entry.get("itemCountMin"), 1),
                                _int(entry.get("itemCountMax"), 1)))
        drops[drop_id] = entries
    return drops


def _city_condition(cond_rows, cond_id):
    """解析城镇声望门槛，返回 (town_id, threshold)。

    优先按 alias（CITY_120_REP_GE_800），缺失时回退条件表达式 AST 的「城镇声望至少」(townId, value)，
    与 NpcDealBagGridCell.CollectCall / IsNpcItemDealUnlocked 口径一致。
    """
    row = cond_rows.get(_int(cond_id))
    if not row:
        return None
    alias = str(row.get("alias") or "")
    match = re.match(r"CITY_(\d+)_REP_GE_(\d+)$", alias)
    if match:
        return int(match.group(1)), int(match.group(2))
    cond = row.get("condition")
    if isinstance(cond, dict):
        func = cond.get("func") or []
        args = cond.get("args") or []
        name = ""
        if isinstance(func, list) and len(func) >= 2 and isinstance(func[1], dict):
            idx = func[1].get("index")
            if isinstance(idx, list) and len(idx) >= 2 and isinstance(idx[1], dict):
                name = str(idx[1].get("value") or "")
        if name == "城镇声望至少" and len(args) >= 2:
            try:
                return int(args[0][1]["value"]), int(args[1][1]["value"])
            except (TypeError, ValueError, KeyError, IndexError):
                return None
    return None


def _sum_drop(entries, rep_by_item, stone_item_id):
    stones_min = stones_max = 0
    rep_min, rep_max = {}, {}
    for item_id, low, high in entries:
        low = max(0, low)
        high = max(low, high)
        if item_id == stone_item_id:
            stones_min += low
            stones_max += high
        elif item_id in rep_by_item:
            town_id = rep_by_item[item_id]
            rep_min[town_id] = rep_min.get(town_id, 0) + low
            rep_max[town_id] = rep_max.get(town_id, 0) + high
    return stones_min, stones_max, rep_min, rep_max


def _commission_actions(tables):
    """找出「声誉.打开当前场景委托界面」的交互动作 id（ISIL IsCommissionEntryAction 口径）。"""
    ids = set()
    for row in _rows_of(tables, "tbinteractaction"):
        expr = row.get("interactExpr")
        blob = json.dumps(expr or {}, ensure_ascii=False)
        if "打开当前场景委托界面" in blob:
            ids.add(_int(row.get("id")))
    return ids


def _entry_info(tables, scene_id, action_ids):
    """场景委托按钮名与场景名，全部从配置派生，不写死场景/按钮 id。"""
    scene_name, label = "", ""
    for row in _rows_of(tables, "tbspace"):
        if _int(row.get("id")) == scene_id:
            scene_name = _plain(row.get("spaceName"))
            break
    if action_ids and scene_id:
        for row in _rows_of(tables, "tbspaceinteractui"):
            if _int(row.get("spaceId")) == scene_id and _int(row.get("interactActionId")) in action_ids:
                label = _plain(row.get("textName"))
                if label:
                    break
    return scene_name, label or "委托"


def build(tables):
    items = _item_index(tables)
    npcs = _npc_names(tables)
    quests = _quest_index(tables, npcs)
    drops = _drops(tables)
    cond_rows = {_int(row.get("id")): row for row in _rows_of(tables, "tbconditionexpr")
                 if _int(row.get("id"))}
    constants_rows = _rows_of(tables, "tbconstants")
    constants = constants_rows[0] if constants_rows else {}
    realm_names, layer_realms = realm_maps(
        _rows_of(tables, "tbcultivaterealm"), _rows_of(tables, "tbcultivatephase"),
        _rows_of(tables, "tbcultivatelayer"), _plain)
    space_realms = {_int(row.get("id")): _int(row.get("realm_id"))
                    for row in _rows_of(tables, "tbspace") if _int(row.get("id"))}

    stone_item_id = _int(constants.get("SPIRIT_STONE_ITEM_ID"))
    stone_name = items.get(stone_item_id, {}).get("name", "灵石")
    max_accepted = _int(constants.get("COMMISSION_TASK_MAX_ACCEPTED_PER_FORCE"), 10) or 10
    completion_days = _int(constants.get("COMMISSION_TASK_COMPLETION_DAYS"), 90)
    refresh_days = _int(constants.get("COMMISSION_TASK_REFRESH_DAYS"), 30)
    action_ids = _commission_actions(tables)

    towns = []
    for row in _rows_of(tables, "tbtown"):
        town_id = _int(row.get("id"))
        towns.append({
            "id": town_id,
            "name": _plain(row.get("townName")) or "未识别城镇",
            "desc": _plain(row.get("townDesc")),
            "order": _int(row.get("displayOrder")),
            "reputation_id": _int(row.get("townReputationId")),
        })
    town_by_id = {item["id"]: item for item in towns}

    rep_cfg = {_int(row.get("id")): row for row in _rows_of(tables, "tbcityreputation")}

    # 城镇声望货币：物品名「<城镇名>声望」与城镇名对应；灵石 id 取自 tbconstants.SPIRIT_STONE_ITEM_ID。
    rep_by_item, item_by_town = {}, {}
    for item_id, item in items.items():
        name = item["name"]
        if item["type"] != 5 or not name.endswith("声望"):
            continue
        town_name = name[:-2]
        for town in towns:
            if town["name"] == town_name:
                rep_by_item[item_id] = town["id"]
                item_by_town[town["id"]] = item_id
                break

    # 货架池：按 (rotation_group, threshold, item) 合并多 NPC 重复配置。
    # rotation_group > 0 的每个组每期独立抽 1 件上架，同池高门槛组只是加开轮换槽位而非重复配置。
    pool_items = {}
    pool_meta = {}
    shelf_npcs = {}
    for rule in _rows_of(tables, "tbnpcbagrule"):
        npc_id = _int(rule.get("npcId"))
        for supply in rule.get("supplyItemList") or []:
            if not isinstance(supply, dict):
                continue
            condition = _city_condition(cond_rows, supply.get("dealCondId"))
            if not condition:
                continue
            town_id, threshold = condition
            if town_id not in town_by_id:
                continue
            item_id = _int(supply.get("itemId"))
            item = items.get(item_id) or {"name": "未识别物品", "price": 0,
                                          "quality": 0, "type": 0}
            group = _int(supply.get("rotationGroup"))
            stock = max(1, _int(supply.get("count"), 1))
            pool_items.setdefault((town_id, group, threshold), {})[item_id] = {
                "item": item_id,
                "name": item["name"],
                "price": _int(item.get("price")),
                "quality": _int(item.get("quality")),
                "type": _int(item.get("type")),
                "count": stock,
                "cost_item": _int(supply.get("costItemId")),
            }
            pool_meta[(town_id, group)] = {
                "rotation": group > 0,
                "supply_type": _int(supply.get("supplyType")),
            }
            shelf_npcs.setdefault(town_id, {}).setdefault(npc_id, 0)
            shelf_npcs[town_id][npc_id] += 1

    # 委托势力：force_type=1 对应城镇；force_type=2 是宗门委托，不在此模块。
    force_to_town = {}
    for row in _rows_of(tables, "tbcommissionforce"):
        if _int(row.get("force_type")) == 1:
            force_to_town[_int(row.get("id"))] = _int(row.get("parameter_id"))
    refresh = {}
    for row in _rows_of(tables, "tbcommissionforcetaskrefresh"):
        force_id = _int(row.get("force_id"))
        if force_id in force_to_town:
            refresh[force_id] = {
                "count": _int(row.get("refresh_task_count")),
                "enabled": bool(row.get("enabled")),
                "npc": _int(row.get("entry_npc_id")),
                "scene": _int(row.get("entry_scene_id")),
                "realm_section": _int(row.get("realm_section")),
            }

    pool_by_force = {}
    for row in _rows_of(tables, "tbcommissiontaskpool"):
        force_id = _int(row.get("force_id"))
        if force_id not in force_to_town:
            continue
        drop_id = _int(row.get("reward_drop_id"))
        stones_min, stones_max, rep_min, rep_max = _sum_drop(
            drops.get(drop_id) or [], rep_by_item, stone_item_id)
        quest_id = _int(row.get("quest_id"))
        quest = quests.get(quest_id) or {}
        town_id = force_to_town[force_id]
        pool_by_force.setdefault(force_id, []).append({
            "id": _int(row.get("id")),
            "quest": quest_id,
            "name": quest.get("name") or "未识别任务",
            "objective": quest.get("objective", ""),
            "location": quest.get("location", ""),
            "target": quest.get("target", ""),
            "count": quest.get("count", 0),
            "quality": quest.get("quality", ""),
            "action": quest.get("action", "其他"),
            "submit_npc": quest.get("submit_npc", 0),
            "submit_npc_name": quest.get("submit_npc_name", ""),
            "type": _int(row.get("task_type")),
            "difficulty": _int(row.get("difficulty"), 1),
            "weight": _int(row.get("weight")),
            "scope": _int(row.get("refresh_scope")),
            "realm_section": _int(row.get("realm_section")),
            "reputation": rep_min.get(town_id, 0),
            "reputation_max": rep_max.get(town_id, 0),
            "stones": stones_min,
            "stones_max": stones_max,
        })

    titles_by_town = {}
    for row in _rows_of(tables, "tbreputationtitle"):
        if _int(row.get("titleType")) != 2:
            continue
        town_id = _int(row.get("targetId"))
        titles_by_town.setdefault(town_id, []).append({
            "id": _int(row.get("id")),
            "min": _int(row.get("minValue")),
            "max": _int(row.get("maxValue")),
            "name": _plain(row.get("titleName")),
            "desc": _plain(row.get("titleDesc")),
        })
    for list_ in titles_by_town.values():
        list_.sort(key=lambda item: item["min"])

    warnings = []
    result = []
    for town in towns:
        town_id = town["id"]
        force_id = next((key for key, value in force_to_town.items() if value == town_id), 0)
        info = refresh.get(force_id) or {}
        town_pools = []
        by_threshold = {}
        for (tid, group, threshold), item_map in sorted(pool_items.items()):
            if tid != town_id:
                continue
            pmeta = pool_meta.get((tid, group)) or {}
            tier_items = sorted(item_map.values(), key=lambda item: (item["price"], item["item"]))
            town_pools.append({
                "group": group,
                "threshold": threshold,
                "rotation": bool(pmeta.get("rotation")),
                "draws": 1 if group > 0 else len(tier_items),
                "supply_type": _int(pmeta.get("supply_type")),
                "items": tier_items,
            })
            tier = by_threshold.setdefault(threshold, {"items": {}, "pools": 0, "slots": 0})
            tier["pools"] += 1
            tier["slots"] += 1 if group > 0 else len(tier_items)
            for entry in tier_items:
                tier["items"][entry["item"]] = entry
        tiers = []
        for threshold in sorted(by_threshold):
            entry = by_threshold[threshold]
            tier_items = sorted(entry["items"].values(), key=lambda item: (item["price"], item["item"]))
            prices = [item["price"] for item in tier_items]
            tiers.append({
                "threshold": threshold,
                "items": tier_items,
                "pools": entry["pools"],
                "slots": entry["slots"],
                "price": min(prices) if prices else 0,
                "price_max": max(prices) if prices else 0,
            })
        scene_id = _int(info.get("scene"))
        scene_name, entry_label = _entry_info(tables, scene_id, action_ids)
        npc_id = 0
        if shelf_npcs.get(town_id):
            npc_id = max(shelf_npcs[town_id].items(), key=lambda pair: pair[1])[0]
        pool = pool_by_force.get(force_id) or []
        pool.sort(key=lambda item: (item["difficulty"], -item["reputation"], item["id"]))
        rep_row = rep_cfg.get(_int(town.get("reputation_id"))) or {}
        result.append({
            **town,
            "rep_item": item_by_town.get(town_id, 0),
            "initial_reputation": _int(rep_row.get("initialReputation")),
            "min_reputation": _int(rep_row.get("minReputation")),
            "max_reputation": _int(rep_row.get("maxReputation")),
            "force": force_id,
            "active": bool(info.get("enabled")) and bool(pool),
            "refresh_count": _int(info.get("count")),
            "refresh_npc": _int(info.get("npc")),
            "refresh_npc_name": npcs.get(_int(info.get("npc")), ""),
            "entry_scene": scene_id,
            "scene_name": scene_name,
            "entry_label": entry_label,
            "realm_req": space_realms.get(scene_id) or None,
            "realm_req_name": realm_names.get(str(space_realms.get(scene_id) or "")) or "",
            "shelf": {
                "npc": npc_id,
                "npc_name": npcs.get(npc_id, ""),
                "tiers": tiers,
                "pools": town_pools,
                "gates": [tier["threshold"] for tier in tiers],
            },
            "pool": pool,
            "titles": titles_by_town.get(town_id) or [],
        })

    for town in result:
        if town["active"] and not town["shelf"]["tiers"]:
            warnings.append("%s 有委托但未配置声望货架" % town["name"])
        if town["shelf"]["tiers"] and not town["force"]:
            warnings.append("%s 有货架但未配置委托势力" % town["name"])
        if not town["rep_item"] and town["pool"]:
            warnings.append("%s 未匹配到城镇声望奖励物品，委托声望收益可能显示为 0" % town["name"])
    active = [town for town in result if town["active"]]
    result.sort(key=lambda town: (0 if town["active"] else 1, town["order"], town["id"]))
    return {
        "schema": 1,
        "constants": {
            "stone_item": stone_item_id,
            "stone_name": stone_name,
            "max_accepted": max_accepted,
            "completion_days": completion_days,
            "refresh_days": refresh_days,
        },
        "towns": result,
        "realm_names": realm_names,
        "layer_realms": layer_realms,
        "space_towns": _space_towns(tables),
        "active_count": len(active),
        "shelf_count": len([town for town in result if town["shelf"]["tiers"]]),
        "warnings": warnings,
    }
