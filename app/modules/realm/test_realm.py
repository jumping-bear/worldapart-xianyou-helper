# -*- coding: utf-8 -*-
"""境界修为模块离线单测：版本锁上限、突破材料全量消耗、妖兽刷新口径、来源与页面渲染。"""
import copy
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

from app.modules.realm import SCHEMA, TABLES
from app.modules.realm.build import build
from app.modules.realm.scan import _bag_counts, _find_next_layer, enrich, scan, summary


def _txt(zh):
    return {"zh-Hans": zh, "zh-Hant": zh, "en-US": zh}


def _mini_tables():
    """三层境界 1→2→3（含后续新增境界 3），阶段 11/12/13 均在境界 1。"""
    realms = [
        {"id": 1, "realm_name": _txt("炼气期"), "phases": [11, 12, 13], "next_realm": 2,
         "breakthrough_material": [{"type": 9001, "value": 2}, {"type": 9002, "value": 1}],
         "optional_material_limit": 2, "base_breakthrough_rate": 0.4, "cost_days": [100],
         "optional_material_pool": [
             {"item_id": 9003, "success_rate_bonus": 0.1, "attr_bonuses": [{"type": 4, "value": 5}]},
             {"item_id": 9004, "success_rate_bonus": 0.2, "attr_bonuses": []},
         ]},
        {"id": 2, "realm_name": _txt("筑基期"), "phases": [21], "next_realm": 3,
         "breakthrough_material": [{"type": 9010, "value": 1}],
         "optional_material_limit": 1, "base_breakthrough_rate": 0.3, "cost_days": [200],
         "optional_material_pool": [{"item_id": 9011, "success_rate_bonus": 0.15}]},
        {"id": 3, "realm_name": _txt("化神期"), "phases": [31], "next_realm": 0,
         "breakthrough_material": [], "optional_material_limit": 0,
         "base_breakthrough_rate": 0, "cost_days": [0], "optional_material_pool": []},
    ]
    phases = [
        {"id": 11, "phase_name": _txt("炼气初期"), "realm": 1, "layers": [101, 102], "cost_days": 12,
         "breakthrough_material": [{"type": 9101, "value": 1}]},
        # 阶段 12 含 5 件不同材料：CheckMaterials/ConsumeMaterials 要求全部满足并逐项扣除
        {"id": 12, "phase_name": _txt("炼气中期"), "realm": 1, "layers": [103], "cost_days": 20,
         "breakthrough_material": [{"type": 9200 + i, "value": 1} for i in range(5)]},
        {"id": 13, "phase_name": _txt("炼气后期"), "realm": 1, "layers": [104], "cost_days": 0,
         "breakthrough_material": []},
        {"id": 21, "phase_name": _txt("筑基初期"), "realm": 2, "layers": [201], "cost_days": 30,
         "breakthrough_material": [{"type": 9011, "value": 1}]},
        {"id": 31, "phase_name": _txt("化神期"), "realm": 3, "layers": [301], "cost_days": 0,
         "breakthrough_material": []},
    ]
    layers = [
        # 层 102 vreq=3（当前版本 3 可达），下一层 103 vreq=4 → 在 102 处触发版本上限锁
        {"id": 101, "phase": 11, "layer": 1, "version_required": 1, "next_level_exp": 100,
         "attrs": [{"type": 4, "value": 10}, {"type": 999, "value": 120}, {"type": 77, "value": 5}]},
        {"id": 102, "phase": 11, "layer": 2, "version_required": 3, "next_level_exp": 200,
         "attrs": [{"type": 4, "value": 20}, {"type": 999, "value": 130}, {"type": 77, "value": 9}]},
        {"id": 103, "phase": 12, "layer": 3, "version_required": 4, "next_level_exp": 300,
         "attrs": [{"type": 4, "value": 30}, {"type": 999, "value": 150}]},
        {"id": 104, "phase": 13, "layer": 4, "version_required": 4, "next_level_exp": 350,
         "attrs": [{"type": 4, "value": 40}, {"type": 999, "value": 160}]},
        {"id": 201, "phase": 21, "layer": 1, "version_required": 4, "next_level_exp": 400,
         "attrs": [{"type": 4, "value": 50}, {"type": 999, "value": 200}]},
        {"id": 301, "phase": 31, "layer": 1, "version_required": 4, "next_level_exp": 0,
         "attrs": [{"type": 4, "value": 80}, {"type": 999, "value": 300}]},
    ]
    all_ids = [9001, 9002, 9003, 9004, 9010, 9011] + [9200 + i for i in range(5)] + [9101]
    items = [{"id": iid, "itemName": _txt("材料%d" % iid), "itemType": 94, "quality": 3,
              "price": 10, "cultivateRealm": 1, "itemDesc": _txt("描述文本")} for iid in all_ids]
    # 引用到但 itemType 为丹药/炼器材料（非 94/97/98）也须进入图鉴
    next(i for i in items if i["id"] == 9200)["itemType"] = 18

    drops = [
        {"id": 7001, "variants": [{"dropList": [{"itemId": 9001}, {"itemId": 9003}]}]},
        {"id": 7002, "variants": [{"dropList": [{"itemId": 9101}, {"itemId": 9004}]}]},
        {"id": 7003, "variants": [{"dropList": [{"itemId": 9010}]}]},  # 只掉非当前阶段材料
        {"id": 7005, "variants": [{"dropList": [{"itemId": 9101}]}]},
    ]
    teams = [
        {"id": 501, "name": "普通队", "isRare": False, "refresh_weight": 80, "drop": 7001, "monsters": [601]},
        {"id": 502, "name": "稀有队", "isRare": True, "refresh_weight": 20, "drop": 7002, "monsters": [601]},
        {"id": 503, "name": "无关稀有队", "isRare": True, "refresh_weight": 20, "drop": 7003, "monsters": [601]},
        {"id": 505, "name": "青脉队", "isRare": False, "refresh_weight": 50, "drop": 7005, "monsters": [601]},
    ]
    spaces = [
        {"id": 1010, "spaceName": _txt("冰湖"), "scene_monsters": [501, 502]},
        {"id": 1020, "spaceName": _txt("雪山"), "scene_monsters": [502]},
        {"id": 1030, "spaceName": _txt("远郊"), "scene_monsters": [505]},
    ]
    return {
        "tbcultivaterealm": realms, "tbcultivatephase": phases, "tbcultivatelayer": layers,
        "tbitem": items, "tbitemtype": [{"id": 94, "typeName": _txt("阶段突破灵物")}],
        "tbattribute": [{"id": 4, "name": _txt("攻击"), "format": 1},
                        {"id": 77, "name": _txt("新属性"), "format": 1}],
        "tbsourceroute": [], "tbmappoi": [], "tbpillrecipe": [], "tbrewarddrop": drops,
        "tbauctionvenue": [], "tbauctionitempool": [], "tbtournamentreward": [],
        "tbworldbossrewardtier": [], "tbworldbossdungeon": [], "tbsceneexploration": [],
        "tbnpcbagrule": [], "tbnpcbasecfg": [], "tbsteal": [],
        "tbmonster": [{"id": 601, "name": _txt("青狼")}],
        "tbmonsterteam": teams, "tbrandomeventending": [], "tbquest": {"rows": []},
        "tbquesttype": [], "tbgameactionflow": [], "tbspecialbattle": [],
        "tbconstants": [{"WILD_MONSTER_REFRESH_DAYS": 30}],
        "tbconstants.version": [{"CURRENT_GAME_REALM_VERSION": 3}],
        "tbspace": spaces,
    }


