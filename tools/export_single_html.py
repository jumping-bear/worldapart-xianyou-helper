# -*- coding: utf-8 -*-
"""把按页签外置 data_*.js 的页面合并成一份可单独拷走的完整 HTML。

用法：py -3.12 tools/export_single_html.py [页面所在目录] [--out 输出文件路径]
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import output  # noqa: E402

PREFIX = "window.__XY_CHUNKS__=window.__XY_CHUNKS__||{};window.__XY_CHUNKS__["


def read_chunk(path):
    text = path.read_text(encoding="utf-8")
    if not text.startswith(PREFIX) or not text.endswith(";\n"):
        raise ValueError(f"不是有效的模块数据文件: {path.name}")
    key_json, rest = text[len(PREFIX):].split("]=", 1)
    key = json.loads(key_json)
    payload = json.loads(rest[:-2])  # 去掉结尾 ";\n"
    return key, payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dir", nargs="?", default=str(ROOT), help="含仙友助手.html 与 data_*.js 的目录")
    parser.add_argument("--out", default="", help="输出单文件 HTML 路径（默认 <目录>/仙友助手单文件版.html）")
    args = parser.parse_args()
    folder = Path(args.dir).resolve()
    html_path = folder / "仙友助手.html"
    text = html_path.read_text(encoding="utf-8")
    i = text.index("const DATA=") + len("const DATA=")
    data, end = json.JSONDecoder().raw_decode(text[i:])
    if not data.get("chunkV"):
        out = Path(args.out).resolve() if args.out else folder / "仙友助手单文件版.html"
        out.write_text(text, encoding="utf-8")
        print(f"原 HTML 已是单文件内嵌版，直接复制到: {out}")
        return 0

    modules = {}
    for path in sorted(folder.glob("data_*.js")):
        key, payload = read_chunk(path)
        modules[key] = payload["data"]
    data["modules"] = modules
    data.pop("chunkV", None)
    out = Path(args.out).resolve() if args.out else folder / "仙友助手单文件版.html"
    version = str(data.get("chunkVersion") or "")
    html = output.build_html(data, version=version, split_chunks=False)
    out.write_text(html, encoding="utf-8")
    print(f"已导出完整单文件 HTML（{out.stat().st_size / 1048576:.1f} MB）: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
