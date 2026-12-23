# -*- coding: utf-8 -*-
"""赌石：配置表 → 模块快照。

数据来源：
    tbgamblestonerawtemplate / fleshquality / crack / bloom / embryoexchangeband
    tbgamblestonebuyoffer / buyoffernpc / tbitem / tbalchemyprototype
    tbnpcbagrule / tbnpcbasecfg / tbinitialspacenpc / tbspace / tbconditionexpr
    tbconstants

快照内只放展示与推算需要的字段，不保存原始配置表的全部列。
"""
import math
import random

from meta_update import _int, _plain, _rows, _text, build_realms, build_spaces

QUALITY_NAMES = ["白", "绿", "蓝", "紫", "橙"]
SLOT_NAMES = {"1": "攻击", "2": "防御", "3": "辅助", "4": "速度"}
RISK_ORDER = {"稳健": 0, "均衡": 1, "波动": 2, "高风险": 3}
_TEMPLATE_SAMPLES = 9000
_BLOOM_WEIGHT_KEYS = ("w_white", "w_green", "w_blue", "w_purple", "w_orange")
# 以下为游戏代码内的固定规则参数（GambleStoneRuntime.CurrentValue / BuildCracks / BuildBlooms ISIL）。
_CRACK_FACTOR_FLOOR = 0.15
_LEGEND_FLOOR_CRACK_FACTOR = 0.5
_THROUGH_CRACK_ID = 403
_MAX_CRACKS = 4
_MAX_BLOOMS = 5


