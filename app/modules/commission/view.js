(function(){
 const L=(zh,en)=>window.XY_LANG==='en'?en:zh;
 function render(data){
   const m=data.modules.commission, r=m.rows, host=$('commission');
   const labels={submit:L('待提交','Turn in'),accepted:L('已接取','Accepted'),listed:L('本期列出','Listed'),archive:L('其他记录','Other records')};
   const live=x=>x.status!=='archive';
   const groups=r.groups||[];
   const modes=[['current',L('本期与在手','Current'),live],['mine',L('已接与待交','Accepted'),x=>['submit','accepted'].includes(x.status)],
     ['all',L('全部资料','All'),()=>true],['hidden',L('隐藏流程','Hidden'),x=>x.hidden]];
   const all=groups.flatMap(g=>g.tasks);
   let mode=all.some(live)?'current':'all';
   host.innerHTML=sourceHtml(m)+`<div class="cm-tools"><input type="search" id="cm-query" placeholder="${L('搜委托、入口、目标或奖励','Search commissions, places or rewards')}"><div id="cm-tabs" class="chips"></div></div>
     <div class="sub">${L('本期列出依据存档刷新记录。接取资格以宗门职位、名额和游戏提示为准。隐藏流程仅供查阅。','Listings come from saved records. Check eligibility and limits in game. Hidden entries are for reference.')}
     ${r.unknown?L('待识别记录','Unknown records')+' '+r.unknown:''}</div><div id="cm-info"></div><div id="cm-list"></div>`;
   function card(x){
     const links=x.needs.map(n=>data.enabled.includes('items')?
       `<button class="xy-link" data-cm-item="${n.id}">${esc(n.name)} ×${n.count} ↗</button>`:esc(n.name)+' ×'+n.count).join(' ');
     return `<article><strong>${esc(x.name)}</strong> <span>${x.hidden?L('隐藏流程','Hidden'):labels[x.status]}</span>
       <div>${[...new Set([...x.goals,x.desc].filter(Boolean))].map(esc).join('<br>')}</div>${links}
       ${x.prizes.length?'<div class="sub">'+L('可能奖励','Possible rewards')+' · '+x.prizes.map(esc).join(' / ')+'</div>':''}</article>`;
   }
   function draw(){
     const q=$('cm-query').value.trim().toLowerCase();
     const keep=modes.find(a=>a[0]===mode)[2];
     $('cm-tabs').innerHTML=modes.map(([key,label,filter])=>`<button class="chip ${mode===key?'on':''}" data-mode="${key}">${label} · ${all.filter(filter).length}</button>`).join('');
     const rank=x=>Object.keys(labels).indexOf(x.status);
     const result=groups.map(g=>({title:g.title,tasks:g.tasks.filter(x=>keep(x)&&(!q||
       [g.title,x.group,x.name,x.desc,...x.goals,...x.prizes,...x.needs.map(n=>n.name)].join(' ').toLowerCase().includes(q)))
       .sort((a,b)=>rank(a)-rank(b))})).filter(g=>g.tasks.length).sort((a,b)=>rank(a.tasks[0])-rank(b.tasks[0]));
     $('cm-info').textContent=L('匹配','Matches')+' · '+result.length+L(' 组',' groups')+' / '+result.reduce((n,g)=>n+g.tasks.length,0)+L(' 条',' entries');
     const list=$('cm-list');
     list.innerHTML=result.map((g,i)=>`<details><summary>${esc(g.title)} <span>${g.tasks.length}</span></summary><div></div></details>`).join('')||`<p class="empty">${L('没有匹配记录，可切换到全部资料','No matches. Try All.')}</p>`;
     list.querySelectorAll('details').forEach((el,i)=>{
       const group=result[i], body=el.querySelector('div');
       let count=0;
       function more(){
         const next=group.tasks.slice(count,count+16);
         count+=next.length;
         body.insertAdjacentHTML('beforeend',next.map(card).join(''));
         if(count<group.tasks.length){
           const b=document.createElement('button');b.className='chip';b.textContent=L('显示更多','More');
           b.onclick=()=>{b.remove();more()};body.appendChild(b);
         }
       }
       el.ontoggle=()=>{if(el.open&&!count)more()};
       if(result.length===1||(!i&&mode!=='all'&&live(group.tasks[0])))el.open=true;
     });
   }
   $('cm-query').oninput=draw;
   $('cm-tabs').onclick=e=>{const b=e.target.closest('[data-mode]');if(b){mode=b.dataset.mode;draw()}};
   $('cm-list').onclick=e=>{const b=e.target.closest('[data-cm-item]');if(b)window.PROGRESS_GOTO('items',{source:b.dataset.cmItem})};
   window.PROGRESS_GOTO_commission=name=>{mode='all';$('cm-query').value=name;draw();return progressUI.focus($('cm-query'))};
   draw();
 }
 window.PROGRESS_VIEWS=window.PROGRESS_VIEWS||{};
 window.PROGRESS_VIEWS.commission=render;
})();
