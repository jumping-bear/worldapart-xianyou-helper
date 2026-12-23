/* 场景收集：按父级地区分组的紧凑列表（房间探索摆件 + 灵材采集点）。 */
(function(){
const UI_KEY='worldapart.scene_collect.ui.v2';
const DEFAULTS={tab:'exp',exp_only:1,har_only:1,q:''};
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

function filteredRooms(r){
  const q=(ui.q||'').trim().toLowerCase();
  if(ui.tab==='exp'){
    const only=!!n(ui.exp_only);
    return (r.explore_rooms||[]).filter(x=>(!only||x.remaining>0)&&(!q||String(x.search_all||'').toLowerCase().includes(q)));
  }
  const only=!!n(ui.har_only);
  return (r.harvest_rooms||[]).filter(x=>(!only||x.avail>0)&&(!q||String(x.search_all||'').toLowerCase().includes(q)));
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
    if(tab==='exp'){
      g.val=g.rooms.reduce((s,r)=>s+n(r.remaining),0);
      g.total=g.rooms.reduce((s,r)=>s+n(r.total),0);
    }else{
      g.val=g.rooms.reduce((s,r)=>s+n(r.avail),0);
      g.total=g.rooms.reduce((s,r)=>s+n(r.total),0);
    }
  });
  arr.sort((a,b)=>(b.cur-a.cur)||((b.val>0)-(a.val>0))||(b.val-a.val)||String(a.label).localeCompare(String(b.label),'zh-CN'));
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
  const remHtml=remPts.map(p=>`<b${p.name_raw?' data-loc="raw"':''}>${escT(p.name)}</b> <span>${escT(p.reward||'奖励待识别')}</span>`).join('<span class="sc-sep">；</span>');
  const doneTip=donePts.length?('已收：\n'+donePts.map(p=>'· '+p.name+'（'+(p.reward||'')+'）').join('\n')):'';
  const cond=remPts.some(p=>p.cond)?'<em class="sc-cond">条件待核</em>':'';
  const info=room.remaining
    ?`<div class="sc-r-info" title="${escT(doneTip)}">${remHtml}${donePts.length?`<span class="sc-inline-note">（另已收 ${donePts.length} 个，悬停查看）</span>`:''}${cond}</div>`
    :`<div class="sc-r-info sc-muted">全部摆件已收集</div>`;
  const badge=room.remaining?`<span class="sc-badge ok">剩 ${n(room.remaining)}/${n(room.total)}</span>`:'<span class="sc-badge">已收完</span>';
  return `<div class="sc-row${room.remaining?'':' off'}">
    <div class="sc-r-name" title="${escT(room.path_text)}"${room.name_raw?' data-loc="raw"':''}>${escT(room.name)}</div>
    <div class="sc-r-badge">${badge}</div>
    ${info}
  </div>`;
}

function harRow(room){
  const gain=room.avail?`<div class="sc-h-gain"><span>可收：</span><span>${escT(room.gain_text||'材料待识别')}</span></div>`:'<div class="sc-muted">当前冷却中</div>';
  const cd=room.next_text?`<div class="sc-h-sub">${escT(room.next_text)} · ${escT(room.full_text)}</div>`:'';
  const free=n(room.free_cnt)?`<div class="sc-h-sub">免费窗口 ${n(room.free_cnt)} 槽（需对应天赋生效，未计入可收）</div>`:'';
  const tip=[room.stamina_text,room.cd_tip].filter(Boolean).join('\n');
  return `<div class="sc-row${room.avail?'':' off'}" title="${escT(tip)}">
    <div class="sc-r-name" title="${escT(room.path_text||tip)}"${room.name_raw?' data-loc="raw"':''}>${escT(room.name)}</div>
    <div class="sc-r-badge"><span class="sc-badge${room.avail?' ok':''}">${n(room.avail)}/${n(room.total)}</span></div>
    <div class="sc-r-info">${gain}${free}${cd}</div>
  </div>`;
}

