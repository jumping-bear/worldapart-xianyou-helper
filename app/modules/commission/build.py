"""只保留任务说明和奖励候选。池中出现不代表玩家可接。"""
import re
from collections import defaultdict

from app.tablekit import _plain, _table_rows, build_spaces
from app.game_data.delivery import requirements
from app.game_data.rewards import quest_drop_items as _quest_drop_items


def build(tables):
    def rows(table):
        return _table_rows(tables.get(table))

    def name(row):
        return re.sub(r"^\[[^]]+\]\s*", "", _plain(row.get("name")))

    types = {r["id"] for r in rows("tbquesttype")
             if _plain(r.get("text")).strip("[]") in ("委托", "Commission")}
    spaces = build_spaces(tables)
    entrances = {}
    for r in rows("tbcommissionforcetaskrefresh"):
        if r.get("enabled"):
            space = spaces.get(str(r.get("entry_scene_id")), {})
            entrances[r["force_id"]] = " / ".join(space.get("path") or []) or space.get("name", "")
    items = {r["id"]: _plain(r.get("itemName")) for r in rows("tbitem")}
    npcs = {r["id"]: _plain(r.get("npcName")) for r in rows("tbnpcbasecfg")}
    drops = {str(r["id"]): r for r in rows("tbrewarddrop")}
    flows = {r["id"]: r for r in rows("tbgameactionflow")}
    pools, by_quest = {}, defaultdict(list)
    for r in rows("tbcommissiontaskpool"):
        pid, force = str(r["id"]), r["force_id"]
        pools[pid] = {"quest": r["quest_id"], "force": force}
        by_quest[r["quest_id"]].append(r)

    tasks = []
    for r in rows("tbquest"):
        if r.get("type") not in types:
            continue
        qid = r["id"]
        title = name(r) or "未识别委托"
        group = _plain(r.get("taskGroup")) or title.split("·")[0].strip()
        linked = by_quest[qid]
        locations = [entrances.get(row["force_id"]) for row in linked]
        goals, needs = [], {}
        rewards = [row.get("reward_drop_id") for row in linked] + [r.get("rewardId")]
        for obj in r.get("objectives") or []:
            text = _plain(obj.get("description"))
            npc = npcs.get(obj.get("submitNpcID"))
            if text:
                goals.append(text + (" · " + npc if npc and npc not in text else ""))
            rewards.append(obj.get("rewardId"))
            for field in ("activeFlowId", "submitFlowId"):
                for submit, iid, amount, who in requirements(flows.get(obj.get(field))):
                    if iid and amount:
                        needs[iid, amount] = {"id": iid, "name": items.get(iid) or "未识别物品",
                                              "count": amount}
        prizes = [items.get(iid) or "未识别物品" for drop in rewards if drop
                  for iid, _, _ in _quest_drop_items(drops, drop)]
        tasks.append({"id": qid, "name": title, "group": group, "hidden": bool(r.get("hidden")),
                      "locations": list(dict.fromkeys(filter(None, locations))),
                      "goals": list(dict.fromkeys(goals)), "desc": _plain(r.get("description")),
                      "needs": list(needs.values()), "prizes": list(dict.fromkeys(prizes))})
    if not tasks:
        raise ValueError("委托任务表为空")
    return {"schema": 1, "tasks": tasks, "pools": pools}
