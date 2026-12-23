# -*- coding: utf-8 -*-
"""auction 模块离线单测：不访问游戏目录或玩家存档。"""

import unittest

from app.game_data.calendar import Calendar
from app.modules.auction import build as build_mod
from app.modules.auction import scan as scan_mod
from app.modules.auction.build import build
from app.modules.auction.scan import scan, summary, empty, builtin_ok


MONTHS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]


def make_tables():
    return {
        "tbauctionvenue": [
            {"id": 1, "venue_name": "临州拍卖行", "realm_id": 1, "activity_id": 1101,
             "contest_group_id": 1},
            {"id": 2, "venue_name": "砚州拍卖行", "realm_id": 2, "activity_id": 1102,
             "contest_group_id": 2},
            {"id": 101, "venue_name": "临州拍卖行", "realm_id": 1, "activity_id": 0,
             "contest_group_id": 1},
        ],
        "tblimitedgameplayinteract": [
            {"id": 1101, "cron_schedule": "1 1 12 *", "duration_days": 31},
            {"id": 1102, "cron_schedule": "1 1 12 *", "duration_days": 31},
        ],
        "tbgametimemonth": [{"id": i + 1, "dayCnt": d} for i, d in enumerate(MONTHS)],
        "tbgametimeunit": [{"id": i + 1} for i in range(12)],
        "tbauctionchestconfig": [
            {"id": 11, "realm_id": 1, "chest_type": 1, "chest_name": "青瓷小匣",
             "cell_count": 4, "expected_total_price": 2000, "reveal_per_bid": 1,
             "init_reveal_count": 1, "reveal_cap_ratio": 67},
        ],
        "tbauctiontactic": [
            {"id": 1, "tactic_name": "神识探查", "tactic_desc": "提前揭开部分格子。",
             "success_rate_base": 100, "per_item_limit": 1, "lock_other_cards": False},
        ],
        "tbauctionloan": [{"layer_id": 1, "loan_max": 30000}],
        "tbauctionhermit": [],
        "tbauctionitempool": [],
        "tbitemtype": [{"id": 3, "typeName": "丹药"}],
        "tbitem": [
            {"id": 101, "itemName": "聚灵丹", "itemType": 3, "quality": 1, "price": 500},
            {"id": 102, "itemName": "", "itemType": 3, "quality": 0, "price": 100},
        ],
        "tbcultivaterealm": [
            {"id": 1, "realm_name": "炼气期", "phases": [1]},
            {"id": 2, "realm_name": "筑基期", "phases": [21]},
        ],
    }


def tclock(year, month, day, unit=1):
    return {"year": year, "month": month, "day": day, "unit": unit}


