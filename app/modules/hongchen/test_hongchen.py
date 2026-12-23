# -*- coding: utf-8 -*-
"""红尘模块离线单测：全部使用合成配置与合成存档，不访问游戏目录或玩家存档。"""
import importlib
import json
import shutil
import subprocess
from pathlib import Path

import pytest

mod_init = importlib.import_module("app.modules.hongchen")
build_mod = importlib.import_module("app.modules.hongchen.build")
scan_mod = importlib.import_module("app.modules.hongchen.scan")


def _int_node(value):
    return ["int", {"value": value}]


def _str_node(value):
    return ["string", {"value": value}]


def _var_node(name):
    return ["variable", {"name": name}]


def _call(owner, method, args=()):
    return {
        "func": ["index", {"target": _var_node(owner), "index": _str_node(method)}],
        "args": list(args),
    }


def _index_prop(owner, prop, args=()):
    idx = ["index", {"target": _var_node(owner), "index": _str_node(prop)}]
    if not args:
        return idx
    return ["call", {"target": idx, "arguments": list(args)}]


def _fn(name, args=()):
    return {"func": ["variable", {"name": name}], "args": list(args)}


def _text(value):
    return {"zh-Hans": value, "en-US": value}


def _quest(qid, name, group="女主-阿离支线", qtype=5, **extra):
    row = {
        "id": qid, "name": _text(name), "description": _text(name + "描述"),
        "type": qtype, "taskGroup": group, "triggerExpr": {"func": "", "args": []},
        "objectives": [], "acqSource": 2,
    }
    row.update(extra)
    return row


def _layer_cfg(exp, realm):
    return {"maxExp": exp, "realmId": realm}


