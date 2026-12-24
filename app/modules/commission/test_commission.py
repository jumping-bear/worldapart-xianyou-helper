from .scan import scan


def test_refresh_and_accepted_are_separate():
    tasks = [dict(id=n, group="一组", locations=[]) for n in (1, 2, 3)]
    data = {"tasks": tasks, "pools": {str(n): dict(force=9, quest=n) for n in (1, 2, 3)}}
    record = {"task_ids": [1, 2, 3, 4], "accepted_task_ids": [1, 2],
              "refresh_time": {"year": 2, "month": 2}}
    player = {"questComponent": {"quests": {"1": {"state": 6}, "2": {"state": 1}},
              "commission_task_component": {"force_records": {"9": record}}}}
    save = {"playerModel": player, "currentGameTime": {"year": 2, "month": 2}}
    out = scan(save, data)
    assert out["counts"] == {"accepted": 1, "submit": 1, "listed": 1}
    assert len(out["groups"]) == 1 and out["unknown"] == 1
    save["currentGameTime"]["month"] += 1
    assert scan(save, data)["counts"] == {"accepted": 1, "submit": 1, "archive": 1}


def test_build_derives_groups_needs_and_prizes():
    import pytest
    from .build import build

    tables = {
        "tbquesttype": [{"id": 2, "text": "支线"}, {"id": 3, "text": "委托"}],
        "tbquest": [
            {"id": 101, "type": 3, "name": "[百机堂] 除妖", "description": "清剿妖兽",
             "taskGroup": "", "rewardId": 77, "objectives": [
                 {"description": "击败妖兽", "submitNpcID": 501, "activeFlowId": 0,
                  "submitFlowId": 0, "rewardId": 0}]},
            {"id": 102, "type": 2, "name": "普通支线任务", "taskGroup": "", "objectives": []},
        ],
        "tbcommissiontaskpool": [{"id": 1, "force_id": 9, "quest_id": 101}],
        "tbcommissionforcetaskrefresh": [{"force_id": 9, "enabled": True, "entry_scene_id": 12}],
        "tbitem": [{"id": 888, "itemName": "灵石"}],
        "tbnpcbasecfg": [{"id": 501, "npcName": "执事"}],
        "tbrewarddrop": [{"id": 77, "variants": [
            {"dropList": [{"itemId": 888, "itemCountMin": 2, "itemCountMax": 4}],
             "rewardDropList": []}]}],
        "tbgameactionflow": [],
        "tbspace": [{"id": 12, "name": "百机堂", "region": "玄一门"}],
    }
    meta = build(tables)
    assert [t["id"] for t in meta["tasks"]] == [101]
    task = meta["tasks"][0]
    assert task["name"] == "除妖" and task["group"] == "除妖"
    assert task["goals"] and "执事" in task["goals"][0]
    assert task["prizes"] == ["灵石"]
    assert meta["pools"]["1"] == {"quest": 101, "force": 9}

    tables["tbquest"] = [tables["tbquest"][1]]
    with pytest.raises(ValueError):
        build(tables)


def test_scan_status_buckets_and_unknown_pools():
    from .scan import scan, summary

    tasks = [
        dict(id=101, group="甲组", name="待提交", locations=[]),
        dict(id=102, group="甲组", name="进行中", locations=[]),
        dict(id=103, group="乙组", name="本期列出", locations=[]),
        dict(id=104, group="乙组", name="归档", locations=[]),
        dict(id=105, group="乙组", name="已提交", locations=[]),
    ]
    meta = {"tasks": tasks, "pools": {
        "1": {"quest": 101, "force": 9}, "2": {"quest": 102, "force": 9},
        "3": {"quest": 103, "force": 9}, "4": {"quest": 105, "force": 9},
    }}
    save = {
        "playerModel": {"questComponent": {
            "quests": {"101": {"state": 6}, "102": {"state": 1}, "105": {"state": 3}},
            "commission_task_component": {"force_records": {"9": {
                "task_ids": [1, 2, 3, 99],
                "accepted_task_ids": [1, 2, 4],
                "refresh_time": {"year": 2, "month": 3},
            }}},
        }},
        "currentGameTime": {"year": 2, "month": 3},
    }
    out = scan(save, meta)
    assert out["counts"] == {"submit": 1, "accepted": 1, "listed": 1, "archive": 2}
    assert out["unknown"] == 1 and out["total"] == 5
    assert summary({"rows": out}) == "委托攻略：2 组，5 条记录"
