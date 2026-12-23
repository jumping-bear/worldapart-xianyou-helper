"""同存档的实体摘要、收藏和最近查看。"""
ENTITY_CSS = """
#xy-detail{box-sizing:border-box;margin:0 0 0 auto;width:min(410px,94vw);max-width:100%;height:100%;max-height:100%;padding:20px;color:var(--text);background:var(--bg);border:0;border-left:1px solid var(--border);font:inherit;overflow-wrap:anywhere;overscroll-behavior:contain}
#xy-detail::backdrop{background:#0006}
#xy-detail header,#xy-detail footer{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
#xy-detail header strong{flex:1;font-size:18px}
#xy-detail p{line-height:1.65;color:var(--text-body)}
#xy-detail section{padding:10px 0;border-bottom:1px solid var(--border)}
#xy-detail footer{margin-top:16px}
#xy-detail button[aria-pressed=true]{color:var(--gold)}
"""
ENTITIES = r"""
const entities=(()=>{
 const dialog=document.createElement('dialog');
 dialog.id='xy-detail';
 dialog.setAttribute('aria-labelledby','xy-title');
 document.body.appendChild(dialog);
 const t=(zh,en)=>LANG==='en'?en:zh;
 const button=(key,name,text=name,hint='')=>
   `<button type="button" class="xy-link" data-entity="${esc(key)}" data-name="${esc(name)}"><span>${esc(text)}</span>${hint?`<small>${esc(hint)}</small>`:''}</button>`;
 let current,history=[];
 const same=(a,b)=>a.key===b.key&&a.name===b.name;
 const profile=()=>DATA.modules.routine?.rows?.profile||DATA.character?.name||'local';
 const storage=kind=>'worldapart.entities.v1.'+kind+(kind==='star'?'':'.'+profile());
 function list(kind){
   const rows=store.get(storage(kind),[]);
   return Array.isArray(rows)?rows.filter(x=>x&&searchProviders.has(x.key)&&typeof x.name==='string'):[];
 }
 function toggle(kind){
   const rows=store.get(storage(kind),[]);
   const saved=Array.isArray(rows)?rows.filter(x=>x&&typeof x.name==='string'):[];
   const rest=saved.filter(x=>!same(x,current));
   if(kind==='recent'||saved.length===rest.length)rest.unshift(current);
   store.set(storage(kind),kind==='recent'?rest.slice(0,5):rest);
 }
 function related(key){
   const from=DATA.modules[current.key], to=DATA.modules[key];
    return DATA.enabled.includes(key)&&from&&to&&(typeof window==='undefined'||typeof window.__XY_DATA_READY__!=='function'||window.__XY_DATA_READY__(key))&&(from===to||from.src&&from.src===to.src&&from.stamp===to.stamp)?to:null;
 }
 function facts(){
   const {key,name}=current;
   const lines=[];
   function add(label,...parts){
     const values=parts.filter(x=>typeof x==='string'&&x.trim());
     if(values.length)lines.push(`<section><b>${esc(label)}</b><p>${values.map(esc).join(' · ')}</p></section>`);
   }
   const items=related('items'),realm=related('realm');
   if(key==='realm'||key==='items'){
     const mats=(realm?.materials||[]).filter(m=>m.name===name);
     const catalog=(items?.catalog||[]).filter(x=>x.name===name);
     const ids=new Set([...mats,...catalog].map(x=>String(x.id)));
     for(const id of ids){
       const mat=mats.find(x=>String(x.id)===id), item=catalog.find(x=>String(x.id)===id);
       add(mat?.type_label||item?.type||t('说明','Description'),mat?.desc||item?.desc);
       const need=realm?.next?.materials?.find(x=>String(x.id)===id);
       if(need)add(realm.next.label,t(`已有 ${need.owned} / ${need.need}，还缺 ${Math.max(0,need.need-need.owned)}`,`Owned ${need.owned} / ${need.need}`));
       else if(Number.isFinite(mat?.owned))add(t('已有','Owned'),String(mat.owned));
       add(t('来源','Sources'),...(mat?.sources||[]).map(x=>x.label),mat?.auction?.length?t('有拍卖记录','Auction record'):'');
       const holders=(items?.rows||[]).filter(r=>r.who&&r.items?.some(pair=>String(pair[0])===id));
       if(holders.length){
         const people=new Set((related('rolebook')?.npcs||[]).map(n=>n.name));
         lines.push(`<section><b>${t('持有者','Holders')} · ${holders.length}</b>${holders.slice(0,8).map(r=>
          `<p>${people.has(r.who)?button('rolebook',r.who):esc(r.who)} ${esc(r.gone?t('已不在世','Deceased'):[r.region,r.location].filter(Boolean).join(' · '))}</p>`).join('')}</section>`);
       }else add(t('持有者','Holders'),...(mat?.held||[]).map(x=>x.name));
     }
   }else if(key==='rolebook'){
     for(const npc of related(key)?.npcs||[]){
       if(npc.name!==name)continue;
       add(t('人物','Character'),npc.sect,npc.title,npc.realm,npc.personality);
       for(const r of items?.rows||[])if(r.who===name&&String(r.cfg)===String(npc.id))
         add(t('位置','Location'),r.gone?t('已不在世','Deceased'):r.region,r.gone?'':r.location);
     }
   }else if(key==='quest'){
     for(const row of related(key)?.rows?.rows||[])if(row.name===name)
       add(row.type_name||t('支线','Quest'),row.status_label,row.location?.name,row.status_hint,row.desc);
   }
   return lines.join('')||`<p>${t('当前存档暂无详情','No details for this save')}</p>`;
 }
 function home(){
   const host=$('xy-follow');
   if(!host)return;
   const opened=new Set([...host.querySelectorAll('details[open]')].map(node=>node.dataset.section));
   const focus=host.contains(document.activeElement)?document.activeElement.dataset:null;
   const shown=[];
   host.innerHTML=[['track',t('追踪中','Tracking')],['star',t('收藏','Favorites')],['recent',t('最近查看','Recent')]].map(([kind,title])=>{
     const entries=list(kind).filter(x=>!shown.some(y=>same(x,y)));
     shown.push(...entries);
     if(!entries.length)return '';
     const links=entries.map(({key,name})=>{
       const state=kind==='track'&&key==='quest'&&DATA.modules.quest?.rows?.rows?.find(x=>x.name===name)?.status_label;
       const req=kind==='track'&&['items','realm'].includes(key)&&relatedHome()?.next?.materials?.find(x=>x.name===name);
       return button(key,name,name,req?`${req.owned}/${req.need}`:state||labels[key]);
     });
     return `<div><b>${title}</b>${links.slice(0,4).join('')}${links.length>4?`<details data-section="${kind}"${opened.has(kind)?' open':''}><summary>+${links.length-4}</summary>${links.slice(4).join('')}</details>`:''}</div>`;
   }).join('');
   if(focus){
     const target=[...host.querySelectorAll('[data-entity]')].find(node=>
       node.dataset.entity===focus.entity&&node.dataset.name===focus.name);
     const more=target?.closest('details');
     if(more)more.open=true;
     target?.focus({preventScroll:true});
   }
 }
 function relatedHome(){
   const {routine,realm}=DATA.modules;
   return DATA.enabled.includes('realm')&&routine?.src&&routine.src===realm?.src&&routine.stamp===realm.stamp?realm:null;
 }
 function draw(){
   const {key,name}=current;
   const action=(id,title)=>`<button type="button" class="xy-link" data-act="${id}">${title}</button>`;
   const flag=(kind,on,off)=>{const yes=list(kind).some(x=>same(x,current));
     return `<button type="button" class="xy-link" data-act="${kind}" aria-pressed="${yes}">${yes?on:off}</button>`;};
   dialog.innerHTML=`<header>${history.length?action('back',t('返回','Back')):''}<strong id="xy-title">${esc(name)}</strong>${action('close',t('关闭','Close'))}</header>
     <footer>${flag('star',t('取消收藏','Unfavorite'),t('收藏','Favorite'))}${DATA.enabled.includes('routine')?flag('track',t('取消追踪','Untrack'),t('追踪到首页','Track')):''}
     ${action('goto',esc(labels[key])+' ↗')}</footer>${facts()}`;
 }
 document.addEventListener('click',event=>{
   const link=event.target.closest('[data-entity]');
   if(!link)return;
   if(dialog.open)history.push(current);else history=[];
   current={key:link.dataset.entity,name:link.dataset.name};
   toggle('recent');
   draw();
   if(!dialog.open)dialog.showModal();
   dialog.scrollTop=0;
 });
 dialog.onclick=e=>{
   const act=e.target.closest('[data-act]')?.dataset.act;
   if(act==='close'||act==='goto'){
     dialog.close();
     if(act==='goto')window.PROGRESS_GOTO(current.key,current.name);
   }else if(act==='back'){current=history.pop();draw();}
   else if(act){toggle(act);draw();dialog.querySelector('[data-act="'+act+'"]').focus();}
   else if(e.target===dialog&&e.clientX<dialog.getBoundingClientRect().left)dialog.close();
 };
 dialog.onclose=()=>{const y=window.scrollY;home();window.scrollTo(0,y)};
 dialog.addEventListener('keydown',e=>{if(e.key==='Escape')e.stopPropagation()});
 return {button,home,profile,refresh(){
   if(!dialog.open)return;
   const y=dialog.scrollTop, act=document.activeElement?.dataset.act;
   draw();
   dialog.querySelector('[data-act="'+(act||'close')+'"]')?.focus({preventScroll:true});
   dialog.scrollTop=y;
 }};
})();
"""
