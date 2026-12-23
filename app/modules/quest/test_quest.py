# -*- coding: utf-8 -*-
"""支线模块离线测试：条件文本与求值（ISIL 核实口径）、别名/非树、选项门槛、前置极性。"""
import importlib

import pytest

B = importlib.import_module("app.modules.quest.build")
S = importlib.import_module("app.modules.quest.scan")


def _const(v):
    return ["int", {"value": v}]


def _index(owner, key, *vals):
    node = ["index", {"target": ["variable", {"name": owner}],
                      "index": ["string", {"value": key}]}]
    if vals:
        return {"func": node, "args": [_const(v) for v in vals]}
    return node


def _call(name, *vals):
    return {"func": ["call", {"name": name, "arguments": [_const(v) for v in vals]}], "args": []}


def _cmp(op, left, val):
    return {"func": ["variable", {"name": op}], "args": [left, _const(val)]}


@pytest.fixture(autouse=True)
def _clean_maps(monkeypatch):
    monkeypatch.setattr(B, "_COND_ALIASES", {})
    monkeypatch.setattr(B, "_CITY_NAMES", {"1": "河望镇"})
    monkeypatch.setattr(B, "_SECT_NAMES", {"8": "九劫雷狱"})
    monkeypatch.setattr(B, "_LAYER_NUMBERS", {"29": 9})


def _ctx(**kw):
    base = {
        "favor": {}, "city_rep": {}, "sect_rep": 0, "player_realm": 1, "layer": 7,
        "money": 100, "quests": {}, "attr_exp": {}, "attr_levels": {}, "attr_level_realms": {},
        "npc_realms": {}, "phases": {}, "realms": {"1": "炼气期", "2": "筑基期"},
        "sect_id": 0, "sect_names": {"8": "九劫雷狱"},
    }
    base.update(kw)
    return base


def test_quest_submitted_and_held_match_isil():
    # ISIL QuestSubmitted: state == 3；QuestHeld: state in {1, 2, 6}。
    qd = {"kind": "quest_done", "quest": 100, "need": 1, "text": "完成「甲」"}
    qh = {"kind": "quest_hold", "quest": 100, "need": 1, "text": "正在进行「甲」"}
    for code, d_ok, h_ok in [(1, False, True), (2, False, True), (3, True, False),
                             (5, False, False), (6, False, True), (None, False, False)]:
        quests = {} if code is None else {100: code}
        ctx = _ctx(quests=quests)
        ev_d = S._eval_check(qd, ctx)
        ev_h = S._eval_check(qh, ctx)
        assert ev_d["ok"] is d_ok, (code, ev_d)
        assert ev_h["ok"] is h_ok, (code, ev_h)
    assert S._eval_check(qh, _ctx(quests={100: 6}))["cur_text"] == "待提交"
    assert S._eval_check(qh, _ctx(quests={}))["cur_text"] == "未接取"


def test_attr_level_boundary_and_realm_cap():
    # ISIL GetInteractAttributeLevel: exp >= maxExp 升级，不是 exp > maxExp。
    levels = [100, 200, 300]
    assert S._attr_level(99, levels) == (1, True)
    assert S._attr_level(100, levels) == (2, True)
    assert S._attr_level(200, levels) == (3, True)
    assert S._attr_level(1000, levels) == (4, True)
    # level_realms 共 3 项，第 1 项 realmId=1，第 2、3 项 realmId=2 → 炼气期上限 1 级。
    realms = [1, 2, 2]
    assert S._attr_level(1000, levels, realms, 1) == (1, True)
    assert S._attr_level(1000, levels, realms, 2) == (3, True)
    assert S._attr_level(0, [], None, 1)[1] is False


def test_attr_and_realm_respect_cmp_op():
    leaf = B._cond_leaf(_cmp("<", _index("玩家", "探索属性等级", 1001), 3),
                        {}, {}, {1001: "神识"}, {"1": "炼气期"})
    assert leaf["kind"] == "attr" and leaf["op"] == "<" and "神识" in leaf["text"]
    ctx = _ctx(attr_exp={"1001": 500}, attr_levels={"1001": [100, 200, 300]})
    # 当前 Lv6（exp 500 ≥ 100,200,300 → Lv4），小于 Lv3 不成立。
    ev = S._eval_check(leaf, ctx)
    assert ev["cur"] == 4 and ev["ok"] is False and ev["cur_text"] == "Lv4"

    rleaf = B._cond_leaf(_cmp("小于", _index("玩家", "境界"), 2), {}, {}, {}, {"1": "炼气期", "2": "筑基期"})
    assert rleaf["text"] == "你的境界 < 筑基期" and rleaf["op"] == "<"
    assert S._eval_check(rleaf, _ctx(player_realm=1))["ok"] is True
    assert S._eval_check(rleaf, _ctx(player_realm=2))["ok"] is False


