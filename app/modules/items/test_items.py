# -*- coding: utf-8 -*-
"""items 模块离线单测：纯内存构造配置与存档，不读游戏目录或玩家存档。"""
import json
import os
import re
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path

import pytest

from app.modules.items import SCHEMA, TABLES
from app.modules.items.build import (
    _constant_values,
    _gift_pool_meta,
    _rule_meta,
    build_items,
)
from app.modules.items.scan import (
    _active_steal_overrides,
    _bag_records,
    _calc_demand_cost_raw,
    _demand_unit_cost,
    _eval_quest_cond,
    _gift_bucket,
    _player_luck_pct,
    bag_items,
    enrich,
    scan_items,
    steal_verdict,
)


MONTH_DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]


def _l10n(zh):
    return {"zh-Hans": zh}


def minimal_tables():
    return {
        "tbitemtype": [
            {"id": 1, "typeName": _l10n("丹药"), "hideInBag": False},
            {"id": 4, "typeName": _l10n("材料"), "hideInBag": False},
            {"id": 7, "typeName": _l10n("虚拟物品"), "hideInBag": True},
            {"id": 5, "typeName": _l10n("禁用类型"), "hideInBag": False},
        ],
        "tbsteal": [
            {"id": 11, "rate_base": 0.456, "steal_bonus_rate": 0.15,
             "steal_count": 2, "trigger_kill": True,
             "intimacy_delta_self": -5, "alignment_delta_success": -10},
        ],
        "tbitem": [
            {"id": 101, "itemName": _l10n("回春丹"), "itemType": 1, "quality": 2,
             "canGift": True, "steal_id": 11, "canDemand": True, "intimacy_deduction": 100,
             "required_cultivation": 1, "cultivateRealm": 1,
             "itemDesc": _l10n("<color=#ffc600>回复</color>气血")},
            {"id": 102, "itemName": None, "itemType": 4, "quality": 99, "canDemand": False,
             "cultivateRealm": 3},
            {"id": 103, "itemName": _l10n("隐藏物品"), "itemType": 7},
            {"id": 105, "itemName": _l10n("索要点"), "itemType": 1, "canDemand": True,
             "intimacy_deduction": 50, "required_cultivation": 21, "cultivateRealm": 1},
        ],
        "tbnpcbagrule": [{"npcId": 9, "demandTemplateId": "T1",
                          "supplyItemList": [{"itemId": 101}]}],
        "tbnpcitemdemandholdtemplate": [
            {"id": "T1", "demandItemList": [{"itemId": 105, "count": 1}]},
        ],
        "tbnpcintimacy": [{"intimacyName": _l10n("陌生"), "intimacyRequirement": 0}],
        "tbnpcbasecfg": [
            {"id": 9, "npcName": _l10n("测试道人"), "propLayerId": 21, "can_steal": True},
            {"id": -1, "npcName": None, "propLayerId": 0, "can_steal": False},
        ],
        "tbcultivaterealm": [
            {"id": 1, "realm_name": _l10n("炼气")},
            {"id": 2, "realm_name": None},
        ],
        "tbcultivatephase": [
            {"id": 1, "realm": 1, "phase_name": "炼气初期"},
            {"id": 2, "realm": 2, "phase_name": "筑基初期"},
        ],
        "tbcultivatelayer": [
            {"id": 1, "layer": 1, "phase": 1},
            {"id": 21, "layer": 1, "phase": 2},
            {"id": 22, "layer": 2, "phase": 2},
        ],
        "tbgametimemonth": [{"id": i + 1, "dayCnt": d} for i, d in enumerate(MONTH_DAYS)],
        "tbspace": [{"id": 1, "spaceName": None}, {"id": 2, "spaceName": _l10n("青竹峰")}],
        "tbconstants": [
            {"AINPC_CHAT_REWARD_CYCLE_DAYS": 30,
             "AINPC_CHAT_REWARD_CYCLE_TOTAL_COUNT": 30,
             "AINPC_CHAT_REWARD_PER_NPC_MAX_COUNT": 10,
             "AINPC_CHAT_REWARD_LIANQI_DROP_ID": 1001,
             "AINPC_CHAT_REWARD_ZHUJI_DROP_ID": 1002,
             "AINPC_CHAT_REWARD_JIEDAN_DROP_ID": 1003,
             "AINPC_CHAT_REWARD_YUANYING_DROP_ID": 1004,
             "STEAL_EXCLUDED_ITEM_TYPES": [4, 7, 23],
             "STEAL_REALM_SUB_LEVEL_LIMIT": 12,
             "STEAL_REALM_LAYER_RATE": 0.01,
             "STEAL_REALM_LAYER_RATE_GAP5": 0.02,
             "STEAL_REALM_LAYER_RATE_GAP10": 0.03,
             "STEAL_LUCK_ATTRIBUTE_ID": 5, "STEAL_LUCK_RATE": 0.25, "STEAL_LUCK_MAX": 25,
             "SPIRIT_STONE_ITEM_ID": 50000,
             "INITIAL_MAX_INTIMACY": 500,
             "NPC_DIALOGUE_ITEM_DEMAND_INTERACT_ACTION_ID": 17,
             "NPC_DIALOGUE_STEAL_INTERACT_ACTION_ID": 15},
        ],
        "tbconstants.dragonascent": [{"DRAGON_KEY": 777}],
        "tbrewarddrop": [
            {"id": 1001, "variants": [{"dropList": [{"itemId": 101}], "rewardDropList": [{"rewardDropId": 2001}]}]},
            {"id": 2001, "variants": [{"dropList": [{"itemId": 105}, {"itemId": 101}]}]},
            {"id": 1002, "variants": [{"dropList": [{"itemId": 102}]}]},
            {"id": 1003, "variants": [{"dropList": [{"itemId": 105}]}]},
            {"id": 1004, "variants": [{"dropList": [{"itemId": 103}]}]},
        ],
        "tbnpcinteractaffinitycostrule": [
            {"type": 1, "realmId": 1, "efficiencyMultiplier": 100, "roundingStep": 1},
            {"type": 1, "realmId": 2, "efficiencyMultiplier": 70, "roundingStep": 5},
            {"type": 2, "realmId": 1, "efficiencyMultiplier": 999, "roundingStep": 1},
        ],
        "tbinteractaction": [
            {"id": 15, "useLimit": 1, "resetCycleType": 2, "resetCycleValue": 1},
            {"id": 17, "useLimit": 2, "resetCycleType": 2, "resetCycleValue": 1},
        ],
        "tbtalentpathnode": [{"id": 405}, {"id": 406}, {"id": 408}],
        "tbexploreleveloutgameeffect": [
            {"effectDomain": 17, "sourceType": 4, "sourceId": 405,
             "effectExprs": [{"func": ["call", {"arguments": [
                 ["string", {"value": "索要好感消耗降低"}], ["int", {"value": 25}]
             ]}]}]},
            # sourceType 非天赋节点，不应计入
            {"effectDomain": 17, "sourceType": 9, "sourceId": 406,
             "effectExprs": [{"func": ["call", {"arguments": [
                 ["string", {"value": "索要好感消耗降低"}], ["int", {"value": 40}]
             ]}]}]},
            {"effectDomain": 17, "sourceType": 4, "sourceId": 408,
             "effectExprs": [{"func": ["call", {"target": ["index", {
                 "target": ["variable", {"name": "NPC交互"}],
                 "index": ["string", {"value": "偷窃成功率加成"}]}],
                 "arguments": [["int", {"value": 25}]]}]}]},
            # NPC天赋域(domain 26)同名键不属于玩家 domain 17 天赋加成，不应计入
            {"effectDomain": 26, "sourceType": 7, "sourceId": 0,
             "effectExprs": [{"func": ["call", {"target": ["index", {
                 "target": ["variable", {"name": "NPC交互"}],
                 "index": ["string", {"value": "偷窃成功率加成"}]}],
                 "arguments": [["int", {"value": 35}]]}]}]},
            {"id": 5005001, "effectDomain": 17, "sourceType": 5, "sourceId": 5001,
             "unlockValue": 1, "priority": 100,
             "effectExprs": [{"func": ["call", {"target": ["index", {
                 "target": ["variable", {"name": "NPC交互"}],
                 "index": ["string", {"value": "偷窃成功率覆盖"}]}],
                 "arguments": [["int", {"value": 9}],
                                ["list", {"elements": [["int", {"value": 101}]]}],
                                ["int", {"value": 40}], ["int", {"value": 40}],
                                ["int", {"value": 0}]]}]}]},
        ],
        "tbconditionexpr": [
            {"id": 5001, "condition": {
                "func": ["variable", {"name": "或"}],
                "args": [
                    ["call", {"target": ["index", {
                        "target": ["variable", {"name": "条件"}],
                        "index": ["string", {"value": "任务持有"}]}],
                        "arguments": [["int", {"value": 11121}]]}],
                    ["call", {"target": ["index", {
                        "target": ["variable", {"name": "条件"}],
                        "index": ["string", {"value": "任务持有"}]}],
                        "arguments": [["int", {"value": 11119}]]}],
                ],
            }},
        ],
    }


