# -*- coding: utf-8 -*-
"""留影石离线单测：不读游戏目录与玩家存档，全部使用合成数据。"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from app.modules.memoria.build import _shooting_entries, _shooting_unlock, _quest_cg_meta
from app.modules.memoria.scan import scan_memoria


def _meta():
    return {
        "entries": [
            {"id": 10001, "cat": 1, "npc": 101, "shooting": 11, "title": "之一", "hint": "", "sort": 10,
             "unlock": {"entry": True, "sub": 11, "dep": 0, "after": "", "intimacy": 0, "stamina": 10,
                        "max_success": 1, "reachable": True}},
            {"id": 10002, "cat": 1, "npc": 101, "shooting": 12, "title": "之二", "hint": "", "sort": 20,
             "unlock": {"entry": True, "sub": 12, "dep": 11, "after": "之一", "intimacy": 30, "stamina": 10,
                        "max_success": 1, "reachable": True}},
            {"id": 20001, "cat": 2, "npc": 101, "title": "结缘影像", "hint": "与测试角色结为道侣后收录",
             "sort": 10},
        ],
        "cast": {"101": {"name": "测试角色", "title": "称号"}},
        "names": {"npc": {"101": "测试角色"}},
        "bond_types": {},
        "quest_cg": {
            "labels": {"title": "红尘", "tail_done": "此篇已终", "tail_ongoing": "前路未竟"},
            "chains": [{
                "id": 1, "title": "测试篇", "sub_group": 1, "npc": 101, "sort": 10, "terminal_quest": 9001,
                "nodes": [
                    {"id": 5001, "parent": 0, "title": "第一段", "option_label": "", "quest": 9001, "quest_name": "第一段任务"},
                    {"id": 5002, "parent": 5001, "title": "分支乙", "option_label": "分支乙", "quest": 0, "dlg_only": True},
                    {"id": 5003, "parent": 0, "title": "第二段", "option_label": "", "quest": 9002, "quest_name": "第二段任务"},
                ],
            }],
        },
    }


def _player(npcs=None, unlocked=None, viewed=None, quests=None):
    return {
        "playerModel": {
            "playerName": "测试",
            "memoria": {"unlocked": unlocked or {}, "viewed": viewed or []},
            "questComponent": {"quests": quests or {}},
        },
        "npcs": npcs or {},
    }


def test_active_photo_ignores_gone_and_stale_duplicate_records():
    meta = _meta()
    # 已退隐/寿元已尽（worldStatus==2）残留 special_sub_id 不算本月可做
    obj = _player(npcs={
        "a": {"npcCfgId": 101, "worldStatus": 2, "intimacy": 50,
              "npc_interaction_runtime": {"special_sub_id": 11}},
    })
    card = scan_memoria(obj, meta)["shooting"][0]
    assert card["active_sub"] == 0 and card["active_title"] == ""

    # 同一 npcCfgId 多条记录时，在世记录不被退隐记录覆盖
    obj["npcs"]["b"] = {"npcCfgId": 101, "worldStatus": 1, "intimacy": 50,
                        "npc_interaction_runtime": {"special_sub_id": 11}}
    card = scan_memoria(obj, meta)["shooting"][0]
    assert card["active_sub"] == 11 and card["active_title"] == "之一" and card["active_ready"] is True


def test_bond_animation_flag_derived_from_memoria_entry_category():
    out = scan_memoria(_player(), _meta())
    assert out["shooting"][0]["bond"] is True
    assert len(out["bonds"]) == 1 and out["bonds"][0]["npc"] == 101
    # 没有 cat=2 结缘影像配置的角色不算有结缘动画（有留影不等于有结缘动画）
    meta = _meta()
    meta["entries"] = [e for e in meta["entries"] if e.get("cat") != 2]
    out2 = scan_memoria(_player(), meta)
    assert out2["shooting"][0]["bond"] is False and out2["bonds"] == []


def test_active_photo_eligibility_matches_isil_requirements():
    meta = _meta()
    # 段 12：UnlockIntimacy=30、dependsSubId=11、maxSuccessCount=1
    npc = {"npcCfgId": 101, "worldStatus": 1, "intimacy": 20,
           "npc_interaction_runtime": {"special_sub_id": 12},
           "mini_game_statistics": {"11": 1}}
    card = scan_memoria(_player(npcs={"x": npc}), meta)["shooting"][0]
    assert card["active_ready"] is False and "好感未达 30" in card["active_note"]

    npc["intimacy"] = 40
    # 前置 subId=11 成功次数为 0 → 不满足 dependsSubId
    npc["mini_game_statistics"] = {"11": 0}
    card = scan_memoria(_player(npcs={"x": npc}), meta)["shooting"][0]
    assert card["active_ready"] is False and "前置留影互动未完成" in card["active_note"]

    # maxSuccessCount=1 已成功 1 次 → 次数用完
    npc["mini_game_statistics"] = {"11": 1, "12": 1}
    card = scan_memoria(_player(npcs={"x": npc}), meta)["shooting"][0]
    assert card["active_ready"] is False and "次数已用完" in card["active_note"]

    # 全部满足 → 可做
    npc["mini_game_statistics"] = {"11": 1, "12": 0}
    card = scan_memoria(_player(npcs={"x": npc}), meta)["shooting"][0]
    assert card["active_ready"] is True and card["active_title"] == "之二"


def test_active_photo_compatible_with_old_snapshot_without_max_success():
    meta = _meta()
    del meta["entries"][0]["unlock"]["max_success"]
    npc = {"npcCfgId": 101, "worldStatus": 1, "intimacy": 50,
           "npc_interaction_runtime": {"special_sub_id": 11}}
    # 旧快照无 max_success 且存档无 mini_game_statistics 时不误杀
    card = scan_memoria(_player(npcs={"x": npc}), meta)["shooting"][0]
    assert card["active_ready"] is True and card["active_title"] == "之一"


def test_quest_cg_progress_terminal_branch_and_old_meta():
    meta = _meta()
    obj = _player(
        unlocked={"5001": 638000000000000000},
        viewed=[5001],
        quests={"9001": {"state": 2}, "9002": {"state": 1}, "9999": {"state": 3}},
    )
    out = scan_memoria(obj, meta)
    qc = out["quest_cg"]
    chain = qc["chains"][0]
    assert (chain["got"], chain["total"], chain["unseen"]) == (1, 3, 0)
    assert chain["done"] is False  # terminal state 2 != 3，state==3 的 9999 不能顶替
    branch = chain["nodes"][1]
    assert branch["hint"] == "出自「第一段」"  # 纯对话分支提示父段而非任务
    assert chain["nodes"][2]["hint"] == "任务「第二段任务」· 进行中"
    assert "#500" not in str(chain)

    # 终篇任务 state==3 → done
    obj["playerModel"]["questComponent"]["quests"]["9001"] = {"state": 3}
    assert scan_memoria(obj, meta)["quest_cg"]["chains"][0]["done"] is True

    # 旧存档无 memoria 字段 / 旧快照无 quest_cg：不崩溃
    old_meta = {k: v for k, v in meta.items() if k != "quest_cg"}
    old_obj = {"playerModel": {}}
    old_out = scan_memoria(old_obj, old_meta)
    assert old_out["quest_cg"]["chains"] == [] and old_out["stats"]["unseen"] == 0


def test_build_shooting_type_filter_and_ordered_nodes():
    tables = {"tbnpcinteractgameentry": [
        {"interactGameType": 1, "interactButtonName": "改名留影", "interactGameParam": 77, "subId": 3},
        {"interactGameType": 2, "interactButtonName": "留影石", "interactGameParam": 88, "subId": 4},
    ]}
    assert set(_shooting_entries(tables)) == {77}
    assert _shooting_unlock(tables[0] if False else {"interactGameParam": 77, "subId": 3}, None, 1, {}, {})["max_success"] == 0

    qc_tables = {
        "tbmemoriaentry": [
            {"id": 11, "sort": 20, "title": "后段"},
            {"id": 10, "sort": 10, "title": "前段"},
        ],
        "tbmemoriaquestcgchain": [{"id": 1, "title": "篇", "sub_group": 3, "sort": 1}],
        "tbmemoriaquestcgnode": [
            {"entry_id": 11, "chain_id": 1},
            {"entry_id": 10, "chain_id": 1},
        ],
        "tbquest": {"rows": []},
        "tbstrconfig.memoria": [{"MEMORIA_QUEST_CG_GROUP_RED_DUST": "红尘"}],
    }
    meta = _quest_cg_meta(qc_tables)
    assert [n["id"] for n in meta["chains"][0]["nodes"]] == [10, 11]
    assert meta["chains"][0]["sub_group"] == 3  # 新分组原样保留，视图层动态派生


@pytest.mark.skipif(shutil.which("node") is None, reason="node unavailable")
def test_memoria_view_english_no_cjk_outside_raw():
    harness = r"""
