# -*- coding: utf-8 -*-
"""心法与功法扫描：把存档状态翻译成「已运转 / 已学会 / 卷册在包 / 尚未获得」，
并生成可定位的体检结论。所有规则只读快照与存档，不修改任何输入。
"""
from .plans import build_plans, series_compatible, tier_compatible

STATE_ORDER = {"已运转": 0, "卷册在包": 1, "已学会未运转": 2, "尚未获得": 3, "特殊": 4}
LEVEL_ORDER = {"high": 0, "mid": 1, "low": 2, "info": 3, "warn": 4}
LEVEL_NAME = {"high": "高", "mid": "中", "low": "低", "info": "提示", "warn": "告警"}


def _int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _player(obj):
    model = obj.get("playerModel")
    return model if isinstance(model, dict) else obj


def _bag_nodes(bag):
    entries = bag.get("items") if isinstance(bag, dict) else bag

    def walk(node, out):
        if isinstance(node, dict):
            if node.get("item_id") is not None:
                out.append(node)
                return
            for child in node.values():
                walk(child, out)
        elif isinstance(node, (list, tuple)):
            for child in node:
                walk(child, out)

    nodes = []
    walk(entries, nodes)
    return nodes


def _sort_key(mapping, key, fallback):
    value = mapping.get(key)
    return _int((value or {}).get(fallback), _int(key))


def _by_int(mapping):
    """msgpack 解出的字典键可能是 int，统一成 int 便于查找。"""
    if not isinstance(mapping, dict):
        return {}
    return {_int(key): value for key, value in mapping.items()}


def _core_source(core):
    if core.get("shops"):
        return "货架"
    if core.get("teach"):
        return "可请教"
    if core.get("book"):
        return "卷册"
    if core.get("slots") and not core.get("sect"):
        return "特殊"
    return "未开放"


def _art_source(art, init_of):
    if art.get("book") and art.get("shops"):
        return "货架"
    if (art.get("teach") or {}).get("visible"):
        return "可请教"
    if art.get("book"):
        return "卷册"
    if init_of:
        return "入门自带"
    return "未开放"


def _tier_name(meta, tier):
    phases = meta.get("phases") or {}
    tier_phase = meta.get("tier_phase") or {}
    start = tier_phase.get(str(tier))
    if start and str(start) in phases:
        return phases[str(start)]
    return phases.get(str(tier)) or ""


def _npc_index(obj, model):
    """按 npcCfgId 索引存档 NPC（优先保留在世记录；worldStatus==2 为已退隐/寿元已尽）。"""
    raw = obj.get("npcs") if isinstance(obj, dict) else None
    if raw is None and isinstance(model, dict):
        raw = model.get("npcs")
    entries = list(raw.values()) if isinstance(raw, dict) else (list(raw) if isinstance(raw, list) else [])
    out = {}
    for rec in entries:
        if not isinstance(rec, dict):
            continue
        cid = _int(rec.get("npcCfgId"))
        if not cid:
            continue
        prev = out.get(cid)
        if prev is None or (_int(prev.get("worldStatus")) == 2 and _int(rec.get("worldStatus")) != 2):
            out[cid] = rec
    return out


def _dual_rule_index(meta):
    rules = meta.get("dual_rules") or []
    index = {}
    for row in rules:
        if isinstance(row, dict):
            index[(_int(row.get("npc")), _int(row.get("personality")))] = row
    return index, bool(rules)


def _resolve_dual_rule(index, npc_id, personality):
    # 对齐 DualCultivateConsentEvaluator.TryResolveRule 的四级回退顺序
    for key in ((npc_id, personality), (npc_id, 0), (0, personality), (0, 0)):
        if key in index:
            return index[key]
    return None


def _npc_current_layer(rec, fallback_layer, layer_rank):
    if not isinstance(rec, dict):
        return None
    cs = rec.get("cultivation_state") if isinstance(rec.get("cultivation_state"), dict) else {}
    saved = _int(cs.get("cultivate_layer_id"))
    if saved in layer_rank:
        return saved
    fb = _int(fallback_layer)
    return fb if fb in layer_rank else None


