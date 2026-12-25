# -*- coding: utf-8 -*-
"""奇遇模块离线测试：条件解析、选项条件、剧情树分支与结局门槛、前置极性、探索属性等级与扫描。"""
import importlib
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

B = importlib.import_module("app.modules.event.build")
S = importlib.import_module("app.modules.event.scan")


def _const(value):
    return ["int", {"value": value}]


def _index(owner, key):
    return ["index", {"target": ["variable", {"name": owner}],
                      "index": ["string", {"value": key}]}]


def _cmp(op, left, right):
    return {"func": ["variable", {"name": op}], "args": [left, _const(right)]}


def _call(name, *values):
    return ["call", {"name": name, "arguments": [_const(v) for v in values]}]


def _jump(dialogue_id):
    return _call("跳转剧情", dialogue_id)


def _ending(end_id):
    return ["call", {"target": ["index", {
        "target": ["variable", {"name": "随机事件"}], "index": ["string", {"value": "完整奖励结局"}]}],
        "arguments": [_const(end_id)]}]


@pytest.fixture(autouse=True)
def _clean_condition_names(monkeypatch):
    monkeypatch.setattr(B, "_ITEM_NAMES", {8001: "赤铜矿"})
    monkeypatch.setattr(B, "_CURRENCY", {100})
    monkeypatch.setattr(B, "_REALMS", {"1": "炼气期"})
    monkeypatch.setattr(B, "_LAYER_PHASES", {"12": "炼气后期"})
    monkeypatch.setattr(B, "_LAYER_NUMS", {"12": 9})


def test_condition_money_index_node_not_player_number():
    node = _cmp("大于等于", _index("玩家", "灵石"), 200)
    cond = B._condition(node, {})
    assert cond["text"] == "灵石 >= 200"
    assert cond["checks"] == [{"t": "money", "op": ">=", "v": 200}]
    assert cond["exact"] is True


def test_condition_negation_and_or_semantics():
    # ISIL: 检定探索属性等级 → AttrCheckService.Check（概率检定并按 siteKey 缓存），不是硬等级门槛。
    attr_call = {"func": ["index", {"target": ["variable", {"name": "玩家"}],
                                      "index": ["string", {"value": "检定探索属性等级"}]}],
                 "arguments": [_const(1001), _const(3)]}
    cond = B._condition({"func": ["variable", {"name": "!"}], "args": [attr_call]},
                        {"1001": {"name": "灵机"}})
    assert cond["checks"] == [{"t": "check", "a": 1001, "v": 3, "n": "灵机", "neg": True}]
    assert cond["exact"] is False and cond["text"].startswith("非（")

    or_cond = B._condition({"func": ["variable", {"name": "||"}], "args": [
        _cmp(">=", _index("玩家", "灵石"), 50), _cmp(">=", _index("玩家", "灵石"), 100)]}, {})
    assert or_cond["checks"] == [] and or_cond["exact"] is False
    assert " 或 " in or_cond["text"]


def test_condition_quest_checks_opt_in_and_fallback_name():
    qnode = _call("任务持有", 12345)
    plain = B._condition(qnode, {}, {12345: "试炼"})
    assert plain["checks"] == []  # 动作分支默认不带任务检查，避免自检洪水
    gated = B._condition(qnode, {}, {12345: "试炼"}, quest_checks=True)
    assert gated["text"] == "已接取「试炼」"
    assert gated["checks"][0]["t"] == "quest"
    unknown = B._condition(_call("任务提交", 999999), {}, {}, quest_checks=True)
    assert "未识别任务" in unknown["text"] and "999999" not in unknown["text"]


def test_condition_direct_layer_uses_local_name_not_global_id():
    node = {"func": ["index", {"target": ["variable", {"name": "玩家"}],
                                "index": ["string", {"value": "修炼层数"}]}],
            "arguments": [_const(12)]}
    cond = B._condition(node, {})
    assert cond["text"] == "修为达到「炼气后期」（第 9 层）"
    assert "12" not in cond["text"]


