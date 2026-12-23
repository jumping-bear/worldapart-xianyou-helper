# -*- coding: utf-8 -*-
"""赌石模块离线单测：价值公式/抽样口径/报价状态/防剧透/视图交互与布局顺序。"""
import importlib
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

B = importlib.import_module("app.modules.gamble.build")
S = importlib.import_module("app.modules.gamble.scan")


def _tables():
    flesh = [
        {"id": 1, "name": "白肉", "short_name": "浊白", "base_value": 585, "anchor_ratio": 0.8},
        {"id": 2, "name": "绿肉", "short_name": "温绿", "base_value": 1150, "anchor_ratio": 0.8},
    ]
    return {
        "tbitem": [
            {"id": 930101, "itemName": {"zh-Hans": "测试璞石·稳"}, "price": 500, "quality": 0, "saleFixRatio": 1},
            {"id": 930102, "itemName": {"zh-Hans": "测试璞石·冲"}, "price": 500, "quality": 0, "saleFixRatio": 1},
            {"id": 930111, "itemName": {"zh-Hans": "专属测试石"}, "price": 500, "quality": 0, "saleFixRatio": 1},
            {"id": 930201, "itemName": {"zh-Hans": "蓝璞石·稳"}, "price": 2000, "quality": 2, "saleFixRatio": 1},
            {"id": 90031, "itemName": {"zh-Hans": "测试器胚"}, "price": 500},
        ],
        "tbgamblestonerawtemplate": [
            {"item_id": 930101, "quality": 1, "shape": 1, "base_price": 500, "price_factor": 1,
             "flesh_quality_weights": [100, 0, 0, 0, 0], "crack_count_weights": [100, 0, 0, 0, 0],
             "crack_type_weights": [70, 30, 0], "bloom_count_weights": [0, 100, 0, 0, 0, 0], "buy_offer_rule_id": 1},
            {"item_id": 930102, "quality": 1, "shape": 2, "base_price": 500, "price_factor": 1,
             "flesh_quality_weights": [100, 0, 0, 0, 0], "crack_count_weights": [0, 100, 0, 0, 0],
             "crack_type_weights": [0, 100, 0], "bloom_count_weights": [0, 0, 100, 0, 0, 0], "buy_offer_rule_id": 1},
            {"item_id": 930111, "quality": 1, "shape": 1, "base_price": 500, "price_factor": 1,
             "flesh_quality_weights": [100, 0, 0, 0, 0], "crack_count_weights": [100, 0, 0, 0, 0],
             "crack_type_weights": [100, 0, 0], "bloom_count_weights": [0, 100, 0, 0, 0, 0]},
            {"item_id": 930201, "quality": 3, "shape": 1, "base_price": 2000, "price_factor": 1.1,
             "flesh_quality_weights": [0, 100, 0, 0, 0], "crack_count_weights": [100, 0, 0, 0, 0],
             "crack_type_weights": [70, 30, 0], "bloom_count_weights": [0, 100, 0, 0, 0, 0]},
        ],
        "tbgamblestonefleshquality": flesh,
        # 故意非 id 升序：crack_type_weights 必须对齐配置 DataList 顺序。
        "tbgamblestonecrack": [
            {"id": 403, "name": {"zh-Hans": "贯穿裂"}, "base_loss": 0.7},
            {"id": 401, "name": {"zh-Hans": "细裂"}, "base_loss": 0.3},
            {"id": 402, "name": {"zh-Hans": "叉裂"}, "base_loss": 0.5},
        ],
        "tbgamblestonebloom": [
            {"id": 201, "name": {"zh-Hans": "赤丝"}, "floor_add": 0, "ratio_add": 0.18, "w_white": 100, "w_green": 0,
             "w_blue": 100, "w_purple": 0, "w_orange": 0},
            {"id": 202, "name": {"zh-Hans": "云脉"}, "floor_add": 0, "ratio_add": 0.2, "w_white": 100, "w_green": 100,
             "w_blue": 0, "w_purple": 0, "w_orange": 0},
            {"id": 301, "name": {"zh-Hans": "测试天成"}, "floor_add": 0, "ratio_add": 0, "is_legend": True,
             "legend_factor": 2.0, "legend_floor": 500, "w_white": 5, "w_green": 5, "w_blue": 5, "w_purple": 5, "w_orange": 5},
        ],
        "tbgamblestoneembryoexchangeband": [
            {"id": 1, "name": "低档价格带", "allowed_stone_quality_list": [1, 2], "min_value": 500,
             "embryo_id_list": [90031], "embryo_price_list": [500]},
            {"id": 2, "name": "高档价格带", "allowed_stone_quality_list": [1, 2], "min_value": 1500,
             "embryo_id_list": [90031], "embryo_price_list": [1200]},
            {"id": 3, "name": "蓝色单档价格带", "allowed_stone_quality_list": [3], "min_value": 1000,
             "embryo_id_list": [90031], "embryo_price_list": [900]},
            {"id": 11, "name": "专属价格带", "exclusive_stone_item_id": 930111, "min_value": 500,
             "embryo_id_list": [90031], "embryo_price_list": [600]},
        ],
        "tbalchemyprototype": [{"id": 90031, "slot_type": 1, "name": "测试器胚"}],
        "tbgamblestonebuyoffernpc": [
            {"id": 970101, "npc_id": 101, "offer_min_percent": 60, "offer_max_percent": 90},
            {"id": 970102, "npc_id": 101, "offer_min_percent": 60, "offer_max_percent": 90},
            {"id": 970103, "npc_id": 102, "offer_min_percent": 100, "offer_max_percent": 120},
            {"id": 970104, "npc_id": 103, "offer_min_percent": 105, "offer_max_percent": 130},
        ],
        "tbnpcbasecfg": [
            {"id": 101, "npcName": "买家甲", "npcTitle": "商贩"},
            {"id": 102, "npcName": "买家乙", "npcTitle": "掌柜"},
            {"id": 103, "npcName": "买家丙", "npcTitle": "行商"},
            {"id": 201, "npcName": "杂货掌柜", "npcTitle": "杂货铺"},
        ],
        "tbnpcbagrule": [{"npcId": 201, "supplyItemList": [{"itemId": 930101, "rotationGroup": 1, "dealCondId": 0}]}],
        "tbinitialspacenpc": [{"npcId": 201, "spaceId": 10}],
        "tbspace": [{"id": 10, "spaceName": "测试城"}],
        "tbcultivaterealm": [],
        "tbconstants": [{"GAMBLE_STONE_BUY_OFFER_NPC_COOLDOWN_TURNS": 3}],
    }


