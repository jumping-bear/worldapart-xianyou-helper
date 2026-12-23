# -*- coding: utf-8 -*-
"""reputation 模块离线单测：配置派生、委托状态/顺路/收益、货架轮换池与未解锁商品、视图契约。"""
import json
import re
import subprocess
import tempfile
from pathlib import Path

import pytest

from . import SCHEMA
from .build import build as build_meta
from .scan import scan as scan_rows


def _cond_ast(town_id, threshold):
    return {
        "func": ["index", {"target": ["variable", {"name": "玩家"}],
                           "index": ["string", {"value": "城镇声望至少"}]}],
        "args": [["int", {"value": town_id}], ["int", {"value": threshold}]],
    }


def make_tables():
    return {
        "tbtown": [
            {"id": 901, "townName": "甲城", "displayOrder": 2, "townReputationId": 10001},
            {"id": 902, "townName": "乙城", "displayOrder": 1, "townReputationId": 10002},
            {"id": 903, "townName": "丙城", "displayOrder": 3, "townReputationId": 10003},
        ],
        "tbcityreputation": [
            {"id": 10001, "initialReputation": 5, "minReputation": 0, "maxReputation": 5000},
            {"id": 10002, "initialReputation": 0, "minReputation": 0, "maxReputation": 5000},
            {"id": 10003, "initialReputation": 0, "minReputation": 0, "maxReputation": 5000},
        ],
        "tbreputationtitle": [
            {"id": 1, "titleType": 2, "targetId": 901, "minValue": 0, "maxValue": 99, "titleName": "无名", "titleDesc": "初至"},
            {"id": 2, "titleType": 2, "targetId": 901, "minValue": 100, "maxValue": 299, "titleName": "闻名", "titleDesc": "小有名气"},
            {"id": 3, "titleType": 2, "targetId": 901, "minValue": 300, "maxValue": 5000, "titleName": "传奇", "titleDesc": ""},
        ],
        "tbconditionexpr": [
            {"id": 101, "alias": "CITY_901_REP_GE_100"},
            {"id": 102, "alias": "CITY_901_REP_GE_300"},
            {"id": 103, "alias": "CITY_902_REP_GE_100"},
            {"id": 104, "alias": "CUSTOM_TIER", "condition": _cond_ast(901, 250)},
        ],
        "tbitem": [
            {"id": 9001, "itemName": "灵石", "itemType": 5, "quality": 0, "price": 1},
            {"id": 9101, "itemName": "甲城声望", "itemType": 5, "quality": 0, "price": 0},
            {"id": 9102, "itemName": "乙城声望", "itemType": 5, "quality": 0, "price": 0},
            {"id": 5900, "itemName": "无门槛轮换货", "itemType": 18, "quality": 1, "price": 30},
            {"id": 5001, "itemName": "璞玉甲", "itemType": 93, "quality": 2, "price": 100},
            {"id": 5002, "itemName": "璞玉乙", "itemType": 93, "quality": 3, "price": 120},
            {"id": 5003, "itemName": "珍稀露", "itemType": 98, "quality": 4, "price": 500},
        ],
        "tbrewarddrop": [
            {"id": 8001, "variants": [{"type": 1, "dropList": [
                {"itemId": 9001, "itemCountMin": 100, "itemCountMax": 120, "dropWeight": 10000},
                {"itemId": 9101, "itemCountMin": 10, "itemCountMax": 20, "dropWeight": 10000},
            ]}]},
            {"id": 8002, "variants": [{"type": 1, "dropList": [
                {"itemId": 9001, "itemCountMin": 150, "itemCountMax": 150, "dropWeight": 10000},
                {"itemId": 9101, "itemCountMin": 30, "itemCountMax": 30, "dropWeight": 10000},
            ]}]},
            {"id": 8801, "variants": [{"type": 1, "dropList": [{"itemId": 9102, "itemCountMin": 99, "itemCountMax": 99}]}]},
        ],
        "tbcommissionforce": [
            {"id": 11, "force_type": 1, "parameter_id": 901},
            {"id": 12, "force_type": 1, "parameter_id": 902},
            {"id": 21, "force_type": 2, "parameter_id": 5},
        ],
        "tbcommissionforcetaskrefresh": [
            {"id": 1, "force_id": 11, "entry_scene_id": 5001, "entry_npc_id": 11, "refresh_task_count": 9, "enabled": True},
            {"id": 2, "force_id": 12, "entry_scene_id": 5002, "entry_npc_id": 12, "refresh_task_count": 9, "enabled": True},
        ],
        "tbcommissiontaskpool": [
            {"id": 101, "force_id": 11, "quest_id": 7001, "difficulty": 1, "task_type": 4, "reward_drop_id": 8001, "weight": 100},
            {"id": 102, "force_id": 11, "quest_id": 7002, "difficulty": 2, "task_type": 2, "reward_drop_id": 8002, "weight": 100},
            {"id": 103, "force_id": 11, "quest_id": 7003, "difficulty": 1, "task_type": 1, "reward_drop_id": 8002, "weight": 100},
            {"id": 104, "force_id": 11, "quest_id": 7004, "difficulty": 1, "task_type": 4, "reward_drop_id": 8002, "weight": 100},
            {"id": 201, "force_id": 12, "quest_id": 7011, "difficulty": 1, "task_type": 4, "reward_drop_id": 8801, "weight": 100},
            {"id": 9991, "force_id": 21, "quest_id": 7901, "difficulty": 1, "task_type": 1, "reward_drop_id": 8801, "weight": 100},
        ],
        "tbquest": {"rows": [
            {"id": 7001, "name": "委托·采药", "objectives": [{"description": "前往<color=#fff>甲城·后山</color>采集<color=#fff>青灵草</color>5株", "submitNpcID": 55}]},
            {"id": 7002, "name": "委托·除妖", "objectives": [{"description": "在<color=#fff>甲城·荒野</color>击败<color=#fff>山魈</color>3只"}]},
            {"id": 7003, "name": "委托·访谈", "objectives": [{"description": "到<color=#fff>甲城·客栈</color>与<color=#fff>店小二</color>交谈"}]},
            {"id": 7004, "name": "委托·采矿", "objectives": [{"description": "到<color=#fff>甲城·矿洞</color>收集<color=#fff>玄铁</color>4块"}]},
            {"id": 7011, "name": "委托·乙城采药", "objectives": [{"description": "到<color=#fff>乙城·林地</color>采集<color=#fff>灵草</color>2株"}]},
        ], "overrides": []},
        "tbnpcbagrule": [
            {"npcId": 90101, "supplyItemList": [
                {"itemId": 5900, "count": 1, "dealCondId": None, "rotationGroup": 1, "supplyType": 2},
                {"itemId": 5001, "count": 1, "dealCondId": 101, "rotationGroup": 2, "supplyType": 2},
                {"itemId": 5002, "count": 1, "dealCondId": 101, "rotationGroup": 2, "supplyType": 2},
                {"itemId": 5001, "count": 1, "dealCondId": 102, "rotationGroup": 3, "supplyType": 2},
                {"itemId": 5002, "count": 1, "dealCondId": 102, "rotationGroup": 3, "supplyType": 2},
                {"itemId": 5003, "count": 1, "dealCondId": 104, "rotationGroup": 4, "supplyType": 2},
                {"itemId": 5099, "count": 1, "dealCondId": 104, "rotationGroup": 4, "supplyType": 2},
            ]},
            {"npcId": 90201, "supplyItemList": [
                {"itemId": 5003, "count": 1, "dealCondId": 103, "rotationGroup": 1, "supplyType": 2},
            ]},
        ],
        "tbnpcbasecfg": [
            {"id": 90101, "npcName": "杂货商人甲"},
            {"id": 90201, "npcName": "杂货商人乙"},
            {"id": 55, "npcName": "收购商老周"},
        ],
        "tbconstants": [{"SPIRIT_STONE_ITEM_ID": 9001, "COMMISSION_TASK_MAX_ACCEPTED_PER_FORCE": 3,
                         "COMMISSION_TASK_COMPLETION_DAYS": 90, "COMMISSION_TASK_REFRESH_DAYS": 30}],
        "tbspace": [{"id": 5001, "spaceName": "甲城府邸"}],
        "tbspaceinteractui": [{"spaceId": 5001, "interactActionId": 90001, "textName": "委托"}],
        "tbinteractaction": [{"id": 90001, "interactExpr": {
            "func": ["index", {"name": "声誉"}, {"value": "打开当前场景委托界面"}], "args": []}}],
    }