def test_option_actions_false_branch_is_negated_without_need_flag():
    cond_node = _cmp(">=", _index("玩家", "灵石"), 200)
    expr = ["conditional", {"condition": cond_node,
                            "trueExpression": _jump(11),
                            "falseExpression": _jump(22)}]
    actions = B._option_actions(expr, {}, {}, {})
    assert [a["id"] for a in actions] == [11, 22]
    c_true, c_false = actions[0]["conds"][0], actions[1]["conds"][0]
    assert "need" not in c_true and "need" not in c_false
    assert c_true["text"] == "灵石 >= 200"
    assert c_false["text"] == "非（灵石 >= 200）"
    assert c_false["checks"] == [{"t": "money", "op": "<", "v": 200}]


def _minimal_tree_fixture():
    # 对白 100（根）→ 选项 A（optionCondition=201，failType=1 隐藏）与选项 B
    dialogues = {
        (100, 0): {"id": 100, "subId": 0, "text": ["root"],
                   "options": [
                       {"optionText": "问价", "optionCondition": 201, "optionCondFailType": 1,
                        "optionExpr": _jump(101)},
                       {"optionText": "问价", "optionCondition": 202, "optionCondFailType": 2,
                        "optionExpr": ["conditional", {
                            "condition": _cmp(">=", _index("玩家", "灵石"), 100),
                            "trueExpression": _ending(9001),
                            "falseExpression": _ending(9002)}]},
                   ]},
        (101, 0): {"id": 101, "subId": 0, "text": ["n"],
                   "options": [{"optionText": "继续", "optionExpr": _ending(9001)}]},
    }
    cond_exprs = {
        201: _cmp(">=", _index("玩家", "灵石"), 50),
        202: _cmp("<", _index("玩家", "灵石"), 500),
    }
    attrs = {}
    # 需要 _build_tree 的 entry_key / queue 等支持纯 dict
    tree = B._build_tree(100, dialogues, {}, attrs, {}, cond_exprs=cond_exprs)
    return tree


def test_build_tree_includes_option_condition_and_alts():
    tree = _minimal_tree_fixture()
    assert tree is not None
    root_node = tree["nodes"][tree["root"]]
    opts = [o for o in root_node["options"] if o.get("t") == "问价"]
    assert len(opts) == 2  # 配置里两个独立同名选项行各自保留
    for opt in opts:
        assert any(c.get("from_gate") and "灵石" in c.get("text", "") for c in opt.get("conds") or [])
    # 9001 与 9002 都应在树的结局集合里（分支目标不能因合并丢失）
    assert 9001 in tree["endings"] and 9002 in tree["endings"]
    reqs = B._ending_requirements(tree)
    # 9002 只在 灵石 < 500（选项 B gate）且 非(灵石>=100) 分支可达；不能把主选项 gate 叠到 alt 上
    for route in reqs.get("9002", []):
        texts = [c.get("text") for c in route]
        assert any("非（灵石 >= 100）" in t for t in texts), texts


def test_alts_do_not_inherit_main_option_conds():
    tree = {
        "root": "d:1:0",
        "nodes": {
            "d:1:0": {"options": [{
                "t": "选", "to": "e:9001", "after": [],
                "conds": [{"text": "灵石 >= 500", "checks": [{"t": "money", "op": ">=", "v": 500}]}],
                "alts": [{"to": "e:9001", "after": [],
                          "conds": [{"text": "灵石 >= 100", "checks": [{"t": "money", "op": ">=", "v": 100}]}]}],
            }]},
        },
    }
    reqs = B._ending_requirements(tree)
    routes = [[c["text"] for c in r] for r in reqs["9001"]]
    assert ["灵石 >= 100"] in routes and ["灵石 >= 500"] in routes
    assert not any(len(r) > 1 for r in routes)


def test_render_need_unknown_item_hides_id():
    text = B._render_need([("item", 424242, ">=", 2)], {}, {}, set())
    assert "未识别物品" in text and "424242" not in text


def test_prereq_refs_skip_negated_and_mark_or_branch():
    # 非(任务持有 7) 与 (任务提交 8 或 灵石>=100)
    neg_q = ["call", {"name": "!", "arguments": [_call("任务持有", 7)]}]
    or_expr = {"func": ["variable", {"name": "||"}], "args": [
        _call("任务提交", 8), _cmp(">=", _index("玩家", "灵石"), 100)]}
    assert [r[:4] for r in B._prereq_quest_refs(neg_q)] == [(7, "任务持有", True, False)]
    refs = B._prereq_quest_refs(or_expr)
    assert len(refs) == 1 and refs[0][3] is True and refs[0][2] is False