@pytest.fixture(scope="module")
def meta():
    m = B.build(_tables())
    return m


@pytest.fixture(scope="module")
def save_obj():
    return {"playerModel": {
        "gamble_stone": {
            "stones": {
                "1": {
                    "instance_id": 1, "source_item_id": 930102, "flesh_quality_id": 1,
                    "bloom_ids": [999999, 202], "bloom_seen": [True, False],
                    "crack_ids": [403, 402], "crack_seen": [False, True],
                    "reveal_ratio": 0.2, "seen_flesh": False, "current_value": 300,
                    "buy_offer": {"npc_id": 101, "price": 330, "factor": 1.1, "status": 3, "current_value": 300},
                    "updated_at": 100,
                },
                "2": {
                    "instance_id": 2, "source_item_id": 930101, "flesh_quality_id": 1,
                    "bloom_ids": [999999, 202], "bloom_seen": [False, True],
                    "crack_ids": [], "crack_seen": [], "reveal_ratio": 0.4, "seen_flesh": True,
                    "current_value": 500,
                    "buy_offer": {"npc_id": 101, "price": 550, "factor": 1.1, "status": 0, "current_value": 500},
                    "updated_at": 50,
                },
                "3": {
                    "instance_id": 3, "source_item_id": 999001, "flesh_quality_id": 1,
                    "reveal_ratio": 0.1, "current_value": 100, "updated_at": 80,
                },
                "4": {
                    "instance_id": 4, "source_item_id": 930101, "flesh_quality_id": 1,
                    "bloom_ids": [202], "bloom_seen": [True], "reveal_ratio": 1.0,
                    "seen_flesh": True, "current_value": 702, "exchanged": True,
                    "exchanged_prototype_id": 90031, "updated_at": 90,
                },
            },
            "buy_offer_event_round": 10,
            "buy_offer_npc_cooldown_until_round": {"101": 12, "102": 10},
        },
        "bag": {"items": [[0, {"item_id": 930101, "count": 4}], [1, {"item_id": 930101, "count": 2}]]},
        "behavior_value": {"city_reputes": {"110": 450}},
    }}


@pytest.fixture(scope="module")
def enriched(meta, save_obj):
    scanned = S.scan(save_obj, meta)
    return S.enrich({"rows": scanned}, meta)


# ---------- build / 公式与抽样 ----------

