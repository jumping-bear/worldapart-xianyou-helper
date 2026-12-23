# -*- coding: utf-8 -*-
"""items 模块离线单测：纯内存构造配置与存档，不读游戏目录或玩家存档。"""
from app.modules.items import SCHEMA, TABLES
from app.modules.items.build import (
    _constant_values,
    _gift_pool_meta,
    _rule_meta,
    build_items,
)
from app.modules.items.scan import (
    _bag_records,
    _calc_demand_cost_raw,
    _demand_unit_cost,
    _gift_bucket,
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
            {"id": 11, "rate_base": 0.456, "steal_count": 2, "trigger_kill": True,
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
        "tbtalentpathnode": [{"id": 405}, {"id": 406}],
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
        ],
    }


def test_schema_and_tables_registered():
    assert SCHEMA >= 31
    for name in ("tbconstants", "tbrewarddrop", "tbnpcinteractaffinitycostrule",
                 "tbinteractaction", "tbcultivatelayer", "tbcultivatephase",
                 "tbgametimemonth", "tbexploreleveloutgameeffect"):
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
    assert meta["demand_action"] == {"id": 17, "limit": 2, "cycle_type": 2, "cycle_value": 1}
    assert meta["steal_action"] == {"id": 15, "limit": 1, "cycle_type": 2, "cycle_value": 1}
    assert meta["month_days"] == MONTH_DAYS


def test_build_items_fallbacks_and_steal_fields():
    built = build_items(minimal_tables())
    item = built["items"]["101"]
    assert item["desc"] == "回复气血" and "<" not in item["desc"]
    assert item["steal"] == {"rate": 46, "count": 2, "kill": True, "intimacy": -5, "alignment": -10}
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
    assert ok == {"ok": True, "label": "可偷", "rate": 50, "base_rate": 50}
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
    assert out["catalog"] == [] and out["gift_total_left"] is None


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
