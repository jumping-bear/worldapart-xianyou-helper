# -*- coding: utf-8 -*-
"""红尘扫描：按存档标注每条角色线任务状态与进度。

跨模块资源（头像 base64）只读取落盘快照文件，不 import 其它模块。

状态语义（面向玩家，避免把"没走到"误报成"已错过"）：
  done        已完成
  doing       进行中
  ready       可接取（前置完成且条件满足）
  unpicked    另一条路（已到分叉点且明确选了另一个互斥选项）—— 不计入完成度分母
  skipped     已跳过（孤立节点，本线剧情已推进到更深处，永远接不到）—— 同样不计入分母
  notstarted  未开始（前置未完成，还没走到这里）—— 中性灰，不算漏做
  locked      未解锁（前置已到但好感/属性/灵石等条件不足）

完成度分母 = 全部任务 - 因分支选择放弃的任务(unpicked) - 已跳过(skipped)。
这样二选一选了另一个、或剧情已越过同义变体，都不会再被当成"未完成"，玩家能够 100%。

每条线另外产出 remaining（"还差什么"清单）与 rings（每环剩余数），供前端
直接回答"我还剩哪些任务、为什么没做"，而不是让玩家自己在任务树里找。
"""
import json
import os
from functools import lru_cache

from app.tablekit import interact_attr_level as _shared_attr_level

DONE_STATES = (2, 3)
DOING_STATES = (1, 6)
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
_AVATARS_FILE = os.path.join(_ROOT, "memoria_avatars_meta.json")


def _int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def meta(metadata):
    return metadata.get("hongchen") or {
        "lines": [], "quests": [], "states": {}, "types": {}, "stats": {},
        "attr_names": {}, "spaces": {}, "done_states": list(DONE_STATES),
        "doing_states": list(DOING_STATES),
    }


@lru_cache(maxsize=1)
def _load_avatars():
    try:
        with open(_AVATARS_FILE, encoding="utf-8-sig") as handle:
            raw = json.load(handle)
    except Exception:
        return {}, {}
    images = raw.get("avatars") if isinstance(raw.get("avatars"), dict) else {}
    icons = raw.get("icons") if isinstance(raw.get("icons"), dict) else {}
    return images, icons


def prepare(game_dir):
    return _load_avatars()


def _avatar_for(npc_id, avatars):
    images, icons = avatars if isinstance(avatars, tuple) else ({}, {})
    if not npc_id:
        return ""
    icon = icons.get(str(npc_id)) or icons.get(npc_id) or ""
    return images.get(icon) or ""


def _realm_layer(player):
    return _int((player.get("combat") or {}).get("cultivate_layer_id"))


def _realm_for_layer(phases, layer):
    """玩家修炼层数 -> 境界 id（10 → 1 炼气期，29 → 2 筑基期）。

    阶段 id 与层数 id 同源（个位/十位即境界段），取 <= 当前层数的最大阶段，
    再回到该阶段所属境界。数据来自快照里的 phases（阶段 id -> 境界 id）。
    """
    if layer is None:
        return 0
    best = 0
    for raw, realm_id in (phases or {}).items():
        phase = _int(raw)
        if phase <= _int(layer) and phase > best:
            best = phase
    return _int((phases or {}).get(str(best)))


def _money(player, meta_obj):
    """灵石存在背包里：按快照里的货币物品 id 累加，避免写死某个版本的道具 id。"""
    bag = player.get("bag") or {}
    wanted = {_int(value) for value in (meta_obj.get("currency") or [50000])}
    total = 0
    for entry in bag.get("items") or []:
        if not isinstance(entry, list) or len(entry) < 2 or not isinstance(entry[1], dict):
            continue
        info = entry[1]
        if _int(info.get("item_id")) in wanted:
            total += _int(info.get("count"))
    return total


def _context(obj, meta_obj, npc_id):
    player = obj.get("playerModel") or {}
    favor = {}
    for record in (obj.get("npcs") or {}).values():
        if isinstance(record, dict) and record.get("npcCfgId") is not None:
            favor[_int(record["npcCfgId"])] = _int(record.get("intimacy"))
    attrs = {}
    name2attr = {}
    for attr_id, attr_name in (meta_obj.get("attr_names") or {}).items():
        if attr_name:
            name2attr[attr_name] = _int(attr_id)
    for key, value in (player.get("interact_attributes") or {}).items():
        attrs[str(_int(key))] = _int(value)
    layer = _realm_layer(player)
    return {"favor": favor, "attrs": attrs, "name2attr": name2attr,
            "money": _money(player, meta_obj), "layer": layer,
            "player_realm": _int((meta_obj.get("phases") or {}).get(
                str((meta_obj.get("layer_phase") or {}).get(str(layer), "")))) or _realm_for_layer(
                    meta_obj.get("phases") or {}, layer),
            "realms": meta_obj.get("realms") or {},
            "phases": meta_obj.get("phases") or {},
            "phase_names": meta_obj.get("phase_names") or {},
            "layer_phases": meta_obj.get("layer_phases") or {},
            "phase_order": meta_obj.get("phase_order") or {},
            "layer_phase": meta_obj.get("layer_phase") or {},
            "attr_levels": meta_obj.get("attr_levels") or {},
            "attr_level_realms": meta_obj.get("attr_level_realms") or {},
            "npc_id": _int(npc_id)}