def test_compute_value_uses_flesh_base_not_anchor_ratio():
    flesh = {"id": 1, "base_value": 585, "anchor_ratio": 0.8}
    assert B.compute_value(flesh, [], []) == 585
    # 普通玉纹：max(floor_add, base*ratio_add) 加和后向上取整
    assert B.compute_value(flesh, [{"ratio_add": 0.18, "floor_add": 0}], []) == 691
    # floor_add 大于比例加成时取下限
    assert B.compute_value(flesh, [{"ratio_add": 0.1, "floor_add": 100}], []) == 685
    # price_factor 参与计算
    assert B.compute_value(flesh, [], [], 1.2) == 702


def test_compute_value_crack_floor_and_legend_floor():
    flesh = {"id": 1, "base_value": 100}
    # 四条 70% 折损 -> 0.3^4=0.0081，受游戏最低折后系数 0.15 保底 -> ceil(100*0.15)=15
    cracks = [{"id": 402, "base_loss": 0.7}] * 3 + [{"id": 402, "base_loss": 0.7}]
    assert B.compute_value(flesh, [], cracks) == 15
    # 折后 15*2=30 < 保底 500 -> 500；含贯穿裂(id 403) 时保底减半为 250
    assert B.compute_value(flesh, [], cracks, 1.0) == 15
    low = B.compute_value(flesh, [], [{"id": 403, "base_loss": 0.7}] * 4)
    assert low == 15
    legend = {"is_legend": True, "ratio_add": 0, "legend_factor": 0.2, "legend_floor": 500}
    assert B.compute_value(flesh, [legend], []) == 500
    with_through = B.compute_value(flesh, [legend], [{"id": 403, "base_loss": 0.7}])
    # 贯穿裂让 100*(1-0.7)=30*0.2=6 与 500*0.5=250 取高 -> 250
    assert with_through == 250
    without_through = B.compute_value(flesh, [legend], [{"id": 401, "base_loss": 0.7}])
    assert without_through == 500


def test_sampling_alignment_and_bloom_weight_by_stone_quality():
    crack_rows = [{"id": 403}, {"id": 401}, {"id": 402}]
    rows, weights = B._crack_pool(crack_rows, [0, 100, 0])
    assert [r["id"] for r in rows] == [401] and weights == [100]
    # 玉肉按下标+1 查 id，而非列表位置
    flesh_rows = [{"id": 2}, {"id": 1}]
    import random
    assert B._roll_flesh(random.Random(1), {"flesh_quality_weights": [0, 100]}, flesh_rows)["id"] == 2
    blooms = [{"id": 1, "w_white": 100, "w_green": 0}, {"id": 2, "w_white": 0, "w_green": 100}]
    b_rows, b_w = B._bloom_pool(blooms, 2)
    assert [r["id"] for r in b_rows] == [2] and b_w == [100]


def test_buyers_ranges_not_clamped_to_100(meta):
    by_id = {b["id"]: b for b in meta["buyers"]}
    assert (by_id[101]["offer_min"], by_id[101]["offer_max"], by_id[101]["variants"]) == (60, 90, 2)
    assert (by_id[102]["offer_min"], by_id[102]["offer_max"]) == (100, 120)
    assert (by_id[103]["offer_min"], by_id[103]["offer_max"]) == (105, 130)
    assert [r["id"] for r in meta["cracks"]] == [403, 401, 402]
    assert all("sale_ratio" in t for t in meta["templates"])


# ---------- scan / enrich 存档口径 ----------

def test_stale_offers_filtered_and_factor_percent(meta, enriched):
    stones = {s["instance_id"]: s for s in enriched["rows"]["stones"]}
    # status=3（结束/取消）报价不再展示
    assert stones[1]["buy_offer"] is None
    offer = stones[2]["buy_offer"]
    assert offer and offer["price"] == 550 and offer["percent"] == 110.0
    assert offer["npc_name"] == "买家甲"
    assert stones[4]["exchanged"] and stones[4]["exact_value"] == 702
    # 有有效报价的进行中石头排在无报价之前，已兑换最后
    order = [s["instance_id"] for s in enriched["rows"]["stones"]]
    assert order.index(2) < order.index(1) < order.index(4)


def test_seen_flags_align_original_indices(enriched):
    stones = {s["instance_id"]: s for s in enriched["rows"]["stones"]}
    # 未知 bloom 999999 在前且 seen=True，不能串到后一个 202 上
    assert stones[1]["seen_blooms"] == []
    assert stones[1]["seen_cracks"] and [c["id"] for c in stones[1]["seen_cracks"]] == [402]
    # bloom_seen=[False, True] -> 只有 202 可见
    assert [b["id"] for b in stones[2]["seen_blooms"]] == [202]
    # 未知模板实例不被静默丢弃，名称按降级文案
    assert stones[3]["name"] == "未识别璞石"
    assert stones[3]["quality"] == 0


