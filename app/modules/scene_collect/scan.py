# -*- coding: utf-8 -*-
"""场景收集扫描：按存档 interactState 与当前游戏时间算未收摆件、可采槽位与恢复时间。"""
from app.game_data.cultivation import current_realm_id
from meta_update import _int

UNITS_PER_DAY = 12  # GameTime.ToTotalUnits 机器码：ToTotalDays()*12 + (unit-1)
MAX_DROP_DEPTH = 8  # PlayerModel.ParseRewardDrop 递归上限 depth <= 8


def _realm_fields(sm, cur_realm_id, realm_names):
    req = _int(sm.get("realm_req")) or None
    return {
        "realm_req": req,
        "realm_req_name": (realm_names.get(str(req)) or ("未识别境界" if req else "")),
        "realm_locked": bool(req and cur_realm_id and req > cur_realm_id),
    }


def _month_days(meta_obj):
    raw = meta_obj.get("month_days") or []
    days = [max(1, _int(v, 30)) for v in raw[:12]]
    return days + [30] * (12 - len(days))


def _to_total_units(t, month_days):
    if not isinstance(t, dict) or any(t.get(k) is None for k in ("year", "month", "day", "unit")):
        return None
    year = max(1, _int(t.get("year"), 1))
    month = min(12, max(1, _int(t.get("month"), 1)))
    day = max(1, _int(t.get("day"), 1))
    unit = min(12, max(1, _int(t.get("unit"), 1)))
    year_days = sum(month_days)
    total_days = (year - 1) * year_days + sum(month_days[:month - 1]) + day - 1
    return total_days * UNITS_PER_DAY + (unit - 1)


def _from_total_units(units, month_days, unit_names):
    total_days, unit_idx = divmod(max(0, int(units)), UNITS_PER_DAY)
    year_days = sum(month_days)
    year = total_days // year_days + 1
    rem = total_days % year_days
    month = 12
    for idx, cnt in enumerate(month_days):
        if idx == 11 or rem < cnt:
            month = idx + 1
            break
        rem -= cnt
    day = rem + 1
    uname = unit_names[unit_idx] if unit_idx < len(unit_names) and unit_names[unit_idx] else ""
    suffix = ("%s时" % uname) if uname and not uname.endswith("时") else (uname or "第%d时辰" % (unit_idx + 1))
    return "%d年%d月%d日 %s" % (year, month, day, suffix)


def _remain_text(rem_units):
    days, u = divmod(max(0, int(rem_units)), UNITS_PER_DAY)
    if days and u:
        return "%d天%d时辰" % (days, u)
    if days:
        return "%d天" % days
    return "%d时辰" % max(1, u)


def _layer_matched(v, layer_id):
    # PlayerModel.IsRewardDropLayerMatched：层数限制非空时要求 currentLayerId > 0
    lo, hi = v.get("min"), v.get("max")
    if lo is None and hi is None:
        return True
    if not layer_id or _int(layer_id) <= 0:
        return False
    if lo is not None and layer_id < lo:
        return False
    if hi is not None and layer_id > hi:
        return False
    return True


def _pick_variant(variants, layer_id):
    # PlayerModel.GetMatchedRewardDropVariant：取首个匹配变体，全不匹配返回 null（不兜底错位变体）
    if not variants:
        return None
    if layer_id and _int(layer_id) > 0:
        for v in variants:
            if _layer_matched(v, layer_id):
                return v
        return None
    for v in variants:
        if v.get("min") is None and v.get("max") is None:
            return v
    return None