def _cmp_ok(cur, need, op=""):
    op = op or "≥"
    if op in ("≤", "<="):
        return cur <= need
    if op in ("<", "＜"):
        return cur < need
    if op == ">":
        return cur > need
    if op in ("=", "==", "＝"):
        return cur == need
    return cur >= need


def _attr_level(ctx, attr_id, exp):
    """探索属性等级：统一委托 tablekit.interact_attr_level（PlayerModel ISIL 口径）。"""
    caps = [c for c in ((ctx.get("attr_levels") or {}).get(str(attr_id)) or []) if c > 0]
    if not caps:
        return None
    level_realms = (ctx.get("attr_level_realms") or {}).get(str(attr_id)) or []
    level, _next = _shared_attr_level(caps, exp, level_realms, _int(ctx.get("player_realm")))
    return level


def _eval_gate(gate, ctx):
    """返回 (True/False/None, 说明, 当前值, 需求值)。

    None 表示无法判定，只当提示。支持复合且/或/非：OR 任一分支成立即判满足，
    不把未成立分支的失败项当成硬门槛；只有整体不成立才汇总失败项。
    """
    if not isinstance(gate, dict):
        return None, "", "", ""
    mode = gate.get("mode")
    if mode in ("all", "any"):
        results = [_eval_gate(part, ctx) for part in gate.get("parts") or [] if part]
        if not results:
            return None, "", "", ""
        states = [r[0] for r in results]
        if mode == "any":
            passing = [r for r in results if r[0] is True]
            if passing:
                return True, passing[0][1] or "满足其一", "", ""
            if None in states:
                return None, "", "", ""
            return False, " 或 ".join(r[1] for r in results if r[1]), "", ""
        failing = [r for r in results if r[0] is False]
        if failing:
            return False, "；".join(r[1] for r in failing if r[1]), "", ""
        if None in states:
            return None, "", "", ""
        return True, "；".join(r[1] for r in results if r[1]), "", ""
    kind = gate.get("kind") or ""
    if kind == "not":
        ok, desc, _cur, _need = _eval_gate(gate.get("part") or {}, ctx)
        flipped = (not ok) if ok is not None else None
        return flipped, gate.get("text") or desc, "", ""
    need = _int(gate.get("need"))
    op = gate.get("op") or ""
    if kind == "favor":
        npc = _int(gate.get("npc")) or ctx["npc_id"]
        cur = ctx["favor"].get(npc, 0)
        return _cmp_ok(cur, need, op), "好感 %d/%d" % (cur, need), cur, need
    if kind == "attr":
        name = gate.get("attr_name") or ""
        attr_id = ctx["name2attr"].get(name)
        if attr_id:
            cur = ctx["attrs"].get(str(attr_id), 0)
            if gate.get("level") or "级" in str(gate.get("text") or ""):
                level = _attr_level(ctx, attr_id, cur)
                if level is not None:
                    cur = level
            return _cmp_ok(cur, need, op), "%s %d/%d" % (name, cur, need), cur, need
        return None, "", 0, need
    if kind == "money":
        cur = ctx["money"]
        return _cmp_ok(cur, need, op), "灵石 %d/%d" % (cur, need), cur, need
    if kind == "realm":
        # need 是境界 id（2 = 筑基期），比较玩家当前境界。
        cur = _int(ctx.get("player_realm"))
        need_name = (ctx.get("realms") or {}).get(str(need)) or "未识别境界"
        cur_name = (ctx.get("realms") or {}).get(str(cur)) or "未识别境界"
        return _cmp_ok(cur, need, op), "境界 %s/%s" % (cur_name, need_name), cur_name, need_name
    if kind == "phase":
        # need 是阶段 id（2 = 炼气中期），按阶段先后比较，不能拿层号直接比大小。
        cur_layer = _int(ctx.get("layer"))
        cur_phase = (ctx.get("layer_phase") or {}).get(str(cur_layer)) or ""
        order = ctx.get("phase_order") or {}
        cur_order = order.get(cur_phase, -1)
        need_order = order.get(str(need), 10 ** 6)
        ok = _cmp_ok(cur_order, need_order, op) if cur_order >= 0 else False
        need_name = (ctx.get("phase_names") or {}).get(str(need)) or "目标阶段"
        cur_name = ((ctx.get("layer_phases") or {}).get(str(cur_layer))
                    or (ctx.get("phase_names") or {}).get(cur_phase)
                    or "当前阶段")
        return ok, "阶段 %s/%s" % (cur_name, need_name), cur_name, need_name
    if kind == "layer":
        # need 是层数 id（10 = 炼气后期），按层号比较。
        cur = _int(ctx.get("layer"))
        need_name = ((ctx.get("layer_phases") or {}).get(str(need))
                     or (ctx.get("phase_names") or {}).get(str(need))
                     or "目标修为")
        cur_name = ((ctx.get("layer_phases") or {}).get(str(cur))
                    or (ctx.get("phase_names") or {}).get(str(cur))
                    or "当前修为")
        return _cmp_ok(cur, need, op), "修为 %s/%s" % (cur_name, need_name), cur_name, need_name
    if kind == "quest":
        # 「任务提交」在游戏 ConditionExprSpace.QuestSubmitted 中严格判定 state == 3。
        rec = (ctx.get("_saved") or {}).get(need)
        code = _int(rec.get("state"), -1) if isinstance(rec, dict) else -1
        label = {0: "未接取", 1: "进行中", 2: "已完成", 3: "已提交",
                 4: "已失败", 5: "已放弃", 6: "待提交"}.get(code, "未接取")
        qmode = gate.get("quest_mode") or ""
        if qmode == "任务持有":
            ok, want = code in (1, 2, 6), "已接取"
        elif qmode == "任务接取":
            ok, want = code >= 0, "接取过"
        elif qmode == "任务进行中":
            ok, want = code == 1, "进行中"
        elif qmode == "任务完成":
            ok, want = code in (2, 3), "已完成"
        elif qmode == "任务提交" or str(gate.get("text") or "").startswith("已提交过"):
            ok, want = code == 3, "已提交"
        else:
            ok, want = code in (2, 3), "已完成"
        return ok, "前置任务 %s" % label, label, want
    return None, "", "", ""