def test_non_spoiler_fields_do_not_leak_exact_value(enriched):
    for s in enriched["rows"]["stones"]:
        odds_p50 = (s.get("odds") or {}).get("p50") or s.get("current_value")
        expected_next = next((b for b in s["bands"] if odds_p50 < b["min_value"]), None)
        assert (s["next_band"] or {}).get("id") == (expected_next or {}).get("id")
        for b in s["bands"]:
            assert b["hit"] == (s["current_value"] >= b["min_value"])
            assert b["exact_hit"] == (s["exact_value"] is not None and s["exact_value"] >= b["min_value"])
        if s["advice"]:
            assert not re.search(r"#\d+", s["advice"]["text"])


def test_fully_revealed_advice_and_direct_price(meta):
    # 已完全解开但报价低于直接出售参考时，建议拒绝改用直接出售，不再说“继续开石”
    stone = {
        "reveal_ratio": 1.0, "current_value": 800, "direct_price": 800, "exchanged": False,
        "buy_offer": {"price": 600, "npc_name": "买家甲"}, "bands": [],
    }
    advice = S._advice(stone, [], 800, exact=True)
    assert "直接出售" in advice["text"] and "继续开石" not in advice["text"]
    no_offer_low = S._advice({"reveal_ratio": 1.0, "current_value": 300, "direct_price": 300}, meta["bands"][:1], 300, exact=True)
    # 用低于最低门槛的 estimate 触发 no-band
    low_band = [{"id": 1, "name": "低档", "min_value": 500}]
    no_band = S._advice({"reveal_ratio": 1.0, "current_value": 300, "direct_price": 300}, low_band, 300, exact=True)
    assert "未达最低" in no_band["text"] and "边角料" not in no_band["text"]
    assert no_offer_low is not None


def test_cooldown_boundary_matches_game_isil(enriched):
    buyers = {b["id"]: b for b in enriched["buyers"]}
    # until=12 > event_round=10 -> 剩余 2；until=10 == event_round -> 游戏 event_round>=until 即可来访
    assert buyers[101]["cooldown_left"] == 2
    assert buyers[102]["cooldown_left"] == 0 and buyers[102]["cooldown_until"] == 0
    assert enriched["rows"]["summary"]["active_offers"] == 1


def test_old_snapshot_meta_compatible(meta, save_obj):
    import copy
    old_meta = copy.deepcopy(meta)
    for t in old_meta["templates"]:
        t.pop("sale_ratio", None)
    out = S.enrich({"rows": S.scan(save_obj, old_meta)}, old_meta)
    assert out["rows"]["stones"] and all("direct_price" in s for s in out["rows"]["stones"])


def test_empty_and_malformed_inputs_safe(meta):
    out = S.enrich({"rows": S.scan(None, meta)}, meta)
    assert out["rows"]["summary"]["bag_total"] == 0
    bad = {"playerModel": {"gamble_stone": "bad", "bag": None, "behavior_value": None}}
    out2 = S.enrich({"rows": S.scan(bad, meta)}, meta)
    assert out2["rows"]["stones"] == []


# ---------- view.js 离线渲染与交互 ----------

