# ---------------------------------------------------------------- 品质色阶
# 档位以游戏代码为准，不能按页面展示反推：
#   Game/LubanDatas/ItemQuality.cs       白=0 绿=1 蓝=2 紫=3 黄=4 红=5（物品类）
#   .../GambleStone/GambleStoneQualityUtility.cs  白=1 绿=2 蓝=3 紫=4 橙=5（璞石）
# 两套编号基准不同，必须分开定义，否则璞石的白色会被当成绿色。
# 新增档位只在本表追加一行：CSS 变量、档位类和前端 clamp 都会自动跟着变，
# 各模块无需改动，也不会出现「新档位没有样式、静默继承成普通文字色」。
QUALITY_COLORS = (
    ("#cfd6df", "#1a1d22", "#2b3340"),  # 0 白
    ("#9fd6a9", "#18261c", "#31543c"),  # 1 绿
    ("#82baf5", "#172330", "#2f4e69"),  # 2 蓝
    ("#c7a1ef", "#221a2e", "#4a3566"),  # 3 紫
    ("#e8c76d", "#2b2415", "#65552a"),  # 4 黄
    ("#f0a6a6", "#2e1a1a", "#6b3232"),  # 5 红
)
GAMBLE_QUALITY_COLORS = (
    ("#8b93a1", "#1a1d22", "#2b3340"),  # 0 无
    ("#e6e6e6", "#3a3a3a", "#5c5c5c"),  # 1 白
    ("#9fe5bd", "#23402f", "#3a6b4f"),  # 2 绿
    ("#9ccdf5", "#1f3547", "#315a78"),  # 3 蓝
    ("#d9b5f5", "#3a2a47", "#5c4470"),  # 4 紫
    ("#f0c987", "#45351f", "#6d552f"),  # 5 橙
)

# 品质显示名：与游戏 tbstrconfig.ITEM_QUALITY_DICT 完全一致（0=凡品 … 5=圣品）。
# 游戏本身在越界时回退成数字（AuctionEntryTextUtil.ResolveItemQualityName 的 ISIL 可见），
# 这里保持同样行为：游戏将来新增档位而本表未更新时显示数字，而不是编一个错误的名字。
QUALITY_NAMES = ("凡品", "高品", "珍品", "绝品", "仙品", "圣品")


# 外壳层设计令牌：深墨青表面、玉色选中态与暖金提示。
# 公共组件与导航共用这一组颜色。
SHELL_TOKENS = r"""
:root{
color-scheme:dark;
/* 表面 */
--bg:#0d1416;
--surface:#141e20;
--surface-alt:#122022;
--surface-sunken:#101a1c;
--surface-raised:#213335;
--surface-soft:#19282b;
--surface-track:#233538;
--surface-track-strong:#2a4143;
--input-bg:#0e191b;
--btn-bg:#1b2c2e;
--btn-border:#365052;
--btn-hover:#233a39;
--btn-border-hover:#557571;
/* 描边 */
--border:#243638;
--border-subtle:#304546;
--border-strong:#304749;
--border-raised:#294042;
/* 文字 */
--text:#e8efeb;
--text-soft:#d1e1dd;
--text-body:#bdceca;
--text-dim:#a9bfba;
--text-muted:#98b0aa;
--text-faint:#899f9b;
/* 强调 */
--accent:#4f9d7a;
--accent-bg:#1d4036;
--accent-fg:#c9f4df;
/* 语义 */
--ok:#82d7ac;
--ok-fill:#388263;
--ok-border:#375e51;
--ok-text:#a1e5c3;
--ok-bg:#172d25;
--gold:#ddbd7b;
--gold-bg:#2d281e;
--gold-border:#604e30;
--purple:#c4b5f0;
--purple-bg:#1e1a29;
--purple-border:#3c3550;
--danger-bg:#3a2126;
--danger-bg-soft:#1f1616;
--danger-border:#5c3535;
--danger-text:#f0b6b0;
--warn-text:#e0a6a0;
--info-bg:#18202b;
--info-border:#3a4658;
--info-text:#a9b7c8;
/* 强调色的强弱档：模块里反复出现的金色高亮、成功、危险、信息、正文强调都从这里取 */
--gold-strong:#e8c76d;
--gold-soft:#f0d38a;
--gold-warm:#ffc987;
--gold-line:#5a4c2a;
--ok-strong:#8fd0a9;
--ok-solid:#2f9e6b;
--ok-pale:#bfe8d3;
--danger-strong:#e88b82;
--danger-line:#6b3a44;
--info-strong:#a9dbe8;
--info-line:#2e455c;
--ink-strong:#d6dee8;
--ink:#9fb0c4;
}
"""


def _tier_rules(prefix, colors):
    """展开成「--{prefix}N 变量 + .{prefix}N 档位类」。

    档位类只负责声明 --tier-fg/-bg/-bd，具体用在哪由各模块自己的选择器决定。
    模块只消费变量、不重复声明颜色，所以新增档位不需要改任何模块。
    """
    variables, classes = [], []
    for index, (fg, bg, bd) in enumerate(colors):
        variables.append("--%s%d:%s;--%s%d-bg:%s;--%s%d-bd:%s"
                         % (prefix, index, fg, prefix, index, bg, prefix, index, bd))
        classes.append(".%s%d{--tier-fg:var(--%s%d);--tier-bg:var(--%s%d-bg);"
                       "--tier-bd:var(--%s%d-bd);color:var(--tier-fg)}"
                       % ((prefix, index) * 4))
    return variables, classes


def _quality_css():
    """品质色阶的 CSS 变量与档位类。"""
    item_vars, item_classes = _tier_rules("q", QUALITY_COLORS)
    stone_vars, stone_classes = _tier_rules("gq", GAMBLE_QUALITY_COLORS)
    # .fq / .f 是既有前缀，统一指向物品色阶，模块不必再各写一套颜色。
    alias = []
    for index in range(len(QUALITY_COLORS)):
        alias.append(".fq%d,.f%d{--tier-fg:var(--q%d);--tier-bg:var(--q%d-bg);"
                     "--tier-bd:var(--q%d-bd);color:var(--tier-fg)}"
                     % (index, index, index, index, index))
    return ":root{%s}\n%s\n%s" % (";".join(item_vars + stone_vars),
                                  "\n".join(item_classes + stone_classes),
                                  "\n".join(alias))


