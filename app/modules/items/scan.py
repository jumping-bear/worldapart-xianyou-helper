# -*- coding: utf-8 -*-
"""NPC 物品扫描。"""
import math

from app.game_data.calendar import day_index
from app.game_data.inventory import bag_slots, item_id


def _as_int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _as_float(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _map_get(d, key):
    if not isinstance(d, dict):
        return None
    if str(key) in d:
        return d[str(key)]
    return d.get(key)


def _clamp01(x):
    return 0.0 if x < 0 else (1.0 if x > 1 else x)


def _pct_from_fraction(frac):
    return max(0, min(100, int(math.floor(_clamp01(frac) * 100.0 + 0.5))))


def _bag_records(bag):
    """逐条读取背包条目，保留 purpose / 装备标记（偷、索要、赠礼各自按 ISIL 口径过滤）。"""
    entries = bag.get("items") if isinstance(bag, dict) else bag
    keyed = isinstance(entries, dict)
    result = []
    for key, entry in bag_slots(entries):
        if isinstance(entry, dict):
            iid = _as_int(item_id(entry, key if keyed else None), 0)
            raw_count = entry.get("count") if "count" in entry else entry.get("num", 1)
            count = _as_int(raw_count, 1)
            raw_purpose = entry.get("purpose", entry.get("Purpose"))
            purpose = _as_int(raw_purpose) if raw_purpose is not None else None
            equipped = entry.get("is_equipped", entry.get("isEquipped", entry.get("IsEquipped", False)))
            result.append({"iid": iid, "count": count, "purpose": purpose,
                           "equipped": bool(equipped)})
        elif key is not None:
            # 兼容 [编号, 数量] 二元组列表；列表下标不充当编号（key 来自 entry[0]）。
            iid = _as_int(key, 0)
            result.append({"iid": iid, "count": _as_int(entry, 0),
                           "purpose": None, "equipped": False})
    return result


def bag_items(bag):
    """列表中的键为槽位，字典中的键可以作为物品编号；返回 [[物品id, 数量]]。"""
    return [[r["iid"], r["count"]] for r in _bag_records(bag) if r["iid"] > 0]


def _gift_bucket(layer, limits):
    """按配置派生出的层数边界分档，对应四张 AI 赠礼掉落表。"""
    if layer is None:
        return "1"
    value = _as_int(layer, 0)
    for index, limit in enumerate(limits or []):
        if value <= _as_int(limit, 0):
            return str(index + 1)
    return "4"


def _cycle_key_for_action(cycle_type, cycle_value, total_days, abs_month):
    """复刻 NpcInteractionCycleUtil.GetCycleKey：type=1 天周期（TotalDays），type=2 月周期。"""
    cycle_type, cycle_value = _as_int(cycle_type), _as_int(cycle_value)
    if cycle_value <= 0:
        return None
    if cycle_type == 2:
        return (abs_month // cycle_value) if abs_month is not None else None
    if cycle_type in (1, 3):
        if cycle_type == 3:
            return None
        return (total_days // cycle_value) if total_days is not None else None
    return (total_days // cycle_value) if total_days is not None else None


def _remaining_uses(npc, action_cfg, cycle_key):
    """从存档 npc_interaction_runtime.action_usage_records 算剩余交互次数；缺数据返回 None 留白。"""
    if not isinstance(action_cfg, dict):
        return None
    limit, action_id = _as_int(action_cfg.get("limit")), _as_int(action_cfg.get("id"))
    if limit <= 0 or action_id <= 0 or cycle_key is None:
        return None
    runtime = npc.get("npc_interaction_runtime") if isinstance(npc.get("npc_interaction_runtime"), dict) else {}
    records = runtime.get("action_usage_records")
    records = records if isinstance(records, dict) else {}
    used = 0
    record = records.get(str(action_id), records.get(action_id))
    if isinstance(record, dict) and _as_int(record.get("cycle_key"), -1) == cycle_key:
        used = max(0, _as_int(record.get("used_count"), 0))
    return max(0, limit - used)


def _calc_demand_cost_raw(base, mult, step):
    """复刻 NpcInteractAffinityCostRuleUtil.Calculate（ISIL 验证向上取整到 step 倍数并封顶 int 上限）。"""
    if base <= 0 or mult <= 0 or step <= 0:
        return 0
    denom = step * 100
    return min(2147483647, ((base * mult - 1 + denom) // denom) * step)


def _demand_unit_cost(item, meta, player_layer, learned, cache, key):
    """单件索要折后好感（境界效率系数 + 已学天赋折扣），数据不足返回 None 不编造。"""
    if key in cache:
        return cache[key]
    base = _as_int(item.get("demand_cost"))
    excluded_types = {_as_int(x, -1) for x in (meta.get("demand_excluded_types") or [5])}
    spirit_id = _as_int(meta.get("spirit_stone_id"))
    if (not item.get("demand") or base <= 0 or _as_int(item.get("type_id")) in excluded_types
            or (spirit_id and _as_int(key) == spirit_id) or player_layer is None):
        cache[key] = (None, None)
        return cache[key]
    layer_info = (meta.get("layers") or {}).get(str(player_layer)) or {}
    realm_id = layer_info.get("realm")
    rule = (meta.get("demand_rules") or {}).get(str(realm_id)) or {}
    raw = _calc_demand_cost_raw(base, _as_int(rule.get("mult")), _as_int(rule.get("step")))
    if raw <= 0:
        cache[key] = (None, raw)
        return cache[key]
    disc_map = meta.get("demand_discounts") or {}
    disc = sum(_as_int(v) for nid, v in disc_map.items() if _as_int(nid) in learned)
    disc = max(0, min(50, disc))
    cost = int(round(raw * (100.0 - disc) / 100.0)) if disc else raw
    cache[key] = (cost, raw)
    return cache[key]


def _layer_realm(layers, layer):
    if layer is None:
        return None
    realm = _as_int(((layers or {}).get(str(layer)) or {}).get("realm"))
    return realm if realm > 0 else None


def _player_luck_pct(player, meta):
    """按 ResolvePlayerLuckRate 计算静态幸运加成百分比；缺属性数据返回 None 不编造。

    ISIL：luck <= 0 返回 0；否则 min(STEAL_LUCK_MAX, Round(STEAL_LUCK_RATE * luck)) / 100。
    存档可静态确证的幸运为 base_attrs + growth_attrs + artifact_attrs + permanent_attrs，
    装备/技能/Buff 等运行时修饰器修正未计入。
    """
    cfg = meta.get("steal_luck") if isinstance(meta, dict) else None
    if not isinstance(cfg, dict):
        return None
    attr_id, rate, max_luck = _as_int(cfg.get("attr_id")), _as_float(cfg.get("rate")), _as_int(cfg.get("max"))
    if attr_id <= 0 or rate <= 0 or max_luck <= 0:
        return None
    combat = player.get("combat") if isinstance(player, dict) else None
    if not isinstance(combat, dict):
        return None
    found, val = False, 0.0
    for name in ("base_attrs", "growth_attrs", "artifact_attrs"):
        raw = _map_get(combat.get(name), attr_id)
        if raw is not None:
            found = True
            val += _as_float(raw, 0.0)
    perm = combat.get("permanent_attrs")
    if isinstance(perm, dict):
        entries = _map_get(perm, attr_id)
        if isinstance(entries, list):
            found = True
            for e in entries:
                if isinstance(e, (list, tuple)) and len(e) > 4:
                    val += _as_float(e[4], 0.0)
                elif isinstance(e, dict):
                    val += _as_float(e.get("value"), 0.0)
    elif isinstance(perm, list):
        for e in perm:
            if isinstance(e, (list, tuple)) and len(e) > 4 and _as_int(e[3]) == attr_id:
                found = True
                val += _as_float(e[4], 0.0)
            elif isinstance(e, dict) and _as_int(e.get("attr"), _as_int(e.get("attr_id"), -1)) == attr_id:
                found = True
                val += _as_float(e.get("value"), 0.0)
    if not found or val <= 0:
        return 0 if found else None
    rounded = int(math.floor(rate * val + 0.5))
    return max(0, min(max_luck, rounded))


def _quest_states(player):
    """存档 questComponent.quests 的 {questId: state}；无 quests 字典返回 None。"""
    if not isinstance(player, dict):
        return None
    qc = player.get("questComponent")
    quests = qc.get("quests") if isinstance(qc, dict) else None
    if not isinstance(quests, dict):
        return None
    states = {}
    for key, entry in quests.items():
        qid = _as_int(entry.get("questId"), 0) if isinstance(entry, dict) else 0
        if not qid:
            qid = _as_int(key, 0)
        if qid:
            states[qid] = _as_int(entry.get("state"), 0) if isinstance(entry, dict) else 0
    return states


def _eval_quest_cond(node, qstates):
    """计算简化任务持有条件；数据源缺失返回 None，QuestHeld 口径为 state∈{1,2,6}。"""
    if not isinstance(node, dict) or not isinstance(qstates, dict):
        return None
    op = node.get("op")
    if op == "quest":
        return qstates.get(_as_int(node.get("id"), 0), 0) in (1, 2, 6)
    if op in ("or", "and"):
        vals = [_eval_quest_cond(x, qstates) for x in (node.get("items") or [])]
        if not vals:
            return None
        if op == "or":
            if any(v is True for v in vals):
                return True
            return None if any(v is None for v in vals) else False
        if any(v is False for v in vals):
            return False
        return None if any(v is None for v in vals) else True
    if op == "not":
        inner = _eval_quest_cond(node.get("item"), qstates)
        return None if inner is None else not inner
    return None


def _active_steal_overrides(meta, npc_cfg_id, qstates):
    """当前存档条件下对指定 npcCfgId 生效的偷窃覆盖率覆盖（按配置顺序）。"""
    out = []
    for ov in meta.get("steal_overrides") or []:
        if not isinstance(ov, dict) or _as_int(ov.get("npc_id")) != _as_int(npc_cfg_id):
            continue
        cond = _eval_quest_cond(ov.get("condition"), qstates)
        if cond is None:
            continue
        if (1 if cond else 0) < _as_int(ov.get("unlock"), 1):
            continue
        out.append({
            "npc_id": _as_int(ov.get("npc_id")),
            "item_ids": list(ov.get("item_ids") or []),
            "base_rate": _as_int(ov.get("base_rate")),
            "qte_bonus": _as_int(ov.get("qte_bonus")),
        })
    return out


def steal_verdict(iid, item, *, player_layer=None, npc_layer=None, npc_can_steal=True,
                  gone=False, steal_stock=None, rules=None, steal_rem=None,
                  luck_pct=None, talent_pct=0, overrides=None, npc_id=None):
    """按 StealManager.TryValidateStart / TryBuildQteContext / CalculateFinalRate 判定偷窃。

    未命中覆盖时：pre = clamp01(rate_base + 层差修正 + 幸运加成)，
    再取 BaseRate = clamp01(pre + 天赋加成百分比/100)；计算命中率取 BaseRate 四舍五入百分比。
    命中偷窃覆盖率覆盖（Override）时以覆盖 base_rate 替换基础/层差/幸运/天赋加成。
    QTE 黄条命中加成（BonusRate）属临场操作，不计入行内计算命中率，仅单独返回 qte_bonus。
    """
    rules = rules or {}
    item = item if isinstance(item, dict) else {}
    steal = item.get("steal") or {}
    item_base_rate = _as_int(steal.get("rate"), 0)
    base_rate = item_base_rate
    rate = item_base_rate
    override = False
    qte_bonus = max(0, min(100, _as_int(steal.get("bonus_rate"), 0)))
    for ov in overrides or []:
        if not isinstance(ov, dict):
            continue
        if ov.get("npc_id") is not None and npc_id is not None and _as_int(ov.get("npc_id")) != _as_int(npc_id):
            continue
        item_ids = {_as_int(x, -1) for x in (ov.get("item_ids") or [])}
        if _as_int(iid, -1) not in item_ids:
            continue
        base_rate = _pct_from_fraction(_as_float(ov.get("base_rate")) / 100.0)
        rate = base_rate
        qte_bonus = max(0, min(100, _as_int(ov.get("qte_bonus"), 0)))
        override = True
        break
    if not override:
        base_raw = _as_float(steal.get("rate_raw"), item_base_rate / 100.0) if "rate_raw" in steal else item_base_rate / 100.0
        layer_adj = 0.0
        rates = rules.get("steal_layer_rates") or {}
        if player_layer is not None and npc_layer is not None and rates:
            diff = player_layer - npc_layer
            if diff < 0:
                factor = rates.get("gap10") if -diff >= 10 else (rates.get("gap5") if -diff >= 5 else rates.get("normal"))
                layer_adj = diff * _as_float(factor, 0.0)
        luck_part = (_as_int(luck_pct, 0) / 100.0) if luck_pct is not None else 0.0
        pre = _clamp01(base_raw + layer_adj + luck_part)
        talent_part = max(0, min(100, _as_int(talent_pct, 0))) / 100.0
        rate = _pct_from_fraction(pre + talent_part)
    label = ""
    excluded = {_as_int(x, -1) for x in (rules.get("steal_excluded_types") or [])}
    if gone:
        label = "已不在世"
    elif not npc_can_steal:
        label = "NPC 不可偷"
    elif not steal or _as_int(item.get("type_id")) in excluded:
        label = "物品不可偷"
    elif steal_stock is not None and _as_int(steal_stock.get(str(iid)), 0) <= 0:
        label = "无可偷存量"
    elif steal_rem is not None and steal_rem <= 0:
        label = "本月偷窃次数已用完"
    else:
        limit = rules.get("steal_sub_level_limit")
        layers = rules.get("layers") or {}
        player_realm = _layer_realm(layers, player_layer)
        npc_realm = _layer_realm(layers, npc_layer)
        if limit is not None and player_realm and npc_realm:
            lim = max(0, _as_int(limit, 0))
            if npc_realm > player_realm or (npc_realm == player_realm and npc_layer - player_layer > lim):
                label = "目标境界过高，无法偷窃"
        item_realm = _as_int(item.get("realm_id"))
        if not label and player_realm and item_realm > player_realm:
            # TryBuildQteContext：item.cultivateRealm > 玩家 realm 时报「此物品境界远超于你，无法偷取」。
            label = "此物品境界远超于你，无法偷取"
    return {"ok": not label, "label": label or "可偷", "rate": rate, "base_rate": base_rate,
            "qte_bonus": qte_bonus, "override": override}


# 玩家与 NPC 的关系标签。存档里按 npcCfgId 记录，人物图鉴用的是同一份数据，
# 这里并进物品页，玩家一眼能看出"这人是自己人还是陌生人"。
# 道侣在三处可能有值：列表、单个 id、以及 npc_dao_ally 的盟友列表，都要收。
RELATION_KEYS = (("dao_companion_npc_ids", "道侣"), ("dao_companion_npc_id", "道侣"),
                 ("master_npc_id", "师尊"), ("disciple_npc_ids", "弟子"),
                 ("friend_npc_ids", "朋友"), ("enemy_npc_ids", "仇人"))


def _relations(player):
    """返回 {npcCfgId: [关系标签]}；缺失字段一律当没有，不写死具体人物。"""
    result = {}

    def add(value, label):
        ids = value if isinstance(value, (list, tuple)) else ([value] if value else [])
        for raw in ids:
            npc_id = _as_int(raw, 0)
            if not npc_id:
                continue
            labels = result.setdefault(npc_id, [])
            if label not in labels:
                labels.append(label)

    rel = player.get("npc_relation")
    if isinstance(rel, dict):
        for key, label in RELATION_KEYS:
            add(rel.get(key), label)
    ally = player.get("npc_dao_ally")
    if isinstance(ally, dict):
        add(ally.get("npc_ids"), "道侣")
    return result


def scan_items(obj, meta):
    """收集 NPC 背包持有关系；可赠礼按赠礼池 ∩ 背包实物 ∩ 非货架货计算，剩余次数按存档口径。"""
    obj = obj if isinstance(obj, dict) else {}
    meta = meta if isinstance(meta, dict) else {}
    items_meta = meta.get("items") or {}
    npc_meta = meta.get("npcs") or {}
    space_meta = meta.get("spaces") or {}
    spaces = obj.get("spaces") if isinstance(obj.get("spaces"), dict) else {}
    gift_pools = meta.get("gift_pools") or {}
    spirit_id = _as_int(meta.get("spirit_stone_id"))
    gift_limits = meta.get("gift_bucket_limits") or []
    gift_total_limit = meta.get("gift_total_count")
    gift_per_limit = meta.get("gift_per_npc_count")
    player = obj.get("playerModel") if isinstance(obj.get("playerModel"), dict) else {}
    relations = _relations(player)
    player_layer = _as_int((player.get("combat") or {}).get("cultivate_layer_id"), 0) or None
    month_days = meta.get("month_days") or []
    clock = obj.get("currentGameTime") if isinstance(obj.get("currentGameTime"), dict) else {}
    total_days, abs_month = None, None
    if clock and month_days:
        total_days = day_index(_as_int(clock.get("year"), 0), _as_int(clock.get("month"), 0),
                               _as_int(clock.get("day"), 0), month_days)
        months_per_year = len(month_days)
        year, month = _as_int(clock.get("year"), 0), _as_int(clock.get("month"), 0)
        if year >= 1 and 1 <= month <= months_per_year:
            abs_month = (year - 1) * months_per_year + (month - 1)

    demand_action = meta.get("demand_action") or {}
    steal_action = meta.get("steal_action") or {}
    demand_cycle_key = _cycle_key_for_action(
        demand_action.get("cycle_type"), demand_action.get("cycle_value"), total_days, abs_month)
    steal_cycle_key = _cycle_key_for_action(
        steal_action.get("cycle_type"), steal_action.get("cycle_value"), total_days, abs_month)

    # AinpcChatRewardComponent.IsGrantPermitted：全局 totalUsedCount < TOTAL_COUNT 且
    # perNpcUsedCounts[npcId] < PER_NPC_MAX；EnsureCurrentCycle 跨周期时清空两者。
    reward_state = player.get("ainpcChatReward") if isinstance(player.get("ainpcChatReward"), dict) else None
    per_counts = None
    total_used = None
    if reward_state is not None:
        if isinstance(reward_state.get("perNpcUsedCounts"), dict):
            per_counts = {}
            for key, value in reward_state["perNpcUsedCounts"].items():
                per_counts[_as_int(key, -1)] = max(0, _as_int(value))
        if "totalUsedCount" in reward_state:
            total_used = max(0, _as_int(reward_state.get("totalUsedCount")))
    if reward_state is not None and reward_state.get("cycleIndex") is not None and month_days:
        cycle_days = _as_int(meta.get("gift_cycle_days"))
        current_cycle = (total_days // cycle_days) if (cycle_days > 0 and total_days is not None) else None
        if current_cycle is not None and _as_int(reward_state.get("cycleIndex"), -1) != current_cycle:
            per_counts = {} if per_counts is not None else None
            total_used = 0 if total_used is not None else None
    total_left = None
    if gift_total_limit is not None and total_used is not None:
        total_left = max(0, _as_int(gift_total_limit) - total_used)

    talent_state = player.get("talent_path") if isinstance(player.get("talent_path"), dict) else {}
    learned = {_as_int(x) for x in (talent_state.get("talent_path_learned_nodes") or []) if _as_int(x) > 0}
    steal_luck_pct = _player_luck_pct(player, meta)
    steal_bonus_map = meta.get("steal_talent_bonuses") or {}
    steal_talent_pct = max(0, min(100, sum(
        _as_int(steal_bonus_map.get(str(nid)), 0) for nid in learned)))
    qstates = _quest_states(player)
    cost_cache = {}
    rules = {k: meta[k] for k in ("steal_excluded_types", "steal_sub_level_limit",
                                  "steal_layer_rates", "layers") if k in meta}
    initial_max_int = _as_int(meta.get("initial_max_intimacy"))

    rows = []
    for uid, npc in (obj.get("npcs") or {}).items():
        if not isinstance(npc, dict):
            continue
        recs = [r for r in _bag_records(npc.get("bag")) if r["iid"] > 0 and r["count"] > 0]
        if not recs:
            continue
        merged, steal_stock, purpose3_stock = {}, {}, {}
        has_purpose = any(r["purpose"] is not None for r in recs)
        for r in recs:
            iid, cnt = r["iid"], r["count"]
            merged[iid] = merged.get(iid, 0) + cnt
            if not r["equipped"]:
                steal_stock[str(iid)] = steal_stock.get(str(iid), 0) + cnt
            if r["purpose"] == 3:
                purpose3_stock[str(iid)] = purpose3_stock.get(str(iid), 0) + cnt
        held = [[iid, merged[iid]] for iid in sorted(merged)]
        cfg = _as_int(npc.get("npcCfgId"), 0)
        info = npc_meta.get(str(cfg)) or {}
        npc_layer = _as_int((npc.get("cultivation_state") or {}).get("cultivate_layer_id"), 0) or _as_int(info.get("layer_id"), 0) or None
        player_bucket = _as_int(_gift_bucket(player_layer, gift_limits), 4)
        npc_bucket = _as_int(_gift_bucket(npc_layer, gift_limits), 4)
        bucket = str(min(player_bucket, npc_bucket))
        pool = {_as_int(x, -1) for x in (gift_pools.get(bucket) or [])}
        supply = {_as_int(x, -1) for x in (info.get("supply") or [])}
        if has_purpose:
            # GetGiftableStock / CollectHeldCandidates：只取背包 purpose=3 的可赠库存，
            # 排除在卖货架商品（IsTradeVisibleItem：purpose<=1 或 ==2 且非灵石）、隐藏背包类物品，
            # 且 CollectHeldCandidates 要求对方当前好感 > 0。
            trade_ids = {r["iid"] for r in recs if r["purpose"] is not None
                         and (r["purpose"] <= 1 or r["purpose"] == 2)
                         and (not spirit_id or r["iid"] != spirit_id)}
            gift_ids = sorted(
                _as_int(k) for k in purpose3_stock
                if _as_int(k) in pool and _as_int(k) not in trade_ids
                and not (items_meta.get(k) or {}).get("hide_in_bag")
                and intimacy_val(npc) > 0)
        else:
            gift_ids = sorted(iid for iid in merged if iid in pool and iid not in supply)
        used = gift_used_by_npc_val(per_counts, cfg)
        npc_left = None
        if per_counts is not None and gift_per_limit is not None:
            npc_left = max(0, _as_int(gift_per_limit) - (used or 0))
        # IsGrantPermitted 要求全局与单 NPC 两个额度同时满足；任一数据源缺失就留白，不拼近似值。
        gift_left = min(npc_left, total_left) if (npc_left is not None and total_left is not None) else None

        if has_purpose:
            demand_stock = purpose3_stock
        else:
            # 旧格式背包无 purpose 字段时退回配置索要池口径，不假装知道 bag purpose。
            demand_stock = {str(iid): merged[iid] for iid in (info.get("demand") or [])
                            if merged.get(iid, 0) > 0}
        demand_ids = sorted({_as_int(k) for k, n in demand_stock.items() if n > 0}
                            | {_as_int(x) for x in (info.get("demand") or []) if _as_int(x) > 0})
        demand_rem = _remaining_uses(npc, demand_action, demand_cycle_key)
        steal_rem = _remaining_uses(npc, steal_action, steal_cycle_key)
        intimacy = _as_int(npc.get("intimacy"), 0)
        max_int = _as_int(npc.get("max_intimacy"), 0) or initial_max_int
        gone = _as_int(npc.get("worldStatus"), 0) == 2
        demand_info = {}
        for iid in demand_ids:
            key = str(iid)
            item = items_meta.get(key) or {}
            cost, _raw = _demand_unit_cost(item, meta, player_layer, learned, cost_cache, key)
            why = ""
            if gone:
                why = "已不在世"
            elif demand_rem is not None and demand_rem <= 0:
                why = "次数用完"
            elif demand_stock.get(key, 0) <= 0:
                why = "缺货"
            elif key not in items_meta:
                why = "不可索要"
            elif cost is None or cost <= 0:
                why = "不可索要"
            elif _as_int(item.get("req_layer")) > 0 and (player_layer is None or player_layer < _as_int(item.get("req_layer"))):
                why = "境界不足"
            elif max_int > 0 and cost > max_int:
                why = "好感超限"
            elif intimacy < cost:
                why = "好感不足"
            demand_info[key] = {"cost": cost, "can": not why, "why": why}

        space = spaces.get(npc.get("currentSpaceUuid")) or {}
        space_info = space_meta.get(str(space.get("spaceId"))) or {}
        path = space_info.get("path") or []
        location = space_info.get("name") or "未知地点"
        rows.append({
            "uid": str(uid), "cfg": cfg,
            "who": info.get("name") or "未识别角色",
            "realm": info.get("realm") or "",
            "location": location, "region": space_info.get("region") or "",
            "location_path": " / ".join(path) or location,
            "can_steal": bool(info.get("can_steal")),
            "gone": gone,
            "roles": relations.get(cfg) or [],
            "intimacy": intimacy,
            "max_intimacy": max_int,
            "player_layer": player_layer,
            "npc_layer": npc_layer,
            "steal_stock": steal_stock,
            "steal_luck_pct": steal_luck_pct,
            "steal_talent_pct": steal_talent_pct,
            "steal_overrides": _active_steal_overrides(meta, cfg, qstates),
            "steal_rem": steal_rem,
            "steal_limit": _as_int(steal_action.get("limit")) if steal_action else None,
            "demand": demand_ids,
            "demand_pool": sorted({_as_int(x) for x in (info.get("demand") or []) if _as_int(x) > 0}),
            "demand_stock": demand_stock,
            "demand_info": demand_info,
            "demand_rem": demand_rem,
            "demand_limit": _as_int(demand_action.get("limit")) if demand_action else None,
            "items": held,
            "gift": gift_ids,
            "gift_used": used,
            "gift_npc_left": npc_left,
            "gift_left": gift_left,
            "gift_total_left": total_left,
        })
    rows.sort(key=lambda r: (str(r["who"]), str(r["uid"])))
    return rows


def intimacy_val(npc):
    return _as_int(npc.get("intimacy"), 0)


def gift_used_by_npc_val(per_counts, cfg):
    if per_counts is None:
        return None
    return per_counts.get(cfg, 0)


def meta(metadata):
    empty = {"items": {}, "npcs": {}, "spaces": {}, "realms": {"0": "凡人"}}
    return (metadata.get("items") or dict(empty)) if isinstance(metadata, dict) else dict(empty)


def prepare(game_dir):
    return {}


def scan(obj, meta_obj, state=None):
    rows = scan_items(obj, meta_obj)
    if isinstance(state, dict):
        player = obj.get("playerModel") if isinstance(obj, dict) else None
        from app.modules.quest.scan import DONE_STATES, DOING_STATES
        states = (_quest_states(player) or {}) if isinstance(player, dict) else {}
        state["finished"] = {k for k, status in states.items() if status in DONE_STATES}
        state["active"] = {k for k, status in states.items() if status in DOING_STATES}
        counts = {}
        if isinstance(player, dict) and "bag" in player:
            for slot in _bag_records(player["bag"]):
                if not slot["equipped"] and slot["iid"] > 0 and slot["count"] > 0:
                    key = str(slot["iid"])
                    counts[key] = counts.get(key, 0) + slot["count"]
            state["inventory"] = counts
        else:
            state.pop("inventory", None)
    return rows


def post(rows, state, original, path):
    return rows


def enrich(module, meta_obj, state=None):
    meta_obj = meta_obj if isinstance(meta_obj, dict) else {}
    catalog = meta_obj.get("items") or {}
    used = set()
    for row in module.get("rows") or []:
        for item_id, _count in row.get("items") or []:
            iid = _as_int(item_id, 0)
            if iid > 0:
                used.add(str(iid))
        for item_id in (row.get("demand") or []):
            iid = _as_int(item_id, 0)
            if iid > 0:
                used.add(str(iid))
    inventory = (state or {}).get("inventory")
    # 一份目录同时服务于全局搜索、来源反查和 NPC 物品，避免重复序列化来源与描述。
    def catalog_row(key):
        row = catalog[key]
        fields = ("name", "type", "quality", "desc", "sources", "uses")
        data = dict(row) if key in used else {k: row.get(k) for k in fields}
        if data.get("uses"):
            data["uses"] = [dict(use, done=use["id"] in (state or {}).get("finished", ()),
                                 active=use["id"] in (state or {}).get("active", ()))
                            for use in data["uses"]]
        return dict(data, id=int(key), npc_listed=key in used,
                    owned=inventory.get(key, 0) if inventory is not None else None)

    searchable = {k for k, row in catalog.items() if row.get("name") and row.get("sources") is not None}
    module["catalog"] = [
        catalog_row(key) if key in catalog else
        {"id": int(key), "name": "未识别物品", "type": "", "type_id": 0, "quality": None,
         "desc": "", "effect": "", "detail": "", "tags": [], "steal": None,
         "demand": False, "demand_cost": 0}
        for key in sorted(used | searchable, key=int)
    ]
    module["realms"] = meta_obj.get("realms") or {"0": "凡人"}
    module["intimacy"] = meta_obj.get("intimacy") or []
    module["rules"] = {k: meta_obj[k] for k in ("steal_excluded_types", "steal_sub_level_limit",
                                                "steal_layer_rates", "layers") if k in meta_obj}
    module["gift_total_left"] = next(
        (r.get("gift_total_left") for r in (module.get("rows") or [])
         if r.get("gift_total_left") is not None), None)
    for key in ("gift_pools", "gift_bucket_limits", "gift_cycle_days",
                "gift_total_count", "gift_per_npc_count"):
        module[key] = meta_obj.get(key)
    return module


def summary(module):
    rows = module.get("rows") or []
    catalog = {str(t["id"]): t for t in module.get("catalog") or []}
    pairs = sum(len(r["items"]) for r in rows)
    alive = sum(1 for r in rows if not r.get("gone"))
    stealable = sum(
        1 for r in rows if r["can_steal"] and not r.get("gone")
        for item_id, _ in r["items"]
        if (catalog.get(str(item_id)) or {}).get("steal")
        and (r.get("steal_stock") is None or r["steal_stock"].get(str(item_id), 0) > 0))
    giftable = sum(len(r.get("gift") or []) for r in rows if not r.get("gone"))
    return "NPC物品：%d 位 NPC（在世 %d），%d 条持有记录，可偷 %d 条，可赠 %d 件" % (
        len(rows), alive, pairs, stealable, giftable)
