# -*- coding: utf-8 -*-
"""把技能包打成可分发的 zip，并做「解压后自检」。

为什么要自检：这个 zip 是要拷到**别的电脑**上去装的——
装完能不能被识别、reference 链会不会断、脚本会不会编译不过，
都得在打包后验证一遍，而不是打包完就说"好了"。

排除：__pycache__ / *.pyc（编译缓存，跨机器无意义）。
zip 内保留 `cn-culture-video/` 顶层目录 —— 解压后直接把这一整个文件夹
放进技能发现目录即可。

用法: python package_skill.py [--skill-dir <技能目录>] [--out <zip 路径>]
（缺省技能目录 = 本脚本所在目录的上级；缺省输出 = 当前目录下带版本号的 zip。）
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

SKILL_NAME = "cn-culture-video"
# 可选的外部 lint 脚本（本机若装了 skill-creator 才有）；未设置/不存在就跳过，不当错误
LINT = os.environ.get("CN_VIDEO_LINT") or ""


def default_skill_dir():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def skill_version(skill_dir):
    """从 SKILL.md 的版本行取版本号（避免手写默认值随发布过期，见坑 #32）。"""
    try:
        with open(os.path.join(skill_dir, "SKILL.md"), encoding="utf-8") as f:
            head = f.read(4000)
        m = re.search(r"版本\s+(\d+(?:\.\d+)*)", head)
        return m.group(1) if m else "unknown"
    except Exception:
        return "unknown"

SKIP_DIRS = {"__pycache__", ".pytest_cache", ".mypy_cache", ".git"}
SKIP_EXT = (".pyc", ".pyo", ".log", ".tmp")


def collect(root):
    files = []
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in SKIP_DIRS]
        for f in sorted(fn):
            if f.endswith(SKIP_EXT):
                continue
            p = os.path.join(dp, f)
            files.append(p)
    return sorted(files)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skill-dir", default=default_skill_dir(),
                    help="技能包目录（缺省=本脚本上级目录）")
    ap.add_argument("--out", default=None,
                    help="zip 路径（缺省=当前目录下 cn-culture-video-v<版本>.zip）")
    args = ap.parse_args()
    skill_dir = args.skill_dir
    out = args.out or os.path.join(
        os.getcwd(), "cn-culture-video-v%s.zip" % skill_version(skill_dir))

    if not os.path.isdir(skill_dir):
        print("✗ 找不到技能包:", skill_dir)
        return 2
    files = collect(skill_dir)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    if os.path.exists(out):
        os.remove(out)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in files:
            rel = os.path.relpath(p, skill_dir)
            z.write(p, os.path.join(SKILL_NAME, rel))
    size = os.path.getsize(out)
    print("打包完成: %s  (%.1f KB, %d 个文件)" % (out, size / 1024, len(files)))

    # ---- 解压后自检 ----
    tmp = tempfile.mkdtemp(prefix="skillcheck_")
    try:
        with zipfile.ZipFile(out) as z:
            bad = z.testzip()
            if bad:
                print("✗ zip 损坏:", bad)
                return 1
            z.extractall(tmp)
        extracted = os.path.join(tmp, SKILL_NAME)
        n2 = len(collect(extracted))
        print("解压自检: %d 个文件（打包时 %d）" % (n2, len(files)))
        if n2 != len(files):
            print("✗ 文件数不一致")
            return 1
        # lint
        if os.path.exists(LINT):
            r = subprocess.run(["node", LINT, extracted], capture_output=True, text=True,
                               encoding="utf-8", errors="replace")
            tail = (r.stdout or "").strip().splitlines()[-3:]
            print("解压后 lint:", "PASS" if r.returncode == 0 else "FAIL")
            for l in tail:
                print("   ", l)
            if r.returncode != 0:
                return 1
        # 脚本可编译
        sdir = os.path.join(extracted, "scripts")
        bad_py = []
        for f in sorted(os.listdir(sdir)):
            if f.endswith(".py"):
                c = subprocess.run([sys.executable, "-m", "py_compile", os.path.join(sdir, f)],
                                   capture_output=True, text=True)
                if c.returncode != 0:
                    bad_py.append(f)
        print("解压后脚本编译:", "全部通过" if not bad_py else ("失败: " + ", ".join(bad_py)))
        if bad_py:
            return 1
        # 换行符检查（坑 #35：CRLF 会让 lint 解析失败）
        crlf = []
        for dp, dn, fn in os.walk(extracted):
            for f in fn:
                if f.endswith((".md", ".py", ".json", ".ts", ".tsx")):
                    p = os.path.join(dp, f)
                    with open(p, "rb") as fh:
                        if b"\r\n" in fh.read():
                            crlf.append(os.path.relpath(p, extracted))
        print("换行符:", "全部 LF" if not crlf else ("CRLF 文件: " + ", ".join(crlf[:5])))
        if crlf:
            return 1
        # 清单
        print("\n--- 包内清单 ---")
        for p in files:
            rel = os.path.relpath(p, skill_dir)
            print("  %-58s %7d" % (rel, os.path.getsize(p)))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("\n✓ 打包与自检全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