class AuctionBuildScanTests(unittest.TestCase):
    def setUp(self):
        self.tables = make_tables()
        self.meta = build(self.tables)
        self.cal = Calendar(self.meta["month_days"], self.meta["unit_count"])
        # 1 年 1 月 12 日 1 时辰 = editionKey
        self.edition = self.cal.time(tclock(1, 1, 12))

    def snap_item(self, **kw):
        row = {"item_id": 101, "quantity": 2, "true_value": 1200, "base_price": 800,
               "sort_hint": 10}
        row.update(kw)
        return row

    def session_obj(self, snaps, finished=None, now=None, extra=None):
        comp = {"generated_session_snapshots": snaps}
        if finished is not None:
            comp["finished_by_group"] = finished
        if extra:
            comp.update(extra)
        return {
            "currentGameTime": now or tclock(1, 1, 12, 2),
            "playerModel": {"playerName": "测试", "combat": {"cultivate_layer_id": 22},
                            "auction_component": comp},
        }

    def test_build_dynamic_fields_and_raw_names(self):
        venues = {v["id"]: v for v in self.meta["venues"]}
        self.assertEqual(venues[1]["contest_group_id"], 1)
        self.assertEqual(venues[1]["cron"], "1 1 12 *")
        self.assertEqual(venues[1]["duration_days"], 31)
        self.assertEqual(venues[101]["cron"], "")
        self.assertEqual(self.meta["items"]["102"]["name"], "")  # 原始为空，不在 build 里烤死兜底
        self.assertEqual(self.meta["unit_count"], 12)
        self.assertTrue(builtin_ok(self.meta))

    def test_finished_group_scoped_by_group_key(self):
        # 两组共享同一个 occurrence（cron 同为每月 12 日），只结束组 1 时组 2 必须仍是 current
        snaps = {
            "1:%d" % self.edition: {"items": [self.snap_item()]},
            "2:%d" % self.edition: {"items": [self.snap_item()]},
        }
        res = scan(self.session_obj(snaps, finished={"1": self.edition}), self.meta)
        states = {s["venue_id"]: s["state"] for s in res["sessions"]}
        self.assertEqual(states[1], "finished")
        self.assertEqual(states[2], "current")
        self.assertEqual(len(res["current"]), 1)
        self.assertEqual(res["current"][0]["venue_id"], 2)

    def test_window_expiry_without_last_settle(self):
        # 没有 last_settlement_time_units，也没有 finished_by_group：窗口已过期则为历史
        res = scan(self.session_obj({"1:%d" % self.edition: {"items": [self.snap_item()]}},
                                    now=tclock(1, 3, 20)), self.meta)
        self.assertEqual(res["current"], [])
        self.assertEqual(len(res["history"]), 1)
        self.assertEqual(res["history"][0]["occurrence_date"], "1年1月12日")

    def test_chest_missing_cells_and_cap_formula(self):
        raw_chest = {"start_price": 600, "expected_total_price": 2000, "total_true_value": 5000,
                     "reveal_cap_ratio": 67}  # 故意缺少 cells 键（旧代码会 KeyError）
        it = self.snap_item(item_id=0, chest_config_id=11, chest=raw_chest)
        res = scan(self.session_obj({"1:%d" % self.edition: {"items": [it]}}), self.meta)
        chest = res["current"][0]["items"][0]["chest"]
        self.assertEqual(chest["cells"], 4)  # 回退到配置 cell_count
        self.assertEqual(chest["cap_cells"], 2)  # 4*67% = 2（游戏 ComputeRevealCap 向下取整）
        self.assertEqual(chest["name"], "青瓷小匣")

        # 9 格与 16 格上限格数
        for cells, expected in ((9, 6), (16, 10)):
            cap_cells = min(cells, max(0, (cells * 67) // 100))
            self.assertEqual(cap_cells, expected)

    def test_no_internal_ids_in_names_or_warnings(self):
        raw_chest = {"config_missing": True, "chest_config_id": 88888, "total_cell_count": 4,
                     "cells": [
                         {"index": None, "item_id": 99999, "item_count": 1, "has_item": True,
                          "revealed": False},
                         {"index": 5, "item_id": 0, "has_item": False},
                     ]}
        it = self.snap_item(item_id=777777, name_missing=True, chest_config_id=88888,
                            chest=raw_chest, item_rarity=2)
        # 未识别珍匣 item_id 不存在于 items
        snaps = {"77777:%d" % self.edition: {"items": [it]}}
        res = scan(self.session_obj(snaps), self.meta)
        for w in res["warnings"]:
            self.assertNotIn("99999", w)
            self.assertNotIn("88888", w)
            self.assertNotIn("77777", w)
        s = res["sessions"][0]
        self.assertEqual(s["venue_name"], "未识别拍卖行")
        lot = s["items"][0]
        self.assertTrue(lot["name"])
        self.assertNotIn("777777", lot["name"])
        self.assertEqual(lot["chest"]["name"], "未识别珍匣")
        c0 = lot["chest"]["detail"][0]
        self.assertEqual(c0["name"], "未识别物品")
        self.assertEqual(c0["index"], 0)  # index None 回退到位置索引
        c1 = lot["chest"]["detail"][1]
        self.assertFalse(c1["has_item"])
        self.assertEqual(c1["name"], "空")
        self.assertEqual(c1["index"], 5)

    def test_item_fallback_name_and_missing_value(self):
        res = scan(self.session_obj({"1:%d" % self.edition: {"items": [
            self.snap_item(item_id=102, quantity=3),
            {"item_id": 101, "quantity": 1},  # 缺 true_value/base_price
        ]}}), self.meta)
        items = res["current"][0]["items"]
        by_id = {i["item_id"]: i for i in items}
        self.assertEqual(by_id[102]["name"], "未识别物品")
        self.assertEqual(by_id[102]["raw_name"], "")
        self.assertFalse(by_id[101]["value_known"])
        # 只有已知参考价且比值达标的拍品计入 worth（102 号比值 1.5）
        self.assertEqual(res["current"][0]["worth"], 1)
        self.assertTrue(any("缺少参考价值" in w for w in res["warnings"]))

    def test_sibling_venue_dedup_and_unknown_state(self):
        # venue 1 与 101 同组同届，优先保留有 activity_id 的正式实例；无冒号坏 key 只告警一次
        snaps = {
            "101:%d" % self.edition: {"items": []},
            "1:%d" % self.edition: {"items": [self.snap_item()]},
            "bad-key": {"items": []},
        }
        res = scan(self.session_obj(snaps, finished=[1, 2]), self.meta)
        self.assertEqual(len(res["sessions"]), 1)
        self.assertEqual(res["sessions"][0]["venue_id"], 1)
        self.assertEqual(res["current"][0]["venue_id"], 1)
        self.assertEqual(res["warnings"].count("部分拍卖场次记录无法识别，已略过"), 1)

    def test_ban_days_and_attend(self):
        ban_until = self.cal.time(tclock(1, 1, 15, 5))
        res = scan(self.session_obj({}, extra={"ban_until_time_units": ban_until},
                                    now=tclock(1, 1, 13, 2)), self.meta)
        self.assertEqual(res["ban"]["days"], 3)  # 与游戏 IsBanned 向上取整天数一致

    def test_schedule_and_summary(self):
        res = scan(self.session_obj({"1:%d" % self.edition: {"items": [self.snap_item()]}}),
                   self.meta)
        sched = res["schedule"]
        self.assertEqual(len(sched), 2)  # 同组 1 和 101 合并为一个排期项
        s0 = sched[0]
        # 游戏 GameTimeCronSchedule 字段顺序为「时辰 日 月 年」：1 1 12 * = 每年 12 月 1 日
        self.assertEqual(s0["cron_label"], "每年12月1日")
        self.assertEqual(s0["duration_days"], 31)
        self.assertEqual(s0["next_date"], "1年12月1日")
        self.assertFalse(s0["open_now"])
        self.assertTrue(s0["attend"])
        self.assertIn("拍卖会", summary({"rows": res}))
        self.assertEqual(empty()["ban"]["days"], 0)

    def test_empty_and_non_dict_inputs(self):
        for obj in (None, {}, {"playerModel": "bad"}, {"playerModel": {"auction_component": {
                "generated_session_snapshots": [], "finished_by_group": []}}}):
            res = scan(obj, self.meta)
            self.assertIn("warnings", res)
        self.assertIn("available", scan({}, {}))

    def test_existing_root_snapshot_compatible(self):
        from pathlib import Path
        import json
        root_snap = Path(__file__).resolve().parents[3] / "auction_meta.json"
        if root_snap.exists():
            meta = json.loads(root_snap.read_text(encoding="utf-8"))
            obj = self.session_obj({"1:120000": {"items": [self.snap_item()]}})
            res = scan(obj, meta)
            self.assertEqual(len(res["sessions"]), 1)


if __name__ == "__main__":
    unittest.main()
