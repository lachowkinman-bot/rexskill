# -*- coding: utf-8 -*-
"""validate_data.py — data.json 提交前自检(资料agent与主流程共用)
用法: python engine/validate_data.py <slug>
退出码 0=PASS, 1=FAIL(打印所有问题)
"""
import argparse, json, os, sys

ROOT = os.environ.get("CITY_INTRO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MODES = {"opening", "map", "photo", "model3d", "contours", "night"}

def main(argv=None):
    ap = argparse.ArgumentParser(description="validate_data.py — data.json 提交前自检")
    ap.add_argument("slug", help="城市 slug(对应 $CITY_INTRO_ROOT/cities/<slug>/data.json)")
    args = ap.parse_args(argv)
    slug = args.slug
    p = os.path.join(ROOT, "cities", slug, "data.json")
    errs, warns = [], []
    try:
        with open(p, encoding="utf-8") as fh:
            d = json.load(fh)
    except FileNotFoundError:
        print(f"ERR  找不到 data.json: {p}", file=sys.stderr)
        print("提示: 设置 CITY_INTRO_ROOT=<项目根>,或先向用户确认项目根目录。", file=sys.stderr)
        sys.exit(2)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERR  读不到/解析失败 {p}: {exc}", file=sys.stderr)
        sys.exit(2)
    for k in ["name", "series", "credit", "bbox", "core", "dem_bb", "adcode", "prov", "out_name", "chapters"]:
        if k not in d:
            errs.append(f"顶层缺字段 {k}")
    chs = d.get("chapters", [])
    n = len(chs)
    if not 26 <= n <= 28:
        errs.append(f"章节数 {n} 不在 26-28")
    total = sum(c.get("dur", 0) for c in chs)
    need = 240 + 0.75 * n
    if total < need:
        errs.append(f"总时长 {total}s < 需要的 {need:.0f}s(成片须≥240s,溶解净损0.73s/边界)")
    if chs and chs[0].get("mode") != "opening":
        errs.append("第0章不是 opening")
    if chs and chs[-1].get("mode") != "night":
        errs.append("最后一章不是 night")
    seen_modes = set()
    for i, c in enumerate(chs):
        last_ch = i == len(chs) - 1
        shoushu = i >= len(chs) - 2  # 收束+收尾两章不设数字卡(三城成品惯例)
        req = ["idx", "id", "name", "en", "dur", "mode"]
        if not shoushu:
            req += ["num", "sub", "suben"]
        if not last_ch:
            req.append("captions")
        for k in req:
            if not c.get(k) and c.get(k) != 0:
                errs.append(f"章{i}({c.get('id')}) 缺 {k}")
        if c.get("mode") not in MODES:
            errs.append(f"章{i} mode={c.get('mode')} 非法")
        seen_modes.add(c.get("mode"))
        if not isinstance(c.get("dur"), int) or not 6 <= c["dur"] <= 18:
            warns.append(f"章{i} dur={c.get('dur')} 出 6-18 常规区间(收尾16-18可)")
        caps = c.get("captions") or []
        if not caps and not last_ch:
            errs.append(f"章{i} 无 captions")
        for j, (t0, t1, cn, en) in enumerate(caps):
            if t1 - t0 < 2.0:
                errs.append(f"章{i} 句{j} 窗口 {t1-t0:.1f}s <2s")
            if t1 > c.get("dur", 0) + 0.3:
                errs.append(f"章{i} 句{j} 窗口超章长 dur={c.get('dur')}")
            if len(cn) > 33:
                warns.append(f"章{i} 句{j} 中文 {len(cn)} 字 >33(目标≤33,硬上限40): {cn[:18]}…")
            if len(cn) > 40:
                errs.append(f"章{i} 句{j} 中文 {len(cn)} 字 >40: {cn[:18]}…")
            if len(en) > 110:
                warns.append(f"章{i} 句{j} 英文 {len(en)} 字符 偏长")
            if not cn.strip() or not en.strip():
                errs.append(f"章{i} 句{j} 空 caption")
        m = c.get("mode")
        if m == "photo" and not c.get("photo"):
            errs.append(f"章{i} photo 章缺 photo(@意图)")
        if m == "map" and not c.get("cam"):
            errs.append(f"章{i} map 章缺 cam")
        if m == "photo" and not c.get("move"):
            warns.append(f"章{i} photo 章缺 move(in/out/pan)")
        # 同图重复: 全帧 photo 与卡片 img 解析到同一素材 -> 视觉重复
        full = (c.get("photo") or "").lstrip("@")
        for k, v in (c.get("cards") or {}).items():
            img = ((v or {}).get("img") or "").lstrip("@")
            if full and img and full == img:
                warns.append(f"章{i} 全帧与卡片{k}同图({full}) -> 换卡图或删卡")
        # caption 时序: 相邻句窗口交叠 > 0.35s 会造成旁白同响
        for j in range(len(caps) - 1):
            if caps[j][1] > caps[j + 1][0] + 0.35:
                warns.append(f"章{i} 句{j}/{j+1} 窗口交叠 {caps[j][1]-caps[j+1][0]:.1f}s")
    for need_m in ["map", "photo", "model3d", "contours", "night", "opening"]:
        if need_m not in seen_modes:
            errs.append(f"全片缺 mode={need_m} 的章")
    # cam 坐标在 bbox 附近
    bb = d.get("bbox")
    if bb:
        import math as _m
        _lat0 = (bb[1] + bb[3]) / 2
        _ML = 111320 * _m.cos(_m.radians(_lat0))
        for i, c in enumerate(chs):
            for cam in c.get("cam") or []:
                lon, lat, alt = cam
                if not (bb[0] - 0.5 <= lon <= bb[2] + 0.5 and bb[1] - 0.5 <= lat <= bb[3] + 0.5):
                    errs.append(f"章{i} cam 坐标 ({lon},{lat}) 离 bbox 过远")
                if not 2000 <= alt <= 60000:
                    warns.append(f"章{i} cam 高度 {alt} 出常规 2000-60000")
            # 视野越界(2026-10-26 沉淀:REPLICATE 复制边缘横纹 bug 根因)。
            # cam 常指向 bbox 外真实景点(城外机场/高铁/博物馆等);视野越出 bbox
            # 越多,旧引擎 BORDER_REPLICATE 越界区横纹越明显(已由 frame.py 钳制+
            # CONSTANT 兜底)。资料提交时最好把 >30% 越界的 cam 收进 bbox。
            if c.get("mode") in ("map", "opening"):
                for cam in c.get("cam") or []:
                    lon, lat, w = cam[0], cam[1], cam[2]
                    wd = w / _ML
                    hd = w * 9 / 16 / 110540
                    x0, x1 = lon - wd / 2, lon + wd / 2
                    y0, y1 = lat - hd / 2, lat + hd / 2
                    ov_x = max(0.0, min(x1, bb[2]) - max(x0, bb[0]))
                    ov_y = max(0.0, min(y1, bb[3]) - max(y0, bb[1]))
                    _area = wd * hd
                    pct = (1.0 - ov_x * ov_y / _area) * 100 if _area > 0 else 100.0
                    if pct > 5:
                        warns.append(f"章{i} cam 视野越界 {pct:.0f}% (bbox外;引擎已钳制兜底,"
                                     f"建议收进bbox) cam=({lon},{lat},w={w})")
    print(f"== {slug}: {n}章 {total}s (需≥{need:.0f}s)")
    for w in warns:
        print("WARN ", w)
    for e in errs:
        print("ERR  ", e)
    if errs:
        print("FAIL"); sys.exit(1)
    print("PASS"); sys.exit(0)

if __name__ == "__main__":
    main()
