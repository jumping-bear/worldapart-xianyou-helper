/* 城镇声望：顺路委托、未解锁商店物品与货架定位。 */
(function(){
const REP_KEY='worldapart.reputation.ui.v2';
const DEFAULTS={town:0,showAll:false,sort:'rep',query:'',onlyLocked:false,onlyReachable:false,filter:'all',goodsOpen:false,highlight:0};
let ui=Object.assign({},DEFAULTS,store.get(REP_KEY,{}));
ui.query=String(ui.query||'');
ui.filter=['all','locked','cross','route'].includes(ui.filter)?ui.filter:'all';
ui.sort=ui.sort==='order'?'order':'rep';
ui.highlight=0;
let cache=null;
const L=(zh,en)=>window.XY_LANG==='en'?en:zh;
const FALLBACKS={'':1,'未识别任务':1,'未识别物品':1,'未识别角色':1,'未识别城镇':1,'尚无称号':1};

function save(){store.set(REP_KEY,ui)}
function n(v){const x=Number(v);return Number.isFinite(x)?x:0}
function num(v){return n(v).toLocaleString('zh-CN')}
function badge(text,cls){return `<span class="badge ${cls||''}">${esc(text)}</span>`}
function realmBadge(row){
 if(!row.realm_req_name)return '';
 return `<span class="badge ${row.realm_locked?'warn':'ok'}">${esc(L('需','Needs '))}${rawSpan(row.realm_req_name)}</span>`;
}
function qualityClass(q){return qClass(q,'q')}
function rawSpan(text){return `<span data-loc="raw">${esc(text)}</span>`}
function cfgText(text,fallbackZh,fallbackEn,cls){
 const t=String(text||'');
 const c=cls?` class="${esc(cls)}"`:'';
 return t&&!FALLBACKS[t]?`<span${c} data-loc="raw">${esc(t)}</span>`:`<span${c}>${esc(L(fallbackZh||'未识别',fallbackEn||'Unknown'))}</span>`;
}
function qLabel(q){
 if(typeof qName!=='function')return '';
 const s=String(qName(q)||'');
 return s&&!/^\d+$/.test(s)?s:'';
}
function joinRawNames(names,emptyText){
 const list=(names||[]).filter(Boolean);
 return list.length?list.map(rawSpan).join('、'):`<span>${esc(emptyText||L('暂无','None'))}</span>`;
}
function gainText(min,max){
 return n(max)>n(min)?`${num(min)}~${num(max)}`:num(min);
}

function townGoods(row){
 // 与 scan._goods_catalog 同口径：同物品取最低门槛，兼容旧快照没有 goods 字段的情况。
 const map={};
 (row.tier_states||[]).forEach(tier=>{
  (tier.items||[]).forEach(item=>{
   const id=n(item.item);
   if(!id)return;
   const th=n(tier.threshold);
   if(!map[id])map[id]={item:id,name:item.name,quality:item.quality,price:item.price,threshold:th};
   else map[id].threshold=Math.min(map[id].threshold,th);
  });
 });
 return Object.values(map).map(g=>Object.assign({},g,{
  unlocked:n(row.reputation)>=g.threshold,
  after:n(row.after)>=g.threshold,
  gap:Math.max(0,g.threshold-n(row.reputation))
 })).sort((a,b)=>a.threshold-b.threshold||n(a.price)-n(b.price));
}

function view(){
 if(!cache||cache.m!==DATA.modules.reputation){
  const m=DATA.modules.reputation||{};
  const c=m.meta||{};
  const rows=m.rows||{};
  const config={};
  (c.towns||[]).forEach(town=>{config[n(town.id)]=town});
  const states={},goods=[];
  (rows.towns||[]).forEach(row=>{
   states[n(row.id)]=row;
   const cg=config[n(row.id)]||{};
   if(row.scene_name==null&&cg.scene_name)row.scene_name=cg.scene_name;
   townGoods(row).forEach(g=>goods.push(Object.assign({townId:n(row.id),townName:row.name,townActive:!!row.active},g)));
  });
  cache={m:m,config:c,rows:rows,configTowns:config,states:states,goods:goods};
 }
 return cache;
}

function activeTowns(){
 return (view().rows.towns||[]).filter(row=>row.active);
}

function townRouteCount(row){
 const locs={};
 (row.offers||[]).forEach(o=>{if(!o.ready){const k=o.location||'';locs[k]=(locs[k]||0)+1}});
 return Object.values(locs).filter(c=>c>=2).length;
}

function focusTown(){
 const list=activeTowns().slice();
 const cur=list.find(r=>n(r.id)===n(view().rows.cur_town_id)&&!r.realm_locked);
 if(cur)return cur;
 return list.sort((a,b)=>
  n(a.realm_locked)-n(b.realm_locked)
  || n((b.crossed||[]).length)-n((a.crossed||[]).length)
  || n(b.goods_locked)-n(a.goods_locked)
  || n(b.available_gain)-n(a.available_gain))[0];
}

function dashboardHtml(rows){
 const totals=rows.totals||{};
 const towns=activeTowns();
 const cross=towns.filter(row=>(row.crossed||[]).length);
 const pending=n(totals.pending_tasks);
 const accepted=n(totals.accepted_tasks);
 const routeSpots=towns.reduce((s,row)=>s+townRouteCount(row),0);
 const locked=n(totals.goods_locked),afterUnlock=n(totals.goods_unlock_after);
 const easiest=totals.goods_easiest;
 const highest=totals.highest||{};
 return `<div class="rep-actions">
  <div class="rep-action primary"><div class="k">${esc(L('顺路可做委托','Commission tasks'))}</div><div class="v">${num(totals.available_tasks)} ${esc(L('条可接','open'))}</div><div class="s">${num(pending)} ${esc(L('待提交','ready'))} · ${num(accepted)} ${esc(L('进行中','active'))}${routeSpots?` · ${num(routeSpots)} ${esc(L('处顺路','route spots'))}`:''}</div></div>
  <div class="rep-action" id="rep-card-goods"><div class="k">${esc(L('未解锁商店物品','Locked shop items'))}</div><div class="v">${totals.goods_total==null?'—':(locked?`${num(locked)} ${esc(L('种',''))}`:esc(L('已全部解锁','All unlocked')))}</div><div class="s">${locked?`${esc(L('做完本期再解锁','Unlock after tasks'))} ${num(afterUnlock)} ${esc(L('种',''))}${easiest?` · ${esc(L('最近差','Closest gap'))} ${num(easiest.gap)}`:''}`:esc(L('各城镇货架均已解锁','Unlocked in all towns'))}</div></div>
  <div class="rep-action"><div class="k">${esc(L('保底可跨档城镇','Guaranteed tier-ups'))}</div><div class="v">${num(cross.length)} ${esc(L('城',''))}</div><div class="s">${cross.length?cross.slice(0,3).map(r=>rawSpan(r.name)).join('、'):esc(L('完成本期仍不跨档','No tier-up this month'))}</div></div>
  <div class="rep-action"><div class="k">${esc(L('最高城镇','Highest town'))}</div><div class="v">${highest.name?rawSpan(highest.name):'—'}</div><div class="s">${esc(L('声望','Reputation'))} ${num(highest.reputation)} · ${esc(L('已解锁货架','Unlocked shelves'))} ${num(totals.unlocked_shelf)} ${esc(L('城',''))}</div></div>
 </div>
 <div class="rep-stats">
  <span>${esc(L('总声望','Total rep'))}<b>${num(totals.total_reputation)}</b></span>
  <span>${esc(L('开放城镇','Active towns'))}<b>${num(totals.towns)}</b></span>
  ${totals.stones!=null?`<span>${cfgText(totals.stone_name,'灵石','Spirit stones')}<b>${num(totals.stones)}</b></span>`:''}
  <span>${esc(L('待提交委托','Ready to submit'))}<b>${num(pending)}</b></span>
  <span>${esc(L('未解锁商品城镇数','Towns with locked goods'))}<b>${num(towns.filter(r=>n(r.goods_locked)>0).length)}</b></span>
  ${totals.cur_realm_name?`<span>${esc(L('当前境界','Current realm'))}<b>${rawSpan(totals.cur_realm_name)}</b></span>`:''}
  ${rows.cur_town_name?`<span>${esc(L('当前所在','Current town'))}<b>${rawSpan(rows.cur_town_name)}</b></span>`:''}
  ${totals.realm_locked?`<span>${esc(L('境界未到城镇','Realm-locked towns'))}<b>${num(totals.realm_locked)}</b></span>`:''}
 </div>`;
}

function townRows(){
 const v=view();
 let list=(v.rows.towns||[]).filter(row=>ui.showAll||row.active);
 if(ui.onlyReachable)list=list.filter(row=>!row.realm_locked);
 if(ui.filter==='locked')list=list.filter(row=>n(row.goods_locked)>0);
 else if(ui.filter==='cross')list=list.filter(row=>(row.crossed||[]).length);
 else if(ui.filter==='route')list=list.filter(row=>townRouteCount(row)>0);
 return list;
}

function chips(){
 const list=townRows().slice();
 const sorted=list.sort((a,b)=>
  n((b.crossed||[]).length)-n((a.crossed||[]).length)
  || n(b.goods_locked)-n(a.goods_locked)
  || n(b.available_gain)-n(a.available_gain));
 return `<div class="rep-chips">${sorted.map(row=>`<button type="button" class="rep-chip${n(ui.town)===n(row.id)?' on':''}${row.active?'':' off'}" data-town="${n(row.id)}">
  ${cfgText(row.name,'未识别城镇','Unknown town')}<i>${num(row.reputation)}</i>${realmBadge(row)}${(row.crossed||[]).length?`<em>${esc(L('跨档','Cross'))}</em>`:(n(row.goods_locked)?`<em class="lock">${esc(L('未解锁 '+n(row.goods_locked),'Locked '+n(row.goods_locked)))}</em>`:'')}</button>`).join('')}</div>`;
}

function tierHtml(tier,reputation,town){
 const allItems=tier.items||[];
 const items=ui.onlyLocked?allItems.filter(it=>n(tier.threshold)>n(reputation)):allItems;
 const headItems=items.slice(0,4);
 const state=tier.unlocked?badge(L('已解锁','Unlocked'),'ok'):(tier.after?badge(L('保底可解锁','Unlockable'),'warn'):badge(L('未解锁','Locked'),'off'));
 const isLower=(town.tier_states||[]).some(t=>n(t.threshold)<n(tier.threshold));
 const poolNote=tier.pools>0
  ? (n(tier.slots)>1?`${num(tier.slots)} ${L('槽/期','slots')} · `:L('轮换 1 件/期 · ','Rotating · '))+`${L('池 '+allItems.length+' 种','pool '+allItems.length)}`
  : '';
 const newNote=tier.unlocked
  ? (tier.new_count===0&&isLower?L('全部已解锁','All unlocked'):L('新增 '+n(tier.new_count)+' 种商品','+ '+n(tier.new_count)+' items'))
  : (n(tier.new_count)>0?L('新商品 '+n(tier.new_count)+' 种','New '+n(tier.new_count)+' items'):L('同池加开轮换位（无新商品）','Same pool, extra slot'));
 const open=(items.length>4&&items.some(it=>n(it.item)===n(ui.highlight)))?' open':'';
 return `<div class="rep-tier${tier.unlocked?' on':''}" id="rep-tier-${n(town.id)}-${n(tier.threshold)}">
  <div class="rep-tier-head"><b>${num(tier.threshold)} ${esc(L('声望','rep'))}</b>${state}
   <span class="rep-tier-note">${esc(newNote)}${poolNote?` · ${esc(poolNote)}`:''}</span></div>
  ${items.length?`<div class="rep-tier-list">${headItems.map(it=>itemChip(it,tier.threshold,reputation)).join('')}</div>`:`<div class="rep-tier-items rep-muted">${esc(L('此筛选下无商品','No items under filter'))}</div>`}
  ${allItems.length>4?`<details class="rep-tier-all"${open}><summary>${esc(L('展开全部 '+items.length+' 种','Expand all '+items.length))}</summary>
   <div class="rep-tier-list">${items.slice(4).map(it=>itemChip(it,tier.threshold,reputation)).join('')}</div>
  </details>`:''}
  ${!tier.unlocked?`<div class="rep-tier-hint">${esc(tier.after?L('完成本期委托可解锁','Unlockable from current tasks'):L('还差 '+Math.max(0,n(tier.threshold)-n(reputation))+' 声望','Need '+Math.max(0,n(tier.threshold)-n(reputation))+' more rep'))}${n(tier.price)?` · ${esc(L('参考单价','Ref. price'))} ${gainText(tier.price,tier.price_max)}`:''}</div>`:''}
 </div>`;
}

function itemChip(it,threshold,reputation){
 const qn=qLabel(it.quality);
 const hit=n(it.item)===n(ui.highlight)?' hit':'';
 return `<span class="rep-item${hit}" data-item="${n(it.item)}">${cfgText(it.name,'未识别物品','Unknown item',qualityClass(it.quality))}${qn?`<i class="${qualityClass(it.quality)}" data-loc="raw">${esc(qn)}</i>`:''}<i>${num(it.price)}</i></span>`;
}

function routeHtml(row){
 const offers=row.offers||[];
 const ready=offers.filter(o=>o.ready);
 const active=offers.filter(o=>!o.ready);
 const groups={},materials={};
 active.forEach(offer=>{
  const loc=offer.location||'';
  const key=loc||L('未标注地点','Unspecified');
  const group=groups[key]||(groups[key]={tasks:[],items:{},gain:0,raw:!!loc});
  group.tasks.push(offer);
  group.gain+=n(offer.reputation);
  if(offer.action==='采集'||offer.action==='收集'){
   const count=Math.max(0,offer.remaining!=null?n(offer.remaining):n(offer.count));
   if(count>0&&offer.target){
    group.items[offer.target]=(group.items[offer.target]||0)+count;
    materials[offer.target]=(materials[offer.target]||0)+count;
   }
  }
 });
 const entries=Object.entries(groups).sort((a,b)=>b[1].tasks.length-a[1].tasks.length||b[1].gain-a[1].gain);
 const multi=entries.filter(([,g])=>g.tasks.length>=2).length;
 const materialList=Object.entries(materials).map(([name,count])=>`<span class="rep-mat">${rawSpan(name)}<i>×${num(count)}</i></span>`).join('');
 const routeRows=entries.map(([loc,group])=>{
  const tasks=group.tasks.map(offer=>{
   const what=offer.target||offer.name||'';
   const showCount=(offer.action==='采集'||offer.action==='收集'||offer.action==='讨伐');
   const cnt=showCount?(offer.remaining&&offer.remaining>0?offer.remaining:offer.count):0;
   return `<span class="rep-route-task${offer.accepted?' doing':''}">${esc(actionLabel(offer.action))} ${what?rawSpan(what):''}${cnt?` ×${num(cnt)}`:''}${offer.accepted?`<i>${esc(L('进行中','doing'))}</i>`:''}</span>`;
  }).join('');
  return `<div class="rep-route-row${group.tasks.length>=2?' multi':''}"><b>${loc&&group.raw?rawSpan(loc):`<span>${esc(loc)}</span>`}</b><div class="rep-route-tags">${group.tasks.length>=2?badge(L('顺路 '+group.tasks.length+' 条','Route ×'+group.tasks.length),'warn'):''}${tasks}</div></div>`;
 }).join('');
 return `<div class="rep-route rep-block">
  <div class="rep-head">${esc(L('顺路清单','Route plan'))}<span>${multi?esc(L(multi+' 处地点可一趟多做','Multi-task spots: '+multi)):esc(L('按地点合并未完成委托','Grouped by location'))}</span></div>
  ${ready.length?`<div class="rep-ready-line">${badge(L('待提交 '+ready.length,'Ready '+ready.length),'warn')}<span>${esc(L('直接交付即可，无需再收集：','Submit directly, no gathering: '))}</span>${ready.slice(0,4).map(o=>cfgText(o.name,'未识别任务','Unknown quest')).join('、')}${ready.length>4?`<span>…</span>`:''}</div>`:''}
  ${materialList?`<div class="rep-gather"><span>${esc(L('本次还需收集','Still need to gather'))}</span>${materialList}</div>`:''}
  ${routeRows?`<div class="rep-route-list">${routeRows}</div>`:`<div class="rep-empty">${esc(ready.length?L('本期委托均待提交','All open tasks are ready to submit'):L('本期暂无未完成委托','No unfinished tasks this period'))}</div>`}
 </div>`;
}

function actionLabel(action){
 const map={'采集':'Gather','收集':'Collect','讨伐':'Defeat','切磋':'Spar','访谈':'Talk','行医':'Heal','赠礼':'Gift','炼制':'Craft','筹备':'Prepare','交付':'Deliver','其他':'Task'};
 return map[action]?L(action,map[action]):(action||L('委托','Task'));
}

function stateBadge(offer){
 if(offer.ready)return badge(L('待提交','Ready'),'warn');
 if(offer.accepted)return badge(offer.state_text==='状态未知'?L('状态未知','Unknown'):L('进行中','Ongoing'),'act');
 return badge(L('可接取','Available'),'');
}

function offersHtml(row){
 const q=ui.query.trim().toLowerCase();
 const all=row.offers||[];
 const list=q?all.filter(o=>[o.name,o.target,o.location,o.objective].some(t=>String(t||'').toLowerCase().includes(q))):all;
 const body=list.length?list.map(offer=>`<div class="rep-offer${offer.accepted?' doing':''}${offer.ready?' ready':''}">
   <div class="rep-offer-top">
    ${cfgText(offer.name,'未识别任务','Unknown quest')}
    ${offer.action&&offer.action!=='其他'?badge(actionLabel(offer.action),'act'):''}
    ${badge(L('难度 '+n(offer.difficulty),'Difficulty '+n(offer.difficulty)))}
    ${stateBadge(offer)}
    <span class="rep-num">+${gainText(offer.reputation,offer.reputation_max)} ${esc(L('声望','rep'))}</span>
    ${offer.stones?`<span class="rep-num">+${gainText(offer.stones,offer.stones_max)} ${esc(L('灵石','stones'))}</span>`:''}
   </div>
   ${offer.objective?`<div class="rep-offer-obj" data-loc="raw">${esc(offer.objective)}</div>`:''}
   <div class="rep-offer-meta">
    ${offer.location?rawSpan(offer.location):''}
    ${offer.target?`<span>${esc(actionLabel(offer.action))} ${rawSpan(offer.target)}${offer.count?` ×${num(offer.remaining>0&&offer.remaining<offer.count?offer.remaining:offer.count)}`:''}${offer.quality?` · <span data-loc="raw">${esc(offer.quality)}</span>`:''}</span>`:''}
    ${offer.accepted&&offer.progress_target?`<span>${esc(L('进度','Progress'))} ${num(offer.progress_now)}/${num(offer.progress_target)}</span>`:''}
     ${offer.submit_npc_name?`<span>${esc(L('交付：','Submit: '))}${rawSpan(offer.submit_npc_name)}</span>`:''}
   </div>
  </div>`).join(''):`<div class="rep-empty">${esc(q?L('没有匹配的委托','No matching tasks'):(row.active?L('本期没有委托记录，等待下次刷新','No commission records yet'):L('该城镇未开放委托','Commissions not open in this town')))}</div>`;
 const submitted=row.submitted||[];
 const subHtml=submitted.length?`<details class="rep-submitted"><summary>${esc(L('已提交 '+submitted.length+' 条（下期刷新移除）','Submitted '+submitted.length))}</summary>${submitted.map(o=>`<div>${cfgText(o.name,'未识别任务','Unknown quest')}</div>`).join('')}</details>`:'';
 return `<div class="rep-block" id="town-commission" tabindex="-1">
  <div class="rep-head">${esc(L('本期委托','Town commissions'))}<span>${num(row.available)} ${esc(L('可接','open'))} · ${num(row.accepted)} ${esc(L('进行中','active'))}${row.max_accepted?` · ${esc(L('委托位剩 '+n(row.slots_left)+'/'+n(row.max_accepted),'Slots left '+n(row.slots_left)+'/'+n(row.max_accepted)))}`:''}${row.refresh?` · <span>${esc(L('记录刷新 ','Refreshed '))}</span><span data-loc="raw">${esc(row.refresh)}</span>`:''}</span></div>
  ${body}${subHtml}
 </div>`;
}

function shelfHtml(row){
 const v=view(),town=v.configTowns[n(row.id)]||{},shelf=town.shelf||{};
 const tiers=row.tier_states||[];
 const total=n(row.goods_total),unlocked=n(row.goods_unlocked);
 const lead=total
  ? (n(row.goods_locked)?`${esc(L('商品已解锁','Items unlocked'))} ${num(unlocked)}/${num(total)} ${esc(L('种',''))}`:esc(L('商品已全部解锁','All shelf items unlocked')))
  : L('暂未配置声望货架','No reputation shelf configured');
 const nextGoods=n(row.goods_locked)&&row.next_goods_threshold
  ? `<div class="rep-shelf-next">${esc(L('下一批商品解锁','Next item unlock'))} ${num(row.next_goods_threshold)}：${joinRawNames((row.next_goods||[]).slice(0,3))}${(row.next_goods||[]).length>3?`<span>${esc(L(' 等 '+row.next_goods.length+' 种',' etc., '+row.next_goods.length+' items'))}</span>`:''}</div>`:'';
 const body=tiers.length?tiers.map(t=>tierHtml(t,row.reputation,row)).join(''):`<div class="rep-empty">${esc(L('该城镇暂未配置声望货架。','No shelf configured for this town.'))}</div>`;
 return `<div class="rep-block" id="rep-shelf">
  <div class="rep-head">${esc(L('声望货架','Reputation shelf'))}${shelf.npc_name?cfgText(shelf.npc_name,'','','rep-head-npc'):''}</div>
  <div class="rep-shelf-lead">${lead}</div>
  ${nextGoods}
  ${body}
 </div>`;
}

function townHeaderHtml(row){
 const cross=(row.crossed||[]).map(item=>badge(L('保底跨档 ','Guaranteed ')+n(item.rep),'warn')).join('');
 const maybe=(row.crossed_maybe||[]).length?badge(L('有机会再跨 '+row.crossed_maybe.length+' 档','Possible +'+row.crossed_maybe.length)):''; 
 const scene=row.scene_name||((view().configTowns[n(row.id)]||{}).scene_name)||'';
  const entryHtml=row.entry_label?rawSpan(row.entry_label):`<span>${esc(L('委托','Commission'))}</span>`;
  return `<div class="rep-town-head">
   <div class="rep-town-title">${cfgText(row.name,'未识别城镇','Unknown town')}${row.title&&row.title!=='尚无称号'?rawSpan(row.title):badge(L('尚无称号','No title'),'')}${row.active?'':badge(L('未开放','Closed'),'off')}${realmBadge(row)}${cross}${maybe}${row.refresh_due?badge(L('已跨月待刷新','Refresh due'),'warn'):''}</div>
   <div class="rep-town-stats">
    <span>${esc(L('当前','Now'))} <b>${num(row.reputation)}</b></span>
    <span>${esc(L('保底完成后','After tasks'))} <b>${num(row.after)}</b></span>
    <span>${esc(L('可接','Open'))} <b>${num(row.available)}</b></span>
    <span>${esc(L('待提交','Ready'))} <b>${num(row.pending||0)}</b></span>
    <span>${esc(L('进行中','Doing'))} <b>${num(Math.max(0,n(row.accepted)-n(row.pending||0)))}</b></span>
   </div>
   ${scene?`<div class="rep-entry-tip">${esc(L('接取位置：','Where to accept: '))}<span data-loc="raw">${esc(scene)}</span> · ${esc(L('场景按钮 ','Button '))}${entryHtml} · ${esc(L('按游戏月刷新，跨月后进游戏打开面板即刷新','Refreshes monthly; open panel in game to refresh'))}</div>`:''}
 </div>`;
}

function titlesHtml(row){
 const v=view(),town=v.configTowns[n(row.id)]||{};
 const body=(town.titles||[]).map(title=>{
  const on=n(row.reputation)>=n(title.min)&&n(row.reputation)<=n(title.max);
  return `<div class="rep-title${on?' on':''}">
   <span>${num(title.min)} – ${num(title.max)}</span>${cfgText(title.name,'未命名称号','Unnamed title')}
   ${title.desc?`<span class="rep-muted" data-loc="raw">${esc(title.desc)}</span>`:`<span class="rep-muted"></span>`}
  </div>`;
 }).join('');
 if(!body)return '';
 return `<details class="rep-block rep-pool">
  <summary>${esc(L('称号档位','Titles'))}<span>${row.title&&row.title!=='尚无称号'?rawSpan(row.title):esc(L('尚无称号','No title'))}</span></summary>
  <div class="rep-titles">${body}</div>
 </details>`;
}

function allGoodsFlat(){
 const list=view().goods.filter(g=>g.townActive||ui.showAll);
 const q=ui.query.trim().toLowerCase();
 return list.filter(g=>{
  if(ui.onlyLocked&&g.unlocked)return false;
  if(!q)return true;
  return [g.name,g.townName].some(t=>String(t||'').toLowerCase().includes(q));
 }).sort((a,b)=>Number(a.unlocked)-Number(b.unlocked)||a.gap-b.gap||a.threshold-b.threshold||String(a.name).localeCompare(String(b.name),'zh-CN'));
}

function goodsLocatorHtml(){
 const list=allGoodsFlat();
 const locked=list.filter(g=>!g.unlocked).length;
 const open=(ui.goodsOpen||ui.query.trim()||ui.onlyLocked)?' open':'';
 const shown=list.slice(0,120);
 const rowsHtml=shown.map(g=>{
  const status=g.unlocked?badge(L('已解锁','Unlocked'),'ok'):(g.after?badge(L('保底可解锁','Unlockable'),'warn'):badge(L('还差 '+num(g.gap),'Short '+num(g.gap)),'off'));
  const qn=qLabel(g.quality);
  return `<div class="rep-good-row${g.unlocked?' on':''}${n(g.item)===n(ui.highlight)?' hit':''}" data-goto-town="${n(g.townId)}" data-item="${n(g.item)}" title="${esc(L('点击切换到该城镇货架','Click to open in town'))}">
   ${cfgText(g.name,'未识别物品','Unknown item','rep-good-name '+qualityClass(g.quality))}
   <span class="rep-good-q">${qn?`<span data-loc="raw" class="${qualityClass(g.quality)}">${esc(qn)}</span>`:''}</span>
   <span>${rawSpan(g.townName)}</span>
   <span>${num(g.threshold)} ${esc(L('声望','rep'))}</span>
   <span>${status}</span>
   <span class="rep-num">${num(g.price)}</span>
  </div>`;
 }).join('');
 return `<details class="rep-block rep-goods" id="rep-goods"${open}>
  <summary><span>${esc(L('商品定位与未解锁清单','Shop item locator'))}</span><span>${esc(L('显示 '+list.length+' 条 · 其中未解锁 '+locked+' 条','Showing '+list.length+' · locked '+locked))}</span></summary>
  <div class="rep-goods-hint">${esc(L('同一商品在多城或高阶轮换组出现时按最低门槛计；每月每个轮换组从池中上架 1 件，点击商品行直达对应城镇。','Minimum threshold used across tiers; each rotation group stocks 1 random pool item per cycle. Click a row to jump.'))}</div>
  <div class="rep-goods-table">
   <div class="rep-good-row rep-good-th"><span>${esc(L('商品','Item'))}</span><span>${esc(L('品质','Quality'))}</span><span>${esc(L('城镇势力','Town'))}</span><span>${esc(L('解锁门槛','Unlock gate'))}</span><span>${esc(L('状态','Status'))}</span><span>${esc(L('参考单价(灵石)','Ref. price'))}</span></div>
   ${rowsHtml||`<div class="rep-empty">${esc(L('没有符合条件的商品','No matching items'))}</div>`}
  </div>
  ${list.length>shown.length?`<div class="rep-tier-hint">${esc(L('结果较多，请输入商品或城镇名称缩小范围','Refine by item or town name to narrow results'))}</div>`:''}
 </details>`;
}

function townTable(){
 const v=view(),q=ui.query.trim().toLowerCase();
 const list=townRows().filter(row=>{
  if(!q)return true;
  if(String(row.name||'').toLowerCase().includes(q))return true;
  return (row.offers||[]).some(o=>[o.name,o.target,o.location].some(t=>String(t||'').toLowerCase().includes(q)));
 });
 if(!list.length)return `<div class="rep-empty">${esc(L('没有符合条件的城镇。','No matching towns.'))}</div>`;
 list.sort((a,b)=>{
  if(ui.sort==='order')return n(a.id)-n(b.id);
  return n(b.reputation)-n(a.reputation)||String(a.name).localeCompare(String(b.name),'zh-CN');
 });
 const head=`<div class="rep-tr rep-th">
  <span>${esc(L('城镇','Town'))}</span><span>${esc(L('当前声望','Reputation'))}</span><span>${esc(L('称号','Title'))}</span><span>${esc(L('本期委托','Commissions'))}</span><span>${esc(L('保底完成后','After tasks'))}</span><span>${esc(L('跨档','Tier-up'))}</span><span>${esc(L('未解锁商品','Locked items'))}</span>
 </div>`;
 const body=list.map(row=>{
  const on=n(ui.town)===n(row.id);
  const cross=(row.crossed||[]).map(item=>badge(n(item.rep)+'','ok')).join('')||'<span class="rep-muted">—</span>';
  const offers=row.state==='本期未刷新'?`<span class="rep-muted">${esc(L('本期未刷新','Not refreshed'))}</span>`
   :`${num(row.available)} ${esc(L('可接','open'))}${row.pending?` · ${esc(L('待交 '+row.pending,'ready '+row.pending))}`:''} · +${num(row.available_gain)} ${esc(L('声望','rep'))}`;
  return `<div class="rep-tr${on?' on':''}${row.active?'':' off'}${(row.crossed||[]).length?' crossable':''}" data-town="${n(row.id)}">
   <span class="rep-town-name">${cfgText(row.name,'未识别城镇','Unknown town')}${row.active?'':badge(L('未开放','Closed'),'off')}${realmBadge(row)}${row.refresh_due?badge(L('待刷新','Due'),'warn'):''}</span>
   <span class="rep-rep">${num(row.reputation)}</span>
   ${cfgText(row.title,'尚无称号','No title')}
   <span class="rep-offers">${offers}</span>
   <span class="rep-after">${num(row.after)}</span>
   <span class="rep-cross">${cross}</span>
   <span class="rep-next">${n(row.goods_total)?(n(row.goods_locked)?badge(L('还差 '+n(row.goods_locked)+' 种','Missing '+n(row.goods_locked)),'warn'):badge(L('已齐','All'),'ok')):'—'}</span>
  </div>`;
 }).join('');
 return `<div class="rep-head">${esc(L('城镇总表','Town overview'))}<span>${num(list.length)} ${esc(L('个城镇 · 点击行查看委托与货架','towns · click row to view'))}</span></div><div class="rep-table">${head}${body}</div>`;
}

function warnText(text){
 const s=String(text||'');
 let m;
 if((m=s.match(/^([\s\S]+?) 未匹配到城镇声望奖励物品，委托声望收益可能显示为 0$/))){
  return L(m[1]+' 未匹配到城镇声望奖励物品，委托声望收益可能显示为 0',m[1]+' has no matching town reputation reward item; commission reputation rewards may show 0');
 }
 if((m=s.match(/^([\s\S]+?) 有委托但未配置声望货架$/))){
  return L(m[1]+' 有委托但未配置声望货架',m[1]+' has commissions but no reputation shelf configured');
 }
 if((m=s.match(/^([\s\S]+?) 有货架但未配置委托势力$/))){
  return L(m[1]+' 有货架但未配置委托势力',m[1]+' has a reputation shelf but no commission faction configured');
 }
 if((m=s.match(/^有 (\d+) 个存档城镇声望未在城镇表中找到（可能已随游戏版本调整）$/))){
  return L(s,m[1]+' saved town reputation entries not found in town table (may have changed with game version)');
 }
 if((m=s.match(/^([\s\S]+?) 有 (\d+) 条本期委托不在当前委托池中（可能已轮换）$/))){
  return L(s,m[1]+': '+m[2]+' offered commissions this period are no longer in the current commission pool (may have rotated)');
 }
 if((m=s.match(/^([\s\S]+?) 有 (\d+) 条已接委托不在当前委托池中$/))){
  return L(s,m[1]+': '+m[2]+' accepted commissions are no longer in the current commission pool');
 }
 return s;
}

function tipsHtml(rows){
 const v=view();
 const list=[].concat(rows.warnings||[],v.config.warnings||[],DATA.modules.reputation.config_warnings||[]);
 if(!list.length)return '';
 return `<details class="rep-warn"><summary>${esc(L('数据提示','Data notes'))} ${num(list.length)}</summary>${list.map(text=>`<div>${esc(warnText(text))}</div>`).join('')}</details>`;
}

function render(){
 const v=view(),rows=v.rows,box=$('reputation');
 if(!box)return;
 const towns=v.rows.towns||[];
 if(!ui.town||!v.states[n(ui.town)]||(!ui.showAll&&ui.filter==='all'&&(!v.states[n(ui.town)].active||v.states[n(ui.town)].realm_locked))||(ui.onlyReachable&&v.states[n(ui.town)].realm_locked)){
  const list=townRows();
  const first=focusTown()||list[0]||towns[0];
  ui.town=first?n(first.id):0;save();
 }
 const row=v.states[n(ui.town)]||focusTown();
 box.innerHTML=sourceHtml(DATA.modules.reputation)
  +dashboardHtml(rows)
  +tipsHtml(rows)
  +`<div class="rep-tools">
     <input type="search" id="repq" class="rep-input rep-search" value="${esc(ui.query)}" placeholder="${esc(L('搜索商品 / 城镇 / 委托目标','Search item / town / task'))}">
     <select id="repfilter" class="rep-input">
      <option value="all"${ui.filter==='all'?' selected':''}>${esc(L('全部势力城镇','All towns'))}</option>
      <option value="locked"${ui.filter==='locked'?' selected':''}>${esc(L('有未解锁商品','Has locked items'))}</option>
      <option value="cross"${ui.filter==='cross'?' selected':''}>${esc(L('保底可跨档','Can tier-up'))}</option>
      <option value="route"${ui.filter==='route'?' selected':''}>${esc(L('有顺路委托','Has route tasks'))}</option>
     </select>
     <select id="repsort" class="rep-input rep-sort">
      <option value="rep"${ui.sort==='rep'?' selected':''}>${esc(L('按声望排序','Sort by reputation'))}</option>
      <option value="order"${ui.sort==='order'?' selected':''}>${esc(L('按城镇顺序','Sort by town order'))}</option>
     </select>
     <label class="rep-check"><input type="checkbox" id="reponlylock"${ui.onlyLocked?' checked':''}>${esc(L('只看未解锁商品','Only locked items'))}</label>
     <label class="rep-check"><input type="checkbox" id="repall"${ui.showAll?' checked':''}>${esc(L('未开放城镇','Inactive towns'))}</label>
     <label class="rep-check"><input type="checkbox" id="repreach"${ui.onlyReachable?' checked':''}>${esc(L('只看当前可达','Only reachable'))}</label>
    </div>`
  +chips()
  +(row?townHeaderHtml(row)
    +`<div class="rep-layout">
       <div class="rep-main">${routeHtml(row)}${offersHtml(row)}</div>
       <aside class="rep-side">${shelfHtml(row)}${titlesHtml(row)}</aside>
      </div>`:'')
  +goodsLocatorHtml()
  +townTable();
 bind();
}

function focusGoodsBlock(){
 const node=$('rep-goods');
 if(node&&typeof progressUI!=='undefined'&&progressUI.focus)progressUI.focus(node);
}

function bind(){
 const box=$('reputation');
 if(!box)return;
 const all=$('repall');
 if(all)all.onchange=()=>{ui.showAll=!!all.checked;save();render()};
 const reach=$('repreach');
 if(reach)reach.onchange=()=>{ui.onlyReachable=!!reach.checked;save();render()};
 const onlyLock=$('reponlylock');
 if(onlyLock)onlyLock.onchange=()=>{ui.onlyLocked=!!onlyLock.checked;ui.goodsOpen=true;save();render()};
 const filter=$('repfilter');
 if(filter)filter.onchange=()=>{ui.filter=filter.value;save();render()};
 const sort=$('repsort');
 if(sort)sort.onchange=()=>{ui.sort=sort.value;save();render()};
 const q=$('repq');
 if(q)q.oninput=()=>{
  ui.query=String(q.value||'');
  if(ui.query.trim())ui.goodsOpen=true;
  save();render();
  const input=$('repq');
  if(input&&input.focus){input.focus();if(input.setSelectionRange){const len=input.value.length;input.setSelectionRange(len,len)}}
 };
 const cardGoods=$('rep-card-goods');
 if(cardGoods)cardGoods.onclick=()=>{ui.onlyLocked=true;ui.goodsOpen=true;ui.query='';save();render();focusGoodsBlock()};
 box.querySelectorAll('[data-goto-town]').forEach(node=>node.onclick=()=>{
  ui.town=n(node.dataset.gotoTown);
  ui.highlight=n(node.dataset.item);
  if(!vStatesHas(ui.town))return;
  const target=vStatesGet(ui.town);
  if(target&&!target.active)ui.showAll=true;
  save();render();
  const head=$('rep-shelf');
  if(head&&typeof progressUI!=='undefined'&&progressUI.focus)progressUI.focus(head);
 });
 box.querySelectorAll('[data-town]').forEach(node=>node.onclick=()=>{
  ui.town=n(node.dataset.town);ui.highlight=0;save();render();
 });
}
function vStatesHas(id){return !!view().states[n(id)]}
function vStatesGet(id){return view().states[n(id)]}

function initReputation(){
 const m=DATA.modules&&DATA.modules.reputation;
 if(!m)return;
 render();
}

if(typeof registerSearch==='function'){
 registerSearch('reputation',module=>{
  const out=new Set();
  const rows=((module.rows||{}).towns||[]);
  rows.forEach(r=>{if(r.name)out.add(r.name)});
  view().goods.forEach(g=>{if(g.name&&FALLBACKS[g.name]!==1)out.add(g.name)});
  return [...out];
 });
}

window.PROGRESS_VIEWS=window.PROGRESS_VIEWS||{};
window.PROGRESS_VIEWS['reputation']=initReputation;
window.PROGRESS_GOTO_reputation=function(needle){
 const text=String(needle||'').trim();
 const v=view();
 if(text==='委托'){
  const current=v.states[n(ui.town)];
  const curId=n(v.rows.cur_town_id);
  const candidates=activeTowns().filter(row=>n(row.available)>0&&!row.realm_locked);
  const curTown=candidates.find(row=>n(row.id)===curId);
  if(curTown&&n(ui.town)!==curId){ui.town=curId;save();render();}
  else if(candidates.length&&(!current||!current.active||n(current.available)===0||current.realm_locked)){
   ui.town=n(candidates[0].id);save();render();
  }
  const block=$('town-commission');
  return !!(block&&typeof progressUI!=='undefined'&&progressUI.focus&&progressUI.focus(block));
 }
 if(text==='商品'||text==='未解锁'||text==='未解锁商品'){
  ui.onlyLocked=true;ui.goodsOpen=true;ui.query='';save();render();focusGoodsBlock();
  return true;
 }
 if(text){
  // 优先商品定位，其次城镇/委托名
  const exact=v.goods.filter(g=>g.name===text);
  const part=v.goods.filter(g=>String(g.name||'').includes(text));
  const matches=(exact.length?exact:part);
  if(matches.length){
   matches.sort((a,b)=>Number(b.unlocked)-Number(a.unlocked)||a.threshold-b.threshold);
   const chosen=matches.find(g=>n(g.townId)===n(ui.town))||matches[0];
   const target=v.states[n(chosen.townId)];
   if(target&&!target.active)ui.showAll=true;
   ui.town=n(chosen.townId);ui.highlight=n(chosen.item);ui.goodsOpen=true;ui.query='';
   save();render();focusGoodsBlock();
   return true;
  }
  const town=activeTowns().find(r=>String(r.name||'').includes(text))||(v.rows.towns||[]).find(r=>String(r.name||'').includes(text));
  if(town){
   ui.town=n(town.id);ui.highlight=0;ui.query='';if(!town.active)ui.showAll=true;
   save();render();
   const block=$('town-commission');
   if(block&&typeof progressUI!=='undefined'&&progressUI.focus)progressUI.focus(block);
   return true;
  }
 }
 return false;
};
})();
