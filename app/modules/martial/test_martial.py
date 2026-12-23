# -*- coding: utf-8 -*-
"""martial 离线单测：只用合成配置与内存状态，不读游戏目录或玩家存档。"""
import copy
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from app.modules.martial.build import build
from app.modules.martial.plans import (
    art_matches_core,
    build_plans,
    build_schools,
    series_compatible,
    tier_compatible,
)
from app.modules.martial.scan import scan_martial


def _zh(text):
    return {"zh-Hans": text}


def make_tables():
    realms = [
        {"id": 1, "realm_name": "炼气", "phases": [101]},
        {"id": 2, "realm_name": "筑基", "phases": [201]},
        {"id": 3, "realm_name": "结丹", "phases": [301]},
        {"id": 4, "realm_name": "灵虚", "phases": [401]},
    ]
    phases = [
        {"id": 101, "realm": 1, "phase_name": "炼气初期"},
        {"id": 201, "realm": 2, "phase_name": "筑基初期"},
        {"id": 301, "realm": 3, "phase_name": "结丹初期"},
        {"id": 401, "realm": 4, "phase_name": "灵虚初期"},
    ]
    layers = [
        {"id": 1001, "phase": 101, "layer": 1},
        {"id": 1002, "phase": 101, "layer": 2},
        {"id": 1003, "phase": 201, "layer": 1},
    ]
    skills = [
        {"id": 11, "ability_kind": 2, "sect_id": 1, "companion_id": 1, "element": 1,
         "skill_tier": 2, "item_id": 1001, "levels": [1], "name": _zh("青元剑诀")},
        {"id": 12, "ability_kind": 2, "sect_id": 1, "companion_id": 0, "element": 1,
         "skill_tier": 2, "item_id": 1002, "levels": [1], "name": _zh("散青剑诀")},
        {"id": 13, "ability_kind": 2, "sect_id": 2, "companion_id": 600, "element": 1,
         "skill_tier": 2, "item_id": 1003, "levels": [1], "name": _zh("专属剑诀")},
        {"id": 301, "ability_kind": 4, "name": _zh("剑意初境"), "levels": [1]},
        {"id": 900, "ability_kind": 3, "skill_tier": 1, "element": 1, "name": _zh("共鸣技")},
        {"id": 901, "ability_kind": 4, "resonance_npc_id": 50, "resonance_unlock_layer_id": 1002,
         "name": _zh("共鸣词条"), "levels": [1]},
    ]
    levels = [
        {"id": 11, "level": 1, "des": "初始威力100%"},
        {"id": 11, "level": 2, "des": "二级威力200%"},
        {"id": 12, "level": 1, "des": "散修威力90%"},
        {"id": 13, "level": 1, "des": "专属威力110%"},
        {"id": 301, "level": 1, "des": "真意威力10%"},
        {"id": 900, "level": 1, "des": "造成木伤，携带炼气青木系心法时增伤。"},
        {"id": 901, "level": 1, "des": "词条效果原文"},
    ]
    cores = [
        {"id": 101, "ability_kind": 5, "sect_id": 1, "companion_id": 1, "element": 1,
         "skill_tier": 2, "item_id": 2001, "skill_slot_count": 0, "init_skills": [11],
         "sub_passives": [{"skill_id": 301, "element_count": 10}],
         "text_skillBuff_stack": "当前剑意：{0}/{1}层", "name": _zh("专属一档心法")},
        {"id": 102, "ability_kind": 5, "sect_id": 1, "companion_id": 0, "element": 1,
         "skill_tier": 2, "item_id": 2002, "skill_slot_count": 0, "init_skills": [],
         "text_skillBuff_stack": "当前剑意：{0}/{1}层", "name": _zh("普通青木心法")},
        {"id": 103, "ability_kind": 5, "sect_id": 1, "companion_id": 0, "element": 1,
         "skill_tier": 2, "item_id": 0, "skill_slot_count": 0, "init_skills": [],
         "text_skillBuff_stack": "当前剑意：{0}/{1}层", "name": _zh("第二青木心法")},
        {"id": 600, "ability_kind": 5, "sect_id": 2, "companion_id": 600, "element": 1,
         "skill_tier": 2, "item_id": 2003, "skill_slot_count": 5, "init_skills": [],
         "text_skillBuff_stack": "当前剑意：{0}/{1}层", "name": _zh("专属系列心法")},
        {"id": 401, "ability_kind": 5, "sect_id": 3, "companion_id": 0, "element": 1,
         "skill_tier": 4, "item_id": 2004, "skill_slot_count": 0, "init_skills": [],
         "text_skillBuff_stack": "当前剑意：{0}/{1}层", "name": _zh("灵虚心法")},
    ]
    items = []
    for bid in (1001, 1002, 1003, 2001, 2002, 2003, 2004):
        routes = [91, 2] if bid == 1002 else [1, 91]
        items.append({"id": bid, "itemName": "卷册%s" % bid, "price": 500,
                      "sourceRoutes": routes})
    return {
        "tbelement": [{"id": 1, "element_name": "青木"}, {"id": 2, "element_name": "赤炎"}],
        "tbcultivaterealm": realms,
        "tbcultivatephase": phases,
        "tbcultivatelayer": layers,
        "tbskill": skills,
        "tbskilllevel": levels,
        "tbpassiveskill": cores,
        "tbitem": items,
        "tbsourceroute": [
            {"id": 1, "des": _zh("杂货铺"), "is_hide": 0},
            {"id": 2, "des": _zh("隐藏来源"), "is_hide": 1},
            {"id": 91, "des": _zh("砚州·杂货铺"), "is_hide": 0},
        ],
        "tbcombatconstants": [{"CorePassiveSlotCount": 3, "CorePassiveSkillSlotCount": 4,
                               "SupportSkillSlotCount": 4}],
        "tbsect": [{"id": 1, "sectName": "青木宗", "open": 1, "show_in_overview": True},
                   {"id": 2, "sectName": "赤炎谷", "open": 1, "show_in_overview": True}],
        "tbnpcbasecfg": [
            {"id": 50, "npcName": "共鸣道友", "resonance_skill_id": 900, "propPersonality": 1},
            {"id": 51, "npcName": "坊市商人"},
        ],
        "tbnpcbagrule": [{"npcId": 51, "supplyItemList": [{"itemId": 1001}]}],
        "tbpassiveskillteachguide": [], "tbskillteachguide": [],
        "tbminigamelearngongfa": [{"target_type": 2, "target_id": 102, "time_consuming": 10,
                                  "comprehend_value_limit": 20}],
        "tbnpcintimacy": [], "tbdualcultivateconsentrule": [],
    }


