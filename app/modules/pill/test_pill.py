# -*- coding: utf-8 -*-
"""炼丹模块离线测试：盘面连通/单向门规则、妖丹消耗、降级文案与视图状态保持。"""
import json
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

import pytest

import importlib

from . import SCHEMA

build = importlib.import_module("app.modules.pill.build")
scan = importlib.import_module("app.modules.pill.scan")


def _pack_map(cols, rows, runs, pois):
    raw = bytearray()
    raw += struct.pack("<4sH5i", b"ACMP", 4, cols * rows, 20, cols, rows, len(runs))
    for value, count in runs:
        raw += struct.pack("<BH", value, count)
    raw += struct.pack("<i", len(pois))
    for p in pois:
        # id, type, element, tier, effect, recipe, x, y, rewardCfg, rewardQuality, portalCfg
        raw += struct.pack("<iBBBiiiiiBi", *p)
    raw += struct.pack("<i", 0)  # trajectories
    raw += struct.pack("<i", 0)  # pool
    return bytes(raw)


def _poi(pid, ptype, x, y, cfg=0):
    return [pid, ptype, 1, 1, 0, 0, x, y, 0, 0, cfg]


# 5 行盘面：第 1、3 行为山（type 1），分成 0（顶）、2（中）、4（底）三个连通块
_MOUNTAIN_RUNS = [[0, 10], [1, 10], [0, 10], [1, 10], [0, 10]]


def test_walk_components_one_way_direction_and_two_way():
    # 中心 (5,2) 在中间块；cfg 201 单向：入口在中间块、出口在顶块 → 中间块可达顶块，顶块不可反走
    pois = [_poi(1, 5, 100, 40, 201), _poi(2, 6, 40, 0, 201)]
    main, poi_comps, r_one = build._walk_components(_MOUNTAIN_RUNS, 10, 5, 20, pois, two_way_ids=set())
    assert main == poi_comps[0]  # POI 0 在中心所在中间块
    top_comp = poi_comps[1]      # POI 1（出口）在顶块
    assert str(top_comp) in r_one and len(r_one[str(top_comp)]) == 1
    assert r_one[str(top_comp)][0][:5] == [201, 100, 40, 40, 0]  # 从入口(100,40)到出口(40,0)

    # 翻转门：入口在顶块(100,0)、出口在中间块(40,40)，中间块（出发块）只能反向走 → 单向不可达、双向可达
    pois2 = [_poi(1, 5, 100, 0, 201), _poi(2, 6, 40, 40, 201)]
    _, pc2, r_blocked = build._walk_components(_MOUNTAIN_RUNS, 10, 5, 20, pois2, two_way_ids=set())
    top_comp2 = pc2[0]
    assert str(top_comp2) not in r_blocked
    _, pc3, r_two = build._walk_components(_MOUNTAIN_RUNS, 10, 5, 20, pois2, two_way_ids={201})
    rev = r_two[str(top_comp2)][0]
    assert rev[:5] == [201, 40, 40, 100, 0]  # 从对端出口启动 → 落在入口端（ISIL GetPortalOtherEnd）


def test_walk_components_center_mountain_fallback():
    # 让中心行（第 2 行）整行为山，中心格 comp=-1 时应回退到最近可通行连通块
    runs = [[0, 20], [1, 10], [0, 20]]
    main, comps, routes = build._walk_components(runs, 10, 4, 20, [], two_way_ids=set())
    assert main >= 0 and str(main) in routes


