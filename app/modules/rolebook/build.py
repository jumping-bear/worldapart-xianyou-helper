# -*- coding: utf-8 -*-
"""人物志：配置表 → NPC 全息卡快照。

只从 meta_update 导入公共纯函数，不 import 任何其它模块。
档位说明等共享文本只放 meta（一份），NPC 卡只存档位 id，控制快照体积。

境界展示与游戏 CultivateLayerNameUtils.GetPhaseName 同源：propLayerId →
tbcultivatelayer(phase) → tbcultivatephase(phase_name)；层 0 / 无映射回退
NPC 自带 layerZeroShowText 或 tbstrconfig.DEFAULT_NPC_PROP_LAYTER_NAME，不拼假层数。

位置不在构建期推断：tbspace 只导出 id → "父地点 / 子地点" 的路径表，
真正的"当前所在"由 scan 期用存档 spaces[].spaceId 查这张表得出。
"""
import json

from meta_update import SCHEMA, _int, _plain, _rows, _text, build_spaces

_SEX = {1: "男", 2: "女", 3: "其他", 0: "未知"}
_CN = "零一二三四五六七八九"
_MOOD_SETTLE_EXPR = "结算当前NPC心情"
_MOOD_GATE_EXPR = "当前心情为"


def _evil_pos(evil, lo, hi):
    """色带点位置按动态区间 evil_range 计算（不写死 -500..500）。"""
    span = max(1, hi - lo)
    return max(0, min(100, int(round((evil - lo) / float(span) * 100))))


def _cn_num(n):
    """1..99 转中文数字，用于'十二层'这类层号。"""
    n = _int(n, 0)
    if n <= 0:
        return "零"
    if n < 10:
        return _CN[n]
    if n < 20:
        return "十" + (_CN[n % 10] if n % 10 else "")
    tens, ones = divmod(n, 10)
    return _CN[tens] + "十" + (_CN[ones] if ones else "")


def _tier(rows, value, min_key, fallback_index=0):
    """档位匹配：取 min_key <= value 中 min 最大的档；没有则回退最低档。"""
    hit = None
    for row in rows:
        if not isinstance(row, dict):
            continue
        if _int(row.get(min_key)) <= value:
            if hit is None or _int(row.get(min_key)) > _int(hit.get(min_key)):
                hit = row
    if hit is None and rows:
        hit = rows[fallback_index] if isinstance(rows[fallback_index], dict) else None
    return hit or {}


def _name_map(rows, name_key):
    """id → 配置名；无名返回空串，绝不拼字段名+id（面向玩家禁内部编号/代号）。"""
    out = {}
    for row in _rows(rows):
        if isinstance(row, dict) and row.get("id") is not None:
            out[str(row["id"])] = _text(row.get(name_key)) or ""
    return out


def _default_layer_name(tables):
    """零层默认显示名：与游戏 tbstrconfig.DEFAULT_NPC_PROP_LAYTER_NAME 同源。"""
    for row in _rows(tables.get("tbstrconfig")):
        if isinstance(row, dict) and row.get("DEFAULT_NPC_PROP_LAYTER_NAME") is not None:
            text = _text(row.get("DEFAULT_NPC_PROP_LAYTER_NAME"))
            if text:
                return text
    return "凡人"


def _mood_rewards(tables):
    """心情 id → 名称/标签/奖励文本，全部从配置动态派生。

    链路：tbnpcmood.rewardDropId → tbrewarddrop.variants[].dropList[] → tbitem.itemName。
    新增心情或改动奖励数量后无需改代码，重导快照即生效。
    """
    item_names = _name_map(tables.get("tbitem"), "itemName")
    drops = {}
    for row in _rows(tables.get("tbrewarddrop")):
        if not isinstance(row, dict) or row.get("id") is None:
            continue
        parts = []
        for variant in _rows(row.get("variants")):
            if not isinstance(variant, dict):
                continue
            for entry in _rows(variant.get("dropList")):
                if not isinstance(entry, dict):
                    continue
                name = item_names.get(str(entry.get("itemId")))
                if not name:
                    continue
                lo = _int(entry.get("itemCountMin"), 0)
                hi = _int(entry.get("itemCountMax"), lo)
                count = lo or hi
                parts.append(("%s +%d" % (name, count)) if count else name)
        drops[str(row["id"])] = "、".join(parts)
    out = {}
    for row in _rows(tables.get("tbnpcmood")):
        if not isinstance(row, dict) or row.get("id") is None:
            continue
        out[str(row["id"])] = {
            "name": _text(row.get("moodName")),
            "desc": _text(row.get("moodTagDesc")),
            "reward": drops.get(str(row.get("rewardDropId")), ""),
        }
    return out


