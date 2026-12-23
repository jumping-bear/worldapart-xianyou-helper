# -*- coding: utf-8 -*-
"""炼器模块离线单测：保底规则、品质同源、灵蕴估算、降级与页面渲染。"""
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

from app.page.styles import QUALITY_NAMES as ITEM_QUALITY_NAMES
from app.modules.forge import SCHEMA, build as build_module, empty, summary
from app.modules.forge.build import FORGE_QUALITY_NAMES, build_forge
from app.modules.forge.scan import item_quality_name, scan_forge


def _meta():
    return {
        "qualities": ["白", "绿", "蓝", "紫", "橙"],  # 旧快照残留值也不应污染品质名
        "slots": {"1": "攻击"},
        "elements": {"1": "金", "2": "木"},
        "realms": {"1": "炼气期", "2": "筑基期"},
        "attributes": {"2": "攻击"},
        "score_tiers": [{"id": 1, "name": "凡阶"}, {"id": 2, "name": "玄阶"}],
        "materials": {
            "91001": {"name": "金精砂", "element": 1, "spirit": 20, "quality": 0, "realm": 1},
            "91002": {"name": "金精砂二", "element": 1, "spirit": 10, "quality": 1, "realm": 1},
            "91003": {"name": "木灵草", "element": 2, "spirit": 15, "quality": 0, "realm": 1},
        },
        "items": {
            "92001": ["青锋剑", 3, 1],
            "91001": ["金精砂", 0, 1],
            "91002": ["金精砂二", 1, 1],
        },
        "affix_pool": {
            "10010": {"text": "攻击+{0}", "quality": 0, "pool": 1001, "min": 1, "max": 2},
            "10011": {"text": "攻击+{0}%", "quality": 3, "pool": 1001, "min": 5, "max": 8},
            "10012": {"text": "暴击+{0}%", "quality": 4, "pool": 2002, "min": 6, "max": 9},
        },
        "pity": [
            {"realm": 1, "quality": 3, "count": 10},
            {"realm": 1, "quality": 4, "count": 50},
            {"realm": 2, "quality": 3, "count": 20},
        ],
        "levels": [
            {"level": 1, "title": "学徒", "exp": 100, "true_fire": 50},
            {"level": 2, "title": "熟手", "exp": 0, "true_fire": 80},
        ],
        "talents": [{"id": 1, "name": "聚灵"}],
        "prototypes": [{
            "id": 90001, "name": "青锋剑器胚", "realm": 2, "slot": 1, "board": 5,
            "need": [{"e": 1, "v": 2}], "rec_total": 40,
            "effects": [{"e": 1, "energy": 10, "mat": 91001, "mat_name": "金精砂",
                         "count": 1, "pool": 1001}],
            "tiers": [{"t": 1, "min": 10, "out": 92001, "out_name": "青锋剑",
                       "attrs": [[2, 5]]}],
        }],
    }


def _save(alchemy=None, bag_items=None):
    return {"playerModel": {
        "alchemy": alchemy if alchemy is not None else {},
        "bag": {"items": [[i, e] for i, e in enumerate(bag_items or [])]},
    }}


def test_quality_names_same_source_as_item_quality_dict():
    assert FORGE_QUALITY_NAMES == list(ITEM_QUALITY_NAMES)
    assert SCHEMA == 23
    assert item_quality_name(0) == ITEM_QUALITY_NAMES[0]
    assert item_quality_name(len(ITEM_QUALITY_NAMES) - 1) == ITEM_QUALITY_NAMES[-1]
    assert item_quality_name(len(ITEM_QUALITY_NAMES) + 2) == str(len(ITEM_QUALITY_NAMES) + 2)
    assert item_quality_name(-1) == ""
    assert item_quality_name(None) == ""