def test_schema_and_tables_registered():
    assert SCHEMA >= 32
    for name in ("tbconstants", "tbrewarddrop", "tbnpcinteractaffinitycostrule",
                 "tbinteractaction", "tbcultivatelayer", "tbcultivatephase",
                 "tbgametimemonth", "tbexploreleveloutgameeffect", "tbconditionexpr"):
        assert name in TABLES
    # 常量分片只声明主表，共享层保留 tbconstants.* 原名后由模块内部合并
    assert not any(k.startswith("tbconstants.") for k in TABLES)


def test_constant_shards_and_gift_pool_meta():
    tables = minimal_tables()
    main_keys = {"K%d" % i: i for i in range(485)}
    main_row = dict(tables["tbconstants"][0])
    main_row.update(main_keys)
    tables["tbconstants"] = [main_row]
    merged = _constant_values(tables)
    assert len(merged) >= 486 and merged["DRAGON_KEY"] == 777
    assert all(merged["K%d" % i] == i for i in range(485))

    gift = _gift_pool_meta(tables)
    # 嵌套掉落展开并去重
    assert gift["gift_pools"] == {"1": [101, 105], "2": [102], "3": [105], "4": [103]}
    assert gift["gift_bucket_limits"] == []


def test_gift_bucket_limits_derived_from_realm_phases():
    tables = minimal_tables()
    # minimal 没有 tbcultivaterealm.phases 时 limits 为空；补上境界 phases 后派生 [20,30,40]
    tables["tbcultivaterealm"] = [
        {"id": 2, "phases": [21]}, {"id": 3, "phases": [31]}, {"id": 4, "phases": [41]},
    ]
    assert _gift_pool_meta(tables)["gift_bucket_limits"] == [20, 30, 40]
    assert [_gift_bucket(layer, [20, 30, 40]) for layer in (None, 1, 20, 21, 30, 31, 40, 41, 51)] == [
        "1", "1", "1", "2", "2", "3", "3", "4", "4"]