def make_save():
    return {
        "currentGameTime": {"year": 3, "month": 5, "day": 2},
        "playerModel": {
            "behavior_value": {"city_reputes": {"901": 90}},
            "bag": {"items": [[0, {"item_id": 9001, "count": 1000}]]},
            "questComponent": {
                "quests": {
                    "7001": {"questId": 7001, "state": 1, "objectiveProgresses": [{"currentValue": 2, "targetValue": 5}]},
                    "7003": {"state": 6},
                    "7004": {"state": 3},
                },
                "commission_task_component": {"force_records": {
                    "11": {
                        # 101 已接（模拟存档残留重叠）不可重复计入可接
                        "task_ids": [101, 102, 777],
                        "accepted_task_ids": [101, 103, 104],
                        "refresh_time": {"year": 3, "month": 4, "day": 1},
                    }
                }},
            },
        },
    }


@pytest.fixture(scope="module")
def meta():
    assert SCHEMA >= 5
    return build_meta(make_tables())


def town_row(rows, town_id):
    return next(r for r in rows["towns"] if r["id"] == town_id)


def test_build_dynamic_and_shelf_pools(meta):
    towns = {t["id"]: t for t in meta["towns"]}
    t1 = towns[901]
    assert t1["active"] and towns[902]["active"] and not towns[903]["active"]
    assert t1["scene_name"] == "甲城府邸" and t1["entry_label"] == "委托"
    assert meta["constants"]["stone_item"] == 9001 and meta["constants"]["max_accepted"] == 3
    # 池奖励 min~max 区间与自定义灵石 id
    p101 = next(p for p in t1["pool"] if p["id"] == 101)
    assert (p101["stones"], p101["stones_max"], p101["reputation"], p101["reputation_max"]) == (100, 120, 10, 20)
    # 无门槛轮换组不进声望门槛 tier；重复物品池合到对应门槛，tier 记录轮换槽位
    tiers = {t["threshold"]: t for t in t1["shelf"]["tiers"]}
    assert set(tiers) == {100, 250, 300}
    assert all(x["item"] != 5900 for t in tiers.values() for x in t["items"])
    assert tiers[100]["slots"] == 1 and len(tiers[100]["items"]) == 2
    assert tiers[250]["slots"] == 1 and len(tiers[250]["items"]) == 2
    # 不再把同池高门槛误报为「重复配置」
    assert not any("重复配置" in w or "完全相同" in w for w in meta["warnings"])
    # 宗门 force_type=2 委托被排除
    assert all(p["quest"] != 7901 for t in meta["towns"] for p in t["pool"])
    # 面向玩家告警不暴露内部编号
    for w in meta["warnings"]:
        assert not re.search(r"#\d+", w) and "999" not in w and "5099" not in w


