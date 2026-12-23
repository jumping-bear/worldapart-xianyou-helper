# -*- coding: utf-8 -*-
"""仙居楼互动：配置表 → 模块快照（自 meta_update.py 原样搬入）。"""
from meta_update import (
    _rows, _text,
)


# 仅作已知部位的中文短名；未收录的新部位回退配置交互文案，不编造名称。
SLOT_LABELS = {
    "Face": "脸", "Waist": "腰", "Foot": "足", "Leg": "腿", "Armpit": "腋下",
}

# 游戏规则来自 NpcBedroomTouchFeedbackProgress（tmp/isil_new IsilDump）：
# BuildRequirements 只收 interaction.toolId == 0（徒手）且 action.type 为 1/5
# （ScenePresentationActionType.TierUp / AutoTierUp）、stages 恰 4 段且 clip 非零、
# loopClip / returnClip 非零的动作；阶段集合固定 {0,1,2,3,4,5}（GetFeedbackStage：
# 0~3 升阶段、4 循环段、5 回落段）。CountCompleted / TryRecord 要求动作数恰为 3。
TOUCH_ACTION_TYPES = (1, 5)
STAGE_IDS = (0, 1, 2, 3, 4, 5)
REQUIRED_PARTS = 3
TOUCH_PROGRESS_VARIABLE = "完成全部触摸反馈的仙友数量"


def _nonzero(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value != 0


def _valid_touch_action(action):
    if not action or action.get("type") not in TOUCH_ACTION_TYPES:
        return False
    stages = action.get("stages")
    if not isinstance(stages, list) or len(stages) != len(STAGE_IDS) - 2:
        return False
    if not _nonzero(action.get("loopClip")) or not _nonzero(action.get("returnClip")):
        return False
    return all(isinstance(s, dict) and _nonzero(s.get("clip")) for s in stages)


def _mentions_progress_variable(node):
    if isinstance(node, str):
        return TOUCH_PROGRESS_VARIABLE in node
    if isinstance(node, dict):
        return any(_mentions_progress_variable(v) for v in node.values())
    if isinstance(node, (list, tuple)):
        return any(_mentions_progress_variable(v) for v in node)
    return False


def _touch_goals(tables):
    """从 tbachievement 动态派生十八摸各档目标：同名进度组（progress_id）下按 target_value 排序。"""
    groups = {}
    fallback = []
    for row in _rows(tables.get("tbachievement")):
        if not isinstance(row, dict):
            continue
        target = row.get("target_value")
        if isinstance(target, bool) or not isinstance(target, int) or target <= 0:
            continue
        name = _text(row.get("name"))
        item = {"id": row.get("id"), "name": name or "未识别成就", "target": target,
                "desc": _text(row.get("description")) or ""}
        if _mentions_progress_variable(row.get("condition")):
            groups.setdefault(row.get("progress_id"), []).append(item)
        elif name and name.startswith("十八摸"):
            fallback.append(item)
    pool = max(groups.values(), key=len) if groups else fallback
    pool.sort(key=lambda g: (g["target"], str(g.get("id") or 0)))
    out, seen = [], set()
    for goal in pool:
        if goal["target"] in seen:
            continue
        seen.add(goal["target"])
        out.append(goal)
    return out


def build_bedroom(tables):
    npcs = {r.get("id"): r for r in _rows(tables.get("tbnpcbasecfg")) if isinstance(r, dict)}
    actions = {r.get("id"): r for r in _rows(tables.get("tbscenepresentationaction"))
               if isinstance(r, dict)}
    interactions = {}
    for row in _rows(tables.get("tbscenepresentationinteraction")):
        if isinstance(row, dict):
            interactions.setdefault(row.get("presentationId"), []).append(row)
    result = []
    for bed in _rows(tables.get("tbnpcbedroom")):
        if not isinstance(bed, dict):
            continue
        presentation_id = bed.get("presentationId")
        if presentation_id is None:
            continue
        npc_id = bed.get("npcId", bed.get("id"))
        actions_out = []
        seen_action_ids = set()
        rows = sorted(interactions.get(presentation_id, []),
                      key=lambda r: (r.get("order") or 0, r.get("actionId") or 0))
        for interaction in rows:
            # 徒手触摸才计入十八摸；团扇/灵羽/葫芦/相拥等道具互动 toolId != 0 不计。
            if (interaction.get("toolId") or 0) != 0:
                continue
            action_id = interaction.get("actionId")
            if action_id in seen_action_ids:
                continue
            seen_action_ids.add(action_id)
            action = actions.get(action_id)
            if not _valid_touch_action(action):
                continue
            slot = str(action.get("groupSlot") or "")
            known = SLOT_LABELS.get(slot)
            label = known or _text(interaction.get("label")) or "未识别部位"
            item = {
                "id": action_id, "slot": slot, "label": label,
                "type": action.get("type"), "order": interaction.get("order") or 0,
            }
            if not known:
                # 回退标签来自配置原文，视图层标 data-loc="raw" 不做界面翻译。
                item["labelRaw"] = True
            actions_out.append(item)
        # 游戏只对恰好 3 个徒手升阶动作（3×6=18 段）累计「十八摸」反馈。
        if len(actions_out) != REQUIRED_PARTS:
            continue
        npc = npcs.get(npc_id) or {}
        result.append({
            "cfg": npc_id, "npcName": _text(npc.get("npcName")) or "未识别角色",
            "bedroom": _text(bed.get("name")), "seg": len(STAGE_IDS),
            "target": len(actions_out) * len(STAGE_IDS), "actions": actions_out,
        })
    if not result:
        raise ValueError("寝室触摸互动配置为空")
    return {"npcs": result, "goals": _touch_goals(tables), "seg": len(STAGE_IDS)}


# 插件统一入口
build = build_bedroom
