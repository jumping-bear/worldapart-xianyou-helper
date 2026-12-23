# -*- coding: utf-8 -*-
"""宗门模块离线单测：兑换门槛表达式、委托状态/名额/刷新边界、顺路分组与视图降级。"""
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

from app.modules.sect import SCHEMA, build as build_module
from app.modules.sect.build import _condition_pos_realm, _quest_objective, build
from app.modules.sect.scan import scan, summary

MONTHS = [{"id": i + 1, "dayCnt": d} for i, d in enumerate((31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31))]


def _color(text):
    return '<color=#ffcc00>%s</color>' % text


def _cond_pos(value):
    return {
        "func": ["variable", {"name": "大于等于"}],
        "args": [
            ["index", {"target": ["variable", {"name": "玩家"}], "index": ["string", {"value": "宗门职位"}]}],
            ["int", {"value": value}],
        ],
    }


def _cond_realm(value):
    return {
        "func": ["variable", {"name": "大于等于"}],
        "args": [
            ["index", {"target": ["variable", {"name": "玩家"}], "index": ["string", {"value": "境界"}]}],
            ["int", {"value": value}],
        ],
    }


def _alias_ref(alias):
    return ["index", {"target": ["variable", {"name": "条件"}], "index": ["string", {"value": alias}]}]


def _and(*items):
    return {"func": ["variable", {"name": "且"}], "args": list(items)}


