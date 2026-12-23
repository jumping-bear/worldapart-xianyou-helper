# -*- coding: utf-8 -*-
"""本次全模块审查的公共层离线回归测试：tablekit 与 acquire。"""
from app import acquire, tablekit


def _index(owner, key):
    return ["index", {"target": ["variable", {"name": owner}],
                      "index": ["string", {"value": key}]}]


def _indexed_call(owner, key, values):
    return {"target": _index(owner, key),
            "arguments": [["int", {"value": value}] for value in values]}


def _cmp(op, left, right):
    return {"func": ["variable", {"name": op}],
            "args": [left, ["int", {"value": right}]]}


def test_left_key_real_ast_shapes():
    assert acquire._left_key(_index("玩家", "灵石")) == ("玩家", "灵石")
    left = _indexed_call("玩家", "探索属性等级", [1003])
    assert acquire._left_key(left) == ("玩家", "探索属性等级")
    # func + arguments（无 args 键）形态也能拆出索引名与参数
    wrapped = {"func": _index("玩家", "探索属性等级"),
               "arguments": [["int", {"value": 1003}]]}
    name, index, args = tablekit._call_parts(wrapped)
    assert (name, index) == ("玩家", "探索属性等级") and tablekit._const_args(args) == [1003]


def test_money_and_realm_comparators_preserved():
    money_lt = _cmp("小于", _index("玩家", "灵石"), 100)
    assert acquire.gate_text(money_lt, {}) == "灵石 < 100"
    tree = acquire.collect(money_lt, {})
    assert tree["kind"] == "money" and tree["op"] == "<"
    assert acquire.evaluate(tree, {"money": 50})[0] == "pass"
    assert acquire.evaluate(tree, {"money": 100})[0] == "fail"

    realm_lt = _cmp("小于", _index("玩家", "境界"), 3)
    rtree = acquire.collect(realm_lt, {"realms": {"3": "筑基"}})
    assert rtree["kind"] == "realm" and rtree["op"] == "<"
    assert acquire.evaluate(rtree, {"realm": 2, "realms": {"3": "筑基"}})[0] == "pass"
    assert acquire.evaluate(rtree, {"realm": 3, "realms": {"3": "筑基"}})[0] == "fail"


def test_interact_attr_level_isil_rules():
    levels, realms = [100, 200, 300], [1, 1, 2, 3]
    assert tablekit.interact_attr_level(levels, 99, realms, 1)[0] == 1
    # exp == maxExp 即升级
    assert tablekit.interact_attr_level(levels, 100, realms, 1)[0] == 2
    # 境界 1 上限为 realmId<=1 前缀条数 = 2 级，且受上限时 next=0
    level, next_exp = tablekit.interact_attr_level(levels, 9999, realms, 1)
    assert level == 2 and next_exp == 0
    # realm_id<=0 不按境界截断
    assert tablekit.interact_attr_level(levels, 9999, realms, 0)[0] == 4
    # 末行 0 哨兵不会让等级超过配置行数
    assert tablekit.interact_attr_level([100, 0], 99999, [1, 1], 3)[0] == 2


def test_acquire_attr_condition_and_live_name():
    node = _cmp("小于", _indexed_call("玩家", "探索属性等级", [1003]), 5)
    text = acquire.gate_text(node, {"attrs": {"1003": {"name": "神识"}}})
    assert text == "神识等级 < 5"
    # 构建期无玩家属性名上下文也能 collect，运行期用 ctx 的属性名渲染
    tree = acquire.collect(node, {})
    assert tree["kind"] == "attr" and tree["op"] == "<" and tree["need"] == 5
    status, checks = acquire.evaluate(tree, {"attrs": {"1003": {"name": "神识", "level": 4}}})
    assert status == "pass" and "神识" in checks[0]["text"] and "1003" not in checks[0]["text"]
    status, _ = acquire.evaluate(tree, {"attrs": {"1003": {"name": "神识", "level": 5}}})
    assert status == "fail"