def _sample_tables():
    conds = [
        # 别名故意写成 _LAYER_5，真实表达式参数却是层 id 25，验证按表达式解析。
        {"id": 81000, "alias": "FOUNDATION_LAYER_5",
         "condition": _call("玩家", "达到修炼层数", [_int_node(25)])},
        {"id": 9002, "alias": "ATTR_PHYSIQUE_5",
         "condition": _fn("大于等于", [
             _index_prop("玩家", "探索属性等级", [_int_node(1002)]), _int_node(5)])},
        {"id": 9003, "alias": "COST_MONEY_100",
         "condition": _fn("大于等于", [
             _index_prop("玩家", "灵石", []), _int_node(100)])},
        {"id": 9004, "alias": "OR_GATE",
         "condition": _fn("||", [
             _fn("大于等于", [_index_prop("玩家", "灵石", []), _int_node(100)]),
             _call("条件", "任务提交", [_int_node(9001)]),
         ])},
        {"id": 9005, "alias": "NOT_GATE",
         "condition": _fn("非", [_call("条件", "任务持有", [_int_node(9001)])])},
        {"id": 9006, "alias": "AND_GATE",
         "condition": _fn("&&", [
             _call("条件", "任务提交", [_int_node(9001)]),
             _fn("大于等于", [_index_prop("玩家", "境界", []), _int_node(2)]),
         ])},
    ]
    quests = [
        _quest(9001, "前置主线", group="", qtype=1),
        _quest(81000, "阿离初章", acqCondition=81000, acqNpcID=501),
        _quest(81001, "后续章", triggerExpr=_call("任务触发", "任务提交", [_int_node(81000)])),
        _quest(81002, "体魄分支", triggerExpr=_call("任务触发", "任务提交", [_int_node(81001)])),
        _quest(81003, "灵石分支", triggerExpr=_call("任务触发", "任务提交", [_int_node(81001)])),
        # 父任务本身无门槛，但后续选项有体魄/灵石门槛；不能被选项门槛误判为未解锁。
        _quest(81004, "多选项节点", triggerExpr=_call("任务触发", "任务提交", [_int_node(81001)])),
        # 复合 AND 条件门槛节点
        _quest(81005, "双门槛节点", acqCondition=9006, group="女主-阿离支线"),
        _quest(81006, "流水分支甲", group="女主-阿离支线"),
        _quest(81007, "流水分支乙", group="女主-阿离支线"),
    ]
    dialogues = [
        {"id": 81001, "subId": 1, "options": [
            {"optionText": _text("凭体魄"), "optionCondition": 9002,
             "optionExpr": _call("玩家", "接取任务", [_int_node(81002)])},
            {"optionText": _text("花灵石"), "optionCondition": 9003,
             "optionExpr": _call("玩家", "接取任务", [_int_node(81003)])},
            {"optionText": _text("继续主线"), "optionCondition": None,
             "optionExpr": _call("玩家", "接取任务", [_int_node(81004)])},
        ]},
        # 对话 id 1050 由任务 81004 的流水 2050 播放，接取两个新任务（选项归属应挂到 81004）。
        {"id": 1050, "subId": 1, "options": [
            {"optionText": _text("1050选项甲"), "optionCondition": 9002,
             "optionExpr": _call("玩家", "接取任务", [_int_node(81006)])},
            {"optionText": _text("1050选项乙"), "optionCondition": None,
             "optionExpr": _call("玩家", "接取任务", [_int_node(81007)])},
        ]},
    ]
    flows = [
        {"id": 2050, "action": _call("任务目标", "屏幕交互播放剧情", [
            ["list", {"elements": [["list", {"elements": [_int_node(1050)]}]]}]
        ]), "nextIds": []},
    ]
    for q in quests:
        if q["id"] == 81004:
            q["objectives"] = [{"activeFlowId": 2050}]
    return {
        "tbquest": {"rows": quests, "overrides": []},
        "tbquesttype": [{"id": 5, "text": _text("[红尘]")}, {"id": 1, "text": _text("[主线]")}],
        "tbdialogue": dialogues,
        "tbconditionexpr": conds,
        "tbnpcbasecfg": [{"id": 501, "npcName": _text("阿离")}],
        "tbitem": [], "tbitemtype": [], "tbrewarddrop": [],
        "tbgameactionflow": flows,
        "tbinteractattribute": [
            {"id": 1002, "name": _text("体魄"),
             "levelConfigs": [_layer_cfg(100 * i, 1 if i <= 3 else 2) for i in range(1, 11)]},
        ],
        "tbspace": [],
        "tbcultivaterealm": [
            {"id": 1, "realm_name": _text("炼气期"), "phases": [1, 2]},
            {"id": 2, "realm_name": _text("筑基期"), "phases": [21, 22]},
        ],
        "tbcultivatephase": [
            {"id": 1, "realm": 1, "phase_name": _text("炼气初期")},
            {"id": 2, "realm": 1, "phase_name": _text("炼气中期")},
            {"id": 21, "realm": 2, "phase_name": _text("筑基初期")},
            {"id": 22, "realm": 2, "phase_name": _text("筑基中期")},
        ],
        "tbcultivatelayer": [
            {"id": 1, "phase": 1, "layer": 1},
            {"id": 5, "phase": 2, "layer": 5},
            {"id": 21, "phase": 21, "layer": 1},
            {"id": 25, "phase": 22, "layer": 5},
        ],
    }


@pytest.fixture()
def meta():
    return build_mod.build_hongchen(_sample_tables())


def _run_scan(meta_obj, quests=None, layer=1, exp=0, money=0):
    obj = {
        "playerModel": {
            "questComponent": {"quests": {str(k): {"state": v} for k, v in (quests or {}).items()}},
            "combat": {"cultivate_layer_id": layer},
            "interact_attributes": {"1002": exp},
            "bag": {"items": [["a", {"item_id": 50000, "count": money}]]},
        },
        "npcs": {}, "spaces": {},
    }
    meta_with_cur = dict(meta_obj, currency=[50000])
    return scan_mod.scan(obj, meta_with_cur)


def _find_q(result, qid):
    for line in result["rows"]:
        for q in line["quests"]:
            if q["id"] == qid:
                return q
    raise AssertionError("quest %s missing" % qid)


def test_module_schema_bumped():
    assert mod_init.SCHEMA >= 33


