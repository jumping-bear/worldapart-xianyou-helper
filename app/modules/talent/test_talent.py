# -*- coding: utf-8 -*-
"""NPC 天赋离线测试：build/scan/enrich 状态与随机池、view.js 渲染与搜索交互（Node VM 桩 DOM）。"""
import json
import shutil
import subprocess

import pytest

from app.modules.talent.build import build_talent
from app.modules.talent.scan import enrich, scan_talent


def _tables():
    return {
        "tbcultivaterealm": [
            {"id": 1, "realm_name": "炼气", "npc_dao_ally_capacity": 3, "phases": [1]},
        ],
        "tbspace": [
            {"id": 10, "spaceName": "青阳镇", "fatherSpace": None},
            {"id": 11, "spaceName": "东街", "fatherSpace": 10},
        ],
        "tbnpcbasecfg": [
            {"id": 1, "npcName": "张三", "npcTitle": "散修", "talent_slots": [
                {"slot_id": 1, "fixed_talent_id": 101, "required_npc_realm_id": 1,
                 "unlock_conditions": [{"desc": "好感达到 20"}]},
                {"slot_id": 2, "fixed_talent_id": 0, "random_pool_group_id": 9},
            ]},
            {"id": 2, "npcName": "李四", "talent_slots": [
                {"slot_id": 1, "fixed_talent_id": 101, "random_pool_group_id": 0},
                {"slot_id": 2, "fixed_talent_id": 0, "random_pool_group_id": 9},
            ]},
            {"id": 3, "npcName": "王五", "talent_slots": [
                {"slot_id": 1, "fixed_talent_id": 0, "random_pool_group_id": 9},
            ]},
            {"id": 4, "npcName": "赵六", "talent_slots": [
                {"slot_id": 1, "fixed_talent_id": 101},
            ]},
            {"id": -1, "npcName": "", "npcTitle": "", "talent_slots": []},
        ],
        "tbnpctalent": [
            {"id": 101, "name": "御剑追魂", "quality": 3, "category": 1,
             "effect_desc": "追击伤害提高 20%", "realm_id": 1},
            {"id": 102, "name": "聚灵生财", "quality": 2, "category": 4,
             "effect_desc": "灵石产出增加 15%", "realm_id": 1},
            {"id": 103, "name": "潜龙勿用", "quality": 2, "category": 1,
             "effect_desc": "专属暴击提升", "realm_id": 1},
        ],
        "tbnpctalentrandompool": [
            {"pool_group_id": 9, "talent_id": 103, "weight": 10},
            {"pool_group_id": 9, "talent_id": 102, "weight": 5},
        ],
    }


def _meta():
    return build_talent(_tables())


def _save_obj():
    return {
        "spaces": {"s1": {"spaceId": 11}},
        "playerModel": {"npc_dao_ally": {"npc_ids": [1]},
                        "combat": {"cultivate_layer_id": 1}},
        "npcs": {
            "u1": {"npcCfgId": 1, "worldStatus": 0, "currentSpaceUuid": "s1",
                   "talent": {"slots": [
                       {"slot_id": 1, "talent_id": 101, "unlocked": True},
                       {"slot_id": 2, "talent_id": 888888, "unlocked": False},
                   ]}},
            # worldStatus=1 在存档但未激活（ISIL IsWorldActive = worldStatus==0 && IsActivated）
            "u2": {"npcCfgId": 2, "worldStatus": 1, "currentSpaceUuid": "s1", "talent": {"slots": []}},
            "u4": {"npcCfgId": 4, "worldStatus": 2, "currentSpaceUuid": "s1",
                   "talent": {"slots": [{"slot_id": 1, "talent_id": 101, "unlocked": True}]}},
        },
    }


def test_build_pools_and_dedup():
    meta = _meta()
    assert meta["pools"]["9"] == [103, 102]
    assert meta["talents"][0]["name"] == "御剑追魂"
    # 缺 tbnpctalentrandompool（旧调用方/部分表）不报错、降级空 pools
    t = _tables()
    del t["tbnpctalentrandompool"]
    assert build_talent(t)["pools"] == {}


