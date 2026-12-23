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
