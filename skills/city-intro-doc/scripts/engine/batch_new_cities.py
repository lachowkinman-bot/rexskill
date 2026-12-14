# -*- coding: utf-8 -*-
"""批量生成16城脚手架(new_city.py 的批量包装,串行防限流)"""
import subprocess, sys, os

ENG = os.environ.get("CITY_INTRO_ENGINE", os.path.dirname(os.path.abspath(__file__)))
PY = os.environ.get("CITY_INTRO_PYTHON", sys.executable or "python")

CITIES = [
    # slug, name, adcode, prov, lon, lat, tag, en, out
    ("fuzhou", "福建福州", "350100", "350000", 119.30, 26.08, "有福之州 · 派江吻海", "FUZHOU · CITY OF GOOD FORTUNE", "城市介绍-福建福州.mp4"),
    ("xiamen", "福建厦门", "350200", "350000", 118.09, 24.47, "海上花园 · 鹭岛琴音", "XIAMEN · GARDEN ON THE SEA", "城市介绍-福建厦门.mp4"),
    ("nanchang", "江西南昌", "360100", "360000", 115.89, 28.68, "英雄之城 · 赣鄱明珠", "NANCHANG · CITY OF HEROES", "城市介绍-江西南昌.mp4"),
    ("jingdezhen", "江西景德镇", "360300", "360000", 117.20, 29.27, "千年瓷都 · 匠从八方来", "JINGDEZHEN · PORCELAIN CAPITAL", "城市介绍-江西景德镇.mp4"),
    ("wuyuan", "江西婺源", "361130", "360000", 117.87, 29.25, "最美乡村 · 徽风赣韵", "WUYUAN · LOVELIEST VILLAGE OF CHINA", "城市介绍-江西婺源.mp4"),
    ("jinggangshan", "江西井冈山", "360881", "360000", 114.16, 26.53, "革命摇篮 · 红色圣地", "JINGGANGSHAN · CRADLE OF THE REVOLUTION", "城市介绍-江西井冈山.mp4"),
    ("jiangan", "江西吉安", "360800", "360000", 114.99, 27.11, "江南望郡 · 文章节义", "JI'AN · GLORY OF THE GAN", "城市介绍-江西吉安.mp4"),
    ("guangzhou", "广东广州", "440100", "440000", 113.26, 23.13, "千年商都 · 云山珠水", "GUANGZHOU · TWO THOUSAND YEARS OF TRADE", "城市介绍-广东广州.mp4"),
    ("dongguan", "广东东莞", "441900", "440000", 113.75, 23.03, "世界工厂 · 湾区智造", "DONGGUAN · THE WORKSHOP OF THE WORLD", "城市介绍-广东东莞.mp4"),
    ("huizhou", "广东惠州", "441300", "440000", 114.42, 23.11, "岭东名郡 · 半城山色半城湖", "HUIZHOU · LAKES BETWEEN THE HILLS", "城市介绍-广东惠州.mp4"),
    ("shunde", "广东顺德", "440606", "440000", 113.29, 22.81, "世界美食之都 · 敢为人先", "SHUNDE · CAPITAL OF FLAVOUR", "城市介绍-广东顺德.mp4"),
    ("fangchenggang", "广西防城港", "450600", "450000", 108.36, 21.63, "边海之城 · 西向门户", "FANGCHENGGANG · GATEWAY TO THE SEA", "城市介绍-广西防城港.mp4"),
    ("changsha", "湖南长沙", "430100", "430000", 112.98, 28.19, "屈贾之乡 · 星城长沙", "CHANGSHA · CITY OF STARS", "城市介绍-湖南长沙.mp4"),
    ("hongkong", "中国香港", "810000", "810000", 114.17, 22.30, "东西交汇 · 动感之都", "HONG KONG · ASIA'S WORLD CITY", "城市介绍-中国香港.mp4"),
    ("macao", "中国澳门", "820000", "820000", 113.54, 22.19, "莲花宝地 · 中西融汇", "MACAO · WHERE CULTURES MEET", "城市介绍-中国澳门.mp4"),
    ("linquan", "安徽临泉县", "341221", "341000", 115.26, 33.06, "姜尚故里 · 杂技之乡", "LINQUAN · HOME OF JIANG ZIYA", "城市介绍-安徽临泉县.mp4"),
]

if __name__ == "__main__":
    os.chdir(ENG)
    root = os.environ.get("CITY_INTRO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    env = dict(os.environ, CITY_INTRO_ROOT=root)
    only = sys.argv[1:] or None
    ok, fail = [], []
    for slug, name, ad, prov, lon, lat, tag, en, out in CITIES:
        if only and slug not in only:
            continue
        cmd = [PY, "new_city.py", slug, "--name", name, "--adcode", ad, "--prov", prov,
               "--tag", tag, "--en", en, "--out", out, "--lon", str(lon), "--lat", str(lat)]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=300)
        if r.returncode == 0:
            ok.append(slug)
            print(f"[OK] {slug}")
        else:
            fail.append(slug)
            print(f"[FAIL] {slug}\n{r.stdout[-500:]}\n{r.stderr[-800:]}")
    print(f"\nOK={len(ok)} FAIL={len(fail)} {fail}")
