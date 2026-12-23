"""按需建立名称索引，搜索只使用启用模块的页面数据。"""

SEARCH = r"""
const searchProviders = new Map();
let searchIndex;
function registerSearch(key, provider){
  if(!DATA.enabled.includes(key))return;
  searchProviders.set(key,provider);
  searchIndex=null;
}
function searchResults(query){
  if(!query)return '';
  if(!searchIndex){
    searchIndex=[];
    for(const [key,provider] of searchProviders){
      const module=DATA.modules[key];
      if(!module)continue;
      if(typeof window!=='undefined'&&typeof window.__XY_DATA_READY__==='function'&&!window.__XY_DATA_READY__(key))continue;
      const names=new Set(provider(module));
      for(const name of names){
        if(typeof name==='string'&&name.trim())searchIndex.push({key,name,lower:name.toLowerCase()});
      }
    }
  }
  const rank=item=>item.lower===query?0:item.lower.startsWith(query)?1:2;
  const limit=12, ranked=[];
  let total=0;
  for(const item of searchIndex){
    if(!item.lower.includes(query))continue;
    total++;
    const r=rank(item), len=item.name.length;
    let pos=ranked.length;
    while(pos>0){
      const prev=ranked[pos-1];
      if(prev[1]<r||(prev[1]===r&&prev[2]<=len))break;
      pos--;
    }
    if(pos<limit){
      ranked.splice(pos,0,[item,r,len]);
      if(ranked.length>limit)ranked.pop();
    }
  }
  const links=ranked.map(entry=>{const item=entry[0];return entities.button(item.key,item.name,item.name,labels[item.key]);});
  if(total>limit)links.push(`<small>${LANG==='en'?'Refine your search':'输入更多字缩小范围'} · ${limit}/${total}</small>`);
  return links.join('');
}
"""
