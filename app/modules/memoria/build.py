# -*- coding: utf-8 -*-
"""留影石（忆海回溯）：配置表 → 模块快照。

只保留展示所需的中文字段，不整表落盘（物品/任务表三语原文体积过大）。
"""
from meta_update import SCHEMA, _int, _plain, _rows, _text


def _clean(value):
    """去富文本标签与零宽字符（配置表里有「友善\\u200b」这类脏数据）。"""
    return _text(value).replace("\u200b", "").strip()


def _quest_rows(table):
    """tbquest 是 {rows: [...], overrides: [...]}，只取 rows。"""
    if isinstance(table, dict) and isinstance(table.get("rows"), list):
        return [row for row in table["rows"] if isinstance(row, dict)]
    return [row for row in _rows(table) if isinstance(row, dict)]


def _name_map(table, field):
    names = {}
    for row in _rows(table):
        if not isinstance(row, dict) or row.get("id") is None:
            continue
        names[str(_int(row["id"]))] = _clean(row.get(field))
    return names


def _npc_cast(tables, npc_ids):
    """留影/结缘涉及的角色档案：头像资源不可用，只存文字字段。"""
    cast = {}
    for row in _rows(tables["tbnpcbasecfg"]):
        if not isinstance(row, dict) or row.get("id") is None:
            continue
        npc_id = _int(row["id"])
        if npc_id not in npc_ids:
            continue
        cast[str(npc_id)] = {
            "name": _clean(row.get("npcName")) or "未识别角色",
            "title": _clean(row.get("npcTitle")),
            "gender": _int(row.get("gender")),
            "pet": bool(row.get("isPet")),
            "layer": _clean(row.get("layerZeroShowText")),
        }
    return cast


def _bond_types(tables):
    """存档 bond_logs 的记录类型：只保留游戏内会展示且文案非空的类型。"""
    types = {}
    for row in _rows(tables["tbmemoriabondtype"]):
        if not isinstance(row, dict) or row.get("id") is None:
            continue
        if not row.get("show"):
            continue
        text = _plain(row.get("text"))
        if not text:
            continue
        types[str(_int(row["id"]))] = {
            "name": _clean(row.get("name")),
            "group": _clean(row.get("group")),
            "stat": _int(row.get("stat")),
            "arg": _int(row.get("arg")),
            "text": text,
        }
    return types


def _realms(tables):
    realms, phases = {}, {}
    for row in _rows(tables["tbcultivaterealm"]):
        if not isinstance(row, dict) or row.get("id") is None:
            continue
        realm_id = _int(row["id"])
        name = _clean(row.get("realm_name")) or "未识别境界"
        realms[str(realm_id)] = name
        for phase in row.get("phases") or []:
            phases[str(_int(phase))] = name
    return realms, phases


def _intimacies(tables):
    return {str(_int(row.get("id"))): _clean(row.get("intimacyName"))
            for row in _rows(tables["tbnpcintimacy"])
            if isinstance(row, dict) and row.get("id") is not None}


def _walk_strings(value):
    """递归取出 Expr 结构里的字符串，用于识别「开始留影石且胜利」。"""
    if isinstance(value, dict):
        for child in value.values():
            yield from _walk_strings(child)
    elif isinstance(value, list):
        for child in value:
            yield from _walk_strings(child)
    elif isinstance(value, str):
        yield value


def _action_args(action):
    """Expr 调用的参数：配置里形如 [["int", {"value": 2}], ...]。"""
    values = []
    for arg in action.get("args") or []:
        if isinstance(arg, list) and len(arg) == 2 and isinstance(arg[1], dict):
            value = _int(arg[1].get("value"), None)
            if value is not None:
                values.append(value)
    return values


def _shooting_quests(tables, quest_rows):
    """任务目标「开始留影石且胜利」→ {shooting_id: {quest, name}}。"""
    actions = {}
    for row in _rows(tables.get("tbgameactionflow")):
        if not isinstance(row, dict):
            continue
        action = row.get("action")
        if not isinstance(action, dict):
            continue
        if "开始留影石且胜利" not in set(_walk_strings(action)):
            continue
        values = _action_args(action)
        if len(values) >= 2:
            actions[_int(row.get("id"))] = {"shooting": values[0], "npc": values[1]}
    result = {}
    for quest in quest_rows:
        if not isinstance(quest, dict):
            continue
        for objective in quest.get("objectives") or []:
            if not isinstance(objective, dict):
                continue
            hit = actions.get(_int(objective.get("activeFlowId")))
            if not hit:
                continue
            result[hit["shooting"]] = {
                "quest": _int(quest.get("id")),
                "name": _clean(quest.get("name")),
            }
    return result


