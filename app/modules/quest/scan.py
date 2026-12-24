# -*- coding: utf-8 -*-
"""支线扫描：任务状态、奖励、剧情线与前置链路。"""
import os

from app.game_data.records import DONE_STATES, DOING_STATES
from app.tablekit import interact_attr_level as _shared_attr_level

# 展示层状态对齐游戏官方终态：已完成/已提交归已完成，待提交、失败、放弃各自独立；
# 「已错过」只用于永久不可再接的任务，不与「未触发（满足条件还能做）」混用。
STATUS_DONE = "已完成"
STATUS_DOING = "进行中"
STATUS_SUBMITTED = "待提交"
STATUS_FAILED = "已失败"
STATUS_ABANDONED = "已放弃"
STATUS_READY = "可接取"
STATUS_OPENED = "已开启"
STATUS_COND = "条件不足"
STATUS_WAIT = "未触发（需满足条件）"
STATUS_UNPICKED = "未选分支"
STATUS_MISSED = "已错过"
STATUS_LEGACY = "已废弃（旧版任务）"

STATUS_KEYS = {
    STATUS_LEGACY: "legacy",
    STATUS_DONE: "done",
    STATUS_DOING: "doing",
    STATUS_SUBMITTED: "submitted",
    STATUS_FAILED: "failed",
    STATUS_ABANDONED: "abandoned",
    STATUS_READY: "ready",
    STATUS_OPENED: "opened",
    STATUS_COND: "cond",
    STATUS_WAIT: "wait",
    STATUS_UNPICKED: "unpicked",
    STATUS_MISSED: "missed",
}


_QUEST_CUR_LABELS = {1: "进行中", 2: "已完成", 3: "已提交", 4: "已失败", 5: "已放弃", 6: "待提交"}


def _attr_level(exp, thresholds, level_realms=None, realm_id=0):
    """探索属性经验 → 等级，统一委托 tablekit.interact_attr_level（PlayerModel ISIL）。"""
    levels = [value for value in thresholds or [] if isinstance(value, (int, float)) and value > 0]
    if not levels:
        return 1, False
    level, _next = _shared_attr_level(levels, exp, level_realms, _int(realm_id))
    return max(1, level), True


def _cmp(op, cur, need):
    ops = {">=": cur >= need, "≥": cur >= need, "=": cur == need,
           "≠": cur != need, "!=": cur != need, ">": cur > need,
           "<": cur < need, "≤": cur <= need, "<=": cur <= need}
    return ops.get(op)


def _int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _realm_name(ctx, realm_id):
    return (ctx.get("realms") or {}).get(str(_int(realm_id))) or ""


def _lookup_rep(mapping, keys):
    """城镇声望可能按城镇 id 或声望 id 落库，两种键都试。"""
    if not isinstance(mapping, dict):
        return 0
    for key in keys:
        if key in (None, "", 0):
            continue
        if str(key) in mapping:
            return _int(mapping[str(key)])
        if key in mapping:
            return _int(mapping[key])
    for raw_key, value in mapping.items():
        for key in keys:
            if key not in (None, "", 0) and _int(raw_key) == _int(key):
                return _int(value)
    return 0


def _eval_check(check, ctx):
    """按当前存档判定单个条件；返回 ok(True/False/None)、当前显示值与缺口描述。"""
    kind = check.get("kind") or ""
    need = _int(check.get("need"))
    text = check.get("text") or "条件"
    neg = bool(check.get("neg"))
    op = check.get("op") or "≥"
    cur, raw_ok, is_level = None, None, False
    if kind == "favor":
        cur = ctx["favor"].get(_int(check.get("npc")), 0)
        raw_ok = _cmp(op, cur, need)
    elif kind == "city_rep":
        cur = _lookup_rep(ctx["city_rep"], [check.get("city"), check.get("rep")])
        raw_ok = _cmp(op, cur, need)
    elif kind == "sect_rep":
        cur = ctx["sect_rep"]
        raw_ok = _cmp(op, cur, need)
    elif kind == "phase":
        # ISIL PlayerExprSpace.CultivatePhase：返回玩家当前层对应的阶段 id（如 31=结丹初期），
        # 不能拿境界 id（1=炼气/3=结丹）去和阶段 id（31）比大小。
        layer_ph = ctx.get("layer_phase") or {}
        cur = _int(layer_ph.get(str(_int(ctx.get("layer"))), 0), 0) or None
        po = ctx.get("phase_order") or {}
        need_cmp = po.get(str(need)) if po and str(need) in po else need
        cur_cmp = (po.get(str(cur)) if cur and str(cur) in po else cur)
        raw_ok = None if (cur is None or cur_cmp is None or need_cmp is None) else _cmp(op, cur_cmp, need_cmp)
    elif kind == "realm":
        cur = ctx["player_realm"]
        raw_ok = _cmp(op, cur, need)
    elif kind == "layer":
        cur = ctx["layer"]
        raw_ok = _cmp(op, cur, need)
    elif kind == "money":
        cur = ctx["money"]
        raw_ok = _cmp(op, cur, need)
    elif kind == "sect":
        cur = _int(ctx.get("sect_id"))
        # 与公共 acquire.py 口径一致：玩家.宗门 条件按是否加入目标宗门展示与判定。
        raw_ok = (cur == need)
    elif kind == "joined_sect":
        cur = 1 if _int(ctx.get("sect_id")) else 0
        raw_ok = bool(cur)
    elif kind == "sig_artifact":
        # 与 ISIL PlayerExprSpace.HasSignatureArtifact 一致：本命法宝组件 id 非 0 即已拥有。
        cur = 1 if _int(ctx.get("sig_artifact_id")) else 0
        raw_ok = bool(cur)
    elif kind == "const_false":
        cur = 0
        raw_ok = False
    elif kind in ("quest_done", "quest_hold", "quest_accepted", "quest_active"):
        quest_id = _int(check.get("quest"))
        code = ctx["quests"].get(quest_id)
        if kind == "quest_done":
            # ISIL ConditionExprSpace.QuestSubmitted：严格 state == 3（已提交）。
            cur = 1 if code == 3 else 0
        elif kind == "quest_hold":
            # ISIL ConditionExprSpace.QuestHeld：state ∈ {1, 2, 6}。
            cur = 1 if code in (1, 2, 6) else 0
        elif kind == "quest_accepted":
            cur = 1 if code is not None else 0
        else:
            cur = 1 if code in DOING_STATES else 0
        raw_ok = cur >= need
    elif kind == "quest_none":
        quest_id = _int(check.get("quest"))
        code = ctx["quests"].get(quest_id)
        cur = 1 if (code in DOING_STATES or code in DONE_STATES) else 0
        raw_ok = cur == 0
    elif kind == "attr":
        attr_id = _int(check.get("attr"))
        exp = ctx["attr_exp"].get(str(attr_id), ctx["attr_exp"].get(attr_id, 0))
        realms_map = ctx.get("attr_level_realms") or {}
        cur, is_level = _attr_level(exp, ctx["attr_levels"].get(str(attr_id)) or [],
                                    realms_map.get(str(attr_id)), ctx.get("player_realm"))
        raw_ok = _cmp(op, cur, need)
    elif kind == "npc_realm":
        cur = ctx["npc_realms"].get(_int(check.get("npc")))
        if cur is not None:
            raw_ok = _cmp(op, cur, need)
    ok = None if raw_ok is None else (not raw_ok if neg else raw_ok)

    sect_names = ctx.get("sect_names") or {}
    if not kind or kind == "const_false":
        cur_text = ""
    elif kind == "sect" or kind == "joined_sect":
        cur_text = sect_names.get(str(_int(ctx.get("sect_id")))) or "未加入宗门"
    elif cur is None:
        cur_text = "未知"
    elif kind == "phase":
        cur_text = (ctx.get("phase_names") or {}).get(str(_int(cur))) or "未识别阶段"
        phase_need_name = (ctx.get("phase_names") or {}).get(str(need))
        if phase_need_name:
            text = ("修为达到「%s」" % phase_need_name) if op == "≥" \
                else ("修炼阶段 %s「%s」" % (op, phase_need_name))
    elif kind == "sig_artifact":
        cur_text = "已获得本命法宝" if cur else "尚未获得本命法宝"
        text = "尚未获得本命法宝" if neg else "已获得本命法宝"
    elif kind in ("realm", "npc_realm"):
        cur_text = _realm_name(ctx, cur) or ("未识别境界" if kind != "npc_realm" else "境界未知")
    elif kind == "attr" or is_level:
        cur_text = "Lv%d" % cur
    elif kind in ("quest_done", "quest_hold", "quest_accepted", "quest_active"):
        code = ctx["quests"].get(_int(check.get("quest")))
        cur_text = _QUEST_CUR_LABELS.get(code, "未接取")
    elif kind == "quest_none":
        cur_text = "已选过" if cur else "未涉及"
    else:
        cur_text = str(cur)

    if kind == "sig_artifact":
        clean_pos, clean_neg = "已获得本命法宝", "尚未获得本命法宝"
    else:
        clean_pos = text if kind == "phase" or "未识别" in str(check.get("pos_text") or "") \
            else (check.get("pos_text") or text)
        clean_neg = ("不满足：" + text) if "未识别" in str(check.get("neg_text") or "") \
            else (check.get("neg_text") or text)

    gap = ""
    if ok is False:
        if neg and kind.startswith("quest_"):
            gap = "目前已经%s" % clean_pos
        elif neg:
            gap = text
        elif kind in ("quest_done", "quest_hold", "quest_accepted", "quest_active",
                      "quest_none", "sect", "joined_sect"):
            gap = text
        else:
            gap = ("%s（当前 %s）" % (text, cur_text)) if cur_text else text
    return {"kind": kind, "quest": _int(check.get("quest")), "text": text, "need": need, "cur": cur,
            "cur_text": cur_text, "ok": ok, "gap": gap, "neg": neg,
            "pos_text": clean_pos, "neg_text": clean_neg}