def _save_at(layer_id, exp=None, spaces=None, bag_items=None):
    return {
        "currentGameTime": {"year": 2, "month": 1, "day": 10},
        "playerModel": {
            "playerName": "测试",
            "combat": {"cultivate_layer_id": layer_id,
                       "cultivate_exp": 999 if exp is None else exp, "cultivate_reserve_exp": 5},
            "bag": {"items": bag_items or {}},
        },
        "npcs": {},
        "spaces": spaces or {},
    }


def _space_rec(space_id, team_id, cd=(2, 2, 5)):
    rec = {"spaceId": space_id, "interactState": {"monster": {"monster_team_id": team_id}}}
    if cd is not None:
        rec["interactState"]["monster_born_cd_until"] = {
            "year": cd[0], "month": cd[1], "day": cd[2]}
    return rec


def test_build_derives_constants_vreq_places_and_used_qty():
    built = build(_mini_tables())
    assert built["current_major_version"] == 3 and built["wild_monster_refresh_days"] == 30
    assert built["layers"]["102"]["vreq"] == 3
    assert built["phases"]["11"]["days"] == 12 and built["phases"]["12"]["days"] == 20
    # 非默认四个属性也进入层快照（配置新增属性自动派生）
    assert built["layers"]["102"]["attrs"]["77"] == 9
    # _used_by 带实际 qty，不再固定 ×1
    u = built["materials"]["9001"]["used"]
    assert u and u[0]["qty"] == 2
    # 被突破引用但 itemType=18（丹药）的 9200 也进入图鉴
    assert "9200" in built["materials"] and built["materials"]["9200"]["type"] == 18
    # 候选刷新概率：冰湖 [501(w80), 502(w20)] → 501=80%, 502=20%；雪山仅 502 → 100%
    places_502 = {p["space"]: p["chance"] for p in built["monster_teams"]["502"]["places"]}
    assert places_502[1010] == 20.0 and places_502[1020] == 100.0
    places_501 = {p["space"]: p["chance"] for p in built["monster_teams"]["501"]["places"]}
    assert places_501[1010] == 80.0
    # 常量缺失时回退游戏默认 1 与 30
    t2 = _mini_tables()
    t2.pop("tbconstants.version")
    assert build(t2)["current_major_version"] == 1
    # 只声明 tbconstants 主表名，不硬编码分片名，避免分片缺失报「缺少配置表」
    assert "tbconstants" in TABLES and "tbconstants.version" not in TABLES
    assert SCHEMA >= 16


