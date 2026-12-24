# -*- coding: utf-8 -*-
"""NPC物品：配置表 → 模块快照（自 meta_update.py 原样搬入）。"""
import re

from meta_update import (
    SCHEMA, _int, _rows, _text, build_realms, build_spaces,
)

# 物品说明里带游戏富文本标记（<color=#ffc600>…</color>、<b>…</b>，以及只给颜色的
# <#7fc368>），展示前要剥掉，否则玩家看到的就是一堆尖括号。只吃掉带标签名或
# 十六进制色的尖括号，避免误伤正常文案。
_RICH_TAG = re.compile(r"</?[A-Za-z][A-Za-z0-9_]*(?:=[^<>]{0,40})?/?>|<#[0-9A-Fa-f]{3,8}>")


def _plain(text):
    """去掉富文本标记与多余空白，得到可直接展示的一行说明。"""
    return " ".join(_RICH_TAG.sub("", str(text or "")).split())


def _float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _constant_values(tables):
    """tbconstants 有主表和多张分表，全部合并后再取常量，避免同键折叠时丢字段。"""
    result = {}
    for name, value in tables.items():
        if name != "tbconstants" and not str(name).startswith("tbconstants."):
            continue
        for row in _rows(value):
            if isinstance(row, dict):
                for key, item in row.items():
                    result[str(key)] = item
    return result


def _collect_drop_items(drop_id, drops, out, seen=None, depth=0):
    """递归展开掉落表：dropList 直接给物品，rewardDropList 指向下一张表。"""
    if not drop_id or depth > 8:
        return
    key = str(drop_id)
    if seen is None:
        seen = set()
    if key in seen:
        return
    seen.add(key)
    row = drops.get(key) or {}
    for variant in row.get("variants") or []:
        if not isinstance(variant, dict):
            continue
        for entry in variant.get("dropList") or []:
            if isinstance(entry, dict) and entry.get("itemId") is not None:
                out.add(_int(entry.get("itemId")))
        for entry in variant.get("rewardDropList") or []:
            if isinstance(entry, dict) and entry.get("rewardDropId") is not None:
                _collect_drop_items(entry.get("rewardDropId"), drops, out, seen, depth + 1)


def _gift_pool_meta(tables):
    """AI 聊天赠礼：按境界档展开四张掉落表，并派生境界分档边界。"""
    constants = _constant_values(tables)
    drops = {str(row.get("id")): row for row in _rows(tables.get("tbrewarddrop") or [])
             if isinstance(row, dict) and row.get("id") is not None}
    keys = (("1", "AINPC_CHAT_REWARD_LIANQI_DROP_ID"),
            ("2", "AINPC_CHAT_REWARD_ZHUJI_DROP_ID"),
            ("3", "AINPC_CHAT_REWARD_JIEDAN_DROP_ID"),
            ("4", "AINPC_CHAT_REWARD_YUANYING_DROP_ID"))
    pools = {}
    for bucket, key in keys:
        items = set()
        _collect_drop_items(_int(constants.get(key)), drops, items)
        pools[bucket] = sorted(items)
    phases = {}
    for row in _rows(tables.get("tbcultivaterealm") or []):
        if not isinstance(row, dict) or row.get("id") is None:
            continue
        values = [_int(x) for x in (row.get("phases") or []) if _int(x) > 0]
        if values:
            phases[_int(row.get("id"))] = min(values)
    limits = [phases[r] - 1 for r in (2, 3, 4) if r in phases]
    return {
        "gift_pools": pools,
        "gift_bucket_limits": limits,
        "gift_cycle_days": _int(constants.get("AINPC_CHAT_REWARD_CYCLE_DAYS")),
        "gift_total_count": _int(constants.get("AINPC_CHAT_REWARD_CYCLE_TOTAL_COUNT")),
        "gift_per_npc_count": _int(constants.get("AINPC_CHAT_REWARD_PER_NPC_MAX_COUNT")),
    }


