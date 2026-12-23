# -*- coding: utf-8 -*-
"""增量字段哈希缓存与全局搜索 Top-K 的性能及等价性测试。"""
import copy
import json
import shutil
import subprocess
import time
import types
from pathlib import Path
from unittest.mock import patch

import pytest

from app import common, output
from app.page.search import SEARCH

REPO_ROOT = Path(__file__).resolve().parents[2]


def _reference_output_module():
    source = subprocess.run(
        ["git", "show", "HEAD:app/output.py"], cwd=str(REPO_ROOT),
        check=True, capture_output=True,
    ).stdout.decode("utf-8")
    ref = types.ModuleType("app.output_ref_perf")
    ref.__package__ = "app"
    ref.__file__ = str(REPO_ROOT / "app" / "output.py")
    exec(compile(source, ref.__file__, "exec"), ref.__dict__)
    return ref


def _sample_payload():
    return {
        "enabled": ["routine", "shop"],
        "lang": "zh",
        "character": {"name": "测试", "level": 12},
        "warnings": ["w1"],
        "modules": {
            "routine": {"rows": [{"id": 1, "ok": True}], "stamp": 1, "note": "日常"},
            "shop": {"items": [1, 2, 3], "meta": {"price": 5, "tags": ["a", "b"]}, "title": "商店"},
        },
    }


def test_delta_cache_matches_head_and_counts(tmp_path):
    ref = _reference_output_module()
    patch_text_name = "仙友助手增量.js"
    orig_html, orig_version = common.OUT_HTML, common.OUT_VERSION
    ref_dir = tmp_path / "ref"
    new_dir = tmp_path / "new"
    ref_dir.mkdir()
    new_dir.mkdir()

    try:
        with patch.object(output, "_last_output", None), \
                patch.object(output, "_last_field_cache", {}), \
                patch.object(ref, "_last_output", None), \
                patch.object(output, "_plugin_assets", return_value=("", "")), \
                patch.object(ref, "_plugin_assets", return_value=("", "")):

            def run_pair(payload):
                results = []
                for mod, folder in ((ref, ref_dir), (output, new_dir)):
                    common.set_output_dir(str(folder))
                    version, changed = mod.write_outputs(payload)
                    patch_path = folder / patch_text_name
                    raw = patch_path.read_bytes() if patch_path.exists() else None
                    results.append((version, changed, raw))
                assert results[0] == results[1]
                return results[1]

            p0 = _sample_payload()
            version0, changed0, raw0 = run_pair(p0)
            assert changed0 and raw0 is not None

            # 同内容不同对象引用：跳过写盘，字段哈希全部命中缓存。
            count_dir = tmp_path / "count_new"
            count_dir.mkdir()
            common.set_output_dir(str(count_dir))
            output._last_output = None
            output._last_field_cache.clear()
            output._last_json_cache.clear()
            with patch("json.dumps", wraps=json.dumps) as dumps_first:
                v1, changed1 = output.write_outputs(p0)
            with patch("json.dumps", wraps=json.dumps) as dumps_second:
                v2, changed2 = output.write_outputs(copy.deepcopy(p0))
            assert v1 == v2 == version0 and changed1 and not changed2
            assert dumps_second.call_count < dumps_first.call_count
            assert dumps_second.call_count <= 1
            print("\nfirst write json.dumps calls=%d, unchanged second write calls=%d"
                  % (dumps_first.call_count, dumps_second.call_count))

            # 直接调用 _delta 时，字段级 json.dumps 也应全部复用（仅剩 structure 的 1 次）。
            with patch("json.dumps", wraps=json.dumps) as field_dumps:
                delta_same = output._delta(copy.deepcopy(p0), version0, version0, output._last_output[1][0])
            assert delta_same is not None and delta_same["modules"] == {}
            assert field_dumps.call_count == 1

            # 单模块单字段修改 -> 精确增量。
            p_single = copy.deepcopy(p0)
            p_single["modules"]["routine"]["stamp"] = 2
            run_pair(p_single)
            # 值类型覆盖 list/dict/int/str 的修改。
            p_values = copy.deepcopy(p_single)
            p_values["modules"]["shop"]["items"].append(4)
            p_values["modules"]["shop"]["meta"]["tags"] = ["c"]
            p_values["modules"]["shop"]["title"] = "新商店"
            p_values["modules"]["routine"]["rows"] = [{"id": 2, "extra": {"k": [1, "x"]}}]
            _, _, raw_values = run_pair(p_values)
            patch_values = json.loads(raw_values.decode("utf-8").removeprefix("window.XY_PATCH=").rstrip(";"))
            assert patch_values["modules"]["shop"]["items"] == [1, 2, 3, 4]
            assert "title" in patch_values["modules"]["shop"]

            # 删除字段 / 新增模块键 / 非动态结构变化 -> 回退全量 patch=null。
            p_struct = copy.deepcopy(p_values)
            del p_struct["modules"]["routine"]["rows"]
            p_struct["modules"]["extra"] = {"k": [1, {"a": 2}]}
            _, _, raw_struct = run_pair(p_struct)
            assert json.loads(raw_struct.decode("utf-8").removeprefix("window.XY_PATCH=").rstrip(";")) is None
            p_lang = copy.deepcopy(p_struct)
            p_lang["lang"] = "en"
            run_pair(p_lang)

            # 已移除字段的缓存键会被清理。
            active = {(key, field) for key, row in p_struct["modules"].items() for field in row}
            assert set(output._last_field_cache) == active

            # 基准计时（只打印，不做时间硬断言）。
            big = _sample_payload()
            big["modules"] = {
                "m%d" % m: {"f%d" % f: {"v": [m, f, "文本"], "s": "x" * 40} for f in range(20)}
                for m in range(25)
            }
            run_pair(big)
            ref_inputs = [copy.deepcopy(big) for _ in range(20)]
            new_inputs = [copy.deepcopy(big) for _ in range(20)]
            t0 = time.perf_counter()
            for i, item in enumerate(ref_inputs):
                ref_out = ref._delta(item, "prev", "v%d" % i, "shell")
                ref_last_version = "v%d" % i
            t_ref = time.perf_counter() - t0
            t0 = time.perf_counter()
            for i, item in enumerate(new_inputs):
                out = output._delta(item, "prev", "v%d" % i, "shell")
            t_new = time.perf_counter() - t0
            assert out is not None or ref_out is None
            print("benchmark 20x _delta: ref=%.4fs cached=%.4fs" % (t_ref, t_new))
    finally:
        common.OUT_HTML = orig_html
        common.OUT_VERSION = orig_version


