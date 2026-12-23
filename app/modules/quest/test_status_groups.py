# -*- coding: utf-8 -*-
"""支线「未触发 / 条件不足 / 已错过」边界回归：修炼阶段 id 口径、realm_id_list 不错判错过、自动与手动分流。"""
from app.modules.quest import scan as qscan_mod
import importlib

_mod = importlib.import_module("app.modules.quest.scan")


def test_phase_check_uses_phase_id_not_realm_id():
    ctx = {
        "layer": 28, "player_realm": 2,
        "layer_phase": {"28": "23", "31": "31", "5": "2"},
        "phase_names": {"2": "炼气中期", "23": "筑基后期", "31": "结丹初期"},
        "phase_order": {"2": 2, "23": 8, "31": 9},
        "realms": {"1": "炼气期", "2": "筑基期", "3": "结丹期"},
        "quests": {}, "favor": {}, "city_rep": {}, "attr_exp": {}, "attr_levels": {},
    }
    check = {"kind": "phase", "need": 31, "op": "≥", "text": "未识别境界",
             "pos_text": "未识别境界", "neg_text": "不满足：未识别境界"}
    r1 = _mod._eval_check(check, ctx)
    assert r1["ok"] is False and r1["text"] == "修为达到「结丹初期」"
    assert r1["cur_text"] == "筑基后期" and "未识别" not in r1["gap"]
    assert "未识别" not in r1["pos_text"] and "未识别" not in r1["neg_text"]

    # 玩家到达结丹初期（layer=31 -> phase=31）：即便 realm_id=3 也必须判定通过（不再 3<31 误判）
    ctx2 = dict(ctx, layer=31, player_realm=3)
    r2 = _mod._eval_check(check, ctx2)
    assert r2["ok"] is True and r2["cur_text"] == "结丹初期"


def _mini_meta():
    return {
        "phases": {"1": 1, "2": 1, "31": 3},
        "layer_phase": {"5": "2", "31": "31"},
        "phase_names": {"2": "炼气中期", "31": "结丹初期"},
        "phase_order": {"2": 1, "31": 20},
        "layer_numbers": {"5": 5, "31": 1},
        "layer_phases": {"5": "炼气中期", "31": "结丹初期"},
        "realms": {"1": "炼气期", "3": "结丹期"},
        "quests": [
            {"id": 101, "name": "结丹未到的对话任务", "realm_ids": [3, 4, 5], "acq_source": 1,
             "acq_option": "[支线]某选项", "acq_cond": None},
            {"id": 102, "name": "结丹支线自动环节", "realm_ids": [3, 4, 5], "acq_source": 2,
             "acq_option": "", "acq_cond": None},
            {"id": 103, "name": "自动好感任务", "acq_source": 2, "auto_only_hint": True,
             "acq_option": "",
             "acq_cond": {"tree": {"leaf": {"kind": "favor", "npc": 900, "need": 100, "op": "≥",
                                           "text": "好感度 ≥ 100"}}}},
            {"id": 104, "name": "手动属性任务", "acq_source": 1, "acq_option": "对话选项",
             "acq_cond": {"tree": {"leaf": {"kind": "money", "need": 99999, "op": "≥",
                                           "text": "灵石 ≥ 99999"}}}},
            {"id": 105, "name": "版本禁用任务", "acq_source": 1, "acq_option": "禁用选项",
             "acq_cond": {"tree": {"leaf": {"kind": "const_false", "need": 0, "op": "≥",
                                           "text": "当前版本暂不开放接取"}}}},
        ],
    }


def test_realm_list_and_auto_manual_boundaries():
    obj = {"npcs": {}, "spaces": {}, "playerModel": {"combat": {"cultivate_layer_id": 5}},
           "currentGameTime": {}}
    rows = {r["id"]: r for r in _mod.scan(obj, _mini_meta(), {})["rows"]}

    # 炼气玩家看结丹支线：绝不能判「已错过」，提示需结丹期
    for qid in (101, 102):
        assert rows[qid]["status_key"] != "missed" and not rows[qid]["unreachable"]
        assert "结丹" in rows[qid]["status_hint"] and "境界已过" not in rows[qid]["status_hint"]

    # 纯自动传音/好感未够 → 未触发；手动 NPC 选项差灵石 → 条件不足；版本禁用 → 未触发且说明非属性问题
    assert rows[103]["status_key"] == "wait"
    assert rows[104]["status_key"] == "cond"
    assert rows[105]["status_key"] == "wait" and "不是属性条件不够" in rows[105]["status_hint"]


def test_sig_artifact_check_evaluates_without_unknown():
    base = {"quests": {}, "favor": {}, "city_rep": {}, "attr_exp": {}, "attr_levels": {}}
    chk = {"kind": "sig_artifact", "text": "已获得本命法宝",
           "pos_text": "已获得本命法宝", "neg_text": "尚未获得本命法宝", "neg": False}
    r0 = _mod._eval_check(chk, dict(base, sig_artifact_id=0))
    assert r0["ok"] is False and r0["cur_text"] == "尚未获得本命法宝"
    r1 = _mod._eval_check(dict(chk, neg=True, text="尚未获得本命法宝"), dict(base, sig_artifact_id=0))
    assert r1["ok"] is True and r1["text"] == "尚未获得本命法宝" and not r1["text"].startswith("不满足：")
    r2 = _mod._eval_check(chk, dict(base, sig_artifact_id=88001))
    assert r2["ok"] is True and r2["cur_text"] == "已获得本命法宝"


