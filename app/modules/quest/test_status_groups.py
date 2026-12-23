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
