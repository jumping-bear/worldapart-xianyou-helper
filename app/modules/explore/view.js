/* 探索：五项探索属性的本月入口、切磋次数与委托目标。 */
(function(){
const L=(zh,en)=>window.XY_LANG==='en'?en:zh;
const rawSpan=s=>s?`<span data-loc="raw">${esc(s)}</span>`:'';
const FALLBACKS={
  '未识别属性':['未识别属性','Unidentified stat'],
  '未识别 NPC':['未识别 NPC','Unidentified NPC'],
  '未识别物品':['未识别物品','Unidentified item'],
  '未识别委托':['未识别委托','Unidentified commission'],
  '未知地点':['未知地点','Unknown place'],
  '未识别地点':['未识别地点','Unidentified place'],
};
function cfgText(s){
  const key=s||'未识别地点';
  if(s&&!FALLBACKS[s])return s;
  const f=FALLBACKS[key]||FALLBACKS['未识别地点'];
  return L(f[0],f[1]);
}
function cfgRawAttr(s){return s&&!FALLBACKS[s]?' data-loc="raw"':'';}
function cfgHtml(s){return `<span${cfgRawAttr(s)}>${esc(cfgText(s))}</span>`;}
function kindText(k){return k==='城镇'?L('城镇','Town'):k==='宗门'?L('宗门','Sect'):k==='委托'?L('委托','Commission'):(k||'');}
function statusText(s){
  if(s==='精力不足')return L('精力不足','Low stamina');
  if(s==='亲密度不足')return L('亲密度不足','Affinity too low');
  if(s==='可做')return L('可做','Available');
  return s;
}
function bonusHtml(bonus){
  return String(bonus||'').split(' · ').filter(Boolean).map(part=>{
    const m=part.match(/^(.*?)(\s+[\d]+(?:[–-][\d]+)?)$/);
    return m?rawSpan(m[1])+`<span>${esc(m[2])}</span>`:rawSpan(part);
  }).join(' · ');
}

const UI_KEY='worldapart.explore.ui.v3';
const DEFAULTS={view:'attr',attr:0,q:'',type:'',range:'',stamina:0,commission:0};
let ui=Object.assign({},DEFAULTS,store.get(UI_KEY,{}));
if(ui.view!=='place'&&ui.view!=='task')ui.view='attr';
let ATTR_NAMES={};

function save(){store.set(UI_KEY,ui)}
function n(v){const x=Number(v);return Number.isFinite(x)?x:0}
function fmt(v){return n(v).toLocaleString('zh-CN')}
function attrName(id){return ATTR_NAMES[n(id)]||'未识别属性'}
function attrHtml(id){return cfgHtml(attrName(id))}
function typesOf(list){
  const counts={};
  list.forEach(e=>{counts[e.button]=(counts[e.button]||0)+1});
  return Object.keys(counts).sort((a,b)=>counts[b]-counts[a]||String(a).localeCompare(String(b),'zh-CN'));
}

function commissionHtml(e){
  return (e.commission||[]).map(c=>{
    const cls=(c.matched?' match':' other')+(c.accepted?' accepted':'');
    const title=L(`${c.name}（${kindText(c.kind)}·${c.action}）｜接取：${c.board_place}（${c.board_npc}）`,
      `${c.name} (${kindText(c.kind)} · ${c.action}) | Accept: ${c.board_place} (${c.board_npc})`);
    // data-loc="raw" 同时保护含配置名的 title 属性；可见 UI 文案已用 L 翻成纯英文。
    return `<span class="ex-comm${cls}" data-loc="raw" title="${esc(title)}">${c.accepted?esc(L('进行中 · ','In progress · ')):''}${esc(c.action)}<span>${esc(L('委托',c.action?' commission':'Commission'))}</span></span>`;
  }).join('');
}

function rowHtml(e,recommended){
  const tags=[];
  if(e.status!=='可做')tags.push(`<span class="ex-tag ${e.status==='精力不足'?'warn':'off'}"${e.status==='亲密度不足'&&n(e.unlock_intimacy)?` title="${esc(L(`需亲密度达到 ${n(e.unlock_intimacy)}`,`Requires affinity ${n(e.unlock_intimacy)}`))}"`:''}>${esc(statusText(e.status))}</span>`);
  const exp=e.exp_max?`<b>${fmt(e.exp_min)}–${fmt(e.exp_max)}</b> ${attrHtml(e.attr)}`:`<span class="ex-muted">${esc(L('无属性经验','No stat EXP'))}</span>`;
  const bonus=e.bonus?`<div class="ex-bonus">${bonusHtml(e.bonus)}</div>`:'';
  const tag=e.tag?`<span class="ex-tag" data-loc="raw">${esc(e.tag)}</span>`:'';
  const locHtml=e.path_text&&e.path_text!=='未知地点'
    ?`<div class="ex-loc" data-loc="raw" title="${esc(e.path_text)}">${esc(e.path_text)}</div>`
    :`<div class="ex-loc" title="${esc(L('未知地点','Unknown place'))}">${esc(L('未知地点','Unknown place'))}</div>`;
  return `<div class="ex-row${e.status==='可做'?'':' off'}${recommended?' rec':''}">
   <div class="ex-npc"><b${cfgRawAttr(e.name||'未识别 NPC')}>${esc(cfgText(e.name||'未识别 NPC'))}</b><span class="ex-sub">${rawSpan(e.button)}${recommended?` · <span>${esc(L('优先','Priority'))}</span>`:''}</span></div>
   <div class="ex-exp">${exp}${bonus}</div>
   <div class="ex-stam">${esc(L('精力','Stamina'))} ${n(e.stamina)}</div>
   ${locHtml}
   <div class="ex-badges">${tag}${tags.join('')}${commissionHtml(e)}</div>
  </div>`;
}

function rowsHtml(list,recommended){
  return list.map(e=>rowHtml(e,recommended)).join('');
}

function sparBlock(group,r){
  const take=Math.min(3,group.length);
  const rec=group.slice(0,take),rest=group.slice(take);
  return `<div class="ex-note">${esc(L('普通菜单切磋不产出体魄经验；下面只列本月切磋入口。','Normal menu sparring gives no Constitution EXP; only this month\'s sparring entries are listed below.'))}</div>`+
    `<div class="ex-subhead">${esc(L(`优先参考 ${rec.length} 个`,`Top ${rec.length} picks`))} <span>${esc(L('按经验从高到低；入口彼此独立，按自身成功次数计算','Sorted by EXP high to low; entries are independent and count their own completions'))}</span></div>`+
    rowsHtml(rec,true)+
    (rest.length?`<details class="ex-more"><summary>${esc(L(`展开其余 ${rest.length} 个切磋入口`,`Show ${rest.length} more sparring entries`))}</summary>${rowsHtml(rest)}</details>`:'');
}

function attrBlock(list,r){
  const attrs=r.attrs||[];
  const known=new Set(attrs.map(a=>n(a.id)));
  const out=attrs.map(a=>{
    const group=list.filter(e=>n(e.attr)===n(a.id));
    if(!group.length)return '';
    const pct=a.max_level||!a.max?100:Math.min(100,Math.floor(n(a.cur)*100/n(a.max)));
    const expMain=a.max_level?L('已满级','Max level'):`${fmt(a.cur)} / ${fmt(a.max)}`;
    const expSub=a.max_level?'':(a.capped?L('已达当前境界上限','Realm cap reached'):L(`还差 ${fmt(Math.max(0,n(a.max)-n(a.cur)))} 经验升级`,`${fmt(Math.max(0,n(a.max)-n(a.cur)))} EXP to next level`));
    const total=n(a.count)||group.length;
    const meta=group.length<total?L(`本月入口 ${total} 个 · 当前显示 ${group.length} 个`,`${total} entries this month · showing ${group.length}`):L(`本月入口 ${total} 个`,`${total} entries this month`);
    const isSpar=!!n((r.spar||{}).type)&&group.some(e=>n(e.type)===n(r.spar.type));
    return `<section class="ex-attr">
     <div class="ex-attr-head">
      <div class="ex-attr-name">${cfgHtml(a.name)}<span class="ex-lv">Lv.${n(a.level)}</span></div>
      <div class="ex-attr-exp">${esc(expMain)}<small>${esc(expSub)}</small></div>
     </div>
     <div class="ex-bar"><i style="width:${pct}%"></i></div>
     <div class="ex-attr-meta">${esc(meta)}</div>
     ${isSpar?sparBlock(group,r):(group.length>8?`${rowsHtml(group.slice(0,8))}<details class="ex-more"><summary>${esc(L(`展开其余 ${group.length-8} 个入口`,`Show ${group.length-8} more entries`))}</summary>${rowsHtml(group.slice(8))}</details>`:rowsHtml(group))}
    </section>`;
  });
  // 配置快照缺属性行时，未识别的属性入口也不静默丢弃。
  const extra=list.filter(e=>!known.has(n(e.attr)));
  if(extra.length){
    out.push(`<section class="ex-attr"><div class="ex-attr-head"><div class="ex-attr-name">${attrHtml(extra[0].attr)}</div></div>${rowsHtml(extra)}</section>`);
  }
  return out.join('')||`<div class="empty">${esc(L('当前筛选下没有可做的入口','No available entries under current filters'))}</div>`;
}

function placeBlock(list,r){
  const groups=new Map();
  list.forEach(e=>{
    const key=e.path_text||'未知地点';
    if(!groups.has(key))groups.set(key,[]);
    groups.get(key).push(e);
  });
  const rows=[...groups.entries()].map(([path,items])=>{
    const top=items.slice().sort((a,b)=>n(b.exp_max)-n(a.exp_max)||n(b.exp_min)-n(a.exp_min))[0];
    const stamina=items.reduce((sum,e)=>sum+n(e.stamina),0);
    const matched=items.filter(e=>(e.commission||[]).some(c=>c.matched)).length;
    return {path:path,items:items,top:top,stamina:stamina,matched:matched};
  }).sort((a,b)=>n(b.top.exp_max)-n(a.top.exp_max)||b.items.length-a.items.length||String(a.path).localeCompare(String(b.path),'zh-CN'));
  if(!rows.length)return `<div class="empty">${esc(L('当前筛选下没有可做的入口','No available entries under current filters'))}</div>`;
  return rows.map(row=>{
    const items=row.items,top=row.top;
    const types=typesOf(items);
    const meta=`<span>${esc(L(`${items.length} 个入口`,`${items.length} entries`))}</span> · `
      +(types.length?`<span data-loc="raw">${esc(types.join(L('、',', ')))}</span> · `:'')
      +`<span>${esc(L(`合计精力 ${row.stamina}`,`Total stamina ${row.stamina}`))}</span> · `
      +`<span>${esc(L('最高','Max'))} ${fmt(top.exp_min)}–${fmt(top.exp_max)}</span> ${attrHtml(top.attr)}`
      +(row.matched?` · <span>${esc(L(`${row.matched} 个可顺路委托`,`${row.matched} on-the-way commissions`))}</span>`:'');
    const pathHtml=row.path&&row.path!=='未知地点'?rawSpan(row.path):`<span>${esc(L('未知地点','Unknown place'))}</span>`;
    return `<section class="ex-scene">
     <div class="ex-scene-head"><b>${pathHtml}</b><span>${meta}</span></div>
     ${rowsHtml(items)}
    </section>`;
  }).join('');
}

function filterList(r){
  const q=(ui.q||'').trim().toLowerCase();
  return (r.entries||[]).filter(e=>{
    if(ui.attr&&n(e.attr)!==n(ui.attr))return false;
    if(ui.type&&e.button!==ui.type)return false;
    if(ui.range&&(e.exp_min+'-'+e.exp_max)!==ui.range)return false;
    if(ui.stamina&&!e.enough)return false;
    if(ui.commission&&!e.matched_task)return false;
    if(q){
      const hay=[e.name,e.button,e.tag,attrName(e.attr),e.path_text,...(e.commission||[]).map(c=>c.name)].join(' ').toLowerCase();
      if(hay.indexOf(q)<0)return false;
    }
    return true;
  }).sort((a,b)=>n(b.exp_max)-n(a.exp_max)||n(b.exp_min)-n(a.exp_min)||String(a.path_text).localeCompare(String(b.path_text),'zh-CN')||String(a.name).localeCompare(String(b.name),'zh-CN'));
}

function statusHtml(r){
  const st=r.stamina||{},t=r.totals||{},d=r.date||{};
  const levels=(r.attrs||[]).map(a=>{
    const expText=a.max_level?L('已满级','Max'):`${fmt(a.cur)}/${fmt(a.max)}${a.capped?L(' · 境界上限',' · Realm cap'):''}`;
    const active=n(ui.attr)===n(a.id);
    const pct=a.max_level||!a.max?100:Math.min(100,Math.floor(n(a.cur)*100/n(a.max)));
    const title=L(`点击只看该属性，再点取消（累计经验 ${fmt(a.exp)}）`,`Click to filter this stat; click again to clear (total EXP ${fmt(a.exp)})`);
    return `<button type="button" class="ex-lvchip${active?' on':''}" data-attr="${n(a.id)}" style="--pct:${pct}%" title="${esc(title)}"><b${cfgRawAttr(a.name)}>${esc(cfgText(a.name))}</b> Lv.${n(a.level)}<i>${esc(expText)}</i><em class="ex-chip-bar"></em></button>`;
  }).join('');
  // 存档里的「精力上限」是基础值，天赋/装备加成后当前值可能超过它；此时只报当前值，不写成 148/140。
  const staminaText=n(st.max)&&n(st.cur)<=n(st.max)
    ?L(`精力 ${fmt(st.cur)}/${fmt(st.max)}`,`Stamina ${fmt(st.cur)}/${fmt(st.max)}`):L(`精力 ${fmt(st.cur)}`,`Stamina ${fmt(st.cur)}`);
  return `<div class="ex-levels">${levels}</div>
   <div class="ex-meta">
    <span>${esc(L(`游戏时间 ${n(d.year)} 年 ${n(d.month)} 月 ${n(d.day)} 日`,`Game date: Y${n(d.year)} · ${n(d.month)}/${n(d.day)}`))}</span>
    <span>${esc(L(`本月入口 ${fmt(t.entries)} 个 · 不在当前世界 ${fmt(t.retired)} 个`,`${fmt(t.entries)} entries this month · ${fmt(t.retired)} outside this world`))}</span>
    <span>${esc(staminaText)}</span>
    <span>${esc(L(`委托 ${fmt(t.tasks)} 条 · ${fmt(t.matched_tasks)} 条可顺路`,`${fmt(t.tasks)} commissions · ${fmt(t.matched_tasks)} on the way`))}</span>
   </div>`;
}

function controlsHtml(r){
  const types=typesOf(r.entries||[]);
  const tasks=(r.commissions||[]).length;
  const matched=n((r.totals||{}).matched_tasks);
  // 0 条可顺路时按钮点了只会得到空结果，且和相邻的「委托目标」按钮（tasks 为 0 时已隐藏）不一致。
  const matchBtn=(matched||ui.commission)?`<button type="button" id="ex-match" class="ex-match${ui.commission?' on':''}">${esc(L(`可顺路委托 ${fmt(matched)}`,`On-the-way commissions ${fmt(matched)}`))}</button>`:'<span></span>';
  const advOn=[ui.type,ui.range,ui.stamina?'1':''].filter(Boolean).length;
  const typeOpts=[`<option value="">${esc(L('全部互动','All interactions'))}</option>`].concat(types.map(t=>`<option value="${esc(t)}"${ui.type===t?' selected':''} data-loc="raw">${esc(t)}</option>`)).join('');
  const rangeOpts=[['',L('全部经验','All EXP')]].concat((r.ranges||[]).map(([lo,hi])=>[lo+'-'+hi,lo+'–'+hi])).map(([v,l])=>`<option value="${esc(v)}"${ui.range===v?' selected':''}>${esc(l)}</option>`).join('');
  return `<div class="ex-controls">
    <div class="ex-seg"><button type="button" data-view="attr" class="${ui.view==='attr'?'on':''}">${esc(L('按属性','By attribute'))}</button><button type="button" data-view="place" class="${ui.view==='place'?'on':''}">${esc(L('按位置','By location'))}</button>${tasks?`<button type="button" data-view="task" class="${ui.view==='task'?'on':''}">${esc(L(`委托目标 ${fmt(tasks)}`,`Commission targets ${fmt(tasks)}`))}</button>`:''}</div>
    <input id="ex-q" value="${esc(ui.q)}" placeholder="${esc(L('搜索 NPC / 场景 / 互动 / 委托','Search NPC / place / interaction / commission'))}">
    ${matchBtn}
   </div>
   <details class="ex-adv"${advOn?' open':''}><summary>${esc(L(`筛选条件${advOn?`（${advOn}）`:''}`,`Filters${advOn?` (${advOn})`:''}`))}</summary>
    <div class="ex-adv-grid">
     <select id="ex-type">${typeOpts}</select>
     <select id="ex-range">${rangeOpts}</select>
     <label class="ex-check"><input type="checkbox" id="ex-stamina"${ui.stamina?' checked':''}> ${esc(L('只看精力够','Enough stamina only'))}</label>
    </div>
   </details>`;
}

function tasksHtml(r){
  const list=r.commissions||[];
  if(!list.length)return '';
  const matched=list.filter(c=>c.matched).length;
  return `<div class="ex-task-list">${list.map(c=>`<div class="ex-task">
    <div><b${cfgRawAttr(c.name||'未识别委托')}>${esc(cfgText(c.name||'未识别委托'))}</b><div class="ex-task-kind"><span>${esc(kindText(c.kind))}</span>${c.action?` · ${rawSpan(c.action)}`:''}</div>
     <div class="ex-task-place"><span>${esc(L('接取：','Accept: '))}</span>${cfgHtml(c.board_place)} (${cfgHtml(c.board_npc)})${c.board_enabled?'':` · <span>${esc(L('未开放','Closed'))}</span>`}</div>
     <div class="ex-task-place"><span>${esc(L('目标：','Target: '))}</span>${cfgHtml(c.target_place||'未识别地点')} (${cfgHtml(c.npc_name)})</div>
    </div>
    <div>${c.matched?`<span class="ex-tag mid">${esc(L('可顺路','On the way'))}</span>`:`<span class="ex-tag">${esc(L('接取后可做','Available after accepting'))}</span>`}${c.accepted?`<span class="ex-tag hi">${esc(L('进行中','In progress'))}</span>`:''}</div>
   </div>`).join('')}</div>
   <div class="ex-task-note">${esc(L(`本月 ${list.length} 条委托，${matched} 条与本月入口动作一致可顺路完成。切磋类委托接取后可直接在 NPC 菜单完成；疏经导脉/说服类委托接取后会在目标 NPC 上临时开启对应入口，不需要等本月抽取。`,
     `${list.length} commissions this month; ${matched} match monthly entry actions and can be done on the way. Sparring commissions can be completed directly from the NPC menu after acceptance; channeling or persuasion commissions temporarily unlock the matching entry on the target NPC after acceptance — no need to wait for this month's draw.`))}</div>`;
}

function rulesHtml(r){
  const ratios=(r.ratios||[]).join(' / ')||L('按 NPC 分组配置','configured per NPC group');
  const costs=(r.costs||[]).join(' / ')||'—';
  const rules=[
    L('每月刷新：每个 NPC 每月最多抽到 1 个特殊互动入口，没抽中的 NPC 本月没有入口。','Monthly refresh: each NPC draws at most 1 special interaction entry per month; NPCs that do not draw have no entry this month.'),
    L(`抽取概率上限按 NPC 分组配置：${ratios}。`,`Draw probability caps by NPC group: ${ratios}.`),
    L('入口按自身成功次数计算：完成 1 次后本月消失；未完成的入口月底作废，下月重新抽，不累积。','Entries count their own completions: each disappears after 1 completion this month; unfinished entries expire at month end and re-roll next month without carrying over.'),
    L(`每次特殊互动消耗 ${costs} 精力（0 表示不消耗）；精力不足的行会标灰。`,`Each special interaction costs ${costs} stamina (0 means free); rows with insufficient stamina are grayed out.`),
    L('切磋入口按自身成功次数计算，页面不显示全月次数上限；普通菜单切磋不在本页统计。','Sparring entries count their own completions and no monthly cap is shown here; normal menu sparring is not counted on this page.'),
    L('经验范围是基础值，实际获取受天赋与角色加成影响。','EXP ranges are base values; actual gains are affected by talents and character bonuses.'),
    L('不在当前世界的 NPC（已寿终 / 已退隐 / 尚未登场）不参与抽取，也不计入本月可做入口。','NPCs outside this world (deceased / retired / not yet appeared) do not enter the draw or count as available entries this month.'),
    L('委托徽标来自当前存档的城镇/宗门委托；“可顺路完成”表示任务动作与本入口一致。','Commission badges come from town and sect commissions in the current save; on-the-way means the task action matches this entry.'),
  ];
  return `<details class="ex-rules-wrap"><summary>${esc(L('刷新与限制','Refresh & limits'))}</summary>
   <div class="ex-rules">
    <ul>
     ${rules.map(text=>`<li>${esc(text)}</li>`).join('')}
    </ul>
   </div>
  </details>`;
}

function warningHtml(note){
  if(note==='存档里没有探索属性经验数据')return `<span>${esc(L(note,'No exploration attribute EXP data in this save'))}</span>`;
  if(note==='存档里没有本月特殊互动入口（可能是新档或本月尚未抽取）')return `<span>${esc(L(note,'No special interaction entries this month (new save or not drawn yet)'))}</span>`;
  const m=String(note).match(/^(.+) 的所在场景未在配置中匹配$/);
  if(m)return `${rawSpan(m[1])}<span>${esc(L(' 的所在场景未在配置中匹配',' — location not matched in config'))}</span>`;
  return `<span>${esc(note)}</span>`;
}

function paintBody(panel,r){
  const body=panel.querySelector('#ex-body');
  const count=panel.querySelector('#ex-count');
  if(!body||!count)return;
  if(ui.view==='task'){
    // 委托就在原位展开：不跳到底部，接取点与目标点始终同屏
    const list=r.commissions||[];
    const matched=list.filter(c=>c.matched).length;
    count.textContent=L(`本月委托 ${list.length} 条 · ${matched} 条可顺路 · 含接取地点与目标地点`,
      `${list.length} commissions this month · ${matched} on the way · accept & target locations included`);
    body.innerHTML=list.length?tasksHtml(r):`<div class="empty">${esc(L('当前存档没有可接的城镇/宗门委托','No town or sect commissions available in this save'))}</div>`;
    return;
  }
  const list=filterList(r);
  const scope=ui.attr?(r.entries||[]).filter(e=>n(e.attr)===n(ui.attr)):(r.entries||[]);
  const total=scope.length;
  const hint=ui.view==='place'?L('场景按最高经验排序','Places sorted by highest EXP'):L('入口按经验从高到低','Entries sorted by EXP high to low');
  const focus=ui.attr?`<span>${esc(L('只看','Only'))}</span> ${attrHtml(ui.attr)} · `:'';
  count.innerHTML=`${focus}<span>${esc(L(`${list.length} / ${total} 个入口 · ${hint}`,`${list.length} / ${total} entries · ${hint}`))}</span>`;
  body.innerHTML=ui.view==='attr'?attrBlock(list,r):placeBlock(list,r);
}

function renderExplore(DATA){
  const panel=$('explore');
  if(!panel)return;
  const m=DATA.modules.explore||{};
  const r=m.rows||{};
  ATTR_NAMES={};
  (r.attrs||[]).forEach(a=>{ATTR_NAMES[n(a.id)]=a.name||'未识别属性'});
  const warnings=(r.warnings||[]).slice(0,5);
  const warnHtml=warnings.length?`<div class="ex-warn">${warnings.map(warningHtml).join('<br>')}${(r.warnings||[]).length>5?`<br><span>${esc(L(`另有 ${(r.warnings||[]).length-5} 条提示`,`${(r.warnings||[]).length-5} more notes`))}</span>`:''}</div>`:'';
  panel.innerHTML=sourceHtml(m)+statusHtml(r)+warnHtml+controlsHtml(r)+
    '<div id="ex-count" class="ex-count"></div><div id="ex-body"></div>'+rulesHtml(r);

  panel.querySelectorAll('[data-view]').forEach(btn=>{
    btn.onclick=function(){
      ui.view=btn.dataset.view;save();
      panel.querySelectorAll('[data-view]').forEach(x=>x.classList.toggle('on',x.dataset.view===ui.view));
      paintBody(panel,r);
    };
  });
  panel.querySelectorAll('[data-attr]').forEach(btn=>{
    btn.onclick=function(){
      const id=n(btn.dataset.attr);
      ui.attr=n(ui.attr)===id?0:id;save();
      panel.querySelectorAll('[data-attr]').forEach(x=>x.classList.toggle('on',n(x.dataset.attr)===n(ui.attr)));
      paintBody(panel,r);
    };
  });
  const q=panel.querySelector('#ex-q');
  if(q)q.oninput=function(){ui.q=this.value;save();paintBody(panel,r)};
  const type=panel.querySelector('#ex-type');
  if(type)type.onchange=function(){ui.type=this.value;save();paintBody(panel,r)};
  const range=panel.querySelector('#ex-range');
  if(range)range.onchange=function(){ui.range=this.value;save();paintBody(panel,r)};
  const stamina=panel.querySelector('#ex-stamina');
  if(stamina)stamina.onchange=function(){ui.stamina=this.checked?1:0;save();paintBody(panel,r)};
  const match=panel.querySelector('#ex-match');
  if(match)match.onclick=function(){
    ui.commission=ui.commission?0:1;save();
    match.classList.toggle('on',!!ui.commission);
    paintBody(panel,r);
  };
  paintBody(panel,r);
}

window.PROGRESS_VIEWS=window.PROGRESS_VIEWS||{};
window.PROGRESS_VIEWS['explore']=renderExplore;
})();
