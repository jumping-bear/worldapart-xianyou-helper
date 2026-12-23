/* 仙居楼互动：成就「十八摸」进度与每位仙友各部位未互动阶段一览。 */
(function(){
const L=(zh,en)=>window.XY_LANG==='en'?en:zh;
const KEY='worldapart.bedroom.v1';
const saved=store.get(KEY,{})||{};
const state={
  unfinished:saved.unfinished?1:0,
  less:saved.less?1:0,
  q:typeof saved.q==='string'?saved.q:''
};
function save(){store.set(KEY,state)}

function bedAvatar(name,src){
  const initial=esc(String(name||'?').slice(0,1));
  if(!src)return `<span class="bed-avatar" data-loc="raw">${initial}</span>`;
  return `<span class="bed-avatar has-img" data-loc="raw">${initial}<img src="${esc(src)}" alt="" loading="lazy" onerror="this.remove()"></span>`;
}

function rowTarget(r,seg){
  const t=Number(r.target),n=Array.isArray(r.parts)?r.parts.length:0;
  return t>0?t:(n*seg)||seg;
}

function segBlocks(got,seg){
  const has=new Set(got);
  return Array.from({length:seg},(_,i)=>{
    const on=has.has(i);
    const title=L(`第 ${i+1} 段${on?'已获得':'未获得'}`,`Stage ${i+1}${on?' obtained':' missing'}`);
    return `<i class="bseg ${on?'on':'miss'}" title="${esc(title)}"></i>`;
  }).join('');
}

function renderBedroom(data){
  const m=((data||window.DATA||DATA).modules||{}).bedroom;if(!m)return;
  const seg=Number(m.seg)>0?Number(m.seg):6;
  const goals=(Array.isArray(m.goals)?m.goals:[]).filter(g=>g&&Number(g.target)>0);

  $('bedroom').innerHTML=($('page-source')?'':sourceHtml(m))+
    `<div class="bed-ach" id="bed-ach"></div>`+
    `<div class="chips bed-controls">`+
      `<input type="search" id="bed-q" class="bed-q" placeholder="${esc(L('搜索仙友或寝室','Search companion or bedroom'))}" aria-label="${esc(L('搜索仙友或寝室','Search companion or bedroom'))}">`+
      `<button type="button" id="bed-unfinished" class="chip${state.unfinished?' on':''}">${esc(L('未完成优先','Unfinished first'))}</button>`+
      `<button type="button" id="bed-less" class="chip${state.less?' on':''}">${esc(L('只看未满','Incomplete only'))}</button>`+
      `<span class="bed-legend"><i class="bseg on"></i><span>${esc(L('已获得','Obtained'))}</span><i class="bseg miss"></i><span>${esc(L('未获得','Missing'))}</span></span>`+
      `<span class="bed-count" id="bed-count"></span>`+
    `</div>`+
    `<div id="bed-results"></div>`+
    `<details class="tip-more" id="bed-tip"><summary>${esc(L('规则与合并口径说明','Rules and save-merge details'))}</summary><div>${esc(L(
      '进入仙居楼与入住的仙友互动，每位仙友 3 个徒手部位、每个部位 6 段（第 1~4 段为升阶段，第 5 段为循环段，第 6 段为回落段）；集满 18/18 才计 1 位完成全部触摸反馈的仙友。道具互动（团扇、灵羽、葫芦、草叶、相拥等）不计入十八摸。实心块＝已获得的段，空心块＝未获得的段，悬停可见第几段。这里合并同一角色所有存档槽位曾经获得过的段，旧档拿到的不会丢；互动后保存并点「立即同步」即可刷新，档位见上方「来源」。',
      'Enter Joy House and touch resident companions barehanded: each companion has 3 barehand parts with 6 stages each (stages 1-4 are tier-up stages, stage 5 is the loop stage, stage 6 is the return stage). Only 18/18 counts as one companion with all touch feedbacks. Prop interactions (fan, feather, gourd, grass, embrace, etc.) do not count. Solid blocks = obtained stages, hollow blocks = missing stages; hover to see the stage number. Stages ever obtained in any save slot of the same character are merged, so progress from older saves is never lost. Save after interacting and click Sync now to refresh.'
    ))}</div></details>`;

  const qEl=$('bed-q');
  qEl.value=state.q;
  qEl.oninput=function(){state.q=this.value;save();renderResults()};
  const b1=$('bed-unfinished'),b2=$('bed-less');
  b1.onclick=function(){state.unfinished=state.unfinished?0:1;b1.classList.toggle('on',!!state.unfinished);save();renderResults()};
  b2.onclick=function(){state.less=state.less?0:1;b2.classList.toggle('on',!!state.less);save();renderResults()};

  renderSummary();
  renderResults();

  function renderSummary(){
    const rows=(Array.isArray(m.rows)?m.rows:[]);
    const isDone=r=>r.total>=rowTarget(r,seg);
    const done=rows.filter(isDone).length;
    const leftSegs=rows.reduce((sum,r)=>sum+Math.max(0,rowTarget(r,seg)-r.total),0);
    const nearest=rows.filter(r=>!isDone(r)).slice().sort((a,b)=>b.total-a.total)[0];
    let html=`<div class="bed-ach-top"><div class="bed-ach-title">${esc(L('十八摸成就进度','18 Touches achievement'))}</div>`+
      `<div class="bed-ach-stats"><span class="bed-stat-main">${done} <small>${esc(L('位已完成','completed'))}</small></span>`+
      `<span class="bed-stat">${esc(L('全部还差 '+leftSegs+' 段',leftSegs+' stages left overall'))}</span>`+
      (nearest?`<span class="bed-stat">${esc(L('最接近：','Closest: '))}<span data-loc="raw">${esc(nearest.who)}</span><span>${esc(L(' 差 '+(rowTarget(nearest,seg)-nearest.total)+' 段',' ('+(rowTarget(nearest,seg)-nearest.total)+' left)'))}</span></span>`:'')+
      `</div></div>`;
    if(goals.length){
      const next=goals.find(g=>done<g.target);
      html+=`<div class="bed-goals">`+goals.map(g=>{
        const pct=Math.min(100,Math.floor(done*100/g.target));
        return `<div class="bed-goal${done>=g.target?' on':''}"><div class="bed-goal-head"><span class="bed-goal-name" data-loc="raw">${esc(g.name)}</span>`+
          `<span class="bed-goal-val">${done>=g.target?esc(L('已达成','Done')):esc(L('还差 '+(g.target-done)+' 位',(g.target-done)+' to go'))}</span></div>`+
          `<div class="bed-goal-bar"><i style="width:${pct}%"></i></div></div>`;
      }).join('')+`</div>`;
      const desc=(next||goals[0]).desc;
      if(desc)html+=`<div class="bed-goal-desc" data-loc="raw">${esc(desc)}</div>`;
    }
    $('bed-ach').innerHTML=html;
  }

  function renderResults(){
    const rows=(Array.isArray(m.rows)?m.rows:[]).slice();
    const q=state.q.trim().toLowerCase();
    const filtered=rows.filter(r=>{
      if(state.less&&r.total>=rowTarget(r,seg))return false;
      if(q&&!String(r.who||'').toLowerCase().includes(q)&&!String(r.bed||'').toLowerCase().includes(q))return false;
      return true;
    });
    filtered.sort(state.unfinished
      ? (a,b)=>a.total-b.total||String(a.who).localeCompare(String(b.who),'zh-CN')
      : (a,b)=>b.total-a.total||String(a.who).localeCompare(String(b.who),'zh-CN'));
    $('bed-count').textContent=`${filtered.length}/${rows.length}`;
    if(!filtered.length){
      $('bed-results').innerHTML=`<div class="empty">${esc(rows.length?L('没有符合筛选条件的仙友','No companions match the current filters'):L('暂无仙居楼互动数据','No bedroom interaction data yet'))}</div>`;
      return;
    }
    const body=filtered.map(r=>{
      const parts=(Array.isArray(r.parts)?r.parts:[]).map(p=>{
        const got=Array.isArray(p.got)?p.got:[];
        const missArr=Array.isArray(p.miss)?p.miss:[];
        const miss=p.miss?missArr.length:Math.max(0,seg-got.length);
        const labelAttr=p.labelRaw?' data-loc="raw"':'';
        const tip=missArr.length
          ? L('未获得：第 '+missArr.map(i=>i+1).join('、')+' 段','Missing: stage '+missArr.map(i=>i+1).join(', '))
          : L(`全部 ${seg} 段已获得`,`All ${seg} stages obtained`);
        return `<div class="part" title="${esc(tip)}"><div class="pl"><span${labelAttr}>${esc(p.label)}</span> <em>${got.length}/${seg}${miss?` · ${esc(L('差 '+miss,'-'+miss))}`:''}</em></div><div class="dots">${segBlocks(got,seg)}</div></div>`;
      }).join('');
      const target=rowTarget(r,seg),full=r.total>=target,pct=Math.min(100,Math.floor(r.total*100/Math.max(1,target)));
      return `<tr class="bed-row${full?' full-row':''}" data-name="${esc(r.who)}"><td class="bed-who-td"><div class="bedwho">${bedAvatar(r.who,r.avatar)}<div class="bed-who-txt"><div class="who"><span data-loc="raw">${esc(r.who)}</span>${r.resident===false?`<span class="badge">${esc(L('未入住','Not housed'))}</span>`:''}</div>${r.bed?`<div class="bed" data-loc="raw">${esc(r.bed)}</div>`:''}</div></div></td><td><div class="parts">${parts}</div></td><td class="bed-prog-td"><div class="pct ${full?'full':''}">${r.total}/${target}<small>${full?esc(L('已完成','Completed')):esc(L('还差 '+(target-r.total)+' 段',(target-r.total)+' left'))}</small></div><div class="bar"><i style="width:${pct}%"></i></div></td></tr>`;
    }).join('');
    $('bed-results').innerHTML=`<table class="bed-table"><thead><tr><th class="bed-who-th">${esc(L('仙友 / 寝室','Companion / Bedroom'))}</th><th>${esc(L('各部位进度','Part stages'))}</th><th class="bed-prog-th"></th></tr></thead><tbody>${body}</tbody></table>`;
  }
}

window.PROGRESS_VIEWS=window.PROGRESS_VIEWS||{};
window.PROGRESS_VIEWS['bedroom']=renderBedroom;
if(typeof registerSearch==='function'){
  registerSearch('bedroom',module=>(module.rows||[]).map(r=>r.who).filter(Boolean));
}
window.PROGRESS_GOTO_bedroom=function(needle){
  state.q=String(needle||'');
  state.less=0;
  save();
  renderBedroom();
  const row=[...document.querySelectorAll('#bedroom tr.bed-row')].find(tr=>tr.dataset.name===state.q);
  return progressUI.focus(row||$('bed-q'));
};
})();
