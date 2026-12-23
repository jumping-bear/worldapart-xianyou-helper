"""只读开发摘要。py -3.12 tools/context.py [模块名]"""
import argparse
import ast
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
MODULES = ROOT / "app" / "modules"


def git(*args):
    result = subprocess.run(
        ["git", "--no-optional-locks", "-c", "core.quotepath=false", *args],
        cwd=ROOT, capture_output=True, encoding="utf-8", errors="replace",
    )
    return result.stdout.rstrip() if result.returncode == 0 else ""


def module_info(folder):
    source = (folder / "__init__.py").read_text(encoding="utf-8-sig")
    values = {}
    for node in ast.parse(source).body:
        if not isinstance(node, ast.Assign):
            continue
        target = node.targets[0]
        if isinstance(target, ast.Name):
            values[target.id] = node.value
        elif isinstance(target, ast.Tuple) and isinstance(node.value, ast.Tuple):
            for name, value in zip(target.elts, node.value.elts):
                if isinstance(name, ast.Name):
                    values[name.id] = value
    return {name: node.value for name, node in values.items() if isinstance(node, ast.Constant)}


def main():
    modules = {folder.name: folder for folder in MODULES.iterdir()
               if (folder / "__init__.py").is_file()}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("module", nargs="?", choices=sorted(modules))
    args = parser.parse_args()
    branch = git("branch", "--show-current") or "HEAD"
    print(ROOT)
    print(branch, git("log", "-1", "--format=%h %s")[:100])
    counts = git("rev-list", "--left-right", "--count", "main...HEAD").split()
    if len(counts) == 2:
        print(f"本地 main {git('rev-parse', '--short', 'main')} · 落后 {counts[0]} / 领先 {counts[1]}")
    changed = git("status", "--porcelain", "--untracked-files=normal").splitlines()
    print(f"工作树 {len(changed)} 项变化 · {len(modules)} 个模块")
    if args.module:
        folder = modules[args.module]
        info = module_info(folder)
        print(folder.relative_to(ROOT), info.get("LABEL", ""), "SCHEMA", info.get("SCHEMA", "待核"))
        print(" ".join(sorted(p.name for p in folder.iterdir() if p.is_file())))
        snapshot = info.get("SNAPSHOT")
        if snapshot:
            tracked = git("ls-files", "--", snapshot)
            status = "已跟踪" if tracked else "未跟踪"
            print(snapshot, status if (ROOT / snapshot).is_file() else "缺失")
        prefix = folder.relative_to(ROOT).as_posix() + "/"
        related = [line for line in changed if prefix in line or (snapshot and snapshot in line)]
        changed = related + [line for line in changed if "app/modules/" not in line and line not in related]
    else:
        print(" ".join(sorted(modules)))
    for line in changed[:8]:
        print(line)
    if len(changed) > 8:
        print(f"另有 {len(changed)-8} 项，详见 git status -sb")


if __name__ == "__main__":
    main()
