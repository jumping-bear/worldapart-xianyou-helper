# -*- coding: utf-8 -*-
"""灵宠存档扫描：把快照配置与玩家当前世界存档合成可行动状态。

scan(obj, meta, state) 的 obj 是完整 gameworld 字典（含 playerModel / npcs / spaces / currentGameTime）。
返回值放进 DATA.modules.pet.rows；内置配置经 meta 键原样带给前端，状态在前端只负责渲染。
"""
import re

from meta_update import _int
from app.game_data.inventory import bag_slots, item_id

SNAPSHOT_SCHEMA = 4

# BattlePetPerks.ApplyValue 的累加/取最大规则（kind 6 BeastMightTier 取 Math.Max，其余累加）
_PERK_MAX_KINDS = ("beast_might",)
_PERK_VALUE_KINDS = (
    "contract_reduction", "evolved_health", "cult_cost_reduction", "breakthrough_waiver",
    "active_damage", "passive_effect", "beast_might", "bag_slots", "deploy_slots",
)

# ElementSystem.IsCounter 已核实的五行克制兜底（优先用快照 counters）
_NUM_RE = re.compile(r"\[(\d+(?:\.\d+)?)(%?)\]")


def _as_int(value, default=0):
    try:
        if isinstance(value, bool):
            return int(value)
        return int(value)
    except (TypeError, ValueError):
        return default


def _bag_counts(bag):
    """兼容 bag['items'] 为 [k, v] 列表、dict 列表或字典形态，返回 {item_id: count}。"""
    out = {}
    entries = bag.get("items") if isinstance(bag, dict) else bag
    for key, val in bag_slots(entries):
        if isinstance(val, dict):
            # BagModel.HasConsumableItem 跳过 IsEquipped 为 true 的物品格
            if val.get("is_equipped"):
                continue
            iid = item_id(val, key)
            cnt = val.get("count", val.get("num"))
            cnt = _as_int(cnt, 1) if cnt is not None else 1
        else:
            iid = key if key is not None else val
            cnt = _as_int(val, 0)
        iid = _as_int(iid, 0)
        if iid > 0 and cnt:
            out[iid] = out.get(iid, 0) + cnt
    return out


def _fmt_number(value):
    """与 .NET Double.ToString("0.##", InvariantCulture) 对齐：最多两位小数、去尾零。"""
    text = ("%.2f" % float(value)).rstrip("0").rstrip(".")
    return text if text not in ("", "-0") else "0"


def skill_description(skill, rank_factor, grade_factor, passive_bonus_pct=0):
    """复刻 PetBase.SkillDescription：
    - xmlLink 以 Passives/PetRealm_ 开头：倍率 = (1 + passiveBonusPercent/100) * TraitFactor
    - 其余：倍率 = RealmSkillFactor(rank)
    - 替换描述里的 [数字%?] 模板，保留原格式后缀（% 或空）。
    """
    if not isinstance(skill, dict) or not skill:
        return ""
    desc = str(skill.get("des") or "")
    if "[" not in desc:
        return desc
    if skill.get("realm"):
        factor = float(grade_factor) * (1.0 + float(passive_bonus_pct or 0) / 100.0)
    else:
        factor = float(rank_factor)

    def _repl(match):
        return _fmt_number(float(match.group(1)) * factor) + (match.group(2) or "")

    return _NUM_RE.sub(_repl, desc)


def _skill_view(meta, skill_id, rank_factor, grade_factor, passive_bonus_pct=0):
    sid = _as_int(skill_id)
    skill = (meta.get("skills") or {}).get(str(sid)) if sid else None
    if not isinstance(skill, dict):
        return {"name": "未识别技能", "desc": ""}
    return {
        "name": skill.get("name") or "未识别技能",
        "desc": skill_description(skill, rank_factor, grade_factor, passive_bonus_pct),
    }


def _pending_rank(pet_cfg, rank, passives):
    """复刻 BattlePetState.get_PendingRank：1..min(Rank,3) 第一个未选 A/B 的槽位号，无则 0。"""
    stages = pet_cfg.get("stages") or {}
    for r in range(1, 4):
        if r > rank:
            break
        stage = stages.get(str(r))
        if not stage:
            continue
        pa, pb = _as_int(stage.get("pa")), _as_int(stage.get("pb"))
        if pa <= 0 or pb <= 0:
            continue
        chosen = passives[r - 1] if 0 <= r - 1 < len(passives) else 0
        if chosen != pa and chosen != pb:
            return r
    return 0


