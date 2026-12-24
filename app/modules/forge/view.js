/* 炼器：洗练保底优先（首屏回答「还剩多少次保底」）+ 法宝洗练与器胚灵蕴库存。 */
(function(){
const FORGE_ELEM_COLORS=['var(--ink)','var(--gold-soft)','var(--ok)','var(--ink)','var(--danger-strong)','var(--gold)'];
const FORGE_FILTER_KEY='worldapart.forge.filters.v1';
const L=(zh,en)=>window.XY_LANG==='en'?en:zh;
const rawTag=s=>s?'<span data-loc="raw">'+esc(s)+'</span>':'';
function initForge(){
 const m=DATA.modules&&DATA.modules.forge;if(!m)return;const host=$('forge'),st=m.rows||{};
 const rawElem=id=>(m.elements||{})[String(id)]||'';
 const rawRealm=id=>(m.realms||{})[String(id)]||'';
 const elemRaw=id=>rawTag(rawElem(id))||esc(L('未识别元素','Unknown element'));
 const elemPlain=id=>rawElem(id)||L('未识别元素','Unknown element');
 const slotName=id=>(m.slots||{})[String(id)]||'';
 const realmName=id=>rawRealm(id)||L('未识别境界','Unknown realm');
 const attrName=id=>(m.attributes||{})[String(id)]||L('未识别属性','Unknown attribute');
 const qLabel=q=>{const v=typeof qName==='function'?qName(q):'';return v||''};
 const qSpan=(q,fb)=>'<span>'+esc(qLabel(q)||fb||'')+'</span>';
 const tierRow=id=>(m.score_tiers||[]).find(x=>Number(x.id)===Number(id));
 const tierLabel=id=>{const r=tierRow(id);return (r&&r.name)||(Number(id)?L('未识别品阶','Unknown tier'):'')};
 const ratio=(a,b)=>b>0?Math.max(0,Math.min(100,Math.round(a*100/b))):0;
 function grid(p){
  const n=Number(p.board)||5,blocked=new Set((p.blocked||[]).map(c=>c[0]+','+c[1])),bonus={};
  (p.bonus||[]).forEach(c=>bonus[c[0]+','+c[1]]=c[2]);
  let cells='';
  for(let y=0;y<n;y++)for(let x=0;x<n;x++){
   const key=x+','+y;let cls='fcell',style='';
   if(blocked.has(key))cls+=' block';
   else if(bonus[key])style='background:'+(FORGE_ELEM_COLORS[bonus[key]]||'var(--info-border)')+';opacity:.55';
   cells+='<i class="'+cls+'" style="'+style+'"></i>';
  }
  return '<div class="fgrid" style="grid-template-columns:repeat('+n+',20px)">'+cells+'</div>';
 }
 const pityList=st.pity||[];
 const notReady=pityList.filter(p=>!p.next);
 const nearest=notReady.length?notReady.reduce((a,b)=>Number(a.left)<Number(b.left)?a:b):null;
 const readyCount=pityList.filter(p=>p.next).length;
 const pityText=p=>p.next?L('下一次必出','Next wash'):L('再洗 '+p.left+' 次','In '+p.left+' washes');
 const pityCardVal=readyCount?L(readyCount+' 档下次必出',readyCount+' tiers ready'):(nearest?pityText(nearest):L('暂无','N/A'));
  const pityCardSub=nearest?L('最快：','Soonest: ')+rawTag(nearest.realm_name)+(qLabel(nearest.quality)||nearest.quality_name?'<span> · </span>'+qSpan(nearest.quality,nearest.quality_name):''):(pityList.length?L('全部档位已达触发线','All tiers ready'):L('暂无保底配置','No pity config'));
 const expText=st.is_max_level?L('已满级','Max level'):((st.exp||0)+' / '+(st.exp_need||'—'));
 const expSub=st.is_max_level?L('已达配置最高等级','Highest configured level'):(st.exp_need&&st.exp>=st.exp_need?L('已达升级线','Ready to level up'):L('继续炼制积累','Keep refining'));
 const lvSub=(st.level_title?rawTag(st.level_title):'')+(st.true_fire?L(' · 基础真火 ',' · True fire ')+st.true_fire:'');
 const cards=[
  [L('洗练保底','Wash pity'),pityCardVal,'',pityCardSub],
  [L('炼器等级','Refining level'),'Lv'+(st.level||0),'',lvSub],
  [L('经验','EXP'),expText,'',esc(expSub)],
  [L('天赋点','Talent points'),st.talent_points||0,'',esc(L('已解锁 ','Unlocked ')+(st.unlocked||[]).length+L(' · 已领悟 ',' · Learned ')+(st.learned||[]).length)],
  [L('最高器契','Best pact score'),st.best_score||0,'',st.best_tier_name?rawTag(st.best_tier_name):esc(L('未定阶','Unranked'))],
  [L('器胚库存','Embryo stock'),st.embryo_total||0,L('件','pcs'),esc((st.embryos||[]).length+L(' 种',' types'))],
 ].map(([k,v,u,s])=>'<div class="card"><div class="k">'+esc(k)+'</div><div class="v">'+esc(v)+(u?'<span> '+esc(u)+'</span>':'')+'</div>'+(s?'<div class="s">'+s+'</div>':'')+'</div>').join('');
 function fzone(id,title,sub,body,open){
  return '<details class="fzone" id="'+id+'"'+(open?' open':'')+'><summary class="fzone-head">'+esc(title)+'<span>'+esc(sub)+'</span></summary><div class="fzone-body">'+body+'</div></details>';
 }
 const embryoLack=e=>!e.can_reach||(e.need||[]).some(r=>r.gap>0);
 const embryosSorted=(st.embryos||[]).slice().sort((a,b)=>(embryoLack(b)?1:0)-(embryoLack(a)?1:0)||Number(b.realm)-Number(a.realm)||Number(a.slot)-Number(b.slot)||Number(a.id)-Number(b.id));
 const embryoRows=embryosSorted.map(e=>{
  const need=(e.need||[]).map(r=>elemRaw(r.e)+' '+r.need+'/'+r.have+(r.gap?' <span class="fgap">'+L('缺 ','-')+r.gap+'</span>':'')).join(' · ')||esc(L('无指定','None'));
  const wash=(e.effects||[]).map(x=>elemRaw(x.e)+' '+x.energy+' · '+(x.mat_name?rawTag(x.mat_name):esc(L('未识别物品','Unknown item')))+'×'+x.count).join('；')||esc(L('无','None'));
  const reachBadge=e.can_reach?'<span class="badge fok-badge">'+L('灵蕴可达','Spirit OK')+'</span>':'<span class="badge fmiss">'+L('灵蕴不足','Spirit low')+'</span>';
  const hasCountGap=(e.need||[]).some(r=>r.gap>0);
  return '<tr class="row'+(!e.can_reach?' fmiss-row':'')+'"><td><div class="who">'+rawTag(e.name)+(hasCountGap?'<span class="badge fmiss">'+L('件数缺口','Qty short')+'</span>':'')+'</div><div class="bed" data-loc="raw">'+esc(e.realm_name||'')+' · '+esc(e.slot_name||'')+' · '+e.board+'×'+e.board+'</div></td>'+
   '<td style="width:52px">×'+e.count+'</td><td>'+need+'</td><td>'+e.reach_spirit+' / '+e.rec_total+' '+reachBadge+'</td><td class="muted">'+wash+'</td></tr>';
 }).join('');
 const pityQs=uniq(pityList.map(p=>Number(p.quality)));
 const pityByKey={};pityList.forEach(p=>{pityByKey[p.realm+'|'+p.quality]=p});
 const pityRealmIds=[];pityList.forEach(p=>{if(!pityRealmIds.includes(Number(p.realm)))pityRealmIds.push(Number(p.realm))});
 pityRealmIds.sort((a,b)=>a-b);
 const pityTrs=pityRealmIds.map(rid=>{
  const cells=pityQs.map(qid=>{
   const p=pityByKey[rid+'|'+qid];
   if(!p)return '<td class="muted">—</td>';
   return '<td><div class="fpity-cell"><b class="fpity-v2'+(p.next?' fready':'')+'">'+esc(pityText(p))+'</b><span class="fpity-cnt">'+p.count+' / '+p.total+'</span></div></td>';
  }).join('');
  const sample=pityList.find(p=>Number(p.realm)===rid)||{};
  return '<tr class="row"><td class="fpity-rname">'+rawTag(sample.realm_name||realmName(rid))+'</td>'+cells+'</tr>';
 }).join('');
 function itemQualityFallback(qid){const row=pityList.find(p=>Number(p.quality)===Number(qid));return (row&&row.quality_name)||''}
 const pityTable='<table class="fptable"><thead><tr><th>'+L('境界','Realm')+'</th>'+pityQs.map(qid=>'<th>'+esc(qLabel(qid)||itemQualityFallback(qid))+'</th>').join('')+'</tr></thead><tbody>'+pityTrs+'</tbody></table>';
 const pityBody=(pityList.length?
  pityTable+
  '<div class="fpity-note">'+esc(L('按法宝境界共享计数（非单件法宝或法宝品阶分开），品质名与游戏 ITEM_QUALITY_DICT 同源。','Counters are shared per artifact realm; quality names follow ITEM_QUALITY_DICT.'))+
  (st.has_wash_counter?'':esc(L(' 当前存档无洗练保底计数记录，按 0 次累积展示。',' No wash counter records in save; showing counters from 0.')))+'</div>'
  :'<div class="empty">'+L('暂无洗练保底数据','No wash pity data')+'</div>');
 const elemCards=(st.elements||[]).map(e=>'<div class="card"><div class="k">'+elemRaw(e.element)+L('行材料',' materials')+'</div><div class="v">'+e.count+'<span> '+L('件','pcs')+'</span></div><div class="s">'+L('灵性 ','Spirit ')+e.spirit+'</div></div>').join('')||'<div class="card"><div class="k">'+L('材料','Materials')+'</div><div class="v">0</div></div>';
  const materialRowsHtml=(st.materials||[]).map(r=>'<tr class="row"><td><div class="who '+qClass(r.quality,'fq')+'" style="color:var(--tier-fg)">'+rawTag(r.name)+'</div><div class="bed">'+(qLabel(r.quality)?qSpan(r.quality)+'<span> · </span>':'')+elemRaw(r.element)+'<span> · </span>'+rawTag(rawRealm(r.realm))+(rawRealm(r.realm)?'':esc(realmName(r.realm)))+'</div></td>'+
  '<td style="width:56px">×'+r.count+'</td><td style="width:60px">'+r.spirit+'</td><td class="muted">'+L('灵性合计 ','Total spirit ')+(r.count*r.spirit)+'</td></tr>').join('');
 const artRows=(st.artifacts||[]).map(a=>{
  const affixes=(a.affixes||[]).map(x=>{
   const cls='fchip '+qClass(x.quality,'fq'),style=' style="color:var(--tier-fg)"',title=qLabel(x.quality)?' title="'+esc(qLabel(x.quality))+'"':'';
   const body=x.raw?'<span data-loc="raw">'+esc(x.text)+'</span>':esc(x.text);
   return '<span class="'+cls+'"'+style+title+'>'+body+(x.pending?'<span class="fpending"> · '+L('待替换','to replace')+'</span>':'')+'</span>';
  }).join('')||'<span class="muted">'+L('无词条','No affixes')+'</span>';
  const attrs=(a.attrs||[]).map(pair=>(pair[0]==='未识别属性'?esc(pair[0]):rawTag(pair[0]))+' +'+pair[1]).join(' · ')||'—';
  const wash=(a.wash||[]).map(w=>elemRaw(w.e)+' '+rawTag(w.material)+'×'+w.count).join('；')||'—';
   const pityRowsHtml=(a.pity||[]).map(p=>'<div class="fline">'+qSpan(p.quality,p.quality_name)+'<span>'+esc(L('：',': '))+'</span><b class="'+(p.next?'fready':'')+'">'+esc(pityText(p))+'</b> <span class="muted">'+esc(L('（已累积 ','(count '))+p.count+' / '+p.total+esc(L('）',')'))+'</span></div>').join('')||'<div class="fline muted">'+L('当前境界无保底配置','No pity for this realm')+'</div>';
   const pityMini=(a.pity||[]).map(p=>'<span class="fpity-mini'+(p.next?' fready':'')+'">'+qSpan(p.quality,p.quality_name)+'<span>·</span><span>'+esc(p.next?L('下次必出','ready'):L('再洗 '+p.left,'in '+p.left))+'</span></span>').join('');
  return '<details class="fart"><summary><span class="fname">'+rawTag(a.name)+'</span>'+
   (a.equipped?'<span class="badge dao">'+L('已装备','Equipped')+'</span>':'')+
   (a.slot_name?'<span class="badge">'+esc(a.slot_name)+'</span>':'')+
   '<span class="badge">'+(rawRealm(a.realm)?rawTag(rawRealm(a.realm)):esc(a.realm_name))+'</span>'+
   '<span class="badge">'+(a.crafted?(a.tier_name?rawTag(a.tier_name):L('未定阶','Unranked')):L('非炼器所得','Not self-crafted'))+'</span>'+
   '<span class="fstat">'+L('器契 ','Score ')+a.score+'</span>'+pityMini+'</summary>'+
   '<div class="fbody"><div class="fline"><b>'+L('基础属性','Base attributes')+'</b>'+attrs+'</div>'+
   '<div class="fline"><b>'+L('灵纹词条','Affixes')+'</b><span class="fchips">'+affixes+'</span></div>'+
   '<div class="fline"><b>'+L('洗练材料','Wash materials')+'</b>'+wash+'</div>'+
   '<div class="fline"><b>'+L('洗练保底','Wash pity')+'</b></div>'+pityRowsHtml+
   '</div></details>';
 }).join('')||'<div class="empty">'+L('还没有法宝数据','No artifact data')+'</div>';
 const realms=uniq((m.catalog||[]).map(p=>String(p.realm)));
 const slots=uniq((m.catalog||[]).map(p=>String(p.slot)));
 const savedFilter=store.get(FORGE_FILTER_KEY,{});
 let state=Object.assign({q:'',realm:'',slot:''},savedFilter&&typeof savedFilter==='object'?savedFilter:{});
 if(typeof state.q!=='string')state.q='';
 function protoCard(p){
   const needHtml=(p.need||[]).map(r=>elemRaw(r.e)+'<span> '+r.v+'</span>').join('<span> · </span>')||'<span>'+esc(L('无指定','None'))+'</span>';
   const recHtml=(p.rec||[]).map(r=>elemRaw(r.e)+'<span> '+r.v+'</span>').join('<span> · </span>')||'<span>—</span>';
   const washSlots=(p.effects||[]).map(x=>'<span class="fchip">'+(rawElem(x.e)?rawTag(rawElem(x.e)):esc(elemPlain(x.e)))+'<span> '+x.energy+' · </span>'+(x.mat_name?rawTag(x.mat_name):esc(L('未识别物品','Unknown item')))+'<span>×'+x.count+'</span></span>').join('')||'<span class="muted">'+L('无词条槽','No affix slots')+'</span>';
   const tr=id=>{const r=tierRow(id);return r&&r.name?rawTag(r.name):esc(L('未识别品阶','Unknown tier'))};
   const tierHtml=(p.tiers||[]).map(t=>'<div class="fline"><b>'+tr(t.t)+'</b><span>'+esc(L('门槛 ','Min '))+t.min+' · </span>'+((t.attrs||[]).map(pair=>rawTag(attrName(pair[0]))+'<span> +'+pair[1]+'</span>').join('<span> / </span>')||'—')+'</div>').join('');
   const tiers=(p.tiers||[]).map(t=>tierLabel(t.t)+' '+t.min).join(' / ');
   return '<details class="fproto"><summary><span class="fname">'+rawTag(p.name)+'</span>'+
    '<span class="badge">'+(rawRealm(p.realm)?rawTag(rawRealm(p.realm)):esc(realmName(p.realm)))+'</span>'+
    (slotName(p.slot)?'<span class="badge">'+esc(slotName(p.slot))+'</span>':'')+
    '<span class="badge">'+p.board+'×'+p.board+'</span>'+
    '<span class="badge"><span>'+esc(L('需 ','Req '))+'</span>'+needHtml+'</span>'+
    '<span class="ftiers">'+esc(tiers)+'</span></summary>'+
    '<div class="fbody"><div class="fcols">'+
    '<div class="fcol"><div class="fcol-t">'+L('棋盘（虚线＝封炉格，带色格＝聚灵格）','Board (dashed = blocked, colored = bonus)')+'</div>'+grid(p)+'</div>'+
    '<div class="fcol"><div class="fcol-t">'+L('炼制要求','Requirements')+'</div><div class="fline"><span>'+esc(L('五行需求 ','Element req '))+'</span><b>'+needHtml+'</b></div>'+
    '<div class="fline"><span>'+esc(L('推荐灵蕴 ','Rec spirit '))+'</span>'+recHtml+'<span>'+esc(L('（合计 ',' (total '))+p.rec_total+esc(L('）',')'))+'</span></div><div class="fline"><span>'+esc(L('真火消耗 ','True fire '))+'</span>'+p.energy+'</div></div>'+
   '<div class="fcol"><div class="fcol-t">'+L('词条槽 · 洗练材料','Affix slots · wash materials')+'</div><div class="fchips">'+washSlots+'</div></div>'+
   '<div class="fcol"><div class="fcol-t">'+L('品阶门槛','Score tier thresholds')+'</div>'+tierHtml+'</div>'+
   '</div></div></details>';
 }
 function groupCatalog(list){
  const byRealm={};
  list.forEach(p=>{(byRealm[String(p.realm)]=byRealm[String(p.realm)]||[]).push(p)});
  const activeFilter=state.realm!==''||state.slot!==''||state.q.trim()!=='';
  return Object.keys(byRealm).sort((a,b)=>Number(b)-Number(a)).map(r=>{
   const items=byRealm[r];
   const bySlot={};
   items.forEach(p=>{(bySlot[String(p.slot)]=bySlot[String(p.slot)]||[]).push(p)});
   const slotHtml=Object.keys(bySlot).sort((a,b)=>Number(a)-Number(b)).map(s=>{
    const protos=bySlot[s];
    return '<div class="fgrp-slot"><div class="fgrp-slot-h">'+esc(slotName(s))+'<i>'+protos.length+'</i></div>'+protos.map(protoCard).join('')+'</div>';
   }).join('');
   return '<details class="fgrp"'+(activeFilter?' open':'')+'><summary>'+esc(realmName(r))+'<span class="fgrp-n">'+items.length+L(' 件',' items')+'</span></summary><div class="fgrp-body">'+slotHtml+'</div></details>';
  }).join('');
 }
 function renderList(){
  const q=state.q.trim().toLowerCase();
  const list=(m.catalog||[]).filter(p=>{
   if(state.realm!==''&&String(p.realm)!==state.realm)return false;
   if(state.slot!==''&&String(p.slot)!==state.slot)return false;
   if(!q)return true;
   if(String(p.name||'').toLowerCase().includes(q))return true;
   if((p.tiers||[]).some(t=>String(t.out_name||'').toLowerCase().includes(q)||(t.attrs||[]).some(pair=>attrName(pair[0]).toLowerCase().includes(q))))return true;
   return (p.effects||[]).some(x=>String(x.mat_name||'').toLowerCase().includes(q)||elemPlain(x.e).toLowerCase().includes(q));
  });
  $('fgcount').textContent=L('筛选结果：','Results: ')+list.length+' / '+(m.catalog||[]).length+L(' 件器胚',' embryos');
  $('fglist').innerHTML=groupCatalog(list)||'<div class="empty">'+L('没有符合条件的器胚','No matching embryos')+'</div>';
 }
 function renderRealmChips(){$('fgrealm').innerHTML='<span class="chip-label">'+L('境界','Realm')+'</span>'+[['',L('全部','All')]].concat(realms.map(r=>[r,realmName(r)])).map(
   ([value,label])=>'<button class="chip'+(state.realm===value?' on':'')+'" data-realm="'+esc(value)+'">'+esc(label)+'</button>').join('');
 }
 function renderSlotChips(){$('fgslot').innerHTML='<span class="chip-label">'+L('部位','Slot')+'</span>'+[['',L('全部','All')]].concat(slots.map(s=>[s,slotName(s)])).map(
   ([value,label])=>'<button class="chip'+(state.slot===value?' on':'')+'" data-slot="'+esc(value)+'">'+esc(label)+'</button>').join('');
 }
 const navItems=[
  ['fg-pity',L('洗练保底','Wash pity'),pityList.length],
  ['fg-my-artifact',L('我的法宝','My artifacts'),(st.artifacts||[]).length],
  ['fg-my-embryo',L('我的器胚','My embryos'),(st.embryos||[]).length],
  ['fg-catalog',L('全部器胚','All embryos'),(m.catalog||[]).length],
  ['fg-materials',L('材料盘点','Materials'),(st.materials||[]).length],
 ];
 const nav='<nav class="fnav">'+navItems.map(([id,label,n])=>'<a class="fnav-item" href="#'+id+'">'+esc(label)+'<i>'+n+'</i></a>').join('')+'</nav>';
 const myEmbryoBody=(st.embryos||[]).length?'<table><thead><tr><th>'+L('器胚','Embryo')+'</th><th>'+L('数量','Qty')+'</th><th>'+L('五行件数 需/有','Element need/have')+'</th><th>'+L('预估取料灵性 / 推荐','Est. spirit / rec')+'</th><th>'+L('洗练材料','Wash materials')+'</th></tr></thead><tbody>'+embryoRows+'</tbody></table>':'<div class="empty">'+L('背包里没有器胚','No embryos in bag')+'</div>';
 const qLegend=(typeof QUALITY_NAMES!=='undefined'?QUALITY_NAMES:[]).map((n,i)=>'<span><i style="background:var(--q'+i+')"></i>'+esc(n)+'</span>').join('');
 const myArtifactBody=artRows+(qLegend?'<div class="legend flegend"><span>'+L('品质色阶：','Quality colors: ')+'</span>'+qLegend+'</div>':'');
 const catalogBody='<div class="search-panel"><div class="search-fields" style="grid-template-columns:1fr"><label class="search-field"><span>'+L('找器胚 / 法宝 / 功效','Find embryo / artifact / effect')+'</span><input id="fgq" placeholder="'+esc(L('输入名称、法宝名或属性功效','Enter name or attribute effect'))+'"></label></div></div>'+
  '<div class="chips" id="fgrealm"></div><div class="chips" id="fgslot"></div><div id="fgcount" class="result-info"></div><div id="fglist"></div>';
 const materialsBody='<div class="cards">'+elemCards+'</div>'+((st.materials||[]).length?'<table><thead><tr><th>'+L('材料','Material')+'</th><th>'+L('数量','Qty')+'</th><th>'+L('灵性','Spirit')+'</th><th></th></tr></thead><tbody>'+materialRowsHtml+'</tbody></table>':'<div class="empty">'+L('背包里没有炼器材料','No refining materials in bag')+'</div>');
 const tierNamesText=(m.score_tiers||[]).map(t=>t.name).filter(Boolean).join(' / ');
 const tipBody='<div class="tip ftip">'+esc(L(
  '保底规则：同一法宝境界的所有法宝共享计数；每次洗练该境界各保底档位计数 +1，当「当前计数 + 1 ≥ 保底次数」且洗练池包含该品质词条时触发（多档同时触发取最高档），洗出词条后将其品质及以下档位的计数清零。剩余次数为不提前洗出对应或更高品质词条时的保底洗练次数。器胚预估取料灵性按游戏保守口径（各需求五行取单件灵性较低的前 N 件）估算，不含摆盘与聚灵格加成。',
  'Pity: counters are shared per artifact realm. Each wash adds 1 to configured tiers of that realm, triggers when counter + 1 >= pity count and the pool contains that quality (highest triggered tier wins), then clears tiers at or below the resulting affix quality. Spirit estimate follows the game conservative check.'
 ))+(tierNamesText?'<br>'+esc(L('器契品阶门槛：','Score tier thresholds: '))+rawTag(tierNamesText):'')+'</div>';
 host.innerHTML=sourceHtml(m)+nav+'<div class="cards ftop-cards">'+cards+'</div>'+
  fzone('fg-pity',L('洗练保底','Wash pity'),L('还剩多少次保底 · 同境界共享','Washes left to guaranteed affix · shared per realm'),pityBody,true)+
  fzone('fg-my-artifact',L('我的法宝','My artifacts'),L('已炼成 · 器契 / 灵纹 / 洗练保底','Crafted · score / affixes / pity'),myArtifactBody,true)+
  fzone('fg-my-embryo',L('我的器胚','My embryos'),L('按灵蕴可达与缺口排序','Sorted by spirit readiness'),myEmbryoBody,true)+
  fzone('fg-catalog',L('全部器胚','All embryos'),L('按境界 + 部位折叠 · 高境界在前','Grouped by realm and slot'),catalogBody,false)+
  fzone('fg-materials',L('材料盘点','Materials'),L('按五行统计件数与灵性','Count and spirit by element'),materialsBody,false)+
  '<details class="tip-more"><summary>'+L('保底与材料计算口径说明','Pity and material calculation rules')+'</summary>'+tipBody+'</details>';
 $('fgq').value=state.q;
 $('fgq').oninput=e=>{state.q=e.target.value;store.set(FORGE_FILTER_KEY,state);renderList()};
 $('fgrealm').onclick=e=>{const btn=e.target.closest('[data-realm]');if(!btn)return;state.realm=btn.dataset.realm;store.set(FORGE_FILTER_KEY,state);renderRealmChips();renderList()};
 $('fgslot').onclick=e=>{const btn=e.target.closest('[data-slot]');if(!btn)return;state.slot=btn.dataset.slot;store.set(FORGE_FILTER_KEY,state);renderSlotChips();renderList()};
 renderRealmChips();renderSlotChips();renderList();
 document.querySelectorAll('.fnav a').forEach(a=>a.addEventListener('click',()=>{
  const t=document.getElementById((a.getAttribute('href')||'#').slice(1));
  if(t&&t.tagName==='DETAILS')t.open=true;
 }));
}
window.PROGRESS_VIEWS=window.PROGRESS_VIEWS||{};
window.PROGRESS_VIEWS['forge']=initForge;
})();
