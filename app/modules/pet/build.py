# -*- coding: utf-8 -*-
"""灵宠模块：游戏配置表 → 内置快照 pet_meta.json。

所有规则均已对照 2026-12-23 反编译（ISIL）确认：
- 等阶系数：PetBase.RealmSkillFactor(rank)（rank 0..3 分别取 PET_REALM_QI/FOUNDATION/CORE/SOUL_FACTOR，默认 1.0）。
- 被动档位系数：PetBase.TraitFactor()（PetBase.combatGrade 1/2/3 分别取 PET_GRADE_S/SR/SSR_FACTOR，默认 1.0）。
- 化形突破锁定：BattlePetRoster.IsBreakthroughLocked(targetRank==3) 看 PET_NASCENT_SOUL_BREAKTHROUGH_ENABLED；
  BattlePetState.IsEvolved 为 Rank >= 3。
- 御兽被动效果：BattlePetOutGameEffectDomain.ResolvePerks 查询 effectDomain=28（BattlePet 域），
  节点通过 TalentPathModel.HasLearned 判定；数值由 BattlePetOutGameEffectExprContext 中
  11 个方法与 DSL 键一一对应。
- 灵宠派遣：PetDispatchBatch.Rows 过滤 HomeDispatch.kind == 4；词条规则对应 DispatchNeed.Of。
- 灵宠往事：MemoriaBondRecorder.RecordPet 以 source=30 写 tbmemoriabondtype 中 source==30 的类型。
- 灵宠功能解锁：PlayerModel.get_IsBattlePetUnlocked 检查已结契或任务 5630100（PlayerModel.cctor 中 0x55E894）。
"""
import re

from meta_update import _expr_ints, _int, _plain, _rows, _text

SNAPSHOT_SCHEMA = 4

# 来自游戏代码的硬编码机制常量（非配置表维度，附出处；配置值本身运行时从表里读）
_EVOLVED_RANK = 3                      # BattlePetState.get_IsEvolved: Rank >= 3; IsBreakthroughLocked(targetRank == 3)
_BATTLE_PET_EFFECT_DOMAIN = 28         # BattlePetOutGameEffectDomain.ResolvePerks: ForDomain(28)
_MEMORIA_PET_SOURCE = 30               # MemoriaBondRecorder.RecordPet: TryRecord 的 source 参数
_PET_DISPATCH_KIND = 4                 # PetDispatchBatch.Rows / DispatchNeed.Of: HomeDispatch.kind == 4
_TALENT_NODE_SOURCE = 4                # ExploreLevelOutGameEffectSourceType 天赋道途节点来源
_UNLOCK_QUEST_ID = 5630100             # PlayerModel.cctor 静态 TbQuestId（0x55E894）
_DEMAND_COST_RULE_TYPE = 1             # NpcItemDemandTool.TryGetEffectiveIntimacyDeduction: GetRule(1, realmId) 索要
_NPC_INTERACT_EFFECT_DOMAIN = 17       # NpcInteractOutGameEffectDomain.Resolve: ForDomain(17) NPC交互效果域

# PetBase.RealmSkillFactor 的 switch 映射（rank → 常量键；未列出的 rank 代码回退 1.0）
_RANK_FACTOR_KEYS = {
    0: "PET_REALM_QI_FACTOR",
    1: "PET_REALM_FOUNDATION_FACTOR",
    2: "PET_REALM_CORE_FACTOR",
    3: "PET_REALM_SOUL_FACTOR",
}
# PetBase.TraitFactor 的 switch 映射（combatGrade → 常量键）
_GRADE_FACTOR_KEYS = {
    1: "PET_GRADE_S_FACTOR",
    2: "PET_GRADE_SR_FACTOR",
    3: "PET_GRADE_SSR_FACTOR",
}

# BattlePetOutGameEffectExprContext 的 11 个表达式方法对应的 DSL 键名（与 kind 语义对应）
_EFFECT_KEY_MAP = {
    "通用结契消耗减少": ("contract_reduction", True),        # ContractItemReduction(int) → kind 0
    "上阵化形生命加成": ("evolved_health", True),            # EvolvedHealth(int) → kind 1
    "凝灵露消耗降低": ("cult_cost_reduction", True),         # CultivationCost(int) → kind 2
    "突破材料免除概率": ("breakthrough_waiver", True),       # BreakthroughWaiver(int) → kind 3
    "主动伤害加成": ("active_damage", True),                # ActiveDamage(int) → kind 4
    "被动效果加成": ("passive_effect", True),               # PassiveEffect(int) → kind 5
    "兽威阶数": ("beast_might", True),                      # BeastMight(int) → kind 6
    "储物袋格数增加": ("bag_slots", True),                   # DungeonBag(int) → kind 7
    "出战位增加": ("deploy_slots", True),                   # Deployment(int) → kind 8
    "解锁灵宠派遣": ("dispatch_unlock", False),             # UnlockPetExpedition()
    "化形灵宠派遣秘藏": ("dispatch_evo_bonus", False),      # UnlockEvolvedPetExpeditionBonus()
}


def _rows_of(tables, key):
    value = tables.get(key)
    if isinstance(value, dict):
        value = value.get("rows") or value.get("data") or []
    return [row for row in _rows(value) if isinstance(row, dict)]