@pytest.fixture(scope="module")
def meta():
    return build(make_tables())


def test_build_routes_slots_level_and_limits(meta):
    assert meta["limits"] == {"core": 3, "core_art": 4, "resonance": 4}
    assert meta["exclusive_series"] == [600]
    arts = {row["id"]: row for row in meta["arts"]}
    assert "初始威力100%" in arts[11]["desc"] and "200%" not in arts[11]["desc"]
    assert arts[12]["routes"] == ["砚州·杂货铺"]  # is_hide=1 的路线已剔除
    cores = {row["id"]: row for row in meta["core_passives"]}
    assert cores[102]["slots"] == 4  # max(全局 CorePassiveSkillSlotCount, skill_slot_count=0)
    assert cores[600]["slots"] == 5  # 自身 5 格大于全局 4 格
    assert cores[600]["companion"] == 600
    all_routes = [name for art in meta["arts"] for name in art["routes"]]
    assert "隐藏来源" not in all_routes


def test_isil_compatibility_rules(meta):
    cores = {row["id"]: row for row in meta["core_passives"]}
    arts = {row["id"]: row for row in meta["arts"]}
    c_cid1, c_cid0, c_excl, c_t4 = cores[101], cores[102], cores[600], cores[401]
    a_cid1, a_cid0, a_excl = arts[11], arts[12], arts[13]
    excl = meta["exclusive_series"]

    assert art_matches_core(c_cid1, a_cid1, meta) is True
    # companion=1 心法不接受 companion=0 功法（即便同门派/同元素/同境界，游戏 IsCompanionSeriesCompatible 判否）。
    assert art_matches_core(c_cid1, a_cid0, meta) is False
    assert series_compatible(c_cid1, a_cid0, excl) is False
    # companion=0 普通心法接受 companion=0/1 的非专属功法。
    assert art_matches_core(c_cid0, a_cid1, meta) is True
    assert art_matches_core(c_cid0, a_cid0, meta) is True
    # 专属系列只接受对应专属心法（core.id 与 core.companion 均须等于 art.companion）。
    assert art_matches_core(c_excl, a_excl, meta) is True
    assert art_matches_core(c_cid0, a_excl, meta) is False

    # ISIL IsSkillTierCompatible：心法 tier>3 允许更低档功法，功法高于心法一律不行。
    a_low = dict(a_cid0, tier=2)
    assert tier_compatible(c_t4, a_low) is True
    assert tier_compatible(cores[102], dict(a_cid0, tier=3)) is False
    assert tier_compatible(cores[102], dict(a_cid0, tier=1)) is False


