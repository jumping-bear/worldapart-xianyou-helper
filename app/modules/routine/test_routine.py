from copy import deepcopy
from pathlib import Path
import json
import unittest

from . import build, scan
from .scan import builtin_ok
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

    def test_group_active_not_swallowed_by_higher_priority_preview(self):
        data = deepcopy(self.data)
        first, third = data["activities"][0], data["activities"][2]
        first["cron_schedule"] = "1 1 5 *"
        first["duration_days"] = 30
        first["open_condition"] = None
        third["open_condition"] = None
        for month, day in ((5, 10), (5, 20)):
            rows = scan(save(month, day), data)
            self.assertIn(first["name"], {item["name"] for item in rows["actions"]})
            self.assertNotIn(third["name"], {item["name"] for item in rows["actions"]})

    def test_completed_open_window_label_and_dict_edition_key(self):
        obj = save(12, 3)
        obj["limitedGameplayStates"] = {"1103": {"completedOpenTime": date(12, 1)}}
        rows = scan(obj, self.data)
        self.assertIn({"name": "天雍拍卖会", "info": "本届已完成"}, rows["completed"])
        obj = save(6, 4)
        obj["playerModel"]["tournament_component"] = {"participation_by_group": {
            "3": {"edition_key": date(6, 1)},
        }}
        rows = scan(obj, self.data)
        self.assertIn({"name": "天宗论剑", "info": "本届已参赛"}, rows["completed"])

    def test_malformed_or_missing_save_sections_are_tolerated(self):
        obj = save(2, 10)
        player = obj["playerModel"]
        del player["homestead"]
        obj["limitedGameplayStates"] = ["bad"]
        player["tournament_component"] = {"participation_by_group": {"3": "bad"}}
        player["current_sect_id"] = "1"
        player["questComponent"]["commission_task_component"] = {"force_records": {
            "5": {"refresh_time": {"year": "bad", "month": 2, "day": 1}},
        }}
        rows = scan(obj, self.data)
        self.assertTrue(rows["available"])
        rows = scan({"playerModel": "bad", "currentGameTime": "bad"}, self.data)
        self.assertFalse(rows["available"])

    def test_builtin_ok_requires_complete_schema2_shape(self):
        self.assertTrue(builtin_ok(self.data))
        for key in ("activities", "constants", "tournaments", "layer_realms", "spaces"):
            bad = {**self.data, key: None}
            self.assertFalse(builtin_ok(bad), key)
        self.assertFalse(builtin_ok({**self.data, "missing": 1}))

    def test_current_place_from_save_space(self):
        space_id = next(iter(self.data["spaces"]))
        info = self.data["spaces"][space_id]
        obj = save(1, 10)
        self.assertFalse(scan(obj, self.data)["place"]["known"])
        obj["currentSavedSpaceUuid"] = "u1"
        obj["spaces"] = {"u1": {"spaceId": int(space_id)}}
        place = scan(obj, self.data)["place"]
        self.assertTrue(place["known"])
        self.assertEqual((place["name"], place["region"], place["path"], place["group"]),
                         (info["name"], info["region"], info["path"], int(info["group"])))
        obj["spaces"]["u1"]["spaceId"] = 99999999
        self.assertFalse(scan(obj, self.data)["place"]["known"])

    def test_preview_end_in_supports_missed_window_check(self):
        # 5/20 unit 1 -> 6/1 unit 1 is 12 days; 30-day window closes 42 days from now.
        rows = scan(save(5, 20), self.data)
        tianzong = next(item for item in rows["upcoming"] if item["name"] == "天宗论剑")
        self.assertEqual((tianzong["days"], tianzong["end_in"]), (12, 42))

        rows = scan(save(1, 10), self.data)
        lantern = next(item for item in rows["upcoming"] if item["name"] == "元宵")
        self.assertEqual((lantern["days"], lantern["end_in"]), (5, 20))

    def test_buff_topic_id_fallback_and_kite_alias(self):
        obj = save(8, 20)
        cal = Calendar(self.data["month_days"], self.data["unit_count"])
        today = cal.time(date(8, 20)) // cal.units
        fest = obj["playerModel"]["homestead"]["topic"]["fest"]
        fest["house"] = {"topicId": "FEST_MIDAUTUMN", "until": today + 10, "mult": 1300}
        fest["pendingKiteWisdom"] = {"123": 5}
        reminders = scan(obj, self.data)["reminders"]
        buff = next(row for row in reminders if row["name"] == "飞台派遣增益")
        self.assertEqual(buff["topic"], "中秋")
        self.assertIn("剩 10 天", buff["info"])
        self.assertTrue(any(row["name"] == "纸鸢悟性待结算" for row in reminders))


    def test_festival_overlap_recovery_and_topic_id_done(self):
        import importlib
        sm = importlib.import_module("app.modules.routine.scan")
        cal = Calendar(self.data["month_days"], self.data["unit_count"])
        data = {
            "month_days": self.data["month_days"], "unit_count": self.data["unit_count"],
            "constants": {"HOME_FEST_DAYS": 15}, "preview_alert_days": 20,
            "festivals": [
                {"id": "FEST_A", "name": "长节", "month": 1, "day": 1, "days": 20, "play_name": ""},
                {"id": "FEST_B", "name": "短节", "month": 1, "day": 5, "days": 3, "play_name": ""},
            ],
        }
        # 1/6：B 胜出，剩余按 B 名义结束（1/8 零点）= 2 天，而非截断其它节日
        d6 = date(1, 6)
        today6 = cal.time(d6) // cal.units
        player = {"homestead": {"topic": {"fest": {}}}}
        warnings = set()
        active, _, _, _ = sm._festivals(player, data, cal, cal.time(d6), warnings)
        self.assertEqual(active[0]["name"], "短节")
        self.assertEqual(active[0]["days"], cal.day(1, 1, 5) + 3 - today6)

        # B 结束后 A 恢复生效，剩余按 A 名义结束（1/21 零点），不被短节永久截断
        d8 = date(1, 8)
        today8 = cal.time(d8) // cal.units
        active, _, _, _ = sm._festivals(player, data, cal, cal.time(d8), set())
        self.assertEqual(active[0]["name"], "长节")
        self.assertEqual(active[0]["days"], cal.day(1, 1, 1) + 20 - today8)

        # 存档 cur 用真实字段 topicId（无 year）也可识别本届已完成
        player["homestead"]["topic"]["fest"]["cur"] = {"topicId": "FEST_B", "done": True}
        active, _, _, completed = sm._festivals(player, data, cal, cal.time(d6), set())
        self.assertEqual(active, [])
        self.assertEqual(completed, [{"name": "短节", "info": "本届已完成"}])