def _expr_mood_ids(expr):
    """从话题解锁表达式里取「当前心情为」的参数，不写死具体心情编号。"""
    out = []

    def walk(node):
        if isinstance(node, dict):
            if node.get("name") == _MOOD_GATE_EXPR:
                for arg in node.get("arguments") or []:
                    if (isinstance(arg, list) and len(arg) > 1
                            and isinstance(arg[1], dict) and "value" in arg[1]):
                        out.append(str(arg[1]["value"]))
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(expr)
    return out


def _cultivation(tables):
    """层号映射：与 CultivateLayerNameUtils.GetPhaseName 一致，只取期名 phase_name。

    游戏展示不拼「·X层」；期名为空/层号无映射时由调用方回退 layerZeroShowText /
    DEFAULT_NPC_PROP_LAYTER_NAME，不编造「修行」或把未知层当成「凡人」。
    """
    realms = _name_map(tables.get("tbcultivaterealm"), "realm_name")
    phase_rows = {}
    for row in _rows(tables.get("tbcultivatephase")):
        if isinstance(row, dict) and row.get("id") is not None:
            phase_rows[str(_int(row.get("id")))] = row
    phase_name = {key: (_text(row.get("phase_name")) or "") for key, row in phase_rows.items()}
    phase_realm = {key: _int(row.get("realm")) for key, row in phase_rows.items()}
    layer_map = {}
    for row in _rows(tables.get("tbcultivatelayer")):
        if not isinstance(row, dict) or row.get("id") is None:
            continue
        layer_id = _int(row.get("id"))
        phase_id = str(_int(row.get("phase")))
        lv = _int(row.get("layer"))
        pname = phase_name.get(phase_id, "")
        realm_id = _int(phase_realm.get(phase_id, 0))
        layer_map[str(layer_id)] = {
            "full": pname, "phase": pname, "realm": realms.get(str(realm_id), "") or "",
            "realm_id": realm_id, "layer": lv, "order": layer_id,
        }
    return realms, layer_map


def _realm_for_layer(layer_map, layer_id, zero_text="", default_name="凡人"):
    """按游戏 GetPhaseName 口径解析层号：命中期名取期名，否则用 zero_text/default_name。"""
    mapped = layer_map.get(str(_int(layer_id, -1))) if layer_id not in (None, "") else None
    if mapped and mapped.get("full"):
        return {
            "full": mapped["full"], "phase": mapped["phase"],
            "realm": mapped.get("realm") or "", "layer": mapped.get("layer") or 0,
            "order": mapped.get("order") or 0,
        }
    fallback = zero_text or default_name or "凡人"
    lid = _int(layer_id, 0)
    return {"full": fallback, "phase": "", "realm": "", "layer": lid if lid > 0 else 0,
            "order": lid if lid > 0 else 0}


def _space_index(tables):
    """tbspace → {spaceId: "父地点 / 子地点"}。

    只保留路径文本，scan 期按存档 spaceId 直接查；比存 id/name/region 三个字段省一半体积。
    """
    out = {}
    for space_id, info in build_spaces(tables).items():
        path = [part for part in (info.get("path") or []) if part]
        if path:
            out[str(space_id)] = " / ".join(path)
    return out


def _mortal_max_lifespan(tables):
    """凡人寿命上限：从 tbconstants 读 MORTAL_MAX_LIFESPAN，缺失时回退 100。

    参考 sect 模块读 tbsectconstants 的常量方式；当前游戏配置表未导出该常量，
    按约定保留回退值，将来配置补上后无需改代码。
    """
    for row in _rows(tables.get("tbconstants")):
        if isinstance(row, dict) and "MORTAL_MAX_LIFESPAN" in row:
            value = _int(row.get("MORTAL_MAX_LIFESPAN"))
            if value:
                return value
    return 100


