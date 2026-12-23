"""同一页面结构下按需更新页签。"""
INCREMENTAL = r"""
let patchLoading=false;
function applyPatch(patch){
 if(!patch||patch.base!==polledVersion||patch.version!==window.PROGRESS_VERSION)return false;
 const profile=entities.profile();
 const dirty=new Set();
 const linked=()=>['items','realm'].map(key=>{
   const home=DATA.modules.routine, source=DATA.modules[key];
   return !!home?.src&&home.src===source?.src&&home.stamp===source.stamp;
 }).join();
 const previousLinks=linked();
 for(const [key,changes] of Object.entries(patch.modules)){
   DATA.modules[key]={...DATA.modules[key],...changes};
   if(Object.keys(changes).some(field=>!['stamp','stamp_text'].includes(field)))dirty.add(key);
 }
 DATA.character=patch.character;
 DATA.warnings=patch.warnings;
 if(previousLinks!==linked())dirty.add('routine');
 if(dirty.has('realm')||dirty.has('items')||dirty.has('quest'))dirty.add('routine');
 searchIndex=null;
 const panel=$(active), y=window.scrollY;
 const selected=document.activeElement;
 const editing=selected&&panel?.contains(selected)&&selected.id;
 const selection=editing&&typeof selected.selectionStart==='number'?[selected.selectionStart,selected.selectionEnd]:null;
 const signature=node=>node.dataset.section||node.dataset.uid||node.dataset.item||node.dataset.q||node.dataset.id||node.id||node.querySelector('summary')?.textContent.trim();
 const expanded=new Map();
 if(dirty.has(active)&&panel){
   for(const node of panel.querySelectorAll('details')){
     const key=signature(node);
     if(key)expanded.set(key,node.open);
   }
 }
 for(const key of dirty){
   renderedTabs.delete(key);
   $(key)?.replaceChildren();
 }
 fillWho();
 $('warnings').innerHTML=DATA.warnings.map(esc).join('<br>');
 renderPageSource();
 if(dirty.has(active)){
   renderTab(active);
   if(!renderedTabs.has(active))return false;
   for(const node of panel.querySelectorAll('details'))if(expanded.has(signature(node)))node.open=expanded.get(signature(node));
   const input=editing&&$(editing);
   if(input){
     input.focus({preventScroll:true});
     if(selection)input.setSelectionRange(...selection);
   }
 }
 const filter=document.querySelector('.tab-filter');
 if(filter?.value)filter.oninput();
 if(profile!==entities.profile())$('xy-detail').close();
 else entities.refresh();
 window.scrollTo(0,y);
 polledVersion=patch.version;
 lastReload=Date.now();
 window.dispatchEvent(new Event('xy-synced'));
 return true;
}
function loadPatch(){
 patchLoading=true;
 const script=document.createElement('script');
 script.src='仙友助手增量.js?t='+Date.now();
 script.onload=script.onerror=()=>{
   const patch=window.XY_PATCH;
   window.XY_PATCH=null;
   script.remove();
   patchLoading=false;
   if(!pageVisible)return;
   try{if(applyPatch(patch))return}catch(error){console.warn(error)}
   reloadNow();
 };
 document.head.appendChild(script);
}
"""
