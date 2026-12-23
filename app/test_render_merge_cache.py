# -*- coding: utf-8 -*-
"""合并类模块（bedroom 成就跨槽位并集）按槽位摘要落盘缓存的单测。"""
import copy
import os
from types import SimpleNamespace

from app import render


def _fake_spec():
    scans = []

    def fake_scan(obj, meta_obj, prepared):
        scans.append(obj["slot"])
        return [{"cfg": 1, "who": "仙友", "seg": meta_obj["seg"], "target": meta_obj["seg"],
                 "parts": [{"id": sid, "label": "部位", "got": [stage]}]}
                for sid, stage in obj["progress"]]

    def fake_merge(rows_list):
        out = {}
        for rows in rows_list:
            for r in rows:
                item = out.setdefault(r["parts"][0]["id"], set())
                item.update(s for s in r["parts"][0]["got"])
        return sorted((k, tuple(sorted(v))) for k, v in out.items())

    return SimpleNamespace(KEY="bedroom", SCHEMA=23, post=lambda rows, *a: rows,
                           scan=fake_scan, merge=fake_merge, _scans=scans)


def test_merge_summary_cache_survives_restart_and_invalidates(tmp_path, monkeypatch):
    monkeypatch.setenv("XY_CACHE_DIR", str(tmp_path / "cache"))
    render._best_cache.clear()
    spec = _fake_spec()
    meta_obj = {"seg": 3}

    files = [("/fake/s1", 100.0, "orig_s1"), ("/fake/s2", 101.0, "orig_s2"), ("/fake/s3", 102.0, "orig_s3")]
    saves = {"/fake/s1": {"slot": 1, "progress": [(10, 0)]},
             "/fake/s2": {"slot": 2, "progress": [(11, 1)]},
             "/fake/s3": {"slot": 3, "progress": [(12, 2)]}}
    stamps = {"/fake/s1": (100_000_000_000, 500), "/fake/s2": (101_000_000_000, 500),
              "/fake/s3": (102_000_000_000, 500)}
    reads = []
    monkeypatch.setattr(render, "_read_save", lambda p: (reads.append(p) or saves[p]))
    monkeypatch.setattr(render, "_file_stamp", lambda p: stamps[p])

    # 第一遍：无缓存，3 槽全解包扫描
    c1 = render._merge_rows_for_spec("bedroom", spec, files, meta_obj, {"bedroom": {"meta": 1}})
    assert len(reads) == 3 and sorted(spec._scans) == [1, 2, 3]
    expected_merged = spec.merge(copy.deepcopy(c1))

    # 模拟重启：清空内存缓存，磁盘摘要命中 -> 0 次新增读档解包、合并结果完全一致
    render._best_cache.clear()
    c2 = render._merge_rows_for_spec("bedroom", spec, files, meta_obj, {"bedroom": {"meta": 1}})
    assert len(reads) == 3 and len(spec._scans) == 3
    assert spec.merge(c2) == expected_merged

    # 只有 s3 文件 mtime/size 变了 -> 只重扫 s3，其它 2 槽命中磁盘摘要，跨槽位历史段位保留
    render._best_cache.clear()
    stamps["/fake/s3"] = (200_000_000_000, 500)
    files2 = [files[0], files[1], ("/fake/s3", 200.0, "orig_s3")]
    saves["/fake/s3"] = {"slot": 3, "progress": [(12, 2), (13, 0)]}
    c3 = render._merge_rows_for_spec("bedroom", spec, files2, meta_obj, {"bedroom": {"meta": 1}})
    assert reads.count("/fake/s1") == 1 and reads.count("/fake/s2") == 1 and reads.count("/fake/s3") == 2
    merged3 = spec.merge(c3)
    assert (10, (0,)) in merged3 and (13, (0,)) in merged3  # 老槽位与新槽位并集不丢

    # meta 变化（配置更新）即使 mtime 不变也要重算，不能吃到旧口径摘要
    before_reads = len(reads)
    render._best_cache.clear()
    render._merge_rows_for_spec("bedroom", spec, files2, {"seg": 4}, {"bedroom": {"meta": 1}})
    assert len(reads) == before_reads + 3

    # 缓存文件损坏也不抛异常，自动回退重扫并覆盖修复
    cache_dir = os.path.join(str(tmp_path / "cache"), "scan_summary_cache")
    for name in os.listdir(cache_dir):
        if name.endswith(".json"):
            with open(os.path.join(cache_dir, name), "w", encoding="utf-8") as fh:
                fh.write("{broken")
    render._best_cache.clear()
    c4 = render._merge_rows_for_spec("bedroom", spec, files2, {"seg": 4}, {"bedroom": {"meta": 1}})
    assert spec.merge(c4) == merged3
