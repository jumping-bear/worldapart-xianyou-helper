# -*- coding: utf-8 -*-
"""scene_collect 离线单测（不读游戏目录与玩家存档）。"""
from pathlib import Path

from app.modules.scene_collect import summary
from app.modules.scene_collect.scan import _pick_variant, _remain_text, _to_total_units, scan

NOW = {"year": 1, "month": 1, "day": 1, "unit": 1}  # total units = 0


def _meta():
    return {
        "spaces": {
            "100": {"name": "河望镇", "region": "河望镇", "group": "河望镇", "group_id": "99",
                    "path_text": "河望镇", "type": 3},
            "10001": {"name": "灵药园", "region": "河望镇", "group": "河望镇", "group_id": "100",
                      "path_text": "河望镇 / 灵药园", "type": 2},
            "10002": {"name": "后山药圃", "region": "河望镇", "group": "河望镇", "group_id": "100",
                      "path_text": "河望镇 / 后山药圃", "type": 2},
            "20001": {"name": "外城灵矿", "region": "临州", "group": "临州", "group_id": "200",
                      "path_text": "临州 / 外城灵矿", "type": 2},
        },
        "space_names": {"100": "河望镇", "10001": "灵药园", "10002": "后山药圃", "200": "临州", "20001": "外城灵矿"},
        "explorations": {
            "10001:5001": {"space": 10001, "sub": 10, "name": "玉茶壶", "bonus": [600], "cond": False},
            "10001:5002": {"space": 10001, "sub": 11, "name": "青瓷灯", "bonus": [601], "cond": True},
        },
        "harvest_rooms": {
            "10001": {"space": 10001, "slots": [
                {"sub": 0, "items": [700], "stamina": 5, "refresh": 360},
                {"sub": 1, "items": [701], "stamina": 8, "refresh": 360},
            ]},
            "10002": {"space": 10002, "slots": [
                {"sub": 0, "items": [700], "stamina": 3, "refresh": 120},
            ]},
        },
        "drops": {
            "600": [{"min": None, "max": None, "type": 1, "items": [[9001, 2, 3, 1]], "subs": []}],
            "601": [{"min": 1, "max": 5, "type": 1, "items": [[9002, 1, 1, 1]], "subs": []}],
            "700": [{"min": None, "max": None, "type": 1, "items": [[9001, 4, 6, 1]], "subs": []}],
            "701": [{"min": None, "max": None, "type": 1, "items": [[9002, 1, 2, 1]], "subs": []}],
        },
        "item_names": {"9001": "凝露草", "9002": "紫晶砂"},
        "month_days": [30] * 12,
        "unit_names": ["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"],
    }


def _save():
    # now_units = 12（第 2 天子时）；sub 0 recover=30 在冷却，sub 1 recover=5 已到期
    return {
        "currentGameTime": {"year": 1, "month": 1, "day": 2, "unit": 1},
        "currentSavedSpaceUuid": "u1",
        "spaces": {
            "u1": {"spaceId": 10001, "interactState": {
                "explorations": {"5001": True},
                "harvest_units": {"0": 30, "1": 5},
                "additional_harvests": [0, 1],
            }},
        },
        "playerModel": {"combat": {"cultivate_layer_id": 2, "base_attrs": {"200": 4}}},
    }


def test_variant_matching_never_falls_back_to_mismatched_layer():
    variants = [
        {"min": 10, "max": 20, "type": 1, "items": [[1, 1, 1, 1]], "subs": []},
        {"min": None, "max": None, "type": 1, "items": [[2, 1, 1, 1]], "subs": []},
    ]
    assert _pick_variant(variants, 15) is variants[0]
    assert _pick_variant(variants, 50) is variants[1]
    assert _pick_variant(variants[:1], 50) is None
    # 当前层未知（0 / None）时只能选无层数限制的变体（IsRewardDropLayerMatched 要求 > 0）
    assert _pick_variant(variants, None) is variants[1]
    assert _pick_variant(variants, 0) is variants[1]
    assert _pick_variant([variants[0]], 0) is None