def test_scan_world_status_and_pool_fields():
    meta = _meta()
    res = scan_talent(_save_obj(), meta)
    rows = {r["cfg"]: r for r in res["rows"]}
    assert rows["1"]["present"] is True and rows["1"]["state"] == "live"
    assert rows["1"]["location_path"] == "青阳镇 / 东街"
    assert rows["1"]["has_location"] is True
    assert rows["1"]["dao"] is True
    # ws==1 未激活不能算在世可拜访
    assert rows["2"]["present"] is False and rows["2"]["gone"] is False and rows["2"]["state"] == "absent"
    # ws==2 已离场
    assert rows["4"]["present"] is False and rows["4"]["gone"] is True and rows["4"]["state"] == "gone"
    # 不在存档的 NPC：固定槽与随机池占位都保留 pool_group
    assert rows["3"]["slots"][0]["talent_id"] is None
    assert rows["3"]["slots"][0]["pool_group"] == 9
    # 存档未知天赋保留槽位（不冒充随机未生成）
    s2 = [s for s in rows["1"]["slots"] if s["slot_id"] == 2][0]
    assert s2["talent_id"] == 888888 and s2["known"] is False
    module = enrich({"rows": res}, meta)
    assert module["pools"] == {"9": [103, 102]}
    assert module["stats"] == {"total": 4, "present": 1, "gone": 1, "absent": 2}
    assert module["dao"]["capacity"] == 3 and module["dao"]["realm_name"] == "炼气"


def test_old_snapshot_without_pools_still_works():
    meta = _meta()
    del meta["pools"]  # 兼容未重建的根快照 talent_meta.json
    module = enrich(scan_talent(_save_obj(), meta), meta)
    assert module["pools"] == {}
    assert module["stats"]["total"] == 4


def test_unnamed_config_id_not_exposed():
    meta = _meta()
    res = scan_talent({"npcs": {}}, meta)
    assert all("-1" != r["uid"] for r in res["rows"])