def test_layer_gate_reads_expression_not_alias(meta):
    line = next(l for l in meta["lines"] if l["name"] == "阿离")
    assert line["open"]["kind"] == "layer"
    assert line["open"]["need"] == 25  # 不是别名末尾的 5
    assert "筑基中期" in line["open"]["text"]


def test_compound_and_gate_evaluated(meta):
    line = next(l for l in meta["lines"] if l["name"] == "阿离")
    q = next(q for q in line["quests"] if q["id"] == 81005)
    gate = next(g for g in q["gates"] if g.get("mode") == "all")
    assert gate["mode"] == "all"
    # 主线只完成未提交(state=2)不满足「任务提交」，且境界也未达筑基。
    r = _run_scan(meta, {9001: 2}, layer=1)
    qr = _find_q(r, 81005)
    assert qr["gate_checks"][0]["ok"] is False or any(c["ok"] is False for c in qr["gate_checks"] if c.get("text") == gate["text"])
    # 主线已提交且境界筑基后，AND 两个分支都满足。
    ctx = scan_mod._context({"playerModel": {"combat": {"cultivate_layer_id": 21}}}, meta, 501)
    ctx["_saved"] = {9001: {"state": 3}}
    ok, _desc, _cur, _need = scan_mod._eval_gate(gate, ctx)
    assert ok is True


def test_or_and_not_gate_rules():
    ctx = {"money": 0, "npc_id": 0, "favor": {}, "attrs": {}, "name2attr": {},
           "attr_levels": {}, "player_realm": 1, "realms": {"1": "炼气期", "2": "筑基期"},
           "_saved": {9001: {"state": 3}}}
    conds = _sample_tables()["tbconditionexpr"]
    or_row = next(c for c in conds if c["id"] == 9004)
    or_gate = build_mod._gate_from_condition(or_row, {}, quest_names={9001: "前置主线"})
    ok, _d, _c, _n = scan_mod._eval_gate(or_gate, ctx)
    assert ok is True  # 任务提交 9001 已提交，OR 另一支灵石不足不算失败

    ctx_fail = dict(ctx, money=0, _saved={9001: {"state": 1}})
    ok_fail, desc, _c, _n = scan_mod._eval_gate(or_gate, ctx_fail)
    assert ok_fail is False and "或" in desc

    not_row = next(c for c in conds if c["id"] == 9005)
    not_gate = build_mod._gate_from_condition(not_row, {}, quest_names={9001: "前置主线"})
    assert "不满足" in not_gate["text"] or "非" in not_gate["text"]
    # 9001 进行中(state=1) -> 任务持有成立 -> 非 不成立；未接取 -> 非 成立。
    ctx_hold = dict(ctx, _saved={9001: {"state": 1}})
    assert scan_mod._eval_gate(not_gate, ctx_hold)[0] is False
    ctx_none = dict(ctx, _saved={})
    assert scan_mod._eval_gate(not_gate, ctx_none)[0] is True


def test_option_gates_not_blocking_parent_and_options_attached(meta):
    r = _run_scan(meta, {81000: 3, 81001: 3}, layer=30, exp=0, money=0)
    q81004 = _find_q(r, 81004)
    assert q81004["options"], "分支选项应挂在对话所属任务节点上"
    assert q81004["status_cls"] != "locked", "后续选项门槛不足不能把父任务本身判为未解锁"
    # 体魄分支自身因体魄不足显示未解锁；灵石分支因灵石不足未解锁。
    q102 = _find_q(r, 81002)
    assert q102["branch"] is True
    assert q102["status_cls"] in ("locked", "notstarted")
    # 分支父任务仍在进行中(1)时，已到分叉点的可接分支不应被环序规则压成未开始。
    r_doing = _run_scan(meta, {81000: 3, 81001: 1}, layer=30, exp=600, money=0)
    q102_ok = _find_q(r_doing, 81002)
    assert q102_ok["status_cls"] == "ready"


