/* 拍卖会：本场拍品、珍匣与竞拍参考。 */
(function () {
const MARGIN_KEY = 'worldapart.auction.margin';
const REVEAL_KEY = 'worldapart.auction.reveal';
const WORTH_RATIO = 1.2;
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
function typeBadge(t) { return `<span class="au-type">${esc(t || '未分类')}</span>`; }

function headHtml(rows) {
  const c = rows.character || {}, consign = rows.consign || {}, loan = rows.loan || {};
  const consignText = (consign.sold || consign.unsold)
    ? `成交 ${consign.sold} 件、流拍 ${consign.unsold} 件，收益 ${money(consign.earnings)} 灵石`
    : '暂无成交记录';
  return `<div class="au-head">
    <div class="au-who"><b>${esc(c.name || '未命名')}</b><span>${esc(c.realm_name || '')} · 第 ${esc(c.layer || 0)} 层${rows.date_text ? ' · ' + esc(rows.date_text) : ''}</span></div>
    <div class="au-facts">
      <div><span>可贷灵石</span><b>${money(loan.max)}</b></div>
      <div><span>上期寄售</span><b class="au-inline">${consignText}</b></div>
    </div>
  </div>`;
}

function tabsHtml(sessions) {
  return `<div class="au-tabs">${sessions.map(s =>
    `<button type="button" class="au-tab${s.key === activeKey ? ' active' : ''}" data-key="${esc(s.key)}">
      <span class="au-tab-name">${rawInner(s.venue_raw_name, s.venue_name)}</span>
      <span class="au-tab-state">${stateLabel(s)}</span><i>${s.items.length} 件</i></button>`).join('')}</div>`;
}

function stateLabel(s) {
  if (s.state === 'current') return s.same_realm ? '本境界' : (s.attend ? '可参加' : '未达境界');
  return '已结束';
}

function controlsHtml(s) {
  const worth = (s.items || []).filter(i => i.value_known !== false && Number(i.ratio || 0) >= WORTH_RATIO).length;
  return `<div class="au-controls">
    <label class="au-check"><input type="checkbox" id="au-worth"${filters.worth ? ' checked' : ''}>只看值得跟（≥${WORTH_RATIO} 倍）<i>${worth}</i></label>
    <label class="au-check"><input type="checkbox" id="au-chest"${filters.chest ? ' checked' : ''}>只看珍匣</label>
    <label class="au-check"><input type="checkbox" id="au-finale"${filters.finale ? ' checked' : ''}>只看压轴</label>
    <label class="au-search">搜索拍品 <input type="search" id="au-search" maxlength="40" value="${esc(filters.q)}" placeholder="输入名称"></label>
    <label class="au-margin">目标利润率 <input type="number" id="au-margin" min="0" max="60" step="5" value="${margin}"> %</label>
    <label class="au-check"><input type="checkbox" id="au-reveal"${reveal ? ' checked' : ''}>直接显示未揭示格物品</label>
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
        <span>起拍 <b>${known ? money(it.base_price) : '—'}</b></span>
        <span>参考 <b>${known ? money(it.true_value) : '—'}</b></span>
        <span class="au-ratio ${known ? ratioClass : ''}">${known ? '×' + ratio.toFixed(2) : '数据缺失'}</span>
        <span>建议上限 <b class="au-suggest">${known ? money(suggest(it.true_value)) : '—'}</b></span>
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
    <div class="au-chesthead"><span class="au-muted">共 ${esc(c.cells)} 格，已揭示 ${revealedCount} 格</span>
      <span>期望总价 <b>${money(c.expected)}</b></span>
      <span>真实总值 <b>${money(c.true_total)}</b></span>
      ${Number(c.cap) > 0 ? `<span class="au-muted">每次出价揭示 ${esc(c.reveal_per_bid)} 格，上限 ${esc(c.cap_cells)} 格（${esc(c.cap)}%）</span>` : ''}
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
    : (s.items && s.items.length ? '当前筛选下没有拍品，可放宽筛选条件。' : '本场暂未记录到拍品明细。');
  return `<div class="au-list">${items.length ? body : `<div class="au-none">${esc(body)}</div>`}</div>`;
}

function sessionHtml(s) {
  return `<div class="au-summary">
      <span><b>${s.items.length}</b> 件拍品，参考总值 <b>${money(s.total_value)}</b>，起拍合计 <b>${money(s.total_start)}</b></span>
      <span>值得跟 <b>${s.worth}</b> 件</span>
      ${s.occurrence_date ? `<span>开拍日期 <b>${esc(s.occurrence_date)}</b></span>` : ''}
    </div>
    <div id="au-results">${itemsBodyHtml(s)}</div>`;
}

function historyHtml(rows) {
  const history = rows.history || [];
  if (!history.length) return '';
  return `<details class="au-history" id="au-history"><summary>历史场次（${history.length}）</summary>
    <div class="au-history-body">${history.map((s, idx) => `<details class="au-hs" data-hkey="${idx}">
      <summary><span class="au-hname">${rawInner(s.venue_raw_name, s.venue_name)}</span>
        <span class="au-muted">${esc(s.occurrence_date || '日期未知')}</span>
        <span>${s.items.length} 件</span><span>参考总值 ${money(s.total_value)}</span></summary>
      <div class="au-history-items">${itemsBodyHtml(s)}</div>
    </details>`).join('')}</div>
  </details>`;
}

function scheduleHtml(rows, openDefault) {
  const list = (rows.schedule || []).filter(r => r.cron_label || r.next_date || r.open_now);
  if (!list.length) return '';
  const body = list.map(r => {
    const bits = [];
    if (r.cron_label) bits.push(r.cron_label);
    if (r.duration_days > 0) bits.push(`持续 ${r.duration_days} 天`);
    if (r.open_now) bits.push('当前窗口进行中');
    else if (r.next_date) bits.push(`下次 ${r.next_date}${r.days != null ? '（约 ' + r.days + ' 天后）' : ''}`);
    return `<div class="au-si">${r.realm_name ? `<span class="au-muted">${esc(r.realm_name)}</span>` : ''}
      <b>${rawInner(r.raw_name, r.venue_name)}</b><span class="au-sd">${esc(bits.join(' · '))}</span></div>`;
  }).join('');
  return `<details class="au-sched-box"${openDefault ? ' open' : ''}><summary>拍卖行开放排期与下次开拍</summary><div class="au-sched-body">${body}</div></details>`;
}

function staticHtml(m) {
  const tactics = m.tactics || [];
  const hermits = (m.hermits || []).filter(h => h.note);
  return `<div class="au-static">
    ${tactics.length ? `<div class="au-card"><h3>竞拍策略</h3>${tactics.map(t => {
      const metaBits = [];
      if (Number(t.rate) > 0 || t.rate === 0) metaBits.push(`成功率 ${esc(t.rate)}%`);
      if (t.limit > 0) metaBits.push(`每件限 ${esc(t.limit)} 次`);
      if (t.anger_min || t.anger_max) metaBits.push(`怒气 ${esc(t.anger_min)}~${esc(t.anger_max)}`);
      if (t.lock) metaBits.push('锁定其他策略');
      return `<div class="au-line"><b>${rawInner(t.name, '未识别策略')}</b><span class="au-tmeta">${metaBits.join(' · ')}</span><span class="au-tdesc">${rawInner(t.desc, '')}</span></div>`;
    }).join('')}</div>` : ''}
    ${hermits.length ? `<div class="au-card"><h3>可能出现的掮客</h3>${hermits.map(h =>
      `<div class="au-line"><b>${rawInner(h.note, '')}</b><span>收购倍率 ${esc(h.gold_ratio)}%</span></div>`).join('')}</div>` : ''}
    <div class="au-note">参考价为本场拍品的真实估值（含数量），起拍价来自存档快照；建议上限按所选目标利润率计算，仅作竞拍参考，不保证成交。比值 = 参考价 ÷ 起拍价。<br>
    珍匣默认直接显示存档中的真实格子内容；取消勾选「直接显示未揭示格物品」可隐藏未揭示内容，仅保留游戏已揭示的品质线索。本场与历史按游戏拍卖组完成记录及场次窗口判定。</div>
  </div>`;
}

function warnHtml(rows) {
  const list = rows.warnings || [];
  if (!list.length) return '';
  return `<div class="au-warn">${list.map(w => `<div>· ${esc(w)}</div>`).join('')}</div>`;
}

function banHtml(rows) {
  const days = Number((rows.ban || {}).days || 0);
  return days > 0 ? `<div class="au-warn">当前处于拍卖禁入期，剩余约 ${days} 天。</div>` : '';
}

function emptyHtml(rows) {
  const title = rows.available === false ? '此存档暂无拍卖会数据' : '还没有生成本场拍卖会';
  const desc = rows.note || '拍卖会开放期间进入拍卖行并生成拍品后，这里会直接列出本场物品、珍匣真实内容与参考出价。可先参考下方开放排期。';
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