def _dual_check(item, rec, player_layer, layer_rank, layer_phase_name, rule_index, has_rules):
    """按 DualCultivateConsentEvaluator 口径计算未学共鸣的双修门槛。

    有效好感 = max(0, 基础好感 + 性格临时修正 + max(0, 魅力临时加成))。
    魅力临时加成非负，因此「不含魅力加成的保底好感」达标即可确认达标；
    保底未达时不武断判死（魅力加成可补），标为 check_intimacy 交给玩家参考。
    """
    npc_id = _int(item.get("npc"))
    owner = item.get("owner") or {}
    npc_gone = bool(rec and _int(rec.get("worldStatus")) == 2)
    npc_layer = _npc_current_layer(rec, owner.get("prop_layer"), layer_rank)
    npc_layer_name = layer_phase_name.get(str(npc_layer), "") if npc_layer is not None else ""

    out = {
        "status": "unknown", "npc_found": rec is not None, "npc_gone": npc_gone,
        "npc_layer_name": npc_layer_name, "intimacy": None, "personality_temp": None,
        "min_intimacy": None, "base_effective": None, "intimacy_short": None, "intimacy_ok": None,
        "layer_diff": None, "max_layer_diff": None, "layer_diff_ok": None, "blockers": [],
    }
    blockers = out["blockers"]
    rule = None
    if has_rules:
        dyn_p = rec.get("dynamicPropPersonality") if isinstance(rec, dict) else None
        if isinstance(dyn_p, int) and not isinstance(dyn_p, bool) and dyn_p >= 0:
            pid = dyn_p
        else:
            pid = _int(owner.get("personality"))
        rule = _resolve_dual_rule(rule_index, npc_id, pid)
        if rule is None or not rule.get("enabled"):
            blockers.append("当前未开放双修")
        else:
            req_g = _int(rule.get("required_gender"))
            if req_g > 0 and _int(owner.get("gender")) != req_g:
                blockers.append("性别不符合该角色的双修条件")

    if rec is None:
        blockers.append("存档中未找到该角色（可能尚未刷新登场）")
    elif npc_gone:
        blockers.append("该角色已退隐或寿元已尽，无法双修")

    if rec is not None and rule is not None and rule.get("enabled"):
        min_i = _int(rule.get("min_intimacy"))
        p_temp = _int(rule.get("personality_temp"))
        out["min_intimacy"] = min_i
        out["personality_temp"] = p_temp
        raw_intimacy = rec.get("intimacy")
        if raw_intimacy is not None and not isinstance(raw_intimacy, (dict, list)):
            base = _int(raw_intimacy)
            eff = max(0, base + p_temp)
            out["intimacy"] = base
            out["base_effective"] = eff
            out["intimacy_short"] = max(0, min_i - eff)
            out["intimacy_ok"] = eff >= min_i

        ml = _int(rule.get("max_layer_diff"))
        out["max_layer_diff"] = ml
        if ml < 0:
            out["layer_diff_ok"] = True
        elif player_layer in layer_rank and npc_layer is not None and npc_layer in layer_rank:
            diff = layer_rank[npc_layer] - layer_rank[player_layer]
            ok = diff <= ml
            out["layer_diff"] = diff
            out["layer_diff_ok"] = ok
            if not ok:
                blockers.append("对方比你高 %d 层，超过双修层差上限 %d 层" % (diff, ml))

    if blockers:
        out["status"] = "blocked"
    elif rule is not None and out["intimacy_ok"] is False:
        # 保底好感不足已是确定事实，即使层数差未记录也优先展示好感缺口
        out["status"] = "check_intimacy"
    elif rule is None or out["layer_diff_ok"] is None or out["intimacy_ok"] is None:
        out["status"] = "unknown"
    elif out["intimacy_ok"]:
        out["status"] = "ready"
    else:
        out["status"] = "check_intimacy"
    return out


