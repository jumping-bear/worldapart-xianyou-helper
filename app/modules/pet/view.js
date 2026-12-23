/* 灵宠：培养与随行 / 结契图鉴 / 御兽天赋与灵宠派遣。 */
(function(){
const L=(zh,en)=>window.XY_LANG==='en'?en:zh;
const UI_KEY='worldapart.pet.ui.v1';
const DEFAULTS={
 sub:'grow',
 growSel:0,growOnlyTeam:false,
 dexSel:0,q:'',effect:'',status:'',elem:'',species:'',quality:'',advOpen:false,
 talFilter:'all',dispatchFilter:'all'
};
let ui=Object.assign({},DEFAULTS,store.get(UI_KEY,{}));
delete ui.grade;
let DATA_REF=null;

function save(){store.set(UI_KEY,ui)}
// 游戏配置原文（灵技描述、物品/来源名等）按 i18n 约定保持游戏语言，豁免全局词替换以免拼出半中半英。
function rawText(s,fb){return s?'<span data-loc="raw">'+esc(s)+'</span>':(fb||'')}
// 降级文案（未识别…）不放进 data-loc="raw"，让界面层正常翻译降级文案。
function cfgText(s){const v=s?String(s):'';return v.indexOf('未识别')===0?esc(v):rawText(v)}
function n(v){const x=Number(v);return Number.isFinite(x)?x:0}
function tMeta(rows){return rows.meta||{}}
function states(rows){return rows.states||{}}
function getState(rows,id){return states(rows)[String(id)]||null}

// 玩家可见品质（BattlePetQuality → 凡品/玄品/地品/天品，同 FeitaiUi.PetQualityName）；
// combatGrade(S/SR/SSR) 是内部灵技/特性倍率档位（游戏 UI 不直接展示），单独作为「战斗档」标注，绝不与品质混同。
function qualityBadge(st){
 const q=st.quality_name||'';
 if(!q||q==='未识别品质')return `<span class="pet-badge">${esc(L(q||'未识别品质','Unidentified quality'))}</span>`;
 return `<span class="pet-badge g-qual">${rawText(q)}</span>`;
}
function gradeBadge(st,compact){
 const lbl=st.grade_label||({3:'SSR',2:'SR'}[n(st.grade)]||'S');
 const g=n(st.grade),cls=g>=3?'g-warn':(g===2?'g-info':'');
 const tip=`战斗档 ${lbl}：灵技与特性数值倍率 ×${st.grade_factor||1}（S=0.8 / SR=1.0 / SSR=1.5）；与凡玄地天品质不同，品质主要管派遣门槛与初始等阶`;
 if(compact)return `<span class="pet-tag-mini ${g>=3?'warn':(g===2?'info':'')}" title="${esc(tip)}">${esc(lbl)}</span>`;
 return `<span class="pet-badge ${cls}" title="${esc(tip)}">战斗档 ${esc(lbl)}</span>`;
}
function elemBadge(st){
 const none=st.element<=0;
 return `<span class="pet-badge ${none?'g-none':'g-elem'}">${esc(st.element_name||L('未识别属性','Unidentified element'))}</span>`;
}

// 功效/用途搜索：命中数实时从当前快照计算，0 命中的功效不放进下拉框。
const EFFECT_GROUPS=[
 {key:'heal',label:'回血 / 护盾续航',en:'Heal / Shield',words:['恢复','回复','护盾','治疗']},
 {key:'atk',label:'增伤 / 攻击强化',en:'Damage / ATK',words:['伤害加成','增伤','攻击提高','攻击力提高']},
 {key:'crit',label:'暴击强化',en:'Crit boost',words:['暴击']},
 {key:'def',label:'减伤 / 防御',en:'DR / DEF',words:['伤害减免','防御提高','伤害降低','减伤']},
 {key:'status',label:'异常 / 属性附加',en:'Debuff / Status',words:['藤毒','中毒','灼烧','霜露','雷煞','异常']},
 {key:'speed',label:'速度 / 灵力上限',en:'Speed / Spirit cap',words:['速度提高','灵力上限']},
 {key:'break',label:'削韧 / 破韧',en:'Break / Poise',words:['削韧','破韧']}
];

function petSkillCorpus(meta,cfg){
 // 返回 [{name, text}]：灵宠各阶主动与所有被动 A/B 的原始文本，用于功效匹配
 const out=[],skills=meta.skills||{},stages=cfg.stages||{};
 const add=(sid)=>{const sk=skills[String(sid)];if(sk)out.push({name:sk.name||'未识别技能',text:(sk.name||'')+' '+(sk.des||'')})};
 add(cfg.initial_active);
 Object.keys(stages).sort((a,b)=>Number(a)-Number(b)).forEach(k=>{
  const st=stages[k]||{};add(st.active);add(st.pa);add(st.pb);
 });
 const seen=new Set(),dedup=[];
 out.forEach(x=>{const key=x.name+x.text.slice(0,30);if(!seen.has(key)){seen.add(key);dedup.push(x)}});
 return dedup;
}

function matchEffect(meta,cfg,groupKey){
 if(!groupKey)return {hit:false,names:[]};
 const g=EFFECT_GROUPS.find(x=>x.key===groupKey);
 if(!g)return {hit:false,names:[]};
 const names=[];
 petSkillCorpus(meta,cfg).forEach(s=>{
  if(g.words.some(w=>s.text.includes(w)))names.push(s.name);
 });
 return {hit:names.length>0,names:[...new Set(names)]};
}

function allMatchNames(st){
 const meta=tMeta(DATA_REF&&DATA_REF.modules?DATA_REF.modules.pet.rows||{}:{});
 const cfg=(meta.pets||[]).find(p=>n(p.id)===n(st.id))||{};
 return matchEffect(meta,cfg,ui.effect).names;
}

function costLineHtml(cost){
 const have=n(cost.have),need=n(cost.need),base=n(cost.base_need||need);
 const cls=have>=need?'ok':'lack';
 const cut=base>need?` <span class="pet-dim">${L('（原 ','(was ')}${base}${L('）',')')}</span>`:'';
 return `<div class="pet-cost-item ${cls}"><span class="pet-cost-name">${rawText(cost.name,esc(L('未识别物品','Unidentified item')))}</span><b>${have} / ${need}</b>${cut}</div>`;
}

function activeBlockHtml(st,isOwned){
 const a=st.active||{},na=st.next_active;
 const diffNext=na&&na.desc&&na.desc!==a.desc;
 const matchedNames=new Set(ui.sub==='dex'&&ui.effect?allMatchNames(st):[]);
 const mCls=matchedNames.has(a.name)?' match':'';
 const nextRank=st.next&&st.next.to_rank_name?st.next.to_rank_name:'';
 return `<section class="pet-sec">
  <div class="pet-sec-head"><span>${L('主动灵技','Active skill')}</span><small>${L('随等阶自动升级 · 随行即生效','Auto-levels with rank · active while following')}</small></div>
  <div class="pet-skill-box${mCls}">
   <div class="pet-skill-name">${a.name?rawText(a.name):esc(L('未识别技能','Unidentified skill'))}${!isOwned?`<span class="pet-dim-inline">${L('（初始预览）',' (initial preview)')}</span>`:''}</div>
   <div class="pet-skill-desc">${rawText(a.desc,esc(L('暂无描述','No description')))}</div>
   ${diffNext?`<div class="pet-next-preview"><span>${L('突破至 ','After breakthrough to ')}</span>${nextRank?rawText(nextRank):`<span>${L('下一等阶','next rank')}</span>`}<span>${L('后：',': ')}</span>${rawText(na.desc)}</div>`:''}
  </div>
 </section>`;
}

function passiveBlockHtml(st){
 const meta=tMeta(DATA_REF.modules.pet.rows);
 const texts=meta.texts||{};
 const cfg=(meta.pets||[]).find(p=>n(p.id)===n(st.id))||{};
 const matchedNames=new Set(ui.sub==='dex'&&ui.effect?allMatchNames(st):[]);
 const reviewHint=texts.skill_review_hint||L('重选本阶被动不消耗材料，不改变等阶与培养进度。','Reselecting this rank passive costs no materials and does not change rank or training progress.');
 let cards='';
 (st.slots||[]).forEach((slot,idx)=>{
  let badge='';
  if(slot.pending)badge=`<span class="pet-badge g-warn">${L('待领悟 · 请二选一','Pending · choose one of two')}</span>`;
  else if(slot.unlocked)badge=`<span class="pet-badge g-ok">${slot.can_reselect?L('已领悟 · 可免费重选','Learned · free reselect'):L('已领悟','Learned')}</span>`;
  else badge=`<span class="pet-badge">${slot.open_label?esc(slot.open_label):L('未解锁','Locked')}</span>`;

  const opts=(slot.options||[]).map((op,oi)=>{
   const letter=oi===0?'A':'B';
   const selCls=op.selected?' selected':'';
   const matchCls=matchedNames.has(op.name)?' match':'';
   const lockCls=slot.unlocked?'':' preview';
   const tag=op.selected?`<span class="pet-opt-tag ok">${L('当前已选','Selected')}</span>`
     :(op.conflict?`<span class="pet-opt-tag dup" title="${esc(L((texts.already_equipped||'已装备')+'：同名被动不能装在两个槽位','Already equipped: the same passive cannot be equipped in two slots'))}">${L('其它槽已装','Used in another slot')}</span>`:'');
   return `<div class="pet-opt${selCls}${matchCls}${lockCls}">
     <div class="pet-opt-head"><span class="pet-opt-letter">${letter}</span><b>${esc(op.name)}</b>${tag}</div>
     <div class="pet-opt-desc">${rawText(op.desc)}</div>
   </div>`;
  }).join('');

  let hint='';
  if(!slot.unlocked){
   const fmt=texts.train_unlock_fmt||'突破至{0}，解锁本阶被动灵技及对应槽位。';
   hint=`<div class="pet-slot-hint"><span>${esc(fmt.replace('{0}',slot.rank_name))}</span><span>${L('（下方为二选一预览）',' (preview below: choose one of two)')}</span></div>`;
  }else if(slot.can_reselect){
   hint=`<div class="pet-slot-hint ok-hint">${texts.skill_switch_hint?rawText(texts.skill_switch_hint):esc(L('重选本阶被动不消耗材料','Reselecting costs no materials'))}</div>`;
  }else if(slot.can_choose){
   hint=`<div class="pet-slot-hint warn-hint">${L('突破已完成，请回游戏内选择本阶被动（不选无法继续突破）。','Breakthrough complete — return to game to choose this rank passive (cannot break through further until chosen).')}</div>`;
  }
  cards+=`<div class="pet-slot">
     <div class="pet-slot-head"><span>${cfgText(slot.rank_name)}<span>${L(' · 被动槽 ',' · Passive slot ')}${idx+1}</span></span>${badge}</div>
     ${hint}
     <div class="pet-opts">${opts}</div>
  </div>`;
 });
 return `<section class="pet-sec">
  <div class="pet-sec-head"><span>${L('被动灵技','Passive skills')}</span><small><span>${esc(reviewHint)}</span> <span>${L('同名被动不可重复装备到多个槽。','The same passive cannot be equipped in multiple slots.')}</span></small></div>
  ${cards||`<div class="pet-empty">${L('暂无被动灵技配置。','No passive skill config.')}</div>`}
 </section>`;
}

function detailHeaderHtml(st,subSuffix){
 const bits=[];
 if(st.race)bits.push(`<span>${L('种族 ','Race: ')}${cfgText(st.race)}</span>`);
 if(st.species_name)bits.push(`<span>${L('种类 ','Species: ')}${cfgText(st.species_name)}</span>`);
 if(st.intimacy!==null&&st.intimacy!==undefined)bits.push(`<span>${L('好感 ','Affinity ')}${n(st.intimacy)}</span>`);
 const flags=[];
 if(st.owned){
  const followTxt=stMetaTexts().equip_follow;
  flags.push(st.deployed?`<span class="pet-badge g-ok">${followTxt?esc(followTxt):L('随行','Following')}</span>`:`<span class="pet-badge">${L('未随行','Not following')}</span>`);
  flags.push(`<span class="pet-badge ${st.is_max_open?'':'g-info'}"><span>${L('等阶：','Rank: ')}</span>${cfgText(st.rank_name)}${st.is_max_open?`<span>${L('（当前满阶）',' (Max rank)')}</span>`:''}</span>`);
 }else{
  const cs=st.contract?st.contract.state:'';
  let lbl={ready:L('信物已齐 · 可结契','Token ready · can bond'),missing:L('缺结契信物','Missing bond token'),owned:L('已结契','Bonded'),locked:L('灵宠功能未开启','Pet feature locked'),invalid:L('暂不可结契','Cannot bond yet')}[cs]||'';
  if(cs==='ready'&&!st.present)lbl=L('信物已齐 · 灵兽未在场','Token ready · beast not present');
  flags.push(`<span class="pet-badge ${cs==='ready'&&st.present?'g-ok':(cs==='missing'?'g-warn':'')}">${esc(lbl)}</span>`);
 }
 return `<div class="pet-detail-head">
   <div class="pet-detail-title"><b>${esc(st.name)}</b>${qualityBadge(st)}${gradeBadge(st)}${elemBadge(st)}${flags.join('')}</div>
  <div class="pet-detail-sub">${bits.join(' · ')}${subSuffix||''}</div>
 </div>`;
}
function stMetaTexts(){
 const r=DATA_REF&&DATA_REF.modules&&DATA_REF.modules.pet&&DATA_REF.modules.pet.rows;
 return (r&&r.meta&&r.meta.texts)||{};
}

function growDetailHtml(st){
 if(!st)return `<div class="pet-empty">${L('选择左侧一只已结契灵宠查看详情。','Select a bonded pet on the left to view details.')}</div>`;
 const next=st.next||{costs:[]};
 let nextHtml='';
 if(st.owned){
  if(next.state==='available'){
   const itemsLines=(next.costs||[]).map(costLineHtml).join('');
   const routeSet=[];
   (next.costs||[]).forEach(c=>{
    const ci=(tMeta(DATA_REF.modules.pet.rows).items||{})[String(c.item)]||{};
    (ci.routes||[]).forEach(r=>{if(r&&!routeSet.includes(r))routeSet.push(r)});
   });
   nextHtml=`<section class="pet-sec pet-train">
    <div class="pet-sec-head"><span>${L('培养突破至 ','Breakthrough to ')}</span>${cfgText(next.to_rank_name)}${next.all_enough?`<span class="pet-badge g-ok">${L('材料已够，回游戏内培养','Materials ready — train in game')}</span>`:`<span class="pet-badge g-warn">${L('材料不足','Insufficient materials')}</span>`}</div>
    <div class="pet-costs">${itemsLines}</div>
    ${routeSet.length?`<div class="pet-routes"><span>${L('材料来源：','Material sources: ')}</span>${rawText(routeSet.join('、'))}</div>`:''}
    ${next.waiver>0?`<div class="pet-slot-hint">${L('灵犀渐通已激活：突破时 '+n(next.waiver)+'% 概率免除突破道具（凝华露仍需消耗），上方按未触发减免展示。','Spirit link active: '+n(next.waiver)+'% chance to waive breakthrough items (condensation dew still consumed); shown above without waiver.')}</div>`:''}
   </section>`;
  }else{
   nextHtml=`<section class="pet-sec pet-train">
    <div class="pet-sec-head"><span>${L('培养状态','Training status')}</span><span class="pet-badge">${esc(st.rank_name)}</span></div>
    <div class="pet-train-note">${esc(next.label||'')}</div>
   </section>`;
  }
 }
 const memStatsHtml=st.memory_stats&&st.memory_stats.length?`<span> · </span><span data-loc="raw">${esc(st.memory_stats.join('，'))}</span>`:'';
 const memHtml=st.memory_count?`<details class="pet-mem">
   <summary><span>${L('结缘往事（','Bond memories (')}${n(st.memory_count)}${L(' 条','')}</span>${memStatsHtml}<span>${L('）',')')}</span></summary>
   <div class="pet-mem-body">
    <div class="pet-dim">${L('与灵宠摸头、结契、升阶自动记入往事，也会写入 AI 记忆。未结契的灵兽同样能摸头领好感。','Petting, bonding and rank-ups with spirit beasts are recorded as memories and written to AI memory. Unbonded beasts can also be petted for affinity.')}</div>
    ${(st.memories||[]).map(m=>`<div class="pet-mem-line" data-loc="raw">· ${esc(m.text)}</div>`).join('')}
   </div>
 </details>`:'';

 const gainN=n((DATA_REF.modules.pet.rows.overview||{}).touch_gain);
 const tTexts=stMetaTexts();
 const residenceName=tTexts.residence||L('灵栖苑','Spirit Residence');
 const homeTitle=L('结契后原出没地「'+(st.location||'原地')+'」可能不再出现；若正处于相关任务中也可能在任务点出现。','Original habitat may no longer appear after bonding; it may still appear at quest spots during related quests.');
 const touchBadge=st.touch&&st.touch.label
  ?(st.touch.can
    ?`<span class="pet-badge g-ok">${L('抚摸可领 +'+gainN+' 好感','Pet for +'+gainN+' affinity')}</span>`
    :`<span class="pet-badge"><span>${L('抚摸：','Pet: ')}</span><span>${esc(st.touch.label)}</span></span>`):'';
 const homeTip=st.owned?`<div class="pet-quick-meta" title="${esc(homeTitle)}"><span class="pet-badge g-info"><span>${L('互动去处：','Where to find: ')}</span>${rawText(residenceName+(tTexts.go_home?`（${tTexts.go_home}）`:''))}</span>${touchBadge}</div>`:'';
 return `<div class="pet-detail-inner">
  ${detailHeaderHtml(st)}
  ${homeTip}
  ${activeBlockHtml(st,true)}
  ${passiveBlockHtml(st)}
  ${nextHtml}
  ${memHtml}
 </div>`;
}

function acqHtml(acq,c){
 if(!acq)return '';
 const a=acq,parts=[];
 const cycleTxt=a.cycle_type===2?'本月':'本周期';
 const cycleEn=a.cycle_type===2?'month':'cycle';
 if(a.is_currency){
  parts.push(`<div class="pet-acq-note"><span>${L('灵石为游戏通用货币，当前持有 ','Spirit Stones (universal currency) held: ')}</span><b>${n(c.have)}</b><span>${L(' / 需要 ',' / need ')}${n(c.need)}${L('。','.')}</span></div>`);
  return parts.join('');
 }
 const demandHead=a.demand_total>0?`<div class="pet-acq-head">${L('索要','Request')}<span class="pet-dim"><span>${L('需该角色好感达标，满足条件必得且成功后扣等额好感','Requires affinity threshold; guaranteed on success and deducts equal affinity')}</span>${a.use_limit>0?`<span>${L(' · '+cycleTxt+'每角色限 '+n(a.use_limit)+' 次',' · max '+n(a.use_limit)+'/character per '+cycleEn)}</span>`:''}<span>${L(' · 你当前 ',' · your realm: ')}</span>${rawText(a.player_layer_label)}<span>${L('，索要折算系数 ',' · request scaling ')}${n(a.mult)}%</span>${n(a.discount_pct)>0?`<span>${L('（天赋另减 '+n(a.discount_pct)+'%）',' (talent -'+n(a.discount_pct)+'%)')}</span>`:''}</span></div>`:'';
 if(a.buy&&a.buy.length){
  parts.push(`<div class="pet-acq-block">
   <div class="pet-acq-head">${L('交易购买','Buy / trade')}<span class="pet-dim">${L('货架/交易面板可见','Visible on shelves / trade panel')}</span></div>
   ${a.buy.map(b=>`<div class="pet-acq-row"><span class="pet-acq-who">${esc(b.name)}<small>${esc(b.where||'')}</small></span><span class="pet-acq-val"><span>${esc(b.mode_label)}</span><span>${L(' · 存货 ',' · stock ')}${n(b.count)}${n(b.price)>0?L(' · 参考 ',' · ref ')+n(b.price)+L(' 灵石/个',' stones/ea'):''}</span></span>${(b.cond_msgs||[]).map(m=>`<div class="pet-acq-cond"><span>${L('条件：','Requirement: ')}</span>${rawText(m)}</div>`).join('')}</div>`).join('')}
   ${n(a.buy_total)>a.buy.length?`<div class="pet-acq-more">${L('另有 '+(n(a.buy_total)-a.buy.length)+' 位角色货架/交易中也有此物',(n(a.buy_total)-a.buy.length)+' more characters sell it on shelves or in trade')}</div>`:''}
  </div>`);
 }
 if(a.demand&&a.demand.length){
  const labelMap={ready:L('现在可索要','Can request now'),layer:L('修为不足','Realm too low'),cap:L('超好感上限','Over affinity cap'),no_uses:L('次数已用完','No uses left'),affinity:L('好感不足','Affinity too low')};
  parts.push(`<div class="pet-acq-block">
   ${demandHead}
   ${a.demand.map(d=>`<div class="pet-acq-row ${d.can_now?'ok':''}">
     <span class="pet-acq-who">${esc(d.name)}<small>${esc(d.where||'')}</small></span>
     <span class="pet-acq-val">${L('好感 ','Affinity ')}${n(d.intimacy)} / ${L('需 ','need ')}${n(d.cost)}${d.status_code==='affinity'?` ${L('（差 ','(short ')}${n(d.gap)}${L('）',')')}`:''} · ${L('扣 ','cost ')}${n(d.cost)}</span>
     <span class="pet-acq-state ${d.can_now?'ok':(d.status_code==='affinity'?'warn':'')}"><span>${esc(labelMap[d.status_code]||'')}</span><span>${d.can_now?L('（扣后剩 '+n(d.after)+'）','('+n(d.after)+' left after)'):''}</span>${d.status_code==='layer'?`<span>${L('（需你达 ','(requires ')}</span>${rawText(a.req_layer_label||L('对应境界','required realm'))}<span>${L('）',')')}</span>`:''}${d.status_code==='no_uses'?`<span>${L('（'+cycleTxt+'剩 '+n(d.rem_uses)+' 次）','('+n(d.rem_uses)+' left this '+cycleEn+')')}</span>`:''}</span>
   </div>`).join('')}
   ${n(a.demand_total)>a.demand.length?`<div class="pet-acq-more">${L('另有 '+n(a.demand_total-a.demand.length)+' 位角色身上有货（好感达 '+n(a.unit_cost)+' 即可索要）',n(a.demand_total-a.demand.length)+' more characters carry it (affinity '+n(a.unit_cost)+' to request)')}</div>`:''}
  </div>`);
 }
 if(a.steal&&a.steal.length){
  parts.push(`<div class="pet-acq-block pet-acq-steal">
   <div class="pet-acq-head">${L('偷窃','Steal')}<span class="pet-dim">${L('不扣好感，成功率与是否致命到「NPC物品」页搜角色名查','No affinity cost; check success/fatal chance in the "NPC Items" tab by character name')}</span></div>
   <div class="pet-acq-row"><span class="pet-acq-who">${rawText(a.steal.slice(0,4).map(s=>s.name).join('、'))}</span><span class="pet-acq-val">${L('身上有货','Carries it')}</span></div>
   ${n(a.steal_total)>4?`<div class="pet-acq-more">${L('另有 '+(n(a.steal_total)-4)+' 位角色身上有货',(n(a.steal_total)-4)+' more characters carry it')}</div>`:''}
  </div>`);
 }
 if(a.quests&&a.quests.length){
  parts.push(`<div class="pet-acq-block">
   <div class="pet-acq-head">${L('任务奖励','Quest reward')}</div>
   ${a.quests.map(q=>`<div class="pet-acq-row"><span class="pet-acq-who">「${rawText(q.name)}」</span><span class="pet-acq-val">${q.obj?`<span>${esc(q.obj)}</span><span> · </span>`:''}<span>${esc(q.state)}</span></span></div>`).join('')}
  </div>`);
 }
 if(a.is_common&&a.tournament_range){
  parts.push(`<div class="pet-acq-note">${L('比武大会（天宗论剑）名次奖励每次可获 ','Tournament ranking reward: ')}${n(a.tournament_range[0])}~${n(a.tournament_range[1])}${L(' 枚',' each time')}${a.req_layer_label?`<span>${L('；索要则需你达 ','; request requires ')}</span>${rawText(a.req_layer_label)}<span>${L(' 且好感 ≥',' and affinity ≥')}${n(a.unit_cost)}</span>`:''}<span>${L('。','.')}</span></div>`);
 }
 const routeText=c.routes&&c.routes.length?c.routes.join('、'):'';
 if(routeText)parts.push(`<div class="pet-routes"><span>${L('官方来源：','Official sources: ')}</span>${rawText(routeText)}</div>`);
 return parts.join('');
}

function dexDetailHtml(st){
 if(!st)return `<div class="pet-empty">${L('选择左侧一只灵宠查看结契与培养详情。','Select a pet on the left to view bonding and training details.')}</div>`;
 let detailSubSuffix='';
 const c=st.contract||{};
 let contractHtml='';
 if(!st.owned){
  const badgeMap={
   ready:`<span class="pet-badge g-ok">${L('背包信物已够 · 可直接去结契','Tokens ready · go bond directly')}</span>`,
   missing:`<span class="pet-badge g-warn">${L('信物不足','Not enough tokens')}</span>`,
   locked:`<span class="pet-badge g-warn">${L('灵宠功能未开启','Pet feature locked')}</span>`,
   invalid:`<span class="pet-badge">${L('结契配置未就绪','Bond config not ready')}</span>`
  };
  const haveLack=Math.max(0,n(c.need)-n(c.have));
  const cNode=(DATA_REF.modules.pet.rows.talent_nodes||[]).find(nd=>(nd.effects||[]).some(e=>e.kind==='contract_reduction'));
  const redNote=c.reduced?`<div class="pet-slot-hint ok-hint"><span>${L('已享御兽','Beast Mastery bonus from ')}</span>${cNode&&cNode.name?`${L('「','“')}${rawText(cNode.name)}${L('」','”')}`:`<span>${L('天赋','talent')}</span>`}<span>${L('减免：',': ')}</span>${rawText(c.item_name)}<span>${L('少耗 ',' needs ')}${n(c.raw_need)-n(c.need)}${L(' 个（原需 ',' fewer (was ')}${n(c.raw_need)}${L('）。',').')}</span></div>`:'';
  const locHtml=st.cur_location?`<span>${L('当前：','Current: ')}</span>${rawText(st.cur_location)}`
    :((st.init_spaces&&st.init_spaces.length)?`<span>${L('出没：','Habitat: ')}</span>${rawText(st.init_spaces[0])}`:`<span>${L('位置：未识别地点','Location: unidentified')}</span>`);
  detailSubSuffix=' · <span>'+locHtml+'</span>';
  const qs=(st.quests||[]).filter(q=>q.name);
  const qsHtml=qs.length?`<div class="pet-quest-line"><span>${L('关联任务：','Related quests: ')}</span>${qs.map(q=>`<span class="pet-q-chip ${q.active?'act':(q.state==='已完成'?'done':'')}">${rawText(q.name)}<span> · </span><span>${esc(q.state)}</span></span>`).join('')}</div>`:'';

  contractHtml=`<section class="pet-sec pet-contract-box">
   <div class="pet-sec-head"><span>${L('结契指引','Bonding guide')}</span>${badgeMap[c.state]||''}</div>
   <div class="pet-costs contract">
    <div class="pet-cost-item ${c.enough?'ok':'lack'}">
     <span class="pet-cost-name">${rawText(c.item_name)}<small class="pet-dim-inline">${c.type_name?esc(c.type_name):''}</small></span>
     <b>${n(c.have)} / ${n(c.need)}</b>
     ${c.state==='missing'?`<span class="pet-lack">${L('还差 ','Need ')}${haveLack}</span>`:''}
    </div>
   </div>
   ${redNote}
   ${qsHtml}
   ${acqHtml(c.acq,c)}
   ${!st.present?`<div class="pet-slot-hint warn-hint">${st.not_activated?L('该灵兽尚未登场，登场前无法结契或领抚摸好感。','This beast has not appeared yet; cannot bond or gain pet affinity before it appears.'):L('该灵兽当前不在世界激活列表中，可能与任务阶段有关。','This beast is not currently active in the world, possibly due to a quest stage.')}</div>`:''}
  </section>`;
 }else{
  return growDetailHtml(st);
 }
 const touchNote=st.touch&&st.touch.label?`<div class="pet-touch-note ${st.touch.can?'ok':''}"><span>${L('抚摸好感：','Pet affinity: ')}</span><span>${esc(st.touch.label)}</span><span>${L('（每只每周期 +'+n((DATA_REF.modules.pet.rows.overview||{}).touch_gain)+' 好感，无需结契，可在上方位置直接抚摸）',' (+'+n((DATA_REF.modules.pet.rows.overview||{}).touch_gain)+' affinity per pet per cycle, no bond needed — pet directly at the spot above)')}</span></div>`:'';
 const memHtml=st.memory_count?`<details class="pet-mem">
   <summary><span>${L('结缘往事（','Bond memories (')}${n(st.memory_count)}${L(' 条','')}${L('）',')')}</span></summary>
   <div class="pet-mem-body">
    ${(st.memories||[]).map(m=>`<div class="pet-mem-line" data-loc="raw">· ${esc(m.text)}</div>`).join('')}
   </div>
 </details>`:'';
  return `<div class="pet-detail-inner">
  ${detailHeaderHtml(st,detailSubSuffix)}
  ${contractHtml}
  ${activeBlockHtml(st,st.owned)}
  ${passiveBlockHtml(st)}
  ${touchNote}
  ${memHtml}
 </div>`;
}

function growListHtml(rows){
 const ownedIds=rows.owned_order||[];
 const list=ui.growOnlyTeam?ownedIds.filter(id=>{const s=getState(rows,id);return s&&s.deployed}):ownedIds;
 if(!list.length){
  return `<div class="pet-empty-box">
   <div>${ui.growOnlyTeam?L('当前没有随行的灵宠。','No following pets right now.'):L('还没有结契的灵宠。','No bonded pets yet.')}</div>
   <button type="button" class="pet-btn primary" data-act="goto-dex">${L('去结契图鉴挑一只','Pick one in Bond Guide')}</button>
  </div>`;
 }
 return list.map(id=>{
  const st=getState(rows,id);
  if(!st)return '';
  let tag='',statusTxt='';
  if(st.pending_rank>0){tag=`<span class="pet-tag-mini warn">${L('选被动','Pick passive')}</span>`;statusTxt=L('待选被动','Pick passive');}
  else if(st.next&&st.next.state==='available'&&st.next.all_enough){tag=`<span class="pet-tag-mini ok">${L('可突破','Can breakthrough')}</span>`;statusTxt=L('可突破','Can breakthrough');}
  else if(st.is_max_open){tag=`<span class="pet-tag-mini">${L('满阶','Max rank')}</span>`;statusTxt=L('满阶','Max rank');}
  else{tag=`<span class="pet-tag-mini">${L('培养中','Training')}</span>`;statusTxt=L('培养中','Training');}
  const teamTag=st.deployed?`<span class="pet-tag-mini ok">${L('随行','Following')}</span>`:'';
  const on=n(ui.growSel)===n(id)?' on':'';
   return `<div class="pet-row pet-row-compact${on}" data-sel="${n(id)}" data-pane="grow">
     <div class="pet-row-top"><b>${esc(st.name)}</b><span class="pet-qual-txt">${cfgText(st.quality_name)}</span>${gradeBadge(st,true)}<span class="pet-elem-txt">${cfgText(st.element_name)}</span>${teamTag}<span class="pet-row-right ${st.pending_rank?'warn':''}">${cfgText(st.rank_name)}${statusTxt?`<span> · ${esc(statusTxt)}</span>`:''}</span></div>
   </div>`;
 }).join('');
}

function dexFiltered(rows){
 const meta=tMeta(rows);
 const q=String(ui.q||'').trim().toLowerCase();
 const list=[];
 (rows.dex_order||[]).forEach(id=>{
  const st=getState(rows,id);
  if(!st)return;
  if(ui.status){
   if(ui.status==='unowned'&&st.owned)return;
   if(ui.status==='owned'&&!st.owned)return;
   if(ui.status==='ready'&&(st.owned||st.contract.state!=='ready'))return;
   if(ui.status==='touch'&&!st.touch.can)return;
  }
  if(ui.elem&&st.element_name!==ui.elem)return;
  if(ui.species&&String(st.species)!==String(ui.species))return;
  if(ui.quality&&String(st.quality)!==String(ui.quality))return;

  let effNames=[];
  if(ui.effect){
   const cfg=(meta.pets||[]).find(p=>n(p.id)===n(st.id))||{};
   const m=matchEffect(meta,cfg,ui.effect);
   if(!m.hit)return;
   effNames=m.names;
  }
  let directHit=false;
  if(q){
   const nameHit=(st.name||'').toLowerCase().includes(q)||(st.title||'').toLowerCase().includes(q);
   const itemName=(st.contract&&st.contract.item_name||'').toLowerCase();
   const locHit=(st.location||'').toLowerCase().includes(q)||(st.init_spaces||[]).join(' ').toLowerCase().includes(q);
   const skillHit=petSkillCorpus(meta,(meta.pets||[]).find(p=>n(p.id)===n(st.id))||{}).some(s=>s.text.toLowerCase().includes(q)||s.name.toLowerCase().includes(q));
   const routesHit=(st.contract.routes||[]).join(' ').toLowerCase().includes(q);
   const acq=st.contract.acq||{};
   const acqHit=[...(acq.buy||[]),...(acq.demand||[]),...(acq.steal||[])].some(x=>(x.name||'').toLowerCase().includes(q))
     || (acq.quests||[]).some(x=>(x.name||'').toLowerCase().includes(q))
     || (q==='索要'&&(acq.demand||[]).length>0)
     || (q==='购买'&&(acq.buy||[]).length>0);
   if(!(nameHit||itemName.includes(q)||locHit||skillHit||routesHit||acqHit))return;
   directHit=nameHit||itemName.includes(q)||skillHit;
  }
  list.push({st:st,effNames:effNames,directHit:directHit});
 });
 const PRI={ready:0,missing:1,locked:2,invalid:3,owned:4};
 const priOf=s=>Object.prototype.hasOwnProperty.call(PRI,s)?PRI[s]:5;
 list.sort((a,b)=>{
  const priRank=x=>(x.effNames.length||x.directHit)?0:1;
  return priRank(a)-priRank(b)||priOf(a.st.contract.state)-priOf(b.st.contract.state)
   ||(n(b.st.quality)-n(a.st.quality))||(n(b.st.initial_rank)-n(a.st.initial_rank))||String(a.st.name).localeCompare(String(b.st.name),'zh-CN');
 });
 return list;
}

function effectOptionsHtml(rows){
 const meta=tMeta(rows);
 let html=`<option value="">${L('全部用途（搜索名称或功效）','All effects (search name or effect)')}</option>`;
 EFFECT_GROUPS.forEach(g=>{
  let cnt=0;
  (meta.pets||[]).forEach(cfg=>{if(matchEffect(meta,cfg,g.key).hit)cnt++});
  if(cnt<=0)return; // 0 命中的功效自动隐藏
  const sel=ui.effect===g.key?' selected':'';
  html+=`<option value="${esc(g.key)}"${sel}>${esc(L(g.label,g.en))}${L('（',' (')}${cnt}${L('）',')')}</option>`;
 });
 return html;
}

function dexToolbarHtml(rows){
 const meta=tMeta(rows);
 const elems=[];
 (meta.pets||[]).forEach(cfg=>{
  const id=n(cfg.element);
  const raw=(meta.elements||{})[String(id)];
  const nm=raw||(id===0?'无属性':'未识别属性');
  if(nm&&!elems.includes(nm))elems.push(nm);
 });
 const species=Object.keys(meta.species_names||{}).sort((a,b)=>n(a)-n(b));
 const qualities=Object.keys(meta.quality_names||{}).sort((a,b)=>n(a)-n(b));
 const opt=(val,label,cur)=>`<option value="${esc(val)}"${String(cur)===String(val)?' selected':''}>${esc(label)}</option>`;
 const advCount=(ui.species?1:0);
 const anyFilter=(ui.q||ui.effect||ui.status||ui.elem||ui.species||ui.quality)?`<button type="button" class="pet-btn pet-reset-inline" data-act="reset-dex">${L('重置筛选','Reset filters')}</button>`:'';
 return `<div class="pet-dex-tools">
    <input type="text" id="pet-dex-q" class="pet-input grow" placeholder="${L('搜索灵宠 / 信物 / 地点 / 技能（如「暴击」「水」「霜露」）','Search pet / token / place / skill (e.g. crit, water)')}" value="${esc(ui.q||'')}" autocomplete="off">
    <select id="pet-effect" class="pet-select">${effectOptionsHtml(rows)}</select>
   </div>
   <div class="pet-dex-tools sub">
    <select id="pet-status" class="pet-select">
     ${opt('',L('全部状态','All statuses'),ui.status)}${opt('ready',L('信物已齐可结契','Token ready to bond'),ui.status)}${opt('unowned',L('未结契','Unbonded'),ui.status)}${opt('owned',L('已结契','Bonded'),ui.status)}${opt('touch',L('本月可摸领好感','Can pet for affinity this month'),ui.status)}
    </select>
    <select id="pet-quality" class="pet-select">
     ${opt('',L('全部品质','All qualities'),ui.quality)}${qualities.map(q=>opt(q,meta.quality_names[q],ui.quality)).join('')}
    </select>
    <select id="pet-elem" class="pet-select">
     ${opt('',L('全部五行','All elements'),ui.elem)}${elems.map(e=>opt(e,L(e,e==='无属性'?'No element':(e==='未识别属性'?'Unidentified element':e)),ui.elem)).join('')}
    </select>
    ${anyFilter}
    <details class="pet-adv" id="pet-adv" ${(advCount||ui.advOpen)?'open':''}>
     <summary>${L('更多筛选','More filters')}${advCount?L('（',' (')+advCount+L('）',')'):''}</summary>
     <div class="pet-adv-body">
      <label>${L('种类 ','Species: ')}<select id="pet-species" class="pet-select">${opt('',L('全部种类','All species'),ui.species)}${species.map(s=>opt(s,meta.species_names[s],ui.species)).join('')}</select></label>
     </div>
    </details>
  </div>`;
}

function dexBodyHtml(rows){
 const list=dexFiltered(rows);
 if(!list.some(x=>n(x.st.id)===n(ui.dexSel))){
  ui.dexSel=list.length?n(list[0].st.id):0;
 }
  const listHtml=list.length?list.map(({st,effNames})=>{
  const cs=st.contract?st.contract.state:'';
  let tag='';
  if(st.owned)tag=`<span class="pet-tag-mini info">${L('已结契','Bonded')}</span>`;
  else if(cs==='ready')tag=`<span class="pet-tag-mini ok">${L('可结契','Can bond')}</span>`;
  else if(cs==='missing')tag=`<span class="pet-tag-mini warn">${L('缺信物','Missing token')}</span>`;
  else tag=`<span class="pet-tag-mini">${L('未开启','Locked')}</span>`;
  const on=n(ui.dexSel)===n(st.id)?' on':'';
  const effLine=effNames.length?`<div class="pet-row-hit"><span>${L('命中：','Matches: ')}</span>${rawText(effNames.slice(0,3).join('、'))}</div>`:'';
   return `<div class="pet-row${on}" data-sel="${n(st.id)}" data-pane="dex">
      <div class="pet-row-top"><b>${esc(st.name)}</b><span class="pet-qual-txt">${cfgText(st.quality_name)}</span>${gradeBadge(st,true)}<span class="pet-elem-txt">${cfgText(st.element_name)}</span>${tag}</div>
     <div class="pet-row-sub">${rawText(st.contract.item_name)} ×${n(st.contract.need)}${st.owned?` · ${rawText(st.rank_name)}`:` · <span>${L('持 ','have ')}${n(st.contract.have)}</span>`}</div>
     ${effLine}
   </div>`;
  }).join(''):`<div class="pet-empty">${L('没有符合当前筛选的灵宠。','No pets match current filters.')}</div>`;
  const sel=getState(rows,ui.dexSel);
  return `<div class="pet-count-line">${L('显示 ','Showing ')}${list.length} / ${n((rows.overview||{}).pet_total)}${L(' 只灵宠',' pets')}${ui.effect||ui.q?L('（含用途匹配）',' (incl. effect matches)'):''}</div>
  <div class="pet-dim" style="margin:0 0 8px">${L('品质（凡/玄/地/天）决定派遣门槛、信物成本与初始等阶；S/SR/SSR 是灵技与特性倍率档（×0.8 / ×1.0 / ×1.5），挑战斗灵宠优先看 SSR 战斗档和技能。','Quality governs dispatch & initial rank; S/SR/SSR governs skill multipliers.')}</div>
 <div class="pet-split">
  <div class="pet-list-col" id="pet-dex-list">${listHtml}</div>
  <aside class="pet-detail-col" id="pet-dex-detail">${dexDetailHtml(sel)}</aside>
 </div>`;
}

function talentInfoText(){
 const rows=DATA_REF.modules.pet.rows||{};
 const nodes=rows.talent_nodes||[];
 // 找含 dispatch_unlock 效果的节点（不写死节点 id 与名字）
 const unlockNode=nodes.find(nd=>(nd.effects||[]).some(e=>e.kind==='dispatch_unlock'));
 const evoBonusNode=nodes.find(nd=>(nd.effects||[]).some(e=>e.kind==='dispatch_evo_bonus'));
 return {unlockNode:unlockNode,evoBonusNode:evoBonusNode};
}

function chainCostTo(targetId,nodes){
 const map={};
 nodes.forEach(nd=>{map[n(nd.id)]=nd});
 const memo={};
 function costOf(id,stack){
  if(memo[id]!==undefined)return memo[id];
  if(stack.has(id))return 0;
  const nd=map[id];if(!nd)return 0;
  const ns=new Set(stack);ns.add(id);
  let c=n(nd.cost);
  (nd.pre||[]).forEach(p=>{c+=costOf(n(p),ns)});
  memo[id]=c;return c;
 }
 return costOf(n(targetId),new Set());
}

function dispatchMatch(stRow,ownedList,crewDef){
 // 单只灵宠对单条词条的 Fits（PetRankNeed/PetQualityNeed/PetSpeciesNeed/PetComboNeed/ElementNeed/WhoNeed 已核语义）
 function petFits(need,p){
  switch(need.type){
   case 'rank':return n(p.rank)>=n(need.value);
   case 'quality':return n(p.quality)>=n(need.value);
   case 'species':return n(p.species)===n(need.value);
   case 'element':return n(p.element)===n(need.value)&&n(need.value)>0;
   case 'who':return n(p.id)===n(need.npc);
   case 'combo':
    if(n(p.rank)<n(need.rank))return false;
    if(n(need.species)!==0&&n(p.species)!==n(need.species))return false;
    if(n(need.element)>0&&n(p.element)!==n(need.element))return false;
    return true;
  }
  return true;
 }
 // DispatchCatalog.Crew：row.crewMin/Max > 0 优先，否则回退 HOME_DISPATCH_CREW_PET_MIN/MAX 常量
 const cd=crewDef||{};
 const crewMin=Math.max(1,n(stRow.crew_min)||n(cd.min)||1);
 const crewMax=Math.max(crewMin,n(stRow.crew_max)||n(cd.max)||crewMin);
 const needs=stRow.needs||[];
 const mustTotal=needs.reduce((s,x)=>s+(x.must?1:0),0);
 if(!ownedList.length||ownedList.length<crewMin){
  return {best:[],hits:needs.map(()=>false),fitCount:0,total:needs.length,mustFit:0,mustTotal:mustTotal};
 }

 // 限制候选池规模（<=16 只）：优先保留能满足任一词条的灵宠
 let pool=ownedList;
 if(ownedList.length>16){
  const candIds=new Set();
  needs.forEach(nd=>{
   ownedList.filter(p=>petFits(nd,p)).forEach(p=>candIds.add(n(p.id)));
  });
  pool=ownedList.filter(p=>candIds.has(n(p.id)));
  if(pool.length>16){
   pool=pool.slice().sort((a,b)=>n(b.rank)-n(a.rank)).slice(0,16);
  }
 }

 // DispatchNeeds.EvaluateTeam：每条词条独立找队伍内满足它的灵宠，同一灵宠可同时满足多条词条；
 // chip Ok = 该词条在队伍中有匹配；CanGo 另要求全部 must 词条命中且 crewMin<=人数<=crewMax。
 const best={score:-Infinity,team:[],hits:new Array(needs.length).fill(false),fitCount:0,mustFit:0};
 const picked=[];
 function evalTeam(){
  const hits=needs.map(nd=>picked.some(p=>petFits(nd,p)));
  let fit=0,must=0;
  hits.forEach((h,i)=>{if(h){fit++;if(needs[i].must)must++}});
  const score=must*100000+fit*1000-picked.length;
  if(score>best.score){best.score=score;best.team=picked.slice();best.hits=hits;best.fitCount=fit;best.mustFit=must}
 }
 function comb(start){
  const L=picked.length;
  if(L>=crewMin&&L<=crewMax)evalTeam();
  if(L>=crewMax||L>=pool.length)return;
  for(let i=start;i<pool.length;i++){
   picked.push(pool[i]);comb(i+1);picked.pop();
  }
 }
 comb(0);
 return {best:best.team,hits:best.hits,fitCount:best.fitCount,total:needs.length,mustFit:best.mustFit,mustTotal:mustTotal};
}

function talentViewHtml(rows){
 const tp=rows.meta.talent_path||{};
 const nodes=rows.talent_nodes||[];
 const info=talentInfoText();
 const evolvedName=((rows.meta.ranks||{})[String(rows.meta.evolved_rank)]||{}).name||'';
 const nascentLocked=!rows.meta.nascent_unlocked;

 // 按前置关系 pre 拆成「共同主干 + 分支泳道」：主干在上，各分叉链并行排列，保证树结构顺序准确
 const nodeMap={};nodes.forEach(nd=>{nodeMap[n(nd.id)]=nd});
 const children={};
 nodes.forEach(nd=>{(nd.pre||[]).forEach(pid=>{children[n(pid)]=children[n(pid)]||[];children[n(pid)].push(n(nd.id))})});
 Object.keys(children).forEach(k=>children[k].sort((a,b)=>n(nodeMap[a].y)-n(nodeMap[b].y)||n(nodeMap[a].x)-n(nodeMap[b].x)));
 const roots=nodes.filter(nd=>!(nd.pre||[]).some(pid=>nodeMap[n(pid)])).sort((a,b)=>n(a.x)-n(b.x)||n(a.y)-n(b.y));

 // 从 startId 沿单链向下收集泳道；遇到分叉则当前泳道停在分叉点，各后继各自展开为后续泳道
 function laneFrom(startId,seen){
  const chain=[],localSeen=new Set(seen);
  let cur=n(startId);
  while(cur&&nodeMap[cur]&&!localSeen.has(cur)){
   localSeen.add(cur);
   chain.push(nodeMap[cur]);
   const kids=(children[cur]||[]).filter(id=>!localSeen.has(id));
   if(kids.length===1){cur=kids[0]}
   else if(kids.length>1){
    const out=[chain];
    kids.forEach(kid=>{laneFrom(kid,localSeen).forEach(l=>out.push(l))});
    return out;
   }else{break}
  }
  return chain.length?[chain]:[];
 }

 // 主干：从根节点沿唯一后继向下走，把分叉节点本身也收进主干（所有分支共享前置）
 const trunks=[],laneRows=[];
 const trunk=[],trunkSeen=new Set();
 let curId=roots.length?n(roots[0].id):0;
 while(curId&&nodeMap[curId]&&!trunkSeen.has(curId)){
  trunkSeen.add(curId);
  trunk.push(nodeMap[curId]);
  const kids=(children[curId]||[]).filter(id=>!trunkSeen.has(id));
  if(kids.length===1)curId=kids[0];
  else break;
 }
 if(trunk.length){
  trunks.push(trunk);
  const lastTrunkId=n(trunk[trunk.length-1].id);
  (children[lastTrunkId]||[]).forEach(bid=>{
   laneFrom(bid,trunkSeen).forEach(l=>{if(l.length)laneRows.push(l)});
  });
 }
 // 兜底：未被主干与分支覆盖的孤立节点也补进泳道，绝不丢节点
 const placedIds=new Set();
 trunks.forEach(t=>t.forEach(x=>placedIds.add(n(x.id))));
 laneRows.forEach(l=>l.forEach(x=>placedIds.add(n(x.id))));
 nodes.forEach(nd=>{if(!placedIds.has(n(nd.id)))laneRows.push([nd])});
 const maxLaneLen=Math.max(1,...laneRows.map(l=>l.length));

  function renderTNode(nd){
   const preNames=(nd.pre||[]).map(pid=>nodeMap[n(pid)]?(nodeMap[n(pid)].name||L('未识别天赋','Unidentified talent')):L('未识别天赋','Unidentified talent'));
   const stBadge=nd.learned?`<span class="pet-badge g-ok">${L('已领悟','Learned')}</span>`
    :(!nd.pre_met?`<span class="pet-badge g-warn">${L('前置未满足','Prerequisites not met')}</span>`
     :`<span class="pet-badge">${L('未领悟','Not learned')}</span>`);
   const limited=nascentLocked&&evolvedName&&String(nd.desc||'').includes(evolvedName);
   const limTip=limited?`<div class="pet-node-limit"><span>${L('当前版本受限：','Limited in this version: ')}</span>${rawText(evolvedName)}<span>${L('突破未开放，化形相关效果暂难达成；其他不受影响的词条仍正常生效。',' breakthrough is not open, so evolution perks are hard to reach; other unaffected nodes still work.')}</span></div>`:'';
   return `<div class="pet-tnode${nd.learned?' learned':(nd.pre_met?' can':'')}">
    <div class="pet-tnode-head"><b>${nd.name?rawText(nd.name):esc(L('未识别天赋','Unidentified talent'))}</b>${stBadge}</div>
    <div class="pet-tnode-meta"><span>${L('消耗 ','Cost ')}${n(nd.cost)} ${L('点','pts')}</span>${preNames.length?`<span> · ${L('前置：','Before: ')}</span>${rawText(preNames.join('、'))}`:` · <span>${L('起始节点','Root node')}</span>`}</div>
    <div class="pet-tnode-desc">${rawText(nd.desc)}</div>
    ${limTip}
   </div>`;
  }
  const trunkTotal=trunks.reduce((s,t)=>s+t.length,0);
  const trunkHtml=trunks.length?`<div class="pet-tband pet-trunk-band">
    <div class="pet-tband-label">${L('共同前置主干（先按顺序点完下方 '+trunkTotal+' 个节点，再分分支）','Shared prerequisites (learn the '+trunkTotal+' nodes below in order before branching)')}</div>
    <div class="pet-tband-grid" style="grid-template-columns:repeat(${maxLaneLen},minmax(0,1fr))">${trunks.map(t=>t.map(renderTNode).join('')).join('')}</div>
   </div>`:'';
  const lanesHtml=laneRows.map((lane,idx)=>{
   const namePart=(lane[0]&&lane[0].name)||'';
   const nameTail=lane.length>1?(' → '+((lane[lane.length-1]&&lane[lane.length-1].name)||'')):'';
   return `<div class="pet-tband pet-lane-band">
    <div class="pet-tband-label"><span>${L('分支 ','Branch ')}${idx+1}${L('：',': ')}</span>${rawText(namePart+nameTail)}</div>
    <div class="pet-tband-grid" style="grid-template-columns:repeat(${maxLaneLen},minmax(0,1fr))">${lane.map(renderTNode).join('')}</div>
   </div>`;
  }).join('');
 const bandsHtml=trunkHtml+lanesHtml;

 // 灵宠派遣部分
 const uNode=info.unlockNode;
  let dispatchUnlockHtml='';
  if(uNode){
   const totalNeed=chainCostTo(uNode.id,nodes);
   dispatchUnlockHtml=rows.perks.dispatch_unlock
    ?`${L('已领悟「','Learned “')}${rawText(uNode.name)}${L('」，飞舟台「灵宠」派遣已开放。','”: Flying Ark Dock pet dispatch is now open.')}`
    :`${L('尚未领悟「','Not learned “')}${rawText(uNode.name)}${L('」：沿前置链全部点满需累计 ','” yet: completing its prerequisite chain costs ')}${totalNeed}${L(' 点（该节点本身 ',' pts total (this node itself costs ')}${n(uNode.cost)}${L(' 点）。',').')}`;
  }
 const unlockedDesc=uNode?uNode.desc:'';
 const ownedList=(rows.owned_order||[]).map(id=>getState(rows,id)).filter(Boolean);
  // 派遣小工具：按已结契灵宠推荐可出发编队并做词条匹配
  const metaConsts=(rows.meta.constants||{});
  const crewDef={min:n(metaConsts.dispatch_crew_min)||1,max:n(metaConsts.dispatch_crew_max)||3};
  const texts=rows.meta.texts||{};
  const mustTxt=texts.need_must||'必须';
  const mustMark=texts.need_must_mark||'必';
  const disRows=((rows.meta.dispatch||{}).rows||[]).map(r=>{
   const m=dispatchMatch(r,ownedList,crewDef);
   return {r:r,m:m};
  }).filter(({r,m})=>{
   const cm=Math.max(1,n(r.crew_min)||crewDef.min);
   if(ui.dispatchFilter==='full')return ownedList.length>=cm&&m.best&&m.best.length>=cm&&m.fitCount===m.total;
   if(ui.dispatchFilter==='who_ok'){
    const whos=(r.needs||[]).filter(x=>x.type==='who');
    return whos.length>0&&whos.every(w=>ownedList.some(p=>n(p.id)===n(w.npc)));
   }
   return true;
  });

  const disHtml=disRows.length?disRows.map(({r,m})=>{
   const needsHtml=(r.needs||[]).map((nd,i)=>{
    const hit=!!(m.hits&&m.hits[i]);
    const cls=hit?'ok':(nd.must?'miss':'warn');
     const whoExtra=nd.type==='who'?(ownedList.some(p=>n(p.id)===n(nd.npc))?`<span class="pet-dim-inline">${L('（已结契）',' (bonded)')}</span>`:`<span class="pet-dim-inline">${L('（未结契）',' (unbonded)')}</span>`):'';
    const icon=hit?'✓':'○';
     const tip=nd.must
      ?L(mustTxt+'词条：'+(hit?'推荐小队已满足（不满足则不能出发）':'不满足则不能出发，推荐小队暂未满足'),(hit?'Required need: met by suggested team (cannot depart if unmet)':'Required need: not met — cannot depart until satisfied'))
      :L('加成词条：'+(hit?'推荐小队已满足':'不影响出发，推荐小队暂未满足'),(hit?'Bonus need: met by suggested team':'Bonus need: optional, not met by suggested team'));
     const mustTag=nd.must?`<span class="pet-need-must">${esc(mustMark)}</span>`:'';
     return `<span class="pet-need-chip ${cls}" title="${esc(tip)}">${icon}${mustTag}<span>${esc(nd.label)}</span>${whoExtra}</span>`;
    }).join('');
    const teamTxt=m.best&&m.best.length
     ?`<span>${L('推荐小队（','Suggested team (')}${m.best.length}${L('只）：',': ')}</span><b>${rawText(m.best.map(p=>p.name).join('、'))}</b><span>${L(' · 满足词条 ',' · matches ')}${n(m.fitCount)}/${n(m.total)}${m.mustTotal>0?` · ${esc(mustTxt)}${L('词条 ','must ')}${n(m.mustFit)}/${n(m.mustTotal)}`:''}</span>`
     :`<span>${ownedList.length?L('已结契灵宠不足最低编队人数（需 '+Math.max(1,n(r.crew_min)||crewDef.min)+' 只）','Bonded pets below minimum crew (needs '+Math.max(1,n(r.crew_min)||crewDef.min)+')'):L('尚未结契灵宠，先参考下方词条去收集','No bonded pets yet — collect based on the needs below')}</span>`;
   const itemName=(id)=>{const it=(rows.meta.items||{})[String(id)]||{};return it.name||'未识别物品'};
   const showTxt=(r.show||[]).map(itemName).join('、');
   const rareTxt=(r.rare||[]).map(itemName).join('、');
   const cm=Math.max(1,n(r.crew_min)||crewDef.min);
    const fullMark=m.best&&m.best.length>=cm&&m.fitCount===m.total?`<span class="pet-badge g-ok">${L('当前可全词条满足','All needs met')}</span>`:'';
    const cmax=Math.max(cm,n(r.crew_max)||crewDef.max);
    return `<div class="pet-dispatch-card">
     <div class="pet-dispatch-head"><b>${esc(r.name)}</b><span class="pet-dim">${L('编队 ','Crew ')}${cm}~${cmax}${L(' 只','')}</span>${fullMark}</div>
    <div class="pet-dispatch-needs">${needsHtml||`<span class="pet-dim">${L('无额外词条','No extra needs')}</span>`}</div>
     <div class="pet-dispatch-team">${teamTxt}</div>

    ${showTxt?`<div class="pet-dispatch-reward"><span>${L('产出参考：','Yields: ')}</span>${rawText(showTxt)}${rareTxt?`<span>${L(' · 稀有预览：',' · Rare preview: ')}</span>${rawText(rareTxt)}`:''}</div>`:''}
   </div>`;
 }).join(''):`<div class="pet-empty">${L('没有符合筛选的灵宠差事。','No pet errands match filters.')}</div>`;
 const evoPart=info.evoBonusNode
  ?`${L('稀有奖励「化形秘藏」需天赋「','Rare reward "Evolved Trove" needs talent "')}${rawText(info.evoBonusNode.name)}${L('」及化形灵宠参与：','" and evolved pets: ')}`
  :`${L('化形秘藏：','Evolved Trove: ')}`;
 const evoTail=nascentLocked
  ?`${L('当前版本','Currently ')}${rawText(evolvedName)}${L('突破未开放，秘藏稀有奖励暂不可满额获取。',' breakthrough is closed, so rare rewards cannot reach full payout.')}`
  :L('以当前化形灵宠数量结算。','Paid based on current evolved pet count.');
 return `<div class="pet-talent-intro">
   <div><b>${esc(tp.name||L('御兽道途','Beast Mastery'))}</b><span class="pet-dim"> · ${tp.desc?rawText(tp.desc):''}</span></div>
   <div class="pet-dim">${L('状态说明来自游戏配置，点选与加点请回游戏内天赋页操作。','Status descriptions come from game config; learn and allocate points in the in-game talent page.')}</div>
  </div>
  ${bandsHtml}
  <section class="pet-sec pet-dispatch-sec">
   <div class="pet-sec-head"><span>${L('灵宠派遣（飞舟台「灵宠」页签）','Pet Dispatch (Flying Ark Dock "Pets" tab)')}</span></div>
   <div class="pet-dispatch-unlock">
    <div>${dispatchUnlockHtml}</div>
    ${unlockedDesc?`<div class="pet-dim"><span>${L('官方说明：','Official description: ')}</span>${rawText(unlockedDesc)}</div>`:''}
    <div class="pet-dim">${evoPart}${evoTail}</div>
   </div>
   <div class="pet-dex-tools sub">
     <select id="pet-dis-filter" class="pet-select">
      <option value="all"${ui.dispatchFilter==='all'?' selected':''}>${L('全部灵宠差事（','All pet errands (')}${n(((rows.meta.dispatch||{}).rows||[]).length)}${L('）',')')}</option>
      <option value="full"${ui.dispatchFilter==='full'?' selected':''}>${L('当前可全词条满足','Currently can satisfy all needs')}</option>
      <option value="who_ok"${ui.dispatchFilter==='who_ok'?' selected':''}>${L('指定灵宠已结契的差事','Errands with specific pet bonded')}</option>
     </select>
     <span class="pet-dim">${L('已结契 '+n(ownedList.length)+' 只 · 派遣条件按种类/品质/等阶/五行/指定灵宠判定（「必」词条不满足则不能出发）','Bonded '+n(ownedList.length)+' · needs check species / quality / rank / element / specific pet ("Must" needs unmet block departure)')}</span>
   </div>
   <div class="pet-dispatch-grid">${disHtml}</div>
  </section>`;
}

function topBarHtml(subTab,rows){
 const ov=(rows&&rows.overview)||{},perks=(rows&&rows.perks)||{};
 const chips=[];
 if(perks.contract_reduction>0)chips.push(L('饲灵丸 -','Pill -')+n(perks.contract_reduction));
 if(perks.cult_cost_reduction>0)chips.push(L('凝露 -','Dew -')+n(perks.cult_cost_reduction)+'%');
 if(perks.breakthrough_waiver>0)chips.push(L('免突破 ','Waiver ')+n(perks.breakthrough_waiver)+'%');
 if(perks.active_damage>0)chips.push(L('主动伤 +','Active DMG +')+n(perks.active_damage)+'%');
 if(perks.passive_effect>0)chips.push(L('被动 +','Passive +')+n(perks.passive_effect)+'%');
 if(perks.beast_might>0)chips.push(L('兽威 ','Might ')+n(perks.beast_might)+L('阶',''));
 if(perks.bag_slots>0)chips.push(L('袋 +','Bag +')+n(perks.bag_slots)+L('格',' slots'));
 if(perks.deploy_slots>0)chips.push(L('出战位 +','Deploy +')+n(perks.deploy_slots));
 const gt=(rows&&rows.game_time)||{};
 const timeText=gt.year?L(n(gt.year)+'年'+n(gt.month)+'月','Y'+n(gt.year)+' M'+n(gt.month)):'';
 let statsHtml='';
 if(subTab==='grow'){
  const fullTip=chips.length?(L('御兽加成：','Beast perks: ')+chips.join('、')):L('未点御兽天赋（结契/培养暂无减免）','No beast talents learned (no bond/train discount)');
  statsHtml=`<span class="pet-top-stats" title="${esc(fullTip)}">${L('随行 ','Following ')}<b>${n(ov.deployed_count)}/${n(ov.slots_total)}</b> · ${L('结契 ','Bonded ')}<b>${n(ov.owned_count)}/${n(ov.pet_total)}</b>${chips.length?` · <span class="acc">${esc(chips.slice(0,3).join(' '))}${chips.length>3?'…':''}</span>`:''}${timeText?` · ${esc(timeText)}`:''}</span>`;
 }
 return `<div class="pet-topbar">
   <div class="pet-subnav">
    <button type="button" class="pet-subbtn${subTab==='grow'?' on':''}" data-sub="grow">${L('培养与随行','Train & Follow')}</button>
    <button type="button" class="pet-subbtn${subTab==='dex'?' on':''}" data-sub="dex">${L('结契图鉴','Bond Guide')}</button>
    <button type="button" class="pet-subbtn${subTab==='talent'?' on':''}" data-sub="talent">${L('御兽与派遣','Beast & Dispatch')}</button>
   </div>
   ${statsHtml}
  </div>`;
}

function growNoticesHtml(rows){
 const al=rows.alerts||{},ov=rows.overview||{};
 const lines=[];
 if((al.pending_choices||[]).length){
  lines.push(`<div class="pet-notice-line warn"><b>${L('待领悟被动：','Passive to learn: ')}</b>${al.pending_choices.map(p=>`<button type="button" class="pet-mini-btn warn" data-act="jump-grow" data-id="${n(p.id)}"><span data-loc="raw">${esc(p.name)}${p.pending_rank_name?`（${esc(p.pending_rank_name)}）`:''}</span></button>`).join('')}<span class="pet-dim">${L('不选无法继续突破','Choose before next breakthrough')}</span></div>`);
 }
 if(n(ov.touch_gain)>0){
  const tList=al.touch_ready||[],total=n(al.touch_ready_total);
  if(total>0){
   lines.push(`<div class="pet-notice-line"><b>${L('本月可摸 +'+n(ov.touch_gain)+' 好感（'+total+' 只）：','Pet for +'+n(ov.touch_gain)+' affinity this month ('+total+' pets):')}</b>${tList.slice(0,5).map(t=>{
     const resName=(rows.meta.texts&&rows.meta.texts.residence)||L('灵栖苑','Spirit Residence');
     const where=t.owned?resName:(t.location||L('当前位置','Current location'));
     return `<button type="button" class="pet-mini-btn" data-act="touch-info" data-id="${n(t.id)}" title="${esc(where)}"><span data-loc="raw">${esc(t.name)}·${esc(where)}</span></button>`;
   }).join('')}${total>5?`<button type="button" class="pet-mini-btn link" data-act="toggle-touch">${ui.showTouchAll?L('收起','Collapse'):L('全部 '+total+' 只','All '+total)}</button>`:''}</div>`);
   if(ui.showTouchAll){
    const allTouch=Object.keys(states(rows)).map(k=>states(rows)[k]).filter(s=>s.touch&&s.touch.can).sort((a,b)=>a.name.localeCompare(b.name,'zh-CN'));
    const tTexts=rows.meta.texts||{};
    const homeWhere=(tTexts.residence||L('灵栖苑','Spirit Residence'))+(tTexts.go_home?(' · '+tTexts.go_home):'');
    lines.push(`<div class="pet-touch-all">${allTouch.map(t=>{const dest=t.owned?homeWhere:(t.location||L('当前位置','Current location'));return `<div class="pet-touch-item"><span>${esc(t.name)}${t.owned?L('（已结契）',' (bonded)'):''}</span><span class="pet-dim"><span>${L('前往 ','Go to ')}</span><span data-loc="raw">${esc(dest)}</span><span>${L(' 抚摸',' to pet')}</span></span></div>`}).join('')}</div>`);
   }
  }else{
   lines.push(`<div class="pet-notice-line dim">${L('本月灵兽抚摸好感奖励均已领取（或暂无可触摸灵兽）。','Pet affinity rewards already claimed this month (or no beasts available to pet).')}</div>`);
  }
 }
 if(!lines.length)return '';
 return `<div class="pet-notice">${lines.join('')}</div>`;
}

function lockedGuideHtml(rows){
 const u=rows.unlock||{};
 return `<div class="pet-locked-card">
  <div class="pet-locked-title">${L('灵宠功能尚未开启','Pet feature not unlocked yet')}</div>
  <div class="pet-locked-desc">${L('开启方式：与第一只灵兽结契，或完成灵宠引导任务','Unlock: bond your first spirit beast, or complete the pet guide quest')}${u.quest_name?`${L('「',' “')}${rawText(u.quest_name)}${L('」','”')}`:''}${u.quest_location?`<span>${L('（前往 ',' (go to ')}</span>${rawText(u.quest_location)}<span>${L(' 触发）',')')}</span>`:''}<span>${L('。','.')}</span></div>
  ${u.quest_objective?`<div class="pet-dim"><span>${L('任务目标：','Objective: ')}</span><span>${esc(u.quest_objective)}</span><span>${L('（当前状态：',' (status: ')}</span><span>${esc(u.quest_state||L('未接取','Not accepted'))}</span><span>${L('）',')')}</span></div>`:''}
  <div class="pet-locked-actions">
   <button type="button" class="pet-btn primary" data-act="goto-dex">${L('先去结契图鉴看灵宠位置和信物','Check pet locations and tokens in Bond Guide first')}</button>
  </div>
 </div>`;
}

function renderFull(){
 const box=$('pet');
 if(!box||!DATA_REF)return;
 const m=DATA_REF.modules.pet;
 const rows=m.rows||{};
 const stTab=ui.sub;
 let body='';
 if(stTab==='grow'){
  const unLocked=rows.overview&&rows.overview.unlocked;
  body=growNoticesHtml(rows);
  if(!unLocked){
   body+=lockedGuideHtml(rows);
  }
  body+=`<div class="pet-split" id="pet-grow-split">
    <div class="pet-list-col">
     <div class="pet-list-head"><span>${L('我的灵宠','My pets')}</span><label class="pet-check"><input type="checkbox" id="pet-only-team"${ui.growOnlyTeam?' checked':''}>${L('只看随行','Following only')}</label></div>
     <div id="pet-grow-list">${growListHtml(rows)}</div>
    </div>
    <aside class="pet-detail-col" id="pet-grow-detail"></aside>
   </div>`;
 }else if(stTab==='dex'){
  body=dexToolbarHtml(rows)+`<div id="pet-dex-body">${dexBodyHtml(rows)}</div>`;
 }else{
  body=talentViewHtml(rows);
 }
 box.innerHTML=sourceHtml(m)
  +topBarHtml(stTab,rows)
  +body;
 if(stTab==='grow'){
  refreshGrowSelection(rows,false);
 }
 bindEvents(box,rows);
}

function refreshGrowSelection(rows,keepFocus){
 const ids=ui.growOnlyTeam?(rows.owned_order||[]).filter(id=>{const s=getState(rows,id);return s&&s.deployed}):(rows.owned_order||[]);
 if(!ids.some(id=>n(id)===n(ui.growSel)))ui.growSel=ids.length?n(ids[0]):0;
 const st=getState(rows,ui.growSel);
 const detail=$('pet-grow-detail');
 if(detail)detail.innerHTML=growDetailHtml(st);
 const listBox=$('pet-grow-list');
 if(listBox){
  listBox.querySelectorAll('.pet-row').forEach(el=>{
   el.classList.toggle('on',n(el.getAttribute('data-sel'))===n(ui.growSel));
  });
 }
 save();
}

function refreshDexBody(rows){
 const body=$('pet-dex-body');
 if(body)body.innerHTML=dexBodyHtml(rows);
 save();
}

function bindEvents(box,rows){
 // 事件委托绑定在根容器：局部 innerHTML 更新不会丢失监听，也不会导致列表重排或页面回滚。
 box.onclick=function(ev){
  const el=ev.target.closest('button, .pet-row, .pet-subbtn');
  if(!el||!box.contains(el))return;
  if(el.hasAttribute('data-sub')){
   ui.sub=el.getAttribute('data-sub');save();renderFull();return;
  }
  const act=el.getAttribute('data-act');
  if(act==='goto-dex'){
   Object.assign(ui,{sub:'dex',status:'unowned',q:'',effect:'',elem:'',species:'',quality:''});
   save();renderFull();return;
  }
  if(act==='jump-grow'){
   ui.sub='grow';ui.growOnlyTeam=false;ui.growSel=n(el.getAttribute('data-id'));save();renderFull();return;
  }
  if(act==='touch-info'){
   // 抚摸条目：切到图鉴按「本月可摸」过滤并选中点击的那只（清掉其它筛选避免目标被滤掉）
   ui.sub='dex';ui.status='touch';ui.q='';ui.effect='';ui.elem='';ui.species='';ui.quality='';
   if(el.getAttribute('data-id'))ui.dexSel=n(el.getAttribute('data-id'));
   save();renderFull();return;
  }
  if(act==='toggle-touch'){
   ui.showTouchAll=!ui.showTouchAll;save();renderFull();return;
  }
  if(act==='reset-dex'){
   Object.assign(ui,{q:'',effect:'',status:'',elem:'',species:'',quality:''});save();renderFull();return;
  }
  if(el.hasAttribute('data-sel')){
   const id=n(el.getAttribute('data-sel')),pane=el.getAttribute('data-pane');
   if(pane==='grow'){
    ui.growSel=id;
    refreshGrowSelection(rows,true);
   }else{
    ui.dexSel=id;
    const st=getState(rows,id);
    const det=$('pet-dex-detail');
    if(det)det.innerHTML=dexDetailHtml(st);
    box.querySelectorAll('#pet-dex-list .pet-row').forEach(r=>{
     r.classList.toggle('on',n(r.getAttribute('data-sel'))===id);
    });
    save();
   }
  }
 };
 const qEl=$('pet-dex-q');
 if(qEl)qEl.oninput=function(){
  ui.q=qEl.value;
  refreshDexBody(rows);
 };
 const bindSelect=(id,key)=>{
  const s=$(id);
  if(s)s.onchange=function(){ui[key]=s.value;save();renderFull()};
 };
  bindSelect('pet-effect','effect');
  bindSelect('pet-status','status');
  bindSelect('pet-elem','elem');
  bindSelect('pet-species','species');
  bindSelect('pet-quality','quality');
  bindSelect('pet-dis-filter','dispatchFilter');
  const advEl=$('pet-adv');
  if(advEl)advEl.ontoggle=function(){ui.advOpen=advEl.open;save()};
 const onlyTeam=$('pet-only-team');
 if(onlyTeam)onlyTeam.onchange=function(){
  ui.growOnlyTeam=onlyTeam.checked;save();
  const split=$('pet-grow-split');
  if(split){
   const listBox=$('pet-grow-list');
   if(listBox)listBox.innerHTML=growListHtml(rows);
   refreshGrowSelection(rows,true);
  }
 };
}

window.PROGRESS_VIEWS=window.PROGRESS_VIEWS||{};
window.PROGRESS_VIEWS['pet']=function(DATA){
 DATA_REF=DATA;
 renderFull();
};
})();
