# -*- coding: utf-8 -*-
"""议事厅离线测试：历法窗口与 HallFestCalendar.At 重叠/跨年口径、存档字段、攻略配置与视图渲染。"""
import json
import shutil
import subprocess

import pytest

import importlib

B = importlib.import_module("app.modules.hall.build")
S = importlib.import_module("app.modules.hall.scan")


def _topic(tid, name, month, day, days, play=1, **extra):
    row = {
        "id": tid, "kind": 1, "name": {"zh-Hans": name}, "theme": {"zh-Hans": "话题：" + name},
        "month": month, "day": day,
        "days": days, "play": play, "playName": {"zh-Hans": "玩法"},
        "hbSmall": 888, "hbBig": 8888, "hbTiers": [500, 5000],
        "npcExpPercent": 15, "wisdom": [1, 2], "agreeFavor": 10, "debateRounds": 2,
        "houseBuff": {"zh-Hans": "团圆"}, "houseDays": 30, "houseMult": 1300,
    }
    row.update(extra)
    return row


def _tables():
    return {
        "tbhometopic": [
            _topic("FEST_NEWYEAR", "春节", 1, 1, 0, 1, hbTiers=[500, 5000]),
            _topic("FEST_LANTERN", "元宵", 1, 15, 0, 2),
            _topic("FEST_KITE", "清明", 3, 5, 0, 3),
            _topic("FEST_DEBATE", "端午", 5, 5, 0, 4, agreeFavor=10),
            _topic("FEST_MID", "中秋", 8, 15, 0, 5),
            {"id": "OTHER_KIND", "kind": 2, "name": "非节日", "month": 2, "day": 2},
        ],
        "tbhomefestline": [
            {"topic": "FEST_LANTERN", "kind": 2, "npc": 1001,
             "text": {"zh-Hans": "谜面<b>一</b>"}, "answer": {"zh-Hans": "茶"},
             "alts": {"zh-Hans": "茶叶、新茶"}, "hint": {"zh-Hans": "提示一"}},
            {"topic": "FEST_LANTERN", "kind": 2, "npc": 9999,
             "text": {"zh-Hans": "谜面二"}, "answer": {"zh-Hans": "月"},
             "alts": {"zh-Hans": ""}, "hint": {"zh-Hans": ""}},
            {"topic": "FEST_MID", "kind": 7, "npc": 1001,
             "text": {"zh-Hans": "上联"}, "answer": {"zh-Hans": "下联一"},
             "answer2": {"zh-Hans": "下联二"}},
        ],
        "tbconstants": [{
            "HOME_FEST_DAYS": 15, "HOME_FEST_TRIES": 3,
            "HOME_FEST_GRADE_FAVOR": [0, 2, 5, 10],
            "HOME_FEST_HB_FAVOR": [1, 5, 10], "HOME_FEST_DB_BOTH_FAVOR": 5,
        }],
        "tbstrconfig": [{
            "HOME_NAME_HALL": "议事厅",
            "HOME_HB_STEP_1": "选人", "HOME_HB_STEP_1_TIP": "点头像",
            "HOME_HB_STEP_3": "拆红包", "HOME_HB_STEP_3_TIP": "{0} 起算厚 {1} {2}",
            "HOME_FEST_GAIN_HB": "好感 +{0}/{1}/{2}，满 {3}/{4} 灵石",
            "HOME_FEST_GAIN_RD": "修为 +{0}%，好感 +{1}",
            "HOME_FEST_GAIN_KT": "悟性 +{0}/+{1}，好感 +{2}",
            "HOME_FEST_GAIN_DB": "同好 +{0}，全席 +{1}",
            "HOME_FEST_GAIN_CP": "「{0}」{1} 日 ×{2}，好感 +{3}",
        }],
        "tbgametimemonth": [{"id": m, "dayCnt": 30} for m in range(1, 13)],
        "tbnpcbasecfg": [{"id": 1001, "npcName": "柳婵"}],
        "tbspace": [{"id": 700, "spaceName": "议事厅"}],
        "tbhomebuilding": [{"space": 700, "building": 8801}],
    }


def _meta():
    return B.build(_tables())


def _obj(y, m, d, fest=None, levels=None):
    return {
        "currentGameTime": {"year": y, "month": m, "day": d},
        "playerModel": {"homestead": {
            "topic": {"fest": fest or {}}, "levels": levels or {},
        }},
    }


def _by_id(result, tid):
    return next(row for row in result["topics"] if row["id"] == tid)