def test_sect_and_joined_sect_no_raw_id(monkeypatch):
    # 直接用标准比较节点测试「玩家.宗门 >= 8」别名内部写法。
    leaf = B._cond_leaf(_cmp("大于等于", _index("玩家", "宗门"), 8), {}, {}, {}, {})
    assert leaf["kind"] == "sect" and "九劫雷狱" in leaf["text"] and "8" not in leaf["text"]
    assert S._eval_check(leaf, _ctx(sect_id=8))["ok"] is True
    assert S._eval_check(leaf, _ctx(sect_id=6))["ok"] is False

    monkeypatch.setattr(B, "_SECT_NAMES", {})
    unknown = B._cond_leaf(_cmp(">=", _index("玩家", "宗门"), 99), {}, {}, {}, {})
    assert "99" not in unknown["text"] and "99" not in unknown["neg_text"]
    monkeypatch.setattr(B, "_SECT_NAMES", {"8": "九劫雷狱"})

    joined = B._cond_leaf(_index("玩家", "已加入宗门"), {}, {}, {}, {})
    assert joined["kind"] == "joined_sect"
    tree = B._cond_tree({"func": ["variable", {"name": "!"}], "args": [_index("玩家", "已加入宗门")]}, {}, {})
    assert tree["leaf"]["text"] == "尚未加入宗门"
    assert S._eval_tree(tree, _ctx(sect_id=0))["ok"] is True
    assert S._eval_tree(tree, _ctx(sect_id=8))["ok"] is False


def test_context_conditions_never_leak_ids():
    pet_node = {"target": ["index", {"target": ["variable", {"name": "战宠"}],
                                      "index": ["string", {"value": "已结契"}]}],
                "arguments": [_const(130813)]}
    for node, npcs, raw_id, name_part in [
        (_call("当前场景NPC为", 197602), {}, "197602", None),
        (_call("当前场景NPC为", 197602), {197602: "木怀序"}, "197602", "木怀序"),
        (pet_node, {}, "130813", None),
        (_call("未知新条件函数", 5645102), {}, "5645102", None),
    ]:
        leaf = B._cond_leaf(node, npcs, {}, {}, {})
        assert raw_id not in leaf["text"], leaf
        if name_part:
            assert name_part in leaf["text"]
        ev = S._eval_check(leaf, _ctx())
        assert ev["ok"] is None and ev["cur_text"] == ""


def test_alias_and_negation_compound_tree_evaluated():
    # 别名展开为「且」时，_cond_tree 必须生成 op 树而不是包一层 kind 缺失的 leaf。
    B._COND_ALIASES["TEST_ALIAS"] = _cmp("大于等于", _index("玩家", "灵石"), 200)
    alias_node = {"func": ["index", {"target": ["variable", {"name": "条件"}],
                                     "index": ["string", {"value": "TEST_ALIAS"}]}]}
    cond = {"func": ["variable", {"name": "且"}], "args": [alias_node, _cmp("大于等于", _index("玩家", "灵石"), 100)]}
    tree = B._cond_tree(cond, {}, {}, {}, {})
    assert tree["op"] == "and"
    ev = S._eval_tree(tree, _ctx(money=150))
    assert ev["ok"] is False and all(c["ok"] is not None for c in ev["checks"])
    assert S._eval_tree(tree, _ctx(money=250))["ok"] is True

    # 非(完成A 或 完成B)：保留可判定的 not 树，不压成无法求值的空 kind 叶子。
    qd_a = _index("条件", "任务提交", 101)
    qd_b = _index("条件", "任务提交", 102)
    neg_or = {"func": ["variable", {"name": "!"}], "args": [
        {"func": ["variable", {"name": "||"}], "args": [qd_a, qd_b]}]}
    ntree = B._cond_tree(neg_or, {}, {101: "甲", 102: "乙"}, {}, {})
    assert ntree.get("op") == "not", ntree
    nev = S._eval_tree(ntree, _ctx(quests={101: 3}))
    assert nev["ok"] is False and nev["gaps"], nev
    assert all(not g.startswith("目前已经") for g in nev["gaps"])
    assert S._eval_tree(ntree, _ctx(quests={101: 3, 102: 3}))["ok"] is False
    assert S._eval_tree(ntree, _ctx(quests={}))["ok"] is True


def test_or_pass_hides_unwalked_failure_checks():
    qa = _index("条件", "任务提交", 101)
    qb = _index("条件", "任务提交", 102)
    tree = B._cond_tree({"func": ["variable", {"name": "||"}], "args": [qa, qb]},
                        {}, {101: "甲", 102: "乙"}, {}, {})
    ev = S._eval_tree(tree, _ctx(quests={101: 3}))
    assert ev["ok"] is True and len(ev["checks"]) == 1 and ev["checks"][0]["ok"] is True
    ev_fail = S._eval_tree(tree, _ctx(quests={}))
    assert ev_fail["ok"] is False and ev_fail["gaps"] and "任选其一" in ev_fail["gaps"][0]