def test_rule_meta_from_config():
    meta = _rule_meta(minimal_tables(), _constant_values(minimal_tables()))
    assert meta["steal_excluded_types"] == [4, 7, 23]
    assert meta["steal_sub_level_limit"] == 12
    assert meta["steal_layer_rates"] == {"normal": 0.01, "gap5": 0.02, "gap10": 0.03}
    assert meta["layers"]["21"]["realm"] == 2 and meta["layers"]["21"]["name"] == "筑基初期·第1层"
    # type=2 规则不计入索要；step=5 向上取整
    assert meta["demand_rules"] == {"1": {"mult": 100, "step": 1}, "2": {"mult": 70, "step": 5}}
    assert meta["demand_discounts"] == {"405": 25}
    assert meta["steal_luck"] == {"attr_id": 5, "rate": 0.25, "max": 25}
    assert meta["steal_talent_bonuses"] == {"408": 25}
    assert len(meta["steal_overrides"]) == 1
    ov = meta["steal_overrides"][0]
    assert (ov["npc_id"], ov["item_ids"], ov["base_rate"], ov["qte_bonus"]) == (9, [101], 40, 40)
    assert ov["condition"] == {"op": "or", "items": [
        {"op": "quest", "id": 11121}, {"op": "quest", "id": 11119}]}
    assert meta["demand_action"] == {"id": 17, "limit": 2, "cycle_type": 2, "cycle_value": 1}
    assert meta["steal_action"] == {"id": 15, "limit": 1, "cycle_type": 2, "cycle_value": 1}
    assert meta["month_days"] == MONTH_DAYS


def test_build_items_fallbacks_and_steal_fields():
    built = build_items(minimal_tables())
    item = built["items"]["101"]
    assert item["desc"] == "回复气血" and "<" not in item["desc"]
    assert item["steal"] == {"rate": 46, "rate_raw": 0.456, "bonus_rate": 15,
                             "count": 2, "kill": True, "intimacy": -5, "alignment": -10}
    assert item["req_layer"] == 1 and item["realm_id"] == 1 and item["hide_in_bag"] is False
    assert built["items"]["102"]["name"] == "未识别物品"
    assert built["items"]["103"]["hide_in_bag"] is True
    # 规则 5：名称缺失不拼内部编号；公共 build_realms/build_spaces 的数字兜底在本模块内清除
    assert built["npcs"]["-1"]["name"] == "未识别角色"
    assert built["realms"]["2"] == "未知境界"
    assert built["spaces"]["1"]["name"] == "未知地点"
    assert "1" not in str(built["spaces"]["1"]["name"])
    assert all("地点 " not in p for p in built["spaces"]["1"]["path"])


def test_bag_records_preserve_count_zero_and_pair_list():
    assert _bag_records({"items": [{"item_id": 5, "count": 0}]})[0]["count"] == 0
    assert bag_items({"items": [[5, 3], [6, 2]]}) == [[5, 3], [6, 2]]
    recs = _bag_records({"items": {"9": {"itemId": 7, "num": 4, "is_equipped": True}}})
    assert recs == [{"iid": 7, "count": 4, "purpose": None, "equipped": True}]


def steal_rules():
    layers = {}
    for lid in range(1, 60):
        realm = 1 if lid <= 20 else (2 if lid <= 35 else 3)
        layers[str(lid)] = {"realm": realm, "name": "层"}
    return {
        "steal_excluded_types": [4, 7, 23],
        "steal_sub_level_limit": 12,
        "steal_layer_rates": {"normal": 0.01, "gap5": 0.02, "gap10": 0.03},
        "layers": layers,
    }


def test_steal_verdict_rates_and_fatal():
    item = {"id": 1, "type_id": 1, "realm_id": 1,
            "steal": {"rate": 50, "kill": True, "count": 1}}
    stock = {"1": 2}
    # 同层/高打低无层差惩罚，保留致命信息在 item.steal.kill
    ok = steal_verdict(1, item, player_layer=20, npc_layer=18, steal_stock=stock, rules=steal_rules())
    assert ok == {"ok": True, "label": "可偷", "rate": 50, "base_rate": 50,
                  "qte_bonus": 0, "override": False}
    assert item["steal"]["kill"] is True
    # 同一大境界内：低 3 层 50%-3%=47%，低 6 层走 GAP5 得 38%，低 13 层走 GAP10 得 50%-39%=11%
    same_realm = {str(i): {"realm": 1} for i in range(1, 50)}
    rate_rules = {**steal_rules(), "layers": same_realm, "steal_sub_level_limit": 20}
    v3 = steal_verdict(1, item, player_layer=20, npc_layer=23, steal_stock=stock, rules=rate_rules)
    assert v3["ok"] and v3["rate"] == 47
    v6 = steal_verdict(1, item, player_layer=20, npc_layer=26, steal_stock=stock, rules=rate_rules)
    assert v6["rate"] == 38
    v13 = steal_verdict(1, item, player_layer=20, npc_layer=33, steal_stock=stock,
                        rules={**rate_rules, "steal_sub_level_limit": 20})
    assert v13["rate"] == 11