def _clean_multiline(value):
    """去富文本标签但保留换行和 [x%] 占位符（用于灵技描述）。"""
    text = re.sub(r"<[^>]+>", "", _text(value))
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.strip() for line in text.split("\n")]
    return "\n".join(line for line in lines if line).strip()


def _const_map(tables):
    merged = {}
    for key in sorted(tables):
        if key != "tbconstants" and not key.startswith("tbconstants."):
            continue
        for row in _rows_of(tables, key):
            merged.update(row)
    return merged


def _str_config(tables):
    merged = {}
    for key in sorted(tables):
        if key != "tbstrconfig" and not key.startswith("tbstrconfig."):
            continue
        for row in _rows_of(tables, key):
            for k, v in row.items():
                text = _text(v)
                if text:
                    merged[k] = text
    return merged


def _indexed_dict(rows, key="id"):
    out = {}
    for row in rows:
        value = row.get(key)
        if value is None:
            continue
        out[_int(value)] = row
    return out


def _number_from_field(value):
    """配置里的可空数值/对象字段转 int（0 表示未设置）。"""
    if isinstance(value, dict):
        value = value.get("id", value.get("value"))
    return _int(value)


def _build_spaces(tables):
    raw = {}
    for row in _rows_of(tables, "tbspace"):
        sid = _int(row.get("id"))
        name = _plain(row.get("spaceName"))
        if not sid or not name:
            continue
        father = row.get("fatherSpace")
        if isinstance(father, dict):
            father = father.get("id")
        raw[sid] = (name, _int(father))
    result = {}
    for sid, (name, _father) in raw.items():
        parts, seen, cur = [], set(), sid
        while cur in raw and cur not in seen:
            seen.add(cur)
            nm = raw[cur][0]
            if nm and (not parts or parts[-1] != nm):
                parts.append(nm)
            cur = raw[cur][1]
        parts.reverse()
        # 去掉与末尾相同的祖先同名重复
        clean = []
        for p in parts:
            if not clean or clean[-1] != p:
                clean.append(p)
        result[str(sid)] = {"name": name, "label": "·".join(clean) if clean else name}
    return result


def _extract_pet_effects(exprs):
    """从 ExploreLevelOutGameEffect.effectExprs AST 提取 DSL 键与整数参数。

    结构形如 ["call", {..., "target": ["index", ..., "index": ["string", {"value": KEY}]],
    "arguments": [["int", {"value": N}]]}]，不写死 AST 下标，递归按 tag 取。
    """
    strings, ints = [], []

    def walk(node, in_args=False):
        if isinstance(node, list):
            if len(node) == 2 and isinstance(node[0], str) and isinstance(node[1], dict):
                tag, body = node[0], node[1]
                if tag == "string":
                    strings.append(body.get("value"))
                    return
                if tag == "int":
                    if in_args:
                        ints.append(_int(body.get("value")))
                    return
            for child in node:
                walk(child, in_args)
        elif isinstance(node, dict):
            if "location" in node and len(node) <= 2:
                node = {k: v for k, v in node.items() if k != "location"}
            if isinstance(node.get("arguments"), list):
                for arg in node["arguments"]:
                    walk(arg, True)
            for key, value in node.items():
                if key in ("location", "arguments"):
                    continue
                walk(value, in_args)

    for item in (exprs or []):
        if isinstance(item, dict):
            walk(item.get("func"), False)
            walk(item.get("args"), True)

    effects, unknown = [], []
    seen_keys = []
    for key in strings:
        if key in _EFFECT_KEY_MAP and key not in seen_keys:
            seen_keys.append(key)
    for key in seen_keys:
        kind, has_amount = _EFFECT_KEY_MAP[key]
        effects.append({"kind": kind, "value": (ints[0] if ints else 0) if has_amount else 1})
    for key in strings:
        if key not in _EFFECT_KEY_MAP:
            unknown.append(str(key))
    return effects, unknown


def _extract_demand_discount_pct(exprs):
    """从 NPC交互 命名空间的表达式里提取「索要好感消耗降低」的百分比参数。"""
    key_hits, ints = [], []

    def walk(node, in_args=False):
        if isinstance(node, list):
            if len(node) == 2 and isinstance(node[0], str) and isinstance(node[1], dict):
                tag, body = node[0], node[1]
                if tag == "string":
                    key_hits.append(body.get("value"))
                    return
                if tag == "int":
                    if in_args:
                        ints.append(_int(body.get("value")))
                    return
            for child in node:
                walk(child, in_args)
        elif isinstance(node, dict):
            if isinstance(node.get("arguments"), list):
                for arg in node["arguments"]:
                    walk(arg, True)
            for key, value in node.items():
                if key in ("location", "arguments"):
                    continue
                walk(value, in_args)

    for item in (exprs or []):
        if isinstance(item, dict):
            walk(item.get("func"), False)
    if "索要好感消耗降低" in key_hits and ints:
        return ints[0]
    return 0