def _collect_drop(drop_id, layer_id, drops, fixed, randoms, depth=0, stack=()):
    did = str(_int(drop_id))
    if not did or did == "0" or did in stack or depth > MAX_DROP_DEPTH:
        return
    v = _pick_variant(drops.get(did) or [], layer_id)
    if not v:
        return
    vtype = _int(v.get("type"), 1)
    items = v.get("items") or []
    if vtype == 1:
        for iid, lo, hi, _w in items:
            if not iid or hi <= 0:
                continue
            old = fixed.get(iid)
            fixed[iid] = [old[0] + lo, old[1] + hi] if old else [lo, hi]
    elif vtype == 2:
        # 权重池只抽一项，不能写成全得；预览统一标随机。
        for iid, lo, hi, _w in items:
            if iid and hi > 0 and (iid, lo, hi) not in randoms:
                randoms.append((iid, lo, hi))
    elif vtype in (4, 5):
        # PlayerModel.ParseRewardDrop（ISIL）：
        # type=4 逐个 rewardDropList 子项独立掷 min(dropWeight,10000)/10000 概率；
        # type=5 GetWeightedRandomChildReward 按 dropWeight 权重只抽 1 个子项；
        # 两者随后都经 AppendChildRewardDrops 按 rollCountMin~rollCountMax 随机次数展开子池。
        # 均为概率/随机产出，子池物品并入 randoms（界面标「随机」），不写成必得；其它 type 游戏不产出。
        for sub in (v.get("subs") or []):
            _child_random_preview(sub, layer_id, drops, randoms, depth + 1, stack + (did,))


def _child_random_preview(sub, layer_id, drops, randoms, depth, stack):
    if not isinstance(sub, (list, tuple)) or len(sub) < 4:
        return
    sub_id = _int(sub[0])
    rmin, rmax = max(0, _int(sub[1])), max(0, _int(sub[2]))
    rmin, rmax = rmin, max(rmin, rmax)
    weight = _int(sub[3])
    # IsValidChildRewardDrop：rewardDropId > 0、dropWeight > 0、max(rollCountMin, rollCountMax) > 0
    if sub_id <= 0 or weight <= 0 or rmax <= 0:
        return
    cfixed, crandoms = {}, []
    _collect_drop(sub_id, layer_id, drops, cfixed, crandoms, depth, stack)
    for iid, (lo, hi) in cfixed.items():
        item = (iid, lo * rmin, hi * rmax)
        if item not in randoms:
            randoms.append(item)
    for iid, lo, hi in crandoms:
        item = (iid, lo * rmin, hi * rmax)
        if item not in randoms:
            randoms.append(item)


def _reward_bag(drop_ids, layer_id, meta_obj):
    drops = meta_obj.get("drops") or {}
    fixed, randoms = {}, []
    for did in drop_ids or []:
        _collect_drop(did, layer_id, drops, fixed, randoms)
    return fixed, randoms


def _merge_bag(dst_fixed, dst_randoms, src_fixed, src_randoms):
    for iid, (lo, hi) in src_fixed.items():
        old = dst_fixed.get(iid)
        dst_fixed[iid] = [old[0] + lo, old[1] + hi] if old else [lo, hi]
    for item in src_randoms:
        if item not in dst_randoms:
            dst_randoms.append(item)


def _format_bag(fixed, randoms, item_names):
    parts, names = [], []
    for iid, (lo, hi) in fixed.items():
        name = item_names.get(str(iid)) or "未识别物品"
        names.append(name)
        parts.append("%s ×%d" % (name, lo) if lo == hi else "%s ×%d~%d" % (name, lo, hi))
    rnd_parts, seen_rnd = [], set()
    for iid, lo, hi in randoms:
        if iid in fixed or iid in seen_rnd:
            continue
        seen_rnd.add(iid)
        name = item_names.get(str(iid)) or "未识别物品"
        names.append(name)
        rnd_parts.append("%s ×%d" % (name, lo) if lo == hi else "%s ×%d~%d" % (name, lo, hi))
    if rnd_parts:
        parts.append("随机：" + " / ".join(rnd_parts))
    return "、".join(parts), names


def _num_map(raw):
    out = {}
    if isinstance(raw, dict):
        for k, v in raw.items():
            out[_int(k, -1)] = v
    return out