def test_version_lock_cap_and_find_next_layer_parity():
    meta = build(_mini_tables())
    # 层 102 → 下一层 103（同阶段，vreq=4 > 当前版本 3）→ 版本上限 cap
    st = scan(_save_at(102), meta)
    assert st["next"]["kind"] == "cap" and st["next"]["version_locked"] is True
    assert st["next"]["materials"] == [] and st["phase_preview"] is None
    assert st["preview"] and st["preview"]["locked"] is True
    mod = enrich({"rows": st}, meta)
    assert "已达当前版本境界上限" in summary(mod)

    # 层 101 → 下一层 102 vreq=3 未锁 → 正常 layer
    st101 = scan(_save_at(101), meta)
    assert st101["next"]["kind"] == "layer" and "2 层" in st101["next"]["label"]

    # 旧快照兼容：无 vreq / current_major_version 时不误判版本锁
    old_meta = copy.deepcopy(meta)
    old_meta.pop("current_major_version")
    for row in old_meta["layers"].values():
        row.pop("vreq", None)
    st_old = scan(_save_at(102), old_meta)["next"]
    assert st_old["kind"] == "phase" and not st_old.get("version_locked") and st_old["materials"]

    # 配置开放版本提升为 4 后自动解锁，无需改代码
    meta_v4 = dict(meta, current_major_version=4)
    st_v4 = scan(_save_at(102), meta_v4)
    assert st_v4["next"]["kind"] == "phase" and len(st_v4["next"]["materials"]) == 1
    # 层 104 在版本 4 下 next 跨界到下一境界 201 → realm 突破
    assert scan(_save_at(104), meta_v4)["next"]["kind"] == "realm"

    # FindNextLayer 顺序：同阶段下一层 → 同境界下一阶段首层 → next_realm 首层
    assert _find_next_layer(meta, 101) == 102
    assert _find_next_layer(meta, 103) == 104
    assert _find_next_layer(meta, 104) == 201
    assert _find_next_layer(meta, 301) == 0


