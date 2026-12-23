/* 留影石（忆海回溯）：留影 / 结缘 / 奇遇留影 / 故交往事 / 红尘。 */
(function(){
const L=(zh,en)=>window.XY_LANG==='en'?en:zh;
const STATE_KEY='worldapart.memoria.v1';
const DEFAULTS={view:'shooting',q:'',state:'',sort:'gap',realm:'',sub:''};
const VIEWS=[['shooting','留影'],['bonds','结缘动画'],['adventure','奇遇留影'],['friends','故交往事'],['questCg','红尘'],['unseen','未看过']];
let ui=Object.assign({},DEFAULTS,store.get(STATE_KEY,{}));
let data=null;

function save(){store.set(STATE_KEY,ui)}
function n(v){const x=Number(v);return Number.isFinite(x)?x:0}
function pct(a,b){return b>0?Math.round(a*100/b):0}
function badge(text,cls){return `<span class="badge ${cls||''}">${esc(text)}</span>`}
function rawHtml(text){return text?`<span data-loc="raw">${esc(text)}</span>`:''}
function avatarHtml(name,src){
 const initial=esc(String(name||'?').slice(0,1));
 if(!src)return `<span class="mem-avatar">${initial}</span>`;
 return `<span class="mem-avatar has-img">${initial}<img src="${esc(src)}" alt="" loading="lazy" onerror="this.remove()"></span>`;
}
function defaultSort(view){return view==='friends'?'recent':view==='shooting'?'gap':view==='questCg'?'order':'status'}
function realmNames(){
 const names=[];
 (data&&data.adventure||[]).forEach(row=>{
  const name=row.realm_name||'未知境界';
  if(!names.includes(name))names.push(name);
 });
 return names;
}
function stateBadge(got,viewed){
 if(!got)return badge('未收录','off');
 return viewed?badge('已看','ok'):badge('未看','warn');
}
function stateMatch(got,viewed){
 if(!ui.state)return true;
 if(ui.state==='got')return !!got;
 if(ui.state==='missing')return !got;
 if(ui.state==='unseen')return !!got&&!viewed;
 return true;
}
function unlockChips(seg){
 const u=seg.unlock||{},chips=[];
 if(seg.got){
  if(u.quality)chips.push(`<span class="mem-chip">${rawHtml(u.quality)}</span>`);
  return chips.length?`<span class="mem-unlock">${chips.join('')}</span>`:'';
 }
 // 配置篇名/标签（stateTagName、前置段 title）独立 data-loc=raw 节点，UI 标签用 L 输出完整英文。
 if(u.entry)chips.push(`<span class="mem-chip route">${rawHtml(u.tag||'灵影')}${L('·留影石',' · Memoria')}</span>`);
 if(u.after)chips.push(`<span class="mem-chip need">${L('前置 ','Prereq: ')}${rawHtml(u.after)}</span>`);
 if(n(u.intimacy)>0)chips.push(`<span class="mem-chip need">${L('好感 ≥ ','Intimacy ≥ ')}${n(u.intimacy)}</span>`);
 if(n(u.stamina)>0)chips.push(`<span class="mem-chip">${L('精力 ','Stamina ')}${n(u.stamina)}</span>`);
 if(u.quest)chips.push(`<span class="mem-chip quest">${L('支线·','Quest: ')}${u.quest_name?rawHtml(u.quest_name):esc(L('未识别支线','Unknown quest'))}</span>`);
 if(u.reachable===false)chips.push(`<span class="mem-chip block">${L('当前版本无入口','No entry in current version')}</span>`);
 return chips.length?`<span class="mem-unlock">${chips.join('')}</span>`:'';
}
// 下一段留影：按段序取第一个未收录的，条件直接摊在角色摘要行，不用展开。
function nextSeg(card){
 return (card.segs||[]).find(seg=>!seg.got)||null;
}
// 当前入口存在且满足互动要求（好感/前置/次数）才算本月可做留影
function activeOk(card){return !!card.active_title&&card.active_ready!==false}
function activeNoteText(note){
 return String(note||'').split(' · ').filter(Boolean).map(part=>{
  const m=part.match(/好感未达 (\d+)/);
  if(m)return L(`好感未达 ${m[1]}`,`Intimacy below ${m[1]}`);
  return L(part,part==='前置留影互动未完成'?'Prerequisite interaction not completed':part==='该留影次数已用完'?'Attempt limit reached':part);
 }).join(' · ');
}
function nextUnlockLine(card){
 const seg=nextSeg(card);if(!seg)return '';
 const u=seg.unlock||{},bits=[];
 if(u.after)bits.push(`${L('前置 ','Prereq: ')}${rawHtml(u.after)}`);
 if(n(u.intimacy)>0)bits.push(`${L('好感≥','Intimacy ≥ ')}${n(u.intimacy)}`);
 if(n(u.stamina)>0)bits.push(`${L('精力 ','Stamina ')}${n(u.stamina)}`);
 if(u.quest)bits.push(`${L('支线·','Quest: ')}${u.quest_name?rawHtml(u.quest_name):esc(L('未识别支线','Unknown quest'))}`);
 if(u.reachable===false)bits.push(L('当前版本无入口','No entry in current version'));
 return `<span class="mem-next"><b>${L('下一段','Next')}</b>${rawHtml(seg.title)}`+
  (seg.hint?`<i data-loc="raw">${esc(seg.hint)}</i>`:'')+
  (bits.length?`<em>${bits.join(' / ')}</em>`:'')+`</span>`;
}

function initMemoria(){
 const m=DATA.modules.memoria;if(!m)return;
 data=m.rows||{};
 if(!VIEWS.some(v=>v[0]===ui.view))ui.view='shooting';
 if(!ui.sort)ui.sort=defaultSort(ui.view);
 const st=data.stats||{},sc=st.shooting||{},bc=st.bond||{},ac=st.adventure||{},fc=st.friends||{};
 const qc=data.quest_cg||{},qcl=qc.labels||{},qcst=st.quest_cg||{};
 const reach=typeof sc.reachable==='number'?sc.reachable:sc.total;
 const activeCards=(data.shooting||[]).filter(card=>activeOk(card));
 const activeCount=activeCards.length,activeFirst=activeCards[0];
 // 本月没有入口时不能再说“入口已激活、点此查看”，否则会把人带进空列表。
 const activeCard=activeCount
   ? `<div class="card mem-click" id="memactive"><div class="k">本月可做</div><div class="v">${activeCount}<small>${rawHtml(activeFirst.name)}${L('·留影',' · Memoria ')}${rawHtml(activeFirst.active_title)}${L(' 等 · 点此查看',' etc. · click to view')}</small></div></div>`
  : `<div class="card"><div class="k">本月可做</div><div class="v">0<small>本月暂无入口 · 每月刷新后重抽</small></div></div>`;
 $('memoria').innerHTML=sourceHtml(m)+`
  <div class="mem-cards">
   <div class="card"><div class="k">留影</div><div class="v">${n(sc.got)}<small>共 ${n(sc.total)} 段${reach<n(sc.total)?` · 可达 ${reach}`:''}</small></div></div>
   ${activeCard}
   <div class="card"><div class="k">${esc(L('结缘动画','Bond animation'))}</div><div class="v">${n(bc.got)}<small>${esc(L(`共 ${n(bc.total)} 位`, `${n(bc.total)} characters`))}</small></div></div>
   <div class="card"><div class="k">奇遇留影</div><div class="v">${n(ac.got)}<small>共 ${n(ac.total)} 桩</small></div></div>
   <div class="card"><div class="k">故交</div><div class="v">${n(fc.count)}<small>${n(fc.records)} 条往事</small></div></div>
   <div class="card mem-click" id="memunseen"><div class="k">未看过</div><div class="v">${n(st.unseen)}<small>点击只看未看</small></div></div>
  </div>
  <div class="mem-toolbar">
   <div class="mem-tabs" id="memtabs">${VIEWS.map(v=>{
   const label=v[0]==='questCg'?(qcl.title||v[1]):(v[0]==='bonds'?L('结缘动画','Bond animation'):v[1]);
    const count=v[0]==='shooting'?`${n(sc.got)}/${n(sc.total)}`:v[0]==='bonds'?`${n(bc.got)}/${n(bc.total)}`:v[0]==='adventure'?`${n(ac.got)}/${n(ac.total)}`:v[0]==='questCg'?`${n(qcst.got)}/${n(qcst.total)}`:v[0]==='unseen'?`${n(st.unseen)}`:`${n(fc.count)} 人`;
   return `<button type="button" class="mem-tab" data-view="${v[0]}">${esc(label)}<i>${count}</i></button>`;
  }).join('')}</div>
  ${data.hint?`<div class="mem-tip">${esc(data.hint)}</div>`:''}
   <div class="mem-filters" id="memfilters"></div>
  </div>
  <div id="memresult" class="mem-result"></div>
  <div id="memlist"></div>
  <details class="mem-help"><summary>${esc(L('留影规则：解锁条件与刷新逻辑','Memory rules: unlock conditions & refresh'))}</summary>
   <div class="mem-tip"><b>${esc(L('激活条件','Unlock conditions'))}</b>：${esc(L('留影按前置段 / 好感 / 精力 / 支线解锁，没有按天数冷却。游戏里偶尔看不到留影石入口，通常是精力不足（入口要求 10）、前置互动段未完成，个别角色还需要好感 30 / 60。','Memories unlock by prior stages, intimacy, stamina and side quests — not a daily cooldown. A missing entry usually means stamina below 10, unfinished prerequisite stages, or intimacy below 30 / 60 for certain companions.'))}</div>
   <div class="mem-tip"><b>${esc(L('为什么做完一段不立刻出下一段','Why the next stage is not available immediately'))}</b>：${esc(L('NPC 每月只保留一个特殊互动入口（留影石就是其中之一），完成后入口会立刻清空，要等下一次每月刷新（游戏内月份切换）重新抽取；所以下一段不一定下个月就出现，也不是卡住。','An NPC keeps only one special interaction entry per month (memory is one of them). Completing it clears the entry until the next monthly redraw (in-game month change), so the next stage may not appear next month and is not stuck.'))}</div>
  </details>
  `;
 syncTabs();renderFilters();renderList();
 $('memtabs').onclick=e=>{
  const button=e.target.closest('.mem-tab');if(!button)return;
  ui.view=button.dataset.view;ui.state='';ui.q='';ui.realm='';ui.sub='';ui.sort=defaultSort(ui.view);save();
  syncTabs();renderFilters();renderList();
 };
 $('memfilters').addEventListener('input',e=>{
  if(e.target.id!=='memq')return;
  ui.q=e.target.value;save();renderList();
 });
 $('memfilters').addEventListener('change',e=>{
  if(e.target.id==='memstate')ui.state=e.target.value;
  else if(e.target.id==='memrealm')ui.realm=e.target.value;
  else if(e.target.id==='memsub')ui.sub=e.target.value;
  else if(e.target.id==='memsort')ui.sort=e.target.value;
  else return;
  save();renderList();
 });
 $('memfilters').addEventListener('click',e=>{
  const stateButton=e.target.closest('[data-mstate]');
  if(stateButton){
   ui.state=stateButton.dataset.mstate;save();renderFilters();renderList();return;
  }
  const button=e.target.closest('[data-act]');if(!button)return;
  const open=button.dataset.act==='expand';
  $('memlist').querySelectorAll('details.mem-npc').forEach(item=>{item.open=open});
 });
  const unseen=$('memunseen');
  if(unseen)unseen.onclick=()=>{
   ui.view='unseen';ui.state='';ui.q='';ui.realm='';ui.sub='';ui.sort=defaultSort(ui.view);save();
   syncTabs();renderFilters();renderList();
  };
  $('memlist').addEventListener('click',e=>{
   const button=e.target.closest('[data-goto]');if(!button)return;
   ui.view=button.dataset.goto;ui.state='unseen';ui.q='';ui.realm='';ui.sub='';
   ui.sort=defaultSort(ui.view);save();
   syncTabs();renderFilters();renderList();
  });
 const active=$('memactive');
 if(active)active.onclick=()=>{
  ui.view='shooting';ui.state='active';ui.q='';ui.sort=defaultSort(ui.view);save();
  syncTabs();renderFilters();renderList();
 };
}

function syncTabs(){
 document.querySelectorAll('#memtabs .mem-tab').forEach(button=>{
  button.classList.toggle('on',button.dataset.view===ui.view);
 });
}

function renderFilters(){
 const box=$('memfilters');if(!box)return;
 if(ui.view==='unseen'){
  box.className='mem-filters unseen-only';
  box.innerHTML=`<label class="mem-f"><span>搜索</span><input id="memq" placeholder="搜索未看内容" value="${esc(ui.q)}"></label>`;
  return;
 }
 box.className='mem-filters';
 const friends=ui.view==='friends',adventure=ui.view==='adventure',shooting=ui.view==='shooting',questCg=ui.view==='questCg',bonds=ui.view==='bonds';
 const states=[['','全部状态'],['got','已收录'],['missing','未收录'],['unseen','未看过']];
 const sorts={
  shooting:[['gap','已有留影优先'],['date','最近收录'],['name','按姓名']],
  bonds:[['status','未收录优先'],['name','按姓名']],
  adventure:[['status','已收录优先'],['name','按奇遇名']],
  friends:[['recent','最近往来'],['count','记录最多'],['name','按姓名']],
  questCg:[['order','按剧情顺序'],['progress','未集齐优先'],['unseen','未看优先']]
 }[ui.view]||[['status','默认']];
 if(!sorts.some(item=>item[0]===ui.sort))ui.sort=sorts[0][0];
 const realms=adventure?realmNames():[];
 box.classList.toggle('five',adventure&&realms.length>0);
 box.classList.toggle('compact',shooting||bonds);
 box.classList.toggle('cg',questCg);
 // 留影页 / 结缘动画页把“状态”换成可点的快捷芯片，数量一眼可见。
 const qen={'全部':'All','已有留影':'Has memoria','有结缘动画':'Has bond animation','本月可做':'Available now','已收录':'Collected','未收录':'Not collected','未看过':'Unseen'};
 const quick=(shooting||bonds)?(()=>{
  let items;
  if(shooting){
   const cards=data.shooting||[],got=cards.filter(c=>c.got>0).length,
     active=cards.filter(card=>activeOk(card)).length,
     bond=cards.filter(card=>card.bond).length,
     unseen=cards.reduce((sum,c)=>sum+Math.max(0,c.got-c.viewed),0);
   items=[['','全部',cards.length],['got','已有留影',got],['bond','有结缘动画',bond],
     ['active','本月可做',active],['missing','未收录',cards.length-got],['unseen','未看过',unseen]];
  }else{
   const rows=data.bonds||[],got=rows.filter(r=>r.got).length,
     unseen=rows.filter(r=>r.got&&!r.viewed).length;
   items=[['','全部',rows.length],['got','已收录',got],['missing','未收录',rows.length-got],['unseen','未看过',unseen]];
  }
  return '<div class="mem-quick">'+items.map(([value,label,count])=>
   `<button type="button" data-mstate="${value}" class="${ui.state===value?'on':''}">${esc(L(label,qen[label]||label))}<em>${count}</em></button>`).join('')+'</div>';
 })():'';
 // 红尘子分组从 chains 的 sub_group 动态派生，不写死分组列表
 const cgLabels=(data.quest_cg&&data.quest_cg.labels)||{},cgChains=(data.quest_cg&&data.quest_cg.chains)||[];
 const subGroups=[];cgChains.forEach(c=>{if(c.sub_group&&!subGroups.includes(c.sub_group))subGroups.push(c.sub_group)});subGroups.sort((a,b)=>a-b);
 const subLabels=cgLabels.sub_groups||{};
 const subSelect=(questCg&&subGroups.length)?`<label class="mem-f"><span>分组</span><select id="memsub"><option value="">${esc(cgLabels.group_all||'全部')}</option>${subGroups.map(sg=>`<option value="${sg}"${String(ui.sub)===String(sg)?' selected':''}>${esc(subLabels[String(sg)]||'未命名分组')}</option>`).join('')}</select></label>`:'';
 box.innerHTML=
  `<label class="mem-f"><span>搜索</span><input id="memq" placeholder="${friends?'搜索姓名或往事内容':adventure?'搜索奇遇名或来由':questCg?'搜索篇名、角色或剧情':bonds?L('搜索角色或结缘影像','Search character or bond recording'):'搜索角色或留影'}" value="${esc(ui.q)}"></label>`+
  subSelect+
  (friends||shooting||bonds?'':`<label class="mem-f"><span>状态</span><select id="memstate">${states.map(item=>`<option value="${item[0]}"${ui.state===item[0]?' selected':''}>${item[1]}</option>`).join('')}</select></label>`)+
  (adventure?`<label class="mem-f"><span>境界</span><select id="memrealm"><option value="">全部境界</option>${realms.map(name=>`<option value="${esc(name)}"${ui.realm===name?' selected':''}>${esc(name)}</option>`).join('')}</select></label>`:'')+
  `<label class="mem-f"><span>排序</span><select id="memsort">${sorts.map(item=>`<option value="${item[0]}"${ui.sort===item[0]?' selected':''}>${item[1]}</option>`).join('')}</select></label>`+
  (adventure||questCg?'':`<div class="mem-actions"><button type="button" class="mem-btn" data-act="expand">展开全部</button><button type="button" class="mem-btn" data-act="collapse">收起全部</button></div>`)+
  quick;
}

function renderList(){
 const q=ui.q.trim().toLowerCase();
 if(ui.view==='shooting')renderShooting(q);
 else if(ui.view==='unseen')renderUnseen(q);
 else if(ui.view==='bonds')renderBonds(q);
 else if(ui.view==='adventure')renderAdventure(q);
 else if(ui.view==='questCg')renderQuestCg(q);
 else renderFriends(q);
}

function activeLine(card){
 if(!card)return '';
 if(card.active_title){
  const ok=activeOk(card);
  return `<span class="mem-active${ok?'':' is-other'}">${L('当前入口：留影 ','Current entry: Memoria ')}${rawHtml(card.active_title)}${!ok&&card.active_note?L(`（${activeNoteText(card.active_note)}）`,` (${activeNoteText(card.active_note)})`):''}</span>`;
 }
 if(card.got>=card.total)return '';
 const cls=card.active_other?' is-other':' is-off';
 const text=card.active_other?L('当前入口是其它互动 · 留影等下次每月刷新','Current entry is another interaction · check Memoria after next monthly refresh')
  :L('本月无留影入口 · 每月刷新后重新抽取','No Memoria entry this month · redraws after monthly refresh');
 return `<span class="mem-active${cls}">${esc(text)}</span>`;
}

function shootingCard(card,q){
 const unseen=card.got-card.viewed;
 const open=(ui.state==='missing'&&card.got<card.total)||(ui.state==='unseen'&&unseen>0)||(ui.state==='active'&&activeOk(card))||(ui.state==='bond'&&card.bond);
 const next=nextSeg(card);
 const cls=card.got===card.total?' is-done':(activeOk(card)?' has-active':(card.got>0?' has-got':''));
 const segs=(card.segs||[]).map(seg=>`<div class="mem-seg${seg.got?' on':''}">
   <span class="mem-segname">${L('留影 ','Memory ')}${rawHtml(seg.title)}</span>${seg.got?'':(seg.active?`<span class="mem-chip active">${L('本月入口','This month\'s entry')}</span>`:'')}${seg.got?'':(next&&seg.id===next.id?`<span class="mem-chip next">${L('下一段','Next')}</span>`:'')}${stateBadge(seg.got,seg.viewed)}
   ${seg.date?`<span class="mem-date">${L('收录 ','Collected ')}${esc(seg.date)}</span>`:''}
   ${unlockChips(seg)}
   ${seg.got?'':`<span class="mem-hint" data-loc="raw">${esc(seg.hint||'尚无记忆')}</span>`}
  </div>`).join('');
 return `<details class="mem-npc${cls}"${open?' open':''}><summary>
   ${avatarHtml(card.name,card.avatar)}
   <span class="mem-id"><span class="mem-name" data-loc="raw">${hi(card.name,q)}</span>${card.pet?badge(L('灵宠','Spirit pet'),'dao'):''}${card.bond?badge(L('有结缘动画','Bond animation'),'dao'):''}${card.layer?badge(card.layer):''}${unseen>0?badge(L(`未看 ${unseen}`,`Unseen ${unseen}`),'warn'):''}${card.blocked>0?badge(L(`未开放 ${card.blocked} 段`,`Locked ${card.blocked} stages`),'off'):''}</span>
    <span class="mem-sub">${esc(card.title||'暂无称号')}${card.last?` · 最近收录 ${esc(card.last)}`:''}${card.reachable<card.total?` · 当前可达 ${card.reachable}/${card.total}`:''}</span>
    <span class="mem-plan">${activeLine(card)}${nextUnlockLine(card)}</span>
    <span class="mem-bar"><i style="width:${pct(card.got,card.total)}%"></i></span></span>
   <span class="mem-pct">${card.got}/${card.total}<small>${card.got===card.total?'已集齐':(card.got?'收录中':'尚未收录')}</small></span>
  </summary><div class="mem-segs">${segs}</div></details>`;
}

function renderShooting(q){
 let cards=(data.shooting||[]).filter(card=>{
  const text=[card.name,card.title,(card.segs||[]).map(seg=>`${seg.title} ${seg.hint||''}`).join(' ')].join('\n').toLowerCase();
  if(q&&!text.includes(q))return false;
  if(ui.state==='active'&&!activeOk(card))return false;
  if(ui.state==='bond'&&!card.bond)return false;
  // 多段角色只要还有未看段就应保留（不能要求整卡一个已看都没有）
  if(ui.state==='unseen')return card.got>card.viewed;
  return stateMatch(card.got>0,card.viewed>0);
 });
 cards.sort((a,b)=>{
  if(ui.sort==='date')return String(b.last||'').localeCompare(String(a.last||''))||a.name.localeCompare(b.name,'zh-CN');
  if(ui.sort==='name')return a.name.localeCompare(b.name,'zh-CN');
  // 已有留影 → 本月可做 → 收录更多 → 名字；没有留影的人统一放到后面。
  return (a.got>0?0:1)-(b.got>0?0:1)
   ||((a.active_title?0:1)-(b.active_title?0:1))
   ||(b.got-a.got)||(b.total-a.total)
   ||a.name.localeCompare(b.name,'zh-CN');
 });
 const withGot=cards.filter(card=>card.got>0), noneGot=cards.filter(card=>!card.got);
 const sum=(list,key)=>list.reduce((total,card)=>total+n(card[key]),0);
 const section=(title,list,cls)=>{
  if(!list.length)return '';
   return `<div class="mem-section ${cls}"><div class="mem-section-head">${title}<em>${list.length}</em>`+
    `<span>${L(`${sum(list,'got')}/${sum(list,'total')} 段已收录`,`${sum(list,'got')}/${sum(list,'total')} collected`)}</span></div>`+
    list.map(card=>shootingCard(card,q)).join('')+`</div>`;
  };
  // 默认视角按“已有留影 / 尚未收录”分段；筛选或其它排序时平铺，避免分组标题与筛选结果打架。
  const grouped=ui.state===''&&ui.sort==='gap';
  const body=cards.length?(grouped
    ?section(L('已有留影','With memoria'),withGot,'has')+section(L('尚未收录','Not yet collected'),noneGot,'none')
    :cards.map(card=>shootingCard(card,q)).join(''))
   :`<div class="empty">${L('没有符合条件的留影角色','No matching memoria characters')}</div>`;
  $('memresult').textContent=L(`留影：${cards.length} 位角色（已有留影 ${withGot.length} 位）· 合计 ${sum(cards,'total')} 段，已收录 ${sum(cards,'got')} 段`,
   `Memoria: ${cards.length} characters (${withGot.length} with memoria) · ${sum(cards,'total')} segments, ${sum(cards,'got')} collected`);
 $('memlist').innerHTML=body;
}

function renderBonds(q){
 let rows=(data.bonds||[]).filter(row=>{
  const text=[row.name,row.npc_title,row.title,row.hint].join('\n').toLowerCase();
  if(q&&!text.includes(q))return false;
  return stateMatch(row.got,row.viewed);
 });
 rows.sort((a,b)=>{
  if(ui.sort==='name')return a.name.localeCompare(b.name,'zh-CN');
  return (Number(a.got)-Number(b.got))||((a.sort||0)-(b.sort||0))||a.name.localeCompare(b.name,'zh-CN');
 });
 $('memresult').textContent=L(`结缘动画：${rows.length} 位角色（官方已配置结缘影像）· 已收录 ${rows.filter(row=>row.got).length} 位`,
  `Bond animations: ${rows.length} characters (official bond recordings) · ${rows.filter(row=>row.got).length} collected`);
 const note=`<div class="mem-tip">${esc(L('这里只列出官方已做结缘影像（结缘动画）的角色；有留影不代表官方做了结缘动画。','Only characters with an official bond recording are listed; having memoria does not imply a bond animation exists.'))}</div>`;
 $('memlist').innerHTML=note+(rows.length?rows.map(row=>`<details class="mem-npc"${(ui.state==='missing'&&!row.got)||(ui.state==='unseen'&&row.got&&!row.viewed)?' open':''}><summary>
  ${avatarHtml(row.name,row.avatar)}
  <span class="mem-id"><span class="mem-name">${hi(row.name,q)}${row.dao?badge('当前道侣','dao'):''}${row.viewed?badge('已看','ok'):''}</span>
   <span class="mem-sub">${esc(row.npc_title||'结缘影像')}${row.date?` · 收录 ${esc(row.date)}`:''}</span></span>
  <span class="mem-pct">${row.got?'已收录':'未收录'}<small>${row.got?(row.viewed?'已看过':'未看过'):'待结缘'}</small></span>
 </summary><div class="mem-segs"><div class="mem-seg${row.got?' on':''}">
  <span class="mem-segname">${esc(row.title||'结缘影像')}</span>${stateBadge(row.got,row.viewed)}
  ${row.got?'':`<span class="mem-hint" data-loc="raw">${esc(row.hint||'尚无记忆 · 历经后于此显现')}</span>`}
 </div></div></details>`).join(''):`<div class="empty">${esc(L('没有符合条件的结缘角色','No bond characters match'))}</div>`);
}

function renderAdventure(q){
 let rows=(data.adventure||[]).filter(row=>{
  const text=[row.name,row.desc,row.realm_name].join('\n').toLowerCase();
  if(q&&!text.includes(q))return false;
  if(ui.realm&&(row.realm_name||'未知境界')!==ui.realm)return false;
  return stateMatch(row.got,row.viewed);
 });
 rows.sort((a,b)=>{
  if(ui.sort==='name')return String(a.name).localeCompare(String(b.name),'zh-CN');
  return (Number(b.got)-Number(a.got))||((a.realm||0)-(b.realm||0))||((a.sort||0)-(b.sort||0));
 });
 const order=realmNames();
 const groups={};
 rows.forEach(row=>{const key=row.realm_name||'未知境界';(groups[key]=groups[key]||[]).push(row)});
 const body=order.filter(name=>groups[name]).map(name=>{
  const list=groups[name],got=list.filter(row=>row.got).length;
  return `<div class="mem-group">${esc(name)}<span>${got}/${list.length} 已收录</span></div>`+
   list.map(row=>`<div class="mem-row">
    <span class="mem-name">${hi(row.name,q)}</span>${stateBadge(row.got,row.viewed)}
    ${row.got?'':`<span class="mem-chip need">完成该奇遇</span>`}
    <span class="mem-desc">${hi(row.desc||'暂无来由',q)}</span>
    <span class="mem-date">${row.got?(row.date?esc(row.date):'日期未知'):'尚无记忆'}</span>
   </div>`).join('');
 }).join('');
 $('memresult').textContent=`奇遇留影：${rows.length} 桩，已收录 ${rows.filter(row=>row.got).length} 桩，未看 ${rows.filter(row=>row.got&&!row.viewed).length} 桩`;
 $('memlist').innerHTML=body||`<div class="empty">没有符合条件的奇遇留影</div>`;
}

function cgBranchHtml(node,q){
 const label=node.option_label||node.title||'分支';
 const subTitle=node.option_label&&node.title&&node.title!==node.option_label?node.title:'';
 return `<div class="mem-cg-branch${node.got?' on':''}">
  <div class="mem-cg-bline"><span class="mem-cg-opt">${esc(label)}</span>${subTitle?`<span class="mem-cg-btitle" data-loc="raw">${hi(subTitle,q)}</span>`:''}${stateBadge(node.got,node.viewed)}${node.got&&node.date?`<span class="mem-date">${esc(node.date)}</span>`:''}</div>
  ${!node.got&&node.hint?`<div class="mem-cg-bhint"><span data-loc="raw">${esc(node.hint)}</span></div>`:''}
 </div>`;
}
function cgMainHtml(node,childrenOf,q){
 const children=childrenOf[node.id]||[];
 const desc=node.summary||node.quote||'';
 return `<div class="mem-cg-unit">
  <div class="mem-cg-node${node.got?' on':''}">
   <div class="mem-cg-line"><span class="mem-cg-title">${hi(node.title,q)}</span>${stateBadge(node.got,node.viewed)}${node.got&&node.date?`<span class="mem-date">收录 ${esc(node.date)}</span>`:''}${!node.got&&node.hint?`<span class="mem-cg-hint"><span data-loc="raw">${esc(node.hint)}</span></span>`:''}</div>
   ${desc?`<div class="mem-cg-desc" data-loc="raw">${hi(desc,q)}</div>`:''}
  </div>
  ${children.length?`<div class="mem-cg-branches">${children.map(b=>cgBranchHtml(b,q)).join('')}</div>`:''}
 </div>`;
}
function renderQuestCg(q){
 const qc=data.quest_cg||{},labels=qc.labels||{},chainsAll=qc.chains||[];
 const subLabels=labels.sub_groups||{};
 let chains=chainsAll.filter(c=>{
  if(ui.sub!==''&&ui.sub!=null&&String(c.sub_group)!==String(ui.sub))return false;
  if(ui.state==='got'&&!c.got)return false;
  if(ui.state==='missing'&&c.got>=c.total)return false;
  if(ui.state==='unseen'&&!c.unseen)return false;
  if(!q)return true;
  const text=[c.title,c.npc_name,c.npc_title,(c.nodes||[]).map(n=>`${n.title} ${n.option_label||''} ${n.summary||''} ${n.quote||''}`).join(' ')].join('\n').toLowerCase();
  return text.includes(q);
 });
 chains=chains.slice().sort((a,b)=>{
  if(ui.sort==='progress')return (Number(a.got>=a.total&&a.total>0)-Number(b.got>=b.total&&b.total>0))||(b.got-a.got)||((a.sort||0)-(b.sort||0));
  if(ui.sort==='unseen')return (b.unseen-a.unseen)||((a.sort||0)-(b.sort||0));
  return (a.sort||0)-(b.sort||0);
 });
 const sum=(key)=>chains.reduce((s,c)=>s+n(c[key]),0);
 const totalChains=chains.length,got=sum('got'),total=sum('total'),unseen=sum('unseen');
 const titleText=labels.title||'红尘';
 $('memresult').textContent=`${titleText}：${totalChains} 篇 · 已收录 ${got}/${total} 段${unseen?` · 未看 ${unseen} 段`:''}${labels.page_sub?` · ${labels.page_sub}`:''}`;
 const body=chains.map(c=>{
  const open=(ui.state!=='')||(ui.sub!==''&&ui.sub!=null)||(ui.q.trim()!=='')||(c.got>0&&c.got<c.total);
  const nodeIds=new Set((c.nodes||[]).map(n=>n.id)),childrenOf={};
  (c.nodes||[]).forEach(n=>{if(n.parent&&nodeIds.has(n.parent))(childrenOf[n.parent]=childrenOf[n.parent]||[]).push(n)});
  const mains=(c.nodes||[]).filter(n=>!n.parent||!nodeIds.has(n.parent));
  const tailText=c.done?(labels.tail_done||'此篇已终'):(c.got>0?(labels.tail_ongoing||'前路未竟'):'尚未开启');
  const sgName=subLabels[String(c.sub_group)]||'';
  const dates=(c.nodes||[]).map(n=>n.date).filter(Boolean).sort();
  const subBits=[c.npc_title,tailText,dates.length?`最近 ${dates[dates.length-1]}`:''].filter(Boolean);
  const cls=c.total>0&&c.got===c.total?' is-done':(c.got>0?' has-got':'');
  return `<details class="mem-npc mem-cg-card${cls}"${open?' open':''}><summary>
   ${avatarHtml(c.npc_name,c.avatar)}
   <span class="mem-id"><span class="mem-name">${hi(c.title,q)}${badge(c.npc_name)}${sgName?badge(sgName,'dao'):''}${c.unseen>0?badge(`未看 ${c.unseen}`,'warn'):''}</span>
    <span class="mem-sub">${subBits.map(b=>`<span>${esc(b)}</span>`).join(' · ')}</span>
    <span class="mem-bar"><i style="width:${pct(c.got,c.total)}%"></i></span></span>
   <span class="mem-pct">${c.got}/${c.total}<small>${c.total>0&&c.got===c.total?'已集齐':(c.got?'收录中':'未开启')}</small></span>
  </summary><div class="mem-cg-body">${mains.length?mains.map(m=>cgMainHtml(m,childrenOf,q)).join(''):'<div class="mem-cg-desc">本篇暂无剧情段配置</div>'}</div></details>`;
 }).join('');
 $('memlist').innerHTML=body||`<div class="empty">没有符合条件的${esc(titleText)}记录</div>`;
}

function renderUnseen(q){
 const groups=[];
 const push=(label,goto,items)=>{
  const list=items.filter(it=>!q||it.search.includes(q));
  if(list.length)groups.push({label,goto,list});
 };
 push('留影','shooting',(data.shooting||[]).flatMap(card=>(card.segs||[]).filter(seg=>seg.got&&!seg.viewed).map(seg=>({
  title:seg.title||'留影',who:card.name,sub:card.title||'',date:seg.date||'',search:`${card.name} ${card.title||''} ${seg.title||''}`.toLowerCase()
 }))));
 push(L('结缘动画','Bond animation'),'bonds',(data.bonds||[]).filter(row=>row.got&&!row.viewed).map(row=>({
  title:row.title||'结缘影像',who:row.name,sub:row.npc_title||'',date:row.date||'',search:`${row.name} ${row.npc_title||''} ${row.title||''}`.toLowerCase()
 })));
 push('奇遇留影','adventure',(data.adventure||[]).filter(row=>row.got&&!row.viewed).map(row=>({
  title:row.name||'未识别奇遇',who:'',sub:row.realm_name||'',date:row.date||'',search:`${row.name||''} ${row.desc||''} ${row.realm_name||''}`.toLowerCase()
 })));
 const qc=data.quest_cg||{},qcTitle=(qc.labels&&qc.labels.title)||'红尘';
 push(qcTitle,'questCg',(qc.chains||[]).flatMap(c=>(c.nodes||[]).filter(n=>n.got&&!n.viewed).map(node=>({
  title:node.title||'未识别剧情',who:c.title||'',sub:(node.option_label&&node.option_label!==node.title)?node.option_label:(c.npc_name||''),date:node.date||'',
  search:`${c.title||''} ${c.npc_name||''} ${node.title||''} ${node.option_label||''}`.toLowerCase()
 }))));
 const total=groups.reduce((sum,g)=>sum+g.list.length,0);
 $('memresult').textContent=`全部未看过：共 ${total} 条（含留影、结缘、奇遇留影与${qcTitle}）`;
 const body=groups.map(g=>`<div class="mem-group">${esc(g.label)}<span>${g.list.length} 条未看</span>`+
  `<button type="button" class="mem-btn mem-goto" data-goto="${g.goto}">去本类处理</button></div>`+
  g.list.map(it=>`<div class="mem-row"><span class="mem-name">${esc(it.who?it.who+' · ':'')}${esc(it.title)}</span>${badge('未看','warn')}`+
   `${it.sub?`<span class="mem-desc">${esc(it.sub)}</span>`:''}<span class="mem-date">${it.date?esc(it.date):''}</span></div>`).join('')).join('');
 $('memlist').innerHTML=body||`<div class="empty">${q?'没有匹配的未看内容':'太棒了，当前没有未看过的留影记录'}</div>`;
}

function renderFriends(q){
 let rows=(data.friends||[]).filter(row=>{
  if(!q)return true;
  const text=[row.name,row.title,(row.records||[]).map(record=>record.text).join(' ')].join('\n').toLowerCase();
  return text.includes(q);
 });
 rows.sort((a,b)=>{
  if(ui.sort==='count')return b.count-a.count||a.name.localeCompare(b.name,'zh-CN');
  if(ui.sort==='name')return a.name.localeCompare(b.name,'zh-CN');
  return (b.latest-a.latest)||a.name.localeCompare(b.name,'zh-CN');
 });
 $('memresult').textContent=`故交往事：${rows.length} 位角色，${rows.reduce((sum,row)=>sum+row.count,0)} 条记录`;
 $('memlist').innerHTML=rows.length?rows.map(row=>{
  const stats=(row.stats||[]).map(item=>badge(`${item.label} ${item.value}`)).join('');
  const records=(row.records||[]).map(record=>`<div class="mem-rec">
   <span class="mem-day">${esc(record.day_text)}</span>
   <span class="mem-txt">${hi(record.text,q)}${record.n>1?`<i class="mem-x">×${record.n}</i>`:''}</span>
  </div>`).join('');
  return `<details class="mem-npc"><summary>
   ${avatarHtml(row.name,row.avatar)}
   <span class="mem-id"><span class="mem-name">${hi(row.name,q)}${row.title?badge(row.title):''}</span>
    <span class="mem-sub">最近往来 ${esc(row.latest_text||'往昔某日')}${row.merged<row.count?` · ${row.count} 条（合并重复 ${row.count-row.merged} 条）`:''}</span>
    <span class="mem-stats">${stats}</span></span>
   <span class="mem-pct">${row.count}<small>条往事</small></span>
  </summary><div class="mem-timeline">${records}</div></details>`;
 }).join(''):`<div class="empty">没有符合条件的故交记录</div>`;
}

window.PROGRESS_VIEWS=window.PROGRESS_VIEWS||{};
window.PROGRESS_VIEWS['memoria']=initMemoria;
})();