def _eval_tree(tree, ctx):
    """递归判定条件树，保留 且/或/非 逻辑，输出可展示的缺口链。"""
    def walk(node):
        if not isinstance(node, dict):
            return {"ok": None, "gaps": [], "text": "", "checks": []}
        op = node.get("op")
        if op in ("and", "or"):
            children = [walk(child) for child in (node.get("children") or [])]
            values = [child["ok"] for child in children]
            if op == "and":
                ok = False if False in values else (None if None in values else True)
                gaps = [] if ok else [gap for child in children for gap in child["gaps"]]
                checks = [check for child in children for check in child["checks"]]
            else:
                ok = True if True in values else (None if None in values else False)
                gaps = []
                if ok is True:
                    # OR 已满足：未走分支的失败项不能当成失败原因展示。
                    checks = [check for child in children if child["ok"] is True
                              for check in child["checks"]]
                else:
                    checks = [check for child in children for check in child["checks"]]
                    if ok is False:
                        parts = [child["text"] for child in children]
                        gaps = ["任选其一：" + " 或 ".join(part for part in parts if part)]
            return {"ok": ok, "gaps": gaps, "text": node.get("text") or "", "checks": checks}
        if op == "not":
            inner = walk((node.get("children") or [{}])[0])
            ok = None if inner["ok"] is None else (not inner["ok"])
            checks = []
            for check in inner["checks"]:
                item = dict(check)
                item["ok"] = None if check["ok"] is None else (not check["ok"])
                item["text"] = (check.get("pos_text") if check.get("neg")
                                else (check.get("neg_text") or check.get("text")))
                item["neg"] = not check.get("neg", False)
                item["gap"] = item["text"] if item["ok"] is False else ""
                checks.append(item)
            gaps = [check["gap"] for check in checks if check["gap"]] if ok is False else []
            return {"ok": ok, "gaps": gaps, "text": node.get("text") or "", "checks": checks}
        ev = _eval_check(node.get("leaf") or {}, ctx)
        return {"ok": ev["ok"], "gaps": [ev["gap"]] if ev["gap"] else [],
                "text": ev["text"], "checks": [ev]}

    result = walk(tree)
    unique, seen = [], set()
    for check in result["checks"]:
        key = (check["kind"], check["text"], check["need"], check.get("cur"))
        if key not in seen:
            seen.add(key)
            unique.append(check)
    return {"ok": result["ok"], "checks": unique, "gaps": result["gaps"],
            "logic": _tree_logic(tree)}


def _tree_logic(tree):
    flags = {"and": False, "or": False, "not": False}

    def walk(node):
        if not isinstance(node, dict):
            return
        op = node.get("op")
        if op:
            flags[op] = True
            for child in node.get("children") or []:
                walk(child)

    walk(tree)
    if flags["or"] and not flags["and"]:
        return "满足其一"
    if flags["and"] and not flags["or"]:
        return "全部满足"
    if flags["and"] and flags["or"]:
        return "部分条件满足其一"
    return ""


def _eval_legacy_leaf(node, ctx):
    """旧快照 gate.leaf（_cond_leaf 产物）递归判定，兼容 mode/parts 复合节点与 neg 标记。"""
    if not isinstance(node, dict) or not node:
        return None
    parts = node.get("parts")
    if parts and node.get("mode") in ("all", "any"):
        evs = [ev for ev in (_eval_legacy_leaf(p, ctx) for p in parts) if ev]
        values = [ev.get("ok") for ev in evs]
        if node["mode"] == "any":
            ok = True if True in values else (None if None in values else False)
            shown = [c for ev, v in zip(evs, values) if v is True for c in ev["checks"]] if ok is True \
                else [c for ev in evs for c in ev["checks"]]
            logic = "满足其一即可"
        else:
            ok = False if False in values else (None if None in values else True)
            shown = [c for ev in evs for c in ev["checks"]]
            logic = "需要全部满足"
        neg = bool(node.get("neg"))
        if neg:
            ok = None if ok is None else (not ok)
        return {"ok": ok, "cur_text": "", "checks": shown, "logic": logic}
    if not node.get("kind"):
        return None
    ev = _eval_check(node, ctx)
    return {"ok": ev["ok"], "cur_text": ev["cur_text"], "checks": [ev], "logic": ""}


def _eval_gate(gate, ctx):
    """选项门槛求值：优先用完整条件树 tree，兼容旧快照的 leaf。"""
    if gate.get("tree"):
        r = _eval_tree(gate["tree"], ctx)
        return {"ok": r["ok"], "cur_text": "", "checks": r["checks"], "logic": r.get("logic") or ""}
    return _eval_legacy_leaf(gate.get("leaf") or {}, ctx)


def meta(metadata):
    return metadata.get("quest") or {
        "quests": [], "groups": [], "storylines": [], "realms": {"0": "凡人"},
        "states": {}, "types": {}, "phases": {}, "chains": [], "branches": [],
        "edges": [], "diagnostics": {}, "stats": {},
    }


def prepare(game_dir):
    return None


def _realm_for_layer(phases, layer):
    if layer is None:
        return 0
    best = 0
    for raw, realm_id in (phases or {}).items():
        phase = _int(raw)
        if phase <= _int(layer) and phase > best:
            best = phase
    return _int((phases or {}).get(str(best)))


def _money(player, meta_obj):
    """灵石存在背包里（不是 player.money）：按快照里的货币物品 id 累加。"""
    bag = player.get("bag") or {}
    items = bag.get("items") or []
    wanted = {_int(value) for value in (meta_obj.get("currency") or []) if _int(value)}
    if not wanted:
        return 0
    total = 0
    for entry in items:
        if not isinstance(entry, list) or len(entry) < 2 or not isinstance(entry[1], dict):
            continue
        info = entry[1]
        if _int(info.get("item_id")) in wanted:
            total += _int(info.get("count"))
    return total


def _fallback_storylines(rows):
    """旧快照没有 storylines 时，按 chain 兜底聚成线，保证页面不空白。"""
    clusters = {}
    for row in rows:
        key = row.get("chain_id") or ("q%d" % row["id"])
        clusters.setdefault(key, []).append(row)
    out = []
    for key, items in clusters.items():
        items.sort(key=lambda row: (row.get("chain_index") or 0, row["id"]))
        out.append({"id": key, "name": items[0].get("chain_name") or items[0]["name"],
                    "chapter": "支线", "group": items[0].get("group") or "",
                    "quests": [row["id"] for row in items],
                    "depths": {str(row["id"]): row.get("chain_index") or 1 for row in items},
                    "npc": [], "size": len(items), "first": items[0]["id"]})
    return out


