/* 场景收集：按父级地区分组的紧凑列表（房间探索摆件 + 灵材采集点）。 */
(function(){
const UI_KEY='worldapart.scene_collect.ui.v2';
const DEFAULTS={tab:'exp',exp_only:1,har_only:1,q:'',reachable:0};
const L=(zh,en)=>window.XY_LANG==='en'?en:zh;
let ui=Object.assign({},DEFAULTS,store.get(UI_KEY,{}));
if(ui.tab!=='exp'&&ui.tab!=='har')ui.tab='exp';
let openSets={exp:new Set(),har:new Set()};
let searchOpen=new Set();
let seeded={exp:false,har:false};
let CUR_GK='';

function save(){store.set(UI_KEY,ui)}
function n(v){const x=Number(v);return Number.isFinite(x)?x:0}
function fmt(v){return n(v).toLocaleString('zh-CN')}
function escT(s){return esc(String(s==null?'':s))}
function rawSpan(s){return `<span data-loc="raw">${escT(s)}</span>`}
function realmBadge(room){
 if(!room.realm_req_name)return '';
 return `<span class="sc-badge ${room.realm_locked?'warn':'ok'}">${escT(L('需','Needs '))}${rawSpan(room.realm_req_name)}</span>`;
}

function durText(units){
  const total=Math.max(0,Math.floor(n(units))),days=Math.floor(total/12),u=total%12;
  if(window.XY_LANG==='en'){
    if(days&&u)return `${days}d ${u}u`;
    if(days)return `${days}d`;
    return `${Math.max(1,u)}u`;
  }
  if(days&&u)return `${days}天${u}时辰`;
  if(days)return `${days}天`;
  return `${Math.max(1,u)}时辰`;
}

function dateHtml(r){
  const p=r.date_parts;
  if(p&&p.year){
    const u=String(p.unit||'');
    const uHtml=u?(p.unit_raw?rawSpan(u):escT(u)):'';
    if(window.XY_LANG==='en'){
      return `<span>Year</span> <span class="sc-num">${n(p.year)}</span> · <span>Month</span> <span class="sc-num">${n(p.month)}</span> · <span>Day</span> <span class="sc-num">${n(p.day)}</span>${u?` · ${uHtml}`:''}`;
    }
    return `<span class="sc-num">${n(p.year)}</span>年<span class="sc-num">${n(p.month)}</span>月<span class="sc-num">${n(p.day)}</span>日 ${uHtml}${u&&!p.unit_has_hour?'时':''}`;
  }
  return escT(r.date_text||L('未知','Unknown'));
}

function filteredRooms(r){
  const q=(ui.q||'').trim().toLowerCase();
  if(ui.tab==='exp'){
    const only=!!n(ui.exp_only);
    return (r.explore_rooms||[]).filter(x=>(!only||x.remaining>0)&&(!n(ui.reachable)||!x.realm_locked)&&(!q||String(x.search_all||'').toLowerCase().includes(q)));
  }
  const only=!!n(ui.har_only);
  return (r.harvest_rooms||[]).filter(x=>(!only||x.avail>0)&&(!n(ui.reachable)||!x.realm_locked)&&(!q||String(x.search_all||'').toLowerCase().includes(q)));
}

function buildGroups(rooms,tab){
  tab=tab||ui.tab;
  const map=new Map();
  rooms.forEach(room=>{
    const k=String(room.group_key||room.group||room.key);
    if(!map.has(k))map.set(k,{key:k,label:room.group||room.region||room.name,labelRaw:room.group_raw!==false,cur:false,rooms:[]});
    const g=map.get(k);
    g.rooms.push(room);
    if(room.current||(CUR_GK&&String(room.group_key)===CUR_GK))g.cur=true;
  });
  const arr=[...map.values()];
  arr.forEach(g=>{
    const open=g.rooms.filter(r=>!r.realm_locked);
    g.open=open.length>0;
    g.locked=!g.open;
    g.reqName=(g.rooms.find(r=>r.realm_locked)||{}).realm_req_name||'';
    if(tab==='exp'){
      g.val=open.reduce((s,r)=>s+n(r.remaining),0);
      g.total=g.rooms.reduce((s,r)=>s+n(r.total),0);
    }else{
      g.val=open.reduce((s,r)=>s+n(r.avail),0);
      g.total=g.rooms.reduce((s,r)=>s+n(r.total),0);
    }
  });
  arr.sort((a,b)=>(b.cur-a.cur)||(b.open-a.open)||((b.val>0)-(a.val>0))||(b.val-a.val)||String(a.label).localeCompare(String(b.label),'zh-CN'));
  return arr;
}

function seedGroup(tab,allRooms){
  if(seeded[tab])return;
  seeded[tab]=true;
  const gs=buildGroups(allRooms,tab);
  const cur=gs.find(g=>g.cur)||gs[0];
  if(cur)openSets[tab].add(cur.key);
}

function expRow(room){
  const pts=room.points||[];
  const remPts=pts.filter(p=>!p.done),donePts=pts.filter(p=>p.done);
  const remHtml=remPts.map(p=>`${p.name_raw?`<b data-loc="raw">${escT(p.name)}</b>`:`<b>${escT(p.name)}</b>`} <span>${escT(p.reward||L('奖励待识别','Reward pending'))}</span>`).join('<span class="sc-sep">；</span>');
  const doneTip=donePts.length?`${L('已收：\n','Collected:\n')}`+donePts.map(p=>'· '+p.name+'（'+(p.reward||'')+'）').join('\n'):'';
  const cond=remPts.some(p=>p.cond)?`<em class="sc-cond">${escT(L('条件待核','Check condition'))}</em>`:'';
  const info=room.remaining
    ?`<div class="sc-r-info" title="${escT(doneTip)}">${remHtml}${donePts.length?`<span class="sc-inline-note">（<span>${L('另已收','also collected')}</span> <span class="sc-num">${donePts.length}</span> <span>${L('个，悬停查看）','(hover to view)')}</span></span>`:''}${cond}</div>`
    :`<div class="sc-r-info sc-muted">${escT(L('全部摆件已收集','All ornaments collected'))}</div>`;
  const badge=room.remaining?`<span class="sc-badge ok">${escT(L('剩','Left'))} <span class="sc-num">${n(room.remaining)}</span>/${n(room.total)}</span>`:`<span class="sc-badge">${escT(L('已收完','All collected'))}</span>`;
  const nameHtml=room.name_raw?rawSpan(room.name):escT(room.name);
  return `<div class="sc-row${room.remaining?'':' off'}">
    <div class="sc-r-name" title="${escT(room.path_text)}">${nameHtml}${realmBadge(room)}</div>
    <div class="sc-r-badge">${badge}</div>
    ${info}
  </div>`;
}

function harRow(room){
  const gain=room.avail?`<div class="sc-h-gain"><span>${escT(L('可收：','Ready:'))}</span><span>${escT(room.gain_text||L('材料待识别','Materials pending'))}</span></div>`:`<div class="sc-muted">${escT(L('当前冷却中','On cooldown'))}</div>`;
  const cd=room.next_rem!=null&&room.full_rem!=null
    ?`<div class="sc-h-sub"><span>${escT(L('最早恢复','Next recovery'))}</span> <span class="sc-num">${escT(durText(room.next_rem))}</span><span> · </span><span>${escT(L('全部恢复','Full recovery'))}</span> <span class="sc-num">${escT(durText(room.full_rem))}</span></div>`
    :'';
  const included=n(room.free_included);
  const pendingFree=Math.max(0,n(room.free_cnt)-included);
  const freeParts=[];
  if(included)freeParts.push(`<div class="sc-h-sub"><span>${escT(L('免费窗口已计入','Free window included:'))}</span> <span class="sc-num sc-hl">${fmt(included)}</span> <span>${escT(L('槽（免精力再采 1 次）','extra slot(s), 0 stamina'))}</span></div>`);
  if(pendingFree)freeParts.push(`<div class="sc-h-sub"><span>${escT(L('免费窗口','Free window'))}</span> <span class="sc-num">${fmt(pendingFree)}</span> <span>${escT(L('槽（需对应天赋生效，未计入可收）','slot(s) not counted; needs active talent'))}</span></div>`);
  const free=freeParts.join('');
  const stTip=n(room.stamina_min)?`${L('基础精力 ','Base stamina ')}${n(room.stamina_min)}${L('/槽','/slot')}`:'';
  const tip=(window.XY_LANG==='en'
    ?[stTip,room.next_rem!=null?`${L('Next recovery ','Next recovery ')}${durText(room.next_rem)}`:'',included?`${L('Free window included: ','Free window included: ')}${included}`:''].filter(Boolean).join('\n')
    :[room.stamina_text,room.cd_tip].filter(Boolean).join('\n'));
  const nameHtml=room.name_raw?rawSpan(room.name):escT(room.name);
  return `<div class="sc-row${room.avail?'':' off'}" title="${escT(tip)}">
    <div class="sc-r-name" title="${escT(room.path_text||tip)}">${nameHtml}${realmBadge(room)}</div>
    <div class="sc-r-badge"><span class="sc-badge${room.avail?' ok':''}"><span class="sc-num">${n(room.avail)}</span>/${n(room.total)}</span></div>
    <div class="sc-r-info">${slotMatches(room)}${gain}${free}${cd}</div>
  </div>`;
}

function slotMatches(room){
  const q=(ui.q||'').trim().toLowerCase();
  if(!q)return '';
  return (room.slots||[]).flatMap(slot=>(slot.materials||[])
    .filter(m=>m.name.toLowerCase().includes(q)).map(m=>{
      const state=slot.ready?L('槽位可收','Slot ready'):slot.unknown?L('冷却待核','Time unknown'):
        L('恢复还需 ','Ready in ')+durText(slot.remaining);
      const label=m.name+(m.random?L('（随机）',' (random)'):'');
      const title=DATA.enabled.includes('items')
        ? `<button class="xy-link" data-material="${m.id}">${escT(label)} ↗</button>`:rawSpan(label);
      return `<div class="sc-h-sub">${title} · ${escT(state)}</div>`;
    })).join('');
}

function groupHtml(g,openSet,isSearching){
  const isOpen=isSearching||openSet.has(g.key);
  const curBadge=g.cur?`<em class="sc-badge here">${escT(L('当前所在','Current area'))}</em>`:'';
  const lockBadge=g.locked&&g.reqName?realmBadge({realm_req_name:g.reqName,realm_locked:true}):'';
  const stat=ui.tab==='exp'
    ?`<span class="sc-g-stat"><em class="sc-badge${g.val?' ok':''}"><span>${escT(L('摆件未收','Ornaments left'))}</span> <span class="sc-num">${fmt(g.val)}</span></em><span><span class="sc-num">${g.rooms.length}</span> ${escT(L('间房','rooms'))}</span></span>`
    :`<span class="sc-g-stat"><em class="sc-badge${g.val?' ok':''}"><span>${escT(L('可收槽位','Ready slots'))}</span> <span class="sc-num">${fmt(g.val)}</span></em><span><span class="sc-num">${g.rooms.length}</span> <span>${escT(L('处场景 · 共','scenes · total'))}</span> <span class="sc-num">${fmt(g.total)}</span> <span>${escT(L('槽','slots'))}</span></span></span>`;
  return `<details class="sc-group" data-gk="${escT(g.key)}"${isOpen?' open':''}>
    <summary><span class="sc-arrow">›</span><b class="sc-g-title" title="${escT(g.label)}">${g.labelRaw?rawSpan(g.label):escT(g.label)}</b>${curBadge}${lockBadge}${stat}</summary>
    <div class="sc-rows">${g.rooms.map(ui.tab==='exp'?expRow:harRow).join('')}</div>
  </details>`;
}

function activeOpenSet(){
  return (ui.q||'').trim()?searchOpen:openSets[ui.tab];
}

function updateOpenAllBtn(panel,groups){
  const btn=panel.querySelector('#sc-open-all');
  if(!btn)return;
  const set=activeOpenSet();
  const allOpen=groups.length>0&&groups.every(g=>set.has(g.key));
  btn.textContent=allOpen?L('全部收起','Collapse all'):L('全部展开','Expand all');
  btn.dataset.mode=allOpen?'collapse':'expand';
}

function paintBody(panel,r){
  const body=panel.querySelector('#sc-body'),count=panel.querySelector('#sc-count');
  if(!body||!count)return;
  const list=filteredRooms(r);
  const groups=buildGroups(list);
  const set=activeOpenSet();
  const isSearching=!!(ui.q||'').trim();
  const allCount=(ui.tab==='exp'?(r.explore_rooms||[]):(r.harvest_rooms||[])).length||0;
  const unitZh=ui.tab==='exp'?'间房':'处场景',unitEn=ui.tab==='exp'?'rooms':'scenes';
  count.innerHTML=`<span>${L('当前显示 ','Showing ')}</span><span class="sc-num">${list.length}</span> <span>${escT(L(unitZh,unitEn))}</span><span> · </span><span class="sc-num">${groups.length}</span> <span>${escT(L('个地区','region groups'))}</span><span> · </span><span>${escT(L('配置共','Configured total'))} </span><span class="sc-num">${allCount}</span><span>${escT(isSearching?L(' · 搜索已自动展开命中地区',' · matched regions expanded'):L(' · 点击地区标题展开/收起，可同时展开多个',' · click region headers to toggle; multiple can stay open'))}</span>`;
  body.innerHTML=groups.length?groups.map(g=>groupHtml(g,set,isSearching)).join(''):`<div class="empty">${escT(L('当前筛选下没有结果，试试清空搜索或点右侧切换「显示全部」','No results under current filter. Clear search or switch to Show all.'))}</div>`;
  body.querySelectorAll('details.sc-group').forEach(d=>{
    d.ontoggle=function(){
      const target=activeOpenSet(),k=d.dataset.gk;
      if(d.open)target.add(k);else target.delete(k);
      updateOpenAllBtn(panel,buildGroups(filteredRooms(r)));
    };
  });
  updateOpenAllBtn(panel,groups);
}

function rulesHtml(r){
  const talentNote=r.free_harvest_talent
    ?`<li>${esc(L('当前已从道友已生效天赋中识别到免费采集效果，符合条件的免费窗口槽位已计入可收数量与本次收益。','Free-harvest talent is active on your Dao allies; eligible free-window slots are included in ready counts and rewards.'))}</li>`
    :'';
  return `<details class="sc-rules"><summary>${escT(L('规则与口径说明','Rules and scope'))}</summary>
    <ul>
      <li>${esc(L('「房间探索」是普通子场景里的茶壶、宫灯、陶罐等固定摆件，一次性收集，点完后图标消失、跨天与重进不刷新；同一位置的多类型交互行已按探索点去重。','Room exploration covers fixed ornaments (teapots, lanterns, jars, etc.) in normal sub-spaces: collected once, disappearing after use and never refreshing across days or re-entry; duplicate interaction rows at the same spot are deduplicated by exploration point.'))}</li>
      <li>${esc(L('「灵材采集」统计灵矿场、灵药园等专用采集房间（不含副本会话场景）。槽位采后进入冷却，存档记录的是预计恢复时间；到期的旧冷却键会因游戏惰性清理而残留，本页已按当前游戏时间换算。悬停行可查看恢复时间与单槽基础精力。','Spirit-material harvest counts dedicated rooms such as mines and herb gardens (excluding dungeon session scenes). Harvested slots enter cooldown recorded in the save; expired cooldown keys that linger due to lazy cleanup are converted against current game time. Hover a row for recovery timing and base stamina per slot.'))}</li>
      <li>${esc(L('当前配置基础冷却为 ','Configured base cooldown: '))}<span class="sc-num">${escT(r.cooldown_days||'—')}</span>${esc(L(' 天（按游戏日历月天数与时辰表换算，不是固定一个自然月），基础精力消耗 ',' day(s) (from game calendar month lengths and time-unit table, not one fixed month); base stamina cost '))}<span class="sc-num">${escT(r.stamina_cost||'—')}</span>${esc(L('/槽（未计天赋减免，精力不足时游戏内不可采集）。',' per slot (talent stamina reduction not included; harvesting is blocked in game when stamina is insufficient).'))}</li>
      <li>${esc(L('掉落按当前角色境界层匹配奖励变体：数量区间内的同种物品在「本次可收」里合并累加；概率嵌套池与权重池可能产出、非每次必得的物品统一标为「随机」。','Drops match reward variants by current cultivation layer: fixed quantity ranges merge additively into ready rewards; probabilistic nested pools and weighted pools are marked Random instead of guaranteed.'))}</li>
      <li>${esc(L('免费采集窗口在道友对应天赋生效且存档免费窗口未过期时，可免精力额外采集 1 次，这部分已计入可收槽数与收益；随机立即刷新冷却、精力减免与天赋额外材料属于概率或独立加成，未并入确定收益。分组名称取自配置里的上级地图，不写死地区列表。','Free-harvest windows allow one extra harvest with 0 stamina while the corresponding Dao-ally talent is active and the saved window has not expired; those slots are included in ready counts and rewards. Random cooldown refresh, talent stamina reduction, and bonus talent materials are not merged into guaranteed gains. Group names come from parent map config.'))}</li>
      ${talentNote}
    </ul>
  </details>`;
}

function renderSceneCollect(DATA){
  const panel=$('scene_collect');
  if(!panel)return;
  const m=(DATA.modules||{}).scene_collect||{};
  const r=m.rows||{},t=r.totals||{};
  CUR_GK=String(r.cur_group_key||'');
  seedGroup('exp',r.explore_rooms||[]);
  seedGroup('har',r.harvest_rooms||[]);
  const expOnly=ui.tab==='exp'&&n(ui.exp_only),harOnly=ui.tab==='har'&&n(ui.har_only);
  const warnHtml=(r.warnings||[]).length?`<div class="sc-warn">${(r.warnings||[]).map(esc).join('<br>')}</div>`:'';
  const hasSave=!!r.has_save;
  const toggleLabel=ui.tab==='exp'?(expOnly?L('只看未收完','Unfinished only'):L('显示全部','Show all')):(harOnly?L('只看可收','Ready only'):L('显示全部','Show all'));
  const toggleOn=ui.tab==='exp'?expOnly:harOnly;
  const expTabInner=hasSave
    ?`<span>${escT(L('房间探索 剩','Rooms left'))}</span> <span class="sc-num">${fmt(t.exp_remaining)}</span>`
    :`<span>${escT(L('房间探索 共','Total rooms'))}</span> <span class="sc-num">${(r.explore_rooms||[]).length}</span>`;
  const harTabInner=hasSave
    ?`<span>${escT(L('灵材采集 可收','Harvest ready'))}</span> <span class="sc-num">${fmt(t.harvest_avail)}</span>`
    :`<span>${escT(L('灵材采集 共','Total scenes'))}</span> <span class="sc-num">${(r.harvest_rooms||[]).length}</span>`;

  panel.innerHTML=sourceHtml(m)+
    `<div class="sc-top">
      <span>${escT(L('游戏时间','Game time'))} <b>${dateHtml(r)}</b></span>
      <span>${escT(L('当前位置','Current location'))} <b>${r.current_raw?rawSpan(r.current_text):escT(r.current_text||L('未知','Unknown'))}</b></span>
      <span>${escT(L('摆件未收','Ornaments left'))} <b class="sc-hl">${hasSave?fmt(t.exp_remaining):escT(L('待识别','Unknown'))}</b>${hasSave?esc(L(' 处','')):''}</span>
      <span>${escT(L('采集可收','Harvest ready'))} <b class="sc-hl">${hasSave?fmt(t.harvest_avail):escT(L('待识别','Unknown'))}</b>${hasSave?esc(L(' 槽','')):''}</span>
      ${hasSave?`<span>${escT(L('当前精力','Current stamina'))} <b class="sc-num">${fmt(r.stamina_cur)}</b></span>`:''}
      ${r.cur_realm_name?`<span>${escT(L('当前境界','Current realm'))} <b>${rawSpan(r.cur_realm_name)}</b></span>`:''}
      ${n(r.realm_locked_rooms)?`<span>${escT(L('境界未到房间','Realm-locked rooms'))} <b class="sc-hl">${fmt(r.realm_locked_rooms)}</b></span>`:''}
    </div>`+warnHtml+
    `<div class="sc-controls">
      <div class="sc-seg">
        <button type="button" data-tab="exp" class="${ui.tab==='exp'?'on':''}">${expTabInner}</button>
        <button type="button" data-tab="har" class="${ui.tab==='har'?'on':''}">${harTabInner}</button>
      </div>
      <input id="sc-q" type="text" value="${escT(ui.q)}" placeholder="${escT(L('搜索地区 / 房间 / 摆件 / 材料','Search region / room / ornament / material'))}">
      <button type="button" id="sc-open-all" class="sc-tool">${escT(L('全部展开','Expand all'))}</button>
      <button type="button" id="sc-toggle" class="sc-tool${toggleOn?' on':''}">${escT(toggleLabel)}</button>
      <button type="button" id="sc-reach" class="sc-tool${n(ui.reachable)?' on':''}">${escT(L('只看可达','Reachable'))}</button>
    </div>
    <div id="sc-count" class="sc-count"></div>
    <div id="sc-body"></div>`+rulesHtml(r);

  panel.querySelectorAll('[data-tab]').forEach(btn=>{
    btn.onclick=function(){
      if(ui.tab===btn.dataset.tab)return;
      ui.tab=btn.dataset.tab;save();
      renderSceneCollect(DATA);
    };
  });
  const q=panel.querySelector('#sc-q');
  if(q)q.oninput=function(){
    ui.q=this.value;
    searchOpen=new Set(buildGroups(filteredRooms(r)).map(g=>g.key));
    save();paintBody(panel,r);
  };
  const openAll=panel.querySelector('#sc-open-all');
  if(openAll)openAll.onclick=function(){
    const groups=buildGroups(filteredRooms(r)),target=activeOpenSet();
    if(openAll.dataset.mode==='collapse')target.clear();
    else groups.forEach(g=>target.add(g.key));
    paintBody(panel,r);
  };
  const tog=panel.querySelector('#sc-toggle');
  if(tog)tog.onclick=function(){
    if(ui.tab==='exp')ui.exp_only=n(ui.exp_only)?0:1;else ui.har_only=n(ui.har_only)?0:1;
    save();renderSceneCollect(DATA);
  };
  const reach=panel.querySelector('#sc-reach');
  if(reach)reach.onclick=function(){ui.reachable=n(ui.reachable)?0:1;save();renderSceneCollect(DATA)};
  const body=panel.querySelector('#sc-body');
  if(body)body.onclick=e=>{
    const button=e.target.closest('[data-material]');
    if(button)window.PROGRESS_GOTO('items',{source:button.dataset.material});
  };
  paintBody(panel,r);
}

window.PROGRESS_GOTO_scene_collect=function(name){
  if(!name)return false;
  if(typeof name==='object'){
    ui.q=String(name.q||'');ui.tab=name.tab==='har'?'har':'exp';
    if(ui.tab==='har')ui.har_only=0;else ui.exp_only=1;
  }else if(typeof name==='string'){
    ui.q=name;ui.tab='har';ui.har_only=0;
  }else return false;
  const r=DATA.modules.scene_collect.rows;
  searchOpen=new Set(buildGroups(filteredRooms(r)).map(g=>g.key));
  renderSceneCollect(DATA);
  return progressUI.focus($('sc-q'));
};

window.PROGRESS_VIEWS=window.PROGRESS_VIEWS||{};
window.PROGRESS_VIEWS['scene_collect']=renderSceneCollect;
})();
