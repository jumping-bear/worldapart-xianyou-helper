# -*- coding: utf-8 -*-
"""人物图鉴离线单测：只使用合成配置与合成存档，不读写游戏目录或真实玩家存档。"""
import json
import os
import re
import shutil
import subprocess

import pytest

from app.modules.rolebook import SCHEMA, enrich, scan
from app.modules.rolebook.build import build


def _tables(n=70):
    npc_rows = []
    for i in range(n):
        nid = 100001 + i
        npc_rows.append({
            'id': nid, 'npcName': '角色%s' % i, 'npcTitle': '侠士', 'gender': 1,
            'propRace': 1, 'propSect': 10 if i % 2 else 0,
            'propLayerId': 51 if i == 0 else (1 + i % 12),
            'layerZeroShowText': '凡人', 'propEvil': -120 if i % 3 == 0 else (50 if i % 3 == 1 else 180),
            'propRepute': 10, 'propCharm': 20, 'initial_wisdom': 15, 'propPersonality': 1,
            'can_be_dao_companion': 1, 'can_spar': 1, 'can_steal': 0, 'can_kill': 1,
            'is_lifespan_protected': 0, 'is_merchant': 0, 'behavior_rule_group_id': 1,
            'age': 25, 'lifespanAdjustment': 0,
            'death_narrative_text': {'zh-Hans': '角色寿元已尽' if i == 1 else ''},
            'talent_slots': [{'fixed_talent_id': 7}], 'element': [1], 'portraitIcon': '',
        })
    npc_rows.append(dict(npc_rows[0], id=200001, npcName='灵兽样本', propLayerId=0,
                         layerZeroShowText='一阶灵兽', can_kill=1, propEvil=-10, propSect=999))
    npc_rows.append(dict(npc_rows[0], id=200002, npcName='未知层样本', propLayerId=888,
                         layerZeroShowText='残魂', propEvil=0))
    npc_rows.append(dict(npc_rows[0], id=-1, npcName='', propLayerId=0))

    def loc(v):
        return {'zh-Hans': v}

    return {
        'tbnpcbasecfg': npc_rows,
        'tbnpcpersonality': [{'id': 1, 'personalityName': loc('坚毅'), 'personalityPrompt': loc('性格色彩：坚韧不拔')}],
        'tbnpcevildesc': [
            {'id': 1, 'min': -200, 'evilName': loc('穷凶极恶'), 'evilPrompt': loc('恶描述')},
            {'id': 2, 'min': -99, 'evilName': loc('自私自利'), 'evilPrompt': loc('私描述')},
            {'id': 3, 'min': 0, 'evilName': loc('冷漠中庸'), 'evilPrompt': loc('中描述')},
            {'id': 4, 'min': 200, 'evilName': loc('心存善念'), 'evilPrompt': loc('善描述')},
            {'id': 5, 'min': 500, 'evilName': loc('大慈大悲'), 'evilPrompt': loc('大慈描述')},
        ],
        'tbnpcreputedesc': [{'id': 1, 'min': 0, 'reputeName': loc('无名'), 'reputePrompt': loc('声望说明')}],
        'tbnpccharmdesc': [{'id': 1, 'min': 0, 'charmName': loc('平凡'), 'charmPrompt': loc('')}],
        'tbnpcwisdomtitle': [{'id': 1, 'min_wisdom': 0, 'name': loc('普通悟性')}],
        'tbnpcintimacy': [{'intimacyRequirement': 0, 'intimacyName': loc('陌路'), 'intimacyPrompt': loc('')},
                          {'intimacyRequirement': 20, 'intimacyName': loc('相识'), 'intimacyPrompt': loc('')}],
        'tbnpctalent': [{'id': 7, 'name': loc('天生神力'), 'effect_desc': loc('力大无穷'), 'quality': 2}],
        'tbnpcinteractgameentry': [{'npcId': 100001, 'subId': 3, 'interactButtonName': loc('论道'),
                                    'interactGameType': 2, 'stateTagName': loc('可切磋'), 'stateTagDesc': loc('说明')}],
        'tbmemoriaentry': [
            {'npc_id': 100001, 'title': loc('初遇'), 'category': 1},
            {'npc_id': 100002, 'title': loc('结缘影像'), 'category': 2},
        ],
        'tbnpctopicchat': [{'npcId': 100001, 'topicName': loc('剑道')}],
        'tbnpcpersuadetopic': [],
        'tbreputationchangerule': [
            {'id': 1003, 'ruleGroupId': 99, 'sourceType': 2, 'minAlignment': 0, 'maxAlignment': 99999,
             'player_alignment_delta': -50, 'cityReputationDelta': 100, 'sectReputationDelta': 0,
             'ruleDesc': loc('验证组规则')},
            {'id': 1005, 'ruleGroupId': 1, 'sourceType': 2, 'minAlignment': -9998, 'maxAlignment': -1,
             'player_alignment_delta': 15, 'cityReputationDelta': -100, 'sectReputationDelta': -100,
             'ruleDesc': loc('击杀负善恶NPC：玩家善恶值+15，城镇与宗门声望各-100')},
            {'id': 1007, 'ruleGroupId': 1, 'sourceType': 2, 'minAlignment': 0, 'maxAlignment': 9998,
             'player_alignment_delta': -15, 'cityReputationDelta': -100, 'sectReputationDelta': -100,
             'ruleDesc': loc('击杀非负善恶NPC：玩家善恶值-15，城镇与宗门声望各-100')},
            {'id': 1002, 'ruleGroupId': 1, 'sourceType': 1, 'minAlignment': -9998, 'maxAlignment': -1,
             'player_alignment_delta': -999, 'cityReputationDelta': -1, 'sectReputationDelta': -1,
             'ruleDesc': loc('非击杀sourceType=1不应混入')},
        ],
        # 旧废弃表若混入配置也绝不能被采用
        'tbalignmentattackgain': [
            {'minNpcAlignment': -999, 'maxNpcAlignment': -1, 'priority': 9, 'playerGoodDelta': 0,
             'playerEvilDelta': 0, 'cityReputationDelta': 0, 'sectReputationDelta': 0, 'ruleDesc': loc('旧假规则')},
        ],
        'tbnpcrelationlabel': [
            {'id': 4, 'label_1': loc('母亲'), 'label_2': loc('女儿')},
            {'id': 20, 'label_1': loc('师父'), 'label_2': loc('徒弟')},
        ],
        'tbnpcrelationnet': [
            {'npc_id_1': 100001, 'npc_id_2': 100002, 'rel_type': 4, 'rel_label_type': 4, 'show_rel_label': True},
            {'npc_id_1': 100001, 'npc_id_2': 100003, 'rel_type': 4, 'rel_label_type': 20, 'show_rel_label': True},
            {'npc_id_1': 100002, 'npc_id_2': 99999999, 'rel_type': 4, 'rel_label_type': 20, 'show_rel_label': True},
        ],
        'tbevilattackprobability': [
            {'alignment_threshold': -1000, 'chase_probability': 100},
            {'alignment_threshold': -100, 'chase_probability': 20},
            {'alignment_threshold': 0, 'chase_probability': 0},
        ],
        'tbcultivaterealm': [
            {'id': 1, 'realm_name': loc('炼气期'), 'next_realm': 2, 'cost_days': [3650]},
            {'id': 5, 'realm_name': loc('化神期'), 'next_realm': None, 'cost_days': [0]},
        ],
        'tbcultivatephase': [
            {'id': 1, 'phase_name': loc('炼气初期'), 'realm': 1},
            {'id': 51, 'phase_name': loc('化神期'), 'realm': 5},
        ],
        'tbcultivatelayer': [{'id': 1, 'phase': 1, 'layer': 1}, {'id': 51, 'phase': 51, 'layer': 1}],
        'tbspace': [],
        'tbsect': [{'id': 10, 'sectName': loc('玄一门')}],
        'tbnpcrace': [{'id': 1, 'raceName': loc('人族')}],
        'tbelement': [{'id': 1, 'element_name': loc('金')}],
        'tbconstants': [{'MORTAL_MAX_LIFESPAN': 100}],
        'tbstrconfig': [{
            'DEFAULT_NPC_PROP_LAYTER_NAME': loc('凡人'),
            'NPC_RELATION_FALLBACK_DAO_COMPANION': loc('道侣'),
            'NPC_RELATION_FALLBACK_MASTER': loc('师父'),
            'NPC_RELATION_FALLBACK_DISCIPLE': loc('徒弟'),
            'NPC_RELATION_FALLBACK_FRIEND': loc('亲友'),
            'NPC_RELATION_FALLBACK_ENEMY': loc('仇敌'),
        }],
    }


