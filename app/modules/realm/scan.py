# -*- coding: utf-8 -*-
"""境界修为扫描：当前境界、修为缺口、下一目标与材料持有情况。"""
from app.game_data.inventory import bag_slots, item_id
from meta_update import _int


def meta(metadata):
    return (metadata or {}).get("realm") or {}


def prepare(game_dir):
    return None


def _bag_counts(bag):
    """背包条目计数：兼容 [索引, 条目] 列表、字典与 {物品id: 数量} 简表，count=0 不兜底成 1。"""
    entries = bag.get("items") if isinstance(bag, dict) else bag
    keyed = isinstance(entries, dict)
    counts = {}
    for key, entry in bag_slots(entries):
        fallback = key if (keyed or isinstance(key, (int, str))) else None
        if isinstance(entry, dict):
            iid = item_id(entry, fallback)
            raw = entry.get("count")
            if raw is None:
                raw = entry.get("num")
            qty = 1 if raw is None else _int(raw, 0)
        elif isinstance(entry, (int, float)) and fallback is not None:
            iid, qty = item_id({}, fallback), _int(entry, 0)
        else:
            continue
        iid_int = _int(iid, 0)
        if iid_int and qty > 0:
            counts[iid_int] = counts.get(iid_int, 0) + qty
    return counts


def _npc_holders(npcs, material_ids, limit=8):
    holders = {}
    for npc in (npcs or {}).values():
        if not isinstance(npc, dict):
            continue
        # worldStatus==2 为已退隐/寿元已尽，不再计入当前可持有材料的人物。
        if _int(npc.get("worldStatus"), -1) == 2:
            continue
        cfg = _int(npc.get("npcCfgId"))
        for item_id, count in _bag_counts(npc.get("bag")).items():
            if item_id not in material_ids:
                continue
            rows = holders.setdefault(item_id, [])
            if len(rows) >= limit:
                continue
            rows.append({"cfg": cfg, "count": count})
    return holders


def _auction_items(player, material_ids):
    """拍卖已生成拍品：只取每个拍卖行最近一期 occurrence，避免把往期货品当成本期可拿。"""
    auction = player.get("auction_component") or {}
    generated = auction.get("generated_reward_items") or {}
    best_occ = {}
    rows = []
    for entry in (generated or {}).values():
        if not isinstance(entry, dict):
            continue
        iid = _int(entry.get("item_id"))
        if iid not in material_ids:
            continue
        venue = _int(entry.get("venue_id"))
        occ = _int(entry.get("occurrence_time_units"))
        rows.append((venue, occ, iid, max(1, _int(entry.get("quantity"), 1))))
        if occ > best_occ.get(venue, -1):
            best_occ[venue] = occ
    out = {}
    for venue, occ, iid, qty in rows:
        if occ and occ < best_occ.get(venue, occ):
            continue
        out.setdefault(iid, []).append({"venue": venue, "qty": qty})
    return out


def _major_version(meta_obj):
    # 与 GameVersionGate.get_CurrentMajorVersion 一致：配置缺失时回退 1；旧快照无该字段时层缺 vreq 也不会误判锁定。
    return _int((meta_obj or {}).get("current_major_version"), 1) or 1


def _layer_locked(meta_obj, layer):
    if not isinstance(layer, dict):
        return False
    vreq = _int(layer.get("vreq"), 0)
    return vreq > 0 and _major_version(meta_obj) < vreq


def _realm_first_layer(meta_obj, realm):
    phases = (meta_obj or {}).get("phases") or {}
    for pid in (realm or {}).get("phases") or []:
        ph = phases.get(str(_int(pid))) or {}
        lids = [_int(x) for x in ph.get("layers") or [] if _int(x)]
        if lids:
            return lids[0]
    return 0