def _render_view(rows, lang, extra_modules=None, enabled=None):
    import shutil
    import subprocess
    if not shutil.which("node"):
        import pytest
        pytest.skip("node unavailable")
    script = r"""
const fs=require('fs'),vm=require('vm');
const cfg=JSON.parse(process.argv[1]);
const panel={innerHTML:''};
const input={value:'',valueAsNumber:NaN,validity:{valid:true}};
const output={hidden:true,_t:'',_h:'',
  set textContent(v){this._t=String(v);this._h='';},get textContent(){return this._t;},
  set innerHTML(v){this._h=String(v);this._t='';},get innerHTML(){return this._h;}};
const goal={open:false,isConnected:true,addEventListener:()=>{},querySelector:()=>null};
panel.querySelector=(sel)=>sel==='#rt-days'?input:sel==='#rt-check'?output:sel==='.rt-goal'?goal:null;
const store={get:(k,d)=>d,set:()=>{}};
const esc=v=>String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const modules=Object.assign({routine:{src:'s1',stamp:1,rows:cfg.rows}},cfg.extra||{});
const ctx={window:{XY_LANG:cfg.lang},console,document:{getElementById:()=>panel},store,esc,
  DATA:{lang:cfg.lang,enabled:cfg.enabled||[],modules},
  entities:{profile:()=>'p',home:()=>{},button:(k,name,text)=>`<button type="button" data-entity="${esc(k)}"><span>${esc(text||name)}</span></button>`},
  progressUI:{link:(k,text)=>`<button type="button" class="xy-link"><span>${esc(text)}</span></button>`}};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(cfg.viewPath,'utf8'),ctx);
ctx.window.PROGRESS_VIEWS.routine(ctx.DATA);
input.value='40';input.valueAsNumber=40;if(input.oninput)input.oninput();
process.stdout.write(JSON.stringify({main:panel.innerHTML,plan:output.innerHTML||output.textContent}));
"""
    view_path = str(Path(__file__).with_name("view.js"))
    proc = subprocess.run(
        ["node", "-e", script, json.dumps({
            "lang": lang, "rows": rows, "extra": extra_modules or {},
            "enabled": enabled or [], "viewPath": view_path,
        }, ensure_ascii=False)],
        capture_output=True, text=True, encoding="utf-8", timeout=30, check=True,
    )
    return json.loads(proc.stdout)


