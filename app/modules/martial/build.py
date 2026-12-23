# -*- coding: utf-8 -*-
"""心法与功法：配置表 → 模块快照。

只做「配装体检 + 获取路线」需要的字段，不复制全量配置；
所有维度（门派、元素、境界、档位、槽位、价格）都从表里派生，视图不写死。
"""
import json
import re

from meta_update import SCHEMA, _clip, _int, _plain, _rows, _text, build_realms

DESC_LIMIT = 300
SIZE_LIMIT = 800 * 1024


def _element_map(tables):
    out = {}
    for row in _rows(tables.get("tbelement")):
        if isinstance(row, dict) and row.get("id") is not None:
            out[str(row["id"])] = _text(row.get("element_name")) or ("未识别属性")
    out["0"] = "无"
    return out


def _realm_maps(tables):
    """返回 (境界名 map, 境界层起点 → 境界名, 境界层 id → 层信息)。"""
    realms, phases, layers = build_realms(tables), {}, {}
    for row in _rows(tables.get("tbcultivaterealm")):
        if not isinstance(row, dict) or row.get("id") is None:
            continue
        name = realms.get(str(row["id"])) or "未识别境界"
        for phase in row.get("phases") or []:
            phase = _int(phase)
            if phase:
                phases[str(phase)] = name
    for row in _rows(tables.get("tbcultivatelayer")):
        if isinstance(row, dict) and row.get("id") is not None:
            layers[str(row["id"])] = {"phase": _int(row.get("phase")),
                                      "layer": _int(row.get("layer"))}
    return realms, phases, layers


def _tier_phase(tables):
    """功法境界（skill_tier）→ 该境界的起始层号。"""
    out = {}
    for row in _rows(tables.get("tbcultivaterealm")):
        if not isinstance(row, dict) or row.get("id") is None:
            continue
        starts = [_int(x) for x in row.get("phases") or [] if _int(x)]
        if starts:
            out[_int(row["id"])] = min(starts)
    return out


def _stack_info(raw):
    """从「当前<..>剑气</color>：{0}/{1}层」提取资源名与单位。"""
    text = _plain(raw)
    if not text:
        return "", "层"
    index = text.find("{0}")
    prefix = text[:index] if index >= 0 else text
    prefix = re.sub(r"^(当前|目标)", "", prefix).strip(" ：:，,。;；")
    unit = "%" if "%" in text else ("点" if "点" in text else "层")
    return prefix, unit


