# -*- coding: utf-8 -*-
"""奇遇：配置表 → 模块快照（自 meta_update.py 原样搬入）。"""
import difflib
import json
import os
import re

from meta_update import (
    SCHEMA, _call_parts, _clip, _const_args, _const_value, _expr_ints, _int, _plain, _rows,
    _text, build_realms, build_spaces,
)
from app import acquire
from app.tablekit import merge_constants
from app.game_data.cultivation import layer_maps as _layer_maps


EVENT_GRADE_NAMES = {1: "上品", 2: "中品", 3: "下品"}
EVENT_GRADE_HINT = "上品结局的平均奖励优于中品，中品优于下品；具体奖励见每条结局。"

# 条件表达式里常出现「拥有物品数量(50000)」这类裸 id；构建时先把物品名/货币表准备好，
# 渲染成「拥有 灵石」而不是「拥有物品 50000 数量」。
_ITEM_NAMES = {}
_CURRENCY = set()
_REALMS = {}
_LAYER_PHASES = {}
_LAYER_NUMS = {}


_OP_NAMES = {
    ">=": ">=", "大于等于": ">=", ">": ">", "大于": ">",
    "<": "<", "小于": "<", "<=": "<=", "小于等于": "<=",
    "==": "==", "等于": "==", "=": "==", "!=": "!=",
}
_LOGIC_AND = {"&&", "and", "且"}
_LOGIC_OR = {"||", "or", "或"}
_LOGIC_NOT = {"!", "not", "非"}
_OP_INVERT = {">=": "<", ">": "<=", "<=": ">", "<": ">=", "==": "!=", "!=": "=="}
_OP_MIRROR = {">=": "<=", ">": "<", "<=": ">=", "<": ">"}


def _humanize_gate(text, realms, layer_phases):
    """把表达式里的阶段/层数阈值换成境界名和阶段名。"""
    if not text:
        return text
    text = re.sub(r"(?:修炼阶段|境界)\s*(?:>=|≥|达到)\s*(\d+)",
                  lambda m: "境界达到「%s」" % (realms.get(m.group(1)) or "未知境界"),
                  text)
    text = re.sub(r"(?:(?:修炼)?层数|修为)\s*(?:>=|≥|达到)\s*(\d+)",
                  lambda m: "修为达到「%s」" % (layer_phases.get(m.group(1)) or ("第 %s 层" % m.group(1))),
                  text)
    text = text.replace("指定年月日时辰", "在特定时辰")
    return text


def _left_key(node):
    """解析「玩家.境界」这类索引表达式，返回 (拥有者, 字段)。"""
    node = node[1] if isinstance(node, (list, tuple)) and len(node) == 2 \
        and isinstance(node[1], dict) else node
    if not isinstance(node, dict):
        return "", ""
    owner = ""
    target = node.get("target")
    if isinstance(target, list) and len(target) > 1 and isinstance(target[1], dict):
        owner = str(target[1].get("name") or "")
    key = ""
    index = node.get("index")
    if isinstance(index, list) and len(index) > 1 and isinstance(index[1], dict):
        key = str(index[1].get("value") or "")
    return owner, key


def _self_check(node, self_id):
    """交互点的“任务目标未激活 / 非（已提交自身）”是自检，不是给玩家的开启条件。"""
    call, index, args = _call_parts(node)
    ids = {_int(value) for value in _expr_ints(args)}
    if not self_id or self_id not in ids:
        return False
    if call in ("!", "非") or index in ("!", "非"):
        inner = _call_parts(args[0]) if args else ("", "", [])
        if inner[1] in ("任务提交", "任务持有", "任务接取", "任务进行中"):
            return True
    return index in ("任务目标未激活", "任务目标激活中")


def _gate_text(node, attrs, quest_names, realms, layer_phases, layer_numbers, self_id=0,
               ignore_family=False):
    """统一走 acquire：奇遇与支线对同一表达式永远得到同一句人话。"""
    return acquire.gate_text(node, {
        "attrs": attrs, "quest_names": quest_names,
        "realms": realms, "layer_phases": layer_phases,
        "layer_local": layer_numbers, "ignore_family": ignore_family,
    }, self_id)


_QUEST_STATE_CALLS = {"任务提交", "任务持有", "任务接取", "任务进行中"}


def _walk_expr(node):
    """遍历表达式节点，兼容 list/dict 两种写法。"""
    if isinstance(node, list):
        for item in node:
            yield from _walk_expr(item)
        return
    if not isinstance(node, dict):
        return
    yield node
    for key in ("func", "arguments", "target", "index", "args"):
        value = node.get(key)
        if value is not None:
            yield from _walk_expr(value)


def _is_accept_call(name):
    return isinstance(name, str) and "接取" in name and "任务" in name


def _accept_ids(node):
    """表达式里“接取任务(X)”指向的任务 id；不写死具体任务。"""
    ids = set()
    for item in _walk_expr(node or {}):
        call, index, args = _call_parts(item)
        if _is_accept_call(call) or _is_accept_call(index):
            ids.update(_int(value) for value in _const_args(args)
                       if isinstance(value, int))
    return ids


def _quest_refs(node):
    """收集 [(任务id, 状态, 是否被非包裹)]，兼容 条件.任务提交 / 任务触发.任务提交。"""
    refs, seen = [], set()

    def visit(current, negated=False):
        if isinstance(current, list):
            for item in current:
                visit(item, negated)
            return
        if not isinstance(current, dict):
            return
        call, index, args = _call_parts(current)
        if call in ("非", "!", "not") or index in ("非", "!", "not"):
            for arg in args:
                visit(arg, not negated)
            return
        state = None
        if call == "条件" and index in _QUEST_STATE_CALLS:
            state = index
        elif call in _QUEST_STATE_CALLS:
            state = call
        elif call == "任务触发" and index in _QUEST_STATE_CALLS:
            state = index
        if state:
            for value in _const_args(args):
                if isinstance(value, int):
                    key = (_int(value), state, negated)
                    if key not in seen:
                        seen.add(key)
                        refs.append(key)
            return
        for key in ("func", "arguments", "target", "index", "args"):
            value = current.get(key)
            if value is not None:
                visit(value, negated)

    visit(node)
    return refs


def _prereq_quest_refs(node, under_or=False, negated=False):
    """收集 [(任务id, 状态名, 是否被非包裹, 是否在或分支下, 调用节点)]。"""
    out = []
    if isinstance(node, list):
        for item in node:
            out.extend(_prereq_quest_refs(item, under_or, negated))
        return out
    if not isinstance(node, dict):
        return out
    call, index, args = _call_parts(node)
    args = acquire._norm_args(args)
    if call in _LOGIC_NOT or index in _LOGIC_NOT:
        for arg in args:
            out.extend(_prereq_quest_refs(arg, under_or, not negated))
        return out
    if call in _LOGIC_AND or index in _LOGIC_AND:
        for arg in args:
            out.extend(_prereq_quest_refs(arg, under_or, negated))
        return out
    if call in _LOGIC_OR or index in _LOGIC_OR:
        for arg in args:
            out.extend(_prereq_quest_refs(arg, True, negated))
        return out
    state = None
    if call == "条件" and index in _QUEST_STATE_CALLS:
        state = index
    elif call in _QUEST_STATE_CALLS:
        state = call
    elif call == "任务触发" and index in _QUEST_STATE_CALLS:
        state = index
    if state:
        for value in _const_args(args):
            if isinstance(value, int):
                out.append((_int(value), state, negated, under_or, node))
        return out
    for key in ("func", "arguments", "target", "index", "args"):
        value = node.get(key)
        if value is not None:
            out.extend(_prereq_quest_refs(value, under_or, negated))
    return out


def _flag_refs(node, negated=False):
    """正向的随机事件剧情标记（非任务），例如「祭坛可进入」；被「非」包裹的不算正向前置。"""
    flags, seen = [], set()

    def visit(current, neg):
        if isinstance(current, list):
            for item in current:
                visit(item, neg)
            return
        if not isinstance(current, dict):
            return
        call, index, args = _call_parts(current)
        args = acquire._norm_args(args)
        if call in _LOGIC_NOT or index in _LOGIC_NOT:
            for arg in args:
                visit(arg, not neg)
            return
        if not neg and call == "随机事件" and index and index not in seen:
            seen.add(index)
            flags.append(index)
        for key in ("func", "arguments", "target", "index", "args"):
            value = current.get(key)
            if value is not None:
                visit(value, neg)

    visit(node, negated)
    return flags


_TRIGGER_NOTES = {
    "enter_scene": "进入场景时判定；已在场景内需要先离开再进入，等到对应月份不会补判",
    "quest": "完成指定任务后判定",
    "realm": "境界达到后判定",
    "layer": "修为达到后判定",
    "trigger": "满足触发条件时判定",
    "interaction": "到地点交互时判定",
    "dialogue": "对话选择时接取",
    "none": "到地点即可触发",
    "unknown": "触发方式待确认",
}


def _trigger_note(open_info):
    return _TRIGGER_NOTES.get((open_info or {}).get("kind"), "")


def _internal_only_cond(cond):
    """选项条件是否只是奇遇自身的状态自检（不构成玩家门槛）。"""
    text = cond.get("text") or ""
    if cond.get("checks"):
        return False
    if not any(tag in text for tag in ("奇遇进行中", "已接取", "已提交",
                                       "任务进行中", "任务持有", "任务提交", "任务接取")):
        return False
    return not re.search(r"(等级|灵石|层|境界|时辰|声望|好感)\s*[><=≥≤]", text)


_OP_COMPLEMENTS = {(">=", "<"), ("<", ">="), (">", "<="), ("<=", ">"), ("==", "!="), ("!=", "==")}


def _dedupe_conds(conds):
    """检查项相同的条件只保留一条（同一选项可能同时带“选项门槛”和“分支路由条件”）。"""
    out, index = [], {}
    for cond in conds or []:
        checks = cond.get("checks") or []
        key = (json.dumps(checks, ensure_ascii=False, sort_keys=True) if checks
               else "t:" + str(cond.get("text") or ""))
        if key in index:
            slot = index[key]
            if cond.get("cost") or out[slot].get("cost"):
                out[slot] = dict(out[slot], cost=True)
            elif cond.get("from_gate") and not out[slot].get("from_gate"):
                out[slot] = cond
            continue
        index[key] = len(out)
        out.append(cond)
    return out


def _complementary_attr_conds(conds_a, conds_b):
    """两组条件是否恰好互为补集（同一属性同一阈值、比较符相反）。"""
    def signature(conds):
        out = set()
        for cond in conds or []:
            for check in cond.get("checks") or []:
                if (isinstance(check, dict) and check.get("t") == "attr"
                        and check.get("op") in (">=", "<", ">", "<=", "==", "!=")):
                    out.add((str(check.get("a")), check.get("op"), check.get("v")))
        return out
    sa, sb = signature(conds_a), signature(conds_b)
    if len(sa) != 1 or len(sb) != 1:
        return False
    (a1, o1, v1), (a2, o2, v2) = next(iter(sa)), next(iter(sb))
    return a1 == a2 and v1 == v2 and (o1, o2) in _OP_COMPLEMENTS


def _lines(value):
    """把“善恶值 +10|好感度 -10”这类多段文案拆成列表。"""
    return [part.strip() for part in re.split(r"[|\n]", _text(value)) if part.strip()]


_RETRY_NOTES = {
    "木桩已拔、不可逆，不走暂离": "木桩已被拔起，无法重来",
    "旗已毁不可逆，不做暂离": "旗已毁，无法重来",
    "战前已逆吸毁石，不做暂离": "石头已在战前被毁，无法重来",
    "战前已断脉取矿、不可逆，不走暂离": "矿脉已在战前被取走，无法重来",
}
_BATTLE_NODES = {"B1": "小火灵"}


def _retry_note(match):
    text = match.group(1)
    return "（%s）" % _RETRY_NOTES.get(text, "此战失败后无法重来")


def _battle_fail_note(match):
    note = match.group(2).replace("摊已拍散", "摊子已被拍散").replace("不可回访", "无法再来")
    return "与%s战斗失败或逃走（%s）" % (match.group(1), note)


def _polish_path_step(step):
    """把策划备注里的内部术语整理成玩家能看懂的路径。"""
    step = step.split("｜", 1)[0].strip()
    step = re.sub(r"（([^（）]*?)≥(\d+)，不足置灰）", r"（需\1≥\2）", step)
    step = re.sub(r"（([^（）]*?)≥(\d+)，不足置灰$", r"（需\1≥\2）", step)
    step = re.sub(r"（\s*([^（）]*?)\s*在选项上即改）", r"（\1）", step)
    step = step.replace("选项上已扣押注", "已扣押注")
    step = re.sub(r"（原案【[^】]*】= \d+）", "", step)
    step = step.replace("（原案带神识+/善恶+，保留为一次性结局）", "（一次性结局）")
    step = step.replace("（无门槛，一次性收口）", "（无门槛，一次性结局）")
    step = step.replace("（一次性收口，无奖励）", "（一次性结局，无奖励）")
    step = step.replace("（带奖惩的一次性收口）", "（带奖惩的一次性结局）")
    step = step.replace("（带灵机经验的一次性收口）", "（带灵机经验的一次性结局）")
    step = step.replace("（一次性收口）", "（一次性结局）")
    step = step.replace("神识检定成功（含第一轮赢局暂存）", "神识检定成功（第一轮赢下的押注也一并发放）")
    step = step.replace("神识检定成功（≥4）", "神识检定成功（需≥4）")
    step = step.replace("神识检定失败（≥4）", "神识检定失败（需≥4）")
    step = re.sub(r"神识检定成功（1003 要求 (\d+) 级，成功率按常量表 ATTR_CHECK_\*）",
                  r"神识检定成功（需神识 \1 级）", step)
    step = step.replace("战前扣生命 70%", "战前扣除当前生命的 70%")
    step = re.sub(r"战前 flow \d+ 扣当前生命 (\d+)%", r"战前扣除当前生命的 \1%", step)
    step = re.sub(r"灵机检定成功（押注赢局暂存 \d+，本结局一并发放）",
                  "灵机检定成功（赢下的押注会一并发放）", step)
    step = re.sub(r"（败/逃走暂离 [^）]*，回访直达 [^）]*）", "（失败或逃走会暂时离开，可回访再战）", step)
    step = re.sub(r"（败/逃走暂离 [^）]*，回访重播首屏）", "（失败或逃走会暂时离开，可回访再战）", step)
    step = re.sub(r"（败/逃走暂离 [^）]*）", "（失败或逃走会暂时离开，可回访再战）", step)
    step = re.sub(r"（([^（）]*(?:不可逆|不[做走]暂离)[^（）]*)）", _retry_note, step)
    step = step.replace("不可回访", "无法再来")
    step = step.replace("（不可逃，无暂离）", "（此战无法逃跑）")
    step = step.replace("（不可逃）", "（此战无法逃跑）")
    step = re.sub(r"（不可逃$", "（此战无法逃跑）", step)
    step = re.sub(r"（补写结局.*$", "", step)
    step = re.sub(r"（新增结局.*$", "", step)
    step = re.sub(r"^战斗·(.+?)\s+胜$", r"战胜\1", step)
    step = re.sub(r"^战斗·(.+?)\s+败/逃（([^）]*)）$", _battle_fail_note, step)
    step = re.sub(r"^B(\d+)\s*胜$",
                  lambda m: "战胜%s" % _BATTLE_NODES.get("B" + m.group(1), "对手"), step)
    step = re.sub(r"^B(\d+)\s*败或逃.*$",
                  lambda m: "与%s战斗失败或逃走" % _BATTLE_NODES.get("B" + m.group(1), "对手"), step)
    step = step.replace("战败/逃", "战斗失败或逃走")
    step = re.sub(r"(?<!战斗)战败", "战斗失败", step)
    step = step.replace("逃跑", "逃走")
    return step.strip()