def test_phase_materials_all_required_and_empty_mat_phase():
    t = _mini_tables()
    for row in t["tbcultivatelayer"]:
        row["version_required"] = min(row["version_required"], 3)
    # 玩家站在层 103（阶段 12 唯一层，末层）→ 下一阶段 13 首层 104（vreq 3 可达）→ 阶段突破
    meta = build(t)
    st = scan(_save_at(103, exp=200, bag_items={str(9200): 1}), meta)
    assert st["next"]["kind"] == "phase"
    assert len(st["next"]["materials"]) == 5
    assert st["missing"] == 4  # 5 件缺 4，不能当成只需 1 件
    assert st["next"]["days"] == 20
    assert "20 天" in st["next"]["note"]
    # 缺名材料兜底：owned 只按 item_id 统计
    assert st["next"]["materials"][0]["owned"] == 1

    # 阶段材料为空数组时仍走阶段突破（材料检查通过），不吞掉目标
    t["tbcultivatephase"][1]["breakthrough_material"] = []
    st_empty = scan(_save_at(103), build(t))
    assert st_empty["next"]["kind"] == "phase" and st_empty["next"]["materials"] == []


def _free_mat_effect_row(row_id, node_id, qi, domain=19, source_type=4, unlock=1,
                         method="阶段突破免材料"):
    return {
        "id": row_id, "sourceType": source_type, "sourceId": node_id,
        "unlockValue": unlock, "effectDomain": domain,
        "effectName": _txt("魔修免材料%d" % row_id),
        "effectExprs": [{
            "func": ["call", {
                "target": ["index", {
                    "target": ["variable", {"name": "魔修"}],
                    "index": ["string", {"value": method}],
                }],
                "arguments": [["int", {"value": qi}]],
            }],
            "args": [],
        }],
    }


def _phase_break_obj(layer_id=103, learned=None, qi=0, with_demonic=True, with_talent=True):
    obj = _save_at(layer_id, exp=200)
    if with_talent and learned is not None:
        obj["playerModel"]["talent_path"] = {"talent_path_learned_nodes": list(learned)}
    if with_demonic:
        obj["playerModel"]["demonic_cultivator"] = {"current_demonic_qi": qi}
    return obj


