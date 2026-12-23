"""增量输出兼容性与失效回退。"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import common, output


class IncrementalTest(unittest.TestCase):
    def test_delta_and_fallback(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(output, "_last_output", None), \
                patch.object(output, "_plugin_assets", return_value=("", "")), \
                patch.object(common, "OUT_VERSION", str(Path(temp, "仙友助手版本.js"))), \
                patch.object(common, "OUT_HTML", str(Path(temp, "仙友助手.html"))):
            data = {"enabled": ["routine"], "modules": {"routine": {"rows": [], "stamp": 1}}}

            def delta():
                text = Path(temp, "仙友助手增量.js").read_text(encoding="utf-8")
                return json.loads(text.removeprefix("window.XY_PATCH=").rstrip(";"))

            base, changed = output.write_outputs(data)
            self.assertTrue(changed)
            self.assertIsNone(delta())
            self.assertEqual(output.write_outputs(data), (base, False))
            data["modules"]["routine"]["stamp"] = 2
            version, _ = output.write_outputs(data)
            self.assertEqual(delta()["base"], base)
            self.assertEqual(delta()["version"], version)
            self.assertEqual(delta()["modules"], {"routine": {"stamp": 2}})
            data["lang"] = "en"
            output.write_outputs(data)
            self.assertIsNone(delta())
            del data["modules"]["routine"]["rows"]
            output.write_outputs(data)
            self.assertIsNone(delta())