NEW_SEARCH_BLOCK = """  const rank=item=>item.lower===query?0:item.lower.startsWith(query)?1:2;
  const limit=12, ranked=[];
  let total=0;
  for(const item of searchIndex){
    if(!item.lower.includes(query))continue;
    total++;
    const r=rank(item), len=item.name.length;
    let pos=ranked.length;
    while(pos>0){
      const prev=ranked[pos-1];
      if(prev[1]<r||(prev[1]===r&&prev[2]<=len))break;
      pos--;
    }
    if(pos<limit){
      ranked.splice(pos,0,[item,r,len]);
      if(ranked.length>limit)ranked.pop();
    }
  }
  const links=ranked.map(entry=>{const item=entry[0];return entities.button(item.key,item.name,item.name,labels[item.key]);});
  if(total>limit)links.push(`<small>${LANG==='en'?'Refine your search':'输入更多字缩小范围'} · ${limit}/${total}</small>`);"""

OLD_SEARCH_BLOCK = """  const results=searchIndex.filter(item=>item.lower.includes(query));
  const rank=item=>item.lower===query?0:item.lower.startsWith(query)?1:2;
  results.sort((a,b)=>rank(a)-rank(b)||a.name.length-b.name.length);
  const limit=12;
  const links=results.slice(0,limit).map(item=>entities.button(item.key,item.name,item.name,labels[item.key]));
  if(results.length>limit)links.push(`<small>${LANG==='en'?'Refine your search':'输入更多字缩小范围'} · ${limit}/${results.length}</small>`);"""