def test_build_rules_realms_evil_and_relations():
    assert SCHEMA >= 13
    data = build(_tables(8))
    cards = {c['id']: c for c in data['npcs']}
    m = data['meta']
    assert cards[100001]['realm'] == '化神期' and '·' not in cards[100001]['realm']
    assert cards[100001]['memoria'] == 1 and cards[100001]['bond_anim'] == 0
    assert cards[100002]['memoria'] == 0 and cards[100002]['bond_anim'] == 1
    assert cards[100002]['bond_anim_titles'] == ['结缘影像']
    assert data['stats']['with_memoria'] == 1 and data['stats']['with_bond_anim'] == 1
    assert cards[200001]['realm'] == '一阶灵兽' and cards[200001]['mortal'] == 1
    assert cards[200002]['realm'] == '残魂'
    assert cards[200001]['sect'] == '未知门派'
    assert '999' not in cards[200001]['sect'] and 'sectName' not in cards[200001]['sect']
    assert len(m['kill_rules']) == 3  # 只含 sourceType=2 的 3 条
    kr = m['kill_rules'][cards[100001]['kill_rule']]
    assert kr['align_delta'] == 15 and kr['city_delta'] == -100
    assert cards[100001]['safe_target'] == 1
    non_free = next(c for c in data['npcs'] if c.get('kill_rule', -1) >= 0
                    and m['kill_rules'][c['kill_rule']]['align_delta'] < 0)
    assert non_free['safe_target'] == 0
    # 亲属与师徒双向称谓方向准确
    assert cards[100001]['npc_rels']['女儿'] == ['角色1']
    assert cards[100002]['npc_rels']['母亲'] == ['角色0']
    assert cards[100001]['npc_rels']['徒弟'] == ['角色2']
    assert cards[100003]['npc_rels']['师父'] == ['角色0']
    assert cards[100002]['npc_rels']['徒弟'] == ['未识别角色']
    assert '99999999' not in json.dumps([c['npc_rels'] for c in data['npcs']], ensure_ascii=False)
    assert [r['threshold'] for r in m['chase']] == [-1000, -100]