def _breakthroughs(tables):
    """闭关突破：每个境界 cost_days[0] → 突破到 next_realm 的年数。

    游戏语义是「从当前境界突破到下一境界」：筑基期 cost_days=27375 天 = 75 年，
    即"突破结丹要 75 年"。返回目标境界名 + 年数，化神期无 next_realm 不产生条目。
    """
    realm_rows = [row for row in _rows(tables.get("tbcultivaterealm"))
                  if isinstance(row, dict) and row.get("id") is not None]
    realm_rows.sort(key=lambda row: _int(row.get("id")))
    realm_name = {str(_int(row.get("id"))): _text(row.get("realm_name")) for row in realm_rows}
    out = []
    for row in realm_rows:
        next_id = _int(row.get("next_realm"))
        if not next_id:
            continue
        days = row.get("cost_days")
        if isinstance(days, (list, tuple)) and days:
            days = days[0]
        days = _int(days)
        if not days:
            continue
        target = realm_name.get(str(next_id)) or "未识别境界"
        out.append({"realm": target, "years": int(round(days / 365.0)), "days": days})
    return out


def _persona_desc(value):
    """性格说明去掉"类似紫微斗数中的X星"这类命理包装，只留修仙世界的性格色彩。"""
    text = _plain(value)
    for marker in ("性格色彩：", "性格色彩:"):
        if marker in text:
            text = text.split(marker, 1)[1]
            break
    return text.strip()


def _first_text(value, limit=160):
    text = _plain(value)
    return text if len(text) <= limit else text[:limit] + "…"


def _avatar_stem(value):
    name = str(value or "").replace("\\", "/").rsplit("/", 1)[-1]
    return name.rsplit(".", 1)[0] if name else ""


def _kill_rules(tables):
    """击杀结算规则（KILL_NPC sourceType=2）：与 FindChangeRule 一致按 id 升序匹配。"""
    rows = []
    for r in _rows(tables.get("tbreputationchangerule")):
        if not isinstance(r, dict) or _int(r.get("sourceType")) != 2:
            continue
        rows.append({
            "order": _int(r.get("id")),
            "group": _int(r.get("ruleGroupId")),
            "min": _int(r.get("minAlignment")),
            "max": _int(r.get("maxAlignment")),
            "align_delta": _int(r.get("player_alignment_delta")),
            "city_delta": _int(r.get("cityReputationDelta")),
            "sect_delta": _int(r.get("sectReputationDelta")),
            "desc": _text(r.get("ruleDesc")),
        })
    rows.sort(key=lambda r: r["order"])
    return rows


def _kill_rule_index(rules, group, evil):
    """ApplyNpcChangeRule：behavior_rule_group_id<=0 无规则；FindChangeRule 按 min/max 取首条。

    注意游戏 FindChangeRule 传入的是配置 npcCfg.propEvil（非含宗门弟子修正的运行时值）。
    """
    if group <= 0:
        return -1
    for idx, r in enumerate(rules):
        if r["group"] == group and r["min"] <= evil <= r["max"]:
            return idx
    return -1


def _rel_type_names(tables):
    """NpcRelationType → 称谓：与 NpcRelationTextResolver.GetName 同源。

    优先取 tbstrconfig.RELATIONSHIP_NAME_LIST（索引映射见 GetNameListIndex：
    道侣 type1→idx3、师父 type2→idx1、徒弟 type3→idx2、朋友 type4→idx0、仇敌 type5→idx4），
    列表为空或该项为空时回退 GetFallbackName 的 NPC_RELATION_FALLBACK_* 常量文本。
    """
    row = next((r for r in _rows(tables.get("tbstrconfig")) if isinstance(r, dict)), {})
    name_list = row.get("RELATIONSHIP_NAME_LIST")
    specs = (
        ("1", 3, "NPC_RELATION_FALLBACK_DAO_COMPANION"),
        ("2", 1, "NPC_RELATION_FALLBACK_MASTER"),
        ("3", 2, "NPC_RELATION_FALLBACK_DISCIPLE"),
        ("4", 0, "NPC_RELATION_FALLBACK_FRIEND"),
        ("5", 4, "NPC_RELATION_FALLBACK_ENEMY"),
    )
    out = {}
    for rtype, idx, fb_key in specs:
        label = ""
        if isinstance(name_list, (list, tuple)) and 0 <= idx < len(name_list):
            label = _text(name_list[idx])
        if not label:
            label = _text(row.get(fb_key))
        if label:
            out[rtype] = label
    return out