def test_demonic_phase_material_free_rules_and_boundaries():
    t = _mini_tables()
    for row in t["tbcultivatelayer"]:
        row["version_required"] = min(row["version_required"], 3)
    # 缺 tbexploreleveloutgameeffect 表时安全为空，不错误免材料
    built0 = build(t)
    assert built0["demonic_phase_free"] == []
    assert "tbexploreleveloutgameeffect" in TABLES
    assert not scan(_phase_break_obj(learned=[906], qi=999), built0)["phase_material_free"]

    # 混入非魔修域、非免材料表达式、其它 sourceType，验证只按配置表达式/域派生
    t["tbexploreleveloutgameeffect"] = [
        _free_mat_effect_row(4000906, 906, 100),  # 与正式配置同结构，阈值 100 来自表达式参数
        _free_mat_effect_row(9999991, 906, 10, domain=2),       # 非魔修域 → 忽略
        _free_mat_effect_row(9999992, 906, 10, method="魔气上限增加"),  # 非免材料效果 → 忽略
        _free_mat_effect_row(9999993, 888, 1, source_type=2),  # 非天赋节点来源 → scan 不采用
    ]
    meta = build(t)
    assert len(meta["demonic_phase_free"]) == 2
    by_node = {r["source_id"]: r for r in meta["demonic_phase_free"]}
    assert by_node[906]["qi"] == 100 and by_node[888]["qi"] == 1

    # 非魔修（未学节点）：正常阶段突破，5 件材料全需
    st0 = scan(_phase_break_obj(learned=[905], qi=999), meta)
    assert st0["next"]["kind"] == "phase" and not st0["phase_material_free"]
    assert len(st0["next"]["materials"]) == 5 and st0["missing"] > 0
    # 魔修已学节点但魔气不足（99 < 100）：不免材料
    st_low = scan(_phase_break_obj(learned=[906], qi=99), meta)
    assert not st_low["phase_material_free"] and len(st_low["next"]["materials"]) == 5
    # 魔修已学节点且魔气恰好等于阈值（100）：阶段突破全免，境界突破 preview 材料不受影响
    st_ok = scan(_phase_break_obj(learned=[906], qi=100), meta)
    assert st_ok["phase_material_free"] and st_ok["next"]["material_free"] is True
    assert st_ok["next"]["materials"] == [] and st_ok["missing"] == 0
    assert st_ok["preview"] and st_ok["preview"]["materials"], "境界突破材料不应被魔修免材料清空"
    mod_ok = enrich({"rows": st_ok}, meta)
    assert all(not row["current"] or row["optional"] or row["on_target"] for row in mod_ok["materials"])
    assert all(row["id"] not in (9200 + i for i in range(5)) or not row["on_target"]
               for row in mod_ok["materials"])

    # 缺字段边界：缺 demonic_cultivator / 缺 current_demonic_qi / 缺 talent_path 均不免材料
    for obj in (
        _phase_break_obj(learned=[906], with_demonic=False),
        _phase_break_obj(learned=None, with_talent=False),
    ):
        st_miss = scan(obj, meta)
        assert not st_miss["phase_material_free"] and len(st_miss["next"]["materials"]) == 5
    obj_no_key = _phase_break_obj(learned=[906], qi=0)
    obj_no_key["playerModel"]["demonic_cultivator"] = {}
    assert not scan(obj_no_key, meta)["phase_material_free"]
    # 魔气字段兼容负数/脏值时不崩溃且不满足正阈值
    assert not scan(_phase_break_obj(learned=[906], qi=-5), meta)["phase_material_free"]

    # 动态新增配置行自动生效：新节点阈值 50；与节点 906(100) 同时已学时按 BuildSnapshot 取最小阈值 50
    t2 = copy.deepcopy(t)
    t2["tbexploreleveloutgameeffect"].append(_free_mat_effect_row(4000999, 777, 50))
    meta2 = build(t2)
    assert len(meta2["demonic_phase_free"]) == 3
    assert not scan(_phase_break_obj(learned=[777], qi=49), meta2)["phase_material_free"]
    assert scan(_phase_break_obj(learned=[777], qi=50), meta2)["phase_material_free"]
    both = scan(_phase_break_obj(learned=[906, 777], qi=60), meta2)
    assert both["phase_material_free"] and both["phase_free_qi"] == 50


def test_monster_refresh_filter_dedup_spawned_ids_and_cd():
    meta = build(_mini_tables())
    spaces = {
        "u1": _space_rec(1010, 501, (2, 2, 1)),  # 同 spaceId 两个实例不重复计
        "u1_dup": _space_rec(1010, 501, (2, 2, 1)),
        "u2": _space_rec(1020, 502, (2, 2, 8)),  # 稀有队 502 掉 9101/9004，9004 为本境界辅材 → 相关
        "u3": _space_rec(1030, 503, (2, 2, 2)),  # 无关稀有队 503 只掉 9010（非阶段/辅材）→ 不进 rare_spawns
        "u4": _space_rec(1040, 0, (2, 3, 1)),     # monster_team_id=0 不在场
    }
    # 玩家站在层 101（升层阶段，stage_block=phase_preview 为阶段 11 材料 9101）：
    # stage_ids={9101}，aux_ids={9003,9004}
    st = scan(_save_at(101, spaces=spaces), meta)
    mo = st["monsters"]
    assert mo is not None
    assert [r["team"] for r in mo["spawns"]] == [502]
    assert mo["spawns"][0]["space"] == 1020
    rare_ids = [r["team"] for r in mo["rare_spawns"]]
    assert rare_ids == [502] and 503 not in rare_ids
    # spawned_mat_ids 覆盖普通队伍 501 掉落的 9001/9003，使非阶段材料徽章也不误报「未刷新」
    assert 9001 in mo["spawned_mat_ids"] and 9003 in mo["spawned_mat_ids"]
    # refresh_until 取相关候选点中晚于当前时间（2年1月10日）的最早冷却：2月1日（1010/1020 均属相关池）
    assert mo["refresh_until"] == "2年2月1日"
    assert mo["refresh_days"] == 30 and mo["relevant_total"] == 2
    # 远郊(1030)不在阶段/辅材候选池？505 掉 9101 → 属 stage_teams 候选点，但 u4 非候选点不干扰
    t502 = next(t for t in mo["teams"] if t["id"] == 502)
    assert "冰湖" in t502["places_text"] and "%" in t502["places_text"]
    mod = enrich({"rows": st}, meta)
    assert mod["current_major_version"] == 3 and mo["spawned_mat_ids"]


