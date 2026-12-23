NAVIGATION = r"""const $=id=>document.getElementById(id);const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const store={get(k,d){try{const v=localStorage.getItem(k);return v===null?d:JSON.parse(v)}catch(e){return d}},set(k,v){try{localStorage.setItem(k,JSON.stringify(v))}catch(e){}}};
const labels=Object.assign({bedroom:'仙居楼互动',talent:'NPC天赋',items:'NPC物品',pill:'炼丹',forge:'炼器',event:'奇遇',quest:'支线'},(LANG==='en'?DATA.labels_en:DATA.labels)||{});let active=store.get('worldapart.active.tab.v2',DATA.enabled[0]||'');if(!DATA.enabled.includes(active))active=DATA.enabled[0]||'';
function shortSave(name){const s=String(name||'');if(!s)return '';const base=s.replace(/\.msgpack(\.bin)?$/i,'').replace(/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}_/i,'').replace(/_gameworld$/i,'');const mo=base.match(/^slots_(auto|manual)(?:_(\d+))?$/i);if(mo)return (mo[1].toLowerCase()==='auto'?'自动存档':'手动存档')+(mo[2]?' '+parseInt(mo[2],10):'');return base||s}
// 副本可能已经是几小时前的：把「更新」补上相对时间，过期时点亮，避免拿旧数据做决策。
function agoText(stamp,L){const t=Number(stamp)||0;if(!t)return '';const s=Math.max(0,Date.now()/1000-t);if(s<600)return '';if(s<3600)return ' · '+Math.floor(s/60)+(L?' min ago':' 分钟前');if(s<86400)return ' · '+Math.floor(s/3600)+(L?' h ago':' 小时前');return ' · '+Math.floor(s/86400)+(L?' d ago':' 天前')}
// 角色身份放到标题右侧：它不属于某一份存档，而是整页共用的「这是谁的数据」。
function whoText(L){const ch=DATA.character||{};if(!ch.name)return '';return `${L?'Character ':'角色 '}${esc(ch.name)}${ch.layer_name?' · '+esc(ch.layer_name):''}${ch.layer?`（${L?'layer ':'第 '}${ch.layer_local||ch.layer}${L?'':' 层'}）`:''}`}
function fillWho(){const el=document.getElementById('id-who');if(el)el.innerHTML=whoText(LANG==='en')}
function sourceHtml(m){const L=LANG==='en';const CFG={'游戏当前配置':'Game config','兼容缓存':'Compatible cache','内置快照':'Built-in snapshot'};const cfgName=L?(CFG[m.config]||m.config):m.config;const ch=DATA.character||{};const gd=ch.date||{};const who=whoText(L);const full=[who,`${L?'Save ':'存档 '}${m.src||(L?'none':'暂无')}`,`${L?'Updated ':'更新 '}${m.stamp_text}`,`${L?'Config ':'配置 '}${cfgName}`].join(' | ');const parts=[];parts.push(`<span class="src-item">${L?'Save ':'存档 '}${esc(shortSave(m.src)||(L?'none':'暂无'))}</span>`);const ago=agoText(m.stamp,L);const stale=!!ago&&(Date.now()/1000-(Number(m.stamp)||0))>=1800;const staleTip=L?'This data may be out of date — use Sync now to re-export':'这份数据可能不是最新的，点右上「立即同步」可重新导出';parts.push(`<span class="src-item${stale?' src-stale':''}"${stale?` title="${staleTip}"`:''}>${L?'Updated ':'更新 '}${esc(m.stamp_text)}${ago?`<i class="src-age">${ago}</i>`:''}</span>`);parts.push(`<span class="src-item">${L?'Config ':'配置 '}${esc(cfgName)}</span>`);if(m.config_warning)parts.push(`<span class="src-item src-warn">${esc(m.config_warning)}</span>`);if(m.merged)parts.push(`<span class="src-item">${L?'Merged ':'合并 '}${m.merged}${L?'':' 份'}</span>`);return `<div class="source" data-page-source title="${esc(full)}">${parts.join('<span class="src-sep">·</span>')}</div>`}
const PINNED_TABS_KEY='worldapart.pinned-tabs.v1';
const DEFAULT_PINNED_TABS=['routine','realm','quest','talent','pill'];
let pinnedTabs=store.get(PINNED_TABS_KEY,DEFAULT_PINNED_TABS);
if(!Array.isArray(pinnedTabs))pinnedTabs=DEFAULT_PINNED_TABS;

function renderPageSource(){
 const host=$('page-source'), module=(DATA.modules||{})[active];
 host.innerHTML=module&&module.src
  ? sourceHtml(module)
  : `<div class="source source-summary">${LANG==='en'?'Waiting for save data':'等待可用存档'}</div>`;
}
window.PROGRESS_SYNC_STATUS=function(message){
 $('save-sync-status').textContent=message||'';
};

function renderTabs(){
 const host=$('tabs'), keys=DATA.enabled||[];
 const pinned=new Set(pinnedTabs.filter(key=>keys.includes(key)));
 const frequent=keys.filter(key=>pinned.has(key)||key===active);
 const english=LANG==='en';
 const tab=key=>`<button type="button" class="tab${key===active?' active':''}" data-tab="${esc(key)}"${key===active?' aria-current="page"':''}>${esc(labels[key]||key)}</button>`;
 const search=english?'Features, characters, items, quests or materials':'搜功能、人物、物品、支线或突破材料';
 host.innerHTML=`<div class="tab-bar">${frequent.map(tab).join('')}
  <button type="button" class="tab tab-catalog" aria-controls="tab-picker" aria-expanded="false">${english?'Search / All features':'搜索 / 全部功能'} ▾</button></div>
  <div id="tab-picker" class="tab-picker" hidden>
   <input class="tab-filter" type="search" placeholder="${search}" aria-label="${search}">
   <div class="tab-list">${keys.map(key=>{
    const fixed=pinned.has(key);
    const title=english?(fixed?'Unpin':'Pin'):(fixed?'取消固定':'固定');
    return `<div class="tab-choice">${tab(key)}<button type="button" class="tab-pin" aria-pressed="${fixed}"
      aria-label="${esc(title+' '+(labels[key]||key))}" data-pin="${esc(key)}">${title}</button></div>`;
   }).join('')}</div>
   <div class="xy-results" aria-live="polite"></div>
   <p hidden>${english?'No matching features':'没有匹配的功能'}</p></div>`;
 const toggle=host.querySelector('.tab-catalog'), picker=$('tab-picker');
 const filter=picker.querySelector('input');
 toggle.onclick=()=>{
  picker.hidden=!picker.hidden;
  toggle.setAttribute('aria-expanded',String(!picker.hidden));
  if(!picker.hidden){
   filter.focus();
   if(typeof ensureAllChunks==='function')ensureAllChunks(()=>{searchIndex=null;});
  }
 };
 filter.oninput=()=>{
  const query=filter.value.trim().toLowerCase();
  for(const choice of picker.querySelectorAll('.tab-choice')){
   choice.hidden=!choice.querySelector('.tab').textContent.toLowerCase().includes(query);
  }
  if(query&&typeof ensureAllChunks==='function'&&!__allChunksDone){
   ensureAllChunks(()=>{searchIndex=null;if(!picker.hidden&&filter.value.trim())filter.oninput();});
  }
  const results=picker.querySelector('.xy-results');
  results.innerHTML=searchResults(query);
  picker.querySelector('p').hidden=!!results.childElementCount||!!picker.querySelector('.tab-choice:not([hidden])');
 };
 filter.onkeydown=event=>{
  if(event.key!=='Enter'||event.isComposing)return;
  const first=picker.querySelector('.tab-choice:not([hidden]) .tab')||picker.querySelector('.xy-link');
  first?.click();
 };
}

function showTab(name){
 if(!DATA.enabled.includes(name))return;
 active=name;
 store.set('worldapart.active.tab.v2',name);
 document.querySelectorAll('.panel').forEach(panel=>panel.classList.toggle('active',panel.id===name));
 renderTabs();
 renderPageSource();
 if(window.PROGRESS_RENDER_TAB)window.PROGRESS_RENDER_TAB(name);
}

function initTabs(){
 fillWho();
 const host=$('tabs');
 host.addEventListener('keydown',event=>{
  if(event.key==='Escape'&&$('tab-picker')&&!$('tab-picker').hidden){
   event.preventDefault();
   event.stopPropagation();
   host.querySelector('.tab-catalog').click();
   host.querySelector('.tab-catalog').focus();
  }
 });
 host.addEventListener('click',event=>{
  const pin=event.target.closest('[data-pin]');
  if(pin){
   const key=pin.dataset.pin;
   pinnedTabs=pinnedTabs.includes(key)?pinnedTabs.filter(item=>item!==key):[...pinnedTabs,key];
   store.set(PINNED_TABS_KEY,pinnedTabs);
   const query=host.querySelector('.tab-filter').value;
   renderTabs();
   $('tab-picker').hidden=false;
   host.querySelector('.tab-catalog').setAttribute('aria-expanded','true');
   const filter=host.querySelector('.tab-filter');
   filter.value=query;
   filter.oninput();
   [...host.querySelectorAll('[data-pin]')].find(button=>button.dataset.pin===key)?.focus({preventScroll:true});
   return;
  }
  const button=event.target.closest('[data-tab]');
  if(button){
   showTab(button.dataset.tab);
   [...host.querySelectorAll('.tab-bar [data-tab]')].find(tab=>tab.dataset.tab===active)?.focus({preventScroll:true});
  }
 });
 if(DATA.enabled.length)showTab(active);
 else renderPageSource();
}

/* ---- 模块共享的展示工具（由天赋/物品/炼器共用） ---- */
function uniq(values){return [...new Set(values)].sort((a,b)=>{const an=Number(a),bn=Number(b);if(a!==''&&b!==''&&!Number.isNaN(an)&&!Number.isNaN(bn))return an-bn;return String(a).localeCompare(String(b),'zh-CN')})}
function hi(value,q){
 const text=String(value??'');if(!q)return esc(text);const lower=text.toLowerCase();let at=0,out='',found;
 while((found=lower.indexOf(q,at))>=0){out+=esc(text.slice(at,found))+'<mark>'+esc(text.slice(found,found+q.length))+'</mark>';at=found+q.length}
 return out+esc(text.slice(at));
}
$('warnings').innerHTML=(DATA.warnings||[]).map(esc).join('<br>');initTabs();
__PLUGIN_JS__
// 页签按需渲染：所有模块全量建 DOM 会让覆盖窗口在 4K 下瞬间吃掉大量内存和显存，
// 并拖慢游戏。切到哪个页签才渲染哪个，同步时只让发生变化的页签失效。
const renderedTabs=new Set();
// 失效的后台页签稍后才重建，只保留展开状态，不保留旧节点和存档引用。
const pendingFolds=new Map();
function* foldKeys(panel){
 const counts=new Map();
 // 用实时集合，让同步恢复时按需生成的子项也能接续展开。
 for(const node of panel.getElementsByTagName('details')){
   const data=node.dataset;
   const identity=['section','uid','item','q','id','line','gk','chain']
     .filter(k=>data[k]).map(k=>[k,data[k]]);
   const label=identity.length?identity:node.id||node.querySelector('summary')?.textContent.trim();
   if(!label)continue;
   const key=JSON.stringify([node.classList[0],label]);
   const n=counts.get(key)||0;
   counts.set(key,n+1);
   yield [key+n,node];
 }
}
function invalidateTab(key,remember){
 if(!renderedTabs.delete(key))return;
 const panel=$(key);
 if(remember){
   const folds=new Map();
   for(const [id,node] of foldKeys(panel))folds.set(id,node.open);
   pendingFolds.set(key,folds);
 }
 panel.replaceChildren();
}
// 页签数据按需外置：首屏 HTML 只带 src/stamp 小桩，模块完整对象在同目录 data_<key>.js 中。
window.__XY_READY__=window.__XY_READY__||new Set();
window.__XY_CHUNKS__=window.__XY_CHUNKS__||{};
const __chunkLoads={};
function chunkDataReady(key){return !DATA.chunkV||window.__XY_READY__.has(key);}
window.__XY_DATA_READY__=chunkDataReady;
function withModuleData(key,done){
 if(chunkDataReady(key)){done(true);return;}
 const q=(__chunkLoads[key]=__chunkLoads[key]||[]);
 q.push(done);
 if(q.length>1)return;
 let attempt=0;
 const load=()=>{
  const ver=window.PROGRESS_VERSION||DATA.chunkV||'';
  const s=document.createElement('script');
  s.src='data_'+encodeURIComponent(key)+'.js?v='+encodeURIComponent(ver||String(Date.now()));
  s.onload=()=>{
   const c=(window.__XY_CHUNKS__||{})[key];
   if(window.__XY_CHUNKS__)delete window.__XY_CHUNKS__[key];
   s.remove();
   if(c&&c.v&&window.PROGRESS_VERSION&&c.v!==window.PROGRESS_VERSION&&attempt<2){attempt++;load();return;}
   delete __chunkLoads[key];
   const cbs=q.splice(0),ok=!!(c&&c.data&&typeof c.data==='object');
   if(ok){DATA.modules[key]=c.data;window.__XY_READY__.add(key);}
   cbs.forEach(fn=>fn(ok));
  };
  s.onerror=()=>{s.remove();delete __chunkLoads[key];const cbs=q.splice(0);cbs.forEach(fn=>fn(false));};
  document.head.appendChild(s);
 };
 load();
}
let __allChunksDone=false,__allChunksLoading=false;
const __allChunksCbs=[];
function ensureAllChunks(cb){
 if(__allChunksDone){cb();return;}
 __allChunksCbs.push(cb);
 if(__allChunksLoading)return;
 const keys=Object.keys(DATA.chunkV?DATA.modules:{});
 const missing=keys.filter(k=>!chunkDataReady(k));
 if(!missing.length){__allChunksLoading=false;__allChunksDone=true;__allChunksCbs.splice(0).forEach(fn=>fn());return;}
 __allChunksLoading=true;
 let left=missing.length;
 missing.forEach(k=>withModuleData(k,()=>{if(--left===0){__allChunksLoading=false;__allChunksDone=true;__allChunksCbs.splice(0).forEach(fn=>fn());}}));
}
function renderTab(key,done){
 if(renderedTabs.has(key)){if(done)done(true);return;}
 if(!chunkDataReady(key)){
  withModuleData(key,function(ok){
   if(ok)renderTab(key,done);
   else{
    const p=$(key);
    if(p)p.innerHTML='<div class="empty">'+(LANG==='en'?'Module data file data_'+esc(key)+'.js is missing. Keep data_*.js files next to this HTML.':'找不到模块数据文件 data_'+esc(key)+'.js，请把它与 HTML 放在同一目录。')+'</div>';
    if(done)done(false);
   }
  });
  return;
 }
 const view=(window.PROGRESS_VIEWS||{})[key];
 if(typeof view!=='function'){if(done)done(false);return;}
 renderedTabs.add(key);
 window.__xyRendering=true;
 try{
   view(DATA);
   const panel=document.getElementById(key);
   if(panel&&window.XY_LANG==='en')localize(panel);
   const folds=pendingFolds.get(key);
   if(folds){
     for(const [id,node] of foldKeys(panel)){
       if(!folds.has(id))continue;
       node.open=folds.get(id);
       if(node.open)node.dispatchEvent(new Event('xy-restore-open'));
     }
     pendingFolds.delete(key);
   }
 }catch(e){renderedTabs.delete(key);console.error('模块 '+key+' 渲染失败',e)}
 setTimeout(function(){window.__xyRendering=false},30);
 if(done)done(renderedTabs.has(key));
}
window.PROGRESS_RENDER_TAB=renderTab;
window.PROGRESS_GOTO=function(key,needle){
 if(!key||!(DATA.enabled||[]).includes(key))return false;
 showTab(key);
 if(!needle)return true;
 renderTab(key,function(){
  var hook=window['PROGRESS_GOTO_'+key];
  if(typeof hook==='function'&&hook(needle))return;
  progressUI.focus(document.getElementById(key));
 });
 return true;
};
renderTab(active);
// 首屏渲染后分批空闲预取其余模块数据到内存（不渲染 DOM），后续切页与全局搜索直接同步命中。
if(DATA.chunkV){
 const priority=['routine','realm','items','quest'];
 const keys=Object.keys(DATA.modules||{}).sort((a,b)=>{
  const pa=priority.includes(a)?priority.indexOf(a):99,pb=priority.includes(b)?priority.indexOf(b):99;
  return pa-pb;
 });
 let idx=0;
 const step=()=>{
  const batch=keys.slice(idx,idx+3);idx+=3;
  if(!batch.length)return;
  let left=batch.length;
  batch.forEach(k=>withModuleData(k,()=>{if(--left===0)setTimeout(step,50)}));
 };
 setTimeout(step,200);
}
"""