def scan_martial(obj, meta, state=None):
    model = _player(obj)
    combat = model.get("combat") if isinstance(model.get("combat"), dict) else {}
    soul = (model.get("talent_path") or {}) if isinstance(model.get("talent_path"), dict) else {}

    sects = {str(item.get("id")): item for item in meta.get("sects") or []}
    elements = meta.get("elements") or {}
    realms = meta.get("realms") or {}
    phases = meta.get("phases") or {}
    layers = meta.get("layers") or {}

    cores = {_int(item.get("id")): item for item in meta.get("core_passives") or []}
    arts = {_int(item.get("id")): item for item in meta.get("arts") or []}
    resonance_meta = {_int(item.get("id")): item for item in meta.get("resonance") or []}

    init_of = {}
    for core in meta.get("core_passives") or []:
        for skill_id in core.get("init") or []:
            init_of.setdefault(_int(skill_id), []).append(_int(core.get("id")))

    learned_core = {_int(x) for x in combat.get("learned_core_passives") or []}
    learned_skills = {_int(x) for x in (combat.get("learned_skills") or {})}
    learned_support = {_int(x) for x in (combat.get("learned_support_skills") or {})}

    core_slots = _by_int(combat.get("core_passive_slots"))
    configs = _by_int(combat.get("core_passive_skill_configs"))

    slot_rows = []
    installed_ids = set()
    for key, slot in sorted(core_slots.items(), key=lambda item: _sort_key(core_slots, item[0], "slot_index")):
        slot = slot if isinstance(slot, dict) else {}
        core_id = _int(slot.get("core_passive_id"))
        if core_id:
            installed_ids.add(core_id)
        cells = []
        config = configs.get(core_id) if core_id else None
        if isinstance(config, dict):
            for cell_key, cell in sorted(config.items(),
                                         key=lambda item: _sort_key(config, item[0], "slot_index")):
                cell = cell if isinstance(cell, dict) else {}
                skill_id = _int(cell.get("skill_id"))
                art = arts.get(skill_id) or {}
                cells.append({
                    "index": _int(cell.get("slot_index"), _int(cell_key)),
                    "skill_id": skill_id,
                    "name": art.get("name") or "",
                    "element": _int(art.get("element")),
                    "element_name": elements.get(str(_int(art.get("element"))), "待识别"),
                    "tier": _int(art.get("tier")),
                    "tier_name": _tier_name(meta, _int(art.get("tier"))),
                    "empty": not skill_id,
                })
        slot_rows.append({
            "slot": _int(slot.get("slot_index"), _int(key)),
            "core_id": core_id,
            "name": (cores.get(core_id) or {}).get("name") or ("未识别心法" if core_id else ""),
            "element": _int((cores.get(core_id) or {}).get("element")),
            "element_name": elements.get(str(_int((cores.get(core_id) or {}).get("element"))), "待识别"),
            "tier": _int((cores.get(core_id) or {}).get("tier")),
            "tier_name": _tier_name(meta, _int((cores.get(core_id) or {}).get("tier"))),
            "empty": not core_id,
            "cells": cells,
        })

    running_arts = set()
    for core_id in installed_ids:
        config = configs.get(core_id)
        if not isinstance(config, dict):
            continue
        for cell in config.values():
            skill_id = _int((cell or {}).get("skill_id"))
            if skill_id:
                running_arts.add(skill_id)

    bag = model.get("bag") if isinstance(model.get("bag"), dict) else {}
    scrolls = []
    for node in _bag_nodes(bag):
        target_type = _int(node.get("learn_target_type"))
        target_id = _int(node.get("learn_target_id"))
        if not target_type and not target_id:
            continue
        target = arts.get(target_id) if target_type == 1 else cores.get(target_id) if target_type == 2 else None
        learned = (target_id in learned_skills) if target_type == 1 else (target_id in learned_core)
        comprehend = (target or {}).get("comprehend") or {}
        scrolls.append({
            "uid": _int(node.get("uid")),
            "item_id": _int(node.get("item_id")),
            "type": target_type,
            "kind": {1: "功法", 2: "心法"}.get(target_type, "未知卷册（待识别）"),
            "target": target_id,
            "name": (target or {}).get("name") or "未识别物品",
            "known": bool(target),
            "count": _int(node.get("count"), 1),
            "comprehend": _int(node.get("comprehend_value")),
            "limit": _int(comprehend.get("limit")),
            "learned": learned,
        })
    scroll_by_target = {}
    for row in scrolls:
        if not row["learned"]:
            scroll_by_target.setdefault((row["type"], row["target"]), row)

    core_rows = []
    for core_id, core in cores.items():
        in_bag = scroll_by_target.get((2, core_id))
        if core_id in installed_ids:
            state = "已运转"
        elif core_id in learned_core:
            state = "已学会未运转"
        elif in_bag:
            state = "卷册在包"
        else:
            state = "特殊" if _core_source(core) == "特殊" else "尚未获得"
        core_rows.append({**core, **{
            "element_name": elements.get(str(core.get("element")), "待识别"),
            "tier_name": _tier_name(meta, _int(core.get("tier"))),
            "sect_name": (sects.get(str(core.get("sect"))) or {}).get("name") or ("通用" if not core.get("sect") else "待识别"),
            "state": state,
            "source": _core_source(core),
            "in_bag": bool(in_bag),
            "bag": in_bag,
            "init_arts": [dict(arts.get(skill_id) or {"id": skill_id, "name": "未识别功法", "book": 0})
                          for skill_id in core.get("init") or []],
            "same_name": [],
        }})
    core_by_id = {row["id"]: row for row in core_rows}
    name_groups = {}
    for row in core_rows:
        name_groups.setdefault(row.get("name"), []).append(row)
    for rows in name_groups.values():
        if len(rows) > 1:
            for row in rows:
                row["same_name"] = [{"id": other["id"], "tier": other["tier"],
                                     "tier_name": other["tier_name"], "desc": other.get("desc")}
                                    for other in rows if other["id"] != row["id"]]
    core_rows.sort(key=lambda row: (STATE_ORDER.get(row["state"], 9), _int(row.get("sect")),
                                    _int(row.get("tier")), _int(row.get("id"))))

    art_rows = []
    for art_id, art in arts.items():
        if art_id in running_arts:
            state = "已运转"
        elif art_id in learned_skills:
            state = "已学会未运转"
        elif (1, art_id) in scroll_by_target:
            state = "卷册在包"
        else:
            state = "尚未获得"
        owners = init_of.get(art_id) or []
        in_bag = scroll_by_target.get((1, art_id))
        art_rows.append({**art, **{
            "element_name": elements.get(str(art.get("element")), "待识别"),
            "tier_name": _tier_name(meta, _int(art.get("tier"))),
            "sect_name": (sects.get(str(art.get("sect"))) or {}).get("name") or "待识别",
            "state": state,
            "source": _art_source(art, owners),
            "init_of": [{"id": cid, "name": (cores.get(cid) or {}).get("name") or "未识别心法"}
                        for cid in owners],
            "in_bag": bool(in_bag),
            "bag": in_bag,
        }})
    art_rows.sort(key=lambda row: (STATE_ORDER.get(row["state"], 9), _int(row.get("sect")),
                                   _int(row.get("tier")), _int(row.get("id"))))
    art_by_id = {row["id"]: row for row in art_rows}

    support_slots = _by_int(combat.get("support_skill_slots"))
    support_capacity = len(support_slots)
    installed_support = set()
    support_rows = []
    for key, slot in sorted(support_slots.items(), key=lambda item: _sort_key(support_slots, item[0], "slot_index")):
        slot = slot if isinstance(slot, dict) else {}
        skill_id = _int(slot.get("skill_id"))
        if skill_id:
            installed_support.add(skill_id)
        item = resonance_meta.get(skill_id) or {}
        support_rows.append({
            "slot": _int(slot.get("slot_index"), _int(key)),
            "skill_id": skill_id,
            "name": item.get("name") or "",
            "element": _int(item.get("element")),
            "element_name": elements.get(str(_int(item.get("element"))), "待识别"),
            "empty": not skill_id,
        })

    resonance_realms_raw = combat.get("resonance_skill_realms")
    realm_dict_present = isinstance(resonance_realms_raw, dict)
    resonance_realms = _by_int(resonance_realms_raw)
    ordered_layers = [_int(x) for x in meta.get("ordered_layers") or []]
    layer_rank = {lid: index for index, lid in enumerate(ordered_layers)}
    layer_phase_name = meta.get("layer_phase_name") or {}
    layer_realm = meta.get("layer_realm") or {}
    rule_index, has_dual_rules = _dual_rule_index(meta)
    npc_by_id = _npc_index(obj, model)
    player_layer = _int(combat.get("cultivate_layer_id"))

    resonance_rows = []
    for skill_id, item in resonance_meta.items():
        learned = skill_id in learned_support
        installed = skill_id in installed_support
        state = "已运转" if installed else "已学会未运转" if learned else "尚未获得"
        res_state = "已装备" if installed else "已学未装" if learned else "尚未获得"

        # 对齐 CombatModel.ResolveSupportSkillDisplayRealm：已学优先取 resonance_skill_realms 有效大境界，
        # 缺失时回退归属 NPC 当前大境界桶；未学不伪造境界（显示「—」），另算当前双修激活可得初始境界。
        realm = None
        if learned:
            rv = _int(resonance_realms.get(skill_id), 0)
            if rv > 0 and str(rv) in realms:
                realm = rv
        npc_layer, npc_layer_name = None, ""
        dual_check = None
        owner_npc_id = _int(item.get("npc"))
        if item.get("source") == "npc" and owner_npc_id:
            rec = npc_by_id.get(owner_npc_id)
            npc_layer = _npc_current_layer(rec, (item.get("owner") or {}).get("prop_layer"), layer_rank)
            npc_layer_name = layer_phase_name.get(str(npc_layer), "") if npc_layer is not None else ""
            if learned and realm is None and npc_layer is not None:
                bucket = _int(layer_realm.get(str(npc_layer)), 0)
                if bucket > 0 and str(bucket) in realms:
                    realm = bucket
            if not learned:
                dual_check = _dual_check(item, rec, player_layer, layer_rank, layer_phase_name,
                                         rule_index, has_dual_rules)
        if learned and realm is None:
            tier_v = _int(item.get("tier"))
            if tier_v > 0 and str(tier_v) in realms:
                realm = tier_v
        realm_name = realms.get(str(realm), "") if realm is not None else ""

        init_bucket = _int(layer_realm.get(str(npc_layer)), 0) if npc_layer is not None else 0
        initial_realm_name = realms.get(str(init_bucket), "") if init_bucket > 0 and str(init_bucket) in realms else ""

        trait_rows = []
        for tr in item.get("traits") or []:
            if not isinstance(tr, dict):
                continue
            ul = _int(tr.get("unlock_layer"))
            unlocked = None
            if npc_layer is not None and npc_layer in layer_rank and ul in layer_rank:
                unlocked = layer_rank[npc_layer] >= layer_rank[ul]
            trait_rows.append({**tr, "unlocked": unlocked})

        resonance_rows.append({**item, **{
            "element_name": elements.get(str(item.get("element")), "待识别"),
            "tier_name": item.get("tier_name") or _tier_name(meta, _int(item.get("tier"))),
            "state": state,
            "res_state": res_state,
            "learned": learned,
            "installed": installed,
            "realm": realm,
            "realm_name": realm_name,
            "realm_recorded": realm_dict_present,
            "npc_layer": npc_layer,
            "npc_layer_name": npc_layer_name,
            "initial_realm_name": initial_realm_name,
            "traits": trait_rows,
            "traits_unlocked": sum(1 for t in trait_rows if t["unlocked"] is True),
            "dual_check": dual_check,
        }})

    def _res_sort_key(row):
        if row["learned"] and not row["installed"]:
            group = (0, 0)
        elif not row["learned"]:
            st = (row.get("dual_check") or {}).get("status")
            sub = 0 if st == "ready" else 1 if st == "check_intimacy" else (3 if row["source"] == "unopened" else 2)
            group = (1, sub)
        else:
            group = (2, 0)
        return group + (_int(row.get("tier")), _int(row.get("id")))

    resonance_rows.sort(key=_res_sort_key)

    character = {
        "name": model.get("playerName") or "",
        "sect_id": _int(model.get("current_sect_id")),
        "sect_name": (sects.get(str(_int(model.get("current_sect_id")))) or {}).get("name") or "未入宗门",
        "layer": _int(combat.get("cultivate_layer_id")),
    }
    layer_info = layers.get(str(character["layer"])) or {}
    character["realm"] = phases.get(str(layer_info.get("phase"))) or "待识别"
    character["layer_index"] = _int(layer_info.get("layer"))
    character["spirit"] = [
        {"element": _int(key), "name": elements.get(str(_int(key)), "待识别"), "point": _int(value)}
        for key, value in sorted((soul.get("spirit_root_point_map") or {}).items(),
                                 key=lambda item: _int(item[0]))
    ]

    diagnosis = []

    def add(rule, level, text, target):
        diagnosis.append({"id": rule, "level": level, "level_name": LEVEL_NAME.get(level, level),
                          "text": text, "target": target})

    capacity = len(core_slots)
    if capacity and len(installed_ids) < capacity:
        add("R01", "high", "还有 %d 个心法槽空着" % (capacity - len(installed_ids)),
            {"kind": "core_slots", "id": 0})

    idle_cores = [row for row in core_rows if row["state"] == "已学会未运转"]
    if idle_cores:
        names = "、".join("「%s」" % row["name"] for row in idle_cores[:2])
        more = "等 %d 本" % len(idle_cores) if len(idle_cores) > 2 else ""
        suffix = "（槽位已满，需要替换）" if capacity and len(installed_ids) >= capacity else ""
        add("R02", "mid", "%s%s已学但没装槽%s" % (names, more, suffix),
            {"kind": "core", "id": idle_cores[0]["id"]})

    for row in slot_rows:
        core_id = row["core_id"]
        if not core_id or core_id not in cores:
            continue
        empty = [_int(cell.get("index")) + 1 for cell in row["cells"] if cell.get("empty")]
        if empty:
            add("R03", "mid", "「%s」第 %s 格功法空着" % (row["name"], "、".join(str(x) for x in empty)),
                {"kind": "core", "id": core_id})

    idle_arts = [row for row in art_rows if row["state"] == "已学会未运转"]
    if idle_arts:
        names = "、".join("「%s」" % row["name"] for row in idle_arts[:2])
        more = "等 %d 本" % len(idle_arts) if len(idle_arts) > 2 else ""
        add("R04", "mid", "%s%s功法已学但没运转" % (names, more),
            {"kind": "art", "id": idle_arts[0]["id"]})

    for row in slot_rows:
        core = cores.get(row["core_id"]) or {}
        if not row["core_id"]:
            continue
        core_element = _int(core.get("element"))
        core_tier = _int(core.get("tier"))
        for cell in row["cells"]:
            art = arts.get(cell["skill_id"]) or {}
            if not art:
                continue
            if core_element and _int(art.get("element")) != core_element:
                add("R05", "high", "「%s」是%s系，装在%s系心法「%s」上" % (
                    art.get("name"), elements.get(str(_int(art.get("element"))), "待识别"),
                    elements.get(str(core_element)), core.get("name")),
                    {"kind": "art", "id": cell["skill_id"]})
            if not tier_compatible(core, art):
                art_tier_name = _tier_name(meta, _int(art.get("tier"))) or "未识别境界"
                core_tier_name = _tier_name(meta, core_tier) or "未识别境界"
                if core_tier and _int(art.get("tier")) > core_tier:
                    text = "「%s」是%s功法，高于心法「%s」的%s，游戏装配判定境界过高" % (
                        art.get("name"), art_tier_name, core.get("name"), core_tier_name)
                else:
                    text = "「%s」是%s功法，心法「%s」是%s，低档位功法不符合该心法档位要求" % (
                        art.get("name"), art_tier_name, core.get("name"), core_tier_name)
                add("R06", "high", text, {"kind": "art", "id": cell["skill_id"]})
            sc = series_compatible(core, art, meta.get("exclusive_series"))
            if sc is False:
                add("R14", "high", "「%s」与心法「%s」的专属系列不兼容，游戏装配判定系列不符" % (
                    art.get("name") or "未识别功法", core.get("name") or "未识别心法"),
                    {"kind": "art", "id": cell["skill_id"]})

    element_count = {}
    for row in slot_rows:
        if row["core_id"] and row["element"]:
            element_count[row["element"]] = element_count.get(row["element"], 0) + 1
    # 对齐 CombatModel.HasCorePassiveConflict：非零 element 相同即判定心法冲突。
    crowded = [(el, count) for el, count in sorted(element_count.items()) if count > 1]
    if crowded:
        detail = "、".join("%s系 %d 本" % (elements.get(str(el)) or "未识别属性", count)
                           for el, count in crowded)
        add("R07", "mid", "同元素心法冲突：%s，游戏装配判定同系冲突" % detail,
            {"kind": "core_slots", "id": 0})

    for core_id in sorted(installed_ids):
        core = cores.get(core_id) or {}
        for row in core_rows:
            if row["name"] != core.get("name") or _int(row.get("tier")) <= _int(core.get("tier")):
                continue
            if row["id"] in learned_core:
                add("R08", "mid", "有%s版「%s」可换（已学）" % (row["tier_name"], row["name"]),
                    {"kind": "core", "id": core_id})
                break

    if scrolls:
        pending = [row for row in scrolls if not row["learned"]]
        if pending:
            first = pending[0]
            progress = "%s/%s" % (first["comprehend"], first["limit"] or "?")
            add("R09", "low", "有 %d 本卷册没参悟（%s %s）" % (len(pending), first["name"], progress),
                {"kind": "bag", "id": first["uid"]})

    learned_not_installed = [row for row in resonance_rows
                             if row["learned"] and not row["installed"]]
    if support_capacity and (len(installed_support) < support_capacity or learned_not_installed):
        text = "共鸣技能 %d/%d" % (len(installed_support), support_capacity)
        if learned_not_installed:
            text += "，已学「%s」未装" % learned_not_installed[0]["name"]
            if len(installed_support) >= support_capacity:
                text += "（共鸣槽已满）"
        add("R10", "mid", text, {"kind": "resonance_slots", "id": 0})

    no_source = [row for row in art_rows if row["source"] == "未开放"]
    unopened = [row for row in resonance_rows if row["source"] == "unopened"]
    if no_source or unopened:
        parts = []
        target = None
        if no_source:
            names = "、".join("「%s」" % row["name"] for row in no_source[:2])
            more = "等 %d 本" % len(no_source) if len(no_source) > 2 else ""
            parts.append("%s%s功法来源未开放" % (names, more))
            target = {"kind": "art", "id": no_source[0]["id"]}
        if unopened:
            parts.append("%d 个共鸣技能当前版本未开放获取" % len(unopened))
            target = target or {"kind": "resonance", "id": unopened[0]["id"]}
        add("R11", "info", "；".join(parts), target)

    ready_res = [row for row in resonance_rows
                 if not row["learned"] and (row.get("dual_check") or {}).get("status") == "ready"]
    if ready_res:
        names = "、".join("「%s」" % row["name"] for row in ready_res[:3])
        text = ("%s等 %d 个共鸣" % (names, len(ready_res))) if len(ready_res) > 3 else names
        add("R13", "low", "%s已满足双修好感与层差条件，可找对应角色双修解锁" % text,
            {"kind": "resonance", "id": ready_res[0]["id"]})

    warnings = [item for item in (meta.get("warnings") or [])
                if not str(item).startswith("说明：")]
    if warnings:
        add("R12", "warn", "有 %d 条配置未识别或缺失，已保留条目：%s" % (
            len(warnings), warnings[0]), {"kind": "warning", "id": 0})

    diagnosis.sort(key=lambda item: (LEVEL_ORDER.get(item["level"], 9), item["id"]))
    art_running = sum(1 for row in art_rows if row["state"] == "已运转")
    art_learned = sum(1 for row in art_rows if row["state"] in ("已运转", "已学会未运转"))
    core_learned = sum(1 for row in core_rows if row["state"] in ("已运转", "已学会未运转"))
    stats = {
        "core_used": len(installed_ids), "core_total": capacity,
        "core_learned": core_learned,
        "art_used": art_running, "art_total": art_learned,
        "resonance_used": len(installed_support), "resonance_total": support_capacity,
        "issues": len(diagnosis),
    }
    result = {
        "character": character,
        "equip": {"sect": sects.get(str(character["sect_id"])) or {}, "realm": character["realm"],
                  "layer": character["layer"], "layer_index": character["layer_index"],
                  "spirit": character["spirit"], "slots": slot_rows,
                  "support_slots": support_rows, "support_recorded": bool(support_capacity)},
        "core_passives": core_rows,
        "arts": art_rows,
        "resonance": resonance_rows,
        "bags": sorted(scrolls, key=lambda row: (row["learned"], row["kind"], row["target"])),
        "diagnosis": diagnosis,
        "stats": stats,
        "limits": meta.get("limits") or {},
        "exclusive_series": meta.get("exclusive_series") or [],
    }
    result.update(build_plans(result, meta))
    return result