def test_scan_enrich_states_locs_json_roundtrip_and_live_overrides():
    data = build(_tables(6))
    m = data['meta']
    m['spaces']['501'] = '隐秘旧地甲 / 隐秘旧地乙'
    target_dead, target_gone, target_alive, target_na = 100002, 100004, 100003, 100005
    obj = {
        'spaces': {'u1': {'spaceId': 501}},
        'npcs': {
            'g_new': {'npcCfgId': target_gone, 'worldStatus': 2, 'currentSpaceUuid': 'u1', 'intimacy': 9},
            'd_new': {'npcCfgId': target_dead, 'worldStatus': 2, 'currentSpaceUuid': 'u1'},
            'a_old': {'npcCfgId': target_alive, 'worldStatus': 2, 'currentSpaceUuid': 'u1', 'intimacy': 0},
            'a_new': {'npcCfgId': target_alive, 'worldStatus': 0, 'currentSpaceUuid': 'u1', 'intimacy': 30,
                      'cultivation_state': {'cultivate_layer_id': 0},
                      'sectDiscipleAlignmentDelta': 80,
                      'npc_interaction_runtime': {'special_sub_id': 3}},
            'na': {'npcCfgId': target_na, 'worldStatus': 1, 'currentSpaceUuid': 'u1', 'intimacy': 0},
        },
        'playerModel': {
            'npc_relation': {
                'master_npc_id': target_alive, 'friend_npc_ids': [88888888],
                'deceased_relations': [{'npc_id': target_gone, 'relation_type': 4}],
                'enemy_npc_ids': 7777777,
            },
            'npc_dao_ally': {'npc_ids': [100006]},
        },
    }
    sc_json = json.loads(json.dumps(scan(obj, data)))  # 序列化后 locs/realtime 的 int 键变字符串
    out = enrich({'rows': sc_json}, data)
    by_id = {c['id']: c for c in out['npcs']}
    alive_c = by_id[target_alive]
    assert alive_c['alive'] == 1 and alive_c['present'] is True and alive_c['loc_name'] == '隐秘旧地乙'
    assert alive_c['realm'] == '凡人'  # 实时层 0 覆盖静态炼气层
    base_evil = by_id_base(data, target_alive)
    assert alive_c['evil'] == base_evil + 80
    assert m['evil_tiers'][alive_c['evil_tier']]['min'] <= alive_c['evil']
    assert by_id[target_dead]['gone_reason'] == 'dead' and by_id[target_dead]['alive'] == 0
    assert by_id[target_gone]['gone_reason'] == 'retired' and by_id[target_gone]['alive'] == 0
    na_c = by_id[target_na]
    assert na_c['present'] is False and na_c['gone'] is False and na_c['gone_reason'] == 'absent' and na_c['loc'] == ''
    pjson = json.dumps(out['player'], ensure_ascii=False)
    assert '88888888' not in pjson and '7777777' not in pjson and '未识别角色' in pjson
    assert out['live_stats']['present'] == sum(1 for c in out['npcs'] if c['alive']) == 1
    assert out['live_stats']['absent'] == sum(1 for c in out['npcs'] if c['gone_reason'] == 'absent')