def test_pity_remaining_and_trigger_boundary():
    alchemy = {"alchemy_wash_pity_counters": [
        {"realm_id": 1, "artifact_quality_id": 3, "count": 7},
        {"realm_id": 1, "artifact_quality_id": 4, "count": 50},
    ]}
    rows = scan_forge(_save(alchemy), _meta())
    pity = {(r["realm"], r["quality"]): r for r in rows["pity"]}
    # 计数 7 / 10：第 8、9 次不触发，第 10 次触发 -> 还需 3 次，下一次尚不必出。
    assert pity[(1, 3)]["left"] == 3 and pity[(1, 3)]["next"] is False
    # 计数已达上限（低品质池未触发保留），下一次洗练必触发。
    assert pity[(1, 4)]["left"] == 0 and pity[(1, 4)]["next"] is True
    # 无记录档位按 0 起算。
    assert pity[(2, 3)]["count"] == 0 and pity[(2, 3)]["left"] == 20
    assert rows["has_wash_counter"] is True
    # 品质名与 ITEM_QUALITY_DICT 同源，而非旧快照里的「紫 / 橙」。
    assert pity[(1, 3)]["quality_name"] == "绝品"
    assert pity[(1, 4)]["quality_name"] == "仙品"

    # 计数为 total - 1 时下一次洗练即触发。
    alchemy2 = {"alchemy_wash_pity_counters": [{"realm_id": 1, "affix_quality_id": 3, "count": 9}]}
    rows2 = scan_forge(_save(alchemy2), _meta())
    p2 = rows2["pity"][0]
    assert (p2["left"], p2["next"]) == (1, True)


def test_pity_empty_counter_field_and_dynamic_tiers():
    rows = scan_forge(_save({}), _meta())
    assert rows["has_wash_counter"] is False
    assert all(r["count"] == 0 for r in rows["pity"])
    # 配置新增档位（非硬编码 3/4）自动出现；count<=0 的行不展示。
    meta = _meta()
    meta["pity"].append({"realm": 1, "quality": 1, "count": 5})
    meta["pity"].append({"realm": 1, "quality": 2, "count": 0})
    rows2 = scan_forge(_save({}), meta)
    qs = [r["quality"] for r in rows2["pity"] if r["realm"] == 1]
    assert 1 in qs and 2 not in qs


def test_artifact_realm_from_item_and_pool_filter():
    bag = [{"item_id": 92001, "count": 1, "alchemy_proto_item_id": 90001,
            "alchemy_affixes": [{"config_id": 10010, "value": 3.0, "slot_index": 0}],
            "pending_alchemy_affixes": [{"config_id": 99999, "value": None}]}]
    rows = scan_forge(_save({}, bag), _meta())
    art = rows["artifacts"][0]
    # 法宝物品 cultivateRealm=1，优先于器胚 realm=2（对应 Wash 读 TbItem.cultivateRealm）。
    assert art["realm"] == 1
    # 器胚 wash pool=1001 只含品质 0/3 -> 只显示该池可触发的品质 3 保底。
    assert [p["quality"] for p in art["pity"]] == [3]
    assert art["affixes"][0]["text"] == "攻击+3"
    assert art["affixes"][0]["raw"] is True
    assert art["affixes"][1]["pending"] is True
    assert art["affixes"][1]["raw"] is False
    assert "99999" not in art["affixes"][1]["text"] and "#" not in art["affixes"][1]["text"]


def test_unknown_ids_fallback_and_zero_stack_count():
    meta = _meta()
    bag = [
        {"item_id": 91001, "count": 0},          # 0 件不应被当成 1 件
        {"item_id": 777777, "count": 1, "alchemy_proto_item_id": 888888,
         "alchemy_attrs": [[8888, 4]]},          # 未识别物品/器胚/属性不得泄露编号
    ]
    rows = scan_forge(_save({}, bag), meta)
    assert rows["materials"] == []
    assert rows["embryos"] == []
    art = rows["artifacts"][0]
    assert art["name"] == "未识别物品"
    assert art["attrs"] == [["未识别属性", 4]]
    assert art["realm_name"] == "未识别境界"
    visible_text = json.dumps({"name": art["name"], "attrs": art["attrs"],
                               "affixes": art["affixes"], "pity": art["pity"]}, ensure_ascii=False)
    assert "777777" not in visible_text and "888888" not in visible_text and "8888" not in visible_text