def _quest_encounters_by_npc(qrows, spaces_raw, init_npc_rows, track_list):
    """复刻 PostProcessedConfigs.BuildQuestEncounters 中与灵宠相关的 npc → 任务映射。

    - acqSource == 1（NPC 接取）且 acqNpcID：记录 (npc, index=-1)
    - 每个 objective：submitNpcID；trackId 在 tbtracktarget 中 target_type==1 的 target_id（NPC），
      或 target_type==2 且目标 spaceType==3 时该空间的常驻住户 npc。
    """
    space_residents = {}
    for row in init_npc_rows:
        sid, nid = _int(row.get("spaceId")), _int(row.get("npcId"))
        if sid and nid:
            space_residents.setdefault(sid, set()).add(nid)
    track_map = {_int(t.get("id")): t for t in track_list if isinstance(t, dict) and _int(t.get("id"))}
    pairs = {}

    def add(nid, idx, qid):
        nid, qid = _int(nid), _int(qid)
        if not nid or not qid:
            return
        pairs.setdefault(nid, set()).add((qid, idx))

    for r in qrows:
        qid = _int(r.get("id"))
        if not qid:
            continue
        if _int(r.get("acqSource")) == 1:
            add(r.get("acqNpcID"), -1, qid)
        for idx, ob in enumerate(r.get("objectives") or []):
            if not isinstance(ob, dict):
                continue
            add(ob.get("submitNpcID"), idx, qid)
            t = track_map.get(_int(ob.get("trackId")))
            if not t:
                continue
            tt_type = _int(t.get("target_type"))
            tid = _int(t.get("target_id"))
            if tid <= 0:
                continue
            if tt_type == 1:
                add(tid, idx, qid)
            elif tt_type == 2:
                sp = spaces_raw.get(tid)
                if sp and _int(sp.get("spaceType")) == 3:
                    for resident in space_residents.get(tid, ()):
                        add(resident, idx, qid)
    return pairs



def _build_dispatch_rows(tables, ranks_info, species_names, quality_names, elements_map, npc_names, item_ids):
    # 灵宠派遣（kind == 4，PetDispatchBatch.Rows 实证）及词条
    dispatch_rows = []
    hd_rows = [r for r in _rows_of(tables, "tbhomedispatch") if _int(r.get("kind")) == _PET_DISPATCH_KIND]
    for row in sorted(hd_rows, key=lambda r: (_int(r.get("petTier")), str(r.get("id") or ""))):
        needs = []
        rank_req = _int(row.get("needPetRank"))
        if rank_req > 0:
            rname = (ranks_info.get(str(rank_req)) or {}).get("name") or "未识别等阶"
            needs.append({"type": "rank", "value": rank_req,
                          "must": bool(row.get("needPetRankMust")),
                          "label": "等阶 ≥ %s" % rname})
        c_rank = _int(row.get("comboPetRank"))
        c_species = _int(row.get("comboPetSpecies"))
        c_element = _number_from_field(row.get("comboPetElement"))
        # DispatchNeed.Of：comboPetRank > 0 且 (comboPetSpecies != 0 或 comboPetElement 非空)
        if c_rank > 0 and (c_species != 0 or c_element > 0):
            bits = []
            rname = (ranks_info.get(str(c_rank)) or {}).get("name") or "未识别等阶"
            bits.append("等阶 ≥ %s" % rname)
            if c_species != 0:
                bits.append(species_names.get(str(c_species)) or "未识别种类")
            if c_element > 0:
                bits.append(elements_map.get(str(c_element)) or "未识别属性")
            needs.append({"type": "combo", "rank": c_rank, "species": c_species, "element": c_element,
                          "must": bool(row.get("comboPetMust")),
                          "label": "组合：" + "·".join(bits)})
        species_req = _int(row.get("needPetSpecies"))
        if species_req > 0:
            needs.append({"type": "species", "value": species_req,
                          "must": bool(row.get("needPetSpeciesMust")),
                          "label": "种类：" + (species_names.get(str(species_req)) or "未识别种类")})
        quality_req = _int(row.get("needPetQuality"))
        if quality_req > 0:
            needs.append({"type": "quality", "value": quality_req,
                          "must": bool(row.get("needPetQualityMust")),
                          "label": "品质 ≥ " + (quality_names.get(str(quality_req)) or "未识别品质")})
        element_req = _number_from_field(row.get("needElement"))
        if element_req > 0:
            needs.append({"type": "element", "value": element_req,
                          "must": bool(row.get("needElementMust")),
                          "label": "五行：" + (elements_map.get(str(element_req)) or "未识别属性")})
        # DispatchNeed.Of：needElement2 为第二条五行词条（must 保持默认 false，不加 must 字段赋值）
        element_req2 = _number_from_field(row.get("needElement2"))
        if element_req2 > 0:
            needs.append({"type": "element", "value": element_req2,
                          "must": False,
                          "label": "五行：" + (elements_map.get(str(element_req2)) or "未识别属性")})
        for who in (row.get("needWho") or []):
            wid = _int(who)
            if wid <= 0:
                continue
            pname = (npc_names.get(str(wid)) or "")
            # DispatchNeed.Of：kind==4 时 WhoNeed.must 取 needWhoMust（非恒为 True）
            needs.append({"type": "who", "npc": wid, "must": bool(row.get("needWhoMust")),
                          "label": "指定灵宠：" + (pname or "未识别灵宠")})

        show_ids = []
        for iid in (row.get("showMany") or []):
            v = _int(iid)
            if v and v not in show_ids:
                show_ids.append(v)
                item_ids.add(v)
        rare_ids = []
        for iid in (row.get("showRare") or []):
            v = _int(iid)
            if v and v not in rare_ids:
                rare_ids.append(v)
                item_ids.add(v)

        dispatch_rows.append({
            "id": str(row.get("id") or ""),
            "name": _plain(row.get("name")) or "未识别差事",
            "desc": _plain(row.get("desc")),
            "crew_min": _int(row.get("crewMin")),
            "crew_max": _int(row.get("crewMax")),
            "pet_tier": _int(row.get("petTier")),
            "needs": needs,
            "show": show_ids[:4],
            "rare": rare_ids[:3],
        })


    return dispatch_rows