def _shooting_entries(tables):
    """NPC 互动菜单里的留影石入口（interactGameType=1 MAKEUP_PHOTO）：{shooting_id: row}。"""
    result = {}
    for row in _rows(tables.get("tbnpcinteractgameentry")):
        if not isinstance(row, dict):
            continue
        if _int(row.get("interactGameType")) != 1:  # MAKEUP_PHOTO
            continue
        shooting_id = _int(row.get("interactGameParam"))
        if shooting_id:
            result[shooting_id] = row
    return result


def _shooting_unlock(entry_row, quest_info, npc_id, entry_by_npc_sub, shooting_titles):
    """单段留影的解锁条件：互动入口、前置段、好感、精力、支线。"""
    result = {
        "entry": bool(entry_row), "sub": 0, "dep": 0, "after": "",
        "intimacy": 0, "stamina": 0, "max_success": 0, "quality": "", "tag": "",
        "quest": 0, "quest_name": "", "reachable": False, "note": "",
    }
    if entry_row:
        result.update({
            "sub": _int(entry_row.get("subId")),
            "dep": _int(entry_row.get("dependsSubId")),
            "intimacy": _int(entry_row.get("UnlockIntimacy")),
            "max_success": _int(entry_row.get("maxSuccessCount"), 0),
            "stamina": _int(entry_row.get("costStamina")),
            "quality": _clean(entry_row.get("rewardDesc")),
            "tag": _clean(entry_row.get("stateTagName")),
            "reachable": True,
        })
        dep = result["dep"]
        if dep:
            previous = entry_by_npc_sub.get((npc_id, dep))
            previous_shooting = _int(previous.get("interactGameParam")) if previous else 0
            result["after"] = shooting_titles.get(previous_shooting, "")
    if quest_info:
        result.update({
            "quest": _int(quest_info.get("quest")),
            "quest_name": quest_info.get("name") or "",
            "reachable": True,
        })
    if not result["reachable"]:
        result["note"] = "当前版本无解锁入口"
    elif result["quest"] and not result["entry"]:
        result["note"] = "由支线解锁"
    return result


def _clean_plain(value):
    """L10nText/字符串去富文本、零宽字符并压成单行。"""
    return " ".join(_plain(value).replace("\u200b", "").split()).strip()


def _clip_line(text, limit):
    text = " ".join(str(text or "").split())
    if limit and len(text) > limit:
        return text[:limit - 1].rstrip() + "…"
    return text


def _str_config(tables):
    for row in _rows(tables.get("tbstrconfig.memoria")):
        if isinstance(row, dict):
            return row
    return {}


def _label(str_cfg, key, fallback):
    return _clean_plain(str_cfg.get(key)) or fallback


def _dialogue_lines(tables, dialogue_ids):
    """tbdialogue 按 id 聚合 (subId, 纯文本台词)，只处理红尘条目用到的对话。"""
    grouped = {}
    if not dialogue_ids:
        return grouped
    for row in _rows(tables.get("tbdialogue")):
        if not isinstance(row, dict):
            continue
        did = _int(row.get("id"), 0)
        if did not in dialogue_ids:
            continue
        text = _clean_plain(row.get("text"))
        if text:
            grouped.setdefault(did, []).append((_int(row.get("subId"), 0), text))
    for did in grouped:
        grouped[did].sort(key=lambda item: item[0])
    return grouped


def _pick_quote(lines, node_row):
    """对齐 QuestCgGraphBuilder.ResolveQuote 的 start/end_sub_id 区间取第一句有效台词。"""
    start = _int(node_row.get("start_sub_id"), None)
    end = _int(node_row.get("end_sub_id"), None)
    for sub_id, text in lines or []:
        if start is not None and sub_id < start:
            continue
        if end is not None and sub_id > end:
            continue
        return _clip_line(text, 120)
    return ""