def test_build_pill_map_cost_keeps_any_yaodan(monkeypatch):
    runs = [[0, 10], [1, 10], [0, 10]]
    pois = [_poi(1, 5, 40, 0, 301), _poi(2, 6, 40, 40, 301)]
    blob = _pack_map(10, 3, runs, pois)
    monkeypatch.setattr(build, "extract_pill_maps", lambda inspection: {"default": blob})
    tables = {
        "tbpillportal": [
            {"id": 301, "name": "断金渡", "element": 1, "two_way": False,
             "cost_item_id": 0, "cost_count": 1, "desc": "单向"},
            {"id": 302, "name": "指定门", "element": 1, "two_way": True,
             "cost_item_id": 190000, "cost_count": 2, "desc": "双向"},
        ],
        "tbitem": [{"id": 190000, "itemName": "玄锋妖丹"}],
    }
    data = build.build_pill_map(tables, {})
    mp = data["maps"][0]
    # ResolvePortalCost：cost_count>0 且 cost_item_id=0 时消耗任意妖丹 ×cost_count，旧逻辑误清 0 报「无需妖丹」
    assert mp["portals"]["301"][5] == 1
    assert mp["portals"]["301"][2] is False
    assert mp["portals"]["302"][5] == 2 and mp["portals"]["302"][4] == "玄锋妖丹"


def test_build_pill_secret_portal_fields(monkeypatch):
    monkeypatch.setattr(build, "build_realms", lambda t: {"0": "凡人", "2": "筑基期"})
    tables = {
        "tbitem": [{"id": 900, "itemName": "玄髓骨"}],
        "tbpilllevel": [], "tbpillfurnace": [], "tbcultivaterealm": [],
        "tbpillherb": [{"id": 77, "name": "玄髓骨药草", "tier": 1, "element": 1, "item_id": 900}],
        "tbpillrecipe": [{"id": 1001, "name": "金元丹", "tier": 1, "element": 1,
                          "desc": "金", "main_effects": []}],
        "tbpillsecretportal": [{
            "id": 2001, "name": "金行遁点", "key": "SA_2_JIN", "destination_realm": 2,
            "min_furnace": 3, "description": "附近可探索「金元丹」与「未收录丹」。",
            "unlock_hint": "达到筑基境界后自动解锁", "condition_text": "解锁：筑基境界",
            "enabled": True, "destination_x": 2935, "destination_y": 3903,
            "cost_herb_id": 77, "cost_count": 5,
        }],
    }
    out = build.build_pill(tables)
    p = out["portals"][0]
    assert (p["x"], p["y"]) == (2935, 3903) and p["condition"] == "解锁：筑基境界"
    assert p["enabled"] is True and p["cost"]["name"] == "玄髓骨药草"
    assert p["mentions"][0] == {"name": "金元丹", "recipe_id": 1001}
    assert p["mentions"][1]["recipe_id"] is None
    assert SCHEMA >= 23


def test_scan_unknown_fallbacks_and_enrich():
    meta = {"recipes": [{"id": 1, "name": "回元散", "tier": 1, "element": 3}],
            "herbs": [{"id": 10, "name": "回元草"}], "realms": {}, "phases": {}}
    obj = {"playerModel": {"refining_pills": {}, "pill_recipe_manual": {"alchemy_recipe_manual_entries": {
        "a": {"alchemy_recipe_manual_entry_recipe_id": 1, "alchemy_recipe_manual_entry_herb_stats": {"10": 2, "999999": 1}},
        "b": {"alchemy_recipe_manual_entry_recipe_id": 888888},
    }}}}
    rows = scan.scan_pill(obj, meta, {"maps": []})
    m1 = next(r for r in rows["manual"] if r["id"] == 1)
    assert [h[0] for h in m1["herbs"]][-1] == "未识别物品"  # 未知药材不暴露裸 ID
    m2 = next(r for r in rows["manual"] if r["id"] == 888888)
    assert m2["name"] == "未识别丹方"
    mod = scan.enrich({"rows": rows}, meta, ({}, {"label": "内置快照"}))
    assert mod["meta"] is meta