def _scan_place_and_phase_helpers(meta_obj, phases, realms, rows):
    by_id = {row["id"]: row for row in rows}
    # 多个剧情入口汇到同一环时，优先接在实际走过的那条分支后面。
    for row in rows:
        options = row.get("prev_options") or []
        prev_row = by_id.get(row["prev"])
        if options and not (prev_row and prev_row["done"]):
            for option in options:
                peer = by_id.get(_int(option))
                if peer and peer["done"] and peer["id"] != row["id"]:
                    row["prev"] = peer["id"]
                    break
        prev_row = by_id.get(row["prev"])
        if not (row["done"] and prev_row and not prev_row["done"]):
            continue
        for peer in rows:
            if (peer["id"] != row["id"] and peer["done"] and peer["prev"] == prev_row["prev"]
                    and peer["chain_id"] == prev_row["chain_id"]):
                row["prev"] = peer["id"]
                break

    for row in rows:
        row["place_inherited"] = False

    def place_of(row, seen=None):
        if row["place_text"]:
            return row["place_text"]
        seen = seen or set()
        prev = by_id.get(row["prev"])
        if not prev or prev["id"] in seen:
            return ""
        seen.add(row["id"])
        found = place_of(prev, seen)
        if found:
            row["place_text"] = found
            row["place_inherited"] = True
        return found

    for row in rows:
        place_of(row)

    layer_phases = meta_obj.get("layer_phases") or {}
    phase_names = meta_obj.get("phase_names") or {}
    phase_order = meta_obj.get("phase_order") or {}
    layer_phase = meta_obj.get("layer_phase") or {}

    def _realm_text(layer_value):
        realm_name = str(realms.get(str(_realm_for_layer(phases, _int(layer_value)))) or "").strip()
        return realm_name.replace("期", "") or realm_name or ("第 %d 层" % _int(layer_value))

    def _current_phase(layer_value):
        """玩家当前层（propLayerId）→ 阶段全称：29 → 筑基后期。"""
        return layer_phases.get(str(_int(layer_value))) or _realm_text(layer_value)

    def _gate_phase(value):
        """触发条件里的「修炼阶段」是阶段 id（33 → 结丹后期），不是 propLayerId。"""
        return (phase_names.get(str(_int(value)))
                or layer_phases.get(str(_int(value)))
                or _realm_text(value))

    quest_index = meta_obj.get("quest_index") or {}
    return by_id, phase_order, layer_phase, _current_phase, _gate_phase, quest_index


def _scan_mark_legacy_and_branches(_current_phase, _gate_phase, by_id, favor, layer, layer_phase, npc_names, phase_order, quest_index, rows, saved, space_names):
    for row in rows:
        gate = row.get("gate") or {}
        detail = gate.get("trigger_detail") or {}
        ids = [_int(value) for value in gate.get("quests") or []]
        names, done = [], True
        for gate_id in ids:
            gate_row = by_id.get(gate_id)
            if gate_row:
                names.append("「%s」" % gate_row["name"])
                is_done = bool(gate_row["done"])
            else:
                # 外部前置（如主线任务）：查 quest_index 与玩家存档状态，而不是“未收录任务”。
                qinfo = quest_index.get(str(gate_id)) or {}
                tname = qinfo.get("type_name") or ""
                suffix = ("（%s）" % tname) if tname and tname != "支线" else ""
                names.append("「%s」%s" % (qinfo.get("name") or "前置任务", suffix))
                is_done = _int((saved.get(gate_id) or {}).get("state"), 0) in DONE_STATES
            if not is_done:
                done = False
        row["gate_names"] = "、".join(names)
        row["gate_event"] = gate.get("event") or ""
        row["gate_done"] = bool(ids) and done
        row["gate_pending"] = bool(ids) and not row["gate_done"]
        row["gate_space"] = _int(gate.get("space"))
        row["gate_space_name"] = space_names.get(str(row["gate_space"]), "")
        row["gate_layer"] = _int(gate.get("layer"))
        row["gate_npc"] = _int(gate.get("npc"))
        row["gate_favor"] = _int(gate.get("favor"))
        ready, hint, check = True, "", None
        gate_known = bool(ids or row["gate_layer"] or row["gate_space"] or row["gate_npc"])
        if ids:
            ready = done
            hint = "完成%s后自动触发" % row["gate_names"]
        elif row["gate_layer"]:
            need_name = _gate_phase(row["gate_layer"])
            cur_name = _current_phase(layer)
            # 「修炼阶段达到」给的是阶段 id，必须按阶段先后比较，不能和层号比大小。
            cur_phase = layer_phase.get(str(_int(layer))) or ""
            ready = (phase_order.get(cur_phase, -1)
                     >= phase_order.get(str(row["gate_layer"]), 10 ** 6))
            text = "修炼到「%s」后自动出现" % need_name
            hint = text if ready else "%s（当前 %s）" % (text, cur_name)
            check = {"kind": "realm", "text": text, "cur_text": cur_name, "ok": ready}
        elif row["gate_space"]:
            place = row["gate_space_name"] or "指定地点"
            hint = "进入「%s」后出现" % place
            ready = False
            check = {"kind": "scene_enter", "text": hint, "cur_text": "尚未进入", "ok": False}
        elif row["gate_npc"]:
            npc_name = npc_names.get(str(row["gate_npc"])) or "对方"
            cur_favor = _int(favor.get(row["gate_npc"], 0))
            ready = cur_favor >= row["gate_favor"]
            text = "与「%s」好感达到 %d 后出现" % (npc_name, row["gate_favor"])
            hint = text if ready else "%s（当前 %d）" % (text, cur_favor)
            check = {"kind": "npc_favor", "text": text, "cur_text": "当前 %d" % cur_favor,
                     "ok": ready}
        elif row["gate_event"] == "接取条件满足":
            hint = "满足条件后自动触发"
        elif row["gate_event"]:
            hint = detail.get("label") or ("%s后自动触发" % row["gate_event"])
        row["gate_ready"] = ready
        row["gate_known"] = gate_known
        row["gate_hint"] = hint
        if check:
            cond_eval = row.get("cond_eval")
            if not isinstance(cond_eval, dict):
                cond_eval = {"checks": [], "gaps": [], "logic": ""}
                row["cond_eval"] = cond_eval
            cond_eval.setdefault("checks", []).insert(0, check)
            if not check["ok"]:
                cond_eval.setdefault("gaps", []).append(check["text"])


def _scan_link_branch_siblings(by_id, meta_obj, rows):
    siblings = {}
    for ids in (meta_obj.get("flow_accepts") or {}).values():
        ids = [_int(value) for value in ids]
        for quest_id in ids:
            siblings[quest_id] = [value for value in ids if value != quest_id]
    for row in rows:
        row["same_flow_done"] = ""
        for other in siblings.get(row["id"], []):
            peer = by_id.get(other)
            if peer and peer["done"]:
                row["same_flow_done"] = peer["name"]
                break
    branch_rows = {}
    for row in rows:
        if row["branch_key"]:
            branch_rows.setdefault(row["branch_key"], []).append(row)
    for row in rows:
        prev = by_id.get(row["prev"])
        row["prev_name"] = prev["name"] if prev else ""
        row["prev_state_name"] = prev["state_name"] if prev else ""
        row["prev_done"] = bool(prev and prev["done"])
        peers = [item for item in branch_rows.get(row["branch_key"], []) if item["id"] != row["id"]]
        chosen = [item for item in peers if item["done"] or item["doing"]]
        row["branch_missed"] = bool(chosen) and not (row["done"] or row["doing"])
        row["branch_chosen"] = chosen[0]["name"] if chosen else ""
        row["record_gap"] = (not row["done"] and not row["doing"]
                             and any(by_id[n]["done"] for n in row["next"] if n in by_id))

    for row in rows:
        row["branch_of_name"] = ""
        row["branch_of_done"] = False
        req_row = by_id.get(_int(row.get("branch_of")))
        if not req_row:
            continue
        row["branch_of_name"] = req_row["name"]
        row["branch_of_done"] = bool(req_row["done"])
        if req_row["done"] or row["done"] or row["doing"]:
            continue
        chosen = None
        for other in row.get("branch_siblings") or []:
            peer = by_id.get(_int(other))
            if peer and peer["id"] != row["id"] and (peer["done"] or peer["doing"]):
                chosen = peer
                break
        if chosen:
            row["branch_missed"] = True
            row["branch_chosen"] = chosen["name"]
            row["branch_via"] = req_row["name"]

    # 前置链传播：起点无法再接或已选另一分支时，后续环同样走不到。
    for row in rows:
        if row["done"] or row["doing"] or row["unreachable"] or row["branch_missed"]:
            continue
        seen, cur = {row["id"]}, row
        blocked, missed = None, None
        missed_names = []
        while cur["prev"] in by_id and cur["prev"] not in seen:
            seen.add(cur["id"])
            cur = by_id[cur["prev"]]
            if cur["unreachable"] and blocked is None:
                blocked = cur
            if cur["branch_missed"]:
                if missed is None:
                    missed = cur
                missed_names.append(cur["name"])
        if blocked is not None:
            row["unreachable"] = True
            raw_reason = blocked["unreachable_text"] or ""
            root_reason = raw_reason.rsplit("：", 1)[-1] if raw_reason.startswith("前置") else raw_reason
            row["unreachable_text"] = "前置「%s」无法再接：%s" % (blocked["name"], root_reason)
            row["blocked_by"] = blocked["name"]
        elif missed is not None:
            row["branch_missed"] = True
            row["branch_chosen"] = missed["branch_chosen"]
            row["branch_via"] = missed["name"]
            if len(missed_names) > 1:
                row["branch_path"] = " › ".join(reversed(missed_names))

    # 旧版任务：配置里只剩一个死签名（有接取选项、无触发、无条件），且同名新版本已替代它。
    # 它在游戏里没有入口，由它触发/接续的后续环同样走不到，一起标成已废弃。
    for row in rows:
        row["legacy"] = bool(row.get("legacy_entry"))
    for row in rows:
        if row["legacy"] or row["done"] or row["doing"]:
            continue
        seen, cur = {row["id"]}, row
        while cur["prev"] in by_id and cur["prev"] not in seen:
            seen.add(cur["id"])
            cur = by_id[cur["prev"]]
            if cur["legacy"]:
                row["legacy"] = True
                row["legacy_via"] = cur["name"]
                break

    # 剧情线信息（章节/线名）：同名任务与前置按钮要标清“哪一个”，不能只给任务名。


