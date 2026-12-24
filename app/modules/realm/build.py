# -*- coding: utf-8 -*-
"""境界修为：配置表 → 模块快照。

只做“境界进度 + 突破条件 + 材料获取途径”，不复制全量配置：
* 境界/阶段/层、修为门槛、突破材料、成功率、耗时、验证战斗都从表里派生；
* 材料来源优先用游戏自带的 sourceRoutes，再由掉落表反推拍卖/赛事/镇劫/秘宝/商店/奇遇；
* 所有新材料（itemType 94/97/98）都会自动进入图鉴，后续版本新增内容无需改代码。
"""
from collections import defaultdict

from meta_update import SCHEMA, _int, _plain, _rows, _text, build_spaces
from app.game_data.item_sources import (
    CONF_RANK, drop_index as _drop_index, monster_catalog as _monster_catalog,
    space_names as _space_names, sources as _sources)

MATERIAL_TYPES = {94: "阶段灵物", 97: "境界灵物", 98: "助道灵物"}
# 代码枚举：ExploreLevelOutGameEffectDomain.DEMNIC_CULTIVATTOR / SourceType.TALENT_PATH_NODE
DEMONIC_EFFECT_DOMAIN = 19
TALENT_NODE_SOURCE_TYPE = 4
TYPE_RANK = {97: 0, 94: 1, 98: 2}
QUEST_STATES = {0: "可接取", 1: "进行中", 2: "已完成", 3: "已提交", 4: "已失败", 5: "已放弃", 6: "待提交"}


def _item_name(row):
    return _plain(row.get("itemName")) or "未识别物品"


def _pct(value):
    """把配置里的 0~1 概率转成百分数；字段缺失或换成字符串时也不会中断构建。"""
    try:
        return int(round(float(value) * 100))
    except (TypeError, ValueError):
        return 0


def _item_desc(row):
    return _plain(row.get("itemDesc"))


def _qty_list(raw):
    out = []
    for entry in raw or []:
        if not isinstance(entry, dict):
            continue
        item_id = _int(entry.get("type") if entry.get("type") is not None else entry.get("item_id"))
        if item_id:
            out.append({"id": item_id, "qty": max(1, _int(entry.get("value"), 1))})
    return out










def _battle_info(tables):
    out = {}
    for row in _rows(tables.get("tbspecialbattle")):
        if not isinstance(row, dict):
            continue
        out[str(_int(row.get("id")))] = {
            "id": _int(row.get("id")),
            "turns": _int(row.get("pass_enemy_turns")),
            "invincible": bool(row.get("enemy_invincible")),
            "escape": bool(row.get("canEscape")),
        }
    return out


def _referenced_material_ids(tables):
    """突破配置里实际引用到的材料 id（不受 itemType 变化影响）。"""
    ids = set()
    for row in _rows(tables.get("tbcultivaterealm")):
        if not isinstance(row, dict):
            continue
        for entry in _qty_list(row.get("breakthrough_material")):
            ids.add(entry["id"])
        for pool in row.get("optional_material_pool") or []:
            if isinstance(pool, dict) and pool.get("item_id"):
                ids.add(_int(pool.get("item_id")))
    for row in _rows(tables.get("tbcultivatephase")):
        if isinstance(row, dict):
            for entry in _qty_list(row.get("breakthrough_material")):
                ids.add(entry["id"])
    return ids