def _save_with(core_ids, art_slots_by_core, scrolls=()):
    combat = {
        "learned_core_passives": list(core_ids),
        "learned_skills": {},
        "core_passive_slots": {str(i): {"slot_index": i, "core_passive_id": cid}
                               for i, cid in enumerate(core_ids, 1)},
        "core_passive_skill_configs": {},
    }
    for cid, skills in art_slots_by_core.items():
        combat["core_passive_skill_configs"][str(cid)] = {
            str(i): {"slot_index": i, "skill_id": sid} for i, sid in enumerate(skills)
        }
        for sid in skills:
            if sid:
                combat["learned_skills"][str(sid)] = 1
    bag_items = list(scrolls)
    return {"playerModel": {"combat": combat, "bag": {"items": bag_items}}}


def test_scan_diagnosis_and_core_bag_state(meta):
    # 心法卷册在包状态（旧代码只给功法判了卷册在包）。
    scroll = {"item_id": 2002, "learn_target_type": 2, "learn_target_id": 102,
              "count": 1, "comprehend_value": 3, "uid": 77}
    res = scan_martial(_save_with([], {}, [scroll]), meta)
    core102 = next(r for r in res["core_passives"] if r["id"] == 102)
    assert core102["state"] == "卷册在包" and core102["in_bag"] is True

    # 系列不符（R14）与同元素心法冲突（R07，HasCorePassiveConflict 已确证非「待复核」）。
    res = scan_martial(_save_with([101, 102], {101: [12, 0, 0, 0], 102: []}), meta)
    ids = [d["id"] for d in res["diagnosis"]]
    assert "R14" in ids
    r07 = next(d for d in res["diagnosis"] if d["id"] == "R07")
    assert r07["level"] == "mid" and "待复核" not in r07["text"]

    # 心法 tier>3 装低档位功法不报 R06；心法 tier 低装高档功法报 R06 并提示高于。
    res_ok = scan_martial(_save_with([401], {401: [12, 0, 0, 0]}), meta)
    assert "R06" not in [d["id"] for d in res_ok["diagnosis"]]
    a_high = next(a for a in meta["arts"] if a["tier"] == 2)
    # core 401 换成 tier 1 的元数据构造高功法：直接用内存改 meta 副本测边界
    m2 = copy.deepcopy(meta)
    next(c for c in m2["core_passives"] if c["id"] == 401)["tier"] = 1
    res_high = scan_martial(_save_with([401], {401: [a_high["id"]]}), m2)
    r06 = next(d for d in res_high["diagnosis"] if d["id"] == "R06")
    assert "高于" in r06["text"]


def test_old_snapshot_without_new_fields_still_works(meta):
    old = copy.deepcopy(meta)
    for key in ("limits", "exclusive_series"):
        old.pop(key, None)
    for group in ("core_passives", "arts"):
        for row in old[group]:
            row.pop("companion", None)
            row.pop("routes", None)
    res = scan_martial(_save_with([101], {101: [12]}), old)
    ids = [d["id"] for d in res["diagnosis"]]
    assert "R14" not in ids  # 缺 companion 字段时回退旧 sect 口径，不误报系列冲突
    assert res["limits"] == {}


