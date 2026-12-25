# -*- coding: utf-8 -*-
"""scene_collect 离线单测（不读游戏目录与玩家存档）。"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from app.modules.scene_collect import SCHEMA, summary
from app.modules.scene_collect.build import build
from app.modules.scene_collect.scan import _collect_drop, _pick_variant, _remain_text, _to_total_units, scan

NOW = {"year": 1, "month": 1, "day": 1, "unit": 1}  # total units = 0


def _meta():
    return {
        "spaces": {
            "100": {"name": "河望镇", "region": "河望镇", "group": "河望镇", "group_id": "99",
                    "path_text": "河望镇", "type": 3},
            "10001": {"name": "灵药园", "region": "河望镇", "group": "河望镇", "group_id": "100",
                      "path_text": "河望镇 / 灵药园", "type": 2},
            "10002": {"name": "后山药圃", "region": "河望镇", "group": "河望镇", "group_id": "100",
                      "path_text": "河望镇 / 后山药圃", "type": 2},
            "20001": {"name": "外城灵矿", "region": "临州", "group": "临州", "group_id": "200",
                      "path_text": "临州 / 外城灵矿", "type": 2},
        },
        "space_names": {"100": "河望镇", "10001": "灵药园", "10002": "后山药圃", "200": "临州", "20001": "外城灵矿"},
        "explorations": {
            "10001:5001": {"space": 10001, "sub": 10, "name": "玉茶壶", "bonus": [600], "cond": False},
            "10001:5002": {"space": 10001, "sub": 11, "name": "青瓷灯", "bonus": [601], "cond": True},
        },
        "harvest_rooms": {
            "10001": {"space": 10001, "slots": [
                {"sub": 0, "items": [700], "stamina": 5, "refresh": 360},
                {"sub": 1, "items": [701], "stamina": 8, "refresh": 360},
            ]},
            "10002": {"space": 10002, "slots": [
                {"sub": 0, "items": [700], "stamina": 3, "refresh": 120},
            ]},
        },
        "drops": {
            "600": [{"min": None, "max": None, "type": 1, "items": [[9001, 2, 3, 1]], "subs": []}],
            "601": [{"min": 1, "max": 5, "type": 1, "items": [[9002, 1, 1, 1]], "subs": []}],
            "700": [{"min": None, "max": None, "type": 1, "items": [[9001, 4, 6, 1]], "subs": []}],
            "701": [{"min": None, "max": None, "type": 1, "items": [[9002, 1, 2, 1]], "subs": []}],
        },
        "item_names": {"9001": "凝露草", "9002": "紫晶砂"},
        "month_days": [30] * 12,
        "unit_names": ["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"],
    }


def _save():
    # now_units = 12（第 2 天子时）；sub 0 recover=30 在冷却，sub 1 recover=5 已到期
    return {
        "currentGameTime": {"year": 1, "month": 1, "day": 2, "unit": 1},
        "currentSavedSpaceUuid": "u1",
        "spaces": {
            "u1": {"spaceId": 10001, "interactState": {
                "explorations": {"5001": True},
                "harvest_units": {"0": 30, "1": 5},
                "additional_harvests": [0, 1],
            }},
        },
        "playerModel": {"combat": {"cultivate_layer_id": 2, "base_attrs": {"200": 4}}},
    }


def test_variant_matching_never_falls_back_to_mismatched_layer():
    variants = [
        {"min": 10, "max": 20, "type": 1, "items": [[1, 1, 1, 1]], "subs": []},
        {"min": None, "max": None, "type": 1, "items": [[2, 1, 1, 1]], "subs": []},
    ]
    assert _pick_variant(variants, 15) is variants[0]
    assert _pick_variant(variants, 50) is variants[1]
    assert _pick_variant(variants[:1], 50) is None
    # 当前层未知（0 / None）时只能选无层数限制的变体（IsRewardDropLayerMatched 要求 > 0）
    assert _pick_variant(variants, None) is variants[1]
    assert _pick_variant(variants, 0) is variants[1]
    assert _pick_variant([variants[0]], 0) is None


def test_harvest_cooldown_and_free_window_not_overcounted():
    r = scan(_save(), _meta())
    assert r["has_save"] and r["time_ok"]
    har = {row["key"]: row for row in r["harvest_rooms"]}
    room = har["10001"]
    # sub 0 冷却中（免费窗口需天赋生效，不计入确定可收），sub 1 已到期可采
    assert room["avail"] == 1 and room["total"] == 2
    assert room["free_cnt"] == 1
    assert "凝露草" in room["search_all"]
    cooling, ready = room["slots"]
    assert cooling["materials"] == [{"id": 9001, "name": "凝露草", "random": False}]
    assert cooling["remaining"] > 0 and not cooling["ready"]
    assert ready["ready"] and ready["remaining"] is None
    assert "紫晶砂" in room["gain_text"]  # sub 1（701）已到期
    assert "凝露草" not in room["gain_text"]  # 冷却中的 sub 0（700）收益不并入可收
    assert room["stamina_min"] == 8 and room["stamina_text"] == "精力 8/槽"
    # 探索已完成状态与奖励变体匹配（cultivate_layer_id=2 不匹配 min=1? 匹配 1~5）
    exp = {row["key"]: row for row in r["explore_rooms"]}["10001"]
    assert exp["done"] == 1 and exp["remaining"] == 1
    assert exp["points"][0]["name"] in {p["name"] for p in exp["points"]}
    # 当前房间与父级地区归属
    assert r["cur_group_key"] == "100"
    assert room["current"] is True
    # 玩家精力为 4 时也要保留 stamina_cur=4，界面不隐藏
    assert r["stamina_cur"] == 4
    # 不暴露内部编号
    blob = str(r["harvest_rooms"]) + str(r["explore_rooms"])
    assert "#" not in blob


def test_negative_or_zero_recover_key_is_not_cooldown():
    save = _save()
    save["spaces"]["u1"]["interactState"]["harvest_units"] = {"0": -1, "1": 0}
    r = scan(save, _meta())
    room = next(x for x in r["harvest_rooms"] if x["key"] == "10001")
    assert room["avail"] == 2


def test_missing_game_time_does_not_fabricate_remaining_days():
    save = _save()
    del save["currentGameTime"]
    r = scan(save, _meta())
    assert r["time_ok"] is False
    assert any("当前游戏时间" in w for w in r["warnings"])
    room = next(x for x in r["harvest_rooms"] if x["key"] == "10001")
    assert room["next_text"] == "" and room["full_text"] == ""
    assert all("剩" not in s["text"] or "待" in s["text"] for s in room["slots"])
    assert "恢复" in room["cd_tip"]
    # 无冷却键的槽位不受当前时刻缺失影响，仍可确定可采（另一房间 10002 无冷却记录）
    other = next(x for x in r["harvest_rooms"] if x["key"] == "10002")
    assert other["avail"] == 1


def test_no_save_and_non_dict_base_attrs_safe():
    meta = _meta()
    r = scan({"playerModel": {"combat": {"base_attrs": [200, 50]}}}, meta)
    assert r["has_save"] is False and r["stamina_cur"] == 0
    assert summary({"rows": r}).find("未读取到有效存档") >= 0
    assert summary({"rows": {}})  # 缺省兼容


def test_cur_group_key_when_on_parent_map_or_nested_parent():
    meta = _meta()
    # 嵌套：子房间本身也是另一个子房间的 group_id 时，优先取自己的 group_id
    meta["spaces"]["10003"] = {"name": "里间", "region": "河望镇", "group": "灵药园",
                               "group_id": "10001", "path_text": "河望镇 / 灵药园 / 里间", "type": 2}
    save = {"currentGameTime": NOW, "currentSavedSpaceUuid": "u_nested", "spaces": {
        "u_nested": {"spaceId": 10001, "interactState": {}},
    }}
    r = scan(save, meta)
    assert r["cur_group_key"] == "100"
    # 玩家站在非子空间大地图上（type != 2 不在 spaces_meta 的 rooms 中，但 group_id 指向它）
    save["currentSavedSpaceUuid"] = "u_map"
    save["spaces"]["u_map"] = {"spaceId": 200, "interactState": {}}
    save["spaces"].pop("u_nested")
    r2 = scan(save, meta)
    assert r2["cur_group_key"] == "200"


def test_multi_instance_merge_and_time_math():
    save = _save()
    # 同 spaceId 第二实例：冷却更短，合并取最晚恢复避免虚报
    save["spaces"]["u2"] = {"spaceId": 10001, "interactState": {"harvest_units": {"0": 99}}}
    r = scan(save, _meta())
    room = next(x for x in r["harvest_rooms"] if x["key"] == "10001")
    assert room["avail"] == 1
    md = [30] * 12
    assert _to_total_units({"year": 1, "month": 2, "day": 1, "unit": 1}, md) == 30 * 12
    assert _remain_text(14) == "1天2时辰"


def test_view_js_contract():
    js = (Path(__file__).with_name("view.js")).read_text(encoding="utf-8")
    css = (Path(__file__).with_name("view.css")).read_text(encoding="utf-8")
    assert js.lstrip().startswith("/*") and "(function(){" in js
    assert "window.PROGRESS_VIEWS['scene_collect']" in js
    for line in css.splitlines():
        s = line.strip()
        if s and not s.startswith("/*") and not s.startswith("@media") and s != "}":
            assert s.startswith("#scene_collect"), s


def _expr_ast(call_name):
    return [{"func": ["call", {
        "target": ["index", {
            "target": ["variable", {"name": "NPC天赋功能"}],
            "index": ["string", {"value": call_name}],
        }], "arguments": [],
    }]}]


def _dao_save(unlocked=True, **npc_overrides):
    save = _save()
    save["playerModel"]["npc_dao_ally"] = {"npc_ids": [1001, 1002]}
    npc = {
        "npcCfgId": 1001, "worldStatus": 0,
        "cultivation_state": {"cultivate_layer_id": 29},
        "talent": {"slots": [
            {"slot_id": 1, "talent_id": 106001, "unlocked": True},
            {"slot_id": 4, "talent_id": 108020, "unlocked": unlocked},
        ]},
    }
    npc.update(npc_overrides)
    save["npcs"] = {"u-npc-1": npc}
    return save


def test_build_derives_free_gather_talents_from_config_not_hardcoded_ids():
    tables = {
        "tbspace": [{"id": 10001, "spaceType": 2, "spaceName": "灵药园"}],
        "tbspaceinteractarea": [
            {"spaceId": 10001, "subId": 0, "areaType": 0, "target_harvest": 10},
        ],
        "tbsceneharvest": [{"id": 10, "items": [700], "staminaCost": 5, "refresh_units": 360}],
        "tbrewarddrop": [{"id": 700, "variants": [{"type": 1, "dropList": [
            {"itemId": 9001, "itemCountMin": 1, "itemCountMax": 2, "dropWeight": 1},
        ]}]}],
        "tbitem": [{"id": 9001, "itemName": "凝露草"}],
        "tbnpctalent": [
            {"id": 108020, "effect_ids": [9080200]},
            {"id": 108999, "effect_ids": [9089999]},
        ],
        "tbexploreleveloutgameeffect": [
            {"id": 9080200, "effectExprs": _expr_ast("采集刷新额外一次")},
            {"id": 9089999, "effectExprs": _expr_ast("其它功能")},
        ],
    }
    snap = build(tables)
    assert snap["free_harvest_talents"] == [108020]
    assert SCHEMA == 5  # 快照新增境界门槛与当前地图分组字段已递增模块缓存版本


def test_free_window_counted_only_when_kind70_talent_active():
    meta = _meta()
    meta["free_harvest_talents"] = [108020]
    # 未激活天赋：维持原保守口径（sub 1 可采，sub 0 免费窗口不计入）
    r0 = scan(_save(), meta)
    room0 = next(x for x in r0["harvest_rooms"] if x["key"] == "10001")
    assert room0["avail"] == 1 and room0["free_cnt"] == 1 and room0["free_included"] == 0
    assert r0["free_harvest_talent"] is False

    # 道友槽位已解锁：HasFreeHarvest = HasAdditionalHarvest + SocialAmount(70)>0，免精力再采 1 次已计入
    r1 = scan(_dao_save(True), meta)
    room1 = next(x for x in r1["harvest_rooms"] if x["key"] == "10001")
    assert r1["free_harvest_talent"] is True and r1["free_harvest_talent_npcs"] == 1
    assert room1["avail"] == 2 and room1["free_included"] == 1 and room1["free_cnt"] == 1
    assert "凝露草" in room1["gain_text"] and "紫晶砂" in room1["gain_text"]
    assert r1["totals"]["harvest_free_included"] == 1

    # 非道友 / 未解锁 / worldStatus 非活跃 / 槽位或天赋重复 / 超槽数均不生效
    bad_saves = [
        _dao_save(False),
        _dao_save(True, talent={"slots": [{"slot_id": 4, "talent_id": 108020, "unlocked": True},
                                         {"slot_id": 4, "talent_id": 108021, "unlocked": True}]}),
        _dao_save(True, talent={"slots": [{"slot_id": 4, "talent_id": 108020, "unlocked": True},
                                         {"slot_id": 3, "talent_id": 108020, "unlocked": True}]}),
        _dao_save(True, talent={"slots": [
            {"slot_id": i, "talent_id": 108020 if i == 4 else 100000 + i, "unlocked": True}
            for i in range(1, 7)]}),
        _dao_save(True, worldStatus=2),
        _dao_save(True, cultivation_state={"cultivate_layer_id": 0}),
    ]
    not_dao = _dao_save(True)
    not_dao["playerModel"]["npc_dao_ally"]["npc_ids"] = [1002]
    bad_saves.append(not_dao)
    for bad in bad_saves:
        rb = scan(bad, meta)
        row = next(x for x in rb["harvest_rooms"] if x["key"] == "10001")
        assert row["avail"] == 1 and row["free_included"] == 0, bad


def test_old_snapshot_without_free_talent_field_still_compatible():
    # 构造的旧 meta（不含 free_harvest_talents）以及仓库根目录当前快照（SCHEMA 2 导出物）均不报错、不虚增
    r = scan(_dao_save(True), _meta())
    room = next(x for x in r["harvest_rooms"] if x["key"] == "10001")
    assert room["avail"] == 1 and room["free_included"] == 0 and room["free_cnt"] == 1
    root_snap_path = Path(__file__).resolve().parents[3] / "scene_collect_meta.json"
    if root_snap_path.is_file():
        root_meta = json.loads(root_snap_path.read_text(encoding="utf-8"))
        if "free_harvest_talents" not in root_meta:
            rr = scan(_dao_save(True), root_meta)
            assert rr["has_save"] and rr["totals"]["harvest_free_included"] == 0


def test_reward_drop_type_4_and_5_rules_and_unknown_type():
    drops = {
        "720": [{"min": None, "max": None, "type": 1, "items": [[9001, 2, 4, 1]], "subs": []}],
        "722": [{"min": None, "max": None, "type": 1, "items": [[9002, 1, 1, 1]], "subs": []}],
        "723": [{"min": None, "max": None, "type": 1, "items": [[9003, 1, 1, 1]], "subs": []}],
        # type=4：按 min(dropWeight,10000)/10000 独立概率抽子池，再按 rollCountMin~Max 抽次数
        "710": [{"min": None, "max": None, "type": 4, "items": [], "subs": [
            [720, 2, 3, 10000], [723, 1, 1, 0],  # weight=0 非法子项被 IsValidChildRewardDrop 跳过
        ]}],
        # type=5：按 dropWeight 权重只抽 1 个子池（预览列出候选并标随机，绝不写成全得）
        "730": [{"min": None, "max": None, "type": 5, "items": [], "subs": [
            [720, 1, 1, 500], [722, 1, 1, 500], [723, 1, 1, 0],
        ]}],
        # 代码只分支 1/2/4/5，type=3 等不产出
        "740": [{"min": None, "max": None, "type": 3, "items": [[9001, 9, 9, 1]], "subs": []}],
    }
    fixed, randoms = {}, []
    _collect_drop(710, None, drops, fixed, randoms)
    assert fixed == {}
    assert (9001, 4, 12) in randoms  # [2,4] * 次数 [2,3]
    assert all(iid != 9003 for iid, _lo, _hi in randoms)

    fixed5, randoms5 = {}, []
    _collect_drop(730, None, drops, fixed5, randoms5)
    assert fixed5 == {}
    assert (9001, 2, 4) in randoms5 and (9002, 1, 1) in randoms5
    assert all(iid != 9003 for iid, _lo, _hi in randoms5)

    fixed3, randoms3 = {}, []
    _collect_drop(740, None, drops, fixed3, randoms3)
    assert fixed3 == {} and randoms3 == []


def test_view_js_english_dom_and_raw_spans():
    node = shutil.which("node")
    if not node:
        pytest.skip("node not available")
    js_path = Path(__file__).with_name("view.js")
    harness = r"""