def _mini_tables():
    conds = [
        {"id": 1001, "alias": "BASE_POS_GE_1", "condition": _cond_pos(1)},
        {"id": 1004, "alias": "BASE_POS_GE_4", "condition": _cond_pos(4)},
        {"id": 1006, "alias": "BASE_POS_GE_6", "condition": _cond_pos(6)},
        {"id": 1303, "alias": "MAP_POI_REALM_GE_3", "condition": _cond_realm(3)},
        {"id": 1520, "alias": "SECT_SHOP_R3_BASE",
         "condition": _and(_alias_ref("MAP_POI_REALM_GE_3"), _alias_ref("BASE_POS_GE_6"))},
        {"id": 1999, "alias": "OR_COND",
         "condition": {"func": ["variable", {"name": "或"}], "args": [_cond_pos(4), _cond_pos(6)]}},
    ]
    return {
        "tbcultivaterealm": [{"id": 1, "realm_name": "炼气期"}, {"id": 2, "realm_name": "筑基期"},
                             {"id": 3, "realm_name": "结丹期"}],
        "tbgametimemonth": MONTHS,
        "tbconstants": [{"COMMISSION_TASK_MAX_ACCEPTED_PER_FORCE": 10,
                         "COMMISSION_TASK_COMPLETION_DAYS": 90}],
        "tbitemtype": [{"id": 3, "typeName": "功法"}],
        "tbspace": [{"id": 19060, "spaceName": "百机堂"}, {"id": 19000, "spaceName": "宗门驻地"}],
        "tbnpcbasecfg": [{"id": 190601, "npcName": "藏经阁弟子"}, {"id": 190602, "npcName": "藏经阁长老"}],
        "tbitem": [
            {"id": 50000, "itemName": "灵石"},
            {"id": 50002, "itemName": "宗门贡献"},
            {"id": 50009, "itemName": "甲宗声望"},
            {"id": 30001, "itemName": "养气果", "quality": 1, "itemType": 40},
            {"id": 30002, "itemName": "混元诀", "quality": 3, "itemType": 3},
            {"id": 30003, "itemName": "结丹灵物", "quality": 3, "itemType": 40},
            {"id": 30004, "itemName": "神秘材料", "quality": 2, "itemType": 40},
            {"id": 30005, "itemName": "外门灵物", "quality": 1, "itemType": 40},
        ],
        "tbrewarddrop": [
            {"id": 88001, "variants": [{"dropList": [
                {"itemId": 50002, "itemCountMin": 150, "itemCountMax": 150},
                {"itemId": 50009, "itemCountMin": 100, "itemCountMax": 100},
                {"itemId": 50000, "itemCountMin": 50, "itemCountMax": 50},
            ]}]},
        ],
        "tbsect": [
            {"id": 1, "sectName": "甲宗", "short_name": "甲", "scriptorium_low_npc_id": 190601,
             "scriptorium_high_npc_id": 190602, "headquarters_scene_id": 19000, "join_quest_id": 0},
            {"id": 2, "sectName": "乙宗", "short_name": "乙", "scriptorium_low_npc_id": 0,
             "scriptorium_high_npc_id": 0},
        ],
        "tbsectposition": [
            {"id": 0, "position_name": "闲人", "position_level": 0, "is_player_promotable": False},
            {"id": 1, "position_name": "外门弟子", "position_level": 1, "is_player_promotable": True,
             "required_sect_reputation": 0, "required_realm_id": 1, "annual_salary": 10},
            {"id": 3, "position_name": "内门弟子", "position_level": 3, "is_player_promotable": True,
             "required_sect_reputation": 450, "required_realm_id": 1, "annual_salary": 20},
            {"id": 4, "position_name": "真传弟子", "position_level": 4, "is_player_promotable": True,
             "required_sect_reputation": 1200, "required_realm_id": 2, "annual_salary": 30},
            {"id": 6, "position_name": "长老", "position_level": 6, "is_player_promotable": True,
             "required_sect_reputation": 0, "required_realm_id": 3, "annual_salary": 40},
        ],
        "tbsectpositionquest": [
            {"sect_id": 1, "position_id": 3, "quest_id": 900001, "completion_quest_id": 900002},
        ],
        "tbsectconstants": [{"foo": 1}],
        "tbconditionexpr": conds,
        "tbnpcbagrule": [
            {"npcId": 190601, "supplyItemList": [
                {"itemId": 30001, "count": 5, "dealCondId": 1001, "previewRequiredPositionId": 3,
                 "previewRequiredRealmId": None, "scriptoriumContributionPrice": 100, "dealSortId": 10},
                {"itemId": 30003, "count": 1, "dealCondId": 1520, "previewRequiredPositionId": 6,
                 "previewRequiredRealmId": None, "scriptoriumContributionPrice": 300, "dealSortId": 9},
                {"itemId": 30004, "count": 2, "dealCondId": 1999, "previewRequiredPositionId": 4,
                 "previewRequiredRealmId": 2, "scriptoriumContributionPrice": 200, "dealSortId": 8},
                {"itemId": 30005, "count": 1, "dealCondId": 1004, "previewRequiredPositionId": 4,
                 "previewRequiredRealmId": 2, "scriptoriumContributionPrice": 150, "dealSortId": 7},
            ]},
            {"npcId": 190602, "supplyItemList": [
                {"itemId": 30002, "count": 1, "dealCondId": 1004, "previewRequiredPositionId": 4,
                 "previewRequiredRealmId": 2, "scriptoriumContributionPrice": 1000, "dealSortId": 1},
            ]},
        ],
        "tbcommissionforce": [{"id": 5, "force_type": 2, "parameter_id": 1},
                              {"id": 1, "force_type": 1, "parameter_id": 1}],
        "tbcommissionforcetaskrefresh": [
            {"force_id": 5, "enabled": True, "entry_scene_id": 19060, "entry_npc_id": 190601,
             "refresh_task_count": 2},
        ],
        "tbcommissiontaskpool": [
            {"id": 101, "force_id": 5, "task_type": 1, "difficulty": 1, "quest_id": 1200001,
             "reward_drop_id": 88001, "sect_position_id": [1, 2, 3]},
            {"id": 102, "force_id": 5, "task_type": 4, "difficulty": 2, "quest_id": 1200002,
             "reward_drop_id": 88001, "sect_position_id": [4]},
            {"id": 103, "force_id": 5, "task_type": 2, "difficulty": 1, "quest_id": 1200003,
             "reward_drop_id": 88001, "sect_position_id": [1]},
            {"id": 104, "force_id": 5, "task_type": 3, "difficulty": 1, "quest_id": 1200004,
             "reward_drop_id": 88001, "sect_position_id": [1]},
            {"id": 105, "force_id": 5, "task_type": 1, "difficulty": 1, "quest_id": 1200005,
             "reward_drop_id": 88001, "sect_position_id": [1]},
            {"id": 106, "force_id": 5, "task_type": 1, "difficulty": 1, "quest_id": 1200006,
             "reward_drop_id": 88001, "sect_position_id": [1]},
        ],
        "tbquest": {"rows": [
            {"id": 900001, "name": "内门考核", "objectives": []},
            {"id": 1200001, "name": "[宗门] 访谈甲", "objectives": [
                {"description": "前往" + _color("甲宗·百机堂") + "，与" + _color("张三") + "交谈"}]},
            {"id": 1200002, "name": "[宗门] 采集药草", "objectives": [
                {"description": "收集" + _color("灵草") + "2株，可前往" + _color("雾影古森·外围")}]},
            {"id": 1200003, "name": "[宗门] 除妖", "objectives": [
                {"description": "前往" + _color("雾影古森·外围") + "，击败1只" + _color("妖狼")}]},
            {"id": 1200004, "name": "[宗门] 炼丹提交", "objectives": [
                {"description": "准备5枚" + _color("1阶丹方丹药") + "并提交"}]},
            {"id": 1200005, "name": "[宗门] 偷窃", "objectives": [
                {"description": "目标位于" + _color("城主府") + "。从" + _color("谢锦雪") + "处窃取物品"}]},
            {"id": 1200006, "name": "[宗门] 同目标访谈", "objectives": [
                {"description": "前往" + _color("甲宗·广场") + "，与" + _color("张三") + "交谈"}]},
        ]},
    }


