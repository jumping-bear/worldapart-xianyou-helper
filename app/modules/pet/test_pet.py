# -*- coding: utf-8 -*-
"""灵宠模块离线单测：派遣词条、培养成本、背包与抚摸在场状态、旧快照兼容与视图交互。"""
import copy
import json
from pathlib import Path
import shutil
import subprocess

import pytest

import importlib

build = importlib.import_module("app.modules.pet.build")
scan = importlib.import_module("app.modules.pet.scan")


def _tables():
    return {
        "tbpetbase": {"rows": [
            {"npcId": 101, "species": 1, "quality": 2, "combatGrade": 3, "element": 1,
             "initialRank": 0, "initialActiveSkill": 9001, "contractItemId": 5001, "contractItemCount": 3},
            {"npcId": 102, "species": 2, "quality": 4, "combatGrade": 1, "element": 2,
             "initialRank": 0, "initialActiveSkill": 9001, "contractItemId": 5002, "contractItemCount": 1},
        ]},
        "tbpetstage": {"rows": [
            {"npcId": 101, "rank": 1, "material": 6001, "materialCount": 10,
             "breakthroughMaterial": 6002, "breakthroughCount": 2, "activeSkill": 9002, "passiveA": 9101, "passiveB": 9102},
            {"npcId": 101, "rank": 2, "material": 6001, "materialCount": 20,
             "breakthroughMaterial": 6002, "breakthroughCount": 4, "activeSkill": 9003, "passiveA": 9201, "passiveB": 9202},
        ]},
        "tbpassiveskill": {"rows": [
            {"id": 9001, "name": "主动一", "des": "造成[50%]伤害", "xmlLink": "Skills/Pet_1"},
            {"id": 9002, "name": "主动二", "des": "造成[50%]伤害", "xmlLink": "Skills/Pet_2"},
            {"id": 9003, "name": "主动三", "des": "造成[50%]伤害", "xmlLink": "Skills/Pet_3"},
            {"id": 9101, "name": "被动A", "des": "增伤[20%]", "xmlLink": "Passives/PetRealm_A"},
            {"id": 9102, "name": "被动B", "des": "减伤[10%]", "xmlLink": "Passives/PetRealm_B"},
            {"id": 9201, "name": "被动C", "des": "增伤[30%]", "xmlLink": "Passives/PetRealm_C"},
            {"id": 9202, "name": "被动D", "des": "减伤[20%]", "xmlLink": "Passives/PetRealm_D"},
        ]},
        "tbnpcbasecfg": {"rows": [
            {"id": 101, "npcName": "阿喵", "propRace": 9},
            {"id": 102, "npcName": "阿犬", "propRace": 9},
        ]},
        "tbnpcrace": {"rows": [{"id": 9, "raceName": "妖"}]},
        "tbelement": {"rows": [
            {"id": 0, "element_name": ""}, {"id": 1, "element_name": "金"},
            {"id": 2, "element_name": "木"}, {"id": 3, "element_name": "水"},
            {"id": 4, "element_name": "火"}, {"id": 5, "element_name": "土"},
        ]},
        "tbitem": {"rows": [
            {"id": 5001, "itemName": "饲灵丸", "itemType": 42, "price": 100},
            {"id": 5002, "itemName": "信物二", "itemType": 40, "price": 200},
            {"id": 6001, "itemName": "凝华露", "itemType": 41},
            {"id": 6002, "itemName": "烛霞丹", "itemType": 41},
        ]},
        "tbitemtype": {"rows": [{"id": 40, "typeName": "材料"}, {"id": 41, "typeName": "丹药"}, {"id": 42, "typeName": "灵宠"}]},
        "tbhomedispatch": {"rows": [
            {"id": "P1", "kind": 4, "name": "点名差事", "crewMin": 1, "crewMax": 3,
             "needElement": 1, "needElement2": 4, "needWho": [102], "needWhoMust": False},
            {"id": "P2", "kind": 4, "name": "必选点名差事", "crewMin": 1, "crewMax": 2,
             "needWho": [101], "needWhoMust": True},
            {"id": "N1", "kind": 1, "name": "非灵宠差事", "needWho": [101]},
        ]},
        "tbconstants": {"rows": [{"PET_TOUCH_REWARD_MONTHS": 1, "PET_TOUCH_INTIMACY_GAIN": 5}]},
        "tbstrconfig.battlepet": {"rows": [{
            "PET_RANK_0": "灵窍", "PET_RANK_1": "聚灵", "PET_RANK_2": "凝丹", "PET_RANK_3": "化形",
            "HOME_DISPATCH_PET_QUALITY_1": "凡品", "HOME_DISPATCH_PET_QUALITY_2": "玄品",
            "HOME_DISPATCH_PET_QUALITY_3": "地品", "HOME_DISPATCH_PET_QUALITY_4": "天品",
            "HOME_DISPATCH_PET_SPECIES_1": "灵猫", "HOME_DISPATCH_PET_SPECIES_2": "灵犬",
            "HOME_DISPATCH_NEED_MUST": "必须", "HOME_DISPATCH_NEED_BONUS": "加成",
            "HOME_FEITAI_NEED_MUST_MARK": "必",
        }]},
    }