# 只展示设定文案、不在行内展开效果的类型：材料、药材、器胚、法宝、璞石、妖丹、
# 文玩礼物、货币等。其余类型（功法、心法、丹药、灵物、灵根果等）的说明本身就是
# 效果，直接放进行内。
# 索要判定常量出处：NpcItemDemandTool.CheckItemDemand（排除 itemType=5 与灵石）、
# NpcItemDemandTool.TryGetEffectiveIntimacyDeduction（GetRule(type=1, realmId) 折算系数），
# 天赋「索要好感消耗降低」来自 NpcInteractOutGameEffectDomain.ApplyDemandIntimacyCostDiscount
# （effectDomain=17、sourceType=4 的天赋节点表达式，上限 50%）。
DEMAND_COST_RULE_TYPE = 1
DEMAND_EXCLUDED_TYPE = 5
_DEMAND_EFFECT_DOMAIN = 17
_NPC_INTERACT_EFFECT_DOMAIN = 17
_TALENT_NODE_SOURCE = 4
_CONDITION_EXPR_SOURCE = 5
_TALENT_DISCOUNT_CAP = 50
_STEAL_BONUS_KEY = "偷窃成功率加成"
_STEAL_OVERRIDE_KEY = "偷窃成功率覆盖"
_QUEST_HELD_KEY = "任务持有"


def _expr_head(node):
    """归一 Luban.Expr AST 节点为 (kind, value/name, args)；兼容 list-tag 与 dict 包装。"""
    if isinstance(node, list) and len(node) == 2 and isinstance(node[1], dict):
        tag, body = node
        if tag in ("int", "string"):
            return tag, body.get("value"), []
        if tag == "variable":
            return "op", body.get("name"), []
        if tag == "index":
            _k, val, _a = _expr_head(body.get("index"))
            return "index", val, []
        if tag == "call":
            return _expr_head(body)
        if tag == "list":
            return "list", None, body.get("elements") or []
    if isinstance(node, dict):
        if "func" in node:
            kind, name, fargs = _expr_head(node["func"])
            args = node.get("args") or node.get("arguments") or fargs or []
            return kind, name, args
        if "name" in node and "target" not in node:
            return "op", node.get("name"), node.get("arguments") or node.get("args") or []
        if "target" in node:
            kind, name, fargs = _expr_head(node.get("target"))
            args = node.get("arguments") or node.get("args") or fargs or []
            return kind, name, args
    return None, None, []


def _expr_scalar_args(args):
    """把参数 AST 转成 int 或 int 列表（列表参数仅收 int 元素）。"""
    out = []
    for arg in args or []:
        kind, val, children = _expr_head(arg)
        if kind == "int":
            out.append(_int(val))
        elif kind == "list":
            out.append([_int(_expr_head(x)[1]) for x in children
                        if _expr_head(x)[0] == "int"])
        else:
            out.append(None)
    return out


def _find_dsl_args(exprs, key_name):
    """找出 effectExprs 中所有 `NPC交互[key_name](...)` 调用的参数列表。"""
    found = []

    def walk(node):
        kind, name, args = _expr_head(node)
        if kind == "index" and name == key_name and args:
            found.append(_expr_scalar_args(args))
            return
        if isinstance(node, list):
            for child in node:
                walk(child)
        elif isinstance(node, dict):
            for key, value in node.items():
                if key != "location":
                    walk(value)

    for item in exprs or []:
        if isinstance(item, dict):
            walk(item)
    return found


def _quest_condition_tree(node):
    """把 sourceType=5 的 tbconditionexpr.condition 简化为任务持有布尔树（仅静态可判定项）。"""
    kind, name, args = _expr_head(node)
    if kind == "index" and name == _QUEST_HELD_KEY:
        vals = _expr_scalar_args(args)
        qid = vals[0] if vals and isinstance(vals[0], int) else 0
        return {"op": "quest", "id": qid} if qid > 0 else None
    op_map = {"或": "or", "且": "and", "非": "not"}
    if kind in ("op", "index") and name in op_map and args:
        children = [_quest_condition_tree(a) for a in args]
        if any(c is None for c in children):
            return None
        op = op_map[name]
        if op == "not":
            return {"op": "not", "item": children[0]} if len(children) == 1 else None
        return {"op": op, "items": children}
    return None


def _steal_talent_bonuses(tables, node_ids):
    """domain=17、天赋来源(sourceType=4) 的「偷窃成功率加成」按节点累加百分比。"""
    bonuses = {}
    for er in _rows(tables.get("tbexploreleveloutgameeffect") or []):
        if not isinstance(er, dict):
            continue
        nid = _int(er.get("sourceId"))
        if (_int(er.get("effectDomain")) != _NPC_INTERACT_EFFECT_DOMAIN
                or _int(er.get("sourceType")) != _TALENT_NODE_SOURCE
                or (node_ids and nid not in node_ids)):
            continue
        for args in _find_dsl_args(er.get("effectExprs"), _STEAL_BONUS_KEY):
            if args and isinstance(args[0], int):
                bonuses[str(nid)] = bonuses.get(str(nid), 0) + args[0]
    return bonuses


