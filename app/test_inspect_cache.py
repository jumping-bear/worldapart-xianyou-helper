# -*- coding: utf-8 -*-
"""inspect_game 清单 stat 签名缓存测试：命中不重扫、返回拷贝隔离、文件变动立即失效。"""
import json
import os

import meta_update


def test_inspect_game_stat_signature_cache(tmp_path, monkeypatch):
    root = tmp_path / "WorldApart_Data" / "StreamingAssets" / "yoo" / "DefaultPackage"
    root.mkdir(parents=True)
    (root / "DefaultPackage_v1.json").write_text("{}", encoding="utf-8")

    calls = []

    def fake_uncached(game_dir):
        calls.append(game_dir)
        return {"fingerprint": "raw-fp", "source": {"version": len(calls)}, "root": str(root)}

    monkeypatch.setattr(meta_update, "_inspect_game_uncached", fake_uncached)
    monkeypatch.setattr(meta_update, "_inspect_cache", {})

    a = meta_update.inspect_game(str(tmp_path))
    assert len(calls) == 1
    # 调用方原地改写顶层 fingerprint 不能污染缓存
    a["fingerprint"] = "caller-modified"
    b = meta_update.inspect_game(str(tmp_path))
    assert len(calls) == 1 and b["fingerprint"] == "raw-fp"

    # 新增一份清单文件 -> 签名变化 -> 立即重扫
    (root / "DefaultPackage_v2.json").write_text("{}", encoding="utf-8")
    c = meta_update.inspect_game(str(tmp_path))
    assert len(calls) == 2 and c["source"]["version"] == 2

    # 已有清单 mtime/size 变化 -> 也立即重扫
    target = root / "DefaultPackage_v2.json"
    st = target.stat()
    os.utime(target, ns=(st.st_atime_ns, st.st_mtime_ns + 5_000_000_000))
    meta_update.inspect_game(str(tmp_path))
    assert len(calls) == 3
