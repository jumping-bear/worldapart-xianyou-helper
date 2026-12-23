/* 本期安排浮窗。 */
(function () {
  const FIRST_SCREEN = 3;
  const L = (zh, en) => window.XY_LANG === 'en' ? en : zh;
  const rawSpan = s => s ? `<span data-loc="raw">${esc(s)}</span>` : '';

  // scan.py 自写的卡片名（非配置表原文）走 L；其余名称视为配置原文放进 raw。
  const UI_NAMES = {
    '城镇声望委托': ['城镇声望委托', 'Town commissions'],
    '宗门委托': ['宗门委托', 'Sect commissions'],
    '议价': ['议价', 'Haggling'],
    '仙友赠礼': ['仙友赠礼', 'Kindred gifts'],
    '飞台派遣增益': ['飞台派遣增益', 'Dispatch buff'],
    '纸鸢悟性待结算': ['纸鸢悟性待结算', 'Pending kite insight'],
    '节日奖励待发放': ['节日奖励待发放', 'Festival rewards pending'],
    '未识别活动': ['未识别活动', 'Unidentified activity'],
    '未识别节日': ['未识别节日', 'Unidentified festival'],
  };

  function nameHtml(name) {
    if (!name) return '';
    const ui = UI_NAMES[name];
    return ui ? `<span>${esc(L(ui[0], ui[1]))}</span>` : rawSpan(name);
  }

  function infoPartHtml(part) {
    const exact = {
      '回议事厅': ['回议事厅', 'Open council hall'],
      '回议事厅查看': ['回议事厅查看', 'Check in council hall'],
      '本届已完成': ['本届已完成', 'Completed this edition'],
      '本届已参赛': ['本届已参赛', 'Joined this edition'],
      '境界参考': ['境界参考', 'Realm reference'],
      '当前未达准入条件': ['当前未达准入条件', 'Requirements not met'],
      '已到刷新期': ['已到刷新期', 'Refresh due'],
      '暂无本宗委托记录': ['暂无本宗委托记录', 'No sect commission records'],
      '折扣仅议价当天有效': ['折扣仅议价当天有效', 'discount valid on haggling day only'],
      '按需使用': ['按需使用', 'use as needed'],
      '请到游戏内舆图确认当前场次和入口。': [
        '请到游戏内舆图确认当前场次和入口。',
        'Check the current session and entry on the in-game map.',
      ],
    };
    if (exact[part]) return `<span>${esc(L(exact[part][0], exact[part][1]))}</span>`;
    let m;
    if ((m = part.match(/^剩 (\d+) 天$/))) return `<span>${esc(L(part, `${m[1]} days left`))}</span>`;
    if ((m = part.match(/^(\d+) 处可接$/))) return `<span>${esc(L(part, `${m[1]} places available`))}</span>`;
    if ((m = part.match(/^可接 (\d+) 条$/))) return `<span>${esc(L(part, `${m[1]} available`))}</span>`;
    if ((m = part.match(/^待提交 (\d+) 条$/))) return `<span>${esc(L(part, `${m[1]} to submit`))}</span>`;
    if ((m = part.match(/^(\d+) 处已到刷新期$/))) {
      return `<span>${esc(L(part, `${m[1]} places ready to refresh`))}</span>`;
    }
    if ((m = part.match(/^距下月 (\d+) 天$/))) {
      return `<span>${esc(L(part, `${m[1]} days to next month`))}</span>`;
    }
    if ((m = part.match(/^(\d+) 处暂无委托记录$/))) {
      return `<span>${esc(L(part, `${m[1]} places without commission records`))}</span>`;
    }
    if ((m = part.match(/^剩 (\d+)\/(\d+) 次$/))) {
      return `<span>${esc(L(part, `${m[1]}/${m[2]} left`))}</span>`;
    }
    if ((m = part.match(/^(\d+) 天后重置$/))) {
      return `<span>${esc(L(part, `resets in ${m[1]} days`))}</span>`;
    }
    // 不含中文的片段（如 ×1.3）原样输出；其余中文片段是配置 active_desc 原文，标 raw。
    return !/[\u4e00-\u9fff]/.test(part) ? `<span>${esc(part)}</span>` : rawSpan(part);
  }

  function infoHtml(info) {
    return String(info || '').split(' · ').filter(Boolean).map(infoPartHtml).join(' · ');
  }

  function warnHtml(note) {
    const exact = {
      '有委托刷新记录晚于存档日期': 'A commission refresh date is later than the save date',
      '有委托记录在当前配置中待识别': 'Some commission records are not in current config',
      '游戏历法待识别，暂无法计算本期窗口。': 'Game calendar unrecognized; this period cannot be calculated yet.',
      '还没有可用存档。': 'No save available.',
    };
    if (exact[note]) return `<span>${esc(L(note, exact[note]))}</span>`;
    let m = note.match(/^有 (\d+) 张配置表待识别，部分事项可能缺失$/);
    if (m) return `<span>${esc(L(note, `${m[1]} config tables unrecognized; some items may be missing`))}</span>`;
    m = note.match(/^「(.+)」(的(?:入口|排期方式|活动排期|活动时长|准入条件|节日窗口)待识别|的配额(?:规则|记录)待识别)$/);
    if (m) {
      const suffix = {
        '的入口待识别': 'entry unavailable',
        '的排期方式待识别': 'scheduling mode unrecognized',
        '的活动排期待识别': 'schedule unrecognized',
        '的活动时长待识别': 'duration unrecognized',
        '的准入条件待识别': 'requirements unrecognized',
        '的节日窗口待识别': 'festival window unrecognized',
        '的配额规则待识别': 'quota rule unrecognized',
        '的配额记录待识别': 'quota record unrecognized',
      }[m[2]];
      return `${nameHtml(m[1])}<span>${esc(L(m[2], ' ' + suffix))}</span>`;
    }
    return `<span>${esc(note)}</span>`;
  }

  function breakthrough(data) {
    const realm = data.modules?.realm;
    const routineModule = data.modules?.routine;
    const target = realm?.next;
    if (!data.enabled.includes('realm') || !target?.label || !realm.src
        || realm.src !== routineModule?.src || realm.stamp !== routineModule?.stamp) return '';
    const rawMats = realm.materials;
    const mats = Array.isArray(rawMats) ? rawMats : Object.values(rawMats || {});
    const materials = new Map(mats.filter(row => row && typeof row === 'object')
      .map(row => [String(row.id), row]));
    const spawns = [...(realm.monsters?.spawns || []), ...(realm.monsters?.rare_spawns || [])];
    const targetMats = Array.isArray(target.materials) ? target.materials : [];
    const needed = targetMats.filter(item => Number(item.owned || 0) < Number(item.need || 0));
    const progress = [];
    if (Number.isFinite(target.exp_need) && Number.isFinite(target.exp_have)) {
      const left = Math.max(0, target.exp_need - target.exp_have);
      progress.push(left ? L(`还差 ${left} 修为`, `${left} EXP needed`) : L('修为已满', 'EXP ready'));
    }
    if (targetMats.length) {
      progress.push(needed.length ? L(`缺 ${needed.length} 种材料`, `${needed.length} materials needed`)
        : L('材料已齐', 'Materials ready'));
    }
    const rows = needed.map(item => {
      const material = materials.get(String(item.id));
      const hasName = Boolean(item.name || material?.name);
      const label = item.name || material?.name || L('未识别物品', 'Unknown item');
      const labelHtml = hasName ? rawSpan(label) : `<span>${esc(label)}</span>`;
      const locations = spawns.filter(spawn => (spawn.mats || [])
          .some(mid => String(mid) === String(item.id)))
        .map(spawn => [spawn.space_name, spawn.name].filter(Boolean).join(' · ')).filter(Boolean);
      const holders = (material?.held || []).map(entry => entry.name).filter(Boolean);
      const source = (material?.sources || []).find(entry =>
        entry.label && entry.kind !== 'steal' && entry.kind !== 'unknown');
      const notes = [];
      if (locations.length) {
        notes.push(`<span>${esc(L('已刷新', 'Spawned'))}</span> · ${
          [...new Set(locations)].map(rawSpan).join(L('、', ', '))}`);
      }
      if (source) notes.push(rawSpan(source.label));
      if (material?.auction?.length) notes.push(`<span>${esc(L('有拍卖记录', 'Auction record'))}</span>`);
      const items = data.modules.items;
      const holderLink = holders.length && data.enabled.includes('items') && items?.src === realm.src
        && items.stamp === realm.stamp
        ? entities.button('items', label, L('查看持有者', 'Holders')) : '';
      if (holders.length) {
        notes.push(`<span>${esc(L('持有者', 'Held by'))}</span> · ${holders.map(rawSpan).join(L('、', ', '))}`);
      }
      const lack = Math.max(0, Number(item.need || 0) - Number(item.owned || 0));
      return `<li>${hasName && material
          ? `<span data-loc="raw">${entities.button('realm', label)}</span>` : labelHtml}
        <strong>${esc(L('缺', 'Need'))} ${lack}</strong>
        <span>${notes.join('<span> ｜ </span>')}</span>${holderLink}</li>`;
    });
    return `<details class="rt-details rt-goal"><summary>${esc(L('准备突破', 'Breakthrough'))} · ${rawSpan(target.label)}
      <span>${esc(progress.join(' · '))}</span></summary>
      <ul class="rt-list">${rows.join('')}</ul>
      ${progressUI.link('realm', L('查看修为与突破条件', 'View requirements'))}</details>`;
  }

  const deadline = item => Math.min(item.days || Infinity, item.refresh_in || Infinity);

  function nextCheck(actions, upcoming) {
    const events = [
      ...actions.map(x => [x.days, L('到期', 'ending')]),
      ...actions.map(x => [x.refresh_in, L('刷新', 'reset')]),
      ...upcoming.filter(x => !x.locked).map(x => [x.days, L('开启', 'opening')]),
    ].filter(([days]) => Number.isSafeInteger(days) && days > 0);
    if (!events.length) return '';
    const days = Math.min(...events.map(e => e[0]));
    const nearest = events.filter(e => e[0] === days);
    const kinds = [...new Set(nearest.map(e => e[1]))].join(' / ');
    const title = L(`检查 ${days} 天后 · ${nearest.length} 项${kinds}`,
      `Check day +${days} · ${nearest.length} ${kinds}`);
    return `<button type="button" class="rt-next" data-days="${days}">${esc(title)}</button>`;
  }

  function currentQuests(data) {
    const {routine, quest} = data.modules;
    if (!data.enabled.includes('quest') || !routine.src || routine.src !== quest?.src
        || routine.stamp !== quest.stamp) return '';
    const st = quest.rows || {};
    const active = (st.rows || []).filter(x => !x.system_internal && x.name
      && ['doing', 'submitted'].includes(x.status_key));
    if (!active.length) return '';
    const cards = active.sort((a,b) => Number(b.status_key === 'submitted') - Number(a.status_key === 'submitted'))
      .map(row => {
        const ready = row.status_key === 'submitted';
        const status = ready ? L('待提交','Turn in') : L('进行中','Active');
        const needs = (st.deliveries?.[row.id]?.targets || []).flatMap(t => t.needs || [])
          .filter(n => n.id && n.count && n.have < n.count);
        const note = needs.length && !ready
          ? L('缺 ', 'Need ') + needs.map(n => n.name+' ×'+(n.count-n.have)).join(' / ')
          : row.location?.name || '';
        return `<li><span class="rt-state${ready?' rt-urgent':''}">${esc(status)}</span>
          ${progressUI.link('quest',row.name,row.name)}${rawSpan(note)}</li>`;
      });
    const rest = cards.slice(FIRST_SCREEN);
    return `<section class="rt-current"><h2>${esc(L('继续支线','Continue quests'))} · ${cards.length}</h2>
      <ul>${cards.slice(0,FIRST_SCREEN).join('')}</ul>
      ${rest.length?`<details><summary>${esc(L('其余支线','More quests'))} · ${rest.length}</summary><ul>${rest.join('')}</ul></details>`:''}</section>`;
  }
  function bindPlan(panel, actions, upcoming) {
    const input = panel.querySelector('#rt-days');
    if (!input) return;
    const output = panel.querySelector('#rt-check');
    const key = 'worldapart.plan.' + entities.profile();
    input.value = store.get(key, '');
    function check() {
      const days = input.valueAsNumber;
      const valid = Number.isSafeInteger(days) && days > 0;
      output.hidden = !input.value;
      if (!valid) {
        output.textContent = L('请输入正整数天数', 'Enter a positive whole number');
        return;
      }
      const missed = upcoming.filter(x => !x.locked && x.end_in && x.end_in <= days);
      const missedSet = new Set(missed);
      const groups = [
        [L('到期', 'Ending'), actions.filter(x => x.days && x.days <= days)],
        [L('跨月刷新', 'Monthly refresh'), actions.filter(x => x.refresh_in && x.refresh_in <= days)],
        [L('期内开启并结束', 'Opens and closes'), missed],
        [L('期间开启', 'Starting'), upcoming.filter(x => !x.locked && x.days <= days
          && !missedSet.has(x))],
      ];
      const notes = groups.filter(([, items]) => items.length).map(([title, items]) =>
        `<span>${esc(title)}</span> · ${items.map(x => nameHtml(x.name)).join(L('、', ', '))}`);
      output.innerHTML = notes.join('<span> ｜ </span>') || `<span>${esc(L('当前已列事项中没有到期、跨月刷新或开启的项目。',
        'No listed deadlines, monthly resets or openings in this period.'))}</span>`;
    }
    const next = panel.querySelector('.rt-next');
    if (next) next.onclick = () => {
      input.value = next.dataset.days;
      input.oninput();
    };
    input.oninput = () => {
      store.set(key, input.validity.valid ? input.value : '');
      check();
    };
    check();
  }

  function render(data) {
    const panel = document.getElementById('routine');
    const module = data.modules?.routine || {};
    const rows = module.rows || {};
    const linkLabels = {
      auction: L('查看拍卖会', 'View auction'),
      hall: L('查看议事厅', 'View council hall'),
      reputation: L('查看城镇委托', 'View town commissions'),
      sect: L('查看本宗委托', 'View sect commissions'),
    };
    const warnings = rows.warnings || [];

    function link(target, needle) {
      return progressUI.link(target, linkLabels[target] || L('查看明细', 'Details'), needle);
    }

    function action(item) {
      const deadlineText = item.days === 1 ? L('最后一天', 'Last day')
        : item.days > 1 ? L(`剩 ${item.days} 天`, `${item.days} days left`) : '';
      return `<article class="rt-card">
        <div class="rt-card-head">
          <strong>${nameHtml(item.name)}</strong>
          ${deadlineText ? `<span class="rt-time${item.days === 1 ? ' rt-urgent' : ''}">${esc(deadlineText)}</span>` : ''}
        </div>
        <p>${infoHtml(item.info)}${item.raw
          ? rawSpan(item.raw) : ''}</p>
        ${link(item.target, item.needle)}
      </article>`;
    }

    function row(item, detailHtml) {
      const detail = detailHtml !== undefined ? detailHtml : infoHtml(item.info);
      return `<li><strong>${nameHtml(item.name)}</strong>
        ${detail ? `<span>${detail}</span>` : ''}${item.raw
          ? rawSpan(item.raw) : ''}${link(item.target, item.needle)}</li>`;
    }

    function disclosure(title, items) {
      return items.length
        ? `<details class="rt-details" data-section="${esc(title)}"><summary>${esc(title)}</summary><ul class="rt-list">${items.join('')}</ul></details>` : '';
    }

    if (!rows.available) {
      const message = warnings.length ? warnings.map(warnHtml).join('<span> · </span>')
        : `<span>${esc(L('还没有可用存档。', 'No save available.'))}</span>`;
      const recovery = L('在游戏内保存一次，再点「立即同步」。',
        'Save in the game, then select Sync now.');
      panel.innerHTML = `<p class="rt-empty" role="status">${message}</p>
        ${module.src ? '' : `<p class="rt-empty">${esc(recovery)}</p>`}`;
      return;
    }

    const actions = [...(rows.actions || [])].sort((a,b) => deadline(a) - deadline(b));
    const visibleCount = Math.max(FIRST_SCREEN, actions.filter(item => deadline(item) === 1).length);
    const reminders = rows.reminders || [];
    const upcoming = rows.upcoming || [];
    const next = upcoming.find(item => !item.locked);
    const date = rows.date;
    const today = L(`${date.year}年${date.month}月${date.day}日`, `Year ${date.year} · ${date.month}/${date.day}`);
    const buffs = reminders.filter(item => item.kind === 'buff').length;
    const count = L(`${actions.length} 项可行动`, `${actions.length} available`);
    const buffCount = buffs ? L(`${buffs} 项增益生效中`, `${buffs} active buffs`) : '';
    const status = [today, count, buffCount].filter(Boolean).map(text => `<span>${esc(text)}</span>`);
    if (next) {
      status.push(`${nameHtml(next.name)}<span>${esc(L(` · ${next.days} 天后开启`, ` · in ${next.days} days`))}</span>`);
    }
    panel.innerHTML = `<div class="rt">
      <p class="rt-status">${status.join('<span> · </span>')}</p>
      ${actions.length || next ? `<div class="rt-plan">
        <h2>${esc(L('推进时间前检查', 'Before advancing time'))}</h2>
        ${nextCheck(actions, upcoming)}
        <label>${esc(L('计划推进', 'Advance'))} <input id="rt-days" type="number" min="1" step="1" placeholder="—"> ${esc(L('天', 'days'))}</label>
      </div><p id="rt-check" role="status" hidden></p>` : ''}
      ${actions.length ? `<div class="rt-grid">${actions.slice(0, visibleCount).map(action).join('')}</div>` : ''}
      <div id="rt-current">${currentQuests(data)}</div>
      <div id="rt-breakthrough">${breakthrough(data)}</div>
      <div id="xy-follow"></div>
      ${disclosure(L('持续增益与待结算', 'Buffs and pending rewards'), reminders.map(item =>
        row({...item, raw: item.topic || item.raw}, infoHtml(item.info))))}
      ${disclosure(L('更多本期事项', 'More this cycle'), actions.slice(visibleCount).map(item => {
        const left = item.days ? `<span>${esc(L(`剩 ${item.days} 天`, `${item.days} days left`))}</span>` : '';
        return row(item, [left, infoHtml(item.info)].filter(Boolean).join(' · '));
      }))}
      ${disclosure(L('近期预告', 'Upcoming'), upcoming.map(item => row(item,
        [item.days ? `<span>${esc(L(`${item.days} 天后`, `In ${item.days} days`))}</span>` : '',
          infoHtml(item.info)].filter(Boolean).join(' · '))))}
      ${disclosure(L('委托记录', 'Commission records'), (rows.other_commission || []).map(item => row(item)))}
      ${disclosure(L('本届记录', 'Current edition records'), (rows.completed || []).map(item => row(item)))}
      ${disclosure(L('按需配额', 'Optional quotas'), (rows.quotas || []).map(item => row(item)))}
      ${disclosure(L('待识别数据', 'Unrecognized data'), warnings.map(note => `<li>${warnHtml(note)}</li>`))}
    </div>`;
    bindPlan(panel, actions, upcoming);
    entities.home();
    // 分片可能在首页之后到达。只更新对应区域，保留天数输入和已打开的折叠块。
    if (typeof withModuleData === 'function' && data.chunkV) {
      for (const [key, selector, build] of [['quest','#rt-current',currentQuests],
                                            ['realm','#rt-breakthrough',breakthrough]]) {
        if (!data.enabled.includes(key) || window.__XY_DATA_READY__?.(key)) continue;
        const host = panel.querySelector(selector);
        withModuleData(key, ok => {
          if (!ok || !host?.isConnected || module !== data.modules.routine) return;
          host.innerHTML = build(data);
          if (key === 'realm') bindGoal(host);
          entities.home();
        });
      }
    }
    bindGoal(panel);
  }

  function bindGoal(panel) {
    const goal = panel.querySelector('.rt-goal');
    if (goal) {
      goal.open = store.get('worldapart.goal.breakthrough', false) === true;
      goal.addEventListener('toggle', () => goal.isConnected && store.set('worldapart.goal.breakthrough', goal.open));
    }
  }

  window.PROGRESS_VIEWS = window.PROGRESS_VIEWS || {};
  window.PROGRESS_VIEWS.routine = render;
}());