def _cached_bag(drop_ids, layer_id, meta_obj, cache):
    key = (tuple(_int(d) for d in (drop_ids or []) if _int(d)), _int(layer_id))
    if key not in cache:
        fixed, randoms = _reward_bag(list(key[0]), layer_id, meta_obj)
        cache[key] = (fixed, randoms, *_format_bag(fixed, randoms, meta_obj.get("item_names") or {}))
    return cache[key]


def _merge_space_states(obj):
    """把 spaces[uuid].interactState 按 spaceId 汇总；同房间多实例冷却取最晚恢复，避免虚报可收。"""
    result = {}
    spaces = obj.get("spaces") or {}
    if not isinstance(spaces, dict):
        return result
    for rec in spaces.values():
        if not isinstance(rec, dict):
            continue
        sid = _int(rec.get("spaceId"))
        if not sid:
            continue
        ist = rec.get("interactState") or {}
        slot = result.setdefault(sid, {"explorations": {}, "harvest_units": {}, "additional": set()})
        for k, v in _num_map(ist.get("explorations")).items():
            slot["explorations"][k] = bool(slot["explorations"].get(k)) or bool(v)
        for k, v in _num_map(ist.get("harvest_units")).items():
            val = _int(v)
            old = slot["harvest_units"].get(k)
            slot["harvest_units"][k] = max(old, val) if old is not None else val
        extra = ist.get("additional_harvests") or []
        if isinstance(extra, dict):
            extra = extra.keys()
        try:
            slot["additional"].update(_int(x) for x in extra)
        except TypeError:
            pass
    return result


def _free_gather_talent_active(obj, meta_obj):
    """SocialAmount(NpcTalentUtilityKind=70)>0：由道友已生效的 FreeGatherAfterRefresh 天赋决定。

    ISIL 链路：BaseSpaceHandler.HasFreeHarvest -> SocialAmount(70) -> Sum(Current(), 70)，
    Current() = NpcTalentEffectScope.ForCurrentPlayer 取玩家道友（NpcRelationManager.GetDaoAllies）的生效天赋效果；
    Expressions.FreeGatherAfterRefresh 产 NpcTalentUtilityEffect(kind=70, amount=1)。
    存档对应：playerModel.npc_dao_ally.npc_ids、npcs[*].talent.slots（unlocked、slot_id、talent_id）、
    npcs[*].worldStatus（get_IsWorldActive 要求 worldStatus==0）与 cultivation_state.cultivate_layer_id。
    旧快照缺 free_harvest_talents 时返回 False，保守退回原口径（不计入免费窗口可收）。
    """
    talent_ids = {_int(x) for x in (meta_obj.get("free_harvest_talents") or []) if _int(x) > 0}
    pm = obj.get("playerModel") if isinstance(obj.get("playerModel"), dict) else {}
    dao_raw = (pm.get("npc_dao_ally") or {}).get("npc_ids") if isinstance(pm.get("npc_dao_ally"), dict) else []
    dao_ids = {_int(x) for x in (dao_raw if isinstance(dao_raw, (list, tuple)) else []) if _int(x) > 0}
    npcs = obj.get("npcs")
    if not talent_ids or not dao_ids or not isinstance(npcs, dict):
        return False, 0

    active_npcs = 0
    seen_cfg = set()
    for n in npcs.values():
        if not isinstance(n, dict):
            continue
        cfg_id = _int(n.get("npcCfgId"))
        if cfg_id not in dao_ids or cfg_id in seen_cfg:
            continue
        # GetDaoAllies 排除 worldStatus==2，IsWorldActive 要求 worldStatus==0；跨实例重复时只看首个活跃记录
        ws = _int(n.get("worldStatus"), 0)
        if ws != 0:
            continue
        seen_cfg.add(cfg_id)
        cult = n.get("cultivation_state") if isinstance(n.get("cultivation_state"), dict) else {}
        has_cult = _int(cult.get("cultivate_layer_id")) > 0
        talent = n.get("talent") if isinstance(n.get("talent"), dict) else {}
        slots = talent.get("slots")
        # EvaluateCore：槽数 >5 或 slot_id/talent_id 越界重复时记 Error，QueryEffectSources 跳过 Error 项
        if not isinstance(slots, list) or len(slots) > 5:
            continue
        scnt, tcnt = {}, {}
        for s in slots:
            if isinstance(s, dict):
                sid, tid = _int(s.get("slot_id")), _int(s.get("talent_id"))
                scnt[sid] = scnt.get(sid, 0) + 1
                tcnt[tid] = tcnt.get(tid, 0) + 1
        ok = False
        for s in slots:
            if not isinstance(s, dict):
                continue
            sid, tid = _int(s.get("slot_id")), _int(s.get("talent_id"))
            if not (1 <= sid <= 5 and tid > 0) or scnt.get(sid) != 1 or tcnt.get(tid) != 1:
                continue
            if not has_cult and sid != 1:
                continue
            if s.get("unlocked") is True and tid in talent_ids:
                ok = True
                break
        if ok:
            active_npcs += 1
    return active_npcs > 0, active_npcs