def _num(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _weighted_index(rng, weights):
    """按权重抽一个下标；权重全 0 时返回 0。"""
    total = 0.0
    for weight in weights or []:
        total += max(0.0, _num(weight))
    if total <= 0:
        return 0
    pick = rng.random() * total
    for index, weight in enumerate(weights):
        weight = max(0.0, _num(weight))
        if weight <= 0:
            continue
        pick -= weight
        if pick <= 0:
            return index
    return max(0, len(weights) - 1)


def _pick(rng, rows, weights):
    if not rows:
        return None
    return rows[min(_weighted_index(rng, weights), len(rows) - 1)]


def _bloom_weight(row, quality):
    """玉纹权重按璞石品质（1=白…5=橙）取 w_white…w_orange，不用玉肉 id 或物品品质。"""
    index = _int(quality) - 1
    if 0 <= index < len(_BLOOM_WEIGHT_KEYS):
        return _num(row.get(_BLOOM_WEIGHT_KEYS[index]))
    return 0.0


def _roll_flesh(rng, template, flesh_rows):
    """游戏 RollFlesh：WeightedRoll 返回下标，查 id=下标+1，缺失回退表首行。"""
    rows = flesh_rows or []
    if not rows:
        return None
    target_id = _weighted_index(rng, template.get("flesh_quality_weights") or []) + 1
    for row in rows:
        if _int(row.get("id")) == target_id:
            return row
    return rows[0]


def _bloom_pool(bloom_rows, quality):
    rows, weights = [], []
    for row in bloom_rows or []:
        weight = _bloom_weight(row, quality)
        if weight > 0:
            rows.append(row)
            weights.append(weight)
    return rows, weights


def _crack_pool(crack_rows, weights):
    """游戏 PickCrack：按表 DataList 顺序对齐 crack_type_weights，剔除 0 权重项再抽下标。"""
    rows, picked_weights = [], []
    for row, weight in zip(crack_rows or [], weights or []):
        weight = _num(weight)
        if weight > 0:
            rows.append(row)
            picked_weights.append(weight)
    return rows, picked_weights


def _draw_pool(rng, pool):
    rows, weights = pool
    if not rows:
        return None
    return rows[min(_weighted_index(rng, weights), len(rows) - 1)]


def compute_value(flesh, blooms, cracks, price_factor=1.0):
    """单块璞石满解价值（不含天赋），对应游戏 CurrentValue 在全部可见时的口径。

    满解：玉肉基础价 + Σmax(玉纹 floor_add, 玉肉基础价×ratio_add)，乘模板 price_factor，
    再乘裂痕折损系数 Π(1-base_loss)（最低不低于游戏下限）；有玉纹天成时乘 legend_factor
    并保底 legend_floor（含贯穿裂时保底折半），最终向上取整且至少为 1。
    配置里的 anchor_ratio / open_float 未参与游戏 CurrentValue 计算，不在这里乘 80%。
    """
    flesh = flesh or {}
    if not flesh:
        return 0
    base_value = _num(flesh.get("base_value"))
    bloom_add = 0.0
    legend_mult = 1.0
    legend_floor = 0.0
    has_legend = False
    for bloom in blooms or []:
        if bloom.get("is_legend"):
            has_legend = True
            legend_mult *= _num(bloom.get("legend_factor"), 1.0)
            legend_floor = max(legend_floor, _num(bloom.get("legend_floor")))
        else:
            bloom_add += max(_num(bloom.get("floor_add")), base_value * _num(bloom.get("ratio_add")))
    loss_factor = 1.0
    has_through_crack = False
    for crack in cracks or []:
        loss_factor *= 1.0 - _num(crack.get("base_loss"))
        if _int(crack.get("id")) == _THROUGH_CRACK_ID:
            has_through_crack = True
    value = (base_value + bloom_add) * _num(price_factor, 1.0) * max(_CRACK_FACTOR_FLOOR, loss_factor)
    if has_legend:
        floor_value = legend_floor * (_LEGEND_FLOOR_CRACK_FACTOR if has_through_crack else 1.0)
        value = max(value * legend_mult, floor_value)
    return max(1, int(math.ceil(value)))


def allowed_bands(bands, quality, item_id=0):
    """品质可用的兑换价格带；专属璞石只走自己的专属带。"""
    exclusive = [band for band in bands or []
                 if _int(band.get("exclusive_item_id")) == _int(item_id) and _int(item_id)]
    if exclusive:
        return sorted(exclusive, key=lambda band: _int(band.get("min_value")))
    result = [band for band in bands or []
              if not _int(band.get("exclusive_item_id")) and _int(quality) in (band.get("qualities") or [])]
    return sorted(result, key=lambda band: (_int(band.get("min_value")), _int(band.get("id"))))


def _sample_value(rng, template, flesh_rows, bloom_rows, crack_rows, pools=None):
    flesh = _roll_flesh(rng, template, flesh_rows)
    quality = _int(template.get("quality"))
    if pools is not None and "crack" not in pools:
        pools["crack"] = _crack_pool(crack_rows, template.get("crack_type_weights") or [])
    crack_pool = pools["crack"] if pools is not None else _crack_pool(crack_rows, template.get("crack_type_weights") or [])
    bloom_key = ("bloom", quality)
    if pools is not None and bloom_key not in pools:
        pools[bloom_key] = _bloom_pool(bloom_rows, quality)
    bloom_pool = pools[bloom_key] if pools is not None else _bloom_pool(bloom_rows, quality)

    bloom_count = min(_MAX_BLOOMS, max(0, _weighted_index(rng, template.get("bloom_count_weights") or [])))
    crack_count = min(_MAX_CRACKS, max(0, _weighted_index(rng, template.get("crack_count_weights") or [])))
    blooms = [_draw_pool(rng, bloom_pool) for _ in range(bloom_count)]
    cracks = [_draw_pool(rng, crack_pool) for _ in range(crack_count)]
    return compute_value(flesh, [row for row in blooms if row], [row for row in cracks if row],
                         _num(template.get("price_factor"), 1.0))


def _stats(template, flesh_rows, bloom_rows, crack_rows, bands):
    rng = random.Random(0x5A17 + _int(template.get("item_id")))
    pools = {}
    values = [_sample_value(rng, template, flesh_rows, bloom_rows, crack_rows, pools)
              for _ in range(_TEMPLATE_SAMPLES)]
    values.sort()
    count = len(values) or 1
    p10 = values[int(count * 0.10)] if values else 0
    p50 = values[count // 2] if values else 0
    p90 = values[min(count - 1, int(count * 0.90))] if values else 0
    mean = sum(values) / count if values else 0
    spread = p90 / max(1.0, p10)
    if spread < 2.6:
        risk = "稳健"
    elif spread < 4.0:
        risk = "均衡"
    elif spread < 6.0:
        risk = "波动"
    else:
        risk = "高风险"

    band_rows = []
    for band in allowed_bands(bands, _int(template.get("quality")), _int(template.get("item_id"))):
        minimum = _int(band.get("min_value"))
        chance = sum(1 for value in values if value >= minimum) / count
        band_rows.append({
            "id": _int(band.get("id")), "name": band.get("name"),
            "min_value": minimum, "chance": round(chance * 100, 1),
        })
    low_chance = band_rows[0]["chance"] if band_rows else 0
    top_chance = band_rows[-1]["chance"] if band_rows else 0
    if top_chance >= 25:
        style = "冲档"
    elif low_chance >= 85 and spread < 4:
        style = "保底"
    else:
        style = "均衡"
    return {
        "mean": int(round(mean)), "p10": int(round(p10)),
        "p50": int(round(p50)), "p90": int(round(p90)),
        "spread": round(spread, 2), "risk": risk, "style": style,
        "low_chance": low_chance, "top_chance": top_chance,
        "bands": band_rows,
    }


def _condition_info(condition_id, conditions, spaces):
    condition_id = _int(condition_id)
    if not condition_id:
        return {"id": 0, "city_id": 0, "city": "", "need": 0, "text": "常驻"}
    row = conditions.get(str(condition_id)) or {}
    names, values = [], []

    def walk(node):
        if isinstance(node, dict):
            for key, value in node.items():
                if key == "name" and isinstance(value, str) and value not in (
                        "int", "index", "string", "variable"):
                    names.append(value)
                elif key == "value" and isinstance(value, (int, float, str, bool)):
                    values.append(value)
                walk(value)
        elif isinstance(node, (list, tuple)):
            for child in node:
                walk(child)

    walk(row.get("condition"))
    city_id = need = 0
    if "城镇声望至少" in names or "城镇声望至少" in values:
        ints = [value for value in values if isinstance(value, int) and not isinstance(value, bool)]
        if len(ints) >= 2:
            city_id, need = ints[-2], ints[-1]
    city = (spaces.get(str(city_id)) or {}).get("name") or ""
    text = ("%s声望 ≥ %d" % (city, need)) if city else ("声望 ≥ %d" % need if need else "条件未记录")
    return {"id": condition_id, "city_id": city_id, "city": city, "need": need, "text": text}


def _prototype_info(proto_id, prototypes, items, realms):
    proto = prototypes.get(str(proto_id)) or {}
    item = items.get(str(proto_id)) or {}
    name = item.get("name") or _text(proto.get("name")) or "未识别器胚"
    realm_id = _int(item.get("cultivate_realm"))
    slot = _int(proto.get("slot_type"))
    return {
        "id": _int(proto_id), "name": name,
        "realm": realm_id, "realm_name": realms.get(str(realm_id)) or "未识别境界",
        "slot": slot, "slot_name": SLOT_NAMES.get(str(slot), ""),
    }


def build(tables):
    items_raw = {str(_int(row.get("id"))): row for row in _rows(tables.get("tbitem"))
                 if isinstance(row, dict) and row.get("id") is not None}
    realms = build_realms(tables)
    spaces = build_spaces(tables)

    def item_info(item_id):
        row = items_raw.get(str(item_id)) or {}
        return {
            "id": _int(item_id),
            "name": _text(row.get("itemName")) or "未识别璞石",
            "price": _int(row.get("price")),
            "quality": _int(row.get("quality")),
            "cultivate_realm": _int(row.get("cultivateRealm")),
            "desc": _plain(row.get("itemDesc")),
        }

    descriptions = {}
    for item_id, row in items_raw.items():
        descriptions[item_id] = _plain(row.get("itemDesc"))

    flesh_rows = []
    for row in _rows(tables.get("tbgamblestonefleshquality")):
        if not isinstance(row, dict) or row.get("id") is None:
            continue
        flesh_rows.append({
            "id": _int(row.get("id")), "name": _text(row.get("name")) or "未识别玉肉",
            "short_name": _text(row.get("short_name")),
            "base_value": _int(row.get("base_value")),
            "anchor_ratio": round(_num(row.get("anchor_ratio"), 0.8), 4),
        })
    # 保持配置表 DataList 顺序：玉肉缺省回退首行、裂痕权重按下标对齐表顺序。

    crack_rows = []
    for row in _rows(tables.get("tbgamblestonecrack")):
        if not isinstance(row, dict) or row.get("id") is None:
            continue
        crack_rows.append({
            "id": _int(row.get("id")), "name": _text(row.get("name")) or "未识别裂痕",
            "base_loss": round(_num(row.get("base_loss")), 4),
        })

    bloom_rows = []
    for row in _rows(tables.get("tbgamblestonebloom")):
        if not isinstance(row, dict) or row.get("id") is None:
            continue
        bloom_rows.append({
            "id": _int(row.get("id")), "name": _text(row.get("name")) or "未识别玉纹",
            "rarity": _int(row.get("rarity")),
            "floor_add": round(_num(row.get("floor_add")), 4),
            "ratio_add": round(_num(row.get("ratio_add")), 4),
            "find_stim": _int(row.get("find_stim")),
            "is_legend": bool(row.get("is_legend")),
            "legend_factor": round(_num(row.get("legend_factor")), 4),
            "legend_floor": round(_num(row.get("legend_floor")), 4),
            "w_white": _int(row.get("w_white")), "w_green": _int(row.get("w_green")),
            "w_blue": _int(row.get("w_blue")), "w_purple": _int(row.get("w_purple")),
            "w_orange": _int(row.get("w_orange")),
        })

    prototypes = {}
    for row in _rows(tables.get("tbalchemyprototype")):
        if isinstance(row, dict) and row.get("id") is not None:
            prototypes[str(_int(row.get("id")))] = row

    bands = []
    embryo_ids = set()
    for row in _rows(tables.get("tbgamblestoneembryoexchangeband")):
        if not isinstance(row, dict) or row.get("id") is None:
            continue
        embryo_ids |= {_int(value) for value in (row.get("embryo_id_list") or []) if _int(value)}
        bands.append(row)

    referenced_items = {}
    for row in _rows(tables.get("tbgamblestonerawtemplate")):
        if isinstance(row, dict) and _int(row.get("item_id")):
            referenced_items[str(_int(row.get("item_id")))] = item_info(row.get("item_id"))
    for embryo_id in embryo_ids:
        referenced_items[str(embryo_id)] = item_info(embryo_id)
    # 专属璞石也进物品表，否则页面按 exclusive_item_id 查不到名字。
    for row in bands:
        exclusive_id = _int(row.get("exclusive_stone_item_id"))
        if exclusive_id:
            referenced_items[str(exclusive_id)] = item_info(exclusive_id)

    bands_out = []
    for row in bands:
        qualities = [_int(value) for value in (row.get("allowed_stone_quality_list") or []) if _int(value)]
        embryo_list = [_prototype_info(value, prototypes, referenced_items, realms)
                       for value in (row.get("embryo_id_list") or []) if _int(value)]
        prices = [_int(value) for value in (row.get("embryo_price_list") or [])]
        for index, embryo in enumerate(embryo_list):
            if index < len(prices):
                embryo["price"] = prices[index]
        bands_out.append({
            "id": _int(row.get("id")),
            "name": _text(row.get("name")) or "未识别价格带",
            "qualities": qualities,
            "quality_names": [QUALITY_NAMES[q - 1] if 0 < q <= len(QUALITY_NAMES) else str(q) for q in qualities],
            "exclusive_item_id": _int(row.get("exclusive_stone_item_id")),
            "min_value": _int(row.get("min_value")),
            "embryos": embryo_list,
            "remark": _plain(row.get("remark")),
        })
    bands_out.sort(key=lambda band: (1 if band["exclusive_item_id"] else 0,
                                     band["min_value"], band["id"]))

    templates = []
    for row in _rows(tables.get("tbgamblestonerawtemplate")):
        if not isinstance(row, dict) or not _int(row.get("item_id")):
            continue
        item_id = _int(row.get("item_id"))
        info = referenced_items.get(str(item_id)) or item_info(item_id)
        name = info.get("name") or "未识别璞石"
        family, _, variant = name.partition("·")
        template = {
            "item_id": item_id, "name": name, "family": family.strip(),
            "variant": variant.strip() or name, "shape": _int(row.get("shape")),
            "quality": _int(row.get("quality")), "base_price": _int(row.get("base_price")) or info.get("price"),
            "open_float": round(_num(row.get("open_float")), 4),
            "price_factor": round(_num(row.get("price_factor"), 1.0), 4),
            "sale_ratio": round(_num((items_raw.get(str(item_id)) or {}).get("saleFixRatio"), 1.0), 4),
            "buy_offer_rule_id": _int(row.get("buy_offer_rule_id")),
            "can_gather_drop": bool(row.get("can_gather_drop")),
            "flesh_quality_weights": [_int(value) for value in (row.get("flesh_quality_weights") or [])],
            "crack_count_weights": [_int(value) for value in (row.get("crack_count_weights") or [])],
            "crack_type_weights": [_int(value) for value in (row.get("crack_type_weights") or [])],
            "bloom_count_weights": [_int(value) for value in (row.get("bloom_count_weights") or [])],
            "desc": descriptions.get(str(item_id), ""),
        }
        template["stats"] = _stats(template, flesh_rows, bloom_rows, crack_rows, bands_out)
        template["exclusive"] = any(_int(band.get("exclusive_item_id")) == item_id
                                    for band in bands_out)
        templates.append(template)
    templates.sort(key=lambda row: (row["quality"], row["item_id"]))

    # 收购商：10 位常驻买家，每位有 3 套报价对话变体，合并成一位。
    base_npcs = {str(_int(row.get("id"))): row for row in _rows(tables.get("tbnpcbasecfg"))
                 if isinstance(row, dict) and row.get("id") is not None}
    buyers = {}
    for row in _rows(tables.get("tbgamblestonebuyoffernpc")):
        if not isinstance(row, dict) or row.get("npc_id") is None:
            continue
        npc_id = _int(row.get("npc_id"))
        base = base_npcs.get(str(npc_id)) or {}
        lo = _int(row.get("offer_min_percent"), 100)
        hi = _int(row.get("offer_max_percent"), 100)
        buyer = buyers.get(npc_id)
        if buyer is None:
            buyers[npc_id] = {
                "id": npc_id,
                "name": _text(base.get("npcName")) or "未识别收购商",
                "title": _text(base.get("npcTitle")),
                "offer_min": lo, "offer_max": hi, "variants": 1,
            }
            continue
        buyer["offer_min"] = min(buyer["offer_min"], lo)
        buyer["offer_max"] = max(buyer["offer_max"], hi)
        buyer["variants"] += 1
    buyers_out = sorted(buyers.values(), key=lambda buyer: (-buyer["offer_max"], -buyer["offer_min"], buyer["name"]))

    # 杂货铺货架：按城市声望解锁。
    conditions = {str(_int(row.get("id"))): row for row in _rows(tables.get("tbconditionexpr"))
                  if isinstance(row, dict) and row.get("id") is not None}
    places = {str(_int(row.get("npcId"))): row for row in _rows(tables.get("tbinitialspacenpc"))
              if isinstance(row, dict) and row.get("npcId") is not None}
    stone_ids = {str(template["item_id"]) for template in templates}
    shops = []
    for row in _rows(tables.get("tbnpcbagrule")):
        if not isinstance(row, dict):
            continue
        supplied = [item for item in (row.get("supplyItemList") or [])
                    if isinstance(item, dict) and str(_int(item.get("itemId"))) in stone_ids]
        if not supplied:
            continue
        npc_id = _int(row.get("npcId"))
        base = base_npcs.get(str(npc_id)) or {}
        place = places.get(str(npc_id)) or {}
        space_id = _int(place.get("spaceId"))
        space = spaces.get(str(space_id)) or {}
        path = space.get("path") or []
        city = space.get("region") or (path[0] if path else "")
        shelves = {}
        for item in supplied:
            group = _int(item.get("rotationGroup"))
            cond_id = _int(item.get("dealCondId"))
            key = (group, cond_id)
            shelves.setdefault(key, []).append(item)
        shelf_rows = []
        for (group, cond_id), entries in shelves.items():
            condition = _condition_info(cond_id, conditions, spaces)
            stone_rows = []
            seen = set()
            for entry in entries:
                item_id = _int(entry.get("itemId"))
                if item_id in seen:
                    continue
                seen.add(item_id)
                info = referenced_items.get(str(item_id)) or item_info(item_id)
                stone_rows.append({"id": item_id, "name": info.get("name") or "未识别物品",
                                   "quality": next((t["quality"] for t in templates if t["item_id"] == item_id), 0),
                                   "price": info.get("price") or 0})
            stone_rows.sort(key=lambda stone: (stone["quality"], stone["id"]))
            shelf_rows.append({"group": group, "condition": condition, "stones": stone_rows})
        shelf_rows.sort(key=lambda shelf: (_int((shelf.get("condition") or {}).get("need")),
                                           _int(shelf.get("group"))))
        shops.append({
            "npc_id": npc_id,
            "name": _text(base.get("npcName")) or "未识别角色",
            "title": (path[-1] if path else "") or _text(base.get("npcTitle")) or "杂货铺",
            "npc_title": _text(base.get("npcTitle")),
            "city": city,
            "space_id": space_id,
            "space_path": " / ".join(path) or city,
            "shelves": shelf_rows,
        })
    shops.sort(key=lambda shop: (shop["city"], shop["name"]))

    constants = {}
    for row in _rows(tables.get("tbconstants")):
        if isinstance(row, dict):
            constants.update({key: value for key, value in row.items()
                              if isinstance(key, str) and key.startswith("GAMBLE_STONE")})
            break

    return {
        "schema": 1,
        "qualities": QUALITY_NAMES,
        "realms": realms,
        "slots": SLOT_NAMES,
        "items": referenced_items,
        "templates": templates,
        "flesh": flesh_rows,
        "cracks": crack_rows,
        "blooms": bloom_rows,
        "bands": bands_out,
        "buyers": buyers_out,
        "shops": shops,
        "constants": {
            "bloom_progress_percent": _int(constants.get("GAMBLE_STONE_BUY_OFFER_BLOOM_PROGRESS_PERCENT"), 10),
            "crack_progress_percent": _int(constants.get("GAMBLE_STONE_BUY_OFFER_CRACK_PROGRESS_PERCENT"), 10),
            "npc_cooldown_turns": _int(constants.get("GAMBLE_STONE_BUY_OFFER_NPC_COOLDOWN_TURNS"), 2),
        },
    }
