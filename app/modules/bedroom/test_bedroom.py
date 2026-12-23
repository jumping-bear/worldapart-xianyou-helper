# -*- coding: utf-8 -*-
"""仙居楼互动（bedroom）离线聚焦单测：不访问游戏目录或玩家存档。"""
import importlib
from pathlib import Path

import pytest

from app.modules import bedroom as plugin

bmod = importlib.import_module("app.modules.bedroom.build")
smod = importlib.import_module("app.modules.bedroom.scan")
MOD_DIR = Path(bmod.__file__).resolve().parent


def _action(aid, atype=1, stages=4, clip=1, loop=5, ret=6, slot="Face"):
    return {
        "id": aid, "type": atype, "groupSlot": slot,
        "stages": [{"clip": clip} for _ in range(stages)],
        "loopClip": loop, "returnClip": ret,
    }


def _inter(iid, pid, aid, tool_id=0, order=10, label="轻触她"):
    return {"id": iid, "presentationId": pid, "actionId": aid,
            "toolId": tool_id, "order": order, "label": label}


def _sample_tables():
    # NPC 1001 有 3 个有效徒手部位 + 道具扇(type 1 但 toolId=3 且 1 段)
    # + 徒手连击(type 3 且 toolId=0) + 缺循环片段的动作，后三类都不应计入十八摸。
    actions = [
        _action(100103, 1, slot="Foot"),
        _action(100101, 1, slot="Face"),
        _action(100102, 5, slot="Waist"),
        _action(100104, 1, stages=1, loop=2, ret=3, slot="Fan"),
        _action(100105, 3, stages=3, loop=0, ret=0, slot="Gourd"),
        _action(100106, 3, stages=4, loop=5, ret=6, slot="Armpit"),
    ]
    inters = [
        _inter(1, 9001, 100103, order=30),
        _inter(2, 9001, 100101, order=10),
        _inter(3, 9001, 100102, order=20),
        _inter(4, 9001, 100101, order=11),  # 重复 actionId 去重
        _inter(5, 9001, 100104, tool_id=3, order=40),  # 道具
        _inter(6, 9001, 100105, tool_id=2, order=50),  # 非徒手的连击
        # 徒手但 action.type==3 也不符合升阶规则
        _inter(7, 9001, 100106, tool_id=0, order=60),
        # 纯聊天/其他寝室无有效触摸互动
        _inter(8, 9002, 100105, tool_id=1, order=10),
    ]
    cond = {"func": ["index", {"value": "完成全部触摸反馈的仙友数量"}], "args": []}
    achievements = [
        {"id": 121, "progress_id": 120, "name": "十八摸Ⅱ", "target_value": 3,
         "description": "收集3位", "condition": cond},
        {"id": 120, "progress_id": 120, "name": "十八摸Ⅰ", "target_value": 1,
         "description": "收集1位", "condition": cond},
        {"id": 999, "progress_id": 999, "name": "别的成就", "target_value": 2,
         "description": "无关", "condition": {}},
    ]
    return {
        "tbnpcbasecfg": [{"id": 1001, "npcName": "阿青"}, {"id": 1002, "npcName": "阿碧"}],
        "tbnpcbedroom": [
            {"id": 1001, "npcId": 1001, "presentationId": 9001, "name": "青竹小筑"},
            {"id": 1002, "npcId": 1002, "presentationId": 9002, "name": "碧水居"},
        ],
        "tbscenepresentationaction": actions,
        "tbscenepresentationinteraction": inters,
        "tbachievement": achievements,
    }


