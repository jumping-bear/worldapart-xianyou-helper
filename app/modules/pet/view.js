/* 灵宠：培养与随行 / 结契图鉴 / 御兽天赋与灵宠派遣。 */
(function(){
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
// combatGrade(S/SR/SSR) 只是内部灵技倍率档位，游戏 UI 不展示，不再作为品质徽章冒充。
function qualityBadge(st){
 const q=st.quality_name||'';
 if(!q||q==='未识别品质')return `<span class="pet-badge">${esc(q||'未识别品质')}</span>`;
 return `<span class="pet-badge g-qual">${rawText(q)}</span>`;
}
function elemBadge(st){
 const none=st.element<=0;
 return `<span class="pet-badge ${none?'g-none':'g-elem'}">${esc(st.element_name||'未识别属性')}</span>`;
}

// 功效/用途搜索：命中数实时从当前快照计算，0 命中的功效不放进下拉框。
const EFFECT_GROUPS=[
 {key:'heal',label:'回血 / 护盾续航',words:['恢复','回复','护盾','治疗']},
 {key:'atk',label:'增伤 / 攻击强化',words:['伤害加成','增伤','攻击提高','攻击力提高']},
 {key:'crit',label:'暴击强化',words:['暴击']},
 {key:'def',label:'减伤 / 防御',words:['伤害减免','防御提高','伤害降低','减伤']},
 {key:'status',label:'异常 / 属性附加',words:['藤毒','中毒','灼烧','霜露','雷煞','异常']},
 {key:'speed',label:'速度 / 灵力上限',words:['速度提高','灵力上限']},
 {key:'break',label:'削韧 / 破韧',words:['削韧','破韧']}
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
 const cut=base>need?` <span class="pet-dim">（原 ${base}）</span>`:'';
 return `<div class="pet-cost-item ${cls}"><span class="pet-cost-name">${rawText(cost.name,esc('未识别物品'))}</span><b>${have} / ${need}</b>${cut}</div>`;
}

function activeBlockHtml(st,isOwned){
 const a=st.active||{},na=st.next_active;
 const diffNext=na&&na.desc&&na.desc!==a.desc;
 const matchedNames=new Set(ui.sub==='dex'&&ui.effect?allMatchNames(st):[]);
 const mCls=matchedNames.has(a.name)?' match':'';
 return `<section class="pet-sec">
  <div class="pet-sec-head"><span>主动灵技</span><small>随等阶自动升级 · 随行即生效</small></div>
  <div class="pet-skill-box${mCls}">
   <div class="pet-skill-name">${esc(a.name||'未识别技能')}${!isOwned?'<span class="pet-dim-inline">（初始预览）</span>':''}</div>
   <div class="pet-skill-desc">${rawText(a.desc,esc('暂无描述'))}</div>
   ${diffNext?`<div class="pet-next-preview"><span>突破至${esc(st.next&&st.next.to_rank_name?st.next.to_rank_name:'下一等阶')}后：</span>${rawText(na.desc)}</div>`:''}
  </div>
 </section>`;
}

function passiveBlockHtml(st){
 const meta=tMeta(DATA_REF.modules.pet.rows);
 const texts=meta.texts||{};
 const cfg=(meta.pets||[]).find(p=>n(p.id)===n(st.id))||{};
 const matchedNames=new Set(ui.sub==='dex'&&ui.effect?allMatchNames(st):[]);
 const reviewHint=texts.skill_review_hint||'重选本阶被动不消耗材料，不改变等阶与培养进度。';
 let cards='';
 (st.slots||[]).forEach((slot,idx)=>{
  let badge='';
  if(slot.pending)badge=`<span class="pet-badge g-warn">待领悟 · 请二选一</span>`;
  else if(slot.unlocked)badge=`<span class="pet-badge g-ok">${slot.can_reselect?'已领悟 · 可免费重选':'已领悟'}</span>`;
  else badge=`<span class="pet-badge">${esc(slot.open_label||'未解锁')}</span>`;

  const opts=(slot.options||[]).map((op,oi)=>{
   const letter=oi===0?'A':'B';
   const selCls=op.selected?' selected':'';
   const matchCls=matchedNames.has(op.name)?' match':'';
   const lockCls=slot.unlocked?'':' preview';
   const tag=op.selected?`<span class="pet-opt-tag ok">当前已选</span>`
     :(op.conflict?`<span class="pet-opt-tag dup" title="${esc(texts.already_equipped||'已装备')}：同名被动不能装在两个槽位">其它槽已装</span>`:'');
   return `<div class="pet-opt${selCls}${matchCls}${lockCls}">
     <div class="pet-opt-head"><span class="pet-opt-letter">${letter}</span><b>${esc(op.name)}</b>${tag}</div>
     <div class="pet-opt-desc">${rawText(op.desc)}</div>
   </div>`;
  }).join('');

  let hint='';
  if(!slot.unlocked){
   const fmt=texts.train_unlock_fmt||'突破至{0}，解锁本阶被动灵技及对应槽位。';
   hint=`<div class="pet-slot-hint">${esc(fmt.replace('{0}',slot.rank_name))}<span>（下方为二选一预览）</span></div>`;
  }else if(slot.can_reselect){
   hint=`<div class="pet-slot-hint ok-hint">${esc(texts.skill_switch_hint||'重选本阶被动不消耗材料')}</div>`;
  }else if(slot.can_choose){
   hint=`<div class="pet-slot-hint warn-hint">突破已完成，请回游戏内选择本阶被动（不选无法继续突破）。</div>`;
  }
  cards+=`<div class="pet-slot">
     <div class="pet-slot-head"><span>${cfgText(slot.rank_name)}<span> · 被动槽 ${idx+1}</span></span>${badge}</div>
    ${hint}
    <div class="pet-opts">${opts}</div>
  </div>`;
 });
 return `<section class="pet-sec">
  <div class="pet-sec-head"><span>被动灵技</span><small><span>${esc(reviewHint)}</span> <span>同名被动不可重复装备到多个槽。</span></small></div>
  ${cards||'<div class="pet-empty">暂无被动灵技配置。</div>'}
 </section>`;
}

function detailHeaderHtml(st,subSuffix){
 const bits=[];
 if(st.race)bits.push(`<span>种族 ${cfgText(st.race)}</span>`);
 if(st.species_name)bits.push(`<span>种类 ${cfgText(st.species_name)}</span>`);
 if(st.intimacy!==null&&st.intimacy!==undefined)bits.push(`<span>好感 ${n(st.intimacy)}</span>`);
 const flags=[];
 if(st.owned){
  flags.push(st.deployed?`<span class="pet-badge g-ok">${esc((stMetaTexts().equip_follow)||'随行')}</span>`:'<span class="pet-badge">未随行</span>');
  flags.push(`<span class="pet-badge ${st.is_max_open?'':'g-info'}"><span>等阶：${cfgText(st.rank_name)}</span>${st.is_max_open?'<span>（当前满阶）</span>':''}</span>`);
 }else{
  const cs=st.contract?st.contract.state:'';
  let lbl={ready:'信物已齐 · 可结契',missing:'缺结契信物',owned:'已结契',locked:'灵宠功能未开启',invalid:'暂不可结契'}[cs]||'';
  if(cs==='ready'&&!st.present)lbl='信物已齐 · 灵兽未在场';
  flags.push(`<span class="pet-badge ${cs==='ready'&&st.present?'g-ok':(cs==='missing'?'g-warn':'')}">${esc(lbl)}</span>`);
 }
 return `<div class="pet-detail-head">
  <div class="pet-detail-title"><b>${esc(st.name)}</b>${qualityBadge(st)}${elemBadge(st)}${flags.join('')}</div>
  <div class="pet-detail-sub">${bits.join(' · ')}${subSuffix||''}</div>
 </div>`;
}
function stMetaTexts(){
 const r=DATA_REF&&DATA_REF.modules&&DATA_REF.modules.pet&&DATA_REF.modules.pet.rows;
 return (r&&r.meta&&r.meta.texts)||{};
}

function growDetailHtml(st){
 if(!st)return '<div class="pet-empty">选择左侧一只已结契灵宠查看详情。</div>';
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
    <div class="pet-sec-head"><span>培养突破至 ${esc(next.to_rank_name)}</span>${next.all_enough?'<span class="pet-badge g-ok">材料已够，回游戏内培养</span>':'<span class="pet-badge g-warn">材料不足</span>'}</div>
    <div class="pet-costs">${itemsLines}</div>
    ${routeSet.length?`<div class="pet-routes"><span>材料来源：</span>${rawText(routeSet.join('、'))}</div>`:''}
    ${next.waiver>0?`<div class="pet-slot-hint">灵犀渐通已激活：突破时 ${n(next.waiver)}% 概率免除突破道具（凝华露仍需消耗），上方按未触发减免展示。</div>`:''}
   </section>`;
  }else{
   nextHtml=`<section class="pet-sec pet-train">
    <div class="pet-sec-head"><span>培养状态</span><span class="pet-badge">${esc(st.rank_name)}</span></div>
    <div class="pet-train-note">${esc(next.label||'')}</div>
   </section>`;
  }
 }
 const memHtml=st.memory_count?`<details class="pet-mem">
   <summary>结缘往事（${n(st.memory_count)} 条${st.memory_stats&&st.memory_stats.length?' · '+esc(st.memory_stats.join('，')):''}）</summary>
   <div class="pet-mem-body">
    <div class="pet-dim">与灵宠摸头、结契、升阶自动记入往事，也会写入 AI 记忆。未结契的灵兽同样能摸头领好感。</div>
    ${(st.memories||[]).map(m=>`<div class="pet-mem-line" data-loc="raw">· ${esc(m.text)}</div>`).join('')}
   </div>
 </details>`:'';

 const gainN=n((DATA_REF.modules.pet.rows.overview||{}).touch_gain);
 const tTexts=stMetaTexts();
 const residenceName=tTexts.residence||'灵栖苑';
 const homeTip=st.owned?`<div class="pet-quick-meta" title="结契后原出没地「${esc(st.location||'原地')}」可能不再出现；若正处于相关任务中也可能在任务点出现。"><span class="pet-badge g-info">互动去处：${esc(residenceName)}${tTexts.go_home?`（${esc(tTexts.go_home)}）`:''}</span>${st.touch&&st.touch.label?`<span class="pet-badge ${st.touch.can?'g-ok':''}">抚摸${st.touch.can?'可领 +'+gainN+' 好感':esc(st.touch.label)}</span>`:''}</div>`:'';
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
 if(a.is_currency){
  parts.push(`<div class="pet-acq-note">灵石为游戏通用货币，当前持有 <b>${n(c.have)}</b> / 需要 ${n(c.need)}。</div>`);
  return parts.join('');
 }
 const demandHead=a.demand_total>0?`<div class="pet-acq-head">索要<span class="pet-dim">需该角色好感达标，满足条件必得且成功后扣等额好感${a.use_limit>0?` · ${cycleTxt}每角色限 ${n(a.use_limit)} 次`:''} · 你当前${esc(a.player_layer_label)}，索要折算系数 ${n(a.mult)}%${n(a.discount_pct)>0?`（天赋另减 ${n(a.discount_pct)}%）`:''}</span></div>`:'';
 if(a.buy&&a.buy.length){
  parts.push(`<div class="pet-acq-block">
   <div class="pet-acq-head">交易购买<span class="pet-dim">货架/交易面板可见</span></div>
   ${a.buy.map(b=>`<div class="pet-acq-row"><span class="pet-acq-who">${esc(b.name)}<small>${esc(b.where||'')}</small></span><span class="pet-acq-val"><span>${esc(b.mode_label)}</span><span> · 存货 ${n(b.count)}${n(b.price)>0?` · 参考 ${n(b.price)} 灵石/个`:''}</span></span>${(b.cond_msgs||[]).map(m=>`<div class="pet-acq-cond">条件：${esc(m)}</div>`).join('')}</div>`).join('')}
   ${n(a.buy_total)>a.buy.length?`<div class="pet-acq-more">另有 ${n(a.buy_total)-a.buy.length} 位角色货架/交易中也有此物</div>`:''}
  </div>`);
 }
 if(a.demand&&a.demand.length){
  const labelMap={ready:'现在可索要',layer:'修为不足',cap:'超好感上限',no_uses:'次数已用完',affinity:'好感不足'};
  parts.push(`<div class="pet-acq-block">
   ${demandHead}
   ${a.demand.map(d=>`<div class="pet-acq-row ${d.can_now?'ok':''}">
     <span class="pet-acq-who">${esc(d.name)}<small>${esc(d.where||'')}</small></span>
     <span class="pet-acq-val">好感 ${n(d.intimacy)} / 需 ${n(d.cost)}${d.status_code==='affinity'?`（差 ${n(d.gap)}）`:''} · 扣 ${n(d.cost)}</span>
     <span class="pet-acq-state ${d.can_now?'ok':(d.status_code==='affinity'?'warn':'')}"><span>${esc(labelMap[d.status_code]||'')}</span><span>${d.can_now?`（扣后剩 ${n(d.after)}）`:''}${d.status_code==='layer'?`（需你达 ${esc(a.req_layer_label||'对应境界')}）`:''}${d.status_code==='no_uses'?`（${cycleTxt}剩 ${n(d.rem_uses)} 次）`:''}</span></span>
   </div>`).join('')}
   ${n(a.demand_total)>a.demand.length?`<div class="pet-acq-more">另有 ${n(a.demand_total)-a.demand.length} 位角色身上有货（好感达 ${n(a.unit_cost)} 即可索要）</div>`:''}
  </div>`);
 }
 if(a.steal&&a.steal.length){
  parts.push(`<div class="pet-acq-block pet-acq-steal">
   <div class="pet-acq-head">偷窃<span class="pet-dim">不扣好感，成功率与是否致命到「NPC物品」页搜角色名查</span></div>
   <div class="pet-acq-row"><span class="pet-acq-who">${a.steal.slice(0,4).map(s=>esc(s.name)).join('、')}</span><span class="pet-acq-val">身上有货</span></div>
   ${n(a.steal_total)>4?`<div class="pet-acq-more">另有 ${n(a.steal_total)-4} 位角色身上有货</div>`:''}
  </div>`);
 }
 if(a.quests&&a.quests.length){
  parts.push(`<div class="pet-acq-block">
   <div class="pet-acq-head">任务奖励</div>
   ${a.quests.map(q=>`<div class="pet-acq-row"><span class="pet-acq-who">「${esc(q.name)}」</span><span class="pet-acq-val">${q.obj?esc(q.obj)+' · ':''}${esc(q.state)}</span></div>`).join('')}
  </div>`);
 }
 if(a.is_common&&a.tournament_range){
  parts.push(`<div class="pet-acq-note">比武大会（天宗论剑）名次奖励每次可获 ${n(a.tournament_range[0])}~${n(a.tournament_range[1])} 枚${a.req_layer_label?`；索要则需你达 ${esc(a.req_layer_label)} 且好感 ≥${n(a.unit_cost)}`:''}。</div>`);
 }
 const routeText=c.routes&&c.routes.length?c.routes.join('、'):'';
 if(routeText)parts.push(`<div class="pet-routes"><span>官方来源：</span>${rawText(routeText)}</div>`);
 return parts.join('');
}

function dexDetailHtml(st){
 if(!st)return '<div class="pet-empty">选择左侧一只灵宠查看结契与培养详情。</div>';
 let detailSubSuffix='';
 const c=st.contract||{};
 let contractHtml='';
 if(!st.owned){
  const badgeMap={
   ready:'<span class="pet-badge g-ok">背包信物已够 · 可直接去结契</span>',
   missing:'<span class="pet-badge g-warn">信物不足</span>',
   locked:'<span class="pet-badge g-warn">灵宠功能未开启</span>',
   invalid:'<span class="pet-badge">结契配置未就绪</span>'
  };
  const haveLack=Math.max(0,n(c.need)-n(c.have));
  const cNode=(DATA_REF.modules.pet.rows.talent_nodes||[]).find(nd=>(nd.effects||[]).some(e=>e.kind==='contract_reduction'));
  const redNote=c.reduced?`<div class="pet-slot-hint ok-hint">已享御兽${cNode&&cNode.name?`「${esc(cNode.name)}」`:'天赋'}减免：${esc(c.item_name)}少耗 ${n(c.raw_need)-n(c.need)} 个（原需 ${n(c.raw_need)}）。</div>`:'';
  const locShort=st.cur_location?('当前：'+st.cur_location)
    :((st.init_spaces&&st.init_spaces.length)?('出没：'+st.init_spaces[0]):'位置：未识别地点');
  detailSubSuffix=' · <span>'+esc(locShort)+'</span>';
  const qs=(st.quests||[]).filter(q=>q.name);
  const qsHtml=qs.length?`<div class="pet-quest-line">关联任务：${qs.map(q=>`<span class="pet-q-chip ${q.active?'act':(q.state==='已完成'?'done':'')}"><span>${esc(q.name)}</span><span> · ${esc(q.state)}</span></span>`).join('')}</div>`:'';

  contractHtml=`<section class="pet-sec pet-contract-box">
   <div class="pet-sec-head"><span>结契指引</span>${badgeMap[c.state]||''}</div>
   <div class="pet-costs contract">
    <div class="pet-cost-item ${c.enough?'ok':'lack'}">
     <span class="pet-cost-name">${rawText(c.item_name)}<small class="pet-dim-inline">${c.type_name?esc(c.type_name):''}</small></span>
     <b>${n(c.have)} / ${n(c.need)}</b>
     ${c.state==='missing'?`<span class="pet-lack">还差 ${haveLack}</span>`:''}
    </div>
   </div>
   ${redNote}
   ${qsHtml}
   ${acqHtml(c.acq,c)}
   ${!st.present?`<div class="pet-slot-hint warn-hint">${st.not_activated?'该灵兽尚未登场，登场前无法结契或领抚摸好感。':'该灵兽当前不在世界激活列表中，可能与任务阶段有关。'}</div>`:''}
  </section>`;
 }else{
  return growDetailHtml(st);
 }
 const touchNote=st.touch&&st.touch.label?`<div class="pet-touch-note ${st.touch.can?'ok':''}">抚摸好感：${esc(st.touch.label)}（每只每周期 +${n((DATA_REF.modules.pet.rows.overview||{}).touch_gain)} 好感，无需结契，可在上方位置直接抚摸）</div>`:'';
 const memHtml=st.memory_count?`<details class="pet-mem">
   <summary>结缘往事（${n(st.memory_count)} 条）</summary>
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
   <div>${ui.growOnlyTeam?'当前没有随行的灵宠。':'还没有结契的灵宠。'}</div>
   <button type="button" class="pet-btn primary" data-act="goto-dex">去结契图鉴挑一只</button>
  </div>`;
 }
 return list.map(id=>{
  const st=getState(rows,id);
  if(!st)return '';
  let tag='';
  if(st.pending_rank>0)tag='<span class="pet-tag-mini warn">选被动</span>';
  else if(st.next&&st.next.state==='available'&&st.next.all_enough)tag='<span class="pet-tag-mini ok">可突破</span>';
  else if(st.is_max_open)tag='<span class="pet-tag-mini">满阶</span>';
  else tag='<span class="pet-tag-mini">培养中</span>';
  const teamTag=st.deployed?'<span class="pet-tag-mini ok">随行</span>':'';
  const on=n(ui.growSel)===n(id)?' on':'';
   const statusTxt=st.pending_rank?'待选被动':(tag?tag.replace(/<[^>]+>/g,''):'');
   return `<div class="pet-row pet-row-compact${on}" data-sel="${n(id)}" data-pane="grow">
     <div class="pet-row-top"><b>${esc(st.name)}</b><span class="pet-qual-txt">${cfgText(st.quality_name)}</span><span class="pet-elem-txt">${cfgText(st.element_name)}</span>${teamTag}<span class="pet-row-right ${st.pending_rank?'warn':''}">${cfgText(st.rank_name)}${statusTxt?`<span> · ${esc(statusTxt)}</span>`:''}</span></div>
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
 let html=`<option value="">全部用途（搜索名称或功效）</option>`;
 EFFECT_GROUPS.forEach(g=>{
  let cnt=0;
  (meta.pets||[]).forEach(cfg=>{if(matchEffect(meta,cfg,g.key).hit)cnt++});
  if(cnt<=0)return; // 0 命中的功效自动隐藏
  const sel=ui.effect===g.key?' selected':'';
  html+=`<option value="${esc(g.key)}"${sel}>${esc(g.label)}（${cnt}）</option>`;
 });
 return html;
}

function dexToolbarHtml(rows){
 const meta=tMeta(rows);
 const elems=[];
 (meta.pets||[]).forEach(cfg=>{
  const id=n(cfg.element);
  const raw=(meta.elements||{})[String(id)];
  const nm=raw|| (id===0?'无属性':'未识别属性');
  if(nm&&!elems.includes(nm))elems.push(nm);
 });
 const species=Object.keys(meta.species_names||{}).sort((a,b)=>n(a)-n(b));
 const qualities=Object.keys(meta.quality_names||{}).sort((a,b)=>n(a)-n(b));
 const opt=(val,label,cur)=>`<option value="${esc(val)}"${String(cur)===String(val)?' selected':''}>${esc(label)}</option>`;
 const advCount=(ui.species?1:0);
 const anyFilter=(ui.q||ui.effect||ui.status||ui.elem||ui.species||ui.quality)?'<button type="button" class="pet-btn pet-reset-inline" data-act="reset-dex">重置筛选</button>':'';
 return `<div class="pet-dex-tools">
    <input type="text" id="pet-dex-q" class="pet-input grow" placeholder="搜索灵宠 / 信物 / 地点 / 技能（如「暴击」「水」「霜露」）" value="${esc(ui.q||'')}" autocomplete="off">
    <select id="pet-effect" class="pet-select">${effectOptionsHtml(rows)}</select>
   </div>
   <div class="pet-dex-tools sub">
    <select id="pet-status" class="pet-select">
     ${opt('','全部状态',ui.status)}${opt('ready','信物已齐可结契',ui.status)}${opt('unowned','未结契',ui.status)}${opt('owned','已结契',ui.status)}${opt('touch','本月可摸领好感',ui.status)}
    </select>
    <select id="pet-quality" class="pet-select">
     ${opt('','全部品质',ui.quality)}${qualities.map(q=>opt(q,meta.quality_names[q],ui.quality)).join('')}
    </select>
    <select id="pet-elem" class="pet-select">
     ${opt('','全部五行',ui.elem)}${elems.map(e=>opt(e,e,ui.elem)).join('')}
    </select>
    ${anyFilter}
    <details class="pet-adv" id="pet-adv" ${(advCount||ui.advOpen)?'open':''}>
     <summary>更多筛选${advCount?`（${advCount}）`:''}</summary>
     <div class="pet-adv-body">
      <label>种类 <select id="pet-species" class="pet-select">${opt('','全部种类',ui.species)}${species.map(s=>opt(s,meta.species_names[s],ui.species)).join('')}</select></label>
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
  if(st.owned)tag='<span class="pet-tag-mini info">已结契</span>';
  else if(cs==='ready')tag='<span class="pet-tag-mini ok">可结契</span>';
  else if(cs==='missing')tag='<span class="pet-tag-mini warn">缺信物</span>';
  else tag='<span class="pet-tag-mini">未开启</span>';
  const on=n(ui.dexSel)===n(st.id)?' on':'';
  const effLine=effNames.length?`<div class="pet-row-hit"><span>命中：</span>${rawText(effNames.slice(0,3).join('、'))}</div>`:'';
  return `<div class="pet-row${on}" data-sel="${n(st.id)}" data-pane="dex">
     <div class="pet-row-top"><b>${esc(st.name)}</b><span class="pet-qual-txt">${cfgText(st.quality_name)}</span><span class="pet-elem-txt">${cfgText(st.element_name)}</span>${tag}</div>
    <div class="pet-row-sub">${esc(st.contract.item_name)} ×${n(st.contract.need)}${st.owned?` · ${esc(st.rank_name)}`:` · 持 ${n(st.contract.have)}`}</div>
    ${effLine}
  </div>`;
 }).join(''):'<div class="pet-empty">没有符合当前筛选的灵宠。</div>';
 const sel=getState(rows,ui.dexSel);
 return `<div class="pet-count-line">显示 ${list.length} / ${n((rows.overview||{}).pet_total)} 只灵宠${ui.effect||ui.q?'（含用途匹配）':''}</div>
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
  const preNames=(nd.pre||[]).map(pid=>nodeMap[n(pid)]?(nodeMap[n(pid)].name||'未识别天赋'):'未识别天赋');
  const stBadge=nd.learned?'<span class="pet-badge g-ok">已领悟</span>'
   :(!nd.pre_met?'<span class="pet-badge g-warn">前置未满足</span>'
    :'<span class="pet-badge">未领悟</span>');
  const limited=nascentLocked&&evolvedName&&String(nd.desc||'').includes(evolvedName);
  const limTip=limited?`<div class="pet-node-limit">当前版本受限：${esc(evolvedName)}突破未开放，化形相关效果暂难达成；其他不受影响的词条仍正常生效。</div>`:'';
  return `<div class="pet-tnode${nd.learned?' learned':(nd.pre_met?' can':'')}">
   <div class="pet-tnode-head"><b>${esc(nd.name||'未识别天赋')}</b>${stBadge}</div>
   <div class="pet-tnode-meta">消耗 ${n(nd.cost)} 点${preNames.length?` · 前置：${esc(preNames.join('、'))}`:' · 起始节点'}</div>
   <div class="pet-tnode-desc">${rawText(nd.desc)}</div>
   ${limTip}
  </div>`;
 }
 const trunkHtml=trunks.length?`<div class="pet-tband pet-trunk-band">
   <div class="pet-tband-label">共同前置主干（先按顺序点完下方 ${trunks.reduce((s,t)=>s+t.length,0)} 个节点，再分分支）</div>
   <div class="pet-tband-grid" style="grid-template-columns:repeat(${maxLaneLen},minmax(0,1fr))">${trunks.map(t=>t.map(renderTNode).join('')).join('')}</div>
  </div>`:'';
 const lanesHtml=laneRows.map((lane,idx)=>{
  const autoTitle=`分支 ${idx+1}：${(lane[0]&&lane[0].name)||''}${lane.length>1?(' → '+((lane[lane.length-1]&&lane[lane.length-1].name)||'')):''}`;
  return `<div class="pet-tband pet-lane-band">
   <div class="pet-tband-label">${esc(autoTitle)}</div>
   <div class="pet-tband-grid" style="grid-template-columns:repeat(${maxLaneLen},minmax(0,1fr))">${lane.map(renderTNode).join('')}</div>
  </div>`;
 }).join('');
 const bandsHtml=trunkHtml+lanesHtml;

 // 灵宠派遣部分
 const uNode=info.unlockNode;
 let dispatchUnlockText='';
 if(uNode){
  const totalNeed=chainCostTo(uNode.id,nodes);
  dispatchUnlockText=rows.perks.dispatch_unlock
   ?`已领悟「${uNode.name}」，飞舟台「灵宠」派遣已开放。`
   :`尚未领悟「${uNode.name}」：沿前置链全部点满需累计 ${totalNeed} 点（该节点本身 ${n(uNode.cost)} 点）。`;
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
    const whoExtra=nd.type==='who'?(ownedList.some(p=>n(p.id)===n(nd.npc))?'<span class="pet-dim-inline">（已结契）</span>':'<span class="pet-dim-inline">（未结契）</span>'):'';
    const icon=hit?'✓':'○';
    const tip=nd.must
     ?(hit?mustTxt+'词条：推荐小队已满足（不满足则不能出发）':mustTxt+'词条：不满足则不能出发，推荐小队暂未满足')
     :(hit?'加成词条：推荐小队已满足':'加成词条：不影响出发，推荐小队暂未满足');
    const mustTag=nd.must?`<span class="pet-need-must">${esc(mustMark)}</span>`:'';
    return `<span class="pet-need-chip ${cls}" title="${esc(tip)}">${icon}${mustTag}<span>${esc(nd.label)}</span>${whoExtra}</span>`;
   }).join('');
   const teamTxt=m.best&&m.best.length
    ?`推荐小队（${m.best.length}只）：<b>${esc(m.best.map(p=>p.name).join('、'))}</b><span> · 满足词条 ${n(m.fitCount)}/${n(m.total)}${m.mustTotal>0?` · ${esc(mustTxt)}词条 ${n(m.mustFit)}/${n(m.mustTotal)}`:''}</span>`
    :(ownedList.length?`已结契灵宠不足最低编队人数（需 ${Math.max(1,n(r.crew_min)||crewDef.min)} 只）`:'尚未结契灵宠，先参考下方词条去收集');
   const itemName=(id)=>{const it=(rows.meta.items||{})[String(id)]||{};return it.name||'未识别物品'};
   const showTxt=(r.show||[]).map(itemName).join('、');
   const rareTxt=(r.rare||[]).map(itemName).join('、');
   const cm=Math.max(1,n(r.crew_min)||crewDef.min);
   const fullMark=m.best&&m.best.length>=cm&&m.fitCount===m.total?'<span class="pet-badge g-ok">当前可全词条满足</span>':'';
   const cmax=Math.max(cm,n(r.crew_max)||crewDef.max);
   return `<div class="pet-dispatch-card">
    <div class="pet-dispatch-head"><b>${esc(r.name)}</b><span class="pet-dim">编队 ${cm}~${cmax} 只</span>${fullMark}</div>
   <div class="pet-dispatch-needs">${needsHtml||'<span class="pet-dim">无额外词条</span>'}</div>
    <div class="pet-dispatch-team">${teamTxt}</div>

   ${showTxt?`<div class="pet-dispatch-reward"><span>产出参考：</span>${rawText(showTxt)}${rareTxt?`<span> · 稀有预览：</span>${rawText(rareTxt)}`:''}</div>`:''}
  </div>`;
 }).join(''):'<div class="pet-empty">没有符合筛选的灵宠差事。</div>';

 return `<div class="pet-talent-intro">
   <div><b>${esc(tp.name||'御兽道途')}</b><span class="pet-dim"> · ${esc(tp.desc||'')}</span></div>
   <div class="pet-dim">状态说明来自游戏配置，点选与加点请回游戏内天赋页操作。</div>
  </div>
  ${bandsHtml}
  <section class="pet-sec pet-dispatch-sec">
   <div class="pet-sec-head"><span>灵宠派遣（飞舟台「灵宠」页签）</span></div>
   <div class="pet-dispatch-unlock">
    <div>${esc(dispatchUnlockText)}</div>
    ${unlockedDesc?`<div class="pet-dim"><span>官方说明：</span>${esc(unlockedDesc)}</div>`:''}
    <div class="pet-dim">${info.evoBonusNode?`稀有奖励「化形秘藏」需天赋「${esc(info.evoBonusNode.name)}」及化形灵宠参与：`:'化形秘藏：'}${nascentLocked?`当前版本${esc(evolvedName)}突破未开放，秘藏稀有奖励暂不可满额获取。`:'以当前化形灵宠数量结算。'}</div>
   </div>
   <div class="pet-dex-tools sub">
     <select id="pet-dis-filter" class="pet-select">
      <option value="all"${ui.dispatchFilter==='all'?' selected':''}>全部灵宠差事（${n(((rows.meta.dispatch||{}).rows||[]).length)}）</option>
      <option value="full"${ui.dispatchFilter==='full'?' selected':''}>当前可全词条满足</option>
      <option value="who_ok"${ui.dispatchFilter==='who_ok'?' selected':''}>指定灵宠已结契的差事</option>
     </select>
     <span class="pet-dim">已结契 ${n(ownedList.length)} 只 · 派遣条件按种类/品质/等阶/五行/指定灵宠判定（「必」词条不满足则不能出发）</span>
   </div>
   <div class="pet-dispatch-grid">${disHtml}</div>
  </section>`;
}