def test_plan_fix_swapped_core_id_collision(meta):
    # swapped 装的是替换心法 id=20；若功法 id 也恰为 20，不能被错误排除在补装候选外。
    core_current = {"id": 10, "name": "同名心法", "tier": 1, "element": 1, "sect": 1,
                    "state": "已运转"}
    core_repl = {"id": 20, "name": "同名心法", "tier": 2, "element": 1, "sect": 1,
                 "state": "已学会未运转"}
    core_host = {"id": 30, "name": "宿主心法", "tier": 1, "element": 1, "sect": 1,
                 "state": "已运转"}
    art_collide = {"id": 20, "name": "撞号功法", "tier": 1, "element": 1, "sect": 1,
                   "companion": 0, "state": "已学会未运转"}
    rows = {
        "character": {"sect_id": 1, "layer": 1},
        "equip": {"slots": [
            {"slot": 1, "core_id": 10, "cells": []},
            {"slot": 2, "core_id": 30, "cells": [{"index": 0, "empty": True}]},
        ]},
        "core_passives": [core_current, core_repl, core_host],
        "arts": [art_collide],
        "bags": [],
        "resonance": [],
    }
    out = build_plans(rows, {"exclusive_series": [], "elements": {"1": "青木"},
                             "phases": {"1": "炼气"}, "tier_phase": {"1": 1}})
    fix = out["plans"][0]
    assert any(s["target"].get("kind") == "art" and s["target"].get("id") == 20
               and "装上" in s["text"] for s in fix["steps"])


def test_static_rules_no_internal_ids_and_raw_dom():
    base = Path(__file__).parent
    js = (base / "view.js").read_text(encoding="utf-8")
    css = (base / "view.css").read_text(encoding="utf-8")
    for bad in ("'境界 '+tier", "'门派 '+value", "'卷册 '+book", "'功法 '+cell.skill_id"):
        assert bad not in js
    assert 'class="martial-diag-id"' not in js
    assert 'data-loc="raw"' in js
    assert js.lstrip().startswith("/*") or js.lstrip().startswith("(function(){")
    assert "window.PROGRESS_VIEWS['martial']=init;" in js
    assert ".martial-desc,.martial-trait-desc,.martial-same{overflow-wrap:anywhere" in css
    # 新增 CSS 规则只用本模块选择器。
    for selector in (".martial-res-tools", ".martial-res-search"):
        assert re.search(re.escape(selector) + r"[\s{]", css)