def _location(obj, npc_id, spaces):
    """女主此刻在哪：存档 spaces[当前 spaceUuid].spaceId -> 配置里的地点路径。

    不在 obj["npcs"] 里就是"不在当前世界"，绝不拿配置常驻地冒充。
    worldStatus == 2 表示已退隐/寿元已尽，存档保留记录但人已不在。
    """
    empty = {"name": "", "path": "", "region": "", "gone": False, "present": False}
    if not npc_id:
        return empty
    records = (obj or {}).get("npcs")
    found = None
    for record in records.values() if isinstance(records, dict) else ():
        if not isinstance(record, dict) or _int(record.get("npcCfgId")) != npc_id:
            continue
        # 同一配置可能有多份记录（分身/旧档残留），优先选还在世的那个。
        if found is None or (_int(found.get("worldStatus")) == 2
                             and _int(record.get("worldStatus")) != 2):
            found = record
    if found is None:
        return empty
    space = ((obj or {}).get("spaces") or {}).get(found.get("currentSpaceUuid")) or {}
    path = (spaces or {}).get(str(space.get("spaceId"))) or ""
    parts = [part for part in str(path).split(" / ") if part]
    return {"name": parts[-1] if parts else "", "path": " / ".join(parts),
            "region": parts[0] if parts else "",
            "gone": _int(found.get("worldStatus")) == 2, "present": True}


def _edge_nodes(line):
    """本线任务树里出现过边的任务 id；不在集合里 = 孤立节点。"""
    nodes = set()
    for edge in line.get("edges") or []:
        for field in ("from", "to"):
            value = _int((edge or {}).get(field))
            if value:
                nodes.add(value)
    return nodes


def _is_done(code):
    return code in DONE_STATES


def _is_doing(code):
    return code in DOING_STATES