def test_dialogue_via_flow_attached_to_owner(meta):
    # 对话 1050 通过流水 2050 属于任务 81004；81006 应由该对话选项接取并挂到 81004 下。
    q106 = next(q for q in meta["quests"] if q["id"] == 81006)
    owner = next(q for q in meta["quests"] if q["id"] == 81004)
    assert any(o["text"] == "1050选项甲" for o in owner["options"])
    assert q106["prev"] == 81004 and q106["branch"] is True


def test_task_submit_requires_state_3_and_prev_not_doing(meta):
    # 80139 类外部主线门槛：state=2(已完成未提交) 不满足「任务提交」。
    ctx = {"_saved": {9001: {"state": 2}}}
    gate = {"kind": "quest", "quest_mode": "任务提交", "need": 9001, "text": "已提交过主线「前置主线」"}
    assert scan_mod._eval_gate(gate, ctx)[0] is False
    ctx["_saved"] = {9001: {"state": 3}}
    assert scan_mod._eval_gate(gate, ctx)[0] is True

    # 父任务进行中(1)不能算 prev_done。
    r = _run_scan(meta, {81000: 1})
    assert _find_q(r, 81001)["status_cls"] != "ready"
    r3 = _run_scan(meta, {81000: 3}, layer=30)
    assert _find_q(r3, 81001)["status_cls"] in ("ready", "notstarted")


def test_attr_level_formula_and_realm_cap():
    # maxExp: 100(realm1), 200(realm1), 300(realm2)。境界1经验100 -> 裸2级，境界上限2级 -> 2级。
    ctx = {
        "attr_levels": {"1002": [100, 200, 300]}, "attr_level_realms": {"1002": [1, 1, 2]},
        "player_realm": 1,
    }
    assert scan_mod._attr_level(ctx, 1002, 0) == 1
    assert scan_mod._attr_level(ctx, 1002, 100) == 2
    assert scan_mod._attr_level(ctx, 1002, 1000) == 2  # 炼气期被境界上限截断
    ctx["player_realm"] = 2
    assert scan_mod._attr_level(ctx, 1002, 1000) == 3
    # 兼容旧快照：没有 attr_level_realms 字段，且 caps 尾部可能带 0。
    legacy = {"attr_levels": {"1002": [100, 200, 0]}, "player_realm": 1}
    assert scan_mod._attr_level(legacy, 1002, 100) == 2


def test_next_filled_for_legacy_snapshot():
    meta_legacy = {
        "lines": [{
            "group": "g1", "name": "阿离", "npc_id": 0,
            "quests": [
                {"id": 1, "name": "甲", "prev": 0, "depth": 1, "gates": [], "options": []},
                {"id": 2, "name": "乙", "prev": 1, "depth": 2, "gates": [], "options": []},
            ],
            "edges": [{"from": 1, "to": 2}], "branches": [], "open": {},
        }],
        "quests": [], "states": {}, "types": {},
    }
    res = scan_mod.scan({"playerModel": {}}, meta_legacy)
    q1 = res["rows"][0]["quests"][0]
    assert q1["next"] == [2]