function topBarHtml(subTab,rows){
 const ov=(rows&&rows.overview)||{},perks=(rows&&rows.perks)||{};
 const chips=[];
 if(perks.contract_reduction>0)chips.push(`饲灵丸 -${n(perks.contract_reduction)}`);
 if(perks.cult_cost_reduction>0)chips.push(`凝露 -${n(perks.cult_cost_reduction)}%`);
 if(perks.breakthrough_waiver>0)chips.push(`免突破 ${n(perks.breakthrough_waiver)}%`);
 if(perks.active_damage>0)chips.push(`主动伤 +${n(perks.active_damage)}%`);
 if(perks.passive_effect>0)chips.push(`被动 +${n(perks.passive_effect)}%`);
 if(perks.beast_might>0)chips.push(`兽威 ${n(perks.beast_might)}阶`);
 if(perks.bag_slots>0)chips.push(`袋 +${n(perks.bag_slots)}格`);
 if(perks.deploy_slots>0)chips.push(`出战位 +${n(perks.deploy_slots)}`);
 const gt=(rows&&rows.game_time)||{};
 const timeText=gt.year?`${n(gt.year)}年${n(gt.month)}月`:'';
 let statsHtml='';
 if(subTab==='grow'){
  const fullTip=chips.length?('御兽加成：'+chips.join('、')):'未点御兽天赋（结契/培养暂无减免）';
  statsHtml=`<span class="pet-top-stats" title="${esc(fullTip)}">随行 <b>${n(ov.deployed_count)}/${n(ov.slots_total)}</b> · 结契 <b>${n(ov.owned_count)}/${n(ov.pet_total)}</b>${chips.length?` · <span class="acc">${esc(chips.slice(0,3).join(' '))}${chips.length>3?'…':''}</span>`:''}${timeText?` · ${esc(timeText)}`:''}</span>`;
 }
 return `<div class="pet-topbar">
   <div class="pet-subnav">
    <button type="button" class="pet-subbtn${subTab==='grow'?' on':''}" data-sub="grow">培养与随行</button>
    <button type="button" class="pet-subbtn${subTab==='dex'?' on':''}" data-sub="dex">结契图鉴</button>
    <button type="button" class="pet-subbtn${subTab==='talent'?' on':''}" data-sub="talent">御兽与派遣</button>
   </div>
   ${statsHtml}
  </div>`;
}