def test_reach_recommended_spirit_matches_game_greedy_rule():
    # 需求金 2 件，推荐总灵性 40。背包：2 件 20 灵性 + 10 件 10 灵性（并持有器胚 90001）。
    # 游戏按单件灵性升序取前 2 件 -> 10+10=20 < 40，不可达。
    bag_low = [{"item_id": 90001, "count": 1}, {"item_id": 91001, "count": 2}, {"item_id": 91002, "count": 10}]
    rows_low = scan_forge(_save({}, bag_low), _meta())
    assert rows_low["embryos"][0]["reach_spirit"] == 20
    assert rows_low["embryos"][0]["can_reach"] is False

    # 只有高灵性材料时可达。
    rows_high = scan_forge(_save({}, [{"item_id": 90001, "count": 1}, {"item_id": 91001, "count": 5}]), _meta())
    assert rows_high["embryos"][0]["reach_spirit"] == 40
    assert rows_high["embryos"][0]["can_reach"] is True

    # 完全无该五行材料 -> used==0 直接不可达。
    rows_none = scan_forge(_save({}, [{"item_id": 90001, "count": 1}, {"item_id": 91003, "count": 99}]), _meta())
    assert rows_none["embryos"][0]["can_reach"] is False


def test_level_normalization_and_empty_save():
    rows = scan_forge(_save({"alchemy_level": 0}), _meta())
    assert rows["level"] == 1 and rows["level_title"] == "学徒" and not rows["is_max_level"]
    rows_max = scan_forge(_save({"alchemy_level": 99}), _meta())
    assert rows_max["level"] == 2 and rows_max["is_max_level"] is True
    assert scan_forge({}, {})["pity"] == []
    assert scan_forge(None, None)["level"] >= 0
    assert isinstance(summary({"rows": rows}), str)
    assert build_module is build_forge
    assert empty()["qualities"] == list(ITEM_QUALITY_NAMES)


def _tables_for_build():
    return {
        "tbitem": [
            {"id": 90001, "itemName": {"zh-Hans": "青锋剑器胚"}, "quality": 1, "cultivateRealm": 1},
            {"id": 92001, "itemName": {"zh-Hans": "青锋剑"}, "quality": 3, "cultivateRealm": 1},
            {"id": 91001, "itemName": {"zh-Hans": "金精砂"}, "quality": 0, "cultivateRealm": 1},
        ],
        "tbattribute": [{"id": 2, "name": {"zh-Hans": "攻击"}}],
        "tbelement": [{"id": 1, "element_name": {"zh-Hans": "金"}}],
        "tbalchemylayout": [{"id": 1, "blocked_cells": [{"x": 0, "y": 1}], "bonus_cells": []}],
        "tbalchemymaterial": [{"id": 91001, "element_type": 1, "spirit_value": 20}],
        "tbalchemylevel": [{"level": 1, "title": "学徒", "required_exp": 10, "true_fire_base": 50}],
        "tbalchemytalent": [{"id": 1, "name": "聚灵", "desc": "desc", "required_level": 1}],
        "tbalchemyscoretier": [{"id": 1, "name": {"zh-Hans": "凡阶"}}],
        "tbalchemywashpity": [
            {"realm_id": 1, "affix_quality_id": 4, "pity_count": 50},
            {"realm_id": 1, "affix_quality_id": 3, "pity_count": 10},
        ],
        "tbalchemyartifactaffixpool": [{"id": 10010, "pool_id": 1001, "quality_id": 3,
                                        "attribute_id": 2, "desc": "攻击+{0}"}],
        "tbalchemyprototype": [{
            "id": 90001, "board_size": 5, "board_layout_id": 1, "slot_type": 1,
            "effects": [{"effect_type": 2, "effect_id": 1001, "element_type": 1,
                         "required_energy": 10, "material_id": 91001, "material_count": 1, "sort": 1}],
            "score_tiers": [{"tier_id": 1, "score_min": 10, "output_item_id": 92001, "attributes": []}],
        }],
        "tbcultivaterealm": [{"id": 1, "realm_name": {"zh-Hans": "炼气期"}}],
    }


