/* 议事厅：节日时间线、收益建议、速查与洞府状态。 */
(function(){
const KEY='worldapart.hall.ui.v1';
const DEFAULTS={topic:''};
let ui=Object.assign({},DEFAULTS,store.get(KEY,{}));
let cache=null;
const EN=window.XY_LANG==='en';

function T(zh,en){return EN?en:zh}
function N(v){const x=Number(v);return Number.isFinite(x)?x:0}
function pad2(v){const n=N(v);return n<10?'0'+n:String(n)}
function view(){
 if(!cache||cache.m!==DATA.modules.hall){
  const m=DATA.modules.hall||{};
  const r=m.rows||{};
  const map={};
  (r.topics||[]).forEach(t=>{if(t&&t.id)map[t.id]=t});
  cache={m:m,r:r,map:map};
 }
 return cache;
}
function dateText(month,day){return EN?`${N(month)}/${N(day)}`:`${N(month)}月${N(day)}日`}
function dayWord(count){const n=N(count);return EN?`${n} day${n===1?'':'s'}`:`${n} 天`}
function statusLabel(t){
 if(t.status==='active')return T('进行中','Ongoing');
 if(t.status==='done')return T('已过节','Celebrated');
 if(t.status==='upcoming')return T(`还有 ${N(t.days_until)} 天`,`in ${N(t.days_until)}d`);
 if(t.status==='past')return T('已过','Passed');
 return '—';
}
function statusClass(t){return 'hall-state-'+(t.status||'unknown')}
function badgeClass(t){return 'hall-badge '+statusClass(t)}

function selected(){
 const v=view(),rows=v.r.topics||[];
 let t=rows.find(item=>item.id===ui.topic);
 if(!t&&v.r.current)t=rows.find(item=>item.id===v.r.current.topic_id);
 if(!t&&v.r.next)t=rows.find(item=>item.id===v.r.next.topic_id);
 if(!t)t=rows[0];
 return t||null;
}

function heroHtml(r){
 const cur=r.current,nxt=r.next,st=r.stats||{},p=r.pending||{};
 const game=r.game||{};
 let main={};
 if(cur){
  const dl=Math.max(0,N(cur.days_left));
  const finished=cur.status==='done'||cur.done_this_year;
  main={k:T('当前节日','Current festival'),name:cur.name||T('未识别节日','Unknown festival'),nameRaw:!!cur.name,play:cur.play_name||'',
   sub:(finished?T('已过节','Celebrated'):T('进行中','Ongoing'))+(dl?` · ${T('活动期还剩','ends in')} ${dayWord(dl)}`:'')};
 }else if(nxt){
  main={k:T('下一个节日','Next festival'),name:nxt.name||T('未识别节日','Unknown festival'),nameRaw:!!nxt.name,play:nxt.play_name||'',
   sub:`${dateText(nxt.month,nxt.day)}${nxt.next_year?T('（明年）',' (next year)'):''} · ${T('还有','in')} ${dayWord(nxt.days_until)}`};
 }else if((r.topics||[]).length){
  main={k:T('节日','Festivals'),name:T('节日倒计时待计算','Festival countdown unavailable'),nameRaw:false,play:'',
   sub:game.year?T('暂无可预览的节日窗口','No upcoming window'):T('未读取到有效游戏日期，无法计算倒计时','Game date unavailable; cannot compute countdown')};
 }else{
  main={k:T('节日','Festivals'),name:T('暂无节日','No festivals'),nameRaw:false,play:'',
   sub:T('尚未读取到节日配置','No festival data yet')};
 }
 let houseValue=T('无','None'),houseSub=T('暂无待领奖励','No pending rewards');
 if(r.house&&r.house.name){
  houseValue=r.house.name;
  houseSub=T('剩','')+' '+dayWord(r.house.days_left)+(r.house.mult?` · ${T('派遣掉落 ×','Dispatch drops ×')}${r.house.mult}`:'');
 }
 if(p.items){
  houseSub=(r.house&&r.house.name?houseSub+' · ':'')+T(`待领奖励 ${N(p.items)} 件`,`${N(p.items)} pending reward(s)`);
 }
 if(p.kite_wisdom_total){
  houseSub=(r.house&&r.house.name||p.items?houseSub+' · ':'')+T(`待结算悟性 ${N(p.kite_wisdom_total)} 点`,`${N(p.kite_wisdom_total)} wisdom pending`);
 }
 const gameSub=game.year
  ?T(`游戏内 ${N(game.year)} 年 ${N(game.month)} 月 ${N(game.day)} 日`,`Game date ${N(game.year)}-${pad2(game.month)}-${pad2(game.day)}`)
  :T('未读取到游戏时间','Game date unavailable');
 return `<div class="hall-summary">
  <div class="hall-stat hall-primary">
   <div class="k">${esc(main.k)}</div>
   <div class="v">${main.nameRaw?`<span data-loc="raw">${esc(main.name)}</span>`:esc(main.name)}${main.play?`<small data-loc="raw">${esc(main.play)}</small>`:''}</div>
   <div class="s">${esc(main.sub)}</div>
  </div>
  <div class="hall-stat">
   <div class="k">${T('今年已过节','Celebrated this year')}</div>
   <div class="v">${N(st.done_this_year)}<small>/ ${N(st.total)}</small></div>
   <div class="s">${T('已过窗口','Past')} ${N(st.past)} · ${T('未到','Upcoming')} ${N(st.upcoming)} · ${esc(gameSub)}</div>
  </div>
  <div class="hall-stat">
   <div class="k">${T('洞府加成','Residence bonus')}</div>
   <div class="v ${r.house&&r.house.name?'':'hall-muted'}">${r.house&&r.house.name?`<span data-loc="raw">${esc(r.house.name)}</span>`:esc(houseValue)}</div>
   <div class="s">${esc(houseSub)}</div>
  </div>
 </div>`;
}

function festsHtml(rows,sel){
 if(!rows.length)return `<div class="empty">${T('尚未读取到节日配置','No festival data yet')}</div>`;
 const cols=Math.max(1,Math.min(rows.length,8));
 return `<div class="hall-fests" style="--hall-cols:${cols}" role="tablist" aria-label="${T('节日活动','Festival activities')}">`+rows.map(row=>{
  const on=sel&&row.id===sel.id;
  const sub=(row.play_name?`<span data-loc="raw">${esc(row.play_name)}</span> · `:'')+`${esc(dateText(row.month,row.day))} · ${esc(dayWord(row.days))}`;
  return `<button type="button" class="hall-fest${on?' on':''}" data-hall-topic="${esc(row.id)}" role="tab" aria-selected="${on?'true':'false'}">
   <span class="hall-fest-top"><span class="hall-fest-name" data-loc="raw">${esc(row.name)}</span><span class="hall-badge ${statusClass(row)}">${esc(statusLabel(row))}</span></span>
   <span class="hall-fest-sub">${sub}</span>
  </button>`;
 }).join('')+`</div>`;
}

function tierFavor(amount,tiers,favors){
 let value=N((favors||[])[0]);
 (tiers||[]).forEach((tier,index)=>{
  if(N(amount)>=N(tier)&&favors&&favors[index+1]!=null)value=N(favors[index+1]);
 });
 return value;
}
function tierThreshold(amount,tiers){
 let value=0;
 (tiers||[]).forEach(tier=>{if(N(amount)>=N(tier))value=Math.max(value,N(tier))});
 return value;
}

function guideTips(t){
 const g=t.guide||{},lines=[];
 if(g.type==='hongbao'){
  const tiers=(g.tiers||[]).map(N),favors=(g.favors||[]).map(N);
  if(tiers.length&&favors.length){
 const fav=amount=>tierFavor(amount,tiers,favors);
   const small=N(g.small),big=N(g.big);
   const smallBase=tierThreshold(small,tiers),bigBase=tierThreshold(big,tiers);
   const tiersText=tiers.map((amount,index)=>`${amount}→+${N(favors[index+1])}`).join(T('、',', '));
   const costs=tiers.map((amount,index)=>({amount,favor:N(favors[index+1]),cost:amount/Math.max(1,N(favors[index+1]))}));
   const best=costs.slice().sort((a,b)=>a.cost-b.cost)[0];
   if(tiersText){
    lines.push(best&&costs.length>1
     ?T(`手填：${tiersText}；最省的是 ${best.amount} 档（约 ${Math.round(best.cost)} 灵石/点），同一预算优先分给更多人。`,
      `Custom: ${tiersText}; best value is ${best.amount} (~${Math.round(best.cost)} stones per favor). Spread the same budget across more kindred.`)
     :T(`手填：${tiersText}。`,`Custom: ${tiersText}.`));
   }
   const presets=[];
   if(smallBase>0&&smallBase<small){
    presets.push(T(`小红包 ${small} 仍为 +${fav(small)}（手填 ${smallBase} 可省 ${small-smallBase}）`,
     `small ${small} still gives +${fav(small)} (custom ${smallBase} saves ${small-smallBase})`));
   }
   if(bigBase>0&&bigBase<big){
    presets.push(T(`大红包 ${big} 仍为 +${fav(big)}（手填 ${bigBase} 可省 ${big-bigBase}）`,
     `big ${big} still gives +${fav(big)} (custom ${bigBase} saves ${big-bigBase})`));
   }
   if(presets.length)lines.push(T(`一键红包：${presets.join('；')}。`,`Presets: ${presets.join('; ')}.`));
  }
 }else if(g.type==='riddle'){
  const count=(g.items||[]).length;
  lines.push(T(`先点开下方灯谜速查看提示或谜底；谜底别名也算答对，每道题不要浪费 ${N(g.tries)} 次机会。`,
   `Open the riddle lookup below for hints or answers; accepted aliases count. Don't waste the ${N(g.tries)} tries per riddle.`));
  if(count)lines.push(T(`配置收录 ${count} 道固定灯谜，可按谜面、谜底、别名、提示或出题人搜索。`,
   `${count} fixed riddles in config — search by riddle text, answer, alias, hint, or setter.`));
 }else if(g.type==='kite'){
  const wisdom=(g.wisdom||[]).map(N);
  if(wisdom.length>=2)lines.push(T(`收益核心是悟性：基础 +${wisdom[0]}，认对人 +${wisdom[1]}；优先拿满辨认分。`,
   `Wisdom is the main reward: +${wisdom[0]} base, +${wisdom[1]} when identified correctly; aim for full recognition.`));
  lines.push(T('纸鸢寄语会按模板嵌入姓名线索，认人时看纸鸢上的字面线索，不要死背固定句子。',
   'Kite messages embed name clues into templates — read the clue on the kite instead of memorizing fixed sentences.'));
 }else if(g.type==='debate'){
  const agree=N(g.agree_favor),both=N(g.both_favor);
  lines.push(T(`单选一席：同好每人 +${agree}；两样都包：全席每人 +${both}。`,
   `Pick one side: +${agree} per ally; wrap both: +${both} for everyone.`));
  lines.push(T(`总好感按人数算：单选多数席 = ${agree} × 最多一方人数；两样都包 = ${both} × 总人数。人数接近或想兼顾两席再两样都包。`,
   `Total favor: majority side = ${agree} × larger side; both = ${both} × all. Wrap both when sides are close or you want to include everyone.`));
 }else if(g.type==='couplet'){
  const house=t.house||{};
  if(house.name||N(house.days)){
   lines.push(T(`尽早完成拿洞府「${house.name||'加成'}」${N(house.days)} 日（普通派遣掉落 ×${N(house.mult)/1000}），早拿早用。`,
    `Finish early for the ${N(house.days)}-day residence bonus (dispatch drops ×${N(house.mult)/1000}) and start using it sooner.`));
  }
  lines.push(T('对句不唯一：下方速查有固定上联和参考下联，可当用词与思路。',
   'Couplets are open-ended: the lookup below has fixed upper lines and reference lower lines for wording and ideas.'));
 }
 return lines;
}

function lookupHtml(t){
 const g=t.guide||{};
 if(g.type==='hongbao'){
  const tiers=(g.tiers||[]).map(N),favors=(g.favors||[]).map(N);
  if(!tiers.length)return '';
  const rows=[];
  tiers.forEach((amount,index)=>rows.push({amount,favor:index+1<favors.length?favors[index+1]:favors[favors.length-1],preset:false}));
  if(N(g.small))rows.push({amount:N(g.small),favor:tierFavor(g.small,tiers,favors),preset:true});
  if(N(g.big))rows.push({amount:N(g.big),favor:tierFavor(g.big,tiers,favors),preset:true});
  return `<div class="hall-side-title">${T('档位速算','Tier quick math')}</div>
   <table class="hall-tiers"><thead><tr><th>${T('灵石','Stones')}</th><th>${T('好感','Favor')}</th><th></th></tr></thead><tbody>`+
   rows.map(row=>`<tr><td>${row.amount}</td><td>+${row.favor}</td><td><span class="hall-tier-tag"${row.preset?'':' style="visibility:hidden"'}>${T('一键','preset')}</span></td></tr>`).join('')+
   `</tbody></table>`;
 }
 if(g.type==='riddle'||g.type==='couplet'){
  const items=g.items||[];
  if(!items.length)return '';
  const isRiddle=g.type==='riddle';
  const title=isRiddle
   ?T(`灯谜速查（${items.length} 题 · 含谜底）`,`Riddle lookup (${items.length} · answers)`)
   :T(`对句参考（${items.length} 组 · 含下联）`,`Couplet refs (${items.length} · lower lines)`);
  const placeholder=isRiddle
   ?T('搜谜面、谜底、别名、提示或出题人','Search riddle, answer, alias, hint or setter')
   :T('搜上联、参考下联或出题人','Search upper line, reference or setter');
  const rows=items.map(it=>{
   if(isRiddle){
    const alts=(it.alts||[]).filter(x=>x&&x!==it.answer);
   return `<div class="hall-lookup-item">
    <div class="hall-lk-q" data-loc="raw">${esc(it.text||'')}</div>
    <div class="hall-lk-a"><b>${T('谜底','Answer')}</b><span data-loc="raw">${esc(it.answer||'')}</span>${alts.length?`<span class="hall-lk-alt">${T('也算对','also ok')}：<span data-loc="raw">${esc(alts.join(EN?', ':'、'))}</span></span>`:''}</div>
     ${it.hint?`<div class="hall-lk-hint"><b>${T('提示','Hint')}</b><span data-loc="raw">${esc(it.hint)}</span></div>`:''}
     ${it.npc?`<div class="hall-lk-npc">${T('出题人','Setter')}：<span data-loc="raw">${esc(it.npc)}</span></div>`:''}
    </div>`;
   }
   const refs=(it.refs||[]).filter(Boolean);
   return `<div class="hall-lookup-item">
    <div class="hall-lk-q" data-loc="raw">${esc(it.text||'')}</div>
    <div class="hall-lk-a"><b>${T('参考下联','Ref.')}</b><span data-loc="raw">${esc(refs[0]||'')}</span>${refs.length>1?`<span class="hall-lk-alt">${T('另一参考','Alt.')}：<span data-loc="raw">${esc(refs.slice(1).join(EN?'; ':'；'))}</span></span>`:''}</div>
    ${it.npc?`<div class="hall-lk-npc">${T('出题人','Setter')}：<span data-loc="raw">${esc(it.npc)}</span></div>`:''}
   </div>`;
  }).join('');
  return `<details class="hall-lookup"><summary><span class="hall-lookup-title">${esc(title)}</span><span class="hall-lookup-more">${T('点开速查','Open')}</span></summary>
   <div class="hall-lookup-body">
    <input type="search" class="hall-lookup-search" placeholder="${esc(placeholder)}" aria-label="${esc(placeholder)}">
    <div class="hall-lookup-list">${rows}<div class="hall-lookup-empty" style="display:none">${T('没有匹配的条目','No matches')}</div></div>
   </div>
  </details>`;
 }
 return '';
}

function guideHtml(t){
 const parts=[];
 if(t.gain)parts.push(`<div class="hall-gain"><span class="hall-gain-k">${T('奖励','Rewards')}</span><span data-loc="raw">${esc(t.gain)}</span></div>`);
 const tips=guideTips(t);
 if(tips.length)parts.push(`<div class="hall-guide"><div class="hall-side-title">${T('攻略建议','Guide')}</div><ul>${tips.map(line=>`<li>${esc(line)}</li>`).join('')}</ul></div>`);
 return parts.join('');
}

function remindersHtml(t){
 const list=Array.isArray(t.reminders)?t.reminders:[];
 if(!list.length)return '';
 return `<div class="hall-reminds">`+list.map(rem=>{
  if(rem.type==='kite_wisdom'){
   const names=(rem.names||[]).slice(0,3);
   const more=(rem.names||[]).length>names.length?T(' 等',' etc.'):'';
   return `<div class="hall-remind"><b>${T('待结算悟性','Pending wisdom')}</b><span>${esc(T(`${N(rem.count)} 位仙友 · 共 ${N(rem.total)} 点`,`${N(rem.count)} kindred · ${N(rem.total)} total`))}${names.length?` · <span data-loc="raw">${esc(names.join(EN?', ':'、'))}</span>${esc(more)}`:''}</span></div>`;
  }
  return '';
 }).join('')+`</div>`;
}

function curHtml(t){
 const cur=t.cur;
 if(!cur)return '';
 const parts=[];
 if(N(cur.participant_count))parts.push(T(`${N(cur.participant_count)} 位仙友`,`${N(cur.participant_count)} participant${N(cur.participant_count)===1?'':'s'}`));
 parts.push(cur.done?T('已完成','Finished'):T('进行中','In progress'));
 return `<div class="hall-cur">
  <span class="hall-cur-tag">${T('本轮','This round')}</span>
  <span>${esc(parts.join(' · '))}</span>
  ${cur.summary?`<span class="hall-cur-sum" data-loc="raw">${esc(cur.summary)}</span>`:''}
 </div>`;
}

function dateLine(t){
 const bits=[`${dateText(t.month,t.day)} · ${dayWord(t.days)}`];
 if(t.effective_days!=null&&Number.isFinite(Number(t.effective_days))&&N(t.effective_days)!==N(t.days)){
  bits.push(T(`窗口内可玩 ${dayWord(t.effective_days)}`,`${dayWord(t.effective_days)} playable in window`));
 }
 if(t.status==='active'&&N(t.days_left))bits.push(T(`活动期还剩 ${dayWord(t.days_left)}`,`${dayWord(t.days_left)} left`));
 if(t.done_this_year)bits.push(T('今年已过节','Celebrated this year'));
 else if(t.last_done_year)bits.push(T(`上次完成 ${N(t.last_done_year)} 年`,`Last celebrated year ${N(t.last_done_year)}`));
 if((t.status==='past'||t.status==='done')&&N(t.days_until)){
  const prefix=t.next_year?T('明年','next year')+' ':'';
  bits.push(T(`下次 ${prefix}${dateText(t.month,t.day)}，还有 ${dayWord(t.days_until)}`,`Next ${prefix}${dateText(t.month,t.day)}, in ${dayWord(t.days_until)}`));
 }
 return bits.join(' · ');
}

function stepsHtml(t){
 const steps=(Array.isArray(t.steps)?t.steps:[]).filter(s=>s&&s.title);
 const list=steps.length
  ?`<div class="hall-steps">${steps.map((s,i)=>`<div class="hall-step"><i>${i+1}</i><div class="hall-step-body"><b data-loc="raw">${esc(s.title)}</b>${s.tip?`<span data-loc="raw">${esc(s.tip)}</span>`:''}</div></div>`).join('')}</div>`
  :'';
 const theme=t.theme?`<div class="hall-theme">${T('话题参考','Chat topics')}：<span data-loc="raw">${esc(t.theme)}</span></div>`:'';
 return list||theme?`<div class="hall-howto">${list}${theme}</div>`:'';
}

function detailHtml(t){
 if(!t)return `<div class="hall-detail"><div class="empty">${T('尚未读取到节日配置','No festival data yet')}</div></div>`;
 const side=lookupHtml(t);
 const hasSide=!!side;
 return `<div class="hall-detail">
  <div class="hall-detail-head">
   <span class="hall-detail-title" data-loc="raw">${esc(t.name)}</span>
   <span class="hall-badge ${statusClass(t)}">${esc(statusLabel(t))}</span>
   <span class="hall-detail-date">${esc(dateLine(t))}</span>
  </div>
  <div class="hall-detail-grid${hasSide?'':' single'}">
   <div class="hall-detail-main">
    ${remindersHtml(t)}
    ${guideHtml(t)}
    ${stepsHtml(t)}
    ${curHtml(t)}
   </div>
   ${hasSide?`<div class="hall-detail-side">${side}</div>`:''}
  </div>
 </div>`;
}

function warningsHtml(r){
 const list=(r.warnings||[]).slice();
 if(!list.length)return '';
 return `<details class="hall-warn"><summary>${T('数据提示','Data notes')}（${list.length}）</summary>${list.map(text=>`<div>${esc(text)}</div>`).join('')}</details>`;
}

function footHtml(r){
 const bits=[];
 if(N(r.hall_level))bits.push(`${T('议事厅','Hall')} Lv${N(r.hall_level)}`);
 if(N(r.default_days))bits.push(T(`节日从当天起持续 ${N(r.default_days)} 个游戏内日`,`Each festival lasts ${N(r.default_days)} in-game days`));
 return bits.length?`<div class="hall-foot">${bits.map(esc).join(' · ')}</div>`:'';
}

function render(){
 const v=view(),r=v.r,box=$('hall');
 if(!box)return;
 const t=selected();
 if(t&&t.id&&ui.topic!==t.id){ui.topic=t.id;store.set(KEY,ui)}
 box.innerHTML=sourceHtml(v.m)
  +heroHtml(r)
  +festsHtml(r.topics||[],t)
  +detailHtml(t)
  +footHtml(r)
  +warningsHtml(r);
 box.querySelectorAll('[data-hall-topic]').forEach(node=>{
  node.addEventListener('click',()=>{ui.topic=node.getAttribute('data-hall-topic');store.set(KEY,ui);render()});
 });
 box.querySelectorAll('.hall-lookup-search').forEach(input=>{
  input.addEventListener('input',()=>{
   const root=input.closest('.hall-lookup');if(!root)return;
   const query=input.value.trim().toLowerCase();
   let shown=0;
   root.querySelectorAll('.hall-lookup-item').forEach(item=>{
    const hit=!query||(item.textContent||'').toLowerCase().includes(query);
    item.style.display=hit?'':'none';if(hit)shown++;
   });
   const empty=root.querySelector('.hall-lookup-empty');if(empty)empty.style.display=shown?'none':'';
  });
 });
}

function initHall(){
 if(!DATA.modules||!DATA.modules.hall)return;
 render();
}
window.PROGRESS_VIEWS=window.PROGRESS_VIEWS||{};
window.PROGRESS_VIEWS['hall']=initHall;
})();
