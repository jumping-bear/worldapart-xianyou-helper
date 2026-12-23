/* NPC 天赋：搜索优先，回答「天赋在哪个 NPC 身上、位置在哪」。
 * 搜索天赋名/效果或点功效词 → 天赋卡展开 → 确定持有者在世优先，随机池候选排在后；
 * 点开 NPC 同屏看位置与全部槽位。仅「只看可拜访」隐藏 NPC，其余筛选高亮+变暗并把命中项排前。
 */
(function(){
const KEY='worldapart.talent.filters.v5';
const DEFAULTS={q:'',npc:'',category:'',quality:'',realm:'',unlocked:'',dao:'',region:'',location:'',visitable:0};
const advancedKeys=['category','quality','realm','unlocked','dao','region','location'];
// 候选功效词：按当前数据实时统计命中数，0 命中不渲染；分类词从配置 category_name 动态并入。
const EFFECT_CANDIDATES=['伤害','攻击','防御','气血','暴击','恢复','速度','灵石','好感','修炼','游历','采集','突破','减伤','闪避'];
const NPC_PAGE=40,AUTO_OPEN_MAX=8;
let filters=Object.assign({},DEFAULTS,store.get(KEY,{}));
filters.q=String(filters.q||'');filters.npc=String(filters.npc||'');
let openManual=new Map(),npcOpenManual=new Map(),limitMap=new Map();
let cacheTalents=null,cacheRows=null,cachePools=null;
let talentMap=new Map(),textCache=new Map(),poolSets=new Map(),holdersCache=null,rowByUid=new Map();
let currentCards=new Map(),debounceTimer=null;

const L=(zh,en)=>(typeof LANG!=='undefined'&&LANG==='en')?en:zh;
const isLive=row=>!!(row&&row.present&&!row.gone);
const rawSpan=text=>`<span data-loc="raw">${text}</span>`;
function catValue(t){return t.category===null||t.category===undefined||t.category===''?'':String(t.category)}
function categoryLabel(t){const value=catValue(t);return value?(t.category_name||L('未分类','Other')):L('未分类','Uncategorized')}
function ensureCache(m){
 if(cacheTalents!==m.talents){
  cacheTalents=m.talents||[];talentMap=new Map();textCache=new Map();
  for(const t of cacheTalents){
   talentMap.set(String(t.id),t);
   textCache.set(String(t.id),[t.name,t.effect,t.hover,t.trigger,t.category_name].map(v=>String(v||'')).join('\n').toLowerCase());
  }
 }
 const pools=m.pools||{};
 if(cacheRows!==m.rows||cachePools!==m.pools){
  cacheRows=m.rows;cachePools=m.pools;poolSets=new Map();holdersCache=new Map();
  for(const [g,ids] of Object.entries(pools))poolSets.set(String(g),new Set((ids||[]).map(x=>String(x))));
  for(const row of (m.rows||[])){
   rowByUid.set(String(row.uid),row);
   for(const s of row.slots||[]){
    const tid=s.talent_id!==null&&s.talent_id!==undefined&&String(s.talent_id)!==''&&String(s.talent_id)!=='0'?String(s.talent_id):'';
    if(tid){
     addHolder(tid,row,true);
    }else{
     const ids=pools[String(s.pool_group||0)];
     if(Array.isArray(ids))for(const cid of ids)addHolder(String(cid),row,false);
    }
   }
  }
 }
}
function addHolder(tid,row,owned){
 if(!holdersCache.has(tid))holdersCache.set(tid,new Map());
 const map=holdersCache.get(tid);
 let h=map.get(String(row.uid));
 if(!h){h={row,owned:0,cand:0};map.set(String(row.uid),h)}
 if(owned)h.owned++;else h.cand++;
}
function talentText(t){return textCache.get(String(t.id))||''}
function talentBadges(t,m){
 const quality=t.quality==null?L('未知品质','Unknown quality'):qName(t.quality),cat=categoryLabel(t);
 const catRaw=!!(catValue(t)&&t.category_name);
 const realmRaw=(m.realms||{})[String(t.realm_id??0)],realm=realmRaw||L('未识别境界','Unknown realm');
 return `<span class="badge">${esc(quality)}</span><span class="badge category-badge"${catRaw?' data-loc="raw"':''}>${esc(cat)}</span><span class="badge"${realmRaw?' data-loc="raw"':''}>${esc(realm)}</span>`;
}
function statusOf(row){
 if(isLive(row))return {cls:'talent-live',label:L('在世','Active')};
 if(row.gone||row.state==='gone')return {cls:'talent-gone',label:L('已退隐/离世','Departed')};
 return {cls:'talent-absent',label:L('尚未登场','Not appeared')};
}
function placeHtml(row){
 if(isLive(row)){
  const text=row.location_path||row.location;
  if(text&&row.has_location!==false&&text!=='未知地点')return `<span class="location" data-loc="raw">${esc(text)}</span>`;
  return `<span class="location">${esc(L('位置未知','Unknown location'))}</span>`;
 }
 if(row.gone||row.state==='gone')return `<span class="location">${esc(L('已离开当前世界','Left world'))}</span>`;
 return `<span class="location">${esc(L('尚未登场','Not appeared'))}</span>`;
}
function daoHint(m){
 const d=m.dao||{};
 if(d.capacity){
  const realm=d.realm_name?`${esc(L('当前境界','Realm'))} ${rawSpan(esc(d.realm_name))}`:esc(L('当前境界','Current realm'));
  const full=(d.count||0)>=(d.capacity)?L('，同道位已满',' (full)'):'';
  return `${realm}${esc(L('可同道',' · capacity'))} <b>${esc(d.capacity)}</b>${esc(L(' 人，已同道 ',' · allies '))}<b>${esc(d.count||0)}</b>${esc(full)}`;
 }
 return esc(L('同道数量有限','Ally slots limited'));
}
function regionOf(r){return r.region||r.location||'未知区域'}
function locOf(r){return r.location||'未知地点'}

function initTalent(){
 const m=DATA.modules.talent;if(!m)return;
 const talents=m.talents||[];
 const categories=uniq(talents.map(catValue)).filter(v=>v!=='');
 const qualities=uniq(talents.map(t=>t.quality==null?'':String(t.quality)));
 const realms=uniq(talents.map(t=>String(t.realm_id??0)));
 const regions=uniq(m.rows.filter(isLive).map(regionOf));
 const opts=(values,kind,allLabel)=>`<option value="">${esc(allLabel)}</option>`+values.map(v=>{
  let label=v,value=v,rawOpt=false;
  if(kind==='分类'){const sample=talents.find(t=>catValue(t)===v)||{category:v};label=categoryLabel(sample);rawOpt=!!(catValue(sample)&&sample.category_name)}
  if(kind==='品质'){label=v?qName(v):L('未知品质','Unknown quality');value=v||'__unknown__'}
  if(kind==='境界'){const rr=(m.realms||{})[v];label=rr||L('未识别境界','Unknown realm');rawOpt=!!rr}
  if(kind==='区域'){if(v==='未知区域')label=L('未知区域','Unknown region');else rawOpt=true}
  if(kind==='具体位置'){if(v==='未知地点')label=L('未知地点','Unknown location');else rawOpt=true}
  return `<option value="${esc(value)}"${rawOpt?' data-loc="raw"':''}>${esc(label)}</option>`
 }).join('');
 const advancedCount=advancedKeys.filter(key=>filters[key]!==''&&filters[key]!=null).length;
 $('talent').innerHTML=sourceHtml(m)+`
  <div class="search-panel"><div class="search-fields">
   <label class="search-field talent-hero"><span>${esc(L('找天赋','Find talent'))}</span><input id="fq" placeholder="${esc(L('输入天赋名或功效关键词，如 伤害 / 灵石','Talent name or effect keyword'))}" value="${esc(filters.q)}"></label>
   <label class="search-field"><span>${esc(L('找 NPC（可选）','Find NPC (optional)'))}</span><input id="fnpc" placeholder="${esc(L('输入 NPC 名称，定位其天赋与位置','NPC name to locate talents and position'))}" value="${esc(filters.npc)}"></label>
  </div><div class="talent-eff"><span class="chip-label">${esc(L('按功效','By effect'))}</span><div id="teffchips" class="talent-eff-chips"></div></div></div>
  <div class="talent-meta">
   <div class="talent-stats">
    <span><b>${statsVal(m,'present')}</b> ${esc(L('在世可拜访','Active'))}</span>
    <span><b>${statsVal(m,'gone')}</b> ${esc(L('已退隐/离世','Departed'))}</span>
    <span><b>${statsVal(m,'absent')}</b> ${esc(L('尚未登场','Not appeared'))}</span>
    <span><b>${talents.length}</b> ${esc(L('个天赋','talents'))}</span>
   </div>
   <div class="talent-dao-hint" id="tdao">${daoHint(m)}</div>
  </div>
  <div class="filter-bar talent-filter-bar">
   <label class="talent-check"><input type="checkbox" id="fvisitable"${filters.visitable?' checked':''}><span>${esc(L('只看可拜访','Visitable only'))}</span></label>
   <div class="filter-actions"><button type="button" id="fclear" class="filter-button">${esc(L('清空筛选','Clear filters'))}</button></div>
  </div>
  <details id="fadvanced" class="advanced-filters"${advancedCount?' open':''}><summary>${esc(L('更多筛选','More filters'))} <span id="fadvancedcount" class="filter-count">${advancedCount?esc(L(`（${advancedCount}）`,`(${advancedCount})`)):''}</span></summary><div class="advanced-grid">
   <label><span>${esc(L('天赋品质','Quality'))}</span><select id="fquality">${opts(qualities,'品质',L('全部品质','All qualities'))}</select></label>
   <label><span>${esc(L('天赋分类','Category'))}</span><select id="fcategory">${opts(categories,'分类',L('全部分类','All categories'))}</select></label>
   <label><span>${esc(L('天赋境界','Realm'))}</span><select id="frealm">${opts(realms,'境界',L('全部境界','All realms'))}</select></label>
   <label><span>${esc(L('解锁状态','Unlock state'))}</span><select id="funlocked"><option value="">${esc(L('全部解锁状态','All unlock states'))}</option><option value="1">${esc(L('已解锁','Unlocked'))}</option><option value="0">${esc(L('未解锁','Locked'))}</option></select></label>
   <label><span>${esc(L('同道状态','Ally state'))}</span><select id="fdao"><option value="">${esc(L('全部同道状态','All ally states'))}</option><option value="1">${esc(L('已同道','Ally'))}</option><option value="0">${esc(L('未同道','Not ally'))}</option></select></label>
   <label><span>${esc(L('区域','Region'))}</span><select id="fregion">${opts(regions,'区域',L('全部区域','All regions'))}</select></label>
   <label><span>${esc(L('具体位置','Location'))}</span><select id="flocation"></select></label>
  </div></details>
  <div id="tresult" class="result-info"></div><div id="tlist"></div>`;
 function updateLocations(){
  const locations=uniq(m.rows.filter(r=>isLive(r)&&(!filters.region||regionOf(r)===filters.region)).map(locOf));
  if(filters.location&&!locations.includes(filters.location))filters.location='';
  $('flocation').innerHTML=opts(locations,'具体位置',L('全部位置','All locations'));$('flocation').value=filters.location||'';
 }
 function updateAdvancedCount(){const count=advancedKeys.filter(key=>filters[key]!==''&&filters[key]!=null).length;$('fadvancedcount').textContent=count?L(`（${count}）`,`(${count})`):''}
 function saveAndRender(){store.set(KEY,filters);updateAdvancedCount();renderTalentList()}
 $('fregion').value=filters.region||'';
 updateLocations();
 for(const key of ['category','quality','realm','unlocked','dao']){
  const node=$('f'+key);node.value=filters[key]??'';
  node.addEventListener('change',()=>{filters[key]=node.value;saveAndRender()})
 }
 for(const key of ['q','npc']){
  const node=$('f'+key);node.value=filters[key]??'';
  node.addEventListener('input',()=>{
   filters[key]=node.value;
   clearTimeout(debounceTimer);debounceTimer=setTimeout(()=>{store.set(KEY,filters);if($('tlist'))renderTalentList()},120);
  });
 }
 $('fvisitable').addEventListener('change',()=>{filters.visitable=$('fvisitable').checked?1:0;saveAndRender()});
 $('fregion').addEventListener('change',()=>{filters.region=$('fregion').value;updateLocations();saveAndRender()});
 $('flocation').addEventListener('change',()=>{filters.location=$('flocation').value;saveAndRender()});
 $('fclear').addEventListener('click',()=>{filters=Object.assign({},DEFAULTS);store.set(KEY,filters);openManual.clear();npcOpenManual.clear();limitMap.clear();initTalent()});
 $('teffchips').addEventListener('click',e=>{
  const btn=e.target&&e.target.closest?e.target.closest('[data-eff]'):null;if(!btn)return;
  const term=btn.dataset.eff||'';
  filters.q=filters.q.trim()===term?'':term;$('fq').value=filters.q;saveAndRender();
 });
 const listEl=$('tlist');
 listEl.addEventListener('toggle',onDetailsToggle,true);
 listEl.addEventListener('click',e=>{
  const btn=e.target&&e.target.closest?e.target.closest('[data-more]'):null;if(!btn)return;
  const tid=btn.dataset.more,card=currentCards.get(tid);if(!card)return;
  limitMap.set(tid,Infinity);
  const box=btn.closest('.talent-detail');if(box){box.innerHTML=talentBodyHtml(card,m);box.dataset.loaded='1'}
 });
 renderTalentList();
}
function statsVal(m,key){
 const st=m.stats||{},n=st[key];
 if(n)return n;
 if(key==='absent')return Math.max(0,(m.rows||[]).length-(st.present||0)-(st.gone||0));
 return 0;
}

function talentNonTextMatch(t){
 if(filters.category!==''&&catValue(t)!==filters.category)return false;
 if(filters.quality==='__unknown__'&&t.quality!=null)return false;
 if(filters.quality&&filters.quality!=='__unknown__'&&String(t.quality??'')!==filters.quality)return false;
 if(filters.realm!==''&&String(t.realm_id??0)!==filters.realm)return false;
 return true;
}
function talentMatches(t,q){
 if(!talentNonTextMatch(t))return false;
 if(q&&!talentText(t).includes(q))return false;
 return true;
}
function npcHighlight(row,npcQ){
 if(filters.dao!==''&&String(row.dao?1:0)!==filters.dao)return false;
 if(filters.region&&regionOf(row)!==filters.region)return false;
 if(filters.location&&locOf(row)!==filters.location)return false;
 if(npcQ&&![row.who,row.title].map(v=>String(v||'').toLowerCase()).join('\n').includes(npcQ))return false;
 return true;
}
function poolHas(s,focusTid){const set=poolSets.get(String(s.pool_group||0));return set?set.has(String(focusTid)):false}
function ownedTid(s){const v=s.talent_id;return v!==null&&v!==undefined&&String(v)!==''&&String(v)!=='0'?String(v):''}
function slotHighlight(s,talentMap,q,focusTid){
 if(filters.unlocked!==''&&String(s.unlocked?1:0)!==filters.unlocked)return false;
 if(focusTid!==null&&focusTid!==undefined){
  if(ownedTid(s)===String(focusTid))return true;
  if(!ownedTid(s)&&poolHas(s,focusTid))return true;
  return false;
 }
 const t=talentMap.get(String(s.talent_id));
 if(!t)return filters.unlocked===''&&!q;
 return talentMatches(t,q);
}
function conditionHtml(s,m){
 const reqRealm=s.required_realm?(m.realms||{})[String(s.required_realm)]:'';
 const req=s.required_realm?`<div class="condition"><span>${esc(L('槽位要求','Required realm'))}：</span>${reqRealm?rawSpan(esc(reqRealm)):esc(L('未识别境界','Unknown realm'))}</div>`:'';
 const cond=(s.conditions||[]).length?`<div class="condition"><span>${esc(L('解锁条件','Unlock conditions'))}：</span>${rawSpan(s.conditions.map(esc).join('；'))}</div>`:'';
 return req+cond;
}
function slotHtml(s,t,m,q,hl){
 const lock=`<span class="lock ${s.unlocked?'on':''}">${s.unlocked?esc(L('已解锁','Unlocked')):esc(L('未解锁','Locked'))}</span>`;
 if(!t||t.id===undefined){
  const tidNum=Number(s.talent_id)||0;
  const label=tidNum?L('未识别天赋','Unidentified talent'):(Number(s.pool_group)?L('随机池槽位（尚未生成）','Random pool slot (unrolled)'):L('随机天赋（尚未生成）','Random talent (unrolled)'));
  return `<div class="slot${hl?'':' talent-slot-dim'}"><div class="slot-head"><span class="muted">${esc(L('槽位','Slot'))} ${esc(s.slot_id??'?')}</span><span class="talent-name muted">${esc(label)}</span>${lock}</div>${conditionHtml(s,m)}</div>`;
 }
 const realName=t.name&&t.name!=='未识别天赋'?t.name:'';
 const nameHtml=realName?`<span class="talent-name ${qClass(t.quality,'q')}" data-loc="raw">${hi(realName,q)}</span>`:`<span class="talent-name ${qClass(t.quality,'q')}">${esc(L('未识别天赋','Unidentified talent'))}</span>`;
 const effect=t.effect?`<div class="effect" data-loc="raw">${hi(t.effect,q)}</div>`:'';
 const extras=[];
 if(t.hover)extras.push(`<div class="talent-extra"><span>${esc(L('悬停说明','Hover'))}：</span><span data-loc="raw">${hi(t.hover,q)}</span></div>`);
 if(t.trigger)extras.push(`<div class="talent-extra"><span>${esc(L('触发说明','Trigger'))}：</span><span data-loc="raw">${hi(t.trigger,q)}</span></div>`);
 const emptyNote=!t.effect&&!t.hover&&!t.trigger?`<div class="effect">${esc(L('暂无效果说明','No effect description'))}</div>`:'';
 return `<div class="slot${hl?'':' talent-slot-dim'}"><div class="slot-head"><span class="muted">${esc(L('槽位','Slot'))} ${esc(s.slot_id??'?')}</span>${nameHtml}${talentBadges(t,m)}${lock}</div>${effect}${conditionHtml(s,m)}${extras.join('')}${emptyNote}</div>`;
}
function npcSlotsHtml(row,m,talentMap,q,npcQ,focusTid){
 const slots=(row.slots||[]).map(s=>slotHtml(s,talentMap.get(String(s.talent_id)),m,q,slotHighlight(s,talentMap,q,focusTid))).join('');
 return slots||`<div class="condition">${esc(L('暂无槽位数据','No slot data'))}</div>`;
}
function npcCard(h,m,talentMap,q,npcQ,focusTid,poolOnly){
 const row=h.row,key=focusTid+':'+row.uid;
 const open=npcOpenManual.get(key)===true;
 const cls=row.gone?' talent-gone-card':(isLive(row)?'':' talent-absent-card');
 const hl=npcHighlight(row,npcQ),st=statusOf(row);
 const dao=row.dao?`<span class="badge dao">${esc(L('已同道','Ally'))}</span>`:'';
 const candBadge=poolOnly?`<span class="badge">${esc(L('随机池候选','Pool candidate'))}</span>`:'';
 const whoRaw=row.who&&row.who!=='未识别角色';
 const whoHtml=whoRaw?`<span class="who" data-loc="raw">${hi(row.who,npcQ)}</span>`:`<span class="who">${esc(L('未识别角色','Unknown NPC'))}</span>`;
 const titleHtml=row.title&&row.title!==row.who?`<span class="muted" data-loc="raw">${esc(row.title)}</span>`:'';
 return `<details class="npc${cls}${hl?'':' talent-npc-dim'}" data-uid="${esc(String(row.uid))}" data-fkey="${esc(key)}" data-open="${open?1:0}"${open?' open':''}><summary>${whoHtml}${titleHtml}${dao}${candBadge}<span class="talent-status ${st.cls}">${esc(st.label)}</span>${placeHtml(row)}<span class="talent-count">${esc(L((row.slots||[]).length+' 槽位',(row.slots||[]).length+' slots'))}</span></summary><div class="slots"${open?' data-loaded="1"':''}>${open?npcSlotsHtml(row,m,talentMap,q,npcQ,focusTid):''}</div></details>`;
}
function talentBodyHtml(card,m){
 const t=card.t,tid=String(t.id),talentsMap=getMap();
 const allHolders=card.holders;
 const visible=filters.visitable?allHolders.filter(h=>isLive(h.row)):allHolders;
 const q=filters.q.trim().toLowerCase(),npcQ=filters.npc.trim().toLowerCase();
 const ordered=visible.slice().sort((a,b)=>{
  const ao=a.owned>0?0:1,bo=b.owned>0?0:1;if(ao!==bo)return ao-bo;
  const an=npcHighlight(a.row,npcQ)?0:1,bn=npcHighlight(b.row,npcQ)?0:1;if(an!==bn)return an-bn;
  const al=isLive(a.row)?0:1,bl=isLive(b.row)?0:1;if(al!==bl)return al-bl;
  return String(a.row.who||'').localeCompare(String(b.row.who||''),'zh-CN');
 });
 const ownedTotal=allHolders.filter(h=>h.owned>0).length,liveOwned=allHolders.filter(h=>h.owned>0&&isLive(h.row)).length;
 const candOnly=allHolders.filter(h=>h.owned===0&&h.cand>0).length;
 let note;
 if(ownedTotal){
  note=L(`确定持有 ${ownedTotal} 位（在世可拜访 ${liveOwned} 位）`,`Holders: ${ownedTotal} (active ${liveOwned})`);
  if(candOnly)note+=L(` · 另有 ${candOnly} 位可能从随机池获得（候选）`,` · ${candOnly} more pool candidates`);
 }else if(candOnly){
  note=L(`暂无确定持有者 · ${candOnly} 位 NPC 的随机池可能获得（候选，尚未生成）`,`No confirmed holder · ${candOnly} random pool candidates (unrolled)`);
 }else note=L('暂无 NPC 拥有此天赋','No NPC has this talent');
 const limit=limitMap.get(tid)||NPC_PAGE,shown=ordered.slice(0,limit);
 const cardsHtml=shown.map(h=>npcCard(h,m,talentsMap,q,npcQ,tid,h.owned===0)).join('');
 const more=ordered.length>limit?`<button type="button" class="filter-button talent-more" data-more="${esc(tid)}">${esc(L(`显示其余 ${ordered.length-limit} 位 NPC`,`Show remaining ${ordered.length-limit} NPCs`))}</button>`:'';
 const empty=ordered.length?'':`<div class="empty">${esc(allHolders.length?L('没有符合「只看可拜访」的持有 NPC','No visitable holders match'):L('暂无 NPC 拥有此天赋','No NPC has this talent'))}</div>`;
 return `<div class="talent-holder-note">${esc(note)}</div><div class="npc-holders">${cardsHtml}</div>${empty}${more}`;
}
let mapForLazy=new Map();
function getMap(){return mapForLazy}
function onDetailsToggle(e){
 const d=e.target;
 if(!d||!d.classList||d.tagName!=='DETAILS')return;
 const m=DATA.modules.talent;if(!m)return;
 if(d.classList.contains('talent-card')){
  const tid=d.dataset.id,wasOpen=d.dataset.open==='1';
  if(d.open===wasOpen)return;
  d.dataset.open=d.open?'1':'0';openManual.set(String(tid),d.open);
  const card=currentCards.get(String(tid)),box=d.querySelector('.talent-detail');
  if(d.open&&card&&box&&box.dataset.loaded!=='1'){box.innerHTML=talentBodyHtml(card,m);box.dataset.loaded='1'}
 }else if(d.classList.contains('npc')){
  const wasOpen=d.dataset.open==='1';
  if(d.open===wasOpen)return;
  d.dataset.open=d.open?'1':'0';npcOpenManual.set(d.dataset.fkey||d.dataset.uid,d.open);
  if(d.open){
   const box=d.querySelector('.slots');
   const row=rowByUid.get(String(d.dataset.uid));
   if(row&&box&&box.dataset.loaded!=='1'){
    const cardTid=d.closest('.talent-card')?.dataset.id||'';
    box.innerHTML=npcSlotsHtml(row,m,mapForLazy,filters.q.trim().toLowerCase(),filters.npc.trim().toLowerCase(),cardTid||null);
    box.dataset.loaded='1';
   }
  }
 }
}
function effectChipsHtml(talents,q){
 const catNames=uniq(talents.map(t=>t.category_name).filter(Boolean));
 const terms=[...new Set([...catNames,...EFFECT_CANDIDATES])];
 const base=talents.filter(talentNonTextMatch);
 const active=q.trim().toLowerCase();
 return terms.map(term=>{
  const lower=term.toLowerCase(),count=base.filter(t=>talentText(t).includes(lower)).length;
  if(!count)return '';
  return `<button type="button" class="chip${active===lower?' on':''}" data-eff="${esc(term)}"><span data-loc="raw">${esc(term)}</span><i>${count}</i></button>`;
 }).join('');
}
function renderTalentList(){
 const m=DATA.modules.talent;if(!m||!$('tlist'))return;
 ensureCache(m);
 mapForLazy=new Map(talentMap);
 rowByUid=new Map(m.rows.map(r=>[String(r.uid),r]));
 const q=filters.q.trim().toLowerCase(),npcQ=filters.npc.trim().toLowerCase(),hasQuery=!!(q||npcQ);
 const cards=(m.talents||[]).map(t=>{
  const holdersMap=holdersCache.get(String(t.id));
  const holders=holdersMap?Array.from(holdersMap.values()):[];
  const npcHit=!npcQ||holders.some(h=>npcHighlight(h.row,npcQ));
  const match=talentMatches(t,q)&&npcHit;
  const ownedCount=holders.filter(h=>h.owned>0).length;
  return {t,match,holders,ownedCount};
 });
 cards.sort((a,b)=>(b.match-a.match)||(b.ownedCount-a.ownedCount)||((b.t.quality??-1)-(a.t.quality??-1))||String(a.t.name).localeCompare(String(b.t.name),'zh-CN'));
 currentCards=new Map(cards.map(c=>[String(c.t.id),c]));
 let budget=AUTO_OPEN_MAX,matchedTalents=0,npcSet=new Set();
 for(const c of cards){
  if(c.match){
   matchedTalents++;
   for(const h of c.holders)if(h.owned>0&&(!npcQ||npcHighlight(h.row,npcQ)))npcSet.add(String(h.row.uid));
  }
  const key=String(c.t.id);
  const open=openManual.has(key)?openManual.get(key):(hasQuery&&c.match&&budget-->0);
  c.open=open;
 }
 const html=cards.map(c=>{
  const t=c.t,name=t.name&&t.name!=='未识别天赋'?t.name:'';
  const nameHtml=name?`<span class="talent-name ${qClass(t.quality,'q')}" data-loc="raw">${hi(name,q)}</span>`:`<span class="talent-name ${qClass(t.quality,'q')}">${esc(L('未识别天赋','Unidentified talent'))}</span>`;
  const cnt=c.ownedCount?`<span class="talent-holder-count">${esc(L(c.ownedCount+' 位 NPC',c.ownedCount+' NPCs'))}</span>`:`<span class="talent-holder-count">${esc(L('候选/暂无持有者','No confirmed holder'))}</span>`;
  const prev=t.preview_only?`<span class="badge">${esc(L('未实装预览','Preview only'))}</span>`:'';
  return `<details class="talent-card${c.match?'':' talent-dim'}" data-id="${esc(String(t.id))}" data-open="${c.open?1:0}"${c.open?' open':''}><summary>${nameHtml}${prev}${talentBadges(t,m)}${cnt}</summary><div class="talent-detail"${c.open?' data-loaded="1"':''}>${c.open?talentBodyHtml(c,m):''}</div></details>`;
 }).join('');
 $('tresult').textContent=L(
  `命中 ${matchedTalents} / ${m.talents.length} 个天赋${npcQ?`、关联 ${npcSet.size} 位确定持有者`:''}。点天赋看持有 NPC 与位置，点 NPC 看全部槽位。`,
  `${matchedTalents} / ${m.talents.length} talents matched${npcQ?`, ${npcSet.size} confirmed NPCs`:''}. Click a talent for NPC locations, click an NPC for slots.`
 );
 $('tlist').innerHTML=html||`<div class="empty">${esc(L('没有天赋数据','No talent data'))}</div>`;
 $('teffchips').innerHTML=effectChipsHtml(m.talents||[],filters.q);
}
if(typeof registerSearch==='function')registerSearch('talent',module=>uniq((module.talents||[]).map(t=>t&&t.name).filter(n=>n&&n!=='未识别天赋'&&!/^？+$/.test(n))));
window.PROGRESS_GOTO_talent=function(name){
 filters=Object.assign({},DEFAULTS,{q:name||'',visitable:0});
 store.set(KEY,filters);openManual.clear();npcOpenManual.clear();
 const m=DATA.modules.talent||{};
 const target=(m.talents||[]).find(t=>t.name===name);
 if(target)openManual.set(String(target.id),true);
 initTalent();
 const card=target?[...document.querySelectorAll('#talent .talent-card')].find(n=>n.dataset.id===String(target.id)):null;
 return progressUI.reveal(card,$('fq'));
};
window.PROGRESS_VIEWS=window.PROGRESS_VIEWS||{};
window.PROGRESS_VIEWS['talent']=initTalent;
})();