@pytest.mark.skipif(shutil.which("node") is None, reason="node unavailable")
def test_view_js_helpers_and_templates(meta):
    harness = r"""
const fs=require('fs'),vm=require('vm');
const src=fs.readFileSync(process.argv[1],'utf8').replace(
  "window.PROGRESS_VIEWS['martial']=init;",
  "window.__t={resonanceCondition,conditionMet,sameCore,buildLimits,matches,coreCard,artCard,resonanceHtml};window.PROGRESS_VIEWS['martial']=init;"
);
const ctx={window:{},console,
  store:{get:(k,d)=>k.indexOf('filters')>=0?{q:'砚州',sect:'',element:'',tier:'',state:'',source:''}:d,set:()=>{}},
  DATA:{modules:{}},esc:s=>String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;'),
  $:()=>null,sourceHtml:()=>'',requestAnimationFrame:()=>{},setTimeout:()=>{}};
vm.createContext(ctx);vm.runInContext(src,ctx);
const input=JSON.parse(fs.readFileSync(0,'utf8'));
const t=ctx.window.__t,m=input.m,res=input.res;
const out={
  limits:t.buildLimits({limits:{core:2,core_art:6,resonance:5},stats:{}}),
  cond1:t.resonanceCondition(m,{desc:'携带灵虚或炼气赤炎系心法时发动'}),
  cond2:t.resonanceCondition(m,{desc:'造成100%伤害，【青木灵助赤炎】触发'}),
  condQi:(c=>[c,t.conditionMet([{element:c?c.element:0,tier_name:'炼气期'}],c)])(t.resonanceCondition(Object.assign({},m,{realms:{'1':'炼气期','2':'筑基期'}}),{desc:'携带炼气或筑基赤炎系心法时发动'})),
  sameOldSnap:t.sameCore(Object.assign({},m,{exclusive_series:undefined}),m.arts[0],m.core_passives[0]),
  routeMatch:t.matches({name:'测试',desc:'',routes:['砚州·杂货铺']},'arts'),
  coreHtml:t.coreCard(m,res.core_passives.find(r=>r.id===102)),
  artHtml:t.artCard(m,res.arts.find(r=>r.id===11)),
  resHtml:t.resonanceHtml(Object.assign({},m,res)),
};
console.log(JSON.stringify(out));
"""
    rows = scan_martial({}, meta)
    payload = json.dumps({"m": dict(meta, **rows), "res": rows}, ensure_ascii=False)
    proc = subprocess.run(
        ["node", "-e", harness, str(Path(__file__).parent / "view.js")],
        input=payload, text=True, capture_output=True, encoding="utf-8", timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    out = json.loads(proc.stdout)
    assert out["limits"] == {"core": 2, "art": 6, "res": 5}
    # 动态派生的新元素「赤炎」与新境界「灵虚」不写死也能识别共鸣条件。
    assert out["cond1"]["kind"] == "carry" and out["cond1"]["element"] == 2
    assert set(out["cond1"]["realms"]) == {"灵虚", "炼气"}
    assert out["cond2"]["kind"] == "synergy" and out["cond2"]["element"] == 2
    # 配置境界名带「期」后缀（如炼气期），效果原文写「炼气」时也能命中并判满足。
    assert out["condQi"][0]["kind"] == "carry" and out["condQi"][0]["realms"] == ["炼气", "筑基"]
    assert out["condQi"][1] is True
    assert out["routeMatch"] is True
    for html in (out["coreHtml"], out["artHtml"], out["resHtml"]):
        assert 'data-loc="raw"' in html
        assert "#123" not in html
    assert "砚州·杂货铺" in out["artHtml"]


def test_true_intent_threshold_uses_element_spirit_root_point_unit(meta):
    # build 把 MindMethodSubPassive.element_id 落到每档 element（缺省时回退心法 element）。
    assert all("element" in t for row in meta["core_passives"] for t in row["tiers"])
    core101 = next(r for r in meta["core_passives"] if r["id"] == 101)
    assert core101["tiers"][0]["element"] == core101["element"]

    m = {"sects": [{"id": 1, "name": "测试宗", "open": True}],
         "elements": {"1": "金", "2": "木", "3": "水", "4": "火", "5": "土"},
         "tier_phase": {"2": 1}, "phases": {"1": "炼气初期"}, "exclusive_series": []}
    # 模拟 劫雷金煞经：core.unit 为战斗资源单位，档位 element_count 分属不同元素灵根点。
    core_row = {
        "id": 999, "name": "多系心法", "sect": 1, "tier": 2, "element": 1,
        "slots": 4, "unit": "层", "stack": "剑意", "state": "尚未获得",
        "tiers": [{"need": 100, "element": 5}, {"need": 120, "element": 2},
                  {"need": 140, "element": 3}, {"need": 160, "element": 4}],
    }
    rows = {"character": {"sect_id": 1, "layer": 1001},
            "core_passives": [core_row], "arts": []}
    school = build_schools(rows, m)[0]
    assert school["top_need"] == 160 and school["top_elements"] == [4]
    assert "火灵根达到 160 点" in school["caveat"] and "灵根点" in school["caveat"]
    assert "待复核" not in school["caveat"] and "160 层" not in school["caveat"]
    assert "战斗层数" in school["caveat"]  # 明确说明非战斗层数

    # core.unit 为 % 时阈值单位仍为灵根点（对应 焚血破罡 已损生命% 场景）。
    pct_core = dict(core_row, unit="%", tiers=[{"need": 80, "element": 1}])
    s_pct = build_schools({"character": {}, "core_passives": [pct_core], "arts": []}, m)[0]
    assert "80 点" in s_pct["caveat"] and "%" not in s_pct["caveat"].replace("%s", "")
    assert "80 层" not in s_pct["caveat"] and "待复核" not in s_pct["caveat"]

    # 通用全元素心法（如 万法随心 core.element=0）最高档多元素并列。
    multi = dict(core_row, element=0, unit="层",
                 tiers=[{"need": 20, "element": e} for e in (1, 2, 3, 4, 5)])
    s_multi = build_schools({"character": {}, "core_passives": [multi], "arts": []}, m)[0]
    assert s_multi["top_elements"] == [1, 2, 3, 4, 5]
    assert "分别达到 20 点" in s_multi["caveat"] and "待复核" not in s_multi["caveat"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node unavailable")
def test_view_english_fragments_have_no_cjk_outside_raw():
    harness = r"""
const fs=require('fs'),vm=require('vm');
const src=fs.readFileSync(process.argv[1],'utf8').replace(
  "window.PROGRESS_VIEWS['martial']=init;",
  "window.__t={heroText,diagHtml,caveatHtml,coreCard};window.PROGRESS_VIEWS['martial']=init;"
);
const ctx={window:{XY_LANG:'en'},console,
  store:{get:(k,d)=>d,set:()=>{}},
  DATA:{modules:{}},esc:s=>String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;'),
  $:()=>null,sourceHtml:()=>'',requestAnimationFrame:()=>{},setTimeout:()=>{}};
vm.createContext(ctx);vm.runInContext(src,ctx);
const t=ctx.window.__t;
const input=JSON.parse(fs.readFileSync(0,'utf8'));
const m=input.m,diags=input.diags;
const stripRaw=h=>String(h).replace(/<span data-loc="raw">[\s\S]*?<\/span>/g,'');
const coreHtml=t.coreCard(m,{id:1,name:'C',element:1,unit:'%',state:'已运转',tiers:[{need:40,element:4,name:'T',desc:'D'}]});
const needCell=(coreHtml.match(/<td class="martial-need">[\s\S]*?<\/td>/)||[''])[0];
const out={
  hero: t.heroText({diagnosis:[{level:'mid'}]},[1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17]),
  r02: t.diagHtml(m,diags[1]), r03: t.diagHtml(m,diags[2]),
  diags: diags.map(d=>t.diagHtml(m,d)),
  caveat: t.caveatHtml(m,{top_need:160,top_elements:[4],core:{element:1}}),
  needCell,
};
console.log(JSON.stringify({out,outSideCjk:Object.values(out).map(v=>{
  const s=Array.isArray(v)?v.join(''):v;return /[\u4e00-\u9fff]/.test(stripRaw(s));
})}));
"""
    payload = json.dumps({"m": {"elements": {"1": "金", "4": "火"}, "arts": [], "core_passives": []}, "diags": [
        {"id": "R01", "text": "还有 2 个心法槽空着"},
        {"id": "R02", "text": "「Vast Sea True Scripture」、「Cinder Soul Art」等 7 本已学但没装槽（槽位已满，需要替换）"},
        {"id": "R03", "text": "「Dust Wrought to Edge」第 3、4 格功法空着"},
        {"id": "R04", "text": "「A」功法已学但没运转"},
        {"id": "R05", "text": "「A」是金系，装在水系心法「B」上"},
        {"id": "R06", "text": "「A」是筑基功法，高于心法「B」的炼气，游戏装配判定境界过高"},
        {"id": "R07", "text": "同元素心法冲突：金系 2 本、火系 2 本，游戏装配判定同系冲突"},
        {"id": "R08", "text": "有筑基版「A」可换（已学）"},
        {"id": "R09", "text": "有 3 本卷册没参悟（卷册甲 4/20）"},
        {"id": "R10", "text": "共鸣技能 4/4，已学「R」未装（共鸣槽已满）"},
        {"id": "R11", "text": "「A」功法来源未开放；2 个共鸣技能当前版本未开放获取"},
        {"id": "R12", "text": "有 1 条配置未识别或缺失，已保留条目：某配置警告"},
        {"id": "R13", "text": "「A」、「B」等 5 个共鸣已满足双修好感与层差条件，可找对应角色双修解锁"},
    ]}, ensure_ascii=False)
    proc = subprocess.run(
        ["node", "-e", harness, str(Path(__file__).parent / "view.js")],
        input=payload, text=True, capture_output=True, encoding="utf-8", timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    assert data["outSideCjk"] == [False] * len(data["out"]), data
    assert data["out"]["r02"].find('data-loc="raw">Vast Sea True Scripture</span>') >= 0
    assert "learned but not equipped" in data["out"]["r02"]
    assert "and 5 more" in data["out"]["r02"]
    assert "technique slot(s) 3, 4 empty" in data["out"]["r03"]
    assert "灵根" not in data["out"]["caveat"] and "160" in data["out"]["caveat"]
    assert "40" in data["out"]["needCell"] and "spirit root" in data["out"]["needCell"]