def _meta():
    return build.build(_tables())


def test_build_dispatch_need_rules():
    m = _meta()
    assert m["schema"] == 4
    rows = {r["id"]: r for r in m["dispatch"]["rows"]}
    assert set(rows) == {"P1", "P2"}  # 非 kind==4 不进入
    labels = [(n["label"], n["must"], n["type"]) for n in rows["P1"]["needs"]]
    assert labels == [
        ("五行：金", False, "element"),
        ("五行：火", False, "element"),  # needElement2 不能丢，must 默认 False
        ("指定灵宠：阿犬", False, "who"),  # kind==4 的 must 取 needWhoMust，不再恒 True
    ]
    assert rows["P2"]["needs"] == [
        {"type": "who", "npc": 101, "must": True, "label": "指定灵宠：阿喵"}
    ]


def test_cultivation_costs_reject_same_passive_and_reduce():
    st = {"material": 6001, "material_count": 10, "break_item": 6002, "break_count": 2, "pa": 1, "pb": 2}
    costs = scan._cultivation_costs(st, 25)
    assert costs == [
        {"item": 6001, "need": 8, "base_need": 10},
        {"item": 6002, "need": 2, "base_need": 2},
    ]
    assert scan._cultivation_costs(dict(st, pb=1), 0) is None  # passiveA==passiveB 游戏返回 null
    same_item = scan._cultivation_costs(dict(st, material=6002), 50)
    assert same_item == [{"item": 6002, "need": 7, "base_need": 12}]  # 同物合并 2 + ceil(10*0.5)


def test_bag_counts_skip_equipped_and_npc_dict_items():
    counts = scan._bag_counts({"items": {
        "a": {"item_id": 5001, "count": 5},
        "b": {"item_id": 5001, "count": 2, "is_equipped": True},
        "c": {"item_id": 5002, "count": 1},
    }})
    assert counts == {5001: 5, 5002: 1}

    m = copy.deepcopy(_meta())
    m["items"]["5002"]["can_demand_item"] = True
    m["items"]["5002"]["demand_deduct_base"] = 10
    m["items"]["5002"]["req_layer"] = 1
    m["demand"]["rules"]["1"] = {"mult": 100, "step": 1}
    m["layers"]["1"] = {"label": "炼气·第1层", "phase_name": "炼气", "realm_id": 1}
    obj = {
        "currentGameTime": {"year": 1, "month": 1, "day": 1},
        "playerModel": {"bag": {"items": []}, "combat": {"cultivate_layer_id": 1},
                        "battle_pets": {}, "questComponent": {"quests": {"5630100": {"state": 3}}}},
        "npcs": {"u1": {"npcCfgId": 201, "worldStatus": 0, "intimacy": 600, "max_intimacy": 500,
                        "bag": {"items": {"slot1": {"item_id": 5002, "count": 4, "purpose": 3}}}}},
    }
    r = scan.scan(obj, m)
    acq = r["states"]["102"]["contract"]["acq"]
    # NPC bag.items 为 dict 形态也能被解析为索要来源
    assert acq["demand_total"] == 1 and acq["demand"][0]["can_now"] is True