def build(tables):
    warnings = []

    npc_names = {}
    for row in _rows(tables.get("tbnpcbasecfg")):
        if isinstance(row, dict) and row.get("id") is not None:
            name = _text(row.get("npcName")) or _text(row.get("npcTitle"))
            if name:
                npc_names[str(row["id"])] = name

    def npc_name(npc_id):
        return npc_names.get(str(npc_id)) or "未识别角色"

    # 对齐 GameItemTipProvider.CollectSourceRoutes：剔除 is_hide 路线并去重名称。
    route_text = {}
    for row in _rows(tables.get("tbsourceroute")):
        if isinstance(row, dict) and row.get("id") is not None and not _int(row.get("is_hide")):
            text = _text(row.get("des")).strip()
            if text:
                route_text[_int(row["id"])] = text

    item_names, item_prices, item_routes = {}, {}, {}
    for row in _rows(tables.get("tbitem")):
        if isinstance(row, dict) and row.get("id") is not None:
            key = str(row["id"])
            item_names[key] = _text(row.get("itemName")) or ("未识别物品")
            item_prices[key] = _int(row.get("price"))
            routes = []
            for rid in row.get("sourceRoutes") or []:
                text = route_text.get(_int(rid))
                if text and text not in routes:
                    routes.append(text)
            item_routes[key] = routes

    limits = {"core": 0, "core_art": 0, "resonance": 0}
    for row in _rows(tables.get("tbcombatconstants")):
        if isinstance(row, dict):
            limits = {"core": _int(row.get("CorePassiveSlotCount")),
                      "core_art": _int(row.get("CorePassiveSkillSlotCount")),
                      "resonance": _int(row.get("SupportSkillSlotCount"))}
            break

    shops = {}
    for rule in _rows(tables.get("tbnpcbagrule")):
        if not isinstance(rule, dict):
            continue
        npc_id = rule.get("npcId")
        for entry in rule.get("supplyItemList") or []:
            item_id = _int(entry.get("itemId") if isinstance(entry, dict) else entry)
            if not item_id:
                continue
            bucket = shops.setdefault(str(item_id), [])
            if not any(item["npc"] == npc_id for item in bucket):
                bucket.append({"npc": npc_id, "name": npc_name(npc_id)})

    skills = {_int(row.get("id")): row for row in _rows(tables.get("tbskill"))
              if isinstance(row, dict)}
    levels = {_int(row.get("id")): row for row in _rows(tables.get("tbskilllevel"))
              if isinstance(row, dict)}
    skill_levels = {}
    for row in _rows(tables.get("tbskilllevel")):
        if isinstance(row, dict) and row.get("id") is not None:
            skill_levels.setdefault((_int(row.get("id")), _int(row.get("level"))), row)

    def level_row(skill_id, skill):
        # 对齐 Skill.TryGetInitialLevel：优先 skill.levels 内有效初始档，而非同 id 最后一条等级行。
        for lv in (skill or {}).get("levels") or []:
            lv = _int(lv)
            if lv > 0 and (skill_id, lv) in skill_levels:
                return skill_levels[(skill_id, lv)]
        return skill_levels.get((skill_id, 1)) or levels.get(skill_id) or {}

    def tier_item(skill_id):
        skill_id = _int(skill_id)
        skill = skills.get(skill_id) or {}
        desc = _plain(level_row(skill_id, skill).get("des")) or _plain(skill.get("des"))
        return {"need": 0, "skill": skill_id, "name": _text(skill.get("name")),
                "desc": _clip(desc, DESC_LIMIT)}

    realms, phases, layers = _realm_maps(tables)
    tier_phase = _tier_phase(tables)

    elements = _element_map(tables)

    sects = []
    for row in _rows(tables.get("tbsect")):
        if not isinstance(row, dict) or row.get("id") is None:
            continue
        sect_id = _int(row["id"])
        sects.append({
            "id": sect_id,
            "name": _text(row.get("sectName")) or "未识别门派",
            "short": _text(row.get("short_name")),
            "elements": [_int(x) for x in row.get("element_ids") or [] if _int(x)],
            "open": bool(row.get("show_in_overview")),
            "join_realm": _int(row.get("join_realm_id")),
        })
    sects.sort(key=lambda item: (not item["open"], item["id"]))

    intimacy = []
    for row in _rows(tables.get("tbnpcintimacy")):
        if isinstance(row, dict) and row.get("intimacyRequirement") is not None:
            intimacy.append({"need": _int(row.get("intimacyRequirement")),
                             "name": _text(row.get("intimacyName"))})
    intimacy.sort(key=lambda item: item["need"])

    learn = {}
    for row in _rows(tables.get("tbminigamelearngongfa")):
        if not isinstance(row, dict):
            continue
        target_type, target_id = _int(row.get("target_type")), _int(row.get("target_id"))
        if target_type and target_id:
            learn[(target_type, target_id)] = {
                "time": _int(row.get("time_consuming")),
                "limit": _int(row.get("comprehend_value_limit")),
            }

    core_teach = {_int(row.get("id")): row for row in _rows(tables.get("tbpassiveskillteachguide"))
                  if isinstance(row, dict)}
    art_teach = {_int(row.get("id")): row for row in _rows(tables.get("tbskillteachguide"))
                 if isinstance(row, dict)}

    def teach_of(row, visible_key=None):
        if not row:
            return None
        out = {"realm": _int(row.get("consult_required_realm")),
               "affinity": _int(row.get("consult_affinity_required")),
               "cost": _int(row.get("consult_affinity_cost"))}
        if visible_key:
            out["visible"] = bool(row.get(visible_key))
        return out

    raw_cores = [row for row in _rows(tables.get("tbpassiveskill"))
                 if isinstance(row, dict) and _int(row.get("ability_kind")) == 5]
    # 对齐 CombatModel.IsExclusiveSectSeries：专属系列 id 对应同名 companion_id 的心法。
    non_zero_elements = {_int(k) for k in elements if _int(k) != 0}
    exclusive_series = sorted({
        _int(row.get("id")) for row in raw_cores
        if _int(row.get("id")) > 1
        and _int(row.get("companion_id")) == _int(row.get("id"))
        and (not non_zero_elements or _int(row.get("element")) in non_zero_elements)
    })
    groups = {}
    for row in raw_cores:
        key = (_text(row.get("name")), _int(row.get("skill_tier")), _int(row.get("sect_id")))
        groups.setdefault(key, []).append(row)
    kept, excluded = [], []
    for rows in groups.values():
        rows.sort(key=lambda row: (bool(row.get("sub_passives")),
                                   _int(row.get("item_id")) != 0,
                                   _int(row.get("id"))), reverse=True)
        kept.append(rows[0])
        for extra in rows[1:]:
            excluded.append({"name": _text(extra.get("name")) or "未识别心法",
                             "reason": "同名同境界重复，且缺少真意档位/卷册"})
    kept.sort(key=lambda row: (_int(row.get("sect_id")), _int(row.get("skill_tier")),
                               _int(row.get("id"))))

    book_ids, core_passives = set(), []
    for row in kept:
        core_id = _int(row.get("id"))
        book = _int(row.get("item_id"))
        stack, unit = _stack_info(row.get("text_skillBuff_stack"))
        if not stack:
            warnings.append("心法「%s」的层数资源名未识别" % (_text(row.get("name")) or "未识别心法"))
        tiers = []
        for sub in row.get("sub_passives") or []:
            if not isinstance(sub, dict):
                continue
            item = tier_item(sub.get("skill_id"))
            item["need"] = _int(sub.get("element_count"))
            # MindMethodSubPassive.element_id：真意档位按该元素的灵根点解锁，非 core.unit 战斗层数。
            item["element"] = _int(sub.get("element_id")) or _int(row.get("element"))
            if not item["name"]:
                warnings.append("有真意技能缺少名称配置")
            tiers.append(item)
        tiers.sort(key=lambda item: (item["need"], item["skill"]))
        if book:
            book_ids.add(book)
        core_passives.append({
            "id": core_id,
            "name": _text(row.get("name")) or "未识别心法",
            "element": _int(row.get("element")),
            "tier": _int(row.get("skill_tier")),
            "sect": _int(row.get("sect_id")),
            "companion": _int(row.get("companion_id")),
            # 对齐 CombatModel.GetCorePassiveSkillSlotCount：取全局常量与心法自身格数的较大值。
            "slots": max(limits["core_art"], _int(row.get("skill_slot_count"))),
            "book": book,
            "price": item_prices.get(str(book), 0) if book else 0,
            "routes": list(item_routes.get(str(book), [])) if book else [],
            "stack": stack,
            "unit": unit,
            "init": [_int(x) for x in row.get("init_skills") or [] if _int(x)],
            "tiers": tiers,
            "teach": teach_of(core_teach.get(core_id)),
            "comprehend": learn.get((2, core_id)),
            "desc": _clip(_plain(row.get("des")), DESC_LIMIT),
            "shops": shops.get(str(book), []) if book else [],
        })
    if not core_passives:
        raise ValueError("心法配置为空（tbpassiveskill ability_kind=5）")

    arts = []
    for row in _rows(tables.get("tbskill")):
        if not isinstance(row, dict) or _int(row.get("ability_kind")) != 2 or not row.get("sect_id"):
            continue
        art_id, book = _int(row.get("id")), _int(row.get("item_id"))
        desc = _plain(level_row(art_id, row).get("des")) or _plain(row.get("des"))
        if book:
            book_ids.add(book)
        arts.append({
            "id": art_id,
            "name": _text(row.get("name")) or "未识别功法",
            "element": _int(row.get("element")),
            "tier": _int(row.get("skill_tier")),
            "sect": _int(row.get("sect_id")),
            "companion": _int(row.get("companion_id")),
            "book": book,
            "price": item_prices.get(str(book), 0) if book else 0,
            "routes": list(item_routes.get(str(book), [])) if book else [],
            "teach": teach_of(art_teach.get(art_id), "consult_visible"),
            "comprehend": learn.get((1, art_id)),
            "desc": _clip(desc, DESC_LIMIT),
            "costs": [{"type": _int(c.get("type")), "value": _int(c.get("value"))}
                      for c in row.get("costs") or [] if isinstance(c, dict)],
            "grade": row.get("skill_grade_correction") or 0,
            "shops": shops.get(str(book), []) if book else [],
        })
    if not arts:
        raise ValueError("功法配置为空（tbskill ability_kind=2 且 sect_id 非空）")
    # 注：tbsectintroskill 的 is_mystery 在游戏代码里对应总览页隐藏真名的「？？？」占位
    # （SECT_COMMON_MYSTERY_NAME_WIDE），并非功法固有属性，不用于秘传标记。

    # 共鸣技能（ability_kind=3）：归属严格按官方 CombatModel.IsResonanceSkill /
    # TryResolveOwnerNpcId / TryActivateResonanceSkill 口径读取 tbnpcbasecfg.resonance_skill_id。
    # 双修激活本身不校验玩家境界或词条解锁层；119x 的 resonance_unlock_layer_id 是
    # 共鸣词条（ResonanceSkillTraitResolver.EnumerateTraits）的解锁层条件。
    resonance_rows = [row for row in _rows(tables.get("tbskill"))
                      if isinstance(row, dict) and _int(row.get("ability_kind")) == 3]
    resonance_ids = {_int(row.get("id")) for row in resonance_rows}

    phase_rows = {_int(row.get("id")): row for row in _rows(tables.get("tbcultivatephase"))
                  if isinstance(row, dict) and row.get("id") is not None}
    phase_fallback_realm = {}
    for row in _rows(tables.get("tbcultivaterealm")):
        if isinstance(row, dict) and row.get("id") is not None:
            for ph in row.get("phases") or []:
                phase_fallback_realm.setdefault(_int(ph), _int(row.get("id")))

    # 对齐 CultivateLayerNameUtils.CompareProgress：按 (phase.realm, phase, layer, id) 升序，
    # 剔除 id=0 的默认层（IsDefaultLayerId），列表下标即进度排名。
    layer_sort_rows = []
    layer_phase_name, layer_realm = {}, {}
    for row in _rows(tables.get("tbcultivatelayer")):
        if not isinstance(row, dict) or row.get("id") is None:
            continue
        lid = _int(row.get("id"))
        pid = _int(row.get("phase"))
        prow = phase_rows.get(pid) or {}
        realm_id = _int(prow.get("realm")) or phase_fallback_realm.get(pid, 0)
        pname = _text(prow.get("phase_name")) or realms.get(str(realm_id), "")
        layer_phase_name[str(lid)] = pname
        layer_realm[str(lid)] = realm_id
        if lid:
            layer_sort_rows.append((realm_id, pid, _int(row.get("layer")), lid))
    layer_sort_rows.sort()
    ordered_layers = [item[3] for item in layer_sort_rows]
    layer_rank = {lid: index for index, lid in enumerate(ordered_layers)}

    traits_by_npc = {}
    for row in _rows(tables.get("tbskill")):
        if not isinstance(row, dict):
            continue
        res_npc = _int(row.get("resonance_npc_id"))
        unlock_layer = _int(row.get("resonance_unlock_layer_id"))
        if not res_npc or not unlock_layer:
            continue
        tid = _int(row.get("id"))
        lrow = level_row(tid, row)
        desc = _plain(lrow.get("des")) or _plain(row.get("des"))
        traits_by_npc.setdefault(res_npc, []).append({
            "id": tid,
            "name": _text(row.get("name")) or "未识别词条",
            "desc": _clip(desc, DESC_LIMIT),
            "unlock_layer": unlock_layer,
            "unlock_name": layer_phase_name.get(str(unlock_layer)) or "",
        })
    for rows in traits_by_npc.values():
        rows.sort(key=lambda item: (layer_rank.get(item["unlock_layer"], len(ordered_layers) + 1),
                                   item["id"]))

    owner_by_skill, ambiguous_owners = {}, 0
    for row in _rows(tables.get("tbnpcbasecfg")):
        if not isinstance(row, dict) or row.get("id") is None:
            continue
        rsid = _int(row.get("resonance_skill_id"))
        if not rsid or rsid not in resonance_ids:
            continue
        if rsid in owner_by_skill:
            if owner_by_skill[rsid]["id"] != _int(row.get("id")):
                ambiguous_owners += 1
            continue
        nid = _int(row.get("id"))
        owner_by_skill[rsid] = {
            "id": nid,
            "name": npc_names.get(str(nid)) or "未识别角色",
            "gender": _int(row.get("gender")),
            "personality": _int(row.get("propPersonality")),
            "prop_layer": _int(row.get("propLayerId")),
        }
    if ambiguous_owners:
        warnings.append("说明：%d 个共鸣技能配置了多个归属角色，已按官方口径取配置顺序首位" % ambiguous_owners)

    dual_rules = []
    for row in _rows(tables.get("tbdualcultivateconsentrule")):
        if not isinstance(row, dict):
            continue
        dual_rules.append({
            "npc": _int(row.get("npc_id")),
            "personality": _int(row.get("personality_id")),
            "required_gender": _int(row.get("required_gender")),
            "min_intimacy": _int(row.get("min_intimacy")),
            "personality_temp": _int(row.get("personality_temp_intimacy")),
            "max_layer_diff": _int(row.get("max_layer_diff")),
            "enabled": bool(row.get("enabled")),
        })
    if not dual_rules:
        warnings.append("说明：未读取到双修同意规则表，共鸣卡片将只显示基础双修说明")

    resonance = []
    for row in resonance_rows:
        skill_id = _int(row.get("id"))
        tier = _int(row.get("skill_tier"))
        owner = owner_by_skill.get(skill_id)
        lrow = level_row(skill_id, row)
        start_phase = tier_phase.get(tier)
        tier_name = (phases.get(str(start_phase)) if start_phase else None) or phases.get(str(tier)) or ""
        item = {
            "id": skill_id,
            "name": _text(row.get("name")) or "未识别共鸣技能",
            "element": _int(row.get("element")),
            "tier": tier,
            "tier_name": tier_name,
            "desc": _clip(_plain(lrow.get("des")) or _plain(row.get("des")), DESC_LIMIT),
            "source": "npc" if owner else "unopened",
            "npc": owner["id"] if owner else 0,
            "npc_name": owner["name"] if owner else "",
            "owner": ({"gender": owner["gender"], "personality": owner["personality"],
                       "prop_layer": owner["prop_layer"]} if owner else None),
            "traits": traits_by_npc.get(owner["id"], []) if owner else [],
        }
        resonance.append(item)
    resonance.sort(key=lambda item: (item["tier"], item["id"]))
    if not resonance:
        warnings.append("配置里没有找到共鸣功法")

    used_npcs = {}
    for bucket in shops.values():
        for item in bucket:
            used_npcs[str(item["npc"])] = item["name"]
    for item in resonance:
        if item["npc"]:
            used_npcs[str(item["npc"])] = item["npc_name"]

    data = {
        "schema": SCHEMA,
        "elements": elements,
        "realms": realms,
        "phases": phases,
        "tier_phase": {str(key): value for key, value in sorted(tier_phase.items())},
        "layers": layers,
        "limits": limits,
        "exclusive_series": exclusive_series,
        "ordered_layers": ordered_layers,
        "layer_phase_name": layer_phase_name,
        "layer_realm": layer_realm,
        "dual_rules": dual_rules,
        "sects": sects,
        "intimacy": intimacy,
        "core_passives": core_passives,
        "arts": arts,
        "resonance": resonance,
        "names": {
            "npc": {key: used_npcs[key] for key in sorted(used_npcs, key=lambda x: int(x))},
            "item": {str(i): item_names[str(i)] for i in sorted(book_ids)
                     if item_names.get(str(i))},
        },
        "stats": {"core": len(core_passives), "arts": len(arts),
                  "resonance": len(resonance), "books": len(book_ids),
                  "excluded": excluded},
        "warnings": warnings,
    }
    size = len(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    if size > SIZE_LIMIT:
        raise ValueError("心法与功法快照过大：%.1f KB（上限 800 KB）" % (size / 1024.0))
    return data