def _find_next_layer(meta_obj, layer_id):
    """与 CombatModel.FindNextLayer 一致：本阶段下一层 → 下一非空阶段首层 → next_realm 首层。"""
    meta_obj = meta_obj or {}
    layers = meta_obj.get("layers") or {}
    phases = meta_obj.get("phases") or {}
    realms_by_id = {_int(r.get("id")): r for r in meta_obj.get("realms") or [] if isinstance(r, dict)}
    cur = layers.get(str(layer_id)) or {}
    phase = phases.get(str(_int(cur.get("phase")))) or {}
    lids = [_int(x) for x in phase.get("layers") or [] if _int(x)]
    lid = _int(layer_id)
    if lid in lids:
        idx = lids.index(lid)
        if idx + 1 < len(lids):
            return lids[idx + 1]
    realm = realms_by_id.get(_int(phase.get("realm"))) or {}
    r_phases = [_int(x) for x in realm.get("phases") or [] if _int(x)]
    pid = _int(phase.get("id"))
    if pid in r_phases:
        pidx = r_phases.index(pid)
        if pidx + 1 < len(r_phases):
            nxt_ph = phases.get(str(r_phases[pidx + 1])) or {}
            n_lids = [_int(x) for x in nxt_ph.get("layers") or [] if _int(x)]
            if n_lids:
                return n_lids[0]
    next_realm = realms_by_id.get(_int(realm.get("next"))) or {}
    nr_layers = (phases.get(str((next_realm.get("phases") or [0])[0])) or {}).get("layers") or []
    nr_lids = [_int(x) for x in nr_layers if _int(x)]
    return nr_lids[0] if nr_lids else 0


def _material_state(meta_obj, counts, holders, auctions):
    state = {}
    for key, info in (meta_obj.get("materials") or {}).items():
        item_id = _int(info.get("id")) or _int(key)
        state[item_id] = {
            "id": item_id,
            "owned": counts.get(item_id, 0),
            "held": holders.get(item_id) or [],
            "auction": auctions.get(item_id) or [],
        }
    return state


def _with_state(mats, state):
    out = []
    for entry in mats or []:
        item_id = _int(entry.get("id"))
        info = state.get(item_id) or {}
        out.append({
            "id": item_id, "need": max(1, _int(entry.get("qty"), 1)),
            "owned": info.get("owned", 0),
            "held": info.get("held") or [],
            "auction": info.get("auction") or [],
        })
    return out


_TALENT_NODE_SOURCE_TYPE = 4  # ExploreLevelOutGameEffectSourceType.TALENT_PATH_NODE


def _demonic_phase_material_free(player, rules):
    """与 DemonicCultivatorManager.CanBreakthroughPhaseWithoutMaterials 一致：

    - 解锁来源为已学习的天赋节点（TalentPathModel.HasLearned → talent_path_learned_nodes，
      sourceType=4 且 unlockValue==1）；EnsureDemonicCultivatorReady 在组件缺失时补 0 魔气。
    - BuildSnapshot 对多个已生效的免材料效果取最小正阈值 MaterialFreePhaseBreakthroughQi。
    - 当前魔气 player.demonic_cultivator.current_demonic_qi >= 阈值时，
      GetPhaseBreakthroughMaterials 直接返回空列表（仅阶段突破免材料，境界突破不免）。
    """
    player = player if isinstance(player, dict) else {}
    demonic = player.get("demonic_cultivator")
    qi = max(0, _int(demonic.get("current_demonic_qi"), 0)) if isinstance(demonic, dict) else 0
    talent = player.get("talent_path")
    raw_learned = talent.get("talent_path_learned_nodes") if isinstance(talent, dict) else None
    if isinstance(raw_learned, dict):
        learned = {_int(key) for key in raw_learned}
    else:
        learned = {_int(item) for item in (raw_learned or [])
                   if isinstance(item, (int, float, str))}
    thresholds = []
    for rule in rules or []:
        if not isinstance(rule, dict) or _int(rule.get("source_type")) != _TALENT_NODE_SOURCE_TYPE:
            continue
        threshold = _int(rule.get("qi"))
        if threshold <= 0 or _int(rule.get("unlock")) != 1:
            continue
        if _int(rule.get("source_id")) not in learned:
            continue
        thresholds.append(threshold)
    if not thresholds:
        return False, 0
    need_qi = min(thresholds)
    return qi >= need_qi, need_qi


