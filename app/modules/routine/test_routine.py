from copy import deepcopy
from pathlib import Path
import json
import unittest

from . import build, scan
from app.game_data.calendar import Calendar, cron_window


SNAPSHOT = Path(__file__).resolve().parents[3] / "routine_meta.json"


def date(month, day, year=1, unit=1):
    return {"year": year, "month": month, "day": day, "unit": unit}


def save(month, day, year=1):
    return {
        "currentGameTime": date(month, day, year),
        "contentVersion": 7,
        "playerModel": {
            "combat": {"cultivate_layer_id": 33},
            "questComponent": {"quests": {}},
            "homestead": {"topic": {"fest": {}}},
        },
    }


class RoutineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(SNAPSHOT.read_text(encoding="utf-8"))

    def test_cron_cross_year_and_last_day(self):
        calendar = Calendar(self.data["month_days"], self.data["unit_count"])
        now = calendar.time(date(1, 1, 2))
        self.assertEqual(
            cron_window(calendar, "1 1 12 *", now),
            (calendar.time(date(12, 1)), calendar.time(date(12, 1, 2))),
        )
        self.assertEqual(
            cron_window(calendar, "1 L 2 1,3", now),
            (calendar.time(date(2, 28)), calendar.time(date(2, 28, 3))),
        )
        self.assertEqual(cron_window(calendar, "1 1 1 *", now)[0], now)

    def test_mutex_selects_eligible_priority_and_completed_anchor(self):
        obj = save(12, 3)
        auction = next(row for row in self.data["activities"] if row["name"] == "天雍拍卖会")
        self.assertEqual(scan(obj, self.data)["actions"][0]["name"], "天雍拍卖会")
        obj["limitedGameplayStates"] = {str(auction["id"]): {
            "completedOpenTime": date(12, 1),
            "completedActiveEndTime": date(12, 2),
        }}
        rows = scan(obj, self.data)
        self.assertIn("天雍拍卖会", {item["name"] for item in rows["completed"]})
        self.assertNotIn("天雍拍卖会", {item["name"] for item in rows["actions"]})

    def test_tournament_uses_edition_key(self):
        obj = save(6, 4)
        calendar = Calendar(self.data["month_days"], self.data["unit_count"])
        self.assertIn("天宗论剑", {row["name"] for row in scan(obj, self.data)["actions"]})
        obj["playerModel"]["tournament_component"] = {"participation_by_group": {
            3: {"edition_key": calendar.time(date(6, 1))},
        }}
        rows = scan(obj, self.data)
        self.assertIn({"name": "天宗论剑", "info": "本届已参赛"}, rows["completed"])

    def test_festival_cutoff_completion_and_buff_from_save(self):
        obj = save(1, 14)
        self.assertEqual(scan(obj, self.data)["actions"][0]["days"], 1)
        obj["currentGameTime"] = date(1, 15)
        self.assertEqual(scan(obj, self.data)["actions"][0]["name"], "元宵")
        fest = obj["playerModel"]["homestead"]["topic"]["fest"]
        fest["cur"] = {"id": "FEST_LANTERN", "year": 1, "done": True}
        self.assertNotIn("元宵", {item["name"] for item in scan(obj, self.data)["actions"]})
        fest.clear()
        fest["done"] = ["FEST_LANTERN@1"]
        fest["house"] = {"topic": "FEST_MIDAUTUMN", "until": 20, "mult": 1300}
        rows = scan(obj, self.data)
        self.assertEqual(rows["completed"][0]["name"], "元宵")
        self.assertEqual(rows["reminders"][0]["topic"], "中秋")
        self.assertIn("剩 6 天", rows["reminders"][0]["info"])

    def test_character_scope(self):
        obj = save(2, 28)
        player = obj["playerModel"]
        player["entityId"] = "first"
        profile = scan(obj, self.data)["profile"]
        self.assertNotEqual(profile, "first")
        obj["currentGameTime"] = date(3, 1)
        self.assertEqual(scan(obj, self.data)["profile"], profile)
        player["entityId"] = "second"
        self.assertNotEqual(scan(obj, self.data)["profile"], profile)

    def test_commission_refresh_uses_month_boundary(self):
        obj = save(2, 28)
        player = obj["playerModel"]
        force_id, force = next((key, force) for key, force in self.data["commission"].items()
                               if force["type"] == 1 and force["pool"])
        player["questComponent"]["commission_task_component"] = {"force_records": {
            force_id: {"refresh_time": date(2, 1), "task_ids": [next(iter(force["pool"]))]},
        }}
        rows = scan(obj, self.data)
        town = next(item for item in rows["actions"] if item["target"] == "reputation")
        self.assertIn("距下月 1 天", town["info"])
        self.assertEqual(town["refresh_in"], 1)
        obj["currentGameTime"] = date(3, 1)
        town = next(item for item in scan(obj, self.data)["actions"] if item["target"] == "reputation")
        self.assertIn("已到刷新期", town["info"])
        self.assertIsNone(town["refresh_in"])
        self.assertNotIn("可接", town["info"])

    def test_new_config_row_flows_through_build_and_scan(self):
        months = [{"id": int(key), "dayCnt": days} for key, days in self.data["month_days"].items()]
        tables = {"tbgametimemonth": months,
                  "tbgametimeunit": [{}] * self.data["unit_count"],
                  "tbconstants.housing": [{"HOME_FEST_DAYS": 4}],
                  "tbhometopic": []}
        obj = save(9, 12)
        self.assertEqual(scan(obj, build(tables))["actions"], [])
        tables["tbhometopic"].append({
            "id": "TEST_FEST", "name": "新节日", "kind": 1, "month": 9, "day": 12,
        })
        self.assertEqual(scan(obj, build(tables))["actions"][0]["name"], "新节日")

    def test_last_day_comes_before_other_open_windows(self):
        data = deepcopy(self.data)
        for activity in data["activities"]:
            if activity["name"] == "天雍拍卖会":
                activity["cron_schedule"] = "1 1 1 *"
                activity["duration_days"] = 1
        self.assertEqual(scan(save(1, 1), data)["actions"][0]["name"], "天雍拍卖会")

    def test_unknown_condition_fails_closed(self):
        data = deepcopy(self.data)
        for activity in data["activities"]:
            activity["open_condition"] = {"func": ["unknown", {}]}
        rows = scan(save(12, 3), data)
        self.assertEqual(rows["actions"], [])
        self.assertTrue(any("准入条件待识别" in note for note in rows["warnings"]))


if __name__ == "__main__":
    unittest.main()