@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_view_render_and_interactions(meta, enriched, tmp_path):
    module = dict(meta)
    module.update(enriched)
    module["rows"] = enriched["rows"]
    module["src"] = "测试"
    module["stamp_text"] = ""
    module["config"] = "测试配置"
    view_path = Path(__file__).with_name("view.js")
    harness = r"""
const fs = require('fs');
const viewSrc = fs.readFileSync(process.argv[2], 'utf8');
const moduleData = %s;
global.window = {};
global.GAMBLE_QUALITY_MAX = 5;
global.QUALITY_NAMES = ['凡品','高品','珍品','绝品','仙品','圣品'];
global.qClass = (q, prefix, max) => (prefix || 'q') + Math.min(Math.max(parseInt(q, 10) || 0, 0), max);
global.esc = v => String(v == null ? '' : v).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
global.sourceHtml = () => '<div class="source"></div>';
const memoryStore = { 'worldapart.gamble.v2': { guideQ: 99 } };
global.store = { get: (k, d) => Object.assign({}, d, memoryStore[k] || {}), set: (k, v) => { memoryStore[k] = JSON.parse(JSON.stringify(v)); } };

const els = {};
function makeEl(id) {
  return { id, innerHTML: '', value: '', hidden: false, handlers: {},
    classList: { toggle() {}, add() {}, remove() {} },
    addEventListener(type, fn) { this.handlers[type] = fn; },
    querySelectorAll() { return []; },
    getAttribute() { return null; },
    scrollIntoView() {} };
}
function el(id) { return els[id] || (els[id] = makeEl(id)); }
const host = el('gamble');
global.document = { getElementById: el, querySelectorAll: () => [] };
eval(viewSrc);
const payload = { modules: { gamble: moduleData } };
window.PROGRESS_VIEWS['gamble'](payload);

function clickAttr(sel, attr, val) {
  const fake = { getAttribute: k => (k === attr ? val : null) };
  host.handlers.click({ target: { closest: s => (s === sel ? fake : null) } });
}
const initialList = el('gmb-list').innerHTML;
const initialHost = host.innerHTML;
const bandsHtml = el('gmb-bands').innerHTML;
const buyersHtml = el('gmb-buyers').innerHTML;
const guideHtml = el('gmb-guide').innerHTML;

clickAttr('#gmb-statuschips [data-status]', 'data-status', 'done');
const doneList = el('gmb-list').innerHTML;
clickAttr('#gmb-statuschips [data-status]', 'data-status', 'active');
clickAttr('#gmb-qchips [data-q]', 'data-q', '1');
const qChipsHtml = el('gmb-qchips').innerHTML;
clickAttr('#gmb-qchips [data-q]', 'data-q', '');

el('gmb-search').handlers.input({ target: { value: '绝不存在词xyz' } });
const emptyHtml = el('gmb-list').innerHTML;
clickAttr('[data-reset-filter]', 'data-reset-filter', '1');
const afterReset = { html: el('gmb-list').innerHTML, value: el('gmb-search').value };

const beforeSpoiler = el('gmb-list').innerHTML;
el('gmb-spoiler').handlers.change({ target: { checked: true } });
const spoilerHtml = el('gmb-list').innerHTML;

console.log(JSON.stringify({
  initialHost, initialList, bandsHtml, buyersHtml, guideHtml, doneList, qChipsHtml,
  emptyHtml, afterReset, beforeSpoiler, spoilerHtml, store: memoryStore
}));
""" % json.dumps(module, ensure_ascii=False)
    script = tmp_path / "render_gamble.js"
    script.write_text(harness, encoding="utf-8")
    proc = subprocess.run(["node", str(script), str(view_path)], capture_output=True, text=True,
                          encoding="utf-8", timeout=30)
    assert proc.returncode == 0, proc.stderr
    out = json.loads(proc.stdout)

    h = out["initialHost"]
    # 首屏入口顺序：搜索与筛选在列表前，建议箱移到列表后，不占首屏
    assert h.index('id="gmb-subnav"') < h.index('id="gmb-search"') < h.index('id="gmb-list"') < h.index('id="gmb-advice"')
    assert 'gmb-cards' not in h and 'gmb-summary' in h

    # 非透视列表不出现精确满解剧透块；开透视后出现
    assert "透视：存档内已生成内容" not in out["beforeSpoiler"]
    assert "透视：存档内已生成内容" in out["spoilerHtml"]

    # 品质筛选 chip 用 gq 璞石色阶，不混 q1..q5 物品色阶
    assert "gmb-qchip gq1" in out["qChipsHtml"]
    assert re.search(r'class="[^"]*\bq1\b', out["qChipsHtml"]) is None

    # 空态提供一键清空并恢复
    assert "data-reset-filter" in out["emptyHtml"]
    assert out["afterReset"]["value"] == "" and "绝不存在词xyz" not in out["afterReset"]["html"]
    assert 'data-status="done"' in out["doneList"] and 'data-status="progress"' not in out["doneList"]

    # 价格带档数动态、显示兑换价；收购商低价区间进入「尽量拒绝」且状态用剩余来访轮次
    assert "2 档" in out["bandsHtml"] and "3 档" not in out["bandsHtml"]
    assert "兑换价" in out["bandsHtml"]
    worst_part = out["buyersHtml"].split("尽量拒绝", 1)[1]
    assert "买家甲" in worst_part and "60%~90%" in worst_part
    assert 'data-loc="raw"' in out["buyersHtml"]
    assert "次来访" in out["buyersHtml"] and "冷却至第" not in out["buyersHtml"]

    # guideQ=99 无效时回退到有数据的品质；冲高推荐用较好估值，不出现一排 0.0% 最高档命中率徽章
    assert "该品质暂无配置" not in out["guideHtml"]
    reco_html = out["guideHtml"].split("gmb-table-wrap", 1)[0]
    assert "冲高估值" in reco_html and "0.0%" not in reco_html
    assert out["store"]["worldapart.gamble.v2"]["guideQ"] != 99
    assert not re.search(r"#\d+", out["initialList"])