def test_can_kill_enum_values_and_missing_conservative():
    t = _tables(8)
    rows = {r['id']: r for r in t['tbnpcbasecfg']}
    # 覆盖 0/1/2/3、缺失以及 is_lifespan_protected 组合
    cases = {
        100001: (1, 0),   # can_kill=1 普通可攻击可致死
        100002: (1, 1),   # can_kill=1 且寿元保护：ISIL CanAttack/CanCommitKill 不读寿元保护
        100003: (2, 0),   # can_kill=2 可攻击但常规重伤不致死
        100004: (2, 1),   # 配置中 can_kill=2 全部带寿元保护
        100005: (0, 0),   # can_kill=0 → Resolve=3，CanAttack=false
        100006: (3, 0),   # can_kill=3 → Resolve=3，CanAttack=false
    }
    for nid, (ck, lsp) in cases.items():
        rows[nid]['can_kill'] = ck
        rows[nid]['is_lifespan_protected'] = lsp
    # 缺失 can_kill 字段
    del rows[100007]['can_kill']
    rows[100007]['is_lifespan_protected'] = 0
    # 未知枚举值保守处理
    rows[100008]['can_kill'] = 9

    data = build(t)
    cards = {c['id']: c for c in data['npcs']}
    for nid, _lsp in [(100001, 0), (100002, 1)]:
        assert cards[nid]['killable'] == 1 and cards[nid]['attackable'] == 1
    assert cards[100001]['safe_target'] == 1  # 负善恶规则 align_delta=+15 >= 0
    assert cards[100002]['safe_target'] == 0  # 正善恶击杀扣善恶
    for nid in (100003, 100004):
        assert cards[nid]['killable'] == 0 and cards[nid]['attackable'] == 1
        assert cards[nid]['safe_target'] == 0  # 非致死档不算击杀不扣善恶
    for nid in (100005, 100006, 100007, 100008):
        assert cards[nid]['killable'] == 0 and cards[nid]['attackable'] == 0
        assert cards[nid]['safe_target'] == 0
    assert cards[100007]['can_kill'] == -1  # 缺字段明确标 -1，不与 0 混淆

    # 实时关系：npc_relation_graph.edges（state==0 生效）并入详情，且方向/去重/排除规则符合 ISIL
    obj = {
        'npc_relation_graph': {
            'edges': [
                {'a': 0, 'b': 100003, 'type': 2, 'state': 0, 'origin': 1},  # 玩家师父是100003 → 玩家是其徒弟
                {'a': 0, 'b': 100003, 'type': 2, 'state': 0, 'origin': 1},  # 重复边去重
                {'a': 0, 'b': 100004, 'type': 3, 'state': 0, 'origin': 1},  # 100004 是玩家弟子 → 玩家是其师父
                {'a': 100001, 'b': 100002, 'type': 2, 'state': 0, 'origin': 1},  # NPC 间：b 是 a 的师父
                {'a': 100001, 'b': 99999999, 'type': 4, 'state': 0, 'origin': 1},  # 未知对端降级不暴露 id
                {'a': 0, 'b': 100003, 'type': 5, 'state': 1, 'origin': 1},   # state!=0 已结束仇敌不算当前
                {'a': 0, 'b': 100003, 'type': 5, 'state': 0, 'origin': 2},   # origin==2 相识合成边跳过
                {'a': 0, 'b': 100003, 'type': 99, 'state': 0, 'origin': 1},  # 未识别 type 不编造称谓
                {'a': 0, 'type': 4, 'state': 0, 'origin': 1},               # 缺端点 b 跳过
            ],
        },
    }
    sc = json.loads(json.dumps(scan(obj, data)))
    out = enrich({'rows': sc}, data)
    by_id = {c['id']: c for c in out['npcs']}
    assert by_id[100003]['live_rels'] == {'徒弟': ['你']}
    assert by_id[100004]['live_rels'] == {'师父': ['你']}
    assert by_id[100001]['live_rels'].get('师父') == ['角色1']
    assert by_id[100002]['live_rels'].get('徒弟') == ['角色0']
    assert by_id[100001]['live_rels'].get('亲友') == ['未识别角色']
    assert '99999999' not in json.dumps([c.get('live_rels') for c in out['npcs']], ensure_ascii=False)
    # 配置关系与实时关系各自独立保留且互不覆盖
    assert by_id[100001]['npc_rels']['女儿'] == ['角色1']

    # 无图边/缺 rel_type_names 时留白且不报错
    sc_empty = scan({}, data)
    assert sc_empty['live_rels'] == {}
    legacy_meta = json.loads(json.dumps(data))
    legacy_meta['meta'].pop('rel_type_names')
    sc_legacy = scan(obj, legacy_meta)
    assert sc_legacy['live_rels'] == {}

    # RELATIONSHIP_NAME_LIST 非空时优先于 fallback（索引 3/1/2/0/4 对应 type 1/2/3/4/5）
    t2 = _tables(4)
    t2['tbstrconfig'][0]['RELATIONSHIP_NAME_LIST'] = [
        {'zh-Hans': '名0'}, {'zh-Hans': '名1'}, {'zh-Hans': '名2'}, {'zh-Hans': '名3'}, {'zh-Hans': '名4'}]
    assert build(t2)['meta']['rel_type_names'] == {
        '1': '名3', '2': '名1', '3': '名2', '4': '名0', '5': '名4'}


