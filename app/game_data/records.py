"""存档键和委托状态。普通任务日志及条件表达式各自有独立语义。"""
from app.tablekit import _int

READY_TO_SUBMIT = frozenset((2, 6))
TERMINAL_QUEST_STATES = frozenset((3, 4, 5))


def integer_keys(mapping):
    """存档里的字典键可能是 int 也可能是 str，统一成 int。"""
    out = {}
    if isinstance(mapping, dict):
        for key, value in mapping.items():
            out[_int(key)] = value
    return out
