"""按任务目标解析收集和提交，保留原始目标顺序。"""
from app import tablekit
from app.tablekit import _call_parts, _int, _plain, _table_rows
from app.game_data.inventory import bag_slots, item_id


def _value(arg):
    if isinstance(arg, list) and len(arg) == 2 and isinstance(arg[1], dict):
        if arg[0] == "int":
            return _int(arg[1].get("value"))
        if arg[0] == "list":
            return [_value(v) for v in arg[1].get("elements", [])]
    return None


def requirements(node):
    if isinstance(node, list):
        for child in node:
            yield from requirements(child)
    elif isinstance(node, dict):
        if "func" in node:
            name, index, args = _call_parts(node)
            kind = index or name
            if kind in ("提交物品", "收集物品", "npc提交物品", "提交物品列表"):
                vals = [_value(a) for a in args]
                npc = vals.pop(0) if kind == "npc提交物品" and vals else 0
                if kind == "提交物品列表" and len(vals) == 2 and all(isinstance(v, list) for v in vals):
                    pairs = zip(*vals) if len(vals[0]) == len(vals[1]) else [(None, None)]
                else:
                    pairs = [vals if len(vals) == 2 else (None, None)]
                for iid, count in pairs:
                    yield (kind != "收集物品", iid if isinstance(iid, int) else None,
                           count if isinstance(count, int) else None, npc)
        for child in node.values():
            yield from requirements(child)


def delivery_index(tables):
    def index(key):
        return {_int(r["id"]): r for r in _table_rows(tables.get(key)) if isinstance(r, dict) and "id" in r}

    en = tablekit.TEXT_LANGUAGE.startswith("en")
    types = index("tbquesttype")
    items, routes = index("tbitem"), index("tbsourceroute")
    npcs, flows = index("tbnpcbasecfg"), index("tbgameactionflow")
    quests = index("tbquest")
    result = {}
    for qid, q in quests.items():
        text = types.get(q.get("type"), {}).get("text")
        label = _plain(text.get("zh-Hans") if isinstance(text, dict) else text).strip("[]")
        if label not in ("主线", "支线", "Main Story", "Side Quest"):
            continue
        main = label in ("主线", "Main Story")
        targets = []
        _, trigger, args = _call_parts(q.get("triggerExpr") or {})
        prev = quests.get(_value(args[0]), {}) if trigger == "任务提交" and args else {}
        for obj in q.get("objectives") or []:
            if not isinstance(obj, dict):
                continue
            found = {}
            for key in ("activeFlowId", "submitFlowId"):
                for submit, iid, count, npc in requirements(flows.get(obj.get(key))):
                    item = items.get(iid, {})
                    recipient = npc or obj.get("submitNpcID")
                    sources = [_plain(routes.get(r, {}).get("des")) for r in item.get("sourceRoutes") or []]
                    sources = [s for s in sources if s]
                    if prev and (not sources or len(sources) == 1 and ("任务" in sources[0] or "quest" in sources[0].lower())):
                        prefix = "Previous quest · " if en else "前置 · "
                        sources.append(prefix + _plain(prev.get("name")) + " · " + _plain(prev.get("description")))
                    if (iid, count) not in found or submit:
                        found[iid, count] = dict(id=iid, count=count, submit=submit,
                            name=_plain(item.get("itemName")) or "未识别物品",
                            npc=_plain(npcs.get(recipient, {}).get("npcName")),
                            option=_plain(obj.get("submitOptionText")), sources=sources)
            if found:
                targets.append(dict(text=_plain(obj.get("description")), needs=list(found.values())))
        if targets and (not main or any(n["submit"] for t in targets for n in t["needs"])):
            result[str(qid)] = dict(id=qid, name=_plain(q.get("name")), main=main, targets=targets)
    return result


def with_inventory(deliveries, player):
    bag = player.get("bag") or {}
    counts = {}
    for key, entry in bag_slots(bag.get("items") if isinstance(bag, dict) else bag):
        if isinstance(entry, dict):
            if entry.get("is_equipped"):
                continue
            iid = _int(item_id(entry, key))
            count = _int(entry.get("count", entry.get("num", 1)))
        else:
            iid, count = _int(key), _int(entry)
        if iid and count > 0:
            counts[iid] = counts.get(iid, 0) + count
    return {k: dict(q, targets=[dict(t, needs=[dict(n, have=counts.get(n["id"], 0))
                    for n in t["needs"]]) for t in q["targets"]]) for k, q in deliveries.items()}
