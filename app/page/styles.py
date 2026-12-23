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


# 外壳层设计令牌：先与现有取值 1:1 对应（视觉零变化），
# 后续收敛取值、再做深浅主题时只需要覆盖这里，页面和模块都不用动。
SHELL_TOKENS = r"""
:root{
color-scheme:dark;
/* 表面 */
--bg:#0e1014;
--surface:#171a21;
--surface-alt:#15181f;
--surface-sunken:#141920;
--surface-raised:#242a34;
--surface-soft:#171d27;
--surface-track:#232833;
--surface-track-strong:#29303c;
--input-bg:#10141a;
--btn-bg:#1b222c;
--btn-border:#35404f;
--btn-hover:#25303d;
--btn-border-hover:#526175;
/* 描边 */
--border:#232833;
--border-subtle:#2b3340;
--border-strong:#29303c;
--border-raised:#242a34;
/* 文字 */
--text:#e8eaed;
--text-soft:#c9d3e0;
--text-body:#b4bdca;
--text-dim:#9aa3b2;
--text-muted:#8b93a1;
--text-faint:#778292;
/* 强调 */
--accent:#3d735b;
--accent-bg:#263b34;
--accent-fg:#c9f5dd;
/* 语义 */
--ok:#3ddc84;
--ok-fill:#2f7d54;
--ok-border:#2f5b47;
--ok-text:#8ee6b3;
--ok-bg:#16261d;
--gold:#e0c37a;
--gold-bg:#241f16;
--gold-border:#4a3d27;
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
*{box-sizing:border-box;margin:0;padding:0}::-webkit-scrollbar{width:10px;height:10px}::-webkit-scrollbar-track{background:transparent}::-webkit-scrollbar-thumb{background:#2b3340;border:2px solid var(--bg);border-radius:6px}::-webkit-scrollbar-thumb:hover{background:#3a4657}::-webkit-scrollbar-corner{background:transparent}::selection{background:#2f5b45;color:#e8eaed}:focus-visible{outline:2px solid var(--accent);outline-offset:2px;border-radius:6px}body{background:var(--bg);color:var(--text);font-family:"Microsoft YaHei","PingFang SC",system-ui,sans-serif;padding:26px 20px 60px}.wrap{max-width:1180px;margin:0 auto}h1{display:flex;align-items:baseline;font-size:23px;font-weight:600;letter-spacing:.5px}.id-char{margin-left:auto;min-width:0;font-size:12px;font-weight:400;letter-spacing:0;color:var(--text-muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.sub{color:var(--text-faint);font-size:11px;line-height:1.7;margin-top:3px}.tabs{margin:8px 0 12px}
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
.tab-list{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,180px),1fr));gap:6px;margin-top:8px}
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
@media(max-width:640px){.tab{flex-basis:calc((100% - 18px)/4)}}.tab:hover{background:var(--btn-bg);color:var(--text-soft)}.tab.active{background:var(--accent-bg);border-color:var(--accent);color:var(--accent-fg)}.panel{display:none}.panel.active{display:block}.source{display:flex;flex-wrap:wrap;gap:1px 12px;color:var(--text-faint);font-size:11px;line-height:1.7;margin:0 0 12px}
.src-item{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.src-sep{color:var(--border-strong)}
.src-who{color:var(--text-muted)}
.src-warn{color:var(--gold)}
.src-stale{color:var(--gold)}.src-age{font-style:normal;color:var(--gold-strong);font-variant-numeric:tabular-nums}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(118px,1fr));gap:12px;margin:16px 0 22px}.card{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:13px 17px;min-width:0;transition:border-color .12s}
.card:hover{border-color:var(--border-subtle)}.card .k{color:var(--text-muted);font-size:12px}.card .v{font-size:20px;font-weight:600;margin-top:4px;font-variant-numeric:tabular-nums}.card .v span{font-size:12px;color:var(--text-muted);font-weight:400}table{width:100%;border-collapse:separate;border-spacing:0 4px}th{text-align:left;color:var(--text-faint);font-size:12px;font-weight:500;padding:0 12px;position:sticky;top:0;z-index:3;background:var(--bg);box-shadow:0 6px 8px -8px rgba(0,0,0,.75)}td{background:var(--surface-alt);padding:12px;vertical-align:middle;font-variant-numeric:tabular-nums;transition:background .12s}
tr.row:hover td{background:var(--surface-soft)}tr.row td:first-child{border-radius:12px 0 0 12px}tr.row td:last-child{border-radius:0 12px 12px 0}.who{font-size:15px;font-weight:600}.bed,.muted{color:var(--text-faint);font-size:12px;margin-top:3px}.parts{display:flex;gap:24px;flex-wrap:wrap}.part .pl{color:var(--text-dim);font-size:12px;margin-bottom:6px}.dots{display:flex;gap:4px}.dot{width:18px;height:18px;border-radius:6px;background:#252b36;display:flex;align-items:center;justify-content:center;font-size:10px;color:#5d6675}.dot.on{background:var(--ok-fill);color:var(--accent-fg)}.dot.miss{background:var(--danger-bg);color:var(--danger-text)}.bar{height:6px;border-radius:6px;background:var(--border);overflow:hidden;margin-top:8px}.bar i{display:block;height:100%;background:linear-gradient(90deg,#3ddc84,#2f9e6b)}.pct{font-variant-numeric:tabular-nums;font-weight:600;font-size:15px;text-align:right}.pct small{display:block;color:#7d8593;font-weight:400;font-size:11px;margin-top:2px}.full{color:var(--ok)}.badge{display:inline-block;margin-left:5px;padding:1px 6px;border-radius:6px;background:var(--surface-raised);color:var(--text-dim);font-size:11px;font-weight:400;vertical-align:middle}.badge.dao{background:#27374a;color:#b9d9ff}.filters{display:grid;grid-template-columns:2fr repeat(4,1fr);gap:9px;margin:14px 0}.filters input,.filters select{width:100%;background:var(--surface-alt);border:1px solid var(--border-strong);border-radius:8px;color:var(--text);padding:9px 10px;font-size:12px;outline:none}.filters input:focus,.filters select:focus{border-color:#527c69}.filters .wide{grid-column:span 2}.result-info{color:var(--text-muted);font-size:12px;margin:10px 2px 14px}.sec-title{display:flex;align-items:baseline;gap:8px;margin:18px 2px 9px;font-size:13px;font-weight:600;color:var(--text-soft);line-height:1.4}.sec-title small{color:var(--text-faint);font-size:11px;font-weight:400}.npc{background:var(--surface-alt);border:1px solid var(--border);border-radius:12px;margin:0 0 8px;overflow:hidden;transition:border-color .12s}
.npc:hover{border-color:var(--border-strong)}.npc summary{cursor:pointer;padding:12px 14px;list-style:none;display:flex;align-items:center;gap:8px;flex-wrap:wrap}.npc summary::-webkit-details-marker{display:none}.npc summary:before{content:"›";color:var(--text-faint);font-size:20px;transform:rotate(0);transition:.15s}.npc[open] summary:before{transform:rotate(90deg)}.npc summary .location{margin-left:auto;color:var(--text-muted);font-size:12px}.slots{border-top:1px solid var(--border);padding:4px 14px 12px}.slot{padding:11px 0;border-bottom:1px solid var(--border)}.slot:last-child{border-bottom:0}.slot-head{display:flex;gap:7px;align-items:center;flex-wrap:wrap}.talent-name{font-size:14px;font-weight:600}.lock{margin-left:auto;font-size:11px;color:#b98289}.lock.on{color:#6edda2}.effect{color:#b4bdca;font-size:12px;line-height:1.7;margin-top:6px}.condition{color:#7d8593;font-size:11px;line-height:1.7;margin-top:4px}.q1{color:#9fd6a9}.q2{color:#82baf5}.q3{color:#c7a1ef}.q4{color:#e8c76d}.q5{color:#e88b82}.empty{background:#171a21;border:1px dashed #303846;border-radius:12px;padding:28px;text-align:center;color:#8b93a1;font-size:13px}.warnings{margin:12px 0;color:#c9a976;font-size:12px;line-height:1.8}.tip{margin-top:22px;color:#6f7787;font-size:12px;line-height:1.9}.tip-more{margin-top:6px}.tip-more summary{cursor:pointer;color:#6f7787;font-size:11px;list-style:none}.tip-more summary::-webkit-details-marker{display:none}.tip-more summary:before{content:'›';display:inline-block;margin-right:6px;transition:.15s}.tip-more[open] summary:before{transform:rotate(90deg)}.tip-more div{margin-top:5px;color:#5f6773;font-size:11px;line-height:1.8}@media(max-width:850px){.filters{grid-template-columns:repeat(2,1fr)}.filters .wide{grid-column:span 2}.parts{gap:12px}.npc summary .location{margin-left:0;width:100%}}@media(max-width:560px){body{padding:18px 10px 40px}.filters{grid-template-columns:1fr}.filters .wide{grid-column:span 1}td{padding:9px 6px}.dot{width:15px;height:15px}.cards{gap:8px}.card{min-width:130px}}
"""
CSS += r"""
.talent-group{background:#15181f;border:1px solid #293140;border-radius:12px;margin:0 0 14px;overflow:hidden}.talent-head{padding:17px 18px}.talent-title{font-size:20px;font-weight:650;margin-right:7px}.talent-effect{color:#e0e6ed;background:#1b2029;border-left:3px solid #d4b45f;border-radius:4px;font-size:14px;line-height:1.85;margin-top:12px;padding:10px 12px}.talent-extra{color:#8f99a8;font-size:12px;line-height:1.7;margin-top:7px}.owners{border-top:1px solid #252c37;padding:9px 12px 12px}.owners-label{color:#8b93a1;font-size:11px;margin:3px 3px 8px}.owner{background:#11151b;margin-bottom:7px}.owner:last-child{margin-bottom:0}.owner summary{padding:11px 12px}.owner .slots{background:#15181f}.slot.focus{background:#1b2923;border-left:3px solid #55c78b;padding-left:10px}.slot.focus .talent-name{color:#8ee6b3}mark{background:#66551e;color:#fff0ae;border-radius:4px;padding:0 2px}.result-hint{color:#778292;font-size:11px;margin:-6px 2px 13px}@media(max-width:560px){.talent-head{padding:14px 12px}.talent-title{font-size:18px}.owners{padding:8px}.owner summary .location{width:auto;margin-left:auto}.owner .badge.hide-mobile{display:none}}
"""
CSS += r"""
.search-panel{background:#171b23;border:1px solid #293140;border-radius:12px;padding:15px;margin:16px 0 12px}.search-fields{display:grid;grid-template-columns:1fr 1fr;gap:14px}.search-field>span,.filter-field>span,.advanced-grid label>span{display:block;color:#aeb8c7;font-size:12px;margin:0 0 7px}.search-field:first-child>span{color:#d9c785}.search-field input,.filter-field select,.advanced-grid select{width:100%;background:#10141a;border:1px solid #303949;border-radius:8px;color:#e8eaed;padding:11px 12px;font-size:13px;outline:none}.search-field input:focus,.filter-field select:focus,.advanced-grid select:focus{border-color:#698c78;box-shadow:0 0 0 2px #263b34}.search-field input::placeholder{color:#667182}.filter-bar{display:grid;grid-template-columns:minmax(150px,1fr) minmax(190px,1.35fr) auto;align-items:end;gap:12px;margin:0 2px 14px}.filter-actions{display:flex;gap:8px}.filter-button{background:#1b222c;border:1px solid #35404f;border-radius:8px;color:#c6cfda;padding:10px 14px;min-height:40px;cursor:pointer;white-space:nowrap;font-size:12px}.filter-button:hover{background:#25303d;border-color:#526175}.filter-button.primary{color:#e2d7ac;border-color:#655d3d}.filter-count{color:#e8c76d}.advanced-filters{background:#141820;border:1px solid #293140;border-radius:12px;margin:0 0 14px;padding:0 13px}.advanced-filters summary{cursor:pointer;list-style:none;color:#9da8b7;font-size:12px;padding:11px 1px}.advanced-filters summary::-webkit-details-marker{display:none}.advanced-filters summary:before{content:"›";display:inline-block;margin-right:7px;transition:.15s}.advanced-filters[open] summary:before{transform:rotate(90deg)}.advanced-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;border-top:1px solid #252c37;padding:13px 0 15px}.owner summary .location{line-height:1.6;text-align:right}.category-badge{color:#d8c78f}.search-note{color:#758092;font-size:11px;margin:10px 2px 0}@media(max-width:850px){.filter-bar{grid-template-columns:1fr 1fr}.filter-actions{grid-column:span 2}.advanced-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.owner summary .location{text-align:left}}@media(max-width:560px){.search-panel{padding:12px}.search-fields,.filter-bar,.advanced-grid{grid-template-columns:1fr}.filter-actions{grid-column:span 1}.filter-button{flex:1}.owner summary .location{width:100%;text-align:left}}
"""
CSS += r"""
.item-group{background:#15181f;border:1px solid #293140;border-radius:12px;margin:0 0 14px;overflow:hidden}.item-tools{display:flex;gap:8px;align-items:center;flex-wrap:wrap;padding:11px 12px 0}.sortbtn{background:#1b222c;border:1px solid #35404f;border-radius:6px;color:#9aa3b2;padding:5px 11px;font-size:11px;cursor:pointer}.sortbtn:hover{background:#25303d}.sortbtn.on{background:#263b34;border-color:#3d735b;color:#c9f5dd}.item-tools .meta{margin-left:auto;color:#778292;font-size:11px}.ratebar{width:62px;height:5px;border-radius:6px;background:#232833;overflow:hidden;display:inline-block;vertical-align:middle;margin-left:6px}.ratebar i{display:block;height:100%;background:#4fbf83}.badge.deadly{background:#3a2126;color:#e88b82}.loadmore{display:block;width:calc(100% - 24px);margin:8px 12px 12px;background:#1b222c;border:1px dashed #35404f;border-radius:8px;color:#9aa3b2;padding:9px;font-size:12px;cursor:pointer}.loadmore:hover{background:#25303d;color:#c6cfda}.steal-detail{flex-basis:100%;color:#8b93a1;font-size:11px;line-height:1.7;margin-top:2px}.steal-detail b{color:#b4bdca;font-weight:600}.steal-detail .bad{color:#e88b82}.npc-card .slots{padding:0 14px 12px}.appver{display:inline-block;color:var(--text-muted);background:var(--surface);border:1px solid var(--border-strong);border-radius:999px;padding:2px 9px;font-size:11px;font-weight:500;vertical-align:middle;margin-left:6px;letter-spacing:0;font-variant-numeric:tabular-nums}.item-group>summary{list-style:none;cursor:pointer}.item-group>summary::-webkit-details-marker{display:none}.item-arrow{color:#6f7787;font-size:18px;transition:.15s;display:inline-block}.item-group[open] .item-arrow{transform:rotate(90deg)}.item-head{padding:16px 18px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}.item-title{font-size:20px;font-weight:650}.item-stat{margin-left:auto;color:#8b93a1;font-size:12px}.owner .badge.steal{background:#22392e;color:#8ee6b3}.owner .badge.nosteal{background:#2a2d33;color:#8b93a1}.steal-ok{color:#6edda2;font-size:12px;font-weight:600}.steal-risk{color:#e88b82}.filter-bar.four{grid-template-columns:minmax(140px,1fr) minmax(165px,1.3fr) minmax(125px,1fr) auto}@media(max-width:850px){.filter-bar.four{grid-template-columns:1fr 1fr}.filter-bar.four .filter-actions{grid-column:span 2}}@media(max-width:560px){.filter-bar.four{grid-template-columns:1fr}.filter-bar.four .filter-actions{grid-column:span 1}.item-head{padding:13px 12px}.item-title{font-size:18px}.item-stat{margin-left:0;width:100%}}
.pill-grid{display:grid;grid-template-columns:minmax(0,1.15fr) minmax(0,.85fr);gap:16px;align-items:start}
.mapbox{position:relative;background:#12100e;border:1px solid #293140;border-radius:12px;overflow:hidden}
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
.chip{background:#171b23;border:1px solid #2b3340;color:#9aa3b2;border-radius:20px;padding:6px 13px;font-size:12px;cursor:pointer;font-family:inherit}
.chip.on{background:#263b34;border-color:#3d735b;color:#c9f5dd}
.chip i{font-style:normal;color:#7d8593;margin-left:4px}
.chip-label{align-self:center;color:#6f7787;font-size:11px;letter-spacing:.5px}
.rec-info{display:grid;grid-template-columns:1fr 1fr;gap:3px 12px;margin-top:7px;padding-top:7px;border-top:1px solid #242c37}
.rec-info div{color:#c9d2df}
.rec-info span{color:#7d8593;margin-right:6px;font-size:11px}
.near{display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin-top:8px;padding-top:7px;border-top:1px solid #242c37;color:#7d8593;font-size:11px}
.route-item{background:#1d232c;border:1px solid #2b3340;color:#b9c6d6;border-radius:12px;padding:3px 9px;font-size:11px;cursor:pointer;font-family:inherit}
.route-item:hover{border-color:#3d735b;color:#c9f5dd}
.route{display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin-top:6px;color:#a8b3c1;font-size:11px}
.route>span{color:#7d8593;margin-right:2px}
.route-item i{font-style:normal;color:#6f7787;margin-left:5px}
.pill-search{width:100%;background:#10141a;border:1px solid #303949;border-radius:8px;color:#e8eaed;padding:10px 12px;font-size:13px;outline:none;font-family:inherit}
.pill-list{max-height:380px;overflow:auto;border:1px solid #232833;border-radius:12px;background:#141820}
.pill-item{display:flex;gap:8px;align-items:center;padding:9px 11px;border-bottom:1px solid #1e242d;cursor:pointer;font-size:12px}
.pill-item:hover{background:#1b222c}
.pill-item .dotmark{width:8px;height:8px;border-radius:50%;flex:none}
.pill-item .nm{flex:1;color:#d5dce6;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pill-item .tp{color:#7d8593;font-size:11px}
.pill-item.done .nm{color:#6f7787;text-decoration:line-through}
.pill-detail{background:#15181f;border:1px solid #293140;border-radius:12px;padding:11px 13px;font-size:12px;line-height:1.8;color:#b4bdca;min-height:52px}
.pill-detail b{color:#e8eaed}
.legend{display:flex;gap:12px;flex-wrap:wrap;color:#8b93a1;font-size:11px}
.legend span{display:flex;align-items:center;gap:4px}
.legend i{width:8px;height:8px;border-radius:50%;display:inline-block}
@media(max-width:850px){.pill-grid{grid-template-columns:1fr}}
.manual{margin-top:14px;border:1px solid #232833;border-radius:12px;background:#141820;overflow:hidden}
.manual-head{display:flex;justify-content:space-between;align-items:baseline;padding:11px 13px;background:#171b23;color:#d5dce6;font-size:13px}
.manual-head span{color:#7d8593;font-size:11px;font-weight:400}
.manual-list{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:8px;padding:11px}
.manual-item{display:flex;gap:7px;align-items:center;flex-wrap:wrap;background:#181d25;border:1px solid #242c37;border-radius:8px;padding:9px 11px;font-size:12px;cursor:pointer}
.manual-item:hover{border-color:#3d735b}
.manual-item .nm{color:#dfe6ef;font-weight:600;margin-right:auto}
.manual-item .tag{color:#86909e;font-size:11px;background:#1d232c;border-radius:6px;padding:2px 6px}
.fsec{background:#141820;border:1px solid #232b36;border-radius:12px;padding:9px 11px 11px}
.fhead{display:flex;align-items:center;gap:8px;margin-bottom:8px}
.fhead b{color:#cdd6e2;font-size:12px;font-weight:600}
.fhint{color:#6f7787;font-size:11px}
.fops{margin-left:auto;display:flex;gap:5px}
.fops button{background:#1b222c;border:1px solid #2b3340;color:#8b93a1;border-radius:6px;padding:2px 8px;font-size:11px;line-height:1.6;cursor:pointer;font-family:inherit}
.fops button:hover{color:#c9f5dd;border-color:#3d735b}
.frow{display:flex;align-items:flex-start;gap:8px;margin-top:9px}
.frow>.chip-label{min-width:26px;padding-top:6px}
.frow .chips{flex:1;min-width:0}
.frow .fops{margin-left:0;padding-top:4px}
.chip.zero{opacity:.4}
.chip.zero.on{opacity:.75}
#pillcond.off{opacity:.4;pointer-events:none}
.pill-active{display:flex;gap:6px;flex-wrap:wrap;align-items:center;min-height:22px}
.ptag-label{color:#6f7787;font-size:11px}
.ptag{background:#243430;border:1px solid #3a5f4f;color:#bfe8d3;border-radius:12px;padding:3px 9px;font-size:11px;cursor:pointer;font-family:inherit}
.ptag b{color:#7fa695;font-weight:400;margin-left:5px}
.ptag:hover{border-color:#5b8f76}
.ptag.clear{background:#1b222c;border-color:#35404f;color:#9aa3b2}
.pill-sum{color:#8b93a1;font-size:11px}
.pill-sum b{color:#e0e6ed;font-weight:600}
.pill-list{max-height:430px}
.pill-item .tp{max-width:56%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:none}
.pill-group{border-bottom:1px solid #1c222b}
.pill-group:last-child{border-bottom:0}
.pghead{position:sticky;top:0;z-index:1;display:flex;align-items:center;gap:7px;padding:7px 11px;background:#171d25;border-bottom:1px solid #1e242d}
.pgname{color:#c9d2df;font-size:11px;font-weight:600}
.pgcount{font-style:normal;color:#7d8593;font-size:11px}
.pgonly{margin-left:auto;background:#1b222c;border:1px solid #2b3340;color:#8b93a1;border-radius:12px;padding:2px 8px;font-size:11px;cursor:pointer;font-family:inherit}
.pgonly:hover{color:#c9f5dd;border-color:#3d735b}
.pgmore{display:block;width:100%;background:#161b22;border:0;border-top:1px dashed #2b3340;color:#86909e;padding:7px;font-size:11px;cursor:pointer;font-family:inherit}
.pgmore:hover{color:#c9f5dd}
.pill-item.focus{background:#1f2b25;box-shadow:inset 2px 0 0 #55c78b}
.empty-acts{display:flex;gap:7px;flex-wrap:wrap;justify-content:center;margin-top:10px}
.pill-act{background:#1b222c;border:1px solid #35404f;color:#b9c6d6;border-radius:12px;padding:4px 11px;font-size:11px;cursor:pointer;font-family:inherit}
.pill-act:hover{border-color:#3d735b;color:#c9f5dd}
#pillring{animation:pillring 1.6s ease-in-out infinite}
@keyframes pillring{0%,100%{stroke-opacity:1}50%{stroke-opacity:.3}}
.herb-track polyline{transition:stroke-opacity .15s}
.herb-track:hover polyline{stroke-opacity:.75}
.map-tip{position:absolute;left:0;top:0;z-index:4;pointer-events:none;background:#0f1319;border:1px solid #39424f;border-radius:6px;padding:3px 8px;font-size:12px;line-height:1.5;color:#e4e9f1;white-space:nowrap;transform:translate(-50%,-160%);opacity:0;transition:opacity .12s}
.map-tip.on{opacity:1}
@media(prefers-reduced-motion:reduce){#pillring{animation:none}}
"""
CSS += r"""
.forge-sec{margin:24px 0 9px;font-size:15px;font-weight:650;color:#d7dee8}
.forge-sec span{color:#7d8593;font-size:11px;font-weight:400;margin-left:8px}
.fproto,.fart{background:#15181f;border:1px solid #232833;border-radius:12px;margin:0 0 8px;overflow:hidden}
.fproto>summary,.fart>summary{list-style:none;cursor:pointer;padding:11px 13px;display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.fproto>summary::-webkit-details-marker,.fart>summary::-webkit-details-marker{display:none}
.fproto[open]>summary,.fart[open]>summary{border-bottom:1px solid #232833}
.fname{font-size:14px;font-weight:600;color:#e4eaf2}
.ftiers,.fstat{margin-left:auto;color:#9aa3b2;font-size:11px;font-variant-numeric:tabular-nums}
.fbody{padding:11px 13px 13px}
.fcols{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px}
.fcol{min-width:0}
.fcol-t{color:#7d8593;font-size:11px;margin-bottom:6px}
.fgrid{display:inline-grid;gap:3px}
.fcell{width:20px;height:20px;border-radius:4px;background:#20262f;display:block}
.fcell.block{background:#0c0e12;border:1px dashed #39424f}
.fline{color:#b4bdca;font-size:12px;line-height:1.9}
.fline b{color:#e8eaed;font-weight:600;margin-right:4px}
.fchips{display:inline-flex;gap:6px;flex-wrap:wrap;vertical-align:middle}
.fchip{background:#1a2029;border:1px solid #2b3340;border-radius:6px;padding:2px 8px;font-size:11px;color:#b4bdca}
.fgap{color:#e8a17c}.fok{color:#6edda2}.fmat{color:#b4bdca;font-size:12px;line-height:1.7}
@media(max-width:560px){.ftiers,.fstat{margin-left:0;width:100%}}
"""