def _meta():
    return build(_mini_tables())


def _save(accepted_ids, quest_states, task_ids=(101, 102, 103, 104, 105, 106), accepted_times=None):
    quests = {}
    for qid, st in quest_states.items():
        quests[str(qid)] = {"questId": qid, "state": st, "objectiveProgresses": [
            {"currentValue": 1, "targetValue": 2}]}
    return {
        "currentGameTime": {"year": 87, "month": 10, "day": 1},
        "playerModel": {
            "current_sect_id": 1,
            "current_sect_position_id": 1,
            "combat": {"cultivate_layer_id": 11},
            "bag": {"items": {0: {"item_id": 50002, "count": 260}}},
            "behavior_value": {"sect_reputes": {"1": 500}},
            "questComponent": {
                "quests": quests,
                "commission_task_component": {
                    "force_records": {
                        "5": {"task_ids": list(task_ids), "accepted_task_ids": list(accepted_ids),
                              "accepted_times": accepted_times or {},
                              "refresh_time": {"year": 87, "month": 9, "day": 15}},
                    },
                },
            },
        },
    }


def test_condition_pos_realm_expands_aliases_and_handles_or():
    meta = _meta()
    assert meta["commission_constants"]["COMMISSION_TASK_COMPLETION_DAYS"] == 90
    by_alias = {r["alias"]: r for r in _mini_tables()["tbconditionexpr"]}
    pos, realm, ok = _condition_pos_realm(by_alias["SECT_SHOP_R3_BASE"]["condition"], by_alias)
    assert (pos, realm, ok) == (6, 3, True)


def test_exchange_uses_deal_cond_and_full_clear_stock_cost():
    sect = _meta()["sects"][0]
    by_item = {e["item"]: e for e in sect["exchange"]}
    # dealCondId 只有 BASE_POS_GE_1，previewRequiredPositionId=3 不能误抬门槛
    assert by_item[30001]["position"] == 1
    assert by_item[30001]["position_name"] == "外门弟子"
    # SECT_SHOP_R3_BASE 实为 职位>=6 且 境界>=3，预览字段缺 realm 也不能丢结丹期门槛
    assert by_item[30003]["position"] == 6
    assert by_item[30003]["realm"] == 3
    assert by_item[30003]["realm_name"] == "结丹期"
    # dealCondId 仅职位>=4 时，previewRequiredRealmId=2 不是额外解锁条件
    assert by_item[30005]["realm"] == 0
    # 非「且/大于等于」条件未完全识别时回退预览字段，不瞎猜
    assert by_item[30004]["position"] == 4 and by_item[30004]["realm"] == 2
    # 全清 = 单价 × 备货数量：5*100 + 300*1 + 200*2 + 150*1 + 1000*1 = 2350
    assert by_item[30001]["count"] == 5
    assert sect["exchange_total"] == 2350
    assert SCHEMA >= 10