def test_steal_verdict_blocks_and_clamps():
    rules = steal_rules()
    item = {"id": 1, "type_id": 1, "realm_id": 1, "steal": {"rate": 50}}
    base_kw = dict(player_layer=20, npc_layer=20, npc_can_steal=True, steal_stock={"1": 1}, rules=rules)
    assert steal_verdict(1, item, **base_kw)["ok"]
    assert not steal_verdict(1, item, **{**base_kw, "gone": True})["ok"]
    assert not steal_verdict(1, item, **{**base_kw, "npc_can_steal": False})["ok"]
    assert not steal_verdict(1, item, **{**base_kw, "steal_stock": {"1": 0}})["ok"]
    assert steal_verdict(1, item, **{**base_kw, "steal_stock": {}})["label"] == "无可偷存量"
    assert not steal_verdict(1, item, **{**base_kw, "steal_rem": 0})["ok"]
    assert steal_verdict(1, {**item, "type_id": 4}, **base_kw)["label"] == "物品不可偷"
    assert steal_verdict(1, item, **{**base_kw, "npc_layer": 40})["label"] == "目标境界过高，无法偷窃"
    # 同大境界内层差超 STEAL_REALM_SUB_LEVEL_LIMIT(12) 判境界限制：
    many_layers = {str(i): {"realm": 1} for i in range(1, 40)}
    assert steal_verdict(1, item, **{**base_kw, "npc_layer": 14, "player_layer": 1,
                                     "rules": {**rules, "layers": many_layers}})["label"] == "目标境界过高，无法偷窃"
    # 物品自身境界高于玩家
    assert steal_verdict(1, {**item, "realm_id": 2}, **base_kw)["label"] == "此物品境界远超于你，无法偷取"
    # 低层惩罚下限截断到 0%
    low = steal_verdict(1, {**item, "steal": {"rate": 5}}, player_layer=1, npc_layer=14,
                        steal_stock={"1": 1}, rules=rules)
    assert low["rate"] == 0 and not low["ok"]  # 层 14 低于 1 层 13 层触发目标境界限制
    # 纯速率下界（无 realm 限制时）
    clamped = steal_verdict(1, {**item, "steal": {"rate": 5}}, player_layer=1, npc_layer=14,
                            steal_stock={"1": 1}, rules={**rules, "steal_sub_level_limit": 100})
    assert clamped["rate"] == 0 and clamped["ok"]


def _base_scan_meta():
    rules = _rule_meta(minimal_tables(), _constant_values(minimal_tables()))
    meta = {
        "items": build_items(minimal_tables())["items"],
        "npcs": {"9": {"name": "测试道人", "realm": "筑基", "layer_id": 21,
                       "can_steal": True, "demand": [105], "supply": []}},
        "spaces": {}, "realms": {"1": "炼气"},
        "gift_pools": {"1": [101], "2": [102, 105], "3": [], "4": []},
        "gift_bucket_limits": [20, 30, 40], "gift_cycle_days": 30,
        "gift_total_count": 30, "gift_per_npc_count": 10,
    }
    meta.update(rules)
    return meta


def _npc_rec(bag_items_list, **kw):
    rec = {"npcCfgId": 9, "intimacy": 200, "max_intimacy": 500,
           "cultivation_state": {"cultivate_layer_id": 21},
           "bag": {"items": bag_items_list}}
    rec.update(kw)
    return rec


def test_scan_empty_and_malformed():
    assert scan_items({}, {}) == []
    assert scan_items(None, None) == []
    assert scan_items({"npcs": {"u": "bad", "u2": None}}, {}) == []
    # 空背包但缺字段不崩；非正 item id 过滤，enrich 不崩
    assert scan_items({"npcs": {"u": _npc_rec([{"item_id": 0, "count": 3}, "bad"])}}, {}) == []
    m = {"rows": [], "catalog": []}
    out = enrich(m, _base_scan_meta())
    # 无 NPC 持有记录时，来源目录仍可搜索，持有者列表保持为空。
    assert not any(row["npc_listed"] for row in out["catalog"])
    assert out["gift_total_left"] is None


def test_gift_pool_lower_bucket_and_merchant_exclusion():
    meta = _base_scan_meta()
    # 玩家炼气 20 层（桶 1），NPC 筑基 21 层（桶 2）-> 取较低桶 1（池仅 101）
    obj = {
        "playerModel": {"combat": {"cultivate_layer_id": 20}, "intimacy": 1},
        "npcs": {"u1": _npc_rec([
            {"item_id": 101, "count": 1, "purpose": 3},
            {"item_id": 102, "count": 1, "purpose": 3},
            {"item_id": 105, "count": 1, "purpose": 2},  # 货架在售 -> merchant goods（仅 105 非池1项）
        ], intimacy=50)},
    }
    row = scan_items(obj, meta)[0]
    assert 101 in row["gift"] and 102 not in row["gift"]
    # 同一物品同时在架（purpose=2）与私藏（purpose=3）时视为货架货，不可赠
    obj["npcs"]["u1"]["bag"]["items"].append({"item_id": 101, "count": 1, "purpose": 2})
    assert scan_items(obj, meta)[0]["gift"] == []
    # 好感 <= 0 不进入聊天赠礼候选（CollectHeldCandidates）
    obj["npcs"]["u1"]["bag"]["items"].pop()
    obj["npcs"]["u1"]["intimacy"] = 0
    assert scan_items(obj, meta)[0]["gift"] == []


def test_gift_remaining_global_per_npc_cycle_and_missing():
    meta = _base_scan_meta()
    # month 1 day 1 -> total_days 0，当前周期 0 // 30 = 0
    base_player = {"combat": {"cultivate_layer_id": 20},
                   "ainpcChatReward": {"cycleIndex": 0, "totalUsedCount": 28,
                                       "perNpcUsedCounts": {"9": 3}}}

    def run(player):
        return scan_items({"currentGameTime": {"year": 1, "month": 1, "day": 1},
                           "playerModel": player,
                           "npcs": {"u1": _npc_rec([{"item_id": 101, "count": 1, "purpose": 3}])}},
                          meta)[0]

    r = run(base_player)
    # IsGrantPermitted 同时卡全局 30 与单 NPC 10：全局剩 2 < 单 NPC 剩 7
    assert (r["gift_left"], r["gift_npc_left"], r["gift_total_left"]) == (2, 7, 2)
    # 单 NPC 用完但全局还有
    p2 = {**base_player, "ainpcChatReward": {"cycleIndex": 0, "totalUsedCount": 5, "perNpcUsedCounts": {"9": 10}}}
    assert run(p2)["gift_left"] == 0 and run(p2)["gift_total_left"] == 25
    # 跨周期未刷新存档：EnsureCurrentCycle 重置计数 -> 恢复满额
    p3 = {**base_player, "ainpcChatReward": {"cycleIndex": 9, "totalUsedCount": 30, "perNpcUsedCounts": {"9": 10}}}
    assert run(p3)["gift_left"] == 10 and run(p3)["gift_total_left"] == 30
    # 缺数据源留白：不补默认 10 次
    assert run({"combat": {"cultivate_layer_id": 20}})["gift_left"] is None
    assert run({"combat": {"cultivate_layer_id": 20}})["gift_used"] is None
    assert run({"ainpcChatReward": {"cycleIndex": 0, "totalUsedCount": 1}})["gift_left"] is None


