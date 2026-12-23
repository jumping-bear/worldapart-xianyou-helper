from collections import Counter
from app.game_data.records import READY_TO_SUBMIT, TERMINAL_QUEST_STATES, integer_keys
from app.tablekit import _int


def scan(obj, meta, state=None):
    player = obj.get("playerModel") or {}
    component = player.get("questComponent") or {}
    log = integer_keys(component.get("quests"))
    records = integer_keys((component.get("commission_task_component") or {}).get("force_records"))
    time = obj.get("currentGameTime") or {}
    month = (_int(time.get("year")), _int(time.get("month")))
    accepted, offered, unknown = set(), set(), set()
    for force, record in records.items():
        if not isinstance(record, dict):
            continue
        date = record.get("refresh_time") or {}
        current = all(month) and month == (_int(date.get("year")), _int(date.get("month")))
        for key, dest in (("accepted_task_ids", accepted), ("task_ids", offered)):
            if dest is offered and not current:
                continue
            for pid in record.get(key) or []:
                pool = (meta.get("pools") or {}).get(str(pid))
                if not pool or pool["force"] != force:
                    unknown.add((force, str(pid)))
                    continue
                dest.add(pool["quest"])

    groups, counts = {}, Counter()
    for task in meta.get("tasks") or []:
        qid = task["id"]
        code = _int((log.get(qid) or {}).get("state"))
        if qid in accepted and code in READY_TO_SUBMIT:
            status = "submit"
        elif qid in accepted and code not in TERMINAL_QUEST_STATES:
            status = "accepted"
        elif qid in offered and qid not in accepted:
            status = "listed"
        else:
            status = "archive"
        counts[status] += 1
        group = " / ".join(task["locations"]) or task["group"]
        groups.setdefault(group, []).append(dict(task, status=status))
    return {"groups": [{"title": k, "tasks": v} for k, v in groups.items()],
            "counts": dict(counts), "unknown": len(unknown), "total": sum(counts.values())}


def summary(module):
    rows = module.get("rows") or {}
    return "委托攻略：%d 组，%d 条记录" % (len(rows.get("groups", [])), rows.get("total", 0))