def _steal_overrides(tables):
    """domain=17、条件表达式来源(sourceType=5) 的「偷窃成功率覆盖」规则（保留配置顺序）。"""
    cond_rows = { _int(r.get("id")): r.get("condition")
                  for r in _rows(tables.get("tbconditionexpr") or [])
                  if isinstance(r, dict) and r.get("id") is not None }
    out = []
    for er in _rows(tables.get("tbexploreleveloutgameeffect") or []):
        if not isinstance(er, dict):
            continue
        if (_int(er.get("effectDomain")) != _NPC_INTERACT_EFFECT_DOMAIN
                or _int(er.get("sourceType")) != _CONDITION_EXPR_SOURCE):
            continue
        for args in _find_dsl_args(er.get("effectExprs"), _STEAL_OVERRIDE_KEY):
            if len(args) < 4 or not isinstance(args[0], int) or not isinstance(args[1], list):
                continue
            item_ids = sorted({x for x in args[1] if isinstance(x, int) and x > 0})
            if args[0] <= 0 or not item_ids or not isinstance(args[2], int) or not isinstance(args[3], int):
                continue
            sid = _int(er.get("sourceId"))
            out.append({
                "id": _int(er.get("id")),
                "source_id": sid,
                "unlock": _int(er.get("unlockValue"), 1),
                "npc_id": args[0],
                "item_ids": item_ids,
                "base_rate": args[2],
                "qte_bonus": args[3],
                "condition": _quest_condition_tree(cond_rows.get(sid)) if sid in cond_rows else None,
            })
    return out


def _extract_demand_discount_pct(exprs):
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
                if key not in ("location", "arguments"):
                    walk(value, in_args)

    for item in (exprs or []):
        if isinstance(item, dict):
            walk(item.get("func"), False)
    if "索要好感消耗降低" in key_hits and ints:
        return max(0, min(_TALENT_DISCOUNT_CAP, ints[0]))
    return 0


def _action_meta(action_id, interact_rows):
    if not action_id:
        return None
    row = interact_rows.get(action_id) or {}
    return {
        "id": action_id,
        "limit": _int(row.get("useLimit")),
        "cycle_type": _int(row.get("resetCycleType")),
        "cycle_value": _int(row.get("resetCycleValue")),
    }