def _rate_info(realm):
    base = _int(realm.get("rate"))
    limit = _int(realm.get("optional_limit"))
    bonuses = sorted((_int(opt.get("bonus")) for opt in realm.get("optional") or []), reverse=True)
    top = bonuses[:limit] if limit > 0 else []
    max_rate = min(100, base + sum(top))
    methods = []
    for method in realm.get("methods") or []:
        need = _int(method.get("need"))
        methods.append({
            "name": method.get("name") or "突破方式",
            "need": need,
            "rate": min(100, base + sum(bonuses[:need])),
        })
    return {
        "base": base, "limit": limit, "max": max_rate,
        "optional": [{"id": _int(opt.get("id")), "bonus": _int(opt.get("bonus"))}
                     for opt in realm.get("optional") or []],
        "methods": methods,
    }


def _rewards(meta_obj, realm):
    layers = meta_obj.get("layers") or {}
    realms = {_int(row.get("id")): row for row in meta_obj.get("realms") or []}
    next_realm = realms.get(_int(realm.get("next")))
    if not next_realm:
        return None
    phases = meta_obj.get("phases") or {}
    current_phase = phases.get(str((realm.get("phases") or [0])[-1])) or {}
    current_layers = current_phase.get("layers") or []
    next_phase = phases.get(str((next_realm.get("phases") or [0])[0])) or {}
    next_layers = next_phase.get("layers") or []
    current = layers.get(str(current_layers[-1] if current_layers else 0)) or {}
    target = layers.get(str(next_layers[0] if next_layers else 0)) or {}
    delta = {}
    # 属性 id 由配置表决定，这里只跳过寿元（单独展示），其余新增属性自动带入。
    for key in sorted(set((current.get("attrs") or {})) | set((target.get("attrs") or {})),
                      key=lambda item: _int(item)):
        if str(key) == "999":
            continue
        before = _int((current.get("attrs") or {}).get(key))
        after = _int((target.get("attrs") or {}).get(key))
        if after != before:
            delta[str(key)] = after - before
    gains = realm.get("gains") or {}
    return {
        "realm": _int(next_realm.get("id")), "name": next_realm.get("name"),
        "path": _int(gains.get("path")), "spirit": _int(gains.get("spirit")),
        "lifespan": _int(target.get("lifespan")), "lifespan_now": _int(current.get("lifespan")),
        "delta": delta,
    }