def _demonic_phase_free_rules(tables):
    """从 tbexploreleveloutgameeffect 的魔修域（domain=19）表达式中提取「魔修.阶段突破免材料(阈值)」。

    表达式映射依据 DemonicCultivatorOutGameEffectDomain.ExpressionContext 的
    [ExprFunction("阶段突破免材料")] EnableMaterialFreePhaseBreakthrough(requiredDemonicQi)。
    不绑定固定配置行或节点 ID，新增/修改配置行后重新导出快照即自动生效。
    """
    rules = []

    def extract_qi(node):
        found = []
        if isinstance(node, dict):
            target = node.get("target")
            if isinstance(target, list) and len(target) > 1 and target[0] == "index" \
                    and isinstance(target[1], dict) and isinstance(node.get("arguments"), list):
                tinfo = target[1]
                owner, index = tinfo.get("target"), tinfo.get("index")
                if (isinstance(owner, list) and len(owner) > 1 and owner[0] == "variable"
                        and isinstance(owner[1], dict) and owner[1].get("name") == "魔修"
                        and isinstance(index, list) and len(index) > 1 and index[0] == "string"
                        and isinstance(index[1], dict) and index[1].get("value") == "阶段突破免材料"):
                    for arg in node["arguments"]:
                        if isinstance(arg, list) and len(arg) > 1 and arg[0] == "int" \
                                and isinstance(arg[1], dict):
                            qi = _int(arg[1].get("value"))
                            if qi > 0:  # DemonicCultivatorPhaseBreakthroughOutGameEffectData 构造要求阈值 > 0
                                found.append(qi)
                            break
            for value in node.values():
                found.extend(extract_qi(value))
        elif isinstance(node, list):
            for item in node:
                found.extend(extract_qi(item))
        return found

    for row in _rows(tables.get("tbexploreleveloutgameeffect")):
        if not isinstance(row, dict) or _int(row.get("effectDomain")) != DEMONIC_EFFECT_DOMAIN:
            continue
        qis = extract_qi(row.get("effectExprs"))
        if qis:
            rules.append({
                "source_type": _int(row.get("sourceType")),
                "source_id": _int(row.get("sourceId")),
                "unlock": _int(row.get("unlockValue")),
                "qi": min(qis),
                "name": _plain(row.get("effectName")),
            })
    return rules


def _attr_meta(tables):
    out = {}
    for row in _rows(tables.get("tbattribute")):
        if isinstance(row, dict) and row.get("id") is not None:
            out[_int(row.get("id"))] = {
                "name": _plain(row.get("name")) or "未识别属性",
                "format": _int(row.get("format")),
            }
    return out


def _attr_entries(raw, attr_meta):
    out = []
    for entry in raw or []:
        if not isinstance(entry, dict):
            continue
        attr_id = _int(entry.get("type"))
        value = entry.get("value")
        info = attr_meta.get(attr_id) or {}
        name = info.get("name") or "未识别属性"
        suffix = "%" if info.get("format") == 2 else ""
        number = ("%g" % value) if isinstance(value, (int, float)) else str(value)
        out.append({"id": attr_id, "name": name, "value": value,
                    "format": info.get("format"),
                    "text": "%s +%s%s" % (name, number, suffix)})
    return out


def _used_by(tables, material_ids, attr_meta=None):
    used = defaultdict(list)

    def add(mats, entry):
        for item in mats:
            if item["id"] in material_ids:
                row = dict(entry)
                row["qty"] = item.get("qty", 1)
                used[item["id"]].append(row)

    realms = sorted((row for row in _rows(tables.get("tbcultivaterealm")) if isinstance(row, dict)),
                    key=lambda r: _int(r.get("id")))
    realm_name = {_int(row.get("id")): _plain(row.get("realm_name")) for row in realms}
    for row in realms:
        realm_id = _int(row.get("id"))
        next_id = _int(row.get("next_realm"))
        label = ("%s → %s" % (realm_name.get(realm_id), realm_name.get(next_id))
                 if next_id and next_id in realm_name else "%s（当前上限）" % realm_name.get(realm_id))
        add(_qty_list(row.get("breakthrough_material")),
            {"kind": "realm", "label": label, "realm": realm_id})
        for pool in row.get("optional_material_pool") or []:
            if not isinstance(pool, dict):
                continue
            item_id = _int(pool.get("item_id"))
            if item_id in material_ids:
                bonus = _pct(pool.get("success_rate_bonus"))
                used[item_id].append({
                    "kind": "optional", "realm": realm_id, "bonus": bonus,
                    "label": "%s 突破辅材 +%d%%" % (realm_name.get(realm_id), bonus),
                    "attrs": _attr_entries(pool.get("attr_bonuses"), attr_meta or {}),
                })

    phases = [row for row in _rows(tables.get("tbcultivatephase")) if isinstance(row, dict)]
    by_realm = defaultdict(list)
    for row in phases:
        by_realm[_int(row.get("realm"))].append(row)
    for rows in by_realm.values():
        rows.sort(key=lambda r: _int(r.get("id")))
        for index, row in enumerate(rows):
            nxt = rows[index + 1] if index + 1 < len(rows) else None
            label = ("%s → %s" % (_plain(row.get("phase_name")), _plain(nxt.get("phase_name")))
                     if nxt else "%s（本境界最后一阶段）" % _plain(row.get("phase_name")))
            add(_qty_list(row.get("breakthrough_material")),
                {"kind": "phase", "label": label, "phase": _int(row.get("id"))})
    return used