def scan(obj, meta_obj, state=None):
    obj = obj or {}
    meta_obj = meta_obj or {}
    spaces_meta = meta_obj.get("spaces") or {}
    space_names = meta_obj.get("space_names") or {}
    item_names = meta_obj.get("item_names") or {}
    month_days = _month_days(meta_obj)
    unit_names = meta_obj.get("unit_names") or []
    warnings = []

    has_save = bool(obj and isinstance(obj.get("spaces"), dict) and obj.get("spaces"))
    gt = obj.get("currentGameTime") if isinstance(obj.get("currentGameTime"), dict) else {}
    now_units = _to_total_units(gt, month_days)
    time_ok = now_units is not None
    if not time_ok:
        warnings.append("存档缺少当前游戏时间，冷却剩余时长待识别（悬停行可看恢复日期）")

    pm_combat = ((obj.get("playerModel") or {}).get("combat") or {})
    layer_id = _int(pm_combat.get("cultivate_layer_id")) or None
    base_attrs = pm_combat.get("base_attrs")
    base_attrs = base_attrs if isinstance(base_attrs, dict) else {}
    stamina_cur = _int(base_attrs.get("200", base_attrs.get(200, 0)))

    cur_uuid = obj.get("currentSavedSpaceUuid")
    cur_rec = (obj.get("spaces") or {}).get(cur_uuid) if isinstance(obj.get("spaces"), dict) else None
    cur_space = _int((cur_rec or {}).get("spaceId"))
    cur_name = space_names.get(str(cur_space)) or "未识别地点"
    cur_name_raw = bool(cur_space and space_names.get(str(cur_space)))
    unit_idx = _int(gt.get("unit"), 1) - 1
    unit_cfg = unit_names[unit_idx] if 0 <= unit_idx < len(unit_names) else ""
    unit_text = unit_cfg or str(unit_idx + 1)
    date_text = "%d年%d月%d日 %s时" % (
        _int(gt.get("year")), _int(gt.get("month")), _int(gt.get("day")), unit_text) if gt else ""
    date_parts = {
        "year": _int(gt.get("year")), "month": _int(gt.get("month")),
        "day": _int(gt.get("day")), "unit": unit_text,
        "unit_raw": bool(unit_cfg), "unit_has_hour": str(unit_text).endswith("时"),
    } if gt else {}

    if not has_save:
        warnings.insert(0, "暂未读取到有效存档，以下仅按配置列出点位，不代表当前已收/冷却状态")

    realm_names = meta_obj.get("realm_names") or {}
    cur_realm_id = current_realm_id(obj, meta_obj.get("layer_realms"))
    cur_realm_name = realm_names.get(str(cur_realm_id)) or ""
    space_states = _merge_space_states(obj) if has_save else {}
    bag_cache = {}
    group_ids = {str(sm.get("group_id")) for sm in spaces_meta.values() if sm.get("group_id")}
    cur_group_key = ""
    if cur_space:
        if str(cur_space) in spaces_meta:
            cur_group_key = str(spaces_meta[str(cur_space)].get("group_id") or "")
        if not cur_group_key:
            # 站在类型 3 等内部场景时沿 fatherSpace 归到最近子房间的父地图分组。
            cur_group_key = str((meta_obj.get("space_groups") or {}).get(str(cur_space)) or "")
        if not cur_group_key and str(cur_space) in group_ids:
            # 玩家站在大地图（非子房间，如下级房间的父级地图）时，当前地区就是该地图。
            cur_group_key = str(cur_space)

    # 1) 房间探索摆件：一次性，点完图标消失（BaseSpaceHandler.ShouldShowArea）。
    exp_groups = {}
    for key in sorted(meta_obj.get("explorations") or {}):
        info = (meta_obj.get("explorations") or {})[key]
        sid = _int(info.get("space"))
        sm = spaces_meta.get(str(sid)) or {}
        room = exp_groups.setdefault(sid, {
            "key": str(sid), "name": sm.get("name") or "未识别地点",
            "name_raw": bool(sm.get("name")),
            "region": sm.get("region") or "",
            "group": sm.get("group") or sm.get("region") or sm.get("name") or "",
            "group_raw": bool(sm.get("group") or sm.get("region") or sm.get("name")),
            "group_key": sm.get("group_id") or sm.get("region") or "",
            "path_text": sm.get("path_text") or sm.get("name") or "",
            "total": 0, "remaining": 0, "done": 0, "current": sid == cur_space and has_save,
            "points": [],
            **_realm_fields(sm, cur_realm_id, realm_names),
        })
        eid = _int(str(key).split(":")[-1])
        done = bool((space_states.get(sid) or {}).get("explorations", {}).get(eid))
        _fixed, _randoms, reward_text, rnames = _cached_bag(info.get("bonus"), layer_id, meta_obj, bag_cache)
        name = info.get("name") or "探索点"
        room["points"].append({
            "name": name, "name_raw": bool(info.get("name")), "reward": reward_text, "done": done,
            "cond": bool(info.get("cond")), "search": name + " " + reward_text + " " + " ".join(rnames),
        })
        room["total"] += 1
        if done:
            room["done"] += 1
        else:
            room["remaining"] += 1

    explore_rooms = list(exp_groups.values())
    for room in explore_rooms:
        room["points"].sort(key=lambda p: (p["done"], p["name"]))
        room["search_all"] = " ".join([room["name"], room["region"], room["path_text"]]
                                       + [p["search"] for p in room["points"]])
    explore_rooms.sort(key=lambda r: (not r["current"], r["remaining"] == 0, -r["remaining"], r["path_text"]))

    # 2) 灵材采集点：TryRefreshHarvestState 后无有效冷却键或 nextRecoverUnits <= now 确定可采。
    #    HasFreeHarvest = HasAdditionalHarvest（在 additional_harvests 且 harvest_units 值 >=0 且 > now）
    #    且 SocialAmount(70) > 0；生效时该槽当前可免精力再采一次（IsHarvestAvailable / TryConsumeFreeHarvest）。
    free_talent_active, free_talent_npcs = (
        _free_gather_talent_active(obj, meta_obj) if has_save else (False, 0))
    harvest_rooms = []
    all_stamina, all_refresh = set(), set()
    har_meta = meta_obj.get("harvest_rooms") or {}
    for sid_key in sorted(har_meta.keys(), key=lambda k: _int(k)):
        info = har_meta[sid_key]
        sid = _int(info.get("space"))
        sm = spaces_meta.get(str(sid)) or {}
        st = space_states.get(sid) or {"harvest_units": {}, "additional": set()}
        hu = st.get("harvest_units") or {}
        extra = st.get("additional") or set()
        slots_out, cooling_times = [], []
        bag_fixed, bag_randoms = {}, []
        total = avail = free_cnt = free_included = 0
        ready_stamina, room_stamina = [], set()
        for slot in sorted(info.get("slots") or [], key=lambda s: _int(s.get("sub"))):
            total += 1
            sub_id = _int(slot.get("sub"))
            stamina = max(0, _int(slot.get("stamina")))
            all_stamina.add(stamina)
            room_stamina.add(stamina)
            all_refresh.add(_int(slot.get("refresh")))
            fixed, randoms, reward_text, _ = _cached_bag(slot.get("items"), layer_id, meta_obj, bag_cache)
            recover = hu.get(sub_id)
            recover_val = _int(recover, -1)
            # SpaceInteractStateData.TryGetHarvestRecoverUnits 仅当键存在且值 >= 0 才算冷却记录
            no_cd = recover is None or recover_val < 0
            cooling = (not no_cd) and time_ok and recover_val > now_units
            cd_unknown = (not no_cd) and (not time_ok)
            free_win = bool(cooling and sub_id in extra)
            if free_win:
                free_cnt += 1
            free_ready = bool(free_win and free_talent_active and time_ok)
            ready = no_cd or (time_ok and not cooling)
            if ready:
                avail += 1
                ready_stamina.append(stamina)
                _merge_bag(bag_fixed, bag_randoms, fixed, randoms)
                slots_out.append({"text": reward_text or "可采集", "tip": reward_text or "可采集", "ready": True})
            elif free_ready:
                cooling_times.append(recover_val)
                avail += 1
                free_included += 1
                _merge_bag(bag_fixed, bag_randoms, fixed, randoms)
                slots_out.append({
                    "text": "%s · 免费窗口可再采" % (reward_text or "可采集"),
                    "tip": "免费窗口内可额外采集 1 次（不耗精力，已计入可收）",
                    "ready": True, "free": True,
                })
            elif cd_unknown:
                cooling_times.append(recover_val)
                rec_date = _from_total_units(recover_val, month_days, unit_names)
                slots_out.append({
                    "text": "%s · 冷却待核" % (reward_text or "材料待识别"),
                    "tip": "%s 恢复（当前时刻缺失，剩余时长待识别）" % rec_date,
                    "ready": False,
                })
            else:
                cooling_times.append(recover_val)
                rem = max(0, recover_val - now_units)
                slots_out.append({
                    "text": "%s · 剩%s" % (reward_text or "冷却中", _remain_text(rem)),
                    "tip": "%s 恢复" % _from_total_units(recover_val, month_days, unit_names),
                    "ready": False,
                })
            # 当前可收收益仍只累计可用槽，搜索与反查保留所有槽的掉落。
            materials = [dict(id=iid, name=item_names.get(str(iid)) or "未识别物品",
                              random=iid not in fixed)
                         for iid in dict.fromkeys([*fixed, *(i for i, _, _ in randoms)])]
            slots_out[-1].update(materials=materials, remaining=rem if cooling and not free_ready else None,
                                 unknown=cd_unknown)
        gain_text, gain_names = _format_bag(bag_fixed, bag_randoms, item_names)
        cd_times = cooling_times or ([hu.get(s.get("sub")) for s in (info.get("slots") or [])] if not time_ok else [])
        cd_times = sorted({_int(v) for v in cd_times if v is not None and _int(v) >= 0})
        if cooling_times and time_ok:
            next_rem = max(0, min(cooling_times) - now_units)
            full_rem = max(0, max(cooling_times) - now_units)
            next_text = "最早 %s后" % _remain_text(min(cooling_times) - now_units)
            full_text = "全部恢复 %s" % _remain_text(max(cooling_times) - now_units)
        else:
            next_rem = full_rem = None
            next_text = ""
            full_text = ""
        if cd_times:
            cd_tip = "最早恢复：%s\n全部恢复：%s" % (
                _from_total_units(min(cd_times), month_days, unit_names),
                _from_total_units(max(cd_times), month_days, unit_names))
        else:
            cd_tip = ""
        st_used = ready_stamina or sorted(room_stamina)
        stamina_min = min(st_used) if st_used else 0
        stamina_text = "精力 %d/槽" % stamina_min if st_used else ""
        harvest_rooms.append({
            "key": str(sid), "name": sm.get("name") or "未识别地点",
            "name_raw": bool(sm.get("name")),
            "region": sm.get("region") or "",
            "group": sm.get("group") or sm.get("region") or sm.get("name") or "",
            "group_raw": bool(sm.get("group") or sm.get("region") or sm.get("name")),
            "group_key": sm.get("group_id") or sm.get("region") or "",
            "path_text": sm.get("path_text") or sm.get("name") or "",
            "total": total, "avail": avail, "free_cnt": free_cnt, "free_included": free_included,
            "stamina_text": stamina_text, "stamina_min": stamina_min,
            "current": sid == cur_space and has_save,
            "gain_text": gain_text, "next_text": next_text, "full_text": full_text, "cd_tip": cd_tip,
            "next_rem": next_rem, "full_rem": full_rem,
            "slots": slots_out,
            "search_all": " ".join([sm.get("name") or "", sm.get("region") or "", sm.get("path_text") or "",
                                     gain_text] + gain_names + [
                                         m["name"] for slot in slots_out for m in slot["materials"]]),
            **_realm_fields(sm, cur_realm_id, realm_names),
        })
    harvest_rooms.sort(key=lambda r: (not r["current"], r["avail"] == 0, -r["avail"], r["path_text"]))

    refresh_days = sorted({round(v / float(UNITS_PER_DAY), 2) for v in all_refresh if v > 0})
    cd_text = " / ".join(("%g" % d) for d in refresh_days) or "按配置"
    cost_text = " / ".join(str(v) for v in sorted(all_stamina)) or "0"

    totals = {
        "exp_remaining": sum(r["remaining"] for r in explore_rooms),
        "exp_done": sum(r["done"] for r in explore_rooms),
        "exp_rooms_left": sum(1 for r in explore_rooms if r["remaining"] > 0),
        "exp_rooms_total": len(explore_rooms),
        "harvest_avail": sum(r["avail"] for r in harvest_rooms),
        "harvest_total_slots": sum(r["total"] for r in harvest_rooms),
        "harvest_rooms_ready": sum(1 for r in harvest_rooms if r["avail"] > 0),
        "harvest_rooms_total": len(harvest_rooms),
        "harvest_free_included": sum(r["free_included"] for r in harvest_rooms),
    }
    return {
        "has_save": has_save, "time_ok": time_ok, "date_text": date_text, "current_text": cur_name,
        "current_raw": cur_name_raw, "date_parts": date_parts,
        "free_harvest_talent": free_talent_active, "free_harvest_talent_npcs": free_talent_npcs,
        "cur_group_key": cur_group_key,
        "cur_realm_id": cur_realm_id, "cur_realm_name": cur_realm_name,
        "realm_locked_rooms": sum(1 for r in explore_rooms + harvest_rooms if r["realm_locked"]),
        "stamina_cur": stamina_cur, "explore_rooms": explore_rooms,
        "harvest_rooms": harvest_rooms, "totals": totals,
        "cooldown_days": cd_text, "stamina_cost": cost_text,
        "warnings": warnings[:4],
    }


def summary(module):
    rows = (module or {}).get("rows") or {}
    t = rows.get("totals") or {}
    if not rows.get("has_save", True):
        return "场景收集：未读取到有效存档（仅按配置列出点位）"
    return "场景收集：房间探索剩 %d 处 · 采集点当前可收 %d 槽（%d 处场景）" % (
        _int(t.get("exp_remaining")), _int(t.get("harvest_avail")),
        _int(t.get("harvest_rooms_ready")))