CSS = r"""
*{box-sizing:border-box;margin:0;padding:0}::-webkit-scrollbar{width:10px;height:10px}::-webkit-scrollbar-track{background:transparent}::-webkit-scrollbar-thumb{background:var(--border-subtle);border:2px solid var(--bg);border-radius:6px}::-webkit-scrollbar-thumb:hover{background:var(--border-strong)}::-webkit-scrollbar-corner{background:transparent}::selection{background:var(--ok-border);color:var(--text)}:focus-visible{outline:2px solid var(--accent);outline-offset:2px;border-radius:6px}body{background:var(--bg);color:var(--text);font-family:"Microsoft YaHei","PingFang SC",system-ui,sans-serif;padding:26px 20px 60px}.wrap{max-width:1180px;margin:0 auto}h1{display:flex;align-items:baseline;font-size:23px;font-weight:600;letter-spacing:.5px}.id-char{margin-left:auto;min-width:0;font-size:12px;font-weight:400;letter-spacing:0;color:var(--text-muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.sub{color:var(--text-faint);font-size:12px;line-height:1.7;margin-top:3px}.tabs{margin:8px 0 12px}
.tabs{display:block;margin:14px 0}
.tab-bar{display:flex;gap:6px;flex-wrap:wrap;align-items:center}
.tab-bar .tab{flex:0 1 auto;padding:7px 12px}
.tab-bar .tab-catalog{margin-left:auto;background:var(--surface-sunken);color:var(--text-soft)}
.tab-picker{padding:12px;margin-top:8px;border-radius:12px;background:var(--surface);border:1px solid var(--border)}
.tab-filter{display:block;width:100%;font:inherit;font-size:13px;padding:8px 12px;border-radius:8px;border:1px solid var(--border-strong);color:var(--text);background:var(--bg)}
.tab-list .tab-choice[hidden]{display:none}
.tab-picker p{font-size:13px;color:var(--text-muted)}
.wrap>.tip>summary{cursor:pointer;color:var(--text-muted);width:fit-content}
.xy-overlay .wrap>h1{font-size:16px}
.xy-overlay .wrap>.sub{display:none}
.tab-list{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,190px),1fr));gap:12px;margin-top:10px}
.tab-section{min-width:0}
.tab-section:has(.tab-choice):not(:has(.tab-choice:not([hidden]))){display:none}
.tab-section h3{color:var(--gold);font-size:13px;font-weight:600;padding:0 0 6px 4px;border-bottom:1px solid var(--border)}
.tab-section .tab-choice{margin-top:5px}
.tab svg{width:16px;height:16px;vertical-align:-3px;margin-right:6px;color:var(--text-muted)}
.tab.active svg,.tab:hover svg{color:var(--ok)}
.tab-bar .tab-catalog{color:var(--gold);border-color:var(--gold-border)}
.tab-choice .tab{border-color:transparent;padding:6px}
.tab-choice .tab:hover{border-color:var(--border-strong)}
.tab-choice .tab-pin[aria-pressed="true"]{color:var(--ok);background:var(--ok-bg)}
.chip:hover{border-color:var(--accent);color:var(--text)}
.chip-label,.source,.sub,.tip{font-size:12px}
.tab-choice{display:flex;gap:4px;min-width:0}
.tab-choice .tab{flex:1 1 auto;text-align:left}
.tab-pin{flex:0 0 auto;border:1px solid var(--border);border-radius:8px;padding:0 6px;background:var(--surface);color:var(--text-muted);cursor:pointer;font-size:12px}
.tab-pin[aria-pressed="true"]{color:var(--accent)}
.page-source{margin-top:8px}
.page-source .source{margin-bottom:0}
.page-source .source-summary{color:var(--text-body)}
.panel .source[data-page-source]{display:none}
#save-sync-status{color:var(--text-body);font-size:12px}

.tab{flex:1 1 calc((100% - 48px)/9);min-width:0;overflow:hidden;text-overflow:ellipsis;border:1px solid var(--border-strong);background:var(--surface);color:var(--text-dim);border-radius:8px;padding:7px 8px;cursor:pointer;font-size:13px;white-space:nowrap;text-align:center;transition:background .12s,color .12s,border-color .12s}
@media(max-width:880px){.tab{flex-basis:calc((100% - 30px)/6)}}
@media(max-width:640px){.tab{flex-basis:calc((100% - 18px)/4)}}.tab:hover{background:var(--btn-bg);color:var(--text-soft)}.tab.active{background:var(--accent-bg);border-color:var(--accent);color:var(--accent-fg)}.panel{display:none}.panel.active{display:block}.source{display:flex;flex-wrap:wrap;gap:1px 12px;color:var(--text-faint);font-size:12px;line-height:1.7;margin:0 0 12px}
.src-item{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.src-sep{color:var(--border-strong)}
.src-who{color:var(--text-muted)}
.src-warn{color:var(--gold)}
.src-stale{color:var(--gold)}.src-age{font-style:normal;color:var(--gold-strong);font-variant-numeric:tabular-nums}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(118px,1fr));gap:12px;margin:16px 0 22px}.card{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:13px 17px;min-width:0;transition:border-color .12s}
.card:hover{border-color:var(--border-subtle)}.card .k{color:var(--text-muted);font-size:12px}.card .v{font-size:23px;font-weight:600;margin-top:4px;font-variant-numeric:tabular-nums}.card .v span{font-size:12px;color:var(--text-muted);font-weight:400}table{width:100%;border-collapse:separate;border-spacing:0 4px}th{text-align:left;color:var(--text-faint);font-size:12px;font-weight:500;padding:0 12px;position:sticky;top:0;z-index:3;background:var(--bg);box-shadow:0 6px 8px -8px rgba(0,0,0,.75)}td{background:var(--surface-alt);padding:12px;vertical-align:middle;font-variant-numeric:tabular-nums;transition:background .12s}
tr.row:hover td{background:var(--surface-soft)}tr.row td:first-child{border-radius:12px 0 0 12px}tr.row td:last-child{border-radius:0 12px 12px 0}.who{font-size:15px;font-weight:600}.bed,.muted{color:var(--text-faint);font-size:12px;margin-top:3px}.parts{display:flex;gap:24px;flex-wrap:wrap}.part .pl{color:var(--text-dim);font-size:12px;margin-bottom:6px}.dots{display:flex;gap:4px}.dot{width:18px;height:18px;border-radius:6px;background:var(--surface-soft);display:flex;align-items:center;justify-content:center;font-size:11px;color:var(--info-border)}.dot.on{background:var(--ok-fill);color:var(--accent-fg)}.dot.miss{background:var(--danger-bg);color:var(--danger-text)}.bar{height:6px;border-radius:6px;background:var(--border);overflow:hidden;margin-top:8px}.bar i{display:block;height:100%;background:linear-gradient(90deg,var(--ok),var(--ok-solid))}.pct{font-variant-numeric:tabular-nums;font-weight:600;font-size:15px;text-align:right}.pct small{display:block;color:var(--text-faint);font-weight:400;font-size:12px;margin-top:2px}.full{color:var(--ok)}.badge{display:inline-block;margin-left:5px;padding:1px 6px;border-radius:6px;background:var(--surface-raised);color:var(--text-dim);font-size:12px;font-weight:400;vertical-align:middle}.badge.dao{background:var(--info-line);color:var(--info-strong)}.filters{display:grid;grid-template-columns:2fr repeat(4,1fr);gap:9px;margin:14px 0}.filters input,.filters select{width:100%;background:var(--surface-alt);border:1px solid var(--border-strong);border-radius:8px;color:var(--text);padding:9px 10px;font-size:12px;outline:none}.filters input:focus,.filters select:focus{border-color:var(--accent)}.filters .wide{grid-column:span 2}.result-info{color:var(--text-muted);font-size:12px;margin:10px 2px 14px}.sec-title{display:flex;align-items:baseline;gap:8px;margin:18px 2px 9px;font-size:13px;font-weight:600;color:var(--text-soft);line-height:1.4}.sec-title small{color:var(--text-faint);font-size:12px;font-weight:400}.npc{background:var(--surface-alt);border:1px solid var(--border);border-radius:12px;margin:0 0 8px;overflow:hidden;transition:border-color .12s}
.npc:hover{border-color:var(--border-strong)}.npc summary{cursor:pointer;padding:12px 14px;list-style:none;display:flex;align-items:center;gap:8px;flex-wrap:wrap}.npc summary::-webkit-details-marker{display:none}.npc summary:before{content:"›";color:var(--text-faint);font-size:20px;transform:rotate(0);transition:.15s}.npc[open] summary:before{transform:rotate(90deg)}.npc summary .location{margin-left:auto;color:var(--text-muted);font-size:12px}.slots{border-top:1px solid var(--border);padding:4px 14px 12px}.slot{padding:11px 0;border-bottom:1px solid var(--border)}.slot:last-child{border-bottom:0}.slot-head{display:flex;gap:7px;align-items:center;flex-wrap:wrap}.talent-name{font-size:14px;font-weight:600}.lock{margin-left:auto;font-size:12px;color:var(--warn-text)}.lock.on{color:var(--ok-strong)}.effect{color:var(--text-body);font-size:12px;line-height:1.7;margin-top:6px}.condition{color:var(--text-faint);font-size:12px;line-height:1.7;margin-top:4px}.q1{color:var(--ok-strong)}.q2{color:var(--purple)}.q3{color:var(--purple)}.q4{color:var(--gold-strong)}.q5{color:var(--danger-strong)}.empty{background:var(--surface);border:1px dashed var(--border-strong);border-radius:12px;padding:28px;text-align:center;color:var(--text-muted);font-size:13px}.warnings{margin:12px 0;color:var(--gold);font-size:12px;line-height:1.8}.tip{margin-top:22px;color:var(--text-faint);font-size:12px;line-height:1.9}.tip-more{margin-top:6px}.tip-more summary{cursor:pointer;color:var(--text-faint);font-size:12px;list-style:none}.tip-more summary::-webkit-details-marker{display:none}.tip-more summary:before{content:'›';display:inline-block;margin-right:6px;transition:.15s}.tip-more[open] summary:before{transform:rotate(90deg)}.tip-more div{margin-top:5px;color:var(--btn-border-hover);font-size:12px;line-height:1.8}@media(max-width:850px){.filters{grid-template-columns:repeat(2,1fr)}.filters .wide{grid-column:span 2}.parts{gap:12px}.npc summary .location{margin-left:0;width:100%}}@media(max-width:560px){body{padding:18px 10px 40px}.filters{grid-template-columns:1fr}.filters .wide{grid-column:span 1}td{padding:9px 6px}.dot{width:15px;height:15px}.cards{gap:8px}.card{min-width:130px}}
"""
CSS += r"""
.talent-group{background:var(--surface-alt);border:1px solid var(--border);border-radius:12px;margin:0 0 14px;overflow:hidden}.talent-head{padding:17px 18px}.talent-title{font-size:20px;font-weight:650;margin-right:7px}.talent-effect{color:var(--text);background:var(--surface);border-left:3px solid var(--gold-strong);border-radius:4px;font-size:14px;line-height:1.85;margin-top:12px;padding:10px 12px}.talent-extra{color:var(--text-muted);font-size:12px;line-height:1.7;margin-top:7px}.owners{border-top:1px solid var(--border-subtle);padding:9px 12px 12px}.owners-label{color:var(--text-muted);font-size:12px;margin:3px 3px 8px}.owner{background:var(--surface-sunken);margin-bottom:7px}.owner:last-child{margin-bottom:0}.owner summary{padding:11px 12px}.owner .slots{background:var(--surface-alt)}.slot.focus{background:var(--btn-bg);border-left:3px solid var(--ok);padding-left:10px}.slot.focus .talent-name{color:var(--ok-text)}mark{background:var(--gold-line);color:var(--gold-soft);border-radius:4px;padding:0 2px}.result-hint{color:var(--text-faint);font-size:12px;margin:-6px 2px 13px}@media(max-width:560px){.talent-head{padding:14px 12px}.talent-title{font-size:18px}.owners{padding:8px}.owner summary .location{width:auto;margin-left:auto}.owner .badge.hide-mobile{display:none}}
"""
CSS += r"""
.search-panel{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:15px;margin:16px 0 12px}.search-fields{display:grid;grid-template-columns:1fr 1fr;gap:14px}.search-field>span,.filter-field>span,.advanced-grid label>span{display:block;color:var(--info-text);font-size:12px;margin:0 0 7px}.search-field:first-child>span{color:var(--gold-soft)}.search-field input,.filter-field select,.advanced-grid select{width:100%;background:var(--input-bg);border:1px solid var(--border-subtle);border-radius:8px;color:var(--text);padding:11px 12px;font-size:13px;outline:none}.search-field input:focus,.filter-field select:focus,.advanced-grid select:focus{border-color:var(--btn-border-hover);box-shadow:0 0 0 2px var(--accent-bg)}.search-field input::placeholder{color:var(--btn-border-hover)}.filter-bar{display:grid;grid-template-columns:minmax(150px,1fr) minmax(190px,1.35fr) auto;align-items:end;gap:12px;margin:0 2px 14px}.filter-actions{display:flex;gap:8px}.filter-button{background:var(--btn-bg);border:1px solid var(--btn-border);border-radius:8px;color:var(--text-soft);padding:10px 14px;min-height:40px;cursor:pointer;white-space:nowrap;font-size:12px}.filter-button:hover{background:var(--btn-hover);border-color:var(--btn-border-hover)}.filter-button.primary{color:var(--gold-soft);border-color:var(--gold-border)}.filter-count{color:var(--gold-strong)}.advanced-filters{background:var(--surface);border:1px solid var(--border);border-radius:12px;margin:0 0 14px;padding:0 13px}.advanced-filters summary{cursor:pointer;list-style:none;color:var(--text-muted);font-size:12px;padding:11px 1px}.advanced-filters summary::-webkit-details-marker{display:none}.advanced-filters summary:before{content:"›";display:inline-block;margin-right:7px;transition:.15s}.advanced-filters[open] summary:before{transform:rotate(90deg)}.advanced-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;border-top:1px solid var(--border-subtle);padding:13px 0 15px}.owner summary .location{line-height:1.6;text-align:right}.category-badge{color:var(--gold)}.search-note{color:var(--btn-border-hover);font-size:12px;margin:10px 2px 0}@media(max-width:850px){.filter-bar{grid-template-columns:1fr 1fr}.filter-actions{grid-column:span 2}.advanced-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.owner summary .location{text-align:left}}@media(max-width:560px){.search-panel{padding:12px}.search-fields,.filter-bar,.advanced-grid{grid-template-columns:1fr}.filter-actions{grid-column:span 1}.filter-button{flex:1}.owner summary .location{width:100%;text-align:left}}
"""
CSS += r"""
.item-group{background:var(--surface-alt);border:1px solid var(--border);border-radius:12px;margin:0 0 14px;overflow:hidden}.item-tools{display:flex;gap:8px;align-items:center;flex-wrap:wrap;padding:11px 12px 0}.sortbtn{background:var(--btn-bg);border:1px solid var(--btn-border);border-radius:6px;color:var(--text-dim);padding:5px 11px;font-size:12px;cursor:pointer}.sortbtn:hover{background:var(--btn-hover)}.sortbtn.on{background:var(--accent-bg);border-color:var(--accent);color:var(--accent-fg)}.item-tools .meta{margin-left:auto;color:var(--text-faint);font-size:12px}.ratebar{width:62px;height:5px;border-radius:6px;background:var(--surface-track);overflow:hidden;display:inline-block;vertical-align:middle;margin-left:6px}.ratebar i{display:block;height:100%;background:var(--ok-solid)}.badge.deadly{background:var(--danger-bg);color:var(--danger-strong)}.loadmore{display:block;width:calc(100% - 24px);margin:8px 12px 12px;background:var(--btn-bg);border:1px dashed var(--btn-border);border-radius:8px;color:var(--text-dim);padding:9px;font-size:12px;cursor:pointer}.loadmore:hover{background:var(--btn-hover);color:var(--text-soft)}.steal-detail{flex-basis:100%;color:var(--text-muted);font-size:12px;line-height:1.7;margin-top:2px}.steal-detail b{color:var(--text-body);font-weight:600}.steal-detail .bad{color:var(--danger-strong)}.npc-card .slots{padding:0 14px 12px}.appver{display:inline-block;color:var(--text-muted);background:var(--surface);border:1px solid var(--border-strong);border-radius:999px;padding:2px 9px;font-size:12px;font-weight:500;vertical-align:middle;margin-left:6px;letter-spacing:0;font-variant-numeric:tabular-nums}.item-group>summary{list-style:none;cursor:pointer}.item-group>summary::-webkit-details-marker{display:none}.item-arrow{color:var(--text-faint);font-size:18px;transition:.15s;display:inline-block}.item-group[open] .item-arrow{transform:rotate(90deg)}.item-head{padding:16px 18px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}.item-title{font-size:20px;font-weight:650}.item-stat{margin-left:auto;color:var(--text-muted);font-size:12px}.owner .badge.steal{background:var(--accent-bg);color:var(--ok-text)}.owner .badge.nosteal{background:var(--surface-soft);color:var(--text-muted)}.steal-ok{color:var(--ok-strong);font-size:12px;font-weight:600}.steal-risk{color:var(--danger-strong)}.filter-bar.four{grid-template-columns:minmax(140px,1fr) minmax(165px,1.3fr) minmax(125px,1fr) auto}@media(max-width:850px){.filter-bar.four{grid-template-columns:1fr 1fr}.filter-bar.four .filter-actions{grid-column:span 2}}@media(max-width:560px){.filter-bar.four{grid-template-columns:1fr}.filter-bar.four .filter-actions{grid-column:span 1}.item-head{padding:13px 12px}.item-title{font-size:18px}.item-stat{margin-left:0;width:100%}}
.pill-grid{display:grid;grid-template-columns:minmax(0,1.15fr) minmax(0,.85fr);gap:16px;align-items:start}
.mapbox{position:relative;background:var(--bg);border:1px solid var(--border);border-radius:12px;overflow:hidden}
.mapbox canvas{display:block;width:100%;height:auto;image-rendering:pixelated}
.mapbox svg{position:absolute;inset:0;width:100%;height:100%}
.poi-dot{cursor:pointer;transition:opacity .15s}
.poi-dot.dim{opacity:.2}
.poi-dot.off{display:none}
#pillfog{display:none}
#pillherb{display:none}
.mapbox.showherb #pillherb{display:block}
.mapbox.showfog #pillfog{display:block}
.mapbox.showfog .poi-dot.unseen{opacity:0;pointer-events:none}
.pill-side{display:flex;flex-direction:column;gap:10px;min-width:0}
.chips{display:flex;gap:7px;flex-wrap:wrap}
.chip{background:transparent;border:1px solid var(--border-subtle);color:var(--text-dim);border-radius:14px;padding:5px 11px;font-size:12px;cursor:pointer;font-family:inherit}
.chip.on{background:var(--accent-bg);border-color:var(--accent);color:var(--accent-fg)}
.chip i{font-style:normal;color:var(--text-muted);margin-left:4px}
.chip-label{align-self:center;color:var(--text-muted);font-size:12px;letter-spacing:.5px}
.rec-info{display:grid;grid-template-columns:1fr 1fr;gap:3px 12px;margin-top:7px;padding-top:7px;border-top:1px solid var(--border)}
.rec-info div{color:var(--text-soft)}
.rec-info span{color:var(--text-faint);margin-right:6px;font-size:12px}
.near{display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin-top:8px;padding-top:7px;border-top:1px solid var(--border);color:var(--text-faint);font-size:12px}
.route-item{background:var(--surface-alt);border:1px solid var(--border-subtle);color:var(--text-dim);border-radius:12px;padding:3px 9px;font-size:12px;cursor:pointer;font-family:inherit}
.route-item:hover{border-color:var(--accent);color:var(--accent-fg)}
.route{display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin-top:6px;color:var(--text-dim);font-size:12px}
.route>span{color:var(--text-faint);margin-right:2px}
.route-item i{font-style:normal;color:var(--text-faint);margin-left:5px}
.pill-search{width:100%;background:var(--input-bg);border:1px solid var(--border-subtle);border-radius:8px;color:var(--text);padding:10px 12px;font-size:13px;outline:none;font-family:inherit}
.pill-list{max-height:380px;overflow:auto;border:1px solid var(--surface-track);border-radius:12px;background:var(--surface)}
.pill-item{display:flex;gap:8px;align-items:center;padding:9px 11px;border-bottom:1px solid var(--border);cursor:pointer;font-size:12px}
.pill-item:hover{background:var(--btn-bg)}
.pill-item .dotmark{width:8px;height:8px;border-radius:50%;flex:none}
.pill-item .nm{flex:1;color:var(--text-soft);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pill-item .tp{color:var(--text-faint);font-size:12px}
.pill-item.done .nm{color:var(--text-faint);text-decoration:line-through}
.pill-detail{background:var(--surface-alt);border:1px solid var(--border);border-radius:12px;padding:11px 13px;font-size:12px;line-height:1.8;color:var(--text-body);min-height:52px}
.pill-detail b{color:var(--text)}
.legend{display:flex;gap:12px;flex-wrap:wrap;color:var(--text-muted);font-size:12px}
.legend span{display:flex;align-items:center;gap:4px}
.legend i{width:8px;height:8px;border-radius:50%;display:inline-block}
@media(max-width:850px){.pill-grid{grid-template-columns:1fr}}
.manual{margin-top:14px;border:1px solid var(--surface-track);border-radius:12px;background:var(--surface);overflow:hidden}
.manual-head{display:flex;justify-content:space-between;align-items:baseline;padding:11px 13px;background:var(--surface);color:var(--text-soft);font-size:13px}
.manual-head span{color:var(--text-faint);font-size:12px;font-weight:400}
.manual-list{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:8px;padding:11px}
.manual-item{display:flex;gap:7px;align-items:center;flex-wrap:wrap;background:var(--surface-alt);border:1px solid var(--border);border-radius:8px;padding:9px 11px;font-size:12px;cursor:pointer}
.manual-item:hover{border-color:var(--accent)}
.manual-item .nm{color:var(--ink-strong);font-weight:600;margin-right:auto}
.manual-item .tag{color:var(--text-muted);font-size:12px;background:var(--surface-alt);border-radius:6px;padding:2px 6px}
.fsec{background:var(--surface);border:1px solid var(--surface-soft);border-radius:12px;padding:9px 11px 11px}
.fhead{display:flex;align-items:center;gap:8px;margin-bottom:8px}
.fhead b{color:var(--ink-strong);font-size:12px;font-weight:600}
.fhint{color:var(--text-faint);font-size:12px}
.fops{margin-left:auto;display:flex;gap:5px}
.fops button{background:var(--btn-bg);border:1px solid var(--border-subtle);color:var(--text-muted);border-radius:6px;padding:2px 8px;font-size:12px;line-height:1.6;cursor:pointer;font-family:inherit}
.fops button:hover{color:var(--accent-fg);border-color:var(--accent)}
.frow{display:flex;align-items:flex-start;gap:8px;margin-top:9px}
.frow>.chip-label{min-width:26px;padding-top:6px}
.frow .chips{flex:1;min-width:0}
.frow .fops{margin-left:0;padding-top:4px}
.chip.zero{opacity:.4}
.chip.zero.on{opacity:.75}
#pillcond.off{opacity:.4;pointer-events:none}
.pill-active{display:flex;gap:6px;flex-wrap:wrap;align-items:center;min-height:22px}
.ptag-label{color:var(--text-faint);font-size:12px}
.ptag{background:var(--btn-hover);border:1px solid var(--ok-border);color:var(--ok-pale);border-radius:12px;padding:3px 9px;font-size:12px;cursor:pointer;font-family:inherit}
.ptag b{color:var(--text-faint);font-weight:400;margin-left:5px}
.ptag:hover{border-color:var(--ok-fill)}
.ptag.clear{background:var(--btn-bg);border-color:var(--btn-border);color:var(--text-dim)}
.pill-sum{color:var(--text-muted);font-size:12px}
.pill-sum b{color:var(--text);font-weight:600}
.pill-list{max-height:430px}
.pill-item .tp{max-width:56%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:none}
.pill-group{border-bottom:1px solid var(--surface)}
.pill-group:last-child{border-bottom:0}
.pghead{position:sticky;top:0;z-index:1;display:flex;align-items:center;gap:7px;padding:7px 11px;background:var(--surface);border-bottom:1px solid var(--border)}
.pgname{color:var(--text-soft);font-size:12px;font-weight:600}
.pgcount{font-style:normal;color:var(--text-faint);font-size:12px}
.pgonly{margin-left:auto;background:var(--btn-bg);border:1px solid var(--border-subtle);color:var(--text-muted);border-radius:12px;padding:2px 8px;font-size:12px;cursor:pointer;font-family:inherit}
.pgonly:hover{color:var(--accent-fg);border-color:var(--accent)}
.pgmore{display:block;width:100%;background:var(--surface);border:0;border-top:1px dashed var(--border-subtle);color:var(--text-muted);padding:7px;font-size:12px;cursor:pointer;font-family:inherit}
.pgmore:hover{color:var(--accent-fg)}
.pill-item.focus{background:var(--btn-bg);box-shadow:inset 2px 0 0 var(--ok)}
.empty-acts{display:flex;gap:7px;flex-wrap:wrap;justify-content:center;margin-top:10px}
.pill-act{background:var(--btn-bg);border:1px solid var(--btn-border);color:var(--text-dim);border-radius:12px;padding:4px 11px;font-size:12px;cursor:pointer;font-family:inherit}
.pill-act:hover{border-color:var(--accent);color:var(--accent-fg)}
#pillring{animation:pillring 1.6s ease-in-out infinite}
@keyframes pillring{0%,100%{stroke-opacity:1}50%{stroke-opacity:.3}}
.herb-track polyline{transition:stroke-opacity .15s}
.herb-track:hover polyline{stroke-opacity:.75}
.map-tip{position:absolute;left:0;top:0;z-index:4;pointer-events:none;background:var(--bg);border:1px solid var(--info-border);border-radius:6px;padding:3px 8px;font-size:12px;line-height:1.5;color:var(--ink-strong);white-space:nowrap;transform:translate(-50%,-160%);opacity:0;transition:opacity .12s}
.map-tip.on{opacity:1}
@media(prefers-reduced-motion:reduce){#pillring{animation:none}}
"""
CSS += r"""
.forge-sec{margin:24px 0 9px;font-size:15px;font-weight:650;color:var(--ink-strong)}
.forge-sec span{color:var(--text-faint);font-size:12px;font-weight:400;margin-left:8px}
.fproto,.fart{background:var(--surface-alt);border:1px solid var(--surface-track);border-radius:12px;margin:0 0 8px;overflow:hidden}
.fproto>summary,.fart>summary{list-style:none;cursor:pointer;padding:11px 13px;display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.fproto>summary::-webkit-details-marker,.fart>summary::-webkit-details-marker{display:none}
.fproto[open]>summary,.fart[open]>summary{border-bottom:1px solid var(--surface-track)}
.fname{font-size:14px;font-weight:600;color:var(--ink-strong)}
.ftiers,.fstat{margin-left:auto;color:var(--text-dim);font-size:12px;font-variant-numeric:tabular-nums}
.fbody{padding:11px 13px 13px}
.fcols{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px}
.fcol{min-width:0}
.fcol-t{color:var(--text-faint);font-size:12px;margin-bottom:6px}
.fgrid{display:inline-grid;gap:3px}
.fcell{width:20px;height:20px;border-radius:4px;background:var(--surface-soft);display:block}
.fcell.block{background:var(--bg);border:1px dashed var(--info-border)}
.fline{color:var(--text-body);font-size:12px;line-height:1.9}
.fline b{color:var(--text);font-weight:600;margin-right:4px}
.fchips{display:inline-flex;gap:6px;flex-wrap:wrap;vertical-align:middle}
.fchip{background:var(--surface);border:1px solid var(--border-subtle);border-radius:6px;padding:2px 8px;font-size:12px;color:var(--text-body)}
.fgap{color:var(--danger-strong)}.fok{color:var(--ok-strong)}.fmat{color:var(--text-body);font-size:12px;line-height:1.7}
@media(max-width:560px){.ftiers,.fstat{margin-left:0;width:100%}}
"""

