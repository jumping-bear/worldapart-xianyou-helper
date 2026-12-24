"""存档键和委托状态。普通任务日志及条件表达式各自有独立语义。"""
from app.tablekit import _int

READY_TO_SUBMIT = frozenset((2, 6))
TERMINAL_QUEST_STATES = frozenset((3, 4, 5))

# 存档 questComponent.quests[id].state 口径（均按游戏 ISIL 核实）：
# 1 进行中、2 已完成、3 已提交、4 已失败、5 已放弃、6 待提交。
# 游戏表达式「任务进行中」(GlobalExprTopLevel.QuestInProgress) 仅 state==1；
# 「任务持有」(ConditionExprSpace.QuestHeld) 为 state∈(1,2,6)；
# QuestManager.IsQuestCompleted 对 2/3/6 均返回真。
GAME_IN_PROGRESS_STATES = frozenset((1,))
# 页面展示口径：2/3 归「已完成」；1 为进行中、6 为待提交（同属未结束，供「进行中/缺料」列表用）。
DONE_STATES = (2, 3)
DOING_STATES = (1, 6)


def integer_keys(mapping):
    """存档里的字典键可能是 int 也可能是 str，统一成 int。"""
    out = {}
    if isinstance(mapping, dict):
        for key, value in mapping.items():
            out[_int(key)] = value
    return out
