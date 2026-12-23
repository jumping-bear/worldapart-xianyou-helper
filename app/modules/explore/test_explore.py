# -*- coding: utf-8 -*-
"""explore 模块离线单测：不读游戏目录或玩家存档，直接测 build/scan 纯函数。"""
from app.modules.explore.build import build_explore
from app.modules.explore.scan import _level, scan

# 24 个正阈值 + 末行 maxExp=0 哨兵（与 tbinteractattribute.levelConfigs 结构一致）
REALMS = [1] * 6 + [2] * 6 + [3] * 6 + [4] * 6 + [4]
POSITIVE = [100, 200, 300, 400, 500, 600, 750, 900, 1050, 1200,
            1350, 1500, 1700, 1900, 2100, 2300, 2500, 2700,
            3100, 3500, 4000, 4500, 5100, 5700]
LEVELS = POSITIVE + [0]


def _base_meta():
    return {
        "attributes": [{
            "id": 1002, "name": "体魄", "desc": "",
            "levels": list(LEVELS), "level_realms": list(REALMS),
        }],
        "layer_realms": {"101": 1, "201": 2},
        "entries": {
            "11:1": {
                "type": 6, "name": "切磋", "tag": "战意", "desc": "",
                "stamina": 10, "unlock_intimacy": 0, "attr": 1002,
                "exp": [[1002, 38, 47]], "drops": [[5001, 1, 2]],
            },
            "11:2": {
                "type": 2, "name": "说服", "tag": "", "desc": "",
                "stamina": 20, "unlock_intimacy": 60, "attr": 1002,
                "exp": [[1002, 49, 61]], "drops": [],
            },
        },
        "npcs": {"11": {"name": "甲", "title": "", "layer": "凡人"}},
        "groups": {"11": {"cycle": 2, "value": 1, "ratio": 30}},
        "spaces": {"1": ["临州", "武场"]},
        "tasks": {
            "501": {"quest": 9001, "name": "[委托]切磋甲", "action": "切磋",
                    "attr": 1002, "kind": "城镇", "npc": 11,
                    "board_place": "临州", "board_npc": "乙",
                    "board_enabled": True, "target_place": "临州·武场"},
        },
        "item_names": {"5001": "灵石"},
        "exp_ranges": [[49, 61], [38, 47]],
        "const": {"spar_type": 6},
    }


def _base_save():
    return {
        "playerModel": {
            "interact_attributes": {"1002": 99},
            "combat": {"base_attrs": {"200": 15, "201": 100}, "cultivate_layer_id": 101},
            "questComponent": {"commission_task_component": {"force_records": {
                "1": {"task_ids": [501], "accepted_task_ids": []},
            }}},
            "currentGameTime": {"year": 1, "month": 3, "day": 5},
        },
        "npcs": {
            "k1": {"npcCfgId": 11, "worldStatus": 1, "currentSpaceUuid": 1,
                   "intimacy": 20, "npc_interaction_runtime": {"special_sub_id": 1}},
        },
        "spaces": {"1": {"spaceId": 1}},
    }


def test_level_exact_boundary_and_in_level_progress():
    row = {"levels": LEVELS, "level_realms": REALMS}
    a = _level(row, 99, 1)
    assert (a["level"], a["cur"], a["max"], a["capped"]) == (1, 99, 100, False)
    # 游戏为 exp >= maxExp（不是 >），且显示级内经验：100 时进入 2 级 0/100
    b = _level(row, 100, 1)
    assert (b["level"], b["cur"], b["max"]) == (2, 0, 100)
    c = _level(row, 838, 2)
    # 838 过 7 个阈值(100..750) -> 原始 8 级；prev=750, top=900 -> 88/150
    assert (c["level"], c["cur"], c["max"], c["capped"]) == (8, 88, 150, False)


def test_level_realm_cap_and_max_level():
    row = {"levels": LEVELS, "level_realms": REALMS}
    # 炼气期 realm_id=1 封顶 6 级（前 6 行 realmId=1），600 即达当前境界累计上限
    capped = _level(row, 600, 1)
    assert (capped["level"], capped["cur"], capped["max"]) == (6, 100, 100)
    assert capped["capped"] is True and capped["max_level"] is False
    # 炼气期 exp=5700 仍被境界压回 6 级，不能显示满级
    high = _level(row, 5700, 1)
    assert high["level"] == 6 and high["max_level"] is False and high["capped"] is True
    # realm_id<=0（凡人/未知）按游戏不封顶；满级为含哨兵的第 25 级
    uncapped = _level(row, 5700, 0)
    assert uncapped["level"] == 25 and uncapped["max_level"] is True and uncapped["capped"] is False
    # 兼容旧快照（无 level_realms、levels 被滤成 24 个正阈值）
    legacy = _level({"levels": list(POSITIVE)}, 100, 0)
    assert legacy["level"] == 2


