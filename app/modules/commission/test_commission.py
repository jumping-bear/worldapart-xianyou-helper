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