def _rule_meta(tables, constants):
    phase_rows = {_int(r.get("id")): r for r in _rows(tables.get("tbcultivatephase") or [])
                  if isinstance(r, dict) and r.get("id") is not None}
    layers = {}
    for row in _rows(tables.get("tbcultivatelayer") or []):
        if not isinstance(row, dict) or row.get("id") is None:
            continue
        pr = phase_rows.get(_int(row.get("phase"))) or {}
        pname, lno = _text(pr.get("phase_name")).strip(), _int(row.get("layer"))
        label = ("%s·第%d层" % (pname, lno)) if pname and lno else (pname or "未识别境界")
        layers[str(_int(row.get("id")))] = {"realm": _int(pr.get("realm")), "name": label}
    demand_rules = {}
    for rr in _rows(tables.get("tbnpcinteractaffinitycostrule") or []):
        if isinstance(rr, dict) and _int(rr.get("type")) == DEMAND_COST_RULE_TYPE:
            demand_rules[str(_int(rr.get("realmId")))] = {
                "mult": _int(rr.get("efficiencyMultiplier")),
                "step": _int(rr.get("roundingStep")),
            }
    node_ids = {_int(r.get("id")) for r in _rows(tables.get("tbtalentpathnode") or [])
                if isinstance(r, dict) and r.get("id") is not None}
    discounts = {}
    for er in _rows(tables.get("tbexploreleveloutgameeffect") or []):
        if not isinstance(er, dict):
            continue
        nid = _int(er.get("sourceId"))
        if (_int(er.get("effectDomain")) == _DEMAND_EFFECT_DOMAIN
                and _int(er.get("sourceType")) == _TALENT_NODE_SOURCE and nid in node_ids):
            pct = _extract_demand_discount_pct(er.get("effectExprs"))
            if pct:
                discounts[str(nid)] = discounts.get(str(nid), 0) + pct
    interact_rows = {_int(r.get("id")): r for r in _rows(tables.get("tbinteractaction") or [])
                     if isinstance(r, dict) and r.get("id") is not None}
    month_rows = sorted((r for r in _rows(tables.get("tbgametimemonth") or [])
                         if isinstance(r, dict) and _int(r.get("dayCnt")) > 0),
                        key=lambda r: _int(r.get("id")))
    excluded = []
    for x in constants.get("STEAL_EXCLUDED_ITEM_TYPES") or []:
        v = _int(x, -1)
        if v >= 0 and v not in excluded:
            excluded.append(v)
    return {
        "steal_excluded_types": sorted(excluded),
        "steal_sub_level_limit": (_int(constants.get("STEAL_REALM_SUB_LEVEL_LIMIT"))
                                  if constants.get("STEAL_REALM_SUB_LEVEL_LIMIT") is not None else None),
        "steal_layer_rates": {
            "normal": _float(constants.get("STEAL_REALM_LAYER_RATE")),
            "gap5": _float(constants.get("STEAL_REALM_LAYER_RATE_GAP5")),
            "gap10": _float(constants.get("STEAL_REALM_LAYER_RATE_GAP10")),
        },
        # 偷窃成功率链路（StealManager.TryBuildQteContext / ResolvePlayerLuckRate）：
        # ResolvePlayerLuckRate: min(STEAL_LUCK_MAX, Round(STEAL_LUCK_RATE * luckAttr)) / 100
        "steal_luck": {
            "attr_id": _int(constants.get("STEAL_LUCK_ATTRIBUTE_ID")),
            "rate": _float(constants.get("STEAL_LUCK_RATE")),
            "max": _int(constants.get("STEAL_LUCK_MAX")),
        },
        "steal_talent_bonuses": _steal_talent_bonuses(tables, node_ids),
        "steal_overrides": _steal_overrides(tables),
        "layers": layers,
        "demand_rules": demand_rules,
        "demand_discounts": discounts,
        "demand_excluded_types": [DEMAND_EXCLUDED_TYPE],
        "spirit_stone_id": _int(constants.get("SPIRIT_STONE_ITEM_ID")),
        "initial_max_intimacy": _int(constants.get("INITIAL_MAX_INTIMACY")),
        "demand_action": _action_meta(
            _int(constants.get("NPC_DIALOGUE_ITEM_DEMAND_INTERACT_ACTION_ID")), interact_rows),
        "steal_action": _action_meta(
            _int(constants.get("NPC_DIALOGUE_STEAL_INTERACT_ACTION_ID")), interact_rows),
        "month_days": [_int(r.get("dayCnt")) for r in month_rows],
    }


LORE_TYPES = frozenset({4, 5, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 20, 21, 93, 99})
SCOPE_BOTH = ("战斗内外均可使用", "戰鬥內外均可使用", "usable in and out of battle")
SCOPE_BATTLE = ("仅限战斗中使用", "僅限戰鬥中使用", "can only be used in combat")


def _split_scope(text):
    """丹药说明末尾的使用范围拆成标签，正文只留效果。"""
    raw = text or ""
    low = raw.lower()
    for phrase in SCOPE_BOTH:
        if phrase.lower() in low:
            return raw.replace(phrase, "").strip(" ·，,。\n"), "战斗内/外可用"
    for phrase in SCOPE_BATTLE:
        if phrase.lower() in low:
            return raw.replace(phrase, "").strip(" ·，,。\n"), "仅限战斗"
    return raw, ""