def _build_items_info(item_ids, items_rows, item_types, source_routes):
    items_info = {}
    for iid in sorted(item_ids):
        row = items_rows.get(iid) or {}
        routes = []
        for rt in (row.get("sourceRoutes") or []):
            rid = _number_from_field(rt)
            text = source_routes.get(rid, "")
            if text and text not in routes:
                routes.append(text)
        it_row = item_types.get(_int(row.get("itemType"))) or {}
        items_info[str(iid)] = {
            "name": _plain(row.get("itemName")),
            "type_name": _plain(it_row.get("typeName")),
            "hide_in_bag": bool(it_row.get("hideInBag")),
            "price": _int(row.get("price")),
            "steal_id": _int(row.get("steal_id")),
            "req_layer": _int(row.get("required_cultivation")),
            "demand_deduct_base": _int(row.get("intimacy_deduction")),
            "can_demand_item": bool(row.get("canDemand")),
            "routes": routes,
            "can_deal": bool(row.get("canDeal")),
            "can_gift": bool(row.get("canGift")),
        }


    return items_info


def _build_demand_info(tables, consts, qrows, pets_list, npc_cfg_map):
    # ---- 索要/交易/境界层/任务奖励来源派生（规则出处：NpcItemDemandTool 与 NpcBagModel）----
    # 1. 索要好感折算表：NpcItemDemandTool.TryGetEffectiveIntimacyDeduction 用 GetRule(type=1, realmId)
    #    查 tbnpcinteractaffinitycostrule，Calculate 公式折算后扣好感。
    demand_rules = {}
    for rr in _rows_of(tables, "tbnpcinteractaffinitycostrule"):
        if _int(rr.get("type")) == _DEMAND_COST_RULE_TYPE:
            rid = _int(rr.get("realmId"))
            demand_rules[str(rid)] = {
                "mult": _int(rr.get("efficiencyMultiplier")),
                "step": _int(rr.get("roundingStep")),
            }

    # 2. 索要交互动作 id 与次数限制：TbConstants.NPC_DIALOGUE_ITEM_DEMAND_INTERACT_ACTION_ID
    ia_rows = _indexed_dict(_rows_of(tables, "tbinteractaction"))
    demand_action_id = _int(consts.get("NPC_DIALOGUE_ITEM_DEMAND_INTERACT_ACTION_ID"))
    da_row = ia_rows.get(demand_action_id) or {}
    demand_action_cfg = {
        "action_id": demand_action_id,
        "use_limit": _int(da_row.get("useLimit")),
        "cycle_type": _int(da_row.get("resetCycleType")),
        "cycle_value": _int(da_row.get("resetCycleValue")),
    }

    # 3. 境界层表：tbcultivatelayer.phase → tbcultivatephase（phase_name 与 realm 大境界 id）
    phase_rows = _indexed_dict(_rows_of(tables, "tbcultivatephase"))
    layers_info = {}
    for lid, lr in _indexed_dict(_rows_of(tables, "tbcultivatelayer")).items():
        pr = phase_rows.get(_int(lr.get("phase"))) or {}
        phase_name = _plain(pr.get("phase_name"))
        layer_no = _int(lr.get("layer"))
        label = ("%s·第%d层" % (phase_name, layer_no)) if phase_name and layer_no else (phase_name or "未识别境界")
        layers_info[str(lid)] = {
            "label": label,
            "phase_name": phase_name or "未识别境界",
            "realm_id": _int(pr.get("realm")),
        }

    # 4. 索要好感天赋折扣：NpcInteractOutGameEffectDomain 的 effectDomain=17，
    #    sourceType=4（天赋节点），DSL 键「索要好感消耗降低」。
    tn_rows_all = _indexed_dict(_rows_of(tables, "tbtalentpathnode"))
    demand_discount_talents = {}
    for er in _rows_of(tables, "tbexploreleveloutgameeffect"):
        if _int(er.get("effectDomain")) != _NPC_INTERACT_EFFECT_DOMAIN:
            continue
        if _int(er.get("sourceType")) != _TALENT_NODE_SOURCE:
            continue
        nid = _int(er.get("sourceId"))
        if nid not in tn_rows_all:
            continue
        pct = _extract_demand_discount_pct(er.get("effectExprs"))
        if pct:
            demand_discount_talents[str(nid)] = demand_discount_talents.get(str(nid), 0) + pct

    # 5. 奖励任务来源：从 tbrewarddrop 反查「哪个任务的 rewardId / objective.rewardId 掉落该信物」
    dr_rows_all = _rows_of(tables, "tbrewarddrop")
    dr_by_id = {_int(r.get("id")): r for r in dr_rows_all if _int(r.get("id"))}
    pool_items = {}
    for dr_row in dr_rows_all:
        pid = _int(dr_row.get("id"))
        if not pid:
            continue
        s = pool_items.setdefault(pid, set())
        for v in (dr_row.get("variants") or []):
            if not isinstance(v, dict):
                continue
            for d in (v.get("dropList") or []):
                if isinstance(d, dict):
                    iid = _int(d.get("itemId"))
                    if iid:
                        s.add(iid)
    contract_item_ids = set(_int(p.get("contract_item")) for p in pets_list if _int(p.get("contract_item")))
    token_source_qids = {cid: {} for cid in contract_item_ids}
    for qr in qrows:
        qid = _int(qr.get("id"))
        if not qid:
            continue
        qname = _plain(qr.get("name")) or "未识别任务"
        # 总奖励与目标奖励分别归集
        reward_checks = [(_number_from_field(qr.get("rewardId")), _plain(qr.get("description")))]
        for ob in (qr.get("objectives") or []):
            if isinstance(ob, dict):
                reward_checks.append((_number_from_field(ob.get("rewardId")), _plain(ob.get("description"))))
        for pid, obj_txt in reward_checks:
            if not pid:
                continue
            for cid in (pool_items.get(pid) or set()) & contract_item_ids:
                bucket = token_source_qids[cid]
                if qid not in bucket:
                    bucket[qid] = {"id": qid, "name": qname, "obj": obj_txt}

    token_sources = {}
    for cid, qdict in token_source_qids.items():
        if qdict:
            token_sources[str(cid)] = sorted(qdict.values(), key=lambda x: x["id"])[:5]

    # 6. 灵石与好感上限常量
    spirit_stone_item = _int(consts.get("SPIRIT_STONE_ITEM_ID"))
    initial_max_intimacy = _int(consts.get("INITIAL_MAX_INTIMACY"))

    # 7. 通用信物在比武大会奖励中的单次产出范围（tbtournamentreward.reward_drop_id → tbrewarddrop）
    common_contract_id = _int(consts.get("PET_COMMON_CONTRACT_ITEM_ID"))
    t_counts = []
    for tr in _rows_of(tables, "tbtournamentreward"):
        pid = _int(tr.get("reward_drop_id"))
        dr_row = dr_by_id.get(pid)
        if not dr_row:
            continue
        for v in (dr_row.get("variants") or []):
            if not isinstance(v, dict):
                continue
            for d in (v.get("dropList") or []):
                if isinstance(d, dict) and _int(d.get("itemId")) == common_contract_id:
                    cmin = _int(d.get("itemCountMin"), 1)
                    cmax = _int(d.get("itemCountMax"), cmin)
                    if cmax > 0:
                        t_counts.append((cmin, max(cmin, cmax)))
    tournament_reward_range = [min(x[0] for x in t_counts), max(x[1] for x in t_counts)] if t_counts else None

    npc_can_steal = {}
    for nid, ncfg in npc_cfg_map.items():
        if ncfg.get("can_steal"):
            npc_can_steal[str(nid)] = True


    return {
        "demand_rules": demand_rules,
        "demand_action_cfg": demand_action_cfg,
        "layers_info": layers_info,
        "demand_discount_talents": demand_discount_talents,
        "token_sources": token_sources,
        "spirit_stone_item": spirit_stone_item,
        "initial_max_intimacy": initial_max_intimacy,
        "tournament_reward_range": tournament_reward_range,
        "npc_can_steal": npc_can_steal,
    }