def test_harvest_cooldown_and_free_window_not_overcounted():
    r = scan(_save(), _meta())
    assert r["has_save"] and r["time_ok"]
    har = {row["key"]: row for row in r["harvest_rooms"]}
    room = har["10001"]
    # sub 0 冷却中（免费窗口需天赋生效，不计入确定可收），sub 1 已到期可采
    assert room["avail"] == 1 and room["total"] == 2
    assert room["free_cnt"] == 1
    assert "紫晶砂" in room["gain_text"]  # sub 1（701）已到期
    assert "凝露草" not in room["gain_text"]  # 冷却中的 sub 0（700）收益不并入可收
    assert room["stamina_min"] == 8 and room["stamina_text"] == "精力 8/槽"
    # 探索已完成状态与奖励变体匹配（cultivate_layer_id=2 不匹配 min=1? 匹配 1~5）
    exp = {row["key"]: row for row in r["explore_rooms"]}["10001"]
    assert exp["done"] == 1 and exp["remaining"] == 1
    assert exp["points"][0]["name"] in {p["name"] for p in exp["points"]}
    # 当前房间与父级地区归属
    assert r["cur_group_key"] == "100"
    assert room["current"] is True
    # 玩家精力为 4 时也要保留 stamina_cur=4，界面不隐藏
    assert r["stamina_cur"] == 4
    # 不暴露内部编号
    blob = str(r["harvest_rooms"]) + str(r["explore_rooms"])
    assert "#" not in blob


def test_negative_or_zero_recover_key_is_not_cooldown():
    save = _save()
    save["spaces"]["u1"]["interactState"]["harvest_units"] = {"0": -1, "1": 0}
    r = scan(save, _meta())
    room = next(x for x in r["harvest_rooms"] if x["key"] == "10001")
    assert room["avail"] == 2


def test_missing_game_time_does_not_fabricate_remaining_days():
    save = _save()
    del save["currentGameTime"]
    r = scan(save, _meta())
    assert r["time_ok"] is False
    assert any("当前游戏时间" in w for w in r["warnings"])
    room = next(x for x in r["harvest_rooms"] if x["key"] == "10001")
    assert room["next_text"] == "" and room["full_text"] == ""
    assert all("剩" not in s["text"] or "待" in s["text"] for s in room["slots"])
    assert "恢复" in room["cd_tip"]
    # 无冷却键的槽位不受当前时刻缺失影响，仍可确定可采（另一房间 10002 无冷却记录）
    other = next(x for x in r["harvest_rooms"] if x["key"] == "10002")
    assert other["avail"] == 1


def test_no_save_and_non_dict_base_attrs_safe():
    meta = _meta()
    r = scan({"playerModel": {"combat": {"base_attrs": [200, 50]}}}, meta)
    assert r["has_save"] is False and r["stamina_cur"] == 0
    assert summary({"rows": r}).find("未读取到有效存档") >= 0
    assert summary({"rows": {}})  # 缺省兼容


def test_cur_group_key_when_on_parent_map_or_nested_parent():
    meta = _meta()
    # 嵌套：子房间本身也是另一个子房间的 group_id 时，优先取自己的 group_id
    meta["spaces"]["10003"] = {"name": "里间", "region": "河望镇", "group": "灵药园",
                               "group_id": "10001", "path_text": "河望镇 / 灵药园 / 里间", "type": 2}
    save = {"currentGameTime": NOW, "currentSavedSpaceUuid": "u_nested", "spaces": {
        "u_nested": {"spaceId": 10001, "interactState": {}},
    }}
    r = scan(save, meta)
    assert r["cur_group_key"] == "100"
    # 玩家站在非子空间大地图上（type != 2 不在 spaces_meta 的 rooms 中，但 group_id 指向它）
    save["currentSavedSpaceUuid"] = "u_map"
    save["spaces"]["u_map"] = {"spaceId": 200, "interactState": {}}
    save["spaces"].pop("u_nested")
    r2 = scan(save, meta)
    assert r2["cur_group_key"] == "200"


def test_multi_instance_merge_and_time_math():
    save = _save()
    # 同 spaceId 第二实例：冷却更短，合并取最晚恢复避免虚报
    save["spaces"]["u2"] = {"spaceId": 10001, "interactState": {"harvest_units": {"0": 99}}}
    r = scan(save, _meta())
    room = next(x for x in r["harvest_rooms"] if x["key"] == "10001")
    assert room["avail"] == 1
    md = [30] * 12
    assert _to_total_units({"year": 1, "month": 2, "day": 1, "unit": 1}, md) == 30 * 12
    assert _remain_text(14) == "1天2时辰"


def test_view_js_contract():
    js = (Path(__file__).with_name("view.js")).read_text(encoding="utf-8")
    css = (Path(__file__).with_name("view.css")).read_text(encoding="utf-8")
    assert js.lstrip().startswith("/*") and "(function(){" in js
    assert "window.PROGRESS_VIEWS['scene_collect']" in js
    for line in css.splitlines():
        s = line.strip()
        if s and not s.startswith("/*") and not s.startswith("@media") and s != "}":
            assert s.startswith("#scene_collect"), s
