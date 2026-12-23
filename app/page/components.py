"""外壳和业务页共用的可访问跳转控件。"""

COMPONENTS = r"""
const progressUI = {
  link(key, text, needle='', hint=''){
    if(!DATA.enabled.includes(key))return '';
    return `<button type="button" class="xy-link" data-xy-target="${esc(key)}" data-xy-query="${esc(needle)}">
      <span>${esc(text)}</span>${hint?`<small>${esc(hint)}</small>`:''}</button>`;
  },
  reveal(card, fallback){
    if(!card)return this.focus(fallback);
    card.open=true;
    return this.focus(card.querySelector('summary'));
  },
  focus(node){
    if(!node)return false;
    if(!node.hasAttribute('tabindex') && node.tabIndex<0)node.tabIndex=-1;
    node.focus({preventScroll:true});
    node.scrollIntoView({block:'center'});
    return true;
  }
};
document.addEventListener('click',event=>{
  const button=event.target.closest('[data-xy-target]');
  if(button)window.PROGRESS_GOTO(button.dataset.xyTarget,button.dataset.xyQuery);
});
"""
