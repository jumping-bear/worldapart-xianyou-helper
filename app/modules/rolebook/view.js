/* 人物图鉴：以"现在在哪、他和我什么关系、能对他做什么"为主线的 NPC 档案墙。 */
(function () {
  'use strict';
  var STORE_KEY = 'worldapart.rolebook.filters.v9';
  var DEFAULTS = {
    q: '', state: 'alive', rel: '', evil: '', realm: '', sect: '', personality: '', region: '', loc: '',
    met: 0, dao: 0, friend: 0, housed: 0, evilneg: 0,
    safe: 0, spar: 0, steal: 0, merchant: 0, attackable: 0, memoria: 0, bondanim: 0,
    talent: 0, mortal: 0,
    sort: 'relevance'
  };
  var PAGE = 48;  // 分批渲染步长
  var filters = Object.assign({}, DEFAULTS, store.get(STORE_KEY, {}));
  var view = null, drawer = null, mask = null, lastData = null;
  var shown = PAGE, currentRows = [], currentMeta = null;

  function persist() { store.set(STORE_KEY, filters); }
  function num(v) { return Number(v || 0); }
  function pad(v) { return String(v == null ? '' : v); }
  function t(zh, en) {
    var enMode = (typeof LANG !== 'undefined' && LANG === 'en') || window.XY_LANG === 'en';
    return enMode ? (en || zh) : zh;
  }
  function rawSpan(s) { return s ? '<span data-loc="raw">' + esc(s) + '</span>' : ''; }
  function topicDetailHtml(item) {
    if (!item) return '';
    var rows = [];
    if (item.mood_topic) rows.push('<div class="rolebook-topic-badge">' +
      esc(t('心情话题', 'Mood topic')) + '</div>');
    if (item.mood) rows.push('<div class="rolebook-topic-row"><span>' +
      esc(t('触发心情', 'Mood')) + '</span>' + rawSpan(item.mood) + '</div>');
    if (item.mood_desc) rows.push('<div class="rolebook-topic-row"><span>' +
      esc(t('心情说明', 'Mood note')) + '</span>' + rawSpan(item.mood_desc) + '</div>');
    if (item.reward) rows.push('<div class="rolebook-topic-row"><span>' +
      esc(t('完成奖励', 'Reward')) + '</span>' + rawSpan(item.reward) + '</div>');
    if (item.goal) rows.push('<div class="rolebook-topic-goal"><div class="rolebook-topic-goal-label">' +
      esc(t('达成条件', 'Goal')) + '</div><div class="rolebook-topic-goal-text" data-loc="raw">' +
      esc(item.goal) + '</div></div>');
    if (!rows.length) rows.push('<p class="rolebook-note">' +
      esc(t('暂无话题详情。', 'No topic details.')) + '</p>');
    return '<div class="rolebook-topic-detail-head" data-loc="raw">' + esc(item.name) + '</div>' +
      rows.join('');
  }
  function isFallbackText(s) {
    return !s || s === '未识别角色' || s === '未识别天赋' || s === '无门无派' || s === '未知门派' || s === '未知';
  }
  function personNameHtml(s) {
    return (s === '你') ? esc(t('你', 'You')) : rawName(s);
  }
  function sexText(s) {
    var map = { '男': 'Male', '女': 'Female', '其他': 'Other', '未知': 'Unknown' };
    return map[s] ? t(s, map[s]) : t('未知', 'Unknown');
  }
  function killMode(c) {
    if (c.can_kill !== undefined && c.can_kill !== null && c.can_kill !== '') return Number(c.can_kill);
    return c.killable ? 1 : 3; // 旧快照无 can_kill 字段时兼容回退
  }
  function canAttackCfg(c) {
    if (c.attackable !== undefined && c.attackable !== null) return !!c.attackable;
    var m = killMode(c);
    return m === 1 || m === 2;
  }
  function rawCfg(s) { return isFallbackText(s) ? esc(s || '') : rawSpan(s); }
  function rawName(s) {
    return (s && s !== '未识别角色') ? rawSpan(s) : esc(s || t('未识别角色', 'Unrecognized character'));
  }
  function relocate(root) {
    if (window.XY_LANG === 'en' && typeof localize === 'function' && root) localize(root);
  }
  var collator = (typeof Intl !== 'undefined' && Intl.Collator) ? new Intl.Collator('zh-CN') : null;
  function cmpText(a, b) {
    a = String(a || ''); b = String(b || '');
    if (collator) return collator.compare(a, b);
    return a < b ? -1 : (a > b ? 1 : 0);
  }

  // 真实头像：来自头像快照的 dataURI；无头像回退首字母圆牌
  function avatarHtml(c, cls, map, pics) {
    var ref = (map || {})[String(c.id)] || '';
    var uri = ref.indexOf('data:') === 0 ? ref : ((pics || {})[ref] || '');
    var ch = (c.name || '?').slice(0, 1);
    var chHtml = c.name ? '<span data-loc="raw">' + esc(ch) + '</span>' : esc('?');
    if (uri) {
      return '<span class="rolebook-avatar has-img ' + (cls || '') + '">' +
        '<span class="rolebook-avatar-initial">' + chHtml + '</span>' +
        '<img src="' + esc(uri) + '" alt="' + esc(c.name || '') + '" loading="lazy" ' +
        'onerror="this.style.display=\'none\'"></span>';
    }
    return '<span class="rolebook-avatar ' + (cls || '') + '"><span>' + chHtml + '</span></span>';
  }

  // 卡片只保留玩家做决策会用到的能力标记
  // 在世 = 当前世界可交互；已寿终/已退隐/尚未登场都不能再攻击、切磋或交易。
  function isAlive(c) { return !!(c.present && !c.gone); }
  function hasSpecial(c) { return !!(c.special_name && isAlive(c)); }
  var ROLE_EN = {
    '师尊': 'Master', '弟子': 'Disciple', '道侣': 'Dao Companion', '朋友': 'Friend',
    '仇敌': 'Enemy', '冰封': 'Frozen Relation', '已故': 'Deceased Relation'
  };
  function roleLabel(r) { return ROLE_EN[r] ? t(r, ROLE_EN[r]) : r; }
  function abilityIcons(c) {
    var alive = isAlive(c), out = [];
    function ico(cls, zh, en, tipZh, tipEn) {
      out.push('<span class="rolebook-ico ' + cls + '" title="' + esc(t(tipZh, tipEn)) + '">' + esc(t(zh, en)) + '</span>');
    }
    if (c.met) ico('rolebook-ico-met', '相识', 'Met', '有交情', 'Acquainted');
    if (c.housed) ico('rolebook-ico-house', '入住', 'Housed', '已入住仙居', 'Housed in your home');
    if (c.dao) ico('rolebook-ico-dao', '道侣', 'Dao', '道侣', 'Dao companion');
    if (alive && c.spar) ico('rolebook-ico-spar', '切磋', 'Spar', '可切磋', 'Spar');
    if (alive && c.steal) ico('rolebook-ico-steal', '偷窃', 'Steal', '可偷窃', 'Steal');
    if (alive && c.merchant) ico('rolebook-ico-mer', '商人', 'Trader', '商人', 'Merchant');
    if (c.memoria) ico('rolebook-ico-mem', '留影', 'Memoria', '留有影像', 'Has memoria');
    if (c.bond_anim) ico('rolebook-ico-bond', '结缘', 'Bond', '有结缘动画（结为道侣后收录）', 'Has bond animation (recorded after becoming companions)');
    return out.join('');
  }

  function evilClass(v) { return v < 0 ? 'bad' : (v > 0 ? 'good' : 'mid'); }
  function evilBand(c) {
    var cls = evilClass(c.evil);
    return '<div class="rolebook-band rolebook-band-' + cls + '" title="' + esc(t('善恶值 ', 'Karma ') + c.evil) + '">' +
      '<div class="rolebook-band-axis"></div>' +
      '<div class="rolebook-band-dot" style="left:' + c.evil_pos + '%"></div></div>';
  }

  function roleTags(c) {
    return (c.roles || []).map(function (r) {
      return '<span class="rolebook-role rolebook-role-' + esc(r) + '">' + esc(roleLabel(r)) + '</span>';
    }).join('');
  }

  // 零层寿命徽标：不硬写「凡人」（零层还含灵兽/灵宠，layerZeroShowText 各异）
  function lifespanText(c) {
    if (!c.mortal) return '';
    if (c.lifespan_protected) return t('寿元受剧情保护', 'Lifespan protected');
    if (c.remaining_years == null) return t('余寿未知', 'Lifespan unknown');
    return c.remaining_years < 0
      ? t('已超寿元', 'Lifespan exceeded')
      : t('余寿 ' + c.remaining_years + ' 年', c.remaining_years + ' yrs left');
  }
  // 凡人寿命徽标：剧情保护 > 已超寿元 > 余寿若干年；修士与已退隐的人不显示
  function lifespanHtml(c) {
    if (!c.mortal || c.gone) return '';
    var cls = c.lifespan_protected ? ' rolebook-lifespan-prot'
      : (c.remaining_years != null && c.remaining_years < 0 ? ' rolebook-lifespan-over' : '');
    return '<span class="rolebook-lifespan' + cls + '">' + esc(lifespanText(c)) + '</span>';
  }

  function optList(values, selected, allLabel, rawFn) {
    var html = '<option value="">' + esc(allLabel) + '</option>';
    values.forEach(function (v) {
      var rawAttr = (rawFn && rawFn(v)) ? ' data-loc="raw"' : '';
      html += '<option value="' + esc(v) + '"' + rawAttr + (String(selected) === String(v) ? ' selected' : '') +
        '>' + esc(v) + '</option>';
    });
    return html;
  }

  // 地点按地区分组：新增地图/子地点直接从存档数据派生，不需要改代码。
  function locOptions(npcs, selected) {
    var groups = {};
    npcs.forEach(function (c) {
      if (!c.loc_name) return;
      var region = c.region || '其他';
      groups[region] = groups[region] || {};
      groups[region][c.loc_name] = 1;
    });
    var html = '<option value="">' + esc(t('全部地点', 'All locations')) + '</option>';
    Object.keys(groups).sort().forEach(function (region) {
      var rlabel = region === '其他' ? t('其他', 'Other') : region;
      html += '<optgroup label="' + esc(rlabel) + '">' +
        Object.keys(groups[region]).sort().map(function (name) {
          return '<option value="' + esc(name) + '" data-loc="raw"' +
            (selected === name ? ' selected' : '') + '>' + esc(name) + '</option>';
        }).join('') + '</optgroup>';
    });
    return html;
  }

  function tierName(meta, key, idx) {
    var t = ((meta || {})[key] || [])[num(idx)];
    return t ? t.name : '';
  }
  function tierDesc(meta, key, idx) {
    var t = ((meta || {})[key] || [])[num(idx)];
    return t ? (t.desc || '') : '';
  }

  // 位置两层：主=空间名，副=完整路径/地区。不在存档里的如实标注，不用配置常驻地兜底。
  function placeLines(c) {
    if (c.present && !c.gone) {
      if (!c.loc_name && !c.loc) {
        return { main: t('位置未记录', 'Location unrecorded'),
          sub: t('存档未提供可识别的地点', 'No recognized location in save'), off: true, statusOnly: true };
      }
      return { main: c.loc_name || c.loc, sub: c.loc, off: false, hasLoc: true };
    }
    if (c.present && c.gone) {
      return c.gone_reason === 'dead'
        ? { main: t('已寿终', 'Deceased'), sub: t('已不在当前世界', 'No longer in this world'), off: true, statusOnly: true }
        : { main: t('已退隐', 'Retired'), sub: t('已不在当前世界', 'No longer in this world'), off: true, statusOnly: true };
    }
    return { main: t('尚未登场', 'Not yet appeared'), sub: t('当前存档尚未出现', 'Not present in this save'), off: true, statusOnly: true };
  }
  function placeText(c) { return placeLines(c).main; }

  // 相关性权重：与我有关的人排在最前
  function relevance(c) {
    var w = 0;
    if (c.roles && c.roles.length) w += 10 + c.roles.length;
    if (c.dao) w += 6;
    if (c.housed) w += 5;
    if (hasSpecial(c)) w += 8;
    if (c.met) w += 4;
    if (c.memoria) w += 2;
    return w;
  }

  function match(c) {
    if (filters.q) {
      if (!c._hay) {
        var relHay = [];
        var nr = c.npc_rels || {};
        Object.keys(nr).forEach(function (k) { relHay.push(k); (nr[k] || []).forEach(function (n) { relHay.push(n); }); });
        var lr = c.live_rels || {};
        Object.keys(lr).forEach(function (k) { relHay.push(k); (lr[k] || []).forEach(function (n) { relHay.push(n); }); });
        c._hay = (c.name + ' ' + c.title + ' ' + c.sect + ' ' + c.personality + ' ' + c.realm +
          ' ' + c.realm_short + ' ' + c.loc + ' ' + c.region + ' ' +
          (c.roles || []).join(' ') + ' ' + relHay.join(' ')).toLowerCase();
      }
      if (c._hay.indexOf(filters.q.toLowerCase()) < 0) return false;
    }
    // 善恶筛选直接对应 tbnpcevildesc 配置档位（t:0..n），避免「中庸==0」漏掉 0..199 区间
    if (filters.evil) {
      if (filters.evil.indexOf('t:') === 0) {
        if (num(c.evil_tier) !== num(filters.evil.slice(2))) return false;
      } else if (filters.evil === 'bad' && !(c.evil < 0)) return false;
      else if (filters.evil === 'mid' && c.evil !== 0) return false;
      else if (filters.evil === 'good' && !(c.evil > 0)) return false;
    }
    if (filters.realm && c.realm_short !== filters.realm && c.realm !== filters.realm) return false;
    if (filters.sect && c.sect !== filters.sect) return false;
    if (filters.region && c.region !== filters.region) return false;
    if (filters.loc && c.loc_name !== filters.loc) return false;
    if (filters.personality && c.personality !== filters.personality) return false;
    if (filters.state === 'alive' && !isAlive(c)) return false;
    if (filters.state === 'dead' && c.gone_reason !== 'dead') return false;
    if (filters.state === 'retired' && c.gone_reason !== 'retired') return false;
    if (filters.state === 'absent' && c.gone_reason !== 'absent') return false;
    if (filters.met && !c.met) return false;
    if (filters.special && !hasSpecial(c)) return false;
    if (filters.dao && !c.dao) return false;
    if (filters.friend && (c.roles || []).indexOf('朋友') < 0) return false;
    if (filters.housed && !c.housed) return false;
    if (filters.evilneg && !(c.evil < 0)) return false;
    // 攻击/切磋/偷窃/交易都只对“在世”的人生效：寿终、退隐、未登场的人已无法交互。
    if (filters.safe && !(c.safe_target && isAlive(c))) return false;
    if (filters.spar && !(c.spar && isAlive(c))) return false;
    if (filters.steal && !(c.steal && isAlive(c))) return false;
    if (filters.merchant && !(c.merchant && isAlive(c))) return false;
    if (filters.attackable && !(canAttackCfg(c) && isAlive(c))) return false;
    if (filters.memoria && !c.memoria) return false;
    if (filters.bondanim && !c.bond_anim) return false;
    if (filters.talent && !(c.talents || []).length) return false;
    if (filters.mortal && !c.mortal) return false;
    if (filters.rel) {
      if (filters.rel === 'met') { if (!c.met) return false; }
      else if ((c.roles || []).indexOf(filters.rel) < 0) return false;
    }
    return true;
  }

  function sortRows(rows) {
    var by = filters.sort;
    // 安全击杀视角：先把"现在就能去杀的"排前面，再按恶名从重到轻
    if (by === 'safe' || (filters.safe && by === 'relevance')) {
      function rank(c) {
        if (c.safe_now) return 0;
        return c.present && !c.gone ? 1 : 2;
      }
      return rows.sort(function (a, b) {
        return rank(a) - rank(b) || a.evil - b.evil || cmpText(a.name, b.name);
      });
    }
    rows.sort(function (a, b) {
      if (by === 'special') {
        return (hasSpecial(b) ? 1 : 0) - (hasSpecial(a) ? 1 : 0) || cmpText(a.name, b.name);
      }
      if (by === 'relevance') return relevance(b) - relevance(a) || a.id - b.id;
      if (by === 'id') return a.id - b.id;
      if (by === 'name') return cmpText(a.name, b.name);
      if (by === 'evil') return a.evil - b.evil;
      if (by === 'evilDesc') return b.evil - a.evil;
      if (by === 'favor') return b.favor - a.favor;
      if (by === 'layer') return b.layer_order - a.layer_order;
      if (by === 'lifespan') return lifespanRank(a) - lifespanRank(b) || a.id - b.id;
      return a.id - b.id;
    });
    return rows;
  }

  // 剩余寿元升序：凡人按余寿从少到多排前（已超寿元为负自然在最前），修士排最后
  function lifespanRank(c) {
    if (c.mortal && c.remaining_years != null) return c.remaining_years;
    return 1e9;
  }

  // 击杀规则：新版取 tbreputationchangerule(sourceType=2)（meta.kill_rules），
  // 旧快照兼容回退 meta.alignment_rules，不崩页。
  function killRuleOf(c, meta) {
    meta = meta || {};
    var rules, i;
    if (meta.kill_rules) {
      rules = meta.kill_rules || [];
      var idx = num(c.kill_rule);
      if (idx < 0 || idx >= rules.length) return null;
      var r = rules[idx];
      if (!r || r.align_delta === undefined) return null;
      return {
        newer: true, align_delta: num(r.align_delta), city_delta: num(r.city_delta),
        sect_delta: num(r.sect_delta), desc: r.desc || ''
      };
    }
    rules = meta.alignment_rules || [];
    var id = num(c.kill_rule);
    for (i = 0; i < rules.length; i++) {
      if (num(rules[i].id) === id) {
        var o = rules[i];
        return {
          newer: false, kind: o.kind, good_delta: num(o.good_delta), evil_delta: num(o.evil_delta),
          align_delta: num(o.good_delta) - num(o.evil_delta),
          city_delta: num(o.city_rep), sect_delta: num(o.sect_rep), desc: o.desc || ''
        };
      }
    }
    return null;
  }
  function signed(v) { return (v > 0 ? '+' : '') + v; }
  function killSummary(c, meta) {
    var rule = killRuleOf(c, meta);
    if (!rule) return t('未查到击杀结算规则', 'No kill settlement rule found');
    if (!rule.newer) {
      return t('善恶变化 ', 'Karma ') + signed(rule.align_delta) + ' · ' +
        t('城镇声望 ', 'Town rep ') + signed(rule.city_delta);
    }
    return t('善恶值 ', 'Karma ') + signed(rule.align_delta) +
      (rule.city_delta ? ' · ' + t('城镇声望 ', 'Town rep ') + signed(rule.city_delta) : '') +
      (rule.sect_delta ? ' · ' + t('宗门声望 ', 'Sect rep ') + signed(rule.sect_delta) : '');
  }

  // 天赋品质色与页面共享 .q0-.q5（QUALITY_COLORS）同源：0白、1绿、2蓝、3紫、4黄、5红
  var QUALITY_COLORS = ['var(--ink-strong)', 'var(--ok-strong)', 'var(--purple)', 'var(--purple)', 'var(--gold-strong)', 'var(--danger-strong)'];
  function qualityColor(q) {
    var n = Number(q) || 0;
    return QUALITY_COLORS[Math.max(0, Math.min(n, QUALITY_COLORS.length - 1))];
  }

  // 卡片上列出全部天赋：只给名称 + 品质颜色，是否值得洗髓交给玩家自己判断。
  function talentStrip(c, meta) {
    var list = (c.talents || []).filter(Boolean);
    if (!list.length) return '';
    var tmeta = (meta && meta.talents) || {};
    var chips = list.map(function (item) {
      var id = (item && typeof item === 'object') ? String(item.id) : '';
      var info = tmeta[id] || {};
      var name = typeof item === 'string' ? item : (item.name || info.name || '未识别天赋');
      var locked = (item && typeof item === 'object') ? item.unlocked === false : false;
      var rawAttr = isFallbackText(name) ? '' : ' data-loc="raw"';
      return '<span' + rawAttr + ' class="rolebook-talent-chip' + (locked ? ' is-locked' : '') +
        '" style="--qcolor:' + qualityColor(info.quality) + '"' +
        (info.desc ? ' title="' + esc(info.desc) + '"' : '') + '>' + esc(name) + '</span>';
    }).join('');
    return '<div class="rolebook-card-talents"><span class="rolebook-talent-ico">✦</span>' + chips + '</div>';
  }

  function talentListHtml(c, meta) {
    var list = (c.talents || []).filter(Boolean);
    if (!list.length) return '<p class="rolebook-note">' + esc(t('这个角色没有配置天赋。', 'This character has no configured talents.')) + '</p>';
    var tmeta = (meta && meta.talents) || {};
    return '<div class="rolebook-talents">' + list.map(function (item) {
      var id = (item && typeof item === 'object') ? String(item.id) : '';
      var info = tmeta[id] || {};
      var name = (item && typeof item === 'object') ? (item.name || info.name || '未识别天赋') : item;
      var desc = info.desc || '';
      var locked = (item && typeof item === 'object') ? item.unlocked === false : false;
      var rawAttr = isFallbackText(name) ? '' : ' data-loc="raw"';
      return '<div class="rolebook-talent' + (locked ? ' is-locked' : '') +
        '" style="--qcolor:' + qualityColor(info.quality) + '">' +
        '<div class="rolebook-talent-head"><b' + rawAttr + '>' + esc(name) + '</b>' +
        (locked ? '<span class="rolebook-talent-lock">' + esc(t('未解锁', 'Locked')) + '</span>' : '') + '</div>' +
        (desc ? '<p data-loc="raw">' + esc(desc) + '</p>' : '') +
        '</div>';
    }).join('') + '</div>';
  }

  function cardHtml(c, meta, map, pics) {
    var cls = evilClass(c.evil);
    var badges = roleTags(c);
    var special = hasSpecial(c)
      ? '<span class="rolebook-special" title="' + esc(t('本月特殊互动入口', 'Monthly special interaction')) + '">' +
        esc(t('本月 · ', 'This month · ')) + rawSpan(c.special_name) + '</span>'
      : '';
    if (c.safe_target && isAlive(c)) {
      badges = '<span class="rolebook-safe" title="' + esc(killSummary(c, meta)) + '">' +
        esc(t('击杀不扣善恶', 'Kill: no karma loss')) + '</span>' + badges;
    }
    if (!badges) {
      badges = c.gone
        ? '<span class="rolebook-role-none">' + esc(c.gone_reason === 'dead' ? t('已寿终', 'Deceased') : t('已退隐', 'Retired')) + '</span>'
        : (c.met ? '<span class="rolebook-role-none">' + esc(t('有交情 · 暂无关系标签', 'Known · no role tag')) + '</span>'
          : (isAlive(c) ? '<span class="rolebook-role-none">' + esc(t('在世 · 尚未结识', 'In world · unacquainted')) + '</span>'
                        : '<span class="rolebook-role-none">' + esc(t('尚未登场', 'Not yet appeared')) + '</span>'));
    }
    var place = placeLines(c);
    var mainHtml = place.hasLoc ? rawSpan(place.main) : esc(place.main);
    var subHtml = place.hasLoc ? rawSpan(place.sub) : esc(place.sub);
    return '<article class="rolebook-card rolebook-card-' + cls + '" data-npc="' + c.id + '" tabindex="0">' +
      '<div class="rolebook-card-top">' + avatarHtml(c, '', map, pics) +
        '<div class="rolebook-card-id">' +
          '<div class="rolebook-card-name">' + rawName(c.name) + '</div>' +
          '<div class="rolebook-card-title">' + (c.title ? rawSpan(c.title) : rawCfg(c.sect)) + '</div>' +
          '<div class="rolebook-card-realm">' + rawCfg(c.realm || c.realm_short) + '</div>' +
        '</div></div>' +
      '<div class="rolebook-card-place' + (place.off ? ' rolebook-card-place-off' : '') + '" title="' + esc(place.sub) + '">' +
        '<span class="rolebook-pin">⌖</span>' +
        '<span class="rolebook-place-box"><span class="rolebook-place-main">' + mainHtml + '</span>' +
        '<span class="rolebook-place-sub">' + subHtml + '</span></span></div>' +
      '<div class="rolebook-card-badges">' + special + lifespanHtml(c) + badges + '</div>' +
      talentStrip(c, meta) +
      evilBand(c) +
      '<div class="rolebook-card-meta">' +
        '<span class="rolebook-evil-label rolebook-evil-' + cls + '">' +
          esc(t('善恶 ', 'Karma ') + c.evil) + '</span>' +
        '<span class="rolebook-tier">' + rawSpan(tierName(meta, 'evil_tiers', c.evil_tier)) + '</span>' +
        (c.favor ? '<span class="rolebook-favor">' + esc(t('好感 ', 'Favor ') + c.favor) + '</span>' : '') +
      '</div>' +
      '<div class="rolebook-card-icos">' + abilityIcons(c) + '</div>' +
      '</article>';
  }

  var CHIPS = [
    ['special', '本月可互动', 'Monthly interaction'], ['met', '有交情', 'Acquainted'],
    ['mortal', '未入境界', 'Pre-cultivation'], ['dao', '道侣', 'Dao companion'],
    ['friend', '朋友', 'Friends'], ['housed', '已入住', 'Housed'],
    ['evilneg', '负善恶', 'Negative karma'], ['safe', '击杀不扣善恶', 'Kill: no karma loss'],
    ['spar', '可切磋', 'Spar'], ['steal', '可偷窃', 'Steal'],
    ['merchant', '商人', 'Merchant'], ['attackable', '可攻击', 'Attackable'],
    ['memoria', '有留影', 'Has memoria'], ['bondanim', '有结缘动画', 'Has bond animation'],
    ['talent', '有天赋', 'Has talents']
  ];

  function updateCount(rows, total) {
    var info = $('rolebook-count');
    if (!info) return;
    var alive = rows.filter(isAlive).length;
    var met = rows.filter(function (c) { return c.met; }).length;
    var safeNow = rows.filter(function (c) { return c.safe_now; }).length;
    var STATE_LABEL = {
      alive: t('在世', 'Alive'), dead: t('已寿终', 'Deceased'), retired: t('已退隐', 'Retired'),
      absent: t('尚未登场', 'Not yet appeared'), '': t('全部', 'All')
    };
    info.innerHTML = esc(t('状态 ', 'State ')) + '<b>' + esc(STATE_LABEL[filters.state || ''] || '') + '</b> · ' +
      esc(t('命中 ', 'Matched ') + rows.length + ' / ' + total + ' ' + t('位', '')) +
      esc(t(' · 其中在世 ', ' · alive ') + alive) + esc(t(' · 有交情 ', ' · acquainted ') + met) +
      (filters.safe ? esc(t(' · 现在可动手 ', ' · actionable now ') + safeNow) : '');
  }

  function syncMoreBtn(m) {
    var more = $('rolebook-more-wrap');
    if (more) more.style.display = currentRows.length > shown ? '' : 'none';
    var btn = $('rolebook-more');
    if (btn) {
      var left = Math.max(0, currentRows.length - shown);
      btn.textContent = t('加载更多（还有 ', 'Load more (') + left + t(' 位）', ' left)');
    }
  }

  function renderCards(m, reset) {
    var meta = m.meta || {}, map = m.avatar_map || {}, pics = m.avatars || {};
    if (reset) shown = PAGE;
    currentMeta = meta;
    currentRows = sortRows((m.npcs || []).filter(match));
    updateCount(currentRows, (m.npcs || []).length);
    var box = $('rolebook-grid');
    if (!box) return;
    if (!currentRows.length) {
      box.innerHTML = '<div class="rolebook-empty">' + esc(t('没有符合条件的 NPC，试试放宽筛选或清空条件。', 'No NPC matches the current filters.')) + '</div>';
      var more0 = $('rolebook-more-wrap');
      if (more0) more0.style.display = 'none';
      relocate(box);
      return;
    }
    var slice = currentRows.slice(0, shown);
    box.innerHTML = slice.map(function (c) { return cardHtml(c, meta, map, pics); }).join('');
    relocate(box);
    syncMoreBtn(m);
  }

  function loadMore() {
    if (!lastData || currentRows.length <= shown) return;
    var start = shown;
    shown += PAGE;
    var box = $('rolebook-grid');
    if (!box) return;
    var slice = currentRows.slice(start, shown);
    var html = slice.map(function (c) {
      return cardHtml(c, currentMeta, lastData.avatar_map || {}, lastData.avatars || {});
    }).join('');
    if (box.insertAdjacentHTML) box.insertAdjacentHTML('beforeend', html);
    else box.innerHTML += html;
    relocate(box);
    syncMoreBtn(lastData);
  }

  function kv(k, v, isRaw) {
    return '<div class="rolebook-kv"><span>' + esc(k) + '</span><b>' +
      (isRaw ? rawCfg(pad(v)) : esc(pad(v))) + '</b></div>';
  }
  function section(title, body, extra) {
    return '<section class="rolebook-sec"><h4>' + esc(title) +
      (extra ? '<small>' + esc(extra) + '</small>' : '') + '</h4>' + body + '</section>';
  }

  function relGroupHtml(detail, titleText) {
    detail = detail || {};
    var keys = Object.keys(detail).filter(function (k) { return (detail[k] || []).length; });
    if (!keys.length) return '';
    var nodes = keys.map(function (label) {
      var people = (detail[label] || []).map(function (n) {
        return '<span class="rolebook-relperson">' + personNameHtml(n) + '</span>';
      }).join('');
      return '<div class="rolebook-relnode">' +
        '<span class="rolebook-rellabel" data-loc="raw">' + esc(label) + '</span>' +
        '<div class="rolebook-relpeople">' + people + '</div></div>';
    }).join('');
    return '<div class="rolebook-npcrels"><div class="rolebook-rel-label">' +
      esc(titleText) + '</div><div class="rolebook-relgrid">' + nodes + '</div></div>';
  }

  function relationHtml(c) {
    var roleHtml = (c.roles && c.roles.length)
      ? '<div class="rolebook-inline"><span>' + esc(t('与你的关系', 'Relation to you')) + '</span>' + roleTags(c) + '</div>'
      : '';
    var liveHtml = relGroupHtml(c.live_rels, t('人际与亲缘（实时关系·存档）', 'Live relations (from save)'));
    var cfgHtml = relGroupHtml(c.npc_rels, t('人际与亲缘（配置关系）', 'Character relations (config)'));
    if (!roleHtml && !liveHtml && !cfgHtml) {
      return '<p class="rolebook-note">' + esc(t('存档与配置里没有记录与此人相关的关系。', 'No relationship records for this character.')) + '</p>';
    }
    return roleHtml + liveHtml + cfgHtml;
  }

  function locationHtml(c) {
    var place = placeLines(c);
    var mainCls = place.off ? ' rolebook-place-unknown' : '';
    var note;
    if (isAlive(c)) {
      note = c.loc
        ? t('当前所在（存档实时），可直接前往寻找。', 'Live save location; can travel there directly.')
        : t('在世，但存档没有可识别的实时位置。', 'In world, but no recognized live location.');
    } else if (c.gone_reason === 'dead') {
      note = t('已寿终，当前世界找不到这个人。', 'Deceased; not in this world.');
    } else if (c.gone_reason === 'retired') {
      note = t('已退隐，当前世界找不到这个人。', 'Retired; not in this world.');
    } else {
      note = t('尚未登场，当前存档还没有这个人；不猜测地点。', 'Not yet appeared in this save; location not guessed.');
    }
    var live = place.hasLoc
      ? '<div class="rolebook-place-name" data-loc="raw">' + esc(place.main) + '</div>' +
        '<div class="rolebook-place-path" data-loc="raw">' + esc(c.loc) + '</div>'
      : '<div class="rolebook-place-name' + mainCls + '">' + esc(place.main) + '</div>' +
        '<div class="rolebook-place-path rolebook-place-unknown">' + esc(place.sub) + '</div>';
    return '<div class="rolebook-place-card">' +
      '<div class="rolebook-place-head"><span class="rolebook-place-ico">⌖</span>' +
        '<div class="rolebook-place-body"><b>' + esc(t('当前所在', 'Current location')) + '</b>' + live +
        '<small>' + esc(note) + '</small></div></div></div>';
  }

  // 击杀后果：按当前版本 tbreputationchangerule（sourceType=2 击杀结算）列出真实数值
  function killHtml(c, meta) {
    if (!isAlive(c)) {
      return '<p class="rolebook-note">' +
        esc(c.gone_reason === 'dead' ? t('已寿终，无法再攻击。', 'Deceased; cannot be attacked.')
          : c.gone_reason === 'retired' ? t('已退隐，当前世界无法攻击。', 'Retired; cannot be attacked in this world.')
            : t('尚未登场，无法攻击。', 'Not yet appeared; cannot be attacked.')) + '</p>';
    }
    var mode = killMode(c);
    var daoNote = c.dao ? esc(t('对方与你有道侣关系，动手会破坏关系。', ' This character is your Dao companion; attacking harms the relationship.')) : '';
    if (mode === 0 || mode === 3) {
      return '<p class="rolebook-note">' + esc(t('当前配置标记为不可攻击。', 'Marked non-attackable in current config.')) + daoNote + '</p>';
    }
    if (mode !== 1 && mode !== 2) {
      return '<p class="rolebook-note">' + esc(t('缺少或未识别攻击开放配置，保守按不可攻击处理。', 'Attack flag missing or unrecognized; conservatively treated as non-attackable.')) + daoNote + '</p>';
    }
    var mode2Note = mode === 2
      ? '<p class="rolebook-note rolebook-kill-warn">' +
        esc(t('配置可攻击，但常规胜利结算走重伤处理、不致死（特殊强制击杀除外）；此时下方击杀死亡奖惩不生效。',
          'Attackable in config, but normal victory applies severe injury rather than death (except special forced kills); the lethal kill deltas below do not apply to that normal branch.')) + '</p>'
      : '<p class="rolebook-kill-tip">' +
        esc(t('攻击前提：目标在世界内激活且非重伤状态；寿元保护只防寿终，不阻止攻击。', 'Attack requires target active in world and not severely wounded; lifespan protection only prevents lifespan death.')) + '</p>';
    var rule = killRuleOf(c, meta);
    if (!rule) {
      return '<p class="rolebook-note">' + esc(t('未查到此人的击杀结算奖惩配置，不臆测善恶与声望变化。', 'No matching kill settlement rule found; consequences not guessed.')) + '</p>';
    }
    var entries = [];
    var line, tip;
    if (rule.newer) {
      entries.push([t('善恶值', 'Karma'), rule.align_delta]);
      if (rule.city_delta) entries.push([t('城镇声望', 'Town rep'), rule.city_delta]);
      if (rule.sect_delta) entries.push([t('宗门声望', 'Sect rep'), rule.sect_delta]);
      line = entries.map(function (e) {
        var v = e[1], cls = v > 0 ? 'up' : (v < 0 ? 'down' : 'flat');
        return '<span class="rolebook-kill-delta rolebook-kill-' + cls + '">' + esc(e[0] + ' ' + signed(v)) + '</span>';
      }).join('<span class="rolebook-kill-sep">·</span>');
      var clsTip = rule.align_delta > 0
        ? t('击杀此人会提升善恶值（向善）。', 'Killing this character raises your Karma.')
        : (rule.align_delta < 0
          ? t('击杀此人会降低善恶值（生恶）。', 'Killing this character lowers your Karma.')
          : t('击杀不增减善恶值。', 'Killing does not change Karma.'));
      tip = '<p class="rolebook-kill-tip">' + esc(clsTip) + '</p>' +
        '<p class="rolebook-kill-tip">' + esc(t('声望按上方数值结算：城镇声望在对方所属城镇扣除/增加；宗门声望仅在对方有门派时结算。',
          'Reputation deltas apply as listed: town reputation where the NPC belongs; sect reputation only if they have a sect.')) + '</p>';
    } else {
      entries = [[t('善值', 'Good karma'), rule.good_delta], [t('恶值', 'Evil karma'), rule.evil_delta],
                 [t('城镇声望', 'Town rep'), rule.city_delta], [t('宗门声望', 'Sect rep'), rule.sect_delta]];
      line = entries.map(function (e) {
        var v = e[1], cls = v > 0 ? 'up' : (v < 0 ? 'down' : 'flat');
        return '<span class="rolebook-kill-delta rolebook-kill-' + cls + '">' + esc(e[0] + ' ' + signed(v)) + '</span>';
      }).join('<span class="rolebook-kill-sep">·</span>');
      tip = '<p class="rolebook-kill-tip rolebook-kill-warn">' +
        esc(t('当前为旧快照兼容数据，重建快照后将按当前版本规则重新计算。', 'Legacy snapshot data; rebuild snapshot to apply current rules.')) + '</p>';
    }
    var where = (c.safe_target && c.safe_now && (c.loc_name || c.loc))
      ? '<p class="rolebook-kill-tip">' + esc(t('当前所在：', 'Now at: ')) +
        '<b data-loc="raw">' + esc(c.loc_name || c.loc) + '</b></p>'
      : '';
    var chaseRows = (meta.chase || []).slice().sort(function (a, b) { return num(a.threshold) - num(b.threshold); });
    var chase = chaseRows.map(function (row, i) {
      var cond = i === 0 ? ('≤ ' + row.threshold) : ('(' + chaseRows[i - 1].threshold + ', ' + row.threshold + ']');
      return '<li>' + esc(cond) + ' → <b>' + esc(row.prob) + '%</b></li>';
    }).join('');
    return '<div class="rolebook-kill">' + mode2Note +
      '<div class="rolebook-kill-line">' + line + '</div>' +
      (rule.desc ? '<p class="rolebook-note rolebook-kill-raw" data-loc="raw">' + esc(rule.desc) + '</p>' : '') +
      tip + where +
      (chase ? '<div class="rolebook-chase"><span>' +
        esc(t('玩家自身善恶值触发被追杀的概率（区间左开右闭）', 'Chase chance triggered by player Karma (left-open intervals)')) +
        '</span><ul>' + chase + '</ul></div>' : '') +
      '</div>';
  }

  function favorHtml(c, meta) {
    var tiers = meta.intimacy_tiers || [];
    var idx = c.intimacy_index;
    var bars = tiers.map(function (t, i) {
      var on = idx >= 0 && i <= idx;
      var cur = idx === i;
      return '<div class="rolebook-stage' + (on ? ' on' : '') + (cur ? ' cur' : '') + '">' +
        '<span class="rolebook-stage-dot"></span>' +
        '<span class="rolebook-stage-name" data-loc="raw">' + esc(t.name) + '</span>' +
        '<span class="rolebook-stage-need">≥' + esc(t.min) + '</span></div>';
    }).join('');
    if (!c.met) {
      return '<p class="rolebook-note">' + esc(t('尚未结识，暂无好感记录。', 'Not yet acquainted; no favor records.')) + '</p>';
    }
    return '<p class="rolebook-lede">' + esc(t('好感 ', 'Favor ')) + '<b>' + esc(c.favor) + '</b>' +
      (c.intimacy_name ? ' ' + rawSpan(c.intimacy_name) : '') +
      (c.dao ? ' <span class="rolebook-dao-tag">' + esc(t('道侣', 'Dao Companion')) + '</span>' : '') + '</p>' +
      '<div class="rolebook-stages">' + bars + '</div>';
  }

  function housingHtml(c) {
    var text = c.housed ? t('已入住你的仙居', 'Housed in your home')
      : (c.housing_open ? t('未入住 · 仙居已开，可邀请', 'Not housed · home open, can invite') : t('未入住', 'Not housed'));
    return '<div class="rolebook-inline"><span>' + esc(t('住处', 'Housing')) + '</span>' +
      '<span class="rolebook-tag' + (c.housed ? ' rolebook-tag-gold' : '') + '">' + esc(text) + '</span></div>';
  }

  function specialHtml(c) {
    if (!hasSpecial(c)) {
      return '<p class="rolebook-note">' +
        esc(c.special_name && !isAlive(c)
          ? t('此人已不在当前世界，本月特殊互动入口已不可进行。', 'This NPC is not in the current world; the monthly interaction is unavailable.')
          : t('本月没有激活的特殊互动入口；这些入口每月刷新一次。', 'No active special interaction this month; entries refresh monthly.')) + '</p>';
    }
    return '<div class="rolebook-inline"><span>' + esc(t('本月互动', 'Monthly interaction')) + '</span>' +
      '<span class="rolebook-tag rolebook-tag-green">' + rawSpan(c.special_name) +
      (c.special_tag ? ' · ' + rawSpan(c.special_tag) : '') + '</span></div>' +
      (c.special_desc ? '<p class="rolebook-note" data-loc="raw">' + esc(c.special_desc) + '</p>' : '') +
      (c.special_type === 1
        ? '<p class="rolebook-note">' + esc(t('留影石：完成当前段后入口会清空，要等下一次每月刷新重新抽取，不是立刻出下一段。',
          'Memoria: entry clears after finishing the segment and re-rolls next monthly refresh.')) + '</p>'
        : '');
  }

  function actsHtml(c) {
    var alive = isAlive(c);
    var items = [
      [t('可结道侣', 'Can pair'), alive && c.dao_capable],
      [t('可切磋', 'Spar'), alive && c.spar],
      [t('可偷窃', 'Steal'), alive && c.steal],
      [t('商人', 'Merchant'), alive && c.merchant]
    ];
    var note = !alive
      ? '<p class="rolebook-note">' + esc(placeLines(c).main + t('，无法切磋、偷窃、交易或攻击。', ': cannot spar, steal, trade or attack.')) + '</p>'
      : (!canAttackCfg(c) ? '<p class="rolebook-note">' + esc(t('当前配置标记为不可攻击。', 'Marked non-attackable in current config.')) + '</p>'
        : (killMode(c) === 2 ? '<p class="rolebook-note">' + esc(t('可攻击但常规不致死（击败转重伤）。', 'Attackable, non-lethal by default (defeat applies severe injury).')) + '</p>' : ''));
    return '<div class="rolebook-acts">' + items.map(function (p) {
      return '<span class="rolebook-act' + (p[1] ? ' on' : ' off') + '">' +
        esc(p[0]) + ' ' + (p[1] ? '✓' : '×') + '</span>';
    }).join('') + '</div>' + note;
  }

  function openDrawer(c, meta, map, pics) {
    if (!drawer) return;
    var cls = evilClass(c.evil);
    var persona = (meta.personalities || {})[c.personality_id] || {};
    var linkBtn = (typeof entities !== 'undefined' && entities && entities.button)
      ? entities.button('rolebook', c.name, t('查看关联', 'Details')) : '';
    var titleHtml = c.title ? rawSpan(c.title) : esc(t('无称号', 'No title'));
    var html = '';
    html += '<div class="rolebook-drawer-head rolebook-head-' + cls + '">' +
      avatarHtml(c, 'rolebook-avatar-lg', map, pics) +
      '<div class="rolebook-drawer-id"><h3>' + rawName(c.name) + '</h3>' +
        '<div>' + titleHtml + ' · ' + rawCfg(c.sect) + '</div>' +
        '<div class="rolebook-drawer-sub">' + rawCfg(c.realm) + ' ' + linkBtn + '</div>' +
        (c.roles && c.roles.length ? '<div class="rolebook-drawer-roles">' + roleTags(c) + '</div>' : '') +
      '</div>' +
      '<button type="button" class="rolebook-close" aria-label="' + esc(t('关闭', 'Close')) + '">×</button></div>';

    html += '<div class="rolebook-drawer-body">';
    html += section(t('当前所在', 'Location'), locationHtml(c));
    html += section(t('是谁', 'Profile'),
      '<div class="rolebook-grid2">' +
      kv(t('身份', 'Title'), c.title || t('无', '—'), true) +
      kv(t('门派', 'Sect'), c.sect, true) +
      kv(t('境界', 'Realm'), c.realm, true) +
      kv(t('年龄', 'Age'), (c.age || 0) + t(' 岁', ' yrs')) +
      (c.mortal ? kv(t('寿元', 'Lifespan'), lifespanText(c)) : '') +
      kv(t('性别', 'Gender'), sexText(c.sex)) + kv(t('种族', 'Race'), c.race, true) +
      kv(t('性格', 'Personality'), c.personality || t('未知', 'Unknown'), true) +
      kv(t('五行', 'Elements'), (c.element || []).join('、') || '—', true) +
      '</div>' +
      (persona.desc ? '<p class="rolebook-note" data-loc="raw">' + esc(persona.desc) + '</p>' : ''));
    html += section(t('天赋', 'Talents'), talentListHtml(c, meta));
    html += section(t('我和他', 'Relationship'), relationHtml(c) + favorHtml(c, meta) + housingHtml(c));
    html += section(t('能做什么', 'Interactions'), specialHtml(c) + actsHtml(c));
    html += section(t('善恶与后果', 'Karma & Repute'),
      '<div class="rolebook-duo">' +
        '<div class="rolebook-duo-item rolebook-duo-' + cls + '"><span>' + esc(t('善恶值', 'Karma')) + '</span><b>' + esc(c.evil) + '</b>' +
          '<small>' + rawSpan(tierName(meta, 'evil_tiers', c.evil_tier)) + '</small>' + evilBand(c) + '</div>' +
        '<div class="rolebook-duo-item"><span>' + esc(t('声望值', 'Repute')) + '</span><b>' + esc(c.repute) + '</b>' +
          '<small>' + rawSpan(tierName(meta, 'repute_tiers', c.repute_tier)) + '</small></div>' +
      '</div>' +
      (tierDesc(meta, 'evil_tiers', c.evil_tier) ? '<p class="rolebook-note" data-loc="raw">' +
        esc(tierDesc(meta, 'evil_tiers', c.evil_tier)) + '</p>' : ''));
    html += section(t('击杀后果', 'Kill consequences'), killHtml(c, meta));
    var rel = [];
    if (c.memoria_titles && c.memoria_titles.length)
      rel.push('<div class="rolebook-rel-label">' + esc(t('留影', 'Memoria') + '（' + c.memoria + '）') + '</div><div class="rolebook-tags">' +
        c.memoria_titles.map(function (x) { return '<span class="rolebook-tag" data-loc="raw">' + esc(x) + '</span>'; }).join('') + '</div>');
    if (c.bond_anim_titles && c.bond_anim_titles.length)
      rel.push('<div class="rolebook-rel-label">' + esc(t('结缘动画', 'Bond animation') + '（' + c.bond_anim + '）') + '</div><div class="rolebook-tags">' +
        c.bond_anim_titles.map(function (x) { return '<span class="rolebook-tag rolebook-tag-gold" data-loc="raw">' + esc(x) + '</span>'; }).join('') + '</div>');
    if (c.topic_items && c.topic_items.length)
      rel.push('<div class="rolebook-rel-label">' + esc(t('可聊话题', 'Chat topics') + '（' + c.topics + '）') +
        '</div><div class="rolebook-tags" data-role="topic-tags">' +
        c.topic_items.map(function (x, i) {
          var cls = 'rolebook-tag rolebook-tag-blue rolebook-topic' + (x.mood_topic ? ' rolebook-topic-mood' : '');
          return '<button type="button" class="' + cls + '" data-loc="raw" data-topic-index="' + i + '">' +
            esc(x.name) + '</button>';
        }).join('') + '</div><div class="rolebook-topic-detail" data-role="topic-detail"></div>');
    if (c.persuade) rel.push('<div class="rolebook-rel-label">' + esc(t('可说服话题', 'Persuasion topics')) + '</div><p class="rolebook-note">' + esc(c.persuade) + '</p>');
    if (c.death) rel.push('<div class="rolebook-rel-label">' + esc(t('退场叙事', 'Exit narrative')) + '</div><p class="rolebook-note" data-loc="raw">' + esc(c.death) + '</p>');
    html += section(t('履历', 'Records'), rel.length ? rel.join('') : '<p class="rolebook-note">' + esc(t('暂无留影、结缘动画、话题或剧情记录。', 'No memoria, bond animation, topic or story records.')) + '</p>');
    html += '</div>';

    drawer.dataset.person = String(c.id);
    drawer.innerHTML = html;
    drawer.classList.add('open');
    if (mask) mask.classList.add('show');
    relocate(drawer);
    drawer.querySelector('.rolebook-close').onclick = closeDrawer;
    var topicBox = drawer.querySelector('[data-role="topic-tags"]');
    var topicDetail = drawer.querySelector('[data-role="topic-detail"]');
    if (topicBox && topicDetail && c.topic_items) {
      topicBox.addEventListener('click', function (ev) {
        var btn = ev.target.closest ? ev.target.closest('[data-topic-index]') : null;
        if (!btn) return;
        var idx = Number(btn.getAttribute('data-topic-index'));
        if (btn.classList.contains('on')) {
          btn.classList.remove('on');
          topicDetail.innerHTML = '';
          return;
        }
        topicBox.querySelectorAll('[data-topic-index]').forEach(function (b) { b.classList.remove('on'); });
        btn.classList.add('on');
        topicDetail.innerHTML = topicDetailHtml(c.topic_items[idx]);
      });
    }
  }

  function closeDrawer() {
    if (drawer) drawer.classList.remove('open');
    if (mask) mask.classList.remove('show');
  }

  // 高级筛选：有值时自动展开并显示条数，和物品页保持一套交互。
  function syncAdv() {
    var keys = ['evil', 'realm', 'region', 'loc', 'sect', 'personality'];
    var n = keys.filter(function (k) { return !!filters[k]; }).length;
    var cnt = $('rolebook-advcount'), box = $('rolebook-adv');
    if (cnt) cnt.textContent = n ? '(' + n + ')' : '';
    if (n && box && !box.open) box.open = true;
  }
  function bindEvents(m) {
    function bind(id, key) {
      var el = $(id);
      if (!el) return;
      el.onchange = function () { filters[key] = el.value; persist(); renderCards(m, true); syncAdv(); };
    }
     function bindDebouncedInput(input, handler) {
       if (!input) return;
       var timer = null;
       input.oninput = function (ev) {
         if (timer) { clearTimeout(timer); timer = null; }
         if (ev && ev.isTrusted === true) timer = setTimeout(function () { timer = null; handler({ target: input }); }, 120);
         else handler(ev && ev.target ? ev : { target: input });
       };
     }
     var q = $('rolebook-q');
     bindDebouncedInput(q, function () { filters.q = q.value.trim(); persist(); renderCards(m, true); });
    bind('rolebook-evil', 'evil');
    bind('rolebook-realm', 'realm');
    bind('rolebook-sect', 'sect');
    bind('rolebook-region', 'region');
    bind('rolebook-loc', 'loc');
    bind('rolebook-personality', 'personality');
    bind('rolebook-rel', 'rel');
    bind('rolebook-sort', 'sort');
    // 状态与攻击类快捷筛选互斥：看寿终/退隐/未登场时，自动关掉“可攻击/切磋/偷窃/交易”。
    var stateEl = $('rolebook-state');
    if (stateEl) stateEl.onchange = function () {
      filters.state = stateEl.value;
      if (filters.state !== 'alive') {
        ['safe', 'spar', 'steal', 'merchant', 'attackable'].forEach(function (k) { filters[k] = 0; });
      }
      persist(); syncChips(); renderCards(m, true);
    };
    CHIPS.forEach(function (p) {
      var el = $('rolebook-f-' + p[0]);
      if (!el) return;
      el.onclick = function () {
        filters[p[0]] = filters[p[0]] ? 0 : 1;
        // 攻击类筛选只对在世的人有意义，勾选时自动切回“在世”状态。
        if (filters[p[0]] && ['safe', 'spar', 'steal', 'merchant', 'attackable'].indexOf(p[0]) >= 0) {
          filters.state = 'alive';
          var se = $('rolebook-state'); if (se) se.value = 'alive';
        }
        persist(); syncChips(); renderCards(m, true);
      };
    });
    var more = $('rolebook-more');
    if (more) more.onclick = loadMore;
    syncAdv();
    var reset = $('rolebook-reset');
    if (reset) reset.onclick = function () {
      filters = Object.assign({}, DEFAULTS); persist();
      ['rolebook-evil', 'rolebook-realm', 'rolebook-sect', 'rolebook-personality',
       'rolebook-rel', 'rolebook-region', 'rolebook-loc'].forEach(function (id) {
        var el = $(id); if (el) el.value = '';
      });
      var sr = $('rolebook-sort'); if (sr) sr.value = DEFAULTS.sort;
      var st = $('rolebook-state'); if (st) st.value = DEFAULTS.state;
      var qa = $('rolebook-q'); if (qa) qa.value = '';
      syncChips(); renderCards(m, true); syncAdv();
    };
  }

  function syncChips() {
    CHIPS.forEach(function (p) {
      var el = $('rolebook-f-' + p[0]);
      if (el) el.classList.toggle('on', !!filters[p[0]]);
    });
  }

  function initRolebook(DATA) {
    var m = DATA.modules.rolebook;
    if (!m) return;
    // 占位 NPC（匿名 / 负 id）玩家永远遇不到，页面层不再展示
    m.npcs = (m.npcs || []).filter(function (n) {
      return n && num(n.id) > 0 && String(n.name || '').indexOf('匿名') !== 0;
    });
    lastData = m;
    var npcs = m.npcs || [], meta = m.meta || {}, stats = m.stats || {};

    var realms = uniq(npcs.map(function (c) { return c.realm_short; }).filter(Boolean));
    var sects = uniq(npcs.map(function (c) { return c.sect; }));
    var persons = uniq(npcs.map(function (c) { return c.personality; }).filter(Boolean));
    // 地区来自存档实时位置，只列当前存档里真实存在的地点，避免给出空筛选。
    var regions = uniq(npcs.map(function (c) { return c.region; }).filter(Boolean)).sort();
    // 关系类型从存档里出现过的关系派生：游戏新增关系会自动多一个选项。
    var relValues = uniq(npcs.reduce(function (acc, c) { return acc.concat(c.roles || []); }, []));

    view = $('rolebook');
    if (!view) return;
    var live = m.live_stats || {}, counts = (m.player || {}).counts || {};
    var evilTiers = meta.evil_tiers || [];
    var evilOpts = '<option value="">' + esc(t('全部', 'All')) + '</option>' + evilTiers.map(function (tr, i) {
      var val = 't:' + i, rawAttr = tr.name ? ' data-loc="raw"' : '';
      return '<option value="' + val + '"' + rawAttr + (filters.evil === val ? ' selected' : '') + '>' +
        esc(tr.name || (t('档位 ', 'Tier ') + (i + 1))) + '</option>';
    }).join('');
    var figs = [
      [live.present || 0, '在世', 'Alive'], [live.met || 0, '有交情', 'Acquainted'],
      [live.dead || 0, '已寿终', 'Deceased'], [live.retired || 0, '已退隐', 'Retired'],
      [live.absent || 0, '尚未登场', 'Unappeared'], [counts.dao || 0, '道侣', 'Dao companion'],
      [counts.friend || 0, '朋友', 'Friends'], [counts.housed || 0, '已入住', 'Housed'],
      [live.special || 0, '本月可互动', 'Monthly']
    ];
    view.innerHTML = sourceHtml(m) +
      '<div class="rolebook-hero">' +
        '<div class="rolebook-hero-head"><h2>' + esc(t('人物图鉴', 'Character Gallery')) + '</h2>' +
          '<span>' + esc(t('共收录 ', 'Tracking ') + npcs.length + t(' 位 · 击杀不扣善恶 ', ' NPCs · karma-free kill ') +
            (live.safe_target_ready || 0) + ' ' + t('位（仍可能扣声望）', '(reputation costs may still apply)')) + '</span></div>' +
        '<div class="rolebook-hero-figures">' +
          figs.map(function (f) {
            return '<div><b>' + esc(f[0]) + '</b><span>' + esc(t(f[1], f[2])) + '</span></div>';
          }).join('') +
        '</div>' +
      '</div>' +
      '<div class="rolebook-filters">' +
        '<div class="rolebook-filters-row rolebook-filters-main">' +
          '<label class="rolebook-search"><span>' + esc(t('查找 NPC', 'Search NPC')) + '</span>' +
            '<input id="rolebook-q" placeholder="' + esc(t('名字 / 称号 / 门派 / 境界 / 地点 / 关系', 'Name / title / sect / realm / location / relation')) + '" value="' + esc(filters.q) + '"></label>' +
          '<label class="rolebook-field"><span>' + esc(t('状态', 'Status')) + '</span><select id="rolebook-state" ' +
            'title="' + esc(t('在世=当前世界已激活可交互；已寿终/已退隐=已离开当前世界；尚未登场=未激活或存档尚无此人',
              'Alive = active in world; Deceased/Retired = left this world; Unappeared = not yet spawned in save')) + '">' +
            [['alive', t('在世（可交互）', 'Alive (interactive)')], ['', t('全部状态', 'All statuses')],
             ['dead', t('已寿终', 'Deceased')], ['retired', t('已退隐', 'Retired')], ['absent', t('尚未登场', 'Not yet appeared')]]
              .map(function (p) {
                return '<option value="' + p[0] + '"' + (String(filters.state || '') === p[0] ? ' selected' : '') + '>' + esc(p[1]) + '</option>';
              }).join('') + '</select></label>' +
          '<label class="rolebook-field"><span>' + esc(t('范围', 'Scope')) + '</span><select id="rolebook-rel">' +
            [['', t('全部 NPC', 'All NPCs')], ['met', t('有交情', 'Acquainted')]]
              .concat(relValues.map(function (r) { return [r, roleLabel(r)]; }))
              .map(function (p) {
                return '<option value="' + esc(p[0]) + '"' + (filters.rel === p[0] ? ' selected' : '') + '>' + esc(p[1]) + '</option>';
              }).join('') + '</select></label>' +
        '</div>' +
        '<div class="rolebook-chips">' +
          '<span class="rolebook-chips-label">' + esc(t('快捷筛选', 'Quick filters')) + '</span>' +
          CHIPS.map(function (p) {
            var tip = p[0] === 'safe'
              ? ' title="' + esc(t('击杀结算不扣善恶共 ', 'Karma-nonnegative kill rules: ') +
                  num(live.safe_target) + t(' 位；当前在世可动手 ', ' total; alive now: ') +
                  num(live.safe_target_ready) + t(' 位（仍可能扣城镇/宗门声望）', ' (reputation costs may apply)')) + '"'
              : (p[0] === 'bondanim'
                ? ' title="' + esc(t('官方已制作结缘影像（结缘动画）共 ', 'Characters with an official bond animation: ') +
                    num(stats.with_bond_anim) + t(' 位；与是否有留影无关，结为道侣后收录',
                      ' (independent of memoria; recorded after becoming companions)')) + '"'
                : '');
            return '<button type="button" id="rolebook-f-' + p[0] + '" class="rolebook-chip"' + tip + '>' +
              esc(t(p[1], p[2] || p[1])) + (p[0] === 'special' ? ' ' + esc((m.live_stats || {}).special || 0) : '') + '</button>';
          }).join('') +
          '<button type="button" id="rolebook-reset" class="rolebook-chip rolebook-chip-reset">' + esc(t('清空', 'Reset')) + '</button>' +
        '</div>' +
        '<details class="advanced-filters rolebook-adv" id="rolebook-adv">' +
          '<summary>' + esc(t('更多筛选', 'More filters')) + ' <span id="rolebook-advcount" class="filter-count"></span></summary>' +
          '<div class="advanced-grid rolebook-adv-grid">' +
          '<label class="rolebook-field"><span>' + esc(t('善恶档位', 'Karma tier')) + '</span><select id="rolebook-evil">' +
            evilOpts + '</select></label>' +
          '<label class="rolebook-field"><span>' + esc(t('境界', 'Realm')) + '</span><select id="rolebook-realm">' +
            optList(realms, filters.realm, t('全部境界', 'All realms'), function () { return true; }) + '</select></label>' +
          '<label class="rolebook-field"><span>' + esc(t('地区', 'Region')) + '</span><select id="rolebook-region">' +
            optList(regions, filters.region, t('全部地区', 'All regions'), function () { return true; }) + '</select></label>' +
          '<label class="rolebook-field"><span>' + esc(t('地点', 'Location')) + '</span><select id="rolebook-loc">' +
            locOptions(npcs, filters.loc) + '</select></label>' +
          '<label class="rolebook-field"><span>' + esc(t('门派', 'Sect')) + '</span><select id="rolebook-sect">' +
            optList(sects, filters.sect, t('全部门派', 'All sects'), function (v) { return !isFallbackText(v); }) + '</select></label>' +
          '<label class="rolebook-field"><span>' + esc(t('性格', 'Personality')) + '</span><select id="rolebook-personality">' +
            optList(persons, filters.personality, t('全部性格', 'All personalities'), function () { return true; }) + '</select></label>' +
          '<label class="rolebook-field"><span>' + esc(t('排序', 'Sort')) + '</span><select id="rolebook-sort">' +
            [['relevance', '与我相关优先', 'Relevance'], ['special', '本月可互动优先', 'Monthly first'],
             ['safe', '击杀不扣善恶优先', 'No-karma-loss first'], ['layer', '境界高低', 'Realm'], ['lifespan', '剩余寿元', 'Lifespan'],
              ['favor', '好感优先', 'Favor'], ['evil', '由恶到善', 'Karma asc'], ['evilDesc', '由善到恶', 'Karma desc'],
              ['name', '按名字', 'Name'], ['id', '默认顺序', 'Default']]
              .map(function (p) {
                return '<option value="' + p[0] + '"' + (filters.sort === p[0] ? ' selected' : '') + '>' + esc(t(p[1], p[2])) + '</option>';
              }).join('') + '</select></label>' +
          '</div>' +
        '<div class="rolebook-state-hint">' + esc(t(
          '在世＝当前世界已激活可交互；已寿终 / 已退隐＝已离开当前世界；尚未登场＝未激活或存档尚无此人。攻击 / 切磋 / 偷窃 / 交易只对在世的人生效；点击卡片看关系与击杀后果明细。',
          'Alive = active in this world; Deceased / Retired = left this world; Not yet appeared = not yet spawned or absent from save. Combat/social actions only apply to the living.')) + '</div>' +
        '</details>' +
      '</div>' +
      '<div id="rolebook-count" class="rolebook-count"></div>' +
      '<div id="rolebook-grid" class="rolebook-grid"></div>' +
      '<div id="rolebook-more-wrap" class="rolebook-more-wrap" style="display:none">' +
        '<button type="button" id="rolebook-more" class="rolebook-more">' + esc(t('加载更多', 'Load more')) + '</button></div>';

    if (!drawer) {
      mask = document.createElement('div'); mask.className = 'rolebook-mask'; document.body.appendChild(mask);
      drawer = document.createElement('aside'); drawer.className = 'rolebook-drawer'; document.body.appendChild(drawer);
      mask.onclick = closeDrawer;
      document.addEventListener('keydown', function (e) { if (e.key === 'Escape') closeDrawer(); });
    }

    if (drawer.classList.contains('open')) {
      var person = npcs.find(n => String(n.id) === drawer.dataset.person);
      if (person) openDrawer(person, meta, m.avatar_map || {}, m.avatars || {});
      else closeDrawer();
    }
    var grid = $('rolebook-grid');
    function openFromEvent(e) {
      var card = e.target.closest('.rolebook-card');
      if (!card) return;
      var c = npcs.find(function (n) { return n.id === num(card.getAttribute('data-npc')); });
      if (c) openDrawer(c, meta, m.avatar_map || {}, m.avatars || {});
    }
    grid.onclick = openFromEvent;
    grid.onkeydown = function (e) {
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); openFromEvent(e); }
    };

    bindEvents(m);
    syncChips();
    renderCards(m, true);
    relocate(view);
  }

  window.PROGRESS_VIEWS = window.PROGRESS_VIEWS || {};
  registerSearch('rolebook',module=>(module.npcs||[])
    .filter(npc=>npc&&num(npc.id)>0&&!String(npc.name||'').startsWith('匿名'))
    .map(npc=>npc.name));
  window.PROGRESS_GOTO_rolebook=function(name){
    closeDrawer();
    filters={...DEFAULTS,state:'',q:name};
    initRolebook(DATA);
    return progressUI.focus($('rolebook-q'));
  };
  window.PROGRESS_VIEWS.rolebook = initRolebook;
})();
