"""背包容器归一化。调用者依照各自存档格式解释槽位键和缺省数量。"""


def bag_slots(items):
    """逐条返回 (键, 内容)。列表下标不充当物品编号。"""
    if isinstance(items, dict):
        yield from items.items()
    elif isinstance(items, list):
        for entry in items:
            if isinstance(entry, dict):
                yield None, entry
            elif isinstance(entry, (list, tuple)) and len(entry) >= 2:
                yield entry[0], entry[1]


def item_id(entry, fallback=None):
    return entry.get("item_id", entry.get("itemId", entry.get("id", fallback)))


def _as_int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def bag_records(bag):
    """逐条读取背包条目，保留 purpose / 装备标记（偷、索要、赠礼、任务交付共用）。"""
    entries = bag.get("items") if isinstance(bag, dict) else bag
    keyed = isinstance(entries, dict)
    result = []
    for key, entry in bag_slots(entries):
        if isinstance(entry, dict):
            iid = _as_int(item_id(entry, key if keyed else None), 0)
            raw_count = entry.get("count") if "count" in entry else entry.get("num", 1)
            count = _as_int(raw_count, 1)
            raw_purpose = entry.get("purpose", entry.get("Purpose"))
            purpose = _as_int(raw_purpose) if raw_purpose is not None else None
            equipped = entry.get("is_equipped", entry.get("isEquipped", entry.get("IsEquipped", False)))
            result.append({"iid": iid, "count": count, "purpose": purpose,
                           "equipped": bool(equipped)})
        elif key is not None:
            # 兼容 [编号, 数量] 二元组列表；列表下标不充当编号（key 来自 entry[0]）。
            iid = _as_int(key, 0)
            result.append({"iid": iid, "count": _as_int(entry, 0),
                           "purpose": None, "equipped": False})
    return result


def bag_items(bag):
    """返回 [[物品id, 数量]]，供跨模块汇总玩家持有。"""
    return [[r["iid"], r["count"]] for r in bag_records(bag) if r["iid"] > 0]