def meta(metadata):
    empty = {"core_passives": [], "arts": [], "resonance": [], "sects": [], "intimacy": [],
             "elements": {"0": "无"}, "realms": {}, "phases": {}, "tier_phase": {},
             "layers": {}, "names": {"npc": {}, "item": {}},
             "limits": {}, "exclusive_series": [],
             "stats": {"core": 0, "arts": 0, "resonance": 0, "books": 0, "excluded": []},
             "warnings": []}
    data = metadata.get("martial")
    return data if isinstance(data, dict) else empty


def enrich(module, meta_obj, state=None):
    target = module.get("rows") if isinstance(module.get("rows"), dict) else module
    target["sects"] = meta_obj.get("sects") or []
    target["intimacy"] = meta_obj.get("intimacy") or []
    target["elements"] = meta_obj.get("elements") or {"0": "无"}
    target["realms"] = meta_obj.get("realms") or {}
    target["phases"] = meta_obj.get("phases") or {}
    target["tier_phase"] = meta_obj.get("tier_phase") or {}
    target["layers"] = meta_obj.get("layers") or {}
    target["limits"] = meta_obj.get("limits") or target.get("limits") or {}
    target["exclusive_series"] = meta_obj.get("exclusive_series") or target.get("exclusive_series") or []
    target["names"] = meta_obj.get("names") or {"npc": {}, "item": {}}
    target["catalog_stats"] = meta_obj.get("stats") or {}
    target["warnings"] = list(meta_obj.get("warnings") or [])
    return module


def summary(module):
    rows = module.get("rows") if isinstance(module.get("rows"), dict) else module
    stats = rows.get("stats") or {}
    issues = rows.get("diagnosis") or []
    if not rows.get("core_passives"):
        return "心法与功法：暂无可用配置"
    return "心法与功法：心法 %d/%d，功法 %d/%d，共鸣 %d/%d，体检 %d 条" % (
        stats.get("core_used", 0), stats.get("core_total", 0),
        stats.get("art_used", 0), stats.get("art_total", 0),
        stats.get("resonance_used", 0), stats.get("resonance_total", 0), len(issues))


scan = scan_martial