const fs=require('fs'),vm=require('vm');
const src=fs.readFileSync(process.argv[1],'utf8').replace(
  "window.PROGRESS_VIEWS['memoria']=initMemoria;",
  "window.__t={unlockChips,nextUnlockLine,activeLine,renderShooting,setData:d=>{data=d;},setUi:u=>{Object.assign(ui,u);}};window.PROGRESS_VIEWS['memoria']=initMemoria;"
);
const els={memresult:{},memlist:{}};
const ctx={window:{XY_LANG:'en'},console,
  store:{get:(k,d)=>d,set:()=>{}},DATA:{modules:{}},
  esc:s=>String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;'),
  hi:s=>String(s), $:id=>els[id]||null,sourceHtml:()=>'',
  document:{querySelectorAll:()=>[]}};
vm.createContext(ctx);vm.runInContext(src,ctx);
const t=ctx.window.__t;
const inp=JSON.parse(fs.readFileSync(0,'utf8'));
t.setData({shooting:[{name:'NPC',title:'T',got:11,total:27,viewed:0,blocked:0,reachable:20,active_title:'Part Two',active_ready:true,bond:true,segs:[]}]});
t.setUi({view:'shooting',q:'',state:'',sort:'gap',realm:'',sub:''});
t.renderShooting('');
const stripRaw=h=>String(h).replace(/<span data-loc="raw">[\s\S]*?<\/span>/g,'');
const secHead=(els.memlist.innerHTML.match(/<div class="mem-section-head">[\s\S]*?<\/div>/)||[''])[0];
const out={
  chips:t.unlockChips({got:false,unlock:{entry:true,tag:inp.tag,after:'Part Two',stamina:10,reachable:true}}),
  next:t.nextUnlockLine({segs:[{got:false,title:'Part Three',hint:'',unlock:{after:'Part Two',stamina:10}}]}),
  active:t.activeLine({active_title:'Part Two',active_ready:false,active_note:inp.note}),
  secHead,
};
console.log(JSON.stringify({out,hasBond:/Bond animation/.test(els.memlist.innerHTML),cjk:Object.values(out).map(s=>/[\u4e00-\u9fff]/.test(stripRaw(s)))}));
"""
    proc = subprocess.run(
        ["node", "-e", harness, str(Path(__file__).parent / "view.js")],
        input=json.dumps({"tag": "灵影", "note": "好感未达 30"}, ensure_ascii=False),
        text=True, capture_output=True, encoding="utf-8", timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    assert data["cjk"] == [False, False, False, False], data["out"]
    assert data["hasBond"] is True
    assert 'data-loc="raw">灵影</span>' in data["out"]["chips"]
    assert "Stamina 10" in data["out"]["chips"] and "Prereq: " in data["out"]["chips"]
    assert "Stamina 10" in data["out"]["next"] and "Prereq: " in data["out"]["next"]
    assert "Current entry: Memoria " in data["out"]["active"] and "Intimacy below 30" in data["out"]["active"]
    assert "11/27 collected" in data["out"]["secHead"]