def _cultivation_costs(stage, reduction_pct):
    """复刻 PetStage.GetCultivationCosts(reductionPercent, waiveBreakthrough=False)。

    凝华露（material）按减免百分比向上取整且至少 1；突破材料（breakthroughMaterial）不减；
    两者相同时合并数量。配置数量非正或 passiveA==passiveB 时返回 None（游戏视为不可培养）。
    """
    material = _as_int(stage.get("material"))
    mat_count = _as_int(stage.get("material_count"))
    break_item = _as_int(stage.get("break_item"))
    break_count = _as_int(stage.get("break_count"))
    pa, pb = _as_int(stage.get("pa")), _as_int(stage.get("pb"))
    if material <= 0 or mat_count <= 0 or break_item <= 0 or break_count <= 0:
        return None
    if pa <= 0 or pb <= 0 or pa == pb:
        return None
    pct = max(0, min(100, _as_int(reduction_pct)))
    reduced_mat = max(1, (mat_count * (100 - pct) + 99) // 100)
    if material == break_item:
        return [{"item": material, "need": break_count + reduced_mat,
                 "base_need": break_count + mat_count}]
    return [
        {"item": material, "need": reduced_mat, "base_need": mat_count},
        {"item": break_item, "need": break_count, "base_need": break_count},
    ]


def _passive_slots(meta, pet_cfg, owned, rank, passives, pending_rank, grade_factor, passive_bonus_pct):
    stages = pet_cfg.get("stages") or {}
    max_stage = _as_int(meta.get("max_stage_rank"), 3)
    texts = meta.get("texts") or {}
    # PetProfileExtrasViewModel 传 pet.Rank 给 PetProfileSkill（非槽位 rank），用于非 PetRealm_ 被动的 RealmSkillFactor
    pet_rank_factor = float(((meta.get("ranks") or {}).get(str(rank)) or {}).get("factor", 1.0))
    out = []
    for r in sorted(_as_int(k) for k in stages if _as_int(k) >= 1):
        if r > max(max_stage, 3):
            continue
        stage = stages.get(str(r)) or {}
        pa, pb = _as_int(stage.get("pa")), _as_int(stage.get("pb"))
        if pa <= 0 and pb <= 0:
            continue
        r_info = (meta.get("ranks") or {}).get(str(r)) or {}
        rank_name = r_info.get("name") or "未识别等阶"
        rank_factor = pet_rank_factor
        unlocked = bool(owned and r <= rank and r <= len(passives))
        chosen = passives[r - 1] if (unlocked and 0 <= r - 1 < len(passives)) else 0
        if chosen <= 0 and r <= _as_int(pet_cfg.get("initial_rank")):
            chosen = pa
        is_pending = bool(owned and pending_rank == r)
        can_reselect = bool(owned and unlocked and pending_rank == 0 and not is_pending)
        can_choose = is_pending or can_reselect

        options = []
        for opt_id in (pa, pb):
            if opt_id <= 0:
                continue
            conflict = False
            if can_choose and opt_id in passives:
                first_idx = passives.index(opt_id)
                if first_idx != r - 1:
                    conflict = True
            options.append({
                "id": opt_id,
                "name": _skill_view(meta, opt_id, rank_factor, grade_factor, passive_bonus_pct)["name"],
                "desc": skill_description((meta.get("skills") or {}).get(str(opt_id)),
                                          rank_factor, grade_factor, passive_bonus_pct),
                "selected": bool(unlocked and chosen == opt_id),
                "conflict": conflict,
            })
        open_fmt = texts.get("lock_open_fmt") or "{0}开放"
        open_label = ""
        if not unlocked:
            open_label = open_fmt.replace("{0}", rank_name)
        out.append({
            "rank": r,
            "rank_name": rank_name,
            "unlocked": unlocked,
            "pending": is_pending,
            "can_reselect": can_reselect,
            "can_choose": can_choose,
            "open_label": open_label,
            "options": options,
        })
    return out


def _active_skill_id(pet_cfg, rank):
    initial_rank = _as_int(pet_cfg.get("initial_rank"))
    if rank == initial_rank:
        return _as_int(pet_cfg.get("initial_active"))
    stage = (pet_cfg.get("stages") or {}).get(str(rank)) or {}
    return _as_int(stage.get("active")) or _as_int(pet_cfg.get("initial_active"))


def _item_name(meta, iid):
    info = (meta.get("items") or {}).get(str(iid)) or {}
    return info.get("name") or "未识别物品"


def _memories(meta, save_mem, npc_id, pet_name):
    """读取 playerModel.memoria.bond_logs[npcId].fact_journal.facts 中的灵宠往事。"""
    bond_types = meta.get("bond_types") or {}
    if not isinstance(save_mem, dict):
        return [], 0, []
    all_logs = save_mem.get("bond_logs") or {}
    entry = None
    if isinstance(all_logs, dict):
        entry = all_logs.get(str(npc_id), all_logs.get(npc_id))
    if not isinstance(entry, dict):
        return [], 0, []
    fj = entry.get("fact_journal")
    facts = (fj.get("facts") if isinstance(fj, dict) else None) or []
    if isinstance(facts, dict):
        facts = list(facts.values())
    matched = []
    for f in facts:
        if not isinstance(f, dict):
            continue
        bt = bond_types.get(str(f.get("type")))
        if not bt:
            continue
        matched.append((f, bt))
    matched.sort(key=lambda pair: _as_int(pair[0].get("sequence"), 0))
    counts = {}
    items = []
    for f, bt in matched:
        label = bt.get("name") or ""
        if label:
            counts[label] = counts.get(label, 0) + 1
        tpl = bt.get("text") or label
        text = tpl.replace("{ta}", pet_name or "灵宠").replace("{npc}", pet_name or "灵宠")
        # 喂食等含 {0} 的模板若参数不是可确认物品，显示事件名，绝不输出数字编号
        if "{0}" in text:
            args = f.get("args") or []
            arg0 = _as_int(args[0], 0) if isinstance(args, list) and args else 0
            item_cfg = (meta.get("items") or {}).get(str(arg0)) if arg0 else None
            if item_cfg and item_cfg.get("name"):
                text = text.replace("{0}", item_cfg["name"])
            else:
                text = label or "灵宠往事"
        if text:
            items.append({"label": label, "text": text})
    stat_bits = ["%s×%d" % (k, v) for k, v in sorted(counts.items(), key=lambda kv: -kv[1])]
    return items[-8:][::-1], len(matched), stat_bits


def _abs_month(game_time):
    if not isinstance(game_time, dict):
        return None
    year, month = _as_int(game_time.get("year")), _as_int(game_time.get("month"))
    if year <= 0 or month <= 0:
        return None
    return (year - 1) * 12 + (month - 1)


def _quest_state_label(qid, quests_map):
    rec = None
    if isinstance(quests_map, dict):
        rec = quests_map.get(qid)
        if rec is None:
            rec = quests_map.get(str(qid))
    if not isinstance(rec, dict):
        return "未接取", False
    st = _as_int(rec.get("state"), 0)
    # 存档语义：1 进行中 / 2 已完成待提交 / 6 待提交，3 已提交，5 已放弃
    if st == 3:
        return "已完成", False
    if st == 5:
        return "已放弃", False
    if st in (1, 2, 6):
        return "进行中", True
    return "未接取", False


def _calc_demand_cost_raw(base, mult, step):
    """复刻 NpcInteractAffinityCostRuleUtil.Calculate(baseDeduction, efficiencyMultiplier, roundingStep)。"""
    if base <= 0 or mult <= 0 or step <= 0:
        return 0
    denom = step * 100
    return ((base * mult - 1 + denom) // denom) * step


def _calc_demand_cost(meta, c_item, layer_id, learned):
    """单件索要好感：基础 intimacy_deduction × 当前大境界效率系数，再叠天赋「索要好感消耗降低」（上限50%）。

    返回 (单件折后好感, 折前好感, 玩家大境界折算百分比 mult, 天赋折扣%)。
    """
    demand_meta = meta.get("demand") or {}
    item_meta = (meta.get("items") or {}).get(str(c_item)) or {}
    base = _as_int(item_meta.get("demand_deduct_base"))
    layers = meta.get("layers") or {}
    layer_info = layers.get(str(layer_id)) or {}
    realm_id = _as_int(layer_info.get("realm_id"))
    rule = (demand_meta.get("rules") or {}).get(str(realm_id)) or {}
    mult, step = _as_int(rule.get("mult")), _as_int(rule.get("step"))
    raw = _calc_demand_cost_raw(base, mult, step)
    disc_map = demand_meta.get("discount_talents") or {}
    disc_pct = sum(_as_int(v) for nid, v in disc_map.items() if _as_int(nid) in learned)
    disc_pct = max(0, min(50, disc_pct))
    cost = raw
    if raw > 0 and disc_pct > 0:
        # NpcItemDemandTool.ApplyDemandIntimacyCostDiscount：×(100-pct)/100 后取整（银行家舍入）
        cost = int(round(raw * (100.0 - disc_pct) / 100.0))
    return cost, raw, mult, disc_pct


def _cycle_key_for_action(meta, cycle_type, cycle_value, abs_month):
    """复刻 NpcInteractionCycleUtil.GetCycleKey 的月度/年度规则；天级别因 TotalDays 口径保守返回 None 不筛。"""
    if cycle_value <= 0 or cycle_type <= 0:
        return None
    if cycle_type == 2 and abs_month is not None:
        # 月周期：GetCycleKey 里 rcx=2 分支用绝对月（存档实测 cycle_key=1055 即当前绝对月）整除周期值
        return abs_month // cycle_value
    return None


def _build_acquisition(meta, c_item, pre, player_ctx, quests_sv):
    """组装某个结契信物的可行动获取方式（购买/索要/偷窃/任务奖励）。"""
    item_meta = (meta.get("items") or {}).get(str(c_item)) or {}
    demand_meta = meta.get("demand") or {}
    constants = meta.get("constants") or {}
    action_cfg = demand_meta.get("action") or {}
    use_limit = _as_int(action_cfg.get("use_limit"))
    is_common = bool(c_item == _as_int(constants.get("common_contract_item")))
    spirit_item = _as_int(constants.get("spirit_stone_item"))
    stone_name = _item_name(meta, spirit_item) if spirit_item else "灵石"
    initial_max = _as_int(constants.get("initial_max_intimacy"))

    layer_info = (meta.get("layers") or {}).get(str(player_ctx.get("layer_id"))) or {}
    player_layer_label = layer_info.get("label") or "未识别境界"
    player_layer_id = _as_int(player_ctx.get("layer_id"))

    cost, raw_cost, mult, disc_pct = _calc_demand_cost(
        meta, c_item, player_layer_id, player_ctx.get("learned") or set())

    buy_list, demand_list, steal_list = [], [], []
    if not is_common and player_ctx.get("include_npc_channels", True):
        for b in (pre or {}).get("buy", []):
            row = dict(b)
            row["mode_label"] = "货架购买" if "buy" in (row.get("modes") or []) else "交易/易物"
            row["price"] = _as_int(item_meta.get("price"))
            buy_list.append(row)

        req_layer = _as_int(item_meta.get("req_layer"))
        req_info = (meta.get("layers") or {}).get(str(req_layer)) or {}
        req_layer_label = req_info.get("label") or ""
        can_demand_item = bool(item_meta.get("can_demand_item"))
        for d in (pre or {}).get("demand", []):
            if not can_demand_item or cost <= 0:
                continue
            # NpcItemDemandTool.CheckItemDemand：required_cultivation 必须 > 0 且 playerLayerId >= required_cultivation
            layer_ok = bool(req_layer > 0 and player_layer_id >= req_layer)
            intimacy = _as_int(d.get("intimacy"), 0)
            max_int = _as_int(d.get("max_intimacy"), 0)
            if max_int <= 0:
                max_int = initial_max
            cap_ok = cost <= max_int if max_int > 0 else True
            rem = d.get("rem_uses")
            uses_ok = (rem is None) or (rem > 0)
            intimacy_ok = intimacy >= cost
            can_now = bool(layer_ok and cap_ok and uses_ok and intimacy_ok)
            gap = max(0, cost - intimacy)
            if not layer_ok:
                code = "layer"
            elif not cap_ok:
                code = "cap"
            elif not uses_ok:
                code = "no_uses"
            elif not intimacy_ok:
                code = "affinity"
            else:
                code = "ready"
            demand_list.append({
                "name": d.get("name"), "where": d.get("where"), "count": d.get("count"),
                "intimacy": intimacy, "max_intimacy": max_int, "cost": cost,
                "req_layer_label": req_layer_label, "can_now": can_now,
                "status_code": code, "gap": gap,
                "after": max(0, intimacy - cost), "rem_uses": rem, "use_limit": use_limit,
            })
        # 优先排现在就能索要的，其次按好感差额从小到大
        demand_list.sort(key=lambda x: (0 if x["can_now"] else 1, x["gap"], x["name"] or ""))

        if _as_int(item_meta.get("steal_id")) > 0:
            for s in (pre or {}).get("steal", []):
                steal_list.append(dict(s))

    quest_list = []
    is_currency = bool(spirit_item and c_item == spirit_item)
    if not is_currency:
        for q in (meta.get("token_sources") or {}).get(str(c_item), []):
            st_label, _act = _quest_state_label(_as_int(q.get("id")), quests_sv)
            quest_list.append({"name": q.get("name") or "未识别任务", "obj": q.get("obj") or "", "state": st_label})

    # 列表截断保留总数：材料类信物（如建木残根）全图几十人持有，避免铺满页面与 JSON 膨胀
    buy_total, demand_total, steal_total = len(buy_list), len(demand_list), len(steal_list)
    if demand_total > 9:
        ready = [d for d in demand_list if d["can_now"]][:5]
        chosen = set(id(d) for d in ready)
        near = [d for d in demand_list if id(d) not in chosen][:4]
        demand_list = ready + near
    buy_list, steal_list = buy_list[:6], steal_list[:6]

    return {
        "is_common": is_common, "is_currency": is_currency,
        "price": _as_int(item_meta.get("price")),
        "stone_name": stone_name,
        "player_layer_label": player_layer_label,
        "mult": mult, "raw_cost": raw_cost, "unit_cost": cost, "discount_pct": disc_pct,
        "req_layer_label": (meta.get("layers") or {}).get(str(_as_int(item_meta.get("req_layer"))), {}).get("label", ""),
        "use_limit": use_limit, "cycle_type": _as_int(action_cfg.get("cycle_type")),
        "cycle_value": _as_int(action_cfg.get("cycle_value")),
        "tournament_range": demand_meta.get("tournament_range"),
        "buy": buy_list, "buy_total": buy_total,
        "demand": demand_list, "demand_total": demand_total,
        "steal": steal_list, "steal_total": steal_total,
        "quests": quest_list,
    }


def builtin_ok(data):
    return (isinstance(data, dict)
            and isinstance(data.get("pets"), list)
            and isinstance(data.get("skills"), dict)
            and isinstance(data.get("talent_path"), dict)
            and isinstance(data.get("demand"), dict))


def empty():
    return {
        "schema": SNAPSHOT_SCHEMA,
        "ranks": {}, "max_stage_rank": 0, "evolved_rank": 3, "nascent_unlocked": False,
        "species_names": {}, "quality_names": {}, "elements": {}, "counters": {},
        "counter_texts": [], "grade_factors": {}, "grade_labels": {},
        "pets": [], "skills": {}, "items": {}, "npc_names": {}, "spaces": {},
        "constants": {"deploy_limit": 3, "touch_gain": 0, "touch_months": 0,
                      "common_contract_item": 0, "dispatch_out_cap": 0,
                      "dispatch_crew_min": 0, "dispatch_crew_max": 0,
                      "spirit_stone_item": 0, "initial_max_intimacy": 0},
        "demand": {"rules": {}, "discount_talents": {}, "action": {}, "tournament_range": None},
        "layers": {}, "npc_can_steal": {}, "token_sources": {}, "msg_tips": {},
        "texts": {}, "unlock_quest": {}, "talent_path": {"id": 0, "name": "", "desc": "", "nodes": []},
        "dispatch": {"kind": 4, "rows": []}, "bond_types": {}, "warnings": [],
    }


def summary(module):
    rows = module.get("rows") if isinstance(module, dict) else None
    if not isinstance(rows, dict):
        return ""
    ov = rows.get("overview") or {}
    return "已结契 %d/%d · 随行 %d/%d" % (
        _as_int(ov.get("owned_count")), _as_int(ov.get("pet_total")),
        _as_int(ov.get("deployed_count")), _as_int(ov.get("slots_total")))


def _collect_talent_perks(meta, talent_state):
    # 御兽已学天赋节点 → PetPerks
    learned_raw = talent_state.get("talent_path_learned_nodes") or []
    learned = set(_as_int(x) for x in learned_raw if _as_int(x) > 0)
    perks = {k: 0 for k in _PERK_VALUE_KINDS}
    perks["dispatch_unlock"] = False
    perks["dispatch_evo_bonus"] = False
    talent_path_meta = meta.get("talent_path") or {}
    talent_nodes_meta = []
    for node in talent_path_meta.get("nodes") or []:
        if not isinstance(node, dict):
            continue
        nid = _as_int(node.get("id"))
        is_learned = nid in learned
        pre_met = all(p in learned for p in (node.get("pre") or []))
        entry = dict(node)
        entry["learned"] = is_learned
        entry["pre_met"] = pre_met
        talent_nodes_meta.append(entry)
        if not is_learned:
            continue
        for eff in (node.get("effects") or []):
            kind = eff.get("kind")
            val = _as_int(eff.get("value"))
            if kind in _PERK_VALUE_KINDS:
                if kind in _PERK_MAX_KINDS:
                    perks[kind] = max(perks[kind], val)
                else:
                    perks[kind] += val
            elif kind == "dispatch_unlock":
                perks["dispatch_unlock"] = True
            elif kind == "dispatch_evo_bonus":
                perks["dispatch_evo_bonus"] = True

    return learned, perks, talent_nodes_meta


def _collect_contract_acquisition(meta, npc_by_cfg, space_label_of, ctx):
    common_contract_item = ctx["common_contract_item"]
    spirit_stone_id = ctx["spirit_stone_id"]
    initial_max_int = ctx["initial_max_int"]
    demand_action_id = ctx["demand_action_id"]
    demand_use_limit = ctx["demand_use_limit"]
    cycle_key_now = ctx["cycle_key_now"]
    msg_tips = ctx["msg_tips"]
    npc_can_steal = ctx["npc_can_steal"]
    pet_ids = set(_as_int(p.get("id")) for p in (meta.get("pets") or []) if _as_int(p.get("id")) > 0)
    contract_items_needed = set()
    for p in (meta.get("pets") or []):
        cid = _as_int(p.get("contract_item"))
        ci_meta = (meta.get("items") or {}).get(str(cid)) or {}
        if cid and cid != common_contract_item and not ci_meta.get("hide_in_bag"):
            contract_items_needed.add(cid)

    acq_pre_by_item = {}
    if contract_items_needed:
        buy_acc = {cid: {} for cid in contract_items_needed}
        dem_acc = {cid: {} for cid in contract_items_needed}
        steal_acc = {cid: {} for cid in contract_items_needed}
        for cfg_id, rec in npc_by_cfg.items():
            if _as_int(rec.get("worldStatus")) == 2 or cfg_id in pet_ids:
                continue
            bag = rec.get("bag") if isinstance(rec.get("bag"), dict) else {}
            entries = bag.get("items")
            where = space_label_of(rec)
            npc_name = (meta.get("npc_names") or {}).get(str(cfg_id)) or "未识别角色"
            npc_totals = {}
            can_steal_npc = bool(npc_can_steal.get(str(cfg_id)))

            # 本周期索要剩余次数
            rem_uses = None
            if demand_action_id and demand_use_limit > 0 and cycle_key_now is not None:
                aur = (rec.get("npc_interaction_runtime") or {}).get("action_usage_records") or {}
                ur = aur.get(str(demand_action_id), aur.get(demand_action_id)) if isinstance(aur, dict) else None
                used = 0
                if isinstance(ur, dict) and _as_int(ur.get("cycle_key"), -1) == cycle_key_now:
                    used = _as_int(ur.get("used_count"), 0)
                rem_uses = max(0, demand_use_limit - used)

            npc_int = _as_int(rec.get("intimacy"), 0)
            npc_max_int = _as_int(rec.get("max_intimacy"), 0)
            if npc_max_int <= 0:
                npc_max_int = initial_max_int

            for e_key, e_val in bag_slots(entries):
                val = e_val
                if not isinstance(val, dict):
                    continue
                iid = _as_int(item_id(val, e_key))
                if iid not in contract_items_needed:
                    continue
                cnt = _as_int(val.get("count"), 1)
                if cnt <= 0:
                    continue
                npc_totals[iid] = npc_totals.get(iid, 0) + cnt
                purpose = _as_int(val.get("purpose"), -1)
                # IsTradeVisibleItem: purpose <= 1 或 purpose == 2（排除灵石与 purpose 4）
                if (purpose <= 1 or purpose == 2) and iid != spirit_stone_id:
                    b = buy_acc[iid].setdefault(cfg_id, {"name": npc_name, "where": where, "count": 0, "modes": set(), "cond": set()})
                    b["count"] += cnt
                    b["modes"].add("buy" if purpose == 2 else "trade")
                    cond_fail_id = _as_int(val.get("deal_cond_fail_msg_id"), 0)
                    if cond_fail_id and msg_tips.get(str(cond_fail_id)):
                        b["cond"].add(msg_tips[str(cond_fail_id)])
                if purpose == 3:
                    d = dem_acc[iid].setdefault(cfg_id, {
                        "name": npc_name, "where": where, "count": 0,
                        "intimacy": npc_int, "max_intimacy": npc_max_int, "rem_uses": rem_uses,
                    })
                    d["count"] += cnt

            if can_steal_npc:
                for iid, tot in npc_totals.items():
                    it_cfg = (meta.get("items") or {}).get(str(iid)) or {}
                    if tot > 0 and _as_int(it_cfg.get("steal_id")) > 0:
                        steal_acc[iid][cfg_id] = {"name": npc_name, "where": where, "count": tot}

        for cid in contract_items_needed:
            buy_l = []
            for b in buy_acc[cid].values():
                buy_l.append({"name": b["name"], "where": b["where"], "count": b["count"],
                              "modes": sorted(b["modes"]), "cond_msgs": sorted(x for x in b["cond"] if x)})
            buy_l.sort(key=lambda x: x["name"] or "")
            acq_pre_by_item[cid] = {
                "buy": buy_l,
                "demand": list(dem_acc[cid].values()),
                "steal": sorted(steal_acc[cid].values(), key=lambda x: x["name"] or ""),
            }

    return acq_pre_by_item


def _build_pet_state(pet_cfg, ctx):
        meta = ctx["meta"]
        bag_counts = ctx["bag_counts"]
        perks = ctx["perks"]
        owned_map = ctx["owned_map"]
        max_open_rank = ctx["max_open_rank"]
        npc_by_cfg = ctx["npc_by_cfg"]
        battle_pets = ctx["battle_pets"]
        abs_month = ctx["abs_month"]
        feature_unlocked = ctx["feature_unlocked"]
        touch_months = ctx["touch_months"]
        touch_gain = ctx["touch_gain"]
        quests_sv = ctx["quests_sv"]
        bond_mem = ctx["bond_mem"]
        acq_pre_by_item = ctx["acq_pre_by_item"]
        player_ctx = ctx["player_ctx"]
        rank_names = ctx["rank_names"]
        max_stage_rank = ctx["max_stage_rank"]
        nascent_unlocked = ctx["nascent_unlocked"]
        evolved_rank = ctx["evolved_rank"]
        space_label_of = ctx["space_label_of"]
        common_contract_item = ctx["common_contract_item"]
        deployed_set = ctx["deployed_set"]
        nid = _as_int(pet_cfg.get("id"))
        if not nid:
            return None
        name = pet_cfg.get("name") or "未识别灵宠"
        initial_rank = _as_int(pet_cfg.get("initial_rank"))
        grade = _as_int(pet_cfg.get("grade"))
        grade_factor = float((meta.get("grade_factors") or {}).get(str(grade), 1.0))
        grade_label = (meta.get("grade_labels") or {}).get(str(grade), "")
        element = _as_int(pet_cfg.get("element"))
        raw_el_name = (meta.get("elements") or {}).get(str(element)) or ""
        if raw_el_name:
            element_name = raw_el_name
        elif element == 0:
            # tbelement id=0 名称为空，且 QuickBoutElements.Contains 对 element<=0 一律不克制（无属性）
            element_name = "无属性"
        else:
            element_name = "未识别属性"

        own_rec = owned_map.get(nid)
        owned = own_rec is not None
        if owned:
            rank = _as_int(own_rec.get("rank"), initial_rank)
            raw_passives = own_rec.get("passives") if isinstance(own_rec.get("passives"), list) else []
            passives = [_as_int(x) for x in raw_passives]
        else:
            rank = initial_rank
            passives = []

        rank_name = rank_names.get(str(rank), "")
        pending_rank = _pending_rank(pet_cfg, rank, passives) if owned else 0
        is_max_open = bool(owned and rank >= max_open_rank)
        npc_rec = npc_by_cfg.get(nid)
        world_status = _as_int(npc_rec.get("worldStatus"), 0) if npc_rec else None
        # WorldEntityStatus: Active=0, NotActivated=1（尚未登场）, Retired=2（退隐/寿终）；
        # NpcModel.get_IsWorldActive 要求 WorldStatus==0，PetEncounterService.Owns 还要求 IsWorldActive。
        gone = bool(npc_rec and world_status == 2)
        present = bool(npc_rec and world_status == 0)
        not_activated = bool(npc_rec and world_status == 1)
        cur_loc = space_label_of(npc_rec)
        init_locs = pet_cfg.get("init_spaces") or []
        location = cur_loc or (init_locs[0] if init_locs else "")
        intimacy = _as_int(npc_rec.get("intimacy"), None) if npc_rec and npc_rec.get("intimacy") is not None else None

        # 抚摸好感：Owns（是灵兽且在世界激活）+ IsBattlePetUnlocked + CanRewardTouch
        bonds = battle_pets.get("bonds") if isinstance(battle_pets.get("bonds"), dict) else {}
        b_rec = bonds.get(str(nid)) or bonds.get(nid)
        last_touch_month = _as_int(b_rec.get("touch_month"), None) if isinstance(b_rec, dict) and b_rec.get("touch_month") is not None else None
        if gone:
            can_touch, touch_label = False, "已不在当前世界"
        elif not_activated:
            can_touch, touch_label = False, "尚未登场"
        elif not present:
            can_touch, touch_label = False, "当前未在世界激活"
        elif not feature_unlocked:
            can_touch, touch_label = False, "功能未开启"
        elif touch_months <= 0 or touch_gain <= 0:
            can_touch, touch_label = False, ""
        elif last_touch_month is None:
            can_touch, touch_label = True, "本月可抚摸"
        elif abs_month is None:
            can_touch, touch_label = False, "冷却时间未知"
        elif (abs_month - last_touch_month) >= touch_months:
            can_touch, touch_label = True, "本月可抚摸"
        else:
            rem_m = max(1, touch_months - (abs_month - last_touch_month))
            can_touch, touch_label = False, ("冷却中（下个月可摸）" if touch_months <= 1 else "冷却中（还需 %d 个月）" % rem_m)

        # 结契状态（EvaluateContract + ContractItemCount）
        c_item = _as_int(pet_cfg.get("contract_item"))
        raw_cnt = _as_int(pet_cfg.get("contract_count"))
        c_need = raw_cnt
        if (raw_cnt >= 2 and perks["contract_reduction"] > 0
                and common_contract_item and c_item == common_contract_item):
            c_need = max(1, raw_cnt - perks["contract_reduction"])
        c_have = bag_counts.get(c_item, 0) if c_item else 0
        c_item_meta = (meta.get("items") or {}).get(str(c_item)) or {}
        c_item_name = c_item_meta.get("name") or "未识别物品"
        if owned:
            c_state = "owned"
        elif not feature_unlocked:
            c_state = "locked"
        elif c_item <= 0 or raw_cnt <= 0 or not c_item_meta.get("name"):
            c_state = "invalid"
        elif c_have >= c_need:
            c_state = "ready"
        else:
            c_state = "missing"

        contract_info = {
            "item": c_item, "item_name": c_item_name,
            "type_name": c_item_meta.get("type_name") or "",
            "need": c_need, "have": c_have,
            "raw_need": raw_cnt, "reduced": c_need < raw_cnt,
            "state": c_state, "enough": bool(c_item > 0 and c_have >= c_need and raw_cnt > 0),
            "routes": list(c_item_meta.get("routes") or []),
            "acq": _build_acquisition(meta, c_item, acq_pre_by_item.get(c_item), player_ctx, quests_sv),
        }

        # 被动槽与主动灵技
        slots = _passive_slots(meta, pet_cfg, owned, rank, passives, pending_rank,
                               grade_factor, perks["passive_effect"])
        cur_active_id = _active_skill_id(pet_cfg, rank) if owned else _as_int(pet_cfg.get("initial_active"))
        cur_rf = float(((meta.get("ranks") or {}).get(str(rank)) or {}).get("factor", 1.0))
        active_view = _skill_view(meta, cur_active_id, cur_rf, grade_factor, 0)
        next_active_view = None
        if owned and rank < max_open_rank:
            nxt_stage = (pet_cfg.get("stages") or {}).get(str(rank + 1)) or {}
            nxt_rf = float(((meta.get("ranks") or {}).get(str(rank + 1)) or {}).get("factor", 1.0))
            nxt_aid = _as_int(nxt_stage.get("active")) or _as_int(pet_cfg.get("initial_active"))
            next_active_view = _skill_view(meta, nxt_aid, nxt_rf, grade_factor, 0)

        # 突破成本（NextStage + TryCultivateCore）
        next_info = {"state": "none", "label": "", "to_rank_name": "", "costs": [], "waiver": perks["breakthrough_waiver"]}
        if owned:
            next_rank = rank + 1
            nxt_stage = (pet_cfg.get("stages") or {}).get(str(next_rank))
            next_info["to_rank_name"] = rank_names.get(str(next_rank)) or ""
            # NextStage 先拦截 PendingRank（未选被动），再判断满阶与化形锁
            if pending_rank > 0:
                next_info["state"] = "choose_first"
                next_info["label"] = "需先完成已突破阶段的被动领悟（选完后才能继续培养）"
            elif rank >= max_open_rank:
                next_info["state"] = "max"
                if rank > max_open_rank or rank >= max_stage_rank:
                    # 存档等阶已超过当前版本开放上限（如 GM/旧档）或已达最高配置阶时按自身等阶报满阶
                    next_info["label"] = (meta.get("texts") or {}).get("max_rank_text") or "已达最高等阶"
                    next_info["to_rank_name"] = rank_name
                else:
                    max_rname = rank_names.get(str(max_open_rank)) or rank_name
                    if max_open_rank < max_stage_rank and not nascent_unlocked:
                        ev_name = rank_names.get(str(evolved_rank)) or ""
                        extra = ("（%s突破暂未开放）" % ev_name) if ev_name else ""
                        next_info["label"] = "当前版本最高等阶：%s%s" % (max_rname, extra)
                    else:
                        next_info["label"] = (meta.get("texts") or {}).get("max_rank_text") or "已达最高等阶"
                    next_info["to_rank_name"] = max_rname
            else:
                if next_rank == evolved_rank and not nascent_unlocked:
                    next_info["state"] = "locked"
                    next_info["label"] = "突破至%s暂未开放" % (next_info["to_rank_name"] or "下一等阶")
                elif not nxt_stage:
                    next_info["state"] = "max"
                    next_info["label"] = "已达最高等阶"
                else:
                    costs = _cultivation_costs(nxt_stage, perks["cult_cost_reduction"])
                    if costs is None:
                        next_info["state"] = "unavailable"
                        next_info["label"] = (meta.get("texts") or {}).get("growth_unavailable") or "暂不可培养"
                    else:
                        next_info["state"] = "available"
                        for c in costs:
                            c["name"] = _item_name(meta, c["item"])
                            c["have"] = bag_counts.get(c["item"], 0)
                            c["enough"] = c["have"] >= c["need"]
                        next_info["costs"] = costs
                        next_info["all_enough"] = all(c["enough"] for c in costs)

        # 关联任务状态
        quest_states = []
        for q in (pet_cfg.get("quests") or []):
            qid = _as_int(q.get("id"))
            st_label, st_active = _quest_state_label(qid, quests_sv)
            quest_states.append({"name": q.get("name") or "未识别任务", "state": st_label, "active": st_active})

        memories, mem_count, mem_stats = _memories(meta, bond_mem, nid, name)

        st = {
            "id": nid, "name": name, "title": pet_cfg.get("title") or "",
            "species": _as_int(pet_cfg.get("species")),
            "species_name": (meta.get("species_names") or {}).get(str(_as_int(pet_cfg.get("species")))) or "未识别种类",
            "quality": _as_int(pet_cfg.get("quality")),
            "quality_name": (meta.get("quality_names") or {}).get(str(_as_int(pet_cfg.get("quality")))) or "未识别品质",
            "grade": grade, "grade_label": grade_label, "grade_factor": grade_factor,
            "element": element, "element_name": element_name,
            "race": pet_cfg.get("race") or "",
            "initial_rank": initial_rank, "initial_rank_name": rank_names.get(str(initial_rank), ""),
            "owned": owned, "deployed": nid in deployed_set,
            "rank": rank, "rank_name": rank_name or "未识别等阶", "is_max_open": is_max_open,
            "pending_rank": pending_rank,
            "present": present, "gone": gone, "not_activated": not_activated,
            "world_status": world_status, "location": location, "cur_location": cur_loc,
            "init_spaces": init_locs, "intimacy": intimacy,
            "contract": contract_info,
            "slots": slots, "active": active_view, "next_active": next_active_view,
            "next": next_info, "passives_arr": passives if owned else [],
            "touch": {"can": can_touch, "label": touch_label},
            "quests": quest_states,
            "memories": memories, "memory_count": mem_count, "memory_stats": mem_stats,
        }
        return st


def _normalize_dispatch_meta(meta):
    out_meta = meta
    if _as_int(meta.get("schema"), 0) < 4 and isinstance(meta.get("dispatch"), dict):
        disp = dict(meta["dispatch"])
        disp_rows = []
        for dr in (meta["dispatch"].get("rows") or []):
            if isinstance(dr, dict):
                dr2 = dict(dr)
                dr2["needs"] = [dict(nd, must=False) if isinstance(nd, dict) and nd.get("type") == "who"
                                else nd for nd in (dr.get("needs") or [])]
                disp_rows.append(dr2)
            else:
                disp_rows.append(dr)
        disp["rows"] = disp_rows
        out_meta = dict(meta, dispatch=disp)
    return out_meta


def scan(obj, meta, state=None):
    obj = obj if isinstance(obj, dict) else {}
    meta = meta if isinstance(meta, dict) else {}
    player = obj.get("playerModel") if isinstance(obj.get("playerModel"), dict) else {}
    spaces_sv = obj.get("spaces") if isinstance(obj.get("spaces"), dict) else {}
    npcs_sv = obj.get("npcs") if isinstance(obj.get("npcs"), dict) else {}
    gt = obj.get("currentGameTime") if isinstance(obj.get("currentGameTime"), dict) else {}
    abs_month = _abs_month(gt)
    year, month, day = _as_int(gt.get("year")), _as_int(gt.get("month")), _as_int(gt.get("day"))

    # 背包（玩家）
    bag_counts = _bag_counts(player.get("bag"))
    constants = meta.get("constants") or {}
    common_contract_item = _as_int(constants.get("common_contract_item"))
    touch_gain = _as_int(constants.get("touch_gain"))
    touch_months = _as_int(constants.get("touch_months"))

    talent_state = player.get("talent_path") if isinstance(player.get("talent_path"), dict) else {}
    learned, perks, talent_nodes_meta = _collect_talent_perks(meta, talent_state)
    # 任务状态表（含解锁任务）
    qc = player.get("questComponent") if isinstance(player.get("questComponent"), dict) else {}
    quests_sv = qc.get("quests") if isinstance(qc.get("quests"), dict) else {}
    battle_pets = player.get("battle_pets") if isinstance(player.get("battle_pets"), dict) else {}
    owned_raw = battle_pets.get("pets") if isinstance(battle_pets.get("pets"), list) else []
    owned_map = {}
    for p in owned_raw:
        if isinstance(p, dict):
            nid = _as_int(p.get("npc"))
            if nid > 0:
                owned_map[nid] = p

    unlock_q_meta = meta.get("unlock_quest") or {}
    unlock_qid = _as_int(unlock_q_meta.get("id"))
    unlock_q_state, _ = _quest_state_label(unlock_qid, quests_sv) if unlock_qid else ("", False)
    # IsBattlePetUnlocked: OwnedPets.Count > 0 或 解锁任务 state == 3
    feature_unlocked = bool(len(owned_map) > 0 or unlock_q_state == "已完成")

    # 随行槽位：GetTeamSlots(perks) = Math.Max(0, BATTLE_PET_DEPLOY_LIMIT) + DeploymentSlots，再截断 SavedTeam 长度
    base_slots = max(0, _as_int(constants.get("deploy_limit"), 3))
    slots_total = max(0, base_slots + perks["deploy_slots"])
    team_raw = battle_pets.get("team") if isinstance(battle_pets.get("team"), list) else []
    team_ids = []
    for v in team_raw[:slots_total]:
        tid = _as_int(v)
        if tid > 0 and tid in owned_map and tid not in team_ids:
            team_ids.append(tid)
    deployed_set = set(team_ids)

    # NPC 存档按 npcCfgId 建索引（同一配置多条时优先非 worldStatus==2 的记录）
    npc_by_cfg = {}
    iterable_npcs = list(npcs_sv.values())
    for rec in iterable_npcs:
        if not isinstance(rec, dict):
            continue
        cfg_id = _as_int(rec.get("npcCfgId"))
        if cfg_id <= 0:
            continue
        prev = npc_by_cfg.get(cfg_id)
        if prev is None or (_as_int(prev.get("worldStatus")) == 2 and _as_int(rec.get("worldStatus")) != 2):
            npc_by_cfg[cfg_id] = rec

    space_meta = meta.get("spaces") or {}

    def _space_label_of(rec):
        if not isinstance(rec, dict):
            return ""
        uuid = rec.get("currentSpaceUuid")
        sp = spaces_sv.get(uuid) if uuid else None
        sid = _as_int(sp.get("spaceId")) if isinstance(sp, dict) else 0
        if sid and str(sid) in space_meta:
            return space_meta[str(sid)].get("label") or ""
        return ""

    # 信物持有者实时查询：按存档每条物品的 purpose 区分「货架/交易(0/1/2)」「可索要(3)」「可偷」
    # 依据：NpcBagModel.IsTradeVisibleItem（purpose<=1 或 ==2）、IsDemandItem（purpose==3）。
    pet_ids = set(_as_int(p.get("id")) for p in (meta.get("pets") or []) if _as_int(p.get("id")) > 0)
    spirit_stone_id = _as_int(constants.get("spirit_stone_item"))
    initial_max_int = _as_int(constants.get("initial_max_intimacy"))
    demand_meta_cfg = meta.get("demand") or {}
    action_cfg = demand_meta_cfg.get("action") or {}
    demand_action_id = _as_int(action_cfg.get("action_id"))
    demand_use_limit = _as_int(action_cfg.get("use_limit"))
    cycle_key_now = _cycle_key_for_action(
        meta, _as_int(action_cfg.get("cycle_type")),
        _as_int(action_cfg.get("cycle_value")), abs_month)
    msg_tips = meta.get("msg_tips") or {}
    npc_can_steal = meta.get("npc_can_steal") or {}
    player_layer_id = _as_int((player.get("combat") or {}).get("cultivate_layer_id"))
    player_ctx = {
        "layer_id": player_layer_id,
        "learned": learned,
        "include_npc_channels": True,
    }

    acq_pre_by_item = _collect_contract_acquisition(meta, npc_by_cfg, _space_label_of, {
        "common_contract_item": common_contract_item, "spirit_stone_id": spirit_stone_id,
        "initial_max_int": initial_max_int, "demand_action_id": demand_action_id,
        "demand_use_limit": demand_use_limit, "cycle_key_now": cycle_key_now,
        "msg_tips": msg_tips, "npc_can_steal": npc_can_steal,
    })

    # 当前培养最高开放等阶（未开放化形时最高 < evolved_rank；开放后取 max_stage_rank）
    evolved_rank = _as_int(meta.get("evolved_rank"), 3)
    nascent_unlocked = bool(meta.get("nascent_unlocked"))
    stage_rank_nums = sorted(set(
        _as_int(k) for p in (meta.get("pets") or []) for k in (p.get("stages") or {}) if _as_int(k) >= 0
    ))
    max_stage_rank = _as_int(meta.get("max_stage_rank"), max(stage_rank_nums) if stage_rank_nums else 0)
    below_evolved = [r for r in stage_rank_nums if r < evolved_rank]
    max_open_rank = (max_stage_rank if max_stage_rank > 0 else evolved_rank) if nascent_unlocked else (
        max(below_evolved) if below_evolved else 0)

    bond_mem = player.get("memoria") if isinstance(player.get("memoria"), dict) else {}
    pets_meta_list = [p for p in (meta.get("pets") or []) if isinstance(p, dict)]
    rank_names = {str(k): (v.get("name") or "") for k, v in (meta.get("ranks") or {}).items() if isinstance(v, dict)}

    states = {}
    all_list = []
    owned_list = []
    pending_choices = []
    ready_breakthroughs = []
    touch_ready_list = []

    pet_ctx = {
        "meta": meta, "bag_counts": bag_counts, "perks": perks, "owned_map": owned_map,
        "max_open_rank": max_open_rank, "npc_by_cfg": npc_by_cfg, "battle_pets": battle_pets,
        "abs_month": abs_month, "feature_unlocked": feature_unlocked,
        "touch_months": touch_months, "touch_gain": touch_gain, "quests_sv": quests_sv,
        "bond_mem": bond_mem, "acq_pre_by_item": acq_pre_by_item, "player_ctx": player_ctx,
        "rank_names": rank_names, "max_stage_rank": max_stage_rank,
        "nascent_unlocked": nascent_unlocked, "evolved_rank": evolved_rank,
        "space_label_of": _space_label_of,
        "common_contract_item": common_contract_item, "deployed_set": deployed_set,
    }
    for pet_cfg in pets_meta_list:
        st = _build_pet_state(pet_cfg, pet_ctx)
        if st is None:
            continue
        nid, name, owned = st["id"], st["name"], st["owned"]
        pending_rank, next_info = st["pending_rank"], st["next"]
        can_touch, location = st["touch"]["can"], st["location"]
        states[str(nid)] = st
        all_list.append(st)
        if owned:
            owned_list.append(st)
            if pending_rank > 0:
                pending_choices.append({"id": nid, "name": name, "pending_rank_name": rank_names.get(str(pending_rank), "")})
            if next_info.get("state") == "available" and next_info.get("all_enough"):
                ready_breakthroughs.append({"id": nid, "name": name, "to_rank_name": next_info.get("to_rank_name")})
        if can_touch:
            touch_ready_list.append({"id": nid, "name": name, "owned": owned, "location": location})

    # 已结契排序：未选被动 > 材料已够可突破 > 随行中 > 等阶高 > 名称
    def _owned_sort_key(st):
        nxt = st.get("next") or {}
        can_up = 1 if (nxt.get("state") == "available" and nxt.get("all_enough")) else 0
        return (0 if st.get("pending_rank") else 1, -can_up, -int(st.get("deployed")),
                -_as_int(st.get("rank")), st.get("name") or "")

    owned_list.sort(key=_owned_sort_key)

    # 结契图鉴列表顺序：可直接结契 > 信物不足但未结契 > 已结契，同组按品质数值与初始等阶（动态字段，不写死档位表）
    def _dex_sort_key(st):
        pri = {"ready": 0, "missing": 1, "locked": 2, "invalid": 3, "owned": 4}.get(st["contract"]["state"], 5)
        return (pri, -_as_int(st.get("quality")), -_as_int(st.get("initial_rank")), st.get("name") or "")

    dex_list = sorted(all_list, key=_dex_sort_key)
    contractible_now = sum(1 for st in all_list if not st["owned"] and st["contract"]["state"] == "ready")

    overview = {
        "unlocked": feature_unlocked,
        "pet_total": len(pets_meta_list),
        "owned_count": len(owned_map),
        "deployed_count": len(team_ids),
        "slots_total": slots_total,
        "contractible_now": contractible_now,
        "touch_ready_count": len(touch_ready_list),
        "touch_gain": touch_gain,
        "pending_count": len(pending_choices),
        "upgrade_ready_count": len(ready_breakthroughs),
    }

    out_meta = _normalize_dispatch_meta(meta)

    return {
        "meta": out_meta,
        "talent_nodes": talent_nodes_meta,
        "spirit_point_remain": _as_int(talent_state.get("spirit_point_remain"), 0),
        "perks": perks,
        "slots_total": slots_total,
        "bag": {str(k): v for k, v in bag_counts.items()
                if v > 0 and k in {int(ik) for ik in (meta.get("items") or {}) if str(ik).isdigit()}},
        "game_time": {"year": year, "month": month, "day": day, "abs_month": abs_month},
        "unlock": {
            "unlocked": feature_unlocked,
            "quest_name": unlock_q_meta.get("name") or "",
            "quest_state": unlock_q_state,
            "quest_location": unlock_q_meta.get("location") or "",
            "quest_objective": unlock_q_meta.get("objective") or "",
        },
        "overview": overview,
        "team_ids": team_ids,
        "owned_order": [st["id"] for st in owned_list],
        "dex_order": [st["id"] for st in dex_list],
        "all_order": [st["id"] for st in all_list],
        "states": states,
        "alerts": {
            "pending_choices": pending_choices,
            "ready_breakthroughs": ready_breakthroughs,
            "touch_ready": touch_ready_list[:12],
            "touch_ready_total": len(touch_ready_list),
        },
        "warnings": list(meta.get("warnings") or []),
    }