CSS += r"""
.evgroup{display:flex;align-items:center;gap:8px;margin:20px 2px 9px;color:var(--ink-strong);font-size:13px;font-weight:600}
.evgroup span{color:var(--text-faint);font-weight:400;font-size:12px}
.ev{background:var(--surface-alt);border:1px solid var(--surface-track);border-radius:12px;margin:0 0 8px;overflow:hidden}
.ev summary{cursor:pointer;padding:12px 14px;list-style:none;display:flex;align-items:center;gap:7px;flex-wrap:wrap}
.ev summary::-webkit-details-marker{display:none}
.ev summary:before{content:"›";color:var(--text-faint);font-size:20px;transition:.15s}
.ev[open] summary:before{transform:rotate(90deg)}
.evname{font-size:15px;font-weight:600}
.evloc{margin-left:auto;color:var(--text-muted);font-size:12px}
.evbody{border-top:1px solid var(--surface-track);padding:11px 14px 14px}
.evdesc{color:var(--text-body);font-size:12px;line-height:1.85}
.evline{color:var(--text-body);font-size:12px;line-height:1.9;margin-top:6px}
.evline b{color:var(--gold-soft);margin-right:7px;font-weight:600}
.eend{background:var(--bg);border:1px solid var(--info-bg);border-radius:8px;padding:10px 12px;margin-top:8px}
.eend.got{border-color:var(--accent);background:var(--surface)}
.eend-head{display:flex;align-items:center;gap:7px;flex-wrap:wrap}
.egrade{display:inline-flex;align-items:center;justify-content:center;min-width:34px;height:20px;border-radius:6px;font-size:12px;background:var(--surface-raised);color:var(--text-dim);padding:0 5px}
.egrade.g1{background:var(--accent-bg);color:var(--ok-text)}.egrade.g2{background:var(--info-line);color:var(--info-strong)}.egrade.g3{background:var(--danger-bg);color:var(--danger-strong)}
.eend-title{font-size:13px;font-weight:600}
.eend-sum{color:var(--text-dim);font-size:12px;line-height:1.75;margin-top:5px}
.eend-detail{color:var(--gold);font-size:12px;line-height:1.7;margin-top:4px}
.erewards{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-top:8px}
.erewards>b,.epath>b{flex:none;display:inline-flex;align-items:center;height:22px;padding:0 8px;border-radius:6px;background:var(--gold-bg);border:1px solid var(--gold-line);color:var(--gold-strong);font-size:12px;font-weight:600}
.efchips{flex:1;min-width:0;display:flex;gap:6px;flex-wrap:wrap}
.epath{display:flex;align-items:center;gap:7px;flex-wrap:wrap;color:var(--text-dim);font-size:12px;line-height:1.7;margin-top:8px;background:var(--surface-sunken);border:1px solid var(--info-bg);border-radius:6px;padding:6px 8px}
.ereq{display:flex;align-items:center;gap:6px;flex-wrap:wrap;color:var(--text-dim);font-size:12px;line-height:1.7;margin-top:7px;background:var(--surface-sunken);border:1px solid var(--border-subtle);border-radius:6px;padding:5px 8px}
.psteps{display:flex;align-items:center;gap:5px;flex-wrap:wrap}
.parrow{color:var(--ink);font-size:13px;font-weight:700}
.pstep{display:inline-flex;align-items:center;gap:5px;color:var(--ink-strong);background:var(--surface-soft);border-radius:6px;padding:2px 7px 2px 3px}
.pstep i{font-style:normal;display:inline-flex;align-items:center;justify-content:center;width:15px;height:15px;border-radius:50%;background:var(--info-line);color:var(--ink-strong);font-size:11px}
.efchips{display:flex;gap:6px;flex-wrap:wrap}
.efchip{display:inline-flex;align-items:center;height:22px;box-sizing:border-box;background:var(--tier-bg,var(--surface));border:1px solid var(--tier-bd,var(--border-subtle));border-radius:6px;padding:0 8px;font-size:12px;color:var(--tier-fg,var(--text-body))}
.efchip i{font-style:normal;color:var(--text-faint);margin-left:5px}
.efchip .q{font-size:11px;color:var(--text-faint);margin-left:4px}
.efchip.got{border-color:var(--accent);background:var(--ok-bg)}
.badge.ok{background:var(--accent-bg);color:var(--ok-text)}.badge.off{background:var(--surface-soft);color:var(--text-muted)}.badge.warn{background:var(--border);color:var(--gold-strong)}
.badge.loc-exact{background:var(--accent-bg);color:var(--ok-text)}.badge.loc-inferred{background:var(--surface-raised);color:var(--gold-strong)}.badge.loc-unknown{background:var(--surface-soft);color:var(--text-muted)}
.event-chips{margin:0 0 10px}
@media(max-width:560px){.evloc{margin-left:0;width:100%}.evbody{padding:10px 12px 12px}}
.charline{background:var(--surface);border:1px solid var(--surface-soft);border-radius:12px;padding:9px 13px;color:var(--text-body);font-size:12px;line-height:1.8;margin:0 0 12px}
.charline b{color:var(--text)}
.notice{background:var(--surface);border:1px solid var(--info-line);border-radius:8px;color:var(--info-text);font-size:12px;line-height:1.8;padding:8px 11px;margin:0 0 10px}
.notice b{color:var(--ink-strong)}
.notice-sub{display:block;margin-top:3px;padding-top:4px;border-top:1px solid var(--info-line);color:var(--ink);font-size:12px}

.webbar{display:inline-flex;align-items:center;gap:6px;margin-left:10px;vertical-align:middle;
 font:12px/1.4 "Microsoft YaHei",system-ui,sans-serif}
.webbar[hidden]{display:none!important}
.webbar button{background:var(--btn-bg);border:1px solid var(--ok-border);color:var(--ok-pale);border-radius:6px;
 padding:3px 10px;font-size:12px;cursor:pointer;font-family:inherit;vertical-align:middle}
.webbar button:hover{background:var(--accent-bg)}
.webbar button:disabled{opacity:.7;cursor:default}
.webbar span{color:var(--text-muted);font-size:12px;max-width:300px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;vertical-align:middle}
#xy-refresh{position:fixed;left:0;right:0;top:0;z-index:9999;display:none;align-items:center;justify-content:center;gap:9px;padding:10px 16px;background:rgba(18,23,31,.97);border-bottom:1px solid var(--info-line);color:var(--ink-strong);font-size:12px;box-shadow:0 6px 18px rgba(0,0,0,.45)}
#xy-refresh.on{display:flex}
#xy-refresh .spin{width:13px;height:13px;box-sizing:border-box;border:2px solid var(--accent);border-top-color:var(--ok-text);border-radius:50%;animation:xyspin .8s linear infinite;flex:none}
#xy-refresh .bar{position:absolute;left:0;right:0;bottom:-1px;height:2px;overflow:hidden}
#xy-refresh .bar:before{content:"";display:block;width:35%;height:100%;background:linear-gradient(90deg,transparent,var(--ok-strong),transparent);animation:xybar 1s linear infinite}
@keyframes xyspin{to{transform:rotate(360deg)}}
@keyframes xybar{0%{transform:translateX(-100%)}100%{transform:translateX(390%)}}
.card .s{color:var(--text-faint);font-size:12px;margin-top:3px}
.small{font-size:12px}
.badge.score{background:var(--btn-bg);color:var(--gold-strong)}
.reasons{display:flex;gap:6px;flex-wrap:wrap;margin:2px 0 8px}
.reason{background:var(--surface-alt);border:1px solid var(--border-subtle);border-radius:6px;padding:2px 8px;font-size:12px;color:var(--text-soft)}
.reason.use{background:var(--surface-soft);border-color:var(--info-line);color:var(--info-strong)}
.itemdesc{color:var(--text-dim);font-size:12px;line-height:1.8;margin:2px 0 8px;background:var(--input-bg);border-radius:6px;padding:7px 9px}
.itemdesc b{color:var(--text-soft);font-weight:600}
.itemselect{background:var(--surface-alt);border:1px solid var(--surface-track-strong);border-radius:8px;color:var(--text);padding:5px 9px;font-size:12px;outline:none;min-height:28px}
.itemselect:focus{border-color:var(--accent)}
.cchip{display:inline-flex;align-items:center;gap:4px;border-radius:6px;padding:2px 7px;font-size:12px;background:var(--surface-raised);color:var(--text-dim);border:1px solid var(--border-subtle);line-height:1.6}
.cchip.ok{background:var(--btn-bg);border-color:var(--accent);color:var(--ok-text)}
.cchip.bad{background:var(--bg);border-color:var(--danger-line);color:var(--danger-strong)}
.condopts{display:flex;flex-direction:column;gap:5px;margin-top:5px}
.condopt{display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.condname{color:var(--text-soft);font-size:12px;background:var(--btn-bg);border-radius:6px;padding:2px 7px;max-width:100%}
.effchip{display:inline-block;border-radius:6px;padding:2px 7px;font-size:12px;background:var(--info-bg);color:var(--ink);border:1px solid var(--info-line)}
.etree{margin-top:10px;border:1px solid var(--surface-track);border-radius:8px;background:var(--bg);overflow:hidden}
.etree>summary{cursor:pointer;padding:9px 12px;color:var(--text-dim);font-size:12px;list-style:none}
.etree>summary::-webkit-details-marker{display:none}
.etree>summary:before{content:"›";display:inline-block;margin-right:6px;transition:.15s}
.etree[open]>summary:before{transform:rotate(90deg)}
.treewrap{padding:4px 12px 12px;border-top:1px solid var(--surface-soft)}
.tnode{border-left:2px solid var(--btn-hover);padding:6px 0 2px 10px;margin-top:6px}
.ttext{color:var(--text-dim);font-size:12px;line-height:1.7;background:var(--bg);border-radius:6px;padding:5px 7px}
.topt{display:flex;align-items:center;gap:6px;flex-wrap:wrap;color:var(--text-soft);font-size:12px;margin-top:6px;background:var(--surface);border:1px solid var(--surface-soft);border-radius:6px;padding:5px 8px}
.topt b{color:var(--text);font-weight:600}
.tarrow{color:var(--ink);font-weight:700}
.topt.picked{border-color:var(--accent);background:var(--surface-alt)}
.topt.picked b{color:var(--ok-text)}
.topt.picked b:before{content:"已选 ";color:var(--ok-strong);font-size:11px}
/* 伪元素内容不走 DOM 的 localize()，英文版单独覆盖 */
html[lang="en"] .topt.picked b:before{content:"Picked "}
.tbranch{margin-left:14px;border-left:1px dashed var(--border-subtle);padding-left:8px}
.tbranch.alt{border-left-color:var(--info-border);margin-top:6px}
.talt-h{font-size:12px;color:var(--info-text);margin-bottom:3px}
.tend{color:var(--text-dim);font-size:12px;margin-top:6px;display:flex;align-items:center;gap:6px;flex-wrap:wrap;background:var(--surface-sunken);border-radius:6px;padding:5px 8px}
.tend b{color:var(--text)}
.tloop{color:var(--text-faint);font-size:12px;margin-top:5px}
.jumpbtn{background:var(--info-line);border:1px solid var(--ink);color:var(--ink-strong);border-radius:6px;padding:4px 11px;font-size:12px;cursor:pointer;font-weight:600;white-space:nowrap}
.jumpbtn:hover{background:var(--info-line);color:var(--text)}
.jumpbtn:after{content:" →"}
.ev.flash{animation:evflash 1.6s ease-out}
@keyframes evflash{0%{box-shadow:0 0 0 2px var(--ink);background:var(--surface-soft)}100%{box-shadow:0 0 0 0 transparent}}
.qgroup{display:flex;align-items:center;gap:8px;margin:20px 2px 9px;color:var(--ink-strong);font-size:13px;font-weight:600}
.qgroup .gmeta{margin-left:auto;color:var(--text-faint);font-weight:400;font-size:12px}
.qline{color:var(--text-body);font-size:12px;line-height:1.9;margin-top:6px}
.qline b{color:var(--gold-soft);margin-right:7px;font-weight:600}
.qchain{border:1px solid var(--surface-track);border-radius:12px;margin:10px 0;background:var(--bg);overflow:hidden}
.qchain>summary{display:flex;align-items:center;gap:8px;padding:11px 14px;cursor:pointer;list-style:none}
.qchain>summary::-webkit-details-marker{display:none}
.qchain>summary:hover{background:var(--surface-soft)}
.qchain[open]>summary{border-bottom:1px solid var(--surface-track)}
.qchainbody{padding:10px 14px 14px}
.qstep{border-left:2px solid var(--border-subtle);margin:7px 0 7px 6px;padding-left:12px}
.qstep>summary{display:flex;align-items:center;gap:8px;cursor:pointer;list-style:none;padding:4px 0}
.qstep>summary::-webkit-details-marker{display:none}
.qstep .stepno{width:20px;height:20px;line-height:20px;text-align:center;border-radius:50%;background:var(--surface-soft);color:var(--ink);font-size:12px;flex:none}
.qstep .evbody{padding:2px 0 6px 28px}
.qbranch{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:9px;margin:9px 0 9px 18px}
.qbranch.three{grid-template-columns:repeat(3,minmax(0,1fr))}
.qopt{border:1px solid var(--surface-track);border-radius:8px;background:var(--bg);padding:9px 11px;min-width:0}
.qopt.chosen{border-color:var(--ok-fill);background:var(--surface-alt)}
.qopt.missed{opacity:.72}
.qopt .qname{font-weight:600;color:var(--ink-strong);font-size:13px}
.qopt .rw{font-size:12px;color:var(--info-text);margin-top:5px;line-height:1.6}
.qopt .why{font-size:12px;color:var(--gold);margin-top:5px;line-height:1.6}
.qopt .qoptmeta{display:flex;gap:6px;flex-wrap:wrap;margin-top:5px}
.qchain>summary{flex-wrap:wrap}
.qsechd{display:flex;align-items:center;gap:8px;margin:16px 0 4px;font-size:12px;color:var(--ink)}
.qsechd:before{content:"";width:3px;height:11px;border-radius:4px;background:var(--accent);flex:none}
.qsechd i{margin-left:auto;font-style:normal;color:var(--text-faint)}
.qwalk .qstep{border-left-color:var(--ok-fill)}
.qstep>summary{flex-wrap:wrap}
.qstep .qact{font-size:12px;color:var(--ok-strong)}
.rwline{display:flex;gap:5px;flex-wrap:wrap;align-items:center;margin-left:2px}
.rwstone{font-size:12px;color:var(--gold-strong)}
.qitemdescs{margin:4px 0 8px;display:flex;flex-direction:column;gap:6px}
.qitemdesc{background:var(--input-bg);border:1px solid var(--surface-soft);border-radius:6px;padding:6px 9px;font-size:12px;line-height:1.7;color:var(--text-dim)}
.qitemdesc b{color:var(--text-soft);font-weight:600;margin-right:6px}
.qitemdesc .qtype{font-size:11px;color:var(--text-faint);border:1px solid var(--surface-track);border-radius:4px;padding:0 4px;margin-right:6px;white-space:nowrap}
.qitemdesc .qnum{color:var(--gold-strong);margin-left:6px}
.mutedsm{font-size:12px;color:var(--text-faint)}
.qnext{display:flex;align-items:center;gap:8px;flex-wrap:wrap;background:var(--surface-alt);border:1px solid var(--ok-border);border-radius:8px;padding:8px 11px;margin:2px 0 6px;font-size:12px;color:var(--accent-fg)}
.qnext b{color:var(--ok-strong);font-weight:600}
.qnext span{color:var(--text-muted);font-size:12px}
.qfold{border:1px dashed var(--surface-track);border-radius:8px;margin:8px 0;background:var(--bg)}
.qfold>summary{display:flex;align-items:center;gap:8px;padding:9px 11px;cursor:pointer;list-style:none;font-size:12px;color:var(--text-dim)}
.qfold>summary::-webkit-details-marker{display:none}
.qfold>summary:before{content:"›";color:var(--text-faint);font-size:16px;transition:.15s}
.qfold[open]>summary:before{transform:rotate(90deg)}
.qfold .qfoldn{color:var(--ink-strong)}
.qfold .qfoldx{margin-left:auto;color:var(--text-faint);font-size:12px;text-align:right}
.qfoldbody{padding:0 11px 8px}
.qopt .rwline{margin-top:6px}
.qfinal b{color:var(--gold-soft);font-weight:600;margin-right:2px;font-size:12px}
@media(max-width:640px){.qbranch,.qbranch.three{grid-template-columns:1fr;margin-left:0}}
@media(max-width:560px){.topt{font-size:12px}.tbranch{margin-left:6px;padding-left:6px}.epath{flex-direction:column;gap:4px}}
"""

CSS += SHELL_TOKENS
CSS += r"""
/* 键盘可达性：只用键盘聚焦时显示轮廓，鼠标点击不出现框 */
:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
/* 系统开启「减少动态效果」时，动画与过渡直接完成，避免眩晕与掉帧 */
@media (prefers-reduced-motion: reduce){
*,*:before,*:after{animation-duration:.001ms!important;animation-iteration-count:1!important;transition-duration:.001ms!important;scroll-behavior:auto!important}
}
"""
CSS += _quality_css()

CSS += r"""
.xy-link{display:inline-flex;align-items:center;justify-content:space-between;gap:8px;padding:6px 12px;
 background:var(--accent-bg);color:var(--accent-fg);border:1px solid var(--border);
 border-radius:8px;font:inherit;font-size:13px;cursor:pointer;text-align:left;overflow-wrap:anywhere}
.xy-link:hover{border-color:var(--accent)}
.xy-link small,.xy-results small{font-size:12px;color:var(--text-muted)}
.xy-results:not(:empty){display:grid;gap:6px;grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr));margin-top:8px}
.xy-results .xy-link small{flex-shrink:0}
"""