def _item_extras(items, tables):
    """按品类补五行与用途标签；五行只从配置里的真实来源推导，缺失就不显示。"""
    elements = {_int(r.get("id")): _text(r.get("element_name"))
                for r in _rows(tables.get("tbelement") or []) if isinstance(r, dict)}
    materials = {}
    for row in _rows(tables.get("tbalchemymaterial") or []):
        if isinstance(row, dict):
            materials[_int(row.get("id"))] = (_int(row.get("element_type")),
                                             _int(row.get("spirit_value")))
    herbs = {}
    for row in _rows(tables.get("tbpillherb") or []):
        if isinstance(row, dict) and row.get("item_id") is not None:
            herbs[_int(row.get("item_id"))] = (_int(row.get("element")), _int(row.get("tier")),
                                              bool(row.get("is_rare")))
    skills = {_int(r.get("item_id")): r for r in _rows(tables.get("tbskill") or [])
              if isinstance(r, dict) and _int(r.get("item_id"))}
    passives = {_int(r.get("item_id")): r for r in _rows(tables.get("tbpassiveskill") or [])
                if isinstance(r, dict) and _int(r.get("item_id"))}
    attributes = {_int(r.get("id")): _text(r.get("name"))
                  for r in _rows(tables.get("tbattribute") or []) if isinstance(r, dict)}
    prototypes, outputs = {}, {}
    for row in _rows(tables.get("tbalchemyprototype") or []):
        if not isinstance(row, dict) or row.get("id") is None:
            continue
        pid = _int(row.get("id"))
        prototypes[pid] = row
        elems = [_int(e.get("element_type")) for e in (row.get("effects") or [])
                 if isinstance(e, dict) and _int(e.get("element_type"))]
        element = elems[0] if elems else 0
        for tier in row.get("score_tiers") or []:
            oid = _int(tier.get("output_item_id")) if isinstance(tier, dict) else 0
            if oid:
                old = outputs.get(oid)
                if old is None or (not old[0] and element):
                    outputs[oid] = (element, pid)
    for key, item in items.items():
        iid = _int(key)
        tid = item.get("type_id") or 0
        element, tags, detail = 0, [], ""
        if tid == 9 and iid in materials:
            element, spirit = materials[iid]
            if spirit:
                tags.append("灵气 %d" % spirit)
        elif tid in (21, 99) and iid in herbs:
            element, tier, rare = herbs[iid]
            if tier:
                tags.append("%d 阶" % tier)
            if rare:
                tags.append("稀有")
        elif tid == 8 and iid in prototypes:
            proto = prototypes[iid]
            elems = [_int(e.get("element_type")) for e in (proto.get("effects") or [])
                     if isinstance(e, dict) and _int(e.get("element_type"))]
            element = elems[0] if elems else 0
            outs = []
            for tier in proto.get("score_tiers") or []:
                oid = _int(tier.get("output_item_id")) if isinstance(tier, dict) else 0
                if oid and oid not in outs:
                    outs.append(oid)
            out_name = (items.get(str(outs[0])) or {}).get("name") if outs else ""
            if out_name:
                tags.append("可炼 %s" % out_name)
            spirit = _int(proto.get("recommended_total_spirit"))
            if spirit:
                tags.append("推荐灵气 %d" % spirit)
            tiers = [t for t in (proto.get("score_tiers") or []) if isinstance(t, dict)]
            if tiers:
                best = max(tiers, key=lambda t: _int(t.get("score_min")))
                attrs = []
                for attr in best.get("attributes") or []:
                    if not isinstance(attr, dict):
                        continue
                    name = attributes.get(_int(attr.get("type"))) or ""
                    if name:
                        attrs.append("%s +%s" % (name, attr.get("value")))
                if attrs:
                    detail = "最高评价属性：" + "、".join(attrs)
        elif tid in (16, 17) and iid in outputs:
            element = outputs[iid][0]
        elif tid == 95 and iid in skills:
            element = _int(skills[iid].get("element"))
        elif tid == 3 and iid in passives:
            element = _int(passives[iid].get("element"))
        if tid in (18, 19):
            effect, scope = _split_scope(item.get("desc") or "")
            if scope:
                tags.append(scope)
        else:
            effect = "" if tid in LORE_TYPES else (item.get("desc") or "")
        if item.get("can_gift"):
            tags.append("可赠予NPC")
        # 没有五行也没有用途标签的品类（如璞石、炼丹炉、缺少炼器配置的器胚），
        # 退回到展示说明本身，避免行内只剩一个名字。
        if not effect and not tags and not element:
            effect = item.get("desc") or ""
        item["element"] = element
        item["element_name"] = elements.get(element, "")
        item["tags"] = tags
        item["detail"] = detail
        item["effect"] = effect


