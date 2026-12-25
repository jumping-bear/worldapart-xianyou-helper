/* 此刻指引浮窗。 */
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
      ${rows.length ? `<ul class="rt-list">${rows.join('')}</ul>` : ''}
      <button type="button" class="xy-link rt-goal-link"><span>${esc(L('查看修为与突破条件', 'View requirements'))}</span></button></details>`;
  }

  const deadline = item => Math.min(item.days || Infinity, item.refresh_in || Infinity);

  const HERE_QUEST = {
    submitted: ['待提交', 'Turn in', 'submitted'],
    doing: ['进行中', 'Active', 'doing'],
    ready: ['可接取', 'Acceptable', 'ready'],
    opened: ['已开启', 'Open', 'opened'],
  };
  const HERE_SORT = {submitted: 0, doing: 1, ready: 2, opened: 3};

  function hereSource(data, key, routine) {
    const mod = data.modules?.[key];
    return data.enabled.includes(key) && routine.src && mod?.src === routine.src
      && mod.stamp === routine.stamp ? mod : null;
  }

  function hereModule(data, key, routine) {
    return hereSource(data, key, routine)?.rows || null;
  }

  function inRegionText(text, region) {
    const value = String(text || '').trim();
    if (!value || !region) return false;
    if (value === region) return true;
    return value.split(/[·.\/]/)[0].trim() === region;
  }

  function atPlace(place, loc) {
    if (!loc || !place?.known) return false;
    const region = place.region || '';
    if (region && loc.region === region) return true;
    const sid = Number(loc.space) || 0;
    return !!sid && (sid === (Number(place.space) || 0) || sid === (Number(place.group) || 0));
  }

  function hereRow(kind, items) {
    return items.length ? `<div class="rt-here-row"><span class="rt-here-kind">${esc(kind)}</span>
      <ul class="rt-here-list">${items.join('')}</ul></div>` : '';
  }

  function hereSection(data) {
    const routine = data.modules?.routine || {};
    const place = routine.rows?.place || {};
    if (!place.known) return '';
    const space = Number(place.space) || 0;
    const group = Number(place.group) || 0;
    const region = place.region || '';
    const questItems = [];
    const questRows = hereModule(data, 'quest', routine);
    if (questRows) {
      const active = (questRows.rows || [])
        .filter(r => r.name && !r.hidden && !r.system_internal
          && HERE_QUEST[r.status_key] && atPlace(place, r.location))
        .sort((a, b) => HERE_SORT[a.status_key] - HERE_SORT[b.status_key]);
      for (const r of active) {
        const state = HERE_QUEST[r.status_key];
        const where = (r.location || {}).name || '';
        const hint = where && where !== place.name ? where : '';
        questItems.push(`<li><span class="rt-badge rt-badge-${state[2]}">${esc(L(state[0], state[1]))}</span>${
          progressUI.link('quest', r.name, r.name, hint)}</li>`);
      }
    }
    const eventItems = [];
    const eventRows = hereModule(data, 'event', routine);
    if (eventRows) {
      const open = (eventRows.rows || []).filter(r => r.name && !r.achieved && atPlace(place, r.location));
      for (const r of open) {
        const status = r.open_status === 'pass' ? 'pass' : r.open_status === 'fail' ? 'fail' : '';
        const label = status === 'pass' ? L('可触发', 'Ready')
          : status === 'fail' ? L('条件未满足', 'Unmet')
          : L('条件待确认', 'Unclear');
        const tip = (r.open_blockers || []).map(b => b.text).filter(Boolean).join(L('；', '; '));
        const where = (r.location || {}).name || '';
        const hint = where && where !== place.name ? where : '';
        eventItems.push(`<li><span class="rt-badge${status ? ` rt-badge-${status}` : ''}"${
          tip ? ` title="${esc(tip)}"` : ''}>${esc(label)}</span>${
          progressUI.link('event', r.name, r.name, hint)}</li>`);
      }
    }
    const sceneItems = [];
    const sceneRows = hereModule(data, 'scene_collect', routine);
    if (sceneRows) {
      const inPlace = r => (region && r.region === region)
        || (group && String(r.group_key) === String(group))
        || (space && String(r.key) === String(space));
      const explore = (sceneRows.explore_rooms || [])
        .filter(r => inPlace(r) && Number(r.remaining) > 0).length;
      const slots = (sceneRows.harvest_rooms || [])
        .filter(r => inPlace(r) && Number(r.avail) > 0)
        .reduce((sum, r) => sum + Number(r.avail || 0), 0);
      if (explore) {
        sceneItems.push(`<li><button type="button" class="xy-link" data-rt-scene="exp"><span>${
          esc(L('探索摆件', 'Explore'))}</span><small>${esc(L(`剩 ${explore} 间`, `${explore} left`))}</small></button></li>`);
      }
      if (slots) {
        sceneItems.push(`<li><button type="button" class="xy-link" data-rt-scene="har"><span>${
          esc(L('灵材采集', 'Harvest'))}</span><small>${esc(L(`可采 ${slots} 槽`, `${slots} ready`))}</small></button></li>`);
      }
    }
    const exploreItems = [];
    const exRows = hereModule(data, 'explore', routine);
    if (exRows) {
      for (const e of (exRows.entries || [])) {
        if (!e?.name || !inRegionText(e.path_text || e.region, region)) continue;
        const ok = e.status === '可做';
        const label = ok ? L('可做', 'Ready') : e.status === '精力不足' ? L('精力不足', 'Low stamina')
          : e.status === '亲密度不足' ? L('亲密度不足', 'Low affinity') : String(e.status || '');
        const exp = e.exp_max ? `${e.exp_min}–${e.exp_max} ${L('经验', 'EXP')}` : '';
        exploreItems.push(`<li><span class="rt-badge${ok ? ' rt-badge-pass' : ''}">${esc(label)}</span>${
          progressUI.link('explore', `${e.name} · ${e.button}`, '', exp)}</li>`);
      }
      for (const c of (exRows.commissions || [])) {
        if (!c?.name || (!inRegionText(c.board_place, region) && !inRegionText(c.target_place, region))) continue;
        exploreItems.push(`<li><span class="rt-badge${c.accepted ? '' : ' rt-badge-ready'}">${
          esc(c.accepted ? L('进行中', 'Active') : L('可接取', 'Acceptable'))}</span>${
          progressUI.link('explore', c.name, '', c.target_place || c.board_place)}</li>`);
      }
    }
    const beastItems = [];
    const realmRows = hereModule(data, 'realm', routine);
    if (realmRows) {
      const monsters = realmRows.monsters || {};
      const seenBeasts = new Set();
      for (const s of [...(monsters.spawns || []), ...(monsters.rare_spawns || [])]) {
        if (!s?.name || !inRegionText(s.space_name, region)) continue;
        const key = `${s.name}|${s.space}`;
        if (seenBeasts.has(key)) continue;
        seenBeasts.add(key);
        const mats = (s.mats_names || []).filter(Boolean);
        beastItems.push(`<li><span class="rt-badge${s.rare ? ' rt-badge-rare' : ''}">${
          esc(s.rare ? L('稀有', 'Rare') : L('常规', 'Normal'))}</span>${
          progressUI.link('realm', s.name, mats[0] || '', mats.join(' / '))}</li>`);
      }
    }
    const peopleItems = [];
    const rbMod = hereSource(data, 'rolebook', routine);
    if (rbMod?.npcs) {
      const pathText = (Array.isArray(place.path) && place.path.length
        ? place.path : [place.region, place.name].filter(Boolean)).join(' / ');
      const here = rbMod.npcs.filter(n => n && n.id > 0 && n.name && !String(n.name).startsWith('匿名')
        && !n.gone && !n.not_activated
        && (n.loc === pathText || (place.name && n.loc_name === place.name && n.region === region)));
      for (const n of here.slice(0, 5)) {
        peopleItems.push(`<li>${progressUI.link('rolebook', n.name, n.name)}</li>`);
      }
      const more = here.length - Math.min(here.length, 5);
      if (more > 0) {
        peopleItems.push(`<li>${progressUI.link('rolebook', L(`其余 ${more} 位`, `${more} more`),
          place.name || region)}</li>`);
      }
    }
    const hongItems = [];
    const hcRows = hereModule(data, 'hongchen', routine);
    if (hcRows) {
      for (const r of (hcRows.rows || [])) {
        const loc = r?.location || {};
        if (!r?.name || loc.gone || loc.present === false) continue;
        if (!inRegionText(loc.path || loc.region, region)) continue;
        const bits = String(loc.path || '').split(' / ').slice(1, -1).filter(Boolean);
        hongItems.push(`<li>${progressUI.link('hongchen', r.name, '', bits.join(' / '))}</li>`);
      }
    }
    const rows = [
      hereRow(L('支线', 'Quests'), questItems),
      hereRow(L('奇遇', 'Events'), eventItems),
      hereRow(L('场景', 'Scenes'), sceneItems),
      hereRow(L('探索', 'Explore'), exploreItems),
      hereRow(L('妖兽', 'Beasts'), beastItems),
      hereRow(L('人物', 'People'), peopleItems),
      hereRow(L('红尘', 'Romance'), hongItems),
    ].join('');
    const stamp = Number(routine.stamp) || 0;
    const stale = stamp && Date.now() / 1000 - stamp >= 1800;
    const note = stale ? `<span class="rt-here-note">${
      esc(L(`存档为 ${routine.stamp_text || ''} 的副本，位置可能已变化`,
        `Snapshot from ${routine.stamp_text || ''}; location may have changed`))}</span>` : '';
    const path = Array.isArray(place.path) && place.path.length
      ? place.path : [place.region, place.name].filter(Boolean);
    return `<section class="rt-panel rt-here" aria-label="${esc(L('当前所在', 'Current location'))}">
      <div class="rt-panel-head">
        <h2 class="rt-title">${esc(L('当前所在', 'Current location'))} · <span data-loc="raw">${esc(path.join(' / '))}</span></h2>
        ${note}
      </div>
      ${rows || `<p class="rt-sub">${esc(L('此地暂无已标记的支线、奇遇或采集点。',
        'No tracked quests, events or gathering points here.'))}</p>`}
    </section>`;
  }

  function bindHere(host, data) {
    if (!host) return;
    for (const btn of host.querySelectorAll('[data-rt-scene]')) {
      btn.onclick = () => {
        const place = (data.modules?.routine?.rows || {}).place || {};
        window.PROGRESS_GOTO('scene_collect', {q: place.region || place.name || '', tab: btn.dataset.rtScene});
      };
    }
  }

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
    const place = routine.rows?.place || {};
    const active = (st.rows || []).filter(x => !x.system_internal && x.name
      && ['doing', 'submitted'].includes(x.status_key)
      && !(place.known && !x.hidden && atPlace(place, x.location)));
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
        return `<li><span class="rt-badge rt-badge-${ready ? 'submitted' : 'doing'}">${esc(status)}</span>${
          progressUI.link('quest',row.name,row.name)}${note ? `<span class="rt-quiet">${rawSpan(note)}</span>` : ''}</li>`;
      });
    const rest = cards.slice(FIRST_SCREEN);
    return `<section class="rt-panel rt-current">
      <div class="rt-panel-head"><h2 class="rt-title">${esc(L('继续支线','Continue quests'))}</h2>
        <span class="rt-panel-meta">${cards.length}</span></div>
      <ul class="rt-list">${cards.slice(0,FIRST_SCREEN).join('')}</ul>
      ${rest.length?`<details class="rt-details"><summary>${esc(L('其余支线','More quests'))} · ${rest.length}</summary><ul class="rt-list">${rest.join('')}</ul></details>`:''}</section>`;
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
    const checkBtn = nextCheck(actions, upcoming);
    const folds = [
      disclosure(L('持续增益与待结算', 'Buffs and pending rewards'), reminders.map(item =>
        row({...item, raw: item.topic || item.raw}, infoHtml(item.info)))),
      disclosure(L('更多本期事项', 'More this cycle'), actions.slice(visibleCount).map(item => {
        const left = item.days ? `<span>${esc(L(`剩 ${item.days} 天`, `${item.days} days left`))}</span>` : '';
        return row(item, [left, infoHtml(item.info)].filter(Boolean).join(' · '));
      })),
      disclosure(L('近期预告', 'Upcoming'), upcoming.map(item => row(item,
        [item.days ? `<span>${esc(L(`${item.days} 天后`, `In ${item.days} days`))}</span>` : '',
          infoHtml(item.info)].filter(Boolean).join(' · ')))),
      disclosure(L('委托记录', 'Commission records'), (rows.other_commission || []).map(item => row(item))),
      disclosure(L('本届记录', 'Current edition records'), (rows.completed || []).map(item => row(item))),
      disclosure(L('按需配额', 'Optional quotas'), (rows.quotas || []).map(item => row(item))),
      disclosure(L('待识别数据', 'Unrecognized data'), warnings.map(note => `<li>${warnHtml(note)}</li>`)),
    ].filter(Boolean).join('');
    panel.innerHTML = `<div class="rt">
      <p class="rt-status">${status.join('<span class="rt-sep">·</span>')}</p>
      <div id="rt-here">${hereSection(data)}</div>
      <section class="rt-panel rt-cycle">
        <div class="rt-panel-head">
          <h2 class="rt-title">${esc(L('本期安排', 'This cycle'))}</h2>
          ${actions.length || next ? `<label class="rt-plan-label">${esc(L('计划推进', 'Advance'))} <input id="rt-days" type="number" min="1" step="1" placeholder="—"> ${esc(L('天', 'days'))}</label>` : ''}
        </div>
        ${actions.length ? `<div class="rt-grid">${actions.slice(0, visibleCount).map(action).join('')}</div>` : ''}
        ${checkBtn ? `<div class="rt-plan"><span class="rt-sub">${esc(L('推进时间前检查', 'Before advancing time'))}</span>${checkBtn}</div>` : ''}
        ${actions.length || next ? `<p id="rt-check" role="status" hidden></p>` : `<p class="rt-sub">${esc(L('本期暂无到期或即将开启的事项。', 'Nothing due or opening in this cycle.'))}</p>`}
      </section>
      <div id="rt-current">${currentQuests(data)}</div>
      <div id="rt-breakthrough">${breakthrough(data)}</div>
      <div id="xy-follow"></div>
      ${folds ? `<section class="rt-panel rt-folds">${folds}</section>` : ''}
    </div>`;
    bindPlan(panel, actions, upcoming);
    bindHere(panel.querySelector('#rt-here'), data);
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
      for (const key of ['quest', 'event', 'scene_collect', 'explore', 'realm', 'rolebook', 'hongchen']) {
        if (!data.enabled.includes(key) || window.__XY_DATA_READY__?.(key)) continue;
        withModuleData(key, ok => {
          if (!ok || !panel.isConnected || module !== data.modules.routine) return;
          const host = panel.querySelector('#rt-here');
          if (!host) return;
          host.innerHTML = hereSection(data);
          bindHere(host, data);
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
      const jump = goal.querySelector('.rt-goal-link');
      if (jump) jump.onclick = () => {
        if (typeof window.PROGRESS_GOTO !== 'function' || !window.PROGRESS_GOTO('realm')) return;
        const box = document.querySelector('.wrapper');
        const scroller = box && box.scrollHeight > box.clientHeight + 10
          ? box : (document.scrollingElement || document.documentElement);
        scroller.scrollTop = 0;
      };
    }
  }

  window.PROGRESS_VIEWS = window.PROGRESS_VIEWS || {};
  window.PROGRESS_VIEWS.routine = render;
}());