def test_attr_level_game_isil_threshold_and_realm_cap():
    levels = [100, 200, 300, 400]
    realm_ids = [1, 1, 2, 2]  # 1 境界上限 2 级
    assert S._attr_level(levels, 99, realm_ids, 1) == (1, 100)
    assert S._attr_level(levels, 100, realm_ids, 1) == (2, 0)  # 恰达阈值即升级，且受境界上限截断
    assert S._attr_level(levels, 300, realm_ids, 1) == (2, 0)  # 境界 1 上限 2 级
    # 无 level_realms 的旧快照仍按阈值计算，且 exp>=阈值 边界正确
    assert S._attr_level([100, 200], 100) == (2, 200)
    assert S._attr_level([100, 200], 200) == (3, 0)


def _base_meta():
    return {
        "events": [{
            "id": 10000, "name": "测试奇遇", "desc": "", "realm": 1, "realm_name": "炼气期",
            "location": {"conf": "exact", "path": ["某地"], "name": "某地"},
            "endings": [{"id": 9001, "title": "结局一", "rewards": [], "grade": 1}],
            "open": {"text": "需持有前置", "kind": "interaction", "checks": None,
                     "prereqs": [
                         {"type": "quest", "quest": 55, "name": "前置任务", "modes": ["任务持有"],
                          "obtain": [], "alternatives": [],
                          "check_tree": {"kind": "quest", "quest": 55, "mode": "任务持有"}},
                         {"type": "quest", "quest": 66, "name": "或选任务", "modes": ["任务提交"],
                          "or_branch": True, "obtain": [], "alternatives": [],
                          "check_tree": {"kind": "quest", "quest": 66, "mode": "任务提交"}},
                     ]},
            "tree": None,
        }],
        "realms": {"0": "凡人", "1": "炼气期"},
        "layer_realms": {"1": 1}, "phases": {"1": 1}, "layer_phases": {"1": "炼气初期"},
        "layer_numbers": {"1": 1},
        "attrs": {"1001": {"name": "灵机", "levels": [100, 200], "level_realms": [1, 1, 1],
                            "desc": ""}},
        "currency": [100], "quest_names": {"55": "前置任务", "66": "或选任务"},
    }


def test_scan_event_prereq_modes_and_composite_settlement(monkeypatch):
    monkeypatch.setattr(S, "_load_history", lambda: {})
    monkeypatch.setattr(S.meta_update, "_atomic_json", lambda *a, **k: None)
    meta = _base_meta()
    save = {"playerModel": {
        "playerName": "测试者", "combat": {"cultivate_layer_id": 1},
        "bag": [{"item_id": 100, "count": 120}],
        "interact_attributes": {"1001": 100},
        "questComponent": {"quests": {"55": {"state": 1}, "66": {"state": 2}}},
        "random_event_settlements": {"quests": {"77777": {"ending": 9001, "completed": True,
                                                          "grants": []}}},
    }}
    result = S.scan_event(save, meta)
    row = result["rows"][0]
    # 结局记在合成键 77777 下，按 ending 反查到所属奇遇 10000
    assert row["achieved"] is True and 9001 in row["got_endings"]
    pre = {p["quest"]: p for p in row["prereqs"]}
    # 任务持有 state=1 满足（旧代码只看 state in (2,3) 误判 False）
    assert pre[55]["ok"] is True and "check_tree" not in pre[55]
    # 任务提交 state=2 不满足（游戏 QuestSubmitted 要求 state==3），or_branch 标记保留
    assert pre[66]["ok"] is False and pre[66]["or_branch"] is True
    # 探索属性 exp=100 达阈值升 2 级，且受 realm 1 上限 3 级影响（上限 3 不截断）
    assert result["attrs"]["1001"]["level"] == 2


def test_apply_branches_only_selected_branch_counts():
    rows = [
        {"id": 1, "achieved": True, "memory_got": False, "history_only": False},
        {"id": 2, "parent": 1, "achieved": False, "memory_got": False, "history_only": False},
    ]
    # 注意 _apply_branches 按 row['parent'] 挂子行，不依赖 id
    S._apply_branches(rows)
    assert rows[0]["achieved"] is True and rows[0]["group_achieved"] is True
    assert rows[1]["branch_closed"] is True and rows[1]["branch_selected"] is False