def _source_index(items, tables):
    from app import tablekit
    from app.game_data.delivery import delivery_index
    from app.game_data.item_sources import drop_index, monster_catalog, sources as item_sources

    ids = set(map(int, items))
    teams = monster_catalog(tables, ids, drop_index(tables))
    sources = item_sources(tables, ids, teams)
    for key, item in items.items():
        labels = []
        for row in sources.get(int(key), []):
            detail = row.get("detail") or ""
            if row["kind"] == "unknown":
                continue
            if detail == "任务表未找到具体奖励":
                detail = ""
            label = row.get("label") or ""
            if tablekit.TEXT_LANGUAGE.startswith("en"):
                if row["kind"] == "steal":
                    label = "Steal"
                    detail = detail.replace("基础成功率", "Base chance").replace("（需 NPC 持有）", " (if held by NPC)")
                else:
                    for zh, en in (("商店供应", "Shop"), ("奇遇结局", "Encounter ending"),
                                   ("诸天开藏 · 大秘宝", "Exploration treasure"),
                                   ("镇劫之役", "World boss"), ("赛事排名奖励", "Tournament reward")):
                        label = label.replace(zh, en)
                    detail = (detail.replace("普通妖兽", "Common monster").replace("稀有妖兽", "Rare monster")
                              .replace("拍品", "auction lot").replace("炼丹配方", "Pill recipe"))
            labels.append(" · ".join(filter(None, [label, detail])))
        item["sources"] = list(dict.fromkeys(labels))
        item["uses"] = []
    en = tablekit.TEXT_LANGUAGE.startswith("en")
    for recipe in tablekit._table_rows(tables.get("tbpillrecipe")):
        item = items.get(str(recipe.get("item_id")))
        name = _plain(recipe.get("name"))
        if item and name:
            label = ("Alchemy recipe · " if en else "炼丹 · 丹方「") + name + ("" if en else "」")
            if label not in item["sources"]:
                item["sources"].insert(0, label)
    quest_names = {r.get("id"): _plain(r.get("name")) for r in tablekit._table_rows(tables.get("tbquest"))}
    for cfg in tablekit._table_rows(tables.get("tbsignatureartifact")):
        item = items.get(str(cfg.get("id")))
        name = quest_names.get(cfg.get("selection_quest_id"))
        if item and cfg.get("story_selectable") and cfg.get("obtain_quest_id") and name:
            item["sources"].insert(0, ("Story selection · " if en else "剧情择主 · ") + name)
    for q in delivery_index(tables).values():
        for target in q["targets"]:
            for n in target["needs"]:
                item = items.get(str(n["id"]))
                if item is None:
                    continue
                for label in n["sources"]:
                    if label not in item["sources"]:
                        item["sources"].append(label)
                use = {k: q[k] for k in ("id", "name", "main")}
                use.update(count=n["count"], submit=n["submit"])
                if use not in item["uses"]:
                    item["uses"].append(use)