def scan(obj, meta_obj, state=None):
    if not meta_obj or not meta_obj.get("layers"):
        return {}
    player = (obj or {}).get("playerModel") or {}
    combat = player.get("combat") or {}
    layer_id = _int(combat.get("cultivate_layer_id"))
    layer = (meta_obj.get("layers") or {}).get(str(layer_id))
    if not layer:
        return {"ok": False}
    phase = (meta_obj.get("phases") or {}).get(str(layer.get("phase"))) or {}
    realms = {_int(row.get("id")): row for row in meta_obj.get("realms") or []}
    realm = realms.get(_int(phase.get("realm"))) or {}

    exp = _int(combat.get("cultivate_exp"))
    need = _int(layer.get("exp"))
    reserve = _int(combat.get("cultivate_reserve_exp"))
    reserve_limit = _int(realm.get("reserve"))

    phases = meta_obj.get("phases") or {}
    realm_phases = [str(item) for item in realm.get("phases") or []]
    last_phase = bool(realm_phases) and str(phase.get("id")) == realm_phases[-1]

    material_ids = {_int(key) for key in (meta_obj.get("materials") or {})}
    counts = _bag_counts(player.get("bag"))
    holders = _npc_holders((obj or {}).get("npcs") or {}, material_ids)
    auctions = _auction_items(player, material_ids)
    mat_state = _material_state(meta_obj, counts, holders, auctions)

    # 与 UPFCultivationPanelMapper / CombatModel 一致：按 FindNextLayer 的目标层所属阶段/境界
    # 区分升层、阶段突破、境界突破，并用 layer.version_required <= CURRENT_GAME_REALM_VERSION 判定版本锁。
    all_layers = meta_obj.get("layers") or {}
    next_layer_id = _find_next_layer(meta_obj, layer_id)
    next_layer = all_layers.get(str(next_layer_id)) or {} if next_layer_id else {}
    next_version_locked = bool(next_layer_id and _layer_locked(meta_obj, next_layer))
    next_phase_id = _int(next_layer.get("phase"))
    next_phase_row = phases.get(str(next_phase_id)) or {}
    next_realm_id = _int(next_phase_row.get("realm"))
    cur_realm_id = _int(phase.get("realm"))
    cur_phase_id = _int(phase.get("id"))
    phase_days = _int(phase.get("days"))
    phase_note = "修为满 + 阶段材料即可突破，无失败风险" + \
        ("；突破耗时 %d 天" % phase_days if phase_days > 0 else "")
    phase_free, phase_free_qi = _demonic_phase_material_free(
        player, meta_obj.get("demonic_phase_free"))

    def phase_mats():
        return [] if phase_free else _with_state(phase.get("mats"), mat_state)

    def realm_target_info():
        nxt = realms.get(_int(realm.get("next"))) or {}
        return {
            "kind": "realm", "label": "%s（境界突破）" % (nxt.get("name") or realm.get("name")),
            "exp_need": need, "exp_have": exp,
            "materials": _with_state(realm.get("mats"), mat_state),
            "rate": _rate_info(realm), "days": _int(realm.get("days")), "years": realm.get("years"),
            "battle": realm.get("battle"), "rewards": _rewards(meta_obj, realm),
            "note": "失败会倒退 1 层修为",
        }

    if next_version_locked:
        next_info = {
            "kind": "cap", "version_locked": True,
            "label": phase.get("name") or realm.get("name"),
            "exp_need": need, "exp_have": exp, "materials": [],
            "note": "更高境界暂未开放，需游戏后续版本解锁",
        }
    elif next_layer_id:
        if next_realm_id and next_realm_id != cur_realm_id and _int(realm.get("next")):
            next_info = realm_target_info()
        elif next_phase_id and next_phase_id != cur_phase_id:
            next_info = {
                "kind": "phase", "label": "%s（阶段突破）" % (next_phase_row.get("name") or "下一阶段"),
                "exp_need": need, "exp_have": exp,
                "materials": phase_mats(), "material_free": phase_free,
                "days": phase_days, "note": phase_note,
            }
        else:
            next_info = {
                "kind": "layer", "label": "%s · %s 层" % (phase.get("name"), next_layer.get("layer")),
                "exp_need": need, "exp_have": exp, "materials": [],
                "note": "修为满即可升层，不需要材料",
            }
    elif last_phase and _int(realm.get("next")):
        next_info = realm_target_info()
    elif last_phase:
        next_info = {
            "kind": "cap", "version_locked": False, "label": "%s · 已达开放上限" % realm.get("name"),
            "exp_need": need, "exp_have": exp, "materials": [],
            "note": "当前版本没有更高境界",
        }
    else:
        next_info = {
            "kind": "phase", "label": "%s（阶段突破）" % "下一阶段",
            "exp_need": need, "exp_have": exp,
            "materials": phase_mats(), "material_free": phase_free,
            "days": phase_days, "note": phase_note,
        }

    preview = None
    if _int(realm.get("next")):
        next_realm_row = realms.get(_int(realm.get("next"))) or {}
        target_first_layer = _realm_first_layer(meta_obj, next_realm_row)
        preview = {
            "label": "%s → %s" % (realm.get("name"), next_realm_row.get("name")),
            "materials": _with_state(realm.get("mats"), mat_state),
            "rate": _rate_info(realm), "days": _int(realm.get("days")),
            "years": realm.get("years"), "battle": realm.get("battle"),
            "rewards": _rewards(meta_obj, realm),
            "locked": _layer_locked(meta_obj, all_layers.get(str(target_first_layer))),
        }

    phase_preview = None
    realm_phase_ids = [str(item) for item in realm.get("phases") or []]
    current_index = realm_phase_ids.index(str(phase.get("id"))) \
        if str(phase.get("id")) in realm_phase_ids else -1
    next_phase = phases.get(realm_phase_ids[current_index + 1]) if 0 <= current_index + 1 < len(realm_phase_ids) else {}
    if next_phase and phase.get("mats") and not next_version_locked:
        phase_preview = {
            "label": "%s → %s" % (phase.get("name"), next_phase.get("name")),
            "materials": phase_mats(), "material_free": phase_free,
            "days": phase_days, "note": phase_note,
        }

    # 目标材料 + 当前境界助道灵物的妖兽刷新情况
    stage_block = phase_preview or preview
    stage_ids = {_int(entry.get("id")) for entry in (stage_block or {}).get("materials") or []}
    aux_ids = {_int(opt.get("id")) for opt in realm.get("optional") or []}
    monsters = None
    if stage_ids or aux_ids:
        monster_teams = meta_obj.get("monster_teams") or {}
        space_names = meta_obj.get("space_names") or {}
        stage_teams = {key: team for key, team in monster_teams.items()
                       if set(_int(m) for m in team.get("mats") or []) & stage_ids}
        # 助道灵物同样由妖兽掉落，单独统计，避免被当成阶段突破材料计入缺口。
        aux_teams = {key: team for key, team in monster_teams.items()
                     if set(_int(m) for m in team.get("mats") or []) & aux_ids}
        spaces = (obj or {}).get("spaces") or {}
        spawns = []
        aux_spawns = []
        rare_spawns = []
        space_cd = {}
        spawn_map = {}
        team_counts = {}
        now_time = (obj or {}).get("currentGameTime") or {}
        now_day = (_int(now_time.get("year")), _int(now_time.get("month")), _int(now_time.get("day")))
        if not (now_day[0] or now_day[1] or now_day[2]):
            now_day = None
        for space in spaces.values():
            if not isinstance(space, dict):
                continue
            space_id = _int(space.get("spaceId"))
            state = space.get("interactState") or {}
            cd = state.get("monster_born_cd_until")
            if isinstance(cd, dict) and space_id:
                day_key = (_int(cd.get("year")), _int(cd.get("month")), _int(cd.get("day")))
                if day_key[0] and (space_id not in space_cd or day_key < space_cd[space_id]):
                    space_cd[space_id] = day_key
            monster = state.get("monster") or {}
            team_id = _int(monster.get("monster_team_id")) if isinstance(monster, dict) else 0
            # 游戏在场判定：Monster 非空且 MonsterTeamId != 0（MonsterSpaceHandler.OnEnterSpace）。
            if not team_id or not space_id:
                continue
            team_any = monster_teams.get(str(team_id))
            if team_any:
                spawn_map[(space_id, team_id)] = {"space": space_id, "team": team_id}
                team_counts[team_id] = team_counts.get(team_id, 0) + 1
        stage_team_ids = {_int(k) for k in stage_teams}
        aux_team_ids = {_int(k) for k in aux_teams}
        for row in spawn_map.values():
            space_id, team_id = row["space"], row["team"]
            team_any = monster_teams[str(team_id)]
            space_name = space_names.get(str(space_id)) or "未识别地点"
            base = {"team": team_id, "name": team_any.get("name"), "rare": bool(team_any.get("rare")),
                    "space": space_id, "space_name": space_name}
            mats_all = set(_int(m) for m in team_any.get("mats") or [])
            # 只把「当前要准备/辅材」相关的稀有妖兽放进稀有摘要，避免无关境界稀有妖兽干扰结论。
            if team_any.get("rare") and (mats_all & (stage_ids | aux_ids)):
                rare_spawns.append(dict(base, mats=sorted(mats_all & (stage_ids | aux_ids))))
            if team_id in stage_team_ids:
                spawns.append(dict(base, mats=sorted(mats_all & stage_ids)))
            if team_id in aux_team_ids:
                aux_spawns.append(dict(base, mats=sorted(mats_all & aux_ids)))
        spawns.sort(key=lambda row: (0 if row.get("rare") else 1, row.get("space_name") or ""))
        rare_spawns.sort(key=lambda row: row.get("space_name") or "")
        aux_spawns.sort(key=lambda row: (0 if row.get("rare") else 1, row.get("space_name") or ""))

        def team_row(team, mats_filter):
            t_mats = sorted(set(_int(m) for m in team.get("mats") or []) & mats_filter)
            places = team.get("places") or []
            parts = []
            for p in places[:3]:
                pname = space_names.get(str(p.get("space"))) or "未识别地点"
                parts.append("%s(%s%%)" % (pname, p.get("chance")))
            ptext = "、".join(parts) + (" 等%d处" % len(places) if len(places) > 3 else "")
            return {"id": team.get("id"), "name": team.get("name"), "rare": bool(team.get("rare")),
                    "weight": _int(team.get("weight")), "mats": t_mats,
                    "spawned": team_counts.get(_int(team.get("id")), 0),
                    "places_text": ptext, "places_count": len(places)}

        teams = sorted((team_row(team, stage_ids) for team in stage_teams.values()),
                       key=lambda row: (0 if row.get("rare") else 1, row.get("id") or 0))
        aux_teams_out = sorted((team_row(team, aux_ids) for team in aux_teams.values()),
                               key=lambda row: (0 if row.get("rare") else 1, row.get("id") or 0))
        covered = set().union(*(set(team["mats"]) for team in teams)) if teams else set()
        aux_covered = set().union(*(set(team["mats"]) for team in aux_teams_out)) if aux_teams_out else set()
        rel_spaces = {p.get("space") for key in (set(stage_teams) | set(aux_teams))
                      for p in (monster_teams[key].get("places") or [])}
        future_days = [d for sid, d in space_cd.items()
                       if (not rel_spaces or sid in rel_spaces) and (now_day is None or d > now_day)]
        refresh_until = ""
        if future_days:
            refresh_until = "%d年%d月%d日" % min(future_days)
        spawned_mat_ids = sorted({m for (sid, tid) in spawn_map
                                  for m in (monster_teams.get(str(tid)) or {}).get("mats") or []})
        rare_needed = sum(1 for key in (set(stage_teams) | set(aux_teams))
                          if (monster_teams.get(key) or {}).get("rare"))
        monsters = {
            "stage_label": (stage_block or {}).get("label") or "",
            "stage_mats": sorted(stage_ids),
            "spawns": spawns, "rare_spawns": rare_spawns,
            "teams": teams[:12],
            "missing": sorted(stage_ids - covered),
            "aux_mats": sorted(aux_ids),
            "aux_spawns": aux_spawns,
            "aux_teams": aux_teams_out[:12],
            "aux_covered": sorted(aux_covered),
            "refresh_until": refresh_until,
            "refresh_days": _int(meta_obj.get("wild_monster_refresh_days"), 30) or 30,
            "spawn_count": len(spawns),
            "relevant_total": len({(s["space"], s["team"]) for s in (spawns + aux_spawns + rare_spawns)}),
            "rare_spawn_count": len(rare_spawns),
            "rare_needed": rare_needed,
            "spawned_mat_ids": spawned_mat_ids,
        }

    spots = player.get("spirit_spot_runtime") or {}
    permanent = spots.get("permanent_spots") or {}
    current_spots = spots.get("spots") or {}
    spirit = {
        "reserve": reserve, "limit": reserve_limit,
        "permanent_count": len(permanent),
        "permanent_exp": sum(_int(v.get("absorbed_exp")) for v in permanent.values() if isinstance(v, dict)),
        "permanent_total": sum(_int(v.get("fixed_total_exp")) for v in permanent.values() if isinstance(v, dict)),
        "cycle_count": len(current_spots),
        "cycle_exp": sum(_int(v.get("absorbed_exp")) for v in current_spots.values() if isinstance(v, dict)),
        "cycle_total": sum(_int(v.get("fixed_total_exp")) for v in current_spots.values() if isinstance(v, dict)),
        "cycle_start_day": _int(spots.get("cycle_start_day")),
        "config": realm.get("spirit") or {},
    }

    notice = player.get("realm_breakthrough_notice") or {}
    last = None
    if notice.get("completed"):
        days = max(0, _int(notice.get("end_units")) - _int(notice.get("start_units"))) / 12.0
        last = {
            "days": round(days), "years": round(days / 365, 1),
            "friends": len(notice.get("friends") or []),
        }

    achievement = player.get("achievement_component") or {}
    quest_component = player.get("questComponent") or {}
    saved_quests = quest_component.get("quests") or {}
    quest_state = {}
    for key, value in saved_quests.items():
        try:
            quest_state[int(key)] = _int((value or {}).get("state"))
        except (TypeError, ValueError):
            continue
    missing = 0
    for entry in (next_info or {}).get("materials") or []:
        missing += max(0, entry["need"] - entry["owned"])

    return {
        "ok": True,
        "who": player.get("playerName") or "",
        "layer": layer, "phase": phase, "realm": realm,
        "exp": exp, "need": need,
        "pct": min(100, round(exp * 100.0 / need)) if need else 100,
        "reserve": reserve, "reserve_limit": reserve_limit,
        "blocked": {
            "phase": bool(combat.get("phase_breakthrough_blocked")),
            "realm": bool(combat.get("realm_breakthrough_blocked")),
        },
        "failure": {
            "streak": _int(achievement.get("consecutive_realm_breakthrough_failure_count")),
            "target": _int(achievement.get("realm_breakthrough_failure_target_realm_id")),
        },
        "next": next_info,
        "preview": preview,
        "phase_preview": phase_preview,
        "monsters": monsters,
        "spirit": spirit,
        "last": last,
        "materials": mat_state,
        "phase_material_free": phase_free,
        "phase_free_qi": phase_free_qi,
        "quest_state": quest_state,
        "missing": missing,
    }


