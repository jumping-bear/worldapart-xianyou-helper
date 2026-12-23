/* 境界修为：当前进度、突破清单与材料获取图鉴。 */
(function(){
var KEY='worldapart.realm.v1';
var state=Object.assign({q:'',filter:'all',realm:0,expandAll:0,aux:{}},store.get(KEY,{}));
var L=function(zh,en){return (typeof LANG!=='undefined'?LANG:window.XY_LANG)==='en'?en:zh};
function rawLoc(v,fallback){return v&&v!==fallback?' data-loc="raw"':''}
function save(){store.set(KEY,state)}
function qcls(q){return qClass(q,'q')}
function pctText(value){return Math.round(Number(value)||0)+'%'}
function fmtYears(days,years){
  var y=Number(years)||0,d=Number(days)||0;
  if(!d)return '—';
  if(y>=1){var ys=(y>=10?Math.round(y):y.toFixed(1));return L(ys+' 年（'+d+' 天）',ys+' years ('+d+' days)')}
  return L(d+' 天',d+' days');
}
function kindText(kind){
  return ({official:L('官方','Official'),quest:L('任务','Quest'),monster:L('妖兽','Monsters'),
    auction:L('拍卖','Auction'),tournament:L('赛事','Tournament'),worldboss:L('镇劫','World Boss'),
    explore:L('秘宝','Exploration'),shop:L('商店','Shop'),event:L('奇遇','Event'),
    steal:L('偷窃','Steal'),unknown:L('缺来源','No source')}[kind]||L('来源','Source'));
}
function modLabel(mod){
  return ({quest:L('任务页','Quests'),hongchen:L('红尘页','Hongchen'),event:L('奇遇页','Events')}[mod]||L('任务页','Quests'));
}
function questStateText(s){
  if(s.state===null||s.state===undefined||s.state==='')return '';
  return ({0:L('可接取','Available'),1:L('进行中','In progress'),2:L('已完成','Completed'),
    3:L('已提交','Submitted'),4:L('已失败','Failed'),5:L('已放弃','Abandoned'),
    6:L('待提交','Ready to submit')}[Number(s.state)]||L('未知状态','Unknown'));
}
var SPAWNED={};

function confTip(conf){
  return ({official:L('游戏内标注的获取途径','Route marked in game'),derived:L('由掉落表反推的获取途径','Derived from drop tables'),
    mechanic:L('机制可行，但需要 NPC 恰好持有','Mechanically possible, but an NPC must happen to hold it'),
    none:L('配置里没有正常获取途径','No normal source in config')}[conf]||'');
}

function srcChip(s){
  var detailText=s.detail==='稀有妖兽'?L('稀有妖兽','Rare monster'):(s.detail==='普通妖兽'?L('普通妖兽','Normal monster'):s.detail);
  var detail=detailText?`<em${detailText===s.detail?rawLoc(s.detail,''):''}>${esc(detailText)}</em>`:'';
  var stText=questStateText(s);
  var state=stText?`<span class="st st-${s.state}">${esc(stText)}</span>`:'';
  var mod=s.link_module||'quest';
  var jump=s.link&&s.quest_name?`<button type="button" class="rsrc-jump" data-quest="${esc(s.quest_name)}" data-module="${esc(mod)}" title="${esc(L('前往查看：','View: '))}${esc(s.quest_name)}" data-loc="raw">${esc(modLabel(mod))}</button>`:'';
  var labelRaw=(s.kind==='official'||s.kind==='monster');
  var labelHtml=labelRaw?`<span data-loc="raw">${esc(s.label||'')}</span>`:esc(s.label||'');
  return `<span class="rsrc k-${s.kind} c-${s.conf||'derived'}" title="${esc(confTip(s.conf))}">`+
    `<i>${esc(kindText(s.kind))}</i>${labelHtml}${detail}${state}${jump}</span>`;
}
function groupSources(sources,skipSteal){
  var groups={},order=[];
  (sources||[]).forEach(function(s){
    if(s.kind==='steal'&&skipSteal)return;
    if(s.kind==='unknown')return;
    var key=s.kind+'|'+s.label;
    if(!groups[key]){groups[key]={kind:s.kind,label:s.label,conf:s.conf,details:[],state:s.state,state_name:s.state_name,quest:s.quest,quest_name:s.quest_name,link:s.link,link_module:s.link_module};order.push(key)}
    if(s.detail&&groups[key].details.indexOf(s.detail)<0)groups[key].details.push(s.detail);
  });
  return order.map(function(key){
    var g=groups[key];
    var detail=g.details.length>2
      ?g.details.slice(0,2).join(L('、',', '))+L(' 等 '+g.details.length+' 项', ' etc. ('+g.details.length+' total)')
      :g.details.join(L('、',', '));
    return srcChip({kind:g.kind,label:g.label,detail:detail,conf:g.conf,state:g.state,state_name:g.state_name,quest:g.quest,quest_name:g.quest_name,link:g.link,link_module:g.link_module});
  }).join('');
}
function uniqLabels(sources,kinds){
  var seen={},out=[];
  (sources||[]).forEach(function(s){
    if(kinds&&kinds.indexOf(s.kind)<0)return;
    var text=s.label||'';if(!text||seen[text])return;seen[text]=1;out.push(text);
  });
  return out;
}

function matUse(row){
  var used=(row.used||[]).map(function(u){return u.label}).filter(Boolean);
  return used.length?used:[L('突破配置未引用','Not referenced by breakthrough config')];
}

function expGap(t){return Math.max(0,(Number(t.exp_need)||0)-(Number(t.exp_have)||0))}
function qnameOf(q){return typeof qName==='function'?qName(q):''}

function matNeedRow(entry){
  var cat=(DATA.modules.realm.byId||{})[entry.id]||{};
  var ok=entry.owned>=entry.need;
  var labels=uniqLabels(cat.sources,['official','auction','tournament','worldboss','explore','shop','event']);
  if(labels.length>3)labels=labels.slice(0,3);
  var nameText=entry.name||cat.name;
  return `<div class="rneed ${ok?'ok':'miss'}">
    <span class="rn-dot ${qcls(cat.quality)}" title="${esc(qnameOf(cat.quality))}"></span>
    ${nameText?`<span class="rn-name" data-loc="raw">${esc(nameText)}</span>`:`<span class="rn-name">${esc(L('未识别物品','Unknown item'))}</span>`}
    <span class="rn-count">${entry.owned}/${entry.need}</span>
    ${labels.length?`<span class="rn-src" data-loc="raw">${esc(labels.join(' · '))}</span>`:''}
    ${cat.has_source?'':'<span class="rn-warn">'+esc(L('游戏未标注来源','Source not marked in game'))+'</span>'}
    ${entry.auction&&entry.auction.length?`<span class="rn-tag">${esc(L('本期拍卖有','In current auction'))}</span>`:''}
    ${entry.held&&entry.held.length?`<span class="rn-tag steal">${esc(L(entry.held.length+' 人持有',entry.held.length+(entry.held.length===1?' NPC holding':' NPCs holding')))}</span>`:''}
  </div>`;
}

function battleText(b){
  if(!b)return L('无','None');
  var bits=[L('坚持 '+(b.turns||'?')+' 回合','Survive '+(b.turns||'?')+' turns')];
  if(b.invincible)bits.push(L('敌人无敌','Enemy invincible'));
  if(!b.escape)bits.push(L('不可逃跑','No escape'));
  return bits.join(L('、',' · '));
}
function battleMain(b){
  if(!b)return L('无','None');
  return L('坚持 '+(b.turns||'?')+' 回合','Survive '+(b.turns||'?')+' turns');
}
function battleSub(b){
  if(!b)return '';
  var bits=[];
  if(b.invincible)bits.push(L('敌人无敌','Enemy invincible'));
  if(!b.escape)bits.push(L('不可逃跑','No escape'));
  return bits.join(' · ');
}

function rewardHtml(r){
  if(!r)return '';
  var bits=[];
  if(r.lifespan&&r.lifespan>r.lifespan_now)bits.push(esc(L('寿元上限 ','Lifespan cap '))+r.lifespan_now+' → '+r.lifespan);
  if(r.path)bits.push(esc(L('道途点 +','Path points +'))+r.path);
  if(r.spirit)bits.push(esc(L('灵根点 +','Spirit root points +'))+r.spirit);
  var d=r.delta||{},names=(DATA.modules.realm||{}).attr_names||{};
  Object.keys(d).forEach(function(k){
    var v=Number(d[k])||0;if(!v||k==='999')return;
    if(names[k])bits.push('<span data-loc="raw">'+esc(names[k])+'</span> +'+v);
    else bits.push(esc(L('未识别属性','Unknown attribute'))+' +'+v);
  });
  return bits.join(' · ');
}

function noSourceWarn(mats){
  var names=(mats||[]).filter(function(e){
    var cat=(DATA.modules.realm.byId||{})[e.id]||{};
    return !cat.has_source;
  }).map(function(e){return e.name||'未识别'});
  if(!names.length)return '';
  return `<div class="rwarn">注意：${esc(names.join('、'))} 在当前游戏配置里没有获取途径，可能尚未投放；如果背包或 NPC 处已有，请先保留。</div>`;
}

function monsterHtml(mo){
  if(!mo)return '';
  var spawns=mo.spawns||[],rare=mo.rare_spawns||[],teams=mo.teams||[];
  var auxSpawns=mo.aux_spawns||[],auxTeams=mo.aux_teams||[];
  var stageMatNames=mo.stage_mat_names||[];
  var stageMats=stageMatNames.join('、')||'';
  var auxMats=(mo.aux_mat_names||[]).join('、')||'—';
  function row(item){
    var mats=(item.mats_names||[]).join('、');
    return `<div class="rmon-row${item.rare?' rare':''}">
      <span class="rmon-space"${rawLoc(item.space_name,'未识别地点')}>${esc(item.space_name||'')}</span>
      <b${rawLoc(item.name,'')}>${esc(item.name||'')}</b>
      <span class="rmon-tag${item.rare?' rare':''}">${item.rare?L('稀有','Rare'):L('普通','Normal')}</span>
      <span class="rmon-mat">${esc(L('掉落','Drops'))} <span data-loc="raw">${esc(mats)}</span></span>
    </div>`;
  }
  function rows(list){return list.map(function(x){return row(x)}).join('')}
  function planRows(list,limit){
    return (list||[]).slice(0,limit||6).map(function(t){
      var mats=(t.mats_names||[]).join('、');
      return `<div class="rmon-row${t.rare?' rare':''}">
        <b${rawLoc(t.name,'')}>${esc(t.name||'')}</b>
        <span class="rmon-tag${t.rare?' rare':''}">${t.rare?L('稀有','Rare'):L('普通','Normal')}</span>
        <span class="rmon-mat">${esc(L('掉落','Drops'))} <span data-loc="raw">${esc(mats)}</span></span>
        ${t.places_text?`<span class="rmon-places">${esc(L('候选刷新点','Spawn pools'))}：<span data-loc="raw">${esc(t.places_text)}</span></span>`:''}
      </div>`;
    }).join('');
  }
  var rareTeamMap={},rareTeams=[];
  teams.concat(auxTeams).forEach(function(t){
    if(!t.rare||rareTeamMap[t.id])return;
    rareTeamMap[t.id]=1;rareTeams.push(t);
  });
  var rareBlock='';
  if(rare.length)rareBlock=rows(rare);
  else if(rareTeams.length){
    rareBlock=`<div class="rmon-none">${esc(L('当前所需材料的稀有妖兽均未在场；下列队伍的候选刷新点与单次刷新概率可用来蹲点：','Needed rare monsters are not spawned; candidate pools and per-spawn chances:'))}</div>`+planRows(rareTeams,8);
  }else{
    rareBlock=`<div class="rmon-none">${esc(L('当前目标材料没有稀有妖兽掉落，主要靠普通妖兽或其他途径获取。','Target materials have no rare monster drops; check normal monsters or other sources.'))}</div>`;
  }
  var unspawnedTeams=teams.filter(function(t){return !t.spawned});
  var body='';
  if(spawns.length)body=rows(spawns);
  else if(!teams.length)body=`<div class="rmon-none">${esc(L('目标材料没有妖兽掉落，主要靠拍卖 / 赛事 / 任务 / 秘宝等其他途径。','Target materials have no monster drops; check auctions, tournaments, quests or exploration.'))}</div>`;
  else body=`<div class="rmon-none">${esc(L('掉落目标材料的队伍当前均未刷新，候选队伍与刷新点如下：','No teams dropping target materials are currently spawned. Candidate teams and pools:'))}</div>`+planRows(teams,8);
  if(spawns.length&&unspawnedTeams.length){
    body+=`<div class="rmon-sub">${esc(L('其余未刷新的掉落队伍与候选点','Other unspawned drop teams and pools'))}</div>`+planRows(unspawnedTeams,6);
  }
  var missing=(mo.missing_names||[]).length?
    `<div class="rmon-miss">${esc(L('没有妖兽掉落的材料：','Materials with no monster drop:'))}<span data-loc="raw">${esc(mo.missing_names.join('、'))}</span></div>`:'';
  var auxBlock='';
  if(auxTeams.length){
    var shown={};
    spawns.forEach(function(x){shown[x.team+'|'+x.space]=1});
    rare.forEach(function(x){shown[x.team+'|'+x.space]=1});
    var auxNow=auxSpawns.filter(function(x){return !shown[x.team+'|'+x.space]});
    var auxBody=auxNow.length?rows(auxNow):
      (auxSpawns.length?`<div class="rmon-none">${esc(L('会掉助道灵物的相关妖兽已在上方列出','Relevant optional-material monsters are listed above'))}</div>`:
        `<div class="rmon-none">${esc(L('会掉助道灵物的队伍当前均未刷新，候选刷新点：','Optional-material teams not spawned. Candidate pools:'))}</div>`+planRows(auxTeams.filter(function(t){return !t.spawned}),6));
    auxBlock=`<div class="rmon-sub">${esc(L('助道灵物 · 妖兽刷新','Optional materials · monster spawns'))}</div>${auxBody}`+
      `<div class="rmon-miss">${esc(L('可从妖兽获得的助道灵物：','Optional materials available from monsters:'))}<span data-loc="raw">${esc((mo.aux_covered_names||[]).join('、')||auxMats)}</span>${esc(L('；其余助道灵物主要来自拍卖 / 任务 / 商店等途径。','; remaining optional materials come from auctions, quests or shops.'))}</div>`;
  }
  var rareTotal=Number(mo.rare_spawn_count!=null?mo.rare_spawn_count:rare.length)||0;
  var relTotal=Number(mo.relevant_total!=null?mo.relevant_total:(spawns.length+rare.length+auxSpawns.length))||0;
  var rareNeeded=Number(mo.rare_needed)||rareTeams.length||0;
  var stateCls=(rareTotal||relTotal)?'ok':'idle';
  // 结论放在摘要行：优先回答痛点①「所需材料的稀有妖兽有没有刷」，再看相关妖兽总处数。
  var stateText='';
  if(rareNeeded){
    stateText=(rareTotal?L('稀有已刷 '+rareTotal+' 处','Rare spawned ×'+rareTotal):L('稀有未刷','Rare not spawned'))+
      (relTotal?' · '+L('相关共 '+relTotal+' 处','Related ×'+relTotal):'');
  }else{
    stateText=relTotal?L('已刷新 '+relTotal+' 处','Spawned ×'+relTotal):L('本轮无刷新','None spawned');
  }
  var refresh=mo.refresh_until?`<span class="rmon-count">${esc(L('候选点最早重抽','Earliest re-roll'))} <span data-loc="raw">${esc(mo.refresh_until)}</span></span>`:'';
  var refreshDays=Number(mo.refresh_days)||30;
  var note=L('每个场景从自己的候选妖兽（scene_monsters）里按 refresh_weight 权重抽取（权重 0 的候选只有在该池权重全为 0 时才参与等概率兜底）。某场景刷出妖兽后按游戏时间进入刷新冷却（约 '+refreshDays+' 天，取常量 WILD_MONSTER_REFRESH_DAYS），冷却到期后再次进入或触发刷新时才重抽，并非全地图同一天统一重置；已刷出的妖兽未被击败前不会因冷却结束而消失。助道灵物不计入突破材料缺口。','Each space draws from its own scene_monsters by refresh_weight (weight-0 candidates only get equal odds when the whole pool has weight 0). After a monster spawns, that space enters a cooldown (WILD_MONSTER_REFRESH_DAYS, default '+refreshDays+' days); re-roll happens after cooldown on entry/refresh, not on one global date. An un-defeated monster is not cleared when cooldown ends. Optional materials are excluded from breakthrough gaps.');
  var stageSub=mo.stage_label?`<span data-loc="raw">${esc(mo.stage_label)}</span> · `:'' ;
  return `<details class="rmon">
    <summary class="rmon-head">
      <b>${esc(L('妖兽刷新','Monster spawns'))}</b>
      <span class="rmon-sum">${esc(L('全地图 · ','All maps · '))}${stageMats?`<span data-loc="raw">${esc(stageMats)}</span>`:esc(L('目标材料','target mats'))}</span>
      <span class="rmon-state ${stateCls}">${stateText}</span>
      ${refresh}
    </summary>
    <div class="rmon-body">
      <div class="rmon-sub">${esc(L('所需材料稀有妖兽（全地图）','Rare monsters for needed materials (all maps)'))}</div>
      ${rareBlock}
      <div class="rmon-sub">${stageSub}${esc(L('掉落材料 · 妖兽刷新','Drop materials · spawns'))}</div>
      ${body}${missing}
      ${auxBlock}
      <div class="rmon-note">${esc(note)}</div>
    </div>
  </details>`;
}

function phaseNoteText(block){
  if(block&&block.material_free){
    var freeText=L('魔修天赋免材料已生效：当前魔气已达标，本次阶段突破无需消耗材料（境界突破仍需材料）。','Demonic material-free effect active: current demonic qi meets the threshold, so this phase breakthrough costs no materials (realm breakthroughs still require materials).');
    return (Number(block.days)>0)?freeText+' '+L('突破耗时 '+Number(block.days)+' 天。','Breakthrough takes '+Number(block.days)+' days.'):freeText;
  }
  if(block&&block.kind==='layer')return L('修为满即可升层，不需要材料','Full exp is enough to advance a layer; no materials needed.');
  if(block&&block.kind==='realm')return L('失败会倒退 1 层修为','Failure rolls back 1 layer of exp');
  var days=Number(block&&block.days)||0;
  return L('修为满 + 阶段材料即可突破，无失败风险'+(days>0?'；突破耗时 '+days+' 天':''),'Full exp + phase materials required; no failure risk'+(days>0?'; breakthrough takes '+days+' days':''));
}

function targetHtml(t){
  if(!t)return '';
  var kind=t.version_locked?L('版本上限','Version cap'):({layer:L('升层','Layer up'),phase:L('阶段突破','Phase breakthrough'),realm:L('境界突破','Realm breakthrough'),cap:L('已到上限','Cap reached')}[t.kind]||L('突破','Breakthrough'));
  var gap=expGap(t);
  var rows=(t.materials||[]).map(matNeedRow).join('');
  var extra='';
  if(t.kind==='realm'){
    var methods=(t.rate&&t.rate.methods||[]).map(function(m){
      return `<span class="rmethod"><span data-loc="raw">${esc(m.name)}</span> · ${m.need} ${esc(L('件辅材','optional mats'))} · ${pctText(m.rate)}</span>`;
    }).join('');
    extra=`<div class="rgrid">
      <div><span>${esc(L('成功率','Success rate'))}</span><b>${pctText(t.rate.base)}${t.rate.limit?' → '+pctText(t.rate.max):''}</b><em>${t.rate.limit?esc(L('基础 → 满配（'+t.rate.limit+' 件辅材）','Base → max ('+t.rate.limit+' optional mats)')):esc(L('无辅材','No optional mats'))}</em></div>
      <div><span>${esc(L('突破耗时','Breakthrough time'))}</span><b>${esc(fmtYears(t.days,t.years))}</b><em>${esc(L('期间不获得修为','No exp gained during it'))}</em></div>
      <div><span>${esc(L('验证战斗','Validation battle'))}</span><b>${esc(battleMain(t.battle))}</b><em>${esc(battleSub(t.battle)||L('突破验证副本','Breakthrough validation battle'))}</em></div>
      <div><span>${esc(L('失败代价','Failure penalty'))}</span><b class="bad">${esc(L('修为倒退 1 层','Lose 1 layer of exp'))}</b><em>${esc(L('连续失败会累计记录','Consecutive failures are recorded'))}</em></div>
    </div>`;
    if(methods)extra+=`<div class="rmethods"><span>${esc(L('突破方式','Breakthrough method'))}</span>${methods}</div>`;
  }
  var reward=rewardHtml(t.rewards);
  if(reward)extra+=`<div class="rreward"><span>${esc(L('突破奖励','Breakthrough rewards'))}</span>${reward}</div>`;
  var gapLine=gap?L('还差 '+gap+' 修为','Exp needed: '+gap):L('修为已满','Exp full');
  var rawTitle=String(t.label||'').replace(/（境界突破）|（阶段突破）| · 已达开放上限$/,'');
  var titleHtml=`<b><span data-loc="raw">${esc(rawTitle)}</span>${t.kind==='cap'&&!t.version_locked?esc(' · '+L('已达开放上限','Open cap reached')):''}</b>`;
  var noteText=t.version_locked?L('更高境界暂未开放，需游戏后续版本解锁；当前已达本版本进度上限。','Higher realms are locked until a future game version. You have reached this version\'s cultivation cap.'):phaseNoteText(t);
  return `<div class="rtarget k-${t.kind}">
    <div class="rt-head"><span class="rt-kind">${esc(kind)}</span>${titleHtml}
      <span class="rt-exp">${esc(gapLine)}</span></div>
    ${rows?`<div class="rt-mats">${rows}</div>`:`<div class="rt-none">${esc(noteText)}</div>`}
    ${extra}
    ${(rows&&noteText&&t.kind!=='realm')?`<div class="rt-note">${esc(noteText)}</div>`:''}
  </div>`;
}

/* ---------------- 助道灵物（辅材）选择 ---------------- */
function auxRealm(){return (DATA.modules.realm||{}).realm||{}}
function auxIds(){
  var key=String((auxRealm()||{}).id||'0');
  if(!state.aux||typeof state.aux!=='object')state.aux={};
  if(!Array.isArray(state.aux[key]))state.aux[key]=[];
  return state.aux[key];
}
function auxItems(){
  var byId=(DATA.modules.realm||{}).byId||{};
  return (auxRealm().optional||[]).map(function(opt){
    var cat=byId[opt.id]||{};
    var src=(cat.sources||[]).filter(function(s){return s.kind!=='steal'&&s.kind!=='unknown'})[0];
    return {
      id:opt.id, name:cat.name||'未识别', bonus:Number(opt.bonus)||0,
      attrs:(opt.attrs||[]).filter(function(a){return a&&a.name}),
      owned:Number(cat.owned)||0, has:!!cat.has_source,
      src:src?src.label:''
    };
  }).sort(function(a,b){
    return (b.owned>0)-(a.owned>0)||b.bonus-a.bonus||a.id-b.id;
  });
}
function auxHtml(){
  var realm=auxRealm(), items=auxItems();
  if(!items.length)return '';
  var limit=Number(realm.optional_limit)||0;
  var base=Number(realm.rate)||0;
  var ids=auxIds();
  var top=items.slice().sort(function(a,b){return b.bonus-a.bonus}).slice(0,limit||items.length);
  var max=Math.min(100,base+top.reduce(function(sum,x){return sum+x.bonus},0));
  var selected=items.filter(function(x){return ids.indexOf(x.id)>=0});
  var sum=selected.reduce(function(total,x){return total+x.bonus},0);
  var rows=items.map(function(x){
    var on=ids.indexOf(x.id)>=0;
    var full=!on&&limit&&ids.length>=limit;
    var attrText=x.attrs.map(function(a){return a.text}).join('、');
    return `<label class="raux-i${on?' on':''}${full?' full':''}">
      <input type="checkbox" data-id="${x.id}"${on?' checked':''}${full?' disabled':''}>
      <span class="raux-name" data-loc="raw">${esc(x.name)}</span>
      <span class="raux-bonus">+${x.bonus}%</span>
      <span class="raux-owned${x.owned?'':' none'}">${esc(x.owned?L('持有 '+x.owned,'Owned: '+x.owned):L('未持有','Not owned'))}</span>
      ${attrText?`<span class="raux-attrs" data-loc="raw">${esc(attrText)}</span>`:''}
      ${x.has?'':'<span class="raux-warn">'+esc(L('无来源','No source'))+'</span>'}
      ${x.src?`<span class="raux-src" data-loc="raw">${esc(x.src)}</span>`:''}
    </label>`;
  }).join('');
  var agg={},order=[];
  selected.forEach(function(x){
    x.attrs.forEach(function(a){
      var key=a.name+'|'+(a.format==null?'':a.format);
      if(!agg[key]){agg[key]={name:a.name,format:a.format,value:0};order.push(key)}
      agg[key].value+=Number(a.value)||0;
    });
  });
  var totals=order.map(function(key){
    var item=agg[key],value=Math.round(item.value*10)/10;
    return item.name+' +'+value+(item.format===2?'%':'');
  });
  return `<div class="raux" data-limit="${limit}">
    <div class="raux-head">
      <b>${esc(L('助道灵物','Optional materials'))}</b>
      <span>${esc(L('最多选 '+(limit||'?')+' 件，成功率和属性只在本次突破生效','Select up to '+(limit||'?')+' items; success rate and attribute bonuses apply only to this breakthrough'))}</span>
      <div class="raux-sum">${esc(L('已选','Selected'))} <b>${selected.length}</b>/${limit||'?'} · ${base}% + ${sum}% = <b class="ok">${Math.min(100,base+sum)}%</b> <em>${esc(L('满配 '+max+'%','Max '+max+'%'))}</em></div>
    </div>
    <div class="raux-list">${rows}</div>
    ${totals.length?`<div class="raux-total">${esc(L('属性合计：','Total attributes: '))}<span data-loc="raw">${esc(totals.join(L('、',', ')))}</span></div>`:''}
    <div class="raux-tip">${esc(L('优先带已持有、加成高的；缺的辅材可在下方材料图鉴筛「本境界辅材」查获取途径。','Prioritize optional materials you own with higher bonuses; filter the material catalog below by realm optional materials to find sources.'))}</div>
  </div>`;
}
function bindAux(){
  var boxes=document.querySelectorAll('#realm .raux');
  boxes.forEach(function(box){
    if(box.dataset.bound)return;
    box.dataset.bound='1';
    var limit=Number(box.dataset.limit)||0;
    box.querySelectorAll('input[type=checkbox]').forEach(function(cb){
      cb.onchange=function(){
        var ids=auxIds().slice(),id=Number(cb.dataset.id);
        if(cb.checked){
          if(limit&&ids.length>=limit){cb.checked=false;return}
          if(ids.indexOf(id)<0)ids.push(id);
        }else{
          ids=ids.filter(function(x){return x!==id});
        }
        var key=String((auxRealm()||{}).id||'0');
        state.aux[key]=ids;save();
        var html=auxHtml();
        boxes.forEach(function(b){if(b===box)b.outerHTML=html;else b.outerHTML=auxHtml()});
        bindAux();
      };
    });
  });
}

function effectChips(row){
  var list=[],seen={};
  (row.used||[]).forEach(function(u){
    var text='',cls='',qty=Number(u.qty)||1;
    if(u.kind==='realm'){text=L('境界突破必需 ×','Realm breakthrough required ×')+qty;cls='need'}
    else if(u.kind==='phase'){text=L('阶段突破必需 ×','Phase breakthrough required ×')+qty;cls='need'}
    else if(u.kind==='optional'){
      var bonusText=L('成功率 +','Success rate +')+(u.bonus||0)+'%';
      if(!seen[bonusText]){seen[bonusText]=1;list.push({text:bonusText,cls:'bonus'})}
      (u.attrs||[]).forEach(function(attr){
        if(attr.text&&!seen[attr.text]){seen[attr.text]=1;list.push({text:attr.text,cls:'attr',raw:true})}
      });
      return;
    }
    if(text&&!seen[text]){seen[text]=1;list.push({text:text,cls:cls})}
  });
  if(!list.length)list.push({text:L('未在突破配置中使用','Not used in breakthrough config'),cls:'none'});
  return list.map(function(x){return '<span class="reff '+x.cls+'"'+(x.raw?' data-loc="raw"':'')+'>'+esc(x.text)+'</span>'}).join('');
}

function stealText(steal){
  var m=/(\d+(?:\.\d+)?)\s*%/.exec(steal.detail||'');
  var rate=m?m[1]:'?';
  return L('基础成功率 '+rate+'%（需 NPC 持有），被发现会降低好感与声望',
    'Base success rate '+rate+'% (requires an NPC to hold the item); if discovered, affinity and reputation decrease');
}

function matCard(row){
  var q=qcls(row.quality);
  var used=matUse(row);
  var sources=groupSources(row.sources,true)||'<span class="rmuted">'+esc(L('暂无正常获取途径','No normal source available'))+'</span>';
  var avail=[];
  avail.push(esc(L('背包','Bag'))+' <b>'+row.owned+'</b>');
  if(row.held&&row.held.length)avail.push('NPC: <span data-loc="raw">'+row.held.map(function(h){return esc(h.name)+'×'+h.count}).join(L('、',', '))+'</span>');
  else avail.push(esc(L('NPC 持有：无','NPC holding: none')));
  if(row.auction&&row.auction.length)avail.push(esc(L('本期拍卖','Current auction'))+': <span data-loc="raw">'+row.auction.map(function(a){return esc(a.venue)+'×'+a.qty}).join(L('、',', '))+'</span>');
  else avail.push(esc(L('本期拍卖：未刷出','Current auction: not listed')));
  var srcKinds=[];
  (row.sources||[]).forEach(function(s){
    var k=s.kind==='steal'?'':kindText(s.kind);
    if(k&&srcKinds.indexOf(k)<0)srcKinds.push(k);
  });
  var badges='';
  if(row.current)badges+=`<span class="rm-badge need">${esc(L('当前缺 '+Math.max(0,(row.need||1)-row.owned),'Missing '+Math.max(0,(row.need||1)-row.owned)))}</span>`;
  if(row.optional)badges+=`<span class="rm-badge optional">${esc(L('本境界辅材','Realm optional mat'))}</span>`;
  if(row.owned>0)badges+=`<span class="rm-badge have">${esc(L('持有 '+row.owned,'Owned '+row.owned))}</span>`;
  var bonus=(row.used||[]).filter(function(u){return u.kind==='optional'})[0];
  if(bonus){
    var attrText=(bonus.attrs||[]).map(function(a){return a.text}).join('、');
    badges+=`<span class="rm-badge bonus" title="${esc(attrText)}" data-loc="raw">+${bonus.bonus||0}%</span>`;
  }
  if(row.auction&&row.auction.length)badges+=`<span class="rm-badge auction">${esc(L('本期拍卖','In auction'))}</span>`;
  if(row.held&&row.held.length)badges+=`<span class="rm-badge steal">${esc(L('NPC持有','NPC holding'))}</span>`;
  if((row.sources||[]).some(function(s){return s.kind==='monster'})){
    var isSpawned=!!SPAWNED[row.id];
    badges+=`<span class="rm-badge ${isSpawned?'spawn':'nospawn'}">${esc(isSpawned?L('妖兽已刷新','Monsters spawned'):L('妖兽未刷新','Monsters unspawned'))}</span>`;
  }
  if(!row.has_source)badges+=`<span class="rm-badge none">${esc(L('无来源','No source'))}</span>`;
  else if(row.best_conf==='official')badges+=`<span class="rm-badge official">${esc(L('官方途径','Official source'))}</span>`;
  else badges+=`<span class="rm-badge derived">${esc(L('反推途径','Derived source'))}</span>`;
  var warn=row.has_source?'':`<div class="rwarn">${esc(row.held&&row.held.length?L('游戏当前没有标注这件材料的正常获取途径；有 NPC 持有，可尝试索要或偷窃。','The game does not mark a normal source for this material; some NPCs hold it, so try asking or stealing.'):L('游戏当前没有标注这件材料的正常获取途径，可能尚未投放。','The game does not mark a normal source for this material; it may not be obtainable yet.'))}</div>`;
  var steal=(row.sources||[]).filter(function(s){return s.kind==='steal'})[0];
  var qname=qnameOf(row.quality);
  var nameHtml=(row.name&&row.name!=='未识别物品')?`<span class="rm-name" data-loc="raw">${hi(row.name,state.q||'')}</span>`:`<span class="rm-name">${esc(L('未识别物品','Unknown item'))}</span>`;
  return `<details class="rmat ${row.current?'current':''}" data-id="${row.id}">
    <summary>
      <span class="rm-dot ${q}" title="${esc(qname)}"></span>
      ${nameHtml}
      ${qname?`<span class="rm-quality ${q}">${esc(qname)}</span>`:''}
      <span class="rm-type" data-loc="raw">${esc(row.type_label||'')}</span>
      <span class="rm-used" data-loc="raw">${esc(used[0]||'')}</span>
      <span class="rm-src" title="${esc(L('获取途径','Source types'))}">${esc(srcKinds.join(' · ')||L('无正常来源','No normal source'))}</span>
      <span class="rm-badges">${badges}</span>
    </summary>
    <div class="rmbody">
      ${entities.button('realm',row.name,L('查看关联','Details'))}
      ${row.desc?`<div class="rmdesc" data-loc="raw">${esc(row.desc)}</div>`:''}
      <div class="rmline"><b>${esc(L('用途','Used for'))}</b><div class="rtags">${used.map(function(u){return '<span class="rtag" data-loc="raw">'+esc(u)+'</span>'}).join('')}</div></div>
      <div class="rmline"><b>${esc(L('效果','Effects'))}</b><div class="reffs">${effectChips(row)}</div></div>
      <div class="rmline"><b>${esc(L('获取途径','Sources'))}</b><div class="rsrcs">${sources||'<span class="rmuted">'+esc(L('暂无记录','No records'))+'</span>'}</div></div>
      ${steal?`<div class="rmline"><b>${esc(L('偷窃','Steal'))}</b><span class="rmuted">${esc(stealText(steal))}</span></div>`:''}
      <div class="rmline"><b>${esc(L('当前','Current'))}</b><span class="rmuted">${avail.join(' | ')}</span></div>
      ${warn}
    </div>
  </details>`;
}

function renderMats(){
  var m=DATA.modules.realm,host=$('realm-mats');if(!m||!host)return;
  // 妖兽刷新集合按物品 id 记录，覆盖所有当前在场且会掉突破材料的队伍（含普通队伍与助道灵物）。
  SPAWNED={};
  var mo=m.monsters||{};
  (mo.spawned_mat_ids||[]).forEach(function(id){SPAWNED[Number(id)]=true});
  var rows=m.materials||[];
  var q=(state.q||'').trim().toLowerCase();
  var selectedRealm=Number(state.realm)||0;
  if(['all','current','optional','sourced','unsourced','available'].indexOf(state.filter)<0)state.filter='all';
  var picked=rows.filter(function(row){
    if(selectedRealm&&Number(row.realm)!==selectedRealm)return false;
    if(state.filter==='current'&&!row.current)return false;
    if(state.filter==='optional'&&!row.optional)return false;
    if(state.filter==='sourced'&&!row.has_source)return false;
    if(state.filter==='unsourced'&&row.has_source)return false;
    if(state.filter==='available'&&!(row.owned>0||(row.held||[]).length||(row.auction||[]).length))return false;
    if(!q)return true;
    var hay=[row.name,row.desc,row.type_label,(row.used||[]).map(function(u){return u.label}).join(' '),
      (row.sources||[]).map(function(s){return s.label+' '+s.detail}).join(' ')].join(' ').toLowerCase();
    return hay.indexOf(q)>=0;
  });
  picked.sort(function(a,b){
    return (b.current?1:0)-(a.current?1:0)||(Number(a.realm)-Number(b.realm))||
      (Number(a.type)-Number(b.type))||(Number(b.quality)-Number(a.quality))||(a.id-b.id);
  });
  host.innerHTML=picked.length?picked.map(matCard).join(''):'<div class="empty">'+esc(L('没有符合条件的材料','No matching materials'))+'</div>';
  if(state.expandAll)document.querySelectorAll('#realm-mats .rmat').forEach(function(d){d.open=true});
  var expand=$('realm-expand');if(expand)expand.textContent=state.expandAll?L('收起全部','Collapse all'):L('展开全部','Expand all');
  var count=$('realm-count');if(count)count.textContent=L('显示 ','Showing ')+picked.length+' / '+rows.length;
  document.querySelectorAll('#realm-filters .chip').forEach(function(btn){
    btn.classList.toggle('on',btn.id==='realm-only'?!!selectedRealm:btn.dataset.filter===state.filter);
  });
  var only=$('realm-only');
  if(only){
    var realmName='';
    (m.realms||[]).forEach(function(r){if(Number(r.id)===selectedRealm)realmName=r.name});
    only.style.display=selectedRealm?'':'none';
    if(selectedRealm)only.innerHTML='<span data-loc="raw">'+esc(realmName)+'</span> <i>×</i>';
  }
}

function renderRoadmap(m){
  var rank={},order=0;
  (m.realms||[]).forEach(function(realm){(realm.phases||[]).forEach(function(pid){
    var phase=(m.phases||{})[String(pid)];if(!phase)return;
    (phase.layers||[]).forEach(function(lid){rank[String(lid)]=order++});
  })});
  var current=m.layer?String(m.layer.id):'';
  return (m.realms||[]).map(function(realm){
    var phases=(realm.phases||[]).map(function(pid){
      var phase=(m.phases||{})[String(pid)];if(!phase)return '';
      var major=Number(m.current_major_version)||1;
      var dots=(phase.layers||[]).map(function(lid){
        var info=(m.layers||{})[String(lid)]||{};
        var isLocked=!!(info.vreq&&Number(info.vreq)>major);
        var cls=(lid===Number(current)?'now':(rank[String(lid)]<rank[current]?'past':''))+(isLocked?' locked':'');
        var mat=(phase.mats||[]).map(function(x){return ((m.byId||{})[x.id]||{}).name||'未识别'}).join('、');
        var tip=L(phase.name+' '+(info.layer||'')+' 层 · 修为 '+(info.exp||0)+(mat?' · 阶段材料：'+mat:''),phase.name+' layer '+(info.layer||'')+' · exp '+(info.exp||0)+(mat?' · phase mats: '+mat:''));
        if(isLocked)tip+=' · '+L('需版本 '+info.vreq+' 解锁','Requires version '+info.vreq);
        return `<i class="rdot ${cls}" title="${esc(tip)}" data-loc="raw"></i>`;
      }).join('');
      return `<div class="rphase"><span data-loc="raw">${esc(phase.name)}</span><div class="rdots">${dots}</div></div>`;
    }).join('');
    var isNow=Number(realm.id)===Number((m.realm||{}).id);
    return `<button type="button" class="rmap-realm${isNow?' now':''}" data-realm="${realm.id}">
      <div class="rr-name"><span data-loc="raw">${esc(realm.name)}</span>${isNow?'<em>'+esc(L('当前','Now'))+'</em>':''}</div>
      <div class="rr-sub">${realm.days?esc(L('突破耗时 '+fmtYears(realm.days,realm.years),'Breakthrough: '+fmtYears(realm.days,realm.years))):esc(L('版本上限','Version cap'))}</div>
      <div class="rr-phases">${phases}</div>
    </button>`;
  }).join('');
}

function miniRow(title,block,meta){
  var rows=(block.materials||[]).map(matNeedRow).join('');
  var note=phaseNoteText(Object.assign({kind:'phase'},block));
  return `<div class="rmini">
    <div class="rmini-head"><b>${esc(title)}</b><span>${meta||''}</span></div>
    ${rows?`<div class="rt-mats">${rows}</div>`:`<div class="rt-note">${esc(note)}</div>`}
    ${rows?`<div class="rt-note">${esc(note)}</div>`:''}
  </div>`;
}

function renderRealm(){
  var host=$('realm');if(!host)return;
  var m=DATA.modules.realm;
  if(!m||!m.ok){host.innerHTML=sourceHtml(m||{})+'<div class="empty">'+esc(L('暂无可用的境界数据，请确认存档已导出。','No cultivation data available. Export the save first.'))+'</div>';return}
  var byId={};(m.materials||[]).forEach(function(row){byId[row.id]=row});m.byId=byId;

  var phaseLayers=(m.phase&&m.phase.layers)||[];
  var layerIndex=phaseLayers.indexOf(m.layer.id);
  var layerNo=layerIndex>=0?layerIndex+1:(m.layer.layer||1);
  var lastText=m.last?L(' · 上次突破 '+m.last.years+' 年（护法 '+m.last.friends+' 位）',' · Last breakthrough: '+m.last.years+' years ('+m.last.friends+' allies)'):'';
  var failText=(m.failure&&m.failure.streak)?L(' · 连续失败 '+m.failure.streak+' 次',' · '+m.failure.streak+' consecutive failures'):'';
  var hero=`<div class="rhero">
    <div class="rhero-main">
      <div class="rrealm"><span data-loc="raw">${esc(m.realm.name||'')}</span> <span data-loc="raw">${esc(m.phase.name||'')}</span>
        <em>${layerNo} / ${phaseLayers.length||'?'} ${esc(L('层','layers'))}</em></div>
      <div class="rexp"><b>${esc(L('修为','Exp'))}</b> ${m.exp} / ${m.need||'?'}</div>
      <div class="rbar"><i style="width:${m.pct}%"></i></div>
      <div class="rmeta">${esc(L('积攒修为 ','Reserve exp '))}${m.reserve} / ${m.reserve_limit||'?'}${esc(lastText)}${esc(failText)}</div>
    </div>
  </div>`;

  var sp=m.spirit||{},spc=sp.config||{};
  var spiritLine=`<div class="rspirit"><span class="rs-ic">${esc(L('灵','Qi'))}</span>${esc(L('永久灵眼 '+(sp.permanent_count||0)+' 个（已吸 '+(sp.permanent_exp||0)+'/'+(sp.permanent_total||0)+'）','Permanent spots: '+(sp.permanent_count||0)+' (absorbed '+(sp.permanent_exp||0)+'/'+(sp.permanent_total||0)+')'))}<i>·</i>${esc(L('本轮灵眼 '+(sp.cycle_count||0)+' 个','Current-cycle spots: '+(sp.cycle_count||0)))}`+
    (spc.total?`<i>·</i>${esc(L('每眼 '+spc.total+' 修为 · 每次拖动 '+spc.drag+' 修为',spc.total+' exp per spot · '+spc.drag+' exp per drag'))}`:'')+`</div>`;
  var counts={all:(m.materials||[]).length,current:0,optional:0,sourced:0,unsourced:0,available:0};
  (m.materials||[]).forEach(function(row){
    if(row.current)counts.current++;
    if(row.optional)counts.optional++;
    if(row.has_source)counts.sourced++;else counts.unsourced++;
    if(row.owned>0||(row.held||[]).length||(row.auction||[]).length)counts.available++;
  });

  var next=m.next||{};
  // 后续突破只保留一份紧凑清单：阶段突破与境界突破分开列，避免和主目标重复整卡。
  var later='';
  if(next.kind!=='realm'){
    var laterRows=[];
    if(next.kind==='layer'&&m.phase_preview){
      laterRows.push(miniRow(L('阶段突破','Phase breakthrough'),m.phase_preview,esc(L('修为满 + 阶段材料','Full exp + phase materials'))));
    }
    if(m.preview){
      var pr=m.preview.rate||{};
      var prepTitle=m.preview.locked?L('本境界突破（后续版本开放 · 提前备料）','Realm breakthrough (future version · prepare ahead)'):L('本境界突破（提前准备）','Realm breakthrough (prepare ahead)');
      var prepMeta=L('成功率 '+pctText(pr.base||0)+' → 满配 '+pctText(pr.max||0)+' · '+fmtYears(m.preview.days,m.preview.years),
        'Success rate '+pctText(pr.base||0)+' → max '+pctText(pr.max||0)+' · '+fmtYears(m.preview.days,m.preview.years));
      laterRows.push(miniRow(prepTitle,m.preview,esc(prepMeta)));
      laterRows.push(auxHtml());
    }
    if(laterRows.length){
      later=`<details class="rfold"><summary>${esc(L('接下来还要准备','Also prepare'))} <em>${esc(L('阶段突破 / 本境界突破','Phase / realm breakthrough'))}</em></summary>
        <div class="rfold-body">${laterRows.join('')}</div></details>`;
    }
  }

  var hint=next.version_locked?L('当前版本上限','Version cap'):({layer:L('只差修为','Exp only'),phase:L('修为 + 阶段材料','Exp + phase materials'),realm:L('修为 + 材料 + 验证战斗','Exp + materials + validation battle'),cap:L('当前上限','Current cap')}[next.kind||'']||'');
  host.innerHTML=sourceHtml(m)+hero+
    `<div class="rsec rsec-top"><h2>${esc(L('突破目标','Breakthrough target'))}</h2><span class="rsec-hint">${esc(hint)}</span></div>`+
    targetHtml(next)+monsterHtml(m.monsters)+spiritLine+(next.kind==='realm'?auxHtml():'')+later+
    `<div class="rsec"><h2>${esc(L('材料图鉴','Material catalog'))}</h2><span class="rsec-hint" id="realm-count"></span></div>
     <div class="rtools">
       <input id="realm-q" class="rsearch" type="search" placeholder="${esc(L('搜索材料名、用途或来源','Search material, use or source'))}" value="${esc(state.q||'')}">
       <div class="chips" id="realm-filters">
         <button type="button" class="chip" data-filter="all">${esc(L('全部','All'))} <i>${counts.all}</i></button>
         <button type="button" class="chip" data-filter="current">${esc(L('当前缺口','Current gaps'))} <i>${counts.current}</i></button>
         <button type="button" class="chip" data-filter="optional">${esc(L('本境界辅材','Realm optional'))} <i>${counts.optional}</i></button>
         <button type="button" class="chip" data-filter="sourced">${esc(L('有来源','Sourced'))} <i>${counts.sourced}</i></button>
         <button type="button" class="chip" data-filter="unsourced">${esc(L('无来源','Unsourced'))} <i>${counts.unsourced}</i></button>
         <button type="button" class="chip" data-filter="available">${esc(L('当前可拿','Available'))} <i>${counts.available}</i></button>
         <button type="button" class="chip" id="realm-only" data-filter="realm">${esc(L('本境界','This realm'))} <i>×</i></button>
         <button type="button" class="chip action" id="realm-expand">${esc(L('展开全部','Expand all'))}</button>
       </div>
       <span class="rtools-note">${esc(L('点击境界卡片可只看该境界材料','Click a realm card to filter its materials'))}</span>
     </div>
     <div class="rmats" id="realm-mats"></div>
     <details class="rfold">
       <summary>${esc(L('境界路线图','Realm roadmap'))} <em>${esc(L('共 '+counts.all+' 件突破材料',counts.all+' breakthrough materials'))}</em></summary>
       <div class="rfold-body"><div class="rmap">${renderRoadmap(m)}</div></div>
     </details>
      <details class="rfold">
        <summary>${esc(L('规则说明','Rules'))} <em>${esc(L('突破类型、来源标记与成功率','Breakthrough types, source tags and success rate'))}</em></summary>
        <div class="rfold-body"><div class="tip">${esc(L('升层只看修为；阶段突破要修为满 + 当前阶段所列材料；境界突破要修为满 + 当前境界所列材料并进入验证战斗，失败会倒退 1 层修为。材料列表内所有物品均须各自满足数量并逐项扣除，件数随配置自动派生（不固定为 1 件或 4 件）。魔修天赋「魔破天关」类效果在魔气达标时可免阶段突破材料（境界突破不免），以游戏内突破面板为准。','Layer ups only need exp. Phase breakthroughs need full exp plus all listed phase materials; realm breakthroughs need full exp, realm materials and a validation battle, with failure rolling back 1 layer of exp. Every listed material must meet its required count and is consumed item by item. Demonic material-free effects waive phase materials once demonic qi meets the threshold (not realm breakthroughs); follow the in-game panel.'))}<br>
        ${esc(L('版本上限由配置决定：目标层的 version_required 不超过当前游戏主版本（CURRENT_GAME_REALM_VERSION）才可继续升层/突破；化神后若配置新增境界行与层，会自动接入，不受 NPC 配招常量 VERSION_EFFECTIVE_REALM_LIMIT 限制。','Version cap is derived from layer version_required vs CURRENT_GAME_REALM_VERSION, never from the NPC skill-picking constant VERSION_EFFECTIVE_REALM_LIMIT.'))}<br>
        ${esc(L('材料来源标记：「官方」是游戏内标注的获取途径；「拍卖 / 赛事 / 镇劫 / 秘宝 / 商店 / 奇遇」是从掉落表反推出来的具体玩法；「缺来源」表示当前配置没有正常获取途径，可能尚未投放。','Source tags: Official means marked in game; Auction / Tournament / World Boss / Exploration / Shop / Event are derived from drop tables; No source means no normal route is configured and it may not be obtainable yet.'))}<br>
        ${esc(L('成功率按配置推算（基础成功率 + 辅材加成；游戏内还会叠加气运属性、局外效果与护法等修正，上限取常量 REALM_BREAKTHROUGH_SUCCESS_RATE_MAX）。偷窃需要 NPC 恰好持有该物品。助道灵物的属性加成只在本次突破生效。','Success rate shown = base + selected optional bonuses; in-game luck attribute, out-of-game effects and allies also apply. Optional-material attribute buffs last only for that breakthrough.'))}</div></div>
      </details>`;

  var input=$('realm-q');
  if(input)input.oninput=function(){state.q=this.value;save();renderMats()};
  document.querySelectorAll('#realm-filters .chip').forEach(function(btn){
    btn.onclick=function(){
      if(btn.id==='realm-expand'){state.expandAll=state.expandAll?0:1;save();renderMats();return}
      if(btn.id==='realm-only'){state.realm=0;state.filter='all'}
      else if(btn.dataset.filter)state.filter=btn.dataset.filter;
      save();renderMats();
    };
  });
  document.querySelectorAll('.rmap-realm').forEach(function(btn){
    btn.onclick=function(){
      var id=Number(btn.dataset.realm);
      state.realm=Number(state.realm)===id?0:id;
      state.filter='all';
      save();renderMats();
      var mats=$('realm-mats');if(mats&&state.realm)mats.scrollIntoView({behavior:'smooth',block:'start'});
    };
  });
  bindAux();
  renderMats();
}
window.PROGRESS_VIEWS=window.PROGRESS_VIEWS||{};
// 材料来源里的「任务页」按钮：切到任务页并按任务名过滤。
document.addEventListener('click',function(e){
  var btn=e.target.closest?e.target.closest('.rsrc-jump'):null;
  if(!btn)return;
  e.preventDefault();e.stopPropagation();
  var name=btn.getAttribute('data-quest');
  var key=btn.getAttribute('data-module')||'quest';
  if(!window.PROGRESS_GOTO||!window.PROGRESS_GOTO(key,name)){
    btn.textContent=L('未启用','Unavailable');
    setTimeout(function(){btn.textContent=modLabel(key)},1500);
  }
});
registerSearch('realm',module=>(module.materials||[]).map(row=>row.name));
window.PROGRESS_GOTO_realm=function(name){
  const material=(DATA.modules.realm.materials||[]).find(row=>row.name===name);
  if(!material)return false;
  state.realm=0;
  state.filter='all';
  state.q=name;
  renderRealm();
  const card=[...document.querySelectorAll('#realm-mats .rmat')].find(node=>node.dataset.id===String(material.id));
  return progressUI.reveal(card,$('realm-q'));
};
window.PROGRESS_VIEWS['realm']=renderRealm;
})();