def _loc_violations(html):
    import re
    import subprocess
    import tempfile
    from html.parser import HTMLParser
    from app.i18n import EN
    from app.page.translation import TRANSLATION

    class Walker(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.stack = []
            self.nonraw = []
            self.raw_text = []

        def handle_starttag(self, tag, attrs):
            d = dict(attrs)
            prev = self.stack[-1][1] if self.stack else False
            raw = prev or d.get("data-loc") == "raw"
            self.stack.append((tag, raw))
            for key in ("title", "placeholder", "aria-label"):
                if d.get(key):
                    (self.raw_text if raw else self.nonraw).append(d[key])

        def handle_endtag(self, tag):
            for i in range(len(self.stack) - 1, -1, -1):
                if self.stack[i][0] == tag:
                    del self.stack[i:]
                    break

        def handle_data(self, data):
            if data.strip():
                raw = self.stack[-1][1] if self.stack else False
                (self.raw_text if raw else self.nonraw).append(data)

    walker = Walker()
    walker.feed(html)
    strings = sorted(set(walker.nonraw))
    cjk = [s for s in strings if re.search(r"[\u4e00-\u9fff]", s)]
    with tempfile.TemporaryDirectory() as tmp:
        tr_path = Path(tmp) / "tr.js"
        en_path = Path(tmp) / "en.json"
        tr_path.write_text(TRANSLATION, encoding="utf-8")
        en_path.write_text(json.dumps(EN, ensure_ascii=False), encoding="utf-8")
        runner = (
            "global.window={};const fs=require('fs');"
            "const DATA={lang:'en',i18n:JSON.parse(fs.readFileSync(process.argv[2],'utf8'))};"
            "eval(fs.readFileSync(process.argv[1],'utf8'));"
            "const arr=JSON.parse(fs.readFileSync(0,'utf8'));"
            "const out={};for(const s of arr)out[s]=trText(s);"
            "process.stdout.write(JSON.stringify(out));"
        )
        res = subprocess.run(["node", "-e", runner, str(tr_path), str(en_path)],
                             input=json.dumps(strings, ensure_ascii=False),
                             capture_output=True, text=True, encoding="utf-8", timeout=30, check=True)
    tr_map = json.loads(res.stdout)
    changed = {s: t for s, t in tr_map.items() if s != t}
    return cjk, changed, walker.raw_text


def test_view_english_loc_clean_and_config_raw():
    obj = save(2, 28)
    force_id, force = next((key, force) for key, force in RoutineTests.data["commission"].items()
                           if force["type"] == 1 and force["pool"])
    obj["playerModel"]["questComponent"]["commission_task_component"] = {"force_records": {
        force_id: {"refresh_time": date(2, 1), "task_ids": [next(iter(force["pool"]))]},
    }}
    obj["playerModel"]["ainpc_haggle"] = {"cycle_index": 0, "total_used_count": 0}
    obj["playerModel"]["ainpc_chat_reward"] = {"cycle_index": 0, "total_used_count": 0}
    rows = scan(obj, RoutineTests.data)
    extra = {
        "realm": {"src": "s1", "stamp": 1,
                  "next": {"label": "炼气 · 2 层", "exp_need": 100, "exp_have": 40,
                           "materials": [{"id": 501, "name": "丹霞凝魄砂", "owned": 0, "need": 2}]},
                  "materials": [{"id": 501, "name": "丹霞凝魄砂",
                                 "sources": [{"kind": "shop", "label": "天雍·杂货铺"}],
                                 "held": [{"name": "祝鸣珂"}]}],
                  "monsters": {"spawns": [], "rare_spawns": []}},
        "items": {"src": "s1", "stamp": 1},
    }
    rendered = _render_view(rows, "en", extra, ["realm", "items"])
    html = rendered["main"]
    for bad in ("reputationCommission", "距下月", "议价", "仙友Gift", "仙友赠礼", "Held by · 祝鸣珂"):
        assert bad not in html, bad
    assert "Town commissions" in html and "days to next month" in html and "Haggling" in html
    assert "30/30 left" in html and "Held by" in html
    _, _, raw_text = _loc_violations(html)
    for name in ("天雍·杂货铺", "祝鸣珂", "丹霞凝魄砂"):
        assert name in raw_text, name
    for part in (html, rendered["plan"]):
        cjk, changed, _ = _loc_violations(part)
        assert cjk == [] and changed == {}

    empty_render = _render_view({"available": False, "warnings": ["还没有可用存档。"]}, "en")
    assert _loc_violations(empty_render["main"])[:2] == ([], {})

    zh = _render_view(rows, "zh", extra, ["realm", "items"])["main"]
    assert "议价" in zh and "城镇声望委托" in zh and "仙友赠礼" in zh


def test_next_checkpoint_and_same_save_quests():
    rows = {"available": True, "date": {"year": 1, "month": 2, "day": 3},
            "actions": [{"name": "拍卖", "days": 9, "refresh_in": 4}],
            "upcoming": [{"name": "未开启", "locked": True, "days": 1}]}
    quest = {"src": "s1", "stamp": 1, "rows": {"rows": [
        {"id": 2, "name": "采药", "status_key": "doing"},
        {"id": 3, "name": "赴约", "status_key": "submitted"},
        {"id": 4, "name": "内部任务", "system_internal": True, "status_key": "doing"}],
        "deliveries": {"2": {"targets": [{"needs": [
            {"id": 1, "name": "药草", "have": 1, "count": 3}]}]}}}}
    def render():
        return _render_view(rows, "zh", {"quest": quest}, ["quest"])["main"]
    html = render()
    assert 'data-days="4"' in html and "药草 ×2" in html
    assert html.index("赴约") < html.index("采药") and "内部任务" not in html
    quest["stamp"] = 2
    assert "采药" not in render()


if __name__ == "__main__":
    unittest.main()