def by_id_base(data, nid):
    return next(c['evil'] for c in data['npcs'] if c['id'] == nid)


def test_legacy_snapshot_enrich_compat():
    legacy = {
        'npcs': [{'id': 3001, 'name': '旧角色', 'evil': -50, 'realm': '炼气初期·一层', 'mortal': 1,
                  'death': '旧角色寿元已尽', 'remaining_years': 10}],
        'meta': {'spaces': {}, 'layers': {}, 'intimacy_tiers': [{'min': 0, 'name': '陌路'}],
                 'alignment_rules': [{'id': 0, 'kind': 'evil', 'good_delta': 0, 'evil_delta': 0,
                                      'city_rep': 0, 'sect_rep': 0}]},
        'stats': {'total': 1},
    }
    out = enrich({'rows': {'states': {}, 'locs': {}}}, legacy)
    assert out['npcs'][0]['name'] == '旧角色' and 'alive' in out['npcs'][0]


NODE_HARNESS = r"""
const fs = require('fs');
const vm = require('vm');
const moduleData = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const jsCode = fs.readFileSync(process.argv[3], 'utf8');
const storeData = {};
const registry = {};
const allCreated = [];

function makeEl(id) {
  const el = {
    id: id || '', className: '', value: '', open: false, textContent: '', style: {}, dataset: {}, attrs: {},
    _innerHTML: '', onclick: null, onchange: null, oninput: null, onkeydown: null,
    classList: {
      _s: new Set(),
      add(c) { this._s.add(c); }, remove(c) { this._s.delete(c); },
      contains(c) { return this._s.has(c); }, toggle(c, on) { if (on) this._s.add(c); else this._s.delete(c); }
    },
    appendChild(c) { return c; },
    addEventListener() {},
    querySelector() { return makeEl('q'); },
    querySelectorAll() { return []; },
    insertAdjacentHTML(pos, html) { this._innerHTML += html; },
    getAttribute(k) { return this.attrs[k] || ''; },
  };
  Object.defineProperty(el, 'innerHTML', {
    get() { return this._innerHTML; },
    set(v) {
      this._innerHTML = String(v);
      const re = /id="([^"]+)"/g; let m;
      while ((m = re.exec(this._innerHTML))) {
        if (!registry[m[1]]) registry[m[1]] = makeEl(m[1]);
      }
    }
  });
  allCreated.push(el);
  return el;
}
function $(id) { if (!registry[id]) registry[id] = makeEl(id); return registry[id]; }

const sandbox = {
  console, JSON, Number, String, Object, Array, Math, Intl, RegExp,
  document: { body: makeEl('body'), createElement: (t) => makeEl('tag:' + t), addEventListener() {} },
  $, esc: (s) => String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'),
  uniq: (arr) => Array.from(new Set(arr)),
  store: { get(k, d) { return storeData[k] ? JSON.parse(JSON.stringify(storeData[k])) : d; }, set(k, v) { storeData[k] = v; } },
  sourceHtml: () => '', registerSearch: () => {},
  entities: { button: () => '<span class="mock-entity-btn"></span>' },
  progressUI: { focus: () => {} },
  localize: () => { sandbox.__localizeCalls = (sandbox.__localizeCalls || 0) + 1; },
  LANG: 'zh',
  DATA: { modules: { rolebook: moduleData } },
};
sandbox.window = sandbox;
sandbox.window.XY_LANG = 'zh';
vm.createContext(sandbox);
vm.runInContext(jsCode, sandbox);
if (typeof sandbox.PROGRESS_VIEWS.rolebook !== 'function') throw new Error('missing PROGRESS_VIEWS.rolebook');
sandbox.PROGRESS_VIEWS.rolebook(sandbox.DATA);

const drawer = allCreated.find(e => e.className === 'rolebook-drawer');
if (!drawer) throw new Error('drawer not created');
function clickCard(id) {
  const fakeCard = { getAttribute: () => String(id) };
  $('rolebook-grid').onclick({ target: { closest: () => fakeCard } });
  return drawer.innerHTML;
}
function countCards(html) { return (html.match(/<article class="rolebook-card /g) || []).length; }
function visibleIds() { return Array.from($('rolebook-grid').innerHTML.matchAll(/data-npc="(\d+)"/g), m => Number(m[1])); }

const viewHtml = $('rolebook').innerHTML;
if (!viewHtml.includes('击杀不扣善恶')) throw new Error('missing new chip label');
if (viewHtml.includes('按 ID')) throw new Error('raw ID sort label leaked');

// 切到全部状态以覆盖大量卡片分页追加
$('rolebook-state').value = '';
$('rolebook-state').onchange();
const initialCount = countCards($('rolebook-grid').innerHTML);
$('rolebook-more').onclick();
const afterMore = countCards($('rolebook-grid').innerHTML);
if (!(initialCount >= 48 && afterMore > initialCount)) throw new Error('loadMore failed ' + initialCount + '->' + afterMore);

// 重置后测状态/关系/旧位置不泄露
$('rolebook-reset').onclick();
const aliveHtml = clickCard(moduleData.__ids.alive);
if (!aliveHtml.includes('隐秘旧地乙')) throw new Error('alive location missing');
if (!aliveHtml.includes('data-loc="raw"')) throw new Error('raw i18n marker missing');
if (aliveHtml.includes('rolebook-relme">你')) throw new Error('inverted relation graph leaked');

const deadHtml = clickCard(moduleData.__ids.dead);
if (!deadHtml.includes('已寿终') || deadHtml.includes('隐秘旧地乙')) throw new Error('dead status/old loc wrong');
const retHtml = clickCard(moduleData.__ids.retired);
if (!retHtml.includes('已退隐') || retHtml.includes('隐秘旧地乙')) throw new Error('retired status/old loc wrong');
if (!retHtml.includes('城镇声望 -100') && retHtml.includes('安全击杀')) throw new Error('old zero-cost text leaked');
const naHtml = clickCard(moduleData.__ids.na);
if (!naHtml.includes('尚未登场') || naHtml.includes('隐秘旧地乙')) throw new Error('not-activated status wrong');
if (naHtml.includes('已退隐') && !naHtml.includes('尚未登场')) throw new Error('na unified into retired');

// 实时关系与配置关系分开展示、称谓方向正确
if (!aliveHtml.includes('实时关系') || !aliveHtml.includes('配置关系')) throw new Error('live/config relation groups missing');
if (!aliveHtml.includes('data-loc="raw">徒弟</span>')) throw new Error('live label from tbstrconfig missing');
const woundHtml = clickCard(moduleData.__ids.wound);
if (!woundHtml.includes('重伤') || !woundHtml.includes('不致死')) throw new Error('can_kill=2 severe-wound note missing');
const missKillHtml = clickCard(moduleData.__ids.missingKill);
if (!missKillHtml.includes('保守按不可攻击')) throw new Error('missing can_kill conservative note missing');
const gridZh = $('rolebook-grid').innerHTML;
if (gridZh.includes('rolebook-ico-met" title="有交情">识<')) throw new Error('single-char icon leaked');

// 善恶档位区间筛选（中庸档 min=0 应含 50、180，不只等于 0）
$('rolebook-state').value = '';
$('rolebook-state').onchange();
$('rolebook-evil').value = 't:2';
$('rolebook-evil').onchange();
const evilIds = visibleIds();
if (!evilIds.length) throw new Error('tier 2 filter empty');
const byId = Object.fromEntries(moduleData.npcs.map(n => [Number(n.id), n]));
if (!evilIds.some(id => byId[id].evil > 0)) throw new Error('tier 2 filter still treats mid as evil==0');

// 有结缘动画筛选：只命中配置了 cat=2 结缘影像的角色，且与「有留影」分开
$('rolebook-reset').onclick();
$('rolebook-state').value = '';
$('rolebook-state').onchange();
if (!$('rolebook-f-bondanim')) throw new Error('missing bond animation chip');
$('rolebook-f-bondanim').onclick();
const bondIds = visibleIds();
if (bondIds.length !== 1 || bondIds[0] !== 100002) throw new Error('bond animation filter wrong: ' + bondIds);
if (!$('rolebook-grid').innerHTML.includes('rolebook-ico-bond')) throw new Error('bond animation icon missing');
const bondHtml = clickCard(100002);
if (!bondHtml.includes('结缘动画') || !bondHtml.includes('结缘影像')) throw new Error('bond animation detail missing');
$('rolebook-f-bondanim').onclick();
$('rolebook-state').value = '';
$('rolebook-state').onchange();

// 英文界面：UI 用英文，配置原文在 data-loc="raw"，空值降级不进 raw
sandbox.LANG = 'en';
sandbox.window.XY_LANG = 'en';
sandbox.PROGRESS_VIEWS.rolebook(sandbox.DATA);
const enView = $('rolebook').innerHTML;
if (!enView.includes('Character Gallery') || !enView.includes('Kill: no karma loss')) throw new Error('EN UI not rendered');
const enDead = clickCard(moduleData.__ids.dead);
if (!enDead.includes('Deceased')) throw new Error('EN dead label missing');
if (enDead.includes('data-loc="raw">未识别角色</span>')) throw new Error('fallback text marked raw');
const enAlive = clickCard(moduleData.__ids.alive);
if (!enAlive.includes('Live relations (from save)') || !enAlive.includes('>You<') || !enAlive.includes('>Male<')) {
  throw new Error('EN live relations / player / gender localization missing');
}
if (enAlive.includes('尚未结识，暂无好感记录。') || enAlive.includes('>住处<')) throw new Error('EN residual Chinese UI text');
$('rolebook-evil').value = ''; $('rolebook-evil').onchange();
const enGrid = $('rolebook-grid').innerHTML;
if (!enGrid.includes('>Spar<') || !enGrid.includes('>Steal<') || !enGrid.includes('>Trader<')) throw new Error('EN ability words missing');
if (!enGrid.includes('>Bond<')) throw new Error('EN bond animation icon missing');
for (const ch of ['识','宅','道','切','窃','影','商']) {
  if (enGrid.includes('>' + ch + '<')) throw new Error('EN single-char Chinese icon leaked: ' + ch);
}
console.log('JS_VIEW_OK');
"""


