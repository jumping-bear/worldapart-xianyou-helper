# -*- coding: utf-8 -*-
"""公共来源层回归：偷窃来源的概率换算（v3.0.1 修复 _pct 缺失后补）。"""
from app.game_data import item_sources


def _steal_rows(rate):
    tables = {
        "tbitem": [{"id": 100, "itemName": "灵草"}],
        "tbsteal": [{"id": 100, "rate_base": rate}],
    }
    return [s for s in item_sources.sources(tables, {100}).get(100, [])
            if s.get("kind") == "steal"]


def test_steal_rate_fraction_becomes_percent():
    rows = _steal_rows(0.35)
    assert len(rows) == 1
    assert rows[0]["detail"] == "基础成功率 35%（需 NPC 持有）"


def test_steal_rate_missing_or_invalid_does_not_raise():
    # 缺 rate_base / 非数值时按 0% 展示，不能中断整份配置构建
    for bad in (None, "bad"):
        rows = _steal_rows(bad)
        assert len(rows) == 1
        assert "0%" in rows[0]["detail"]
