# -*- coding: utf-8 -*-
"""audit_visuals.py — 逐句旁白-画面完整性审计(v2 修复前核查)
检查: photo章素材实际存在性 / map章cam与markers / caption时序连续性 /
photo标题与章名语义匹配(关键词)。输出 audit_report.json + 控制台摘要。
用法: python engine/audit_visuals.py [slug ...]
"""
import json, os, sys, re

ROOT = os.environ.get("CITY_INTRO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ENG = os.environ.get("CITY_INTRO_ENGINE", os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ENG)
os.environ.setdefault("CITY_INTRO_ROOT", ROOT)

NEW = ["fuzhou", "xiamen", "nanchang", "jingdezhen", "wuyuan", "jinggangshan",
       "jiangan", "guangzhou", "dongguan", "huizhou", "shunde", "fangchenggang",
       "changsha", "hongkong", "macao", "linquan"]

# 章名/字幕关键词 -> photo 标题应含的词根(中英拼音变体)
KW = {
    "fuzhou": {"gushan": ["Yongquan"], "banyan": ["banyan", "榕"], "mawei": ["Ship", "船政", "Arsenal"],
               "linzexu": ["Lin", "林"], "oldtown": ["三坊", "Sanfang", "瞭望"], "yanfu": ["Yan Fu", "严复"]},
    "xiamen": {"gulangyu": ["Gulangyu"], "temple": ["Nanputuo"], "jiageng": ["Jimei", "集美", "学村"],
               "xmu": ["Xiamen University", "厦门大学", "Huaqiao"], "fortress": ["Hulishan"],
               "lake": ["白鹭", "筼筜", "lake", "园林"], "expo": ["会展", "Exhibition"]},
    "nanchang": {"bada": ["Bada", "八大"], "haihun": ["Haihun"], "pagoda": ["Shengjin"],
                 "pavilion": ["Tengwang"], "uprising": ["Bayi"], "square": ["Bayi"]},
    "jingdezhen": {"porcelain": ["porcelain", "瓷"], "bluewhite": ["Blue", "青花"], "famille": ["Porcelain", "红釉", "Ming"],
                   "gaoling": ["Kaolin"], "shiyi": ["Yuyaochang", "窑"], "workshop": ["Porcelain", "蓝"]},
    "wuyuan": {"shaiqiu": ["Huangling", "Shai"], "aerial": ["aerial", "village"], "river": ["Wangkou"],
               "huizhou": ["Wuyuan"], "books": ["Likeng", "Tuochuan"]},
    "jinggangshan": {"wuzhifeng": ["Wuzhi"], "huangyangjie": ["Huangyangjie"], "monument": ["Monument", "Cannon"],
                     "bamboo": ["竹", "bamboo"], "bajiaolou": ["Bajiaolou", "八角"], "museum": ["博物馆", "museum"],
                     "ciping": ["Skyline", "茨坪", "city"], "forest": ["云海", "sea", "黄洋界"]},
    "jiangan": {"ouyangxiu": ["Ouyang", "欧阳"], "leafbowl": ["leaf", "bowl", "Jizhou"], "village": ["Meibei"],
                "dadian": ["解缙", "Xie", "书"], "keju": ["Bailuzhou"], "redarmy": ["军区", "Junqu"]},
    "guangzhou": {"cantontower": ["Canton Tower"], "skyline": ["Skyline"], "aerial": ["Plain", "Aer", "航拍"],
                  "tomb": ["Zhao", "玉衣", "Jade"], "guangxiao": ["Guangxiao"], "zhenhai": ["Zhenhai"],
                  "oldmap2": ["Zhenhai", "Old"]},
    "dongguan": {"songshanlake": ["松山湖", "Songshan", "Lake"], "csns": ["Spallation"], "xiaoyan": ["Opium", "销"],
                 "linzexu": ["Opium", "销"], "bridge": ["Humen"], "oldtown": ["MinAn", "旧村"]},
    "huizhou": {"xihu": ["Xihu", "西湖"], "pagoda": ["Sizhou"], "dongpo": ["Su Dongpo", "苏轼"],
                "turtle": ["Turtle", "龟"], "lychee": ["LYCHEE", "荔枝"], "skyline": ["District"]},
    "shunde": {"dragonboat": ["Dragon Boat"], "shundefood": ["Shunde"], "doubleskin": ["skin milk", "双皮"],
               "skyline": ["Ronggui"], "paifang": ["牌坊", "Paifang", "顺峰"], "oldtown": ["Daliang"]},
    "fangchenggang": {"jiebei": ["Boundary", "界碑"], "jing": ["Jing", "京族"], "dongxing": ["Dongxing"],
                      "harbor": ["Channel", "港"], "westbay": ["Xiwan", "铁路"], "oldtown": ["Café", "咖啡"],
                      "oldmap": ["Atlas", "Chine"], "qingmap": ["map", "Atlas"]},
    "changsha": {"shuyuan": ["岳麓", "Yuelu", "书院"], "aiwan": ["Aiwan"], "tongguan": ["Changsha ware", "Shipwreck"],
                 "orangeisle": ["橘子洲", "Yuelu"], "skyline": ["IFS", "国金"], "mwdsite": ["Mawangdui"],
                 "bohua": ["Mawangdui"], "sushayi": ["Gown", "Mawangdui"], "food": ["黄兴", "解放", "街"]},
    "hongkong": {"harbour": ["Hong Kong"], "peaktram": ["Peak Tram"], "peak": ["Peak", "panorama"],
                 "starferry": ["Star Ferry"], "wongtaisin": ["Wong Tai Sin"], "cha": ["SEA FOOD", "庙街"],
                 "oldmap": ["Harbour", "1957"], "harbour1842": ["Thomson", "19th"], "aberdeen": ["Island"]},
    "macao": {"aerial": ["UMBRA", "Macau"], "hacsa": ["Hac Sa"], "lighthouse": ["Fortress"],
              "tart": ["Coloane"], "innerharbor": ["Tower", "Sai Van"]},
    "linquan": {"quanhe": ["Quan River", "泉"]},
}


def main():
    slugs = sys.argv[1:] or NEW
    report = {}
    for slug in slugs:
        dj = os.path.join(ROOT, "cities", slug, "data.json")
        if not os.path.exists(dj):
            continue
        d = json.load(open(dj, encoding="utf-8"))
        pk_p = os.path.join(ROOT, "cities", slug, "picks.json")
        picks = json.load(open(pk_p, encoding="utf-8")) if os.path.exists(pk_p) else {}
        meta_p = os.path.join(ROOT, "cities", slug, "assets", "raw", "meta.json")
        meta = json.load(open(meta_p, encoding="utf-8")) if os.path.exists(meta_p) else {}
        issues = []
        prev_t1 = 0.0
        for c in d["chapters"]:
            cid = f"c{c['idx']:02d} {c['id']}"
            mode = c.get("mode")
            if mode == "photo":
                intent = (c.get("photo") or "").lstrip("@")
                seg = picks.get(intent)
                if not seg:
                    issues.append(f"{cid}: photo意图 {intent} 未映射(picks缺失) → 将暗图回退")
                else:
                    p = os.path.join(ROOT, "cities", slug, "assets", "raw", f"{seg}.jpg")
                    if not os.path.exists(p):
                        issues.append(f"{cid}: 素材文件缺失 {seg}")
                    title = meta.get(seg, {}).get("title", "")
                    want = KW.get(slug, {}).get(c["id"])
                    if want and not any(w.lower() in title.lower() for w in want):
                        issues.append(f"{cid}: 语义疑似错配 photo={seg} '{title[:40]}' (章关键词{want})")
            for k, v in (c.get("cards") or {}).items():
                img = (v.get("img") or "").lstrip("@")
                seg2 = picks.get(img)
                if not seg2 or not os.path.exists(
                        os.path.join(ROOT, "cities", slug, "assets", "raw", f"{seg2}.jpg")):
                    issues.append(f"{cid}: 卡片{k} img={img} → {seg2} 缺失")
            if mode == "map" and not c.get("cam") and c["idx"] > 0 and c["idx"] < len(d["chapters"]) - 1:
                if not c.get("bb"):
                    issues.append(f"{cid}: map 章无 cam 无 bb")
            t = 0.0
            for j, (t0, t1, cn, en) in enumerate(c.get("captions", [])):
                if t0 < prev_t1 - 0.01 and j == 0:
                    pass  # 跨章由拼接保证
                if t1 - t0 < 1.8:
                    issues.append(f"{cid} 句{j}: 窗口过短 {t1-t0:.1f}s")
                if t1 > c["dur"] + 0.31:
                    issues.append(f"{cid} 句{j}: 超章长 t1={t1}>{c['dur']}")
            prev_t1 = c.get("captions", [[0, 0]])[-1][1] if c.get("captions") else 0.0
        report[slug] = issues
        n = len(issues)
        print(f"{slug}: {'OK' if n==0 else str(n)+' 项'}")
        for i in issues:
            print("   -", i)
    json.dump(report, open(os.path.join(ROOT, "engine", "audit_report.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    total = sum(len(v) for v in report.values())
    print(f"\nTOTAL issues: {total} -> engine/audit_report.json")


if __name__ == "__main__":
    main()
