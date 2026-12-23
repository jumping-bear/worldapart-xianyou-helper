import json
import shutil
import subprocess
from pathlib import Path

import pytest


def test_search_inputs_debounce_trusted_only(tmp_path):
    if not shutil.which("node"):
        pytest.skip("node not available")
    root = Path(__file__).resolve().parents[1]
    cases = []
    for mod in ("items", "rolebook", "pill"):
        src = (root / mod / "view.js").read_text(encoding="utf-8")
        start = src.index("function bindDebouncedInput(")
        open_brace = src.index("{", start)
        depth = 0
        for pos in range(open_brace, len(src)):
            if src[pos] == "{":
                depth += 1
            elif src[pos] == "}":
                depth -= 1
                if depth == 0:
                    cases.append({"name": mod, "snippet": src[start:pos + 1]})
                    break

    js = r"""
const vm=require('vm');
const fs=require('fs');
const cases=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
const results={};
for(const {name,snippet} of cases){
  const timers=new Map();
  let nextId=1;
  const ctx={
    Event,
    setTimeout:(fn,ms)=>{const id=nextId++;timers.set(id,{fn,ms});return id;},
    clearTimeout:id=>{timers.delete(id);},
  };
  vm.createContext(ctx);
  vm.runInContext(snippet+';this.bind=bindDebouncedInput;',ctx);
  const input={value:'',tagName:'INPUT'};
  const calls=[];
  ctx.bind(input,e=>{calls.push(e.target.value);});
  // 1) Untrusted programmatic event (isTrusted=false) runs synchronously
  input.value='heal';
  input.oninput(vm.runInContext("new Event('input')",ctx));
  if(calls.length!==1||calls[0]!=='heal')throw new Error(name+': untrusted event not synchronous');
  // 2) Rapid trusted input does not render immediately; last timer reads latest value once
  input.value='a';input.oninput({isTrusted:true,target:input});
  input.value='ab';input.oninput({isTrusted:true,target:input});
  input.value='abc';input.oninput({isTrusted:true,target:input});
  if(calls.length!==1)throw new Error(name+': trusted input ran synchronously');
  const pending=[...timers.entries()];
  if(pending.length!==1)throw new Error(name+': expected 1 pending timer, got '+pending.length);
  if(pending[0][1].ms!==120)throw new Error(name+': debounce delay != 120');
  pending[0][1].fn();
  if(calls.length!==2||calls[1]!=='abc')throw new Error(name+': timer did not run once with latest value');
  results[name]=calls;
}
process.stdout.write(JSON.stringify(results));
"""
    (tmp_path / "cases.json").write_text(json.dumps(cases), encoding="utf-8")
    js_path = tmp_path / "debounce_check.js"
    js_path.write_text(js, encoding="utf-8")
    proc = subprocess.run(
        ["node", str(js_path), str(tmp_path / "cases.json")],
        capture_output=True, text=True, encoding="utf-8", timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    out = json.loads(proc.stdout)
    assert out == {m: ["heal", "abc"] for m in ("items", "rolebook", "pill")}