def test_build_derives_and_hides_unnamed_npc():
    meta = _meta()
    assert meta["schema"] == 2 and meta["default_days"] == 15
    assert meta["month_days"] == [30] * 12 and meta["hall_building"] == 8801
    assert len(meta["topics"]) == 5  # kind != 1 被过滤
    ny = _by_id(meta, "FEST_NEWYEAR")
    assert ny["days"] == 15 and ny["gain"] == "好感 +1/5/10，满 500/5000 灵石"
    # 模板参数不足时步骤提示留空，不暴露 {n} 占位符
    step3 = [s for s in ny["steps"] if s["title"] == "拆红包"][0]
    assert step3["tip"] == ""
    rd = _by_id(meta, "FEST_LANTERN")["guide"]
    assert rd["items"][0]["alts"] == ["茶叶", "新茶"]
    assert rd["items"][0]["npc"] == "柳婵"
    assert rd["items"][1]["npc"] == ""  # 未知名 NPC 不输出编号


def test_scan_calendar_and_done_and_fields():
    meta = _meta()
    fest = {
        "done": ["FEST_NEWYEAR@2026"],
        "cur": {"topicId": "FEST_LANTERN", "done": True, "participants": [1001, 9999],
                "summary": "本轮摘要"},
        "pendingRewards": {"FEST_MID@2026": {"450001": 3, "450002": 2}},
        "pendingKiteWisdom": {"1001": 2, "9999": 1, "1002": 0},
        "house": {"topic": "FEST_MID", "until": 10 ** 6, "mult": 1300},
    }
    obj = _obj(2026, 1, 16, fest, {8801: 4})  # day_index = (2026-1)*360 + 15
    res = S.scan(obj, meta)
    ny = _by_id(res, "FEST_NEWYEAR")
    # 春节名义窗口 1/1..1/15，1/16 元宵活动期（非 done 优先判定由元宵接管）
    assert ny["status"] == "done" and not ny["active"]
    rd = _by_id(res, "FEST_LANTERN")
    assert rd["active"] and rd["days_left"] == 14 and rd["cur"]["participant_count"] == 2
    assert rd["cur"]["participants"] == ["柳婵"] and rd["cur"]["summary"] == "本轮摘要"
    assert res["house"]["name"] == "团圆" and res["house"]["mult"] == 1.3
    assert res["hall_level"] == 4
    assert res["pending"]["items"] == 5 and res["pending"]["groups"] == 1
    assert res["pending"]["kite_wisdom_total"] == 3 and res["pending"]["kite_wisdom_count"] == 2
    kite = _by_id(res, "FEST_KITE")
    assert kite["reminders"][0]["type"] == "kite_wisdom"
    # 全局 pendingRewards 不再错误挂到非对联节日卡片上
    assert "reminders" not in _by_id(res, "FEST_MID")
    for row in res["topics"]:
        assert not any(k in row for k in ("_idx", "_start", "_span_days", "start", "end", "nominal_end"))
        assert "#" not in json.dumps(row.get("cur") or {}, ensure_ascii=False)


def test_scan_overlap_short_festival_recovers_not_permanent_cut():
    # A: 1/1 持续 20 天；B: 1/5 持续 3 天（嵌套在 A 内，1/5..1/7 由 B 胜出）
    topics = [
        {"id": "A", "name": "长节", "month": 1, "day": 1, "days": 20, "play": 1},
        {"id": "B", "name": "短节", "month": 1, "day": 5, "days": 3, "play": 2},
    ]
    meta = {"topics": topics, "month_days": [30] * 12, "default_days": 15, "npcs": {}}
    # 1/6：B 胜出，days_left = B 名义结束(1/8 零点) - 1/6 = 2
    r6 = S.scan(_obj(2026, 1, 6), meta)
    a6, b6 = _by_id(r6, "A"), _by_id(r6, "B")
    assert b6["active"] and b6["days_left"] == 2 and not a6["active"]
    # B 名义窗口内被覆盖 3 天，有效可玩 = 20 - 3 = 17（不是永久截断到 4 天）
    assert b6["effective_days"] == 3 and a6["effective_days"] == 17
    # 1/8：短节 B 已结束，长节 A 恢复生效，days_left 按 A 名义结束 = 20 - 7 = 13
    r8 = S.scan(_obj(2026, 1, 8), meta)
    a8, b8 = _by_id(r8, "A"), _by_id(r8, "B")
    assert a8["active"] and a8["days_left"] == 13 and not b8["active"]
    # 1/2（B 尚未开始）：A 处于活动期
    r2 = S.scan(_obj(2026, 1, 2), meta)
    assert _by_id(r2, "A")["active"] and _by_id(r2, "A")["days_left"] == 19