def _apply_alt_routes(quests, ctx):
    """分叉后只能走一条的平行后续：把没走的那条整条线标成「另一条路」。

    依据快照里的 member_next：同一分支组的不同成员各自解锁不同后续
    （如「殿檐暗路」直接接「虚火侵脉」，「当众驳斥」接「焰下交锋」）。
    只有本线剧情已经越过分叉点（后面已有完成任务）时才判定，
    避免玩家刚走到这里、还没做完就被误报。
    """
    links = ctx.get("_alt_links") or {}
    by_id = {q["id"]: q for q in quests}
    if not links or not by_id:
        return
    done_depth = max([q["depth"] for q in quests if q["done"]] or [0])
    routes, marked = {}, False
    for target, info in links.items():
        quest = by_id.get(target)
        if not quest or quest["done"] or quest["doing"]:
            continue
        members = [m for m in info.get("all") or [] if m in by_id]
        chosen = [m for m in members if by_id[m]["done"] or by_id[m]["doing"]]
        if not chosen or set(chosen) & set(info.get("allowed") or []):
            continue
        if done_depth <= _int(quest.get("depth"), 1):
            continue
        quest["status_cls"] = "unpicked"
        quest["status"] = "未选此分支"
        quest["fail_text"] = "当时选了另一条路"
        quest["alt_key"] = info.get("key") or ""
        route = routes.setdefault(quest["alt_key"], {
            "parent": _int(info.get("parent")), "members": members, "skipped": []})
        route["skipped"].append(target)
        marked = True
    if not marked:
        return
    # 被放弃路线上的后续任务同样再也接不到。
    changed = True
    while changed:
        changed = False
        for quest in quests:
            if quest["status_cls"] in ("done", "doing", "unpicked", "skipped"):
                continue
            prev = by_id.get(_int(quest.get("prev")))
            if not prev or prev["status_cls"] != "unpicked":
                continue
            quest["status_cls"] = "unpicked"
            quest["status"] = "未选此分支"
            quest["fail_text"] = "前置「%s」没有走" % prev["name"]
            quest["alt_key"] = prev.get("alt_key") or ""
            routes.setdefault(quest["alt_key"], {
                "parent": 0, "members": [], "skipped": []})["skipped"].append(quest["id"])
            changed = True
    for route in routes.values():
        route["skipped"] = sorted(set(route["skipped"]))
    ctx["_alt_routes"] = routes


def _status_of(quest, code, ctx):
    """返回 (文案, 状态类, 备注, 提示)。

    关键修正：分支任务只有在"已到分叉点 + 同组兄弟任务被完成/进行中"时才算
    unpicked（未选此分支）；没走到、没开始的按 notstarted / locked 处理，
    绝不再笼统报"已错过"。
    """
    if _is_done(code):
        return "已完成", "done", "", []
    if _is_doing(code):
        return "进行中", "doing", "", []

    qid = _int(quest.get("id"))
    key = quest.get("branch_key") or ""
    is_branch = bool(quest.get("branch")) or bool(key)
    names = ctx.get("_names", {})
    codes = ctx.get("_codes", {})
    active = ctx.get("_active", set())

    # 已跳过：与线内任何任务都没有边（孤立的互斥变体），没接没做，
    # 而本线已有更深的已完成任务 —— 说明剧情早越过它了，永远不会再出现。
    # 不写死任务 id，纯结构判定。
    if (code < 0
            and not is_branch
            and qid not in (ctx.get("_edge_nodes") or set())
            and _int(ctx.get("_done_max_depth")) > _int(quest.get("depth"), 1)):
        return "已跳过", "skipped", "这条分支在本档已跳过（剧情已推进到后面）", []

    # 附加条件（好感/属性/灵石）与门槛提示。
    fails, hints, gate_ok = [], [], True
    for gate in quest.get("gates") or []:
        if not gate:
            continue
        ok, desc, _cur, _need = _eval_gate(gate, ctx)
        if desc:
            hints.append(desc)
        if ok is False:
            gate_ok = False
            fails.append(gate.get("text") or "附加条件")
    # 注意：quest.options 是本任务后续分支选项的条件（其它分支条件失败不代表本任务不可接），
    # 不能放进 gate_ok；选项条件只在 options[].check 与详情「选项条件」中展示。

    prev = _int(quest.get("prev"))
    # prev 由「任务提交」/剧情前置推导，父任务仅在进行中(1/6)时后续尚未解锁。
    prev_done = (not prev) or _is_done(codes.get(prev, -1))
    if not prev_done and not is_branch:
        fails.append("前置「%s」未完成" % (names.get(prev) or "未识别任务"))

    if is_branch and key:
        # 只看"同一个互斥分支组"的兄弟任务，不再扫全表。
        siblings = ctx.get("_branch_members", {}).get(key, [])
        chosen = []
        for sid in siblings:
            if sid == qid:
                continue
            scode = codes.get(sid, -1)
            if _is_done(scode) or _is_doing(scode):
                chosen.append(sid)
        fork = _int(ctx.get("_branch_parent", {}).get(key, 0)) or prev
        fork_reached = (fork in active) or bool(chosen)
        if chosen and fork_reached:
            # 优先用玩家实际点选的选项文本（如「言辞支开」），没有则用结果任务名。
            cname = ctx.get("_option_by_target", {}).get((fork, chosen[0])) \
                or (names.get(chosen[0]) or "未识别任务")
            return "未选此分支", "unpicked", "已选择「%s」" % cname, hints
        if not fork_reached:
            return "未开始", "notstarted", "前置剧情还没走到", hints
        if gate_ok:
            return "可接取", "ready", "分叉点已到达，可选择此分支", hints
        return "未解锁", "locked", "；".join(fails) or "条件不足", hints

    # 普通任务。存档里没有接取记录（code < 0）的根任务不能报“可接取”：
    # 缺省状态 0 只表示“没查到”，游戏里这类节点通常要等剧情或结识后才会出现。
    if prev_done and gate_ok:
        if code >= 0 or prev:
            return "可接取", "ready", "", hints
        return "未开始", "notstarted", "等待剧情触发（尚未结识或剧情未到）", hints
    if not prev_done:
        return "未开始", "notstarted", "；".join(fails), hints
    return "未解锁", "locked", "；".join(fails) or "条件不足", hints