def test_open_ctx_passes_signature_artifact_refine_state(monkeypatch):
    monkeypatch.setattr(S, "_load_history", lambda: {})
    monkeypatch.setattr(S.meta_update, "_atomic_json", lambda *a, **k: None)
    seen = []
    orig_eval = S.acquire.evaluate

    def spy_eval(tree, ctx):
        seen.append(dict(ctx))
        return orig_eval(tree, ctx)

    monkeypatch.setattr(S.acquire, "evaluate", spy_eval)
    meta = _base_meta()
    save = {"playerModel": {
        "playerName": "测试者", "combat": {"cultivate_layer_id": 1},
        "signature_artifact": {
            "signature_artifact_id": 1000203,
            "signature_refine_ids": [303, 101],
            "signature_refine_unlocked": [9],  # 旧索引集，HasRefine 不用它
        },
    }}
    S.scan_event(save, meta)
    assert seen, "acquire.evaluate should receive open_ctx"
    assert all(c["signature_artifact"] == {"artifact_id": 1000203, "refine_ids": [101, 303]}
               for c in seen)


@pytest.mark.skipif(shutil.which("node") is None, reason="node unavailable")
def test_view_en_no_partial_cjk_mix_with_raw_names():
    harness = r"""
const fs=require('fs'),vm=require('vm');
const src=fs.readFileSync(process.argv[1],'utf8');
const qual=['凡品','高品','珍品','绝品','仙品','圣品'];
function run(lang){
  const els={};
  const $=id=>els[id]||(els[id]={id,style:{},classList:{toggle:()=>{},add:()=>{},remove:()=>{}},innerHTML:'',textContent:'',value:''});
  const ctx={window:{XY_LANG:lang},console,store:{get:(k,d)=>d,set:()=>{}},
    DATA:{modules:{event:{rows:null,src:'t'}}},esc:s=>String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'),
    $,sourceHtml:()=>'',qName:q=>qual[q]||'',qClass:(q,p)=>(p||'q')+(q||0),
    HI_QUALITY:3,QUALITY_NAMES:qual,QUALITY_COLORS:[],setTimeout:()=>{},
    document:{querySelectorAll:()=>[],querySelector:()=>null}};
  ctx.window.PROGRESS_VIEWS={};
  vm.createContext(ctx);vm.runInContext(src,ctx);
  ctx.DATA.modules.event.rows={
    stats:{achieved:1,events:2},current_realm:1,current_realm_name:'炼气期',
    meta_stats:{hidden_settlements:3},attr_check:{},attrs:{'1001':{name:'灵机',level:5,exp:120,next:200}},
    reward_index:[{item:1,name:'千年梦丹',quality:4,type:'丹药',owned:0,sources:[{event:10,event_name:'测试奇遇',ending_title:'好结局',chance:100,expected:1}]}],
    rows:[{id:10,name:'测试奇遇',realm:1,realm_name:'炼气期',achieved:false,open_status:'fail',sect_ok:true,
      location:{conf:'exact',path:['某地']},choices:[{text:'徒手去抓',count:2}],
      endings:[{id:1,title:'好结局',got:false,grade:1,rewards:[{item:1,name:'千年梦丹',quality:4,min:1,max:1,chance:100,owned:0}],path:['步骤一']}]}],
  };
  ctx.window.PROGRESS_VIEWS.event();
  return {host:$('event').innerHTML,list:$('evlist').innerHTML};
}
console.log(JSON.stringify({en:run('en'),zh:run('zh')}));
"""
    proc = subprocess.run(["node", "-e", harness, str(Path(__file__).parent / "view.js")],
                          text=True, capture_output=True, encoding="utf-8", timeout=30)
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)

    def non_raw_chunks(html):
        stripped = re.sub(r'<span[^>]*data-loc="raw"[^>]*>[\s\S]*?</span>', '', html)
        return [c.strip() for c in re.split(r'<[^>]+>', stripped) if c.strip()]

    en = data["en"]["host"] + data["en"]["list"]
    for chunk in non_raw_chunks(en):
        if re.search(r'[\u4e00-\u9fff]', chunk):
            # 纯中文品质/短标签词由公共 trText 逐节点翻译；不得混数字、英文或长句拼接。
            assert not re.search(r'[A-Za-z0-9]', chunk), chunk
            assert len(chunk) <= 6 and '·' not in chunk and '（' not in chunk, chunk
    assert 'data-loc="raw">千年梦丹</span>' in en and 'data-loc="raw">徒手去抓</span>' in en
    assert '(best: ' in en and 'Achieved' in en
    zh = data["zh"]["host"] + data["zh"]["list"]
    assert '已达成' in zh and '（最值 ' in zh and '徒手去抓' in zh


