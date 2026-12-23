# -*- coding: utf-8 -*-
"""支线模块离线测试：条件文本与求值（ISIL 核实口径）、别名/非树、选项门槛、前置极性。"""
import importlib
import json
import re
import shutil
import subprocess
from pathlib import Path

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


_QUEST_VIEW_VM_JS = r"""
const fs=require('fs'), vm=require('vm');
const TR_JS=__TR_JS_JSON__;
const VIEW_JS=__VIEW_JS_JSON__;
const EN=__EN_JSON__;
const els={};
function el(id){return els[id]||(els[id]={id,value:'',innerHTML:'',textContent:'',dataset:{},
  addEventListener(){},querySelector:()=>null,classList:{toggle(){}},parentNode:{insertBefore(){}}});}
const state={q:'',status:'all',view:'story',open:{L1:true}};
const sandbox={console,
  DATA:{lang:'en',i18n:EN},
  window:{}, NodeFilter:{SHOW_TEXT:4},
  $:el,
  store:{get:()=>state,set:()=>{}},
  esc:v=>String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),
  qClass:()=>'', HI_QUALITY_STRICT:4, QUALITY_NAMES:['凡','玄','地','天','仙'],
  entities:{button:()=>''}, progressUI:{reveal:()=>true}, registerSearch:()=>{}, sourceHtml:()=>'',
  document:{querySelectorAll:()=>[],getElementById:el,createElement:()=>({className:'',textContent:'',remove(){}})},
  setTimeout:()=>0, requestAnimationFrame:()=>0,
};
sandbox.window=sandbox; sandbox.window.XY_LANG='en';
vm.createContext(sandbox);
vm.runInContext(TR_JS,sandbox);
const m={rows:{rows:__ROWS_JSON__,stats:{done:0,total:6,storylines:1},storylines:__LINES_JSON__,
  chapter_tones:{},chapter_order:{},quest_index:{},dup_names:{}}};
sandbox.DATA.modules={quest:m};
vm.runInContext(VIEW_JS,sandbox);
sandbox.PROGRESS_VIEWS.quest();

// 模拟页面 localize：跳过 data-loc="raw" 子树，对其余文本节点调用真实 trText
function runLocalize(html){
  const tagRe=/<\/?([a-zA-Z0-9]+)([^>]*)>/g;
  const stack=[]; let last=0, out='', nonRaw=[], allNonRaw=[];
  const trTextFn=vm.runInContext('trText',sandbox);
const proc=(s,raw)=>{if(raw)return s;allNonRaw.push(s);const t=s.trim()?trTextFn(s):s;return t};
  const isRaw=()=>stack.some(x=>x.raw);
  let mt;
  while((mt=tagRe.exec(html))){
    const txt=html.slice(last,mt.index), rawBefore=isRaw();
    const after=proc(txt,rawBefore);
    if(!rawBefore)nonRaw.push(after);
    out+=after+mt[0];
    const closing=mt[0][1]==='/', tag=mt[1].toLowerCase(), attrs=mt[2]||'';
    const selfClose=/\/\s*$/.test(attrs)||['br','img','input','hr','meta','link'].indexOf(tag)>=0;
    if(closing){for(let i=stack.length-1;i>=0;i--){if(stack[i].tag===tag){stack.length=i;break}}}
    else if(!selfClose)stack.push({tag,raw:/data-loc="raw"/.test(attrs)});
    last=mt.index+mt[0].length;
  }
  const tail=html.slice(last); const rawEnd=isRaw();
  out+=proc(tail,rawEnd); if(!rawEnd)nonRaw.push(proc(tail,false));
  const plain=out.replace(/<[^>]*>/g,'').replace(/&quot;/g,'"').replace(/&#39;/g,"'").replace(/&amp;/g,'&');
  return {plain, nonRaw:nonRaw.filter(s=>s.trim())};
}
const res=runLocalize(els.qlist.innerHTML);
console.log(JSON.stringify({plain:res.plain, nonRaw:res.nonRaw, html:els.qlist.innerHTML}));
"""