def test_scan_stamina_intimacy_and_retired():
    meta = _base_meta()
    save = _base_save()
    # 第一个入口：精力 15 >= 10，可做；再加亲密度门槛与已退场 NPC
    save["npcs"]["k2"] = {
        "npcCfgId": 11, "worldStatus": 1, "currentSpaceUuid": 1,
        "intimacy": 20, "npc_interaction_runtime": {"special_sub_id": 2},
    }
    save["npcs"]["k3"] = {
        "npcCfgId": 11, "worldStatus": 2, "currentSpaceUuid": 1,
        "intimacy": 99, "npc_interaction_runtime": {"special_sub_id": 2},
    }
    r = scan(save, meta)
    assert len(r["entries"]) == 2
    e1 = next(e for e in r["entries"] if e["sub"] == 1)
    assert e1["status"] == "可做" and e1["path_text"] == "临州 / 武场"
    assert r["totals"]["retired"] == 1
    assert r["totals"]["matched_tasks"] == 1 and r["commissions"][0]["accepted"] is False
    a = r["attrs"][0]
    assert (a["level"], a["cur"], a["max"]) == (1, 99, 100) and a["exp"] == 99

    # 精力不够优先标精力不足；精力够但亲密度不足标亲密度不足
    save["playerModel"]["combat"]["base_attrs"]["200"] = 5
    r2 = scan(save, meta)
    assert r2["entries"][0]["status"] == "精力不足" and r2["entries"][0]["enough"] is False
    save["playerModel"]["combat"]["base_attrs"]["200"] = 100
    r3 = scan(save, meta)
    e3 = next(e for e in r3["entries"] if e["sub"] == 2)
    assert e3["status"] == "亲密度不足" and e3["unlock_intimacy"] == 60


def test_scan_never_exposes_numeric_id_as_attr_name():
    meta = _base_meta()
    meta["attributes"][0]["name"] = ""
    r = scan(_base_save(), meta)
    assert r["attrs"][0]["name"] == "未识别属性"
    # 配置快照完全缺 attributes 时的兜底同样不出现裸编号
    meta["attributes"] = []
    r2 = scan(_base_save(), meta)
    assert r2["attrs"] and all(a["name"] == "未识别属性" for a in r2["attrs"])


def _mini_tables():
    levels = [{"maxExp": v, "realmId": r} for v, r in zip(LEVELS, REALMS)]
    return {
        "tbinteractattribute": [
            {"id": 1002, "name": "体魄", "desc": "d", "levelConfigs": levels},
            {"id": 1003, "name": None, "desc": "", "levelConfigs": levels},
        ],
        "tbnpcbasecfg": [{"id": 11, "npcName": "甲", "can_spar": True, "layerZeroShowText": "凡人", "npcTitle": ""}],
        "tbrewarddrop": [{"id": 501, "variants": [{"dropList": [
            {"itemId": 1002, "itemCountMin": 38, "itemCountMax": 47},
            {"itemId": 5001, "itemCountMin": 1, "itemCountMax": 2},
        ]}]}],
        "tbitem": [{"id": 5001, "itemName": "灵石"}],
        "tbnpcinteractgameentry": [
            {"npcId": 11, "subId": 1, "interactGameType": 6, "interactButtonName": "切磋",
             "costStamina": 10, "reward": 501, "UnlockIntimacy": 0},
            {"npcId": 11, "subId": 2, "interactGameType": 2, "interactButtonName": "说服",
             "costStamina": 20, "reward": 501, "UnlockIntimacy": 40},
        ],
        "tbnpcinteractiongroup": [{"npcId": 11, "triggerCycleType": 2, "triggerCycleValue": 1, "maxTriggerRatio": 30}],
        "tbspace": [],
        "tbcultivatephase": [{"id": 11, "realm": 1}],
        "tbcultivatelayer": [{"id": 101, "phase": 11}],
        "tbcommissionforce": [{"id": 1, "force_type": 1}, {"id": 2, "force_type": 2}, {"id": 3, "force_type": 9}],
        "tbcommissionforcetaskrefresh": [
            {"force_id": 1, "entry_scene_id": 1, "entry_npc_id": 11, "enabled": True},
            {"force_id": 3, "entry_scene_id": 1, "entry_npc_id": 11, "enabled": True},
        ],
        "tbcommissiontaskpool": [{"id": 501, "quest_id": 9001, "force_id": 1},
                                 {"id": 502, "quest_id": 9002, "force_id": 3}],
        "tbquest": {"rows": [
            {"id": 9001, "name": "[委托]切磋甲", "objectives": [
                {"description": "前往<color=#FFD71E>临州·武场</color>切磋", "activeFlowId": 7001}]},
            {"id": 9002, "name": "[委托]切磋甲", "objectives": [
                {"description": "前往<color=#FFD71E>临州·武场</color>切磋", "activeFlowId": 7001}]},
        ]},
        "tbgameactionflow": [{"id": 7001, "action": {"args": [["int", {"value": 11}]]}}],
    }