def test_world_status_touch_and_present_boundaries():
    m = _meta()
    m["spaces"]["777"] = {"name": "测试点", "label": "测试点"}
    obj = {
        "currentGameTime": {"year": 2, "month": 3, "day": 5},
        "playerModel": {
            "bag": {"items": [[5001, 5]]},
            "combat": {"cultivate_layer_id": 31},
            "battle_pets": {}, "questComponent": {"quests": {"5630100": {"state": 3}}},
        },
        "npcs": {
            "a": {"npcCfgId": 101, "worldStatus": 0, "currentSpaceUuid": "s"},
            "b": {"npcCfgId": 102, "worldStatus": 1, "currentSpaceUuid": "s"},
        },
        "spaces": {"s": {"spaceId": 777}},
    }
    r = scan.scan(obj, m)
    p1, p2 = r["states"]["101"], r["states"]["102"]
    assert p1["present"] is True and p1["touch"]["can"] is True
    # worldStatus=1 尚未登场：IsWorldActive=false → 不可抚摸领奖、不计入抚摸提醒
    assert p2["present"] is False and p2["gone"] is False and p2["not_activated"] is True
    assert p2["touch"]["can"] is False and p2["touch"]["label"] == "尚未登场"
    assert [x["id"] for x in r["alerts"]["touch_ready"]] == [101]


def test_old_snapshot_who_must_fallback_and_no_mutation():
    m = _meta()
    assert m["schema"] == 4
    old = copy.deepcopy(m)
    old["schema"] = 3
    for r in old["dispatch"]["rows"]:
        for nd in r["needs"]:
            if nd["type"] == "who":
                nd["must"] = True
    before = copy.deepcopy(old)
    r_old = scan.scan({}, old)
    assert old == before  # 不修改传入的快照字典
    assert all(not nd["must"] for row in r_old["meta"]["dispatch"]["rows"] for nd in row["needs"] if nd["type"] == "who")
    # 新快照保留配置的 must=True
    r_new = scan.scan({}, m)
    p2 = next(row for row in r_new["meta"]["dispatch"]["rows"] if row["id"] == "P2")
    assert p2["needs"][0]["must"] is True


def test_passive_desc_uses_pet_rank_factor_for_non_realm():
    m = _meta()
    m["skills"]["9101"]["realm"] = False
    m["skills"]["9101"]["des"] = "伤害[100%]"
    m["ranks"]["1"]["factor"] = 0.8
    m["ranks"]["2"]["factor"] = 1.5
    slots = scan._passive_slots(m, m["pets"][0], True, 2, [9101, 0], 0, 1.0, 0)
    opt = next(o for s in slots if s["rank"] == 1 for o in s["options"] if o["id"] == 9101)
    assert opt["desc"] == "伤害150%"  # 用 pet.Rank=2 的 1.5，而非槽位 rank=1 的 0.8