def test_search_topk_matches_legacy_in_node(tmp_path):
    node = shutil.which("node")
    if not node:
        pytest.skip("node not installed")
    assert "results.sort(" not in SEARCH
    assert NEW_SEARCH_BLOCK in SEARCH
    old_search = SEARCH.replace(NEW_SEARCH_BLOCK, OLD_SEARCH_BLOCK)
    assert "results.sort(" in old_search

    queries = [
        "", "ExactQuery", "exactquery", "EXACTQUERY", "eq_", "EQ_",
        "zxqone", "zxqa12_", "zxqa13_", "zxqa100_", "no_such_token_xyz",
        "仙友", "助手", "仙友助手", "abc", "ABC", "a", "0", "_", "剑",
    ]
    script = """
const DATA = {enabled: ['m1', 'm2'], modules: {m1: {names: []}, m2: {names: []}}};
const labels = {m1: '模块一', m2: 'Module2'};
const entities = {button: (key, name, title, label) =>
  `<button data-k="${key}" data-l="${label}" title="${title}">${name}</button>`};
const LANGS = ['zh', 'en'];
const names = ['ExactQuery', 'exactquery extra', 'xx exactquery yy', '仙友助手', '仙友剑', '助手小剑'];
for (let i = 0; i < 40; i++) names.push('eq_' + String.fromCharCode(97 + (i % 26)) + '_' + String(i).padStart(2, '0'));
for (let i = 0; i < 40; i++) names.push('zz_' + String.fromCharCode(97 + (i % 26)) + String(i).padStart(2, '0') + 'eq_');
names.push('zxqone_item');
for (let i = 0; i < 12; i++) names.push('zxqa12_' + String(i).padStart(2, '0'));
for (let i = 0; i < 13; i++) names.push('zxqa13_' + String(i).padStart(2, '0'));
for (let i = 0; i < 100; i++) names.push('zxqa100_' + String(i).padStart(3, '0'));
for (let i = 0; i < names.length; i++) DATA.modules[i % 2 ? 'm1' : 'm2'].names.push(names[i]);
DATA.modules.m2.names.push('ExactQuery', '仙友助手');

function makeSearch(code, lang) {
  return new Function('DATA', 'entities', 'labels', 'LANG', code + '\\nreturn {searchResults, registerSearch};')(
    DATA, entities, labels, lang);
}
const queries = __QUERIES__;
for (const lang of LANGS) {
  const oldS = makeSearch(__OLD_CODE__, lang);
  const newS = makeSearch(__NEW_CODE__, lang);
  for (const s of [oldS, newS]) {
    s.registerSearch('m1', m => m.names);
    s.registerSearch('m2', m => m.names);
  }
  for (const q of queries) {
    const a = oldS.searchResults(q);
    const b = newS.searchResults(q);
    if (a !== b) {
      console.error('Mismatch for lang=' + lang + ' query=' + JSON.stringify(q));
      console.error('OLD: ' + a);
      console.error('NEW: ' + b);
      process.exit(1);
    }
  }
}
console.log('OK');
""".replace("__QUERIES__", json.dumps(queries, ensure_ascii=False)) \
        .replace("__OLD_CODE__", json.dumps(old_search, ensure_ascii=False)) \
        .replace("__NEW_CODE__", json.dumps(SEARCH, ensure_ascii=False))
    script_path = tmp_path / "search_topk_check.js"
    script_path.write_text(script, encoding="utf-8")
    proc = subprocess.run([node, str(script_path)], capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stdout + "\n" + proc.stderr


def test_canonical_json_fragment_cache_matches_stdlib():
    payload = {
        "modules": {
            "b": {"rows": [{"名": "甲", "v": 1}], "stamp": 12},
            "a": {"rows": [1, 2, {"k": "值"}], "meta": {"x": 1}},
        },
        "lang": "zh",
        "character": {"name": "测试", "layer": 3},
        "warnings": ["提示：甲"],
    }
    expected = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    assert output._canonical_json(payload) == expected  # 首次构建缓存
    clone = copy.deepcopy(payload)
    assert output._canonical_json(clone) == expected  # 新引用同内容命中缓存
    clone["modules"]["b"]["rows"][0]["v"] = 99
    del clone["modules"]["a"]["meta"]
    expected2 = json.dumps(clone, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    assert output._canonical_json(clone) == expected2  # 局部变化 + 失效字段剪枝后仍逐字节一致