def test_build_schema_fields_and_fallbacks():
    m = build_explore(_mini_tables())
    attr = next(a for a in m["attributes"] if a["id"] == 1002)
    assert attr["levels"] == LEVELS and attr["level_realms"] == REALMS
    unnamed = next(a for a in m["attributes"] if a["id"] == 1003)
    assert unnamed["name"] == "未识别属性"
    assert m["layer_realms"] == {"101": 1}
    assert m["entries"]["11:2"]["unlock_intimacy"] == 40
    assert m["tasks"]["501"]["kind"] == "城镇"
    # 未识别的 force_type 不再被误标为「城镇」
    assert m["tasks"]["502"]["kind"] == "委托"

    # 新 build 快照直接喂给 scan 跑通
    meta = dict(_base_meta(), attributes=m["attributes"], layer_realms=m["layer_realms"])
    r = scan(_base_save(), meta)
    assert r["attrs"][0]["level"] == 1 and r["attrs"][1]["name"] == "未识别属性"


def _render_explore(rows, lang):
    import json
    import shutil
    import subprocess
    from pathlib import Path
    if not shutil.which("node"):
        import pytest
        pytest.skip("node unavailable")
    script = r"""
const fs=require('fs'),vm=require('vm');
const cfg=JSON.parse(process.argv[1]);
function mkEl(extra){return Object.assign({innerHTML:'',dataset:{},classList:{toggle:()=>{}},onclick:null},extra||{});}
const panel=mkEl(),body=mkEl(),count=mkEl();
Object.defineProperty(count,'textContent',{get(){return this._t||'';},set(v){this._t=String(v);this.innerHTML='';}});
panel.querySelector=(sel)=>sel==='#ex-body'?body:sel==='#ex-count'?count:null;
const viewBtns=['attr','place','task'].map(v=>mkEl({dataset:{view:v}}));
const attrBtns=(cfg.attrIds||[]).map(id=>mkEl({dataset:{attr:String(id)}}));
panel.querySelectorAll=(sel)=>sel==='[data-view]'?viewBtns:sel==='[data-attr]'?attrBtns:[];
const store={_m:{},get(k,d){return k in this._m?this._m[k]:d;},set(k,v){this._m[k]=v;}};
const esc=v=>String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const ctx={window:{XY_LANG:cfg.lang},console,store,esc,DATA:{modules:cfg.modules},
  $:id=>id==='explore'?panel:null,sourceHtml:()=>'<div class="source"></div>'};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(cfg.viewPath,'utf8'),ctx);
ctx.window.PROGRESS_VIEWS.explore(ctx.DATA);
const ctrl=panel.innerHTML,cc=()=>count.innerHTML||count.textContent;
const out={attr:{count:cc(),body:body.innerHTML,ctrl}};
viewBtns[1].onclick();out.place={count:cc(),body:body.innerHTML};
viewBtns[0].onclick();attrBtns[0].onclick();out.attrFocus={count:cc(),body:body.innerHTML};
attrBtns[0].onclick();viewBtns[2].onclick();out.task={count:cc(),body:body.innerHTML};
process.stdout.write(JSON.stringify(out));
"""
    proc = subprocess.run(
        ["node", "-e", script, json.dumps({
            "lang": lang, "modules": {"explore": {"rows": rows}},
            "attrIds": [a["id"] for a in rows["attrs"]],
            "viewPath": str(Path(__file__).with_name("view.js")),
        }, ensure_ascii=False)],
        capture_output=True, text=True, encoding="utf-8", timeout=30, check=True,
    )
    return json.loads(proc.stdout)