@pytest.mark.skipif(shutil.which("node") is None, reason="node unavailable")
def test_view_js_dispatch_and_priority_and_jump(tmp_path):
    m = _meta()
    obj = {
        "currentGameTime": {"year": 2, "month": 3, "day": 5},
        "playerModel": {
            "bag": {"items": []},
            "combat": {"cultivate_layer_id": 31},
            "battle_pets": {}, "questComponent": {"quests": {"5630100": {"state": 3}}},
        },
        "npcs": {
            "a": {"npcCfgId": 101, "worldStatus": 0},
            "b": {"npcCfgId": 102, "worldStatus": 0},
        },
    }
    rows = scan.scan(obj, m)
    # 102 设为已结契、且同时是「木(2)」与「天品(4)」；101 未结契但信物齐（bag 补 3 个 5001）
    rows["bag"]["5001"] = 3
    rows["states"]["101"]["contract"]["state"] = "ready"
    rows["states"]["101"]["contract"]["need"] = 3
    rows["states"]["101"]["contract"]["have"] = 3
    rows["states"]["102"]["owned"] = True
    rows["states"]["102"]["contract"]["state"] = "owned"
    rows["owned_order"] = [102]
    rows["dex_order"] = [101, 102]
    rows["meta"]["dispatch"]["rows"] = [{
        "id": "X1", "name": "双词条测试差事", "crew_min": 1, "crew_max": 3,
        "needs": [
            {"type": "element", "value": 2, "must": True, "label": "五行：木"},
            {"type": "quality", "value": 4, "must": True, "label": "品质 ≥ 天品"},
        ], "show": [], "rare": [],
    }]
    rows["alerts"]["touch_ready"] = [{"id": 101, "name": "阿喵", "owned": False, "location": ""}]
    rows["alerts"]["touch_ready_total"] = 1

    payload = {"modules": {"pet": {"rows": rows}}}
    fixture = tmp_path / "pet_data.json"
    fixture.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    view_path = str((Path(__file__).parent / "view.js").resolve())

    script = r"""
const fs=require('fs'),vm=require('vm');
const data=JSON.parse(fs.readFileSync(process.argv[1],'utf8'));
const code=fs.readFileSync(process.argv[2],'utf8');
const storeBox={};
const els={};
function mkEl(tag){return {tagName:tag||'DIV',innerHTML:'',value:'',checked:false,open:false,onclick:null,oninput:null,onchange:null,ontoggle:null,contains:()=>true,classList:{toggle(){}},querySelectorAll(){return []}}}
const box=mkEl('DIV');els.pet=box;
const ctx={
 console,
 store:{get:(k,d)=>storeBox[k]===undefined?d:storeBox[k],set:(k,v)=>{storeBox[k]=v}},
 $:id=>els[id]||(els[id]=mkEl()),
 esc:s=>String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'),
 sourceHtml:()=>'',
 window:{}
};
vm.createContext(ctx);
vm.runInContext(code,ctx);
ctx.window.PROGRESS_VIEWS.pet(data);
function clickSub(s){const b={hasAttribute:k=>k==='data-sub',getAttribute:k=>k==='data-sub'?s:null};box.onclick({target:{closest:()=>b}})}
const out={};
// 1) ready 优先于 owned（原先 {ready:0}||5 会把 ready 排到 5）
clickSub('dex');
const body=box.innerHTML;
out.readyFirst=body.indexOf('data-sel="101"')>=0&&body.indexOf('data-sel="101"')<body.indexOf('data-sel="102"');
// 2) 派遣：同一灵宠可同时满足多条词条（ISIL EvaluateTeam 逐词条独立 team.some）
clickSub('talent');
const th=box.innerHTML;
out.chipOk=(th.match(/pet-need-chip ok/g)||[]).length;
out.hasFullBadge=th.includes('当前可全词条满足');
// 3) touch-info 跳转并选中点击的那只灵宠
clickSub('dex');
const growSub={hasAttribute:k=>k==='data-sub',getAttribute:k=>k==='data-sub'?'grow':null};
box.onclick({target:{closest:()=>growSub}});
const touchBtn={hasAttribute:k=>k==='data-act',getAttribute:k=>k==='data-act'?'touch-info':(k==='data-id'?'101':null)};
box.onclick({target:{closest:()=>touchBtn}});
const th2=box.innerHTML;
out.touchSelected101=th2.includes('pet-row on" data-sel="101"')&&th2.includes('<b>阿喵</b>');
console.log(JSON.stringify(out));
"""
    res = subprocess.run(["node", "-e", script, str(fixture), view_path],
                         capture_output=True, text=True, encoding="utf-8")
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout)
    assert out == {"readyFirst": True, "chipOk": 2, "hasFullBadge": True, "touchSelected101": True}
