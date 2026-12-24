/* NPC 物品：页面渲染。主视图为「物品 → 持有者」反向索引，按品质从高到低分组；
   可切换到「按 NPC 看」的完整清单视角。 */
(function(){
const L=(zh,en)=>window.XY_LANG==='en'?en:zh;
const ITEM_KEY='worldapart.item.filters.v1';
const ITEM_DEFAULTS={q:'',npc:'',region:'',location:'',type:'',quality:'',steal:'',demand:'',gift:'',alive:'1',rel:''};
let itemFilters=Object.assign({},ITEM_DEFAULTS,store.get(ITEM_KEY,{}));
let itemView=store.get('worldapart.item.view.v1','item');
if(itemView!=='npc')itemView='item';
let itemCache=null;
let itemRenderState={groups:{},q:'',npcQ:''};
let itemSort=store.get('worldapart.item.sort.v1','rate');
let itemPage={};
const EN_MAP={
 '未识别物品':'Unknown item','未识别角色':'Unknown character','未分类':'Uncategorized',
 '未知品质':'Unknown quality','未知地点':'Unknown location','未知区域':'Unknown region','未知境界':'Unknown realm',
 '可偷':'Stealable','已不在世':'No longer alive','NPC 不可偷':'Stealing disabled for this NPC',
 '物品不可偷':'Item cannot be stolen','无可偷存量':'No un-equipped stock',
 '本月偷窃次数已用完':'Monthly steals used up','目标境界过高，无法偷窃':'Target realm too high to steal from',
 '此物品境界远超于你，无法偷取':'Item realm is far above yours and cannot be stolen',
 '不可索要':'Cannot demand','次数用完':'Uses exhausted','缺货':'Out of stock','境界不足':'Realm too low',
 '好感不足':'Insufficient affinity','好感超限':'Exceeds max affinity',
 '道侣':'Dao companion','师尊':'Master','弟子':'Disciple','朋友':'Friend','仇人':'Enemy',
};
function U(zh){return L(zh,EN_MAP[zh]||zh)}
function fqClass(q){return qClass(q,'fq')}
const EL_NAMES={1:'金',2:'木',3:'水',4:'火',5:'土'};
const EL_NAMES_EN={1:'Metal',2:'Wood',3:'Water',4:'Fire',5:'Earth'};
function elHtml(t){
 if(!t||!t.element)return '';
 // 五行名优先用配置 element_name（raw），缺省映射走 L。
 if(t.element_name)return '<span class="el e'+t.element+'" data-loc="raw">'+esc(t.element_name)+'</span>';
 const name=L(EL_NAMES[t.element]||'',EL_NAMES_EN[t.element]||'')||'';
 return name?'<span class="el e'+t.element+'">'+esc(name)+'</span>':'';
}
function tagLabelHtml(tag){
 const s=String(tag||'').trim();
 if(!s)return '';
 if(s==='战斗内/外可用')return L('战斗内/外可用','Usable in/out of combat');
 if(s==='仅限战斗')return L('仅限战斗','Combat only');
 if(s==='稀有')return L('稀有','Rare');
 if(s==='可赠予NPC')return L('可赠予NPC','Giftable to NPCs');
 let m;
 if((m=/^灵气\s+(\d+)$/.exec(s)))return L('灵气 '+m[1],'Spirit Energy '+m[1]);
 if((m=/^(\d+)\s*阶$/.exec(s)))return L(m[1]+' 阶','Tier '+m[1]);
 if((m=/^推荐灵气\s+(\d+)$/.exec(s)))return L('推荐灵气 '+m[1],'Recommended Spirit '+m[1]);
 if((m=/^可炼\s+(.+)$/.exec(s)))return L('可炼：','Craft: ')+'<span data-loc="raw">'+esc(m[1])+'</span>';
 return '<span data-loc="raw">'+esc(s)+'</span>';
}
function tagHtml(t){return (t&&t.tags||[]).map(x=>'<span class="itag">'+tagLabelHtml(x)+'</span>').join('')}
function itemTitle(t){
 if(!t)return '';
 return [t.desc,t.detail].filter(Boolean).join(' ｜ ');
}
function qualityLabel(q){if(q==null||q==='')return L('未知品质','Unknown quality');const n=qName(q);return n||String(q)}
function rawAttr(value,fallback){return value&&value!==fallback?' data-loc="raw"':''}
function cfgNameText(v,fallback){return v&&v!==fallback?String(v):U(fallback)}
function locationText(row){
 const s=String(row.location_path||row.location||'未知地点');
 return s.split(' / ').map(p=>p==='未知地点'?U('未知地点'):p).join(' / ');
}
function unknownItem(iid){return {id:String(iid),name:'未识别物品',quality:null,type:'',type_id:0,demand:false,demand_cost:0,tags:[],desc:'',effect:''}}
function itemRateOf(o){return o.v.ok&&o.t.steal?(o.v.rate!=null?o.v.rate:o.t.steal.rate):-1}
function itemSortOwners(owners){
 const list=owners.slice();
 list.sort((a,b)=>{
  const okDiff=Number(b.v.ok)-Number(a.v.ok);
  if(okDiff)return okDiff;
  if(itemSort==='count'&&b.count!==a.count)return b.count-a.count;
  const rateDiff=itemRateOf(b)-itemRateOf(a);
  if(itemSort!=='name'&&rateDiff)return rateDiff;
  if(itemSort==='rate'&&b.count!==a.count)return b.count-a.count;
  return String(a.row.who).localeCompare(String(b.row.who),'zh-CN');
 });
 return list;
}
function stealDetailHtml(rule){
 if(!rule)return '';
 const parts=[L('一次最多 <b>'+rule.count+'</b> 个','Up to <b>'+rule.count+'</b> per steal'),L('善恶值 <b>'+rule.alignment+'</b>','Karma <b>'+rule.alignment+'</b>'),L('好感 <b>'+rule.intimacy+'</b>','Affinity <b>'+rule.intimacy+'</b>')];
 if(rule.kill)parts.push('<span class="bad">'+L('失手触发击杀','Failure triggers kill')+'</span>');
 return '<span class="steal-detail">'+parts.join(' · ')+'</span>';
}
function stealRateTip(v,t,row,withDetail){
 const r=t.steal||{},qb=v.qteBonusPct!=null?v.qteBonusPct:Number(r.bonus_rate||0);
 let formula;
 if(v.override){
  formula=L('计算命中率 '+v.rate+'%（指定效果覆盖：基础率 '+v.baseRate+'%，替换原基础率、层差、幸运与天赋加成）',
            'Calculated hit rate '+v.rate+'% (override base '+v.baseRate+'% replaces base rate, layer gap, luck and talent bonuses)');
 }else{
  const luckTxt=row.steal_luck_pct!=null?L('幸运加成 '+row.steal_luck_pct+'%','luck bonus +'+row.steal_luck_pct+'%'):L('幸运未计（存档缺幸运属性）','luck bonus not counted (missing saved luck stat)');
  formula=L('计算命中率 '+v.rate+'%（基础率 '+v.baseRate+'%，层差 '+v.layerPct+'%，'+luckTxt+'，天赋加成 '+v.talentPct+'%；基础+层差+幸运先截断 0~100%，再加天赋并截断 0~100%）',
            'Calculated hit rate '+v.rate+'% (base '+v.baseRate+'%, layer gap '+v.layerPct+'%, '+luckTxt+', talent +'+v.talentPct+'%; base+layer+luck clamped to 0-100% first, then talent added and clamped to 0-100%)')
    +L('。幸运按存档基础/成长/永久属性计，未计装备、技能与 Buff 对幸运的动态修正。','. Luck uses saved base/growth/permanent stats and excludes dynamic equipment, skill and buff modifiers to Luck.');
 }
 const qte=L('QTE 临场操作：指针停在黄条内时额外加 '+qb+' 个百分点（总命中率封顶 100%），未停在黄条按上述计算命中率结算；黄条加成不计入上述计算命中率。',
             'QTE (live timing): stopping the pointer inside the bonus bar adds +'+qb+' percentage points (capped at 100%); otherwise the calculated hit rate above applies. The bar bonus is NOT included in the calculated hit rate.');
 const guaranteed=L('未计「每月首次必偷成功」等局外必中效果（若触发则实际判定 100%）。','Monthly guaranteed-steal and similar out-of-game auto-success effects are not counted (they roll at 100% if triggered).');
 let extra=withDetail?L('。一次最多 '+r.count+' 个 · 善恶值 '+r.alignment+' · 好感 '+r.intimacy+(r.kill?' · 失手触发击杀':''),' · Up to '+r.count+' per steal · Karma '+r.alignment+' · Affinity '+r.intimacy+(r.kill?' · Failure triggers kill':'')):'';
 return formula+' '+qte+' '+guaranteed+extra;
}
function itemOwnersHtml(iid){
 const state=itemRenderState,group=state.groups[iid];
 if(!group)return '';
 const all=itemSortOwners(group.owners);
 const limit=30*(itemPage[iid]||1),shown=all.slice(0,limit),rest=all.length-shown.length;
 const owners=shown.map(o=>{
  const badge=o.v.ok?'<span class="badge steal">'+L('可偷','Stealable')+'</span>':'<span class="badge nosteal">'+esc(U(o.v.label))+'</span>';
  let rate='';
  if(o.v.ok&&o.t.steal){
   rate='<span class="steal-ok" title="'+esc(stealRateTip(o.v,o.t,o.row,false))+'">'+o.v.rate+'%<span class="ratebar"><i style="width:'+Math.max(0,Math.min(100,o.v.rate))+'%"></i></span></span>';
   if(o.t.steal.kill)rate+='<span class="badge deadly">'+L('致命','Lethal')+'</span>';
  }
  const di=(o.row.demand_info||{})[String(iid)]||null;
  const inPool=(o.row.demand||[]).some(id=>String(id)===String(iid));
  const giftAble=(o.row.gift||[]).some(id=>String(id)===String(iid));
  let demandBadge='';
  if(di)demandBadge=di.can?'<span class="badge demand" title="'+esc(demandTipText(o.row,di,o.t))+'">'+L('索要 -'+di.cost,'Demand -'+di.cost)+'</span>':'<span class="badge demand-absent" title="'+esc(demandTipText(o.row,di,o.t))+'">'+esc(U(di.why||'不可索要'))+'</span>';
  else if(inPool)demandBadge=o.t.demand?'<span class="badge demand">'+L('索要 -'+(o.t.demand_cost||0)+' 好感','Demand -'+(o.t.demand_cost||0)+' affinity')+'</span>':'<span class="badge demand-absent">'+L('不可索要','Cannot demand')+'</span>';
  const giftBadge=giftAble?'<span class="badge gift" title="'+esc(L('AI 聊天时可赠予你','May gift this to you in AI chat'))+'">'+L('可赠','Giftable')+'</span>':'';
  const goneBadge=o.row.gone?'<span class="badge gone">'+L('已不在世','No longer alive')+'</span>':'';
  const relBadges=(o.row.roles||[]).map(r=>'<span class="badge rel">'+esc(U(r))+'</span>').join('');
  return '<details class="npc owner" data-uid="'+esc(o.row.uid)+'" data-item="'+esc(iid)+'"><summary><span class="who" data-loc="raw">'+cfgNameTextHi(o.row.who,'未识别角色',state.npcQ)+'</span>'+(o.row.realm?'<span class="badge" data-loc="raw">'+esc(o.row.realm)+'</span>':'')+relBadges+goneBadge+badge+demandBadge+giftBadge+'<span class="badge">×'+esc(o.count)+'</span>'+rate+'<span class="location" data-loc="raw">'+esc(locationText(o.row))+'</span>'+stealDetailHtml(o.v.ok?o.t.steal:null)+'</summary><div class="slots"></div></details>';
 }).join('');
 const blocked=all.filter(o=>!o.v.ok).length;
 const labels={rate:L('按成功率从高到低','Sort by highest hit rate'),count:L('按持有数量从多到少','Sort by highest count'),name:L('按 NPC 名称排序','Sort by NPC name')};
 const sortNames={rate:L('成功率','Hit rate'),count:L('数量','Count'),name:L('名称','Name')};
 const tools='<div class="item-tools">'
  +['rate','count','name'].map(k=>'<button type="button" class="sortbtn'+(itemSort===k?' on':'')+'" data-sort="'+k+'">'+sortNames[k]+'</button>').join('')
  +'<span class="meta">'+esc(labels[itemSort]||labels.rate)+'</span></div>';
 const head='<div class="owners-label">'+L(group.stealable+' 位可偷'+(blocked?' · '+blocked+' 位不可偷':'')+'；点击 NPC 可在下方展开其全部持有物品',group.stealable+' stealable'+(blocked?' · '+blocked+' not stealable':'')+'; click an NPC to view all held items below')+'</div>';
 const more=rest?'<button type="button" class="loadmore" data-more="'+esc(iid)+'">'+L('显示更多（还有 '+rest+' 位）','Show more ('+rest+' more)')+'</button>':'';
 return tools+head+owners+more;
}
function cfgNameTextHi(name,fallback,q){
 return name&&name!==fallback?hi(name,q):esc(U(fallback));
}
function itemIndex(){
 const m=DATA.modules.items;
 if(!itemCache||itemCache.m!==m)itemCache={m:m,cat:Object.fromEntries((m.catalog||[]).map(t=>[String(t.id),t])),rows:new Map(m.rows.map(r=>[r.uid,r]))};
 return itemCache;
}
function exTypeHas(list,tid){
 const n=Number(tid);for(const x of list||[])if(Number(x)===n)return true;return false;
}
function layerRealmId(layers,layer){
 if(layer==null)return 0;return Number(((layers||{})[String(layer)]||{}).realm||0);
}
function clamp01(x){return x<0?0:(x>1?1:x)}
function itemVerdict(row,t){
 const m=DATA.modules.items||{},rules=m.rules||{};
 const steal=t.steal||null;
 let baseRate=steal?Number(steal.rate||0):0;
 const rawRate=steal?(steal.rate_raw!=null&&isFinite(Number(steal.rate_raw))?Number(steal.rate_raw):baseRate/100):0;
 const luckPct=row.steal_luck_pct!=null?Number(row.steal_luck_pct):null;
 const talentPct=Math.max(0,Math.min(100,Number(row.steal_talent_pct||0)));
 let rate=baseRate,layerPct=0,qteBonusPct=Math.max(0,Math.min(100,Number(steal&&steal.bonus_rate||0))),isOverride=false;
 if(steal){
  // 覆盖效果只取配置列表中首个条件命中且匹配 (npcCfgId, itemId) 的规则（TryResolveStealOverride）。
  let ovHit=null;
  for(const ov of (row.steal_overrides||[])){
   if(!ov||Number(ov.npc_id)!==Number(row.cfg))continue;
   if((ov.item_ids||[]).some(id=>Number(id)===Number(t.id))){ovHit=ov;break}
  }
  if(ovHit){
   const bf=clamp01(Number(ovHit.base_rate||0)/100);
   rate=Math.round(bf*100);baseRate=Math.round(bf*100);
   qteBonusPct=Math.max(0,Math.min(100,Number(ovHit.qte_bonus||0)));
   isOverride=true;
  }else{
   const rates=rules.steal_layer_rates;
   let adjF=0;
   if(row.player_layer!=null&&row.npc_layer!=null&&rates){
    const diff=Number(row.player_layer)-Number(row.npc_layer);
    if(diff<0){const f=-diff>=10?rates.gap10:(-diff>=5?rates.gap5:rates.normal);adjF=diff*Number(f||0)}
   }
   layerPct=Math.round(adjF*1000)/10;
   const pre=clamp01(rawRate+adjF+(luckPct!=null?luckPct/100:0));
   const bf=clamp01(pre+talentPct/100);
   rate=Math.max(0,Math.min(100,Math.floor(bf*100+0.5)));
  }
 }
 const fail=label=>({ok:false,label:label,rate:rate,baseRate:baseRate,qteBonusPct:qteBonusPct,override:isOverride,layerPct:layerPct,talentPct:talentPct});
 if(row.gone)return fail('已不在世');
 if(!row.can_steal)return fail('NPC 不可偷');
 if(!steal||exTypeHas(rules.steal_excluded_types,t.type_id))return fail('物品不可偷');
 if(row.steal_stock&&Number(row.steal_stock[String(t.id)]||0)<=0)return fail('无可偷存量');
 if(row.steal_rem!=null&&Number(row.steal_rem)<=0)return fail('本月偷窃次数已用完');
 const limit=rules.steal_sub_level_limit,layers=rules.layers||{};
 const pr=layerRealmId(layers,row.player_layer),nr=layerRealmId(layers,row.npc_layer);
 if(limit!=null&&pr&&nr){
  const lim=Math.max(0,Number(limit)||0),pl=Number(row.player_layer),nl=Number(row.npc_layer);
  if(nr>pr||(nr===pr&&nl-pl>lim))return fail('目标境界过高，无法偷窃');
 }
 if(pr&&Number(t.realm_id||0)>pr)return fail('此物品境界远超于你，无法偷取');
 return{ok:true,label:'可偷',rate:rate,baseRate:baseRate,qteBonusPct:qteBonusPct,override:isOverride,layerPct:layerPct,talentPct:talentPct};
}
function demandTipText(row,di,t){
 const parts=[];
 if(di.cost!=null)parts.push(L('单件折算好感消耗 '+di.cost+'（基础 '+Number(t.demand_cost||0)+'，随大境界与天赋折扣折算）','Demand affinity cost '+di.cost+' per item (base '+Number(t.demand_cost||0)+', adjusted by realm and talent discounts)'));
 if(row.intimacy!=null)parts.push(L('对方当前好感 '+row.intimacy,'Target current affinity '+row.intimacy));
 const stock=(row.demand_stock||{})[String(t.id)];if(stock!=null)parts.push(L('可索要库存 '+stock,'Demandable stock '+stock));
 if(row.demand_rem!=null)parts.push(L('本月剩余索要次数 '+row.demand_rem+(row.demand_limit?' / '+row.demand_limit:''),'Remaining demands this month '+row.demand_rem+(row.demand_limit?' / '+row.demand_limit:'')));
 parts.push(di.can?L('满足条件必得（非随机）','Guaranteed when conditions are met (not random)'):U(di.why||'不可索要'));
 return parts.join(' · ');
}
function itemRate(group){
 const rates=group.owners.filter(o=>o.v.ok&&o.t.steal).map(o=>o.v.rate);
 return rates.length?rates.reduce((a,b)=>a+b,0)/rates.length:0;
}
function intimacyName(row){
 const tiers=(DATA.modules.items.intimacy||[]);
 let name='';
 for(const t of tiers){if(row.intimacy!=null&&row.intimacy>=t.need)name=t.name}
 return name;
}
/* 一名 NPC 一张表：三个渠道（偷 / 索要 / 赠礼）的结论并列在物品同一行 */
let npcChannel='';
let npcPage={};
const NPC_PAGE_SIZE=20;
function npcChanOk(o){
 if(!npcChannel)return true;
 if(npcChannel==='steal')return o.v.ok;
 if(npcChannel==='gift')return o.gift;
 if(npcChannel==='demand')return o.demand;
 return true;
}
function npcItemsHtml(uid,focus){
 const idx=itemIndex(),row=idx.rows.get(uid);
 if(!row)return '';
 const cat=idx.cat;
 const focusId=focus!==undefined&&focus!==null?String(focus):'';
 const demandSet=new Set((row.demand_pool||row.demand||[]).map(id=>String(id)));
 const giftSet=new Set((row.gift||[]).map(id=>String(id)));
 const entries=new Map();
  for(const pair of row.items||[]){
   const key=String(pair[0]);
   const t=cat[key]||unknownItem(key);
   const count=pair[1]||0;
   if(entries.has(key))entries.get(key).count+=count;
   else entries.set(key,{t:t,count:count});
  }
  for(const key of demandSet){
   if(entries.has(key))continue;
   entries.set(key,{t:cat[key]||unknownItem(key),count:0});
  }
  const list=[];
  for(const [key,o] of entries){
   const v=itemVerdict(row,o.t),di=(row.demand_info||{})[key]||null;
   const fallbackD=demandSet.has(key)&&o.count>0&&!!o.t.demand;
   list.push({
    key:key,t:o.t,count:o.count,v:v,
    demand:di?!!di.can:fallbackD,demandPool:demandSet.has(key)||(!!o.t.demand&&!!di),
    demandWhy:di?(di.why||''):'',
    gift:giftSet.has(key)
   });
  }
  const rankOf=o=>o.gift?0:(o.v.ok?1:(o.demand?2:3));
  list.sort((a,b)=>rankOf(a)-rankOf(b)||Number(b.t.quality||0)-Number(a.t.quality||0)||String(a.t.name).localeCompare(String(b.t.name),'zh-CN'));
  const st={steal:0,demand:0,gift:0};
  for(const o of list){if(o.v.ok)st.steal++;if(o.demand)st.demand++;if(o.gift)st.gift++}
  const gm=DATA.modules.items||{},cycle=gm.gift_cycle_days||0,total=gm.gift_total_count||0,per=gm.gift_per_npc_count||0;
  const tips=[];
  if(row.steal_rem!=null)tips.push(L('本月剩余偷窃次数：<b>'+row.steal_rem+'</b>'+(row.steal_limit?' / '+row.steal_limit:'')+'。','Steals left this month: <b>'+row.steal_rem+'</b>'+(row.steal_limit?' / '+row.steal_limit:'')+'.'));
  if(row.gone)tips.push(L('他已不在世（寿元已尽或已退隐），偷取、索要、聊天都不会生效，下面只是存档里留下的物品记录。','This NPC is no longer alive (lifespan ended or retired); stealing, demanding and chatting will not take effect. Records below are historical save data.'));
  const both=list.filter(o=>o.gift&&o.demand).length;
  if(both)tips.push(L('有 <b>'+both+'</b> 件既能等他聊天赠予、也能花好感索要，可先聊赠礼再考虑索要。','<b>'+both+'</b> item(s) can be either gifted via chat or demanded with affinity; consider chat gifts first.'));
  if(st.gift){
   if(row.gift_left>0)tips.push(L('本轮还能从他这里获赠 <b>'+row.gift_left+'</b> 次（单 NPC 上限 '+per+' 次、已用 '+esc(row.gift_used||0)+'；全 NPC 共享池剩 '+esc(row.gift_total_left)+'/'+esc(total)+'），是否给要看聊天随机判定。','You can still receive <b>'+row.gift_left+'</b> chat gift(s) from them this cycle (per-NPC cap '+per+', used '+esc(row.gift_used||0)+'; global pool left '+esc(row.gift_total_left)+'/'+esc(total)+'), subject to random chat checks.'));
   else if(row.gift_left===0)tips.push(row.gift_total_left===0?L('本轮全 NPC 聊天赠礼共享次数已用完（共 '+total+' 次）。','The shared chat gift limit is used up this cycle ('+total+' total).'):L('此人的本轮赠礼次数已用完（单 NPC 上限 '+per+' 次）。','This NPC\'s chat gift limit is used up this cycle (per-NPC cap '+per+').'));
  }else if(cycle){
   tips.push(L('他身上暂时没有符合聊天赠礼条件的物品（需好感 > 0、持有赠礼池内的可赠库存，且不是正在出售的货架货）。','No items currently qualify for chat gifting (needs affinity > 0, gift-pool stock in bag, and not listed for sale).'));
  }
  const chanBtn=(key,label,num)=>'<button type="button" class="ni-chip'+(npcChannel===key?' on':'')+'" data-ch="'+key+'">'+label+' '+num+'</button>';
  const bar='<div class="ni-bar">'
   +'<span class="ni-title">'+L('他身上的 '+list.length+' 件',list.length+' items on this NPC')+'</span>'
   +(row.roles||[]).map(r=>'<span class="badge rel">'+esc(U(r))+'</span>').join('')
   +(row.intimacy!=null?'<span class="ni-k">'+L('好感','Affinity')+' <b>'+esc(row.intimacy)+'</b>'+(intimacyName(row)?' · <span data-loc="raw">'+esc(intimacyName(row))+'</span>':'')+'</span>':'')
   +(row.steal_rem!=null&&row.steal_limit?'<span class="ni-k">'+L('本月偷剩 <b>'+row.steal_rem+'</b>/'+row.steal_limit,'Steals left <b>'+row.steal_rem+'</b>/'+row.steal_limit)+'</span>':'')
   +(row.demand_rem!=null&&row.demand_limit?'<span class="ni-k">'+L('本月索剩 <b>'+row.demand_rem+'</b>/'+row.demand_limit,'Demands left <b>'+row.demand_rem+'</b>/'+row.demand_limit)+'</span>':'')
   +'<span class="ni-sep"></span>'
   +'<button type="button" class="ni-chip'+(npcChannel===''?' on':'')+'" data-ch="">'+L('全部','All')+'</button>'
   +(st.steal?chanBtn('steal',L('能偷','Steal'),st.steal):'')
   +(st.gift?chanBtn('gift',L('可赠','Gift'),st.gift):'')
   +(st.demand?chanBtn('demand',L('可索要','Demand'),st.demand):'')
   +'<details class="ni-rule"><summary>'+L('判定规则','Rules')+'</summary><div class="ni-rule-body">'
    +'<div><b>'+L('偷','Steal')+'</b>'+L('：需对方可被偷、物品非禁用类型且有未装备存量、满足双方层差与物品境界限制，并且本月偷窃次数未用完；行内百分比为计算命中率（基础率+层差+静态幸运+已学天赋加成，或覆盖规则基础率），未计装备/技能/Buff 对幸运的动态修正与每月必偷局外必中效果。QTE 黄条加成为临场操作收益，命中黄条才在计算命中率上追加，未计入行内百分比；⚠ 表示失手触发击杀。',' — requires NPC stealable, non-excluded item type, un-equipped stock, layer/item-realm limits and remaining monthly attempts. Inline % is the calculated hit rate (base + layer gap + static Luck + learned talent bonuses, or override base rate); it excludes equipment/skill/buff Luck modifiers and monthly guaranteed-steal effects. The QTE bonus bar is a live-timing bonus added only when hit, not included in the inline rate; ⚠ means failure triggers kill.')+'</div>'
    +'<div><b>'+L('索要','Demand')+'</b>'+L('：没有随机成功率——是对方专门的可索要库存、非禁用类型/灵石，你的境界达标，且对方当前好感足够支付折算后消耗时必得；条件不满足会直接标出原因。',': no random roll — requires dedicated demandable stock, non-excluded type (and not spirit stone), sufficient realm, and current affinity covering the adjusted cost. Unmet reasons are shown inline.')+'</div>'
    +'<div><b>'+L('赠礼','Gift')+'</b>'+L('：需好感 > 0，取自他背包里可赠库存与当前境界档赠礼池的交集（排除在卖货架商品与背包隐藏类物品）'+(cycle?'，'+cycle+' 游戏日一轮、全 NPC 共享 '+total+' 次、单 NPC 上限 '+per+' 次':'')+'；属于聊天时的随机赠予，不是必得，次数数据缺失时留空。',': requires affinity > 0 and un-listed gift-pool stock (excluding shop shelf goods and hidden bag items)'+(cycle?'; every '+cycle+' game days, shared pool '+total+', per-NPC cap '+per:'')+'; given randomly in chat rather than guaranteed, and left blank when count data is missing.')+'</div>'
   +'</div></details></div>';
  const shown=list.filter(npcChanOk);
  const limit=NPC_PAGE_SIZE*(npcPage[uid]||1);
  const visible=shown.slice(0,limit),rest=shown.length-visible.length;
  const rows=visible.map(o=>{
   const cur=focusId&&o.key===focusId;
   const desc=o.t.effect?'<span class="ni-desc" data-loc="raw">'+esc(o.t.effect)+'</span>':'';
   const name='<span class="ni-name">'+elHtml(o.t)+'<span class="talent-name '+fqClass(o.t.quality)+'" data-loc="raw" title="'+esc(itemTitle(o.t))+'">'+esc(cfgNameText(o.t.name,'未识别物品'))+'</span>'+tagHtml(o.t)+desc+(cur?'<span class="badge steal">'+L('当前','Current')+'</span>':'')+'</span>';
   const count='<span class="ni-n">'+(o.count>0?'×'+esc(o.count):'<i class="nil">'+L('缺','Missing')+'</i>')+'</span>';
   const type='<span class="ni-type" data-loc="raw">'+esc(o.t.type||U('未分类'))+'</span>';
   let steal;
   if(o.v.ok){
    const r=o.t.steal;
    steal='<span class="ni-c steal ok" title="'+esc(stealRateTip(o.v,o.t,row,true))+'">'+o.v.rate+'%'+(r.kill?'<i class="warn">⚠</i>':'')+'</span>';
   }else{
    steal='<span class="ni-c off" title="'+esc(U(o.v.label))+'">—</span>';
   }
   let demand;
   const di=(row.demand_info||{})[o.key]||null;
   if(o.demand)demand='<span class="ni-c demand" title="'+esc(di?demandTipText(row,di,o.t):L('满足条件必得','Guaranteed if conditions met'))+'">-'+(di&&di.cost!=null?esc(di.cost):esc(o.t.demand_cost||0))+'</span>';
   else if(o.demandPool)demand='<span class="ni-c off" title="'+esc(di?demandTipText(row,di,o.t):U('不可索要'))+'">'+esc(U(o.demandWhy||'不可索要'))+'</span>';
   else demand='<span class="ni-c off">—</span>';
  const gift=o.gift?'<span class="ni-c gift">'+L('可赠','Giftable')+'</span>':'<span class="ni-c off">—</span>';
  return '<div class="ni-row'+(cur?' focus':'')+'">'+name+count+type+steal+demand+gift+'</div>';
 }).join('');
 const tipHtml=tips.length?'<div class="ni-tip">'+tips.join(' ')+'</div>':'';
 const grid=shown.length?'<div class="ni-grid"><div class="ni-row hd"><span>'+L('物品','Item')+'</span><span class="ni-n">'+L('数量','Count')+'</span><span class="ni-type">'+L('类型','Type')+'</span><span class="ni-c">'+L('偷取','Steal')+'</span><span class="ni-c">'+L('索要','Demand')+'</span><span class="ni-c">'+L('赠礼','Gift')+'</span></div>'+rows+'</div>'
  :'<div class="ni-none">'+L('这个渠道下没有物品；点上方「全部」看完整清单。','No items under this filter; click All above to see the full list.')+'</div>';
 const more=rest?'<button type="button" class="ni-more" data-ni-more="'+esc(uid)+'">'+L('显示更多（还有 '+rest+' 件）','Show more ('+rest+' more)')+'</button>':'';
 return '<div class="npc-items" data-uid="'+esc(uid)+'">'+bar+tipHtml+grid+more+'</div>';
}
function npcKnown(row){return (row.roles||[]).length>0||Number(row.intimacy||0)>0}
function npcPass(row,npcQ){
 if(itemFilters.alive==='1'&&row.gone)return false;
 if(itemFilters.alive==='0'&&!row.gone)return false;
 if(itemFilters.rel==='1'&&!npcKnown(row))return false;
 if(itemFilters.rel==='0'&&npcKnown(row))return false;
 if(itemFilters.region&&(row.region||'未知区域')!==itemFilters.region)return false;
 if(itemFilters.location&&(row.location||'未知地点')!==itemFilters.location)return false;
 if(npcQ&&!((row.who+' '+(row.realm||'')).toLowerCase().includes(npcQ)))return false;
 return true;
}
/* 搜物品不只按名字：不知道名字时按功效/类型找 */
function itemHay(t){
 return [t.name,t.type,t.effect,t.desc,(t.tags||[]).map(x=>tagLabelHtml(x).replace(/<[^>]+>/g,' ')+' '+x).join(' '),t.element_name]
   .map(v=>String(v||'')).join(' ').toLowerCase();
}
function itemPass(iid,t,row,v,q){
 if(q&&itemHay(t).indexOf(q)<0)return false;
 if(itemFilters.type&&(t.type||'未分类')!==(itemFilters.type==='__none__'?'未分类':itemFilters.type))return false;
 if(itemFilters.quality==='__unknown__'&&t.quality!=null)return false;
 if(itemFilters.quality&&itemFilters.quality!=='__unknown__'&&String(t.quality??'')!==itemFilters.quality)return false;
 if(itemFilters.steal==='1'&&!v.ok)return false;
 if(itemFilters.steal==='0'&&v.ok)return false;
 if(itemFilters.demand==='1'){
  const di=(row.demand_info||{})[iid];
  const canD=di?!!di.can:((row.demand||[]).some(id=>String(id)===iid)&&t.demand);
  if(!canD)return false;
 }
 if(itemFilters.gift==='1'&&!(row.gift||[]).some(id=>String(id)===iid))return false;
 return true;
}
function hasItemFilters(){return !!(itemFilters.q||itemFilters.type||itemFilters.quality||itemFilters.steal||itemFilters.demand||itemFilters.gift)}
function renderEffectPath(){
 const box=$('ieffect');if(!box)return;
 const m=DATA.modules.items,idx=itemIndex();
 const npcQ=String(itemFilters.npc||'').trim().toLowerCase(),counts=new Map(),seenPair=new Set();
 for(const row of m.rows){
  if(!npcPass(row,npcQ))continue;
  for(const pair of row.items||[]){
   const iid=String(pair[0]),t=idx.cat[iid]||unknownItem(iid);
   const key=row.uid+'|'+iid;if(seenPair.has(key))continue;
   const v=itemVerdict(row,t);if(!itemPass(iid,t,row,v,''))continue;
   seenPair.add(key);
   for(const rawTag of t.tags||[]){
    const tag=String(rawTag||'').trim();
    if(!tag||tag.length>8||/\s/.test(tag))continue;
    counts.set(tag,(counts.get(tag)||0)+1);
   }
  }
 }
 // 功效词命中数实时从当前筛选（除功效词本身外）统计，0 命中不渲染。
 const top=[...counts.entries()].filter(kv=>kv[1]>0).sort((a,b)=>b[1]-a[1]||a[0].localeCompare(b[0],'zh-CN')).slice(0,8);
 if(!top.length){box.innerHTML='';box.style.display='none';return}
 box.style.display='flex';
 const cur=String(itemFilters.q||'').trim().toLowerCase();
 box.innerHTML='<span class="meta">'+L('按功效/用途：','By effect / use: ')+'</span>'+top.map(([tag,n])=>'<button type="button" class="effect-chip'+(cur===tag.toLowerCase()?' on':'')+'" data-etag="'+esc(tag)+'">'+tagLabelHtml(tag)+'<span class="effect-n"> '+n+'</span></button>').join('');
}
function renderItems(){
 itemPage={};
 const m=DATA.modules.items,idx=itemIndex();
 const q=String(itemFilters.q||'').trim().toLowerCase(),npcQ=String(itemFilters.npc||'').trim().toLowerCase();
 const groups={},npcSet=new Set();let pairCount=0;
 for(const row of m.rows){
  if(!npcPass(row,npcQ))continue;
  for(const pair of row.items||[]){
   const iid=String(pair[0]),t=idx.cat[iid]||unknownItem(iid);
   const v=itemVerdict(row,t);
   if(!itemPass(iid,t,row,v,q))continue;
   if(!groups[iid])groups[iid]={t:t,owners:[],stealable:0,total:0,bestRate:0};
   groups[iid].owners.push({row:row,t:t,count:pair[1]||1,v:v});
   groups[iid].total+=pair[1]||1;
   if(v.ok){groups[iid].stealable++;if(v.rate>(groups[iid].bestRate||0))groups[iid].bestRate=v.rate;}
   npcSet.add(row.uid);pairCount++;
  }
 }
 const sorted=Object.values(groups).sort((a,b)=>b.stealable-a.stealable||itemRate(b)-itemRate(a)||String(a.t.name).localeCompare(String(b.t.name),'zh-CN'));
 const buckets={};
 for(const g of sorted){
  const key=g.t.quality==null?'__none__':String(g.t.quality);
  const b=buckets[key]||(buckets[key]={q:g.t.quality,groups:[],items:0,total:0,stealable:0});
  b.groups.push(g);b.items++;b.total+=g.total;b.stealable+=g.stealable;
 }
 const order=Object.keys(buckets).sort((a,b)=>{
  if(a==='__none__'&&b==='__none__')return 0;
  if(a==='__none__')return 1;
  if(b==='__none__')return -1;
  return Number(b)-Number(a);
 });
 const cards=order.map(key=>{
  const b=buckets[key];
  const inner=b.groups.map(group=>{
   const stat=L('可偷 '+group.stealable+' 处'+(group.bestRate?' · 最高约 '+group.bestRate+'%':'')+' · 共 '+group.total+' 个','Stealable at '+group.stealable+(group.bestRate?' · best ~'+group.bestRate+'%':'')+' · '+group.total+' total');
   return '<details class="item-group" data-item="'+esc(group.t.id)+'"><summary class="item-head"><span class="item-arrow">›</span><span class="item-title '+fqClass(group.t.quality)+'" data-loc="raw" title="'+esc(itemTitle(group.t))+'">'+cfgNameTextHi(group.t.name,'未识别物品',q)+'</span>'+elHtml(group.t)+tagHtml(group.t)+'<span class="badge" data-loc="raw">'+esc(group.t.type||U('未分类'))+'</span><span class="badge" data-loc="raw">'+esc(qualityLabel(group.t.quality))+'</span><span class="item-stat">'+esc(stat)+'</span></summary>'+entities.button('items',group.t.name,L('查看关联','Details'))+
     '<button type="button" class="xy-link" data-item-source="'+esc(group.t.id)+'">'+L('道具来源','Sources')+'</button>'+'<div class="owners"></div></details>';
  }).join('');
  return '<details class="qsec" open><summary><span class="qsec-arrow">›</span><span class="qsec-title '+fqClass(b.q)+'" data-loc="raw">'+esc(qualityLabel(b.q))+'</span><span class="badge">'+L(b.items+' 种',b.items+' types')+'</span><span class="qsec-meta">'+L('可偷 '+b.stealable+' 处 · 共 '+b.total+' 个','Stealable at '+b.stealable+' · '+b.total+' total')+'</span></summary><div class="qsec-body">'+inner+'</div></details>';
 });
 itemRenderState={groups:Object.fromEntries(sorted.map(g=>[String(g.t.id),g])),q:q,npcQ:npcQ};
 $('iresult').textContent=L('筛选结果：'+sorted.length+' 种物品（按品质从高到低分组），'+npcSet.size+' 位 NPC，'+pairCount+' 条持有记录',sorted.length+' item types (grouped by quality), '+npcSet.size+' NPCs, '+pairCount+' held records');
 $('ilist').innerHTML=cards.length?cards.join(''):'<div class="empty">'+L('没有符合条件的物品','No matching items')+'</div>';
}
function renderNpcs(){
 itemPage={};
 npcPage={};
 const m=DATA.modules.items,idx=itemIndex();
 const npcQ=String(itemFilters.npc||'').trim().toLowerCase(),q=String(itemFilters.q||'').trim().toLowerCase();
 const itemFilterOn=hasItemFilters();
 const npcs={};
 for(const row of m.rows){
  if(!npcPass(row,npcQ))continue;
  let matched=0,stealable=0;
  for(const pair of row.items||[]){
   const iid=String(pair[0]),t=idx.cat[iid]||unknownItem(iid);
   const v=itemVerdict(row,t);
   if(!itemPass(iid,t,row,v,q))continue;
   matched++;
   if(v.ok)stealable++;
  }
  if(itemFilterOn&&!matched)continue;
  const demandable=row.demand_info?Object.values(row.demand_info).filter(d=>d&&d.can).length:(row.demand||[]).filter(did=>{const dt=idx.cat[String(did)];return dt&&dt.demand}).length;
  const giftable=(row.gift||[]).length;
  npcs[row.uid]={row:row,total:(row.items||[]).length,matched:matched,stealable:stealable,demandable:demandable,giftable:giftable};
 }
 const list=Object.values(npcs).sort((a,b)=>b.stealable-a.stealable||b.total-a.total||String(a.row.who).localeCompare(String(b.row.who),'zh-CN'));
 const cards=list.map(g=>{
  const held=g.total? (itemFilterOn?L('符合 '+g.matched+' / 共 '+g.total+' 件',g.matched+' of '+g.total+' matched'):L('共 '+g.total+' 件',g.total+' items')):L('共 0 件','0 items');
  const goneBadge=g.row.gone?'<span class="badge gone">'+L('已不在世','No longer alive')+'</span>':'';
  const relBadges=(g.row.roles||[]).map(r=>'<span class="badge rel">'+esc(U(r))+'</span>').join('');
  return '<details class="item-group npc-card'+(g.row.gone?' is-gone':'')+'" data-uid="'+esc(g.row.uid)+'"><summary class="item-head"><span class="item-arrow">›</span><span class="item-title" data-loc="raw">'+cfgNameTextHi(g.row.who,'未识别角色',npcQ)+'</span>'+(g.row.realm?'<span class="badge" data-loc="raw">'+esc(g.row.realm)+'</span>':'')+relBadges+goneBadge+'<span class="badge steal">'+L('可偷 '+g.stealable+' 件','Stealable '+g.stealable)+'</span>'+(g.demandable?'<span class="badge demand">'+L('可索要 '+g.demandable+' 件','Demandable '+g.demandable)+'</span>':'')+(g.giftable?'<span class="badge gift">'+L('可赠 '+g.giftable+' 件','Giftable '+g.giftable)+'</span>':'')+'<span class="item-stat">'+held+' · <span data-loc="raw">'+esc(locationText(g.row))+'</span></span></summary><div class="slots"></div></details>';
 });
 itemRenderState={groups:{},q:q,npcQ:npcQ};
 $('iresult').textContent=L('筛选结果：'+list.length+' 位 NPC，共 '+list.reduce((s,g)=>s+g.total,0)+' 件物品（按 NPC 查看完整清单）',list.length+' NPCs, '+list.reduce((s,g)=>s+g.total,0)+' item records (full list per NPC)');
 $('ilist').innerHTML=cards.length?cards.join(''):'<div class="empty">'+L('没有符合条件的 NPC','No matching NPCs')+'</div>';
}
function renderList(){renderEffectPath();if(itemView==='npc')renderNpcs();else renderItems()}
function initItems(){
 const m=DATA.modules.items;if(!m)return;
 itemFilters.q=String(itemFilters.q||'');itemFilters.npc=String(itemFilters.npc||'');
 const sourceIndex=m.catalog||[];
 const catalog=sourceIndex.filter(t=>t.npc_listed!==false),regions=uniq(m.rows.map(r=>r.region||'未知区域'));
 const types=uniq(catalog.map(t=>t.type||'未分类'));
 const KIND_EN={类型:['全部类型','All types'],区域:['全部区域','All regions'],具体位置:['全部具体位置','All locations']};
 const opts=(values,kind)=>{const al=KIND_EN[kind]||['全部','All'];return '<option value="">'+esc(L(al[0],al[1]))+'</option>'+values.map(v=>{
  let value=v;
  if(kind==='类型')value=v||'__none__';
  const fallback=v==='未分类'||v==='未知区域'||v==='未知地点'?U(v):v;
  return '<option value="'+esc(value)+'" data-loc="raw">'+esc(fallback)+'</option>'
 }).join('')};
 function qualityOptions(){
  const vals=[...new Set(catalog.map(t=>t.quality==null?'__unknown__':String(t.quality)))];
  const known=vals.filter(v=>v!=='__unknown__').sort((a,b)=>Number(b)-Number(a));
  let out='<option value="">'+L('全部品质','All qualities')+'</option>'+known.map(v=>'<option value="'+v+'" data-loc="raw">'+esc(qName(v))+'</option>').join('');
  if(vals.includes('__unknown__'))out+='<option value="__unknown__">'+L('未知品质','Unknown quality')+'</option>';
  return out;
 }
 $('items').innerHTML=sourceHtml(m)+`
  <style>
  .npc-items{margin:4px 0 8px}
  .ni-title{font-size:13px;font-weight:600;margin-right:2px}
  .ni-k{color:var(--ink);font-size:12px}
  .ni-k b{color:var(--ink-strong);font-weight:600}
  .ni-sep{width:1px;height:14px;background:var(--info-border);margin:0 4px}
  .ni-tip{font-size:12px;line-height:1.65;color:var(--gold);background:rgba(200,176,106,.09);border:1px solid rgba(200,176,106,.26);border-radius:8px;padding:6px 10px;margin:0 0 8px}
  .ni-tip b{color:var(--gold-soft)}
  .ni-bar{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin:0 0 8px}
  .ni-chip{background:var(--surface);border:1px solid var(--info-border);border-radius:999px;color:var(--ink);padding:4px 11px;font-size:12px;cursor:pointer;font-family:inherit}
  .ni-chip:hover{background:var(--surface-track);color:var(--ink-strong)}
  .ni-chip.on{background:var(--btn-hover);border-color:var(--ok-fill);color:var(--accent-fg)}
  .ni-rule{margin-left:auto;font-size:12px;color:var(--ink)}
  .ni-rule>summary{cursor:pointer;color:var(--ink);padding:2px 0;list-style:none}
  .ni-rule>summary::-webkit-details-marker{display:none}
  .ni-rule>summary:hover{color:var(--ink-strong)}
  .ni-rule>summary::before{content:'?  ';color:var(--btn-border-hover)}
  .ni-rule-body{margin-top:6px;line-height:1.75;color:var(--ink);background:var(--bg);border:1px solid var(--surface-soft);border-radius:8px;padding:8px 10px;max-width:640px}
  .ni-rule-body b{color:var(--ink-strong);margin-right:2px}
  .ni-grid{display:flex;flex-direction:column;gap:1px}
  .ni-row{display:grid;grid-template-columns:minmax(0,1fr) 44px 68px 64px 62px 50px;align-items:center;gap:10px;padding:7px 10px;border-radius:7px;font-size:13px}
  .ni-row.hd{font-size:12px;color:var(--text-faint);padding:0 10px 5px;border-bottom:1px solid var(--surface-soft);border-radius:0}
  .ni-row:not(.hd):nth-child(odd){background:rgba(255,255,255,.016)}
  .ni-row:not(.hd):hover{background:var(--surface)}
  .ni-row.focus{background:rgba(110,221,162,.11);box-shadow:inset 0 0 0 1px rgba(110,221,162,.32)}
  .ni-name{min-width:0;display:flex;align-items:baseline;gap:8px;overflow:hidden;white-space:nowrap}
  .ni-name .talent-name{flex:0 0 auto}
  .ni-name .ni-desc{flex:1 1 auto;min-width:0;overflow:hidden;text-overflow:ellipsis;color:var(--btn-border-hover);font-size:12px;cursor:help}
  .el{flex:0 0 auto;font-size:12px;line-height:1.5;padding:0 5px;border-radius:4px;border:1px solid transparent}
  .el.e1{color:var(--gold-strong);background:rgba(232,197,106,.13);border-color:rgba(232,197,106,.32)}
  .el.e2{color:var(--ok);background:rgba(110,221,162,.13);border-color:rgba(110,221,162,.32)}
  .el.e3{color:var(--purple);background:rgba(111,183,255,.13);border-color:rgba(111,183,255,.32)}
  .el.e4{color:var(--danger-strong);background:rgba(228,115,107,.13);border-color:rgba(228,115,107,.32)}
  .el.e5{color:var(--gold);background:rgba(201,160,106,.13);border-color:rgba(201,160,106,.32)}
  .itag{flex:0 0 auto;font-size:12px;line-height:1.5;padding:0 5px;border-radius:4px;color:var(--ink);background:var(--surface);border:1px solid var(--surface-track)}
  .ni-n{text-align:right;color:var(--ink);font-size:12px;font-variant-numeric:tabular-nums}
  .ni-n .nil{color:var(--info-border);font-style:normal;font-size:12px;border:1px dashed var(--info-border);border-radius:4px;padding:0 4px}
  .ni-type{color:var(--ink);font-size:12px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .ni-c{font-size:12px;text-align:center;border-radius:5px;padding:2px 0;white-space:nowrap;font-variant-numeric:tabular-nums}
  .ni-c.off{color:var(--info-border)}
  .ni-c.steal.ok{color:var(--gold-strong);background:rgba(240,180,95,.13);cursor:help}
  .ni-c.demand{color:var(--ok);background:rgba(110,221,162,.13);cursor:help}
  .ni-c.gift{color:var(--purple);background:rgba(150,190,255,.13)}
  .ni-c .warn{color:var(--danger-strong);font-style:normal;margin-left:2px}
  .ni-none{padding:10px 2px;color:var(--text-faint);font-size:12px}
  .ni-more{display:block;width:100%;margin:7px 0 2px;background:var(--surface);border:1px dashed var(--info-border);border-radius:8px;color:var(--ink);padding:8px;font-size:12px;cursor:pointer;font-family:inherit}
  .ni-more:hover{background:var(--surface-track);color:var(--ink-strong)}
  .badge.gone{background:var(--surface-soft);color:var(--ink);border:1px solid var(--info-border)}
  .badge.rel{background:rgba(240,180,95,.14);color:var(--gold-strong);border:1px solid rgba(240,180,95,.3)}
  .npc-card.is-gone .item-title{color:var(--ink)}
  .badge.demand{background:rgba(110,221,162,.14);color:var(--ok);border:1px solid rgba(110,221,162,.35)}
  .badge.gift{background:rgba(150,190,255,.14);color:var(--purple);border:1px solid rgba(150,190,255,.35)}
  .badge.demand-absent{background:transparent;color:var(--ink);border:1px dashed var(--info-border)}
  .item-viewbar{display:flex;gap:8px;margin-bottom:14px}
  .viewbtn{background:var(--surface);border:1px solid var(--info-border);border-radius:8px;color:var(--ink);padding:9px 16px;cursor:pointer;font-size:13px}
  .viewbtn:hover{background:var(--surface-track)}
  .viewbtn.on{background:var(--btn-hover);border-color:var(--ok-fill);color:var(--accent-fg)}
  .filter-bar.items{grid-template-columns:repeat(3,minmax(0,1fr)) auto;align-items:end}
  .qsec{background:var(--bg);border:1px solid var(--surface-soft);border-radius:12px;margin:0 0 16px;overflow:hidden}
  .qsec>summary{list-style:none;cursor:pointer;display:flex;align-items:center;gap:8px;padding:13px 16px}
  .qsec>summary::-webkit-details-marker{display:none}
  .qsec>summary:hover{background:var(--surface)}
  .qsec-arrow{color:var(--btn-border-hover);font-size:16px;transition:.15s;display:inline-block}
  .qsec[open]>summary .qsec-arrow{transform:rotate(90deg)}
  .qsec-title{font-size:15px;font-weight:650}
   .effect-chips{display:none;align-items:center;flex-wrap:nowrap;overflow:hidden;gap:6px;margin:-2px 0 10px;font-size:12px;color:var(--ink);white-space:nowrap}
   .effect-chip{flex:0 0 auto;background:var(--surface);border:1px solid var(--info-border);border-radius:999px;color:var(--ink);padding:2px 9px;font-size:12px;cursor:pointer;font-family:inherit}
   .effect-chip:hover{background:var(--surface-track);color:var(--ink-strong)}
   .effect-chip.on{background:var(--btn-hover);border-color:var(--ok-fill);color:var(--accent-fg)}
   .qsec-meta{margin-left:auto;color:var(--text-faint);font-size:12px;font-weight:400}
  .qsec-body{padding:4px 12px 12px}
  @media(max-width:850px){.filter-bar.items{grid-template-columns:repeat(2,minmax(0,1fr)) auto}}
     @media(max-width:720px){.ni-row{grid-template-columns:minmax(0,1fr) 36px 54px 64px 52px;gap:6px;padding:6px 6px}.ni-row .ni-type{display:none}.ni-name .badge{display:none}.ni-name .itag{display:none}.ni-rule{margin-left:0;width:100%}.ni-sep{display:none}}
  @media(max-width:560px){.filter-bar.items{grid-template-columns:1fr}.filter-bar.items .filter-actions{grid-column:span 1}.qsec-body{padding:4px 8px 8px}}
  #sourcePane{font-size:13px;color:var(--text-body)}
  #sourcePane>.ni-bar{gap:12px}
  #sourcePane label{display:inline-flex;align-items:center;gap:5px;cursor:pointer}
  #sourcePane input[type=checkbox]{accent-color:var(--accent)}
  #sourceSearch{flex:1 1 230px;max-width:440px;border:1px solid var(--btn-border);border-radius:8px;background:var(--input-bg);padding:8px 10px;color:var(--text);font:inherit}
  .source-entry{padding:9px 12px;border-bottom:1px solid var(--border);line-height:1.65;overflow-wrap:anywhere}
  .source-entry[open]{border:1px solid var(--border-strong);border-radius:10px;background:var(--surface);margin:5px 0}
  .source-entry[open] summary{border-bottom:1px solid var(--border);padding-bottom:6px;margin-bottom:6px}
  .source-entry .ni-bar{margin:8px 0 0}
  .source-entry .ni-bar:empty{display:none}
  .source-entry .source-path{color:var(--text-soft);padding:3px 0}
  .source-entry .source-path::before{content:'·';color:var(--ok);margin-right:7px}
  .source-harvest:not(:empty){padding:7px 10px;margin:7px 0;background:var(--ok-bg);border-radius:8px;color:var(--ok-text)}
  .source-entry .source-group summary{padding:4px 0;color:var(--accent-fg);margin:0;border:0}
  .source-group div{padding:3px 12px 6px}
  .source-entry .badge{margin-right:8px}
  .source-entry strong{font-size:14px}
  .source-entry summary{cursor:pointer}
  .source-entry strong{color:var(--gold);margin-right:10px}
  </style>
  <div class="chips" style="margin-bottom:8px"><button class="chip" id="sourceTab">${L('道具来源','Item sources')}</button>
    <button class="chip on" id="npcTab">${L('NPC物品','NPC items')}</button></div>
  <div id="sourcePane" hidden><div class="ni-bar"><input type="search" id="sourceSearch" placeholder="${L('搜道具、来源、交付任务','Item, source or quest')}">
    <label><input type="checkbox" id="sourceOwned"> ${L('背包已有','In bag')}</label>
    <label><input type="checkbox" id="sourceNeeded"> ${L('任务所需','Quest items')}</label>
    <label><input type="checkbox" id="sourceMissing"> ${L('当前缺料','Missing now')}</label>
    <button type="button" class="chip" id="sourceClear">${L('清空','Clear')}</button>
    <span id="sourceCount" class="sub"></span></div><div id="sourceResults"></div></div>
  <div id="npcPane">
  <div class="search-panel">
   <div class="item-viewbar">
    <button type="button" class="viewbtn" id="iview-item" data-view="item">${L('按物品找','By item')}</button>
    <button type="button" class="viewbtn" id="iview-npc" data-view="npc">${L('按 NPC 看','By NPC')}</button>
   </div>
   <div class="search-fields">
    <label class="search-field"><span>${L('找物品','Find item')}</span><input id="iq" placeholder="${esc(L('不知道名字也行：搜物品名、功效或类型，例如 回复气血 / 药材','Search by item name, effect or type, e.g. heal / herb'))}" value="${esc(itemFilters.q)}"></label>
     <label class="search-field"><span>${L('找 NPC（可选）','Find NPC (optional)')}</span><input id="inpc" placeholder="${esc(L('输入 NPC 名称，与物品条件叠加','Enter NPC name to filter together with item conditions'))}" value="${esc(itemFilters.npc)}"></label>
    </div>
    <div id="ieffect" class="effect-chips"></div>
   </div>
  <div class="filter-bar items">
   <label class="filter-field"><span>${L('在世状态','Alive status')}</span><select id="ialive"><option value="1">${L('只看在世（可交互）','Alive only (interactable)')}</option><option value="">${L('全部（含已不在世）','All (including no longer alive)')}</option><option value="0">${L('只看已不在世','No longer alive only')}</option></select></label>
   <label class="filter-field"><span>${L('关系','Relationship')}</span><select id="irel"><option value="">${L('全部关系','All relationships')}</option><option value="1">${L('只看有交情','Known NPCs only')}</option><option value="0">${L('只看没交情','Strangers only')}</option></select></label>
   <label class="filter-field"><span>${L('品质','Quality')}</span><select id="iquality">${qualityOptions()}</select></label>
   <div class="filter-actions"><button type="button" id="iclear" class="filter-button">${L('清空筛选','Clear filters')}</button></div>
  </div>
  <details class="advanced-filters" id="iadv"><summary>${L('更多筛选','More filters')} <span id="iadvcount" class="filter-count"></span></summary><div class="advanced-grid">
   <label><span>${L('类型','Type')}</span><select id="itype">${opts(types,'类型')}</select></label>
   <label><span>${L('区域','Region')}</span><select id="iregion">${opts(regions,'区域')}</select></label>
   <label><span>${L('具体位置','Location')}</span><select id="ilocation"></select></label>
   <label><span>${L('偷窃','Steal')}</span><select id="isteal"><option value="">${L('全部持有者','All owners')}</option><option value="1">${L('只看可偷','Stealable only')}</option><option value="0">${L('只看不可偷','Not stealable only')}</option></select></label>
    <label><span>${L('索要','Demand')}</span><select id="idemand"><option value="">${L('全部物品','All items')}</option><option value="1">${L('只看当前可索要','Currently demandable only')}</option></select></label>
   <label><span>${L('赠礼','Gift')}</span><select id="igift"><option value="">${L('全部物品','All items')}</option><option value="1">${L('只看可赠','Giftable only')}</option></select></label>
  </div></details>
  <div id="iresult" class="result-info"></div><div id="ilist"></div></div>`;
 function showSources(on){
   $('npcPane').hidden=on;$('sourcePane').hidden=!on;
   $('sourceTab').classList.toggle('on',on);$('npcTab').classList.toggle('on',!on);
 }
 function pathList(paths){
   const groups=new Map();
   for(const text of paths){
     const split=text.indexOf(' · ');
     const kind=split<0?'':text.slice(0,split);
     if(!groups.has(kind))groups.set(kind,[]);
     groups.get(kind).push(text);
   }
   return [...groups].map(([kind,entries])=>{
     if(!kind||entries.length<3)return entries.map(s=>'<div class="source-path">'+esc(s)+'</div>').join('');
     const names=entries.map(s=>s.slice(kind.length+3));
     return `<details class="source-group"><summary>${esc(kind)} · ${names.length}</summary>
       <div>${names.map(esc).join(' / ')}</div></details>`;
   }).join('');
 }
 function drawSources(id,limit=60){
   const term=$('sourceSearch').value.trim().toLowerCase();
   const found=sourceIndex.filter(r=>{
     if(id)return r.id===Number(id);
     if($('sourceOwned').checked&&!(r.owned>0))return false;
     if($('sourceNeeded').checked&&!r.uses?.length)return false;
     if($('sourceMissing').checked&&!(Number.isFinite(r.owned)&&r.uses?.some(u=>u.active&&u.count>r.owned)))return false;
     return !term||[r.name,r.type,...(r.sources||[]),...(r.uses||[]).map(u=>u.name)]
       .join(' ').toLowerCase().includes(term);
   });
   const score=r=>r.name?.toLowerCase()===term?0:r.name?.toLowerCase().startsWith(term)?1:2;
   if(term)found.sort((a,b)=>score(a)-score(b));
   $('sourceCount').textContent=' · '+found.length;
   $('sourceResults').innerHTML=found.slice(0,limit).map(r=>{
     const paths=r.sources||[],uses=r.uses||[];
     const owned=Number.isFinite(r.owned)?`<span class="badge">${L('背包','In bag')} ×${r.owned}</span>`:'';
     const owners=r.npc_listed?entities.button('items',r.name,L('查看关联与持有者','Details and holders')):'';
     const gap=u=>u.done?L(' · 已完成',' · Completed'):u.active&&Number.isFinite(r.owned)&&u.count>r.owned?' · '+L('缺 ','Need ')+(u.count-r.owned):'';
     const links=DATA.enabled.includes('quest')?uses.map(u=>`<button class="chip" data-use="${u.id}">${u.main?L('主线','Main'):L('支线','Side')} · ${esc(u.name)} ${u.submit?L('提交','Submit'):L('收集','Collect')} ×${u.count||'?'}${gap(u)} ↗</button>`).join(' '):'';
     const preview=paths.slice(0,2).join(' / ')||L('来源待识别','Source unknown');
     return `<details class="source-entry" data-material-id="${r.id}"${id||found.length===1?' open':''}><summary><strong>${esc(r.name)}</strong>${owned} ${esc(r.type||'')} · ${esc(preview)}</summary>
       <div class="sub">${esc(r.desc||'')}</div><div class="source-harvest"></div><div class="ni-bar">${links}${owners}</div>${pathList(paths.slice(2))}</details>`;
   }).join('')||L('没有匹配的道具','No matching items');
   if(found.length>limit){
     const more=document.createElement('button');more.className='chip';more.textContent=L('显示更多','Show more');
     more.onclick=()=>drawSources(null,limit+60);$('sourceResults').appendChild(more);
   }
 }
 // 按展开的道具读取同一存档的采集槽。只标记槽位状态，不保证随机产出。
 function harvestLinks(entry){
   const scene=DATA.modules.scene_collect;
   const root=entry.querySelector('.source-harvest');
   if(!root||!entry.isConnected||!entry.open||!m.src||m.src!==scene?.src||m.stamp!==scene.stamp)return;
   const id=Number(entry.dataset.materialId);
   const matches=[];
   for(const room of scene.rows?.harvest_rooms||[]){
     for(const slot of room.slots||[]){
       const material=slot.materials?.find(x=>x.id===id);
       if(!material)continue;
       const state=slot.ready?L('槽位可收','Slot ready'):slot.unknown?L('冷却待核','Time unknown'):L('冷却中','Cooling down');
       matches.push({ready:slot.ready,text:[room.path_text,state,material.random?L('随机','Random'):''].filter(Boolean).join(' · ')});
     }
   }
   if(!matches.length)return;
   const text=[...new Set(matches.sort((a,b)=>Number(b.ready)-Number(a.ready)).map(x=>x.text))];
   root.innerHTML=`<button class="xy-link" data-harvest="${id}">${L('查看采集点','Harvest locations')} ↗</button> `+
     text.slice(0,3).map(esc).join(' / ')+(text.length>3?' …':'');
 }
 $('sourceResults').addEventListener('toggle',e=>{
   const entry=e.target;
   if(!entry.open||!entry.dataset.materialId||!DATA.enabled.includes('scene_collect'))return;
   if(typeof withModuleData==='function')withModuleData('scene_collect',ok=>{if(ok)harvestLinks(entry)});
   else harvestLinks(entry);
 },true);
 $('sourceTab').onclick=()=>{showSources(true);drawSources()};
 $('npcTab').onclick=()=>showSources(false);
 function resetSourceFilters(){
   $('sourceOwned').checked=false;$('sourceNeeded').checked=false;$('sourceMissing').checked=false;
 }
 $('sourceClear').onclick=()=>{resetSourceFilters();$('sourceSearch').value='';drawSources();$('sourceSearch').focus()};
 $('sourceOwned').onchange=$('sourceNeeded').onchange=$('sourceMissing').onchange=()=>drawSources();
 bindDebouncedInput($('sourceSearch'),()=>drawSources());
 $('ilist').onclick=e=>{
   const b=e.target.closest('[data-item-source]');
   if(b)window.PROGRESS_GOTO_items({source:b.dataset.itemSource});
 };
 $('sourceResults').onclick=e=>{
   const route=e.target.closest('[data-harvest]');
   if(route){
     const item=sourceIndex.find(r=>r.id===Number(route.dataset.harvest));
     if(item)window.PROGRESS_GOTO('scene_collect',item.name);
     return;
   }
   const b=e.target.closest('[data-use]');
   if(b)window.PROGRESS_GOTO('quest',{delivery:b.dataset.use});
 };
 window.PROGRESS_GOTO_items=function(name){
  const matches=typeof name==='string'?sourceIndex.filter(r=>r.name===name):[];
  if(name?.source||matches.length&&!matches.some(r=>r.npc_listed)){
   const it=matches[0]||sourceIndex.find(r=>r.id===Number(name.source));
   resetSourceFilters();
   showSources(true);$('sourceSearch').value=it?it.name:'';
   drawSources(name.source||(matches.length===1?it.id:null));
   return progressUI.focus($('sourceResults').querySelector('summary')||$('sourceSearch'));
  }
  name=String(name||'');
  itemView='item';store.set('worldapart.item.view.v1',itemView);
  itemFilters=Object.assign({},ITEM_DEFAULTS,{q:name,alive:''});
  store.set(ITEM_KEY,itemFilters);
  initItems();
  const card=[...document.querySelectorAll('#items .item-group')].find(node=>{
   const g=itemRenderState.groups[node.dataset.item];return !!(g&&g.t.name===name);
  });
  if(card){const box=card.querySelector('.owners');if(box){box.dataset.filled='1';box.innerHTML=itemOwnersHtml(String(card.dataset.item));}}
  return progressUI.reveal(card,$('iq'));
 };
 function updateItemLocations(){
  const locations=uniq(m.rows.filter(r=>!itemFilters.region||(r.region||'未知区域')===itemFilters.region).map(r=>r.location||'未知地点'));
  if(itemFilters.location&&!locations.includes(itemFilters.location))itemFilters.location='';
  $('ilocation').innerHTML=opts(locations,'具体位置');$('ilocation').value=itemFilters.location||'';
 }
 const ADV_KEYS=['type','region','location','steal','demand','gift'];
 function updateAdvCount(){
  const box=$('iadvcount');if(!box)return;
  const count=ADV_KEYS.filter(key=>String(itemFilters[key]||'')!=='').length;
  box.textContent=count?L('（'+count+'）','('+count+')'):'';
 }
 function syncAdvOpen(){const box=$('iadv');if(!box)return;
  if(ADV_KEYS.some(key=>String(itemFilters[key]||'')!==''))box.open=true}
 function saveAndRender(){store.set(ITEM_KEY,itemFilters);updateAdvCount();renderList()}
 function applyView(){
  $('iview-item').classList.toggle('on',itemView==='item');
  $('iview-npc').classList.toggle('on',itemView==='npc');
 }
 $('iview-item').addEventListener('click',()=>{itemView='item';store.set('worldapart.item.view.v1',itemView);applyView();renderList()});
 $('iview-npc').addEventListener('click',()=>{itemView='npc';store.set('worldapart.item.view.v1',itemView);applyView();renderList()});
 $('iregion').value=itemFilters.region||'';updateItemLocations();updateAdvCount();syncAdvOpen();
  function bindDebouncedInput(input,handler){
   if(!input)return;
   let timer=null;
   input.oninput=function(ev){
    if(timer){clearTimeout(timer);timer=null}
    if(ev&&ev.isTrusted===true)timer=setTimeout(()=>{timer=null;handler({target:input})},120);
    else handler(ev&&ev.target?ev:{target:input});
   };
  }
  for(const key of ['alive','rel','q','npc','location','type','quality','steal','demand','gift']){
   const node=$('i'+key);if(!node)continue;node.value=itemFilters[key]??'';
   if(key==='q'||key==='npc')bindDebouncedInput(node,()=>{itemFilters[key]=node.value;saveAndRender()});
   else node.addEventListener('change',()=>{itemFilters[key]=node.value;saveAndRender()});
  }
 $('iregion').addEventListener('change',()=>{itemFilters.region=$('iregion').value;updateItemLocations();saveAndRender()});
  $('iclear').addEventListener('click',()=>{itemFilters=Object.assign({},ITEM_DEFAULTS);store.set(ITEM_KEY,itemFilters);store.set('worldapart.item.view.v1',itemView);initItems()});
 applyView();renderList();
}
function fillOpenItem(event){
 const node=event.target;
 if(!node||!node.classList||!node.open||!node.closest('#items'))return;
 if(node.classList.contains('npc-card')){
  const slots=node.querySelector('.slots');
  if(slots&&!slots.dataset.filled){slots.dataset.filled='1';slots.innerHTML=npcItemsHtml(node.dataset.uid)}
  return;
 }
 if(node.classList.contains('item-group')){
  const owners=node.querySelector('.owners');
  if(owners&&!owners.dataset.filled){owners.dataset.filled='1';owners.innerHTML=itemOwnersHtml(node.dataset.item)}
  return;
 }
 if(node.classList.contains('owner')){
  const box=node.querySelector('.slots');
  if(!box||box.dataset.filled)return;
  box.dataset.filled='1';
  box.innerHTML=npcItemsHtml(node.dataset.uid,node.dataset.item);
 }
}
document.addEventListener('toggle',fillOpenItem,true);
document.addEventListener('xy-restore-open',fillOpenItem,true);
function refreshItemOwners(iid){
 const nodes=document.querySelectorAll('#items .item-group');
 for(const node of nodes){
  if(node.dataset.item!==String(iid))continue;
  const box=node.querySelector('.owners');
  if(!box)return;
  box.dataset.filled='1';
  box.innerHTML=itemOwnersHtml(String(iid));
  return;
 }
}
document.addEventListener('click',event=>{
 if(!event.target.closest('#items'))return;
 const etag=event.target.closest('[data-etag]');
 if(etag){
  const tag=etag.dataset.etag||'';
  itemFilters.q=(String(itemFilters.q||'').trim().toLowerCase()===tag.toLowerCase())?'':tag;
  const input=$('iq');if(input)input.value=itemFilters.q;
  store.set(ITEM_KEY,itemFilters);renderList();
  return;
 }
 const chip=event.target.closest('[data-ch]');
 if(chip){
  const ch=chip.dataset.ch;
  npcChannel=(npcChannel===ch)?'':ch;
  const host=chip.closest('.npc-items');
  if(host)host.outerHTML=npcItemsHtml(host.dataset.uid);
  return;
 }
 const niMore=event.target.closest('[data-ni-more]');
 if(niMore){
  const uid=niMore.dataset.niMore;
  npcPage[uid]=(npcPage[uid]||1)+1;
  const host=niMore.closest('.npc-items');
  if(host)host.outerHTML=npcItemsHtml(host.dataset.uid);
  return;
 }
 const more=event.target.closest('[data-more]');
 if(more){
  const iid=more.dataset.more;
  itemPage[iid]=(itemPage[iid]||1)+1;
  refreshItemOwners(iid);
  return;
 }
 const sort=event.target.closest('[data-sort]');
 if(sort){
  itemSort=sort.dataset.sort;
  store.set('worldapart.item.sort.v1',itemSort);
  document.querySelectorAll('#items .item-group[open]').forEach(node=>refreshItemOwners(node.dataset.item));
 }
});
window.PROGRESS_VIEWS=window.PROGRESS_VIEWS||{};
 registerSearch('items',module=>{
  return (module.catalog||[]).filter(item=>item.name&&item.name!=='未识别物品').map(item=>item.name);
 });
 window.PROGRESS_VIEWS['items']=initItems;
})();
