/* 拍卖会：本场拍品、珍匣与竞拍参考。 */
(function () {
const MARGIN_KEY = 'worldapart.auction.margin';
const REVEAL_KEY = 'worldapart.auction.reveal';
const WORTH_RATIO = 1.2;
const L = (zh, en) => window.XY_LANG === 'en' ? en : zh;
const MONTHS_EN = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
function dateText(s) {
  const str = String(s || '');
  if (window.XY_LANG !== 'en') return str;
  const m = str.match(/^(\d+)年(\d+)月(\d+)日$/);
  return m ? `Year ${m[1]} Month ${m[2]} Day ${m[3]}` : str;
}
function cronText(label) {
  const str = String(label || '');
  if (window.XY_LANG !== 'en') return str;
  const y = str.match(/^每年(\d+)月(\d+)日$/);
  if (y) return `${MONTHS_EN[Number(y[1]) - 1] || ('Month ' + y[1])} ${y[2]} yearly`;
  if (str === '每月月末') return 'End of every month';
  const m = str.match(/^每月(\d+)日$/);
  return m ? `Day ${m[1]} monthly` : str;
}
let margin = store.get(MARGIN_KEY, 20);
if (typeof margin !== 'number' || !isFinite(margin) || margin < 0 || margin > 60) margin = 20;
let reveal = !!store.get(REVEAL_KEY, true);
let filters = {worth: false, chest: false, finale: false, q: ''};
let activeKey = '';

function money(v) { return Number(v || 0).toLocaleString('zh-CN'); }
function suggest(v) { return Math.max(0, Math.round(Number(v || 0) * (1 - margin / 100))); }
function rawInner(raw, fallback) {
  return raw ? `<span data-loc="raw">${esc(raw)}</span>` : esc(fallback || '');
}
function qbadge(q) { return q == null ? '' : `<span class="au-q ${qClass(q,'q')}">${esc(qName(q))}</span>`; }
function typeBadge(t) {
  const label = t || '未分类';
  if (label === '珍匣' || label === '未分类') return `<span class="au-type">${esc(L(label, label === '珍匣' ? 'Chest' : 'Uncategorized'))}</span>`;
  return `<span class="au-type" data-loc="raw">${esc(label)}</span>`;
}

function headHtml(rows) {
  const c = rows.character || {}, consign = rows.consign || {}, loan = rows.loan || {};
  const consignText = (consign.sold || consign.unsold)
    ? L(`成交 ${consign.sold} 件、流拍 ${consign.unsold} 件，收益 ${money(consign.earnings)} 灵石`,
        `Sold ${consign.sold}, unsold ${consign.unsold}, earnings ${money(consign.earnings)} spirit stones`)
    : L('暂无成交记录', 'No consignment records');
  return `<div class="au-head">
    <div class="au-who"><b data-loc="raw">${esc(c.name || L('未命名', 'Unnamed'))}</b><span>${c.realm_name ? rawInner(c.realm_name, '') : ''}<span>${esc((c.realm_name ? ' · ' : '') + L(`第 ${c.layer || 0} 层`, `Layer ${c.layer || 0}`))}${rows.date_text ? esc(' · ' + dateText(rows.date_text)) : ''}</span></span></div>
    <div class="au-facts">
      <div><span>${esc(L('可贷灵石', 'Loan limit'))}</span><b>${money(loan.max)}</b></div>
      <div><span>${esc(L('上期寄售', 'Last consignment'))}</span><b class="au-inline">${esc(consignText)}</b></div>
    </div>
  </div>`;
}

function tabsHtml(sessions) {
  return `<div class="au-tabs">${sessions.map(s =>
    `<button type="button" class="au-tab${s.key === activeKey ? ' active' : ''}" data-key="${esc(s.key)}">
      <span class="au-tab-name">${rawInner(s.venue_raw_name, s.venue_name)}</span>
      <span class="au-tab-state">${esc(stateLabel(s))}</span><i>${esc(L(`${s.items.length} 件`, `${s.items.length} lots`))}</i></button>`).join('')}</div>`;
}

function stateLabel(s) {
  if (s.state === 'current') return s.same_realm ? L('本境界', 'Same realm') : (s.attend ? L('可参加', 'Open to you') : L('未达境界', 'Realm too low'));
  return L('已结束', 'Ended');
}

function controlsHtml(s) {
  const worth = (s.items || []).filter(i => i.value_known !== false && Number(i.ratio || 0) >= WORTH_RATIO).length;
  return `<div class="au-controls">
    <label class="au-check"><input type="checkbox" id="au-worth"${filters.worth ? ' checked' : ''}>${esc(L(`只看值得跟（≥${WORTH_RATIO} 倍）`, `Worth following (≥${WORTH_RATIO}x)`))}<i>${worth}</i></label>
    <label class="au-check"><input type="checkbox" id="au-chest"${filters.chest ? ' checked' : ''}>${esc(L('只看珍匣', 'Only chests'))}</label>
    <label class="au-check"><input type="checkbox" id="au-finale"${filters.finale ? ' checked' : ''}>${esc(L('只看压轴', 'Only finale'))}</label>
    <label class="au-search">${esc(L('搜索拍品', 'Search lots'))} <input type="search" id="au-search" maxlength="40" value="${esc(filters.q)}" placeholder="${esc(L('输入名称', 'Enter name'))}"></label>
    <label class="au-margin">${esc(L('目标利润率', 'Target margin'))} <input type="number" id="au-margin" min="0" max="60" step="5" value="${margin}"> %</label>
    <label class="au-check"><input type="checkbox" id="au-reveal"${reveal ? ' checked' : ''}>${esc(L('直接显示未揭示格物品', 'Show unrevealed cell items'))}</label>
  </div>`;
}

function itemHtml(it) {
  const known = it.value_known !== false;
  const ratio = Number(it.ratio || 0);
  const ratioClass = ratio >= 1.5 ? 'great' : (ratio >= WORTH_RATIO ? 'good' : '');
  const flags = [];
  if (it.finale) flags.push('<span class="au-flag gold">压轴</span>');
  if (it.chest) flags.push('<span class="au-flag">珍匣</span>');
  return `<div class="au-item${it.chest ? ' has-chest' : ''}">
    <div class="au-main">
      <div class="au-title"><span class="au-name">${rawInner(it.raw_name, it.name || '未识别物品')}</span>${flags.join('')}${typeBadge(it.type)}${qbadge(it.quality)}</div>
      <div class="au-nums">
        <span>${esc(L('起拍', 'Start'))} <b>${known ? money(it.base_price) : '—'}</b></span>
        <span>${esc(L('参考', 'Ref.'))} <b>${known ? money(it.true_value) : '—'}</b></span>
        <span class="au-ratio ${known ? ratioClass : ''}">${known ? '×' + ratio.toFixed(2) : esc(L('数据缺失', 'No data'))}</span>
        <span>${esc(L('建议上限', 'Max bid'))} <b class="au-suggest">${known ? money(suggest(it.true_value)) : '—'}</b></span>
        ${Number(it.quantity) > 1 ? `<span class="au-qty">×${esc(it.quantity)}</span>` : ''}
      </div>
    </div>
    ${it.chest ? chestHtml(it) : ''}
  </div>`;
}

function chestHtml(it) {
  const c = it.chest || {};
  const list = c.detail || [];
  const revealedCount = list.filter(x => x.revealed).length;
  const cells = list.map((cell, idx) => {
    const empty = cell.has_item === false;
    const shown = !empty && (cell.revealed || reveal);
    const cls = empty ? ' empty' : (cell.revealed ? ' open' : (shown ? ' peek' : ''));
    const no = Number.isFinite(Number(cell.index)) ? Number(cell.index) + 1 : idx + 1;
    const extra = shown && Number(cell.count) > 1 ? ` ×${esc(cell.count)}` : '';
    const label = empty ? '空' : (shown ? '' : '未揭示');
    const title = shown ? (cell.raw_name || cell.name) : (empty ? '空' : '未揭示');
    const q = !empty && (shown || cell.show_quality) ? qbadge(cell.quality) : '';
    const nameHtml = shown
      ? rawInner(cell.raw_name, cell.name || '未识别物品') + extra
      : esc(label);
    return `<div class="au-cell${cls}" title="${esc(title)}">
      <span class="au-cellno">${no}</span>
      <span class="au-cellname">${nameHtml}</span>${q}
    </div>`;
  }).join('');
  return `<div class="au-chest">
    <div class="au-chesthead"><span class="au-muted">${esc(L(`共 ${c.cells} 格，已揭示 ${revealedCount} 格`, `Total ${c.cells} cells, ${revealedCount} revealed`))}</span>
      <span>${esc(L('期望总价', 'Expected value'))} <b>${money(c.expected)}</b></span>
      <span>${esc(L('真实总值', 'True value'))} <b>${money(c.true_total)}</b></span>
      ${Number(c.cap) > 0 ? `<span class="au-muted">${esc(L(`每次出价揭示 ${c.reveal_per_bid} 格，上限 ${c.cap_cells} 格（${c.cap}%）`, `Reveal ${c.reveal_per_bid} cell(s) per bid, max ${c.cap_cells} cells (${c.cap}%)`))}</span>` : ''}
    </div>
    <div class="au-cells">${cells}</div>
  </div>`;
}

function visibleItems(s) {
  const q = String(filters.q || '').trim().toLowerCase();
  return (s.items || []).filter(it => {
    if (filters.worth && (it.value_known === false || Number(it.ratio || 0) < WORTH_RATIO)) return false;
    if (filters.chest && !it.chest) return false;
    if (filters.finale && !it.finale) return false;
    if (q && !String(it.name || '').toLowerCase().includes(q)) return false;
    return true;
  });
}

function itemsBodyHtml(s) {
  const items = visibleItems(s);
  const body = items.length
    ? items.map(itemHtml).join('')
    : (s.items && s.items.length ? L('当前筛选下没有拍品，可放宽筛选条件。', 'No lots match current filters.') : L('本场暂未记录到拍品明细。', 'No lot details recorded for this session.'));
  return `<div class="au-list">${items.length ? body : `<div class="au-none">${esc(body)}</div>`}</div>`;
}

function sessionHtml(s) {
  return `<div class="au-summary">
      <span><b>${s.items.length}</b>${esc(L(' 件拍品，参考总值 ', ' lots, est. total '))}<b>${money(s.total_value)}</b>${esc(L('，起拍合计 ', ', start total '))}<b>${money(s.total_start)}</b></span>
      <span>${esc(L('值得跟 ', 'Worth '))}<b>${s.worth}</b>${esc(L(' 件', ' lots'))}</span>
      ${s.occurrence_date ? `<span>${esc(L('开拍日期', 'Auction date'))} <b>${esc(dateText(s.occurrence_date))}</b></span>` : ''}
    </div>
    <div id="au-results">${itemsBodyHtml(s)}</div>`;
}

function historyHtml(rows) {
  const history = rows.history || [];
  if (!history.length) return '';
  return `<details class="au-history" id="au-history"><summary>${esc(L(`历史场次（${history.length}）`, `Past sessions (${history.length})`))}</summary>
    <div class="au-history-body">${history.map((s, idx) => `<details class="au-hs" data-hkey="${idx}">
      <summary><span class="au-hname">${rawInner(s.venue_raw_name, s.venue_name)}</span>
        <span class="au-muted">${esc(s.occurrence_date ? dateText(s.occurrence_date) : L('日期未知', 'Unknown date'))}</span>
        <span>${esc(L(`${s.items.length} 件`, `${s.items.length} lots`))}</span><span>${esc(L(`参考总值 ${money(s.total_value)}`, `Est. value ${money(s.total_value)}`))}</span></summary>
      <div class="au-history-items">${itemsBodyHtml(s)}</div>
    </details>`).join('')}</div>
  </details>`;
}

function scheduleHtml(rows, openDefault) {
  const list = (rows.schedule || []).filter(r => r.cron_label || r.next_date || r.open_now);
  if (!list.length) return '';
  const body = list.map(r => {
    const bits = [];
    if (r.cron_label) bits.push(cronText(r.cron_label));
    if (r.duration_days > 0) bits.push(L(`持续 ${r.duration_days} 天`, `lasts ${r.duration_days} days`));
    if (r.open_now) bits.push(L('当前窗口进行中', 'Open now'));
    else if (r.next_date) bits.push(L(`下次 ${r.next_date}${r.days != null ? '（约 ' + r.days + ' 天后）' : ''}`,
      `next ${dateText(r.next_date)}${r.days != null ? ' (~' + r.days + ' days)' : ''}`));
    return `<div class="au-si">${r.realm_name ? `<span class="au-muted">${rawInner(r.realm_name, '')}</span>` : ''}
      <b>${rawInner(r.raw_name, r.venue_name)}</b><span class="au-sd">${esc(bits.join(' · '))}</span></div>`;
  }).join('');
  return `<details class="au-sched-box"${openDefault ? ' open' : ''}><summary>${esc(L('拍卖行开放排期与下次开拍', 'Auction schedule and next opening'))}</summary><div class="au-sched-body">${body}</div></details>`;
}

function staticHtml(m) {
  const tactics = m.tactics || [];
  const hermits = (m.hermits || []).filter(h => h.note);
  return `<div class="au-static">
    ${tactics.length ? `<div class="au-card"><h3>${esc(L('竞拍策略', 'Bidding tactics'))}</h3>${tactics.map(t => {
      const metaBits = [];
      if (Number(t.rate) > 0 || t.rate === 0) metaBits.push(L(`成功率 ${t.rate}%`, `Success ${t.rate}%`));
      if (t.limit > 0) metaBits.push(L(`每件限 ${t.limit} 次`, `Limit ${t.limit}/item`));
      if (t.anger_min || t.anger_max) metaBits.push(L(`怒气 ${t.anger_min}~${t.anger_max}`, `Anger ${t.anger_min}~${t.anger_max}`));
      if (t.lock) metaBits.push(L('锁定其他策略', 'Locks other tactics'));
      return `<div class="au-line"><b>${rawInner(t.name, L('未识别策略', 'Unknown tactic'))}</b><span class="au-tmeta">${esc(metaBits.join(' · '))}</span><span class="au-tdesc">${rawInner(t.desc, '')}</span></div>`;
    }).join('')}</div>` : ''}
    ${hermits.length ? `<div class="au-card"><h3>${esc(L('可能出现的掮客', 'Possible brokers'))}</h3>${hermits.map(h =>
      `<div class="au-line"><b>${rawInner(h.note, '')}</b><span>${esc(L(`收购倍率 ${h.gold_ratio}%`, `Buy rate ${h.gold_ratio}%`))}</span></div>`).join('')}</div>` : ''}
    <div class="au-note">${esc(L('参考价为本场拍品的真实估值（含数量），起拍价来自存档快照；建议上限按所选目标利润率计算，仅作竞拍参考，不保证成交。比值 = 参考价 ÷ 起拍价。',
      'Reference price is the true value of lots (including quantity); starting price comes from the save snapshot. Suggested max is calculated from your target margin for reference only. Ratio = reference ÷ starting price.'))}<br>
    ${esc(L('珍匣默认直接显示存档中的真实格子内容；取消勾选「直接显示未揭示格物品」可隐藏未揭示内容，仅保留游戏已揭示的品质线索。本场与历史按游戏拍卖组完成记录及场次窗口判定。',
      'Chests show real cell contents from the save by default. Uncheck "Show unrevealed cell items" to hide unrevealed contents and keep only quality hints. Current and past sessions are determined by auction group completion and session windows.'))}</div>
  </div>`;
}

function warnHtml(rows) {
  const list = rows.warnings || [];
  if (!list.length) return '';
  return `<div class="au-warn">${list.map(w => `<div>· ${esc(w)}</div>`).join('')}</div>`;
}

function banHtml(rows) {
  const days = Number((rows.ban || {}).days || 0);
  return days > 0 ? `<div class="au-warn">${esc(L(`当前处于拍卖禁入期，剩余约 ${days} 天。`, `Auction ban active, about ${days} days remaining.`))}</div>` : '';
}

function emptyHtml(rows) {
  const title = rows.available === false ? L('此存档暂无拍卖会数据', 'No auction data in this save') : L('还没有生成本场拍卖会', 'No auction generated yet');
  const desc = rows.note || L('拍卖会开放期间进入拍卖行并生成拍品后，这里会直接列出本场物品、珍匣真实内容与参考出价。可先参考下方开放排期。', 'Enter the auction house during opening hours to generate lots. Items, real chest contents, and reference bids will be listed here. Check the opening schedule below first.');
  return `<div class="au-empty">
    <div class="au-empty-title">${esc(title)}</div>
    <div>${esc(desc)}</div>
  </div>`;
}

function renderResults() {
  const m = DATA.modules.auction || {};
  const rows = m.rows || {};
  const s = (rows.current || []).find(x => x.key === activeKey) || (rows.current || [])[0];
  const box = $('au-results');
  if (box && s) box.innerHTML = itemsBodyHtml(s);
}

function renderSession() {
  const m = DATA.modules.auction || {};
  const rows = m.rows || {};
  const sessions = rows.current || [];
  const s = sessions.find(x => x.key === activeKey) || sessions[0];
  if (!s) return;
  activeKey = s.key;
  const body = $('au-body');
  if (!body) return;
  body.innerHTML = controlsHtml(s) + sessionHtml(s);
  bindControls();
  document.querySelectorAll('.au-tab').forEach(b => b.classList.toggle('active', b.dataset.key === activeKey));
}

function bindControls() {
  const worth = $('au-worth'), chest = $('au-chest'), finale = $('au-finale');
  const marginInput = $('au-margin'), revealInput = $('au-reveal'), searchInput = $('au-search');
  worth.onchange = () => { filters.worth = worth.checked; renderResults(); };
  chest.onchange = () => { filters.chest = chest.checked; renderResults(); };
  finale.onchange = () => { filters.finale = finale.checked; renderResults(); };
  if (searchInput) searchInput.oninput = () => { filters.q = searchInput.value; renderResults(); };
  if (revealInput) revealInput.onchange = () => {
    reveal = revealInput.checked;
    store.set(REVEAL_KEY, reveal);
    renderAll();
  };
  const applyMargin = () => {
    let value = Number(marginInput.value);
    if (!Number.isFinite(value)) value = 20;
    margin = Math.min(60, Math.max(0, value));
    store.set(MARGIN_KEY, margin);
    renderResults();
    document.querySelectorAll('.au-history-items').forEach(el => {
      const idx = Number(el.closest('.au-hs') && el.closest('.au-hs').dataset.hkey);
      const hs = ((DATA.modules.auction || {}).rows || {}).history || [];
      if (hs[idx]) el.innerHTML = itemsBodyHtml(hs[idx]);
    });
  };
  marginInput.oninput = applyMargin;
  marginInput.onchange = () => { applyMargin(); marginInput.value = margin; };
}

function bindTabs() {
  document.querySelectorAll('.au-tab').forEach(btn => {
    btn.onclick = () => { activeKey = btn.dataset.key; renderSession(); };
  });
}

function renderAll() {
  const prevHistory = $('au-history'), prevOpen = prevHistory ? prevHistory.open : false;
  const prevHs = Array.from(document.querySelectorAll('.au-hs[open]')).map(el => el.dataset.hkey);
  initAuction();
  const h = $('au-history');
  if (h) h.open = prevOpen;
  document.querySelectorAll('.au-hs').forEach(el => {
    if (prevHs.includes(el.dataset.hkey)) el.open = true;
  });
}

function initAuction() {
  const m = DATA.modules.auction || {};
  const rows = m.rows || {};
  const box = $('auction');
  if (!box) return;
  const sessions = rows.current || [];
  if (!sessions.length) {
    box.innerHTML = sourceHtml(m) + headHtml(rows) + banHtml(rows) + warnHtml(rows)
      + emptyHtml(rows) + scheduleHtml(rows, true) + historyHtml(rows) + staticHtml(m);
    return;
  }
  if (!sessions.some(x => x.key === activeKey)) activeKey = sessions[0].key;
  box.innerHTML = sourceHtml(m) + headHtml(rows) + banHtml(rows) + warnHtml(rows)
    + tabsHtml(sessions) + '<div id="au-body" tabindex="-1"></div>'
    + scheduleHtml(rows, false) + historyHtml(rows) + staticHtml(m);
  bindTabs();
  renderSession();
}

window.PROGRESS_VIEWS = window.PROGRESS_VIEWS || {};
window.PROGRESS_VIEWS['auction'] = initAuction;
window.PROGRESS_GOTO_auction = function (needle) {
  const rows = DATA.modules.auction?.rows || {};
  const sessions = rows.current || [];
  const session = sessions.find(entry => String(entry.venue_id) === String(needle));
  if (session) {
    activeKey = session.key;
    renderAll();
    const body = $('au-body');
    return body ? progressUI.focus(body) : false;
  }
  const history = rows.history || [];
  const hIdx = history.findIndex(entry => String(entry.venue_id) === String(needle));
  if (hIdx < 0) return false;
  const outer = $('au-history');
  const item = document.querySelector(`.au-hs[data-hkey="${hIdx}"]`);
  if (!outer || !item) return false;
  outer.open = true;
  item.open = true;
  return progressUI.focus(item);
};
})();