def test_scan_cross_year_window_like_game_at():
    # 12/28 开始持续 10 天 -> 到次年 1/7（结束日 1/7 零点，最后可玩 1/6）
    meta = {"topics": [{"id": "W", "name": "冬节", "month": 12, "day": 28, "days": 10}],
            "month_days": [30] * 12, "default_days": 15, "npcs": {}}
    r = S.scan(_obj(2027, 1, 2), meta)  # 1/2 偏移 1，窗口剩 (360+7) - (360+1) = 6 天
    w = _by_id(r, "W")
    assert w["active"] and w["days_left"] == 6 and w["status"] == "active"
    # 上一届 done 键年份为起始年 2026
    r_done = S.scan(_obj(2027, 1, 2, {"done": ["W@2026"]}), meta)
    wd = _by_id(r_done, "W")
    assert wd["active"] and wd["status"] == "done"
    # 次年窗口结束后不再 active，倒计时指向 2027-12-28
    r_after = S.scan(_obj(2027, 1, 8), meta)
    wa = _by_id(r_after, "W")
    # 元旦后距今年 12/28 下次窗口更近，归入 upcoming 并给出距下次天数
    assert not wa["active"] and wa["status"] == "upcoming" and wa["days_until"] > 0 and not wa["next_year"]


def test_scan_missing_game_date_and_unknown_cur():
    meta = _meta()
    res = S.scan({"playerModel": {"homestead": {"topic": {"fest": {
        "cur": {"topicId": "UNKNOWN_TOPIC", "done": False}}}}}}, meta)
    assert res["game"] is None and all(r["status"] == "unknown" for r in res["topics"])
    assert res["current"] is None and res["warnings"]
    assert any("不在配置" in w for w in res["warnings"])


def test_summary_and_empty_meta():
    meta = _meta()
    rows = S.scan(_obj(2026, 1, 2), meta)
    text = S.summary({"rows": rows})
    assert "议事厅" in text and "春节" in text and "活动期还剩 14 日" in text
    done_rows = S.scan(_obj(2026, 1, 2, {"done": ["FEST_NEWYEAR@2026"]}), meta)
    text2 = S.summary({"rows": done_rows})
    assert "（已过节）" in text2 and "活动期还剩" not in text2.split("当前")[1]


def _render_js(rows_result, lang="zh"):
    node = shutil.which("node")
    if not node:
        pytest.skip("node unavailable")
    script = r"""
const fs=require('fs'),vm=require('vm');
const payload=JSON.parse(process.argv[1]);
let html='';
const box={innerHTML:'',querySelectorAll:()=>[]};
Object.assign(global,{
  window:{XY_LANG:payload.lang},DATA:{modules:{hall:{rows:payload.rows,src:'t'}}},
  store:{get:(k,d)=>d,set:()=>{}},$:(id)=>id==='hall'?box:null,
  esc:(v)=>String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),
  sourceHtml:()=>'<div class="source"></div>',
});
vm.runInThisContext(fs.readFileSync(process.argv[2],'utf8'));
window.PROGRESS_VIEWS.hall();
process.stdout.write(box.innerHTML);
"""
    import pathlib
    js_path = str(pathlib.Path(__file__).with_name("view.js"))
    proc = subprocess.run(
        [node, "-e", script, json.dumps({"rows": rows_result, "lang": lang}, ensure_ascii=False), js_path],
        capture_output=True, text=True, encoding="utf-8", timeout=30, check=True,
    )
    return proc.stdout


def test_view_renders_steps_theme_and_clean_raw_loc():
    meta = _meta()
    rows = S.scan(_obj(2026, 1, 2), meta)
    html = _render_js(rows, "zh")
    assert "--hall-cols:5" in html and "话题参考" in html
    # 默认选中当前节日春节，步骤来自快照 steps
    assert "选人" in html and "点头像" in html
    # raw 区域不包 UI 降级文案与「等」后缀
    import re
    raws = re.findall(r'<span[^>]*data-loc="raw"[^>]*>(.*?)</span>', html, re.S)
    for val in raws:
        assert val not in ("无", "未识别节日", "Unknown festival", "None")
        assert not val.endswith(" 等")
    # 无洞府加成时“无”不带 raw 属性
    assert '<div class="v hall-muted">无</div>' in html

    # 加 6 行配置时卡片列数随数据变化；无游戏日期时不误报“未读取到配置”
    extra_rows = S.scan(_obj(0, 0, 0), {"topics": meta["topics"] + [
        {"id": "FEST_EXTRA", "name": "新节", "month": 11, "day": 1, "days": 5}],
        "month_days": meta["month_days"], "default_days": 15, "npcs": {}})
    assert "节日倒计时待计算" in _render_js(extra_rows, "zh")
    html6 = _render_js(extra_rows, "en")
    assert "--hall-cols:6" in html6 and "Festival countdown unavailable" in html6