def _remaining(quests, ctx, base, done):
    """把"还差什么"翻译成玩家能直接行动的清单。

    四类剩余（可接取 / 进行中 / 未开始 / 差条件）+ 按分支组汇总的"当时选了另一条路"。
    分支未选不算漏做，所以单独成组、不并入 left。
    """
    names = ctx.get("_names") or {}
    active = ctx.get("_active") or set()

    def qname(qid):
        return names.get(qid) or "未识别任务"

    def entry(quest):
        reason = ""
        if quest["status_cls"] == "notstarted":
            prev = quest["prev"]
            # 未开始大多是“前置还没走到”，只留一句最短原因，避免长清单全是重复文案。
            reason = ("前置「%s」" % qname(prev)) if prev and prev not in active else ""
        elif quest["status_cls"] == "locked":
            parts = []
            prev = quest["prev"]
            if prev and prev not in active:
                parts.append("前置「%s」" % qname(prev))
            for check in quest.get("gate_checks") or []:
                if check.get("ok") is False:
                    text = check.get("text") or check.get("desc") or "附加条件"
                    parts.append("%s（当前 %s）" % (text, check.get("cur")))
            # 最多两条，超出的条件留给节点详情。
            reason = "；".join(parts[:2]) or quest.get("fail_text") or "条件不足"
        return {"id": quest["id"], "name": quest["name"], "depth": quest["depth"],
                "status_cls": quest["status_cls"], "status": quest["status"], "reason": reason}

    buckets = {"ready": [], "doing": [], "notstarted": [], "locked": []}
    for quest in quests:
        bucket = buckets.get(quest["status_cls"])
        if bucket is not None:
            bucket.append(entry(quest))
    left = sum(len(items) for items in buckets.values())

    by_id = {quest["id"]: quest for quest in quests}
    order, grouped = [], {}
    for quest in quests:
        key = quest["branch_key"]
        if quest["status_cls"] != "unpicked" or not key:
            continue
        if key not in grouped:
            grouped[key] = []
            order.append(key)
        grouped[key].append(quest)

    choices = []
    for key in order:
        members = [by_id[m] for m in (ctx.get("_branch_members") or {}).get(key, []) if m in by_id]
        if not members:
            members = grouped[key]
        parent = _int((ctx.get("_branch_parent") or {}).get(key, 0)) \
            or (members[0]["prev"] if members else 0)
        chosen, skipped = [], []
        for member in members:
            label = (ctx.get("_option_by_target") or {}).get((parent, member["id"])) or member["name"]
            item = {"id": member["id"], "name": member["name"], "label": label}
            if member["status_cls"] in ("done", "doing"):
                chosen.append(item)
            elif member["status_cls"] == "unpicked":
                skipped.append(item)
        if not skipped:
            continue
        picked_txt = "".join("「%s」" % c["label"] for c in chosen) or "另一条"
        skipped_txt = "".join("「%s」" % s["label"] for s in skipped)
        parent_name = qname(parent) if parent else ""
        rule = "二选一" if len(members) == 2 else ("%d 选 1" % len(members))
        # 流水型分支（f:）没有可跳转的父任务，用"同一段剧情"表述，避免出现"分叉点"空话。
        where = "在「%s」%s" % (parent_name, rule) if parent_name else ("同一段剧情%s" % rule)
        choices.append({
            "key": key, "parent_id": parent, "parent_name": parent_name or "同一段剧情",
            "member_count": len(members), "chosen": chosen, "skipped": skipped,
            "depth": by_id[parent]["depth"] if parent in by_id
                     else (members[0]["depth"] if members else 1),
            "text": "%s：你选了%s，未选%s" % (where, picked_txt, skipped_txt),
            "note": "选了另一条路，这条不会再出现，也不算漏做",
        })

    # 分叉后没走的那条整条路线（例如绕过项焘 → 焰下交锋 / 刀火援手都不会再出现）。
    for key, info in (ctx.get("_alt_routes") or {}).items():
        members = [by_id[i] for i in info.get("members") or [] if i in by_id]
        chosen = [m for m in members if m["status_cls"] in ("done", "doing")]
        skipped = [by_id[i] for i in info.get("skipped") or [] if i in by_id]
        if not chosen or not skipped:
            continue
        parent = _int(info.get("parent")) or (members[0]["prev"] if members else 0)
        label = (ctx.get("_option_by_target") or {}).get((parent, chosen[0]["id"])) or chosen[0]["name"]
        parent_name = qname(parent) if parent else ""
        where = ("在「%s」选了「%s」后" % (parent_name, label)) if parent_name else ("选了「%s」后" % label)
        choices.append({
            "key": "r:" + key, "parent_id": parent,
            "parent_name": parent_name or "同一段剧情",
            "member_count": len(members),
            "chosen": [{"id": m["id"], "name": m["name"], "label": m["name"]} for m in chosen],
            "skipped": [{"id": m["id"], "name": m["name"], "label": m["name"]} for m in skipped],
            "depth": by_id[parent]["depth"] if parent in by_id
                     else (members[0]["depth"] if members else 1),
            "text": "%s，未走%s" % (where, "".join("「%s」" % m["name"] for m in skipped)),
            "note": "走了另一条路，这条路线不会再出现，也不算漏做",
        })

    started = done > 0 or bool(buckets["doing"])
    if left:
        if not started and not buckets["ready"]:
            # 一条线还没有任何进度：不要用“还差 N 个”制造焦虑，直接说明尚未开启。
            brief = "尚未开启 · 共 %d 个节点" % base
        else:
            brief = "还差 " + "、".join(
                "%d 个%s" % (len(buckets[cls]), label)
                for cls, label in (("ready", "可接取"), ("doing", "进行中"),
                                   ("notstarted", "未开始"), ("locked", "差条件"))
                if buckets[cls])
    else:
        brief = "已走完"
    # 下一步：优先可接取，其次差条件（离得最近），最后未开始。
    next_item = None
    for cls in ("ready", "locked", "notstarted"):
        if buckets[cls]:
            first = buckets[cls][0]
            next_item = {"id": first["id"], "name": first["name"], "depth": first["depth"],
                         "why": first["reason"] or first["status"]}
            break
    return {
        "left": left, "done": left == 0, "brief": brief,
        "headline": ("已完成 %d/%d · %s" % (done, base, brief)) if started else brief,
        "ready": buckets["ready"], "doing": buckets["doing"],
        "notstarted": buckets["notstarted"], "locked": buckets["locked"],
        "next": next_item,
        "choices": choices,
        "choice_note": "这些是当时选了另一条路的分支，不会再出现，也不算漏做。",
    }


