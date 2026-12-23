/* 赌石：璞石库存、开石进度、兑换价格带与收购商参考。仅本模块选择器。 */
(function () {
  'use strict';
  var KEY = 'worldapart.gamble.v2';
  // 璞石品质 1 起编号（白=1…橙=5），与物品品质 0 起编号分开；用 gq 色阶，不套 q1..q5。
  var QUALITIES = [];

  function qMax() {
    return typeof GAMBLE_QUALITY_MAX !== 'undefined' ? GAMBLE_QUALITY_MAX : Math.max(1, QUALITIES.length);
  }
  function qCls(q) {
    return typeof qClass === 'function' ? qClass(q, 'gq', qMax()) : ('gq' + q);
  }
  function qTiers() {
    var out = [];
    for (var i = 1; i <= QUALITIES.length; i++) out.push(i);
    return out;
  }
  function qName(q) { return QUALITIES[Number(q) - 1] || ''; }

  const L = (zh, en) => window.XY_LANG === 'en' ? en : zh;
  function fmt(n) {
    n = Number(n || 0);
    return n.toLocaleString('zh-CN');
  }
  function riskText(r) {
    var map = { '稳健': 'Steady', '均衡': 'Balanced', '波动': 'Volatile', '高风险': 'High risk' };
    return L(r || '', map[r] || r || '—') || '—';
  }
  function qtag(q) {
    var name = qName(q);
    return '<span class="gmb-q ' + qCls(q) + '">' + (name ? '<span data-loc="raw">' + esc(name) + '</span>' : esc(L('未识别', 'Unidentified'))) + '</span>';
  }
  function tag(text, cls) {
    return '<span class="gmb-tag ' + (cls || '') + '">' + esc(text) + '</span>';
  }
  function tagHtml(html, cls) {
    return '<span class="gmb-tag ' + (cls || '') + '">' + html + '</span>';
  }
  // 配置原文单独成 DOM 节点并标 raw；降级文案不放进 raw。
  function cfgText(text, fallback, tagName, cls) {
    var tagName_ = tagName || 'span';
    var attr = cls ? ' class="' + cls + '"' : '';
    if (text) return '<' + tagName_ + attr + ' data-loc="raw">' + esc(text) + '</' + tagName_ + '>';
    return '<' + tagName_ + attr + '>' + esc(fallback || L('未识别', 'Unidentified')) + '</' + tagName_ + '>';
  }
  function bandChips(bands, exactValue, spoiler) {
    return (bands || []).map(function (band) {
      var hit = spoiler
        ? (exactValue !== null && exactValue !== undefined && Number(exactValue) >= Number(band.min_value || 0))
        : !!band.hit;
      var tail = (band.chance !== undefined && band.chance !== null)
        ? Number(band.chance).toFixed(1) + '%'
        : (L('门槛 ', 'Threshold ') + fmt(band.min_value || 0));
      return '<span class="gmb-band' + (hit ? ' hit' : '') + '">' +
        cfgText(band.name, L('未识别价格带', 'Unidentified price band')) + ' · <span>' + tail + '</span></span>';
    }).join('');
  }
  function metric(label, valueHtml, sub) {
    return '<div class="gmb-metric"><span>' + esc(label) + '</span><b>' + valueHtml + '</b>' +
      (sub ? '<small>' + esc(sub) + '</small>' : '') + '</div>';
  }
  // scan.py 的建议句含配置专名（器胚/价格带/收购商），英文模式拆成 L 标签与 raw 专名节点，避免 trText 半翻。
  function adviceHtml(stone, advice) {
    var text = (advice && advice.text) || '';
    if (window.XY_LANG !== 'en') return esc(text);
    var rules = [
      [/^已兑换器胚 (.+)，这块璞石不会再有后续收益。$/, function (m) {
        return 'Exchanged for embryo ' + cfgText(m[1], '') + '; this stone yields nothing further.';
      }],
      [/^内容尚未生成，进入赌石界面刮开一次后再来看推算。$/, function () {
        return 'Not generated yet — scrape once in the in-game stone UI, then check back.';
      }],
      [/^(.+) 报价 (\d+)，不低于直接出售参考 (\d+)；可卖给他，也可对比器胚兑换。$/, function (m) {
        return cfgText(m[1], '') + ' offers ' + m[2] + ' — at or above direct sale ref ' + m[3] + '; sell to them or compare embryo exchange.';
      }],
      [/^(.+) 报价 (\d+)，低于游戏内直接出售参考 (\d+)；建议拒绝，直接出售或兑换器胚。$/, function (m) {
        return cfgText(m[1], '') + ' offers ' + m[2] + ', below in-game direct sale ref ' + m[3] + '; decline and sell directly or exchange for embryos.';
      }],
      [/^(.+) 报价 (\d+)，不低于满解估值 (\d+)，可出售。$/, function (m) {
        return cfgText(m[1], '') + ' offers ' + m[2] + ', at or above full-reveal estimate ' + m[3] + '; can sell.';
      }],
      [/^(.+) 报价 (\d+)，低于满解估值 (\d+)；建议对比器胚兑换或游戏内出售后再决定。$/, function (m) {
        return cfgText(m[1], '') + ' offers ' + m[2] + ', below full-reveal estimate ' + m[3] + '; compare embryo exchange or in-game sale before deciding.';
      }],
      [/^(.+) 报价 (\d+)，不低于满解常见估值 (\d+)；不想继续承担波动可卖。$/, function (m) {
        return cfgText(m[1], '') + ' offers ' + m[2] + ', at or above typical full-reveal estimate ' + m[3] + '; sell if you want to lock out variance.';
      }],
      [/^(.+) 报价 (\d+)，低于满解常见估值 (\d+)；求稳可卖，想冲更高档可拒绝继续开石。$/, function (m) {
        return cfgText(m[1], '') + ' offers ' + m[2] + ', below typical full-reveal estimate ' + m[3] + '; sell for safety or decline to push for a higher band.';
      }],
      [/^(.+) 报价 (\d+)，仅为满解常见估值 (\d+) 的 (\d+)%；建议拒绝，继续开石或等更高报价。$/, function (m) {
        return cfgText(m[1], '') + ' offers ' + m[2] + ', only ' + m[4] + '% of typical full-reveal estimate ' + m[3] + '; decline and keep scraping or wait for a higher offer.';
      }],
      [/^满解估值 (\d+)，未达最低兑换档 (\d+)；游戏内直接出售参考 (\d+) 灵石，可出售回血。$/, function (m) {
        return 'Full-reveal estimate ' + m[1] + ' is below lowest exchange band ' + m[2] + '; in-game direct sale ref ' + m[3] + ' spirit stones — sell to recoup.';
      }],
      [/^满解估值 (\d+)，未达最低兑换档 (\d+)；可保留或出售回血。$/, function (m) {
        return 'Full-reveal estimate ' + m[1] + ' is below lowest exchange band ' + m[2] + '; you can keep or sell to recoup.';
      }],
      [/^按满解常见估值 (\d+)，最低档命中率约 ([\d.]+)%；可继续刮开博玉纹，或等收购商报价。$/, function (m) {
        return 'At typical full-reveal estimate ' + m[1] + ', lowest band hit rate ~' + m[2] + '%; keep scraping for veins or wait for a buyer offer.';
      }],
      [/^已完全解开，达到「([^」]*)」价格带，可在游戏内挑选器胚（余值折边角料）。$/, function (m) {
        return 'Fully revealed and within the “' + cfgText(m[1], '') + '” price band — pick an embryo in game (remainder converts to scraps).';
      }],
      [/^满解推算 (\d+)，达不到下一档「([^」]*)」（门槛 (\d+)）；继续刮满可兑换「([^」]*)」，或保留璞石等收购商。$/, function (m) {
        return 'Full-reveal estimate ' + m[1] + ' falls short of next band “' + cfgText(m[2], '') + '” (threshold ' + m[3] + '); finish scraping to exchange for “' + cfgText(m[4], '') + '”, or keep the stone for buyers.';
      }],
      [/^目标「([^」]*)」：门槛 (\d+)；按当前已见信息，命中率约 ([\d.]+)%。继续刮开冲档，完全解开后按实际估价兑换。$/, function (m) {
        return 'Target “' + cfgText(m[1], '') + '”: threshold ' + m[2] + '; hit rate ~' + m[3] + '% based on revealed info. Keep scraping for the band, then exchange by actual value after full reveal.';
      }],
      [/^已够最高档「([^」]*)」，完全解开后去兑换。$/, function (m) {
        return 'Reached top band “' + cfgText(m[1], '') + '”; fully reveal and exchange in game.';
      }],
      [/^先刮开见肉，再根据估价决定出售或兑换。$/, function () {
        return 'Scrape to reveal the flesh first, then decide whether to sell or exchange.';
      }]
    ];
    for (var i = 0; i < rules.length; i++) {
      var m = text.match(rules[i][0]);
      if (m) return rules[i][1](m);
    }
    return '<span data-loc="raw">' + esc(text) + '</span>';
  }

  function initGamble(DATA) {
    var module = (DATA.modules || {}).gamble;
    var host = document.getElementById('gamble');
    if (!module || !host) return;
    var rows = module.rows || {};
    var stones = rows.stones || [];
    var bag = rows.bag || [];
    var summary = rows.summary || {};
    var meta = module;
    QUALITIES = meta.qualities || [];
    var state = Object.assign({ tab: 'mine', q: '', status: 'active', text: '', spoiler: false }, store.get(KEY, {}));
    if (['mine', 'guide', 'bands', 'buyers', 'notes'].indexOf(state.tab) < 0) state.tab = 'mine';
    if (['active', 'done', 'all'].indexOf(state.status) < 0) state.status = 'active';
    state.text = state.text || '';
    state.q = state.q === undefined || state.q === null ? '' : state.q;
    var guideQ = Number(state.guideQ || 0);
    if (!guideQ) {
      var first = bag[0] || stones[0] || {};
      guideQ = first.quality || (QUALITIES.length ? 1 : 0);
    }
    state.guideQ = guideQ;

    var shopMap = {};
    (meta.shops || []).forEach(function (shop) {
      (shop.shelves || []).forEach(function (shelf) {
        (shelf.stones || []).forEach(function (stone) {
          if (!shopMap[stone.id]) {
            shopMap[stone.id] = (shop.city || '') + '·' + (shop.title || shop.name || L('杂货铺', 'General store')) +
              '（' + ((shelf.condition || {}).text || L('常驻', 'Always')) + '）';
          }
        });
      });
    });

    function save() { store.set(KEY, state); }
    function match(item) {
      if (state.q && String(item.quality) !== String(state.q)) return false;
      var text = (state.text || '').trim().toLowerCase();
      if (text && String(item.name || '').toLowerCase().indexOf(text) < 0) return false;
      return true;
    }
    function seenIds(list) {
      var set = {};
      (list || []).forEach(function (row) { set[row.id] = true; });
      return set;
    }
    function adviceFor(stone) {
      return (state.spoiler && stone.exact_advice) ? stone.exact_advice : stone.advice;
    }

    function stoneCard(stone) {
      var advice = adviceFor(stone);
      var stats = stone.stats || {};
      var hasOdds = !!stone.odds && stone.odds.p50 !== undefined && stone.odds.p50 !== null;
      var odds = stone.odds || {};
      var bands = stone.bands || [];
      var seenB = seenIds(stone.seen_blooms);
      var seenC = seenIds(stone.seen_cracks);
      var seenTags = [];
      if (stone.seen_flesh) {
        seenTags.push(tagHtml('<span>' + L('玉肉：', 'Jade flesh: ') + '</span>' +
          cfgText(stone.seen_flesh.short_name || stone.seen_flesh.name, L('已见', 'Seen')), 'on'));
      }
      (stone.seen_blooms || []).forEach(function (bloom) {
        seenTags.push(tagHtml(cfgText(bloom.name, L('未识别', 'Unidentified')) + ' +' + Math.round((bloom.ratio_add || 0) * 100) + '%' +
          (bloom.is_legend ? ' · ' + L('天成', 'Natural') : ''), bloom.is_legend ? 'legend on' : 'on'));
      });
      (stone.seen_cracks || []).forEach(function (crack) {
        seenTags.push(tagHtml(cfgText(crack.name, L('未识别', 'Unidentified')) + ' -' + Math.round((crack.base_loss || 0) * 100) + '%', 'bad on'));
      });
      if (!seenTags.length) seenTags.push(tag(L(stone.seen_flesh ? '已见玉肉' : '尚未刮开见肉', stone.seen_flesh ? 'Flesh seen' : 'Not scraped open yet'), 'muted'));

      var hidden = '';
      if (state.spoiler) {
        var hiddenTags = [];
        (stone.hidden_blooms || []).forEach(function (bloom) {
          hiddenTags.push(tagHtml(cfgText(bloom.name, L('未识别', 'Unidentified')) + ' +' + Math.round((bloom.ratio_add || 0) * 100) + '%' +
            (bloom.is_legend ? ' · ' + L('天成', 'Natural') + ' ×' + Number(bloom.legend_factor || 0).toFixed(2) : '') +
            (seenB[bloom.id] ? ' · ' + L('已见', 'Seen') : ' · ' + L('未见', 'Unseen')), bloom.is_legend ? 'legend' : ''));
        });
        (stone.hidden_cracks || []).forEach(function (crack) {
          hiddenTags.push(tagHtml(cfgText(crack.name, L('未识别', 'Unidentified')) + ' -' + Math.round((crack.base_loss || 0) * 100) + '%' +
            (seenC[crack.id] ? ' · ' + L('已见', 'Seen') : ' · ' + L('未见', 'Unseen')), 'bad'));
        });
        hidden = '<div class="gmb-hidden"><div class="gmb-hidden-h">' + L('透视：存档内已生成内容', 'X-ray: save-generated content') +
          (stone.exact_value !== null && stone.exact_value !== undefined
            ? ' · ' + L('满解推算 ', 'Full-reveal estimate ') + '<b>' + fmt(stone.exact_value) + '</b>' : '') + '</div>' +
          '<div class="gmb-tags">' + (hiddenTags.join('') || tag(L('没有玉纹/裂痕', 'No veins/cracks'), 'muted')) + '</div></div>';
      } else {
        hidden = '<div class="gmb-hint">' + L('未刮开区域默认不展示；开启底部「高级：复盘透视」可查看存档内已生成的玉纹/裂痕。',
          'Unscraped areas are hidden by default; enable "Advanced: Review X-ray" at the bottom to view veins/cracks already generated in the save.') + '</div>';
      }

      var offer = stone.buy_offer;
      var offerHtml = '';
      if (offer) {
        var priceText = offer.price ? fmt(offer.price) : L('待识别', 'TBD');
        var pctText = (offer.price && stone.current_value)
          ? (' · ' + L('占当前估价 ', 'of current value ') + (100 * offer.price / stone.current_value).toFixed(1) + '%') : '';
        var npcHtml = offer.npc_name ? cfgText(offer.npc_name, '', 'b') : '<b>' + L('收购商', 'Buyer') + '</b>';
        offerHtml = '<div class="gmb-offer">' + npcHtml +
          (offer.npc_title ? cfgText(offer.npc_title, '', 'small') : '') +
          '<span>' + L('报价 ', 'Offer ') + priceText + pctText + '</span>' +
          (offer.range ? '<em>' + L('常规区间 ', 'Normal range ') + esc(offer.range) + '</em>' : '') +
          (stone.direct_price ? '<em>' + L('直接出售参考 ', 'Direct sale reference ') + fmt(stone.direct_price) + '</em>' : '') + '</div>';
      }

      var nextValue = stone.next_band ? cfgText(stone.next_band.name, L('未识别价格带', 'Unidentified price band')) : (bands.length ? L('已达最高档', 'Reached highest tier') : L('未记录档位', 'Tier not recorded'));
      var nextSub = '';
      if (stone.next_band) {
        nextSub = L('门槛 ', 'Threshold ') + fmt(stone.next_band.min_value) +
          (stone.next_band.chance !== undefined ? ' · ' + L('命中率 ', 'Hit rate ') + Number(stone.next_band.chance || 0).toFixed(1) + '%' : '');
      }
      var metricsHtml =
        (hasOdds ? metric(L('满解常见', 'Full-reveal typical'), fmt(odds.p50), L('较差 ', 'Low ') + fmt(odds.p10 || 0) + ' · ' + L('较好 ', 'High ') + fmt(odds.p90 || 0))
                 : metric(L('满解常见', 'Full-reveal typical'), L('暂无', 'N/A'), '')) +
        metric(L('下一档', 'Next tier'), nextValue, nextSub) +
        metric(L('风格', 'Style'), esc(riskText(stats.risk)), stats.spread ? L('波动 ', 'Spread ') + stats.spread + 'x' : '') +
        (stone.direct_price ? metric(L('直接出售参考', 'Direct sale reference'), fmt(stone.direct_price), L('灵石', 'Spirit stones')) : '');

      return '<article class="gmb-card" data-q="' + (stone.quality || '') + '" data-status="' +
        (stone.exchanged ? 'done' : 'progress') + '">' +
        '<div class="gmb-card-h">' + cfgText(stone.name, L('未识别璞石', 'Unidentified stone'), 'b', 'gmb-name') + qtag(stone.quality) +
        (stone.exchanged ? '<span class="badge gmb-done">' + L('已兑换', 'Exchanged') + '</span>' : '<span class="badge">' + L('进行中', 'In progress') + '</span>') +
        '<span class="gmb-price">' + L('当前估价 ', 'Current value ') + '<b>' + fmt(stone.current_value) + '</b></span></div>' +
        '<div class="gmb-prog"><span class="gmb-bar"><i style="width:' + Math.min(100, Math.max(0, Number(stone.progress || 0))) + '%"></i></span>' +
        '<em>' + L('刮开 ', 'Scraped ') + Number(stone.progress || 0).toFixed(1) + '%</em></div>' +
        '<div class="gmb-metrics">' + metricsHtml + '</div>' +
        '<div class="gmb-tags">' + seenTags.join('') + '</div>' +
        (bands.length ? '<div class="gmb-odds">' + bandChips(bands, stone.exact_value, !!state.spoiler) + '</div>' : '') +
        '<div class="gmb-advice ' + (advice && advice.tone || 'info') + '">' +
        adviceHtml(stone, advice) + '</div>' +
        offerHtml + hidden +
        (stone.exchanged ? '<div class="gmb-hint">' + L('已兑换', 'Exchanged') +
          (stone.exchanged_name ? L('：', ': ') + '<span data-loc="raw">' + esc(stone.exchanged_name) + '</span>' : '') + '</div>' : '') +
        '</article>';
    }

    function bagCard(item) {
      var stats = item.stats || {};
      var hasStats = stats.p50 !== undefined && stats.p50 !== null;
      var bands = (stats.bands || []).map(function (band) {
        return { name: band.name, min_value: band.min_value, chance: band.chance, hit: false };
      });
      return '<article class="gmb-card" data-q="' + (item.quality || '') + '" data-status="open">' +
        '<div class="gmb-card-h">' + cfgText(item.name, L('未识别璞石', 'Unidentified stone'), 'b', 'gmb-name') + qtag(item.quality) +
        (item.exclusive ? '<span class="badge gmb-done">' + L('专属', 'Exclusive') + '</span>' : '') +
        '<span class="badge">' + L('未开 ×', 'Unopened ×') + item.untouched + '</span>' +
        '<span class="gmb-price">' + L('参考价 ', 'Ref. price ') + '<b>' + fmt(item.base_price) + '</b></span></div>' +
        '<div class="gmb-metrics">' +
        (hasStats ? metric(L('满解估值', 'Full-reveal estimate'), fmt(stats.p10 || 0) + ' ~ ' + fmt(stats.p90 || 0), L('较差 ~ 较好 · 常见 ', 'Low ~ High · Typical ') + fmt(stats.p50 || 0))
                  : metric(L('满解估值', 'Full-reveal estimate'), L('暂无', 'N/A'), '')) +
        metric(L('风格', 'Style'), esc(riskText(stats.risk)), stats.spread ? L('波动 ', 'Spread ') + stats.spread + 'x' : '') +
        metric(L('最低档 / 最高档', 'Lowest / Top tier'),
          (stats.low_chance !== undefined ? Number(stats.low_chance).toFixed(1) + '%' : '—') + ' / ' +
          (stats.top_chance !== undefined ? Number(stats.top_chance).toFixed(1) + '%' : '—'), '') +
        '</div>' +
        (bands.length ? '<div class="gmb-odds">' + bandChips(bands, null, false) + '</div>' : '') +
        '<div class="gmb-hint">' + (item.in_progress ? '<span>' + L('另有 ' + item.in_progress + ' 块已开，见进行中列表。', item.in_progress + ' more stone(s) already opened — see the In progress list.') + '</span> ' : '') +
        (shopMap[item.item_id] ? '<span>' + L('货架：', 'Shelf: ') + '</span><span data-loc="raw">' + esc(shopMap[item.item_id]) + '</span>' : '<span>' + L('非杂货铺常规货源', 'Not a regular general-store stock item') + '</span>') + '</div>' +
        '</article>';
    }

    function renderList() {
      var list = document.getElementById('gmb-list');
      if (!list) return;
      var html = '';
      var active = state.status === 'active' || state.status === 'all';
      if (active) {
        var bagRows = bag.filter(match);
        if (bagRows.length) {
          var bagTotal = bagRows.reduce(function (sum, row) { return sum + row.untouched; }, 0);
          html += '<div class="gmb-group">' + L('未开璞石', 'Unopened stones') + '<span>' + L(bagTotal + ' 块', bagTotal + ' stones') + '</span></div>';
          html += bagRows.map(bagCard).join('');
        }
        var progressRows = stones.filter(function (stone) { return !stone.exchanged && match(stone); });
        if (progressRows.length) {
          html += '<div class="gmb-group">' + L('进行中', 'In progress') + '<span>' + L(progressRows.length + ' 块', progressRows.length + ' stones') + '</span></div>';
          html += progressRows.map(stoneCard).join('');
        }
      }
      if (state.status === 'done' || state.status === 'all') {
        var doneRows = stones.filter(function (stone) { return stone.exchanged && match(stone); });
        if (doneRows.length) {
          html += '<div class="gmb-group">' + L('已兑换', 'Exchanged') + '<span>' + L(doneRows.length + ' 块', doneRows.length + ' stones') + '</span></div>';
          html += doneRows.map(stoneCard).join('');
        }
      }
      if (!html) {
        var filtered = !!(state.q || (state.text || '').trim());
        html = '<div class="empty"><div>' + (filtered ? L('没有符合筛选条件的璞石。', 'No stones match the filters.') : L('当前分类暂无璞石。', 'No stones in this category.')) + '</div>' +
          (filtered ? '<button type="button" class="gmb-chip gmb-reset" data-reset-filter="1">' + L('清空搜索与品质筛选', 'Clear search and quality filters') + '</button>' : '') + '</div>';
      }
      list.innerHTML = html;
    }

    function renderQualityChips() {
      var box = document.getElementById('gmb-qchips');
      if (!box) return;
      var showBag = state.status === 'active' || state.status === 'all';
      var showDone = state.status === 'done' || state.status === 'all';
      var counts = {};
      if (showBag) {
        bag.forEach(function (row) { counts[row.quality] = (counts[row.quality] || 0) + row.untouched; });
        stones.forEach(function (stone) {
          if (!stone.exchanged) counts[stone.quality] = (counts[stone.quality] || 0) + 1;
        });
      }
      if (showDone) {
        stones.forEach(function (stone) {
          if (stone.exchanged) counts[stone.quality] = (counts[stone.quality] || 0) + 1;
        });
      }
      var chips = [{ value: '', label: L('全部', 'All') }].concat(qTiers().map(function (q) {
        return { value: q, label: qName(q) || L('未识别', 'Unidentified'), count: counts[q] || 0 };
      }).filter(function (item) { return item.count; }));
      box.innerHTML = '<span class="chip-label">' + L('璞石品质', 'Stone quality') + '</span>' + chips.map(function (item) {
        return '<button type="button" class="gmb-chip' +
          (String(state.q) === String(item.value) ? ' on' : '') +
          (item.value ? ' gmb-qchip ' + qCls(item.value) : '') +
          '" data-q="' + esc(item.value) + '">' + esc(item.label) +
          (item.count !== undefined ? '<i>' + item.count + '</i>' : '') + '</button>';
      }).join('');
    }

    function renderAdvice() {
      var box = document.getElementById('gmb-advice');
      if (!box) return;
      var tips = stones.filter(function (stone) {
        return !stone.exchanged && adviceFor(stone);
      }).sort(function (a, b) {
        var ao = a.buy_offer ? 1 : 0, bo = b.buy_offer ? 1 : 0;
        if (ao !== bo) return bo - ao;
        return (adviceFor(b).priority || 0) - (adviceFor(a).priority || 0) ||
          (b.current_value || 0) - (a.current_value || 0);
      }).slice(0, 3);
      var html = tips.map(function (stone) {
        var advice = adviceFor(stone);
        return '<div class="gmb-tip ' + (advice.tone || 'info') + '"><b>' +
          cfgText(stone.name, L('未识别璞石', 'Unidentified stone')) + '</b><span>' + adviceHtml(stone, advice) + '</span></div>';
      }).join('');
      if (!html) {
        if (bag.length) {
          html = '<div class="gmb-tip info"><b>' + L('背包还有璞石', 'Stones still in bag') + '</b><span>' + L('想求稳看「选石指南」里较差估值高的玉料，想冲档看最高档命中率高的玉料。', 'For safety, check stones with high Low estimates in "Stone Guide"; to aim high, check high top-tier hit rates.') + '</span></div>';
        } else {
          html = '<div class="gmb-tip info"><b>' + L('暂无璞石', 'No stones') + '</b><span>' + L('可查看「选石指南」比较各玉料分布，或到杂货铺货架按声望解锁购买。', 'Open "Stone Guide" to compare material distributions, or buy from general-store shelves unlocked by reputation.') + '</span></div>';
        }
      }
      box.innerHTML = html;
    }

    function renderGuide() {
      var box = document.getElementById('gmb-guide');
      var chips = document.getElementById('gmb-guide-chips');
      if (!box || !chips) return;
      var qualities = (meta.qualities || []).map(function (name, index) {
        return { value: index + 1, label: name, count: (meta.templates || []).filter(function (t) {
          return !t.exclusive && t.quality === index + 1;
        }).length };
      }).filter(function (item) { return item.count; });
      if (qualities.length && !qualities.some(function (q) { return q.value === Number(state.guideQ); })) {
        state.guideQ = qualities[0].value;
        save();
      }
      chips.innerHTML = qualities.map(function (item) {
        return '<button type="button" class="gmb-chip gmb-qchip ' + qCls(item.value) + (Number(state.guideQ) === item.value ? ' on' : '') +
          '" data-guide-q="' + item.value + '">' + esc(item.label) + '<i>' + item.count + '</i></button>';
      }).join('');
      var rows = (meta.templates || []).filter(function (t) {
        return !t.exclusive && t.quality === Number(state.guideQ);
      })
        .sort(function (a, b) {
          var sa = a.stats || {}, sb = b.stats || {};
          return (sb.top_chance || 0) - (sa.top_chance || 0) || (sb.p50 || 0) - (sa.p50 || 0);
        });
      if (!rows.length) {
        box.innerHTML = '<div class="empty">' + L('该品质暂无配置。', 'No config for this quality.') + '</div>';
        return;
      }
      // 最高价格带可能几乎不可达（如白/绿冲橙档常接近 0%），冲高参考改用 90 分位估值而非一排 0.0%。
      var byTop = rows.slice().sort(function (a, b) {
        return ((b.stats || {}).p90 || 0) - ((a.stats || {}).p90 || 0);
      }).slice(0, 3);
      var bySafe = rows.slice().sort(function (a, b) {
        return ((b.stats || {}).p10 || 0) - ((a.stats || {}).p10 || 0);
      }).slice(0, 3);
      var reco = '<div class="gmb-reco"><div><b>' + L('冲高估值', 'High-roll estimate') + '</b>' +
        byTop.map(function (t) {
          return '<span>' + cfgText(t.variant || t.name, L('未识别玉料', 'Unidentified material')) + '<i>' + L('较好 ', 'High ') + fmt((t.stats || {}).p90 || 0) + '</i></span>';
        }).join('') + '</div><div><b>' + L('求稳', 'Safe picks') + '</b>' +
        bySafe.map(function (t) {
          return '<span>' + cfgText(t.variant || t.name, L('未识别玉料', 'Unidentified material')) + '<i>' + L('较差 ', 'Low ') + fmt((t.stats || {}).p10 || 0) + '</i></span>';
        }).join('') + '</div></div>';
      box.innerHTML = reco + '<div class="gmb-table-wrap"><table class="gmb-table"><thead><tr>' +
        '<th>' + L('玉料', 'Material') + '</th><th>' + L('风格', 'Style') + '</th><th>' + L('满解估值（较差~较好）', 'Full-reveal estimate (Low~High)') + '</th><th>' + L('最低档', 'Lowest tier') + '</th><th>' + L('最高档', 'Top tier') + '</th><th>' + L('参考价', 'Ref. price') + '</th>' +
        '</tr></thead><tbody>' + rows.map(function (t) {
          var stats = t.stats || {};
          var bands = stats.bands || [];
          var top = bands[bands.length - 1] || {};
          var first = bands[0] || {};
          return '<tr>' +
            '<td>' + cfgText(t.variant || t.name, L('未识别玉料', 'Unidentified material'), 'b') +
              (t.family ? '<small data-loc="raw">' + esc(t.family) + '</small>' : '') + '</td>' +
            '<td>' + esc(riskText(stats.risk)) + (stats.spread ? '<small>' + L('波动 ', 'Spread ') + stats.spread + 'x</small>' : '') + '</td>' +
            '<td>' + fmt(stats.p10 || 0) + ' ~ ' + fmt(stats.p90 || 0) + '<small>' + L('常见 ', 'Typical ') + fmt(stats.p50 || 0) + '</small></td>' +
            '<td>' + (stats.low_chance !== undefined ? Number(stats.low_chance).toFixed(1) + '%' : '—') +
            '<small>' + (first.min_value !== undefined ? fmt(first.min_value) : '') + '</small></td>' +
            '<td class="gmb-hot">' + (stats.top_chance !== undefined ? Number(stats.top_chance).toFixed(1) + '%' : '—') +
            '<small>' + (top.min_value ? fmt(top.min_value) : '') + '</small></td>' +
            '<td>' + fmt(t.base_price || 0) + '</td>' +
            '</tr>';
        }).join('') + '</tbody></table></div>' +
        '<div class="gmb-hint">' + L('同品质同价，差异主要在裂纹与玉纹数量/类型权重；「稳健 / 均衡 / 波动 / 高风险」按模拟估值离散度（较好÷较差倍数）划分。',
          'Same quality and price — differences lie mainly in crack/vein counts and type weights; "Steady / Balanced / Volatile / High risk" reflect simulated estimate dispersion (High ÷ Low ratio).') +
        '<br>' + L('「较差 / 常见 / 较好」对应模拟分布的 10% / 50% / 90% 分位：约一成结果比「较差」更低，不是保底；未计天赋与个别特殊规则加成。',
          '"Low / Typical / High" are the 10% / 50% / 90% percentiles of the simulated distribution: about 10% of outcomes fall below Low, so it is not a floor; talents and special rule bonuses are excluded.') + '</div>';
    }

    function embryoTag(embryo) {
      var metaText = [embryo.realm_name, embryo.slot_name].filter(Boolean).join(' ');
      var hasPrice = embryo.price !== undefined && embryo.price !== null;
      var subHtml = (metaText ? '<span data-loc="raw">' + esc(metaText) + '</span>' : '') +
        (hasPrice ? (metaText ? ' · ' : '') + L('兑换价 ', 'Cost ') + fmt(embryo.price) : '');
      return '<span class="gmb-tag">' + cfgText(embryo.name, L('未识别器胚', 'Unidentified embryo')) +
        (subHtml ? '<small>' + subHtml + '</small>' : '') + '</span>';
    }

    function renderBands() {
      var box = document.getElementById('gmb-bands');
      if (!box) return;
      var bands = meta.bands || [];
      var html = '';
      qTiers().forEach(function (quality) {
        var rows = bands.filter(function (band) {
          return !band.exclusive_item_id && (band.qualities || []).indexOf(quality) >= 0;
        });
        if (!rows.length) return;
        html += '<div class="gmb-group gmb-qgroup ' + qCls(quality) + '"><span data-loc="raw">' + esc(qName(quality)) + '</span>' + L('色璞石', ' quality stones') + '<span>' + rows.length + ' ' + L('档', 'tiers') + '</span></div>' +
          '<div class="gmb-table-wrap"><table class="gmb-table"><thead><tr>' +
          '<th>' + L('价格带', 'Price band') + '</th><th>' + L('解锁门槛', 'Unlock threshold') + '</th><th>' + L('可换器胚（含兑换价）', 'Exchangeable embryos (with cost)') + '</th></tr></thead><tbody>' +
          rows.map(function (band) {
            return '<tr><td>' + cfgText(band.name, L('未识别价格带', 'Unidentified price band'), 'b') + '</td><td>' + fmt(band.min_value) + '</td>' +
              '<td class="gmb-embryos">' + (band.embryos || []).map(embryoTag).join('') + '</td></tr>';
          }).join('') + '</tbody></table></div>';
      });
      var exclusive = bands.filter(function (band) { return band.exclusive_item_id; });
      if (exclusive.length) {
        html += '<div class="gmb-group">' + L('专属璞石', 'Exclusive stones') + '<span>' + exclusive.length + ' ' + L('条', 'tiers') + '</span></div>';
        html += exclusive.map(function (band) {
          var item = (meta.items || {})[String(band.exclusive_item_id)] || {};
          return '<div class="gmb-exclusive">' + cfgText(item.name, L('未识别璞石', 'Unidentified stone'), 'b') +
            '<span>' + L('门槛 ', 'Threshold ') + fmt(band.min_value) + '</span><em class="gmb-embryos">' +
            (band.embryos || []).map(embryoTag).join('') + '</em></div>';
        }).join('');
      }
      box.innerHTML = html || '<div class="empty">' + L('暂无兑换配置。', 'No exchange config.') + '</div>';
    }

    function renderBuyers() {
      var box = document.getElementById('gmb-buyers');
      if (!box) return;
      var constants = meta.constants || {};
      var rows = meta.buyers || [];
      var best = rows.filter(function (buyer) { return Number(buyer.offer_min) >= 100; });
      var worst = rows.filter(function (buyer) { return Number(buyer.offer_max) < 100; });
      var reco = '<div class="gmb-reco"><div><b>' + L('优先卖', 'Prioritize selling') + '</b>' +
        (best.length ? best.map(function (buyer) {
          return '<span>' + cfgText(buyer.name, L('未识别收购商', 'Unidentified buyer')) + '<i>' + buyer.offer_min + '%~' + buyer.offer_max + '%</i></span>';
        }).join('') : '<span class="gmb-hint">' + L('暂无报价下限 ≥100% 的买家', 'No buyers with offer floor ≥100%') + '</span>') + '</div><div><b>' + L('尽量拒绝', 'Decline when possible') + '</b>' +
        (worst.length ? worst.map(function (buyer) {
          return '<span>' + cfgText(buyer.name, L('未识别收购商', 'Unidentified buyer')) + '<i>' + buyer.offer_min + '%~' + buyer.offer_max + '%</i></span>';
        }).join('') : '<span class="gmb-hint">' + L('暂无报价上限 &lt;100% 的买家', 'No buyers with offer cap below 100%') + '</span>') + '</div></div>';
      box.innerHTML = reco + '<div class="gmb-table-wrap"><table class="gmb-table"><thead><tr>' +
        '<th>' + L('收购商', 'Buyer') + '</th><th>' + L('身份', 'Role') + '</th><th>' + L('报价区间', 'Offer range') + '</th><th>' + L('建议', 'Advice') + '</th><th>' + L('当前状态', 'Status') + '</th>' +
        '</tr></thead><tbody>' + rows.map(function (buyer) {
          var tone = Number(buyer.offer_min) >= 100 ? 'good' : (Number(buyer.offer_max) < 100 ? 'bad' : 'normal');
          var advice = Number(buyer.offer_min) >= 100 ? L('优先卖给他', 'Sell to them first') : (Number(buyer.offer_max) < 100 ? L('报价整体低于估价，尽量拒绝', 'Offer is generally below value — decline') : L('部分报价高于估价，看具体出价', 'Some offers exceed value — judge each offer'));
          var statusText = buyer.cooldown_left
            ? L('冷却中（剩 ' + Number(buyer.cooldown_left) + ' 次来访）', 'On cooldown (' + Number(buyer.cooldown_left) + ' visits left)') : (buyer.cooldown_until ? L('冷却中', 'On cooldown') : L('可来访', 'Available'));
          return '<tr><td>' + cfgText(buyer.name, L('未识别收购商', 'Unidentified buyer'), 'b') + '</td><td>' +
            (buyer.title ? cfgText(buyer.title, '') : '') + '</td>' +
            '<td class="gmb-' + tone + '">' + buyer.offer_min + '%~' + buyer.offer_max + '%</td>' +
            '<td>' + esc(advice) + '</td><td>' + esc(statusText) + '</td></tr>';
        }).join('') + '</tbody></table></div>' +
        '<div class="gmb-hint">' + L('报价按买家倍率乘报价时的当前估价计算；「当前状态」按存档冷却字典与来访事件轮次判断。',
          'Offers equal the buyer multiplier times current value at offer time; "Status" is read from the save cooldown dict and visit-event rounds. ') +
          L('冷却在来访时开始计算、按来访事件轮次恢复（当前配置值 ' + Number(constants.npc_cooldown_turns || 0) + '，不是游戏天数或回合）。',
          'Cooldown starts on a visit and recovers per visit-event round (current config value ' + Number(constants.npc_cooldown_turns || 0) + ', not game days or turns).') + '</div>';
    }

    var statusChips = [
      { value: 'active', label: L('待处理', 'To handle'), count: summary.untouched + summary.in_progress },
      { value: 'done', label: L('已兑换', 'Exchanged'), count: summary.exchanged },
      { value: 'all', label: L('全部', 'All'), count: (summary.untouched || 0) + (summary.in_progress || 0) + (summary.exchanged || 0) }
    ];
    var tabs = [
      { key: 'mine', label: L('我的璞石', 'My stones'), count: summary.untouched + summary.in_progress },
      { key: 'guide', label: L('选石指南', 'Stone guide') },
      { key: 'bands', label: L('兑换图鉴', 'Exchange guide') },
      { key: 'buyers', label: L('收购商', 'Buyers'), count: (meta.buyers || []).length },
      { key: 'notes', label: L('说明', 'Notes') }
    ];

    function setTab(key, scroll) {
      state.tab = key;
      save();
      Array.prototype.forEach.call(document.querySelectorAll('#gmb-subnav [data-tab]'), function (node) {
        node.classList.toggle('on', node.getAttribute('data-tab') === key);
      });
      Array.prototype.forEach.call(host.querySelectorAll('[data-panel]'), function (node) {
        node.hidden = node.getAttribute('data-panel') !== key;
      });
      if (scroll) {
        var nav = document.getElementById('gmb-subnav');
        if (nav && nav.scrollIntoView) nav.scrollIntoView({ block: 'start', behavior: 'smooth' });
      }
    }

    host.innerHTML = sourceHtml(module) +
      '<div class="gmb-summary">' +
      '<span>' + L('背包 ', 'Bag ') + '<b>' + fmt(summary.bag_total) + '</b>' + L(' 块', '') + '</span>' +
      '<span>' + L('未开 ', 'Unopened ') + '<b>' + fmt(summary.untouched) + '</b></span>' +
      '<span>' + L('进行中 ', 'In progress ') + '<b>' + fmt(summary.in_progress) + '</b></span>' +
      '<span>' + L('已兑换 ', 'Exchanged ') + '<b>' + fmt(summary.exchanged) + '</b></span>' +
      '<span>' + L('最高当前估价 ', 'Highest current value ') + '<b>' + fmt(summary.best_value) + '</b></span>' +
      (summary.active_offers ? '<span class="gmb-live-offer">' + L('当前有效报价 ', 'Active offers ') + '<b>' + fmt(summary.active_offers) + '</b></span>' : '') +
      '</div>' +
      '<div class="gmb-subnav" id="gmb-subnav">' + tabs.map(function (tab) {
        return '<button type="button" class="gmb-tab' + (state.tab === tab.key ? ' on' : '') +
          '" data-tab="' + tab.key + '">' + esc(tab.label) +
          (tab.count !== undefined ? '<i>' + tab.count + '</i>' : '') + '</button>';
      }).join('') + '</div>' +
      '<div class="gmb-panel" data-panel="mine">' +
      '<div class="gmb-toolbar"><input type="text" id="gmb-search" placeholder="' + L('搜玉料名 / 词缀', 'Search material / affix') + '" value="' + esc(state.text) + '"></div>' +
      '<div class="gmb-filter-bar"><div class="gmb-chips" id="gmb-qchips"></div>' +
      '<div class="gmb-chips" id="gmb-statuschips">' + statusChips.map(function (item) {
        return '<button type="button" class="gmb-chip' + (state.status === item.value ? ' on' : '') +
          '" data-status="' + item.value + '">' + esc(item.label) +
          '<i>' + item.count + '</i></button>';
      }).join('') + '</div></div>' +
      '<div id="gmb-list"></div>' +
      '<div class="gmb-advice-box"><div class="gmb-sec-h">' + L('下一步建议', 'Next steps') + '</div><div id="gmb-advice"></div></div>' +
      '<details class="gmb-advanced"><summary>' + L('高级：复盘透视（会剧透）', 'Advanced: review X-ray (spoilers)') + '</summary>' +
      '<label class="gmb-switch"><input type="checkbox" id="gmb-spoiler"' +
      (state.spoiler ? ' checked' : '') + '>' + L(' 显示未刮开的玉纹/裂痕与精确满解估值', ' Show unscraped veins/cracks and exact full-reveal value') + '</label>' +
      '<div class="gmb-hint">' + L('读取的是存档里已经生成、但游戏尚未刮开的数据；只适合开完/卖完后复盘，默认关闭。', 'Reads data already generated in the save but not yet scraped in game; for after-the-fact review only, off by default.') + '</div>' +
      '</details></div>' +
      '<div class="gmb-panel" data-panel="guide" hidden><section class="gmb-sec">' +
      '<div class="gmb-sec-h">' + L('选石指南', 'Stone guide') + '</div>' +
      '<div class="gmb-hint">' + L('非专属璞石按品质分组对比模拟分布；先看推荐，再查表。', 'Non-exclusive stones compared by simulated distribution per quality; check recommendations first, then the table.') + '</div>' +
      '<div class="gmb-chips" id="gmb-guide-chips"></div><div id="gmb-guide"></div></section></div>' +
      '<div class="gmb-panel" data-panel="bands" hidden><section class="gmb-sec">' +
      '<div class="gmb-sec-h">' + L('兑换图鉴', 'Exchange guide') + '</div>' +
      '<div class="gmb-hint">' + L('完全解开后才能兑换：普通璞石按品质与当前估值解锁价格带，同品质低档达标后高档累计开放，具体器胚按各自兑换价判定；专属璞石走专属价格带。选中器胚后的余值折算为边角料物品（天赋「胚成有余」可降低普通兑换消耗，未计入下图原价）。',
        'Exchange requires a full reveal: normal stones unlock price bands by quality and current value; higher bands of the same quality open cumulatively once lower thresholds are met, and specific embryos check their own exchange price. Exclusive stones use exclusive bands. Value left after choosing an embryo converts to scrap items (an exchange-cost talent can reduce normal exchange cost; not reflected in base prices above).') + '</div>' +
      '<div id="gmb-bands"></div></section></div>' +
      '<div class="gmb-panel" data-panel="buyers" hidden><section class="gmb-sec">' +
      '<div class="gmb-sec-h">' + L('收购商', 'Buyers') + '</div><div id="gmb-buyers"></div></section></div>' +
      '<div class="gmb-panel" data-panel="notes" hidden><section class="gmb-sec">' +
      '<div class="gmb-sec-h">' + L('推算说明与数据来源', 'Calculation notes & data sources') + '</div>' +
      '<p class="gmb-note-p">' + L('满解估值：完全解开时按「玉肉基础价 + 各普通玉纹加成（取配置 floor_add 与 基础价×ratio_add 较高者）」相加，乘模板价格系数与裂痕折损系数（折损系数有最低下限），天成玉纹再按倍率放大并保底；完全解开石块的精确估值优先采用存档当前估价（含天赋）。',
        'Full-reveal estimate: on full reveal, sum jade flesh base price + normal vein bonuses (higher of floor_add and base price × ratio_add), multiply by template price factor and crack loss factors (floored at a minimum), then amplify Natural veins by their multiplier with a guarantee. Exact estimate for fully revealed stones prefers current save value (including talents).') + '</p>' +
      '<p class="gmb-note-p">' + L('未开石的「较差 / 常见 / 较好」与档位概率按该模板自身权重模拟；进行中的璞石按「已看见的玉肉/玉纹/裂痕 + 模板权重」重新抽样，不会把未看见的玉纹/裂痕当作已知条件。分布模拟不含天赋增减益，实际以游戏内结算为准。',
        'For unopened stones, Low / Typical / High and band odds simulate the template\'s own weights; in-progress stones resample from revealed flesh/veins/cracks plus template weights without treating unseen veins/cracks as known. Simulations exclude talent buffs/debuffs — in-game settlement prevails.') + '</p>' +
      '<p class="gmb-note-p">' + L('出售参考：收购商报价 = 报价时当前估价 × 买家倍率（报价生成时锁定，有效报价 status 为未处理态才显示）；完全解开后的游戏内直接出售按当前估价 × 物品出售系数结算灵石。',
        'Sale reference: buyer offer = current value at offer time × buyer multiplier (locked when generated; only shown while status is pending). Direct in-game sale after full reveal pays current value × item sale coefficient in spirit stones.') + '</p>' +
      '<p class="gmb-note-p">' + L('数据来源：赌石璞石模板、玉肉、裂痕、玉纹、兑换价格带、收购商、杂货铺货架与城镇声望配置表；存档来源：playerModel.gamble_stone 与背包。',
        'Sources: gamble stone template, flesh, crack, vein, exchange band, buyer, general-store shelf and town reputation config tables; save sources: playerModel.gamble_stone and bag.') + '</p>' +
      '</section></div>';

    var searchInput = document.getElementById('gmb-search');
    if (searchInput) {
      searchInput.addEventListener('input', function (event) {
        state.text = event.target.value;
        save();
        renderList();
      });
    }
    host.addEventListener('click', function (event) {
      if (!event.target || !event.target.closest) return;
      var tab = event.target.closest('#gmb-subnav [data-tab]');
      if (tab) {
        setTab(tab.getAttribute('data-tab'), true);
        return;
      }
      var q = event.target.closest('#gmb-qchips [data-q]');
      if (q) {
        state.q = q.getAttribute('data-q');
        save();
        renderQualityChips();
        renderList();
        return;
      }
      var status = event.target.closest('#gmb-statuschips [data-status]');
      if (status) {
        state.status = status.getAttribute('data-status');
        save();
        Array.prototype.forEach.call(host.querySelectorAll('#gmb-statuschips [data-status]'), function (node) {
          node.classList.toggle('on', node.getAttribute('data-status') === state.status);
        });
        renderQualityChips();
        renderList();
        return;
      }
      var reset = event.target.closest('[data-reset-filter]');
      if (reset) {
        state.q = '';
        state.text = '';
        if (searchInput) searchInput.value = '';
        save();
        renderQualityChips();
        renderList();
        return;
      }
      var guide = event.target.closest('[data-guide-q]');
      if (guide) {
        state.guideQ = Number(guide.getAttribute('data-guide-q'));
        save();
        renderGuide();
      }
    });
    var spoilerInput = document.getElementById('gmb-spoiler');
    if (spoilerInput) {
      spoilerInput.addEventListener('change', function (event) {
        state.spoiler = !!event.target.checked;
        save();
        renderAdvice();
        renderList();
      });
    }

    setTab(state.tab, false);
    renderQualityChips();
    renderAdvice();
    renderList();
    renderGuide();
    renderBands();
    renderBuyers();
  }

  window.PROGRESS_VIEWS = window.PROGRESS_VIEWS || {};
  window.PROGRESS_VIEWS['gamble'] = initGamble;
})();
