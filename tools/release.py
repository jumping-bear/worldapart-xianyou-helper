# -*- coding: utf-8 -*-
"""发布流程：版本一致性检查、页面生成、打包、工坊 vdf 生成。

用法：
    python tools/release.py --check      # 只读预检（并行开发自检用）
    python tools/release.py --dry-run    # 生成页面与 vdf 到 tmp/release-preview，不打包
    python tools/release.py              # 正式发布（不含 Steam 上传，上传仍需人工）

约定：
    * 版本号唯一来源是 app/version.py；
    * 快照是源文件，发布不重新解包、不访问游戏目录；
    * 页面只写 仙友助手/，根目录产物仅用于开发预览；
    * 失败一律在写入前拦下（先检查后写入），覆盖式写入都走临时文件 + 原子替换。
"""
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RELEASE_DIR = os.path.join(ROOT, "release")
APP_DIR = os.path.join(ROOT, "仙友助手")
WORKSHOP_DIR = os.path.join(ROOT, "workshop_release")
DIST_DIR = os.path.join(ROOT, "dist")
CONFIG = os.path.join(ROOT, "config.json")
LOCK = os.path.join(ROOT, ".release.lock")
DESC_LIMIT = 8000


def _version():
    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)
    from app.version import VERSION
    return VERSION


def _read(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return f.read()
    except OSError:
        return ""


def _write_atomic(path, text):
    tmp = path + ".%s.tmp" % os.getpid()
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def _first_line(path):
    return (_read(path).splitlines() or [""])[0].strip()


def _vdf(value):
    """VDF 字符串：保留真实换行和单反斜杠。

    SteamCMD 的 KeyValues 不会把 `\\n` 还原成换行，也不会把 `\\\\` 还原成
    单反斜杠；JSON 式转义会让工坊页面显示一堆字面量 `\\n` 和双反斜杠。
    双引号不认 `\\"`，一律换成单引号，避免解析到一半截断。
    """
    return str(value).replace('"', "'")


def _slash(path):
    """SteamCMD 对反斜杠敏感，路径统一用正斜杠，免去双重转义。"""
    return os.path.abspath(path).replace("\\", "/")


def _has_decrypted_dir():
    try:
        with open(CONFIG, encoding="utf-8-sig") as f:
            cfg = json.load(f)
    except Exception:
        return False
    path = str(cfg.get("decrypted_dir") or "")
    return bool(path) and os.path.isdir(path)


def preflight(version):
    """返回 (错误, 待办)：错误阻断发布，待办是发布人需要补齐的文案。"""
    errors, todos = [], []
    if not re.match(r"^\d+\.\d+\.\d+$", version):
        errors.append("app/version.py 的 VERSION 不是 x.y.z：%s" % version)

    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)
    from tools import packaging
    _datas, problems, notes = packaging.check(ROOT)
    errors.extend(problems)
    todos.extend(note for note in notes if not note.startswith("打包期"))
    readme = os.path.join(APP_DIR, "使用说明.txt")
    expect = "不问凡尘 · 仙友助手 v%s" % version
    if not os.path.isfile(readme):
        errors.append("缺少 仙友助手/使用说明.txt")
    elif _first_line(readme) != expect:
        todos.append("使用说明首行待更新为「%s」（发布时会自动改写）" % expect)

    for name in ("工坊描述.txt", "工坊描述_en.txt"):
        path = os.path.join(WORKSHOP_DIR, name)
        text = _read(path)
        if not text:
            errors.append("缺少 workshop_release/%s" % name)
            continue
        if "v%s" % version not in text.splitlines()[0]:
            todos.append("%s 首行版本号待更新为 v%s" % (name, version))
        encoded = len(_vdf(text).encode("utf-8"))
        if encoded >= DESC_LIMIT:
            errors.append("%s 转义后 %d 字节，超过 %d 上限" % (name, encoded, DESC_LIMIT))

    changenote = os.path.join(RELEASE_DIR, "changenote.txt")
    if not os.path.isfile(changenote):
        errors.append("缺少 release/changenote.txt")
    elif "v%s" % version not in _first_line(changenote):
        todos.append("release/changenote.txt 仍不是 v%s 的更新说明" % version)

    title = os.path.join(RELEASE_DIR, "title.txt")
    if not _first_line(title):
        errors.append("缺少 release/title.txt（工坊标题的一句话摘要）")

    if not os.path.isfile(os.path.join(RELEASE_DIR, "workshop.vdf.tpl")):
        errors.append("缺少 release/workshop.vdf.tpl")
    if not os.path.isfile(os.path.join(WORKSHOP_DIR, "preview.png")):
        errors.append("缺少 workshop_release/preview.png")

    # 运行库目录不入库（.gitignore 排除），从旧发布目录/缓存拷入；缺了会让
    # install.ps1 自检失败，安装后插件跑不起来，这里作为阻断项强制提醒。
    coreclr = os.path.join(APP_DIR, "安装文件", "dotnet", "coreclr.dll")
    if not os.path.isfile(coreclr):
        errors.append("缺少仙友助手/安装文件/dotnet/coreclr.dll（.NET 运行时，不入库，需手动拷入）")
    unity_libs = glob.glob(os.path.join(APP_DIR, "安装文件", "BepInEx", "unity-libs", "*.zip"))
    if not unity_libs:
        errors.append("缺少仙友助手/安装文件/BepInEx/unity-libs/*.zip（Unity 基础库，不入库，需手动拷入）")

    if not _has_decrypted_dir():
        todos.append("本机未找到可用的解密存档目录，--dry-run 将跳过页面生成")

    try:
        status = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT,
                                capture_output=True, text=True).stdout.strip()
    except Exception:
        status = ""
    if status:
        todos.append("工作区有未提交改动（%d 行），建议先提交基线再发布" % len(status.splitlines()))
    return errors, todos