def test_acquire_attr_check_probabilistic_and_cached():
    call = _indexed_call("玩家", "检定探索属性等级", [1003, 7])
    cfg = {"base": 70, "bonus": 10, "penalty": 25, "min": 5, "max": 95}
    ctx = {"attrs": {"1003": {"name": "神识", "level": 6}}, "attr_check": cfg}
    text = acquire.gate_text(call, ctx)
    # diff=-1 → 70 - 25 = 45%
    assert "检定" in text and "45%" in text and "神识" in text

    tree = acquire.collect(call, {})
    status, checks = acquire.evaluate(tree, ctx)
    # 未检定是概率结果，不硬判 pass/fail
    assert status == "unknown" and checks[0]["ok"] is None and checks[0]["rate"] == 45

    ctx_cached = dict(ctx, space_id=10, attr_checks={
        "records": {"G:10:1003:7": {"attrId": 1003, "requireLevel": 7, "ok": True}}})
    status, checks = acquire.evaluate(tree, ctx_cached)
    assert status == "pass" and checks[0]["ok"] is True and "已检定：成功" in checks[0]["text"]

    # 其它空间的缓存不误用；roll/rate 边界值夹取正确
    ctx_other = dict(ctx_cached, space_id=11)
    assert acquire.evaluate(tree, ctx_other)[0] == "unknown"
    assert tablekit.attr_check_rate(99, 1, cfg) == 95
    assert tablekit.attr_check_rate(1, 99, cfg) == 5


def test_rule5_fallbacks_and_tablekit_safe_missing():
    assert acquire._quest_name({}, 123456) == "未识别任务"
    assert "123456" not in acquire._quest_name({}, 123456)
    assert acquire._layer_label({}, 999) == "未识别修为层数"
    assert acquire._realm_label({}, 99) == "未识别境界"
    assert acquire.quest_state_label(88) == "未识别状态"

    assert tablekit.build_realms({}) == {"0": "凡人"}
    assert tablekit.build_spaces({}) == {}
    realms = tablekit.build_realms({"tbcultivaterealm": [{"id": 77, "realm_name": ""}]})
    assert realms["77"] == "未识别境界" and "77" not in realms["77"]
    spaces = tablekit.build_spaces({"tbspace": [{"id": 88, "spaceName": "", "fatherSpace": 0}]})
    assert spaces["88"]["name"] == "未识别地点" and "88" not in spaces["88"]["name"]

    merged = tablekit.merge_constants({
        "tbconstants": [{"A": 1, "B": 2}],
        "tbconstants.randomevent": {"rows": [{"ATTR_CHECK_BASE_RATE": 66, "B": 9}]},
        "tbitem": [{"A": 999}],
    })
    assert merged == {"A": 1, "B": 9, "ATTR_CHECK_BASE_RATE": 66}


def test_eval_attr_max_only_when_enabled():
    # SignatureArtifactFunctions.EvaluationLevel：开启全属性取最大值时按最高探索属性等级算
    call = _indexed_call("玩家", "检定探索属性等级", [1001, 5])
    attrs = {"1001": {"name": "灵机", "level": 2}, "1004": {"name": "辩道", "level": 6}}
    cfg = {"base": 70, "bonus": 10, "penalty": 25, "min": 5, "max": 95}
    tree = acquire.collect(call, {})

    base_status, base_checks = acquire.evaluate(
        tree, {"attrs": attrs, "attr_check": cfg, "eval_attr_max": False})
    assert base_status == "unknown" and base_checks[0]["cur"] == 2

    max_status, max_checks = acquire.evaluate(
        tree, {"attrs": attrs, "attr_check": cfg, "eval_attr_max": True})
    # 取最高等级 6（diff=+1 → 70+10=80%），而不是 1001 的 2 级
    assert max_status == "unknown" and max_checks[0]["cur"] == 6 and max_checks[0]["rate"] == 80
