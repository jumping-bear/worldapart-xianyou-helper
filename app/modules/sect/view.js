/* 宗门：职位晋升、宗门委托、贡献兑换。 */
(function(){
const SECT_KEY='worldapart.sect.ui.v2';
const DEFAULTS={group:'',q:'',onlyAffordable:false,sort:'price',sim:{},simSrc:''};
let ui=Object.assign({},DEFAULTS,store.get(SECT_KEY,{}));
let cache=null;
const L=(zh,en)=>window.XY_LANG==='en'?en:zh;

function save(){store.set(SECT_KEY,ui)}
function n(v){const x=Number(v);return Number.isFinite(x)?x:0}
function num(v){return n(v).toLocaleString('zh-CN')}
function badge(text,cls){return `<span class="badge ${cls||''}">${esc(text)}</span>`}
function badgeRaw(text,cls){return `<span class="badge ${cls||''}" data-loc="raw">${esc(text)}</span>`}
function rawAttr(val,fallback){return val&&val!==fallback?' data-loc="raw"':''}
function qualityClass(q){return qClass(q,'q')}
function view(){
 if(!cache||cache.m!==DATA.modules.sect){
  const m=DATA.modules.sect||{};
  const c=m.meta||{};
  cache={m:m,rows:m.rows||{},config:c,
   sects:Object.fromEntries((c.sects||[]).map(s=>[n(s.id),s])),
   positions:Object.fromEntries((c.positions||[]).map(p=>[n(p.id),p])),
   shop:Object.fromEntries(((c.sects||[]).reduce((a,s)=>a.concat(s.exchange||[]),[])).map(e=>[String(e.item)+'|'+e.npc,e]))};
 }
 return cache;
}
function simState(){
 const v=view(),rows=v.rows;
 if(ui.simSrc!==String(rows.src||'')){ui.sim={};ui.simSrc=String(rows.src||'');save()}
 return ui.sim||{};
}
function simSpent(){
 const v=view(),sim=simState();
 let total=0;
 (v.config.sects||[]).forEach(s=>(s.exchange||[]).forEach(e=>{
  const count=n(sim[String(e.item)+'|'+e.npc]);
  if(count)total+=count*n(e.price);
 }));
 return total;
}
function balance(){return n(view().rows.contribution)-simSpent()}
function canBuy(entry){
 const v=view(),rows=v.rows;
 return n(entry.price)<=balance()
  && n(entry.position)<=n(rows.position_level)
  && n(entry.realm)<=n(rows.realm);
}
function nextShopEntry(rows,balanceValue){
 const sect=view().sects[n(rows.sect_id)]||{};
 return (sect.exchange||[]).filter(entry=>n(entry.price)>balanceValue
  && n(entry.position)<=n(rows.position_level)
  && n(entry.realm)<=n(rows.realm)).sort((a,b)=>n(a.price)-n(b.price))[0];
}
function groupName(key){return key==='low'?L('灵果灵物','Spirit fruits & treasures'):L('功法招式','Techniques & moves')}
function stockOf(entry){return Math.max(1,n(entry.count))}
function fullClearCost(entries){return entries.reduce((total,e)=>total+n(e.price)*stockOf(e),0)}
function shopStats(rows){
 const sect=view().sects[n(rows.sect_id)]||{},all=sect.exchange||[],bal=balance();
 return {sect,all,bal,affordable:all.filter(canBuy).length,nextEntry:nextShopEntry(rows,bal)};
}
function commission(rows){return rows.commission||{}}
function refreshText(commissionRow){
 const refresh=commissionRow.refresh||{};
 if(refresh.days_left===null||refresh.days_left===undefined){
  return refresh.last?`<span>${esc(L('上次刷新 ','Last refresh '))}</span><span data-loc="raw">${esc(refresh.last)}</span>`:L('刷新时间未知','Refresh time unknown');
 }
 if(refresh.days_left<=0)return L('已到刷新日，进游戏查看新一期委托','Refresh day reached; check new commissions in game');
 return `<span>${esc(L(`距下次刷新 ${refresh.days_left} 天`,`Next refresh in ${refresh.days_left} days`))}</span>${refresh.next?`<span>（<span data-loc="raw">${esc(refresh.next)}</span>）</span>`:''}`;
}

function dashboardHtml(rows){
 const c=commission(rows);
 const pending=(c.pending||[]).length;
 const active=(c.active||[]).length;
 const available=(c.available||[]).filter(item=>!item.locked).length;
 const shop=shopStats(rows),nextE=shop.nextEntry;
 const gap=nextE?Math.max(0,n(nextE.price)-shop.bal):0;
 const shopSub=nextE?L(`再攒 ${num(gap)} 贡献可换`,`Need ${num(gap)} more contribution`):(shop.all.length?L('可兑项已全满足','All affordable items unlocked'):L('暂无兑换货架','No exchange shelf'));
 const p=rows.promotion;
 let promotionValue=L('已满级','Max level');
 let promotionSub=esc(L('当前版本最高职位','Highest position in this version'));
 if(p){
  const missing=[];
  if(!p.reputation_ok)missing.push(L('声望 ','Reputation ')+num(Math.max(0,n(p.reputation)-n(p.reputation_now))));
  if(!p.realm_ok)missing.push(L('境界','Realm'));
  promotionValue=missing.length?L('差 ','Short: ')+missing.join(' + '):L('条件达成','Requirements met');
  promotionSub=`<span>${esc(L('下一职位 ','Next position: '))}</span><span data-loc="raw">${esc(p.name)}</span>`;
 }
 const stats=[
  [L('当前贡献','Current contribution'),num(rows.contribution)],
  [L('累计贡献','Total contribution'),num(rows.contribution_total)],
  [L('宗门声望','Sect reputation'),num(rows.reputation)],
  [L('灵石','Spirit stones'),num(rows.stones)]
 ];
 return `<div class="sec-actions">
  <div class="sec-action${pending?' primary':''}"><div class="k">${esc(L('待提交委托','Pending submission'))}</div><div class="v">${pending}</div><div class="s">${esc(pending?L('回「委托」面板提交，别占着位置','Submit in the Commission panel to free slots'):L('暂无待提交','Nothing to submit'))}</div></div>
  <div class="sec-action"><div class="k">${esc(L('进行中','In progress'))}</div><div class="v">${active}</div><div class="s">${esc(L(`已接 ${n(c.accepted_count)} / ${n(c.limit)} · 还可接 ${n(c.remaining)}`,`Accepted ${n(c.accepted_count)} / ${n(c.limit)} · ${n(c.remaining)} more allowed`))}</div></div>
  <div class="sec-action"><div class="k">${esc(L('可接委托','Available commissions'))}</div><div class="v">${available}</div><div class="s">${esc(n(c.locked_count)?L(`另有 ${n(c.locked_count)} 条职位不符`,`${n(c.locked_count)} locked by position`):L('职位已达门槛','Position requirement met'))}</div></div>
  <div class="sec-action"><div class="k">${esc(L('晋升','Promotion'))}</div><div class="v">${esc(promotionValue)}</div><div class="s">${promotionSub}</div></div>
  <div class="sec-action sec-click" id="secgoto-shop" title="${esc(L('查看贡献兑换货架','View contribution exchange shelf'))}"><div class="k">${esc(L('贡献可兑（件）','Exchangeable (items)'))}</div><div class="v">${shop.affordable} / ${shop.all.length}</div><div class="s">${esc(shopSub)}</div></div>
 </div>
 <div class="sec-stats">${stats.map(item=>`<span>${esc(item[0])} <b>${item[1]}</b></span>`).join('')}<span><span>${esc(L('下期刷新 ','Next refresh '))}</span><b>${refreshText(c)}</b></span></div>`;
}

function careerHtml(rows){
 const v=view(),career=v.config.career||[],current=n(rows.position_id);
 if(!career.length)return '';
 const steps=career.map(pos=>{
  const level=n(pos.level),now=n(rows.position_level);
  const isNext=rows.promotion&&n(pos.id)===n(rows.promotion.position);
  const state=level<now?'done':(n(pos.id)===current?'now':(isNext?'next':''));
  const realmName=v.config.realms[String(pos.realm)];
  return `<div class="sec-step ${state}">
   <b${rawAttr(pos.name,'未识别职位')}>${esc(pos.name||L('未识别职位','Unknown position'))}</b>
   <small>${num(pos.reputation)} ${esc(L('声望','rep'))} · ${realmName?`<span data-loc="raw">${esc(realmName)}</span>`:esc(L('无境界要求','No realm req.'))}</small>
  </div>`;
 }).join('<span class="sec-arrow">›</span>');
 return `<div class="sec-block">
  <div class="sec-head">${esc(L('晋升','Promotion'))}<span>${rows.sect_name?`<span data-loc="raw">${esc(rows.sect_name)}</span>`:esc(L('未入宗','Not in a sect'))}</span></div>
  ${promotionHtml(rows)}
  <details class="sec-pool"><summary>${esc(L('完整职位路径','Full position path'))}</summary><div class="sec-path">${steps}</div></details>
 </div>`;
}

function promotionHtml(rows){
 const p=rows.promotion;
 if(!p)return `<div class="sec-empty">${esc(L('已达当前版本可晋升的最高职位。','Already at the highest position available in this version.'))}</div>`;
 const repPct=p.reputation>0?Math.min(100,Math.round(p.reputation_now*100/p.reputation)):100;
 const realmNow=p.realm_now_name?`<span data-loc="raw">${esc(p.realm_now_name)}</span>`:esc(L('未识别','Unknown'));
 const realmNext=p.realm_name?`<span data-loc="raw">${esc(p.realm_name)}</span>`:esc(L('未识别境界','Unknown realm'));
 const realmText=p.realm?`${realmNow} / ${realmNext}`:esc(L('无境界要求','No realm requirement'));
 const questText=p.quest_name
  ?`<span data-loc="raw">${esc(p.quest_name)}</span>`
  :esc(p.quest?L('晋升考核任务（名称未识别）','Promotion quest (name unknown)'):L('满足条件后前往宗主处晋升','Meet requirements, then see the sect leader'));
 return `<div class="sec-promo">
  <div class="sec-promo-title">${esc(L('下一职位：','Next position: '))}<b${rawAttr(p.name,'未识别职位')}>${esc(p.name||L('未识别职位','Unknown position'))}</b>${p.reputation_ok&&p.realm_ok?badge(L('条件已达成','Requirements met'),'ok'):badge(L('条件未满足','Requirements not met'),'warn')}</div>
  <div class="sec-cond">
   <span class="sec-cond-k">${esc(L('当前职位','Current position'))}</span><span class="sec-cond-v">${rows.position_name?`<span data-loc="raw">${esc(rows.position_name)}</span>`:esc(L('未任职','None'))}</span>
   <span class="sec-cond-k">${esc(L('宗门声望','Sect reputation'))}</span><span class="sec-cond-v">${num(p.reputation_now)} / ${num(p.reputation)} ${p.reputation_ok?'✓':''}</span>
   <span class="sec-cond-k">${esc(L('境界','Realm'))}</span><span class="sec-cond-v">${realmText}${p.realm_ok?' ✓':''}</span>
   <span class="sec-cond-k">${esc(L('晋升考核','Promotion quest'))}</span><span class="sec-cond-v">${questText}</span>
  </div>
  <div class="sec-bar"><i style="width:${repPct}%"></i></div>
  <div class="sec-hint">${esc(L(`晋升后年俸 ${num(p.salary)} 灵石；更高职位可解锁高职位门槛委托与兑换档位。`,`Annual salary after promotion: ${num(p.salary)} spirit stones; higher positions unlock higher-tier commissions and exchange tiers.`))}</div>
 </div>`;
}

function incomeHtml(rows){
 const c=commission(rows),salary=rows.salary||{};
 return `<div class="sec-block">
  <div class="sec-head">${esc(L('本期委托收益','Commission income this period'))}<span>${refreshText(c)}</span></div>
  <div class="sec-income">
   <div><span>${esc(L('可接委托','Available'))}</span><b>+${num(c.available_contribution)}</b><small>${esc(L('声望 ','Reputation '))}+${num(c.available_reputation)}</small></div>
   <div><span>${esc(L('已接未交','Accepted, unsubmitted'))}</span><b>+${num(c.accepted_contribution)}</b><small>${esc(L('声望 ','Reputation '))}+${num(c.accepted_reputation)}</small></div>
   <div><span>${esc(L('年俸','Annual salary'))}</span><b>${num(salary.annual)}</b><small>${esc(L('灵石','Spirit stones'))}</small></div>
   <div><span>${esc(L('下次俸禄','Next payout'))}</span><b>${salary.amount>0?num(salary.amount):esc(L('待结算','Pending'))}</b>${salary.next_time?`<small data-loc="raw">${esc(salary.next_time)}</small>`:''}</div>
  </div>
  <div class="sec-hint" style="margin-top:8px">${esc(L('只统计当前存档里已挂出的委托；接取和提交都在游戏「委托」面板内完成。','Only counts commissions currently posted in this save; accept and submit them in the in-game Commission panel.'))}</div>
 </div>`;
}

function commissionGuide(c){
 const place=c.scene_name
  ?`${esc(L('宗门「','In sect '))}<span data-loc="raw">${esc(c.scene_name)}</span>${esc(L('」场景顶部有「委托」按钮',' scene, use the Commission button at the top'))}`
  :esc(L('宗门驻地场景顶部有「委托」按钮','Use the Commission button at the top of the sect headquarters scene'));
 const npcHint=c.npc_name
  ?`${esc(L('（长老 ',' (Elder '))}<span data-loc="raw">${esc(c.npc_name)}</span>${esc(L(' 在同场景）',' is in the same scene)'))}`
  :'';
 return `${place}${npcHint}<span>${esc(L(`。按游戏历法跨月刷新${c.refresh_count?`，每批 ${num(c.refresh_count)} 条`:''}，最多同时接 ${num(c.limit||10)} 条；进行中的委托接取后 ${num(c.completion_days||90)} 天未完成会失效，完成后回同一面板提交。`,`. Refreshes monthly by game calendar${c.refresh_count?`, ${num(c.refresh_count)} per batch`:''}; max ${num(c.limit||10)} active at once. Unfinished accepted commissions expire after ${num(c.completion_days||90)} days; return to the same panel to submit.`))}</span>`;
}

function taskCard(card,kind){
 const isPending=kind==='pending';
 const progress=card.progress_target?`<span class="sec-num">${num(card.progress_now)}/${num(card.progress_target)}</span>`:'';
 const stateBadge=kind==='pending'?badge(L('待提交','To submit'),'warn')
  :kind==='active'?badge(L('进行中','In progress'),'warn')
  :kind==='submitted'?badge(L('已提交','Submitted'),'ok')
  :(card.locked?badge(L('职位不符','Position locked'),'warn'):badge(L('可接取','Available'),''));
 const remain=kind==='active'&&card.remaining_days!==null&&card.remaining_days!==undefined
  ?badge(L(`${num(card.remaining_days)} 天`,`${num(card.remaining_days)}d left`),card.remaining_days<=7?'warn':'') :'';
 const meta=[];
 if(card.location)meta.push(`<span><span data-loc="raw">${esc(card.location)}</span></span>`);
 if(card.target)meta.push(`<span><span data-loc="raw">${esc(card.target)}</span>${card.count?` ×${num(card.count)}`:''}</span>`);
 if(card.position_text)meta.push(`<span><span>${esc(L('需 ','Requires '))}</span><span data-loc="raw">${esc(card.position_text)}</span></span>`);
 return `<div class="sec-task-card${isPending?' pending':''}${card.locked?' locked':''}">
  <div class="sec-task-top">
   <span class="sec-task-name"${rawAttr(card.name,'未识别委托')}>${esc(card.name)}</span>
   ${card.type_name?badgeRaw(card.type_name,'act'):''}${badge(L('难度 ','Difficulty ')+num(card.difficulty))}
   ${stateBadge}${remain}${progress}
  </div>
  ${card.objective?`<div class="sec-task-obj" data-loc="raw">${esc(card.objective)}</div>`:''}
  <div class="sec-task-meta">
   <span class="sec-task-reward">${esc(L('贡献 +','Contribution +'))}${num(card.contribution)}</span>
   ${card.reputation?`<span class="sec-task-reward">${esc(L('声望 +','Reputation +'))}${num(card.reputation)}</span>`:''}
   ${card.stones?`<span class="sec-task-reward">${esc(L('灵石 +','Spirit stones +'))}${num(card.stones)}</span>`:''}
   ${meta.join('')}
  </div>
 </div>`;
}

function commissionsHtml(rows){
 const c=commission(rows);
 const groups=(c.groups||[]).filter(g=>n(g.count)>1||g.shared_active);
 const tgroups=(c.target_groups||[]).filter(g=>n(g.count)>1||g.shared_active);
 const groupHint=groups.length||tgroups.length
  ?`<div class="sec-route"><b>${esc(L('顺路','Route'))}</b>${groups.slice(0,5).map(g=>`<span class="sec-route-item" title="${esc((g.shared_active?L('与已接任务同地点：','Same location as accepted: '):'')+(g.names||[]).join(L('、',', ')))}"><span data-loc="raw">${esc(g.location)}</span> ×${num(g.count)}${g.shared_active?esc(L('（同已接）',' (also accepted)')):''}</span>`).join('')}`
   +tgroups.slice(0,4).map(g=>`<span class="sec-route-item" title="${esc(L('同一目标：','Same target: ')+(g.names||[]).join(L('、',', ')))}">${esc(L('目标 ','Target '))}<span data-loc="raw">${esc(g.target)}</span> ×${num(g.count)}${g.shared_active?esc(L('（同已接）',' (also accepted)')):''}</span>`).join('')+'</div>'
  :'';
 const pending=(c.pending||[]).map(card=>taskCard(card,'pending')).join('');
 const active=(c.active||[]).map(card=>taskCard(card,'active')).join('');
 const available=(c.available||[]).map(card=>taskCard(card,'available')).join('');
 const submitted=(c.submitted||[]).map(card=>taskCard(card,'submitted')).join('');
 const empty=`<div class="sec-empty">${esc(L(`本期没有可接的宗门委托。进游戏刷新后再同步，或检查是否已接满 ${num(c.limit||10)} 条。`,`No available sect commissions this period. Refresh in game and sync again, or check if you already hold the max of ${num(c.limit||10)}.`))}</div>`;
 return `<div class="sec-block" id="sect-commission" tabindex="-1">
  <div class="sec-head">${esc(L('宗门委托','Sect commissions'))}<span>${rows.sect_name?`<span data-loc="raw">${esc(rows.sect_name)}</span> · `:''}${refreshText(c)}</span></div>
  <div class="sec-offer-note">${commissionGuide(c)}</div>
  ${groupHint}
  ${pending?`<div class="sec-sub">${esc(L(`待提交 ${(c.pending||[]).length} 条`,`To submit: ${(c.pending||[]).length}`))}</div>${pending}`:''}
  ${active?`<div class="sec-sub">${esc(L(`进行中 ${(c.active||[]).length} 条`,`In progress: ${(c.active||[]).length}`))}</div>${active}`:''}
  <div class="sec-sub">${esc(L(`本期委托 ${(c.available||[]).length} 条 · 可接 ${(c.available||[]).filter(card=>!card.locked).length}`,`This period: ${(c.available||[]).length} · Available: ${(c.available||[]).filter(card=>!card.locked).length}`))}</div>
  ${available||empty}
  ${submitted?`<details class="sec-pool"><summary>${esc(L(`已提交 ${(c.submitted||[]).length} 条（下期刷新后移除）`,`Submitted ${(c.submitted||[]).length} (removed after next refresh)`))}</summary>${submitted}</details>`:''}
 </div>`;
}

function shopHtml(rows){
 const v=view(),sect=v.sects[n(rows.sect_id)];
 if(!sect)return '';
 const all=sect.exchange||[];
 const groups=['low','high'];
 const q=String(ui.q||'').trim().toLowerCase();
 const balanceNow=balance();
 const nextEntry=nextShopEntry(rows,balanceNow);
 const affordableCount=all.filter(canBuy).length;
 const list=all.filter(entry=>{
  if(ui.group&&entry.role!==ui.group)return false;
  if(ui.onlyAffordable&&!canBuy(entry))return false;
  if(q){
   const text=(entry.name+' '+(entry.type||'')+' '+(entry.position_name||'')).toLowerCase();
   if(!text.includes(q))return false;
  }
  return true;
 });
 const cat={low:[],high:[]};
 list.forEach(entry=>{(cat[entry.role]||cat.low).push(entry)});
 const sortFn={
  price:(a,b)=>n(a.price)-n(b.price),
  position:(a,b)=>n(a.position)-n(b.position)||n(a.price)-n(b.price),
  name:(a,b)=>String(a.name).localeCompare(String(b.name),'zh-CN')
 }[ui.sort]||((a,b)=>n(a.price)-n(b.price));
 const sim=simState();
 const rowHtml=entry=>{
  const key=String(entry.item)+'|'+entry.npc;
  const got=n(sim[key]);
  const can=canBuy(entry)&&got<stockOf(entry);
  const req=[];
  if(entry.position)req.push(entry.position_name?`<span data-loc="raw">${esc(entry.position_name)}</span>`:esc(L('未识别职位','Unknown position')));
  if(entry.realm)req.push(entry.realm_name?`<span data-loc="raw">${esc(entry.realm_name)}</span>`:esc(L('未识别境界','Unknown realm')));
  return `<div class="sec-shop-row${can?'':' locked'}">
   <span class="sec-shop-name ${qualityClass(entry.quality)}"${rawAttr(entry.name,'未识别物品')}>${esc(entry.name)}</span>
   ${entry.type?badgeRaw(entry.type):badge(groupName(entry.role))}
   <span class="badge" title="${esc(L('单件价格对应 1 件；此处为该周期货架备货数量','Unit price is per item; shown here is stock for this cycle'))}">${esc(L('备货 ','Stock '))}${n(entry.count)}</span>
   ${req.length?`<span class="badge warn"><span>${esc(L('需 ','Requires '))}</span>${req.join(' / ')}</span>`:''}
   ${got?badge(L('模拟兑换 ×','Planned ×')+got,'ok'):''}
   <span class="sec-price" title="${esc(L('单件兑换价格','Unit exchange price'))}">${num(entry.price)} ${esc(L('贡献','contribution'))}</span>
   <button type="button" class="sec-buy" data-buy="${esc(key)}" ${can?'':'disabled'} title="${esc(got>=stockOf(entry)?L('本期货架备货已模拟兑完','Stock simulated out for this cycle'):L('仅规划，不进游戏存档','Planning only; does not modify save'))}">${esc(got>=stockOf(entry)?L('备货已满','Stock full'):L('模拟 +1','Plan +1'))}</button>
  </div>`;
 };
 const body=groups.filter(key=>cat[key].length).map(key=>{
  const items=cat[key].slice().sort(sortFn);
  const sum=fullClearCost(items);
  return `<div class="sec-shop-group">${esc(groupName(key))}<span>${esc(L(`当前筛选 ${items.length} 项 · 备货全清 ${num(sum)} 贡献`,`${items.length} filtered · Full stock ${num(sum)} contribution`))}</span></div>`+
   items.map(rowHtml).join('');
 }).join('');
 const npcLabel=[sect.low_npc_name,sect.high_npc_name].filter(Boolean).join(' / ');
 const gapNow=nextEntry?Math.max(0,n(nextEntry.price)-balanceNow):0;
 return `<div class="sec-block" id="sect-shop" tabindex="-1">
  <div class="sec-head">${esc(L('贡献兑换','Contribution exchange'))}<span>${npcLabel?`<span data-loc="raw">${esc(npcLabel)}</span> · `:''}<span>${esc(L(`备货全清 ${num(fullClearCost(all))} 贡献`,`Full stock ${num(fullClearCost(all))} contribution`))}</span></span></div>
  <div class="sec-shop-lead"><span>${esc(L('当前贡献可兑换 ','Exchangeable with current contribution: '))}</span><b>${affordableCount}</b><span>${esc(L(` / ${all.length} 项`,` of ${all.length} items`))}</span>${nextEntry?`<span>${esc(L(` · 再攒 ${num(gapNow)} 贡献可换「`,` · Need ${num(gapNow)} more contribution for `))}</span><span data-loc="raw">${esc(nextEntry.name)}</span><span>${esc(L('」',''))}</span>`:(affordableCount?`<span>${esc(L(' · 可兑项已满足当前职位与境界',' · Affordable items meet current position and realm'))}</span>`:'')}<span>${esc(L(`（模拟余额 ${num(balanceNow)}）`,` (Simulated balance: ${num(balanceNow)})`))}</span></div>
  <div class="sec-shop-tools">
   <button type="button" class="sec-chip${ui.group===''?' on':''}" data-group="">${esc(L('全部','All'))}</button>
   <button type="button" class="sec-chip${ui.group==='low'?' on':''}" data-group="low">${esc(groupName('low'))}</button>
   <button type="button" class="sec-chip${ui.group==='high'?' on':''}" data-group="high">${esc(groupName('high'))}</button>
   <input id="secq" class="sec-input" placeholder="${esc(L('搜索物品 / 类型','Search item / type'))}" value="${esc(ui.q)}">
   <label class="sec-check"><input type="checkbox" id="seconly"${ui.onlyAffordable?' checked':''}>${esc(L('只看可兑换','Only affordable'))}</label>
   <select id="secsort" class="sec-input sec-sort">
    <option value="price"${ui.sort==='price'?' selected':''}>${esc(L('按价格','By price'))}</option>
    <option value="position"${ui.sort==='position'?' selected':''}>${esc(L('按职位','By position'))}</option>
    <option value="name"${ui.sort==='name'?' selected':''}>${esc(L('按名称','By name'))}</option>
   </select>
   <span class="sec-balance"><span>${esc(L('模拟余额 ','Simulated balance: '))}</span><b>${num(balanceNow)}</b><span>${esc(L(' 贡献',' contribution')+(simSpent()?L(` · 已花 ${num(simSpent())}`,` · Spent ${num(simSpent())}`):''))}</span></span>
   <button type="button" class="sec-reset" id="secreset" ${simSpent()?'':'disabled'}>${esc(L('重置模拟','Reset simulation'))}</button>
  </div>
  ${body||`<div class="sec-empty">${esc(L('没有符合筛选条件的兑换项。','No exchange items match the filters.'))}</div>`}
 </div>`;
}

function joinHtml(){
 const v=view(),sects=v.config.sects||[];
 const playable=sects.filter(s=>s.playable),closed=sects.filter(s=>!s.playable);
 return `<div class="sec-notice">${esc(L('当前存档尚未加入宗门。加入后可查看职位晋升、宗门委托与贡献兑换。','Not currently in a sect. Join one to view promotions, sect commissions, and contribution exchange.'))}</div>
  <div class="sec-block"><div class="sec-head">${esc(L('可加入宗门','Joinable sects'))}<span>${esc(L(`${playable.length} 个`,`${playable.length}`))}</span></div>
   <div class="sec-join">${playable.map(s=>`<div class="sec-join-row">
    <b data-loc="raw">${esc(s.name)}</b>${s.region?badgeRaw(s.region):''}
    <span class="sec-join-desc" data-loc="raw">${esc(s.feature||s.desc||'')}</span>
    <span class="sec-join-meta">${s.headquarters_name?`<span data-loc="raw">${esc(s.headquarters_name)}</span>`:''}${s.join_quest?`${s.headquarters_name?` · `:''}${esc(L('入宗任务 ','Join quest: '))}${s.join_quest_name?`<span data-loc="raw">${esc(s.join_quest_name)}</span>`:esc(L('（名称未识别）','(name unknown)'))}`:''}</span>
   </div>`).join('')}</div>
  </div>
  ${closed.length?`<div class="sec-hint"><span>${esc(L(`另有 ${closed.length} 个宗门暂未配置藏经阁兑换，本期不展示：`,`${closed.length} other sects have no scripture-pavilion exchange configured and are hidden: `))}</span>${closed.map(s=>`<span data-loc="raw">${esc(s.name)}</span>`).join(L('、',', '))}</div>`:''}`;
}

function warnText(text){
 const s=String(text||'');
 if(window.XY_LANG!=='en')return s;
 const fixed={
  '存档职位未在职位表中找到（可能已随游戏版本调整）':'Saved position not found in position table (may have changed with game version)',
  '存档宗门未在宗门表中找到（可能已随游戏版本调整）':'Saved sect not found in sect table (may have changed with game version)',
  '存档未入宗，但仍有任职申请记录':'Save is not in a sect, but still has position application records',
  '有已接委托未在当前宗门委托池中（可能已刷新轮换）':'Some accepted commissions are no longer in the current sect commission pool (may have rotated)',
  '有本期委托未在当前宗门委托池中（可能已刷新轮换）':'Some offered commissions are no longer in the current sect commission pool (may have rotated)',
  '本宗门的委托任务池为空（不影响其它模块）':"This sect's commission task pool is empty (does not affect other modules)",
  '存档还没有本宗门的委托刷新记录，进一次游戏或过一天后再同步':'No commission refresh record for this sect in the save yet; enter game or wait a day before syncing'
 };
 if(fixed[s])return fixed[s];
 let m=s.match(/^委托「([\s\S]*)」在任务日志中找不到进度$/);
 if(m)return 'Commission "'+m[1]+'" progress not found in quest log';
 m=s.match(/^([\s\S]+) 有委托势力但任务池为空$/);
 if(m)return m[1]+' has a commission faction but an empty task pool';
 m=s.match(/^([\s\S]+) 未配置宗门委托势力（force_type=2）$/);
 if(m)return m[1]+' has no sect commission faction configured (force_type=2)';
 return s;
}

function warningsHtml(rows){
 const list=[].concat(rows.warnings||[],DATA.modules.sect.config_warnings||[]);
 if(!list.length)return '';
 return `<details class="sec-warn"><summary>${esc(L(`数据提示 ${list.length} 条`,`Data notes: ${list.length}`))}</summary>${list.map(text=>`<div>${esc(warnText(text))}</div>`).join('')}</details>`;
}

function render(){
 const v=view(),rows=v.rows,box=$('sect');
 if(!box)return;
 if(!rows||rows.error){
   box.innerHTML=sourceHtml(DATA.modules.sect||{})+`<div class="empty">${esc(L('没有可用的宗门数据。','No sect data available.'))}</div>`;
  return;
 }
 if(!rows.in_sect){
  box.innerHTML=sourceHtml(DATA.modules.sect)+warningsHtml(rows)+joinHtml();
  return;
 }
 box.innerHTML=sourceHtml(DATA.modules.sect)+dashboardHtml(rows)+warningsHtml(rows)
  +`<div class="sec-layout">
    <div class="sec-main">${commissionsHtml(rows)}</div>
    <aside class="sec-side">${careerHtml(rows)}${incomeHtml(rows)}</aside>
   </div>`
  +shopHtml(rows);
 bind();
}

function bind(){
 const box=$('sect');
 if(!box)return;
 box.querySelectorAll('[data-group]').forEach(button=>button.onclick=()=>{
  ui.group=button.dataset.group;save();render();
 });
 const q=$('secq');
 if(q)q.oninput=()=>{ui.q=q.value;save();render();const next=$('secq');if(next){next.focus();next.setSelectionRange(next.value.length,next.value.length)}};
 const only=$('seconly');
 if(only)only.onchange=()=>{ui.onlyAffordable=only.checked;save();render()};
 const sort=$('secsort');
 if(sort)sort.onchange=()=>{ui.sort=sort.value;save();render()};
 const gotoShop=$('secgoto-shop');
 if(gotoShop)gotoShop.onclick=()=>progressUI.focus($('sect-shop'));
 box.querySelectorAll('[data-buy]').forEach(button=>button.onclick=()=>{
  const key=button.dataset.buy;
  const v=view(),rows=v.rows,sect=v.sects[n(rows.sect_id)]||{};
  const entry=(sect.exchange||[]).find(item=>String(item.item)+'|'+item.npc===key);
  if(!entry||!canBuy(entry))return;
  const sim=simState();
  if(n(sim[key])>=stockOf(entry))return;
  sim[key]=n(sim[key])+1;
  save();render();
 });
 const reset=$('secreset');
 if(reset)reset.onclick=()=>{ui.sim={};save();render()};
}

function initSect(){
 const m=DATA.modules&&DATA.modules.sect;
 if(!m)return;
 if(ui.simSrc!==String((m.rows||{}).src||'')){ui.sim={};ui.simSrc=String((m.rows||{}).src||'');save()}
 render();
}

window.PROGRESS_VIEWS=window.PROGRESS_VIEWS||{};
window.PROGRESS_VIEWS['sect']=initSect;
window.PROGRESS_GOTO_sect=function(needle){
 let block=null;
 if(needle==='委托')block=$('sect-commission');
 else if(needle==='兑换'||needle==='贡献'||needle==='贡献兑换')block=$('sect-shop');
 if(!block)return false;
 return progressUI.focus(block);
};
})();