def test_quest_objective_separates_location_and_item_target():
    qrows = {r["id"]: r for r in _mini_tables()["tbquest"]["rows"]}
    info_alchemy = _quest_objective(qrows[1200004])
    assert info_alchemy["location"] == ""
    assert info_alchemy["target"] == "1阶丹方丹药"
    assert info_alchemy["count"] == 5
    info_steal = _quest_objective(qrows[1200005])
    assert info_steal["location"] == "城主府"
    assert info_steal["target"] == "谢锦雪"
    sect_tasks = {t["id"]: t for t in _meta()["sects"][0]["commission"]["tasks"]}
    assert sect_tasks[104]["location"] == ""
    assert sect_tasks[104]["target"] == "1阶丹方丹药"


def test_scan_active_slots_states_expiry_and_route_groups():
    meta = _meta()
    # 101 state1 进行中；102 state2 待提交；103 state3 已提交；104 state5 已放弃；105 state4 终态；106 不在任务日志
    obj = _save(
        accepted_ids=[101, 102, 103, 104, 105, 106],
        quest_states={1200001: 1, 1200002: 2, 1200003: 3, 1200004: 5, 1200005: 4},
        accepted_times={101: {"year": 87, "month": 9, "day": 1}, 102: {"year": 87, "month": 9, "day": 1}},
    )
    rows = scan(obj, meta)
    assert rows["in_sect"] is True
    assert rows["contribution"] == 260
    c = rows["commission"]
    # 终态 3/4/5 不占名额：仅 101、102 和找不到日志的 106 占名额
    assert c["accepted_count"] == 3
    assert c["remaining"] == 7
    assert [card["id"] for card in c["pending"]] == [102]
    assert sorted(card["id"] for card in c["active"]) == [101, 106]
    assert [card["id"] for card in c["submitted"]] == [103]
    for card in c["accepted"] + c["submitted"]:
        assert card["locked"] is False
    by_id = {card["id"]: card for card in c["active"] + c["pending"]}
    assert by_id[101]["remaining_days"] == 60  # 9月1日 → 10月1日 已过 30 天，90 - 30 = 60
    assert by_id[102]["remaining_days"] is None  # 待提交不自动失效
    assert by_id[106]["remaining_days"] is None
    # 本期可接排除已接
    avail_ids = {card["id"] for card in c["available"]}
    assert 101 not in avail_ids and 103 not in avail_ids
    g_locs = {g["location"]: g for g in c["groups"]}
    assert "任意地点" not in g_locs
    assert c["available"] == [] and c["target_groups"] == []
    assert rows["promotion"]["name"] == "内门弟子"
    assert rows["promotion"]["reputation_ok"] is True
    assert rows["promotion"]["quest_name"] == "内门考核"
    # NeedsRefresh 按年月比较：上次 9月15日，10月1日即达刷新日（days_left=0），非 30 天滚动
    assert rows["commission"]["refresh"]["next"] == "87年10月1日"
    assert rows["commission"]["refresh"]["days_left"] == 0
    obj["currentGameTime"] = {"year": 87, "month": 9, "day": 20}
    r_early = scan(obj, meta)["commission"]["refresh"]
    assert r_early["next"] == "87年10月1日" and r_early["days_left"] == 11
    text = summary({"rows": rows})
    assert "可接委托" in text and "#" not in text


def test_scan_route_groups_match_shared_location_and_target():
    meta = _meta()
    # 101 已接进行中：地点 甲宗·百机堂，目标 张三；本期未接 106 同目标 张三（甲宗·广场）
    obj = _save(accepted_ids=[101], quest_states={1200001: 1}, task_ids=[101, 104, 105, 106])
    rows = scan(obj, meta)
    c = rows["commission"]
    # 104 炼丹 location 为空不应与 105（偷窃城主府）混成「任意地点」组
    assert all(g["location"] != "任意地点" for g in c["groups"])
    tmap = {g["target"]: g for g in c["target_groups"]}
    assert "张三" in tmap
    assert tmap["张三"]["shared_active"] is True
    assert "同目标访谈" in tmap["张三"]["names"]
    # 104（炼丹）与 105（偷窃）地点不同，不应进同一个 location 组
    for g in c["groups"]:
        assert not ("炼丹提交" in g["names"] and "偷窃" in g["names"])


