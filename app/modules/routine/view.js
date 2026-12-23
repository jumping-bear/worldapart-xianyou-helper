/* 本期安排浮窗。 */
(function () {
  const FIRST_SCREEN = 3;
  const en = window.XY_LANG === 'en';
  const t = (zh, english) => en ? english : zh;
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
      progress.push(left ? t(`还差 ${left} 修为`, `${left} EXP needed`) : t('修为已满', 'EXP ready'));
    }
    if (targetMats.length) {
      progress.push(needed.length ? t(`缺 ${needed.length} 种材料`, `${needed.length} materials needed`)
        : t('材料已齐', 'Materials ready'));
    }
    const rows = needed.map(item => {
      const material = materials.get(String(item.id));
      const label = item.name || material?.name || t('未识别物品', 'Unknown item');
      const locations = spawns.filter(spawn => (spawn.mats || [])
          .some(mid => String(mid) === String(item.id)))
        .map(spawn => [spawn.space_name, spawn.name].filter(Boolean).join(' · ')).filter(Boolean);
      const holders = (material?.held || []).map(entry => entry.name).filter(Boolean);
      const source = (material?.sources || []).find(entry =>
        entry.label && entry.kind !== 'steal' && entry.kind !== 'unknown');
      const notes = [];
      if (locations.length) notes.push(t('已刷新', 'Spawned') + ' · ' + [...new Set(locations)].join('、'));
      if (source) notes.push(source.label);
      if (material?.auction?.length) notes.push(t('有拍卖记录', 'Auction record'));
      const items = data.modules.items;
      const holderLink = holders.length && data.enabled.includes('items') && items?.src === realm.src
        && items.stamp === realm.stamp
        ? entities.button('items', label, t('查看持有者', 'Holders')) : '';
      if (holders.length) notes.push(t('持有者', 'Held by') + ' · ' + holders.join('、'));
      const lack = Math.max(0, Number(item.need || 0) - Number(item.owned || 0));
      return `<li>${material ? entities.button('realm', label) : esc(label)}
        <strong>${esc(t('缺', 'Need'))} ${lack}</strong>
        <span>${esc(notes.join(' ｜ '))}</span>${holderLink}</li>`;
    });
    return `<details class="rt-details rt-goal"><summary>${t('准备突破', 'Breakthrough')} · ${esc(target.label)}
      <span>${esc(progress.join(' · '))}</span></summary>
      <ul class="rt-list">${rows.join('')}</ul>
      ${progressUI.link('realm', t('查看修为与突破条件', 'View requirements'))}</details>`;
  }

  const deadline = item => item.days || item.refresh_in || Infinity;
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
        output.textContent = t('请输入正整数天数', 'Enter a positive whole number');
        return;
      }
      const missed = upcoming.filter(x => !x.locked && x.end_in && x.end_in <= days);
      const missedSet = new Set(missed);
      const groups = [
        [t('到期', 'Ending'), actions.filter(x => x.days && x.days <= days)],
        [t('跨月刷新', 'Monthly refresh'), actions.filter(x => x.refresh_in && x.refresh_in <= days)],
        [t('期内开启并结束', 'Opens and closes'), missed],
        [t('期间开启', 'Starting'), upcoming.filter(x => !x.locked && x.days <= days
          && !missedSet.has(x))],
      ];
      const notes = groups.filter(([,items]) => items.length).map(([title,items]) =>
        title + ' · ' + items.map(x => x.name).join('、'));
      output.textContent = notes.join(' ｜ ') || t('当前已列事项中没有到期、跨月刷新或开启的项目。',
        'No listed deadlines, monthly resets or openings in this period.');
    }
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
      auction: t('查看拍卖会', 'View auction'),
      hall: t('查看议事厅', 'View council hall'),
      reputation: t('查看城镇委托', 'View town commissions'),
      sect: t('查看本宗委托', 'View sect commissions'),
    };
    const warnings = rows.warnings || [];

    function link(target, needle) {
      return progressUI.link(target, linkLabels[target] || t('查看明细', 'Details'), needle);
    }

    function action(item) {
      const deadline = item.days === 1 ? t('最后一天', 'Last day')
        : item.days > 1 ? t(`剩 ${item.days} 天`, `${item.days} days left`) : '';
      return `<article class="rt-card">
        <div class="rt-card-head">
          <strong>${esc(item.name)}</strong>
          ${deadline ? `<span class="rt-time${item.days === 1 ? ' rt-urgent' : ''}">${esc(deadline)}</span>` : ''}
        </div>
        <p><span>${esc(item.info)}</span>${item.raw
          ? `<span data-loc="raw">${esc(item.raw)}</span>` : ''}</p>
        ${link(item.target, item.needle)}
      </article>`;
    }

    function row(item, detail) {
      const text = detail ?? item.info ?? '';
      return `<li><strong>${esc(item.name)}</strong>
        ${text ? `<span>${esc(text)}</span>` : ''}${item.raw
          ? `<span data-loc="raw">${esc(item.raw)}</span>` : ''}${link(item.target, item.needle)}</li>`;
    }

    function disclosure(title, items) {
      return items.length
        ? `<details class="rt-details" data-section="${esc(title)}"><summary>${title}</summary><ul class="rt-list">${items.join('')}</ul></details>` : '';
    }

    if (!rows.available) {
      const message = warnings.join(' · ') || t('还没有可用存档。', 'No save available.');
      const recovery = t('在游戏内保存一次，再点「立即同步」。',
        'Save in the game, then select Sync now.');
      panel.innerHTML = `<p class="rt-empty" role="status">${esc(message)}</p>
        ${module.src ? '' : `<p class="rt-empty">${esc(recovery)}</p>`}`;
      return;
    }

    const actions = [...(rows.actions || [])].sort((a,b) => deadline(a) - deadline(b));
    const visibleCount = Math.max(FIRST_SCREEN, actions.filter(item => deadline(item) === 1).length);
    const reminders = rows.reminders || [];
    const upcoming = rows.upcoming || [];
    const next = upcoming.find(item => !item.locked);
    const date = rows.date;
    const today = t(`${date.year}年${date.month}月${date.day}日`, `Year ${date.year} · ${date.month}/${date.day}`);
    const buffs = reminders.filter(item => item.kind === 'buff').length;
    const count = t(`${actions.length} 项可行动`, `${actions.length} available`);
    const buffCount = buffs ? t(`${buffs} 项增益生效中`, `${buffs} active buffs`) : '';
    const nextText = next ? t(`${next.name} · ${next.days} 天后开启`, `${next.name} · in ${next.days} days`) : '';
    const status = [today, count, buffCount, nextText].filter(Boolean).map(esc).join(' · ');
    panel.innerHTML = `<div class="rt">
      <p class="rt-status">${status}</p>
      ${actions.length || next ? `<div class="rt-plan">
        <h2>${t('推进时间前检查', 'Before advancing time')}</h2>
        <label>${t('计划推进', 'Advance')} <input id="rt-days" type="number" min="1" step="1" placeholder="—"> ${t('天', 'days')}</label>
      </div><p id="rt-check" role="status" hidden></p>` : ''}
      ${actions.length ? `<div class="rt-grid">${actions.slice(0, visibleCount).map(action).join('')}</div>` : ''}
      ${breakthrough(data)}
      <div id="xy-follow"></div>
      ${disclosure(t('持续增益与待结算', 'Buffs and pending rewards'), reminders.map(item =>
        row({...item, raw: item.topic || item.raw}, item.info)))}
      ${disclosure(t('更多本期事项', 'More this cycle'), actions.slice(visibleCount).map(item =>
        row(item, item.days ? `${t(`剩 ${item.days} 天`, `${item.days} days left`)} · ${item.info}` : item.info)))}
      ${disclosure(t('近期预告', 'Upcoming'), upcoming.map(item => row(item,
        [t(`${item.days} 天后`, `In ${item.days} days`), item.info].filter(Boolean).join(' · '))))}
      ${disclosure(t('委托记录', 'Commission records'), (rows.other_commission || []).map(item => row(item)))}
      ${disclosure(t('本届记录', 'Current edition records'), (rows.completed || []).map(item => row(item)))}
      ${disclosure(t('按需配额', 'Optional quotas'), (rows.quotas || []).map(item => row(item)))}
      ${disclosure(t('待识别数据', 'Unrecognized data'), warnings.map(note => `<li>${esc(note)}</li>`))}
    </div>`;
    bindPlan(panel, actions, upcoming);
    entities.home();
    const goal = panel.querySelector('.rt-goal');
    if (goal) {
      goal.open = store.get('worldapart.goal.breakthrough', false) === true;
      goal.addEventListener('toggle', () => goal.isConnected && store.set('worldapart.goal.breakthrough', goal.open));
    }
  }

  window.PROGRESS_VIEWS = window.PROGRESS_VIEWS || {};
  window.PROGRESS_VIEWS.routine = render;
}());