def _constants(tables):
    """从 tbconstants 主表与全部分片合并常量；分片名不写死，缺片时回退游戏默认口径。"""
    merged = {}
    for key, value in (tables or {}).items():
        if key != "tbconstants" and not str(key).startswith("tbconstants."):
            continue
        for row in _rows(value):
            if isinstance(row, dict):
                merged.update(row)
    # 游戏默认：GameVersionGate.CurrentMajorVersion 缺值取 1，刷新冷却缺值取 30 天（ISIL 已核实）。
    major = _int(merged.get("CURRENT_GAME_REALM_VERSION"), 1) or 1
    refresh_days = _int(merged.get("WILD_MONSTER_REFRESH_DAYS"), 30) or 30
    return {"current_major_version": major, "wild_monster_refresh_days": refresh_days}








def _best_conf(rows):
    best = "none"
    for row in rows:
        conf = row.get("conf") or "none"
        if CONF_RANK.get(conf, 0) > CONF_RANK.get(best, 0):
            best = conf
    return best


def _material_catalog(tables, used, sources, material_ids):
    catalog = {}
    type_names = {_int(row.get("id")): _text(row.get("typeName"))
                  for row in _rows(tables.get("tbitemtype")) if isinstance(row, dict)}
    for row in _rows(tables.get("tbitem")):
        if not isinstance(row, dict):
            continue
        item_id = _int(row.get("id"))
        if item_id not in material_ids:
            continue
        item_type = _int(row.get("itemType"))
        rows = sorted(used.get(item_id) or [], key=lambda x: (0 if x.get("kind") != "optional" else 1,
                                                              x.get("label") or ""))
        catalog[str(item_id)] = {
            "id": item_id, "name": _item_name(row), "desc": _item_desc(row),
            "type": item_type,
            "type_label": type_names.get(item_type) or MATERIAL_TYPES.get(item_type) or "突破材料",
            "quality": _int(row.get("quality")), "price": _int(row.get("price")),
            "realm": _int(row.get("cultivateRealm")), "req": _int(row.get("required_cultivation")),
            "used": rows,
            "sources": sources.get(item_id) or [],
            "best_conf": _best_conf(sources.get(item_id) or []),
            "has_source": any(row.get("conf") in ("official", "derived")
                              for row in sources.get(item_id) or []),
        }
    return catalog