def _quest_cg_meta(tables):
    """留影石「红尘」（cat=4）：篇链、分支节点与游戏内文案。

    结构口径（读 QuestCgGraphBuilder / MemoriaQuestCgPageViewModel 确认）：
    - parent_entry_id 为空为主干顺序节点，非空为挂在该父节点下的分支选项（配 option_label）；
    - 篇完结看 terminal_quest_id 对应任务是否已提交（scan 阶段按存档 state==3 判定）；
    - 标题/简介/引文兜底顺序对齐 ResolveTitle / ResolveSummary / ResolveQuote。
    """
    str_cfg = _str_config(tables)
    labels = {
        "title": _label(str_cfg, "MEMORIA_LM_QUEST_CG", "红尘"),
        "page_sub": _label(str_cfg, "MEMORIA_PAGE_SUB_QUEST_CG", ""),
        "group_all": _label(str_cfg, "MEMORIA_QUEST_CG_GROUP_ALL", "全部"),
        "sub_groups": {
            "1": _label(str_cfg, "MEMORIA_QUEST_CG_GROUP_RED_DUST", "红尘"),
            "2": _label(str_cfg, "MEMORIA_QUEST_CG_GROUP_WORLD", "世间"),
        },
        "tail_done": _label(str_cfg, "MEMORIA_QUEST_CG_TAIL_DONE", "此篇已终"),
        "tail_ongoing": _label(str_cfg, "MEMORIA_QUEST_CG_TAIL_ONGOING", "前路未竟"),
        "branch_locked": _label(str_cfg, "MEMORIA_QUEST_CG_BRANCH_LOCKED", "未历此途"),
    }

    raw_entries = {_int(row.get("id")): row for row in _rows(tables.get("tbmemoriaentry"))
                   if isinstance(row, dict) and row.get("id") is not None}
    chain_rows = [row for row in _rows(tables.get("tbmemoriaquestcgchain"))
                  if isinstance(row, dict) and row.get("id") is not None]
    chain_rows.sort(key=lambda row: (_int(row.get("sort"), 0), _int(row.get("id"), 0)))
    nodes_by_chain = {}
    for row in _rows(tables.get("tbmemoriaquestcgnode")):
        if not isinstance(row, dict) or row.get("entry_id") is None:
            continue
        nodes_by_chain.setdefault(_int(row.get("chain_id"), 0), []).append(row)

    dialogue_ids = {_int(row.get("dialogue_id"), 0) for cid in nodes_by_chain
                    for node in nodes_by_chain[cid]
                    for row in [raw_entries.get(_int(node.get("entry_id"), 0)) or {}]
                    if _int(row.get("dialogue_id"), 0)}
    dlg_lines = _dialogue_lines(tables, dialogue_ids)

    quests = _quest_rows(tables.get("tbquest"))
    quest_by_id = {_int(row.get("id")): row for row in quests
                   if isinstance(row, dict) and row.get("id") is not None}

    def build_node(node):
        entry_id = _int(node.get("entry_id"), 0)
        entry = raw_entries.get(entry_id) or {}
        quest_id = _int(node.get("unlock_quest_id"), 0) or 0
        quest = (quest_by_id.get(quest_id) or {}) if quest_id else {}
        option_label = _clean_plain(node.get("option_label"))
        title = (_clean_plain(entry.get("title")) or _clean_plain(quest.get("name"))
                 or option_label or "未识别剧情")
        summary = _clip_line(_clean_plain(node.get("summary"))
                             or _clean_plain(quest.get("description")), 220)
        quote = _pick_quote(dlg_lines.get(_int(entry.get("dialogue_id"), 0)), node)
        return {
            "id": entry_id,
            "parent": _int(node.get("parent_entry_id"), 0) or 0,
            "sort": _int(entry.get("sort"), 0) or 0,
            "option_label": option_label,
            "title": title,
            "summary": summary,
            "quote": quote,
            "quest": quest_id,
            "quest_name": _clean_plain(quest.get("name")) if quest_id else "",
            "dlg_only": bool((not quest_id) and _int(node.get("unlock_dialogue_id"), 0)),
        }

    def ordered_nodes(rows):
        # 按条目 sort 排序，游戏更新在表尾追加节点时主干/分支展示仍保持剧情顺序
        return sorted(rows, key=lambda r: (
            _int((raw_entries.get(_int(r.get("entry_id"), 0)) or {}).get("sort"), 0),
            _int(r.get("entry_id"), 0)))

    chains, seen_chain_ids = [], set()
    for row in chain_rows:
        cid = _int(row.get("id"), 0)
        seen_chain_ids.add(cid)
        chains.append({
            "id": cid,
            "title": _clean_plain(row.get("title")) or "未识别篇章",
            "sub_group": _int(row.get("sub_group"), 0) or 0,
            "npc": _int(row.get("npc_id"), 0) or 0,
            "sort": _int(row.get("sort"), 0) or 0,
            "terminal_quest": _int(row.get("terminal_quest_id"), 0) or 0,
            "nodes": [build_node(node) for node in ordered_nodes(nodes_by_chain.get(cid, []))],
        })
    # 配置若出现未挂在 tbmemoriaquestcgchain 的节点，也不静默丢弃
    for cid, rows in sorted(nodes_by_chain.items()):
        if cid in seen_chain_ids or not cid:
            continue
        chains.append({
            "id": cid, "title": "未识别篇章", "sub_group": 0, "npc": 0, "sort": 0,
            "terminal_quest": 0, "nodes": [build_node(node) for node in ordered_nodes(rows)],
        })

    return {"labels": labels, "chains": chains}


