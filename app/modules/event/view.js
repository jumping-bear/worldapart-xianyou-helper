/* 奇遇：页面渲染（自 output.py 原样搬入）。 */
(function(){
const EVENT_FILTER_KEY='worldapart.event.filters.v1';
function initEvent(){
 const m=DATA.modules&&DATA.modules.event;if(!m)return;
 const host=$('event'),st=m.rows||{},rows=st.rows||[],catalog=st.reward_index||[];
 const stats=st.stats||{},metaStats=st.meta_stats||{};
 if(!rows.length&&!catalog.length){host.innerHTML=sourceHtml(m)+'<div class="empty">暂无奇遇配置</div>';return}
 const byId={};rows.forEach(r=>byId[r.id]=r);
 const childrenOf={};rows.forEach(r=>{if(r.parent&&byId[r.parent])(childrenOf[r.parent]=childrenOf[r.parent]||[]).push(r)});
 const topRows=rows.filter(r=>!(r.parent&&byId[r.parent]));
 const groupMembers=r=>[r].concat(childrenOf[r.id]||[]);
 const itemNames={};catalog.forEach(x=>itemNames[x.item]=x.name);
 const condQuests=st.cond_quests||{},condItems=st.cond_items||{},openState={};
 const rawSpan=t=>`<span data-loc="raw">${esc(t)}</span>`;
 const attrs=st.attrs||{},money=st.money||0,ch=st.character||DATA.character||{};
 let state=Object.assign({q:'',status:'',open:'',realm:'',mode:'event',missing:false,condOnly:false,itemQuality:'',itemType:'',itemUse:false,itemSort:'score',focus:0},store.get(EVENT_FILTER_KEY,{}));
 const gradeName=g=>(st.grades||{})[String(g)]||('第'+(g||'?')+'档');
 const gradeCls=g=>'g'+(g||0);
 const confName=c=>c==='exact'?'位置确定':c==='inferred'?'位置推断':'位置未定';
 const confCls=c=>c==='exact'?'loc-exact':c==='inferred'?'loc-inferred':'loc-unknown';
 const locText=r=>{const l=r.location;if(!l)return '位置未定';const path=((l.path&&l.path.length)?l.path:[l.name]).join(' / ');return (l.spot?l.spot+' · ':'')+path};
 const locHtml=r=>{const l=r.location;if(!l)return '<span class="evloc">位置未定</span>';return `<span class="evloc" data-loc="raw">${esc(locText(r))}</span>`};
 const itemName=id=>itemNames[id]||'未识别物品';
 const cmp=(a,op,b)=>{if(a===null||a===undefined)return null;switch(op){case'>=':return a>=b;case'>':return a>b;case'<=':return a<=b;case'<':return a<b;case'==':return a===b;case'!=':return a!==b;default:return null}};
  const checkCfg=st.attr_check||{};
  const checkRate=(lv,need)=>{const d=(lv||0)-need;const base=checkCfg.base!=null?checkCfg.base:70,bonus=checkCfg.bonus!=null?checkCfg.bonus:10,pen=checkCfg.penalty!=null?checkCfg.penalty:25,mn=checkCfg.min!=null?checkCfg.min:5,mx=checkCfg.max!=null?checkCfg.max:95;const r=base+d*(d>=0?bonus:pen);return Math.max(mn,Math.min(mx,r))};
  const checkCached=(a,need)=>{
   const raw=st.attr_checks||{},recs=raw.records||raw.Records||raw;
   if(!recs||typeof recs!=='object')return null;
   const vals=[];
   for(const [key,r] of Object.entries(recs)){
    if(!r||typeof r!=='object')continue;
    const ra=r.attrId!=null?r.attrId:r.attr_id,rn=r.requireLevel!=null?r.requireLevel:r.require_level;
    if(+ra!==+a||+rn!==+need)continue;
    const ok=(r.ok!=null?r.ok:(r.Ok!=null?r.Ok:r.success));
    if(ok===null||ok===undefined)continue;
    vals.push(!!ok);
   }
   return vals.length&&vals.every(v=>v===vals[0])?vals[0]:null;
  };
  const checkCondPass=k=>{
   const cached=checkCached(k.a,k.v);
   if(cached===null)return null;
   return k.neg?!cached:cached;
  };
  const condPass=c=>{
   if(!c||!c.checks||!c.checks.length)return null;
   let ok=true;
   for(const k of c.checks){
    let value=null,part=null;
    if(k.t==='attr'){value=(attrs[k.a]||{}).level||0;part=cmp(value,k.op,k.v)}
    else if(k.t==='check'){part=checkCondPass(k);if(part===null)return null}
    else if(k.t==='money'){part=cmp(money,k.op,k.v)}
    else if(k.t==='item'){if(!(k.i in condItems))return null;part=cmp(condItems[k.i],k.op,k.v)}
    else if(k.t==='quest'){
     const s=(k.q in condQuests)?condQuests[k.q]:-1;
     if(k.mode==='任务提交')part=(s===3);
     else if(k.mode==='任务持有')part=(s===1||s===2||s===6);
     else if(k.mode==='任务进行中')part=(s===1);
     else if(k.mode==='任务接取')part=(s>=0);
     else part=(s===2||s===3);
     if(k.neg)part=!part;
    }else return null;
    if(part===null)return null;ok=ok&&part;
   }
   return c.need===false?!ok:ok;
  };
  const checkText=k=>{
   if(k.t==='check'){
    const a=attrs[k.a]||{},lv=a.level||0,cached=checkCached(k.a,k.v),rate=checkRate(lv,k.v);
    const tail=cached===null?`成功率 ${rate}%`:(cached?'已检定成功':'已检定失败');
    const base=`${k.n||a.name||'未识别属性'}检定（要求 Lv${k.v}，${tail}）`;
    return k.neg?`非（${base}）`:base;
   }
   if(k.t==='quest')return k.neg?`非（${k.txt||k.n||'任务条件'}）`:(k.txt||k.n||'任务条件');
   if(k.t==='item')return `${k.n||itemName(k.i)} ${k.op} ${k.v}`;
   return k.t==='attr'?`${(attrs[k.a]||{}).name||'未识别属性'}等级 ${k.op} ${k.v}`:`灵石 ${k.op} ${k.v}`;
  };
  const condSummary=r=>{
   const seen=new Set(),list=[];
   const push=(opt,label,ok,gate)=>{const key=opt+'|'+label;if(seen.has(key))return;seen.add(key);list.push({opt,label,ok,gate})};
   for(const n of Object.values((r.tree||{}).nodes||{})){
    for(const o of n.options||[])for(const c of o.conds||[]){
     const opt=o.t||'继续';let listed=0;
     for(const k of c.checks||[]){
      let value=null,label='';
      if(k.t==='attr'){const a=attrs[k.a]||{};value=a.level||0;label=`${a.name||'未识别属性'}等级 ${k.op} ${k.v}（当前 ${value} 级）`}
      else if(k.t==='check'){push(opt,checkText(k),checkCondPass(k),false);listed++;continue}
      else if(k.t==='money'){value=money;label=`灵石 ${k.op} ${k.v}（当前 ${value}）`}
      else if(k.t==='item'){if(!(k.i in condItems))continue;value=condItems[k.i];label=`${k.n||itemName(k.i)} ${k.op} ${k.v}（当前 ${value}）`}
      else if(k.t==='quest'){push(opt,k.txt||c.text||k.n||'任务条件',condPass({checks:[k],need:c.need}),false);listed++;continue}
      else continue;
      push(opt,label,condPass({checks:[k],need:c.need}),(k.t==='attr'||k.t==='money')&&['>=','>','=='].includes(k.op));
      listed++;
     }
     if(!listed&&c.text)push(opt,c.text,condPass(c),false);
    }
   }
   return list;
  };
 const condBrief=c=>{
  const base=(c&&c.checks&&c.checks.length)?c.checks.map(checkText).join(' 且 '):((c&&c.text)||'');
  return c&&c.need===false&&base&&!base.startsWith('非（')?`非（${base}）`:base;
 };
 // 只有整条走法的条件都明确满足才打 ✓；任一失败打 ✗，含未知条件时标 ?，避免误导玩家。
 const groupPass=list=>{if(!list||!list.length)return null;let unknown=false;for(const c of list){const p=condPass(c);if(p===false)return false;if(p!==true)unknown=true}return unknown?null:true};
 // 不同结局要满足的条件直接写在结局旁边，不用再展开“完整对话分支”里找。
 const endReqHtml=e=>{
  const rows=[];
  (e.reqs||[]).forEach(list=>{
   const text=(list||[]).map(condBrief).filter(Boolean).join(' 且 ');
   if(text&&!rows.some(x=>x.text===text))rows.push({text:text,ok:groupPass(list)});
  });
  if(!rows.length)return '';
  return `<div class="ereq"><b>获取条件</b>`+rows.slice(0,3).map(x=>
   `<span class="cchip ${x.ok===true?'ok':x.ok===false?'bad':'unk'}">${x.ok===true?'✓':x.ok===false?'✗':'?'} ${esc(x.text)}</span>`).join('<span class="muted small">或</span>')+
   (rows.length>3?`<span class="cchip unk">等 ${rows.length} 条走法</span>`:'')+`</div>`;
 };
 const rewardChip=(x,got)=>`<span class="efchip ${qClass(x.quality,'fq')}${got?' got':''}" title="${esc((x.desc||'')+' · 掉率 '+x.chance+'%')}">${esc(x.name)} ×${x.min===x.max?x.min:x.min+'-'+x.max}${x.chance>=100?'':'<i>'+x.chance+'%</i>'}<span class="q">${qName(x.quality||0)}</span></span>`;
 const chanceOf=x=>{const n=Number(x&&x.chance);return isFinite(n)?n:0};
 // “随机其一”掉落池：同一掉落池里多项 chance 均 <100 且合计 ≈100（允许浮点误差）。
 const isDropPool=rs=>rs&&rs.length>1&&rs.every(x=>chanceOf(x)<100)&&Math.abs(rs.reduce((a,x)=>a+chanceOf(x),0)-100)<=0.5;
 const commonSuffix=names=>{if(!names.length)return '';let s=names[0];for(const n of names.slice(1)){let i=0;const m=Math.min(s.length,n.length);while(i<m&&s[s.length-1-i]===n[n.length-1-i])i++;s=s.slice(s.length-i);if(!s)break}return s};
 const poolChip=(rs,got)=>{
  const names=rs.map(x=>x.name||'未识别物品');
  const suffix=commonSuffix(names);
  const pool=(suffix&&suffix.length>=2)?('随机'+suffix):'随机其一';
  const shorts=(suffix&&suffix.length>=2)?names.map(n=>n.endsWith(suffix)?n.slice(0,n.length-suffix.length):n):names;
  const labels=shorts.every(s=>s.length>0)?shorts:names;
  const chances=rs.map(chanceOf);
  const uniform=chances.every(c=>c===chances[0]);
  const mins=rs.map(x=>Number(x.min)),maxs=rs.map(x=>Number(x.max));
  let count='';
  if(mins.every(v=>v===mins[0])&&maxs.every(v=>v===maxs[0]))count=mins[0]===maxs[0]?` ×${mins[0]}`:` ×${mins[0]}-${maxs[0]}`;
  const qs=rs.map(x=>x.quality||0);
  const q=qs.every(v=>v===qs[0])?qs[0]:0;
  const title=rs.map(x=>`${x.name} · 掉率 ${chanceOf(x)}%${x.desc?'：'+x.desc:''}`).join('\n');
  return `<span class="efchip ${qClass(q,'fq')}${got?' got':''}" title="${esc(title)}">${esc(pool)}${count}（${rs.length} 选 1）：${labels.map(esc).join(' / ')}${uniform?` · 各 ${chances[0]}%`:''}<span class="q">${qs.every(v=>v===qs[0])?qName(qs[0]):'随机其一'}</span></span>`;
 };
 const rewardsHtml=(rs,got,mode)=>mode==='one'&&isDropPool(rs)?poolChip(rs,got):rs.map(x=>rewardChip(x,got)).join('');
 // 未达成结局里、品质 ≥3（紫品起）且还没拥有的奖励：先把值钱的东西亮出来。
 // 阈值见 shell 的 HI_QUALITY
 const hiRewardsOf=r=>{
  const seen={};
  const take=e=>{
   if(e.got)return;
   (e.rewards||[]).forEach(x=>{
    if(x.name==='灵石'||(x.quality||0)<HI_QUALITY||x.owned)return;
    if(!seen[x.name])seen[x.name]=x;
   });
  };
  (r.endings||[]).forEach(take);
  // 后续委托的奖励也是这条奇遇的真实产出，同样参与外层高品质物品提示。
  (r.followups||[]).forEach(take);
  return Object.values(seen).sort((a,b)=>(b.quality||0)-(a.quality||0)||a.name.localeCompare(b.name,'zh'));
 };
 const hiChips=(list,limit)=>list.slice(0,limit).map(x=>`<span class="ev-hi-chip ${qClass(x.quality,'f')}" title="${esc(x.desc||'')}">${esc(x.name)}</span>`).join('')+
  (list.length>limit?`<span class="ev-hi-more">+${list.length-limit}</span>`:'');
 const realmRows=topRows.filter(r=>Number(r.realm||0)===Number(st.current_realm||0));
 const gateRows=topRows.filter(r=>!r.achieved&&groupMembers(r).some(m=>condSummary(m).some(c=>c.gate&&c.ok===false)));
 const hiPending=(()=>{const seen={};topRows.forEach(r=>hiRewardsOf(r).forEach(x=>{seen[x.name]=x}));
  return Object.keys(seen).map(k=>seen[k]).sort((a,b)=>(b.quality||0)-(a.quality||0));})();
 // 五张统计卡压成一行小字：这页首屏要让给搜索和奇遇列表。
 const cards=
  `<div class="ev-stats">`+
  `<span><b>${stats.achieved||0}</b> / ${stats.events||0} 已达成</span>`+
  `<span>当前境界可做 <b>${realmRows.filter(r=>!r.achieved&&r.sect_ok!==false).length}</b> / ${realmRows.length}</span>`+
  `<span>门槛不足 <b>${gateRows.length}</b> 个</span>`+
  `<span>未拿高品质 <b>${hiPending.length}</b> 种${hiPending.length?`（最值 ${esc(hiPending[0].name)}）`:''}</span>`+
  `<span>奖励图鉴 <b>${catalog.length}</b> 种 · 未拥有 ${catalog.filter(x=>!x.owned).length}</span>`+
  `</div>`;
 
 function treeHtml(r,id,seen,depth){
  const t=r.tree||{},n=(t.nodes||{})[id];
  if(!n)return '';
  if(seen.has(id))return '<div class="tloop">↩ 回到上文</div>';
  if(depth>8)return '<div class="tloop">…分支过深，已省略</div>';
  seen.add(id);
  const picked=new Set((r.choices||[]).map(c=>c.text));
  const narration=n.text||'';
  let html=`<div class="tnode">${narration?`<div class="ttext" data-loc="raw" title="${esc(narration)}">${esc(narration.length>90?narration.slice(0,90)+'…':narration)}</div>`:''}`;
  (n.options||[]).forEach(o=>{
   const seenText=new Set(),chips=[];
   (o.conds||[]).forEach(c=>{
    const full=c.text||condBrief(c)||'条件';if(seenText.has(full))return;seenText.add(full);
    const p=condPass(c);
    const brief=condBrief(c)||full;
    const short=brief.length>40?brief.slice(0,40)+'…':brief;
    chips.push(`<span class="cchip ${p===true?'ok':p===false?'bad':'unk'}" title="${esc(full)}">${p===true?'✓':p===false?'✗':'?'} ${esc(short)}</span>`);
   });
   const shown=chips.slice(0,4),more=chips.length-shown.length;
   html+=`<div class="topt${picked.has(o.t)?' picked':''}"><span class="tarrow">↳</span>${o.t?`<b data-loc="raw">${esc(o.t)}</b>`:'<span class="muted">继续</span>'}`+
    shown.join('')+(more?`<span class="cchip unk">+${more} 条条件</span>`:'')+(o.hide_on_fail?'<span class="effchip note" title="该选项条件不满足时不会显示在游戏选项列表里">不满足时隐藏</span>':'')+(o.multi?'<span class="effchip">结果随机</span>':'')+(o.note?`<span class="effchip note" title="这个选项始终可选；条件只决定走哪段结果">${esc(o.note)}</span>`:'')+(o.eff||[]).map(e=>`<span class="effchip">${esc(e)}</span>`).join('')+`</div>`;
   if(o.to&&o.to.startsWith('e:')){
    const eid=+o.to.slice(2),e=(r.endings||[]).find(x=>x.id===eid);
    html+=`<div class="tend"><span>结局：</span>${e?`<b data-loc="raw">${esc(e.title)}</b><span class="egrade ${gradeCls(e.grade)}">${esc(e.grade_name||gradeName(e.grade))}</span>${rewardsHtml(e.rewards,e.got,e.reward_mode)}`:'<span>未记录结局</span>'}</div>`;
   }else if(o.to){
    html+=`<div class="tbranch">${treeHtml(r,o.to,seen,depth+1)}</div>`;
   }
   (o.after||[]).forEach(tid=>{
    const eid=+tid.slice(2),e=(r.endings||[]).find(x=>x.id===eid);
    html+=`<div class="tend"><span>结算结局：</span>${e?`<b data-loc="raw">${esc(e.title)}</b>${rewardsHtml(e.rewards,e.got,e.reward_mode)}`:'<span>未记录结局</span>'}</div>`;
   });
   // 同文案选项合并后，条件分支仍完整展开，不能丢分支。
   (o.alts||[]).forEach(a=>{
    const lab=(a.conds||[]).map(condBrief).filter(Boolean).join(' 且 ');
    let inner='';
    if(a.to&&a.to.startsWith('e:')){
     const eid=+a.to.slice(2),e=(r.endings||[]).find(x=>x.id===eid);
     inner=`<div class="tend"><span>结局：</span>${e?`<b data-loc="raw">${esc(e.title)}</b>${rewardsHtml(e.rewards,e.got,e.reward_mode)}`:'<span>未记录结局</span>'}</div>`;
    }else if(a.to){inner=treeHtml(r,a.to,seen,depth+1)}
    (a.after||[]).forEach(tid=>{
     const eid=+tid.slice(2),e=(r.endings||[]).find(x=>x.id===eid);
     inner+=`<div class="tend"><span>结算结局：</span>${e?`<b data-loc="raw">${esc(e.title)}</b>${rewardsHtml(e.rewards,e.got,e.reward_mode)}`:'<span>未记录结局</span>'}</div>`;
    });
    if(inner)html+=`<div class="tbranch alt"><div class="talt-h"><span>分支条件：</span><span>${esc(lab||'另一走法')}</span></div>${inner}</div>`;
   });
  });
  seen.delete(id);
  return html+'</div>';
 }
 function eventCard(r,nested){
  const endings=r.endings||[];
  const got=endings.filter(e=>e.got).length;
  const conds=condSummary(r);
  const branches=nested?[]:(childrenOf[r.id]||[]);
  const os=r.open_status;
  const prereqs=r.prereqs||[];
  const prereqGap=prereqs.some(p=>p.type==='quest'&&!p.or_branch&&!p.ok);
  const prereqHtml=prereqs.length?`<div class="evline evprereq"><b>前置</b><div class="evprereqs">`+
   prereqs.map(p=>{
    if(p.type==='flag')return `<div class="evprereq-item"><div class="evprereq-head"><span class="cchip unk">?</span><b data-loc="raw">${esc(p.name)}</b><span class="muted small">剧情标记（非任务）</span></div><div class="evprereq-obtain">${esc(p.note||'需在对应场景完成前置剧情')}</div></div>`;
    const hidden=p.hidden?'<span class="cchip unk">隐藏任务</span>':'';
    const obtain=(p.obtain||[]).map(esc).join('；');
    const alt=(p.other_branch||[]).length?`<div class="evprereq-warn">当前存档走的是「${esc(p.other_branch.join('」「'))}」分支，不会获得本任务</div>`:'';
    const chipCls=p.or_branch?(p.ok?'ok':'unk'):(p.ok?'ok':'bad'),chipSym=p.or_branch?(p.ok?'✓':'○'):(p.ok?'✓':'✗');
    return `<div class="evprereq-item ${p.ok?'ok':p.or_branch?'':'bad'}"><div class="evprereq-head"><span class="cchip ${chipCls}">${chipSym}</span><b data-loc="raw">${esc(p.name)}</b>${hidden}${p.or_branch?'<span class="muted small">替代条件之一</span>':''}<span class="muted small">当前：${esc(p.state_label||'未获得')}</span></div>`+
     `<div class="evprereq-obtain">获取：${obtain||'随任务流程推进'}</div>${alt}</div>`;
   }).join('')+`</div></div>`:'';
  const triggerHint=(r.open&&r.open.trigger_note)?`<div class="evline muted small">${esc(r.open.trigger_note)}</div>`:'';
  const whyKey='why:'+r.id;
  const whyHtml=(!r.achieved&&os!=='pass'&&((r.open_blockers||[]).length||(r.open&&r.open.trigger_note)))?
   `<details class="evwhy" data-dkey="${whyKey}"${openState[whyKey]?' open':''}><summary>为什么没触发（对照当前存档）</summary><div class="evchecks">`+
   (r.open_blockers||[]).map(c=>`<div class="evcheck bad">✗ ${esc(c.text)}${c.cur!==undefined?`<span class="muted small"> · 当前：${esc(String(c.cur_label||c.cur))}</span>`:''}</div>`).join('')+
   (r.open&&r.open.trigger_note?`<div class="evcheck info">ⓘ ${esc(r.open.trigger_note)}</div>`:'')+
   (r.one_off?`<div class="evcheck info">ⓘ 一次性奇遇：触发并完成后不再出现</div>`:'')+
   `</div></details>`:'';
  const openBadge=os==='pass'?'<span class="badge ok">已开启</span>':
   os==='unknown'?'<span class="badge">待确认</span>':'<span class="badge off">未开启</span>';
  const badges=openBadge+(prereqGap&&!r.achieved?'<span class="badge off">前置未满足</span>':'')+`<span class="badge ${r.achieved?'ok':'off'}">${r.achieved?(r.memory_only?'回忆已收录':(r.achieved_via_branch?'分支达成':'已达成')):'未达成'}</span>`+
   `<span class="badge">${r.memory_only?'结局未记录':'结局 '+got+'/'+endings.length}</span>`+
   `<span class="badge">${r.one_off?'一次性':'可重复'}</span>`+
   (r.repeat?`<span class="badge">${esc(r.repeat.label)}</span>`:'')+
   (r.memory_got&&!r.memory_only?'<span class="badge">回忆已收录</span>':'')+
   (r.history_only?'<span class="badge">历史达成</span>':'')+
   (branches.length?`<span class="badge">含 ${branches.length} 条分支</span>`:'')+
   (nested&&r.branch_selected?'<span class="badge ok">已选此分支</span>':'')+
   (nested&&r.branch_closed?'<span class="badge off">未选分支</span>':'')+
   (!nested&&r.parent&&byId[r.parent]?`<span class="badge">隶属 ${esc(byId[r.parent].name)}</span>`:'')+
   (r.sect&&r.sect_ok===false?`<span class="badge off">需入${esc(r.sect_name)}</span>`:'')+
   `<span class="badge ${confCls((r.location||{}).conf)}">${confName((r.location||{}).conf)}</span>`;
  const condHtml=conds.length?(()=>{
   const groups={};conds.forEach(c=>{(groups[c.opt]=groups[c.opt]||[]).push(c)});
   return `<div class="evline"><b>选项条件</b><div class="condopts">`+Object.keys(groups).map(opt=>
    `<div class="condopt"><span class="condname">${esc(opt)}</span>`+
    groups[opt].map(c=>`<span class="cchip ${c.ok===false?'bad':c.ok===true?'ok':'unk'}">${c.ok===false?'✗':c.ok===true?'✓':'?'} ${esc(c.label)}</span>`).join('')+
    `</div>`).join('')+`</div></div>`;
  })():'';
  const grants=(r.grants||[]).length?`<div class="evline"><b>实际所得</b>${r.grants.map(g=>`${rawSpan(itemName(g.item))}<span> ×${g.count}${g.delivered?'':'（未交付）'}</span>`).join('<span> · </span>')}</div>`:'';
  const picked=(r.choices||[]).length?`<div class="evline"><b>选择记录</b>${r.choices.map(c=>esc(c.text)+(c.count>1?`<span class="muted">（累计选 ${c.count} 次）</span>`:'')).join(' · ')}</div>`+
   `<div class="muted small">括号里是存档累计点击次数，不是奖励倍数。</div>`:'';
  const unknown=r.unknown_ending?`<div class="evline"><b>结局</b>未记录结局（配置未收录）</div>`:'';
  const repeatHint=r.repeat?`<div class="evline muted">${esc(r.repeat.label)}：自身血 ${r.repeat.own} 次 / 野兽 ${r.repeat.beast} 次${r.repeat.ending_title?`，最近结算「${esc(r.repeat.ending_title)}」`:''}。存档只保留累计次数与最近一次结算，逐次选择没有记录。</div>`:'';
  const memoryHint=r.memory_only?'<div class="evline muted">回忆里已收录这条奇遇，但存档没有留下结局结算记录（可重复奇遇的结算会被重置）。</div>':'';
  const closedHint=r.branch_closed?'<div class="evline muted">母奇遇已因其它分支达成，此分支不再计入未完成。</div>':'';
  const noChoice=r.narration_only
    ? '<div class="evline muted">纯旁白事件：配置里没有选项，进入后直接结算。</div>'
    : ((!(r.choices||[]).length && !r.tree)
      ? '<div class="evline muted">这条奇遇没有可选分支，剧情自动推进。</div>' : '');
  const followupHtml=(r.followups||[]).length?`<div class="evfollow"><div class="evbranch-head">后续委托 · 不计入主线结局</div>`+
   r.followups.map(f=>`<div class="evline"><b data-loc="raw">${esc(f.name)}</b>`+
    `<span class="badge ${f.got?'ok':f.state_label==='可领取'?'warn':f.state_label==='未接取'?'off':''}">${esc(f.state_label||'')}</span>`+
    ((f.trigger_path||[]).length?`<div class="muted small"><span>触发：</span>${f.trigger_path.map(step=>rawSpan(step)).join(' → ')}</div>`:'')+
    `<div class="muted small">${f.wait_days?`等待 ${f.wait_days} 个游戏日 · `:''}回 ${esc((f.location||[]).join(' · '))} 领取</div>`+
    `<div class="small"><span>后续结局「</span>${rawSpan(f.title)}<span>」</span>${(f.detail||[]).length?f.detail.map(x=>rawSpan(x)).join(' · '):''}</div>`+
    ((f.rewards||[]).length?`<div class="efchips">${rewardsHtml(f.rewards,f.got,'all')}</div>`:'')+
    `</div>`).join('')+`</div>`:'';
  const body=endings.map((e,i)=>{
   const ekey='end:'+r.id+':'+(e.id!==undefined?e.id:i),eopen=ekey in openState?openState[ekey]:i===0;
   return `<details class="eend${e.got?' got':''}" data-dkey="${ekey}"${eopen?' open':''}><summary class="eend-head">`+
   `<span class="egrade ${gradeCls(e.grade)}">${esc(e.grade_name||gradeName(e.grade))}</span>`+
   `<span class="eend-title" data-loc="raw">${esc(e.title)}</span>`+
   (e.got?'<span class="badge ok">已达成</span>':'')+
   (e.history_got&&!e.got?'<span class="badge">历史达成</span>':'')+
   (e.reward_ok===false?'<span class="badge warn">奖励未收录</span>':'')+
   `</summary><div class="eend-body">${endReqHtml(e)}${e.rewards.length?`<div class="erewards"><b>${e.reward_mode==='one'?'随机获得其一':'结局奖励 · 全部获得'}</b>${e.reward_mode==='one'?'<span class="muted small">按权重随机获得其中一项</span>':''}<div class="efchips">${rewardsHtml(e.rewards,e.got,e.reward_mode)}</div></div>`:'<div class="muted small">无奖励记录</div>'}`+
   `${(e.path||[]).length?`<div class="epath"><b>达成路径</b><div class="psteps">${e.path.map((step,i)=>`<span class="pstep"><i>${i+1}</i>${esc(step)}</span>`).join('<span class="parrow">›</span>')}</div></div>`:''}`+
   `${e.summary?`<div class="eend-sum" data-loc="raw">${esc(e.summary)}</div>`:''}`+
   `${(e.detail||[]).length?`<div class="eend-detail">${e.detail.map(x=>rawSpan(x)).join('<span> · </span>')}</div>`:''}</div></details>`;
  }).join('');
  const treeKey='tree:'+r.id;
  const tree=r.tree?`<details class="etree" data-dkey="${treeKey}"${openState[treeKey]?' open':''}><summary>完整对话分支（可选） <span class="muted">静态可确认 ${r.tree_endings||0}/${endings.length} 条结局</span></summary>`+
   `<div class="treewrap">${treeHtml(r,r.tree.root,new Set(),0)}</div>`+
   `<div class="muted small">分支只作补充；优先看上方每条结局的奖励和「达成路径」。✓/✗ 表示当前角色是否满足条件，未标结局的分支由游戏结算判定。</div></details>`:'';
  const branchHtml=branches.length?`<div class="evbranches"><div class="evbranch-head">分支路线 ${branches.length} 条 · 任一分支达成即视为整条奇遇完成，其余分支不再计入未完成</div>`+
   branches.map(k=>eventCard(k,true)).join('')+`</div>`:'';
  const hi=hiRewardsOf(r);
  const hiHtml=hi.length?`<span class="ev-hi" title="未拥有的高品质奖励（品质 ≥3）">${hiChips(hi,3)}</span>`:'';
  const cardKey='e:'+r.id,cardOpen=openState[cardKey]||state.focus===r.id;
  return `<details class="ev${nested?' evbranch':''}${r.branch_selected?' branch-done':''}${r.branch_closed?' branch-closed':''}" data-event="${r.id}" data-dkey="${cardKey}"${cardOpen?' open':''}><summary><span class="evname" data-loc="raw">${esc(r.name)}</span>${hiHtml}${badges}${locHtml(r)}</summary>`+
   `<div class="evbody">${r.desc?`<div class="evdesc" data-loc="raw">${esc(r.desc)}</div>`:''}${(r.open&&r.open.text)?`<div class="evline"><b>开启条件</b><span>${esc(r.open.text)}</span></div>`:''}${triggerHint}${prereqHtml}${whyHtml}${repeatHint}${memoryHint}${closedHint}${condHtml}${grants}${picked}${unknown}${noChoice}<div>${body}</div>${followupHtml}${tree}${branchHtml}</div></details>`;
 }
 function itemCard(x){
  const sources=(x.sources||[]).slice().sort((a,b)=>(b.got?1:0)-(a.got?1:0)||(b.expected||0)-(a.expected||0));
  const srcIds=[...new Set(sources.map(s=>s.event))];
  const endedIds=srcIds.filter(id=>{const r=byId[id];return r&&(r.achieved||r.branch_closed)});
  const srcBadge=srcIds.length?`<span class="badge ${endedIds.length===srcIds.length?'ok':''}" title="已结算的结局或母奇遇已完成的未选分支都算已结束">来源奇遇 ${endedIds.length}/${srcIds.length} 已完成</span>`:'';
  const rowsHtml=sources.map(s=>{
   const ev=byId[s.event];
   const evDone=!!(ev&&ev.achieved),evClosed=!!(ev&&ev.branch_closed);
   const status=s.got?' <span class="badge ok">已获得此结局</span>':
    evDone?' <span class="badge ok">奇遇已完成</span>':
    evClosed?' <span class="badge off" title="母奇遇已由其它分支达成，此分支未选，该奖励已无法再通过这条分支获取">母奇遇已完成·未选此分支</span>':'';
   return `<div class="evline"><b data-loc="raw">${esc(s.event_name)}</b><span data-loc="raw">${esc(s.ending_title)}</span>`+
    ` <span class="muted">${s.chance>=100?'必得':s.chance+'%'} · 期望 ${s.expected}</span>`+
    status+` <button class="jumpbtn" data-jump="${s.event}">查看奇遇</button></div>`;
  }).join('');
  const useHint=t=>({'炼丹药材':'可作炼丹配方材料','炼丹成品':'成品丹药，可用于服用、任务或 NPC 求购','炼器材料':'可作炼器材料','NPC 求购':'NPC 会收购，或任务需要它'}[t]||t);
  const reasons=(x.reasons||[]).map(t=>`<span class="reason" title="评分理由">${esc(t)}</span>`).join('');
  const uses=(x.use||[]).length?`<div class="reasons">${x.use.map(t=>`<span class="reason use" title="${esc(useHint(t))}">${esc(t)}</span>`).join('')}</div>`:'';
  const ikey='item:'+x.item;
  return `<details class="ev" data-dkey="${ikey}"${openState[ikey]?' open':''}><summary><span class="evname ${qClass(x.quality,'fq')}" data-loc="raw">${esc(x.name)}</span>`+
   `<span class="badge"><span>${esc(qName(x.quality||0))} · </span><span data-loc="raw">${esc(x.type||'物品')}</span></span>`+
   `<span class="badge ${x.owned?'ok':'off'}">${x.owned?'已拥有 '+x.owned:'未拥有'}</span>`+
   `<span class="badge score">参考价值 ${x.score||0}</span>`+
   srcBadge+
   `<span class="evloc">${sources.length} 个结局产出</span></summary>`+
   `<div class="evbody">${x.desc?`<div class="itemdesc"><b>物品描述：</b><span data-loc="raw">${esc(x.desc)}</span></div>`:''}`+
   `${reasons?`<div class="reasons">${reasons}</div>`:''}${uses}${rowsHtml}</div></details>`;
 }
 function rowHay(r){
  return [r.id,r.name,r.desc,locText(r),(r.choices||[]).map(c=>c.text).join(' '),
   (r.grants||[]).map(g=>itemName(g.item)).join(' '),
   r.endings.map(e=>[e.title,e.summary,(e.path||[]).join(' ')].join(' ')).join(' '),
   r.endings.map(e=>e.rewards.map(x=>x.name).join(' ')).join(' ')].join(' ');
 }
 function matchedRows(){
  const q=state.q.trim();
  return topRows.filter(r=>{
   const members=groupMembers(r);
   if(state.status==='done'&&!r.achieved)return false;
   if(state.status==='todo'&&r.achieved)return false;
   if(state.open&&!members.some(m=>m.open_status===state.open))return false;
   if(state.realm==='__current__'){if(Number(r.realm||0)!==Number(st.current_realm||0))return false}
   else if(state.realm!==''&&String(r.realm||0)!==state.realm)return false;
   if(state.missing&&!members.some(m=>m.endings.some(e=>e.rewards.some(x=>!x.owned))))return false;
   if(state.condOnly&&!members.some(m=>condSummary(m).some(c=>c.gate&&c.ok===false)))return false;
   if(!q)return true;
   return members.some(m=>rowHay(m).includes(q));
  });
 }
 function matchedItems(){
  const q=state.q.trim();
  const list=catalog.filter(x=>{
   if(state.missing&&x.owned)return false;
   if(state.itemQuality!==''&&String(x.quality||0)!==state.itemQuality)return false;
   if(state.itemType&&(x.type||'未分类')!==state.itemType)return false;
   if(state.itemUse&&!(x.use||[]).length)return false;
   if(!q)return true;
   return x.name.includes(q)||(x.desc||'').includes(q)||(x.use||[]).some(u=>u.includes(q))||
    (x.sources||[]).some(s=>s.event_name.includes(q)||s.ending_title.includes(q));
  });
  if(state.itemSort==='quality')list.sort((a,b)=>(b.quality||0)-(a.quality||0)||(b.score||0)-(a.score||0));
  else if(state.itemSort==='name')list.sort((a,b)=>a.name.localeCompare(b.name,'zh'));
  else list.sort((a,b)=>(b.score||0)-(a.score||0));
  return list;
 }
 const qualityList=[...new Set(catalog.map(x=>x.quality||0))].sort((a,b)=>a-b);
 const typeList=[...new Set(catalog.map(x=>x.type||'未分类'))].sort((a,b)=>a.localeCompare(b,'zh'));
 function renderItemChips(){
  $('evitemq').innerHTML='<span class="chip-label">品质</span><button class="chip'+(state.itemQuality===''?' on':'')+'" data-itemq="">全部</button>'+
   qualityList.map(q=>`<button class="chip${String(state.itemQuality)===String(q)?' on':''}" data-itemq="${q}">${esc(qName(q))}</button>`).join('');
  const sel=$('evitemtype');
  if(sel)sel.innerHTML='<option value="">全部类别</option>'+typeList.map(t=>`<option value="${esc(t)}"${state.itemType===t?' selected':''}>${esc(t)}</option>`).join('');
  document.querySelectorAll('#evitemuse [data-isort]').forEach(b=>b.classList.toggle('on',b.dataset.isort===state.itemSort));
  $('evuseonly').classList.toggle('on',!!state.itemUse);
  $('evunowned').classList.toggle('on',!!state.missing);
 }
 function refreshChips(){
  document.querySelectorAll('#evmode .chip').forEach(b=>b.classList.toggle('on',b.dataset.mode===state.mode));
  document.querySelectorAll('#evstatus .chip').forEach(b=>b.classList.toggle('on',b.dataset.status===state.status));
  document.querySelectorAll('#evopen .chip').forEach(b=>b.classList.toggle('on',b.dataset.open===state.open));
  document.querySelectorAll('#evrealm .chip').forEach(b=>b.classList.toggle('on',b.dataset.realm===state.realm));
  $('evmiss').classList.toggle('on',!!state.missing);
  $('evcond').classList.toggle('on',!!state.condOnly);
  const itemMode=state.mode==='item';
  $('evstatus').style.display=itemMode?'none':'';
  $('evrealm').style.display=itemMode?'none':'';
  $('evcond').style.display=itemMode?'none':'';
  $('evmiss').style.display=itemMode?'none':'';
  $('evitemq').style.display=itemMode?'':'none';
  $('evitemuse').style.display=itemMode?'':'none';
  renderItemChips();
 }
 function captureOpen(){
  document.querySelectorAll('#evlist details[data-dkey]').forEach(d=>{openState[d.dataset.dkey]=d.open});
 }
 function renderAll(){
  captureOpen();
  refreshChips();
  $('evq').value=state.q;
  if(state.mode==='item'){
   const list=matchedItems();
   const sortName={'score':'参考价值','quality':'品质','name':'名称'}[state.itemSort]||'参考价值';
   $('evcount').textContent=`筛选结果：${list.length} / ${catalog.length} 种奖励物品 · 按${sortName}排序 · 未拥有 ${catalog.filter(x=>!x.owned).length} 种 · “NPC 求购”＝NPC 会收购或任务需要`;
   $('evlist').innerHTML=list.map(itemCard).join('')||'<div class="empty">没有符合条件的奖励物品，试试放宽品质或用途筛选。</div>';
   return;
  }
  const list=matchedRows();
  const openRank=r=>r.open_status==='pass'?(r.achieved?2:0):(r.open_status==='unknown'?3:(r.achieved?2:4));
  list.sort((a,b)=>openRank(a)-openRank(b)||(a.id-b.id));
  const folded=rows.length-topRows.length;
  $('evcount').textContent=`筛选结果：${list.length} / ${topRows.length} 个奇遇`+(folded?` · ${folded} 条分支已归到母奇遇下`:'')+
   (metaStats.hidden_settlements?` · 另有 ${metaStats.hidden_settlements} 条隐藏结算记录（付款/领取记账）未展示`:'');
  const groups={};list.forEach(r=>{const key=r.realm_name||'未知境界';(groups[key]=groups[key]||[]).push(r)});
  const empty=state.condOnly?'<div class="empty">当前没有“属性门槛不足”的奇遇；点「挑奖励」可以查看全部奖励与路线。</div>':'<div class="empty">没有符合条件的奇遇</div>';
  $('evlist').innerHTML=Object.keys(groups).map(key=>
   `<div class="evgroup">${esc(key)}<span>${groups[key].length} 个</span></div>`+groups[key].map(r=>eventCard(r)).join('')
  ).join('')||empty;
  if(state.focus){
   const card=document.querySelector(`#evlist [data-event="${state.focus}"]`);
   state.focus=0;
   if(card){for(let p=card.parentElement;p;p=p.parentElement){if(p.tagName==='DETAILS')p.open=true}
    card.classList.add('flash');card.scrollIntoView({block:'center',behavior:'smooth'});setTimeout(()=>card.classList.remove('flash'),1700)}
  }
 }
 const realmNames=[...new Set(topRows.map(r=>r.realm_name||'未知境界'))];
 const realmList=[...new Set(topRows.map(r=>String(r.realm||0)))];
 host.innerHTML=sourceHtml(m)+cards+
  `<div class="search-panel"><div class="search-fields" style="grid-template-columns:1fr"><label class="search-field"><span>找奇遇 / 结局 / 奖励物品</span><input id="evq" placeholder="输入奇遇名、结局名或奖励物品名称"></label></div></div>`+
  `<div class="ev-line"><div class="chips event-chips" id="evmode"><span class="chip-label">视角</span><button class="chip" data-mode="event">按奇遇</button><button class="chip" data-mode="item">按物品反查</button></div>`+
  `<div class="chips event-chips" id="evstatus"><span class="chip-label">达成</span><button class="chip" data-status="">全部</button><button class="chip" data-status="todo">未达成</button><button class="chip" data-status="done">已达成</button></div></div>`+
  `<details class="advanced-filters ev-adv" id="evadv"><summary>更多筛选 <span id="evadvcount" class="filter-count"></span></summary>`+
  `<div class="chips event-chips" id="evopen"><span class="chip-label">开启</span>`+
   [['','全部',topRows.length],['pass','已开启',topRows.filter(r=>groupMembers(r).some(m=>m.open_status==='pass')).length],
    ['fail','未开启',topRows.filter(r=>groupMembers(r).some(m=>m.open_status==='fail')).length],
    ['unknown','待确认',topRows.filter(r=>groupMembers(r).some(m=>m.open_status==='unknown')).length]]
    .map(([v,label,n])=>`<button class="chip" data-open="${v}">${label}<i>${n}</i></button>`).join('')+`</div>`+
  `<div class="chips event-chips" id="evrealm"><span class="chip-label">境界</span><button class="chip" data-realm="">全部</button>`+
   (st.current_realm?`<button class="chip" data-realm="__current__">当前境界${st.current_realm_name?' · '+esc(st.current_realm_name):''}</button>`:'')+
   realmList.map((value,i)=>`<button class="chip" data-realm="${esc(value)}">${esc(realmNames[i]||('境界 '+value))}</button>`).join('')+`</div>`+
  `<div class="chips event-chips"><button class="chip" id="evcond">只看属性门槛不足</button><button class="chip" id="evmiss">只看有未拥有奖励</button></div>`+
   `<div class="chips event-chips" id="evgoals"><span class="chip-label">我想…</span>`+
   `<button class="chip" data-goal="check">出发前检查</button>`+
   `<button class="chip" data-goal="reward">挑奖励</button>`+
   `<button class="chip" data-goal="item">奖励图鉴</button>`+
   `<button class="chip" data-goal="collect">看收集</button><button class="chip" id="evreset">重置筛选</button></div>`+
  `</details>`+
  `<div class="chips event-chips" id="evitemq" style="display:none"></div>`+
  `<div class="chips event-chips" id="evitemuse" style="display:none"><button class="chip" id="evuseonly">只看有用途</button><button class="chip" id="evunowned">只看未拥有</button><select id="evitemtype" class="itemselect"></select><span class="chip-label">排序</span><button class="chip" data-isort="score">参考价值</button><button class="chip" data-isort="quality">品质</button><button class="chip" data-isort="name">名称</button></div>`+
  `<div id="evcount" class="result-info"></div><div id="evlist"></div>`+
  `<details class="evnotes"><summary>规则说明 · 境界限制与分支归并</summary><div class="ev-legends"><div class="legend"><span>物品品质：</span>${QUALITY_NAMES.map((n,i)=>`<span><i style="background:var(--q${i})"></i>${n}</span>`).join('')}<span>越靠右越稀有</span></div><div class="legend"><span>结局品级：</span><span><i style="background:#8ee6b3"></i>上品</span><span><i style="background:#b9d9ff"></i>中品</span><span><i style="background:#e88b82"></i>下品</span><span>只代表结局平均奖励高低，具体看掉落</span></div></div><div class="notice"><b>境界提示：</b>奇遇绑定所在地点，配置里没有“境界高就关闭低阶奇遇”的硬限制；突破后低境界奇遇仍需回到对应地点才会遇到。当前境界的奇遇建议先清。</div><div class="notice"><b>分支归并：</b>同一母奇遇下的子奇遇折叠在母奇遇里；任一分支被选择或达成，整条奇遇即视为完成，其余未选分支不再计入未达成。无法确定父子关系的奇遇仍单独展示。</div></details>`+
  `<div class="tip">选择记录里的“累计选 N 次”是存档里的点击次数，不是奖励倍数。`+
  `「NPC 求购」表示该物品可被 NPC 收购或用于 NPC 需求任务；「炼丹药材 / 炼器材料」表示可作对应配方材料。`+
  ` 当前角色属性：${Object.values(attrs).map(a=>`${esc(a.name)} Lv${a.level}（${a.exp}/${a.next||'—'}）`).join(' · ')||'未读取到探索属性'}；灵石 ${money}。`+
  ` 结局的「达成路径」来自配置里的设计备注，共 ${metaStats.endings_with_path||0}/${stats.endings||0} 条；静态能连到结局的分支共 ${metaStats.tree_endings||0} 条，其余由游戏结算判定。`+
  ` 奇遇按地点境界分组；配置里没有“角色境界高于某值就关闭奇遇”的硬条件，能否再遇到主要取决于还能不能回到该地点。`+
  ` 历史达成来自旧存档，按角色保存在本地，不写入游戏存档，也不计入当前完成数。`+
  (stats.prereq_events?` 前置解析：${stats.prereq_events} 个奇遇有前置任务${stats.prereq_unresolved?`，其中 ${stats.prereq_unresolved} 条获取方式待确认`:''}。`:'')+`</div>`;
 $('evq').value=state.q;
 $('evq').oninput=e=>{state.q=e.target.value;state.focus=0;store.set(EVENT_FILTER_KEY,state);renderAll()};
 $('evmode').onclick=e=>{const b=e.target.closest('[data-mode]');if(!b)return;state.mode=b.dataset.mode;state.focus=0;store.set(EVENT_FILTER_KEY,state);renderAll()};
 $('evstatus').onclick=e=>{const b=e.target.closest('[data-status]');if(!b)return;state.status=b.dataset.status;state.focus=0;store.set(EVENT_FILTER_KEY,state);renderAll()};
$('evopen').onclick=e=>{const b=e.target.closest('[data-open]');if(!b)return;state.open=b.dataset.open;state.focus=0;store.set(EVENT_FILTER_KEY,state);renderAll()};
 $('evrealm').onclick=e=>{const b=e.target.closest('[data-realm]');if(!b)return;state.realm=b.dataset.realm;state.focus=0;store.set(EVENT_FILTER_KEY,state);renderAll()};
 $('evcond').onclick=()=>{state.condOnly=!state.condOnly;state.focus=0;store.set(EVENT_FILTER_KEY,state);renderAll()};
 $('evmiss').onclick=()=>{state.missing=!state.missing;state.focus=0;store.set(EVENT_FILTER_KEY,state);renderAll()};
 $('evitemq').onclick=e=>{const b=e.target.closest('[data-itemq]');if(!b)return;state.itemQuality=b.dataset.itemq;store.set(EVENT_FILTER_KEY,state);renderAll()};
 $('evitemtype').onchange=e=>{state.itemType=e.target.value;store.set(EVENT_FILTER_KEY,state);renderAll()};
 $('evitemuse').onclick=e=>{
  const sort=e.target.closest('[data-isort]');
  if(sort){state.itemSort=sort.dataset.isort;store.set(EVENT_FILTER_KEY,state);renderAll();return}
  if(e.target.closest('#evuseonly')){state.itemUse=!state.itemUse;store.set(EVENT_FILTER_KEY,state);renderAll()}
  if(e.target.closest('#evunowned')){state.missing=!state.missing;store.set(EVENT_FILTER_KEY,state);renderAll()}
 };
 $('evlist').onclick=e=>{
  const b=e.target.closest('[data-jump]');if(!b)return;
  const r=byId[Number(b.dataset.jump)];if(!r)return;
  state.mode='event';state.q=r.name;state.status='';state.realm='';
  state.condOnly=false;state.missing=false;state.focus=r.id;
  store.set(EVENT_FILTER_KEY,state);renderAll();
 };
 $('evgoals').onclick=e=>{
  const b=e.target.closest('[data-goal]');if(!b)return;
  const goal=b.dataset.goal;state.focus=0;state.q='';state.open='';
  if(goal==='check'){state.mode='event';state.status='todo';state.condOnly=true;state.missing=false;state.realm=''}
  else if(goal==='reward'){state.mode='event';state.status='todo';state.condOnly=false;state.missing=false;if(st.current_realm)state.realm='__current__'}
  else if(goal==='item'){state.mode='item';state.missing=false;state.condOnly=false;state.itemQuality='';state.itemType='';state.itemUse=false;state.itemSort='score'}
  else{state.mode='event';state.status='done';state.condOnly=false;state.missing=false;state.realm=''}
  store.set(EVENT_FILTER_KEY,state);renderAll();
 };
 $('evreset').onclick=()=>{
  state={q:'',status:'',open:'',realm:'',mode:'event',missing:false,condOnly:false,itemQuality:'',itemType:'',itemUse:false,itemSort:'score',focus:0};
  store.set(EVENT_FILTER_KEY,state);renderAll();
 };
 // 境界修为材料页的「奇遇页」按钮：按奇遇名定位，必要时用子分支名找回母奇遇。
 window.PROGRESS_GOTO_event=function(needle){
  const want=String(needle||'').trim();if(!want)return false;
  const pick=topRows.find(r=>r.name===want)||rows.find(r=>r.name===want)||
   topRows.find(r=>r.name.includes(want))||rows.find(r=>r.name.includes(want));
  if(!pick)return false;
  state.mode='event';state.q=want;state.status='';state.realm='';
  state.missing=false;state.condOnly=false;state.focus=pick.id;
  store.set(EVENT_FILTER_KEY,state);renderAll();
  return true;
 };
 renderAll();
}
window.PROGRESS_VIEWS=window.PROGRESS_VIEWS||{};
window.PROGRESS_VIEWS['event']=initEvent;
})();