def test_build_rule7_dynamic_new_item_and_gate():
    tables = make_tables()
    tables["tbnpcbagrule"][0]["supplyItemList"].append(
        {"itemId": 5001, "count": 1, "dealCondId": None, "rotationGroup": 9})
    tables["tbnpcbagrule"][0]["supplyItemList"].append(
        {"itemId": 70001, "count": 2, "dealCondId": 105, "rotationGroup": 10})
    tables["tbitem"].append({"id": 70001, "itemName": "新更商品", "itemType": 98, "quality": 5, "price": 888})
    tables["tbconditionexpr"].append({"id": 105, "alias": "CITY_901_REP_GE_777"})
    m = build_meta(tables)
    t1 = next(t for t in m["towns"] if t["id"] == 901)
    ths = {t["threshold"] for t in t1["shelf"]["tiers"]}
    assert 777 in ths
    names = [i["name"] for t in t1["shelf"]["tiers"] if t["threshold"] == 777 for i in t["items"]]
    assert "新更商品" in names
    # 新增城镇势力自动派生，无需改代码白名单
    tables["tbtown"].append({"id": 904, "townName": "新城", "displayOrder": 9, "townReputationId": 10004})
    tables["tbcityreputation"].append({"id": 10004, "initialReputation": 0, "minReputation": 0, "maxReputation": 9999})
    tables["tbcommissionforce"].append({"id": 14, "force_type": 1, "parameter_id": 904})
    tables["tbcommissionforcetaskrefresh"].append(
        {"id": 4, "force_id": 14, "entry_scene_id": 5004, "entry_npc_id": 14, "refresh_task_count": 5, "enabled": True})
    tables["tbcommissiontaskpool"].append(
        {"id": 401, "force_id": 14, "quest_id": 7041, "difficulty": 1, "task_type": 1, "reward_drop_id": 8001})
    tables["tbquest"]["rows"].append({"id": 7041, "name": "委托·新城", "objectives": [{"description": "前往<color=#fff>新城·集市</color>交谈"}]})
    m2 = build_meta(tables)
    nt = next(t for t in m2["towns"] if t["id"] == 904)
    assert nt["active"] and nt["force"] == 14 and nt["refresh_count"] == 5