def test_demand_deterministic_conditions_and_discount():
    meta = _base_scan_meta()
    # 玩家层 21（realm 2，mult 70, step 5）：item 105 base 50 -> 50*70=3500/100=35 向上取整 35
    item105 = meta["items"]["105"]
    cost, raw = _demand_unit_cost(item105, meta, 21, set(), {}, "105")
    assert raw == 35 and cost == 35
    # 已学天赋 405 折扣 25% -> round(35*0.75)=round(26.25)=26
    meta_learned = _demand_unit_cost(item105, meta, 21, {405}, {}, "105")[0]
    assert meta_learned == 26
    # ISIL Calculate 非整除向上取整：base 7 mult 38 -> 266/100=2.66 -> 3
    assert _calc_demand_cost_raw(7, 38, 1) == 3
    assert _calc_demand_cost_raw(0, 100, 1) == 0 and _calc_demand_cost_raw(10, 0, 1) == 0

    # NPC 层 21，玩家层 21：背包 purpose=3 持 2 个，好感足够 -> can=True（必得）
    bag = [{"item_id": 105, "count": 2, "purpose": 3}]
    row = scan_items({"currentGameTime": {"year": 1, "month": 2, "day": 1},
                      "playerModel": {"combat": {"cultivate_layer_id": 21}},
                      "npcs": {"u1": _npc_rec(bag, intimacy=100)}}, meta)[0]
    assert row["demand_info"]["105"] == {"cost": 35, "can": True, "why": ""}
    assert row["demand_stock"] == {"105": 2}

    # purpose!=3（普通货架库存）不计入可索要库存 -> 缺货
    row_p2 = scan_items({"playerModel": {"combat": {"cultivate_layer_id": 21}},
                         "npcs": {"u1": _npc_rec([{"item_id": 105, "count": 2, "purpose": 2}])}}, meta)[0]
    assert row_p2["demand_info"]["105"]["why"] == "缺货"
    assert row_p2["demand_info"]["105"]["can"] is False

    # 玩家境界不足（玩家层 1 < req_layer 21）
    row_low = scan_items({"playerModel": {"combat": {"cultivate_layer_id": 1}},
                          "npcs": {"u1": _npc_rec(bag)}}, meta)[0]
    assert row_low["demand_info"]["105"]["why"] == "境界不足"
    # 好感不足
    row_int = scan_items({"playerModel": {"combat": {"cultivate_layer_id": 21}},
                          "npcs": {"u1": _npc_rec(bag, intimacy=10)}}, meta)[0]
    assert row_int["demand_info"]["105"]["why"] == "好感不足"
    # 超过好感上限
    row_cap = scan_items({"playerModel": {"combat": {"cultivate_layer_id": 21}},
                          "npcs": {"u1": _npc_rec(bag, intimacy=100, max_intimacy=20)}}, meta)[0]
    assert row_cap["demand_info"]["105"]["why"] == "好感超限"

    # 本月索要次数用完（abs_month = (1-1)*12 + (2-1) = 1）
    runtime = {"action_usage_records": {"17": {"cycle_key": 1, "used_count": 2}}}
    row_used = scan_items({"currentGameTime": {"year": 1, "month": 2, "day": 1},
                           "playerModel": {"combat": {"cultivate_layer_id": 21}},
                           "npcs": {"u1": _npc_rec(bag, intimacy=100, npc_interaction_runtime=runtime)}}, meta)[0]
    assert row_used["demand_rem"] == 0 and row_used["demand_info"]["105"]["why"] == "次数用完"
    # 上月记录不占用本月次数
    runtime_old = {"action_usage_records": {"17": {"cycle_key": 0, "used_count": 2}}}
    row_prev = scan_items({"currentGameTime": {"year": 1, "month": 2, "day": 1},
                           "playerModel": {"combat": {"cultivate_layer_id": 21}},
                           "npcs": {"u1": _npc_rec(bag, intimacy=100, npc_interaction_runtime=runtime_old)}}, meta)[0]
    assert row_prev["demand_rem"] == 2


def test_enrich_unknown_item_and_no_internal_id():
    meta = _base_scan_meta()
    obj = {"npcs": {"u1": _npc_rec([{"item_id": 999999, "count": 1}])}}
    rows = scan_items(obj, meta)
    module = enrich({"rows": rows}, meta)
    unknown = next(c for c in module["catalog"] if c["id"] == 999999)
    assert unknown["name"] == "未识别物品" and unknown["steal"] is None
    assert "999999" not in unknown["name"]
    # 规则 5：面向玩家的行文本字段不拼 #编号
    for r in module["rows"]:
        assert "#" not in r["who"] and "#" not in r["location"]