def _npc_relations(tables, npc_rows):
    """NPC 间设定关系（亲属/师徒/道侣等）：tbnpcrelationnet + 双向称谓 label_1/label_2。

    实证口径：npc_id_1 一方对应 label_1 身份（例：福嫂(npc1)→母亲，江楚(npc2)→女儿），
    因此 npc1 卡上 peer npc2 的称谓是 label_2，npc2 卡上 peer npc1 的称谓是 label_1。
    """
    labels = {}
    for r in _rows(tables.get("tbnpcrelationlabel")):
        if isinstance(r, dict) and r.get("id") is not None:
            labels[str(r["id"])] = (_text(r.get("label_1")), _text(r.get("label_2")))
    name_of = {}
    for r in npc_rows:
        if isinstance(r, dict) and r.get("id") is not None:
            name_of[_int(r["id"])] = _text(r.get("npcName"))
    out = {}
    for r in _rows(tables.get("tbnpcrelationnet")):
        if not isinstance(r, dict):
            continue
        a, b = _int(r.get("npc_id_1")), _int(r.get("npc_id_2"))
        if not a or not b or a == b:
            continue
        l1, l2 = labels.get(str(_int(r.get("rel_label_type"))), ("", ""))
        for nid, peer, label in ((a, b, l2), (b, a, l1)):
            if not label:
                continue
            pname = name_of.get(peer) or "未识别角色"
            names = out.setdefault(str(nid), {}).setdefault(label, [])
            if pname not in names and len(names) < 30:
                names.append(pname)
    return out