def test_scan_accepted_states_gains_and_goods(meta):
    rows = scan_rows(make_save(), meta)
    r = town_row(rows, 901)
    assert r["reputation"] == 90
    # 已接 101(state 1) 与 103(state 6) 计入进行中；104(state 3 已提交)折叠且不计收益
    assert r["accepted"] == 2 and r["pending"] == 1 and r["available"] == 1
    assert len(r["offers"]) == 3  # 101, 103 + 可接 102，不重复、不含已提交 104
    assert r["submitted_count"] == 1
    # 委托上限 3 - 有效已接 2 = 剩 1 位
    assert r["max_accepted"] == 3 and r["slots_left"] == 1
    # 保底收益：可接 102=30；已接未交 101(min 10)+103(30)=40 → after = 90+70 = 160
    assert r["accepted_gain"] == 40 and r["available_gain"] == 30
    assert r["after"] == 160 and r["after_high"] == 170
    assert [c["rep"] for c in r["crossed"]] == [100]  # 保底跨 100 档（同时是称号 100 档）
    # 未解锁物品按物品去重：甲城共 4 种商品（璞玉甲乙、珍稀露、未识别物品），当前 0 解锁、after 解锁 2 种
    assert r["goods_total"] == 4 and r["goods_unlocked"] == 0 and r["goods_after"] == 2
    assert r["goods_locked"] == 4 and r["next_goods_threshold"] == 100
    tier300 = next(t for t in r["tier_states"] if t["threshold"] == 300)
    assert tier300["new_count"] == 0  # 300 档与 100 档同池，无新增商品
    # 顺路收集剩余量扣除进度（5-2=3），待提交任务不计收集量
    o101 = next(o for o in r["offers"] if o["id"] == 101)
    o103 = next(o for o in r["offers"] if o["id"] == 103)
    assert o101["remaining"] == 3 and o103["remaining"] == 0
    assert r["refresh_due"] is True and r["state"] == "已跨月待刷新"
    # 灵石来自自定义 SPIRIT_STONE_ITEM_ID
    assert rows["stones"] == 1000 and rows["totals"]["stones"] == 1000
    # 未识别物品名称降级规范文案且不拼编号
    unknown = next(t for t in r["tier_states"] if t["threshold"] == 250)
    uname = next(i["name"] for i in unknown["items"] if i["item"] == 5099)
    assert uname == "未识别物品"
    for w in rows["warnings"]:
        assert "#" not in w and "777" not in w and "5099" not in w and "104" not in w


def test_scan_initial_reputation_and_legacy_snapshot(meta):
    tables = make_tables()
    tables["tbcityreputation"][0]["initialReputation"] = 7
    m = build_meta(tables)
    s = scan_rows({}, m)
    r902 = town_row(s, 902)
    r901 = town_row(s, 901)
    assert r901["reputation"] == 7  # 存档缺失时用 tbcityreputation.initialReputation
    assert r902["reputation"] == 0
    # 兼容旧快照（根 reputation_meta.json 只读）
    root_meta = Path(__file__).resolve().parents[3] / "reputation_meta.json"
    if root_meta.exists():
        old_meta = json.loads(root_meta.read_text(encoding="utf-8"))
        legacy = scan_rows(make_save(), old_meta)
        assert legacy["towns"] and all("tier_states" in t for t in legacy["towns"])
        assert all("goods_total" in t for t in legacy["towns"])


