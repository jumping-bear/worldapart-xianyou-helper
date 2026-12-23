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

  function fmt(n) {
    n = Number(n || 0);
    return n.toLocaleString('zh-CN');
  }
  function qtag(q) {
    var name = qName(q);
    return '<span class="gmb-q ' + qCls(q) + '">' + esc(name || '未识别') + '</span>';
  }
  function tag(text, cls) {
    return '<span class="gmb-tag ' + (cls || '') + '">' + esc(text) + '</span>';
  }
  // 配置原文单独成 DOM 节点并标 raw；降级文案不放进 raw。
  function cfgText(text, fallback, tagName, cls) {
    var tagName_ = tagName || 'span';
    var attr = cls ? ' class="' + cls + '"' : '';
    if (text) return '<' + tagName_ + attr + ' data-loc="raw">' + esc(text) + '</' + tagName_ + '>';
    return '<' + tagName_ + attr + '>' + esc(fallback || '未识别') + '</' + tagName_ + '>';
  }
  function bandChips(bands, exactValue, spoiler) {
    return (bands || []).map(function (band) {
      var hit = spoiler
        ? (exactValue !== null && exactValue !== undefined && Number(exactValue) >= Number(band.min_value || 0))
        : !!band.hit;
      var tail = (band.chance !== undefined && band.chance !== null)
        ? Number(band.chance).toFixed(1) + '%'
        : ('门槛 ' + fmt(band.min_value || 0));
      return '<span class="gmb-band' + (hit ? ' hit' : '') + '">' +
        cfgText(band.name, '未识别价格带') + ' · ' + tail + '</span>';
    }).join('');
  }
  function metric(label, valueHtml, sub) {
    return '<div class="gmb-metric"><span>' + esc(label) + '</span><b>' + valueHtml + '</b>' +
      (sub ? '<small>' + esc(sub) + '</small>' : '') + '</div>';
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
            shopMap[stone.id] = (shop.city || '') + '·' + (shop.title || shop.name || '杂货铺') +
              '（' + ((shelf.condition || {}).text || '常驻') + '）';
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
      if (stone.seen_flesh) seenTags.push(tag('玉肉：' + (stone.seen_flesh.short_name || stone.seen_flesh.name || '已见'), 'on'));
      (stone.seen_blooms || []).forEach(function (bloom) {
        seenTags.push(tag(bloom.name + ' +' + Math.round((bloom.ratio_add || 0) * 100) + '%' +
          (bloom.is_legend ? ' · 天成' : ''), bloom.is_legend ? 'legend on' : 'on'));
      });
      (stone.seen_cracks || []).forEach(function (crack) {
        seenTags.push(tag(crack.name + ' -' + Math.round((crack.base_loss || 0) * 100) + '%', 'bad on'));
      });
      if (!seenTags.length) seenTags.push(tag(stone.seen_flesh ? '已见玉肉' : '尚未刮开见肉', 'muted'));

      var hidden = '';
      if (state.spoiler) {
        var hiddenTags = [];
        (stone.hidden_blooms || []).forEach(function (bloom) {
          hiddenTags.push(tag(bloom.name + ' +' + Math.round((bloom.ratio_add || 0) * 100) + '%' +
            (bloom.is_legend ? ' · 天成 ×' + Number(bloom.legend_factor || 0).toFixed(2) : '') +
            (seenB[bloom.id] ? ' · 已见' : ' · 未见'), bloom.is_legend ? 'legend' : ''));
        });
        (stone.hidden_cracks || []).forEach(function (crack) {
          hiddenTags.push(tag(crack.name + ' -' + Math.round((crack.base_loss || 0) * 100) + '%' +
            (seenC[crack.id] ? ' · 已见' : ' · 未见'), 'bad'));
        });
        hidden = '<div class="gmb-hidden"><div class="gmb-hidden-h">透视：存档内已生成内容' +
          (stone.exact_value !== null && stone.exact_value !== undefined
            ? ' · 满解推算 <b>' + fmt(stone.exact_value) + '</b>' : '') + '</div>' +
          '<div class="gmb-tags">' + (hiddenTags.join('') || tag('没有玉纹/裂痕', 'muted')) + '</div></div>';
      } else {
        hidden = '<div class="gmb-hint">未刮开区域默认不展示；开启底部「高级：复盘透视」可查看存档内已生成的玉纹/裂痕。</div>';
      }

      var offer = stone.buy_offer;
      var offerHtml = '';
      if (offer) {
        var priceText = offer.price ? fmt(offer.price) : '待识别';
        var pctText = (offer.price && stone.current_value)
          ? (' · 占当前估价 ' + (100 * offer.price / stone.current_value).toFixed(1) + '%') : '';
        var npcHtml = offer.npc_name ? cfgText(offer.npc_name, '收购商', 'b') : '<b>收购商</b>';
        offerHtml = '<div class="gmb-offer">' + npcHtml +
          (offer.npc_title ? cfgText(offer.npc_title, '', 'small') : '') +
          '<span>报价 ' + priceText + pctText + '</span>' +
          (offer.range ? '<em>常规区间 ' + esc(offer.range) + '</em>' : '') +
          (stone.direct_price ? '<em>直接出售参考 ' + fmt(stone.direct_price) + '</em>' : '') + '</div>';
      }

      var nextValue = stone.next_band ? cfgText(stone.next_band.name, '未识别价格带') : (bands.length ? '已达最高档' : '未记录档位');
      var nextSub = '';
      if (stone.next_band) {
        nextSub = '门槛 ' + fmt(stone.next_band.min_value) +
          (stone.next_band.chance !== undefined ? ' · 命中率 ' + Number(stone.next_band.chance || 0).toFixed(1) + '%' : '');
      }
      var metricsHtml =
        (hasOdds ? metric('满解常见', fmt(odds.p50), '较差 ' + fmt(odds.p10 || 0) + ' · 较好 ' + fmt(odds.p90 || 0))
                 : metric('满解常见', '暂无', '')) +
        metric('下一档', nextValue, nextSub) +
        metric('风格', esc(stats.risk || '—'), stats.spread ? '波动 ' + stats.spread + 'x' : '') +
        (stone.direct_price ? metric('直接出售参考', fmt(stone.direct_price), '灵石') : '');

      return '<article class="gmb-card" data-q="' + (stone.quality || '') + '" data-status="' +
        (stone.exchanged ? 'done' : 'progress') + '">' +
        '<div class="gmb-card-h">' + cfgText(stone.name, '未识别璞石', 'b', 'gmb-name') + qtag(stone.quality) +
        (stone.exchanged ? '<span class="badge gmb-done">已兑换</span>' : '<span class="badge">进行中</span>') +
        '<span class="gmb-price">当前估价 <b>' + fmt(stone.current_value) + '</b></span></div>' +
        '<div class="gmb-prog"><span class="gmb-bar"><i style="width:' + Math.min(100, Math.max(0, Number(stone.progress || 0))) + '%"></i></span>' +
        '<em>刮开 ' + Number(stone.progress || 0).toFixed(1) + '%</em></div>' +
        '<div class="gmb-metrics">' + metricsHtml + '</div>' +
        '<div class="gmb-tags">' + seenTags.join('') + '</div>' +
        (bands.length ? '<div class="gmb-odds">' + bandChips(bands, stone.exact_value, !!state.spoiler) + '</div>' : '') +
        '<div class="gmb-advice ' + (advice && advice.tone || 'info') + '">' +
        esc((advice && advice.text) || '') + '</div>' +
        offerHtml + hidden +
        (stone.exchanged ? '<div class="gmb-hint">已兑换' +
          (stone.exchanged_name ? '：<span data-loc="raw">' + esc(stone.exchanged_name) + '</span>' : '') + '</div>' : '') +
        '</article>';
    }

    function bagCard(item) {
      var stats = item.stats || {};
      var hasStats = stats.p50 !== undefined && stats.p50 !== null;
      var bands = (stats.bands || []).map(function (band) {
        return { name: band.name, min_value: band.min_value, chance: band.chance, hit: false };
      });
      return '<article class="gmb-card" data-q="' + (item.quality || '') + '" data-status="open">' +
        '<div class="gmb-card-h">' + cfgText(item.name, '未识别璞石', 'b', 'gmb-name') + qtag(item.quality) +
        (item.exclusive ? '<span class="badge gmb-done">专属</span>' : '') +
        '<span class="badge">未开 ×' + item.untouched + '</span>' +
        '<span class="gmb-price">参考价 <b>' + fmt(item.base_price) + '</b></span></div>' +
        '<div class="gmb-metrics">' +
        (hasStats ? metric('满解估值', fmt(stats.p10 || 0) + ' ~ ' + fmt(stats.p90 || 0), '较差 ~ 较好 · 常见 ' + fmt(stats.p50 || 0))
                  : metric('满解估值', '暂无', '')) +
        metric('风格', esc(stats.risk || '—'), stats.spread ? '波动 ' + stats.spread + 'x' : '') +
        metric('最低档 / 最高档',
          (stats.low_chance !== undefined ? Number(stats.low_chance).toFixed(1) + '%' : '—') + ' / ' +
          (stats.top_chance !== undefined ? Number(stats.top_chance).toFixed(1) + '%' : '—'), '') +
        '</div>' +
        (bands.length ? '<div class="gmb-odds">' + bandChips(bands, null, false) + '</div>' : '') +
        '<div class="gmb-hint">' + (item.in_progress ? '另有 ' + item.in_progress + ' 块已开，见进行中列表。' : '') +
        (shopMap[item.item_id] ? '货架：' + esc(shopMap[item.item_id]) : '非杂货铺常规货源') + '</div>' +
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
          html += '<div class="gmb-group">未开璞石<span>' + bagRows.reduce(function (sum, row) { return sum + row.untouched; }, 0) + ' 块</span></div>';
          html += bagRows.map(bagCard).join('');
        }
        var progressRows = stones.filter(function (stone) { return !stone.exchanged && match(stone); });
        if (progressRows.length) {
          html += '<div class="gmb-group">进行中<span>' + progressRows.length + ' 块</span></div>';
          html += progressRows.map(stoneCard).join('');
        }
      }
      if (state.status === 'done' || state.status === 'all') {
        var doneRows = stones.filter(function (stone) { return stone.exchanged && match(stone); });
        if (doneRows.length) {
          html += '<div class="gmb-group">已兑换<span>' + doneRows.length + ' 块</span></div>';
          html += doneRows.map(stoneCard).join('');
        }
      }
      if (!html) {
        var filtered = !!(state.q || (state.text || '').trim());
        html = '<div class="empty"><div>' + (filtered ? '没有符合筛选条件的璞石。' : '当前分类暂无璞石。') + '</div>' +
          (filtered ? '<button type="button" class="gmb-chip gmb-reset" data-reset-filter="1">清空搜索与品质筛选</button>' : '') + '</div>';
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
      var chips = [{ value: '', label: '全部' }].concat(qTiers().map(function (q) {
        return { value: q, label: qName(q) || '未识别', count: counts[q] || 0 };
      }).filter(function (item) { return item.count; }));
      box.innerHTML = '<span class="chip-label">璞石品质</span>' + chips.map(function (item) {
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
          cfgText(stone.name, '未识别璞石') + '</b><span>' + esc(advice.text) + '</span></div>';
      }).join('');
      if (!html) {
        if (bag.length) {
          html = '<div class="gmb-tip info"><b>背包还有璞石</b><span>想求稳看「选石指南」里较差估值高的玉料，想冲档看最高档命中率高的玉料。</span></div>';
        } else {
          html = '<div class="gmb-tip info"><b>暂无璞石</b><span>可查看「选石指南」比较各玉料分布，或到杂货铺货架按声望解锁购买。</span></div>';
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
        box.innerHTML = '<div class="empty">该品质暂无配置。</div>';
        return;
      }
      // 最高价格带可能几乎不可达（如白/绿冲橙档常接近 0%），冲高参考改用 90 分位估值而非一排 0.0%。
      var byTop = rows.slice().sort(function (a, b) {
        return ((b.stats || {}).p90 || 0) - ((a.stats || {}).p90 || 0);
      }).slice(0, 3);
      var bySafe = rows.slice().sort(function (a, b) {
        return ((b.stats || {}).p10 || 0) - ((a.stats || {}).p10 || 0);
      }).slice(0, 3);
      var reco = '<div class="gmb-reco"><div><b>冲高估值</b>' +
        byTop.map(function (t) {
          return '<span>' + cfgText(t.variant || t.name, '未识别玉料') + '<i>较好 ' + fmt((t.stats || {}).p90 || 0) + '</i></span>';
        }).join('') + '</div><div><b>求稳</b>' +
        bySafe.map(function (t) {
          return '<span>' + cfgText(t.variant || t.name, '未识别玉料') + '<i>较差 ' + fmt((t.stats || {}).p10 || 0) + '</i></span>';
        }).join('') + '</div></div>';
      box.innerHTML = reco + '<div class="gmb-table-wrap"><table class="gmb-table"><thead><tr>' +
        '<th>玉料</th><th>风格</th><th>满解估值（较差~较好）</th><th>最低档</th><th>最高档</th><th>参考价</th>' +
        '</tr></thead><tbody>' + rows.map(function (t) {
          var stats = t.stats || {};
          var bands = stats.bands || [];
          var top = bands[bands.length - 1] || {};
          var first = bands[0] || {};
          return '<tr>' +
            '<td>' + cfgText(t.variant || t.name, '未识别玉料', 'b') +
              (t.family ? '<small data-loc="raw">' + esc(t.family) + '</small>' : '') + '</td>' +
            '<td>' + esc(stats.risk || '—') + (stats.spread ? '<small>波动 ' + stats.spread + 'x</small>' : '') + '</td>' +
            '<td>' + fmt(stats.p10 || 0) + ' ~ ' + fmt(stats.p90 || 0) + '<small>常见 ' + fmt(stats.p50 || 0) + '</small></td>' +
            '<td>' + (stats.low_chance !== undefined ? Number(stats.low_chance).toFixed(1) + '%' : '—') +
            '<small>' + (first.min_value !== undefined ? fmt(first.min_value) : '') + '</small></td>' +
            '<td class="gmb-hot">' + (stats.top_chance !== undefined ? Number(stats.top_chance).toFixed(1) + '%' : '—') +
            '<small>' + (top.min_value ? fmt(top.min_value) : '') + '</small></td>' +
            '<td>' + fmt(t.base_price || 0) + '</td>' +
            '</tr>';
        }).join('') + '</tbody></table></div>' +
        '<div class="gmb-hint">同品质同价，差异主要在裂纹与玉纹数量/类型权重；「稳健 / 均衡 / 波动 / 高风险」按模拟估值离散度（较好÷较差倍数）划分。' +
        '<br>「较差 / 常见 / 较好」对应模拟分布的 10% / 50% / 90% 分位：约一成结果比「较差」更低，不是保底；未计天赋与个别特殊规则加成。</div>';
    }

    function embryoTag(embryo) {
      var metaText = [embryo.realm_name, embryo.slot_name].filter(Boolean).join(' ');
      var priceText = (embryo.price !== undefined && embryo.price !== null) ? ('兑换价 ' + fmt(embryo.price)) : '';
      var sub = [metaText, priceText].filter(Boolean).join(' · ');
      return '<span class="gmb-tag">' + cfgText(embryo.name, '未识别器胚') +
        (sub ? '<small>' + esc(sub) + '</small>' : '') + '</span>';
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
        html += '<div class="gmb-group gmb-qgroup ' + qCls(quality) + '">' + esc(qName(quality)) + '色璞石<span>' + rows.length + ' 档</span></div>' +
          '<div class="gmb-table-wrap"><table class="gmb-table"><thead><tr>' +
          '<th>价格带</th><th>解锁门槛</th><th>可换器胚（含兑换价）</th></tr></thead><tbody>' +
          rows.map(function (band) {
            return '<tr><td>' + cfgText(band.name, '未识别价格带', 'b') + '</td><td>' + fmt(band.min_value) + '</td>' +
              '<td class="gmb-embryos">' + (band.embryos || []).map(embryoTag).join('') + '</td></tr>';
          }).join('') + '</tbody></table></div>';
      });
      var exclusive = bands.filter(function (band) { return band.exclusive_item_id; });
      if (exclusive.length) {
        html += '<div class="gmb-group">专属璞石<span>' + exclusive.length + ' 条</span></div>';
        html += exclusive.map(function (band) {
          var item = (meta.items || {})[String(band.exclusive_item_id)] || {};
          return '<div class="gmb-exclusive">' + cfgText(item.name, '未识别璞石', 'b') +
            '<span>门槛 ' + fmt(band.min_value) + '</span><em class="gmb-embryos">' +
            (band.embryos || []).map(embryoTag).join('') + '</em></div>';
        }).join('');
      }
      box.innerHTML = html || '<div class="empty">暂无兑换配置。</div>';
    }

    function renderBuyers() {
      var box = document.getElementById('gmb-buyers');
      if (!box) return;
      var constants = meta.constants || {};
      var rows = meta.buyers || [];
      var best = rows.filter(function (buyer) { return Number(buyer.offer_min) >= 100; });
      var worst = rows.filter(function (buyer) { return Number(buyer.offer_max) < 100; });
      var reco = '<div class="gmb-reco"><div><b>优先卖</b>' +
        (best.length ? best.map(function (buyer) {
          return '<span>' + cfgText(buyer.name, '未识别收购商') + '<i>' + buyer.offer_min + '%~' + buyer.offer_max + '%</i></span>';
        }).join('') : '<span class="gmb-hint">暂无报价下限 ≥100% 的买家</span>') + '</div><div><b>尽量拒绝</b>' +
        (worst.length ? worst.map(function (buyer) {
          return '<span>' + cfgText(buyer.name, '未识别收购商') + '<i>' + buyer.offer_min + '%~' + buyer.offer_max + '%</i></span>';
        }).join('') : '<span class="gmb-hint">暂无报价上限 &lt;100% 的买家</span>') + '</div></div>';
      box.innerHTML = reco + '<div class="gmb-table-wrap"><table class="gmb-table"><thead><tr>' +
        '<th>收购商</th><th>身份</th><th>报价区间</th><th>建议</th><th>当前状态</th>' +
        '</tr></thead><tbody>' + rows.map(function (buyer) {
          var tone = Number(buyer.offer_min) >= 100 ? 'good' : (Number(buyer.offer_max) < 100 ? 'bad' : 'normal');
          var advice = Number(buyer.offer_min) >= 100 ? '优先卖给他' : (Number(buyer.offer_max) < 100 ? '报价整体低于估价，尽量拒绝' : '部分报价高于估价，看具体出价');
          var statusText = buyer.cooldown_left
            ? ('冷却中（剩 ' + Number(buyer.cooldown_left) + ' 次来访）') : (buyer.cooldown_until ? '冷却中' : '可来访');
          return '<tr><td>' + cfgText(buyer.name, '未识别收购商', 'b') + '</td><td>' +
            (buyer.title ? cfgText(buyer.title, '') : '') + '</td>' +
            '<td class="gmb-' + tone + '">' + buyer.offer_min + '%~' + buyer.offer_max + '%</td>' +
            '<td>' + esc(advice) + '</td><td>' + statusText + '</td></tr>';
        }).join('') + '</tbody></table></div>' +
        '<div class="gmb-hint">报价按买家倍率乘报价时的当前估价计算；「当前状态」按存档冷却字典与来访事件轮次判断。' +
        '冷却在来访时开始计算、按来访事件轮次恢复（当前配置值 ' + Number(constants.npc_cooldown_turns || 0) + '，不是游戏天数或回合）。</div>';
    }

    var statusChips = [
      { value: 'active', label: '待处理', count: summary.untouched + summary.in_progress },
      { value: 'done', label: '已兑换', count: summary.exchanged },
      { value: 'all', label: '全部', count: (summary.untouched || 0) + (summary.in_progress || 0) + (summary.exchanged || 0) }
    ];
    var tabs = [
      { key: 'mine', label: '我的璞石', count: summary.untouched + summary.in_progress },
      { key: 'guide', label: '选石指南' },
      { key: 'bands', label: '兑换图鉴' },
      { key: 'buyers', label: '收购商', count: (meta.buyers || []).length },
      { key: 'notes', label: '说明' }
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
      '<span>背包 <b>' + fmt(summary.bag_total) + '</b> 块</span>' +
      '<span>未开 <b>' + fmt(summary.untouched) + '</b></span>' +
      '<span>进行中 <b>' + fmt(summary.in_progress) + '</b></span>' +
      '<span>已兑换 <b>' + fmt(summary.exchanged) + '</b></span>' +
      '<span>最高当前估价 <b>' + fmt(summary.best_value) + '</b></span>' +
      (summary.active_offers ? '<span class="gmb-live-offer">当前有效报价 <b>' + fmt(summary.active_offers) + '</b></span>' : '') +
      '</div>' +
      '<div class="gmb-subnav" id="gmb-subnav">' + tabs.map(function (tab) {
        return '<button type="button" class="gmb-tab' + (state.tab === tab.key ? ' on' : '') +
          '" data-tab="' + tab.key + '">' + esc(tab.label) +
          (tab.count !== undefined ? '<i>' + tab.count + '</i>' : '') + '</button>';
      }).join('') + '</div>' +
      '<div class="gmb-panel" data-panel="mine">' +
      '<div class="gmb-toolbar"><input type="text" id="gmb-search" placeholder="搜玉料名 / 词缀" value="' + esc(state.text) + '"></div>' +
      '<div class="gmb-filter-bar"><div class="gmb-chips" id="gmb-qchips"></div>' +
      '<div class="gmb-chips" id="gmb-statuschips">' + statusChips.map(function (item) {
        return '<button type="button" class="gmb-chip' + (state.status === item.value ? ' on' : '') +
          '" data-status="' + item.value + '">' + esc(item.label) +
          '<i>' + item.count + '</i></button>';
      }).join('') + '</div></div>' +
      '<div id="gmb-list"></div>' +
      '<div class="gmb-advice-box"><div class="gmb-sec-h">下一步建议</div><div id="gmb-advice"></div></div>' +
      '<details class="gmb-advanced"><summary>高级：复盘透视（会剧透）</summary>' +
      '<label class="gmb-switch"><input type="checkbox" id="gmb-spoiler"' +
      (state.spoiler ? ' checked' : '') + '> 显示未刮开的玉纹/裂痕与精确满解估值</label>' +
      '<div class="gmb-hint">读取的是存档里已经生成、但游戏尚未刮开的数据；只适合开完/卖完后复盘，默认关闭。</div>' +
      '</details></div>' +
      '<div class="gmb-panel" data-panel="guide" hidden><section class="gmb-sec">' +
      '<div class="gmb-sec-h">选石指南</div>' +
      '<div class="gmb-hint">非专属璞石按品质分组对比模拟分布；先看推荐，再查表。</div>' +
      '<div class="gmb-chips" id="gmb-guide-chips"></div><div id="gmb-guide"></div></section></div>' +
      '<div class="gmb-panel" data-panel="bands" hidden><section class="gmb-sec">' +
      '<div class="gmb-sec-h">兑换图鉴</div>' +
      '<div class="gmb-hint">完全解开后才能兑换：普通璞石按品质与当前估值解锁价格带，同品质低档达标后高档累计开放，具体器胚按各自兑换价判定；专属璞石走专属价格带。选中器胚后的余值折算为边角料物品（天赋「胚成有余」可降低普通兑换消耗，未计入下图原价）。</div>' +
      '<div id="gmb-bands"></div></section></div>' +
      '<div class="gmb-panel" data-panel="buyers" hidden><section class="gmb-sec">' +
      '<div class="gmb-sec-h">收购商</div><div id="gmb-buyers"></div></section></div>' +
      '<div class="gmb-panel" data-panel="notes" hidden><section class="gmb-sec">' +
      '<div class="gmb-sec-h">推算说明与数据来源</div>' +
      '<p class="gmb-note-p">满解估值：完全解开时按「玉肉基础价 + 各普通玉纹加成（取配置 floor_add 与 基础价×ratio_add 较高者）」相加，乘模板价格系数与裂痕折损系数（折损系数有最低下限），天成玉纹再按倍率放大并保底；完全解开石块的精确估值优先采用存档当前估价（含天赋）。</p>' +
      '<p class="gmb-note-p">未开石的「较差 / 常见 / 较好」与档位概率按该模板自身权重模拟；进行中的璞石按「已看见的玉肉/玉纹/裂痕 + 模板权重」重新抽样，不会把未看见的玉纹/裂痕当作已知条件。分布模拟不含天赋增减益，实际以游戏内结算为准。</p>' +
      '<p class="gmb-note-p">出售参考：收购商报价 = 报价时当前估价 × 买家倍率（报价生成时锁定，有效报价 status 为未处理态才显示）；完全解开后的游戏内直接出售按当前估价 × 物品出售系数结算灵石。</p>' +
      '<p class="gmb-note-p">数据来源：赌石璞石模板、玉肉、裂痕、玉纹、兑换价格带、收购商、杂货铺货架与城镇声望配置表；存档来源：playerModel.gamble_stone 与背包。</p>' +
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