def test_quest_english_dom_no_mixed_non_raw(tmp_path):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not available")
    root = Path(__file__).resolve().parents[2]
    tr_src = (root / "page" / "translation.py").read_text(encoding="utf-8")
    tr_js = re.search(r'TRANSLATION = r"""(.*?)"""', tr_src, re.S).group(1)
    view_js = Path(__file__).with_name("view.js").read_text(encoding="utf-8")
    en_map = importlib.import_module("app.i18n_extra").EXTRA

    rows = [
        {"id": 101, "name": "根一", "next": [], "status_key": "wait", "status_label": "未触发",
         "trigger_line": "完成「一番劝言」后自动触发", "loc_hint": "", "rewards": [{"name": "玄铁剑", "item": True, "min": 1, "max": 1}],
         "cond_eval": {"checks": [
             {"text": "进入「黑槐林」后出现", "cur_text": "尚未进入", "ok": False},
             {"text": "完成「甲」", "cur_text": "未完成", "ok": False}]}},
        {"id": 102, "name": "根二", "next": [], "status_key": "ready", "status_label": "可接取",
         "how": {"auto": False, "text": "条件满足时出现", "giver": "He Qitang",
                 "giver_home": "Yan Prefecture / Inn", "place": "Black Locust Forest"}},
        {"id": 109, "name": "一番劝言", "next": [], "status_key": "done", "status_label": "已完成"},
        {"id": 110, "name": "甲", "next": [], "status_key": "done", "status_label": "已完成"},
    ]
    # 两个根各自独立（next 均为空）：g.roots = [101, 102]，每条 lane 都是单步（1 步 / 1 step）。
    lines = [{"id": "L1", "name": "何七棠的委托", "chapter": "炼气", "region": "砚州",
              "npc": ["何七棠"], "quests": [101, 102], "depths": {"101": 1, "102": 1},
              "status_key": "ready", "status_label": "可接取", "done": 0, "total": 2, "doing": 1}]

    script = (_QUEST_VIEW_VM_JS
              .replace("__TR_JS_JSON__", json.dumps(tr_js, ensure_ascii=False))
              .replace("__VIEW_JS_JSON__", json.dumps(view_js, ensure_ascii=False))
              .replace("__EN_JSON__", json.dumps(en_map, ensure_ascii=False))
              .replace("__ROWS_JSON__", json.dumps(rows, ensure_ascii=False))
              .replace("__LINES_JSON__", json.dumps(lines, ensure_ascii=False)))
    f = tmp_path / "quest_view_en.js"
    f.write_text(script, encoding="utf-8")
    proc = subprocess.run([node, str(f)], capture_output=True, text=True,
                          encoding="utf-8", timeout=30)
    assert proc.returncode == 0, proc.stderr
    res = json.loads(proc.stdout.strip().splitlines()[-1])

    non_raw_joined = " || ".join(res["nonRaw"])
    plain = res["plain"]
    # ① 2 个独立起点 / 每条路各自独立 → 完整英文，不再出现「2独立起点」或残留中文
    assert "2 independent starting points" in plain, non_raw_joined[:1500]
    assert "独立起点" not in non_raw_joined
    assert "每条路" not in non_raw_joined
    # ② 1 步 → 1 step（不是残留中文或半翻）
    assert "1 step" in plain and "1 步" not in non_raw_joined
    # ③ 委托人 / 常驻地 / 地点 标签走 L，人名地名走 data-loc="raw" 原文
    assert "Client:" in plain and "Location:" in plain and "Home:" in plain, plain[:2000]
    assert "He Qitang" in plain and "Yan Prefecture / Inn" in plain
    assert "Black Locust Forest" in plain
    assert "Permanent · 地" not in plain and "地 Yan" not in plain
    assert "location Black Locust" not in plain and "常驻地" not in non_raw_joined
    # ④ 尚未进入 → 完整英文
    assert "Not entered yet" in plain and "尚未进入" not in non_raw_joined
    # ⑤ linkify 跨节点断句：完成「...」不再拼成「完成“」
    assert "完成“" not in plain and "完成「" not in non_raw_joined
    assert "Auto-triggers after completing" in plain
    # 配置原文节点不被 trText 改写
    assert 'data-loc="raw"' in res["html"]


def test_artifact_profiles_derive_choices_and_refine_format():
    from importlib import import_module
    profiles = import_module("app.modules.quest.build")._artifact_profiles
    cfg = {"id": 8, "selection_quest_id": 30, "story_selectable": True, "paid_washes_per_free": 6}
    effect = {"artifact_id": 8, "effect": "次数 {0}", "function_value": 12}
    tables = {"tbsignatureartifact": [cfg, dict(cfg, id=9, story_selectable=False)],
              "tbsignatureartifactrefine": [dict(effect, function_kind=7, sort_order=2),
                                             dict(effect, function_kind=1, sort_order=1)]}
    p, = profiles(tables, {8: {"name": "法宝"}}, {})
    assert [r["effect"] for r in p["refines"]] == ["次数 12", "次数 6"]
    assert p["selection"] == 30