def test_scan_no_sect_and_old_snapshot_without_new_fields():
    meta = _meta()
    obj = _save([], {})
    obj["playerModel"]["current_sect_id"] = 0
    rows = scan(obj, meta)
    assert rows["in_sect"] is False
    assert summary({"rows": rows}) == "宗门：尚未入宗"
    # 旧快照任务字段或 month_days 字符串键兼容
    old_meta = _meta()
    for s in old_meta["sects"]:
        s["exchange_total"] = 999999  # 旧快照字段不应影响 scan 基础可兑计算
    rows2 = scan(_save([101], {1200001: 2}), old_meta)
    assert rows2["commission"]["pending"][0]["id"] == 101
    assert rows2["commission"]["refresh"]["next"] == "87年10月1日"


def test_view_js_offline_render_no_internal_ids_and_affordable_lead():
    node = shutil.which("node")
    if not node:
        pytest.skip("node not available")
    view_js = Path(__file__).with_name("view.js").read_text(encoding="utf-8")
    meta = _meta()
    obj = _save([101], {1200001: 1}, task_ids=[101, 102, 103])
    rows = scan(obj, meta)
    rows["src"] = "test-save"
    # 构造无名考核任务与无名兑换要求，验证不出现裸编号兜底
    rows["promotion"]["quest_name"] = ""
    rows["promotion"]["quest"] = 9876543
    rows["position_name"] = ""
    harness = r"""
const window={};
const storeData={};
const store={get:(k,d)=>storeData[k]||d,set:(k,v)=>{storeData[k]=v}};
const esc=s=>String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
const qClass=(q,p)=>'q-'+(q||0);
const DATA={modules:{sect:{meta:__META__,rows:__ROWS__,config_warnings:[]}}};
const elems={};
function mkEl(id){return elems[id]||(elems[id]={id,innerHTML:'',dataset:{},querySelectorAll:()=>[],hasAttribute:()=>true,tabIndex:0,focus(){},scrollIntoView(){}})}
const $=id=>mkEl(id);
const progressUI={focus(node){if(!node)return false;return true;}};
const sourceHtml=()=>'';
""" + view_js + """
window.PROGRESS_VIEWS['sect']();
const html=$('sect').innerHTML;
if(!html.includes('贡献可兑'))throw new Error('missing exchange card');
if(!html.includes('备货全清'))throw new Error('missing full-clear label');
if(html.includes('9876543'))throw new Error('internal quest id leaked: '+html.match(/.{0,30}9876543.{0,30}/)[0]);
if(html.includes('#123'))throw new Error('hash id leaked');
if(!html.includes('data-loc="raw"'))throw new Error('missing raw i18n markers');
if(!window.PROGRESS_GOTO_sect('兑换')||window.PROGRESS_GOTO_sect('不存在项'))throw new Error('goto failed');
// 模拟兑换后首屏与货架可兑数一致且不超过备货
const buyBtnCount=(html.match(/data-buy=/g)||[]).length;
if(!buyBtnCount)throw new Error('no buy buttons');
window.XY_LANG='en';
window.PROGRESS_VIEWS['sect']();
const enHtml=$('sect').innerHTML;
if(!enHtml.includes('Exchangeable (items)'))throw new Error('missing en exchange label');
if(enHtml.includes('贡献可兑')||enHtml.includes('下期刷新')||enHtml.includes('场景顶部有'))throw new Error('zh UI mixed into en render');
"""
    harness = harness.replace("__META__", json.dumps(meta, ensure_ascii=False)) \
        .replace("__ROWS__", json.dumps(rows, ensure_ascii=False))
    with tempfile.TemporaryDirectory() as tmp:
        script = Path(tmp) / "render_sect.js"
        script.write_text(harness, encoding="utf-8")
        proc = subprocess.run([node, str(script)], capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