def test_steal_verdict_luck_talent_layer_and_qte():
    rules = {**steal_rules(), "layers": {str(i): {"realm": 1} for i in range(1, 60)}}
    stock = {"1": 2}
    item = {"id": 1, "type_id": 1, "realm_id": 1,
            "steal": {"rate": 50, "rate_raw": 0.5, "bonus_rate": 20}}
    # 基础 50% + 层差 -3% + 幸运 +4% = 51%（0.51 截断 0~1）再 + 天赋 15% = 66%
    v = steal_verdict(1, item, player_layer=20, npc_layer=23, steal_stock=stock, rules=rules,
                      luck_pct=4, talent_pct=15)
    assert v["ok"] and v["rate"] == 66 and v["qte_bonus"] == 20 and v["override"] is False
    # QTE 黄条加成 20% 不直接加进行内计算命中率（仍是 66%）
    assert v["rate"] != 86

    # ISIL 顺序边界：base+层差+幸运 先截断到 0，再加天赋 25% -> 25%（不是直接对总和截断）
    low_item = {"id": 1, "type_id": 1, "realm_id": 1,
                "steal": {"rate": 5, "rate_raw": 0.05, "bonus_rate": 15}}
    low_rules = {**rules, "steal_sub_level_limit": 100}
    low = steal_verdict(1, low_item, player_layer=1, npc_layer=14, steal_stock={"1": 1},
                        rules=low_rules, luck_pct=0, talent_pct=25)
    assert low["ok"] and low["rate"] == 25

    # 上限截断 100%
    hi = steal_verdict(1, {"id": 1, "type_id": 1, "realm_id": 1,
                           "steal": {"rate": 90, "rate_raw": 0.9}},
                       player_layer=20, npc_layer=20, steal_stock=stock, rules=rules,
                       luck_pct=20, talent_pct=30)
    assert hi["rate"] == 100

    # 缺幸运数据（None）不编造加成，退化为不计幸运；缺字段也不崩
    miss = steal_verdict(1, item, player_layer=20, npc_layer=23, steal_stock=stock,
                         rules=rules, luck_pct=None, talent_pct=0)
    assert miss["rate"] == 47
    bare = steal_verdict(1, {"steal": None}, luck_pct="bad", talent_pct="bad")
    assert bare["ok"] is False and isinstance(bare["rate"], int)


def test_steal_verdict_overrides_replace_all_bonuses():
    rules = steal_rules()
    item = {"id": 1, "type_id": 1, "realm_id": 1,
            "steal": {"rate": 80, "rate_raw": 0.8, "bonus_rate": 10}}
    ovs = [{"npc_id": 9, "item_ids": [1], "base_rate": 40, "qte_bonus": 40}]
    v = steal_verdict(1, item, player_layer=1, npc_layer=30, steal_stock={"1": 1},
                      rules={**rules, "steal_sub_level_limit": 100}, luck_pct=20,
                      talent_pct=25, overrides=ovs, npc_id=9)
    assert v["override"] is True and v["rate"] == 40 and v["base_rate"] == 40
    assert v["qte_bonus"] == 40
    # 物品不在覆盖列表或非目标 NPC 时不命中覆盖
    other_item = steal_verdict(2, {"steal": {"rate": 50, "rate_raw": 0.5}}, player_layer=20,
                               npc_layer=20, overrides=ovs, npc_id=9)
    assert other_item["override"] is False and other_item["rate"] == 50
    other_npc = steal_verdict(1, item, player_layer=20, npc_layer=20, overrides=ovs, npc_id=10)
    assert other_npc["override"] is False


def test_player_luck_pct_sources_rounding_and_missing():
    meta = {"steal_luck": {"attr_id": 5, "rate": 0.25, "max": 25}}
    player = {"combat": {"base_attrs": {"5": 4.0}, "growth_attrs": {5: 2.0},
                         "permanent_attrs": {"5": [[5, "s", "g", 5, 2.0, 1, "x"]]}}}
    assert _player_luck_pct(player, meta) == 2
    # 0.25*10 = 2.5 四舍五入到 3；封顶 STEAL_LUCK_MAX=25
    assert _player_luck_pct({"combat": {"base_attrs": {5: 10}}}, meta) == 3
    assert _player_luck_pct({"combat": {"base_attrs": {"5": 500}}}, meta) == 25
    # 存档有幸运属性但数值为 0 / 负 -> 幸运加成 0（已计，字段齐全）
    assert _player_luck_pct({"combat": {"base_attrs": {"5": 0.0}}}, meta) == 0
    assert _player_luck_pct({"combat": {"base_attrs": {"5": -5}}}, meta) == 0
    # 完全缺幸运字段或配置常量 -> None（不计，并在公式说明中写明）
    assert _player_luck_pct({"combat": {"base_attrs": {"1": 100}}}, meta) is None
    assert _player_luck_pct({"combat": {}}, meta) is None
    assert _player_luck_pct({}, meta) is None
    assert _player_luck_pct(player, {}) is None
    assert _player_luck_pct(player, {"steal_luck": {"attr_id": 5, "rate": 0, "max": 25}}) is None


def test_quest_held_condition_and_active_overrides():
    cond = {"op": "or", "items": [{"op": "quest", "id": 11119}, {"op": "quest", "id": 11120}]}
    assert _eval_quest_cond(cond, {11120: 1}) is True
    assert _eval_quest_cond(cond, {11119: 2}) is True
    assert _eval_quest_cond(cond, {11120: 6}) is True
    # state=3 为已完成，非 QuestHeld（1/2/6）
    assert _eval_quest_cond(cond, {11119: 3, 11120: 3}) is False
    assert _eval_quest_cond(cond, {}) is False
    # 任务存档缺失返回 None，不当作“未持有”误触发反向条件
    assert _eval_quest_cond(cond, None) is None
    not_cond = {"op": "not", "item": {"op": "quest", "id": 11119}}
    assert _eval_quest_cond(not_cond, None) is None
    and_cond = {"op": "and", "items": [{"op": "quest", "id": 11119},
                                        {"op": "quest", "id": 11120}]}
    assert _eval_quest_cond(and_cond, {11119: 1}) is False

    meta = _base_scan_meta()
    assert _active_steal_overrides(meta, 9, {11119: 1}) != []
    assert _active_steal_overrides(meta, 999, {11119: 1}) == []
    assert _active_steal_overrides(meta, 9, {11119: 3}) == []
    assert _active_steal_overrides(meta, 9, None) == []