function growNoticesHtml(rows){
 const al=rows.alerts||{},ov=rows.overview||{};
 const lines=[];
 if((al.pending_choices||[]).length){
  lines.push(`<div class="pet-notice-line warn"><b>待领悟被动：</b>${al.pending_choices.map(p=>`<button type="button" class="pet-mini-btn warn" data-act="jump-grow" data-id="${n(p.id)}">${esc(p.name)}（${esc(p.pending_rank_name||'待选')}）</button>`).join('')}<span class="pet-dim">不选无法继续突破</span></div>`);
 }
 if(n(ov.touch_gain)>0){
  const tList=al.touch_ready||[],total=n(al.touch_ready_total);
  if(total>0){
   lines.push(`<div class="pet-notice-line"><b>本月可摸 +${n(ov.touch_gain)} 好感（${total} 只）：</b>${tList.slice(0,5).map(t=>{
     const resName=(rows.meta.texts&&rows.meta.texts.residence)||'灵栖苑';
    const where=t.owned?resName:(t.location||'当前位置');
     return `<button type="button" class="pet-mini-btn" data-act="touch-info" data-id="${n(t.id)}" title="${esc(where)}">${esc(t.name)}·${esc(where)}</button>`;
   }).join('')}${total>5?`<button type="button" class="pet-mini-btn link" data-act="toggle-touch">${ui.showTouchAll?'收起':'全部 '+total+' 只'}</button>`:''}</div>`);
   if(ui.showTouchAll){
    const allTouch=Object.keys(states(rows)).map(k=>states(rows)[k]).filter(s=>s.touch&&s.touch.can).sort((a,b)=>a.name.localeCompare(b.name,'zh-CN'));
    const tTexts=rows.meta.texts||{};
    const homeWhere=(tTexts.residence||'灵栖苑')+(tTexts.go_home?(' · '+tTexts.go_home):'');
    lines.push(`<div class="pet-touch-all">${allTouch.map(t=>`<div class="pet-touch-item"><span>${esc(t.name)}${t.owned?'（已结契）':''}</span><span class="pet-dim">${esc(t.owned?('前往 '+homeWhere+' 抚摸'):('前往 '+(t.location||'当前位置')+' 抚摸'))}</span></div>`).join('')}</div>`);
   }
  }else{
   lines.push('<div class="pet-notice-line dim">本月灵兽抚摸好感奖励均已领取（或暂无可触摸灵兽）。</div>');
  }
 }
 if(!lines.length)return '';
 return `<div class="pet-notice">${lines.join('')}</div>`;
}

function lockedGuideHtml(rows){
 const u=rows.unlock||{};
 return `<div class="pet-locked-card">
  <div class="pet-locked-title">灵宠功能尚未开启</div>
  <div class="pet-locked-desc">开启方式：与第一只灵兽结契，或完成灵宠引导任务${u.quest_name?`「${esc(u.quest_name)}」`:''}${u.quest_location?`（前往 ${esc(u.quest_location)} 触发）`:''}。</div>
  ${u.quest_objective?`<div class="pet-dim"><span>任务目标：</span>${esc(u.quest_objective)}<span>（当前状态：${esc(u.quest_state||'未接取')}）</span></div>`:''}
  <div class="pet-locked-actions">
   <button type="button" class="pet-btn primary" data-act="goto-dex">先去结契图鉴看灵宠位置和信物</button>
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
     <div class="pet-list-head"><span>我的灵宠</span><label class="pet-check"><input type="checkbox" id="pet-only-team"${ui.growOnlyTeam?' checked':''}>只看随行</label></div>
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