def generate_pages(out_dir, version):
    if not _has_decrypted_dir():
        return False
    command = [sys.executable, "xianyou_assistant.py", "--once", "--no-browser",
               "--out-dir", out_dir]
    print("生成页面：%s" % out_dir)
    subprocess.run(command, cwd=ROOT, check=True)
    html = os.path.join(out_dir, "仙友助手.html")
    if not os.path.isfile(html):
        raise SystemExit("页面生成失败：%s 不存在" % html)
    html_text = _read(html)
    if "__VER__" in html_text or ("v%s" % version) not in html_text:
        print("提示：页面标题区未注入版本 v%s，请确认 APP_VERSION 替换正常" % version)
    return True


def generate_vdf(target, version, content_dir, keep_listing=False):
    """生成上传配置。

    默认写入英文标题与工坊描述：Steam 工坊的默认语言由脚本更新，中文标题/描述
    是作者在 Steam 后台单独维护的本地化版本，不会被这里覆盖。
    keep_listing=True 时省略 title/description，只更新内容与 changenote。
    """
    template = _read(os.path.join(RELEASE_DIR, "workshop.vdf.tpl"))
    title = _first_line(os.path.join(RELEASE_DIR, "title.txt"))
    changenote = _read(os.path.join(RELEASE_DIR, "changenote.txt")).strip()
    body = (template
            .replace("{{CONTENT}}", _vdf(_slash(content_dir)))
            .replace("{{PREVIEW}}", _vdf(_slash(os.path.join(WORKSHOP_DIR, "preview.png"))))
            .replace("{{CHANGENOTE}}", _vdf(changenote)))
    if keep_listing:
        body = re.sub(r'^\s*"title"\s+"{{TITLE}}"\s*$\n?', '', body, flags=re.M)
        body = re.sub(r'^\s*"description"\s+"{{DESCRIPTION}}"\s*$\n?', '', body, flags=re.M)
        print("生成 vdf：%s（保留线上标题/描述）" % target)
    else:
        description = _read(os.path.join(WORKSHOP_DIR, "工坊描述_en.txt")).strip()
        body = (body.replace("{{TITLE}}", _vdf(title))
                    .replace("{{DESCRIPTION}}", _vdf(description)))
        print("生成 vdf：%s（英文标题/描述：%s）" % (target, title))
    _write_atomic(target, body)
    return title


