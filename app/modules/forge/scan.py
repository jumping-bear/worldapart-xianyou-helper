# -*- coding: utf-8 -*-
"""炼器扫描。"""
from ...common import bag_entries
from ...page.styles import QUALITY_NAMES as ITEM_QUALITY_NAMES


def _forge_int(value, default=0):
    try:
        if value is None or isinstance(value, bool):
            return default
        return int(value)
    except (TypeError, ValueError, OverflowError):
        try:
            return int(float(value))
        except (TypeError, ValueError, OverflowError):
            return default


def _forge_number(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    text = "%.2f" % number
    return text.rstrip("0").rstrip(".") or "0"


def item_quality_name(quality):
    """物品/词条品质显示名：与 ITEM_QUALITY_DICT 同源，越界回退数字，不编造名称。"""
    if quality is None:
        return ""
    qid = _forge_int(quality, -1)
    if qid < 0:
        return ""
    if qid < len(ITEM_QUALITY_NAMES):
        return ITEM_QUALITY_NAMES[qid]
    return str(qid)


def _pity_entry(realm_id, quality_id, total, done):
    count = max(0, _forge_int(done, 0))
    left = max(0, total - count)
    # 游戏先令计数 +1，再判定 count + 1 >= pity_count（TryFindTriggeredPityQuality）。
    return {
        "realm": realm_id, "quality": quality_id,
        "quality_name": item_quality_name(quality_id),
        "count": count, "total": total, "left": left,
        "next": count + 1 >= total,
    }


def _reach_recommended_spirit(proto_id, need_rows, rec_total, mats_by_elem):
    """复刻游戏 CanReachRecommendedSpirit（LubanExprAtomic.AlchemyExprSpace）的保守估算。

    每个需求五行按单件灵性从低到高取至多需求件数（排除器胚自身留 1 件），累计灵性；
    任一需求五行可用件数为 0 则不可达，否则总灵性 >= recommended_total_spirit 即达标。
    """
    req_by_elem = {}
    for req in need_rows or []:
        value = _forge_int(req.get("v"), 0)
        if value > 0:
            elem = str(_forge_int(req.get("e"), 0))
            req_by_elem[elem] = req_by_elem.get(elem, 0) + value
    if not req_by_elem:
        return 0, False
    total_spirit = 0
    for elem, req_value in req_by_elem.items():
        used = 0
        for mat_id, count, spirit in mats_by_elem.get(elem, ()):
            if used >= req_value:
                break
            avail = count - (1 if mat_id == proto_id else 0)
            if avail <= 0 or spirit <= 0:
                continue
            take = min(avail, req_value - used)
            used += take
            total_spirit += take * spirit
        if used == 0:
            return total_spirit, False
    return total_spirit, total_spirit >= _forge_int(rec_total, 0)


def scan_forge(obj, meta):
    """整理炼器进度：等级天赋、器胚与材料库存、法宝器契词条与洗练保底。"""
    obj = obj if isinstance(obj, dict) else {}
    player = obj.get("playerModel") or {}
    alchemy = player.get("alchemy") or {}
    if not isinstance(alchemy, dict):
        alchemy = {}
    meta = meta or {}
    prototypes = {str(p.get("id")): p for p in (meta.get("prototypes") or []) if isinstance(p, dict)}
    materials = meta.get("materials") or {}
    item_meta = meta.get("items") or {}
    attributes = meta.get("attributes") or {}
    elements = meta.get("elements") or {}
    slots = meta.get("slots") or {}
    realms = meta.get("realms") or {}
    tier_names = {str(t.get("id")): t.get("name") for t in (meta.get("score_tiers") or [])
                  if isinstance(t, dict)}
    affix_pool = meta.get("affix_pool") or {}

    pity_limit, pity_done = {}, {}
    for row in meta.get("pity") or []:
        if not isinstance(row, dict):
            continue
        total = _forge_int(row.get("count"), 0)
        if total <= 0:
            continue
        key = (_forge_int(row.get("realm"), 0), _forge_int(row.get("quality"), 0))
        pity_limit[key] = total
    for row in alchemy.get("alchemy_wash_pity_counters") or []:
        if isinstance(row, dict):
            qid = row.get("artifact_quality_id")
            if qid is None:
                qid = row.get("affix_quality_id")
            key = (_forge_int(row.get("realm_id"), 0), _forge_int(qid, 0))
            pity_done[key] = max(0, _forge_int(row.get("count"), 0))

    # 词条池 -> 该池包含的词条品质（TryFindTriggeredPityQuality 只判定洗练池包含的品质）。
    pool_qualities = {}
    for row in affix_pool.values():
        if isinstance(row, dict):
            pid = _forge_int(row.get("pool"), 0)
            pool_qualities.setdefault(pid, set()).add(_forge_int(row.get("quality"), 0))

    def item_info(item_id):
        info = item_meta.get(str(item_id)) or []
        if not info:
            return "未识别物品", None, None
        name = info[0] if len(info) > 0 and isinstance(info[0], str) else ""
        quality = _forge_int(info[1]) if len(info) > 1 and info[1] is not None else None
        realm_id = _forge_int(info[2]) if len(info) > 2 and info[2] is not None else None
        return name or "未识别物品", quality, realm_id

    def realm_name(realm_id):
        return realms.get(str(realm_id)) or "未识别境界"

    def slot_name(slot_id):
        return slots.get(str(slot_id)) or "未识别部位"

    def elem_name(element_id):
        return elements.get(str(element_id)) or "未识别元素"

    entries = bag_entries(player.get("bag"))
    owned = {}
    for entry in entries:
        item_id = entry.get("item_id")
        if item_id is None:
            continue
        raw_count = entry.get("count")
        count = 1 if raw_count is None else _forge_int(raw_count, 0)
        if count > 0:
            key = str(item_id)
            owned[key] = owned.get(key, 0) + count

    # 材料盘点：按五行汇总件数与灵性
    material_rows, element_totals, mats_by_elem = [], {}, {}
    for material_id, info in materials.items():
        if not isinstance(info, dict):
            continue
        count = owned.get(str(material_id), 0)
        if count <= 0:
            continue
        element = _forge_int(info.get("element"), 0)
        spirit = _forge_int(info.get("spirit"), 0)
        mid_int = _forge_int(material_id, 0)
        material_rows.append({
            "id": mid_int, "name": info.get("name") or "未识别物品",
            "element": element, "spirit": spirit,
            "quality": _forge_int(info.get("quality"), 0) if info.get("quality") is not None else None,
            "realm": _forge_int(info.get("realm"), 0),
            "count": count,
        })
        bucket = element_totals.setdefault(str(element), {"count": 0, "spirit": 0})
        bucket["count"] += count
        bucket["spirit"] += count * spirit
        mats_by_elem.setdefault(str(element), []).append((mid_int, count, spirit))
    material_rows.sort(key=lambda r: (r["element"], -r["spirit"], r["id"]))
    for mat_list in mats_by_elem.values():
        # BuildOwnedMaterialsByElement：单件灵性升序，同灵性按物品 id 降序。
        mat_list.sort(key=lambda item: (item[2], -item[0]))
    element_rows = sorted(
        ({"element": _forge_int(key), "name": elem_name(_forge_int(key)),
          "count": value["count"], "spirit": value["spirit"]}
         for key, value in element_totals.items()),
        key=lambda r: r["element"])

    # 我的器胚与五行缺口、推荐灵性可达性
    embryos = []
    for prototype_id, proto in prototypes.items():
        pid_int = _forge_int(prototype_id, 0)
        count = owned.get(prototype_id, 0)
        if not count or not isinstance(proto, dict):
            continue
        need = []
        for req in proto.get("need") or []:
            element = str(_forge_int(req.get("e"), 0))
            have = (element_totals.get(element) or {}).get("count", 0)
            req_v = _forge_int(req.get("v"), 0)
            need.append({"e": _forge_int(req.get("e"), 0), "name": elem_name(_forge_int(req.get("e"), 0)),
                         "need": req_v, "have": have, "gap": max(0, req_v - have)})
        proto_realm = _forge_int(proto.get("realm"), 0)
        proto_slot = _forge_int(proto.get("slot"), 0)
        rec_total = _forge_int(proto.get("rec_total"), 0)
        reach_spirit, can_reach = _reach_recommended_spirit(
            pid_int, proto.get("need"), rec_total, mats_by_elem)
        embryos.append({
            "id": pid_int, "name": proto.get("name") or "未识别物品", "count": count,
            "realm": proto_realm, "realm_name": realm_name(proto_realm),
            "slot": proto_slot, "slot_name": slot_name(proto_slot),
            "board": _forge_int(proto.get("board"), 0), "need": need,
            "rec_total": rec_total, "reach_spirit": reach_spirit, "can_reach": can_reach,
            "effects": proto.get("effects") or [],
        })
    embryos.sort(key=lambda r: (r["realm"], r["slot"], r["id"]))

    # 已炼成的法宝
    artifacts = []
    for entry in entries:
        if "alchemy_proto_item_id" not in entry:
            continue
        item_id = entry.get("item_id")
        name, quality, item_realm = item_info(item_id)
        proto = prototypes.get(str(entry.get("alchemy_proto_item_id"))) or {}
        # Wash 的 realmId 取自法宝物品 TbItem.cultivateRealm，其次退回器胚境界。
        artifact_realm = _forge_int(item_realm if item_realm is not None else proto.get("realm"), 0)
        tier_id = _forge_int(entry.get("alchemy_tier_id"), 0)
        affixes = []
        for pending, saved in ((False, entry.get("alchemy_affixes") or []),
                               (True, entry.get("pending_alchemy_affixes") or [])):
            for affix in saved:
                if not isinstance(affix, dict):
                    continue
                config = affix_pool.get(str(affix.get("config_id"))) or {}
                cfg_text = config.get("text") if isinstance(config, dict) else None
                text = cfg_text or "未识别词条"
                num = _forge_number(affix.get("value"))
                if num is None and isinstance(config, dict):
                    lo, hi = _forge_number(config.get("min")), _forge_number(config.get("max"))
                    num = (lo + "~" + hi) if lo is not None and hi is not None else None
                affixes.append({
                    "text": text.replace("{0}", num if num is not None else "—"),
                    "quality": _forge_int(config.get("quality") if isinstance(config, dict) else 0, 0),
                    "pending": pending, "raw": bool(cfg_text),
                })
        pools = [_forge_int(eff.get("pool"), 0) for eff in (proto.get("effects") or [])
                 if isinstance(eff, dict) and _forge_int(eff.get("pool"), 0)]
        artifact_pity = []
        for (realm_id, quality_id), total in sorted(pity_limit.items()):
            if realm_id != artifact_realm:
                continue
            if pools and not any(quality_id in pool_qualities.get(pid, set()) for pid in pools):
                continue
            artifact_pity.append(_pity_entry(realm_id, quality_id, total,
                                            pity_done.get((realm_id, quality_id), 0)))
        attrs = []
        for attr in entry.get("alchemy_attrs") or []:
            if isinstance(attr, (list, tuple)) and len(attr) >= 2:
                attr_id = _forge_int(attr[0], -1)
                attrs.append([attributes.get(str(attr_id)) or "未识别属性", _forge_int(attr[1], 0)])
        proto_slot = _forge_int(proto.get("slot"), 0)
        artifacts.append({
            "uid": entry.get("uid"), "item_id": item_id, "name": name,
            "quality": quality, "realm": artifact_realm, "realm_name": realm_name(artifact_realm),
            "slot": proto_slot, "slot_name": slots.get(str(proto.get("slot"))) or "",
            "proto": _forge_int(entry.get("alchemy_proto_item_id"), 0),
            "proto_name": proto.get("name") or "",
            "crafted": bool(entry.get("alchemy_crafted")),
            "tier": tier_id, "tier_name": tier_names.get(str(tier_id)) or "",
            "score": _forge_int(entry.get("alchemy_score"), 0),
            "equipped": bool(entry.get("is_equipped")),
            "attrs": attrs,
            "affixes": affixes,
            "wash": [{"e": _forge_int(effect.get("e"), 0),
                      "name": elements.get(str(effect.get("e"))) or "",
                      "material": effect.get("mat_name") or "未识别物品",
                      "count": _forge_int(effect.get("count"), 1) or 1}
                     for effect in (proto.get("effects") or []) if isinstance(effect, dict)],
            "pity": artifact_pity,
        })
    artifacts.sort(key=lambda r: (not r["equipped"], -r["score"], r["name"]))

    level_rows = sorted((r for r in (meta.get("levels") or []) if isinstance(r, dict)),
                        key=lambda r: _forge_int(r.get("level"), 0))
    level_nums = [_forge_int(r.get("level"), 0) for r in level_rows]
    raw_level = _forge_int(alchemy.get("alchemy_level"), 0)
    if level_nums:
        # 对齐 AlchemyModel.NormalizedLevel：夹在 1（配置最低级）与配置最高级之间。
        level = max(min(level_nums), min(max(level_nums), raw_level))
    else:
        level = max(0, raw_level)
    level_info = next((r for r in level_rows if _forge_int(r.get("level"), 0) == level), {})
    is_max_level = bool(level_nums and level >= max(level_nums))
    talent_names = {str(t.get("id")): t.get("name") for t in (meta.get("talents") or [])
                    if isinstance(t, dict)}
    best_tier = _forge_int(alchemy.get("alchemy_highest_crafted_tier_id"), 0)
    pity_rows = []
    for (realm_id, quality_id), total in sorted(pity_limit.items()):
        row = _pity_entry(realm_id, quality_id, total, pity_done.get((realm_id, quality_id), 0))
        row["realm_name"] = realm_name(realm_id)
        pity_rows.append(row)
    return {
        "level": level, "exp": _forge_int(alchemy.get("alchemy_exp"), 0),
        "exp_need": _forge_int(level_info.get("exp"), 0),
        "is_max_level": is_max_level,
        "level_title": level_info.get("title") or "",
        "true_fire": _forge_int(level_info.get("true_fire"), 0),
        "talent_points": _forge_int(alchemy.get("alchemy_talent_points"), 0),
        "unlocked": [{"id": x, "name": talent_names.get(str(x)) or "未识别天赋"}
                     for x in (alchemy.get("alchemy_unlocked_talents") or []) if isinstance(x, int)],
        "learned": [{"id": x, "name": talent_names.get(str(x)) or "未识别天赋"}
                    for x in (alchemy.get("alchemy_learned_talents") or []) if isinstance(x, int)],
        "best_score": _forge_int(alchemy.get("alchemy_best_score"), 0),
        "best_tier": best_tier, "best_tier_name": tier_names.get(str(best_tier)) or "",
        "embryos": embryos,
        "embryo_total": sum(row["count"] for row in embryos),
        "materials": material_rows, "elements": element_rows,
        "artifacts": artifacts,
        "pity": pity_rows,
        "has_wash_counter": bool(pity_done),
    }


def meta(metadata):
    return (metadata or {}).get("forge") or {
        "prototypes": [], "materials": {}, "items": {}, "levels": [], "talents": [],
        "score_tiers": [], "qualities": list(ITEM_QUALITY_NAMES), "slots": {},
        "elements": {}, "attributes": {}, "affix_pool": {}, "pity": [], "realms": {},
    }


def prepare(game_dir):
    return None


def scan(obj, meta_obj, state=None):
    return scan_forge(obj, meta_obj)


def post(rows, state, original, path):
    return rows


def enrich(module, meta_obj, state=None):
    meta_obj = meta_obj or {}
    module["catalog"] = meta_obj.get("prototypes") or []
    for key in ("levels", "talents", "score_tiers", "qualities", "slots", "elements",
                "attributes", "realms"):
        module[key] = meta_obj.get(key)
    return module


def summary(module):
    rows = (module or {}).get("rows") or {}
    return "炼器：Lv%s %s，器胚 %d 件，法宝 %d 件，最高器契 %s（%s）" % (
        rows.get("level", 0), rows.get("level_title") or "",
        rows.get("embryo_total", 0), len(rows.get("artifacts") or []),
        rows.get("best_score", 0), rows.get("best_tier_name") or "未定阶")
