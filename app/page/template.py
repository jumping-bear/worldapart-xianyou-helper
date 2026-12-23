"""按浏览器初始化顺序组合页面；插件必须在首个页签渲染前注册。"""
from .entities import ENTITIES, ENTITY_CSS
from .components import COMPONENTS
from .search import SEARCH
from .navigation import NAVIGATION
from .sync import SYNC
from .translation import OBSERVER, TRANSLATION

HEADER = r"""<!doctype html><html lang="__LANG__"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>__TITLE__</title><style>__CSS__ __PLUGIN_CSS__ """ + ENTITY_CSS + r""" </style></head><body><div class="wrap"><h1>__HEADING__ <span class="appver">v__VER__</span><span id="id-who" class="id-char"></span><span id="webbar" class="webbar" hidden><button id="web-sync" type="button">立即同步</button><span id="web-tip"></span></span></h1><div class="sub">__SUB__</div>__CONSOLE_NOTE__<div id="warnings" class="warnings"></div><div id="page-source" class="page-source"></div><div id="save-sync-status" role="status"></div><nav id="tabs" class="tabs" aria-label="功能"></nav>__PANELS__<details class="tip"><summary>__HELP_LABEL__</summary>__TIP__</details></div><script src="仙友助手版本.js"></script><script>
const INITIAL_VERSION=__INITIAL__||window.PROGRESS_VERSION||'';const DATA=__DATA__;
// 品质档位统一在这里钳制：超出当前色阶的编号落到最高档并保持可见，不会静默继承成普通文字色。
const QUALITY_MAX=__QUALITY_MAX__,GAMBLE_QUALITY_MAX=__GAMBLE_QUALITY_MAX__;
// 高品质展示阈值集中在这里：奇遇达到 3 档起标、支线 4 档起标，避免各模块各写一个魔法数字。
const HI_QUALITY=3,HI_QUALITY_STRICT=4;
function qTier(q,max){var cap=max==null?QUALITY_MAX:max,v=parseInt(q,10);if(!isFinite(v)||v<0)return 0;return v>cap?cap:v}
function qClass(q,prefix,max){return (prefix||'q')+qTier(q,max)}
// 品质名与游戏 ITEM_QUALITY_DICT 同源；越界时和游戏一样回退成数字。
const QUALITY_NAMES=__QUALITY_NAMES__;
function qName(q){var v=parseInt(q,10);if(!isFinite(v)||v<0)return '';return QUALITY_NAMES[v]||String(v)}
"""
HTML_TEMPLATE = "".join((HEADER, TRANSLATION, COMPONENTS, SEARCH, ENTITIES, NAVIGATION, SYNC, OBSERVER, "</script></body></html>"))