def test_view_js_offline_harness_and_css_scope(tmp_path):
    node = shutil.which('node')
    if not node:
        pytest.skip('node unavailable')
    tables = _tables(75)
    trows = {r['id']: r for r in tables['tbnpcbasecfg']}
    trows[100001]['can_steal'] = 1
    trows[100001]['is_merchant'] = 1
    trows[100006]['can_kill'] = 2
    del trows[100007]['can_kill']  # 缺字段在 build 前删除模拟真实缺失
    data = build(tables)
    data['meta']['spaces']['501'] = '隐秘旧地甲 / 隐秘旧地乙'
    obj = {
        'spaces': {'u1': {'spaceId': 501}},
        'npcs': {
            'a': {'npcCfgId': 100001, 'worldStatus': 0, 'currentSpaceUuid': 'u1', 'intimacy': 40,
                  'npc_interaction_runtime': {'special_sub_id': 3}},
            'd': {'npcCfgId': 100002, 'worldStatus': 2, 'currentSpaceUuid': 'u1'},
            'r': {'npcCfgId': 100004, 'worldStatus': 2, 'currentSpaceUuid': 'u1'},
            'n': {'npcCfgId': 100005, 'worldStatus': 1, 'currentSpaceUuid': 'u1'},
            'w': {'npcCfgId': 100006, 'worldStatus': 0, 'currentSpaceUuid': 'u1'},
            'm': {'npcCfgId': 100007, 'worldStatus': 0, 'currentSpaceUuid': 'u1'},
        },
        'playerModel': {'npc_relation': {'friend_npc_ids': [100001]}},
        'npc_relation_graph': {'edges': [
            {'a': 0, 'b': 100001, 'type': 2, 'state': 0, 'origin': 1},
        ]},
    }
    enriched = enrich({'rows': json.loads(json.dumps(scan(obj, data)))}, data)
    enriched['__ids'] = {'alive': 100001, 'dead': 100002, 'retired': 100004, 'na': 100005,
                         'wound': 100006, 'missingKill': 100007}
    data_file = tmp_path / 'rolebook_fixture.json'
    data_file.write_text(json.dumps(enriched, ensure_ascii=False), encoding='utf-8')
    harness_file = tmp_path / 'harness.js'
    harness_file.write_text(NODE_HARNESS, encoding='utf-8')
    js_path = os.path.join(os.path.dirname(__file__), 'view.js')
    subprocess.run(['node', '--check', js_path], check=True)
    proc = subprocess.run([node, str(harness_file), str(data_file), js_path],
                          capture_output=True, text=True, encoding='utf-8', timeout=60)
    assert proc.returncode == 0, proc.stdout + '\n' + proc.stderr
    assert 'JS_VIEW_OK' in proc.stdout

    css_path = os.path.join(os.path.dirname(__file__), 'view.css')
    css = open(css_path, encoding='utf-8').read()
    for chunk in re.sub(r'@media[^{]+\{', '', css).split('}'):
        if '{' not in chunk or chunk.strip().startswith('/*'):
            continue
        sel = chunk.split('{', 1)[0].strip()
        if sel and not sel.startswith('@'):
            assert all('rolebook' in part for part in sel.split(',')), sel


