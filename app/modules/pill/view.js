/* 炼丹：页面渲染（IIFE，自包含事件，导出 window.PROGRESS_VIEWS['pill']）。 */
(function(){
const PILL_COLOR={1:'var(--gold-strong)',2:'var(--danger-strong)',3:'var(--ok)',4:'var(--purple)',5:'var(--purple)',6:'var(--purple)'};
const PILL_ELEMENT=['无','金','木','水','火','土'];
const PILL_ELEMENT_COLOR=['var(--ink)','var(--gold-soft)','var(--ok)','var(--ink)','var(--danger-strong)','var(--gold)'];
const PILL_TYPES={recipe:[2],effect:[1],cleanse:[3],reward:[4],portal:[5,6]};
const PILL_ORDER=['recipe','effect','cleanse','reward','portal','other'];
// 候选功效词只作入口：全部从当前盘面实时统计，0 命中自动隐藏，不编造游戏未有的功效分类名。
const EFFECT_TERMS=['回复','气血','攻击','防御','暴击','灵力','速度','净化','伤害','灵力上限'];
const PILL_KEYWORDS=['攻击','暴击','生命','破韧','防御','速度','灵力','伤害','净化','复活','修为','灼烧','共鸣','同道','灵气'];
const PILL_FILTER_KEY='worldapart.pill.filters.v3';
const PILL_COND_KEY='worldapart.pill.cond.v1';
const PILL_SP_OPEN_KEY='worldapart.pill.spiritOpen.v1';
const PILL_SPIRIT_KEY='worldapart.pill.spirit.v1';
const PILL_SEL_KEY='worldapart.pill.sel.v1';
const PILL_DEFAULTS={types:Object.keys(PILL_TYPES),elements:['1','2','3','4','5'],tiers:[],keywords:[],q:'',hideDone:false};
let PILL_GROUPS=PILL_TYPES;
let pillFilter=Object.assign({},PILL_DEFAULTS,store.get(PILL_FILTER_KEY,{})||{});
if(!Array.isArray(pillFilter.types))pillFilter.types=PILL_DEFAULTS.types.slice();
if(!Array.isArray(pillFilter.elements))pillFilter.elements=PILL_DEFAULTS.elements.slice();
if(!Array.isArray(pillFilter.tiers))pillFilter.tiers=[];
if(!Array.isArray(pillFilter.keywords))pillFilter.keywords=[];
// 跨 initPill（同步重渲）保留的 UI 状态
const PILL_UI={keyExpanded:false,expanded:new Set()};
const L=(zh,en)=>window.XY_LANG==='en'?en:zh;
const rawSpan=s=>s?'<span data-loc="raw">'+esc(s)+'</span>':'';
const rawOr=(s,fallback)=>s?rawSpan(s):esc(fallback);
function typeLabel(k){
 const map={recipe:L('丹方','Recipe'),effect:L('丹方属性','Pill effect'),cleanse:L('减毒','Toxin cleanse'),
  reward:L('奖励','Reward'),portal:L('传送口','Portal'),other:L('其他','Other')};
 return map[k]||L('其他','Other');
}
function elemLabel(v){return PILL_ELEMENT[+v]||'';}
function elemHtml(v){return elemLabel(v)?rawSpan(elemLabel(v)):esc(L('未识别属性','Unknown attribute'));}
function poiFill(p){return p[1]===2?(PILL_ELEMENT_COLOR[p[2]]||PILL_COLOR[2]):(PILL_COLOR[p[1]]||'var(--ink)');}
function pillNameRaw(p,mp){const t=p[1];
 if(t===2){const id=(mp.pool||[])[p[5]]||'';const r=(mp.recipes||{})[id];return (r&&r.n)||''}
 if(t===1){const e=(mp.effects||{})[String(p[4])];return e?e[0]||'':''}
 if(t===4){const r=(mp.rewards||{})[String(p[8])];return r?r[0]||'':''}
 if(t===5||t===6){const pt=(mp.portals||{})[String(p[10])];return pt?pt[0]||'':''}
 return ''}
function pillName(p,mp){const raw=pillNameRaw(p,mp);if(raw)return raw;const t=p[1];
 if(t===2)return L('未识别丹方','Unknown recipe');
 if(t===1)return L('未识别属性','Unknown attribute');
 if(t===4)return L('未识别物品','Unknown item');
 if(t===5||t===6)return L('未识别传送口','Unknown portal');
 if(t===3)return L('减毒','Toxin cleanse');
 return typeLabel('other')}
function pillDesc(p,mp){
 if(p[1]===1){const e=(mp.effects||{})[String(p[4])];return e?`<span data-loc="raw">${esc(e[3]||'')}</span> · <span>${esc(L('拾取经验','Pickup exp'))} ${esc(e[4])}</span>`:''}
 if(p[1]===4){const r=(mp.rewards||{})[String(p[8])];return r?`<span data-loc="raw">${esc(r[3]||'')}</span> · <span>${esc(L('价值','Value'))} ${esc(r[4])}~${esc(r[5])}</span>`:''}
 if(p[1]>=5){const pt=(mp.portals||{})[String(p[10])];return pt?rawSpan(pt[3]):''}
 if(p[1]===3)return esc(L('拾取后削减丹毒','Reduces pill toxin when collected'));
 return ''}
function pillText(p,mp){
 if(p[1]===2){const r=(mp.recipes||{})[String((mp.pool||[])[p[5]]||'')];return r?r.d||'':''}
 if(p[1]===1){const e=(mp.effects||{})[String(p[4])];return e?((e[3]||'')+' '+(e[7]||'')):''}
 return '';
}
function portalCost(mp,cfg){
 const pt=(mp.portals||{})[String(cfg)];
 if(!pt)return '';
 const n=pt[5]||0;
 if(n<=0)return L('无需妖丹','No Monster Core');
 return pt[4]?`${pt[4]} ×${n}`:`${L('任意妖丹','Any Monster Core')} ×${n}`;
}
function portalCostHtml(mp,cfg){
 const pt=(mp.portals||{})[String(cfg)];
 if(!pt)return esc(portalCost(mp,cfg));
 const n=pt[5]||0;
 if(n<=0)return esc(L('无需妖丹','No Monster Core'));
 return (pt[4]?rawSpan(pt[4]):esc(L('任意妖丹','Any Monster Core')))+` ×${n}`;
}
// 与游戏 IndexPortal / CanPortalEndLaunch 同口径：type 5 入口、type 6 出口；
// two_way=false 只允许 5→6，禁止从出口反向启动。前端按当前盘面即时构图，旧快照也立即生效。
function computeRoutes(mp){
 const pois=mp.pois||[],comps=mp.comps||[],portals=mp.portals||{};
 const byCfg=new Map(),edges=new Map();
 pois.forEach((p,i)=>{if(p[1]===5||p[1]===6){if(!byCfg.has(p[10]))byCfg.set(p[10],[]);byCfg.get(p[10]).push(i)}});
 byCfg.forEach(idxs=>{
  const pt=portals[String(pois[idxs[0]][10])];
  const twoWay=!!(pt&&pt[2]);
  const ins=idxs.filter(i=>pois[i][1]===5),outs=idxs.filter(i=>pois[i][1]===6);
  const link=(ca,cb,step)=>{if(!edges.has(ca))edges.set(ca,[]);edges.get(ca).push([cb,step])};
  ins.forEach(a=>outs.forEach(b=>{
   const ca=comps[a],cb=comps[b];
   if(ca==null||cb==null||ca<0||cb<0||ca===cb)return;
   link(ca,cb,[pois[a][10],pois[a][6],pois[a][7],pois[b][6],pois[b][7]]);
   if(twoWay)link(cb,ca,[pois[a][10],pois[b][6],pois[b][7],pois[a][6],pois[a][7]]);
  }));
 });
 const routes={},main=mp.main;
 if(main===undefined||main===null||main<0)return routes;
 routes[main]=[];const q=[main];
 for(let h=0;h<q.length;h++){
  const cur=q[h];
  for(const [tgt,step] of (edges.get(cur)||[])){
   if(Object.prototype.hasOwnProperty.call(routes,tgt))continue;
   routes[tgt]=(routes[cur]||[]).concat([step]);q.push(tgt);
  }
 }
 return routes;
}
const PILL_HINT=`<div class="pill-hint">`+
 `<span class="hstep" style="--c:var(--gold-strong)"><i>1</i><b>${L('选丹方','Pick recipe')}</b></span><em>→</em>`+
 `<span class="hstep" style="--c:var(--danger-strong)"><i>2</i><b>${L('点地图','Click map')}</b></span><em>→</em>`+
 `<span class="hstep" style="--c:var(--ok)"><i>3</i><b>${L('看路线与妖丹','View route')}</b></span></div>`;
function legendHtml(){
 return `<div class="legend pill-legend">`+
  `<div class="lg"><span class="lg-t">${L('拾取对象','Objects')}</span>`+
   [['recipe',2],['effect',1],['cleanse',3],['reward',4],['portal',5]].map(([k,t])=>`<span><i style="background:${PILL_COLOR[t]}"></i>${typeLabel(k)}</span>`).join('')+
  `</div>`+
  `<div class="lg"><span class="lg-t">${L('五行丹方','Elements')}</span>`+
   [1,2,3,4,5].map(t=>`<span><i style="background:${PILL_ELEMENT_COLOR[t]}"></i>${rawSpan(PILL_ELEMENT[t])}</span>`).join('')+
  `</div>`+
  `<div class="lg"><span class="lg-t">${L('地形 / 遁点','Terrain / Escape')}</span>`+
   `<span><i style="background:var(--gold-border)"></i>${L('山','Mountain')}</span><span><i style="background:var(--surface-track-strong)"></i>${L('沼泽','Swamp')}</span>`+
   `<span><i style="background:var(--gold-strong)"></i>${L('灵遁落点','Escape landing')}</span></div>`+
  `</div>`;
}
function initPill(){
 const m=DATA.modules&&DATA.modules.pill;if(!m)return;const host=$('pill');if(!host)return;
 const st=m.rows||{},maps=(st.map&&st.map.maps)||[];
 if(!maps.length){host.innerHTML=sourceHtml(m)+`<div class="empty">${L('暂无炼丹盘面数据','No alchemy map data')}</div>`;return}
 const pick=parseInt(store.get('worldapart.pill.map.v1',0),10)||0;
 const mp=maps[pick>=0&&pick<maps.length?pick:0]||{};
 const cols=mp.cols||500,rowsN=mp.rows||500,ts=mp.tile_size||20,consumed=new Set(st.consumed||[]);
 mp.pois=Array.isArray(mp.pois)?mp.pois:[];mp.runs=Array.isArray(mp.runs)?mp.runs:[];
 const learned=new Set((st.manual||[]).map(r=>String(r.id)));
 const compById=new Map();mp.pois.forEach((p,i)=>compById.set(p[0],(mp.comps||[])[i]));
 const routeMap=computeRoutes(mp);
 const metaObj=m.meta||{},realmNames=metaObj.realms||{};
 const spiritPoints=(Array.isArray(metaObj.portals)?metaObj.portals:[]).filter(sp=>sp&&sp.enabled!==false);
 const spiritPos=sp=>Number(sp.x)>0&&Number(sp.y)>0;
 // 游戏新增拾取物类型时不再被筛掉，统一落到「其他」
 const extra=[...new Set(mp.pois.map(p=>p[1]).filter(t=>PILL_COLOR[t]===undefined))].sort((a,b)=>a-b);
 if(extra.length){
  PILL_GROUPS=Object.assign({},PILL_TYPES,{other:extra});
  if(!pillFilter.types.includes('other'))pillFilter.types=pillFilter.types.concat('other');
 }else{PILL_GROUPS=PILL_TYPES}
 pillFilter.types=pillFilter.types.filter(k=>PILL_GROUPS[k]);
 if(!pillFilter.types.length)pillFilter.types=Object.keys(PILL_GROUPS);
 // 统计压成一行小字，把首屏让给搜索与地图（页面体验规范 §二）
 const statLine=`<div class="pill-bar">`+
  `<span>${L('炼丹等级','Alchemy')} <b>${st.level||0}</b> ${L('级','Lv')} · ${L('经验','Exp')} ${st.exp||0}</span>`+
  `<span>${L('炉火','Furnace')} <b>${st.current_furnace||0}</b> ${L('号炉','No.')} · ${L('已解锁','Unlocked')} ${st.furnace||0}</span>`+
  `<span>${L('丹方手记','Recipes learned')} <b>${(st.manual||[]).length}</b> / ${Object.keys(mp.recipes||{}).length}</span>`+
  `<span>${L('拾取点','POIs')} <b>${mp.pois.length}</b> · ${L('已拾取','Collected')} ${consumed.size}</span>`+
  `</div>`;
 host.innerHTML=sourceHtml(m)+statLine+
  `<div class="pill-searchwrap"><input id="pillq" class="pill-search" placeholder="${L('搜丹方名或功效：回复 / 攻击 / 防御 / 生命…','Search recipe or effect…')}"><div class="effchips"><span class="chip-label">${L('按功效','By effect')}</span><span id="pilleffchips" class="efflist"></span></div><div id="pillhits" class="phits"></div></div>`+
  (maps.length>1?`<div class="chips" id="pillmaps"><span class="chip-label">${L('盘面','Map')}</span>`+
    maps.map((x,i)=>`<button class="chip${x===mp?' on':''}" data-map="${i}">${rawOr(x.name,L('盘面','Map'))}<i>${(x.pois||[]).length}</i></button>`).join('')+`</div>`:'')+
  `<div class="pill-grid"><div class="mapwrap"><div class="sec-title">${L('炼丹地图','Alchemy Map')}<small>${L('点地图上的对象看位置与路线，Alt+点击独选对象','Click an object for route; Alt+click to isolate')}</small></div><div class="mapbox${spiritOnInit()?' showspirit':''}"><canvas id="pillmap"></canvas><svg id="pillsvg" viewBox="0 0 ${cols} ${rowsN}" xmlns="http://www.w3.org/2000/svg"></svg><div class="map-tip" id="pillherbtip"></div><div class="map-tip" id="pillpoitip"></div></div>${legendHtml()}</div>`+
  `<div class="pill-side">`+
  `<div class="sec-title">${L('对象详情','Details')}<small>${L('成丹门槛、可炼次数与传送路线','Thresholds, uses and portal routes')}</small></div>`+
  `<div class="pill-detail" id="pillinfo">${PILL_HINT}</div>`+
  `<div class="fsec"><div class="fhead"><b>${L('显示对象','Show objects')}</b><span class="fhint">Alt+${L('点击 独选','click solo')}</span>`+
   `<span class="fops"><button type="button" data-op="none" data-row="types">${L('清','Clear')}</button><button type="button" data-op="all" data-row="types">${L('全','All')}</button></span></div>`+
   `<div class="chips" id="pillchips"></div></div>`+
  `<details class="fsec fsec-fold" id="pillcond"${store.get(PILL_COND_KEY,false)===true?' open':''}><summary><b>${L('筛选条件','Filters')}</b><span class="fhint">${L('五行 / 阶数 / 药效','Element / tier / effect')}</span></summary>`+
   `<div class="frow"><span class="chip-label">${L('五行','Element')}</span><div class="chips" id="pillelems"></div>`+
    `<span class="fops"><button type="button" data-op="none" data-row="elements">${L('清','Clear')}</button><button type="button" data-op="all" data-row="elements">${L('全','All')}</button></span></div>`+
   `<div class="frow"><span class="chip-label">${L('阶数','Tier')}</span><div class="chips" id="pilltiers"></div>`+
    `<span class="fops"><button type="button" data-op="none" data-row="tiers">${L('清','Clear')}</button><button type="button" data-op="all" data-row="tiers">${L('全','All')}</button></span></div>`+
   `<div class="frow"><span class="chip-label">${L('药效','Effect')}</span><div class="chips" id="pillkeys"></div>`+
    `<span class="fops"><button type="button" data-op="none" data-row="keywords">${L('清','Clear')}</button></span></div>`+
  `</details>`+
  (spiritPoints.length?`<details class="fsec fsec-fold" id="pillspiritbox"${store.get(PILL_SP_OPEN_KEY,false)===true?' open':''}><summary><b>${L('灵遁遁点','Escape points')}</b><span class="fhint">${L('直达落点 · 解锁与消耗','Landing, unlock & cost')}</span></summary><div class="sp-list">`+
   spiritPoints.map((sp,i)=>`<button type="button" class="route-item sp-btn" data-sp-idx="${i}">${rawOr(sp.name,L('未识别地点','Unknown location'))}${realmNames[String(sp.realm)]?`<em>${rawSpan(realmNames[String(sp.realm)])}</em>`:''}</button>`).join('')+
   `</div></details>`:'')+
  `<div class="fsec"><div class="fhead"><b>${L('视图','View')}</b></div><div class="chips" id="pillview"></div></div>`+
  `<div class="pill-active" id="pillactive"></div>`+
  `<div class="pill-sum" id="pillsum"></div>`+
  `<div class="pill-list" id="pilllist"></div>`+
  `</div></div>`+
  `<div class="manual"><div class="manual-head">${L('丹方手记','Recipe Manual')}<span>${L('已记录','Recorded')} ${(st.manual||[]).length} ${L('张 · 点击在盘面标记',' · click to mark on map')}</span></div><div class="manual-list" id="pillmanual"></div></div>`+
  `<div class="tip">${L('盘面为游戏内置固定地图','Fixed map')}（${cols}×${rowsN} ${L('格，每格','tiles, tile ')}${ts} ${L('单位）；带删除线的对象表示本存档已拾取过。','units). Struck-through items are already collected.')}</div>`;
 function spiritOnInit(){return store.get(PILL_SPIRIT_KEY,true)!==false}
 // 地形
 const cv=$('pillmap');cv.width=cols;cv.height=rowsN;
 const ctx=cv.getContext&&cv.getContext('2d');
 if(ctx){
  const img=ctx.createImageData(cols,rowsN);const px=img.data;
  const palette={0:[20,18,16],1:[90,74,54],2:[38,66,74]};let i=0;
  for(const [v,c] of mp.runs){const col=palette[v]||palette[0];for(let k=0;k<c&&i+3<px.length;k++){px[i]=col[0];px[i+1]=col[1];px[i+2]=col[2];px[i+3]=255;i+=4}}
  ctx.putImageData(img,0,0);
 }
 const svg=$('pillsvg'),NS='http://www.w3.org/2000/svg';
 const mapbox=cv.parentElement,side=host.querySelector('.pill-side');
 // 迷雾：未探索区域压暗，已探索的笔迹按半径揭开
 const strokes=(st.fog||{})[mp.name||'default']||[];
 let fogLayer=null;
 if(strokes.length){
  const defs=document.createElementNS(NS,'defs');
  const mask=document.createElementNS(NS,'mask');
  mask.setAttribute('id','pillfogmask');mask.setAttribute('maskUnits','userSpaceOnUse');
  mask.setAttribute('x','0');mask.setAttribute('y','0');
  mask.setAttribute('width',cols);mask.setAttribute('height',rowsN);
  const cover=document.createElementNS(NS,'rect');
  cover.setAttribute('x','0');cover.setAttribute('y','0');
  cover.setAttribute('width',cols);cover.setAttribute('height',rowsN);
  cover.setAttribute('fill','var(--bg)');mask.appendChild(cover);
  strokes.forEach(([seg,sx,sy,ex,ey,r])=>{
   if(seg){
    const line=document.createElementNS(NS,'line');
    line.setAttribute('x1',sx/ts);line.setAttribute('y1',sy/ts);
    line.setAttribute('x2',ex/ts);line.setAttribute('y2',ey/ts);
    line.setAttribute('stroke','var(--text)');line.setAttribute('stroke-width',Math.max(r*2/ts,.8));
    line.setAttribute('stroke-linecap','round');mask.appendChild(line);
   }else{
    const c=document.createElementNS(NS,'circle');
    c.setAttribute('cx',sx/ts);c.setAttribute('cy',sy/ts);
    c.setAttribute('r',Math.max(r/ts,.8));c.setAttribute('fill','var(--text)');mask.appendChild(c);
   }
  });
  defs.appendChild(mask);svg.appendChild(defs);
  fogLayer=document.createElementNS(NS,'rect');
  fogLayer.setAttribute('x','0');fogLayer.setAttribute('y','0');
  fogLayer.setAttribute('width',cols);fogLayer.setAttribute('height',rowsN);
  fogLayer.setAttribute('id','pillfog');
  fogLayer.setAttribute('fill','var(--bg)');fogLayer.setAttribute('fill-opacity','.82');
  fogLayer.setAttribute('mask','url(#pillfogmask)');
  svg.appendChild(fogLayer);
 }
 function exploredAt(x,y){
  for(let k=0;k<strokes.length;k++){
   const s=strokes[k],r=s[5];
   if(s[0]){
    const dx=s[3]-s[1],dy=s[4]-s[2],len=dx*dx+dy*dy;
    let t=len?((x-s[1])*dx+(y-s[2])*dy)/len:0;
    t=t<0?0:t>1?1:t;
    const px=s[1]+t*dx-x,py=s[2]+t*dy-y;
    if(px*px+py*py<=r*r)return true;
   }else{
    const px=x-s[1],py=y-s[2];
    if(px*px+py*py<=r*r)return true;
   }
  }
  return false;
 }
 // 药材轨迹
 const herbs=mp.herbs||{};
 const herbLayer=document.createElementNS(NS,'g');herbLayer.setAttribute('id','pillherb');
 svg.appendChild(herbLayer);
 const herbTip=$('pillherbtip'),poiTip=$('pillpoitip');
 function poiTipHtml(p){const raw=pillNameRaw(p,mp);const isPortal=p[1]===5||p[1]===6;return (raw?rawSpan(raw):esc(pillName(p,mp)))+(isPortal?` · ${portalCostHtml(mp,p[10])}`:'')}
 (mp.trajectories||[]).forEach(([hid,,,segs])=>{
  if(!segs||!segs.length)return;const pts=segs.map(s=>`${s[1]/ts},${s[2]/ts}`).join(' ');
  const herbRaw=herbs[String(hid)]||'',nameHtml=herbRaw?rawSpan(herbRaw):esc(L('未识别物品','Unknown item'));
  const group=document.createElementNS(NS,'g');group.setAttribute('class','herb-track');
  const line=document.createElementNS(NS,'polyline');line.setAttribute('points',pts);
  line.setAttribute('fill','none');line.setAttribute('stroke','var(--purple)');line.setAttribute('stroke-opacity','.28');
  line.setAttribute('stroke-width','.8');group.appendChild(line);
  const hit=document.createElementNS(NS,'polyline');hit.setAttribute('points',pts);
  hit.setAttribute('fill','none');hit.setAttribute('stroke','var(--text)');hit.setAttribute('stroke-opacity','0');
  hit.setAttribute('stroke-width','4');hit.setAttribute('pointer-events','stroke');group.appendChild(hit);
  hit.addEventListener('mouseenter',()=>{herbTip.innerHTML=nameHtml;herbTip.classList.add('on')});
  hit.addEventListener('mousemove',e=>{
   if(!herbTip||!mapbox)return;const r=mapbox.getBoundingClientRect();
   herbTip.style.left=(e.clientX-r.left)+'px';herbTip.style.top=(e.clientY-r.top)+'px';
  });
  hit.addEventListener('mouseleave',()=>herbTip.classList.remove('on'));
  herbLayer.appendChild(group)});
 // 拾取点
 const dots=[],portalHits=[];
 mp.pois.forEach(p=>{
  const isPortal=p[1]===5||p[1]===6;
  const c=document.createElementNS(NS,'circle');
  c.setAttribute('cx',p[6]/ts);c.setAttribute('cy',p[7]/ts);
  c.setAttribute('r',isPortal?3.4:(p[1]===2?2.4:1.7));
  c.setAttribute('fill',poiFill(p));
  c.setAttribute('fill-opacity',p[1]===4?'.75':'.95');
  c.setAttribute('stroke','var(--bg)');c.setAttribute('stroke-width','.4');
  c.classList.add('poi-dot');
  if(isPortal)c.classList.add('poi-portal');
  const tip=document.createElementNS(NS,'title');
  if(pillNameRaw(p,mp)){tip.setAttribute('data-loc','raw');tip.textContent=pillNameRaw(p,mp)}else tip.textContent=pillName(p,mp);
  c.appendChild(tip);
  if(consumed.has(p[0]))c.classList.add('dim');
  if(strokes.length&&!exploredAt(p[6],p[7]))c.classList.add('unseen');
  if(isPortal){
   const hit=document.createElementNS(NS,'circle');
   hit.setAttribute('cx',p[6]/ts);hit.setAttribute('cy',p[7]/ts);
   hit.setAttribute('r','8');hit.setAttribute('fill','transparent');hit.setAttribute('stroke','none');
   hit.setAttribute('pointer-events','all');hit.classList.add('poi-hit');
   hit.addEventListener('click',()=>showPoi(p,true));
   hit.addEventListener('mouseenter',()=>{if(!poiTip)return;poiTip.innerHTML=poiTipHtml(p);poiTip.classList.add('on')});
   hit.addEventListener('mousemove',e=>{
    if(!poiTip||!mapbox)return;const r=mapbox.getBoundingClientRect();
    poiTip.style.left=(e.clientX-r.left)+'px';poiTip.style.top=(e.clientY-r.top)+'px';
   });
   hit.addEventListener('mouseleave',()=>poiTip&&poiTip.classList.remove('on'));
   portalHits.push(hit);
  }else{
   c.addEventListener('click',()=>showPoi(p,true));
  }
  svg.appendChild(c);dots.push(c);
 });
 const routeLayer=document.createElementNS(NS,'g');
 routeLayer.setAttribute('id','pillroute');svg.appendChild(routeLayer);
 const ring=document.createElementNS(NS,'circle');
 ring.setAttribute('id','pillring');
 ring.setAttribute('fill','none');ring.setAttribute('stroke','var(--text)');
 ring.setAttribute('stroke-width','.9');ring.setAttribute('r','6');
 ring.style.display='none';svg.appendChild(ring);
 portalHits.forEach(h=>svg.appendChild(h));
 // 灵遁落点菱形标记（游戏 tbpillsecretportal destination_x/y）
 const spLayer=document.createElementNS(NS,'g');
 spLayer.setAttribute('id','pillsp');spLayer.setAttribute('class','sp-layer');
 spiritPoints.forEach((sp,idx)=>{
  if(!spiritPos(sp))return;
  const sx=sp.x/ts,sy=sp.y/ts;
  const d=document.createElementNS(NS,'rect');
  d.setAttribute('x',sx-2.6);d.setAttribute('y',sy-2.6);
  d.setAttribute('width',5.2);d.setAttribute('height',5.2);
  d.setAttribute('transform',`rotate(45 ${sx} ${sy})`);
  d.setAttribute('fill','var(--gold-strong)');d.setAttribute('stroke','var(--bg)');d.setAttribute('stroke-width','.6');
  d.setAttribute('class','sp-mark');d.style.cursor='pointer';
  const t=document.createElementNS(NS,'title');
   if(sp.name){t.setAttribute('data-loc','raw');t.textContent=sp.name}else t.textContent=L('灵遁落点','Escape landing');
  d.appendChild(t);
  d.addEventListener('click',e=>{if(e&&e.stopPropagation)e.stopPropagation();showSp(idx,true)});
  spLayer.appendChild(d);
 });
 svg.appendChild(spLayer);

 let spiritOn=spiritOnInit();
 function spiritPosList(){return spiritPoints.map((sp,idx)=>({sp,idx})).filter(o=>spiritPos(o.sp))}
 function saveSel(o){try{store.set(PILL_SEL_KEY,Object.assign({map:mp.name||'default'},o))}catch(e){}}
 function drawRoute(steps){
  while(routeLayer.firstChild)routeLayer.removeChild(routeLayer.firstChild);
  (steps||[]).forEach(([cfg,x1,y1,x2,y2])=>{
   const line=document.createElementNS(NS,'line');
   line.setAttribute('x1',x1/ts);line.setAttribute('y1',y1/ts);
   line.setAttribute('x2',x2/ts);line.setAttribute('y2',y2/ts);
   line.setAttribute('stroke','var(--ok)');line.setAttribute('stroke-width','1.4');
   line.setAttribute('stroke-dasharray','5 4');line.setAttribute('stroke-opacity','.9');
   routeLayer.appendChild(line);
   [[x1,y1,L('入','In')],[x2,y2,L('出','Out')]].forEach(([x,y,label])=>{
    const dot=document.createElementNS(NS,'circle');
    dot.setAttribute('cx',x/ts);dot.setAttribute('cy',y/ts);dot.setAttribute('r','5');
    dot.setAttribute('fill','var(--bg)');dot.setAttribute('fill-opacity','.65');
    dot.setAttribute('stroke','var(--ok)');dot.setAttribute('stroke-width','1.6');
    routeLayer.appendChild(dot);
    const text=document.createElementNS(NS,'text');
    text.setAttribute('x',x/ts);text.setAttribute('y',y/ts-7.5);
    text.setAttribute('fill','var(--ok)');text.setAttribute('font-size','9');
    text.setAttribute('text-anchor','middle');text.textContent=label;
    routeLayer.appendChild(text);
   });
  });
 }
 function placeRing(x,y){ring.setAttribute('cx',x/ts);ring.setAttribute('cy',y/ts);ring.style.display=''}
 function recipeInfoHtml(rec){
  if(!rec)return '';
  const tiers=(rec.g||[]).join(' / ')||'—';
  return `<div class="rec-info"><div><span>${L('丹毒上限','Toxin cap')}</span>${rec.x||0}</div>`+
   `<div><span>${L('成丹门槛','Thresholds')}</span>${tiers}</div>`+
   `<div><span>${L('灵力 / 时长','Spirit / time')}</span>${rec.s||0} / ${rec.tm||0}</div>`+
   `<div><span>${L('可炼次数','Max uses')}</span>${rec.m?rec.m:L('不限','Unlimited')}</div></div>`+
   (rec.d?`<div class="muted rec-desc" data-loc="raw">${esc(rec.d)}</div>`:'');
 }
 function nearestSpiritHtml(p){
  const pts=spiritPosList();
  if(!pts.length)return '';
  pts.sort((a,b)=>Math.hypot(a.sp.x-p[6],a.sp.y-p[7])-Math.hypot(b.sp.x-p[6],b.sp.y-p[7]));
  const top=pts.slice(0,2);
  return `<div class="route sp-near"><span>${L('灵遁直达','Escape')}</span>`+top.map(({sp,idx})=>{
   const dist=Math.round(Math.hypot(sp.x-p[6],sp.y-p[7])/ts);
   return `<button type="button" class="route-item sp-near-btn" data-sp-open="${idx}" title="${esc(L('查看遁点解锁与消耗','View escape point'))}">${rawSpan(sp.name)}<em> · ${L('约','~')} ${dist} ${L('格','tiles')}</em></button>`;
  }).join('')+`</div>`;
 }
 function showPoi(p,user){
  const isRecipe=p[1]===2;
  const rid=isRecipe?String((mp.pool||[])[p[5]]||''):'';
  const rec=isRecipe?(mp.recipes||{})[rid]:null;
  const tags=[esc(typeLabel(typeKey(p[1])))];
  if(isRecipe&&rec){if(PILL_ELEMENT[rec.e])tags.push(rawSpan(PILL_ELEMENT[rec.e]));tags.push(`<span>${esc(rec.t||0)} ${esc(L('阶','tier'))}</span>`)}
  else if(p[1]<=3&&p[2]){if(elemLabel(p[2]))tags.push(rawSpan(elemLabel(p[2])));if(p[3])tags.push(`<span>${esc(p[3])} ${esc(L('阶','tier'))}</span>`)}
  if(isRecipe&&rec)tags.push(esc(learned.has(rid)?L('已学会','Learned'):L('未学会','Unlearned')));
  if(consumed.has(p[0]))tags.push(esc(L('已拾取','Collected')));
  if(p[1]===4){const r=(mp.rewards||{})[String(p[8])];if(r&&typeof qName==='function'){const q=qName(r[2]);if(q)tags.push(esc(q))}}
  let html=`<div class="detail-head"><i class="dh-dot" style="background:${poiFill(p)}"></i>`+
   `<div class="dh-title"><b>${rawOr(pillNameRaw(p,mp),pillName(p,mp))}</b><span class="muted">${tags.filter(Boolean).map(t=>`<span>${t}</span>`).join(' · ')}</span></div></div>`+
   `<div class="dh-meta">${L('坐标','Coord')} ${Math.round(p[6])}, ${Math.round(p[7])}</div>`;
  if(rec){
   html+=recipeInfoHtml(rec)+nearestSpiritHtml(p);
  }else if(p[1]===1&&(mp.effects||{})[String(p[4])]){
   const eff=mp.effects[String(p[4])];
   if(eff[7])html+=`<div class="rec-info"><div><span>${L('主属性','Main stat')}</span>${rawSpan(eff[7])}</div>`+
    `<div><span>${L('数值','Value')}</span>${esc(eff[6])}</div></div>`;
   if(eff[3])html+=`<div class="muted rec-desc" data-loc="raw">${esc(eff[3])}</div>`;
  }else if(p[1]===4){
   const r=(mp.rewards||{})[String(p[8])];
   if(r){if(r[3])html+=`<div class="muted rec-desc" data-loc="raw">${esc(r[3])}</div>`;
    html+=`<div class="dh-meta">${L('价值范围','Value')} ${esc(r[4])}~${esc(r[5])}</div>`}
    else if(pillDesc(p,mp))html+=`<div class="muted rec-desc">${pillDesc(p,mp)}</div>`;
  }
  const comp=compById.has(p[0])?compById.get(p[0]):-1;
  const steps=routeMap[String(comp)]||[];
  if(mp.main!==undefined&&comp>=0){
   if(comp===mp.main){
    html+=`<div class="route"><span>${L('传送','Route')}</span>${L('无需传送，与你出发的区域连通','Connected to starting area')}</div>`;
   }else if(steps.length){
    html+=`<div class="route route-steps"><span class="route-head">${L('传送','Portals')} ${steps.length} ${L('段 · 每步点击可在图上标出入口',' steps · click to mark entry')}</span>`+
     steps.map(([cfg,x1,y1,x2,y2],idx)=>{
      const pt=(mp.portals||{})[String(cfg)]||[];
      const cost=(pt[5]||0)>0;
      return `<button type="button" class="route-item" data-ring-x="${x1}" data-ring-y="${y1}">`+
       `<b class="ri-step">${idx+1}</b>`+
       `<span class="ri-name">${rawOr(pt[0],L('未识别传送口','Unknown portal'))}</span>`+
       `<i class="ri-coord">${Math.round(x1)},${Math.round(y1)}→${Math.round(x2)},${Math.round(y2)}</i>`+
       `<em class="ri-cost ${cost?'has':'free'}">${portalCostHtml(mp,cfg)}</em>`+
       `</button>`;
     }).join('')+`</div>`;
   }else{
    html+=`<div class="route"><span>${L('传送','Route')}</span>${L('这一片没有可用传送路线，暂时过不去','No portal route reaches this area')}</div>`;
   }
  }
  if(p[1]===5||p[1]===6){
   const pt=(mp.portals||{})[String(p[10])];
   const twoWay=!!(pt&&pt[2]);
   const mode=twoWay?L('双向传送 · 此端可作入口','Two-way · can launch here'):
    (p[1]===5?L('单向入口 · 传往出口','One-way entry → exit'):L('单向出口 · 不能从此反向传送','One-way exit · cannot launch'));
   html+=`<div class="portal-cost"><span>${mode}</span>`+
    `<em class="ri-cost ${pt&&(pt[5]||0)>0?'has':'free'}">${portalCostHtml(mp,p[10])}</em></div>`;
   const other=mp.pois.find(q=>(q[1]===5||q[1]===6)&&q[10]===p[10]&&q[1]!==p[1]);
   if(other)html+=`<div class="route"><span>${p[1]===5?L('出口位置','Exit at'):L('入口位置','Entry at')}</span>`+
    `<span>${Math.round(other[6])},${Math.round(other[7])}</span>`+
    `<button type="button" class="route-item" data-ring-x="${other[6]}" data-ring-y="${other[7]}">${L('定位','Locate')}</button></div>`;
  }
  $('pillinfo').innerHTML=html;
  drawRoute(comp>=0&&comp!==mp.main?steps:[]);
  placeRing(p[6],p[7]);
  markSelected(p[0]);
  if(user)saveSel({kind:'poi',id:p[0]});
 }
 function showSp(idx,user){
  const sp=spiritPoints[idx];if(!sp)return;
  const hasPos=spiritPos(sp);
  spiritOn=true;mapbox.classList.add('showspirit');renderView();
  const realmTag=realmNames[String(sp.realm)]?`<span class="muted">${rawSpan(realmNames[String(sp.realm)])}</span>`:'';
  let html=`<div class="detail-head"><i class="dh-dot" style="background:var(--gold-strong)"></i>`+
   `<div class="dh-title"><b>${rawOr(sp.name,L('未识别地点','Unknown location'))}</b><span class="muted">${L('丹境灵遁遁点','Spirit escape point')}</span>${realmTag}</div></div>`;
  if(hasPos){
   html+=`<div class="dh-meta">${L('落点坐标','Landing')} ${Math.round(sp.x)}, ${Math.round(sp.y)} `+
    `<button type="button" class="route-item" data-ring-x="${sp.x}" data-ring-y="${sp.y}">${L('图上标记','Mark on map')}</button></div>`;
  }
  if(sp.condition)html+=`<div class="sp-cond" data-loc="raw">${esc(sp.condition)}</div>`;
  else if(sp.hint)html+=`<div class="sp-cond" data-loc="raw">${esc(sp.hint)}</div>`;
  if(sp.cost)html+=`<div class="route"><span>${L('灵遁消耗','Cost')}</span>${rawSpan(sp.cost.name)}<em> ×${sp.cost.count||0}</em></div>`;
  if(sp.desc)html+=`<div class="muted rec-desc" data-loc="raw">${esc(sp.desc)}</div>`;
  const mentions=(sp.mentions||[]).filter(mt=>mt&&mt.name);
  if(mentions.length){
   html+=`<div class="sp-mentions"><span class="muted">${L('附近丹方','Nearby recipes')}</span><div class="sp-mention-list">`+mentions.map(mt=>{
    const rid=mt.recipe_id==null?'':String(mt.recipe_id);
    if(rid&&recipePoi[rid])return `<button type="button" class="route-item" data-rec-poi="${esc(rid)}">${rawSpan(mt.name)}</button>`;
    if(rid&&(mp.recipes||{})[rid])return `<button type="button" class="route-item" data-rec-card="${esc(rid)}">${rawSpan(mt.name)}</button>`;
    return `<span class="tag" data-loc="raw">${esc(mt.name)}</span>`;
   }).join('')+`</div></div>`;
  }
  $('pillinfo').innerHTML=html;
  drawRoute([]);
  if(hasPos)placeRing(sp.x,sp.y);else ring.style.display='none';
  markSelected(null);
  if(user)saveSel({kind:'sp',id:sp.id,idx});
 }
 function showRecCard(rid,rec,user){
  if(!rec)return;
  const tags=[esc(L('丹方','Recipe'))];
  if(PILL_ELEMENT[rec.e])tags.push(rawSpan(PILL_ELEMENT[rec.e]));
  if(rec.t)tags.push(`<span>${esc(rec.t)} ${esc(L('阶','tier'))}</span>`);
  tags.push(esc(learned.has(String(rid))?L('已学会','Learned'):L('未学会','Unlearned')));
  let html=`<div class="detail-head"><i class="dh-dot" style="background:${PILL_ELEMENT_COLOR[rec.e]||PILL_COLOR[2]}"></i>`+
   `<div class="dh-title"><b>${rawOr(rec.n,L('未识别丹方','Unknown recipe'))}</b><span class="muted">${tags.map(t=>`<span>${t}</span>`).join(' · ')}</span></div></div>`+
   recipeInfoHtml(rec)+`<div class="route"><span>${L('位置','Location')}</span>${L('当前盘面没有这张丹方的固定拾取点','No fixed POI for this recipe on this map')}</div>`;
  $('pillinfo').innerHTML=html;
  drawRoute([]);ring.style.display='none';markSelected(null);
  if(user)saveSel({kind:'rec',id:String(rid)});
 }
 $('pillinfo').onclick=e=>{
  const ringBtn=e.target.closest('[data-ring-x]');
  if(ringBtn){placeRing(+ringBtn.dataset.ringX,+ringBtn.dataset.ringY);return}
  const spOpen=e.target.closest('[data-sp-open]');
  if(spOpen){showSp(+spOpen.dataset.spOpen,true);return}
  const recPoi=e.target.closest('[data-rec-poi]');
  if(recPoi){const p=recipePoi[recPoi.dataset.recPoi];if(p)showPoi(p,true);return}
  const recCard=e.target.closest('[data-rec-card]');
  if(recCard){const rid=recCard.dataset.recCard;showRecCard(rid,(mp.recipes||{})[rid],true)}
 };
 // 筛选与列表
 const chips=$('pillchips'),elems=$('pillelems'),tierBox=$('pilltiers'),keys=$('pillkeys'),viewBox=$('pillview');
 const allElems=[...new Set(mp.pois.filter(p=>p[1]===1||p[1]===2).map(p=>p[2]).filter(Boolean).map(String))].sort((a,b)=>a-b);
 if(!allElems.length)allElems.push('1','2','3','4','5');
 const tierValues=[...new Set(mp.pois.filter(p=>p[1]===1||p[1]===2).map(p=>p[3]).filter(t=>t>0))].sort((a,b)=>a-b);
 const allTypes=()=>Object.keys(PILL_GROUPS);
 pillFilter.elements=pillFilter.elements.map(String).filter(v=>allElems.includes(v));
 if(!pillFilter.elements.length)pillFilter.elements=allElems.slice();
 pillFilter.tiers=pillFilter.tiers.map(String).filter(t=>tierValues.includes(+t));
 if(!pillFilter.tiers.length)pillFilter.tiers=tierValues.map(String);
 pillFilter.keywords=pillFilter.keywords.filter(k=>PILL_KEYWORDS.includes(k));
 const recipePoi={};const mapRecipeIds=new Set();
 mp.pois.forEach(p=>{if(p[1]===2){const rid=String((mp.pool||[])[p[5]]||'');if(rid){if(!recipePoi[rid])recipePoi[rid]=p;mapRecipeIds.add(rid)}}});
 const extraRecipes=Object.keys(mp.recipes||{}).filter(rid=>!mapRecipeIds.has(String(rid))).map(rid=>({rid:String(rid),rec:mp.recipes[rid]}));
 let fogOn=fogLayer?store.get('worldapart.pill.fog.v1',false)===true:false;
 if(fogLayer)mapbox.classList.toggle('showfog',fogOn);
 mapbox.classList.toggle('showherb',herbOnInit());
 function herbOnInit(){return store.get('worldapart.pill.herbs.v1',false)===true}
 let herbOn=herbOnInit();
 mapbox.classList.toggle('showspirit',spiritOn);
 function saveFilter(){
  store.set(PILL_FILTER_KEY,{types:pillFilter.types,elements:pillFilter.elements,
   tiers:pillFilter.tiers,keywords:pillFilter.keywords,q:pillFilter.q,hideDone:pillFilter.hideDone});
 }
 function typeKey(t){for(const k in PILL_GROUPS)if(PILL_GROUPS[k].includes(t))return k;return 'other'}
 function typeSelected(p){return pillFilter.types.some(k=>(PILL_GROUPS[k]||[]).includes(p[1]))}
 function isDone(p){return p[1]===2?learned.has(String((mp.pool||[])[p[5]]||'')):consumed.has(p[0])}
 function passBase(p,skip){
  if(p[1]===1||p[1]===2){
   if(skip!=='elements'&&p[2]>0&&!pillFilter.elements.includes(String(p[2])))return false;
   if(skip!=='tiers'&&!pillFilter.tiers.includes(String(p[3])))return false;
   if(skip!=='keywords'&&pillFilter.keywords.length){
    const text=pillText(p,mp);
    if(!pillFilter.keywords.some(k=>text.includes(k)))return false;
   }
  }
  if(pillFilter.hideDone&&consumed.has(p[0]))return false;
  if(skip!=='q'){
   const q=pillFilter.q.trim();
   if(q&&!(pillName(p,mp).includes(q)||pillText(p,mp).includes(q)))return false;
  }
  return true;
 }
 function countsByType(){
  const out={};allTypes().forEach(k=>out[k]=0);
  mp.pois.forEach(p=>{
   if(!passBase(p,''))return;
   for(const k in PILL_GROUPS){if(PILL_GROUPS[k].includes(p[1])){out[k]++;break}}
  });
  return out;
 }
 function countsByElement(){
  const out={};
  mp.pois.forEach(p=>{
   if((p[1]!==1&&p[1]!==2)||!typeSelected(p)||!p[2]||!passBase(p,'elements'))return;
   out[p[2]]=(out[p[2]]||0)+1;
  });
  return out;
 }
 function countsByTier(){
  const out={};
  mp.pois.forEach(p=>{
   if((p[1]!==1&&p[1]!==2)||!typeSelected(p)||!passBase(p,'tiers'))return;
   out[p[3]]=(out[p[3]]||0)+1;
  });
  return out;
 }
 function countsByKeyword(){
  const out={};
  mp.pois.forEach(p=>{
   if((p[1]!==1&&p[1]!==2)||!typeSelected(p)||!passBase(p,'keywords'))return;
   const text=pillText(p,mp);if(!text)return;
   PILL_KEYWORDS.forEach(k=>{if(text.includes(k))out[k]=(out[k]||0)+1});
  });
  return out;
 }
 function renderEffChips(){
  const box=$('pilleffchips');if(!box)return;
  const poolTerms=[...new Set(EFFECT_TERMS.concat(PILL_KEYWORDS,
   Object.values(mp.effects||{}).map(e=>e&&e[7]).filter(Boolean)))];
  const matched=poolTerms.map(term=>{
   let count=0;
   mp.pois.forEach(p=>{
    if(!typeSelected(p)||!passBase(p,'q'))return;
    if(pillName(p,mp).includes(term)||pillText(p,mp).includes(term))count++;
   });
   return {term,count};
  }).filter(o=>o.count>0);
  matched.sort((a,b)=>{const ia=EFFECT_TERMS.indexOf(a.term),ib=EFFECT_TERMS.indexOf(b.term);
   if(ia>=0||ib>=0)return (ia<0?999:ia)-(ib<0?999:ib);
   return b.count-a.count});
  box.innerHTML=matched.slice(0,10).map(o=>
   `<button type="button" class="chip${pillFilter.q.trim()===o.term?' on':''}" data-eff="${esc(o.term)}">${rawSpan(o.term)}<i>${o.count}</i></button>`).join('')||
   `<span class="fhint">${L('暂无功效词','No effect terms')}</span>`;
 }
 function renderTypes(){
  const counts=countsByType();
  chips.innerHTML=allTypes().map(k=>{
   const n=counts[k]||0;
   return `<button class="chip${pillFilter.types.includes(k)?' on':''}${n?'':' zero'}" data-chip="${k}">${esc(typeLabel(k))}<i>${n}</i></button>`;
  }).join('');
 }
 function renderElems(){
  const counts=countsByElement();
  elems.innerHTML=allElems.map(v=>{
   const n=counts[v]||0;
   return `<button class="chip${pillFilter.elements.includes(v)?' on':''}${n?'':' zero'}" data-elem="${v}">${elemHtml(v)}<i>${n}</i></button>`;
  }).join('');
 }
 function renderTiers(){
  const counts=countsByTier();
  tierBox.innerHTML=tierValues.length?tierValues.map(t=>{
   const n=counts[t]||0;
   return `<button class="chip${pillFilter.tiers.includes(String(t))?' on':''}${n?'':' zero'}" data-tier="${t}">${t} ${L('阶','tier')}<i>${n}</i></button>`;
  }).join(''):`<span class="fhint">${L('当前盘面没有阶数','No tier data')}</span>`;
 }
 function renderKeys(){
  const counts=countsByKeyword();
  const positive=PILL_KEYWORDS.filter(k=>counts[k]).sort((a,b)=>counts[b]-counts[a]);
  const pinned=pillFilter.keywords.filter(k=>!positive.includes(k));
  const shown=PILL_UI.keyExpanded?positive.concat(pinned):[...new Set([...positive.slice(0,8),...pinned])];
  const total=new Set(positive.concat(pinned)).size;
  keys.innerHTML=shown.map(k=>
   `<button class="chip${pillFilter.keywords.includes(k)?' on':''}" data-key="${k}">${rawSpan(k)}<i>${counts[k]||0}</i></button>`).join('')+
   (total>8?`<button class="chip more" data-op="more" data-row="keywords">${PILL_UI.keyExpanded?L('收起','Less'):L('更多','More')+' '+total}</button>`:'');
 }
 function renderView(){
  viewBox.innerHTML=(fogLayer?`<button class="chip${fogOn?' on':''}" data-view="fog">${L('迷雾','Fog')}</button>`:'')+
   `<button class="chip${herbOn?' on':''}" data-view="herb">${L('药材路线','Herb tracks')}</button>`+
   (spiritPoints.some(spiritPos)?`<button class="chip${spiritOn?' on':''}" data-view="spirit">${L('灵遁落点','Escape marks')}</button>`:'')+
   `<button class="chip${pillFilter.hideDone?' on':''}" data-view="done">${L('隐藏已拾取','Hide collected')}</button>`;
 }
 function renderCond(){
  const el=$('pillcond');if(el)el.classList.toggle('off',!(pillFilter.types.includes('recipe')||pillFilter.types.includes('effect')));
 }
 function renderActive(){
  const tags=[];
  if(pillFilter.types.length!==allTypes().length)
   pillFilter.types.forEach(k=>tags.push(['types',k,esc(typeLabel(k))]));
  if(pillFilter.elements.length!==allElems.length)
   pillFilter.elements.forEach(v=>tags.push(['elements',v,elemHtml(v)]));
  if(pillFilter.tiers.length!==tierValues.length)
   pillFilter.tiers.forEach(t=>tags.push(['tiers',t,`${t} ${esc(L('阶','tier'))}`]));
  pillFilter.keywords.forEach(k=>tags.push(['keywords',k,rawSpan(k)]));
  if(pillFilter.q.trim())tags.push(['q','hidden',`${esc(L('搜索：','Search: '))}<span data-loc="raw">${esc(pillFilter.q.trim())}</span>`]);
  if(pillFilter.hideDone)tags.push(['done','hidden',esc(L('隐藏已拾取','Hide collected'))]);
  if(herbOn)tags.push(['herb','hidden',esc(L('药材路线','Herb tracks'))]);
  if(fogOn)tags.push(['fog','hidden',esc(L('迷雾','Fog'))]);
  $('pillactive').innerHTML=tags.length?
   '<span class="ptag-label">'+esc(L('已选','Active'))+'</span>'+tags.map(([row,v,label])=>
    `<button class="ptag" data-tagrow="${row}" data-tagval="${esc(v)}">${label}<b>×</b></button>`).join('')+
    `<button class="ptag clear" data-tagrow="all">${esc(L('清空','Clear'))}</button>`
   :`<span class="ptag-label">${esc(L('未设筛选，显示全部拾取点','Showing all POIs'))}</span>`;
 }
 function itemHtml(p){
  const isRecipe=p[1]===2,rid=isRecipe?String((mp.pool||[])[p[5]]||''):'';
  const parts=[];
  if(isRecipe){if(elemLabel(p[2]))parts.push(rawSpan(elemLabel(p[2])));parts.push(`<span>${p[3]||0} ${esc(L('阶','tier'))}</span>`);if(learned.has(rid))parts.push(`<span>${esc(L('已学会','learned'))}</span>`)}
  else if(p[1]===1){const e=(mp.effects||{})[String(p[4])];parts.push(e&&e[7]?rawSpan(e[7]):esc(typeLabel('effect')));if(p[3])parts.push(`<span>${p[3]} ${esc(L('阶','tier'))}</span>`)}
  else if(p[1]===4){const r=(mp.rewards||{})[String(p[8])];parts.push(esc(typeLabel('reward')));if(r&&typeof qName==='function'&&qName(r[2]))parts.push(`<span>${esc(qName(r[2]))}</span>`)}
  else if(p[1]===5||p[1]===6)parts.push(`${esc(typeLabel('portal'))} ${portalCostHtml(mp,p[10])}`);
  else parts.push(esc(typeLabel(typeKey(p[1]))));
  const comp=compById.has(p[0])?compById.get(p[0]):-1;
  if(p[1]!==5&&p[1]!==6&&mp.main!==undefined&&comp>=0&&comp!==mp.main&&!(routeMap[String(comp)]||[]).length)parts.push(`<span>${esc(L('不可直达','No route'))}</span>`);
  return `<div class="pill-item${isDone(p)?' done':''}" data-id="${p[0]}">`+
   `<i class="dotmark" style="background:${poiFill(p)}"></i>`+
   `<span class="nm"${pillNameRaw(p,mp)?' data-loc="raw"':''}>${esc(pillName(p,mp))}</span><span class="tp">${parts.join(' · ')}</span></div>`;
 }
 function renderList(matched){
  const picked=matched.filter(p=>consumed.has(p[0])).length;
  $('pillsum').innerHTML=`${L('结果','Results')} <b>${matched.length}</b> ${L('项 · 已拾取',' · collected ')}${picked} ${L('项','')}`;
  if(!matched.length){
   const acts=[];
   if(pillFilter.tiers.length<tierValues.length)acts.push(`<button type="button" class="pill-act" data-relax="tiers">${L('放宽到全部阶数','All tiers')}</button>`);
   if(pillFilter.keywords.length)acts.push(`<button type="button" class="pill-act" data-relax="keywords">${L('清空药效','Clear effects')}</button>`);
   if(pillFilter.elements.length!==allElems.length)acts.push(`<button type="button" class="pill-act" data-relax="elements">${L('恢复全部五行','All elements')}</button>`);
   if(pillFilter.q.trim())acts.push(`<button type="button" class="pill-act" data-relax="q">${L('清空搜索','Clear search')}</button>`);
   if(pillFilter.hideDone)acts.push(`<button type="button" class="pill-act" data-relax="done">${L('显示已拾取','Show collected')}</button>`);
   acts.push(`<button type="button" class="pill-act" data-relax="all">${L('清空全部筛选','Reset all')}</button>`);
   $('pilllist').innerHTML=`<div class="empty" style="margin:0;border:0">${L('没有符合条件的拾取点','No matching POIs')}<div class="empty-acts">`+acts.join('')+'</div></div>';
   return;
  }
  const groups={};matched.forEach(p=>{const k=typeKey(p[1]);(groups[k]=groups[k]||[]).push(p)});
  const keysNow=PILL_ORDER.filter(k=>groups[k]);
  const single=keysNow.length===1;
  $('pilllist').innerHTML=keysNow.map(k=>{
   const list=k==='recipe'?groups[k].slice().sort((a,b)=>(b[3]||0)-(a[3]||0)):groups[k];
   const limit=PILL_UI.expanded.has(k)?list.length:60;
   return `<div class="pill-group"><div class="pghead"><span class="pgname">${esc(typeLabel(k))}</span>`+
    `<i class="pgcount">${list.length}</i>`+
    (single?'':`<button type="button" class="pgonly" data-only="${k}">${L('只看这类','Only this')}</button>`)+'</div>'+
    list.slice(0,limit).map(itemHtml).join('')+
    (list.length>limit?`<button type="button" class="pgmore" data-expand="${k}">${L('展开全部','Expand all')} ${list.length}</button>`:'')+
    '</div>';
  }).join('');
 }
 function markSelected(id){
  if(document.querySelectorAll)document.querySelectorAll('#pilllist .pill-item.focus').forEach(n=>n.classList.remove('focus'));
  if(id==null||!document.querySelector)return;
  const node=document.querySelector('#pilllist .pill-item[data-id="'+id+'"]');
  if(node)node.classList.add('focus');
 }
 function resetAll(){
  pillFilter.types=allTypes();pillFilter.elements=allElems.slice();
  pillFilter.tiers=tierValues.map(String);pillFilter.keywords=[];pillFilter.q='';pillFilter.hideDone=false;
  $('pillq').value='';
 }
 function applyOp(row,op){
  if(op==='more'){PILL_UI.keyExpanded=!PILL_UI.keyExpanded;renderKeys();return}
  if(row==='types')pillFilter.types=op==='all'?allTypes():[];
  else if(row==='elements')pillFilter.elements=op==='all'?allElems.slice():[];
  else if(row==='tiers')pillFilter.tiers=op==='all'?tierValues.map(String):[];
  else if(row==='keywords')pillFilter.keywords=[];
  applyFilter();
 }
 function removeTag(row,val){
  if(row==='all')resetAll();
  else if(row==='q'){pillFilter.q='';$('pillq').value=''}
  else if(row==='done')pillFilter.hideDone=false;
  else if(row==='fog'){fogOn=false;if(fogLayer)mapbox.classList.remove('showfog');store.set('worldapart.pill.fog.v1',false)}
  else if(row==='herb'){herbOn=false;mapbox.classList.remove('showherb');store.set('worldapart.pill.herbs.v1',false)}
  else if(row==='types')pillFilter.types=pillFilter.types.filter(x=>x!==val);
  else if(row==='elements')pillFilter.elements=pillFilter.elements.filter(x=>x!==val);
  else if(row==='tiers')pillFilter.tiers=pillFilter.tiers.filter(x=>x!==val);
  else if(row==='keywords')pillFilter.keywords=pillFilter.keywords.filter(x=>x!==val);
  applyFilter();
 }
 function relaxFilter(kind){
  if(kind==='all')resetAll();
  else if(kind==='tiers')pillFilter.tiers=tierValues.map(String);
  else if(kind==='keywords')pillFilter.keywords=[];
  else if(kind==='elements')pillFilter.elements=allElems.slice();
  else if(kind==='q'){pillFilter.q='';$('pillq').value=''}
  else if(kind==='done')pillFilter.hideDone=false;
  applyFilter();
 }
 side.addEventListener('click',e=>{
  const op=e.target.closest('[data-op]');
  if(op){applyOp(op.dataset.row,op.dataset.op);return}
  const view=e.target.closest('[data-view]');
  if(view){
   if(view.dataset.view==='fog'&&fogLayer){
    fogOn=!fogOn;mapbox.classList.toggle('showfog',fogOn);
    store.set('worldapart.pill.fog.v1',fogOn);renderView();renderActive();return;
   }
   if(view.dataset.view==='herb'){
    herbOn=!herbOn;mapbox.classList.toggle('showherb',herbOn);
    store.set('worldapart.pill.herbs.v1',herbOn);renderView();renderActive();return;
   }
   if(view.dataset.view==='spirit'){
    spiritOn=!spiritOn;mapbox.classList.toggle('showspirit',spiritOn);
    store.set(PILL_SPIRIT_KEY,spiritOn);renderView();return;
   }
   if(view.dataset.view==='done'){pillFilter.hideDone=!pillFilter.hideDone;applyFilter();return}
  }
  const spBtn=e.target.closest('[data-sp-idx]');
  if(spBtn){showSp(+spBtn.dataset.spIdx,true);return}
  const tag=e.target.closest('[data-tagrow]');
  if(tag){removeTag(tag.dataset.tagrow,tag.dataset.tagval);return}
  const relax=e.target.closest('[data-relax]');
  if(relax){relaxFilter(relax.dataset.relax);return}
  const only=e.target.closest('[data-only]');
  if(only){pillFilter.types=[only.dataset.only];applyFilter();return}
  const more=e.target.closest('[data-expand]');
  if(more){PILL_UI.expanded.add(more.dataset.expand);applyFilter();return}
  const item=e.target.closest('[data-id]');
  if(item&&item.classList.contains('pill-item')){
   const p=mp.pois.find(x=>String(x[0])===item.dataset.id);
   if(p)showPoi(p,true);
   return;
  }
  const btn=e.target.closest('.chip');if(!btn)return;
  if(btn.dataset.chip!==undefined){
   const key=btn.dataset.chip;
   pillFilter.types=e.altKey?[key]:(pillFilter.types.includes(key)?pillFilter.types.filter(x=>x!==key):pillFilter.types.concat(key));
   applyFilter();return;
  }
  if(btn.dataset.elem!==undefined){
   const v=btn.dataset.elem;
   pillFilter.elements=e.altKey?[v]:(pillFilter.elements.includes(v)?pillFilter.elements.filter(x=>x!==v):pillFilter.elements.concat(v));
   applyFilter();return;
  }
  if(btn.dataset.tier!==undefined){
   const t=btn.dataset.tier;
   pillFilter.tiers=e.altKey?[t]:(pillFilter.tiers.includes(t)?pillFilter.tiers.filter(x=>x!==t):pillFilter.tiers.concat(t));
   applyFilter();return;
  }
  if(btn.dataset.key!==undefined){
   const k=btn.dataset.key;
   pillFilter.keywords=e.altKey?[k]:(pillFilter.keywords.includes(k)?pillFilter.keywords.filter(x=>x!==k):pillFilter.keywords.concat(k));
   applyFilter();return;
  }
 });
 const condBox=$('pillcond');
 if(condBox)condBox.addEventListener('toggle',()=>{store.set(PILL_COND_KEY,!!condBox.open)});
 const spBox=$('pillspiritbox');
 if(spBox)spBox.addEventListener('toggle',()=>{store.set(PILL_SP_OPEN_KEY,!!spBox.open)});
 const mapChips=$('pillmaps');
 if(mapChips)mapChips.onclick=e=>{
  const btn=e.target.closest('[data-map]');if(!btn)return;
  store.set('worldapart.pill.map.v1',+btn.dataset.map);store.set(PILL_SEL_KEY,null);initPill();
 };
  function bindDebouncedInput(input,handler){
   if(!input)return;
   let timer=null;
   input.oninput=function(ev){
    if(timer){clearTimeout(timer);timer=null}
    if(ev&&ev.isTrusted===true)timer=setTimeout(()=>{timer=null;handler({target:input})},120);
    else handler(ev&&ev.target?ev:{target:input});
   };
  }
  $('pillq').value=pillFilter.q||'';
  bindDebouncedInput($('pillq'),e=>{hitsDismissed=false;pillFilter.q=e.target.value;applyFilter()});
 // 功效词按钮事件委托（每次渲染功效 chip 数量会随筛选变化）
 const effWrap=host.querySelector('.effchips');
 if(effWrap)effWrap.addEventListener('click',e=>{
  const btn=e.target.closest('[data-eff]');if(!btn)return;
  const term=btn.dataset.eff;
  hitsDismissed=false;
  pillFilter.q=pillFilter.q.trim()===term?'':term;
  $('pillq').value=pillFilter.q;applyFilter();
 });
 // 搜索命中列表：丹方本体排最前，丹方属性/奖励等附属点排后；点击只定位详情，0 页面滚动。
 let hitItems=[],hitsDismissed=false;
 function renderHits(){
  const box=$('pillhits');if(!box)return;
  const q=pillFilter.q.trim();
  hitItems=[];
  if(!q||hitsDismissed){box.innerHTML='';box.classList.remove('on');return}
  const nameFirst=(a,b)=>{const am=pillName(a,mp).includes(q)?0:1,bm=pillName(b,mp).includes(q)?0:1;return am-bm||(b[3]||0)-(a[3]||0)};
  const pois=mp.pois.filter(p=>typeSelected(p)&&passBase(p,''));
  const recPois=pois.filter(p=>p[1]===2).sort(nameFirst);
  const otherPois=pois.filter(p=>p[1]!==2).sort(nameFirst);
  const items=[...recPois.map(p=>({p})),...otherPois.map(p=>({p}))];
  if(pillFilter.types.includes('recipe')){
   for(const {rid,rec} of extraRecipes){
    if(!rec)continue;
    if(pillFilter.hideDone)continue;
    if(rec.e>0&&!pillFilter.elements.includes(String(rec.e)))continue;
    if(rec.t>0&&!pillFilter.tiers.includes(String(rec.t)))continue;
    if(pillFilter.keywords.length&&!pillFilter.keywords.some(k=>(rec.d||'').includes(k)))continue;
    if(!((rec.n||'').includes(q)||(rec.d||'').includes(q)))continue;
    // 非盘面固定点的丹方排在盘面丹方之后、属性点之前
    items.splice(recPois.length,0,{rid,rec});
   }
  }
  hitItems=items.slice(0,24);
  if(!hitItems.length){box.innerHTML=`<div class="phit phit-none">${L('没有匹配的丹方或拾取点','No matching recipes or POIs')}</div>`;box.classList.add('on');return}
  box.innerHTML=hitItems.map((it,i)=>{
   if(it.p){
    const p=it.p,comp=compById.has(p[0])?compById.get(p[0]):-1;
    const steps=routeMap[String(comp)]||[];
    const go=(comp>=0&&comp===mp.main)?L('无需传送','Connected'):(steps.length?L('传送 ','Portals ')+steps.length:L('无直达','No route'));
    const rid=p[1]===2?String((mp.pool||[])[p[5]]||''):'';
    const flags=[consumed.has(p[0])?L('已拾取','Collected'):(p[1]===2&&learned.has(rid)?L('已学会','Learned'):'')].filter(Boolean).join(' · ');
    return `<button type="button" class="phit" data-hit="${i}"><i class="phit-dot" style="background:${poiFill(p)}"></i>`+
     `<b>${rawOr(pillNameRaw(p,mp),pillName(p,mp))}</b><span>${Math.round(p[6])}, ${Math.round(p[7])}</span>`+
     `${go?`<em>${esc(go)}</em>`:''}${flags?`<em class="phit-flag">${esc(flags)}</em>`:''}</button>`;
   }
   return `<button type="button" class="phit" data-hit="${i}"><i class="phit-dot" style="background:${PILL_COLOR[2]}"></i>`+
    `<b>${rawOr(it.rec.n,L('未识别丹方','Unknown recipe'))}</b><em>${L('盘面无固定点','No fixed map POI')}</em></button>`;
  }).join('')+(items.length>hitItems.length?`<div class="phit-more">${L('其余命中见下方分类列表','More matches in list below')}</div>`:'');
  box.classList.add('on');
 }
 $('pillhits').onclick=e=>{
  const btn=e.target.closest('[data-hit]');if(!btn)return;
  const it=hitItems[+btn.dataset.hit];if(!it)return;
  hitsDismissed=true;
  const box=$('pillhits');if(box){box.innerHTML='';box.classList.remove('on')}
  if(it.p)showPoi(it.p,true);else showRecCard(it.rid,it.rec,true);
 };
 function applyFilter(){
  const matched=[];
  mp.pois.forEach((p,idx)=>{
   const ok=typeSelected(p)&&passBase(p,'');
   if(dots[idx])dots[idx].classList.toggle('off',!ok);
   if(ok)matched.push(p);
  });
  renderTypes();renderElems();renderTiers();renderKeys();renderEffChips();renderView();renderCond();renderActive();
  renderList(matched);
  renderHits();
  saveFilter();
 }
 applyFilter();
 // 恢复上次选中的对象（同步后保持详情/路线/选中环不丢）；无记录时展示默认示例。
 const savedSel=store.get(PILL_SEL_KEY,null);
 let restored=false;
 if(savedSel&&savedSel.map===(mp.name||'default')){
  if(savedSel.kind==='poi'){
   const p=mp.pois.find(x=>String(x[0])===String(savedSel.id));
   if(p){showPoi(p,false);restored=true}
  }else if(savedSel.kind==='sp'){
   const idx=savedSel.idx!=null&&spiritPoints[savedSel.idx]?savedSel.idx:spiritPoints.findIndex(sp=>sp.id===savedSel.id);
   if(idx>=0){showSp(idx,false);restored=true}
  }else if(savedSel.kind==='rec'){
   const rid=String(savedSel.id),rec=(mp.recipes||{})[rid];
   if(recipePoi[rid]){showPoi(recipePoi[rid],false);restored=true}
   else if(rec){showRecCard(rid,rec,false);restored=true}
  }
 }
 if(!restored){
  let best=null,score=-1;
  mp.pois.forEach(p=>{
   if(p[1]!==2)return;
   const comp=compById.has(p[0])?compById.get(p[0]):-1;
   if(mp.main===undefined||comp<0||comp===mp.main)return;
   const r2=String((mp.pool||[])[p[5]]||'');
   const r=(mp.recipes||{})[r2]||{};
   const s=((r.d||'').includes('攻击')?100:0)+((r.t||0)*10);
   if(s>score){score=s;best=p}
  });
  if(!best)best=mp.pois.find(p=>p[1]===2);
  if(best)showPoi(best,false);
 }
 // 丹方手记
 const manual=st.manual||[];
 $('pillmanual').innerHTML=manual.length?manual.map(r=>{
  const rinfo=(mp.recipes||{})[String(r.id)];
  const elemTxt=PILL_ELEMENT[r.element]||'';
  return `<div class="manual-item" data-recipe="${esc(String(r.id))}">`+
   `<span class="nm">${r.name&&r.name!=='未识别丹方'?rawSpan(r.name):esc(L('未识别丹方','Unknown recipe'))}</span>`+
   `<span class="tag">${elemTxt?rawSpan(elemTxt):''}${r.tier?`<span> · ${r.tier} ${esc(L('阶','tier'))}</span>`:''}</span>`+
   `<span class="tag">${r.grade} ${esc(L('品','grade'))}</span><span class="tag">${esc(L('丹毒','Toxin'))} ${r.toxin}</span>`+
   `<span class="tag">${L('药效','Effects')} ${(r.effects||[]).length}</span></div>`;
 }).join(''):`<div class="empty" style="margin:0;border:0">${L('暂无丹方手记记录','No recipe manual entries yet')}</div>`;
 $('pillmanual').onclick=e=>{
  const it=e.target.closest('[data-recipe]');if(!it)return;
  const p=recipePoi[it.dataset.recipe];
  if(p)showPoi(p,true);
  else{const rid=it.dataset.recipe,rec=(mp.recipes||{})[rid];if(rec)showRecCard(rid,rec,true);
   else $('pillinfo').innerHTML=`<div class="muted">${L('未识别丹方在当前盘面没有拾取点','Unknown recipe has no POI on this map')}</div>`}
 };
}
window.PROGRESS_VIEWS=window.PROGRESS_VIEWS||{};
window.PROGRESS_VIEWS['pill']=initPill;
})();