def _render_js(meta_obj, rows_obj, extra_js=""):
    view_path = Path(__file__).with_name("view.js")
    harness = r"""
const fs=require('fs');
const viewSrc=fs.readFileSync(process.argv[2],'utf8');
global.window={XY_LANG:'zh'};
global.DATA={enabled:['reputation'],modules:{reputation:{meta:%s,rows:%s}}};
global.QUALITY_NAMES=['凡品','高品','珍品','绝品','仙品','圣品'];
global.qName=q=>{const v=parseInt(q,10);if(!isFinite(v)||v<0)return '';return QUALITY_NAMES[v]||String(v)};
global.qClass=(q,prefix,max)=>{let v=parseInt(q,10);if(!isFinite(v)||v<0)v=0;return (prefix||'q')+Math.min(v,5)};
global.esc=v=>String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
global.sourceHtml=()=>'';
const storeData={};
global.store={get:(k,d)=>storeData[k]===undefined?d:storeData[k],set:(k,v)=>{storeData[k]=v}};
const els={};
const focused=[];
function makeEl(id){return {id,innerHTML:'',value:'',checked:false,textContent:'',dataset:{},
  focus(){},setSelectionRange(){},querySelectorAll:()=>[]};}
global.$=id=>els[id]||(els[id]=makeEl(id));
global.document={getElementById:global.$,activeElement:null};
global.progressUI={focus:el=>{focused.push(el&&el.id);return true}};
let searchProvider=null;
global.registerSearch=(k,fn)=>{if(k==='reputation')searchProvider=fn};
eval(viewSrc);
window.PROGRESS_VIEWS['reputation']();
const out={first:els.reputation.innerHTML,focused};
try{out.gotoCommission=window.PROGRESS_GOTO_reputation('委托')}catch(e){out.err=String(e)}
try{out.gotoItem=window.PROGRESS_GOTO_reputation('珍稀露')}catch(e){out.errItem=String(e)}
out.afterGotoItem=els.reputation.innerHTML;
try{out.gotoMissing=window.PROGRESS_GOTO_reputation('绝不存在xyz')}catch(e){out.errMissing=String(e)}
els.repOnlyLockState='';
const q=els['repq'];
q.value='珍稀露';
q.oninput();
out.afterSearch=els.reputation.innerHTML;
out.searchNames=searchProvider?searchProvider(DATA.modules.reputation):[];
console.log(JSON.stringify(out));
""" % (json.dumps(meta_obj, ensure_ascii=False), json.dumps(rows_obj, ensure_ascii=False))
    with tempfile.TemporaryDirectory() as tmp:
        script = Path(tmp) / "render_rep.js"
        script.write_text(harness, encoding="utf-8")
        proc = subprocess.run(["node", str(script), str(view_path)],
                              capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def test_view_render_i18n_search_and_goto(meta):
    rows = scan_rows(make_save(), meta)
    out = _render_js(meta, rows)
    html = out["first"]
    assert "未解锁商店物品" in html and "顺路清单" in html and "商品定位" in html
    assert "已见解锁" not in html and "重复配置" not in html
    # 品质与 ITEM_QUALITY_DICT 同源（qName 品质名出现在商品 chip）
    assert "绝品" in html or "珍品" in html
    # 未识别物品降级文案不放进 data-loc="raw"，配置原名放 raw
    assert 'data-loc="raw">璞玉甲<' in html or 'data-loc="raw">璞玉乙<' in html
    assert 'data-loc="raw">未识别物品' not in html and 'data-loc="raw">未识别任务' not in html
    # 玩家可见文本无内部编号
    text = re.sub(r"<[^>]+>", "", out["afterGotoItem"])
    for internal in ("5099", "9001", "7001", "7004", "777"):
        assert internal not in text
    assert "#90" not in text
    assert out["gotoCommission"] is True
    assert out["gotoItem"] is True and "hit" in out["afterGotoItem"]
    assert out["gotoMissing"] is False
    assert "open" in out["afterSearch"] and "珍稀露" in out["afterSearch"]
    assert "珍稀露" in out["searchNames"] and "甲城" in out["searchNames"]