def _node_harness(module_payload):
    return r"""
const fs=require('fs');
const viewSrc=fs.readFileSync(process.argv[2],'utf8');
global.window={XY_LANG:'zh'};
global.DATA={modules:{pill:%s}};
global.esc=v=>String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
global.sourceHtml=()=>'';
global.qName=q=>{const names=['凡品','下品','中品','上品','极','圣品'];const v=parseInt(q,10);return names[v]||String(v)};
const mem={};
global.store={get:(k,d)=>Object.prototype.hasOwnProperty.call(mem,k)?JSON.parse(JSON.stringify(mem[k])):d,set:(k,v)=>{mem[k]=v}};
class El{
 constructor(id){this.id=id||'';this.innerHTML='';this.value='';this.textContent='';this.style={};this.dataset={};this.children=[];this.attrs={};this.open=false;this.listeners={};this._qs={};this._cls=new Set();
  const self=this;this.classList={add:c=>self._cls.add(c),remove:c=>self._cls.delete(c),contains:c=>self._cls.has(c),toggle:(c,f)=>{const on=f===undefined?!self._cls.has(c):!!f;if(on)self._cls.add(c);else self._cls.delete(c);return on}};}
 get firstChild(){return this.children[0]||null}
 setAttribute(k,v){this.attrs[k]=String(v);if(k==='open')this.open=true}
 getAttribute(k){return this.attrs[k]===undefined?null:this.attrs[k]}
 appendChild(c){this.children.push(c);c.parentElement=this;return c}
 removeChild(c){this.children=this.children.filter(x=>x!==c);return c}
 addEventListener(t,fn){(this.listeners[t]=this.listeners[t]||[]).push(fn)}
 querySelector(s){return this._qs[s]||(this._qs[s]=new El(s))}
 querySelectorAll(){return []}
 getContext(){return {createImageData:(w,h)=>({data:new Uint8ClampedArray(w*h*4)}),putImageData(){}}}
 getBoundingClientRect(){return {left:0,top:0,width:100,height:100}}
 closest(){return null}
 scrollIntoView(){global.__scrollIntoViewCalls=(global.__scrollIntoViewCalls||0)+1}
}
const ids={};
global.__scrollIntoViewCalls=0;
function el(id){if(!ids[id]){ids[id]=new El(id);if(id==='pillmap')ids[id].parentElement=el('mapbox');}return ids[id]}
global.$=el;
global.document={createElementNS:(ns,tag)=>new El(tag),createElement:tag=>new El(tag),getElementById:el,querySelector:()=>null,querySelectorAll:()=>[]};
eval(viewSrc);
const api=window.PROGRESS_VIEWS.pill;
api();
const out={listHtml:el('pilllist').innerHTML, initialInfo:el('pillinfo').innerHTML};
// 点未识别传送口 POI（data-id=16）：验证妖丹数量与单向入口文案
const side=document.getElementById('pill').querySelector('.pill-side');
side.listeners.click.forEach(fn=>fn({target:{closest:s=>s==='[data-id]'?{dataset:{id:'16'},classList:{contains:()=>true}}:null}}));
out.portalInfo=el('pillinfo').innerHTML;
// 触发一次搜索「回复」并点击首个命中（模拟事件委托）
const q=el('pillq');q.oninput({target:{value:'回复'}});
out.hitsAfterQuery=el('pillhits').innerHTML;
el('pillhits').onclick({target:{closest:s=>s==='[data-hit]'?{dataset:{hit:'0'}}:null}});
out.infoAfterHitClick=el('pillinfo').innerHTML;
// 展开高级筛选并模拟同步重渲
const cond=el('pillcond');cond.open=true;
if(cond.listeners.toggle)cond.listeners.toggle.forEach(f=>f());
api();
out.hostAfterSync=el('pill').innerHTML;
out.infoAfterSync=el('pillinfo').innerHTML;
out.scrollIntoViewCalls=global.__scrollIntoViewCalls;
console.log(JSON.stringify(out));
""" % json.dumps(module_payload, ensure_ascii=False)


