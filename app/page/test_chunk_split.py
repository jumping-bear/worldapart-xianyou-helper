# -*- coding: utf-8 -*-
"""页签数据分片输出与单文件导出回归测试（离线、写临时目录）。"""
import json
from pathlib import Path
from unittest.mock import patch

from app import common, output
from tools import export_single_html


def test_chunk_split_write_and_single_file_export(tmp_path):
    html_path = tmp_path / "仙友助手.html"
    ver_path = tmp_path / "仙友助手版本.js"
    payload = {
        "enabled": ["routine", "rolebook"],
        "lang": "zh",
        "modules": {
            "routine": {"rows": [{"name": "议事"}], "src": "a", "stamp": 1, "stamp_text": "t1"},
            "rolebook": {"rows": [], "npcs": [{"name": "某NPC", "pad": "x" * 5000}],
                         "src": "a", "stamp": 1, "stamp_text": "t1"},
        },
        "character": {"name": "角色"},
        "warnings": [],
    }
    with patch.object(output, "_last_output", None), \
            patch.object(output, "_last_chunk_strings", {}), \
            patch.object(output, "_plugin_assets", return_value=("", "")), \
            patch.object(common, "OUT_HTML", str(html_path)), \
            patch.object(common, "OUT_VERSION", str(ver_path)):
        version, changed = output.write_outputs(payload)
        assert changed

        html_text = html_path.read_text(encoding="utf-8")
        i = html_text.index("const DATA=") + len("const DATA=")
        inline_data, _ = json.JSONDecoder().raw_decode(html_text[i:])
        # 首屏内嵌里不应带模块数据，只留 src/stamp 桩和 chunkV 版本号
        assert "rows" not in inline_data["modules"]["rolebook"]
        assert inline_data["modules"]["rolebook"]["src"] == "a"
        assert inline_data["chunkV"] == version

        for name in ("data_routine.js", "data_rolebook.js"):
            p = tmp_path / name
            assert p.is_file() and p.stat().st_size > 0
        _k, rb_chunk = export_single_html.read_chunk(tmp_path / "data_rolebook.js")
        assert rb_chunk["v"] == version and rb_chunk["data"]["npcs"][0]["pad"] == "x" * 5000

        # 分片未变时第二次未变写不重写分片文件
        mtime_before = (tmp_path / "data_rolebook.js").stat().st_mtime_ns
        v2, changed2 = output.write_outputs(payload)
        assert not changed2 and v2 == version
        assert (tmp_path / "data_rolebook.js").stat().st_mtime_ns == mtime_before

        # 导出单文件版：内嵌全量模块数据且无 chunkV，不依赖外置文件
        out_path = tmp_path / "single.html"
        with patch("sys.argv", ["export_single_html.py", str(tmp_path), "--out", str(out_path)]):
            assert export_single_html.main() == 0
        single_text = out_path.read_text(encoding="utf-8")
        j = single_text.index("const DATA=") + len("const DATA=")
        single_data, _ = json.JSONDecoder().raw_decode(single_text[j:])
        assert "chunkV" not in single_data
        assert single_data["modules"]["rolebook"]["npcs"][0]["name"] == "某NPC"
        assert single_data["modules"]["routine"]["rows"] == [{"name": "议事"}]