def _scan_quest_lines_and_relations(_ref_label, by_id, dup_names, npc_homes, rows):
    for row in rows:
        exclusive_failed = any(check.get("kind") == "quest_none" and check.get("ok") is False
                               for check in ((row.get("cond_eval") or {}).get("checks") or []))
        # 旧版入口：同名任务有两个版本、配置里还留着接取选项，但当前对话/流程里已经找不到入口。
        # 只标“待确认”，不直接判取消；玩家在游戏里确认看不到后再当已错过。
        peers = [_int(x) for x in (row.get("same_name") or [])
                 if _int(x) and _int(x) != row["id"]]
        row["entry_unverified"] = bool(
            peers and row.get("acq_option") and not row.get("acq_dialogue")
            and not row.get("trigger_text") and not row["done"] and not row["doing"]
            and not row["branch_missed"])
        # 纯自动触发、又没有任何入口线索的任务，不能算“可接取”：玩家在游戏里没有可点的入口。
        row["auto_only"] = bool(
            row["acq_source"] == 2 and not row.get("trigger_text") and not row.get("acq_option")
            and not row.get("acq_dialogue") and not row.get("prev") and not row.get("prev_external")
            and not row["done"] and not row["doing"])
        if row["done"]:
            label = STATUS_DONE
        elif row["state"] == 6:
            # 目标已完成、还没交付：游戏里现在就能交，不能混进“进行中”。
            label = STATUS_SUBMITTED
        elif row["state"] == 1:
            label = STATUS_DOING
        elif row["legacy"]:
            label = STATUS_LEGACY
        elif row["branch_missed"] or row["same_flow_done"] or exclusive_failed:
            label = STATUS_UNPICKED
        elif row["unreachable"]:
            # 委托人退隐 / 境界已过 / 前置已断（含已失败/放弃但已永久关闭的）：不能再说“满足条件就会出现”。
            label = STATUS_MISSED
        elif row["state"] == 4:
            label = STATUS_FAILED
        elif row["state"] == 5:
            label = STATUS_ABANDONED
        elif (row["prev"] and not row["prev_done"]) or row.get("dep_unmet"):
            # 上一环/外部前置（主线或任务完成条件）没做完时，后面的属性门槛还没轮到，不混进“条件不足/未触发”。
            label = STATUS_WAIT
        elif row["cond_ok"] is False:
            # 手动找 NPC/对话选项接取但属性门槛未够 → 条件不足；
            # 自动传音/场景触发 → 未触发；配置写死「当前版本暂不开放接取」属版本未开放。
            disabled_now = "暂不开放接取" in (row.get("cond_fail_text") or "")
            manual_entry = bool(row.get("acq_option")) and not row.get("auto_only")
            label = (STATUS_COND if manual_entry and not disabled_now else STATUS_WAIT)
        elif row["record_gap"]:
            label = STATUS_WAIT
        elif row["gate_pending"]:
            label = STATUS_WAIT
        elif not row["gate_ready"]:
            label = STATUS_WAIT
        elif row["cond_text"] and row["cond_ok"] is not True:
            label = STATUS_WAIT
        elif not row["accepted"] and row.get("option_gates"):
            # 对话/交互入口：门槛都满足就是“已开启”，只是还没在游戏里点那一下。
            label = STATUS_OPENED if row.get("gate_ready") else STATUS_WAIT
        elif row["auto_only"] and not (row["gate_known"] and row["gate_ready"]):
            # 纯自动任务：只有存在明确触发门槛且已满足时才可接取；否则就是未触发。
            label = STATUS_WAIT
        else:
            label = STATUS_READY
        row["status_label"] = label
        row["status_key"] = STATUS_KEYS[label]
        row["status_cls"] = ("ok" if label in (STATUS_DONE, STATUS_READY)
                             else ("warn" if label in (STATUS_COND,) else ""))

        if row["done"] or label == STATUS_DOING:
            hint = ""
        elif label == STATUS_SUBMITTED:
            hint = "任务目标已完成，可交付领取奖励"
        elif label == STATUS_FAILED:
            hint = "任务已失败（若接取入口仍开放可尝试重接）"
        elif label == STATUS_ABANDONED:
            hint = "任务已放弃（若接取入口仍开放可尝试重接）"
        elif row["legacy"]:
            if row.get("legacy_entry"):
                peers = [by_id[_int(x)] for x in (row.get("same_name") or [])
                         if _int(x) in by_id]
                replaced = peers[0] if peers else None
                hint = ("旧版任务：同名的%s已经替代它，当前版本里没有接取入口"
                        % (_ref_label(replaced["name"], replaced["id"])
                           if replaced else "新版任务"))
            else:
                hint = "前置%s是旧版废弃任务，这一环在游戏里走不到" % _ref_label(
                    row.get("legacy_via") or row.get("prev_name"), row.get("prev"))
        elif row["branch_missed"]:
            if row.get("branch_path"):
                hint = "前面的「%s」只能选一条，你走的是「%s」" % (
                    row["branch_path"], row["branch_chosen"])
            elif row.get("branch_via"):
                hint = "「%s」处只能选一条，你走的是「%s」" % (
                    row["branch_via"], row["branch_chosen"])
            elif row["branch_chosen"]:
                hint = "这处只能选一条，你走的是「%s」" % row["branch_chosen"]
            else:
                hint = "这处只能选一条"
        elif row["same_flow_done"]:
            hint = "与「%s」出自同一段剧情，只能走其中一条" % row["same_flow_done"]
        elif exclusive_failed:
            hint = "这处只能二选一，你已经走了另一条"
        elif row["entry_unverified"]:
            hint = "配置里仍有这个任务和接取选项，但当前版本的对话/流程里没找到实际入口，可能是旧版遗留；游戏里也确认看不到时可当作已错过"
        elif row["unreachable"]:
            hint = row["unreachable_text"]
        elif row.get("dep_unmet"):
            hint = "前置未完成：" + "、".join(row["dep_unmet"])
        elif row["cond_ok"] is False and row["prev"] and not row["prev_done"]:
            hint = "先完成%s；还差：%s" % (
                _ref_label(row["prev_name"], row.get("prev")),
                row["cond_fail_text"] or row["cond_text"])
        elif row["cond_ok"] is False and "暂不开放接取" in (row.get("cond_fail_text") or ""):
            hint = "当前版本配置暂未开放接取（不是属性条件不够）"
        elif row["cond_ok"] is False:
            if label == STATUS_WAIT and not row.get("acq_option"):
                hint = "满足条件后自动触发，还差：%s" % (row["cond_fail_text"] or row["cond_text"])
            else:
                hint = "还差：%s" % (row["cond_fail_text"] or row["cond_text"])
        elif row["record_gap"]:
            hint = "后续环节已完成，这一环可能已被跳过"
        elif row["prev"] and not row["prev_done"]:
            hint = "先完成%s" % _ref_label(row["prev_name"], row.get("prev"))
        elif row["gate_pending"]:
            hint = row["gate_hint"]
        elif not row["gate_ready"]:
            hint = row["gate_hint"]
        elif row["trigger_text"]:
            hint = row["trigger_text"]
        elif row.get("acq_option") and (row.get("giver") or {}).get("name"):
            home = npc_homes.get(str(_int((row.get("giver") or {}).get("id")))) or ""
            hint = "%s与「%s」对话，选择「%s」接取" % (
                ("在%s" % home) if home else "",
                (row.get("giver") or {}).get("name"), row["acq_option"])
        elif row["acq_source"] == 1:
            giver_name = (row.get("giver") or {}).get("name") or "委托人"
            hint = "与%s对话接取" % giver_name
        elif row.get("acq_dialogue"):
            hint = "在剧情对话中接取"
        elif row["gate_hint"]:
            hint = row["gate_hint"]
        elif row["cond_text"]:
            hint = "条件：%s" % row["cond_text"]
        elif row["acq_source"] == 2:
            hint = "剧情推进到这里时自动出现"
        else:
            hint = "与委托人对话后出现"
        if row["status_key"] in ("wait", "cond", "ready", "opened") \
                and row["acq_source"] == 2 and not row.get("acq_option") \
                and not row.get("cond_text") and not row.get("trigger_text") \
                and not row.get("realm_ids") \
                and not row.get("gate_hint") and not row.get("prev") and not row.get("dep_unmet"):
            # 配置里没有 triggerExpr 的自动接取任务（法宝试炼/祭炼、宗门弟子求功法/药材等系统流程）：
            # 提示玩家它由系统流程拉起，不要把“任务目标说明”伪装成触发条件。
            hint = "由对应剧情或玩法流程自动接取（无对话点选入口，流程推进到对应环节后出现）"
        row["status_hint"] = hint
        # 折叠行也要有一句“怎么触发”，已完成的任务同样能回看。
        option_line = ""
        if row.get("acq_option") and (row.get("giver") or {}).get("name"):
            home = npc_homes.get(str(_int((row.get("giver") or {}).get("id")))) or ""
            option_line = "%s与「%s」对话，选择「%s」接取" % (
                ("在%s" % home) if home else "",
                (row.get("giver") or {}).get("name"), row["acq_option"])
        row["option_line"] = option_line
        if row["trigger_text"]:
            trigger_line = row["trigger_text"]
            if option_line and "对话" not in trigger_line:
                # 有接取条件、又要找 NPC 选选项时，两句都要说全。
                trigger_line = trigger_line.replace("后自动触发", "后").rstrip("。") \
                    + "，" + option_line
        elif row["gate_hint"] and not row["gate_ready"]:
            trigger_line = row["gate_hint"]
        elif row["cond_text"] and option_line:
            trigger_line = "条件：%s；%s" % (row["cond_text"], option_line)
        elif row["cond_text"]:
            trigger_line = "条件：%s" % row["cond_text"]
        elif row["gate_hint"]:
            trigger_line = row["gate_hint"]
        elif row["prev_name"] and row["prev_done"]:
            trigger_line = "完成%s后自动出现" % _ref_label(row["prev_name"], row.get("prev"))
        elif row["prev_name"]:
            trigger_line = "完成%s后出现" % _ref_label(row["prev_name"], row.get("prev"))
        elif option_line:
            # 配置里确实没有接取条件：直接告诉玩家“无门槛”，而不是含糊的“自动出现”。
            trigger_line = "无接取门槛，" + option_line
        elif row["acq_source"] == 1:
            trigger_line = "与%s对话接取" % ((row.get("giver") or {}).get("name") or "委托人")
        elif row.get("acq_dialogue"):
            trigger_line = "在剧情对话中接取"
        elif row.get("desc"):
            trigger_line = "说明：%s" % row["desc"][:80]
        else:
            trigger_line = "剧情推进到这里时自动出现"
        # 折叠行引用了同名任务时补章节，避免「完成小蝶所托后」让人以为是另一个。
        ref_ids = list((row.get("gate") or {}).get("quests") or [])
        if row.get("prev"):
            ref_ids.append(row["prev"])
        for qid in ref_ids:
            other = by_id.get(_int(qid))
            if not other or other["name"] not in dup_names:
                continue
            old = "「%s」" % other["name"]
            if old in trigger_line and (old + "（") not in trigger_line:
                trigger_line = trigger_line.replace(old, _ref_label(other["name"], qid), 1)
        row["trigger_line"] = trigger_line


