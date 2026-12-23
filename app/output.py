# -*- coding: utf-8 -*-
"""静态页面资源与输出：CSS、HTML 模板、版本哈希与原子写入。"""
import hashlib
import json
import os
import re
from html import escape as _html_escape

from . import common, i18n, registry

from .page.styles import CSS, QUALITY_COLORS, GAMBLE_QUALITY_COLORS, QUALITY_NAMES, SHELL_TOKENS
from .page.template import HTML_TEMPLATE


def _panels(tabs):
    return "".join(
        '<section id="%s" class="panel"></section>' % re.sub(r"[^0-9A-Za-z_-]", "", str(item.get("key") or ""))
        for item in tabs if item.get("key"))


def _plugin_assets():
    return registry.assets_css(), registry.assets_js()


def build_html(payload, version="", split_chunks=False):
    tabs = payload.get("tabs") or [{"key": key} for key in payload.get("enabled") or ()]
    lang = payload.get("lang") or "zh"
    data = dict(payload)
    if split_chunks:
        # 首屏只内嵌小元数据桩，完整模块对象放同目录 data_<key>.js，切到再加载。
        data["modules"] = {
            key: {f: row[f] for f in ("src", "stamp", "stamp_text") if isinstance(row, dict) and f in row}
            for key, row in (payload.get("modules") or {}).items()
        }
        data["chunkV"] = version
    labels = dict(data.get("labels") or {})
    labels_en = dict(data.get("labels_en") or {})
    for item in tabs:
        key = str(item.get("key") or "")
        if key:
            labels.setdefault(key, str(item.get("label") or key))
            labels_en.setdefault(key, str(item.get("label_en") or item.get("label") or key))
    if labels:
        data["labels"] = labels
    data["labels_en"] = labels_en
    data["lang"] = lang
    body = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    body = body.replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    css, js = _plugin_assets()
    console_note = ""
    if common.FROZEN and not common.OVERLAY_MODE:
        console_note = '<div class="notice">%s</div>' % i18n.shell(lang, "notice_web")
    update_error = str(data.get("update_error") or "").strip()
    if update_error:
        console_note = ('<div class="notice" style="border-color:#a05a2c;color:#e0a56a">%s %s</div>'
                        % (_html_escape(i18n.shell(lang, "notice_update_error")),
                           _html_escape(update_error))) + console_note
    if data.get("restart_needed"):
        console_note = ('<div class="notice" style="border-color:#3d6b8c;color:#9cc8e8">%s</div>'
                        % i18n.shell(lang, "notice_restart")) + console_note
    return (HTML_TEMPLATE.replace("__INITIAL__", json.dumps(version))
            .replace("__CSS__", CSS)
            .replace("__PLUGIN_CSS__", css)
            .replace("__PANELS__", _panels(tabs))
            .replace("__CONSOLE_NOTE__", console_note)
            .replace("__TITLE__", i18n.shell(lang, "title"))
            .replace("__HEADING__", i18n.shell(lang, "heading"))
            .replace("__SUB__", i18n.shell(lang, "sub"))
            .replace("__HELP_LABEL__", "Sync and data help" if lang == "en" else "同步与数据说明")
            .replace("__TIP__", i18n.shell(lang, "tip"))
            .replace("__LANG__", "en" if lang == "en" else "zh-CN")
            .replace("__VER__", common.APP_VERSION)
            .replace("__PLUGIN_JS__", js.replace("</script", "<\\/script"))
            .replace("__QUALITY_MAX__", str(len(QUALITY_COLORS) - 1))
            .replace("__GAMBLE_QUALITY_MAX__", str(len(GAMBLE_QUALITY_COLORS) - 1))
            .replace("__QUALITY_NAMES__", json.dumps(list(QUALITY_NAMES), ensure_ascii=False))
            .replace("__DATA__", body))


def _atomic_text(path, text):
    tmp = path + ".%s.tmp" % os.getpid()
    try:
        with open(tmp, "w", encoding="utf-8", newline="") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass


def disk_version():
    try:
        with open(common.OUT_VERSION, encoding="utf-8") as f:
            match = re.search(r'PROGRESS_VERSION="([0-9a-f]{64})"', f.read())
            return match.group(1) if match else ""
    except Exception:
        return ""


# 缓存上一轮字段摘要与字段 JSON 片段，避免每次写页面对整份 15MB 数据重新 sort_keys 序列化。
# 页面跳过版本时回退到完整 HTML。
_last_output = None
_last_field_cache = {}
_last_json_cache = {}
_key_lit_cache = {}


def _key_literal(text):
    cached = _key_lit_cache.get(text)
    if cached is None:
        cached = json.dumps(text, ensure_ascii=False)
        _key_lit_cache[text] = cached
    return cached


def _cached_json_fragment(cache_key, value, active_keys):
    """返回 (键JSON字面量, 值JSON片段)；与字段未变时完整复用缓存，跳过 json.dumps。"""
    active_keys.add(cache_key)
    cached = _last_json_cache.get(cache_key)
    if cached is not None:
        if value is cached[0]:
            return cached[1], cached[2]
        try:
            if (value == cached[0]) is True:
                return cached[1], cached[2]
        except Exception:
            pass
    fragment = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    key_lit = json.dumps(cache_key[-1], ensure_ascii=False)
    _last_json_cache[cache_key] = (value, key_lit, fragment)
    return key_lit, fragment


