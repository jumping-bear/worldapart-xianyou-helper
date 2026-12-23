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
      const names=new Set(provider(module));
      for(const name of names){
        if(typeof name==='string'&&name.trim())searchIndex.push({key,name,lower:name.toLowerCase()});
      }
    }
  }
  const results=searchIndex.filter(item=>item.lower.includes(query));
  const rank=item=>item.lower===query?0:item.lower.startsWith(query)?1:2;
  results.sort((a,b)=>rank(a)-rank(b)||a.name.length-b.name.length);
  const limit=12;
  const links=results.slice(0,limit).map(item=>entities.button(item.key,item.name,item.name,labels[item.key]));
  if(results.length>limit)links.push(`<small>${LANG==='en'?'Refine your search':'输入更多字缩小范围'} · ${limit}/${results.length}</small>`);
  return links.join('');
}
"""