def _scan_prereq_and_artifacts(by_id, chapter_of, ctx, line_of, meta_obj, npc_homes, quest_index, rows):
    artifacts = meta_obj.get("artifacts") or {}
    ext_prereq_meta = meta_obj.get("external_prereqs") or {}

    def upstream(qid):
        seen, chain = set(), []

        def visit(key):
            entry = ext_prereq_meta.get(str(key)) or {}
            if key in seen or "parents" not in entry:
                return
            seen.add(key)
            for parent in entry["parents"]:
                visit(parent)
            chain.append(dict(entry, done=ctx["quests"].get(key) in DONE_STATES))

        visit(qid)
        return chain

    def _ref(qid):
        qid = _int(qid)
        if not qid:
            return None
        local = by_id.get(qid) or {}
        info = quest_index.get(str(qid)) or {}
        side = bool(local) or bool(info.get("side"))
        ext = ext_prereq_meta.get(str(qid)) or {}
        ext_done = ctx["quests"].get(qid) in DONE_STATES
        return {
            "id": qid,
            "name": local.get("name") or info.get("name") or ext.get("name") or "未识别任务",
            "type_name": ("支线" if local else (ext.get("type_name") or info.get("type_name") or "其他任务")),
            "side": side,
            "line": line_of.get(qid) or "",
            "chapter": chapter_of.get(qid) or "",
            "status_label": local.get("status_label") or ("" if not side else ""),
            "status_key": local.get("status_key") or ("" if not side else ""),
            "done": bool(local.get("done")) if local else ext_done,
            "how_text": ext.get("how") or "",
            "upstream": upstream(qid),
        }

    for row in rows:
        # 接取方式：1 = 找 NPC，2 = 自动触发（QuestAcqSource）
        giver = row.get("giver") or {}
        auto = _int(row.get("acq_source")) == 2
        detail = row.get("trigger_detail") or {}
        if detail.get("kind") == "dialogue" and row.get("trigger_text"):
            # 对话选项目标：触发说明里已经写了「条件 + 地点 + 对话人 + 选项」，这里不再重复。
            how = {"auto": False, "text": row["trigger_text"]}
            if detail.get("npc"):
                how["giver"] = detail["npc"]
        elif detail.get("kind") == "interaction" and row.get("trigger_text"):
            how = {"auto": False, "text": row["trigger_text"]}
        elif row.get("acq_option") and giver.get("name"):
            # 找 NPC 对话后出现的接取选项（如「[支线]花花的偶像」），
            # acqSource=2 并不等于“自动触发”，不能写成条件满足就出现。
            how = {"auto": False,
                   "text": ("%s；%s" % (row["cond_text"], row.get("option_line"))
                            if row.get("cond_text") else row.get("option_line")
                            or "与「%s」对话，选择「%s」接取" % (giver["name"], row["acq_option"]))}
        else:
            how = {"auto": auto,
                   "text": row.get("trigger_line")
                   or ("自动触发（条件满足时出现）" if auto else "找「%s」接取" % (giver.get("name") or "委托人"))}
        if giver.get("name"):
            how.setdefault("giver", giver["name"])
            if detail.get("kind") != "dialogue":
                home = npc_homes.get(str(_int(giver.get("id")))) or ""
                if home:
                    how["giver_home"] = home
        place = row.get("location") or {}
        if not how.get("place"):
            if place.get("path"):
                how["place"] = " / ".join(place["path"])
            elif row.get("place_text"):
                how["place"] = row["place_text"]
        row["how"] = how

        refs, seen = [], set()
        # 直接在原始叶子条件上求值：cond_eval 会去重/合并且「非」翻转顺序，按下标对齐会错位。
        acq_checks = (row.get("acq_cond") or {}).get("checks") or []
        for check in acq_checks:
            if check.get("kind") not in ("quest_done", "quest_hold", "quest_accepted", "quest_active"):
                continue
            if check.get("neg") or check.get("kind") == "quest_none":
                # 「未完成 X」是排除条件，不是要求玩家去完成 X 的前置。
                continue
            ref = _ref(check.get("quest"))
            if not ref or ref["id"] in seen:
                continue
            ref["need_text"] = check.get("text") or ""
            ref["ok"] = _eval_check(check, ctx).get("ok")
            seen.add(ref["id"])
            refs.append(ref)
        # “满足其一”的条件：已经满足的那条才是真正放行的前置，别把没走的另一条当成要求。
        if (row.get("acq_cond") or {}).get("mode") == "any" and refs:
            row["prereq_any"] = True
            satisfied = [ref for ref in refs if ref.get("ok") is True]
            refs = satisfied or refs
        # 已完成的委托保留攻略，但不再列入待办前置。
        row["completed_guides"] = [ref for ref in refs if ref["done"] and ref.get("upstream")]
        refs = [ref for ref in refs if not ref["done"]]
        if row.get("prev") and row["prev"] not in seen and not row.get("prev_done"):
            ref = _ref(row["prev"])
            if ref:
                ref["need_text"] = "先完成「%s」" % ref["name"]
                ref["ok"] = False
                seen.add(row["prev"])
                refs.append(ref)
        # 外部前置（如主线 triggerExpr 触发、prev_external）也要出现在前置按钮区，并附带触发方式说明。
        gate_ids = list(((row.get("gate") or {}).get("quests") or [])) + [row.get("prev_external")]
        for xq in gate_ids:
            qid = _int(xq)
            if qid and qid not in seen and ctx["quests"].get(qid) not in DONE_STATES:
                ref = _ref(qid)
                if ref and not ref["done"]:
                    ref["need_text"] = "先完成「%s」" % ref["name"]
                    ref["ok"] = False
                    seen.add(qid)
                    refs.append(ref)
        row["prereq"] = refs
    return artifacts