def _rings(quests):
    """每环的剩余数：给环进度轴标"这一环还剩几个"。"""
    if not quests:
        return []
    rings = []
    for depth in range(1, max(q["depth"] for q in quests) + 1):
        here = [q for q in quests if q["depth"] == depth]
        rings.append({
            "depth": depth, "total": len(here),
            "done": sum(1 for q in here if q["done"]),
            "left": sum(1 for q in here if q["status_cls"] in ("ready", "doing", "notstarted", "locked")),
            "ready": sum(1 for q in here if q["status_cls"] == "ready"),
            "unpicked": sum(1 for q in here if q["status_cls"] == "unpicked"),
            "skipped": sum(1 for q in here if q["status_cls"] == "skipped"),
            "branch": any(q["branch"] for q in here),
        })
    return rings


def scan(obj, meta_obj, state=None):
    player = obj.get("playerModel") or {}
    component = player.get("questComponent") or {}
    saved = {}
    for key, value in (component.get("quests") or {}).items():
        if isinstance(value, dict):
            saved[_int(key)] = value

    # 全部红尘任务的状态码、名称、分支分组，供状态判定使用。
    codes, names = {}, {}
    for quest in meta_obj.get("quests") or []:
        qid = _int(quest.get("id"))
        codes[qid] = _int((saved.get(qid) or {}).get("state"), -1) if qid in saved else -1
        names[qid] = quest.get("name") or "未识别任务"
    branch_members, branch_parent, option_by_target = {}, {}, {}
    for quest in meta_obj.get("quests") or []:
        qid = _int(quest.get("id"))
        for option in quest.get("options") or []:
            for target in option.get("to") or []:
                if option.get("text"):
                    option_by_target[(qid, _int(target))] = option["text"]
    # 同一分支组的不同成员可能各自解锁不同的后续任务（member_next），
    # 玩家没走的那条整条线应算「另一条路」，不能计入未完成。
    alt_links = {}
    for line in meta_obj.get("lines") or []:
        for branch in line.get("branches") or []:
            member_next = branch.get("member_next") or {}
            if not isinstance(member_next, dict):
                continue
            bkey = branch.get("key") or ""
            all_members = [_int(m) for m in branch.get("members") or []]
            for member, targets in member_next.items():
                for target in targets or []:
                    slot = alt_links.setdefault(_int(target), {
                        "key": bkey, "parent": _int(branch.get("parent")),
                        "all": all_members, "allowed": []})
                    if _int(member) not in slot["allowed"]:
                        slot["allowed"].append(_int(member))
    for line in meta_obj.get("lines") or []:
        for branch in line.get("branches") or []:
            bkey = branch.get("key") or ""
            if bkey:
                members = [_int(m) for m in branch.get("members") or []]
                branch_members[bkey] = members
                branch_parent[bkey] = _int(branch.get("parent"))

    lines = []
    spaces = meta_obj.get("spaces") or {}
    for line in meta_obj.get("lines") or []:
        ctx = _context(obj, meta_obj, line.get("npc_id"))
        ctx["_codes"] = codes
        ctx["_saved"] = saved
        ctx["_active"] = {qid for qid, code in codes.items()
                          if _is_done(code) or _is_doing(code)}
        ctx["_names"] = names
        ctx["_branch_members"] = branch_members
        ctx["_branch_parent"] = branch_parent
        ctx["_option_by_target"] = option_by_target
        ctx["_alt_links"] = alt_links
        ctx["_edge_nodes"] = _edge_nodes(line)
        ctx["_done_max_depth"] = max(
            [_int(q.get("depth"), 1) for q in line.get("quests") or []
             if _is_done(codes.get(_int(q.get("id")), -1))] or [0])

        quests = []
        for quest in line.get("quests") or []:
            qid = _int(quest.get("id"))
            item = saved.get(qid) or {}
            code = _int(item.get("state"), -1) if item else -1
            label, cls, fail_text, hints = _status_of(quest, code, ctx)
            # 门槛对比（当前值 / 需求值），供节点详情直接告诉玩家"差多少"。
            gate_checks = []
            for gate in quest.get("gates") or []:
                if not gate:
                    continue
                ok, desc, cur, need = _eval_gate(gate, ctx)
                gate_checks.append({"text": gate.get("text") or "", "kind": gate.get("kind") or "",
                                    "need": need, "cur": cur, "desc": desc, "ok": ok})
            options = []
            for option in quest.get("options") or []:
                if not option:
                    continue
                check = None
                gate = option.get("gate")
                if gate:
                    ok, desc, cur, need = _eval_gate(gate, ctx)
                    check = {"need": need, "cur": cur, "desc": desc, "ok": ok}
                options.append({"text": option.get("text") or "选择",
                                "to": option.get("to") or [], "gate": gate, "check": check})
            quests.append({
                "id": qid,
                "name": quest.get("name") or "未识别任务",
                "desc": quest.get("desc") or "",
                "depth": _int(quest.get("depth"), 1),
                "prev": _int(quest.get("prev")),
                "next": quest.get("next") or [],
                "branch": bool(quest.get("branch")),
                "branch_key": quest.get("branch_key") or "",
                "branch_with": quest.get("branch_with") or [],
                "hidden": bool(quest.get("hidden")),
                "giver": quest.get("giver"),
                "acq_source": _int(quest.get("acq_source")),
                "gates": quest.get("gates") or [],
                "gate_checks": gate_checks,
                "options": options,
                "rewards": quest.get("rewards") or [],
                "attr_gain": quest.get("attr_gain") or [],
                "state": code,
                "accepted": bool(item),
                "accept_time": _int(item.get("acceptTime")),
                "done": _is_done(code),
                "doing": _is_doing(code),
                "status": label,
                "status_cls": cls,
                "fail_text": fail_text,
                "hints": hints,
            })

        # 分叉后没走的那条平行路线（如「殿檐暗路」跳过焰下交锋），整条都算另一条路。
        _apply_alt_routes(quests, ctx)

        # build 的 q.next 历史上恒为空：从 prev / 选项 / 汇合边补齐后续，供详情「后续」跳转展示。
        children = {}
        for quest in quests:
            if quest.get("prev"):
                children.setdefault(quest["prev"], []).append(quest["id"])
        for edge in line.get("edges") or []:
            fr, to = _int((edge or {}).get("from")), _int((edge or {}).get("to"))
            if fr and to and to != fr and to not in children.setdefault(fr, []):
                children[fr].append(to)
        for quest in quests:
            merged_next = list(dict.fromkeys(list(quest.get("next") or []) + children.get(quest["id"], [])))
            quest["next"] = merged_next

        # 情缘线是串行推进的：更早的环还有没走完的任务时，后面的环不该同时显示「可接取」，
        # 否则玩家会以为能一次接好几个。纯按环序判定，不写死任何任务 id。
        # 分支选项可用性由各自分叉点与选项门槛决定（父任务进行中也可能已到对话分叉），不按环序压掉。
        for quest in quests:
            if quest["status_cls"] != "ready" or quest["branch"]:
                continue
            depth = quest["depth"]
            if any(other["depth"] < depth
                   and other["status_cls"] not in ("done", "skipped", "unpicked")
                   for other in quests):
                quest["status_cls"] = "notstarted"
                quest["status"] = "未开始"
                quest["fail_text"] = "前面的环还没走完"

        total = len(quests)
        done = sum(1 for q in quests if q["done"])
        doing = sum(1 for q in quests if q["doing"])
        unpicked = sum(1 for q in quests if q["status_cls"] == "unpicked")
        skipped = sum(1 for q in quests if q["status_cls"] == "skipped")
        ready = sum(1 for q in quests if q["status_cls"] == "ready")
        notstarted = sum(1 for q in quests if q["status_cls"] == "notstarted")
        locked = sum(1 for q in quests if q["status_cls"] == "locked")
        # 完成度分母剔除"选了另一条路"和"已跳过"的任务，两者都不可能再做。
        base = total - unpicked - skipped
        pct = int(round(done * 100 / base)) if base else 0
        remaining = _remaining(quests, ctx, base, done)
        # 整条线的开启条件也做一次当前值判定，页面才能显示“还差多少”。
        open_info = dict(line.get("open") or {})
        if open_info.get("kind") or open_info.get("mode") or open_info.get("kind") == "not":
            ok, desc, cur, need = _eval_gate(open_info, ctx)
            open_info["check"] = {"ok": ok, "desc": desc, "cur": cur, "need": need}
        lines.append({
            "group": line.get("group") or "",
            "name": line.get("name") or "",
            "npc_id": _int(line.get("npc_id")),
            "portrait": line.get("portrait") or "",
            "color": line.get("color") or "#c9866b",
            "location": _location(obj, _int(line.get("npc_id")), spaces),
            "open": open_info,
            "quests": quests,
            "roots": line.get("roots") or [],
            "edges": line.get("edges") or [],
            "branches": line.get("branches") or [],
            "rings": _rings(quests),
            "remaining": remaining,
            "progress": {"total": total, "base": base, "done": done, "doing": doing,
                         "ready": ready, "notstarted": notstarted, "locked": locked,
                         "unpicked": unpicked, "skipped": skipped,
                         "missed": unpicked, "pct": pct,
                         "left": remaining["left"], "headline": remaining["headline"]},
        })

    stats = {"lines": len(lines),
             "quests": sum(len(line["quests"]) for line in lines),
             "done": sum(line["progress"]["done"] for line in lines),
             "doing": sum(line["progress"]["doing"] for line in lines),
             "ready": sum(line["progress"]["ready"] for line in lines),
             "notstarted": sum(line["progress"]["notstarted"] for line in lines),
             "locked": sum(line["progress"]["locked"] for line in lines),
             "unpicked": sum(line["progress"]["unpicked"] for line in lines),
             "skipped": sum(line["progress"]["skipped"] for line in lines)}
    return {"rows": lines, "stats": stats,
            "states": meta_obj.get("states") or {},
            "types": meta_obj.get("types") or {}}


def post(rows, state, original, path):
    if isinstance(rows, dict):
        rows["src"] = os.path.basename(original) if original else os.path.basename(path or "")
    return rows


def enrich(module, meta_obj, state=None):
    data = module if isinstance(module, dict) else {}
    rows = data.get("rows") or {}
    avatars = state if isinstance(state, tuple) else _load_avatars()
    for line in rows.get("rows") or []:
        line["avatar"] = _avatar_for(line.get("npc_id"), avatars)
    return data


def summary(module):
    rows = (module.get("rows") or {}) if isinstance(module, dict) else {}
    stats = rows.get("stats") or {}
    return ("红尘：%d 条角色线 / %d 个任务，已完成 %d，进行中 %d，可接取 %d，"
            "未开始 %d，未解锁 %d，分支选了另一条路 %d，已跳过 %d（后两者不算漏做）" % (
                stats.get("lines", 0), stats.get("quests", 0), stats.get("done", 0),
                stats.get("doing", 0), stats.get("ready", 0), stats.get("notstarted", 0),
                stats.get("locked", 0), stats.get("unpicked", 0), stats.get("skipped", 0)))