def test_scan_rows_carry_static_steal_modifiers():
    meta = _base_scan_meta()
    bag = [{"item_id": 101, "count": 2, "purpose": 3}]
    obj = {
        "playerModel": {
            "combat": {"cultivate_layer_id": 20, "base_attrs": {"5": 8}},
            "talent_path": {"talent_path_learned_nodes": [408, 405, 999]},
            "questComponent": {"quests": {"11119": {"questId": 11119, "state": 6}}},
        },
        "npcs": {"a": _npc_rec(bag)},
    }
    row = scan_items(obj, meta)[0]
    # 幸运 8 * 0.25 = 2%，天赋节点 408 +25%（405 是索要折扣不计入偷窃）
    assert row["steal_luck_pct"] == 2 and row["steal_talent_pct"] == 25
    assert len(row["steal_overrides"]) == 1 and row["steal_overrides"][0]["base_rate"] == 40

    # 缺任务存档 / 任务已完成 / 缺幸运字段时的容错
    obj["playerModel"].pop("questComponent")
    obj["playerModel"]["combat"].pop("base_attrs")
    row2 = scan_items(obj, meta)[0]
    assert row2["steal_overrides"] == [] and row2["steal_luck_pct"] is None
    assert scan_items({}, {}) == []


class _NonRawCjkChecker(HTMLParser):
    """模拟 localize 的跳过口径：data-loc=raw 元素自身及子树的文本和属性不检查。"""
    VOID = {"input", "br", "meta", "link", "img", "hr", "col", "wbr"}
    CJK = re.compile(r"[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]")

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.hits = []

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        parent_raw = self.stack[-1][1] if self.stack else False
        raw = parent_raw or d.get("data-loc") == "raw"
        if not raw:
            for name in ("title", "placeholder", "aria-label"):
                val = d.get(name)
                if val and self.CJK.search(val):
                    self.hits.append(("attr", tag, name, val[:120]))
        if tag not in self.VOID:
            self.stack.append((tag, raw))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                return

    def handle_data(self, data):
        if data and self.stack and not self.stack[-1][1] and self.CJK.search(data):
            self.hits.append(("text", data.strip()[:120]))