def test_shared_narration_keeps_flow_specific_outcomes():
    expr = ["conditional", {"condition": _cmp(">=", _index("玩家", "灵石"), 200),
                            "trueExpression": _call("执行流程", 10),
                            "falseExpression": _call("执行流程", 20)}]
    dialogues = {(1, 0): {"options": [{"optionText": "试试", "optionExpr": expr}]},
                 (2, 0): {"text": "相同旁白"}, (3, 0): {"text": "下一段"}}
    flows = {10: {"action": _jump(2), "nextIds": [11]},
             11: {"action": _jump(3), "nextIds": [12]},
             12: {"action": _ending(101)},
             20: {"action": _jump(2), "nextIds": [21]},
             21: {"action": _ending(102)}}
    tree = B._build_tree(1, dialogues, flows, {})
    routes = B._ending_routes(tree)
    assert set(routes) == {"101", "102"}
    for eid, op in (("101", ">="), ("102", "<")):
        (route,) = routes[eid]
        (step,) = route
        assert step["text"] == "试试"
        assert [k["op"] for c in step["conds"] for k in c["checks"]] == [op]


def test_long_flow_uses_separate_expression_depth_and_stops_cycle():
    flows = {i: {"action": _call("执行流程", i+1)} for i in range(1, 19)}
    flows[19] = {"action": _ending(100), "nextIds": [1]}
    assert [a["id"] for a in B._option_actions(_call("执行流程", 1), flows, {})] == [100]


def test_step_conditions_stay_with_matching_choice():
    tree = {"root": "d:1", "nodes": {
        "d:1": {"options": [{"t": "打开", "to": "d:2"}]},
        "d:2": {"options": [{"t": "取走", "to": "e:7", "conds": [{"text": "条件甲"}],
                              "alts": [{"to": "e:8", "conds": [{"text": "条件乙"}]}]}]}}}
    routes = B._ending_routes(tree)
    for eid, text in (("7", "条件甲"), ("8", "条件乙")):
        first, second = routes[eid][0]
        assert not first["conds"]
        assert second["text"] == "取走" and second["conds"] == [{"text": text}]


def test_flow_results_preserve_slot_order_before_merging():
    def groups(ids):
        flow = {"action": {"func": _index("流程", "进入战斗")}, "nextIds": ids}
        return [(fid, conds[0]["battle"] if conds else []) for fid, conds in B._flow_successors(flow)]
    assert groups([7, 8]) == [(7, ["胜利"]), (8, ["失败", "放弃"])]
    assert groups([7, 7, 8]) == [(7, ["胜利", "失败"]), (8, ["放弃"])]
    assert groups([7, 8, 7]) == [(7, ["胜利", "放弃"]), (8, ["失败"])]
    assert groups([7]) == [(7, [])]


def test_paid_condition_keeps_cost_and_following_ending():
    pay = {"func": _index("随机事件", "付费结局"), "args": [_const(90), _const(100), _const(8)]}
    expr = ["conditional", {"condition": pay, "trueExpression": _ending(91),
                            "falseExpression": _jump(4)}]
    paid, success, failure = B._option_actions(expr, {}, {})
    assert [paid["id"], success["id"], failure["id"]] == [90, 91, 4]
    assert success["conds"][0]["cost"] and not failure["conds"]
    assert success["conds"][0]["checks"] == [{"t": "money", "op": ">=", "v": 8}]
    gate = dict(success["conds"][0], from_gate=True, cost=False)
    merged, = B._dedupe_conds([gate, *success["conds"]])
    assert merged["from_gate"] and merged["cost"]


def test_numbered_flow_choice_follows_selected_slot():
    dialogues = {(100, 0): {"options": [
        {"optionText": "乙", "optionExpr": _call("流程选项", 2)},
        {"optionText": "甲", "optionExpr": _call("流程选项", 1)}]}}
    flows = {10: {"action": {"func": _index("流程", "播放剧情"), "args": [_const(100)]},
                  "nextIds": [11, 12]},
             11: {"action": _ending(20)}, 12: {"action": _ending(21)}}
    quests = {100: {"objectives": [{"activeFlowId": 10}]}}
    tree = B._build_tree(100, dialogues, flows, {}, quests=quests, ending_ids={20, 21})
    assert B._tree_ending_paths(tree) == {"20": ["甲"], "21": ["乙"]}