def test_build_output_schema_and_qualities():
    built = build_forge(_tables_for_build())
    assert built["qualities"] == list(ITEM_QUALITY_NAMES)
    assert built["prototypes"][0]["effects"][0]["pool"] == 1001
    assert [(r["quality"]) for r in built["pity"]] == [3, 4]
    assert build_forge(_tables_for_build()) == built


@pytest.mark.skipif(shutil.which("node") is None, reason="node 不可用")
def test_view_js_offline_render_and_node_check():
    view_path = Path(__file__).with_name("view.js")
    subprocess.run(["node", "--check", str(view_path)], check=True)
    st = scan_forge(_save({"alchemy_level": 1}, [
        {"item_id": 92001, "count": 1, "alchemy_proto_item_id": 90001, "alchemy_tier_id": 1,
         "alchemy_score": 20, "alchemy_affixes": [{"config_id": 10010, "value": 2}]},
        {"item_id": 91001, "count": 3},
    ]), _meta())
    m = dict(_meta())
    m["rows"] = st
    m["catalog"] = _meta()["prototypes"]
    # catalog 需要完整字段供渲染
    m["catalog"] = [{
        "id": 90001, "name": "青锋剑器胚", "realm": 1, "slot": 1, "board": 5,
        "blocked": [], "bonus": [], "need": [{"e": 1, "v": 2}],
        "rec": [{"e": 1, "v": 40}], "rec_total": 40, "energy": 10,
        "effects": [{"e": 1, "energy": 10, "mat_name": "金精砂", "count": 1}],
        "tiers": [{"t": 1, "min": 10, "out_name": "青锋剑", "attrs": [[2, 5]]}],
    }]
    harness = r"""
const fs=require('fs');
const viewSrc=fs.readFileSync(process.argv[2],'utf8');
const qualityNames=%s;
global.window={XY_LANG:'zh'};
global.DATA={modules:{forge:%s}};
global.QUALITY_NAMES=qualityNames;
global.qName=q=>{const v=parseInt(q,10);if(!isFinite(v)||v<0)return '';return qualityNames[v]||String(v)};
global.qClass=(q,prefix,max)=>{let v=parseInt(q,10);if(!isFinite(v)||v<0)v=0;return (prefix||'q')+Math.min(v,5)};
global.esc=v=>String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
global.sourceHtml=()=>'';
global.uniq=a=>[...new Set(a)].sort((x,y)=>Number(x)-Number(y));
global.store={get:(k,d)=>d,set:()=>{}};
const els={};
function el(id){return els[id]||(els[id]={id,innerHTML:'',value:'',textContent:'',dataset:{},tagName:'DIV'});}
global.$=el;
global.document={getElementById:el,querySelectorAll:()=>[]};
eval(viewSrc);
window.PROGRESS_VIEWS['forge']();
const html=els.forge.innerHTML;
const out={html, slotChips:els.fgslot.innerHTML, count:els.fgcount.textContent};
console.log(JSON.stringify(out));
""" % (json.dumps(ITEM_QUALITY_NAMES, ensure_ascii=False), json.dumps(m, ensure_ascii=False))
    with tempfile.TemporaryDirectory() as tmp:
        script = Path(tmp) / "render_forge.js"
        script.write_text(harness, encoding="utf-8")
        proc = subprocess.run(["node", str(script), str(view_path)], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert proc.returncode == 0, proc.stderr
    out = json.loads(proc.stdout)
    html = out["html"]
    # 保底分区排在首屏最前且默认展开
    assert html.index('id="fg-pity"') < html.index('id="fg-my-artifact"')
    assert '<details class="fzone" id="fg-pity" open>' in html
    assert "再洗" in html
    # 部位筛选按钮携带 slot id 而非中文标签
    assert 'data-slot="1"' in out["slotChips"] and 'data-slot="攻击"' not in out["slotChips"]
    # 不出现内部编号兜底
    assert "境界 99" not in html and "属性 888" not in html