def _explore_loc_violations(html):
    import json
    import re
    import subprocess
    import tempfile
    from html.parser import HTMLParser
    from pathlib import Path
    from app.i18n import EN
    from app.page.translation import TRANSLATION

    class Walker(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.stack = []
            self.nonraw = []
            self.raw_text = []

        def handle_starttag(self, tag, attrs):
            d = dict(attrs)
            prev = self.stack[-1][1] if self.stack else False
            raw = prev or d.get("data-loc") == "raw"
            self.stack.append((tag, raw))
            for key in ("title", "placeholder", "aria-label"):
                if d.get(key):
                    (self.raw_text if raw else self.nonraw).append(d[key])

        def handle_endtag(self, tag):
            for i in range(len(self.stack) - 1, -1, -1):
                if self.stack[i][0] == tag:
                    del self.stack[i:]
                    break

        def handle_data(self, data):
            if data.strip():
                raw = self.stack[-1][1] if self.stack else False
                (self.raw_text if raw else self.nonraw).append(data)

    walker = Walker()
    walker.feed(html)
    strings = sorted(set(walker.nonraw))
    cjk = [s for s in strings if re.search(r"[\u4e00-\u9fff]", s)]
    with tempfile.TemporaryDirectory() as tmp:
        tr_path = Path(tmp) / "tr.js"
        en_path = Path(tmp) / "en.json"
        tr_path.write_text(TRANSLATION, encoding="utf-8")
        en_path.write_text(json.dumps(EN, ensure_ascii=False), encoding="utf-8")
        runner = (
            "global.window={};const fs=require('fs');"
            "const DATA={lang:'en',i18n:JSON.parse(fs.readFileSync(process.argv[2],'utf8'))};"
            "eval(fs.readFileSync(process.argv[1],'utf8'));"
            "const arr=JSON.parse(fs.readFileSync(0,'utf8'));"
            "const out={};for(const s of arr)out[s]=trText(s);"
            "process.stdout.write(JSON.stringify(out));"
        )
        res = subprocess.run(["node", "-e", runner, str(tr_path), str(en_path)],
                             input=json.dumps(strings, ensure_ascii=False),
                             capture_output=True, text=True, encoding="utf-8", timeout=30, check=True)
    changed = {s: t for s, t in json.loads(res.stdout).items() if s != t}
    return cjk, changed, walker.raw_text


def test_explore_view_english_loc_clean_and_config_raw():
    meta = _base_meta()
    save_obj = _base_save()
    for i in range(2, 14):
        save_obj["npcs"][f"k{i}"] = {
            "npcCfgId": 11, "worldStatus": 1, "currentSpaceUuid": 1,
            "intimacy": 20, "npc_interaction_runtime": {"special_sub_id": 1},
        }
    save_obj["npcs"]["ret"] = {
        "npcCfgId": 11, "worldStatus": 2, "currentSpaceUuid": 1,
        "intimacy": 20, "npc_interaction_runtime": {"special_sub_id": 1},
    }
    rows = scan(save_obj, meta)
    rows["warnings"] = rows["warnings"] + ["祝鸣珂 的所在场景未在配置中匹配"]
    en = _render_explore(rows, "en")
    for key in ("attr", "place", "attrFocus", "task"):
        block = en[key]
        html = block.get("ctrl", "") + "<p>" + block["count"] + "</p>" + block["body"]
        cjk, changed, _ = _explore_loc_violations(html)
        assert cjk == [] and changed == {}, (key, cjk, changed)
        for bad in ("Commission目标", "只看精力够", "入口按 EXP", "展开其余", "EXP升级", "不在current"):
            assert bad not in html, (key, bad)
    ctrl = en["attr"]["ctrl"]
    assert "Commission targets" in ctrl and "Enough stamina only" in ctrl
    assert "outside this world" in ctrl and "EXP to next level" in en["attr"]["body"]
    assert "Show " in en["attr"]["body"]
    assert "data-loc=\"raw\">切磋</span>" in en["attr"]["body"]
    assert "data-loc=\"raw\">甲</b>" in en["attr"]["body"] or ">甲</b>" in en["attr"]["body"]
    assert 'data-loc="raw">灵石</span>' in en["attr"]["body"]
    assert 'data-loc="raw">[委托]切磋甲</b>' in en["task"]["body"]

    zh = _render_explore(rows, "zh")
    assert "只看精力够" in zh["attr"]["ctrl"] and "委托目标" in zh["attr"]["ctrl"]