def build_items(tables):
    """NPC物品：名称、类型、品质、偷窃参数、索要模板、可赠私物与持有者的可偷状态。"""
    item_types = {}
    item_type_hide = {}
    for row in _rows(tables["tbitemtype"]):
        if isinstance(row, dict) and row.get("id") is not None:
            item_types[str(row["id"])] = _text(row.get("typeName"))
            item_type_hide[_int(row["id"])] = bool(row.get("hideInBag"))
    steals = {str(r.get("id")): r for r in _rows(tables["tbsteal"]) if isinstance(r, dict)}
    items = {}
    for row in _rows(tables["tbitem"]):
        if not isinstance(row, dict) or row.get("id") is None:
            continue
        rule = steals.get(str(row.get("steal_id"))) if row.get("steal_id") else None
        steal = None
        if rule:
            rate_raw = _float(rule.get("rate_base"))
            steal = {
                "rate": int(round(rate_raw * 100)),
                "rate_raw": rate_raw,
                # tbsteal.steal_bonus_rate 对应 StealQteContext.BonusRate（QTE 黄条命中加成）
                "bonus_rate": int(round(_float(rule.get("steal_bonus_rate")) * 100)),
                "count": rule.get("steal_count") or 1,
                "kill": bool(rule.get("trigger_kill")),
                "intimacy": rule.get("intimacy_delta_self") or 0,
                "alignment": rule.get("alignment_delta_success") or 0,
            }
        items[str(row["id"])] = {
            "name": _text(row.get("itemName")) or ("未识别物品"),
            "type": item_types.get(str(row.get("itemType")), "") or "未分类",
            "type_id": _int(row.get("itemType")),
            "hide_in_bag": item_type_hide.get(_int(row.get("itemType")), False),
            "quality": row.get("quality"),
            "price": row.get("price"),
            # 物品说明：完整文案留给悬停，行内是否展示由 _item_extras 按品类决定。
            "desc": _plain(_text(row.get("itemDesc"))),
            "can_gift": bool(row.get("canGift")),
            "steal": steal,
            "demand": bool(row.get("canDemand")),
            "demand_cost": _int(row.get("intimacy_deduction")),
            "req_layer": _int(row.get("required_cultivation")),
            "realm_id": _int(row.get("cultivateRealm")),
        }
    realms = build_realms(tables)
    for r in _rows(tables.get("tbcultivaterealm") or []):
        if isinstance(r, dict) and r.get("id") is not None and not _text(r.get("realm_name")):
            realms[str(r["id"])] = "未知境界"
    # 索要：tbnpcbagrule 按 NPC 配置指向索要模板，模板里是该 NPC 可被索要的固定物品池。
    templates = {str(r.get("id")): r for r in _rows(tables["tbnpcitemdemandholdtemplate"])
                 if isinstance(r, dict) and r.get("id") is not None}
    demands = {}
    supplies = {}
    for rule in _rows(tables["tbnpcbagrule"]):
        if not isinstance(rule, dict) or rule.get("npcId") is None:
            continue
        npc_key = str(rule.get("npcId"))
        supply = {_int(entry.get("itemId")) for entry in (rule.get("supplyItemList") or [])
                  if isinstance(entry, dict) and entry.get("itemId") is not None}
        if supply:
            supplies[npc_key] = sorted(supply)
        template = templates.get(str(rule.get("demandTemplateId")))
        if not template:
            continue
        ids = []
        for entry in template.get("demandItemList") or []:
            if isinstance(entry, dict) and entry.get("itemId") is not None:
                ids.append(_int(entry.get("itemId")))
        if ids:
            demands[str(rule.get("npcId"))] = ids
    tiers = []
    for row in _rows(tables["tbnpcintimacy"]):
        if not isinstance(row, dict) or row.get("intimacyRequirement") is None:
            continue
        name = _text(row.get("intimacyName")).replace("\u200b", "").strip()
        if not name:
            continue
        tiers.append({"name": name, "need": _int(row.get("intimacyRequirement"))})
    tiers.sort(key=lambda t: t["need"])
    npc_rows = [r for r in _rows(tables["tbnpcbasecfg"]) if isinstance(r, dict)]
    # 若整张表都没有 can_steal 字段，视为该版本取消了这层限制，改由物品参数单独判定。
    has_flag = any("can_steal" in row for row in npc_rows)
    npcs = {}
    for row in npc_rows:
        if row.get("id") is None:
            continue
        layer = row.get("propLayerId")
        npcs[str(row["id"])] = {
            "name": _text(row.get("npcName")) or _text(row.get("npcTitle")) or "未识别角色",
            "realm": realms.get(str(layer or 0)) or _text(row.get("layerZeroShowText")) or "凡人",
            "layer_id": _int(layer),
            "can_steal": bool(row.get("can_steal", True)) if has_flag else True,
            "demand": demands.get(str(row["id"])) or [],
            "supply": supplies.get(str(row["id"])) or [],
        }
    if not items:
        raise ValueError("物品配置为空")
    _item_extras(items, tables)
    _source_index(items, tables)
    spaces = build_spaces(tables)
    space_rows = {str(_int(r.get("id"))): r for r in _rows(tables.get("tbspace") or [])
                  if isinstance(r, dict) and r.get("id") is not None}
    for key, space in spaces.items():
        row = space_rows.get(key)
        if row is not None and not _text(row.get("spaceName")):
            old = "地点 %s" % row["id"]
            space["name"] = "未知地点"
            space["path"] = ["未知地点" if p == old else p for p in (space.get("path") or [])]
            space["region"] = space["path"][0] if space["path"] else "未知地点"
    result = {"schema": SCHEMA, "items": items, "npcs": npcs, "intimacy": tiers,
              "spaces": spaces, "realms": realms}
    result.update(_gift_pool_meta(tables))
    result.update(_rule_meta(tables, _constant_values(tables)))
    return result


# 插件统一入口
build = build_items