def _canonical_json(payload):
    """构造与 json.dumps(..., sort_keys=True, separators=(",", ":")) 逐字节相同的字符串。"""
    active_keys = set()
    parts = []
    for top_key in sorted(payload):
        value = payload[top_key]
        if top_key == "modules" and isinstance(value, dict):
            mod_parts = []
            for mod_key in sorted(value):
                row = value[mod_key]
                if isinstance(row, dict):
                    field_parts = []
                    for f_key in sorted(row):
                        k_lit, frag = _cached_json_fragment(("mf", mod_key, f_key), row[f_key], active_keys)
                        field_parts.append(k_lit + ":" + frag)
                    mod_json = "{" + ",".join(field_parts) + "}"
                else:
                    _k, mod_json = _cached_json_fragment(("mv", mod_key), row, active_keys)
                mod_parts.append(_key_literal(mod_key) + ":" + mod_json)
            modules_json = "{" + ",".join(mod_parts) + "}"
            parts.append(_key_literal(top_key) + ":" + modules_json)
        else:
            k_lit, frag = _cached_json_fragment(("top", top_key), value, active_keys)
            parts.append(k_lit + ":" + frag)
    for stale in set(_last_json_cache) - active_keys:
        _last_json_cache.pop(stale, None)
    return "{" + ",".join(parts) + "}"


def _delta(payload, previous, version, shell):
    global _last_output

    def digest(value):
        raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(raw.encode("utf-8")).digest()

    dynamic = {"modules", "character", "warnings"}
    modules = payload.get("modules") or {}
    structure = (shell, digest({k: v for k, v in payload.items() if k not in dynamic}),
                 {key: set(row) for key, row in modules.items()})
    hashes = {}
    active_keys = set()
    for key, row in modules.items():
        for field, value in row.items():
            cache_key = (key, field)
            active_keys.add(cache_key)
            cached = _last_field_cache.get(cache_key)
            signature = None
            if cached is not None:
                try:
                    equal = value == cached[0]
                    if isinstance(equal, bool) and equal:
                        signature = cached[1]
                except Exception:
                    pass
            if signature is None:
                signature = digest(value)
            hashes[cache_key] = signature
            _last_field_cache[cache_key] = (value, signature)
    for stale in set(_last_field_cache) - active_keys:
        _last_field_cache.pop(stale, None)
    last = _last_output
    _last_output = (version, structure, hashes)
    if not last or last[:2] != (previous, structure):
        return None
    changes = {}
    for (key, field), signature in hashes.items():
        if last[2][key, field] != signature:
            changes.setdefault(key, {})[field] = modules[key][field]
    return dict(base=previous, version=version, modules=changes,
                character=payload.get("character"), warnings=payload.get("warnings") or [])


_last_chunk_strings = {}


def write_outputs(payload):
    canonical = _canonical_json(payload)
    css, js = _plugin_assets()
    shell = hashlib.sha256(("\0".join((CSS, css, js, HTML_TEMPLATE, common.APP_VERSION,
                                        str(common.OVERLAY_MODE), str(common.FROZEN)))).encode("utf-8")).hexdigest()
    hasher = hashlib.sha256(canonical.encode("utf-8"))
    hasher.update(b"\0")
    hasher.update(shell.encode("utf-8"))
    version = hasher.hexdigest()
    previous = disk_version()
    changed = version != previous or not os.path.exists(common.OUT_HTML)
    patch = _delta(payload, previous, version, shell) if changed or not _last_output else None
    if changed:
        out_dir = os.path.dirname(common.OUT_HTML)
        modules = payload.get("modules") or {}
        # 先写模块数据分片再换 HTML 和版本号：任何时刻页面读到的分片版本都不落后于补丁版本。
        for key in (payload.get("enabled") or ()):
            if key not in modules:
                continue
            safe_key = re.sub(r"[^0-9A-Za-z_-]", "", str(key))
            chunk_text = ("window.__XY_CHUNKS__=window.__XY_CHUNKS__||{};window.__XY_CHUNKS__["
                          + json.dumps(str(key), ensure_ascii=False) + "]="
                          + json.dumps({"v": version, "data": modules[key]},
                                       ensure_ascii=False, separators=(",", ":")) + ";\n")
            chunk_path = os.path.join(out_dir, "data_%s.js" % safe_key)
            if _last_chunk_strings.get(key) == chunk_text and os.path.exists(chunk_path):
                continue
            _atomic_text(chunk_path, chunk_text)
            _last_chunk_strings[key] = chunk_text
        _atomic_text(common.OUT_HTML, build_html(payload, version, split_chunks=True))
        path = os.path.join(os.path.dirname(common.OUT_VERSION), "仙友助手增量.js")
        try:
            _atomic_text(path, "window.XY_PATCH=" + json.dumps(patch, ensure_ascii=False, separators=(",", ":")) + ";")
        except OSError:
            pass  # 增量是可选优化，旧文件无法通过页面的版本匹配。
        _atomic_text(common.OUT_VERSION, 'window.PROGRESS_VERSION="%s";\n' % version)
    return version, changed


def console_summary(payload):
    from . import registry
    for name in payload.get("enabled", []):
        module = payload["modules"].get(name) or {}
        text = registry.describe(name, module)
        if text:
            print(text)
        print("  来源：%s ｜ %s" % (module.get("src") or "暂无", module.get("stamp_text") or "未知"))
    for warning in payload.get("warnings") or []:
        print("提示：%s" % warning)