def _scan_storylines(artifacts, by_id, ctx, meta_obj, rows):
    retry_prefix, accept_prefix = "jiedan_sect_invite_retry_", "jiedan_sect_invitation_"
    prepared_lines = []
    for src in (meta_obj.get("storylines") or _fallback_storylines(rows)):
        src_ids = [_int(value) for value in src.get("quests") or []]
        grp = src.get("group") or ""
        if grp.startswith(accept_prefix):
            # 隐藏赴约承接任务并入对应宗门的邀约线，不再单独或遗漏展示。
            continue
        line_copy = dict(src)
        if set(src_ids).intersection(artifacts.get("selection", [])):
            line_copy["tip"] = artifacts["tip"]
            line_copy["profiles"] = [
                dict(p, equipped=p["item"] == ctx["sig_artifact_id"])
                for p in meta_obj.get("artifact_profiles", []) if p["selection"] in src_ids]
        if grp.startswith(retry_prefix):
            suffix = grp[len(retry_prefix):]
            partner = next((r for r in rows if (r.get("group") or "") == accept_prefix + suffix
                            and r.get("hidden") and not r.get("system_internal")), None)
            qids = list(dict.fromkeys(x for x in src_ids
                                      if x in by_id and not by_id[x].get("system_internal")))
            if partner and partner["id"] not in qids:
                qids.append(partner["id"])
            line_copy["quests"] = qids
            line_copy["region"] = "五宗争贤"
            line_copy["tip"] = (
                "五宗争贤入宗后续（共 5 个宗门分支，你只需关注自己应约的那个宗门，其余 4 宗与你无关）："
                "先完成「委托」里的「五宗争贤」并应下本宗之邀，再找本宗长老对话——走正常入宗试炼，"
                "或选「按邀约入宗」走承接；完成入宗流程后触发本支线商谈赴约之事。")
            line_copy["roots_label"] = "两种入宗推进方式（按你的进度触发其一，不是先后两步）"
            line_copy["roots_sub"] = "上方写对话按邀约入宗承接，下方写加入宗门后的商谈支线，各看自己的条件"
            line_copy["custom_open"] = "完成委托「五宗争贤」对应宗门邀约并推进本宗入宗流程后触发（5 宗择一）"
        else:
            line_copy["quests"] = [x for x in src_ids if x in by_id and not by_id[x].get("system_internal")]
        prepared_lines.append(line_copy)

    storylines = []
    for line in prepared_lines:
        ids = [_int(value) for value in line.get("quests") or [] if _int(value) in by_id
               and not by_id[_int(value)].get("system_internal")]
        if not ids:
            continue
        nodes = [by_id[quest_id] for quest_id in ids]
        # 整条线的开启条件：交互点用交互点门槛，普通线用根任务（最浅一环）的接取说明。
        depths = line.get("depths") or {}
        root_node = min(nodes, key=lambda node: _int(depths.get(str(node["id"]))) or 1)
        line_open = (line.get("custom_open") or (line.get("trigger") or {}).get("open")
                     or root_node.get("trigger_line") or "")
        if root_node.get("legacy"):
            # 根任务是旧版废弃任务时，不能再把它那句“无接取门槛…对话接取”当成整条线的开启条件。
            line_open = "旧版内容：已被同名新版本替代，当前版本里没有接取入口"
        for node in nodes:
            pieces = []
            own = node.get("trigger_text") or ""
            if line_open and line_open not in own:
                pieces.append(line_open)
            if node.get("prev_name") and node["prev_name"] not in line_open \
                    and not node.get("legacy"):
                pieces.append("先完成「%s」" % node["prev_name"])
            if own and own not in line_open:
                pieces.append(own)
            elif not pieces:
                pieces.append(line_open or root_node.get("option_line")
                              or "无额外开启条件")
            deduped = []
            for piece in pieces:
                if piece and all(piece not in seen for seen in deduped):
                    deduped.append(piece)
            node["open_text"] = "；".join(deduped)
        done = sum(1 for node in nodes if node["done"])
        unpicked = sum(1 for node in nodes if node["status_key"] == "unpicked")
        missed = sum(1 for node in nodes if node["status_key"] == "missed")
        legacy_count = sum(1 for node in nodes if node["status_key"] == "legacy")
        # 未选分支、已错过、旧版废弃都不是“还没做完”：永远做不满，不能计入可走环数分母。
        closed = ("unpicked", "missed", "legacy")
        reachable = [node for node in nodes if node["status_key"] not in closed]
        stones_left = sum(node["reward_stone"] for node in reachable if not node["done"])
        # 优先把玩家带到「现在就能交付」的节点，其次才是可接取/条件/未触发。
        next_node = next((node for node in nodes if node["status_key"] == "submitted"), None) \
            or next((node for node in nodes
                     if not node["done"] and node["status_key"] in ("ready", "opened", "cond", "wait")), None)
        remaining = [node for node in reachable if not node["done"]]
        if any(node["status_key"] == "submitted" for node in nodes):
            line_status, line_label = "submitted", "待提交"
        elif any(node["status_key"] == "doing" for node in nodes):
            line_status, line_label = "doing", "进行中"
        elif any(node["status_key"] in ("ready", "opened") for node in nodes):
            line_status, line_label = "ready", ("已开启" if any(
                node["status_key"] == "opened" for node in nodes) else "可接取")
        elif any(node["status_key"] == "cond" for node in remaining):
            line_status, line_label = "cond", "未开启"
        elif any(node["status_key"] == "wait" for node in remaining):
            line_status, line_label = "wait", "未开启"
        elif any(node["status_key"] == "failed" for node in remaining):
            line_status, line_label = "failed", "已失败"
        elif any(node["status_key"] == "abandoned" for node in remaining):
            line_status, line_label = "abandoned", "已放弃"
        elif not remaining:
            # 没有还能推进的环节：按实际终态归类，未选/错过只作次级标签，不污染主状态。
            if done:
                line_status, line_label = "done", "已完成"
            elif unpicked:
                line_status, line_label = "unpicked", "未选分支"
            elif missed:
                line_status, line_label = "missed", "已错过"
            elif legacy_count:
                line_status, line_label = "legacy", "已废弃"
            else:
                line_status, line_label = "wait", "未开启"
        else:
            line_status, line_label = "wait", "未开启"
        storylines.append({
            "id": line.get("id") or ("s%d" % ids[0]),
            "name": line.get("name") or nodes[0]["name"],
            "chapter": line.get("chapter") or "支线",
            "region": line.get("region") or "",
            "profiles": line.get("profiles") or [],
            "tip": line.get("tip") or "",
            "roots_label": line.get("roots_label") or "",
            "roots_sub": line.get("roots_sub") or "",
            "group": line.get("group") or "",
            "status_key": line_status,
            "status_label": line_label,
            "quests": ids,
            "depths": line.get("depths") or {},
            "trigger": line.get("trigger") or None,
            "open": line_open,
            "npc": line.get("npc") or [],
            "size": len(ids),
            "done": done,
            "total": len(reachable),
            "unpicked": unpicked,
            "missed": missed,
            "legacy": legacy_count,
            "stones_left": stones_left,
            "next": next_node["id"] if next_node else 0,
            "doing": sum(1 for node in nodes if node["status_key"] == "doing"),
        })
    return storylines


