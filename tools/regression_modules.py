# -*- coding: utf-8 -*-
"""全模块统一回归：契约/空存档、真实存档渲染、覆盖模式双语浏览器与搜索同步验收。

用法：py -3.12 tools/regression_modules.py [--no-browser]
只读游戏目录与解密存档副本；所有页面产物写入 tmp/regression_modules/（git 忽略）。
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import common, i18n, modules as plugins, output  # noqa: E402
from app.overlay import INJECT_JS, _system_scale  # noqa: E402
from app.render import render  # noqa: E402

OUT_ROOT = ROOT / "tmp" / "regression_modules"
OVERLAY_SIZES = ((960, 632), (984, 554))


def _load_snapshot(path):
    with open(path, encoding="utf-8-sig") as fh:
        return json.load(fh)


def check_offline_modules():
    plugins.reload()
    loaded = plugins.all()
    failures, notes, timings = [], [], {}
    expected = [d.name for d in (ROOT / "app" / "modules").iterdir()
                if d.is_dir() and d.name != "__pycache__" and (d / "__init__.py").exists()]
    if len(loaded) != len(expected) or plugins.errors():
        failures.append(f"插件加载数 {len(loaded)}/{len(expected)} 或错误: {plugins.errors()}")
    for key, spec in sorted(loaded.items()):
        snap_path = ROOT / spec.SNAPSHOT if spec.SNAPSHOT else None
        snap = _load_snapshot(snap_path) if snap_path and snap_path.is_file() else {}
        if spec.SNAPSHOT and not (snap_path and snap_path.is_file()):
            failures.append(f"{key}: 缺根快照 {spec.SNAPSHOT}")
        if callable(spec.builtin_ok):
            try:
                if not spec.builtin_ok(snap):
                    failures.append(f"{key}: builtin_ok 对内置快照返回 False")
            except Exception as exc:
                failures.append(f"{key}: builtin_ok 异常 {exc!r}")
        meta_obj = spec.meta({key: snap})
        for label, obj in (("empty_obj", {}), ("minimal_save", {"npcs": {}, "playerModel": {}, "currentGameTime": {}})):
            t0 = time.perf_counter()
            try:
                rows = spec.scan(obj, meta_obj, None)
                json.dumps(rows, ensure_ascii=False)
                timings[f"{key}:{label}"] = round((time.perf_counter() - t0) * 1000, 1)
            except Exception as exc:
                failures.append(f"{key}: {label} scan 异常 {type(exc).__name__}: {exc}")
        try:
            spec.summary({"rows": spec.scan({"npcs": {}, "playerModel": {}}, meta_obj, None)})
        except Exception as exc:
            notes.append(f"{key}: 空存档 summary 提示 {type(exc).__name__}: {str(exc)[:80]}")
    return {"failures": failures, "notes": notes, "scan_ms_max": max(timings.values()) if timings else 0,
            "scan_ms_slowest": sorted(timings.items(), key=lambda kv: -kv[1])[:5]}


def build_payload(ui_lang=None):
    cfg = common.load_cfg()
    dec = cfg.get("decrypted_dir") or ""
    # CI / 无游戏环境：退回内置快照 + 空存档目录，仍可验证模块契约、页面骨架与双语边界。
    if os.environ.get("XIANYOU_REGRESSION_EMPTY") == "1" or not os.path.isdir(dec):
        import tempfile
        dec = tempfile.mkdtemp(prefix="xianyou_empty_save_")
    cfg = dict(cfg, decrypted_dir=dec)
    keys = sorted(plugins.all())
    cfg = dict(cfg, modules={key: True for key in keys})
    if ui_lang:
        cfg["ui_lang"] = ui_lang
    with patch.object(common, "save_cfg", lambda *a, **k: None):
        payload = render(dec, cfg)
    if len(payload.get("enabled") or ()) != len(keys):
        raise RuntimeError("render enabled 模块数不足")
    load_fail = [w for w in (payload.get("warnings") or []) if "功能模块加载失败" in w]
    if load_fail or plugins.errors():
        raise RuntimeError(f"模块加载失败警告: {load_fail} {plugins.errors()}")
    payload["sync_url"] = ""
    return payload


def write_overlay_pages(payload, en_payload=None):
    from app import registry  # noqa: F401  (确保插件已发现)

    scale = _system_scale()
    inject = (INJECT_JS.replace("__HOTKEY__", "F3")
              .replace("__DPI_SCALE__", "%g" % scale)
              .replace("__SIZE_LEVEL__", "2"))
    bridge = "<script>window.pywebview={api:{state:()=>({visible:true})}};</script><script>" + inject + "</script>"
    paths, versions = {}, {}
    old_html, old_ver = common.OUT_HTML, common.OUT_VERSION
    try:
        for lang in ("zh", "en"):
            out_dir = OUT_ROOT / lang
            out_dir.mkdir(parents=True, exist_ok=True)
            src_payload = en_payload if (lang == "en" and en_payload is not None) else payload
            data = dict(src_payload, lang=lang, i18n=i18n.terms(lang))
            with patch.object(common, "OVERLAY_MODE", True), \
                    patch.object(output, "_last_output", None):
                common.set_output_dir(str(out_dir))
                version, _changed = output.write_outputs(data)
            html_path = out_dir / "仙友助手.html"
            text = html_path.read_text(encoding="utf-8")
            marker = "</body>"
            if marker in text:
                text = text.replace(marker, bridge + marker, 1)
            else:
                text += bridge
            overlay_path = out_dir / "overlay.html"
            overlay_path.write_text(text, encoding="utf-8")
            paths[lang] = overlay_path
            versions[lang] = version
    finally:
        common.OUT_HTML, common.OUT_VERSION = old_html, old_ver
    return paths, versions


def _find_chromium():
    base = Path(os.environ.get("LOCALAPPDATA", "")) / "ms-playwright"
    candidates = sorted(base.glob("chromium_headless_shell-*/chrome-headless-shell-win64/chrome-headless-shell.exe"),
                        reverse=True)
    return str(candidates[0]) if candidates else None


def _fit_overlay_viewport(page, target_w, target_h):
    page.set_viewport_size({"width": target_w, "height": target_h})
    page.wait_for_timeout(60)
    for _ in range(3):
        inner = page.evaluate("() => [window.innerWidth, window.innerHeight]")
        dw, dh = target_w - inner[0], target_h - inner[1]
        if abs(dw) <= 3 and abs(dh) <= 3:
            break
        vp = page.viewport_size
        page.set_viewport_size({"width": max(200, vp["width"] + dw), "height": max(200, vp["height"] + dh)})
        page.wait_for_timeout(60)
    return page.evaluate("() => [window.innerWidth, window.innerHeight]")


def run_browser(paths):
    from playwright.sync_api import sync_playwright

    report = {"pageerrors": [], "console_errors": [], "render_failures": [], "overflow": {},
              "first_screen_top": {}, "rule5_hits": {}, "patch_input_failures": {},
              "global_search_sync": {}, "en_untranslated_samples": {}, "viewports": {}}
    chromium = _find_chromium()
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chromium) if chromium else p.chromium.launch()
        for width, height in OVERLAY_SIZES:
            context = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=1.0)
            page = context.new_page()
            errs, cerrs = [], []
            page.on("pageerror", lambda exc: errs.append(str(exc)[:240]))
            page.on("console", lambda msg: cerrs.append(msg.text[:240]) if msg.type == "error" else None)
            page.goto(paths["zh"].as_uri(), wait_until="load")
            page.wait_for_timeout(200)
            actual = _fit_overlay_viewport(page, width, height)
            report["viewports"][f"{width}x{height}"] = actual
            overflow_list = []
            for key in page.evaluate("() => DATA.enabled"):
                page.evaluate("(k) => showTab(k)", key)
                page.wait_for_function("(k) => renderedTabs.has(k)", arg=key, timeout=10000)
                page.wait_for_timeout(10)
                info = page.evaluate("""(k) => {
                    const panel = document.getElementById(k);
                    const text = panel ? (panel.innerText || '') : '';
                    return {
                        rendered: renderedTabs.has(k),
                        htmlLen: panel ? panel.innerHTML.length : 0,
                        textLen: text.length,
                        overflowX: Math.max(0, document.documentElement.scrollWidth - document.documentElement.clientWidth),
                        hashIds: (text.match(/#\\s*-?\\d+/g) || []).slice(0, 3),
                    };
                }""", key)
                if not info["rendered"] or info["htmlLen"] < 10:
                    report["render_failures"].append(f"{width}x{height}:{key}(htmlLen={info['htmlLen']})")
                if info["overflowX"] > 2:
                    overflow_list.append((key, info["overflowX"]))
                if info["hashIds"]:
                    report["rule5_hits"].setdefault(f"{width}x{height}:{key}", info["hashIds"])
            report["overflow"][f"{width}x{height}"] = overflow_list

            # 首屏搜索框 top（规范 8.1 目标 < 632，覆盖模式量取）
            for key in ("pill", "talent", "items"):
                page.evaluate("(k) => showTab(k)", key)
                page.wait_for_function("(k) => renderedTabs.has(k)", arg=key, timeout=10000)
                tops = page.evaluate("""(k) => {
                    const panel = document.getElementById(k);
                    if (!panel) return [];
                    return Array.from(panel.querySelectorAll('input[type="search"],input[type="text"],input:not([type])'))
                        .filter(el => !el.closest('details:not([open])') && el.getBoundingClientRect().width > 0)
                        .map(el => Math.round(el.getBoundingClientRect().top)).slice(0, 2);
                }""", key)
                report["first_screen_top"].setdefault(f"{width}x{height}", {})[key] = tops

            # 增量补丁下搜索输入值/焦点/光标保持 + 全局搜索索引同步（仅 960 基准跑一轮即可）
            if (width, height) == (960, 632):
                for key in page.evaluate("() => DATA.enabled"):
                    page.evaluate("(k) => showTab(k)", key)
                    page.wait_for_function("(k) => renderedTabs.has(k)", arg=key, timeout=10000)
                    res = page.evaluate("""(k) => {
                        const panel = document.getElementById(k);
                        const inputs = Array.from(panel.querySelectorAll('input[type="search"],input[type="text"],input:not([type])'))
                            .filter(el => !el.closest('details:not([open])') && el.getBoundingClientRect().width > 0 && !el.disabled && !el.readOnly);
                        if (!inputs.length) return {skipped: true};
                        const input = inputs[0];
                        const text = (panel.innerText || '').trim();
                        const m = text.match(/[\\u4e00-\\u9fff]/);
                        const q = m ? m[0] : 'a';
                        input.focus();
                        const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
                        setter.call(input, q);
                        input.dispatchEvent(new Event('input', {bubbles: true}));
                        input.focus();
                        if (!panel.contains(document.activeElement)) return {skipped: true, notFocusable: true};
                        try { input.setSelectionRange(q.length, q.length); } catch (e) {}

                        // 全局搜索同步：先建立 searchIndex，再让 applyPatch 触发失效/重建
                        const pickerFilter = document.querySelector('.tab-filter');
                        let beforeResults = 0;
                        if (pickerFilter) {
                            pickerFilter.value = k === 'pill' ? '丹' : '修';
                            pickerFilter.oninput();
                            beforeResults = document.querySelectorAll('#tab-picker .xy-results .xy-link, #tab-picker .xy-results button').length;
                        }
                        let synced = 0;
                        window.addEventListener('xy-synced', () => { synced += 1; }, {once: true});
                        const mod = DATA.modules[k] || {};
                        const field = Object.keys(mod).find(f => !['stamp', 'stamp_text'].includes(f)) || 'stamp';
                        const oldVer = window.PROGRESS_VERSION;
                        const nextVer = oldVer + '-audit';
                        window.PROGRESS_VERSION = nextVer;
                        const ok = applyPatch({
                            base: polledVersion, version: nextVer,
                            modules: {[k]: {[field]: mod[field]}},
                            character: DATA.character, warnings: DATA.warnings || []
                        });
                        const active = document.activeElement;
                        const curInputs = Array.from(panel.querySelectorAll('input[type="search"],input[type="text"],input:not([type])'))
                            .filter(el => !el.closest('details:not([open])') && el.getBoundingClientRect().width > 0);
                        const sameInput = active && curInputs.includes(active);
                        return {
                            ok, value: active && 'value' in active ? active.value : null,
                            expected: q, focusedInPanel: !!sameInput,
                            sel: active && active.selectionStart !== undefined ? active.selectionStart : null,
                            selExpected: q.length, synced,
                            searchWorks: typeof searchResults === 'function' && searchResults('丹') !== undefined,
                            beforeResults
                        };
                    }""", key)
                    if res.get("skipped"):
                        continue
                    if not (res["ok"] and res["value"] == res["expected"] and res["focusedInPanel"]
                            and res["sel"] == res["selExpected"] and res["synced"] >= 1 and res["searchWorks"]):
                        report["patch_input_failures"][key] = res

            # 中文页结束：收集浏览器与渲染错误
            report["pageerrors"].extend([f"{width}x{height}:{e}" for e in errs])
            report["console_errors"].extend([f"{width}x{height}:{e}" for e in cerrs])
            context.close()

        # 英文覆盖页 21 页签渲染 + 非 raw 文本节点中文残留抽样
        context = browser.new_context(viewport={"width": 960, "height": 632}, device_scale_factor=1.0)
        page = context.new_page()
        en_errs = []
        page.on("pageerror", lambda exc: en_errs.append(str(exc)[:240]))
        page.goto(paths["en"].as_uri(), wait_until="load")
        page.wait_for_timeout(200)
        _fit_overlay_viewport(page, 960, 632)
        for key in page.evaluate("() => DATA.enabled"):
            page.evaluate("(k) => showTab(k)", key)
            page.wait_for_function("(k) => renderedTabs.has(k)", arg=key, timeout=10000)
            left = page.evaluate("""(k) => {
                const panel = document.getElementById(k);
                if (!panel) return {rendered: false, samples: []};
                const walker = document.createTreeWalker(panel, NodeFilter.SHOW_TEXT, null);
                const cjk = /[\\u4e00-\\u9fff]/, samples = new Set();
                while (walker.nextNode()) {
                    const node = walker.currentNode;
                    const el = node.parentElement;
                    if (!el || el.closest('[data-loc="raw"]')) continue;
                    if (['SCRIPT', 'STYLE'].includes(el.tagName)) continue;
                    const t = (node.nodeValue || '').trim();
                    if (t && cjk.test(t) && samples.size < 8) samples.add(t.slice(0, 60));
                }
                return {rendered: renderedTabs.has(k), samples: Array.from(samples)};
            }""", key)
            if not left["rendered"]:
                report["render_failures"].append(f"en:{key}")
            if left["samples"]:
                report["en_untranslated_samples"][key] = left["samples"]
        report["pageerrors"].extend([f"en:{e}" for e in en_errs])
        context.close()
        browser.close()
    return report


def run_i18n_audits():
    html = str(OUT_ROOT / "en" / "仙友助手.html")
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    out = {}
    for name in ("i18n_audit.py", "i18n_js_audit.py"):
        proc = subprocess.run([sys.executable, str(ROOT / "tools" / name), html],
                              cwd=str(ROOT), env=env, capture_output=True, text=True, encoding="utf-8")
        lines = (proc.stdout or "").splitlines()
        out[name] = {"returncode": proc.returncode, "head": lines[:2],
                     "stderr": (proc.stderr or "")[:300]}
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    OUT_ROOT.mkdir(parents=True, exist_ok=True)

    print("[1/5] 契约与空存档离线检查…")
    offline = check_offline_modules()
    print("  离线失败数:", len(offline["failures"]), "最慢 scan(ms):", offline["scan_ms_max"])

    print("[2/5] 真实存档全模块 render…")
    payload = build_payload()
    print("  已渲染模块数:", len(payload["modules"]))

    print("[3/5] 生成中英文覆盖模式页面（英文页用真实 en-US 配置）…")
    en_payload = build_payload(ui_lang="en")
    paths, versions = write_overlay_pages(payload, en_payload)
    audits = run_i18n_audits()
    for k, v in audits.items():
        print(" ", k, "exit", v["returncode"], v["head"][:1], v["stderr"][:120])

    browser_report = {} if args.no_browser else run_browser(paths)
    if not args.no_browser:
        print("[4/5] 浏览器覆盖模式与搜索同步结果摘要…")
        print("  渲染失败:", browser_report["render_failures"])
        print("  pageerrors:", browser_report["pageerrors"][:5], "总数", len(browser_report["pageerrors"]))
        print("  console_errors 数:", len(browser_report["console_errors"]), browser_report["console_errors"][:3])
        print("  横向溢出:", browser_report["overflow"])
        print("  首屏搜索框 top:", browser_report["first_screen_top"])
        print("  DOM 内 #数字 命中:", browser_report["rule5_hits"])
        print("  applyPatch 输入保持失败:", browser_report["patch_input_failures"])
        print("  英文非 raw 中文残留模块数:", len(browser_report["en_untranslated_samples"]))
        for k, v in list(browser_report["en_untranslated_samples"].items())[:8]:
            print("   ", k, v[:3])

    report = {"offline": offline, "audits": audits, "browser": browser_report,
              "versions": versions}
    out_json = OUT_ROOT / "report.json"
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    hard_fail = list(offline["failures"]) + list(browser_report.get("render_failures") or [])
    hard_fail += list(browser_report.get("pageerrors") or [])
    # 浏览器 console.error 里包含 renderTab 捕获的模块渲染失败，属于阻断项
    hard_fail += [e for e in browser_report.get("console_errors") or [] if "渲染失败" in e]
    print(f"统一回归报告: {out_json}")
    print("阻断项数量:", len(hard_fail))
    for item in hard_fail[:30]:
        print("  BLOCK:", item)
    return 1 if hard_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