function groupHtml(g,openSet,isSearching){
  const isOpen=isSearching||openSet.has(g.key);
  const curBadge=g.cur?'<em class="sc-badge here">当前所在</em>':'';
  const stat=ui.tab==='exp'
    ?`<span class="sc-g-stat"><em class="sc-badge${g.val?' ok':''}">剩 ${fmt(g.val)} 摆件</em><span>${g.rooms.length} 间房</span></span>`
    :`<span class="sc-g-stat"><em class="sc-badge${g.val?' ok':''}">可收 ${fmt(g.val)} 槽</em><span>${g.rooms.length} 处场景 · 共 ${fmt(g.total)} 槽</span></span>`;
  return `<details class="sc-group" data-gk="${escT(g.key)}"${isOpen?' open':''}>
    <summary><span class="sc-arrow">›</span><b class="sc-g-title" title="${escT(g.label)}"${g.labelRaw?' data-loc="raw"':''}>${escT(g.label)}</b>${curBadge}${stat}</summary>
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
  btn.textContent=allOpen?'全部收起':'全部展开';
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
  const unit=ui.tab==='exp'?'间房':'处场景';
  count.textContent=`${groups.length} 个地区 · ${list.length} ${unit}（配置共 ${allCount} ${unit}）${isSearching?' · 搜索已自动展开命中地区':' · 点击地区标题展开/收起，可同时展开多个'}`;
  body.innerHTML=groups.length?groups.map(g=>groupHtml(g,set,isSearching)).join(''):'<div class="empty">当前筛选下没有结果，试试清空搜索或点右侧切换「显示全部」</div>';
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
  return `<details class="sc-rules"><summary>规则与口径说明</summary>
    <ul>
      <li>「房间探索」是普通子场景里的茶壶、宫灯、陶罐等固定摆件，一次性收集，点完后图标消失、跨天与重进不刷新；同一位置的多类型交互行已按探索点去重。</li>
      <li>「灵材采集」统计灵矿场、灵药园等专用采集房间（不含副本会话场景）。槽位采后进入冷却，存档记录的是预计恢复时间；到期的旧冷却键会因游戏惰性清理而残留，本页已按当前游戏时间换算。悬停行可查看精确恢复时刻与单槽基础精力。</li>
      <li>当前配置基础冷却为 ${escT(r.cooldown_days||'—')} 天（按游戏日历月天数与时辰表换算，不是固定一个自然月），基础精力消耗 ${escT(r.stamina_cost||'—')}/槽（未计天赋减免，精力不足时游戏内不可采集）。</li>
      <li>掉落按当前角色境界层匹配奖励变体：数量区间内的同种物品在「本次可收」里合并累加；若未来配置改成权重池或嵌套池，会标「随机」而不写成必得。</li>
      <li>免费采集窗口需对应天赋效果当前生效才可再采，本页单独提示、不计入确定可收槽数与收益；天赋额外材料与概率免冷却同样不计入。分组名称取自配置里的上级地图，不写死地区列表。</li>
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
  const toggleLabel=ui.tab==='exp'?(expOnly?'只看未收完':'显示全部'):(harOnly?'只看可收':'显示全部');
  const toggleOn=ui.tab==='exp'?expOnly:harOnly;
  const expTabText=hasSave?`房间探索 剩 ${fmt(t.exp_remaining)}`:`房间探索 共 ${(r.explore_rooms||[]).length}`;
  const harTabText=hasSave?`灵材采集 可收 ${fmt(t.harvest_avail)}`:`灵材采集 共 ${(r.harvest_rooms||[]).length}`;

  panel.innerHTML=sourceHtml(m)+
    `<div class="sc-top">
      <span>游戏时间 <b>${escT(r.date_text||'未知')}</b></span>
      <span>当前位置 <b>${escT(r.current_text||'未知')}</b></span>
      <span>摆件未收 <b class="sc-hl">${hasSave?fmt(t.exp_remaining):'待识别'}</b>${hasSave?' 处':''}</span>
      <span>采集可收 <b class="sc-hl">${hasSave?fmt(t.harvest_avail):'待识别'}</b>${hasSave?' 槽':''}</span>
      ${hasSave?`<span>当前精力 <b>${fmt(r.stamina_cur)}</b></span>`:''}
    </div>`+warnHtml+
    `<div class="sc-controls">
      <div class="sc-seg">
        <button type="button" data-tab="exp" class="${ui.tab==='exp'?'on':''}">${escT(expTabText)}</button>
        <button type="button" data-tab="har" class="${ui.tab==='har'?'on':''}">${escT(harTabText)}</button>
      </div>
      <input id="sc-q" type="text" value="${escT(ui.q)}" placeholder="搜索地区 / 房间 / 摆件 / 材料">
      <button type="button" id="sc-open-all" class="sc-tool">全部展开</button>
      <button type="button" id="sc-toggle" class="sc-tool${toggleOn?' on':''}">${escT(toggleLabel)}</button>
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
  paintBody(panel,r);
}

window.PROGRESS_VIEWS=window.PROGRESS_VIEWS||{};
window.PROGRESS_VIEWS['scene_collect']=renderSceneCollect;
})();