CSS += r"""
.evgroup{display:flex;align-items:center;gap:8px;margin:20px 2px 9px;color:#cfd8e3;font-size:13px;font-weight:600}
.evgroup span{color:#778292;font-weight:400;font-size:11px}
.ev{background:#15181f;border:1px solid #232833;border-radius:12px;margin:0 0 8px;overflow:hidden}
.ev summary{cursor:pointer;padding:12px 14px;list-style:none;display:flex;align-items:center;gap:7px;flex-wrap:wrap}
.ev summary::-webkit-details-marker{display:none}
.ev summary:before{content:"›";color:#6f7787;font-size:20px;transition:.15s}
.ev[open] summary:before{transform:rotate(90deg)}
.evname{font-size:15px;font-weight:600}
.evloc{margin-left:auto;color:#8b93a1;font-size:12px}
.evbody{border-top:1px solid #232833;padding:11px 14px 14px}
.evdesc{color:#b4bdca;font-size:12px;line-height:1.85}
.evline{color:#b4bdca;font-size:12px;line-height:1.9;margin-top:6px}
.evline b{color:#d9c785;margin-right:7px;font-weight:600}
.eend{background:#12161c;border:1px solid #212836;border-radius:8px;padding:10px 12px;margin-top:8px}
.eend.got{border-color:#3d735b;background:#131d18}
.eend-head{display:flex;align-items:center;gap:7px;flex-wrap:wrap}
.egrade{display:inline-flex;align-items:center;justify-content:center;min-width:34px;height:20px;border-radius:6px;font-size:11px;background:#242a34;color:#9aa3b2;padding:0 5px}
.egrade.g1{background:#22392e;color:#8ee6b3}.egrade.g2{background:#27374a;color:#b9d9ff}.egrade.g3{background:#3a2126;color:#e88b82}
.eend-title{font-size:13px;font-weight:600}
.eend-sum{color:#9aa3b2;font-size:12px;line-height:1.75;margin-top:5px}
.eend-detail{color:#c9a976;font-size:11px;line-height:1.7;margin-top:4px}
.erewards{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-top:8px}
.erewards>b,.epath>b{flex:none;display:inline-flex;align-items:center;height:22px;padding:0 8px;border-radius:6px;background:#2b2415;border:1px solid #4a3f24;color:#e8c76d;font-size:11px;font-weight:600}
.efchips{flex:1;min-width:0;display:flex;gap:6px;flex-wrap:wrap}
.epath{display:flex;align-items:center;gap:7px;flex-wrap:wrap;color:#9aa3b2;font-size:11px;line-height:1.7;margin-top:8px;background:#101720;border:1px solid #1f2b3a;border-radius:6px;padding:6px 8px}
.ereq{display:flex;align-items:center;gap:6px;flex-wrap:wrap;color:#9aa3b2;font-size:11px;line-height:1.7;margin-top:7px;background:#101720;border:1px solid #2b3340;border-radius:6px;padding:5px 8px}
.psteps{display:flex;align-items:center;gap:5px;flex-wrap:wrap}
.parrow{color:#6f9ec9;font-size:13px;font-weight:700}
.pstep{display:inline-flex;align-items:center;gap:5px;color:#d5dee8;background:#18222d;border-radius:6px;padding:2px 7px 2px 3px}
.pstep i{font-style:normal;display:inline-flex;align-items:center;justify-content:center;width:15px;height:15px;border-radius:50%;background:#2d4a63;color:#cfe8ff;font-size:10px}
.efchips{display:flex;gap:6px;flex-wrap:wrap}
.efchip{display:inline-flex;align-items:center;height:22px;box-sizing:border-box;background:var(--tier-bg,#1a2029);border:1px solid var(--tier-bd,#2b3340);border-radius:6px;padding:0 8px;font-size:11px;color:var(--tier-fg,#b4bdca)}
.efchip i{font-style:normal;color:var(--text-faint);margin-left:5px}
.efchip .q{font-size:10px;color:var(--text-faint);margin-left:4px}
.efchip.got{border-color:var(--accent);background:var(--ok-bg)}
.badge.ok{background:#22392e;color:#8ee6b3}.badge.off{background:#2a2d33;color:#8b93a1}.badge.warn{background:#3a3226;color:#e8c76d}
.badge.loc-exact{background:#22392e;color:#8ee6b3}.badge.loc-inferred{background:#333026;color:#e8c76d}.badge.loc-unknown{background:#2a2d33;color:#8b93a1}
.event-chips{margin:0 0 10px}
@media(max-width:560px){.evloc{margin-left:0;width:100%}.evbody{padding:10px 12px 12px}}
.charline{background:#141820;border:1px solid #232b36;border-radius:12px;padding:9px 13px;color:#b4bdca;font-size:12px;line-height:1.8;margin:0 0 12px}
.charline b{color:#e8eaed}
.notice{background:#16202b;border:1px solid #2d4356;border-radius:8px;color:#a9c4d8;font-size:12px;line-height:1.8;padding:8px 11px;margin:0 0 10px}
.notice b{color:#d7e9f7}
.notice-sub{display:block;margin-top:3px;padding-top:4px;border-top:1px solid #23384a;color:#8ea6b9;font-size:11px}

.webbar{display:inline-flex;align-items:center;gap:6px;margin-left:10px;vertical-align:middle;
 font:12px/1.4 "Microsoft YaHei",system-ui,sans-serif}
.webbar[hidden]{display:none!important}
.webbar button{background:#1c2a24;border:1px solid #36604c;color:#bfe9d2;border-radius:6px;
 padding:3px 10px;font-size:12px;cursor:pointer;font-family:inherit;vertical-align:middle}
.webbar button:hover{background:#243a30}
.webbar button:disabled{opacity:.7;cursor:default}
.webbar span{color:#8b93a1;font-size:11px;max-width:300px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;vertical-align:middle}
#xy-refresh{position:fixed;left:0;right:0;top:0;z-index:9999;display:none;align-items:center;justify-content:center;gap:9px;padding:10px 16px;background:rgba(18,23,31,.97);border-bottom:1px solid #2d4356;color:#d7e9f7;font-size:12px;box-shadow:0 6px 18px rgba(0,0,0,.45)}
#xy-refresh.on{display:flex}
#xy-refresh .spin{width:13px;height:13px;box-sizing:border-box;border:2px solid #3d735b;border-top-color:#8ee6b3;border-radius:50%;animation:xyspin .8s linear infinite;flex:none}
#xy-refresh .bar{position:absolute;left:0;right:0;bottom:-1px;height:2px;overflow:hidden}
#xy-refresh .bar:before{content:"";display:block;width:35%;height:100%;background:linear-gradient(90deg,transparent,#6edda2,transparent);animation:xybar 1s linear infinite}
@keyframes xyspin{to{transform:rotate(360deg)}}
@keyframes xybar{0%{transform:translateX(-100%)}100%{transform:translateX(390%)}}
.card .s{color:#778292;font-size:11px;margin-top:3px}
.small{font-size:11px}
.badge.score{background:#2c2a1f;color:#e8c76d}
.reasons{display:flex;gap:6px;flex-wrap:wrap;margin:2px 0 8px}
.reason{background:#1d232c;border:1px solid #2b3340;border-radius:6px;padding:2px 8px;font-size:11px;color:#c9d2df}
.reason.use{background:#17242c;border-color:#2d4f5f;color:#a9dbe8}
.itemdesc{color:#9aa3b2;font-size:12px;line-height:1.8;margin:2px 0 8px;background:#10141a;border-radius:6px;padding:7px 9px}
.itemdesc b{color:#c9d2df;font-weight:600}
.itemselect{background:#15181f;border:1px solid #29303c;border-radius:8px;color:#e8eaed;padding:5px 9px;font-size:12px;outline:none;min-height:28px}
.itemselect:focus{border-color:#527c69}
.cchip{display:inline-flex;align-items:center;gap:4px;border-radius:6px;padding:2px 7px;font-size:11px;background:#242a34;color:#9aa3b2;border:1px solid #2b3340;line-height:1.6}
.cchip.ok{background:#1a2a22;border-color:#3d735b;color:#8ee6b3}
.cchip.bad{background:#2e1d21;border-color:#6b3a44;color:#e88b82}
.condopts{display:flex;flex-direction:column;gap:5px;margin-top:5px}
.condopt{display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.condname{color:#c9d2df;font-size:11px;background:#1b222c;border-radius:6px;padding:2px 7px;max-width:100%}
.effchip{display:inline-block;border-radius:6px;padding:2px 7px;font-size:11px;background:#1b2230;color:#9fc3e8;border:1px solid #2b3a4d}
.etree{margin-top:10px;border:1px solid #232833;border-radius:8px;background:#12161c;overflow:hidden}
.etree>summary{cursor:pointer;padding:9px 12px;color:#b9c6d6;font-size:12px;list-style:none}
.etree>summary::-webkit-details-marker{display:none}
.etree>summary:before{content:"›";display:inline-block;margin-right:6px;transition:.15s}
.etree[open]>summary:before{transform:rotate(90deg)}
.treewrap{padding:4px 12px 12px;border-top:1px solid #20252e}
.tnode{border-left:2px solid #2b3a33;padding:6px 0 2px 10px;margin-top:6px}
.ttext{color:#9aa3b2;font-size:11px;line-height:1.7;background:#0f1319;border-radius:6px;padding:5px 7px}
.topt{display:flex;align-items:center;gap:6px;flex-wrap:wrap;color:#d5dce6;font-size:12px;margin-top:6px;background:#151b23;border:1px solid #232c38;border-radius:6px;padding:5px 8px}
.topt b{color:#e8eaed;font-weight:600}
.tarrow{color:#6f9ec9;font-weight:700}
.topt.picked{border-color:#3d735b;background:#152019}
.topt.picked b{color:#8ee6b3}
.topt.picked b:before{content:"已选 ";color:#6edda2;font-size:10px}
/* 伪元素内容不走 DOM 的 localize()，英文版单独覆盖 */
html[lang="en"] .topt.picked b:before{content:"Picked "}
.tbranch{margin-left:14px;border-left:1px dashed #2b3340;padding-left:8px}
.tbranch.alt{border-left-color:#4c5d74;margin-top:6px}
.talt-h{font-size:11px;color:#a9c4de;margin-bottom:3px}
.tend{color:#9aa3b2;font-size:12px;margin-top:6px;display:flex;align-items:center;gap:6px;flex-wrap:wrap;background:#101720;border-radius:6px;padding:5px 8px}
.tend b{color:#e8eaed}
.tloop{color:#778292;font-size:11px;margin-top:5px}
.jumpbtn{background:#2d4a63;border:1px solid #4f7fa6;color:#d7efff;border-radius:6px;padding:4px 11px;font-size:11px;cursor:pointer;font-weight:600;white-space:nowrap}
.jumpbtn:hover{background:#3a5f7e;color:#fff}
.jumpbtn:after{content:" →"}
.ev.flash{animation:evflash 1.6s ease-out}
@keyframes evflash{0%{box-shadow:0 0 0 2px #4f7fa6;background:#1a2530}100%{box-shadow:0 0 0 0 transparent}}
.qgroup{display:flex;align-items:center;gap:8px;margin:20px 2px 9px;color:#cfd8e3;font-size:13px;font-weight:600}
.qgroup .gmeta{margin-left:auto;color:#778292;font-weight:400;font-size:11px}
.qline{color:#b4bdca;font-size:12px;line-height:1.9;margin-top:6px}
.qline b{color:#d9c785;margin-right:7px;font-weight:600}
.qchain{border:1px solid #232833;border-radius:12px;margin:10px 0;background:#12171f;overflow:hidden}
.qchain>summary{display:flex;align-items:center;gap:8px;padding:11px 14px;cursor:pointer;list-style:none}
.qchain>summary::-webkit-details-marker{display:none}
.qchain>summary:hover{background:#171d27}
.qchain[open]>summary{border-bottom:1px solid #232833}
.qchainbody{padding:10px 14px 14px}
.qstep{border-left:2px solid #2b3340;margin:7px 0 7px 6px;padding-left:12px}
.qstep>summary{display:flex;align-items:center;gap:8px;cursor:pointer;list-style:none;padding:4px 0}
.qstep>summary::-webkit-details-marker{display:none}
.qstep .stepno{width:20px;height:20px;line-height:20px;text-align:center;border-radius:50%;background:#232b37;color:#9fb0c4;font-size:11px;flex:none}
.qstep .evbody{padding:2px 0 6px 28px}
.qbranch{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:9px;margin:9px 0 9px 18px}
.qbranch.three{grid-template-columns:repeat(3,minmax(0,1fr))}
.qopt{border:1px solid #2a303c;border-radius:8px;background:#11161f;padding:9px 11px;min-width:0}
.qopt.chosen{border-color:#4d7a5f;background:#15211a}
.qopt.missed{opacity:.72}
.qopt .qname{font-weight:600;color:#e6edf5;font-size:13px}
.qopt .rw{font-size:11px;color:#b9c2cf;margin-top:5px;line-height:1.6}
.qopt .why{font-size:11px;color:#d3ae74;margin-top:5px;line-height:1.6}
.qopt .qoptmeta{display:flex;gap:6px;flex-wrap:wrap;margin-top:5px}
.qchain>summary{flex-wrap:wrap}
.qsechd{display:flex;align-items:center;gap:8px;margin:16px 0 4px;font-size:11px;color:#93a0b1}
.qsechd:before{content:"";width:3px;height:11px;border-radius:4px;background:#3d735b;flex:none}
.qsechd i{margin-left:auto;font-style:normal;color:#6f7787}
.qwalk .qstep{border-left-color:#2f6b4c}
.qstep>summary{flex-wrap:wrap}
.qstep .qact{font-size:11px;color:#8fd0a9}
.rwline{display:flex;gap:5px;flex-wrap:wrap;align-items:center;margin-left:2px}
.rwstone{font-size:11px;color:#e8c76d}
.qitemdescs{margin:4px 0 8px;display:flex;flex-direction:column;gap:6px}
.qitemdesc{background:#10141a;border:1px solid #222a35;border-radius:6px;padding:6px 9px;font-size:12px;line-height:1.7;color:#9aa3b2}
.qitemdesc b{color:#c9d2df;font-weight:600;margin-right:6px}
.qitemdesc .qtype{font-size:10px;color:#7d8593;border:1px solid #2b3441;border-radius:4px;padding:0 4px;margin-right:6px;white-space:nowrap}
.qitemdesc .qnum{color:#e8c76d;margin-left:6px}
.mutedsm{font-size:11px;color:#6f7787}
.qnext{display:flex;align-items:center;gap:8px;flex-wrap:wrap;background:#16231c;border:1px solid #2f5b45;border-radius:8px;padding:8px 11px;margin:2px 0 6px;font-size:12px;color:#c9f5dd}
.qnext b{color:#8fd0a9;font-weight:600}
.qnext span{color:#8b93a1;font-size:11px}
.qfold{border:1px dashed #2b3441;border-radius:8px;margin:8px 0;background:#10151c}
.qfold>summary{display:flex;align-items:center;gap:8px;padding:9px 11px;cursor:pointer;list-style:none;font-size:12px;color:#9aa3b2}
.qfold>summary::-webkit-details-marker{display:none}
.qfold>summary:before{content:"›";color:#6f7787;font-size:16px;transition:.15s}
.qfold[open]>summary:before{transform:rotate(90deg)}
.qfold .qfoldn{color:#c3cbd7}
.qfold .qfoldx{margin-left:auto;color:#6f7787;font-size:11px;text-align:right}
.qfoldbody{padding:0 11px 8px}
.qopt .rwline{margin-top:6px}
.qfinal b{color:#d9c785;font-weight:600;margin-right:2px;font-size:11px}
@media(max-width:640px){.qbranch,.qbranch.three{grid-template-columns:1fr;margin-left:0}}
@media(max-width:560px){.topt{font-size:11px}.tbranch{margin-left:6px;padding-left:6px}.epath{flex-direction:column;gap:4px}}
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
