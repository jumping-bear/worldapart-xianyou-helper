from .incremental import INCREMENTAL

SYNC = INCREMENTAL + r"""let polledVersion=INITIAL_VERSION;
let pageVisible=true,reloadTimer=null,manualUntil=0,pendingSince=0;
let lastReload=Number(sessionStorage.getItem('xy-last-reload')||0)||0;
// 刷新前记住每个页签的滚动位置，刷新后回到原处，避免“看着看着跳回顶部”。
const SCROLL_KEY='worldapart.scroll.v1';
if('scrollRestoration' in history){try{history.scrollRestoration='manual'}catch(e){}}
// 正在滚动 / 点击 / 输入时先不打断，等手停下来再刷新；最多推迟 15 秒。
let lastActive=Date.now();
['pointerdown','keydown','wheel','touchstart','scroll'].forEach(function(ev){
 window.addEventListener(ev,function(){lastActive=Date.now()},{passive:true});
});
function saveScroll(){
 try{const m=store.get(SCROLL_KEY,{})||{};m[active]=window.scrollY||window.pageYOffset||0;store.set(SCROLL_KEY,m)}catch(e){}
}
function restoreScroll(){
 let y=0;
 try{y=Number((store.get(SCROLL_KEY,{})||{})[active]||0)}catch(e){y=0}
 if(!y)return;
 const go=function(){try{window.scrollTo(0,y)}catch(e){}};
 go();setTimeout(go,80);setTimeout(go,220);setTimeout(go,500);
}
// 展开过的卡片也按摘要文字记住：刷新后不会整页收起，只留下“跳一下”的感觉。
const OPEN_KEY='worldapart.open.v1';
function saveOpen(){
 try{
  const list=[];
  document.querySelectorAll('details[open]').forEach(function(d){
   const s=d.querySelector('summary');
   const t=s?(s.textContent||'').trim().slice(0,90):'';
   if(t)list.push(t);
  });
  store.set(OPEN_KEY,{tab:active,list:list});
 }catch(e){}
}
function restoreOpen(){
 let saved=null;
 try{saved=store.get(OPEN_KEY,null)}catch(e){}
 if(!saved||saved.tab!==active||!saved.list||!saved.list.length)return;
 const set=new Set(saved.list);
 const go=function(){
  document.querySelectorAll('details').forEach(function(d){
   if(d.open)return;
   const s=d.querySelector('summary');
   const t=s?(s.textContent||'').trim().slice(0,90):'';
   if(t&&set.has(t))d.open=true;
  });
 };
 go();setTimeout(go,80);setTimeout(go,220);
}
function showRefreshing(){
 let el=document.getElementById('xy-refresh');
 if(!el){
  el=document.createElement('div');el.id='xy-refresh';
  el.innerHTML='<span class="spin"></span><span class="txt"></span><span class="bar"></span>';
  document.body.appendChild(el);
 }
 const txt=el.querySelector('.txt');
 if(txt)txt.textContent=window.XY_T?window.XY_T('数据已更新，正在刷新…'):'数据已更新，正在刷新…';
 el.classList.add('on');
}
function reloadNow(){
 saveScroll();
 saveOpen();
 lastReload=Date.now();
 try{sessionStorage.setItem('xy-last-reload',String(lastReload))}catch(e){}
 showRefreshing();
 // 留一点时间把“正在刷新”提示画出来，再做整页重建。
 setTimeout(function(){location.reload()},380);
}
// 同步时存档可能连续更新好几次：只安排一次重载。
// 手动点「立即同步」时尽快刷新；自动更新则至少间隔 6 秒，避免反复重建大页面拖慢游戏。
function scheduleReload(){
 if(reloadTimer)return;
 pendingSince=Date.now();
 const floor=Date.now()<manualUntil?1200:6000;
 const wait=Math.max(0,floor-(Date.now()-lastReload));
 reloadTimer=setTimeout(tryReload,wait);
}
function tryReload(){
 reloadTimer=null;
 // 浮窗收起时先不重建页面，等下次呼出再检查，避免在游戏过程中占用显卡和内存。
 if(!pageVisible)return;
 if(Date.now()-lastActive<900&&Date.now()-pendingSince<15000){
  reloadTimer=setTimeout(tryReload,700);return;
 }

 loadPatch();
}
function checkVersion(){
 if(!pageVisible||patchLoading||reloadTimer)return;
 const script=document.createElement('script');
 script.src='仙友助手版本.js?t='+Date.now();
 script.onload=()=>{const next=window.PROGRESS_VERSION||'';script.remove();if(next&&next!==polledVersion){scheduleReload();return}polledVersion=next||polledVersion};
 script.onerror=()=>script.remove();
 document.head.appendChild(script);
}
window.XY_HIDE=function(){pageVisible=false};
window.XY_SHOW=function(){pageVisible=true;checkVersion()};
// 覆盖窗口收起时不刷新页面；呼出后立即补一次检查。
function syncVisibility(){
 const call=window.pywebview&&window.pywebview.api&&window.pywebview.api.state;
 if(!call)return;
 try{Promise.resolve(call()).then(s=>{
   const vis=!s||s.visible!==false;
   if(vis&&!pageVisible)checkVersion();
   pageVisible=vis;
 },()=>{})}catch(e){}
}
setInterval(checkVersion,3000);
setInterval(syncVisibility,2500);
// 浮窗点「立即同步」后，接下来 10 秒每 1.5 秒查一次，数据一到就尽快刷新。
let quickUntil=0;
window.PROGRESS_CHECK_FAST=function(){quickUntil=Date.now()+10000};
// 手动同步：新数据一到就尽快刷新，不用等自动刷新的 6 秒间隔。
window.PROGRESS_MANUAL_SYNC=function(){manualUntil=Date.now()+15000;window.PROGRESS_CHECK_FAST()};
setInterval(()=>{if(Date.now()<quickUntil)checkVersion()},1500);
// 上次是同一页签的直接刷新：把展开的卡片和阅读位置接上。
restoreOpen();
restoreScroll();

/* ---- 网页版「立即同步」：通过本机回环服务通知插件马上导出 ---- */
(function(){
 const url=DATA.sync_url||'';
 const bar=$('webbar'),btn=$('web-sync'),tip=$('web-tip');
 if(!url||!bar||!btn)return;
 bar.hidden=false;
 let timer=null;
 function say(text){
   tip.textContent='';
   window.PROGRESS_SYNC_STATUS(text);
   if(timer)clearTimeout(timer);
   if(text)timer=setTimeout(function(){window.PROGRESS_SYNC_STATUS('')},15000);
 }
 let waitTimer;
 window.addEventListener('xy-synced',()=>{
   clearTimeout(waitTimer);
   btn.disabled=false;btn.textContent='立即同步';say('');
 });
 btn.onclick=function(){
   if(btn.disabled)return;
   btn.disabled=true;btn.textContent='同步中…';
   say('正在请求同步…');
   try{if(window.PROGRESS_MANUAL_SYNC)window.PROGRESS_MANUAL_SYNC()}catch(e){}
   const tag=document.createElement('script');
   tag.src=url+'?t='+Date.now();
   const done=function(ok){
     tag.remove();
     if(!btn.disabled)return;
     if(!ok){btn.disabled=false;btn.textContent='立即同步';say('同步服务没响应：请确认黑色窗口仍在运行');return}
     // 插件已收到请求：按钮保持“等待数据”，等页面真正刷新时一起消失。
     btn.textContent='等待数据…';
     say('已请求同步，插件导出后会自动刷新');
     waitTimer=setTimeout(function(){if(document.body.contains(btn)){btn.disabled=false;btn.textContent='立即同步';say('仍在等待新存档数据，请先确认游戏已保存')}},15000);
   };
   tag.onload=function(){done(true)};
   tag.onerror=function(){done(false)};
   document.head.appendChild(tag);
 };
})();

"""