def scan(obj, meta_obj, state=None):
    player = obj.get("playerModel") or {}
    component = player.get("questComponent") or {}
    saved = component.get("quests") or {}
    saved = {_int(key): value for key, value in saved.items() if isinstance(value, dict)}
    states = meta_obj.get("states") or {}
    realms = meta_obj.get("realms") or {}
    layer = (player.get("combat") or {}).get("cultivate_layer_id")
    player_realm = _realm_for_layer(meta_obj.get("phases") or {}, layer)

    retired, npc_places = set(), {}
    favor, npc_realms = {}, {}
    phases = meta_obj.get("phases") or {}
    spaces = obj.get("spaces") or {}
    space_names = meta_obj.get("space_names") or {}
    npc_homes = meta_obj.get("npc_homes") or {}
    npc_names = meta_obj.get("npc_names") or {}
    for record in (obj.get("npcs") or {}).values():
        if not isinstance(record, dict):
            continue
        npc_id = _int(record.get("npcCfgId"))
        favor[npc_id] = _int(record.get("intimacy"))
        cultivation = record.get("cultivation_state") or {}
        if cultivation.get("cultivate_layer_id") is not None:
            npc_realms[npc_id] = _realm_for_layer(phases, cultivation.get("cultivate_layer_id"))
        if _int(record.get("worldStatus")) == 2:
            retired.add(npc_id)
        space_uuid = record.get("currentSpaceUuid") or ""
        space = spaces.get(space_uuid) or {}
        if space.get("spaceId"):
            npc_places[npc_id] = _int(space.get("spaceId"))
    behavior = player.get("behavior_value") or {}
    city_rep = behavior.get("city_reputes") or {}
    sect_rep = behavior.get("sect_reputes") or {}
    ctx = {
        "favor": favor, "city_rep": city_rep,
        "sect_rep": max([_int(v) for v in sect_rep.values()] or [0]),
        "player_realm": player_realm, "layer": _int(layer),
        "money": _money(player, meta_obj),
        "quests": {quest_id: _int((value or {}).get("state"), 0)
                   for quest_id, value in saved.items()},
        "attr_exp": player.get("interact_attributes") or {},
        "attr_levels": meta_obj.get("attr_levels") or {},
        "attr_level_realms": meta_obj.get("attr_level_realms") or {},
        "sect_id": _int(player.get("current_sect_id")),
        "sig_artifact_id": _int((player.get("signature_artifact") or {}).get("signature_artifact_id")),
        "sect_names": meta_obj.get("sect_names") or {},
        "npc_realms": npc_realms,
        "phases": phases, "layer_phase": meta_obj.get("layer_phase") or {},
        "phase_names": meta_obj.get("phase_names") or {},
        "phase_order": meta_obj.get("phase_order") or {},
        "realms": realms,
    }
    egg_notes = meta_obj.get("egg_notes") or []

    rows = []
    for quest in meta_obj.get("quests") or []:
        quest_id = _int(quest.get("id"))
        item = saved.get(quest_id) or {}
        code = _int(item.get("state"), 0)
        realm_ids = [_int(value) for value in (quest.get("realm_ids") or []) if _int(value)]
        giver = quest.get("giver") or {}
        giver_id = _int(giver.get("id"))
        location = quest.get("location") or {}
        cond = quest.get("acq_cond") or None
        cond_ok, cond_fail = None, ""
        cond_eval = None
        if cond:
            cond_eval = _eval_tree(cond.get("tree"), ctx)
            cond_ok = cond_eval["ok"]
            cond_fail = "；".join(cond_eval["gaps"])
        gate_eval = []
        for gate in (quest.get("option_gates") or []):
            ev = _eval_gate(gate, ctx)
            gate_eval.append({
                "dialogue": _int(gate.get("dialogue")),
                "sub": _int(gate.get("sub")),
                "option": gate.get("option") or "",
                "text": gate.get("text") or "",
                "hint": gate.get("hint") or "",
                "hint_missing": bool(gate.get("hint_missing")),
                "context": gate.get("context") or {},
                "eval": ev,
            })
        reasons = []
        # realm_id_list 是适用境界列表，不等于“不在列表就已错过”：
        # 玩家境界低于列表最低境界时属于「条件不足（尚未达到开启境界）」，绝不判永久错过；
        # 高于列表时也不凭空推断失效，交给正常触发/接取条件判定。
        min_realm_need = 0
        if realm_ids and player_realm and player_realm < min(realm_ids):
            min_realm_need = min(realm_ids)
            realm_gap = "境界达到「%s」（当前 %s）" % (
                realms.get(str(min_realm_need)) or "未识别境界",
                realms.get(str(player_realm)) or "当前境界")
            cond_fail = (realm_gap + "；" + cond_fail) if cond_fail else realm_gap
            if cond_ok is None:
                cond_ok = False
        if giver_id and giver_id in retired:
            reasons.append("委托人%s已退隐" % (giver.get("name") or ""))
        space_closed = bool(location.get("realm") and player_realm
                            and player_realm > _int(location.get("realm")))
        egg_note = next((note for note in egg_notes
                         if _int(note.get("quest")) == quest_id
                         or quest_id in [_int(v) for v in note.get("to") or []]), None)
        rows.append({
            "id": quest_id,
            "name": quest.get("name") or "未命名支线",
            "group": quest.get("group") or "",
            "desc": quest.get("desc") or "",
            "hidden": bool(quest.get("hidden")),
            "prev_external": _int(quest.get("prev_external")),
            "type_name": quest.get("type_name") or "支线",
            "acq_source": _int(quest.get("acq_source")),
            "acq_option": quest.get("acq_option") or "",
            "retry_of": _int(quest.get("retry_of")),
            "retry_ids": quest.get("retry_ids") or [],
            "one_off": bool(quest.get("one_off")),
            "branch": bool(quest.get("branch")),
            "branch_key": quest.get("branch_key") or "",
            "branch_with": quest.get("branch_with") or [],
            "chain_id": quest.get("chain_id") or "",
            "chain_name": quest.get("chain_name") or "",
            "chain_index": _int(quest.get("chain_index")),
            "rewards": quest.get("rewards") or [],
            "reward_stone": _int(quest.get("reward_stone")),
            "location": quest.get("location"),
            "spot": quest.get("spot") or "",
            "giver": quest.get("giver"),
            "giver_place": space_names.get(str(npc_places.get(giver_id) or ""), ""),
            "place_text": ((location or {}).get("name")
                           or space_names.get(str(npc_places.get(giver_id) or ""), "")
                           or ("常驻%s" % npc_homes[str(giver_id)]
                               if giver_id and npc_homes.get(str(giver_id)) else "")),
            "prev": _int(quest.get("prev")),
            "next": quest.get("next") or [],
            "branch_of": _int(quest.get("acq_branch_of")),
            "branch_siblings": quest.get("acq_branch_siblings") or [],
            "prev_options": quest.get("prev_options") or [],
            "acq_cond": cond,
            "acq_readable": (cond or {}).get("readable") or "",
            "option_gates": quest.get("option_gates") or [],
            "trigger_detail": quest.get("trigger_detail"),
            "trigger_text": quest.get("trigger_text") or "",
            "trigger_label": (quest.get("trigger_detail") or {}).get("label") or "",
            "cond_text": (cond or {}).get("text") or "",
            "cond_fail_text": cond_fail,
            "cond_ok": cond_ok,
            "cond_eval": cond_eval,
            "gate_eval": gate_eval,
            "egg_note": egg_note,
            "gate": quest.get("gate"),
            "acq_dialogue": quest.get("acq_dialogue"),
            "acq_flows": quest.get("acq_flows") or [],
            "objectives": quest.get("objectives") or [],
            "realm_ids": realm_ids, "realm_min_need": min_realm_need,
            "space_closed": space_closed,
            "npc_retired": bool(giver_id and giver_id in retired),
            "unreachable": bool(reasons),
            "unreachable_text": "；".join(reasons),
            "accepted": bool(item),
            "accept_time": _int(item.get("acceptTime")),
            "state": code,
            "state_name": states.get(str(code)) or "未知状态",
            "done": code in DONE_STATES,
            "doing": code in DOING_STATES,
            "same_name": quest.get("same_name") or [],
            "legacy_entry": bool(quest.get("legacy_entry")),
        })

    by_id, phase_order, layer_phase, _current_phase, _gate_phase, quest_index = _scan_place_and_phase_helpers(meta_obj, phases, realms, rows)
    _scan_mark_legacy_and_branches(_current_phase, _gate_phase, by_id, favor, layer, layer_phase, npc_names, phase_order, quest_index, rows, saved, space_names)

    _scan_link_branch_siblings(by_id, meta_obj, rows)
    quest_index = meta_obj.get("quest_index") or {}
    line_of, chapter_of = {}, {}
    for line in (meta_obj.get("storylines") or []):
        for qid in line.get("quests") or []:
            line_of[_int(qid)] = line.get("name") or ""
            chapter_of[_int(qid)] = line.get("chapter") or ""
    name_ids = {}
    for row in rows:
        if row["name"]:
            name_ids.setdefault(row["name"], []).append(row["id"])
    dup_names = {name: ids for name, ids in name_ids.items() if len(ids) > 1}

    def _ref_label(name, qid):
        """同名任务只写名字会认错，后面补章节：完成「小蝶所托」（炼气）后出现。"""
        qid = _int(qid)
        chapter = chapter_of.get(qid) or ""
        if name and name in dup_names and chapter:
            return "「%s」（%s）" % (name, chapter)
        return "「%s」" % (name or "前置任务")

    for row in rows:
        dep_names = []

        def _add_dep(qid):
            qid = _int(qid)
            info = quest_index.get(str(qid)) or {}
            gr = by_id.get(qid)
            nm = (gr or {}).get("name") or info.get("name")
            if not nm:
                return
            tname = (gr or {}).get("type_name") or info.get("type_name") or ""
            label_txt = "「%s」%s" % (nm, ("（%s）" % tname) if tname and tname != "支线" else "")
            if label_txt not in dep_names:
                dep_names.append(label_txt)

        for gid in ((row.get("gate") or {}).get("quests") or []):
            qid = _int(gid)
            gr = by_id.get(qid)
            if gr is not None:
                if not gr.get("done") and gr.get("status_key") != "missed":
                    _add_dep(qid)
            elif _int((saved.get(qid) or {}).get("state"), 0) not in DONE_STATES:
                _add_dep(qid)
        ext_prev = _int(row.get("prev_external"))
        if ext_prev and _int((saved.get(ext_prev) or {}).get("state"), 0) not in DONE_STATES:
            _add_dep(ext_prev)
        ce = row.get("cond_eval") or {}
        if ce.get("logic") != "满足其一":
            for check in ce.get("checks") or []:
                if (check.get("kind") == "quest_done" and check.get("ok") is False
                        and not check.get("neg") and _int(check.get("quest")) != row["id"]):
                    qid = _int(check.get("quest"))
                    if qid and _int((saved.get(qid) or {}).get("state"), 0) not in DONE_STATES:
                        _add_dep(qid)
        row["dep_unmet"] = dep_names

    _scan_quest_lines_and_relations(_ref_label, by_id, dup_names, npc_homes, rows)

    # 同名任务：把“另一个同名任务是什么状态、在哪条线”一并给前端，页面才讲得清。
    for row in rows:
        ids = row.get("same_name") or []
        if not ids:
            continue
        info = []
        for qid in ids:
            other = by_id.get(_int(qid))
            if not other:
                continue
            info.append({
                "id": other["id"],
                "name": other["name"],
                "chapter": chapter_of.get(other["id"]) or "",
                "line": line_of.get(other["id"]) or "",
                "region": ((other.get("location") or {}).get("region") or ""),
                "giver": (other.get("giver") or {}).get("name") or "",
                "status_label": other["status_label"],
                "status_key": other["status_key"],
                "done": other["done"],
            })
        if info:
            row["ambiguous"] = True
            row["same_name_info"] = info

    # 怎么触发 + 前置任务：让玩家不只知道“要完成 XXX”，还知道 XXX 是什么、在哪、能不能点过去。
    artifacts = _scan_prereq_and_artifacts(by_id, chapter_of, ctx, line_of, meta_obj, npc_homes, quest_index, rows)

    # 系统内部任务（境界馈赠发奖载体、四法宝成契跟踪器）：不占普通支线列表/剧情线/完成率分母，
    # 但境界馈赠本身对玩家有“去主城领破境馈赠”的实用价值，给出明确领取状态与原文说明。
    for row in rows:
        nm = row.get("name") or ""
        is_gift = bool(row.get("hidden")) and nm.startswith("境界馈赠·")
        is_tracker = bool(row.get("hidden")) and nm.endswith("成契") and not row.get("acq_option")
        artifact_hint = (artifacts.get("internal") or {}).get(str(row["id"]))
        row["system_internal"] = bool(is_gift or is_tracker or artifact_hint)
        if artifact_hint:
            row["status_hint"] = artifact_hint
        if is_gift:
            gl = _int(row.get("gate_layer"))
            cur_phase = layer_phase.get(str(_int(layer))) or ""
            ready_gift = bool(gl and phase_order.get(cur_phase, -1)
                              >= phase_order.get(str(gl), 10 ** 6))
            row["custom_status"] = "已领取" if row["done"] else ("可前往主城领取" if ready_gift else "未达领取境界")
            if row["done"]:
                row["status_hint"] = "该阶段破境馈赠已领取"
            elif ready_gift:
                row["status_hint"] = "已到领取条件：" + (row.get("desc") or "前往任意一座主城领取破境馈赠")
            else:
                row["status_hint"] = "规则：" + (row.get("desc") or "达到该境界后前往任意一座主城领取破境馈赠")

    storylines = _scan_storylines(artifacts, by_id, ctx, meta_obj, rows)

    vis = [r for r in rows if not r.get("system_internal")]
    reward_rows = [r for r in vis if r["rewards"]]
    stats = {
        "total": len(vis),
        "done": sum(1 for r in vis if r["done"]),
        "doing": sum(1 for r in vis if r["status_key"] == "doing"),
        "submitted": sum(1 for r in vis if r["status_key"] == "submitted"),
        "todo": sum(1 for r in vis if r["status_key"] in ("ready", "opened", "cond", "wait")),
        "failed": sum(1 for r in vis if r["status_key"] == "failed"),
        "abandoned": sum(1 for r in vis if r["status_key"] == "abandoned"),
        "with_rewards": len(reward_rows),
        "rewards_done": sum(1 for r in reward_rows if r["done"]),
        "rewards_todo": sum(1 for r in reward_rows if not r["done"]),
        "stones_todo": sum(r["reward_stone"] for r in reward_rows
                           if not r["done"]
                           and r["status_key"] not in ("unpicked", "missed", "legacy")),
        "stones_done": sum(r["reward_stone"] for r in reward_rows if r["done"]),
        "hidden": sum(1 for r in vis if r["hidden"]),
        "branch": sum(1 for r in vis if r["branch"]),
        "branches": _int((meta_obj.get("stats") or {}).get("branches")),
        "chains": _int((meta_obj.get("stats") or {}).get("chains")),
        "storylines": len(storylines),
        "unreachable": sum(1 for r in vis if not r["done"] and r["unreachable"]),
        "unreachable_stones": sum(r["reward_stone"] for r in vis if not r["done"] and r["unreachable"]),
        "can_accept": sum(1 for r in vis if r["status_key"] == "ready"),
        "cond_fail": sum(1 for r in vis if r["status_key"] == "cond"),
        "waiting": sum(1 for r in vis if r["status_key"] == "wait"),
        "missed": sum(1 for r in vis if r["status_key"] == "missed"),
        "unpicked": sum(1 for r in vis if r["status_key"] == "unpicked"),
        "legacy": sum(1 for r in vis if r["status_key"] == "legacy"),
        "player_layer": _int(layer),
        "player_realm": player_realm,
        "player_realm_name": realms.get(str(player_realm)) or "",
    }
    from app.game_data.delivery import with_inventory
    deliveries = with_inventory(meta_obj.get("deliveries", {}), player)
    for delivery in deliveries.values():
        qid = delivery["id"]
        code = _int((saved.get(qid) or {}).get("state"))
        delivery["done"] = code in DONE_STATES
        delivery["active"] = code in DOING_STATES
        delivery["status"] = (by_id.get(qid) or {}).get("status_key") or (
            "done" if code in DONE_STATES else "submitted" if code == 6 else
            "doing" if code in DOING_STATES else "failed" if code == 4 else
            "abandoned" if code == 5 else "unknown")
    return {"deliveries": deliveries,
            "rows": rows, "stats": stats, "storylines": storylines,
            "dup_names": meta_obj.get("dup_names") or {},
            "groups": meta_obj.get("groups") or [],
            "chains": meta_obj.get("chains") or [], "branches": meta_obj.get("branches") or [],
            "edges": meta_obj.get("edges") or [],
            "diagnostics": meta_obj.get("diagnostics") or {},
            "egg_notes": egg_notes,
            "attr_names": meta_obj.get("attr_names") or {},
            "quest_index": meta_obj.get("quest_index") or {},
            "chapter_order": meta_obj.get("chapter_order") or {},
            "chapter_tones": meta_obj.get("chapter_tones") or {},
            "realms": realms, "states": states}


def post(rows, state, original, path):
    if isinstance(rows, dict):
        rows["src"] = os.path.basename(original) if original else os.path.basename(path or "")
    return rows


def enrich(module, meta_obj, state=None):
    return module


def summary(module):
    stats = (module.get("rows") or {}).get("stats") or {}
    return ("支线：%d 个，已完成 %d 个，进行中 %d 个，待提交 %d 个，"
            "未完成 %d 个，已错过 %d 个；剧情线 %d 条" % (
                stats.get("total", 0), stats.get("done", 0), stats.get("doing", 0),
                stats.get("submitted", 0), stats.get("todo", 0),
                stats.get("missed", 0), stats.get("storylines", 0)))