@pytest.mark.skipif(shutil.which("node") is None, reason="node unavailable")
def test_view_js_offline(tmp_path):
    meta = _meta()
    module = enrich({"rows": scan_talent(_save_obj(), meta)}, meta)
    fixture = tmp_path / "talent_fixture.json"
    fixture.write_text(json.dumps(module, ensure_ascii=False), encoding="utf-8")
    script = r"""
const fs=require('fs'),vm=require('vm');
const moduleData=JSON.parse(fs.readFileSync(process.argv[1],'utf8'));
const code=fs.readFileSync(process.argv[2],'utf8');
async function run(lang){
 const els={},storeBox={};
 function mkEl(tag){return {tagName:tag||'DIV',innerHTML:'',value:'',checked:false,dataset:{},listeners:{},
  addEventListener(t,f){(this.listeners[t]=this.listeners[t]||[]).push(f)},
  querySelector(){return {innerHTML:'',dataset:{}}},
  querySelectorAll(){return []},
  classList:{contains(){return false}},closest(){return null}}}
 const doc={
  querySelectorAll(){return []},
  getElementById(id){return els[id]||(els[id]=mkEl())}
 };
 els.talent=mkEl('SECTION');
 Object.defineProperty(els.talent,'innerHTML',{get(){return this._h||''},set(v){this._h=v;for(const m of v.matchAll(/id="([^"]+)"/g))els[m[1]]=mkEl();}});
 const store={get(k,d){return storeBox[k]!==undefined?storeBox[k]:d},set(k,v){storeBox[k]=v}};
 const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const hi=(v,q)=>esc(v);
 let searchProvider=null;
 const ctx={console,setTimeout,clearTimeout,DATA:{modules:{talent:moduleData}},LANG:lang,
  store,$:id=>doc.getElementById(id),esc,hi,uniq:a=>[...new Set(a)],qClass:(q,p)=>(p||'q')+q,qName:q=>'Q'+q,
  sourceHtml:()=>'<div class="source"></div>',window:{},document:doc,
  progressUI:{reveal:(c,f)=>'revealed'},
  registerSearch:(k,p)=>{if(k==='talent')searchProvider=p}};
 ctx.window=ctx;vm.createContext(ctx);vm.runInContext(code,ctx);
 if(typeof ctx.window.PROGRESS_VIEWS.talent!=='function')throw new Error('view not registered');
 ctx.window.PROGRESS_VIEWS.talent();
 const list=els.tlist.innerHTML;
 if(!list.includes('talent-card')||!list.includes('data-loc="raw"'))throw new Error('cards/raw missing');
 if(list.includes('#888888'))throw new Error('internal id leaked');
 // 功效 chips：有命中的出现、0 命中的不出现
 const chips=els.teffchips.innerHTML;
 if(!chips.includes('data-eff="灵石"')||!chips.includes('data-eff="伤害"'))throw new Error('effect chips missing: '+chips);
 if(chips.includes('data-eff="减伤"'))throw new Error('0-hit chip not hidden');
 if(searchProvider(moduleData).length!==3)throw new Error('global search names wrong');
 // ws=1 的李四不能标为在世；统计 1 在世 / 1 离场 / 2 尚未登场
 if(moduleData.stats.present!==1)throw new Error('present stat wrong');
 // 全局跳转：按名字定位「潜龙勿用」（仅随机池有，任何 NPC 都未确定持有）
 ctx.window.PROGRESS_GOTO_talent('潜龙勿用');
 const poolHtml=els.tlist.innerHTML;
 if(!poolHtml.includes('data-id="103" data-open="1" open'))throw new Error('pool-only talent not auto-opened');
 if(!poolHtml.includes('李四')||!poolHtml.includes('王五'))throw new Error('pool candidates missing');
 const poolLabel=lang==='en'?'Pool candidate':'随机池候选';
 if(!poolHtml.includes(poolLabel))throw new Error('pool candidate label missing');
 // 跳转确定持有天赋：在世张三排在未登场李四前，位置同屏可见
 ctx.window.PROGRESS_GOTO_talent('御剑追魂');
 const t1Html=els.tlist.innerHTML;
 const pA=t1Html.indexOf('张三'),pB=t1Html.indexOf('李四');
 if(pA<0||pB<0||pA>pB)throw new Error('owned/live holder order wrong: '+pA+','+pB);
 if(!t1Html.includes('青阳镇 / 东街'))throw new Error('location not same screen');
 if(!t1Html.includes(lang==='en'?'Departed':'已退隐/离世'))throw new Error('gone status label missing');
 // 模拟点开张三的 NPC 卡（懒加载槽位）：未知天赋降级「未识别天赋」，不露编号
 const box={innerHTML:'',dataset:{}};
 const npcDet={tagName:'DETAILS',open:true,dataset:{open:'0',uid:'1',fkey:'101:1'},
  classList:{contains:c=>c==='npc'},querySelector:()=>box,closest:sel=>({dataset:{id:'101'}})};
 for(const fn of els.tlist.listeners.toggle)fn({target:npcDet});
 const unkLabel=lang==='en'?'Unidentified talent':'未识别天赋';
 if(!box.innerHTML.includes(unkLabel)||box.innerHTML.includes('888888'))throw new Error('unknown talent slot fallback failed: '+box.innerHTML);
 if(lang==='en'&&!t1Html.includes('Holders:'))throw new Error('english UI missing');
 // 搜索输入防抖：input 立即触发不刷新列表，120ms 后才刷新且保留输入值
 ctx.window.PROGRESS_VIEWS.talent();
 els.fq.value='灵石';
 for(const fn of (els.fq.listeners.input||[]))fn({});
 if(els.tlist.innerHTML.includes('data-id="102" data-open="1" open'))throw new Error('input not debounced');
 await new Promise(r=>setTimeout(r,200));
 if(!els.tlist.innerHTML.includes('data-id="102" data-open="1" open')||els.fq.value!=='灵石')throw new Error('debounced render failed');
 return 'ok-'+lang;
}
(async()=>{const a=await run('zh'),b=await run('en');console.log(a,b)})().catch(e=>{console.error(e);process.exit(1)});
"""
    proc = subprocess.run(
        ["node", "-e", script, str(fixture), str(__import__("pathlib").Path(__file__).with_name("view.js"))],
        capture_output=True, text=True, timeout=30, encoding="utf-8",
    )
    assert proc.returncode == 0, proc.stderr
    assert "ok-zh" in proc.stdout and "ok-en" in proc.stdout