def test_bool_const_condition():
    false_node = {"func": ["bool", {"value": False}], "args": []}
    tree = B._cond_tree(false_node, {}, {}, {}, {})
    ev = S._eval_tree(tree, _ctx())
    assert ev["ok"] is False and "暂不开放" in ev["checks"][0]["text"]
    assert "（当前 ）" not in ev["checks"][0]["gap"]
    assert B._cond_tree({"func": ["bool", {"value": True}], "args": []}, {}, {}, {}, {}) is None


def test_gate_eval_new_tree_and_legacy_leaf():
    t1 = _index("条件", "任务提交", 101)
    t2 = _cmp("大于等于", _index("玩家", "灵石"), 50)
    # 门1：新快照带 tree（完成甲 或 灵石≥50）
    tree1 = B._cond_tree({"func": ["variable", {"name": "||"}], "args": [t1, t2]}, {}, {101: "甲"}, {}, {})
    # 门2：旧快照只有复合 leaf（无 kind、带 mode/parts）
    legacy_leaf = {"mode": "all", "text": "完成「甲」 且 灵石 ≥ 50", "parts": [
        B._cond_leaf(t1, {}, {101: "甲"}), B._cond_leaf(t2, {}, {101: "甲"})]}
    # 门3：无条件选项
    gates = [
        {"option": "选甲", "text": "完成「甲」 或 灵石 ≥ 50", "tree": tree1, "leaf": {}},
        {"option": "选旧", "text": legacy_leaf["text"], "leaf": legacy_leaf},
        {"option": "无条件", "text": "无额外条件", "leaf": {}, "tree": None},
    ]
    quest = {"id": 1, "name": "测试任务", "option_gates": gates, "acq_cond": None}
    meta = {"quests": [quest], "states": {"3": "已提交"}, "realms": {"1": "炼气期"}}
    res = S.scan({"playerModel": {"questComponent": {"quests": {101: {"state": 3}},
                                                  "money": 0},
                                  "combat": {"cultivate_layer_id": 7}}}, meta)
    gev = res["rows"][0]["gate_eval"]
    assert gev[0]["eval"]["ok"] is True and gev[0]["eval"]["cur_text"] == ""
    assert gev[1]["eval"]["ok"] is False and len(gev[1]["eval"]["checks"]) == 2
    assert gev[1]["eval"]["logic"] == "需要全部满足"
    assert gev[2]["eval"] is None


def test_prereq_skips_negated_and_never_misaligns_ok():
    # 条件：非完成「乙」 且 (完成「甲」 或 完成「丙」)；其中「丙」已完成、「甲」未完成。
    # 若用 acq_checks 与 cond_eval.checks 下标对齐（乙的否定项也占 checks 下标），ok 会错位。
    neg_b = B._cond_leaf({"func": ["variable", {"name": "!"}], "args": [
        _index("条件", "任务提交", 102)]}, {}, {101: "甲", 102: "乙", 103: "丙"})
    leaf_a = B._cond_leaf(_index("条件", "任务提交", 101), {}, {101: "甲", 102: "乙", 103: "丙"})
    leaf_c = B._cond_leaf(_index("条件", "任务提交", 103), {}, {101: "甲", 102: "乙", 103: "丙"})
    assert neg_b.get("neg") is True or neg_b.get("kind") == "quest_none" or "尚未完成" in neg_b["text"]
    # 直接构造 scan 读取的 acq_cond checks（含 neg 叶子）与 tree。
    tree = {"op": "and", "children": [
        {"op": "", "children": [], "leaf": neg_b, "text": neg_b["text"]},
        {"op": "or", "text": "完成「甲」 或 「丙」", "children": [
            {"op": "", "children": [], "leaf": leaf_a, "text": leaf_a["text"]},
            {"op": "", "children": [], "leaf": leaf_c, "text": leaf_c["text"]},
        ]},
    ], "text": neg_b["text"] + " 且 …"}
    acq_cond = {"id": 1, "mode": "mixed", "checks": [neg_b, leaf_a, leaf_c],
                "text": tree["text"], "tree": tree}
    meta = {"quests": [
        {"id": 1, "name": "目标", "acq_cond": acq_cond, "option_gates": []},
        {"id": 101, "name": "甲"}, {"id": 102, "name": "乙"}, {"id": 103, "name": "丙"},
    ], "states": {"3": "已提交"}, "realms": {"1": "炼气期"}}
    save = {"playerModel": {"questComponent": {"quests": {103: {"state": 3}}},
                            "combat": {"cultivate_layer_id": 7}}}
    row = S.scan(save, meta)["rows"][0]
    pre_names = [p["name"] for p in row["prereq"]]
    assert "乙" not in pre_names and "丙" not in pre_names and "甲" in pre_names, row["prereq"]