def _build_talent_path(tables, warnings):
    # 御兽道途：由 effectDomain == 28 的效果反查节点与道途，不写死路径名与节点 id
    effect_rows = [r for r in _rows_of(tables, "tbexploreleveloutgameeffect")
                   if _int(r.get("effectDomain")) == _BATTLE_PET_EFFECT_DOMAIN]
    tn_rows = _indexed_dict(_rows_of(tables, "tbtalentpathnode"))
    node_effects = {}
    for er in effect_rows:
        source_type = _int(er.get("sourceType"), _TALENT_NODE_SOURCE)
        nid = _int(er.get("sourceId"))
        if source_type != _TALENT_NODE_SOURCE or nid not in tn_rows:
            continue
        effects, unknown = _extract_pet_effects(er.get("effectExprs"))
        node_effects.setdefault(nid, []).extend(effects)
        for key in unknown:
            warnings.append("御兽天赋「%s」含未识别的效果表达式：%s" % (
                _plain((tn_rows.get(nid) or {}).get("name")) or "未识别天赋", key))

    path_row = None
    for pr in _rows_of(tables, "tbtalentpath"):
        nids = set(_int(x) for x in (pr.get("node_ids") or []))
        if nids & set(node_effects):
            path_row = pr
            break

    talent_path = {"id": 0, "name": "", "desc": "", "nodes": []}
    if path_row:
        talent_path = {
            "id": _int(path_row.get("id")),
            "name": _plain(path_row.get("name")),
            "desc": _plain(path_row.get("desc")),
            "nodes": [],
        }
        for nid in [_int(x) for x in (path_row.get("node_ids") or [])]:
            nr = tn_rows.get(nid)
            if not nr:
                continue
            talent_path["nodes"].append({
                "id": nid,
                "name": _plain(nr.get("name")),
                "desc": _plain(nr.get("desc")),
                "cost": _int(nr.get("cost")),
                "pre": [_int(x) for x in (nr.get("pre_nodes") or []) if _int(x)],
                "x": _int(nr.get("pos_x")),
                "y": _int(nr.get("pos_y")),
                "unimplemented": bool(nr.get("is_unimplemented")),
                "effects": node_effects.get(nid, []),
            })
    else:
        warnings.append("未找到灵宠对应的御兽道途配置，仅展示基础灵宠信息")


    return talent_path


