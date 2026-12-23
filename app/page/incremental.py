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
    if(typeof window.__XY_ON_PATCH__==='function')window.__XY_ON_PATCH__(key,changes);
    if(Object.keys(changes).some(field=>!['stamp','stamp_text'].includes(field)))dirty.add(key);
  }
 DATA.character=patch.character;
 DATA.warnings=patch.warnings;
 if(previousLinks!==linked())dirty.add('routine');
 if(dirty.has('realm')||dirty.has('items')||dirty.has('quest'))dirty.add('routine');
 searchIndex=null;
 const panel=$(active), y=window.scrollY;
 const selected=document.activeElement;
 const editing=selected&&panel?.contains(selected)&&selected.id?selected.id:null;
 const isInput=selected&&(selected.tagName==='INPUT'||selected.tagName==='TEXTAREA');
 const editValue=isInput?selected.value:null;
 const inputIndex=(!editing&&isInput)?Array.from(panel.querySelectorAll('input')).indexOf(selected):-1;
 const selection=isInput&&typeof selected.selectionStart==='number'?[selected.selectionStart,selected.selectionEnd]:null;
 const sameProfile=profile===entities.profile();
 if(!sameProfile)pendingFolds.clear();
 for(const key of dirty)invalidateTab(key,sameProfile);
 fillWho();
 $('warnings').innerHTML=DATA.warnings.map(esc).join('<br>');
 renderPageSource();
 if(dirty.has(active)){
   renderTab(active);
   if(!renderedTabs.has(active)){
     // 极早到达的补丁落在尚未加载完成的页签上：数据就绪后会自动渲染，不做整页刷新。
     if(window.__XY_DATA_READY__&&!window.__XY_DATA_READY__(active))return true;
     return false;
   }
   let input=editing?$(editing):null;
   if(!input&&inputIndex>=0){
     const all=panel.querySelectorAll('input');
     if(all[inputIndex])input=all[inputIndex];
   }
   if(input){
     // 正在输入的搜索框若在折叠 details 内，先展开再聚焦；补回未落库的值并触发过滤。
     let fold=input.closest('details');
     while(fold){fold.open=true;fold=fold.parentElement?fold.parentElement.closest('details'):null;}
     if(editValue!==null&&input.value!==editValue){
       input.value=editValue;
       input.dispatchEvent(new Event('input',{bubbles:true}));
     }
     input.focus({preventScroll:true});
     if(selection&&typeof input.setSelectionRange==='function'){
       try{input.setSelectionRange(...selection)}catch(e){}
     }
   }
 }
 const filter=document.querySelector('.tab-filter');
 if(filter?.value)filter.oninput();
 if(!sameProfile)$('xy-detail').close();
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