def test_build_only_required_barehand_touch_actions():
    tables = _sample_tables()
    snap = bmod.build(tables)
    assert isinstance(snap, dict) and plugin.builtin_ok(snap)
    assert snap["seg"] == 6
    assert len(snap["npcs"]) == 1
    row = snap["npcs"][0]
    assert row["cfg"] == 1001 and row["npcName"] == "阿青" and row["target"] == 18
    # 按交互 order 排序：Face(10), Waist(20), Foot(30)
    assert [a["id"] for a in row["actions"]] == [100101, 100102, 100103]
    assert [a["label"] for a in row["actions"]] == ["脸", "腰", "足"]
    assert all(not a.get("labelRaw") for a in row["actions"])
    # 成就档位按 target_value 排序且来自条件变量分组
    assert [(g["name"], g["target"]) for g in snap["goals"]] == [
        ("十八摸Ⅰ", 1), ("十八摸Ⅱ", 3)]


def test_build_new_config_rows_auto_effective():
    tables = _sample_tables()
    # 加一行新寝室配置（复用 9001 presentation 但换 NPC）与一档新成就目标：无需改代码自动生效
    tables["tbnpcbasecfg"].append({"id": 1003, "npcName": "新仙友"})
    tables["tbnpcbedroom"].append({"id": 1003, "npcId": 1003, "presentationId": 9001, "name": "新居"})
    # 注意：同 presentationId 不同 npcId 的两行都会读到同一组互动，各自是一条寝室
    tables["tbachievement"].append({
        "id": 123, "progress_id": 120, "name": "十八摸Ⅳ", "target_value": 10,
        "description": "收集10位",
        "condition": {"variable": "完成全部触摸反馈的仙友数量"},
    })
    snap = bmod.build(tables)
    assert [r["cfg"] for r in snap["npcs"]] == [1001, 1003]
    assert [g["target"] for g in snap["goals"]] == [1, 3, 10]


def test_build_skips_bedroom_when_required_count_not_three():
    tables = _sample_tables()
    # 去掉 Waist 后只剩 2 个有效动作：游戏 CountCompleted/TryRecord 不认可非 3 动作寝室
    tables["tbscenepresentationinteraction"] = [
        i for i in tables["tbscenepresentationinteraction"] if i["actionId"] != 100102]
    with pytest.raises(ValueError):
        bmod.build(tables)


def test_build_invalid_touch_action_details_excluded():
    tables = _sample_tables()
    # 把 Waist 的 loopClip 置 0、Foot 某一阶段 clip 置 0：该寝室不足 3 个有效动作而整体被跳过
    for a in tables["tbscenepresentationaction"]:
        if a["id"] == 100102:
            a["loopClip"] = 0
    with pytest.raises(ValueError):
        bmod.build(tables)


def _meta_map():
    snap = bmod.build(_sample_tables())
    return {"bedroom": snap}, snap


def test_scan_progress_keys_dedup_and_residency():
    metadata, snap = _meta_map()
    m = smod.meta(metadata)
    cfg = snap["npcs"][0]["cfg"]
    a0, a1, a2 = [a["id"] for a in snap["npcs"][0]["actions"]]
    obj = {
        "npcs": {
            "u1": {"npcCfgId": cfg, "bedroom": {
                "unlocked": [1, 2, 3, 4, 5],  # 解锁对话选项数量与是否入住无关
                "completed_touch_feedbacks": {
                    a0: [0, 1, 2, 3, 4, 5],
                    str(a1): [0, 1, 1, 6, -1, True],
                    a2: [],
                },
            }},
            "u2": {"npcCfgId": 888888, "bedroom": {}},
            "u3": {"npcCfgId": cfg, "bedroom": {
                "completed_touch_feedbacks": {a2: [2, 3]}}},
        },
        "playerModel": {"npc_housing": {"residents": {"7": 999999}}},
    }
    rows = smod.scan(obj, m)
    # 同一 cfg 的两条记录合并为一行，不重复计数
    assert len(rows) == 1
    r = rows[0]
    assert r["total"] == 6 + 2 + 2 and r["target"] == 18 and r["seg"] == 6
    assert r["parts"][1]["got"] == [0, 1] and r["parts"][1]["miss"] == [2, 3, 4, 5]
    # 不在 residents 值里 -> 明确未入住 False（尽管 unlocked 有 5 项）
    assert r["resident"] is False

    # residents 值命中 -> True
    obj["playerModel"]["npc_housing"]["residents"]["3"] = cfg
    assert smod.scan(obj, m)[0]["resident"] is True
    # 缺 npc_housing 字段 -> None（不伪造未入住）
    assert smod.scan({"npcs": obj["npcs"]}, m)[0]["resident"] is None