def write_version_file(version):
    """插件靠 仙友助手/version.json 判断工坊里是否有新版本，必须随包发布。

    同时写入 EXE 大小与 SHA-256：Steam 下载不完整时，插件会拒绝覆盖旧版，
    避免把截断的 EXE 复制过去后整个工具打不开。
    """
    path = os.path.join(APP_DIR, "version.json")
    exe = os.path.join(APP_DIR, "仙友助手.exe")
    payload = {"version": version}
    if os.path.isfile(exe):
        digest = hashlib.sha256()
        with open(exe, "rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        payload["exe_size"] = str(os.path.getsize(exe))
        payload["exe_sha256"] = digest.hexdigest()
    _write_atomic(path, json.dumps(payload, ensure_ascii=False) + "\n")
    print("已生成 仙友助手/version.json（v%s，EXE %s 字节）"
          % (version, payload.get("exe_size", "?")))


def update_readme(version):
    path = os.path.join(APP_DIR, "使用说明.txt")
    lines = _read(path).splitlines()
    if not lines:
        raise SystemExit("使用说明为空")
    lines[0] = "不问凡尘 · 仙友助手 v%s" % version
    _write_atomic(path, "\n".join(lines) + "\n")
    print("使用说明首行已更新为 v%s" % version)


def build_exe():
    staging = os.path.join(DIST_DIR, "staging")
    if os.path.isdir(staging):
        shutil.rmtree(staging)
    command = [sys.executable, "-m", "PyInstaller", "TouchProgress.spec", "--noconfirm",
               "--distpath", staging, "--workpath", os.path.join(ROOT, "build", "staging")]
    print("打包：%s" % " ".join(command[1:]))
    subprocess.run(command, cwd=ROOT, check=True)
    exe = os.path.join(staging, "仙友助手.exe")
    if not os.path.isfile(exe):
        raise SystemExit("打包失败：未生成 %s" % exe)
    shutil.copy2(exe, os.path.join(APP_DIR, "仙友助手.exe"))
    print("已更新 仙友助手/仙友助手.exe")
    return staging


PRIVATE_ARTIFACTS = {"config.json", "仙友助手.html", "仙友助手版本.js", "仙友助手增量.js", "仙友助手-示例.html"}


def clean_private_artifacts():
    """清掉本机路径与个人存档页面，避免随发布包或工坊内容外泄。"""
    for name in PRIVATE_ARTIFACTS:
        path = os.path.join(APP_DIR, name)
        if os.path.isfile(path):
            os.remove(path)
    for path in glob.glob(os.path.join(APP_DIR, "data_*.js")):
        os.remove(path)


def make_zip(staging, version):
    target = os.path.join(staging, "仙友助手v%s.zip" % version)
    files = []
    for base, _dirs, names in os.walk(APP_DIR):
        for name in names:
            if name in PRIVATE_ARTIFACTS or name.endswith(".tmp") or (name.startswith("data_") and name.endswith(".js")):
                continue
            path = os.path.join(base, name)
            files.append((os.path.relpath(path, APP_DIR).replace("\\", "/"), path))
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for relative, path in sorted(files):
            info = zipfile.ZipInfo("仙友助手/" + relative, (2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            with open(path, "rb") as f:
                archive.writestr(info, f.read())
    print("已生成 %s（%d 个文件）" % (target, len(files)))
    return target


def acquire_lock(version):
    if os.path.isfile(LOCK):
        age = time.time() - os.path.getmtime(LOCK)
        if age < 7200:
            raise SystemExit("另一工作区正在发布（锁：%s，%.0f 分钟前）。"
                             "确认无人在发布后可删除该文件再试。" % (LOCK, age / 60))
    _write_atomic(LOCK, json.dumps({"version": version, "time": int(time.time()), "pid": os.getpid()}))
    return LOCK


def release(version, keep_listing=False):
    lock = acquire_lock(version)
    try:
        generate_pages(APP_DIR, version)
        update_readme(version)
        staging = build_exe()
        write_version_file(version)
        archive = make_zip(staging, version)
        clean_private_artifacts()
        generate_vdf(os.path.join(WORKSHOP_DIR, "workshop.vdf"), version, APP_DIR,
                     keep_listing=keep_listing)
        print("发布产物就绪：%s" % archive)
        print("下一步：人工执行 workshop_release\\upload_to_workshop.bat")
    finally:
        try:
            os.remove(lock)
        except OSError:
            pass


def main(argv):
    version = _version()
    errors, todos = preflight(version)
    print("版本：%s" % version)
    for note in todos:
        print("待办：%s" % note)
    for error in errors:
        print("错误：%s" % error)
    if errors:
        print("预检未通过：%d 项阻断问题" % len(errors))
        return 2
    if "--check" in argv:
        if todos:
            print("预检通过（%d 项发布待办需在发布前处理）" % len(todos))
            return 1
        print("预检全部通过")
        return 0
    if "--dry-run" in argv:
        out = os.path.join(ROOT, "tmp", "release-preview")
        os.makedirs(out, exist_ok=True)
        generate_pages(out, version)
        title = generate_vdf(os.path.join(out, "workshop.vdf"), version, APP_DIR)
        print("试运行完成：%s（标题：%s）" % (out, title))
        return 0
    release(version, keep_listing="--keep-listing" in argv)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