def build_memoria(tables):
    entries = []
    npc_ids = set()
    for row in _rows(tables["tbmemoriaentry"]):
        if not isinstance(row, dict) or row.get("id") is None:
            continue
        category = _int(row.get("category"))
        npc_id = _int(row.get("npc_id"))
        if npc_id:
            npc_ids.add(npc_id)
        entries.append({
            "id": _int(row["id"]), "cat": category, "npc": npc_id,
            "shooting": _int(row.get("shooting_id")),
            "title": _plain(row.get("title")), "hint": _plain(row.get("locked_hint")),
            "hidden": bool(row.get("hide_when_locked")),
            "sort": _int(row.get("sort")),
            "quest": _int(row.get("event_quest_id")),
            "realm": _int(row.get("realm")),
        })
    if not entries:
        raise ValueError("留影石配置为空")

    quests = _quest_rows(tables["tbquest"])
    quest_by_id = {}
    for row in quests:
        if row.get("id") is not None:
            quest_by_id[_int(row["id"])] = row

    # 留影解锁条件：NPC 互动入口 + 前置段 + 好感门槛 + 任务直达。
    shooting_quests = _shooting_quests(tables, quests)
    shooting_entries = _shooting_entries(tables)
    entry_by_npc_sub = {}
    for row in shooting_entries.values():
        entry_by_npc_sub[(_int(row.get("npcId")), _int(row.get("subId")))] = row
    shooting_titles = {}
    for entry in entries:
        if entry["cat"] == 1 and entry["shooting"]:
            shooting_titles[entry["shooting"]] = entry["title"]
    for entry in entries:
        if entry["cat"] != 1:
            continue
        entry["unlock"] = _shooting_unlock(
            shooting_entries.get(entry["shooting"]),
            shooting_quests.get(entry["shooting"]),
            entry["npc"], entry_by_npc_sub, shooting_titles)

    realms, phases = _realms(tables)
    for entry in entries:
        if entry["cat"] != 3:
            continue
        quest = quest_by_id.get(entry["quest"]) or {}
        entry["event_name"] = _clean(quest.get("name")) or "未识别奇遇"
        entry["event_desc"] = _plain(quest.get("description"))
        entry["realm_name"] = realms.get(str(entry["realm"])) or ""

    bond_types = _bond_types(tables)
    if not bond_types:
        raise ValueError("留影石故交类型配置为空")

    names = {
        "npc": _name_map(tables["tbnpcbasecfg"], "npcName"),
        "item": _name_map(tables["tbitem"], "itemName"),
        "quest": {str(_int(row["id"])): _clean(row.get("name"))
                  for row in quests if row.get("id") is not None},
        "monster": _name_map(tables["tbmonster"], "name"),
        "realm": realms,
        "phase": phases,
        "intimacy": _intimacies(tables),
        "tournament": _name_map(tables["tbtournament"], "name"),
    }
    shooting_total = sum(1 for row in entries if row["cat"] == 1)
    shooting_reachable = sum(1 for row in entries
                             if row["cat"] == 1 and row.get("unlock", {}).get("reachable"))
    quest_cg = _quest_cg_meta(tables)
    stats = {
        "entries": len(entries),
        "shooting": shooting_total,
        "bond": sum(1 for row in entries if row["cat"] == 2),
        "adventure": sum(1 for row in entries if row["cat"] == 3),
        "quest_cg": sum(1 for row in entries if row["cat"] == 4),
        "bond_types": len(bond_types),
        "shooting_reachable": shooting_reachable,
        "shooting_blocked": shooting_total - shooting_reachable,
    }
    entries.sort(key=lambda row: (row["cat"], row["sort"], row["id"]))
    return {
        "schema": SCHEMA,
        "entries": entries,
        "cast": _npc_cast(tables, npc_ids),
        "bond_types": bond_types,
        "names": names,
        "quest_cg": quest_cg,
        "stats": stats,
    }


# 插件统一入口
build = build_memoria