def test_scan_no_internal_id_leak_on_unknown_name():
    meta_obj = {"npcs": {1001: {"cfg": 1001, "npcName": "未识别角色", "bedroom": "",
                                "actions": [{"id": 11, "label": "未识别部位"}]}}, "seg": 6}
    rows = smod.scan({"npcs": {"a": {"npcCfgId": 1001, "bedroom": {}}}}, meta_obj)
    player_text = "".join(str(rows[0][k]) for k in ("who", "bed")) + rows[0]["parts"][0]["label"] \
        + smod.summary({"rows": rows})
    assert "#" not in player_text and "1001" not in player_text


def test_merge_rows_union_across_slots():
    metadata, _ = _meta_map()
    m = smod.meta(metadata)
    s1 = smod.scan({"npcs": {"a": {"npcCfgId": 1001, "bedroom": {
        "completed_touch_feedbacks": {100101: [0, 1]}}}}}, m)
    s2 = smod.scan({"npcs": {"a": {"npcCfgId": 1001, "bedroom": {
        "completed_touch_feedbacks": {100101: [2, 3], 100102: [0]}}}}}, m)
    merged = smod.merge_rows([s1, s2, s1])
    assert len(merged) == 1 and merged[0]["total"] == 4 + 1
    assert merged[0]["parts"][0]["got"] == [0, 1, 2, 3]
    assert [p["id"] for p in merged[0]["parts"]] == [100101, 100102, 100103]


def test_legacy_snapshot_compatibility_and_enrich():
    legacy = [{"cfg": 1001, "npcName": "阿青", "bedroom": "青竹小筑", "actions": [
        {"id": 100101, "slot": "Face", "label": "脸", "type": 1},
        {"id": 100102, "slot": "Waist", "label": "腰", "type": 1},
        {"id": 100103, "slot": "Foot", "label": "足", "type": 1},
        {"id": 100104, "slot": "Fan", "label": "团扇", "type": 1},
        {"id": 100105, "slot": "Gourd", "label": "葫芦", "type": 3},
        {"id": 100106, "slot": "Grass", "label": "草叶", "type": 3},
        {"id": 100107, "slot": "Hug", "label": "相拥", "type": 4},
    ]}]
    assert plugin.builtin_ok(legacy)
    assert not plugin.builtin_ok({"npcs": "bad"}) and not plugin.builtin_ok(None)
    m = smod.meta({"bedroom": legacy})
    rows = smod.scan({"npcs": {"a": {"npcCfgId": 1001, "bedroom": {
        "completed_touch_feedbacks": {100101: [0, 1]}}}}}, m)
    # 旧快照混入道具动作时只取 3 个徒手部位，target 保持 18
    assert len(rows[0]["parts"]) == 3 and rows[0]["total"] == 2 and rows[0]["target"] == 18
    enriched = smod.enrich({"rows": rows}, m)
    assert enriched["seg"] == 6 and len(enriched["goals"]) == 4


def test_css_scoped_and_view_contract():
    css = (MOD_DIR / "view.css").read_text(encoding="utf-8")
    for line in css.splitlines():
        s = line.strip()
        if s and not s.startswith("/*"):
            for selector in s.split("{")[0].split(","):
                assert selector.strip().startswith("#bedroom"), selector
    js = (MOD_DIR / "view.js").read_text(encoding="utf-8")
    assert "window.PROGRESS_VIEWS['bedroom']" in js