def test_bag_zero_count_holders_dead_npc_and_auction_latest_batch():
    counts = _bag_counts({"items": {9001: 3, 9002: 0}})
    assert counts == {9001: 3}  # {item_id: count} 简表与 0 件过滤
    counts2 = _bag_counts({"items": [{"item_id": 9001, "count": 0}, {"item_id": 9001, "count": 2}]})
    assert counts2 == {9001: 2}
    counts3 = _bag_counts({"items": [["slot1", {"item_id": 9002, "num": 4}]]})
    assert counts3 == {9002: 4}

    meta = build(_mini_tables())
    obj = _save_at(101, bag_items={})
    obj["npcs"] = {
        "n1": {"npcCfgId": 11, "bag": {"items": [{"item_id": 9001, "count": 2}]}},
        "n2": {"npcCfgId": 12, "worldStatus": 2, "bag": {"items": [{"item_id": 9001, "count": 5}]}},
    }
    obj["playerModel"]["auction_component"] = {
        "generated_reward_items": {
            "a": {"item_id": 9001, "venue_id": 7, "occurrence_time_units": 100, "quantity": 1},
            "b": {"item_id": 9001, "venue_id": 7, "occurrence_time_units": 200, "quantity": 2},
            "c": {"item_id": 9001, "venue_id": 7, "occurrence_time_units": 200, "quantity": 3},
        }
    }
    mod = enrich({"rows": scan(obj, meta)}, meta)
    m9001 = next(r for r in mod["materials"] if r["id"] == 9001)
    assert m9001["owned"] == 0
    assert len(m9001["held"]) == 1  # worldStatus==2 已退隐 NPC 不计入持有者
    assert sorted(a["qty"] for a in m9001["auction"]) == [2, 3]  # 只保留 venue 7 最新 occurrence=200 批次


def test_material_quality_and_unidentified_fallback_fields():
    t = _mini_tables()
    t["tbitem"].append({"id": 88888, "itemName": _txt(""), "itemType": 97, "quality": 5})
    # 突破引用 88888 才会进入图鉴
    t["tbcultivatephase"][0]["breakthrough_material"].append({"type": 88888, "value": 1})
    built = build(t)
    assert built["materials"]["88888"]["name"] == "未识别物品"
    assert built["materials"]["88888"]["quality"] == 5