def post(rows, state, original, path):
    return rows


def enrich(module, meta_obj, state=None):
    payload = module or {}
    data = payload.get("rows") if isinstance(payload.get("rows"), dict) else None
    if data is None:
        return payload
    module = dict(payload)
    module.update(data)
    if not module.get("ok"):
        return module
    catalog = meta_obj.get("materials") or {}
    npc_names = meta_obj.get("npc_names") or {}
    venues = meta_obj.get("venues") or {}
    current_ids = {entry["id"] for entry in (module.get("next") or {}).get("materials") or []}
    # 图鉴的“当前缺口”除了下一目标，还包括本境界突破和当前阶段突破要用的材料，
    # 这样即使当前只是在刷层，也能提前看到真正要准备的东西。
    focus = {}
    for block in (module.get("next"), module.get("preview")):
        for entry in (block or {}).get("materials") or []:
            focus[_int(entry.get("id"))] = max(1, _int(entry.get("need"), 1))
    if not module.get("phase_material_free"):
        for entry in (module.get("phase") or {}).get("mats") or []:
            focus.setdefault(_int(entry.get("id")), max(1, _int(entry.get("qty"), 1)))
    optional_ids = {_int(opt.get("id")) for opt in (module.get("realm") or {}).get("optional") or []}

    def decorate(entry):
        entry = dict(entry)
        entry["name"] = (catalog.get(str(entry["id"])) or {}).get("name") or "未识别物品"
        held = []
        for item in entry.get("held") or []:
            held.append({"cfg": item.get("cfg"), "count": item.get("count"),
                         "name": npc_names.get(str(item.get("cfg"))) or "未识别人物"})
        entry["held"] = held
        auction = []
        for item in entry.get("auction") or []:
            auction.append({"venue": venues.get(str(item.get("venue"))) or "未识别拍卖行",
                            "qty": item.get("qty")})
        entry["auction"] = auction
        return entry

    for key in ("next", "preview", "phase_preview"):
        block = module.get(key)
        if isinstance(block, dict):
            block["materials"] = [decorate(entry) for entry in block.get("materials") or []]

    materials = []
    for key, info in catalog.items():
        item_id = _int(key)
        state_row = (module.get("materials") or {}).get(item_id) or {}
        row = dict(info)
        row["owned"] = state_row.get("owned", 0)
        row["need"] = focus.get(item_id, 0)
        row["on_target"] = item_id in focus
        row["current"] = item_id in focus and row["owned"] < row["need"]
        row["optional"] = item_id in optional_ids
        row["held"] = []
        for item in state_row.get("held") or []:
            row["held"].append({"cfg": item.get("cfg"), "count": item.get("count"),
                                "name": npc_names.get(str(item.get("cfg"))) or "未识别人物"})
        row["auction"] = []
        for item in state_row.get("auction") or []:
            row["auction"].append({"venue": venues.get(str(item.get("venue"))) or "未识别拍卖行",
                                   "qty": item.get("qty")})
        state_names = meta_obj.get("quest_states") or {}
        saved = module.get("quest_state") or {}
        for source in row.get("sources") or []:
            quest_id = _int(source.get("quest"))
            if not quest_id:
                continue
            code = saved.get(quest_id, saved.get(str(quest_id)))
            source["state"] = code
            source["state_name"] = ("未接取" if code is None
                                    else ((state_names.get(str(code)) or "未知状态")))
        materials.append(row)
    materials.sort(key=lambda row: (0 if row.get("current") else 1,
                                    0 if row.get("on_target") else 1,
                                    0 if row.get("optional") else 1,
                                    _int(row.get("realm")), _int(row.get("type")),
                                    -_int(row.get("quality")), row.get("id")))
    module["materials"] = materials
    module["focus_missing"] = sum(max(0, row["need"] - row["owned"]) for row in materials
                                   if row.get("on_target"))
    monsters = module.get("monsters")
    if isinstance(monsters, dict):
        def names(ids):
            return [(catalog.get(str(_int(item))) or {}).get("name") or "未识别物品" for item in ids or []]
        monsters["stage_mat_names"] = names(monsters.get("stage_mats"))
        monsters["missing_names"] = names(monsters.get("missing"))
        monsters["aux_mat_names"] = names(monsters.get("aux_mats"))
        monsters["aux_covered_names"] = names(monsters.get("aux_covered"))
        for key in ("spawns", "rare_spawns", "teams", "aux_spawns", "aux_teams"):
            for row in monsters.get(key) or []:
                row["mats_names"] = names(row.get("mats"))
    module["realms"] = meta_obj.get("realms") or []
    module["phases"] = meta_obj.get("phases") or {}
    module["layers"] = meta_obj.get("layers") or {}
    module["attr_names"] = meta_obj.get("attr_names") or {}
    module["type_labels"] = meta_obj.get("type_labels") or {}
    module["current_major_version"] = _major_version(meta_obj)
    return module


def summary(module):
    if not module or not module.get("ok"):
        return "境界修为：暂无有效存档"
    next_info = module.get("next") or {}
    gap = max(0, _int(next_info.get("exp_need")) - _int(next_info.get("exp_have")))
    if next_info.get("version_locked"):
        return "境界修为：%s · %s 层，修为 %d/%d；已达当前版本境界上限" % (
            (module.get("phase") or {}).get("name") or "?",
            (module.get("layer") or {}).get("layer") or "?",
            _int(module.get("exp")), _int(module.get("need")))
    target = next_info.get("label") or "下一目标"
    missing = _int(module.get("focus_missing")) or _int(module.get("missing"))
    tail = "；待备 %d 件材料" % missing if missing else ""
    return "境界修为：%s · %s 层，修为 %d/%d；下一目标 %s（差 %d 修为）%s" % (
        (module.get("phase") or {}).get("name") or "?",
        (module.get("layer") or {}).get("layer") or "?",
        _int(module.get("exp")), _int(module.get("need")), target, gap, tail)