def test_view_js_offline_search_priority_fallback_cost_and_sync():
    if not shutil.which("node"):
        pytest.skip("node not available")
    # POI 16 使用 portal cfg 900（cost_item_id 为空、cost_count=1 → 任意妖丹 ×1）
    recipes = {"1": {"n": "回气散", "t": 1, "e": 3, "d": "使用后回复气血10%", "x": 10, "g": [1, 2, 3], "s": 1, "tm": 5, "m": 0},
               "2": {"n": "养元丹", "t": 2, "e": 1, "d": "回复灵力", "x": 10, "g": [1, 2, 3], "s": 1, "tm": 5, "m": 0}}
    effects = {"11": ["聚灵", 1, 1, "回复效果增强", 5, 0, 1, "灵力回复"]}
    pois = [
        [10, 1, 1, 1, 11, -1, 200, 200, 0, 0, 0],  # 属性点（也含「回复」）
        [11, 2, 3, 1, 0, 0, 300, 300, 0, 0, 0],     # pool[0]='1' 回气散
        [12, 2, 1, 2, 0, 1, 400, 400, 0, 0, 0],     # pool[1]='2' 养元丹
        [13, 2, 1, 1, 0, 2, 500, 500, 0, 0, 0],     # pool[2]='404' 未知丹方
        [14, 1, 1, 1, 999, -1, 600, 600, 0, 0, 0],  # 未知药效 effect=999
        [15, 4, 1, 1, 0, 0, 700, 700, 8888, 1, 0],  # 未知奖励 rewardCfg=8888
        [16, 5, 1, 1, 0, 0, 800, 800, 0, 0, 900],   # 传送口 portalCfg=900
    ]
    mp = {"name": "default", "cols": 50, "rows": 50, "tile_size": 20, "main": 0,
          "runs": [[0, 2500]], "pois": pois, "comps": [0] * len(pois),
          "pool": ["1", "2", "404"], "recipes": recipes, "effects": effects,
          "rewards": {"1": ["灵石", 1, 1, "奖励", 1, 2]}, "herbs": {"5": "草药"},
          "portals": {"900": ["断金渡", 1, False, "单向", "", 1]}, "trajectories": []}
    payload = {"rows": {"level": 1, "exp": 0, "furnace": 1, "current_furnace": 1,
                        "manual": [], "consumed": [], "map": {"maps": [mp]}, "fog": {}},
               "meta": {"portals": [], "realms": {}}}
    with tempfile.TemporaryDirectory() as tmp:
        script = Path(tmp) / "pill_view_test.js"
        script.write_text(_node_harness(payload), encoding="utf-8")
        proc = subprocess.run(["node", str(script), str(Path(__file__).with_name("view.js"))],
                              capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert proc.returncode == 0, proc.stderr
    out = json.loads(proc.stdout)
    # 列表降级文案不含内部编号（丹方 404 / 药效 999 / 奖励 8888）
    lst = out["listHtml"]
    assert "未识别丹方" in lst and "未识别属性" in lst and "未识别物品" in lst
    for leak in ("404", "999", "8888"):
        assert leak not in lst
    # 传送口 cost_item_id=0、cost_count=1 → 显示「任意妖丹 ×1」，单向入口标识正确
    assert "任意妖丹" in out["portalInfo"] and "×1" in out["portalInfo"]
    assert "单向入口" in out["portalInfo"] and "900" not in out["portalInfo"]
    # 功效/文字搜索：丹方本体在属性点之前
    hits = out["hitsAfterQuery"]
    assert hits.index("回气散") < hits.index("聚灵")
    # 点击命中后重渲（模拟同步）：详情保持同一对象、筛选折叠状态保持、0 scrollIntoView
    assert out["infoAfterHitClick"] == out["infoAfterSync"]
    assert out["scrollIntoViewCalls"] == 0
    assert 'id="pillcond" open' in out["hostAfterSync"]