def test_view_en_localize_clean_and_js_rate_matches_python():
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node 不可用")

    meta = _base_scan_meta()
    meta["items"]["101"]["tags"] = ["战斗内/外可用", "仅限战斗", "稀有", "可炼 回春丹", "灵气 12"]
    bag = [{"item_id": 101, "count": 2, "purpose": 3}]
    players = {
        "u_override": {
            "combat": {"cultivate_layer_id": 20, "base_attrs": {"5": 10}},
            "talent_path": {"talent_path_learned_nodes": [408]},
            "questComponent": {"quests": {"11119": {"questId": 11119, "state": 1}}},
        },
        "u_static": {
            "combat": {"cultivate_layer_id": 20, "base_attrs": {"5": 10}},
            "talent_path": {"talent_path_learned_nodes": [408]},
            "questComponent": {"quests": {"11119": {"questId": 11119, "state": 3}}},
        },
        "u_missing": {"combat": {"cultivate_layer_id": 20}},
    }
    npcs = {uid: _npc_rec(bag, npc_interaction_runtime={}) for uid in players}
    obj = {"playerModel": players["u_static"], "npcs": npcs}
    rows = scan_items(obj, meta)
    by_uid = {r["uid"]: r for r in rows}
    for uid, pm in players.items():
        obj_one = {"playerModel": pm, "npcs": {uid: _npc_rec(bag)}}
        r = scan_items(obj_one, meta)[0]
        by_uid[uid].update({k: r[k] for k in ("steal_luck_pct", "steal_talent_pct", "steal_overrides")})
    module = enrich({"rows": rows, "catalog": []}, meta)
    module["catalog"] = sorted(
        [dict(v, id=int(k)) for k, v in meta["items"].items()], key=lambda x: x["id"])

    view_path = Path(__file__).with_name("view.js")
    js = r"""
const fs=require('fs');
const vm=require('vm');
const code=fs.readFileSync(process.argv[1],'utf8');
const m=JSON.parse(process.env.ITEMS_TEST_DATA);
const els={},docListeners={};
function mkEl(id){
 if(els[id])return els[id];
 const e={id,innerHTML:'',textContent:'',value:'',style:{},dataset:{},open:false,
  tagName:(id==='iq'||id==='inpc')?'INPUT':'SELECT',_listeners:{},
  classList:{toggle:()=>{},add:()=>{},remove:()=>{},contains:()=>false},
  addEventListener:(ev,fn)=>{e._listeners[ev]=fn},querySelector:()=>null,closest:()=>null};
 els[id]=e;return e;
}
const ctx={
 console,window:null,XY_LANG:'en',LANG:'en',
 store:{get:(k,d)=>d,set:()=>{}},
 DATA:{modules:{items:m},character:{},enabled:['items']},
 document:{addEventListener:(t,f)=>{docListeners[t]=f},querySelectorAll:()=>[]},
 qClass:()=> '',qName:q=>(['凡品','高品','珍品','绝品','仙品','圣品'][q]||String(q)),
 esc:s=>String(s??'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'),
 hi:(s)=>String(s??''),uniq:a=>[...new Set(a)],sourceHtml:()=>'',
 registerSearch:()=>{},entities:{button:(k,n,t)=>'<button type="button">'+ctx.esc(t)+'</button>'},
 progressUI:{reveal:()=>{}},$:mkEl,
};
ctx.window=ctx;
vm.createContext(ctx);
vm.runInContext(code,ctx);
ctx.window.PROGRESS_VIEWS.items();
const htmls=[els.items.innerHTML,els.ieffect.innerHTML,els.ilist.innerHTML];
function fakeNode(cls,data,inner){
 return {open:true,classList:{contains:c=>cls.split(' ').indexOf(c)>=0},dataset:data,
  closest:s=>s==='#items'?{}:null,querySelector:s=>inner[s]||null};
}
const firstItem=String((m.catalog[0]||{}).id||'101');
const ownersBox={dataset:{},innerHTML:''};
docListeners.toggle({target:fakeNode('item-group',{item:firstItem},{'.owners':ownersBox})});
// 再为每个 u_* NPC 单独验证 itemVerdict 行内结果（NPC 卡内嵌展开视图）
const perNpcHtml={};
els['iview-npc']._listeners.click();
htmls.push(els.ilist.innerHTML);
for(const row of m.rows){
 const npcBox={dataset:{},innerHTML:''};
 docListeners.toggle({target:fakeNode('item-group npc-card',{uid:row.uid},{'.slots':npcBox})});
 htmls.push(npcBox.innerHTML);
 const oneBox={dataset:{},innerHTML:''};
 docListeners.toggle({target:fakeNode('npc owner',{uid:row.uid,item:'101'},{'.slots':oneBox})});
 htmls.push(oneBox.innerHTML);
 const mRate=/<div class="npc-items"[^>]*>[\s\S]*?class="ni-c steal ok"[^>]*>(\d+)%/.exec(oneBox.innerHTML);
 perNpcHtml[row.uid]=mRate?Number(mRate[1]):null;
}
process.stdout.write(JSON.stringify({htmls:htmls,perNpcRate:perNpcHtml,ownersHtml:ownersBox.innerHTML}));
"""
    proc = subprocess.run([node_bin, "-e", js, str(view_path)],
                          env=dict(os.environ,
                                   ITEMS_TEST_DATA=json.dumps(module, ensure_ascii=False)),
                          capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert proc.returncode == 0, proc.stderr
    out = json.loads(proc.stdout)

    all_hits = []
    for html in out["htmls"] + [out["ownersHtml"]]:
        c = _NonRawCjkChecker()
        c.feed(html)
        c.close()
        all_hits.extend(c.hits)
    assert all_hits == [], all_hits[:10]
    joined = "\n".join(out["htmls"] + [out["ownersHtml"]])
    for expected in ("Alive status", "All (including no longer alive)", "No longer alive only",
                     "Relationship", "All relationships", "Rare", "Usable in/out of combat",
                     "Combat only", "Calculated hit rate"):
        assert expected in joined, expected

    # JS itemVerdict 计算结果与 Python ISIL 口径一致
    item101 = next(c for c in module["catalog"] if str(c["id"]) == "101")
    for uid in players:
        row = next(r for r in module["rows"] if r["uid"] == uid)
        py_v = steal_verdict(101, item101, player_layer=row["player_layer"],
                             npc_layer=row["npc_layer"], steal_stock=row["steal_stock"],
                             rules=module["rules"], steal_rem=row["steal_rem"],
                             luck_pct=row["steal_luck_pct"],
                             talent_pct=row["steal_talent_pct"],
                             overrides=row["steal_overrides"], npc_id=row["cfg"])
        assert py_v["ok"] is True
        assert out["perNpcRate"][uid] == py_v["rate"]


def test_search_includes_unheld_and_inventory_follows_save():
    from importlib import import_module
    mod = import_module("app.modules.items.scan")
    state = mod.prepare(None)
    meta = {"items": {"91": {"name": "任务材料", "sources": ["采集"], "uses": [{"id": 21}]}}}
    obj = {"playerModel": {"bag": {"items": [
        [1, {"item_id": 91, "count": 2}], [2, {"item_id": 91, "count": 3}],
        [3, {"item_id": 91, "count": 1, "is_equipped": True}]]}}}
    obj["playerModel"]["questComponent"] = {"quests": {"21": {"state": 3}}}
    mod.scan(obj, meta, state)
    item, = mod.enrich({"rows": []}, meta, state)["catalog"]
    assert item["owned"] == 5 and item["npc_listed"] is False
    assert item["sources"] == ["采集"] and item["uses"][0]["done"]
    mod.scan({}, meta, state)
    assert mod.enrich({"rows": []}, meta, state)["catalog"][0]["owned"] is None


def test_sources_separate_recipe_and_story_selection():
    from importlib import import_module
    source = import_module("app.modules.items.build")._source_index
    items = {k: {} for k in ("1", "2", "3")}
    source(items, {"tbpillrecipe": [{"item_id": 1, "name": "丹方"}],
                   "tbquest": [{"id": 7, "name": "择主"}],
                   "tbsignatureartifact": [
                       {"id": 2, "story_selectable": True, "obtain_quest_id": 8, "selection_quest_id": 7},
                       {"id": 3, "story_selectable": False, "obtain_quest_id": 9, "selection_quest_id": 7}]})
    assert "丹方" in items["1"]["sources"][0]
    assert "择主" in items["2"]["sources"][0]
    assert not items["3"]["sources"]