def test_submission_links_only_own_endings():
    def accept(q):
        return {"func": _index("玩家", "接取任务"), "args": [_const(q)]}
    dialogues = {(1, 1): {"options": [
        {"optionText": "试探", "optionExpr": accept(2)},
        {"optionText": "旁支", "optionExpr": accept(3)}]}}
    flows = {11: {"action": _ending(101)}, 12: {"action": _ending(102)}}
    quests = {2: {"questSubmitFlowId": 11}, 3: {"questSubmitFlowId": 12}}
    tree = B._build_tree(1, dialogues, flows, {}, quests=quests, ending_ids={101})
    assert B._tree_ending_paths(tree) == {"101": ["试探"]}


def test_scene_objective_waits_for_final_dialogue():
    dialogues = {(1, 1): {"options": [{"optionText": "跟去", "optionExpr": _jump(2)},
                                     {"optionText": "放弃", "optionExpr": _jump(4)}]},
                 (2, 1): {"text": "开头"}, (2, 2): {"nextPlotId": 3},
                 (3, 1): {"text": "到达"}, (4, 1): {"text": "离开"}}
    flows = {10: {"action": {"func": _index("任务目标", "指定场景播放剧情"),
                              "args": [_const(5), _const(1), [[_const(3)]]]}, "nextIds": [11]},
             11: {"action": _ending(100)}}
    quests = {1: {"objectives": [{"activeFlowId": 10}]}}
    tree = B._build_tree(1, dialogues, flows, {}, quests=quests, ending_ids={100})
    assert B._tree_ending_paths(tree) == {"100": ["跟去"]}


def test_cosmetic_flags_merge_within_battle_result_only():
    flag = B._condition({"func": _index("随机事件", "有标记"), "args": [_const(1)]}, {})
    opposite = B._negate_condition(flag)
    def branch(result, marker, target):
        return {"to": target, "conds": [{"text": result}, marker]}
    option = dict(branch("战斗胜利", flag, "e:11"), t="迎战", alts=[
        branch("战斗胜利", opposite, "e:11"),
        branch("战斗失败", flag, "e:12"),
        branch("战斗失败", opposite, "e:13")])
    routes = B._ending_routes({"root": "d:1", "nodes": {"d:1": {"options": [option]}}})
    assert len(routes["11"]) == 1
    assert routes["11"][0][0]["conds"] == [{"text": "战斗胜利"}]
    assert flag in routes["12"][0][0]["conds"]
    assert opposite in routes["13"][0][0]["conds"]


def test_dialogue_site_uses_original_option_position_and_both_branches():
    check = {"func": _index("玩家", "检定探索属性等级"), "args": [_const(10), _const(4)]}
    expr = ["conditional", {"condition": check, "trueExpression": _ending(21),
                            "falseExpression": _ending(22)}]
    dialogues = {(7, 3): {"options": [{"optionText": "退出"},
                                       {"optionText": "尝试", "optionExpr": expr}]}}
    routes = B._ending_routes(B._build_tree(7, dialogues, {}, {}))
    for eid, neg in (("21", False), ("22", True)):
        k = routes[eid][0][0]["conds"][0]["checks"][0]
        assert k["site"] == "D:7.3.2"
        assert bool(k.get("neg")) == neg
    deferred = B._option_actions(_call("执行流程", 1), {1: {"action": expr}}, {},
                                 dialogue_site="D:7.3.2")
    assert "site" not in deferred[0]["conds"][0]["checks"][0]


def test_space_checks_exclude_dialogue_other_space_and_mismatched_record():
    record = {"attr": 12, "require": 3, "ok": False}
    raw = {"records": {"D:7.3.2": record, "G:4:12:3": record, "G:8:12:3": record,
                       "G:4:12:5": record, "G:4:12:6": dict(record, require=6, ok="false")}}
    assert S._space_checks(raw, {"space": 4, "conf": "exact"}) == {
        "G:4:12:3": {"attrId": 12, "requireLevel": 3, "ok": False}}
    assert not S._space_checks(raw, {"space": 4, "conf": "inferred"})
    assert not S._space_checks(raw, {})