const fs = require('fs');
function run(lang) {
  const windowObj = {XY_LANG: lang};
  const store = {get(k, d) { return Object.assign({}, d); }, set() {}};
  const esc = s => String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/"/g, '&quot;');
  const els = {};
  const mkEl = () => ({innerHTML: '', textContent: '', value: '', dataset: {}, onclick: null, oninput: null,
                       querySelectorAll: () => []});
  const panel = {
    innerHTML: '',
    querySelector(sel) { if (!els[sel]) els[sel] = mkEl(); return els[sel]; },
    querySelectorAll() { return []; },
  };
  const fn = new Function('window', 'store', 'esc', '$', 'sourceHtml', fs.readFileSync(JS_PATH, 'utf8') + '\nreturn window.PROGRESS_VIEWS["scene_collect"];');
  const view = fn(windowObj, store, esc, () => panel, () => '');
  const rows = {
    has_save: true, time_ok: true,
    date_parts: {year: 89, month: 7, day: 15, unit: '子', unit_raw: true, unit_has_hour: false},
    date_text: '89年7月15日 子时', current_text: '灵药园', current_raw: true, cur_group_key: '100',
    stamina_cur: 231,
    totals: {exp_remaining: 231, harvest_avail: 228},
    explore_rooms: [{key: '10001', name: '灵药园', name_raw: true, group: '河望镇', group_raw: true,
      group_key: '100', path_text: '河望镇 / 灵药园', remaining: 231, total: 240,
      points: [{name: '玉茶壶', name_raw: true, reward: '凝露草 ×2', done: false}]}],
    harvest_rooms: [{key: '10001', name: '灵药园', name_raw: true, group: '河望镇', group_raw: true,
      group_key: '100', path_text: '河望镇 / 灵药园', avail: 228, total: 240, free_cnt: 0, free_included: 0,
      gain_text: '凝露草 ×2', next_rem: 24, full_rem: 360, stamina_min: 5}],
    cooldown_days: '30', stamina_cost: '5', warnings: [], free_harvest_talent: true,
  };
  view({modules: {scene_collect: {rows, src: ''}}});
  const extra = ['#sc-count', '#sc-body'].map(s => (els[s] ? els[s].innerHTML : '')).join('\n')
    + (els['#sc-open-all'] ? els['#sc-open-all'].textContent : '');
  return {top: panel.innerHTML, all: panel.innerHTML + '\n' + extra};
}
const en = run('en'), zh = run('zh');
console.log(JSON.stringify({en, zh}));
""".replace("JS_PATH", json.dumps(str(js_path)))
    proc = subprocess.run([node, "-e", harness], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert proc.returncode == 0, proc.stderr
    out = json.loads(proc.stdout)
    en_top = out["en"]["top"]
    # 去掉 data-loc="raw" 片段后，自写 UI 不得残留这些中文标签/拼接残句
    stripped = __import__("re").sub(r'<span[^>]*data-loc="raw"[^>]*>[\s\S]*?</span>', '', en_top)
    for leftover in ("游戏时间", "摆件未收", "采集可收", "当前精力", "房间探索 剩", "灵材采集", "年", "月", "日", "时"):
        assert leftover not in stripped, leftover
    assert "Game time" in stripped and "Ornaments left" in stripped and "Current stamina" in stripped
    assert "Rooms left" in stripped and "Harvest ready" in stripped
    assert 'data-loc="raw">子</span>' in en_top  # 时辰配置名标 raw 且不跟游离「时」
    assert 'data-loc="raw">灵药园</span>' in en_top  # 当前位置配置名标 raw
    assert "Expand all" in out["en"]["all"]
    assert "游戏时间" in out["zh"]["all"] and "房间探索 剩" in out["zh"]["all"]