def build(tables):
    realm_rows = sorted((row for row in _rows(tables.get("tbcultivaterealm")) if isinstance(row, dict)),
                        key=lambda r: _int(r.get("id")))
    phase_rows = sorted((row for row in _rows(tables.get("tbcultivatephase")) if isinstance(row, dict)),
                        key=lambda r: _int(r.get("id")))
    layer_rows = sorted((row for row in _rows(tables.get("tbcultivatelayer")) if isinstance(row, dict)),
                        key=lambda r: _int(r.get("id")))
    if not realm_rows or not phase_rows or not layer_rows:
        raise ValueError("境界配置为空")

    item_rows = [row for row in _rows(tables.get("tbitem")) if isinstance(row, dict)]
    material_ids = {_int(row.get("id")) for row in item_rows
                    if _int(row.get("itemType")) in MATERIAL_TYPES}
    # 配置里实际引用的材料也纳入图鉴：即使游戏以后改了 itemType 也不会漏。
    material_ids |= _referenced_material_ids(tables)
    attr_meta = _attr_meta(tables)
    used = _used_by(tables, material_ids, attr_meta)
    resolve = _drop_index(tables)
    monster_teams = _monster_catalog(tables, material_ids, resolve)
    sources = _sources(tables, material_ids, monster_teams)
    catalog = _material_catalog(tables, used, sources, material_ids)

    battles = _battle_info(tables)
    realms = []
    for row in realm_rows:
        days = [_int(x) for x in row.get("cost_days") or [] if _int(x)]
        battle = battles.get(str(_int(row.get("validation_battle_id"))))
        methods = []
        for method in row.get("breakthrough_methods") or []:
            if isinstance(method, dict):
                methods.append({
                    "name": _plain(method.get("method_name")) or "突破方式",
                    "need": _int(method.get("required_optional_material_count")),
                })
        optional = []
        for pool in row.get("optional_material_pool") or []:
            if isinstance(pool, dict) and pool.get("item_id"):
                optional.append({"id": _int(pool.get("item_id")),
                                 "bonus": _pct(pool.get("success_rate_bonus")),
                                 "attrs": _attr_entries(pool.get("attr_bonuses"), attr_meta)})
        realms.append({
            "id": _int(row.get("id")), "name": _plain(row.get("realm_name")),
            "phases": [_int(x) for x in row.get("phases") or []],
            "next": _int(row.get("next_realm")),
            "mats": _qty_list(row.get("breakthrough_material")),
            "optional": optional,
            "optional_limit": _int(row.get("optional_material_limit")),
            "rate": _pct(row.get("base_breakthrough_rate")),
            "days": days[0] if days else 0,
            "years": round((days[0] if days else 0) / 365, 1),
            "battle": battle,
            "reserve": _int(row.get("cultivate_reserve_exp_limit")),
            "root_cap": _int(row.get("spirit_root_cap")),
            "gains": {"path": _int(row.get("path_point_gain")),
                      "spirit": _int(row.get("spirit_point_gain"))},
            "spirit": {
                "total": _int(row.get("spirit_total_exp")),
                "drag": _int(row.get("spirit_exp_per_drag")),
                "full_days": _int(row.get("spirit_full_absorb_days")),
                "min": _int(row.get("spirit_spot_count_min")),
                "max": _int(row.get("spirit_spot_count_max")),
            },
            "methods": methods,
        })

    phases = {}
    for row in phase_rows:
        phases[str(_int(row.get("id")))] = {
            "id": _int(row.get("id")), "name": _plain(row.get("phase_name")),
            "realm": _int(row.get("realm")),
            "layers": [_int(x) for x in row.get("layers") or []],
            "mats": _qty_list(row.get("breakthrough_material")),
            "days": _int(row.get("cost_days")),
            "path_gain": _int(row.get("path_point_gain")),
        }

    layers = {}
    for row in layer_rows:
        attrs = {}
        for attr in row.get("attrs") or []:
            if isinstance(attr, dict):
                attrs[str(_int(attr.get("type")))] = attr.get("value")
        layers[str(_int(row.get("id")))] = {
            "id": _int(row.get("id")), "phase": _int(row.get("phase")),
            "layer": _int(row.get("layer")),
            "vreq": _int(row.get("version_required")),
            "exp": _int(row.get("next_level_exp")),
            "lifespan": _int(attrs.get("999")),
            "attrs": attrs,
        }

    consts = _constants(tables)
    attr_names = {}
    for row in _rows(tables.get("tbattribute")):
        if isinstance(row, dict) and row.get("id") is not None:
            attr_names[str(_int(row.get("id")))] = _plain(row.get("name"))
    npc_names = {}
    for row in _rows(tables.get("tbnpcbasecfg")):
        if isinstance(row, dict) and row.get("id") is not None:
            npc_names[str(_int(row.get("id")))] = _text(row.get("npcName")) or "未识别人物"
    venues = {}
    for row in _rows(tables.get("tbauctionvenue")):
        if isinstance(row, dict) and row.get("id") is not None:
            venues[str(_int(row.get("id")))] = _text(row.get("venue_name")) or "未识别拍卖行"

    return {
        "schema": SCHEMA,
        "realms": realms, "phases": phases, "layers": layers,
        "materials": catalog, "attr_names": attr_names, "npc_names": npc_names,
        "venues": venues,
        "monster_teams": monster_teams,
        "space_names": _space_names(tables),
        "quest_states": {str(key): value for key, value in QUEST_STATES.items()},
        "type_labels": {str(key): value for key, value in MATERIAL_TYPES.items()},
        "demonic_phase_free": _demonic_phase_free_rules(tables),
        "current_major_version": consts["current_major_version"],
        "wild_monster_refresh_days": consts["wild_monster_refresh_days"],
    }