def _build_bond_and_unlock(tables, qmap, spaces_info):
    # 灵宠往事类型（source == 30）
    bond_types = {}
    for br in _rows_of(tables, "tbmemoriabondtype"):
        if _int(br.get("source")) != _MEMORIA_PET_SOURCE:
            continue
        bid = _int(br.get("id"))
        if not bid:
            continue
        bond_types[str(bid)] = {
            "name": _plain(br.get("name")),
            "text": _plain(br.get("text")),
        }

    unlock_q = qmap.get(_UNLOCK_QUEST_ID) or {}
    unlock_space = ""
    for v in _expr_ints(unlock_q.get("triggerExpr")):
        sp = spaces_info.get(str(v))
        if sp and sp.get("label"):
            unlock_space = sp["label"]
            break
    unlock_objective = ""
    for ob in (unlock_q.get("objectives") or []):
        if isinstance(ob, dict):
            txt = _plain(ob.get("description"))
            if txt:
                unlock_objective = txt
                break


    return bond_types, {
        "id": _UNLOCK_QUEST_ID,
        "name": _plain(unlock_q.get("name")) if unlock_q else "",
        "objective": unlock_objective,
        "location": unlock_space,
    }


def build(tables):
    warnings = []
    consts = _const_map(tables)
    strcfg = _str_config(tables)

    items_rows = _indexed_dict(_rows_of(tables, "tbitem"))
    item_types = _indexed_dict(_rows_of(tables, "tbitemtype"))
    source_routes = {sid: _plain(r.get("des")) for sid, r in
                     _indexed_dict(_rows_of(tables, "tbsourceroute")).items()}
    npc_cfg_map = _indexed_dict(_rows_of(tables, "tbnpcbasecfg"))
    npc_names = {str(nid): _plain(r.get("npcName")) for nid, r in npc_cfg_map.items()
                 if _plain(r.get("npcName"))}
    race_map = {rid: _plain(r.get("raceName")) for rid, r in
                _indexed_dict(_rows_of(tables, "tbnpcrace")).items()}
    space_raw_map = {sid: r for sid, r in _indexed_dict(_rows_of(tables, "tbspace")).items()}
    spaces_info = _build_spaces(tables)

    elements_map = {}
    for row in _rows_of(tables, "tbelement"):
        eid = _int(row.get("id"), -1)
        if eid >= 0:
            elements_map[str(eid)] = _plain(row.get("element_name"))

    # 等阶（维度从 PET_RANK_* 与 tbpetstage 共同派生）
    rank_ids = set()
    for key in strcfg:
        m = re.match(r"^PET_RANK_(\d+)$", key)
        if m:
            rank_ids.add(int(m.group(1)))
    stage_rows = _rows_of(tables, "tbpetstage")
    for s in stage_rows:
        rk = _int(s.get("rank"), -1)
        if rk >= 0:
            rank_ids.add(rk)
    rank_ids = sorted(rank_ids)
    if not rank_ids:
        rank_ids = [0]

    ranks_info = {}
    for rk in rank_ids:
        ckey = _RANK_FACTOR_KEYS.get(rk)
        try:
            factor = float(consts.get(ckey, 1.0)) if ckey else 1.0
        except (TypeError, ValueError):
            factor = 1.0
        ranks_info[str(rk)] = {
            "name": strcfg.get("PET_RANK_%d" % rk, ""),
            "factor": factor,
        }

    grade_factors, grade_labels = {}, {}
    for grade, ckey in _GRADE_FACTOR_KEYS.items():
        try:
            grade_factors[str(grade)] = float(consts.get(ckey, 1.0))
        except (TypeError, ValueError):
            grade_factors[str(grade)] = 1.0
        suffix = ckey[len("PET_GRADE_"):-len("_FACTOR")] if ckey.endswith("_FACTOR") else ckey
        grade_labels[str(grade)] = suffix

    # 种类与品质（飞舟台配置分片前缀动态派生，按数字后缀排序）
    def _numbered_names(prefix):
        found = {}
        for key, val in strcfg.items():
            if key.startswith(prefix):
                tail = key[len(prefix):]
                if tail.isdigit():
                    found[str(int(tail))] = val
        return found

    species_names = _numbered_names("HOME_DISPATCH_PET_SPECIES_")
    quality_names = _numbered_names("HOME_DISPATCH_PET_QUALITY_")

    # 五行克制表：ElementSystem.IsCounter(attack, target) 已读码确认
    counters = {}
    for atk, target in ((1, 2), (2, 5), (3, 4), (4, 1), (5, 3)):
        aname = elements_map.get(str(atk), "")
        tname = elements_map.get(str(target), "")
        if aname and tname:
            counters[str(atk)] = target
    counter_texts = []
    for atk in sorted(counters, key=lambda x: int(x)):
        aname = elements_map.get(atk, "")
        tname = elements_map.get(str(counters[atk]), "")
        if aname and tname:
            counter_texts.append("%s克%s" % (aname, tname))

    # 任务遭遇映射（复刻 BuildQuestEncounters）
    qobj = tables.get("tbquest")
    if isinstance(qobj, dict):
        qrows = [r for r in (qobj.get("rows") or []) if isinstance(r, dict)]
        qrows += [o.get("row") for o in (qobj.get("overrides") or [])
                  if isinstance(o, dict) and isinstance(o.get("row"), dict)]
    else:
        qrows = [r for r in _rows(qobj) if isinstance(r, dict)]
    qmap = {_int(r.get("id")): r for r in qrows if _int(r.get("id"))}
    track_list = _rows_of(tables, "tbtracktarget")
    init_npc_rows = _rows_of(tables, "tbinitialspacenpc")
    enc_pairs = _quest_encounters_by_npc(qrows, space_raw_map, init_npc_rows, track_list)

    init_spaces_by_npc = {}
    for row in init_npc_rows:
        nid, sid = _int(row.get("npcId")), _int(row.get("spaceId"))
        sp_info = spaces_info.get(str(sid))
        if nid and sp_info and sp_info.get("label"):
            init_spaces_by_npc.setdefault(nid, [])
            if sp_info["label"] not in init_spaces_by_npc[nid]:
                init_spaces_by_npc[nid].append(sp_info["label"])

    stages_by_npc = {}
    skill_ids = set()
    item_ids = set()
    for s in stage_rows:
        nid = _int(s.get("npcId"))
        rk = _int(s.get("rank"), -1)
        if not nid or rk < 0:
            continue
        entry = {
            "rank": rk,
            "material": _int(s.get("material")),
            "material_count": _int(s.get("materialCount")),
            "break_item": _int(s.get("breakthroughMaterial")),
            "break_count": _int(s.get("breakthroughCount")),
            "active": _int(s.get("activeSkill")),
            "pa": _int(s.get("passiveA")),
            "pb": _int(s.get("passiveB")),
        }
        stages_by_npc.setdefault(nid, {})[str(rk)] = entry
        for k in ("active", "pa", "pb"):
            if entry[k]:
                skill_ids.add(entry[k])
        for k in ("material", "break_item"):
            if entry[k]:
                item_ids.add(entry[k])

    pets_list = []
    max_stage_rank = max([int(k) for stages in stages_by_npc.values() for k in stages] or [0])
    for row in _rows_of(tables, "tbpetbase"):
        nid = _int(row.get("npcId"))
        if not nid:
            continue
        ncfg = npc_cfg_map.get(nid) or {}
        element = _int(row.get("element"))
        if str(element) not in elements_map:
            fallback_els = ncfg.get("element") or []
            if isinstance(fallback_els, list) and fallback_els:
                element = _int(fallback_els[0])
        initial_rank = _int(row.get("initialRank"))
        initial_active = _int(row.get("initialActiveSkill"))
        c_item = _int(row.get("contractItemId"))
        if initial_active:
            skill_ids.add(initial_active)
        if c_item:
            item_ids.add(c_item)

        pet_stages = stages_by_npc.get(nid, {})
        quest_pairs = sorted(enc_pairs.get(nid, set()))
        quest_brief = []
        seen_q = set()
        for qid, _idx in quest_pairs:
            if qid in seen_q:
                continue
            seen_q.add(qid)
            qr = qmap.get(qid) or {}
            qname = _plain(qr.get("name"))
            quest_brief.append({"id": qid, "name": qname or "未识别任务"})

        pets_list.append({
            "id": nid,
            "name": _plain(ncfg.get("npcName")),
            "title": _plain(ncfg.get("npcTitle")),
            "species": _int(row.get("species")),
            "quality": _int(row.get("quality")),
            "grade": _int(row.get("combatGrade")),
            "element": element,
            "race": race_map.get(_int(ncfg.get("propRace")), ""),
            "initial_rank": initial_rank,
            "initial_active": initial_active,
            "contract_item": c_item,
            "contract_count": _int(row.get("contractItemCount")),
            "stages": pet_stages,
            "init_spaces": init_spaces_by_npc.get(nid, []),
            "quests": quest_brief,
        })

    ps_map = _indexed_dict(_rows_of(tables, "tbpassiveskill"))
    skills = {}
    for sid in sorted(skill_ids):
        row = ps_map.get(sid) or {}
        xlink = str(row.get("xmlLink") or "")
        skills[str(sid)] = {
            "name": _plain(row.get("name")),
            "des": _clean_multiline(row.get("des")),
            "realm": xlink.startswith("Passives/PetRealm_"),
        }

    dispatch_rows = _build_dispatch_rows(
        tables, ranks_info, species_names, quality_names, elements_map, npc_names, item_ids)
    items_info = _build_items_info(item_ids, items_rows, item_types, source_routes)
    _dem = _build_demand_info(tables, consts, qrows, pets_list, npc_cfg_map)
    demand_rules = _dem["demand_rules"]
    demand_action_cfg = _dem["demand_action_cfg"]
    layers_info = _dem["layers_info"]
    demand_discount_talents = _dem["demand_discount_talents"]
    token_sources = _dem["token_sources"]
    spirit_stone_item = _dem["spirit_stone_item"]
    initial_max_intimacy = _dem["initial_max_intimacy"]
    tournament_reward_range = _dem["tournament_reward_range"]
    npc_can_steal = _dem["npc_can_steal"]
    talent_path = _build_talent_path(tables, warnings)
    msg_tips = {}
    for mr in _rows_of(tables, "tbmessagetip"):
        mid = _int(mr.get("id"))
        txt = _plain(mr.get("text"))
        if mid and txt:
            msg_tips[str(mid)] = txt

    bond_types, _unlock = _build_bond_and_unlock(tables, qmap, spaces_info)
    unlock_info = _unlock
    def _cint(key, default=0):
        return _int(consts.get(key), default) if key in consts else default

    texts = {}
    for key, field in (
        ("skill_review_hint", "PET_SKILL_REVIEW_HINT"),
        ("skill_switch_hint", "PET_SKILL_SWITCH_HINT"),
        ("already_equipped", "PET_SKILL_ALREADY_EQUIPPED"),
        ("evolution_cond", "PET_FORM_EVOLUTION_CONDITION"),
        ("waiver_tip", "PET_BREAKTHROUGH_WAIVER_TIP"),
        ("train_unlock_fmt", "PET_TRAIN_UNLOCK"),
        ("train_complete", "PET_TRAIN_COMPLETE"),
        ("max_rank_text", "PET_MAX_RANK"),
        ("branch_choice_fmt", "PET_SKILL_BRANCH_CHOICE"),
        ("passive_label", "PET_PASSIVE_SKILL"),
        ("lock_open_fmt", "PET_LOCKED_SKILL_OPEN_FORMAT"),
        ("preview_hint_fmt", "PET_LOCKED_SKILL_PREVIEW_HINT"),
        ("growth_unavailable", "PET_GROWTH_UNAVAILABLE"),
        ("equip_follow", "PET_EQUIPPED"),
        ("not_contracted", "PET_NOT_CONTRACTED"),
        ("residence", "PET_RESIDENCE"),
        ("go_home", "PET_GO_HOME"),
        ("need_must", "HOME_DISPATCH_NEED_MUST"),
        ("need_bonus", "HOME_DISPATCH_NEED_BONUS"),
        ("need_must_mark", "HOME_FEITAI_NEED_MUST_MARK"),
    ):
        texts[key] = strcfg.get(field, "")

    snapshot = {
        "schema": SNAPSHOT_SCHEMA,
        "ranks": ranks_info,
        "max_stage_rank": max_stage_rank,
        "evolved_rank": _EVOLVED_RANK,
        "nascent_unlocked": bool(consts.get("PET_NASCENT_SOUL_BREAKTHROUGH_ENABLED", False)),
        "species_names": species_names,
        "quality_names": quality_names,
        "elements": elements_map,
        "counters": counters,
        "counter_texts": counter_texts,
        "grade_factors": grade_factors,
        "grade_labels": grade_labels,
        "pets": pets_list,
        "skills": skills,
        "items": items_info,
        "npc_names": npc_names,
        "spaces": spaces_info,
        "constants": {
            "deploy_limit": _cint("BATTLE_PET_DEPLOY_LIMIT", 3),
            "touch_gain": _cint("PET_TOUCH_INTIMACY_GAIN", 0),
            "touch_months": _cint("PET_TOUCH_REWARD_MONTHS", 0),
            "common_contract_item": _cint("PET_COMMON_CONTRACT_ITEM_ID", 0),
            "dispatch_out_cap": _cint("HOME_DISPATCH_PET_OUT_CAP", 0),
            "dispatch_crew_min": _cint("HOME_DISPATCH_CREW_PET_MIN", 0),
            "dispatch_crew_max": _cint("HOME_DISPATCH_CREW_PET_MAX", 0),
            "spirit_stone_item": spirit_stone_item,
            "initial_max_intimacy": initial_max_intimacy,
        },
        "demand": {
            "rules": demand_rules,
            "discount_talents": demand_discount_talents,
            "action": demand_action_cfg,
            "tournament_range": tournament_reward_range,
        },
        "layers": layers_info,
        "npc_can_steal": npc_can_steal,
        "token_sources": token_sources,
        "msg_tips": msg_tips,
        "texts": texts,
        "unlock_quest": unlock_info,
        "talent_path": talent_path,
        "dispatch": {
            "kind": _PET_DISPATCH_KIND,
            "rows": dispatch_rows,
        },
        "bond_types": bond_types,
        "warnings": warnings,
    }
    return snapshot