def test_topic_attributes_dynamic():
    """话题达成条件与心情奖励从配置动态派生；新增配置不改代码即生效。"""
    tables = _tables(n=1)
    tables['tbitem'] = [{'id': 11, 'itemName': {'zh-Hans': '亲密度'}}]
    tables['tbrewarddrop'] = [{'id': 900001, 'variants': [
        {'type': 1, 'dropList': [{'itemId': 11, 'itemCountMin': 5, 'itemCountMax': 5}]}]}]
    tables['tbnpcmood'] = [{'id': 900001, 'moodName': {'zh-Hans': '心绪郁结'},
                            'moodTagDesc': {'zh-Hans': '心绪郁结，似乎需要有人倾听。'},
                            'rewardDropId': 900001}]

    def mood_gate(mid):
        return {'func': ['call', {'location': {}, 'name': '当前心情为',
                'arguments': [['int', {'location': {}, 'value': mid}]]}], 'args': []}

    def settle_mood():
        return {'func': ['call', {'location': {}, 'name': '结算当前NPC心情'}], 'args': []}

    tables['tbnpctopicchat'] = [
        {'npcId': 100001, 'topicName': {'zh-Hans': '兵器放下看看'},
         'topicGoal': {'zh-Hans': '具体回应，不要求奉承'}, 'completeEffect': {'func': '', 'args': []}},
        {'npcId': 100001, 'topicName': {'zh-Hans': '旧锤换了柄'},
         'topicGoal': {'zh-Hans': '回应喜事'}, 'unlockCondition': mood_gate(900001),
         'completeEffect': settle_mood()},
    ]
    data = build(tables)
    card = next(c for c in data['npcs'] if c['id'] == 100001)
    assert card['topics'] == 2
    assert card['topic_titles'] == ['兵器放下看看', '旧锤换了柄']
    items = card['topic_items']
    assert items[0]['goal'] == '具体回应，不要求奉承'
    assert 'mood_topic' not in items[0]
    assert items[1]['mood_topic'] == 1
    assert items[1]['mood'] == '心绪郁结'
    assert items[1]['reward'] == '亲密度 +5'

    tables['tbnpcmood'].append({'id': 900002, 'moodName': {'zh-Hans': '神采飞扬'},
                                'moodTagDesc': {'zh-Hans': '神采飞扬，正适合聊些开心事。'},
                                'rewardDropId': 900002})
    tables['tbrewarddrop'].append({'id': 900002, 'variants': [
        {'type': 1, 'dropList': [{'itemId': 11, 'itemCountMin': 10, 'itemCountMax': 10}]}]})
    tables['tbnpctopicchat'].append({'npcId': 100001, 'topicName': {'zh-Hans': '新话题'},
                                     'topicGoal': {'zh-Hans': '新条件'},
                                     'unlockCondition': mood_gate(900002),
                                     'completeEffect': settle_mood()})
    card2 = next(c for c in build(tables)['npcs'] if c['id'] == 100001)
    assert card2['topics'] == 3
    assert card2['topic_items'][2]['mood'] == '神采飞扬'
    assert card2['topic_items'][2]['reward'] == '亲密度 +10'

    js = open(os.path.join(os.path.dirname(__file__), 'view.js'), encoding='utf-8').read()
    assert 'topic_items' in js and '达成条件' in js and '完成奖励' in js