def build(tables):
    npc_rows = _rows(tables.get("tbnpcbasecfg"))
    personas = {str(r["id"]): r for r in _rows(tables.get("tbnpcpersonality"))
                if isinstance(r, dict) and r.get("id") is not None}
    evil_tiers = [r for r in _rows(tables.get("tbnpcevildesc")) if isinstance(r, dict)]
    repute_tiers = [r for r in _rows(tables.get("tbnpcreputedesc")) if isinstance(r, dict)]
    charm_tiers = [r for r in _rows(tables.get("tbnpccharmdesc")) if isinstance(r, dict)]
    wisdom_tiers = [r for r in _rows(tables.get("tbnpcwisdomtitle")) if isinstance(r, dict)]
    intimacy_tiers = sorted(
        [r for r in _rows(tables.get("tbnpcintimacy")) if isinstance(r, dict)],
        key=lambda r: _int(r.get("intimacyRequirement")))
    # EvilAttackProbabilityResolver.ResolveOption 只考虑 threshold < 0 的项
    chase_rules = sorted(
        [r for r in _rows(tables.get("tbevilattackprobability"))
         if isinstance(r, dict) and _int(r.get("alignment_threshold")) < 0],
        key=lambda r: _int(r.get("alignment_threshold")))
    kill_rules = _kill_rules(tables)

    default_layer_name = _default_layer_name(tables)
    realms, layer_map = _cultivation(tables)
    mortal_max = _mortal_max_lifespan(tables)
    breakthroughs = _breakthroughs(tables)
    sects = _name_map(tables.get("tbsect"), "sectName")
    races = _name_map(tables.get("tbnpcrace"), "raceName")
    elements = _name_map(tables.get("tbelement"), "element_name")
    talents = {}
    for r in _rows(tables.get("tbnpctalent")):
        if not isinstance(r, dict) or r.get("id") is None:
            continue
        talents[str(r["id"])] = {
            "name": _text(r.get("name")),
            "desc": _text(r.get("effect_desc")) or _text(r.get("ui_trigger_desc")),
            "quality": _int(r.get("quality")),
        }
    space_index = _space_index(tables)

    # 关联内容：按 npc_id / npcId 聚合，NPC 卡只存计数与前几个标题。
    # 留影与结缘动画分开统计：tbmemoriaentry.category 1=留影、2=结缘影像（结为道侣后收录）。
    # 官方只为部分有留影的角色做了结缘影像，二者不能互相代替。
    memoria = {}
    bond_anim = {}
    for row in _rows(tables.get("tbmemoriaentry")):
        if not isinstance(row, dict) or row.get("npc_id") is None:
            continue
        key = str(row["npc_id"])
        category = _int(row.get("category"), 0)
        if category == 1:
            memoria.setdefault(key, []).append(_text(row.get("title")))
        elif category == 2:
            bond_anim.setdefault(key, []).append(_text(row.get("title")))
    moods = _mood_rewards(tables)
    topics = {}
    for row in _rows(tables.get("tbnpctopicchat")):
        if not isinstance(row, dict) or row.get("npcId") is None:
            continue
        name = _text(row.get("topicName"))
        if not name:
            continue
        item = {"name": name, "goal": _text(row.get("topicGoal"))}
        if _MOOD_SETTLE_EXPR in json.dumps(row.get("completeEffect") or {}, ensure_ascii=False):
            item["mood_topic"] = 1
            for mid in _expr_mood_ids(row.get("unlockCondition")):
                info = moods.get(mid)
                if info:
                    item["mood"] = info["name"]
                    if info["desc"]:
                        item["mood_desc"] = info["desc"]
                    if info["reward"]:
                        item["reward"] = info["reward"]
                    break
        topics.setdefault(str(row["npcId"]), []).append(item)
    persuade = {}
    for row in _rows(tables.get("tbnpcpersuadetopic")):
        if isinstance(row, dict) and row.get("npcId") is not None:
            persuade.setdefault(str(row["npcId"]), []).append(_text(row.get("topic")))
    # 本月特殊互动入口：存档里的 special_sub_id 只是数字，这里换成按钮名/状态标签。
    special_entries = {}
    for row in _rows(tables.get("tbnpcinteractgameentry")):
        if not isinstance(row, dict):
            continue
        npc_id = _int(row.get("npcId"))
        sub_id = _int(row.get("subId"))
        name = _text(row.get("interactButtonName"))
        if not npc_id or not sub_id or not name:
            continue
        special_entries.setdefault("%s|%s" % (npc_id, sub_id), {
            "name": name,
            "type": _int(row.get("interactGameType")),
            "tag": _text(row.get("stateTagName")),
            "desc": _text(row.get("stateTagDesc")),
        })

    # ---- meta：共享档位 / 规则 / 名称表（说明完整，只存一份）----
    def tier_pack(rows, min_key, name_key, desc_key):
        out = []
        for index, row in enumerate(rows):
            pack = {
                "id": index,
                "min": _int(row.get(min_key)),
                "name": _text(row.get(name_key)),
                "desc": _text(row.get(desc_key)),
            }
            out.append(pack)
        return out

    npc_rels = _npc_relations(tables, npc_rows)
    evil_tiers_packed = tier_pack(evil_tiers, "min", "evilName", "evilPrompt")
    evil_vals = [_int(r.get("propEvil")) for r in npc_rows if isinstance(r, dict)]
    range_vals = evil_vals + [t["min"] for t in evil_tiers_packed] + [0]
    evil_lo, evil_hi = min(range_vals), max(range_vals)
    if evil_hi <= evil_lo:
        evil_hi = evil_lo + 1

    meta = {
        "special_entries": special_entries,
        "evil_tiers": evil_tiers_packed,
        "repute_tiers": tier_pack(repute_tiers, "min", "reputeName", "reputePrompt"),
        "charm_tiers": tier_pack(charm_tiers, "min", "charmName", "charmPrompt"),
        "wisdom_tiers": tier_pack(wisdom_tiers, "min_wisdom", "name", ""),
        "intimacy_tiers": [
            {"min": _int(r.get("intimacyRequirement")),
             "name": _text(r.get("intimacyName")),
             "desc": _text(r.get("intimacyPrompt"))} for r in intimacy_tiers],
        "personalities": {
            key: {"name": _text(r.get("personalityName")),
                  "desc": _persona_desc(r.get("personalityPrompt"))}
            for key, r in personas.items()},
        "kill_rules": kill_rules,
        "evil_range": [evil_lo, evil_hi],
        "default_layer_name": default_layer_name,
        "chase": [
            {"threshold": _int(r.get("alignment_threshold")),
             "prob": _int(r.get("chase_probability"))} for r in chase_rules],
        "realms": realms, "sects": sects, "races": races,
        "elements": elements, "talents": talents,
        # 层号 → 境界全称：扫描期用存档里的实时境界覆盖模板值
        "layers": layer_map,
        "spaces": space_index,
        "rel_type_names": _rel_type_names(tables),
    }

    # tier_pack 用 enumerate 编号，匹配时也需按 enumerate 找 id
    def tier_id(rows, value, min_key):
        hit = _tier(rows, value, min_key)
        if not hit:
            return 0
        for index, row in enumerate(rows):
            if row is hit:
                return index
        return 0

    npcs = []
    stats = {"total": 0, "killable": 0, "safe_target": 0,
             "evil_negative": 0, "evil_positive": 0, "merchant": 0,
             "dao_capable": 0, "with_memoria": 0, "with_bond_anim": 0,
             "with_topics": 0}
    for row in npc_rows:
        if not isinstance(row, dict) or row.get("id") is None:
            continue
        npc_id = _int(row.get("id"))
        raw_name = _text(row.get("npcName"))
        name = raw_name or "未识别角色"
        # 占位 NPC 留在快照里，但统计只算玩家真能遇到的 1685 位
        placeholder = npc_id <= 0 or not raw_name or raw_name.startswith("匿名")
        evil = _int(row.get("propEvil"))
        repute = _int(row.get("propRepute"))
        charm = _int(row.get("propCharm"))
        wisdom = _int(row.get("initial_wisdom"))
        sex = _SEX.get(_int(row.get("gender")), "未知")
        race = races.get(str(row.get("propRace"))) or "未知"
        sect_id = _int(row.get("propSect"))
        sect = sects.get(str(sect_id)) if sect_id else ""
        sect = sect or ("未知门派" if sect_id else "无门无派")
        layer_id = row.get("propLayerId")
        zero_layer_text = _text(row.get("layerZeroShowText")) or default_layer_name
        realm = _realm_for_layer(layer_map, layer_id, zero_text=_text(row.get("layerZeroShowText")),
                                 default_name=default_layer_name)
        # 零层（未入层）基础寿命取 MORTAL_MAX_LIFESPAN + lifespanAdjustment；修士暂不精确估算
        mortal = _int(layer_id, 0) == 0
        lifespan_protected = bool(row.get("is_lifespan_protected"))
        age = _int(row.get("age"))
        if mortal:
            lifespan = mortal_max + _int(row.get("lifespanAdjustment"))
            remaining_years = lifespan - age
        else:
            lifespan = None
            remaining_years = None
        element_names = [elements.get(str(e)) for e in (row.get("element") or [])
                         if str(e) in elements]

        pid = str(_int(row.get("propPersonality")))
        persona = personas.get(pid) or {}
        pLabel = _text(persona.get("personalityName"))

        dao = bool(row.get("can_be_dao_companion"))
        spar = bool(row.get("can_spar"))
        # NpcKillabilityResolver ISIL：
        # - CanAttack: IsWorldActive && !IsSeverelyWounded && can_kill in (1, 2)
        # - CanCommitKill (ExprContext.CanKill): 同上前置 && can_kill == 1
        # - CommitKillNpc 非 forceKill 时 Resolve==2（can_kill=2）走 NpcSevereWoundService.TryApply 重伤分支不致死
        # - is_lifespan_protected 只被 NpcLifespanService / LifespanQueries 寿元判定读取，不参与攻击开关
        can_kill = _int(row.get("can_kill"), -1)  # -1 表示缺失/未识别，保守按不可攻击
        attackable = can_kill in (1, 2)
        killable = can_kill == 1
        steal = bool(row.get("can_steal"))
        merchant = bool(row.get("is_merchant"))
        behavior_group = _int(row.get("behavior_rule_group_id"))
        kill_rule = _kill_rule_index(kill_rules, behavior_group, evil)
        # 「击杀不扣善恶」：按当前击杀结算规则 player_alignment_delta >= 0（正向增减善），
        # 是否扣城镇/宗门声望在详情中单独列出，不再笼统宣称「安全无代价」。
        safe_target = bool(killable and kill_rule >= 0 and kill_rules[kill_rule]["align_delta"] >= 0)

        fixed_talents = []
        seen_talents = set()
        for slot in row.get("talent_slots") or []:
            if not isinstance(slot, dict):
                continue
            tid = _int(slot.get("fixed_talent_id"))
            info = talents.get(str(tid))
            if tid and info and tid not in seen_talents:
                seen_talents.add(tid)
                fixed_talents.append({"id": tid, "name": info["name"]})

        mem_titles = memoria.get(str(npc_id)) or []
        bond_titles = bond_anim.get(str(npc_id)) or []
        topic_items = topics.get(str(npc_id)) or []
        topic_titles = [x["name"] for x in topic_items]
        pers_titles = persuade.get(str(npc_id)) or []

        evil_pos = _evil_pos(evil, evil_lo, evil_hi)
        avatar = _avatar_stem(row.get("portraitIcon"))
        death_raw = row.get("death_narrative_text")
        zh_death = death_raw.get("zh-Hans", "") if isinstance(death_raw, dict) else ""
        natural_text = "寿元" in str(zh_death or "") or "寿元" in str(_text(row.get("death_narrative_text")) or "")

        npcs.append({
            "id": npc_id, "name": name, "avatar": avatar,
            "title": _text(row.get("npcTitle")),
            "sex": sex, "age": age, "sect_id": sect_id,
            "mortal": int(mortal), "remaining_years": remaining_years,
            "lifespan_protected": int(lifespan_protected), "lifespan": lifespan,
            "race": race, "sect": sect, "realm": realm["full"],
            "realm_short": realm["realm"] or realm["full"], "realm_raw": realm["phase"],
            "zero_layer_text": zero_layer_text,
            "npc_rels": npc_rels.get(str(npc_id)) or {},
            "death_natural": int(natural_text),
            "layer": realm["layer"], "layer_order": realm["order"],
            "element": element_names,
            "personality_id": pid, "personality": pLabel,
            "evil": evil, "evil_tier": tier_id(evil_tiers, evil, "min"),
            "evil_pos": evil_pos,
            "repute": repute, "repute_tier": tier_id(repute_tiers, repute, "min"),
            "charm": charm, "charm_tier": tier_id(charm_tiers, charm, "min"),
            "wisdom": wisdom, "wisdom_tier": tier_id(wisdom_tiers, wisdom, "min_wisdom"),
            "dao_capable": int(dao), "spar": int(spar),
            "steal": int(steal), "merchant": int(merchant), "killable": int(killable),
            "can_kill": can_kill, "attackable": int(attackable),
            "safe_target": int(safe_target),
            "slots": len(row.get("talent_slots") or []), "talents": fixed_talents,
            "memoria": len(mem_titles), "memoria_titles": mem_titles[:6],
            "bond_anim": len(bond_titles), "bond_anim_titles": bond_titles[:6],
            "topics": len(topic_items), "topic_titles": topic_titles,
            "topic_items": topic_items,
            "persuade": len(pers_titles),
            "kill_rule": kill_rule,
            "death": _first_text(row.get("death_narrative_text"), 80),
        })

        if placeholder:
            continue
        stats["total"] += 1
        stats["dao_capable"] += 1 if dao else 0
        stats["killable"] += 1 if killable else 0
        stats["safe_target"] += 1 if safe_target else 0
        stats["evil_negative"] += 1 if evil < 0 else 0
        stats["evil_positive"] += 1 if evil > 0 else 0
        stats["merchant"] += 1 if merchant else 0
        stats["with_memoria"] += 1 if mem_titles else 0
        stats["with_bond_anim"] += 1 if bond_titles else 0
        stats["with_topics"] += 1 if topic_titles else 0

    npcs.sort(key=lambda item: item["id"])

    # 闭关会寿终名单：凡人且未受寿命保护、剩余年数小于闭关年数。排除占位 NPC。
    death_risk = []
    for bt in breakthroughs:
        years = bt["years"]
        mortals = [
            {"name": npc["name"], "remaining": npc["remaining_years"]}
            for npc in npcs
            if npc.get("mortal") and npc.get("remaining_years") is not None
            and npc["remaining_years"] < years and not npc.get("lifespan_protected")
            and npc["id"] > 0 and not str(npc.get("name") or "").startswith("匿名")
        ]
        mortals.sort(key=lambda item: item["remaining"])
        death_risk.append({"realm": bt["realm"], "years": years, "mortals": mortals})

    return {"schema": SCHEMA, "npcs": npcs, "meta": meta, "stats": stats,
            "breakthroughs": breakthroughs, "death_risk": death_risk}