# 达成路径的人工注解放在数据文件里（notes.json），游戏更新只改 JSON、不改代码：
# 每条按结局标题（首选）或结局 id 关联，都对不上就跳过、回退到策划备注里的「路径：」标注。
NOTES_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "notes.json")


def _load_path_notes():
    try:
        with open(NOTES_FILE, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return []
    notes = data.get("notes") if isinstance(data, dict) else data
    out = []
    for note in notes or []:
        if not isinstance(note, dict):
            continue
        title = _text(note.get("ending_title") or note.get("title")).strip()
        ending_id = _int(note.get("ending_id") or note.get("id"))
        path = note.get("path") or []
        if isinstance(path, str):
            path = [path]
        path = [str(step).strip() for step in path if str(step).strip()]
        if not title and not ending_id:
            continue
        out.append({"id": ending_id, "title": title, "path": path})
    return out


PATH_NOTES = _load_path_notes()


def _ending_routes(tree):
    """同一次遍历保留选项、该步条件与结局，自动续接的条件随上一步展示。"""
    nodes = (tree or {}).get("nodes", {})
    routes = {}

    def cosmetic(c):
        return c.get("event_flag") and not c.get("from_gate")

    def guard(branch):
        return tuple(json.dumps(c, sort_keys=True) for c in branch.get("conds", []) if not cosmetic(c))

    def outcomes(target, seen):
        # 只穿过自动旁白，比较后续的条件序列和结局，避免合并胜负相反的路线。
        if target.startswith("e:"):
            return {(target,)}
        if target in seen or target not in nodes or len(seen) >= 32:
            return None
        ends = set()
        for option in nodes[target].get("options", []):
            if option.get("t"):
                return None
            for branch in [option, *option.get("alts", [])]:
                for dest in [branch.get("to"), *branch.get("after", [])]:
                    if not dest:
                        continue
                    child = outcomes(dest, seen | {target})
                    if not child:
                        return None
                    ends.update(guard(branch) + item for item in child)
        return ends or None

    def walk(key, steps, seen):
        if key in seen or key not in nodes or len(seen) >= 32:
            return
        for opt in nodes[key].get("options", []):
            label = _polish_path_step(_plain(opt.get("t") or ""))
            branches = [opt, *opt.get("alts", [])]
            # 在同一结果组内比较。胜利和失败可能各自包含两段不同旁白。
            equivalent = set()
            if len(branches) > 1 and any(cosmetic(c) for b in branches for c in b.get("conds", [])):
                groups = {}
                for branch in branches:
                    groups.setdefault(guard(branch), []).append(branch)
                for group in groups.values():
                    if len(group) < 2 or any(b.get("after") for b in group):
                        continue
                    targets = [outcomes(b.get("to", ""), set()) for b in group]
                    if targets[0] and all(t == targets[0] for t in targets):
                        equivalent.update(id(b) for b in group)
            for branch in branches:
                path = list(steps)
                conds = [c for c in branch.get("conds", [])
                         if id(branch) not in equivalent or not cosmetic(c)]
                if label or (conds and not path):
                    path.append({"text": label, "conds": _dedupe_conds(conds)})
                elif conds:
                    prev = path[-1]
                    path[-1] = dict(prev, conds=_dedupe_conds(prev["conds"] + conds))
                for target in [branch.get("to") or "", *branch.get("after", [])]:
                    if target.startswith("e:"):
                        group = routes.setdefault(target[2:], [])
                        if path not in group:
                            group.append(path)
                    elif target.startswith("d:"):
                        walk(target, path, seen | {key})

    walk((tree or {}).get("root"), [], set())
    for group in routes.values():
        group.sort(key=lambda path: (sum(bool(s["text"]) for s in path),
                                     sum(len(s["text"]) for s in path),
                                     tuple(s["text"] for s in path),
                                     sum(len(s["conds"]) for s in path)))
    return routes


def _tree_ending_paths(tree, routes=None):
    routes = _ending_routes(tree) if routes is None else routes
    paths = {}
    for eid, group in routes.items():
        for path in group:
            labels = [s["text"] for s in path if s["text"]]
            if labels:
                paths[eid] = labels
                break
    return paths


_STATE_HINT_RE = re.compile(
    r"首次|再次|检定|成功|失败|仅|只有|若|如果|否则|随机|概率|前置|需|≥|>|[0-9]+级|且|不触发|引出|已|未")


def _manual_ending_path(ending_id, title, note):
    """notes.json 人工注解（标题优先、id 兜底），无则回退策划备注「路径：」。"""
    matched = next((item for item in PATH_NOTES
                    if item["title"] and _text(title).strip() == item["title"]), None)
    if matched is None:
        matched = next((item for item in PATH_NOTES
                        if item["id"] and _int(ending_id) == item["id"]), None)
    if matched:
        return list(matched["path"])
    return _designer_path(note)


def _path_notes(ending_id, title, note, path):
    """从人工注解/策划备注中提取路径骨架之外的状态前提与检定结果。"""
    candidates = []
    for item in PATH_NOTES:
        if ((item["title"] and _text(title).strip() == item["title"])
                or (item["id"] and _int(ending_id) == item["id"])):
            candidates.extend(item["path"])
    candidates.extend(_designer_path(note))
    path_norm = [_norm_match(step) for step in (path or [])]
    out = []
    for step in candidates:
        norm = _norm_match(step)
        if any(_match_score(norm, item) >= 0.55 for item in path_norm):
            continue
        if _STATE_HINT_RE.search(step) and step not in out:
            out.append(step)
    return out


def _ending_path_detail(ending_id, title, note, tree_paths=None):
    """结局达成路径：(真实选项文本骨架, 状态前提/检定结果补充说明)。

    剧情树可达时以玩家可见的真实选项文本为骨架；不可达时回退人工注解/策划备注速记。
    补充说明只提取路径骨架表达不了的条件语义，不重复、不编造步骤。
    """
    real = list((tree_paths or {}).get(str(_int(ending_id))) or [])
    path = real or _manual_ending_path(ending_id, title, note)
    return path, _path_notes(ending_id, title, note, path)


def _designer_path(note):
    """从策划备注里取出结局达成路径（“路径：A > B > C”）。"""
    text = _text(note)
    match = re.search(r"路径[:：]\s*(.+)$", text, re.S)
    if not match:
        return []
    tail = re.split(r"[；;]", match.group(1))[0]
    steps = [part.strip(" 　。") for part in re.split(r"\s*[>＞]\s*", tail)]
    return [_polish_path_step(step) for step in steps if step]


# 达成路径里的“（需X≥N）”“（X≥N）”“（需X N 级）”阈值，策划备注是手写的、会过期，
# 必须对齐到对话树里选项的真实条件（tree.nodes.*.options[].conds[].checks）。下面这组函数负责对齐。
_THRESHOLD_RE = re.compile(r"^(.*?)（(需)?\s*([^（）]*?)\s*(≥|>)\s*(\d+)\s*）$")
_LEVEL_RE = re.compile(r"^(.*?)（(需)?\s*([^（）]*?)\s*(\d+)\s*级）$")
# 策划备注常把门槛写在句尾，如「帮少女说话　【医术1级 ✓】」；这类标注会随版本过期。
_BRACKET_RE = re.compile(r"\s*【([^】]*)】\s*$")
_VERDICT_RE = re.compile(r"^(神识|灵机|体魄|辩道|医术)检定(成功|失败)$")


def _norm_match(text):
    """去掉标点与空白，供选项文本与路径步骤做模糊匹配。"""
    return re.sub(r"[\s\u3000。，、！？；：\"'“”‘’「」『』（）()【】…—·~＞≥]", "", text or "")


def _match_score(a, b):
    """路径步骤与选项文本的相似度：子串匹配优先，否则按最长公共子序列。"""
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    if a in b:
        return 0.85 + 0.15 * len(a) / len(b)
    if b in a:
        return 0.85 + 0.15 * len(b) / len(a)
    # 策划备注常把选项缩写成「反问坐庄」，而真实选项是一整句话；
    # 按字符顺序包含关系给一个较高分，避免误挂「以实际选项为准」。
    if len(a) >= 3:
        cursor = 0
        for char in a:
            cursor = b.find(char, cursor)
            if cursor < 0:
                break
            cursor += 1
        else:
            return 0.8
    return difflib.SequenceMatcher(None, a, b).ratio()


def _positive_checks(checks):
    """只保留“可达正向门槛”的检查：属性 / 灵石 / 物品的 >= 或 >。"""
    out = []
    for check in checks or []:
        if not isinstance(check, dict) or check.get("op") not in (">=", ">"):
            continue
        kind = check.get("t")
        if kind == "attr":
            out.append(("attr", check.get("a"), check.get("op"), check.get("v")))
        elif kind == "money":
            out.append(("money", None, check.get("op"), check.get("v")))
        elif kind == "item":
            out.append(("item", check.get("i"), check.get("op"), check.get("v")))
    return out


def _render_need(checks, attrs, items, currency):
    """把正向检查渲染成“需体魄≥8 且 灵石≥50”（同一属性取最低门槛）。"""
    best = {}
    for kind, key, op, value in checks:
        if value is None:
            continue
        slot = (kind, key)
        if slot not in best or value < best[slot][1]:
            best[slot] = (op, value)
    parts = []
    for (kind, key), (op, value) in sorted(best.items(), key=lambda item: (item[0][0], str(item[0][1]))):
        symbol = "≥" if op == ">=" else ">"
        if kind == "attr":
            name = (attrs.get(str(key)) or {}).get("name") or "未识别属性"
            parts.append("%s%s%s" % (name, symbol, value))
        elif kind == "money":
            parts.append("灵石%s%s" % (symbol, value))
        else:
            if key in currency:
                parts.append("灵石%s%s" % (symbol, value))
            else:
                name = (items.get(str(key)) or {}).get("name") or "未识别物品"
                parts.append("%s%s%s" % (name, symbol, value))
    return "需" + " 且 ".join(parts) if parts else ""


def _tree_option_checks(tree):
    """从剧情树收集 (规范化选项文本, 原始检查列表)，供阈值对齐。"""
    records = []
    for node in (tree or {}).get("nodes", {}).values():
        for option in node.get("options") or []:
            text = option.get("t") or ""
            if not text:
                continue
            checks = []
            for cond in option.get("conds") or []:
                checks.extend(cond.get("checks") or [])
            records.append((_norm_match(text), checks))
    return records


def _attr_id_by_name(attrs, name):
    for attr_id, info in attrs.items():
        if (info or {}).get("name") == name:
            return _int(attr_id)
    return 0


def _min_attr_threshold(records, attr_id):
    values = []
    for _norm, checks in records:
        for check in checks or []:
            if (isinstance(check, dict) and check.get("t") == "attr"
                    and _int(check.get("a")) == attr_id and check.get("op") in (">=", ">")):
                value = check.get("v")
                if value is not None:
                    values.append(value)
    return min(values) if values else None


def _align_path_step(step, records, attrs, items, currency, keep_on_miss=False):
    """把单条路径步骤里的“（需X≥N）”“（X≥N）”“（需X N 级）”阈值对齐到剧情树的真实选项条件。"""
    # 策划备注里的「【医术1级 ✓】」会随版本过期（实际选项可能已要求 4 级），
    # 先剥掉旧标注，再按真实选项条件重算，避免同一结局出现两个不同等级。
    bracket = _BRACKET_RE.search(step)
    if bracket:
        step = step[:bracket.start()].strip(" 　")
    match = _THRESHOLD_RE.match(step) or _LEVEL_RE.match(step)
    if match:
        core = match.group(1).strip()
    elif bracket:
        core = step
    else:
        return step
    core_norm = _norm_match(core)
    if not core_norm:
        return step
    scored = [(_match_score(core_norm, opt_norm), checks) for opt_norm, checks in records]
    best_score = max((score for score, _ in scored), default=0.0)
    if best_score >= 0.55:
        merged = []
        for score, checks in scored:
            if score >= best_score - 0.001:
                merged.extend(checks)
        need = _render_need(_positive_checks(merged), attrs, items, currency)
        if need:
            return "%s（%s）" % (core, need)
        return core
    if not match:
        return step
    # 流程型“神识检定成功/失败”等无法按选项文本匹配，改用属性名在树里找回真实门槛。
    verdict = _VERDICT_RE.match(core)
    if verdict:
        attr_id = _attr_id_by_name(attrs, verdict.group(1))
        threshold = _min_attr_threshold(records, attr_id) if attr_id else None
        if threshold:
            return "%s（需%s≥%s）" % (core, verdict.group(1), threshold)
    if keep_on_miss:
        return core if match else step
    if "（以实际选项为准）" in step:
        return step
    return "%s（以实际选项为准）" % step


def _align_path(path, tree, attrs, items, currency, keep_on_miss=False):
    """把整条达成路径的阈值对齐到剧情树。"""
    records = _tree_option_checks(tree)
    if not records:
        return list(path)
    return [_align_path_step(step, records, attrs, items, currency, keep_on_miss)
            for step in (path or [])]


def _node_args(node, args):
    if not args and isinstance(node, dict):
        args = node.get("arguments") or []
    return acquire._norm_args(args)


def _operand_text(node, attrs, quest_names=None):
    """把条件左/右值渲染成人话，并保留可用于判定的属性/物品/任务标识。"""
    name, index, args = _call_parts(node)
    args = _node_args(node, args)
    names = quest_names or {}
    owner, field_key = acquire._left_key(node)
    if owner == "玩家" and field_key:
        if field_key == "灵石":
            return {"text": "灵石", "money": True}
        if field_key in ("达到修炼层数", "修炼层数"):
            return {"text": "修为", "layer": True}
        if field_key in ("修炼阶段", "境界"):
            return {"text": "境界", "realm": True}
        if field_key == "宗门":
            return {"text": "宗门"}
    if name == "玩家" and index == "检定探索属性等级":
        values = _const_args(args) or _expr_ints(args)
        attr_id = values[0] if values else 0
        info = attrs.get(str(attr_id)) or {}
        return {"text": (info.get("name") or "未识别属性") + "检定", "check_attr": attr_id,
                "need_level": values[1] if len(values) > 1 else None}
    if name == "玩家" and index == "探索属性等级":
        values = _const_args(args) or _expr_ints(args)
        attr_id = values[0] if values else 0
        info = attrs.get(str(attr_id)) or {}
        return {"text": (info.get("name") or "未识别属性") + "等级", "attr": attr_id}
    if name == "玩家" and index in ("达到修炼层数", "修炼层数"):
        return {"text": "修为"}
    if name == "玩家" and index in ("修炼阶段", "境界"):
        return {"text": "境界"}
    if name == "条件" and index in _QUEST_STATE_CALLS:
        values = _const_args(args) or _expr_ints(args)
        qid = _int(values[0]) if values else 0
        qname = names.get(qid) or names.get(str(qid)) or "未识别任务"
        return {"text": _quest_check_text(index, qname), "q": qid, "qmode": index, "qname": qname}
    if index == "灵石" or name == "灵石":
        return {"text": "灵石", "money": True}
    if name == "拥有物品数量":
        values = _const_args(args) or _expr_ints(args)
        if values:
            item_id = _int(values[0])
            if item_id in _CURRENCY:
                return {"text": "灵石", "money": True}
            item_name = _ITEM_NAMES.get(item_id) or "未识别物品"
            return {"text": "拥有 %s" % item_name, "item": item_id}
    value = _const_value(node)
    if isinstance(value, bool):
        return {"text": "是" if value else "否", "value": value}
    if isinstance(value, (int, float, str)):
        return {"text": str(value), "value": value}
    if name in _QUEST_STATE_CALLS:
        values = _const_args(args) or _expr_ints(args)
        qid = _int(values[0]) if values else 0
        qname = names.get(qid) or names.get(str(qid)) or "未识别任务"
        return {"text": _quest_check_text(name, qname), "q": qid, "qmode": name, "qname": qname}
    if name == "随机事件" and index:
        return {"text": "随机事件标记「%s」" % index}
    if name and index:
        return {"text": "%s·%s" % (name, index)}
    if name:
        return {"text": name}
    return {"text": "条件"}


def _quest_check_text(mode, name):
    if mode == "任务提交":
        return "完成「%s」" % name
    if mode == "任务持有":
        return "已接取「%s」" % name
    if mode == "任务进行中":
        return "「%s」正在进行" % name
    if mode == "任务接取":
        return "曾接取「%s」" % name
    return name


def _negate_condition(sub):
    sub = sub or {}
    text = sub.get("text") or "条件"
    if sub.get("event_flag"):
        return dict(sub, text="非（%s）" % text, neg=True)
    checks = sub.get("checks") or []
    if len(checks) == 1:
        check = dict(checks[0])
        if check.get("t") in ("quest", "check"):
            check["neg"] = not check.get("neg", False)
            if check.get("t") == "quest":
                check["txt"] = "非（%s）" % (check.get("txt") or text)
            return {"text": "非（%s）" % text, "checks": [check], "exact": False if check["t"] == "check" else True}
        check["op"] = _OP_INVERT.get(check.get("op"), check.get("op"))
        return {"text": "非（%s）" % text, "checks": [check], "exact": True}
    return {"text": "非（%s）" % text, "checks": [], "exact": False}


def _condition(node, attrs, quest_names=None, quest_checks=False):
    """把条件表达式转成可读文本，并在可靠时附带可判定的检查项。"""
    name, index, args = _call_parts(node)
    args = _node_args(node, args)
    and_op = name if name in _LOGIC_AND else (index if index in _LOGIC_AND else None)
    or_op = name if name in _LOGIC_OR else (index if index in _LOGIC_OR else None)
    not_op = name in _LOGIC_NOT or index in _LOGIC_NOT
    op_name = name if name in _OP_NAMES else (index if index in _OP_NAMES else None)
    if and_op or or_op:
        parts = [_condition(arg, attrs, quest_names, quest_checks) for arg in args]
        joiner = " 且 " if and_op else " 或 "
        if or_op:
            return {"text": joiner.join(part.get("text") or "条件" for part in parts),
                    "checks": [], "exact": False}
        checks, exact = [], True
        for part in parts:
            checks.extend(part.get("checks") or [])
            exact = exact and part.get("exact")
        return {"text": joiner.join(part.get("text") or "条件" for part in parts),
                "checks": checks, "exact": exact}
    if not_op:
        return _negate_condition(_condition(args[0], attrs, quest_names, quest_checks)
                                 if args else {})
    if (name, index) == ("随机事件", "有标记"):
        return {"text": "随机事件标记待确认", "event_flag": True, "exact": False, "checks": []}
    if index == "检定探索属性等级" or name == "检定探索属性等级":
        values = _const_args(args) or _expr_ints(args)
        attr_id = _int(values[0]) if values else 0
        need_level = _int(values[1]) if len(values) > 1 else None
        info = (attrs or {}).get(str(attr_id)) or {}
        attr_name = info.get("name") or "未识别属性"
        if attr_id and need_level is not None:
            # ISIL: 检定探索属性等级 → CheckInteractAttributeLevel → AttrCheckService.Check，
            # 按等级差算成功率抽 0-99 随机数并按 siteKey 缓存，不是 level>=need 必过。
            return {"text": "%s检定（要求 Lv%s）" % (attr_name, need_level),
                    "checks": [{"t": "check", "a": attr_id, "v": need_level, "n": attr_name}],
                    "exact": False}
        return {"text": "%s检定" % attr_name, "checks": [], "exact": False}
    if name == "玩家" and index in ("达到修炼层数", "修炼层数"):
        values = _const_args(args) or _expr_ints(args)
        if values:
            lid = str(_int(values[-1]))
            ph = _LAYER_PHASES.get(lid)
            loc = _LAYER_NUMS.get(lid) or _int(values[-1])
            label = "「%s」（第 %s 层）" % (ph, loc) if ph else "第 %s 层" % loc
            return {"text": "修为达到%s" % label, "checks": [], "exact": False}
    if name == "玩家" and index in ("修炼阶段", "境界"):
        values = _const_args(args) or _expr_ints(args)
        if values:
            rname = _REALMS.get(str(_int(values[-1]))) or "未知境界"
            return {"text": "境界达到「%s」" % rname, "checks": [], "exact": False}
    if op_name:
        left = _operand_text(args[0], attrs, quest_names) if args else {"text": "?"}
        right = _operand_text(args[1], attrs, quest_names) if len(args) > 1 else {"text": "?"}
        op = _OP_NAMES[op_name]
        left_ok = left.get("attr") or left.get("money") or left.get("item")
        right_ok = right.get("attr") or right.get("money") or right.get("item")
        if not left_ok and right_ok:
            left, right = right, left
            op = _OP_MIRROR.get(op, op)
            text_op = op
        else:
            text_op = op
        checks, exact = [], False
        if right.get("value") is not None:
            if left.get("attr"):
                checks = [{"t": "attr", "a": left["attr"], "op": op, "v": right["value"]}]
                exact = True
            elif left.get("money"):
                checks = [{"t": "money", "op": op, "v": right["value"]}]
                exact = True
            elif left.get("item"):
                checks = [{"t": "item", "i": left["item"], "op": op, "v": right["value"],
                           "n": _ITEM_NAMES.get(left["item"]) or "未识别物品"}]
                exact = True
        return {"text": "%s %s %s" % (left.get("text"), text_op, right.get("text")),
                "checks": checks, "exact": exact}
    if name in ("随机事件", "玩家") and index in ("扣除灵石", "选项扣除灵石"):
        values = _const_args(args) or _expr_ints(args)
        amount = values[-1] if values else 0
        return {"text": "灵石 >= %s" % amount,
                "checks": [{"t": "money", "op": ">=", "v": amount}], "exact": True}
    operand = _operand_text(node, attrs, quest_names)
    if quest_checks and operand.get("q") and operand.get("qmode") in _QUEST_STATE_CALLS:
        check = {"t": "quest", "q": operand["q"], "mode": operand["qmode"],
                 "n": operand.get("qname") or "未识别任务", "txt": operand.get("text") or ""}
        return {"text": operand["text"], "checks": [check], "exact": True}
    if operand.get("text") != "条件":
        return {"text": operand["text"], "checks": [], "exact": False}
    if name == "属性检定":
        return {"text": "属性检定", "checks": [], "exact": False}
    if name == "任务进行中":
        return {"text": "奇遇进行中", "checks": [], "exact": False}
    if name == "有标记":
        return {"text": "需要剧情标记", "checks": [], "exact": False}
    if name:
        return {"text": name, "checks": [], "exact": False}
    value = _const_value(node)
    if isinstance(value, bool):
        return {"text": "是" if value else "否", "checks": [], "exact": False}
    return {"text": "条件", "checks": [], "exact": False}


def _option_effects(expr, attrs):
    """提取选项带来的探索经验、灵石消耗、善恶/声望变化。"""
    out = []

    def walk(node):
        if isinstance(node, dict):
            name, index, args = _call_parts(node)
            if name == "随机事件" and index:
                values = _const_args(args) or _expr_ints(args)
                if index == "选项探索经验" and len(values) >= 4:
                    info = attrs.get(str(values[2])) or {}
                    out.append("+%s %s经验" % (values[3], info.get("name") or "探索属性"))
                elif index == "选项扣除灵石" and values:
                    out.append("消耗 %s 灵石" % values[-1])
                elif index == "选项改变善恶值" and values:
                    out.append("善恶 %+d" % values[-1])
                elif index == "选项改变城镇声望" and values:
                    out.append("声望 %+d" % values[-1])
            elif name == "玩家" and index:
                values = _const_args(args) or _expr_ints(args)
                if index == "扣除灵石" and values:
                    out.append("消耗 %s 灵石" % values[-1])
                elif index == "改变善恶值" and values:
                    out.append("善恶 %+d" % values[-1])
                elif index == "增加玩家探索属性" and len(values) >= 2:
                    info = attrs.get(str(values[0])) or {}
                    out.append("+%s %s经验" % (values[-1], info.get("name") or "探索属性"))
            for child in node.values():
                walk(child)
        elif isinstance(node, list):
            for child in node:
                walk(child)

    walk(expr)
    return out


def _flow_successors(flow):
    """按 EmitRow 的原始槽位分派，合流去重只能放在结果映射之后。"""
    ids = flow.get("nextIds") or []
    if not ids:
        return []
    name, index, _ = _call_parts(flow.get("action"))
    battle = ((name == "流程" and index in ("进入战斗", "进入战斗不可逃跑", "进入随机NPC追杀战斗"))
              or (name, index) == ("随机事件", "雾墙战斗"))
    if battle:
        outcomes = ["胜利", "失败"]
        if index != "进入战斗不可逃跑":
            outcomes.append("放弃")
        groups = {}
        for pos, outcome in enumerate(outcomes):
            nxt = ids[min(pos, len(ids)-1)]
            if isinstance(nxt, int) and nxt:
                groups.setdefault(nxt, []).append(outcome)
        return [(nxt, [] if len(labels) == len(outcomes) else
                 [{"text": "战斗" + "或".join(labels), "battle": labels, "checks": [], "exact": False}])
                for nxt, labels in groups.items()]
    # 非战斗枚举按词表逐槽匹配，不适用战斗的末槽回退。
    labels = {("流程", "打开丢弃面板"): ("丢弃物品", "取消丢弃"),
              ("随机事件", "结算祭坛选择"): ("祭坛平安", "祭坛遇袭", "祭坛拒绝")}.get((name, index))
    if labels and len(ids) == len(labels):
        return [(nxt, [{"text": label, "outcome": True, "checks": [], "exact": False}])
                for nxt, label in zip(ids, labels) if isinstance(nxt, int) and nxt]
    targets = list(dict.fromkeys(i for i in ids if isinstance(i, int) and i))
    pending = [{"text": "流程分支待确认", "checks": [], "exact": False, "pending": True}]
    return [(nxt, pending if len(targets) > 1 else []) for nxt in targets]


_SETTLE = {"完整奖励结局", "随机事件结局", "付费完整奖励结局", "付费结局", "祭坛奖励结局"}


def _option_actions(expr, flows, attrs, quest_names=None, *, choices=(), submits=None, dialogue_site=None):
    """把选项/流程解析成“跳到哪个对话 / 触发哪个结局”的分支列表。"""
    out = []

    def resolve_flow(flow_id, conds, depth, seen, sink=None):
        sink = out if sink is None else sink
        if len(seen) >= 40 or flow_id in seen:
            return
        seen = seen | {flow_id}
        flow = flows.get(flow_id)
        if not isinstance(flow, dict):
            return
        start = len(sink)
        # 表达式嵌套与流程长度是两个维度。每个新流程从自己的表达式根开始。
        resolve(flow.get("action"), conds, 0, seen, sink)
        produced = sink[start:]
        tail = []
        for nxt, extra in _flow_successors(flow):
            resolve_flow(nxt, conds + extra, depth + 1, seen, tail)
        if produced and tail:
            for action in produced:
                if action.get("kind") == "jump":
                    action.setdefault("after", []).extend(tail)
                else:
                    sink.extend(tail)
                    break
        else:
            sink.extend(tail)

    def resolve(node, conds, depth, seen, sink=None):
        sink = out if sink is None else sink
        if depth > 14:
            return
        if isinstance(node, (list, tuple)) and len(node) == 2 and isinstance(node[0], str) and isinstance(node[1], dict):
            tag, payload = node
            if tag == "conditional":
                # 结算调用本身也能作为布尔判定。成功时已结算，不能只读随后的跳转。
                owner, verb, _ = _call_parts(payload.get("condition"))
                if owner == "随机事件" and verb in _SETTLE:
                    paid = []
                    resolve(payload["condition"], conds, depth + 1, seen, paid)
                    sink.extend(paid)
                    # 付费记账与后续正式结局可以是两次不同的结算。
                    success = paid[0]["conds"] if paid else conds
                    resolve(payload.get("trueExpression"), success, depth + 1, seen, sink)
                    resolve(payload.get("falseExpression"), conds, depth + 1, seen, sink)
                    return
                condition = _condition(payload.get("condition"), attrs, quest_names)
                # 只有选项表达式本身处在 EvaluateChoice 的对话作用域中。
                # 执行流程后的检定不能借用发起选项的记录。
                if dialogue_site and not seen:
                    for check in condition.get("checks", []):
                        if check.get("t") == "check":
                            check["site"] = dialogue_site
                if (owner, verb) == ("条件", "任务提交"):
                    refs = _const_args(_call_parts(payload.get("condition"))[2])
                    if refs:
                        condition["submitted_quest"] = refs[0]
                resolve(payload.get("trueExpression"), conds + [dict(condition)], depth + 1, seen, sink)
                resolve(payload.get("falseExpression"), conds + [_negate_condition(condition)], depth + 1, seen, sink)
                return
            resolve(payload, conds, depth + 1, seen, sink)
            return
        if isinstance(node, dict):
            name, index, args = _call_parts(node)
            if name == "跳转剧情":
                values = _const_args(args) or _expr_ints(args)
                if values:
                    sink.append({"kind": "jump", "id": values[0],
                                 "sub": values[1] if len(values) > 1 else 0, "conds": conds})
                return
            if name == "流程" and index in ("播放剧情", "播放立绘AVG组"):
                values = _const_args(args) or _expr_ints(args)
                if values:
                    sink.append({"kind": "jump", "id": values[0], "sub": 0, "conds": conds})
                return
            if name == "执行流程":
                values = _const_args(args) or _expr_ints(args)
                if values:
                    resolve_flow(values[0], conds, depth + 1, set(seen), sink)
                return
            if name == "流程选项":
                values = _const_args(args)
                if values and isinstance(values[0], int) and 0 < values[0] <= len(choices):
                    resolve_flow(choices[values[0]-1], conds, depth + 1, seen, sink)
                return
            if submits and (name, index) == ("玩家", "接取任务"):
                values = _const_args(args)
                if values and values[0] in submits:
                    submit_id, main_quest = submits[values[0]]
                    # 只取本次接取触发的提交结算。结算脚本里的任务状态自检不属于选项要求。
                    settlement = []
                    resolve_flow(submit_id, [], depth + 1, seen, settlement)
                    for a in settlement:
                        if a["kind"] == "ending":
                            extra = [c for c in a["conds"] if c.get("submitted_quest") != main_quest]
                            sink.append(dict(a, conds=conds + extra))
                return
            if name == "随机事件" and index in _SETTLE:
                values = _const_args(args) or _expr_ints(args)
                if values:
                    if index in ("付费结局", "付费完整奖励结局") and len(values) >= 3:
                        item, count = values[1:3]
                        money = item in _CURRENCY
                        label = "灵石" if money else _ITEM_NAMES.get(item) or "未识别物品"
                        check = {"t": "money" if money else "item", "op": ">=", "v": count}
                        if not money:
                            check.update(i=item, n=label)
                        conds = conds + [{"text": "消耗%s ×%s" % (label, count),
                                          "checks": [check], "cost": True, "exact": True}]
                    sink.append({"kind": "ending", "id": values[0], "conds": conds})
                return
            for child in args:
                resolve(child, conds, depth + 1, seen, sink)
            for key in ("func", "target", "trueExpression", "falseExpression"):
                if key in node:
                    resolve(node[key], conds, depth + 1, seen, sink)
            return
        if isinstance(node, list):
            for child in node:
                resolve(child, conds, depth + 1, seen, sink)

    resolve(expr, [], 0, set())
    return out


def _flow_actions(flow_id, flows, attrs, quest_names=None):
    """把某个流程当成选项动作来展开，复用 _option_actions 的流程跟随逻辑。"""
    expr = {"func": ["call", {"name": "执行流程",
                              "arguments": [["int", {"value": flow_id}]]}], "args": []}
    return _option_actions(expr, flows, attrs, quest_names)


def _flow_entries(quest_id, flows, attrs, quest_names=None):
    """随机事件入口对白常只有旁白，真正的选项在流程后续的对白里。

    找出“从播放 quest_id 开始”的流程链，按顺序返回对话 id 与直接结局 id。
    多个流程都能播这段剧情时，取对话链最长的一条，避免拿到回顾/摘要流程。
    """
    best = ([], [])
    matches = 0
    for flow_id in sorted(flows):
        if not isinstance(flows[flow_id], dict):
            continue
        actions = _flow_actions(flow_id, flows, attrs, quest_names)
        if not any(action.get("kind") == "jump" and _int(action.get("id")) == quest_id
                   for action in actions):
            continue
        matches += 1
        dialogues, endings, seen = [], [], set()

        def collect(action):
            if not isinstance(action, dict):
                return
            if action.get("kind") == "jump":
                dialogue_id = _int(action.get("id"))
                if dialogue_id and dialogue_id not in seen:
                    seen.add(dialogue_id)
                    dialogues.append(dialogue_id)
            elif action.get("kind") == "ending":
                ending_id = _int(action.get("id"))
                if ending_id and ending_id not in endings:
                    endings.append(ending_id)
            for tail in action.get("after") or []:
                collect(tail)

        for action in actions:
            collect(action)
        if len(dialogues) > len(best[0]):
            best = (dialogues, endings)
        if matches >= 6:
            break
    return best


def _compact_linear(nodes):
    """把“只有一条继续”的旁白节点合并进上一段，只保留真正的选项节点。"""
    def key_of(to):
        try:
            parts = str(to)[2:].split(":")
            return (_int(parts[0]), _int(parts[1]))
        except (IndexError, ValueError):
            return None

    changed = True
    while changed:
        changed = False
        inbound = {}
        for node in nodes.values():
            for option in node.get("options") or []:
                for item in [option] + (option.get("alts") or []):
                    to = item.get("to") or ""
                    if to.startswith("d:"):
                        target = key_of(to)
                        if target:
                            inbound[target] = inbound.get(target, 0) + 1
        for key, node in list(nodes.items()):
            options = node.get("options") or []
            if len(options) != 1:
                continue
            option = options[0]
            if option.get("t") or option.get("after") or option.get("alts") or option.get("conds"):
                continue
            to = option.get("to") or ""
            if not to.startswith("d:"):
                continue
            target = key_of(to)
            nxt = nodes.get(target)
            if not nxt or inbound.get(target) != 1:
                continue
            node["text"] = (node.get("text") or "") + "\n" + (nxt.get("text") or "")
            node["options"] = nxt.get("options") or []
            nodes.pop(target, None)
            changed = True
            break
    return nodes


def _submission_index(quests, flows, attrs, quest_names):
    by_ending = {}
    for qid, quest in quests.items():
        fid = quest.get("questSubmitFlowId")
        if fid:
            for action in _flow_actions(fid, flows, attrs, quest_names):
                if action["kind"] == "ending":
                    by_ending.setdefault(action["id"], {})[qid] = fid
    return by_ending


def _build_tree(quest_id, dialogues, flows, attrs, quest_names=None, max_nodes=160, cond_exprs=None, quests=None, ending_ids=None, submit_index=None):
    """从奇遇入口对话展开选项树；结局作为叶节点。"""
    keys = sorted(key for key in dialogues if key[0] == quest_id)
    if not keys:
        return None
    by_id = {}
    for key in dialogues:
        by_id.setdefault(key[0], []).append(key)

    def entry_key(dialogue_id, sub):
        candidates = sorted(by_id.get(dialogue_id) or [])
        if not candidates:
            return (dialogue_id, sub or 0)
        target = (dialogue_id, sub or 0)
        if target in dialogues and dialogues[target].get("options"):
            return target
        for key in candidates:
            if dialogues[key].get("options"):
                return key
        return candidates[0]

    def node_text(dialogue_id, key):
        texts = []
        for item in sorted(by_id.get(dialogue_id) or []):
            if item[1] > key[1]:
                continue
            text = _plain(dialogues[item].get("text"))
            if text:
                texts.append(text)
        return _clip("\n".join(texts), 200)

    # 只沿本奇遇能结算的提交链反查，排除普通支线与其它奇遇。
    quests = quests or {}
    submits = {}
    if ending_ids:
        if submit_index is None:
            submit_index = _submission_index(quests, flows, attrs, quest_names)
        for eid in ending_ids:
            submits.update({qid: (fid, quest_id) for qid, fid in submit_index.get(eid, {}).items()})
    choices_by_dialogue = {}
    terminal_flows = {}
    for objective in quests.get(quest_id, {}).get("objectives", []):
        flow = flows.get(objective.get("activeFlowId")) or {}
        owner, verb, args = _call_parts(flow.get("action"))
        values = _const_args(args)
        if (owner, verb) == ("流程", "播放剧情") and values:
            choices_by_dialogue[values[0]] = flow.get("nextIds") or []
        if (owner, verb) == ("任务目标", "指定场景播放剧情") and len(values) >= 2:
            # 单一必达对白完成后才进入目标的后继流程，不能把最终结局直接挂到起始对白。
            required = _expr_ints(args[2:]) if len(args) == 3 else []
            if len(required) == 1 and len(flow.get("nextIds") or []) == 1:
                terminal_flows[required[0]] = flow["nextIds"][0]

    root = entry_key(quest_id, 0)
    nodes, endings, queue = {}, set(), [root]
    # 随机事件（如“新挂的招工牌”）：入口对白只有旁白，选项在流程后续对白里，
    # 先把整条流程链上的对白加入待处理队列，再在无选项的节点上补“继续”。
    flow_chain, flow_endings = _flow_entries(quest_id, flows, attrs, quest_names)
    if choices_by_dialogue.get(quest_id):
        # 流程选项的多个出口互斥，不能把它们按表序串成一条路线。
        flow_chain, flow_endings = [], []
    flow_keys = {}
    flow_links = {}
    continuations = {}

    def bind_flow(action, inherited):
        """相同旁白可以由不同流程调用。把续接关系留在调用处，避免按对白合并。"""
        conds = action.get("conds", [])
        # 仅移除调用者传入的前缀；不同标记可能有相同的展示文字。
        if conds[:len(inherited)] == inherited:
            conds = conds[len(inherited):]
        if action["kind"] == "ending":
            endings.add(action["id"])
            return {"to": "e:%s" % action["id"], "conds": conds}
        target = entry_key(action["id"], action.get("sub") or 0)
        tail = action.get("after") or []
        if not tail or dialogues.get(target, {}).get("options"):
            if target in dialogues and target not in nodes:
                queue.append(target)
            return {"to": "d:%s:%s" % target, "conds": conds}
        branches = []
        for child in tail:
            branch = bind_flow(child, action.get("conds", []))
            if branch not in branches:
                branches.append(branch)
        sig = (target, json.dumps(branches, sort_keys=True))
        if sig not in continuations:
            # 负的子序号只作树内引用，不改变配置或存档。
            key = (target[0], -len(continuations)-1)
            continuations[sig] = key
            option = {"t": "", "eff": [], **branches[0]}
            if len(branches) > 1:
                option["alts"] = branches[1:]
            nodes[key] = {"text": node_text(target[0], target), "options": [option]}
        return {"to": "d:%s:%s" % continuations[sig], "conds": conds}

    for dialogue_id in ([quest_id] + [cid for cid in flow_chain if cid != quest_id]):
        key = entry_key(dialogue_id, 0)
        flow_keys[dialogue_id] = key
        if key != root and key not in nodes:
            queue.append(key)
    while queue and len(nodes) < max_nodes:
        key = queue.pop(0)
        if key in nodes:
            continue
        row = dialogues.get(key)
        if not isinstance(row, dict):
            continue
        node = {"text": node_text(key[0], key), "options": []}

        def add(option_text, effects, actions, gate_cond=None, hide_on_fail=False):
            entries, seen_sigs = [], set()
            for action in actions:
                if action["kind"] == "ending" and ending_ids is not None and action["id"] not in ending_ids:
                    continue
                conds = ([gate_cond] if gate_cond else []) + list(action.get("conds") or [])
                entry = {"t": option_text, "eff": effects, "conds": conds}
                if gate_cond and hide_on_fail:
                    entry["hide_on_fail"] = True
                tail_ids, tail_endings = [], []

                def collect_tail(items, source_id=None):
                    """收集 after 中的后续对白与结局，并记下“源对白 → 后续对白”的连边（含条件分支）。"""
                    for item in items:
                        if not isinstance(item, dict):
                            continue
                        if item.get("kind") == "jump":
                            jid = _int(item.get("id"))
                            tail_ids.append(jid)
                            if source_id and jid and source_id != quest_id:
                                flow_links.setdefault((source_id, jid), [])
                                flow_links[(source_id, jid)].extend(item.get("conds") or [])
                            collect_tail(item.get("after") or [], jid)
                        elif item.get("kind") == "ending":
                            tail_endings.append(_int(item.get("id")))
                            collect_tail(item.get("after") or [], source_id)

                if (action["kind"] == "jump" and action.get("after")
                        and not dialogues.get(entry_key(action["id"], action.get("sub")), {}).get("options")):
                    entry["to"] = bind_flow(action, [])["to"]
                elif action["kind"] == "jump":
                    target = entry_key(action["id"], action.get("sub") or 0)
                    entry["to"] = "d:%s:%s" % target
                    collect_tail(action.get("after") or [], _int(action["id"]))
                    for dialogue_id in dict.fromkeys(tail_ids):
                        if not dialogue_id:
                            continue
                        tail_key = entry_key(dialogue_id, 0)
                        if tail_key in dialogues and tail_key not in nodes:
                            queue.append(tail_key)
                    if tail_endings:
                        unique_endings = list(dict.fromkeys(tail_endings))
                        entry["after"] = ["e:%s" % eid for eid in unique_endings]
                        endings.update(unique_endings)
                    if target in dialogues and target not in nodes:
                        queue.append(target)
                elif action["kind"] == "ending":
                    entry["to"] = "e:%s" % action["id"]
                    endings.add(action["id"])
                else:
                    entry["to"] = ""
                signature = (entry.get("t"), entry.get("to"), tuple(entry.get("after") or []),
                             json.dumps(entry.get("conds") or [], ensure_ascii=False, sort_keys=True))
                if signature in seen_sigs:
                    continue
                seen_sigs.add(signature)
                entries.append(entry)
            # 同一选项解析出多条分支（条件成立/不成立、随机流程）时合并显示文案，
            # 其余分支的跳转目标与条件全部保留在 alts，不能因合并而丢分支或丢结局。
            if not option_text:
                node["options"].extend(entries)
                return
            groups, order = {}, []
            for entry in entries:
                key = entry.get("t")
                if key not in groups:
                    groups[key] = []
                    order.append(key)
                groups[key].append(entry)
            for key in order:
                grp = groups[key]
                main_idx = next((i for i, e in enumerate(grp) if not e.get("conds")), 0)
                main = dict(grp[main_idx])
                main_sig = json.dumps([main.get("to") or "", main.get("after") or [],
                                       main.get("conds") or []], ensure_ascii=False, sort_keys=True)
                cond_sigs = {json.dumps(e.get("conds") or [], ensure_ascii=False, sort_keys=True)
                             for e in grp}
                target_pairs = {(main.get("to") or "", tuple(main.get("after") or []))}
                alts, seen_alt = [], set()
                for i, other in enumerate(grp):
                    if i == main_idx:
                        continue
                    pair = (other.get("to") or "", tuple(other.get("after") or []))
                    target_pairs.add(pair)
                    rec = {"conds": other.get("conds") or [], "to": other.get("to") or "",
                           "after": other.get("after") or []}
                    rec_sig = json.dumps([rec["to"], rec["after"], rec["conds"]],
                                         ensure_ascii=False, sort_keys=True)
                    if rec_sig == main_sig or rec_sig in seen_alt:
                        continue
                    seen_alt.add(rec_sig)
                    alts.append(rec)
                if alts:
                    main["alts"] = alts
                    if not main.get("conds") and len(alts) == 1:
                        notes = []
                        for cond in alts[0].get("conds") or []:
                            for check in cond.get("checks") or []:
                                if check.get("t") == "attr":
                                    info = attrs.get(str(check.get("a"))) or {}
                                    aname = info.get("name") or "未识别属性"
                                    label = "%s %s %s" % (aname, check.get("op"), check.get("v"))
                                    if label not in notes:
                                        notes.append(label)
                        if notes:
                            main["note"] = "满足 %s 时另有结果" % " 且 ".join(notes)
                if len(target_pairs) > 1 and len(cond_sigs) == 1:
                    main["multi"] = True
                node["options"].append(main)

        for number, option in enumerate(row.get("options") or [], start=1):
            if not isinstance(option, dict):
                continue
            label = _clip(_plain(option.get("optionText")), 80)
            # 配置里的「【医术4级 ✓】」是写死的旧标注，容易和实时条件冲突；
            # 去掉方括号后缀，统一由前端按真实门槛显示 ✓/✗。
            label = re.sub(r"\s*【[^】]*】\s*$", "", label).strip() or label
            # tbdialogue.optionCondition 才是游戏 InitOptionList / CanChoose 检查的选项条件
            # （optionExpr 里的 conditional 只是点击后的分支路由）。
            gate_cond, hide_on_fail = None, False
            oc_id = _int(option.get("optionCondition"))
            oc_expr = (cond_exprs or {}).get(oc_id) if oc_id else None
            if oc_expr is not None and not _self_check(oc_expr, quest_id):
                gc = _condition(oc_expr, attrs, quest_names, quest_checks=True)
                gate_text = _gate_text(oc_expr, attrs, quest_names, _REALMS,
                                       _LAYER_PHASES, _LAYER_NUMS, quest_id)
                if gate_text:
                    gc["text"] = gate_text
                if gc.get("text") and gc["text"] != "条件":
                    gc["from_gate"] = True
                    gate_cond = gc
                    # InitOptionList ISIL：条件不满足且 optionCondFailType==2 时显示但置灰，
                    # 其它值（1）不加入列表（隐藏）。
                    hide_on_fail = _int(option.get("optionCondFailType"), 1) != 2
            effects = _option_effects(option.get("optionExpr"), attrs)
            actions = _option_actions(option.get("optionExpr"), flows, attrs, quest_names,
                                      choices=choices_by_dialogue.get(key[0], ()), submits=submits,
                                      dialogue_site=f"D:{key[0]}.{key[1]}.{number}")
            if actions:
                add(label, effects, actions, gate_cond, hide_on_fail)
            else:
                entry = {"t": label, "eff": effects,
                         "conds": [gate_cond] if gate_cond else [], "to": ""}
                if gate_cond and hide_on_fail:
                    entry["hide_on_fail"] = True
                node["options"].append(entry)
        add("", [], _option_actions(row.get("actionOnEnd"), flows, attrs, quest_names))
        if not node["options"] and len(by_id.get(key[0], [])) > 1:
            # nextPlotId 常在纯旁白的最后一行，入口则指向第一行。
            last = dialogues[max(by_id[key[0]])]
            if not row.get("nextPlotId") and last.get("nextPlotId"):
                row = last
        if ending_ids and not node["options"] and key[0] in terminal_flows:
            actions = _flow_actions(terminal_flows[key[0]], flows, attrs, quest_names)
            add("", [], [a for a in actions if a["kind"] == "ending" and a["id"] in ending_ids])
        next_plot = _int(row.get("nextPlotId"))
        if next_plot:
            target = entry_key(next_plot, 0)
            node["options"].append({"t": "", "eff": [], "conds": [],
                                    "to": "d:%s:%s" % target})
            if target in dialogues and target not in nodes:
                queue.append(target)
        # 只由「奇遇进行中 / 已接取 / 已提交」这类内部状态组成的条件，玩家在选项上看不到，
        # 也不影响能不能选；全部过滤掉，避免把自检当成门槛展示。
        for option in node["options"]:
            option["conds"] = _dedupe_conds(
                [cond for cond in (option.get("conds") or [])
                 if cond.get("from_gate") or not _internal_only_cond(cond)])
            for alt in option.get("alts") or []:
                alt["conds"] = _dedupe_conds(alt.get("conds") or [])
        # 同文案的“条件成功 / 条件不足”两段剧情，在游戏里始终只显示一个选项：
        # 条件只决定走哪段结果，不是“能不能选”。这里合成一条，条件改成结果提示。
        by_label = {}
        for entry in node["options"]:
            label = entry.get("t")
            if label:
                by_label.setdefault(label, []).append(entry)
        for label, group in by_label.items():
            if len(group) != 2:
                continue
            conditioned = [item for item in group if item.get("conds")]
            plain = [item for item in group if not item.get("conds")]
            if len(conditioned) != 1 or len(plain) != 1:
                # 两条互斥条件（如「灵机≥2」与「灵机<2」）在游戏里同样只显示一个选项，
                # 条件只决定走哪段结果：合成一条，两条分支都挂在 alts 上。
                if (not plain and len(conditioned) == 2
                        and _complementary_attr_conds(conditioned[0].get("conds"),
                                                      conditioned[1].get("conds"))):
                    first, second = conditioned
                    if (first.get("to") == second.get("to")
                            and (first.get("after") or []) == (second.get("after") or [])):
                        # 两条互斥条件通向同一结果：等价于无条件，直接合成一条。
                        main = {"t": label, "eff": first.get("eff") or [], "conds": [],
                                "to": first.get("to") or ""}
                        if first.get("after"):
                            main["after"] = first.get("after")
                    else:
                        notes = []
                        for cond in first.get("conds") or []:
                            for check in cond.get("checks") or []:
                                if check.get("t") != "attr":
                                    continue
                                info = attrs.get(str(check.get("a"))) or {}
                                name = info.get("name") or "未识别属性"
                                text = "%s %s %s" % (name, check.get("op"), check.get("v"))
                                if text not in notes:
                                    notes.append(text)
                        main = {"t": label, "eff": first.get("eff") or [], "conds": [], "to": "",
                                "alts": [{"conds": item.get("conds") or [], "to": item.get("to") or "",
                                          "after": item.get("after") or []} for item in (first, second)]}
                        if notes:
                            main["note"] = "满足 %s 时另有结果" % " 且 ".join(notes)
                    node["options"] = [item for item in node["options"]
                                       if all(item is not g for g in group)] + [main]
                continue
            main, alt = plain[0], conditioned[0]
            notes = []
            for cond in alt.get("conds") or []:
                for check in cond.get("checks") or []:
                    if check.get("t") != "attr":
                        continue
                    info = attrs.get(str(check.get("a"))) or {}
                    name = info.get("name") or "未识别属性"
                    notes.append("%s %s %s" % (name, check.get("op"), check.get("v")))
            if notes:
                main["note"] = "满足 %s 时另有结果" % " 且 ".join(notes)
            else:
                texts = [cond.get("text") for cond in alt.get("conds") or [] if cond.get("text")]
                if texts:
                    main["note"] = "条件满足时另有结果"
            # 条件分支的目标不能丢：主选项走兜底结果，条件满足时的另一段挂在 alts 上。
            if alt.get("to") or alt.get("after"):
                main.setdefault("alts", []).append({
                    "conds": alt.get("conds") or [],
                    "to": alt.get("to") or "",
                    "after": alt.get("after") or []})
            node["options"] = [item for item in node["options"] if item is not alt]
        nodes[key] = node
    # 流程链补边：没有真实选项的旁白节点自动接到下一段对白；链尾接流程结局。
    ordered_ids = list(flow_keys)
    for index, dialogue_id in enumerate(ordered_ids):
        node = nodes.get(flow_keys[dialogue_id])
        if not node or node.get("options"):
            continue
        if index + 1 < len(ordered_ids):
            next_key = flow_keys[ordered_ids[index + 1]]
            node["options"].append({"t": "", "eff": [], "conds": [],
                                    "to": "d:%s:%s" % next_key})
        elif flow_endings:
            node["options"].append({"t": "", "eff": [], "conds": [], "to": "",
                                    "after": ["e:%s" % eid for eid in flow_endings]})
            endings.update(flow_endings)
    # 选项跳转后的流程链：目标节点没有真实选项时补“继续”，走到链尾再结算结局。
    # 同一源对白可能因条件分流到不同后续（如检定成功/失败各接一段），全部保留为分支。
    links_by_source = {}
    for (source_id, next_id), conds in flow_links.items():
        next_key = entry_key(next_id, 0)
        if next_key not in nodes:
            continue
        # 同一连边可能被多条流程重复记录，条件合并后必须去重，否则「继续」分支会重复展示同一条件。
        links_by_source.setdefault(source_id, []).append(
            ("d:%s:%s" % next_key, _dedupe_conds(conds or [])))
    for source_id, items in links_by_source.items():
        node = nodes.get(entry_key(source_id, 0))
        if not node or node.get("options"):
            continue
        seen_items = set()
        unique_items = []
        for to, conds in items:
            sig = (to, json.dumps(conds, ensure_ascii=False, sort_keys=True))
            if sig in seen_items:
                continue
            seen_items.add(sig)
            unique_items.append((to, conds))
        items = unique_items
        main_idx = next((i for i, (_, conds) in enumerate(items) if not conds), 0)
        main_to, _ = items[main_idx]
        option = {"t": "", "eff": [], "conds": [], "to": main_to}
        rest = [{"conds": conds, "to": to, "after": []}
                for i, (to, conds) in enumerate(items) if i != main_idx]
        if rest:
            option["alts"] = rest
        node["options"].append(option)
    _compact_linear(nodes)
    if not nodes:
        return None
    prefix_keys = [key for key in keys if key != root and (dialogues[key].get("text") or "")]
    intro = _clip(_plain(dialogues[prefix_keys[0]].get("text")), 120) if prefix_keys else ""
    if ending_ids is not None:
        endings.intersection_update(ending_ids)
    return {
        "root": "d:%s:%s" % root,
        "intro": intro,
        "nodes": {"d:%s:%s" % key: value for key, value in nodes.items()},
        "endings": sorted(endings),
    }


def _ending_requirements(tree, routes=None):
    routes = _ending_routes(tree) if routes is None else routes
    result = {}
    for eid, group in routes.items():
        choices = []
        for path in group:
            conds = _dedupe_conds([c for step in path for c in step["conds"]])
            if not conds:
                break
            if conds not in choices:
                choices.append(conds)
        else:
            if choices:
                result[eid] = sorted(choices, key=len)[:4]
    return result


def _longest_common(a, b):
    """两个名称共有的最长连续片段，用来把「温养地火小脉」对到「记下地火小脉」。"""
    best = 0
    for i in range(len(a)):
        for j in range(i + 3, len(a) + 1):
            if a[i:j] in b:
                best = max(best, j - i)
    return best


def _waited_followups(family, quests):
    """找出同系列里需要等待游戏日再回来领取的隐藏委托。"""
    out = []
    for quest_id, quest in quests.items():
        if quest_id // 10000 != family or not quest.get("hidden") \
                or _int(quest.get("type")) != 3:
            continue
        text = _plain(quest.get("description")) + "\n" + "\n".join(
            _plain(obj.get("description")) for obj in (quest.get("objectives") or [])
            if isinstance(obj, dict))
        match = re.search(r"等待\s*(\d+)\s*个?游戏日", text)
        if match:
            out.append((quest_id, quest, _int(match.group(1))))
    return out


def _attach_followups(event, quests, outcomes, ending_rewards):
    """把隐藏后续结局挂到母奇遇上，但不并入主结局数量。

    规则只看数据：同系列（id 前三段相同）里被跳过的隐藏结算任务，
    其结局只要带奖励或结算详情，就视为母奇遇的后续产出；
    若同系列还有「等待 N 个游戏日」的隐藏委托，就把它作为触发说明。
    """
    if not outcomes:
        return
    waited = _waited_followups(event["id"] // 10000, quests)
    stage_quest, stage_quest_row, days = waited[0] if waited else (0, {}, 0)
    name = _plain((stage_quest_row or {}).get("name")) or ""
    trigger_ending, score = None, 0
    if name:
        for ending in event.get("endings") or []:
            common = _longest_common(name, ending.get("title") or "")
            if common > score:
                trigger_ending, score = ending, common
    trigger_path = []
    if trigger_ending and score >= 3:
        trigger_path = [step for step in (trigger_ending.get("path") or [])
                        if step and step != "结束"]
    followups = []
    for outcome_quest, rows in outcomes:
        for row in rows:
            drop_id = _int(row.get("reward_drop_id"))
            detail = _lines(row.get("detail_lines"))
            if not drop_id and not detail:
                continue
            rewards, reward_mode = ending_rewards(drop_id) if drop_id else ([], "all")
            followups.append({
                "name": name or (_plain(row.get("title")) or "后续委托"),
                "stage_quest": stage_quest, "outcome_quest": outcome_quest,
                "ending": _int(row.get("id")),
                "title": _plain(row.get("title")) or "未记录结局",
                "summary": _plain(row.get("summary")),
                "detail": detail,
                "wait_days": days, "trigger_path": trigger_path,
                "trigger_title": (trigger_ending or {}).get("title") or "",
                "rewards": rewards or [], "reward_mode": reward_mode,
                "location": (event.get("location") or {}).get("path") or [],
            })
    if followups:
        event["followups"] = followups


def _event_accept_sources(attrs, cond_aliases, dialogues, flows, layer_numbers, layer_phases, quest_names, quests, realms, spaces, tables, ui_by_action):
    dialogue_carriers = {}
    for owner_id, owner in quests.items():
        for objective in owner.get("objectives") or []:
            if not isinstance(objective, dict):
                continue
            flow = flows.get(_int(objective.get("activeFlowId"))) or {}
            call, index, args = _call_parts(flow.get("action") or {})
            if index != "指定场景播放剧情" and call != "指定场景播放剧情":
                continue
            values = _const_args(args)
            if len(values) >= 2 and isinstance(values[1], int):
                dialogue_carriers.setdefault(_int(values[1]), []).append(owner_id)

    accept_sources = {}

    def add_accept_source(quest_id, item):
        slot = accept_sources.setdefault(_int(quest_id), [])
        if item not in slot:
            slot.append(item)

    for (dialogue_id, sub_id), row in dialogues.items():
        if not isinstance(row, dict):
            continue
        options = [option for option in (row.get("options") or []) if isinstance(option, dict)]
        accepted = [(_text(option.get("optionText")), _accept_ids(option.get("optionExpr")))
                    for option in options]
        accepted = [(text, ids) for text, ids in accepted if ids]
        if not accepted:
            continue
        for text, ids in accepted:
            others = [{"option": other_text, "quests": sorted(other_ids)}
                      for other_text, other_ids in accepted
                      if other_text and other_text != text]
            for quest_id in ids:
                carriers = dialogue_carriers.get(dialogue_id) or []
                carrier = next((qid for qid in carriers if quest_names.get(qid)), 0)
                carrier_name = quest_names.get(carrier) or ""
                if carrier_name and text:
                    obtain = "在「%s」剧情中选「%s」" % (carrier_name, text)
                elif text:
                    obtain = "在剧情对话中选「%s」" % text
                else:
                    obtain = "在剧情对话中接取"
                add_accept_source(quest_id, {
                    "kind": "dialogue", "dialogue": dialogue_id, "sub": sub_id,
                    "option": text, "carrier": carrier, "carrier_name": carrier_name,
                    "text": obtain, "alternatives": others,
                })

    for row in _rows(tables.get("tbinteractaction")):
        if not isinstance(row, dict):
            continue
        ids = _accept_ids(row.get("interactExpr"))
        if not ids:
            continue
        action_id = _int(row.get("id"))
        action_text = _text(row.get("textInteract")) or "场景交互"
        ui_rows = ui_by_action.get(action_id, [])
        for quest_id in ids:
            if not ui_rows:
                add_accept_source(quest_id, {
                    "kind": "interact", "action": action_id, "scene": 0, "scene_name": "",
                    "action_text": action_text, "unlock": "",
                    "text": "在场景中触发「%s」" % action_text,
                })
                continue
            for ui in ui_rows:
                scene_id = _int(ui.get("spaceId"))
                scene = spaces.get(str(scene_id)) or {}
                scene_name = scene.get("name") or ""
                unlock = ""
                if ui.get("unlockConditionExpr"):
                    unlock_expr = acquire.resolve_aliases(
                        ui.get("unlockConditionExpr"), cond_aliases)
                    unlock = _gate_text(unlock_expr, attrs, quest_names,
                                        realms, layer_phases, layer_numbers, quest_id)
                text = ("在%s触发「%s」" % (scene_name, action_text)) if scene_name \
                    else ("触发「%s」" % action_text)
                if unlock:
                    text += "（%s后出现）" % unlock
                add_accept_source(quest_id, {
                    "kind": "interact", "action": action_id, "scene": scene_id,
                    "scene_name": scene_name, "action_text": action_text,
                    "unlock": unlock, "text": text,
                })

    flow_carriers = {}
    for owner_id, owner in quests.items():
        for objective in owner.get("objectives") or []:
            if isinstance(objective, dict):
                flow_carriers.setdefault(_int(objective.get("activeFlowId")), owner_id)
    for flow_id, row in flows.items():
        if not isinstance(row, dict):
            continue
        ids = _accept_ids(row.get("action"))
        if not ids:
            continue
        owner = flow_carriers.get(flow_id) or 0
        owner_name = quest_names.get(owner) or ""
        text = ("在「%s」流程中接取" % owner_name) if owner_name else "随任务流程接取"
        for quest_id in ids:
            add_accept_source(quest_id, {"kind": "flow", "flow": flow_id,
                                         "carrier": owner, "carrier_name": owner_name,
                                         "text": text})
    return accept_sources


def _event_open_checks(accept_sources, attrs, candidates, cond_aliases, cond_rows, layer_numbers, layer_phases, names, npc_homes, npc_names, quest_names, quests, realms, spaces, tables, ui_unlock):
    def prereq_items(nodes, self_id=0, self_name=""):
        """把开启条件里正向引用的任务/剧情标记整理成前置说明；OR 分支项标 or_branch。"""
        quest_modes, flags = {}, []
        quest_trees, quest_required = {}, {}
        head = self_name.split("·", 1)[0].strip() if "·" in self_name else ""
        for node in nodes:
            for quest_id, state, negated, under_or, cnode in _prereq_quest_refs(node):
                # 被「非」包裹的是排除条件（例如未接取某兄弟分支），不是要玩家去完成的前置。
                if negated:
                    continue
                if self_id and quest_id == _int(self_id):
                    continue
                row = quests.get(quest_id) or {}
                # 同系列 hidden 阶段任务（温养/已领之类的内部记账）不是玩家前置；
                # 但「母奇遇·分支」里的母奇遇（如 第一件法宝 → 第一件法宝·白火认主）要保留。
                if row.get("hidden") and self_id and quest_id // 10000 == _int(self_id) // 10000:
                    if not head or (quest_names.get(quest_id) or "") != head:
                        continue
                quest_modes.setdefault(quest_id, set()).add(state)
                if not under_or:
                    quest_required[quest_id] = True
                tree = acquire.collect(cnode, {"quest_names": quest_names, "attrs": attrs}, self_id)
                slot = quest_trees.setdefault(quest_id, [])
                if tree and tree not in slot:
                    slot.append(tree)
            for flag in _flag_refs(node):
                if flag not in flags:
                    flags.append(flag)
        out = []
        for quest_id in sorted(quest_modes):
            row = quests.get(quest_id) or {}
            sources = accept_sources.get(quest_id) or []
            alternatives = []
            for source in sources:
                for alt in source.get("alternatives") or []:
                    if alt not in alternatives:
                        alternatives.append(alt)
            obtain = [source.get("text") for source in sources if source.get("text")]
            hidden = bool(row.get("hidden"))
            quest_type = _int(row.get("type"))
            if not obtain:
                obtain = ["获取方式待确认（当前配置没有识别到接取入口）"] \
                    if hidden or quest_type == 3 or quest_id not in quests \
                    else ["随主线 / 任务流程推进"]
            trees = quest_trees.get(quest_id) or []
            check_tree = trees[0] if len(trees) == 1 else (
                {"mode": "any", "parts": trees} if trees else None)
            out.append({
                "type": "quest", "quest": quest_id,
                "name": quest_names.get(quest_id) or "未识别任务",
                "hidden": hidden,
                "quest_type": quest_type,
                "missing": quest_id not in quests,
                "modes": sorted(quest_modes[quest_id]),
                "or_branch": not quest_required.get(quest_id, False),
                "check_tree": check_tree,
                "obtain": obtain,
                "alternatives": alternatives,
            })
        for flag in flags:
            out.append({"type": "flag", "name": flag,
                        "note": "剧情标记（非任务），需在对应场景完成前置剧情"})
        return out


    # 场景交互点的开启条件（例：先完成某主线才出现），奇遇也从这里取，和支线同源。
    interact_open = {}
    interact_checks = {}
    interact_nodes = {}
    for row in _rows(tables.get("tbinteractaction")):
        if not isinstance(row, dict):
            continue
        matched = {value for value in _expr_ints(row.get("interactExpr")) if value in candidates}
        if not matched:
            continue
        node = row.get("openConditionExpr") or {}
        action_id = _int(row.get("id"))
        for quest_id in matched:
            unlock_parts = []
            unlock_trees = []
            for unlock in ui_unlock.get(action_id, []):
                unlock = acquire.resolve_aliases(unlock, cond_aliases)
                interact_nodes.setdefault(quest_id, []).append(unlock)
                text = _gate_text(unlock, attrs, quest_names, realms, layer_phases,
                                  layer_numbers, quest_id)
                if text:
                    unlock_parts.append(text)
                tree = acquire.collect(unlock, {"quest_names": quest_names, "realms": realms,
                                                "layer_phases": layer_phases, "attrs": attrs,
                                                "layer_local": layer_numbers})
                if tree:
                    unlock_trees.append(tree)
            node = acquire.resolve_aliases(node, cond_aliases)
            interact_nodes.setdefault(quest_id, []).append(node)
            action_text = _gate_text(node, attrs, quest_names, realms, layer_phases,
                                     layer_numbers, quest_id, ignore_family=True)
            text = acquire.combine(" 且 ".join(unlock_parts), action_text)
            if text:
                interact_open[quest_id] = acquire.combine(interact_open.get(quest_id), text)
            action_tree = acquire.collect(node, {"quest_names": quest_names, "attrs": attrs,
                                                 "realms": realms, "layer_phases": layer_phases,
                                                 "layer_local": layer_numbers,
                                                 "ignore_family": True}, quest_id)
            trees = unlock_trees + ([action_tree] if action_tree else [])
            if trees:
                interact_checks[quest_id] = ({"mode": "all", "parts": trees}
                                             if len(trees) > 1 else trees[0])

    def event_open(quest_id, quest, location=None):
        """奇遇开启条件与支线共用同一套字段优先级：接取条件 > 触发表达式 > 对话选项 > 交互点。"""
        sect = (location or {}).get("sect")
        sect_text = ""
        sect_tree = None
        if sect:
            sect_name = (location or {}).get("sect_name") or "未识别宗门"
            sect_text = "加入「%s」" % sect_name
            sect_tree = {"kind": "sect", "need": _int(sect)}
        cond_row = cond_rows.get(str(_int(quest.get("acqCondition")))) or {}
        base_text, base_tree, cond_expr = "", None, None
        if cond_row:
            cond_expr = acquire.resolve_aliases(cond_row.get("condition"), cond_aliases)
            base_text = _gate_text(cond_expr, attrs, quest_names,
                                   realms, layer_phases, layer_numbers, quest_id)
            base_tree = acquire.collect(cond_expr,
                                        {"quest_names": quest_names, "attrs": attrs,
                                         "realms": realms, "layer_phases": layer_phases,
                                         "layer_local": layer_numbers},
                                        quest_id)
        trigger = acquire.resolve_aliases(quest.get("triggerExpr") or {}, cond_aliases)
        _name, call, targs = _call_parts(trigger)
        prereq_nodes = ([cond_expr] if cond_expr is not None else []) \
            + (interact_nodes.get(quest_id) or []) + [trigger]
        prereqs = prereq_items(prereq_nodes, quest_id, names.get(quest_id) or "")

        def _ret(kind, text, source, checks):
            """接取条件与地点/交互门槛同时成立才算开启，不能只取其中一个。"""
            if base_text and text.startswith("无额外开启条件"):
                text = ""
            if kind != "interaction" and interact_open.get(quest_id):
                text = acquire.combine(text, interact_open[quest_id])
                checks = _merge_checks(checks, interact_checks.get(quest_id))
            if sect_tree:
                text = acquire.combine(text, sect_text)
                checks = _merge_checks(checks, sect_tree)
            return {"kind": kind, "text": acquire.combine(base_text, text), "source": source,
                    "checks": _merge_checks(base_tree, checks), "prereqs": prereqs,
                    "trigger_note": _trigger_note({"kind": kind})}

        def _merge_checks(*trees):
            items = [tree for tree in trees if tree]
            if not items:
                return None
            return {"mode": "all", "parts": items} if len(items) > 1 else items[0]
        nums = [value for value in _const_args(targs) if isinstance(value, (int, float))]
        if _name == "任务触发" and call == "进入场景" and nums:
            info = spaces.get(str(_int(nums[0]))) or {}
            place = " / ".join([part for part in (info.get("path") or []) if part]) \
                or info.get("name") or "未识别地点"
            return _ret("enter_scene", "进入「%s」时自动触发" % place, "triggerExpr", None)
        if call == "任务提交" and nums:
            labels = [quest_names.get(_int(value)) or "未识别任务" for value in nums]
            return _ret("quest", "完成「%s」后出现" % "」或「".join(labels), "triggerExpr",
                        {"mode": "any", "parts": [
                            {"kind": "quest", "quest": _int(value), "mode": "任务提交"}
                            for value in nums]})
        if call in ("修炼阶段达到", "境界达到") and nums:
            realm_id = str(_int(nums[0]))
            return _ret("realm", "境界达到「%s」" % (realms.get(realm_id) or "未知境界"),
                        "triggerExpr", {"kind": "realm", "need": _int(nums[0])})
        if call == "修炼层数达到" and nums:
            layer_id = str(_int(nums[0]))
            level = _int(nums[0])
            return _ret("layer", "修为达到「%s」（第 %s 层）" % (
                layer_phases.get(layer_id) or ("第 %s 层" % (layer_numbers.get(layer_id) or level)),
                layer_numbers.get(layer_id) or level), "triggerExpr",
                {"kind": "layer", "need": level})
        # 其余「任务触发.XXX」统一翻成人话；没见过的写法也要露出来，不能静默当成无门槛。
        trigger_labels = {
            "进入任一场景": "进入任意场景时自动触发",
            "接取条件满足": "满足接取条件时自动触发",
            "首次加入宗门": "首次加入宗门时触发",
            "剧情组播放完毕": "剧情播放完后触发",
            "修炼层数修为已满": "当前层修为满后触发",
            "新手完成": "完成新手引导后触发",
        }
        if _name == "任务触发":
            if call in trigger_labels:
                return _ret("trigger", trigger_labels[call], "triggerExpr", None)
            if call == "NPC好感度达到" and nums:
                need = _int(nums[-1])
                return _ret("favor", "NPC 好感达到 %s 后触发" % need, "triggerExpr", None)
            if call and call not in ("任务提交", "修炼阶段达到", "修炼层数达到", "境界达到"):
                return _ret("unknown", "触发条件：%s" % call, "triggerExpr",
                            {"kind": "unknown", "text": "触发条件：%s" % call})
        option = _text(quest.get("acqOptionText"))
        npc_id = _int(quest.get("acqNpcID"))
        if option and npc_id:
            home = npc_homes.get(str(npc_id)) or ""
            return _ret("dialogue",
                        "%s与「%s」对话，选择「%s」接取" % (
                            ("在%s" % home) if home else "",
                            npc_names.get(str(npc_id)) or "未识别角色", option),
                        "dialogue", None)
        if interact_open.get(quest_id):
            return _ret("interaction", interact_open[quest_id], "interaction",
                        interact_checks.get(quest_id))
        return _ret("none", "无额外开启条件，到地点即可触发", "auto", None)
    return event_open


def _event_dialogue_and_rewards(dialogues, drops, items, prefixes):
    dialogue_texts = {}
    for (dialogue_id, _sub), row in dialogues.items():
        if dialogue_id // 100 not in prefixes:
            continue
        texts = [_plain(option.get("optionText")) for option in (row.get("options") or [])
                 if isinstance(option, dict)]
        texts = [text for text in texts if text]
        if not texts:
            continue
        slot = dialogue_texts.setdefault(dialogue_id, [])
        for text in texts:
            if text not in slot:
                slot.append(text)

    def ending_rewards(drop_id):
        """解析掉落表：ALL 全部获得，ONE 按权重随机其一（见 RewardDropType）。"""
        drop = drops.get(str(drop_id))
        if not drop:
            return None, "all"
        out, seen, mode = [], set(), "all"
        for variant in drop.get("variants") or []:
            if not isinstance(variant, dict):
                continue
            # RewardDropType: ALL=1 / ONE=2 / EACH_REWARD=4 / ONE_REWARD=5
            drop_type = _int(variant.get("type"), 1)
            mode = "one" if drop_type in (2, 5) else "all"
            entries = [entry for entry in (variant.get("dropList") or []) if isinstance(entry, dict)]
            weights = [max(0, _int(entry.get("dropWeight"), 1)) for entry in entries]
            total = sum(weights) or len(entries)
            for entry, weight in zip(entries, weights):
                item_id = _int(entry.get("itemId"))
                if not item_id or item_id in seen:
                    continue
                seen.add(item_id)
                low = _int(entry.get("itemCountMin"), 1)
                high = _int(entry.get("itemCountMax"), low)
                # 全部获得时权重没有概率含义，统一按 100% 展示。
                chance = 100.0 if mode == "all" else (
                    (weight * 100.0 / total) if total else 100.0)
                info = items.get(str(item_id)) or {}
                out.append({
                    "item": item_id, "name": info.get("name") or ("未识别物品"),
                    "quality": info.get("quality") or 0, "type": info.get("type") or "",
                    "price": info.get("price") or 0, "use": info.get("use") or [],
                    "desc": info.get("desc") or "",
                    "min": low, "max": high, "weight": weight,
                    "chance": round(chance, 1),
                    "expected": round(chance / 100.0 * (low + high) / 2.0, 2),
                })
        return out, mode
    return dialogue_texts, ending_rewards


def _detached_choices(dialogues, quests, flows, attrs, quest_names):
    """找出可追溯到结局的独立选项，只作线索，不冒充入口完整的路线。"""
    # 对话 → 执行流程 → 接取任务 → 目标流程 → 结局。只接受明确的调用链。
    accepts = {}
    for fid, flow in flows.items():
        name, verb, args = _call_parts(flow.get("action"))
        if (name, verb) == ("玩家", "接取任务"):
            ids = _const_args(args)
            if ids and ids[0] in quests:
                accepts[fid] = ids[0]
    results = {}
    for row in dialogues.values():
        for opt in row.get("options") or []:
            if not isinstance(opt, dict):
                continue
            label = _plain(opt.get("optionText"))
            if not label:
                continue
            for node in _walk_expr(opt.get("optionExpr")):
                name, _, args = _call_parts(node)
                if name != "执行流程":
                    continue
                ids = _const_args(args)
                if not ids or ids[0] not in accepts:
                    continue
                quest = quests[accepts[ids[0]]]
                for objective in quest.get("objectives") or []:
                    fid = objective.get("activeFlowId")
                    if not fid:
                        continue
                    actions = _flow_actions(fid, flows, attrs, quest_names)
                    while actions:
                        action = actions.pop()
                        actions.extend(action.get("after", []))
                        if action["kind"] == "ending":
                            results.setdefault(action["id"], set()).add(label)
    return results


def _event_build_rows(attrs, cond_exprs, currency, dialogue_texts, dialogues, direct_location, ending_rewards, event_open, events, flows, items, names, parents, quest_names, quests, tables):
    result, stats = [], {"exact": 0, "inferred": 0, "unknown": 0}
    # 忆海「奇遇留影」条目 id：存档 memoria.unlocked 里有它，说明玩家回忆里已收录，
    # 可重复奇遇的结算记录被重置后仍然能据此判定达成。
    memoria_ids = {}
    for row in _rows(tables.get("tbmemoriaentry")):
        if not isinstance(row, dict) or _int(row.get("category")) != 3:
            continue
        quest_id = _int(row.get("event_quest_id"))
        if quest_id:
            memoria_ids[quest_id] = _int(row.get("id"))
    resolved = {}
    hidden_settlements = 0
    hidden_outcomes = {}
    detached = _detached_choices(dialogues, quests, flows, attrs, quest_names)
    dialogue_ids = {key[0] for key in dialogues}
    submit_index = _submission_index(quests, flows, attrs, quest_names)
    for quest_id in sorted(events):
        rows = events[quest_id]
        quest = quests.get(quest_id) or {}
        stage_ids = sorted({_int(row.get("stage_quest_id")) for row in rows
                            if _int(row.get("stage_quest_id"))})
        desc = _plain(quest.get("description"))
        objective_text = "\n".join(_plain(obj.get("description")) for obj in (quest.get("objectives") or [])
                                   if isinstance(obj, dict))
        location = direct_location(quest_id, stage_ids, desc + "\n" + objective_text)
        tree = _build_tree(quest_id, dialogues, flows, attrs, quest_names, cond_exprs=cond_exprs,
                           quests=quests, ending_ids={_int(row.get("id")) for row in rows},
                           submit_index=submit_index)
        routes = _ending_routes(tree)
        ending_reqs = _ending_requirements(tree, routes)
        # 委托类（type=3）且完全没有对话的条目是付款/领取后的记账记录，不作为奇遇展示。
        if not tree and quest_id not in dialogue_ids and _int(quest.get("type")) == 3:
            hidden_settlements += 1
            hidden_outcomes.setdefault(quest_id // 10000, []).append((quest_id, rows))
            continue
        # 有旁白、但所有节点都没有选项：纯旁白事件，进入后直接结算。
        narration_only = bool(tree) and not any(
            node.get("options") for node in (tree or {}).get("nodes", {}).values())
        endings = []
        tree_paths = _tree_ending_paths(tree, routes)
        for row in sorted(rows, key=lambda r: (_int(r.get("grade")), _int(r.get("id")))):
            drop_id = _int(row.get("reward_drop_id"))
            rewards, reward_mode = ending_rewards(drop_id) if drop_id else (None, "all")
            grade = _int(row.get("grade"))
            path, path_note = _ending_path_detail(
                row.get("id"), row.get("title"), row.get("designer_note"), tree_paths)
            path = _align_path(path, tree, attrs, items, currency)
            # 策划备注里的阈值会过期（如「仔细观察（神识≥2）」实际要求神识≥7），说明文字同样按树对齐。
            path_note = _align_path(path_note, tree, attrs, items, currency, keep_on_miss=True)
            ending_id_key = str(_int(row.get("id")))
            reqs = ending_reqs.get(ending_id_key) or []
            # 仅有备注时不通过相似选项反推硬门槛，避免把无关分支拼成必要条件。
            candidates_for_path = routes.get(ending_id_key, [])
            # 同样的选项文字也可能对应不同结果条件，不能仅按文字合并。
            examples = [route for route in candidates_for_path if any(step["text"] for step in route)]
            selected = next((route for route in examples
                             if [step["text"] for step in route if step["text"]] == path), [])
            if examples and not selected and not path_note:
                selected = examples[0]
                path = [step["text"] for step in selected if step["text"]]
            endings.append({
                "steps": selected,
                "route_source": ("tree" if selected else "note" if path else
                                 "automatic" if [] in candidates_for_path else "unresolved"),
                "choice_hints": sorted(detached.get(_int(row.get("id")), ())) if not path else [],
                "other_routes": [r for r in examples if r != selected] if selected else [],
                "id": _int(row.get("id")), "title": _plain(row.get("title"))
                or "未记录结局", "summary": _plain(row.get("summary")),
                "detail": _lines(row.get("detail_lines")), "grade": grade,
                "grade_name": EVENT_GRADE_NAMES.get(grade, "第%s档" % grade),
                "path": path, "path_note": path_note,
                "reqs": reqs,
                "rewards": rewards or [], "reward_mode": reward_mode,
                "reward_ok": True if not drop_id else rewards is not None,
            })
        resolved[quest_id] = location
        result.append({
            "id": quest_id, "name": names[quest_id], "desc": desc,
            "open": event_open(quest_id, quest, location),
            "one_off": bool(quest.get("oneOff")), "parent": parents[quest_id],
            "endings": endings, "dialogue": {str(key): value for key, value in dialogue_texts.items()
                                             if key // 100 == quest_id // 100},
            "tree": tree,
            "narration_only": narration_only,
            "memoria": memoria_ids.get(quest_id, 0),
            "has_conditions": bool(tree) and any(
                option.get("conds") for node in (tree or {}).get("nodes", {}).values()
                for option in node.get("options") or []),
        })
    return result, stats, resolved, hidden_settlements, hidden_outcomes


def build_event(tables):
    """奇遇只读元数据：结局、奖励、地点、选项条件、探索属性与剧情路线树。"""
    ending_rows = [r for r in _rows(tables["tbrandomeventending"]) if isinstance(r, dict)]
    if not ending_rows:
        raise ValueError("奇遇结局配置为空")
    quest_table = tables["tbquest"]
    quest_rows = quest_table.get("rows") if isinstance(quest_table, dict) else quest_table
    quests = {}
    for row in _rows(quest_rows):
        if isinstance(row, dict) and row.get("id") is not None:
            quests[_int(row["id"])] = row

    type_names = {}
    for row in _rows(tables["tbitemtype"]):
        if isinstance(row, dict) and row.get("id") is not None:
            type_names[str(_int(row["id"]))] = _text(row.get("typeName"))

    usage = {}
    for row in _rows(tables["tbpillherb"]):
        if isinstance(row, dict) and _int(row.get("item_id")):
            usage.setdefault(str(_int(row.get("item_id"))), set()).add("炼丹药材")
    for row in _rows(tables["tbpillrecipe"]):
        if isinstance(row, dict) and _int(row.get("item_id")):
            usage.setdefault(str(_int(row.get("item_id"))), set()).add("炼丹成品")
    for row in _rows(tables["tbalchemymaterial"]):
        if isinstance(row, dict) and _int(row.get("id")):
            usage.setdefault(str(_int(row.get("id"))), set()).add("炼器材料")
    for row in _rows(tables["tbnpcitemdemandholdtemplate"]):
        if not isinstance(row, dict):
            continue
        for need in row.get("demandItemList") or []:
            if isinstance(need, dict) and _int(need.get("itemId")):
                usage.setdefault(str(_int(need.get("itemId"))), set()).add("NPC 求购")

    items, currency = {}, set()
    for row in _rows(tables["tbitem"]):
        if not isinstance(row, dict) or row.get("id") is None:
            continue
        item_id = _int(row["id"])
        name = _text(row.get("itemName")) or ("未识别物品")
        if name == "灵石":
            currency.add(item_id)
        items[str(item_id)] = {
            "name": name, "quality": _int(row.get("quality")),
            "type": type_names.get(str(_int(row.get("itemType"))), ""),
            "price": _int(row.get("price")),
            "desc": _plain(row.get("itemDesc")),
            "required_cultivation": _int(row.get("required_cultivation")),
            "use": sorted(usage.get(str(item_id), [])),
        }

    _ITEM_NAMES.clear()
    _ITEM_NAMES.update({_int(key): value.get("name") for key, value in items.items()})
    _CURRENCY.clear()
    _CURRENCY.update(currency)

    attrs = {}
    for row in _rows(tables["tbinteractattribute"]):
        if not isinstance(row, dict) or row.get("id") is None:
            continue
        levels, level_realms = [], []
        for config in row.get("levelConfigs") or []:
            if not isinstance(config, dict) or not isinstance(config.get("maxExp"), (int, float)):
                continue
            max_exp = _int(config.get("maxExp"))
            level_realms.append(_int(config.get("realmId")))
            if max_exp > 0:
                levels.append(max_exp)
        attrs[str(_int(row["id"]))] = {
            "name": _text(row.get("name")) or "未识别属性",
            "desc": _text(row.get("desc")), "levels": levels,
            "level_realms": level_realms,
        }

    drops = {str(_int(r.get("id"))): r for r in _rows(tables["tbrewarddrop"]) if isinstance(r, dict)}
    spaces = build_spaces(tables)
    realms = build_realms(tables)
    layer_phases, layer_realms, layer_numbers = _layer_maps(tables, realms)
    _REALMS.clear()
    _REALMS.update({str(k): v for k, v in realms.items()})
    _LAYER_PHASES.clear()
    _LAYER_PHASES.update({str(k): v for k, v in layer_phases.items()})
    _LAYER_NUMS.clear()
    _LAYER_NUMS.update({str(k): v for k, v in layer_numbers.items()})
    npc_names = {}
    for row in _rows(tables.get("tbnpcbasecfg")):
        if isinstance(row, dict) and row.get("id") is not None:
            npc_names[str(_int(row["id"]))] = _plain(row.get("npcName")) or ""
    npc_homes = {}
    for row in _rows(tables.get("tbinitialspacenpc")):
        if not isinstance(row, dict) or row.get("npcId") is None:
            continue
        info = spaces.get(str(_int(row.get("spaceId")))) or {}
        path = [part for part in (info.get("path") or []) if part]
        if path:
            npc_homes[str(_int(row["npcId"]))] = " / ".join(path)
    cond_rows, cond_aliases = {}, {}
    for row in _rows(tables.get("tbconditionexpr")):
        if isinstance(row, dict) and row.get("id") is not None:
            cond_rows[str(_int(row["id"]))] = row
            alias = _text(row.get("alias"))
            if alias and row.get("condition"):
                cond_aliases[alias] = row.get("condition")
    dialogues = {}
    for row in _rows(tables["tbdialogue"]):
        if isinstance(row, dict) and row.get("id") is not None:
            dialogues[(_int(row["id"]), _int(row.get("subId")))] = row
    flows = {}
    for row in _rows(tables["tbgameactionflow"]):
        if isinstance(row, dict) and row.get("id") is not None:
            flows[_int(row["id"])] = row

    events = {}
    for row in ending_rows:
        quest_id = _int(row.get("event_quest_id"))
        if quest_id:
            events.setdefault(quest_id, []).append(row)
    if not events:
        raise ValueError("奇遇事件配置为空")
    candidates = set(events)
    for rows in events.values():
        for row in rows:
            stage = _int(row.get("stage_quest_id"))
            if stage:
                candidates.add(stage)

    # 交互点：tbinteractaction 表达式里引用任务 id，再经 tbspaceinteractui 落到具体场景。
    ui_by_action = {}
    ui_unlock = {}
    for row in _rows(tables["tbspaceinteractui"]):
        if isinstance(row, dict):
            action_id = _int(row.get("interactActionId"))
            ui_by_action.setdefault(action_id, []).append(row)
            if row.get("unlockConditionExpr"):
                ui_unlock.setdefault(action_id, []).append(row.get("unlockConditionExpr"))
    interact_hits = {}
    for row in _rows(tables["tbinteractaction"]):
        if not isinstance(row, dict):
            continue
        matched = {value for value in _expr_ints(row.get("interactExpr")) if value in candidates}
        if not matched:
            continue
        spot = _plain(row.get("textInteract"))
        for ui in ui_by_action.get(_int(row.get("id")), []):
            space_id = _int(ui.get("spaceId"))
            if not space_id:
                continue
            for quest_id in matched:
                interact_hits.setdefault(quest_id, []).append(
                    (space_id, spot or _plain(ui.get("textName"))))

    teleport = {}
    for row in _rows(tables["tbrandomeventteleportentry"]):
        if isinstance(row, dict) and row.get("questId") is not None:
            teleport[_int(row.get("questId"))] = _int(row.get("activeEventId"))
    active_spaces = {}
    for row in _rows(tables["tbspaceactiveevent"]):
        if isinstance(row, dict) and row.get("id") is not None:
            active_spaces.setdefault(_int(row.get("id")), []).append(_int(row.get("spaceId")))

    cond_exprs = {}
    for key, row in cond_rows.items():
        if isinstance(row, dict) and row.get("condition") is not None:
            cond_exprs[_int(key)] = acquire.resolve_aliases(row.get("condition"), cond_aliases)

    # 部分奇遇所在场景要加入对应宗门才能进（如镇岳宗·灵矿场）。
    # 门槛写在「前往场景」交互动作的开放条件里，不在事件自身的开启条件中。
    sect_names = {_int(row.get("id")): _plain(row.get("sectName"))
                  for row in _rows(tables.get("tbsect")) if isinstance(row, dict)}
    space_sect = {}
    for row in _rows(tables.get("tbinteractaction")):
        if not isinstance(row, dict):
            continue
        call, _index, args = _call_parts(row.get("interactExpr") or {})
        if call != "前往场景":
            continue
        spaces_in_call = [value for value in _const_args(args) if isinstance(value, int)]
        cond_call, _cond_index, cond_args = _call_parts(row.get("openConditionExpr") or {})
        cond_values = [value for value in _const_args(cond_args) if isinstance(value, int)]
        if not spaces_in_call or cond_call not in _OP_NAMES or not cond_values:
            continue
        if acquire._left_key(cond_args[0]) == ("玩家", "宗门"):
            space_sect[spaces_in_call[0]] = _int(cond_values[-1])

    place_names = sorted(
        ((info["name"], int(space_id)) for space_id, info in spaces.items()
         if len(info.get("name") or "") >= 2),
        key=lambda pair: -len(pair[0]))

    def make_location(space_id, spot, conf, via):
        info = spaces.get(str(space_id)) or {}
        if not info:
            return None
        location = {
            "space": _int(space_id), "name": info.get("name") or "",
            "path": info.get("path") or [info.get("name") or ""],
            "region": info.get("region") or info.get("name") or "",
            "realm": _int(info.get("realm_id")), "spot": spot or "",
            "conf": conf, "via": via,
        }
        sect = space_sect.get(_int(space_id))
        if sect:
            location["sect"] = sect
            location["sect_name"] = sect_names.get(sect) or "未识别宗门"
        return location

    def direct_location(quest_id, stage_ids, text):
        hits = []
        for key in [quest_id] + stage_ids:
            hits.extend(interact_hits.get(key, []))
        if hits:
            space_id, spot = hits[0]
            location = make_location(space_id, spot, "exact", "interact")
            if location:
                return location
        active = teleport.get(quest_id)
        if active:
            for space_id in active_spaces.get(active) or []:
                location = make_location(space_id, "", "exact", "teleport")
                if location:
                    return location
        for key in [quest_id] + stage_ids:
            quest = quests.get(key) or {}
            for value in _expr_ints(quest.get("triggerExpr")):
                if str(value) in spaces:
                    location = make_location(value, "", "inferred", "trigger")
                    if location:
                        return location
        for name, space_id in place_names:
            if name in text:
                return make_location(space_id, "", "inferred", "text")
        return None

    names = {quest_id: _plain((quests.get(quest_id) or {}).get("name")) or "未识别奇遇"
             for quest_id in events}
    quest_names = {quest_id: _plain((row or {}).get("name")) or "未识别任务"
                   for quest_id, row in quests.items()}

    # 前置任务“怎么拿到”：对话选项 / 场景交互 / 任务流程。
    # 全部从当前配置反查，不写死任务 id；游戏更新新增入口时会自动跟随。
    accept_sources = _event_accept_sources(attrs, cond_aliases, dialogues, flows, layer_numbers, layer_phases, quest_names, quests, realms, spaces, tables, ui_by_action)

    event_open = _event_open_checks(accept_sources, attrs, candidates, cond_aliases, cond_rows, layer_numbers, layer_phases, names, npc_homes, npc_names, quest_names, quests, realms, spaces, tables, ui_unlock)
    parents = {}
    for quest_id, name in names.items():
        parent = 0
        # 父子奇遇按 tbquest 名称的「母名·分支名」前缀归并；tbrandomeventending 没有显式
        # 父事件字段（stage_quest_id 多为空），不依赖 id 步长这类魔法数。
        if "·" in name:
            head = name.split("·", 1)[0].strip()
            parent = next((other for other, other_name in names.items()
                           if other != quest_id and other_name == head), 0)
        parents[quest_id] = parent

    prefixes = {quest_id // 100 for quest_id in events}
    dialogue_texts, ending_rewards = _event_dialogue_and_rewards(dialogues, drops, items, prefixes)

    result, stats, resolved, hidden_settlements, hidden_outcomes = _event_build_rows(attrs, cond_exprs, currency, dialogue_texts, dialogues, direct_location, ending_rewards, event_open, events, flows, items, names, parents, quest_names, quests, tables)

    by_id = {event["id"]: event for event in result}
    for event in result:
        location = resolved.get(event["id"])
        if location is None and event["parent"] in by_id:
            parent_event = by_id[event["parent"]]
            parent_location = resolved.get(parent_event["id"])
            if parent_location:
                location = dict(parent_location, conf="inferred", via="parent")
        event["location"] = location
        realm = _int(location.get("realm")) if location else 0
        event["realm"] = realm
        event["realm_name"] = realms.get(str(realm)) or "未知境界"
        key = (location or {}).get("conf") or "unknown"
        stats[key] = stats.get(key, 0) + 1
        _attach_followups(event, quests,
                          hidden_outcomes.get(event["id"] // 10000) or [],
                          ending_rewards)
    stats["events"] = len(result)
    stats["endings"] = sum(len(event["endings"]) for event in result)
    stats["endings_with_rewards"] = sum(
        1 for event in result for ending in event["endings"] if ending["rewards"])
    stats["endings_missing_rewards"] = sum(
        1 for event in result for ending in event["endings"] if not ending["reward_ok"])
    stats["with_conditions"] = sum(1 for event in result if event["has_conditions"])
    stats["endings_with_path"] = sum(
        1 for event in result for ending in event["endings"] if ending["path"])
    stats["route_warnings"] = sum(
        1 for event in result for e in event["endings"]
        if e.get("route_source") in ("note", "unresolved") or any(c.get("pending") for route in [e.get("steps", []), *e.get("other_routes", [])]
                                for step in route for c in step["conds"]))
    stats["tree_endings"] = sum(e.get("route_source") in ("tree", "automatic")
                                for event in result for e in event["endings"])
    stats["narration_only"] = sum(1 for event in result if event["narration_only"])
    stats["prereq_events"] = sum(1 for event in result if (event.get("open") or {}).get("prereqs"))
    stats["prereq_unresolved"] = sum(
        1 for event in result for item in ((event.get("open") or {}).get("prereqs") or [])
        if item.get("missing") or any("待确认" in text for text in item.get("obtain") or []))
    stats["hidden_settlements"] = hidden_settlements
    phases = {}
    for row in _rows(tables["tbcultivaterealm"]):
        if isinstance(row, dict):
            realm_id = _int(row.get("id"))
            for phase in row.get("phases") or []:
                phases[str(_int(phase))] = realm_id
    _const = merge_constants(tables)
    attr_check = {
        "base": _int(_const.get("ATTR_CHECK_BASE_RATE"), 70),
        "bonus": _int(_const.get("ATTR_CHECK_BONUS_PER_LEVEL"), 10),
        "penalty": _int(_const.get("ATTR_CHECK_PENALTY_PER_LEVEL"), 25),
        "min": _int(_const.get("ATTR_CHECK_RATE_MIN"), 5),
        "max": _int(_const.get("ATTR_CHECK_RATE_MAX"), 95),
    }
    # SignatureRefineKind.UniversalInsight(3) 洗炼行 id（如 303），配置驱动不写死 id。
    universal_ids = sorted({
        _int(row.get("id")) for row in _rows(tables.get("tbsignatureartifactrefine"))
        if isinstance(row, dict) and _int(row.get("function_kind")) == 3 and row.get("id") is not None
    })
    return {"schema": SCHEMA, "events": result, "realms": realms, "attrs": attrs,
            "attr_check": attr_check, "universal_insight_ids": universal_ids,
            "currency": sorted(currency), "phases": phases,
            "layer_phases": layer_phases, "layer_realms": layer_realms,
            "layer_numbers": layer_numbers,
            # 开启条件的判定明细要能叫出任务名，不能把「任务 11143」甩给玩家。
            "quest_names": {str(quest_id): _plain(row.get("name")) or "未识别任务"
                            for quest_id, row in quests.items()},
            "sect_names": {str(sect_id): name for sect_id, name in sect_names.items()},
            "grade_names": EVENT_GRADE_NAMES, "grade_hint": EVENT_GRADE_HINT,
            "stats": stats}


# 插件统一入口
build = build_event