def test_external_and_cond_prerequisites_go_to_chain_dep_not_root():
    meta = _mini_meta()
    meta["quest_index"] = {
        "99901": {"name": "玄一门荐书", "type": 1, "type_name": "主线", "side": False},
        "99902": {"name": "可选分支前置", "type": 2, "type_name": "支线", "side": True},
        "11240": {"name": "藤铃断路", "type": 2, "type_name": "支线", "side": True},
    }
    meta["quests"] += [
        {"id": 201, "name": "主线后接的支线", "acq_source": 2, "prev": 0, "prev_external": 99901,
         "gate": {"quests": [99901], "event": "任务提交"}, "acq_option": ""},
        {"id": 202, "name": "硬前置条件任务", "acq_source": 1, "acq_option": "对话选项",
         "acq_cond": {"tree": {"op": "", "leaf": {"kind": "quest_done", "quest": 11240, "need": 1,
                                                "text": "完成「藤铃断路」", "neg": False}}}},
        {"id": 203, "name": "或替代条件任务", "acq_source": 1, "acq_option": "对话选项",
         "acq_cond": {"tree": {"op": "or", "leaf": None, "children": [
             {"leaf": {"kind": "quest_done", "quest": 99902, "need": 1, "text": "完成「可选分支前置」", "neg": False}},
             {"leaf": {"kind": "money", "need": 99999, "op": "≥", "text": "灵石 ≥ 99999"}},
         ]}}},
    ]
    obj = {"npcs": {}, "spaces": {}, "playerModel": {"combat": {"cultivate_layer_id": 5}},
           "currentGameTime": {}}
    rows = {r["id"]: r for r in _mod.scan(obj, meta, {})["rows"]}

    r201 = rows[201]
    assert r201["status_key"] == "wait" and r201["dep_unmet"] == ["「玄一门荐书」（主线）"]
    assert "玄一门荐书" in r201["status_hint"] and "未收录" not in r201["status_hint"]

    r202 = rows[202]
    assert r202["status_key"] == "wait" and r202["dep_unmet"] == ["「藤铃断路」"]

    # 「任务已完成 或 灵石足够」是替代条件：即使两个都没满足也不能当成前置未解锁。
    r203 = rows[203]
    assert r203["dep_unmet"] == [] and r203["status_key"] == "cond"


def test_gift_system_internal_excluded_from_storylines_with_real_claim_hint():
    meta = _mini_meta()
    meta["quests"] += [
        {"id": 4444501, "name": "境界馈赠·炼气后期", "hidden": True, "acq_source": 2,
         "gate": {"quests": [], "layer": 3, "trigger_detail": {"kind": "realm", "layer": 3}},
         "desc": "修炼达到炼气后期后，前往任意一座主城领取一份破境馈赠。"},
        {"id": 4444502, "name": "境界馈赠·筑基后期", "hidden": True, "acq_source": 2,
         "gate": {"quests": [], "layer": 23, "trigger_detail": {"kind": "realm", "layer": 23}},
         "desc": "修炼达到筑基后期后，前往任意一座主城领取一份破境馈赠。"},
    ]
    meta["storylines"] = [
        {"id": "c:r4444501", "name": "境界馈赠·炼气后期", "chapter": "隐藏", "quests": [4444501], "depths": {}},
        {"id": "c:r4444502", "name": "境界馈赠·筑基后期", "chapter": "隐藏", "quests": [4444502], "depths": {}},
    ]
    meta["layer_phase"]["23"] = "23"
    meta["phase_names"]["23"] = "筑基后期"
    meta["phase_order"]["23"] = 8
    # 玩家炼气中期（layer=5 -> phase=2, order=1）：炼气后期门槛 layer=3 需给有效 phase_order
    meta["phase_order"]["3"] = 3
    obj = {"npcs": {}, "spaces": {}, "playerModel": {"combat": {"cultivate_layer_id": 5}},
           "currentGameTime": {}}
    out = _mod.scan(obj, meta, {})
    rows = {r["id"]: r for r in out["rows"]}

    g1 = rows[4444501]
    assert g1["system_internal"] is True
    assert g1["custom_status"] in ("未达领取境界", "可前往主城领取")
    assert "主城" in g1["status_hint"] and "自动出现" not in g1["status_hint"]
    assert all("境界馈赠" not in l["name"] for l in out["storylines"])
    assert out["stats"]["total"] == len([r for r in out["rows"] if not r["system_internal"]])


def test_external_prereq_shows_how_text_and_real_done_state():
    meta = _mini_meta()
    meta["quest_index"] = {
        "99901": {"name": "玄一门荐书", "type": 1, "type_name": "主线", "side": False},
    }
    meta["external_prereqs"] = {
        "99901": {"name": "玄一门荐书", "type_name": "主线", "how": "找「玄一门长老」对话选择「求荐」"},
    }
    meta["quests"] += [
        {"id": 301, "name": "寄花小筑测试", "acq_source": 2, "prev": 0, "prev_external": 99901,
         "gate": {"quests": [99901], "event": "任务提交"}, "acq_option": ""},
    ]
    obj = {"npcs": {}, "spaces": {}, "playerModel": {"combat": {"cultivate_layer_id": 5}},
           "currentGameTime": {}}
    r_un = {r["id"]: r for r in _mod.scan(obj, meta, {})["rows"]}[301]
    assert any(p["name"] == "玄一门荐书" and p["type_name"] == "主线"
               and "求荐" in p.get("how_text", "") and not p["done"] for p in r_un["prereq"])

    # 玩家已提交主线 99901（state=3）后，外部前置不再出现在未完成前置中，dep_unmet 清空。
    obj_done = dict(obj, playerModel={"combat": {"cultivate_layer_id": 5},
                                     "questComponent": {"quests": {"99901": {"state": 3}}}})
    r_done = {r["id"]: r for r in _mod.scan(obj_done, meta)["rows"]}[301]
    assert r_done["dep_unmet"] == []
    assert not any(p["id"] == 99901 for p in r_done["prereq"])
