# -*- coding: utf-8 -*-
"""渲染准备：拷贝素材到 Remotion public/ 并生成 src/cn-culture/data/<id>.json
- 图片 → public/culture-img/<主题>/<子目录>/<文件>，改写 resolvedImages 路径
- 旁白 → public/culture-audio/<id>/<pageId>.mp3
- BGM → public/culture-bgm/<id>.mp3
- 音效 → public/culture-sfx/（一次性）
用法: python prepare_render.py [id ...]
"""
import json
import os
import sys
import io
import glob
import shutil

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

def resolve_root():
    """项目根：CN_VIDEO_ROOT → 脚本自身位置反推（<root>/scripts/x.py）→ 当前工作目录。

    ★ 旧版直接取「脚本的上上级目录」，于是**从技能目录跑技能版脚本时 ROOT 指向技能目录**，
      content/ 根本不存在 → FileNotFoundError。
      与坑 #36 同源：根路径必须运行时解析，不能假设脚本住在项目里。
    """
    env = os.environ.get("CN_VIDEO_ROOT")
    if env and os.path.isdir(os.path.join(env, "content")):
        return os.path.abspath(env)
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if os.path.isdir(os.path.join(here, "content")):
        return here
    return os.getcwd()


ROOT = resolve_root()
# Remotion 工程路径：只认 CN_VIDEO_STUDIO 环境变量（以前写死，换 studio 路径就失效）
STUDIO = os.environ.get("CN_VIDEO_STUDIO") or ""
if not STUDIO:
    raise SystemExit("未找到 Remotion 工程：设 CN_VIDEO_STUDIO=<video-studio 路径> 再跑（缺参数先问用户，不要猜路径）")
PUB = os.path.join(STUDIO, "public")
SFX_SRC = os.path.join(ROOT, "assets", "sfx")


def prepare(vid):
    src = os.path.join(ROOT, "content", f"{vid}.json")
    data = json.load(open(src, encoding="utf-8"))

    # 图片
    for p in data["pages"]:
        if not p.get("resolvedImages"):
            continue
        newp = []
        for img in p["resolvedImages"]:
            rel = img.replace("assets/reference/", "").replace("/", os.sep)
            dst_rel = "culture-img/" + img.replace("assets/reference/", "").replace("\\", "/")
            dst = os.path.join(PUB, "culture-img", rel.replace(os.sep, "/"))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            s = os.path.join(ROOT, img.replace("/", os.sep))
            if not os.path.exists(s):
                print(f"  [缺图] {img}")
                continue
            if not os.path.exists(dst):
                shutil.copy2(s, dst)
            newp.append(dst_rel)
        p["resolvedImages"] = newp

    # 旁白
    for p in data["pages"]:
        mp3 = os.path.join(ROOT, "assets", "narration", vid, p["id"] + ".mp3")
        if (p.get("narrDur") or 0) > 0:
            if not os.path.exists(mp3):
                print(f"  [缺旁白] {p['id']}")
                continue
            dst_dir = os.path.join(PUB, "culture-audio", vid)
            os.makedirs(dst_dir, exist_ok=True)
            shutil.copy2(mp3, os.path.join(dst_dir, p["id"] + ".mp3"))

    # BGM
    bgm_src = os.path.join(ROOT, data["bgm"].replace("/", os.sep))
    os.makedirs(os.path.join(PUB, "culture-bgm"), exist_ok=True)
    shutil.copy2(bgm_src, os.path.join(PUB, "culture-bgm", vid + ".mp3"))

    # 音效（一次）
    sfx_dst = os.path.join(PUB, "culture-sfx")
    os.makedirs(sfx_dst, exist_ok=True)
    if not os.path.exists(os.path.join(sfx_dst, "whoosh-fast.mp3")):
        for f in glob.glob(os.path.join(SFX_SRC, "*.mp3")):
            shutil.copy2(f, sfx_dst)

    # 数据 JSON → Remotion
    out_dir = os.path.join(STUDIO, "src", "cn-culture", "data")
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, f"{vid}.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    n_img = sum(len(p.get("resolvedImages") or []) for p in data["pages"])
    print(f"[{vid}] 准备完成 → src/cn-culture/data/{vid}.json（{len(data['pages'])} 页 / {n_img} 图）")


def all_ids():
    """不带参数时处理**全部**有 content/<id>.json 的主题。
    ★ 旧版默认只处理 5 支 v1 片，新片作者直接跑会静默漏掉自己的片（坑 #40）。"""
    cdir = os.path.join(ROOT, "content")
    return sorted(f[:-len(".json")] for f in os.listdir(cdir)
                  if f.endswith(".json") and not f.endswith(".src.json"))


if __name__ == "__main__":
    ids = sys.argv[1:] or all_ids()
    print(f"工程: {STUDIO}")
    print(f"处理 {len(ids)} 支：{', '.join(ids)}")
    for v in ids:
        prepare(v)