@pytest.mark.skipif(shutil.which("node") is None, reason="node 不可用")
def test_view_js_offline_render_and_node_check():
    view_path = Path(__file__).with_name("view.js")
    css_path = Path(__file__).with_name("view.css")
    subprocess.run(["node", "--check", str(view_path)], check=True)
    css = css_path.read_text(encoding="utf-8")
    assert "\n.chip.action" not in "\n" + css and "repeat(5," not in css

    meta = build(_mini_tables())
    # 层 102 版本锁；普通队伍 501 在场（掉 9001/9003，不在阶段材料 spawns 内也应正确标妖兽已刷新）
    spaces = {"u1": _space_rec(1010, 501, (2, 2, 1))}
    st = scan(_save_at(102, spaces=spaces), meta)
    m = enrich({"rows": st}, meta)
    m["src"] = "test"
    m["spirit"]["config"]["total"] = 2000
    m["spirit"]["config"]["drag"] = 15
    # 注入拍卖/偷窃/NPC 持有样本，覆盖混合文案的英文渲染
    if m["preview"] and m["preview"]["materials"]:
        pm0 = m["preview"]["materials"][0]
        pm0["auction"] = [{"venue": "天宗拍卖行", "qty": 2}]
        pm0["held"] = [{"cfg": 11, "count": 1, "name": "测试人物"}]
    for row in m["materials"]:
        if row["id"] == 9001:
            row["sources"] = [{"kind": "steal", "label": "可偷窃",
                               "detail": "基础成功率 24%（需 NPC 持有）", "conf": "mechanic"}]
            row["held"] = [{"cfg": 11, "count": 1, "name": "测试人物"}]
            row["auction"] = [{"venue": "天宗拍卖行", "qty": 2}]
    m["materials"].append({
        "id": 777777, "name": "未识别物品", "desc": "", "quality": 3, "type_label": "突破材料",
        "owned": 0, "need": 1, "current": True, "optional": False, "has_source": True,
        "best_conf": "official", "sources": [{"kind": "monster", "label": "青狼队"}],
        "used": [{"kind": "realm", "qty": 2, "label": "炼气期 → 筑基期"}],
        "held": [], "auction": [], "realm": 1, "type": 97,
    })

    harness = r"""
const fs=require('fs');
const viewSrc=fs.readFileSync(process.argv[2],'utf8');
function run(lang,override){
  const els={}, storeMap={};
  global.window={XY_LANG:lang, PROGRESS_VIEWS:{}};
  global.LANG=lang;
  const data=override||JSON.parse(JSON.stringify(payload));
  global.DATA={modules:{realm:data},lang:lang};
  global.QUALITY_NAMES=['凡品','高品','珍品','绝品','仙品','圣品'];
  global.qName=q=>{const v=parseInt(q,10);if(!isFinite(v)||v<0)return '';return QUALITY_NAMES[v]||String(v)};
  global.qClass=(q,prefix)=>{let v=parseInt(q,10);if(!isFinite(v)||v<0)v=0;return (prefix||'q')+Math.min(v,5)};
  global.esc=v=>String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  global.hi=(t)=>global.esc(t);
  global.sourceHtml=()=>'<div class="src"></div>';
  global.store={get:(k,d)=>storeMap[k]||d,set:(k,v)=>{storeMap[k]=v}};
  global.entities={button:()=>''};
  global.registerSearch=()=>{};
  global.progressUI={reveal:()=>true};
  function makeEl(id){return els[id]||(els[id]={id,innerHTML:'',value:'',textContent:'',style:{},dataset:{},classList:{toggle:()=>{}},querySelectorAll:()=>[],onclick:null,oninput:null});}
  global.$=makeEl;
  global.document={querySelectorAll:()=>[],addEventListener:()=>{},getElementById:makeEl};
  eval(viewSrc);
  window.PROGRESS_VIEWS['realm']();
  if(els['realm-q'].oninput)els['realm-q'].oninput.call({value:''});
  return {html:els.realm.innerHTML, mats:els['realm-mats'].innerHTML};
}
const payload=%s;
const freePayload=JSON.parse(JSON.stringify(payload));
freePayload.next=Object.assign({},freePayload.next,{kind:'phase',version_locked:false,label:'炼气中期（阶段突破）',material_free:true,materials:[],days:20});
freePayload.phase_material_free=true;
freePayload.phase_preview=Object.assign({},freePayload.phase_preview,{material_free:true,materials:[]});
console.log(JSON.stringify({zh:run('zh'), en:run('en'), enFree:run('en',freePayload)}));
""" % json.dumps(m, ensure_ascii=False)
    with tempfile.TemporaryDirectory() as tmp:
        script = Path(tmp) / "render_realm.js"
        script.write_text(harness, encoding="utf-8")
        proc = subprocess.run(["node", str(script), str(view_path)], capture_output=True,
                              text=True, encoding="utf-8", timeout=30)
    assert proc.returncode == 0, proc.stderr
    out = json.loads(proc.stdout)
    zh_html, zh_mats = out["zh"]["html"], out["zh"]["mats"]
    # 首屏顺序：突破目标在妖兽摘要之前
    assert zh_html.index("rtarget") < zh_html.index('class="rmon"')
    assert "当前版本上限" in zh_html and "更高境界暂未开放" in zh_html
    assert "后续版本开放 · 提前备料" in zh_html
    # 卡片 9001 来自普通在场队伍 501 → 妖兽已刷新；88888 等未在场怪物掉落材料 → 不误标已刷新
    seg9001 = zh_mats.split('data-id="9001"')[1].split("</summary>")[0]
    assert "妖兽未刷新" not in seg9001
    # 无名材料不泄露内部编号
    seg777 = zh_mats.split('data-id="777777"')[1].split("</summary>")[0]
    assert "777777" not in seg777 and "未识别物品" in seg777
    # 品质名与 qName（ITEM_QUALITY_DICT 同源）一致；qty 用实际配置数量
    assert "绝品" in zh_mats and "境界突破必需 ×2" in zh_mats
    assert 'data-loc="raw"' in zh_mats  # 配置原文描述/名称分节点
    # 英文界面：自写 UI 文案为英文，配置名称保留
    en_html, en_mats = out["en"]["html"], out["en"]["mats"]
    assert "Breakthrough target" in en_html and "Version cap" in en_html and "Monster spawns" in en_html

    # 真实英文非 raw 残留回归：trText 对无 CJK 文本节点直接跳过；凡非 data-loc="raw" 的文本节点
    # 在英文模式下都不应含中文，否则会触发半句替换（如「1 人Owned」「In auction有」）。
    import re
    from html.parser import HTMLParser

    void_tags = {"input", "br", "hr", "img", "meta", "link", "col", "source", "wbr"}

    class NonRawText(HTMLParser):
        def __init__(self):
            super().__init__()
            self.stack = []
            self.texts = []

        def handle_starttag(self, tag, attrs):
            if tag in void_tags:
                return
            parent_raw = self.stack[-1] if self.stack else False
            own_raw = parent_raw or dict(attrs).get("data-loc") == "raw"
            self.stack.append(own_raw)

        def handle_endtag(self, tag):
            if tag not in void_tags and self.stack:
                self.stack.pop()

        def handle_data(self, data):
            if not (self.stack and self.stack[-1]) and data.strip():
                self.texts.append(data.strip())

    en_free_html = out["enFree"]["html"]
    for label, fragment in (("html", en_html), ("mats", en_mats), ("free_html", en_free_html)):
        parser = NonRawText()
        parser.feed(fragment)
        official_exact = {"凡品", "高品", "珍品", "绝品", "仙品", "圣品"}  # 公共 EN 词典精确词条
        bad = [t for t in parser.texts if re.search(r"[\u4e00-\u9fff]", t) and t not in official_exact]
        assert not bad, "%s 非 raw 英文文本节点仍含中文: %r" % (label, bad[:10])

    assert "exp per spot" in en_html and "exp per drag" in en_html
    assert "Select up to" in en_html and "本境界辅材" not in en_html.replace("data-loc", "")
    assert "Success rate 40%" in en_html or "Success rate " in en_html
    assert "In current auction" in en_html
    assert "NPC holding" in en_mats or "NPC holding" in en_html
    assert "Base success rate 24%" in en_mats and "被发现" not in en_mats
    # 纯品质节点交给公共官方英文词条，不包 data-loc="raw"
    assert 'class="rm-quality ' in en_mats
    assert not re.search(r'class="rm-quality [^"]*"[^>]*data-loc="raw"', en_mats)
    assert "Demonic material-free effect active" in en_free_html
