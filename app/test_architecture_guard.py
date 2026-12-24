# -*- coding: utf-8 -*-
"""架构护栏：模块互不 import、任务状态口径与全局角色摘要声明。"""
import ast
import pathlib

from app import acquire, registry
from app.game_data import records

MODULES_DIR = pathlib.Path(__file__).resolve().parent / "modules"


def _module_of(path):
    rel = path.relative_to(MODULES_DIR).parts
    return rel[0] if len(rel) > 1 and rel[0] != "__pycache__" else ""


def test_modules_never_import_other_modules():
    """硬规则：模块之间禁止互相 import；共享规则必须下沉到 app/game_data 或 app/tablekit。"""
    bad = []
    for path in MODULES_DIR.rglob("*.py"):
        if "__pycache__" in path.parts or path.name.startswith("test_"):
            continue
        owner = _module_of(path)
        tree = ast.parse(path.read_text(encoding="utf-8-sig", errors="ignore"))
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.ImportFrom) and node.module:
                names.append(node.module)
            elif isinstance(node, ast.Import):
                names.extend(alias.name for alias in node.names)
            for name in names:
                if name.startswith("app.modules."):
                    target = name.split(".")[2]
                    if target != owner:
                        bad.append("%s -> %s" % (path.relative_to(MODULES_DIR), name))
    assert not bad, "跨模块依赖应下沉共享层：%s" % bad


def _quest_call(name, qid):
    return {"func": ["variable", {"name": name}], "args": [["int", {"value": qid}]]}


def test_quest_in_progress_expression_uses_state_one_only():
    """ISIL GlobalExprTopLevel.QuestInProgress：state==1 才为「任务进行中」（state=6 待提交不算）。"""
    tree = acquire.collect(_quest_call("任务进行中", 7), {})
    ctx = {"quests": {7: 1}, "quest_names": {7: "测试任务"}}
    assert acquire.evaluate(tree, ctx)[0] == "pass"
    for state in (2, 3, 4, 5, 6):
        ctx["quests"] = {7: state}
        assert acquire.evaluate(tree, ctx)[0] == "fail", state


def test_quest_not_in_progress_is_negation_of_state_one():
    node = {"func": ["variable", {"name": "非"}],
            "args": [_quest_call("任务进行中", 7)]}
    tree = acquire.collect(node, {})
    for state, expected in ((1, "fail"), (2, "pass"), (6, "pass")):
        status, checks = acquire.evaluate(tree, {"quests": {7: state}, "quest_names": {7: "测试任务"}})
        assert status == expected, state
        assert "100" not in checks[0]["text"] and "测试任务" in checks[0]["text"]


def test_display_state_sets_are_documented_separately_from_game_expression():
    """展示层：(1,6) 为未结束；已有明确的待提交分支，不能和游戏表达式口径混用。"""
    assert records.GAME_IN_PROGRESS_STATES == frozenset((1,))
    assert records.DONE_STATES == (2, 3)
    assert records.DOING_STATES == (1, 6)
    assert set(records.DOING_STATES) & set(records.DONE_STATES) == set()


def test_profile_provider_is_declared_not_hardcoded():
    spec = registry.get("event")
    assert getattr(spec, "PROFILE", "") == "character"
    render_src = (pathlib.Path(__file__).resolve().parent / "render.py").read_text(encoding="utf-8")
    assert 'get("event")' not in render_src