_HONGCHEN_VIEW_VM_JS = r"""
const fs=require('fs'), vm=require('vm');
const VIEW_SOURCE=__VIEW_JS_JSON__;
function makeHost(){
  const listeners={};
  const stubDetails=[];
  let cardEl=null;
  return {
    innerHTML:'',
    addEventListener(type,fn){(listeners[type]=listeners[type]||[]).push(fn)},
    querySelector(sel){
      const m=sel.match(/\.hongchen-node\[data-qid="(\d+)"\]/);
      if(m){const id=Number(m[1]);
        if(!cardEl||cardEl.qid!==id)cardEl={qid:id,scrolled:null,classes:new Set(),
          scrollIntoView(opt){this.scrolled=opt},
          classList:{add(c){cardEl.classes.add(c)},remove(c){cardEl.classes.delete(c)}}};
        return cardEl;
      }
      return null;
    },
    querySelectorAll(sel){return sel==='details.hongchen-story'?stubDetails:[]},
    listeners, stubDetails, getCard(){return cardEl},
  };
}
function renderLine(line){
  const host=makeHost(), timers=[];
  const storeData={'hongchen.open':line.group,'hongchen.filter':'all'};
  const sandbox={
    console, window:{XY_LANG:'zh',PROGRESS_VIEWS:{}},
    DATA:{modules:{hongchen:{rows:{rows:[line],stats:{lines:1,quests:line.quests.length}}}}},
    $:id=>id==='hongchen'?host:null,
    esc:v=>String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),
    qClass:()=>'', sourceHtml:()=>'',
    store:{get:(k,d)=>storeData[k]===undefined?d:storeData[k],set:(k,v)=>{storeData[k]=v}},
    document:{createElement:()=>({className:'',innerHTML:''})},
    setTimeout:(fn)=>{timers.push(fn);return timers.length},
  };
  vm.createContext(sandbox);
  vm.runInContext(VIEW_SOURCE,sandbox);
  sandbox.window.PROGRESS_VIEWS.hongchen();
  return {host,html:host.innerHTML,timers,
    clickRef(qid){
      const refBtn={getAttribute:()=>String(qid)};
      const evt={target:{closest:sel=>sel==='.hongchen-merge-ref'?refBtn:null}};
      host.listeners.click.forEach(fn=>fn(evt));
    }};
}
const fullCount=(html,id)=>(html.match(new RegExp('<div class="hongchen-node [^"]*" data-qid="'+id+'"','g'))||[]).length;
const refCount=(html,id)=>(html.match(new RegExp('data-ref-qid="'+id+'"','g'))||[]).length;

// 1) 两路分支汇入同一汇合任务（prev=0，merge 边指向两个成员），后续两级子树
const conv={
  group:'g1', name:'测试女主', progress:{done:1,base:6,total:6,pct:17}, remaining:null,
  edges:[{from:2,to:4,kind:'merge'},{from:3,to:4,kind:'merge'}], branches:[],
  quests:[
    {id:1,name:'序章',prev:0,depth:1,status_cls:'done',rewards:[],options:[],gates:[]},
    {id:2,name:'路甲',prev:1,depth:2,branch:true,branch_key:'bk',status_cls:'done',rewards:[],options:[],gates:[]},
    {id:3,name:'路乙',prev:1,depth:2,branch:true,branch_key:'bk',status_cls:'ready',rewards:[],options:[],gates:[]},
    {id:4,name:'汇合点',prev:0,depth:1,status_cls:'notstarted',rewards:[{name:'汇合专属奖励',min:1,max:2,quality:4}],options:[],gates:[]},
    {id:5,name:'汇合后续',prev:4,depth:2,status_cls:'notstarted',rewards:[],options:[],gates:[]},
    {id:6,name:'汇合再后续',prev:5,depth:3,status_cls:'notstarted',rewards:[],options:[],gates:[]},
  ],
};
const convSnapshot=JSON.stringify(conv);
const r1=renderLine(conv);
const out={convErrors:[],singleErrors:[],cycleErrors:[]};
for(const id of [1,2,3,4,5,6])if(fullCount(r1.html,id)!==1)out.convErrors.push('full card count wrong for '+id+': '+fullCount(r1.html,id));
if(refCount(r1.html,4)!==1)out.convErrors.push('merge target ref count expected 1, got '+refCount(r1.html,4));
if(refCount(r1.html,5)!==0||refCount(r1.html,6)!==0)out.convErrors.push('ref must not re-expand subtree');
if((r1.html.match(/<span data-loc="raw">汇合专属奖励<\/span>/g)||[]).length!==1)out.convErrors.push('merge reward duplicated');
const mRef=r1.html.match(/<button type="button" class="hongchen-merge-ref"[\s\S]*?<\/button>/);
if(!mRef)out.convErrors.push('missing ref button');
else{
  if(mRef[0].indexOf('hongchen-rw')>=0||mRef[0].indexOf('汇合专属奖励')>=0)out.convErrors.push('ref renders rewards');
  if(mRef[0].indexOf('data-loc="raw"')<0)out.convErrors.push('ref quest name missing raw attr');
}
if(JSON.stringify(conv)!==convSnapshot)out.convErrors.push('line data / progress mutated');
// 点击引用条目 -> 平滑滚动到首次完整卡片并短暂高亮
r1.host.stubDetails.push({open:false,querySelector:sel=>sel.indexOf('data-qid="4"')>=0?{}:null});
r1.clickRef(4);
const card=r1.host.getCard();
if(!card||!card.scrolled||card.scrolled.behavior!=='smooth')out.convErrors.push('ref click did not smooth scroll to first card');
if(card&&!card.classes.has('hongchen-flash'))out.convErrors.push('flash class not added on jump');
if(r1.timers.length<2)out.convErrors.push('no timer to clear highlight');
r1.timers.forEach(fn=>fn());
if(card&&card.classes.has('hongchen-flash'))out.convErrors.push('flash class not removed after timeout');

// 2) 单链任务显示不受影响：无引用条目、步号保持 1/2/3、顺序不变
const single={group:'g1',name:'单链',progress:{done:0,base:3,total:3,pct:0},quests:[
  {id:10,name:'第一步任务',prev:0,status_cls:'done',rewards:[],options:[],gates:[]},
  {id:20,name:'第二步任务',prev:10,status_cls:'notstarted',rewards:[],options:[],gates:[]},
  {id:30,name:'第三步任务',prev:20,status_cls:'notstarted',rewards:[],options:[],gates:[]},
]};
const r2=renderLine(single);
for(const id of [10,20,30])if(fullCount(r2.html,id)!==1)out.singleErrors.push('single chain full count wrong for '+id);
if(r2.html.indexOf('data-ref-qid')>=0)out.singleErrors.push('single chain produced ref entry');
const steps=['第 1 步','第 2 步','第 3 步'].map(t=>r2.html.indexOf(t));
if(!(steps[0]>=0&&steps[0]<steps[1]&&steps[1]<steps[2]))out.singleErrors.push('single chain step order/labels broken');

// 3) 环与未访问节点不隐藏、不死循环
const cyc={group:'g1',name:'环测试',progress:{done:0,base:4,total:4,pct:0},quests:[
  {id:40,name:'根任务',prev:0,status_cls:'notstarted',rewards:[],options:[],gates:[]},
  {id:41,name:'子任务',prev:40,status_cls:'notstarted',rewards:[],options:[],gates:[]},
  {id:30,name:'孤立环甲',prev:31,status_cls:'notstarted',rewards:[],options:[],gates:[]},
  {id:31,name:'孤立环乙',prev:30,status_cls:'notstarted',rewards:[],options:[],gates:[]},
]};
// 41 通过汇合边指回祖先 40，同时 40 在 path 中不可无限递归
cyc.edges=[{from:41,to:40,kind:'merge'}];
const r3=renderLine(cyc);
for(const id of [40,41,30,31])if(fullCount(r3.html,id)!==1)out.cycleErrors.push('cycle node missing or duplicated: '+id+' count '+fullCount(r3.html,id));

console.log(JSON.stringify(out));
"""


def _run_hongchen_vm(tmp_path):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not available")
    view_js = Path(__file__).with_name("view.js").read_text(encoding="utf-8")
    script = tmp_path / "hongchen_view_vm.js"
    script.write_text(_HONGCHEN_VIEW_VM_JS.replace("__VIEW_JS_JSON__", json.dumps(view_js)),
                      encoding="utf-8")
    proc = subprocess.run([node, str(script)], capture_output=True, text=True,
                          encoding="utf-8", timeout=30)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout.strip().splitlines()[-1])


def test_converge_tree_dedup_and_reference_jump(tmp_path):
    out = _run_hongchen_vm(tmp_path)
    assert out["convErrors"] == []
    assert out["cycleErrors"] == []


def test_single_chain_tree_unchanged(tmp_path):
    out = _run_hongchen_vm(tmp_path)
    assert out["singleErrors"] == []
