# -*- coding: utf-8 -*-
"""voice.py — 旁白生成(逐句 TTS,与字幕窗口同步)
逐 caption 合成一句旁白;语速回退适配窗口;输出 vo/line_XXX.mp3 + vo/manifest.json
用法: python engine/voice.py nanping [--force]
"""
import asyncio, json, os, sys, time, subprocess

try:
    ROOT
except NameError:
    pass
ROOT = os.environ.get("CITY_INTRO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VOICE = "zh-CN-YunxiNeural"
BASE_RATE = "-4%"
FALLBACK = ["+0%", "+6%", "+10%", "+14%", "+18%"]
LEAD = 0.15          # 旁白比字幕早 0.15 s 起(自然引导)
TAIL = 0.35          # 允许压着字幕淡出尾巴

# 个别句子口语化改写(只动读法,不改字幕)
SAY = {
    "这是南平。福建山最多的一座城,78.9%的土地长满森林。":
        "这是南平,福建山最多的一座城,百分之七十八点九的土地,长满森林。",
    "森林覆盖率78.9%,中国南方重点林区——在这里,空气是特产。":
        "森林覆盖率百分之七十八点九,中国南方重点林区,在这里,空气是特产。",
    "2.63万平方公里,占了福建的五分之一——山,占其中八成。":
        "两点六三万平方公里,占了福建的五分之一,山,占其中八成。",
    "2024年GDP3.68万亿元——一座城的产出,超过很多国家。":
        "二〇二四年,GDP三万六千八百亿,一座城的产出,超过很多国家。",
    "1996年,地王大厦384米——当年的亚洲第一高,桅杆直插云里。":
        "一九九六年,地王大厦三百八十四米,当年的亚洲第一高,桅杆直插云里。",
    "2017年,平安金融中心599米——深圳的天际线,三次改写中国的高度。":
        "二〇一七年,平安金融中心五百九十九米,深圳的天际线,三次改写中国的高度。",
    "1985年,国贸大厦封顶——160米,三天一层楼。":
        "一九八五年,国贸大厦封顶,一百六十米,三天一层楼。",
    "深圳港一年2988万标箱,全球第四——你网购的东西,可能就是从这儿出的海。":
        "深圳港一年两千九百八十八万标箱,全球第四,你网购的东西,可能就是从这儿出的海。",
    "1980年8月26日,深圳经济特区成立——一块327.5平方公里的试验田,从此按下了快进键。":
        "一九八〇年八月二十六号,深圳经济特区成立,三百二十七点五平方公里的试验田,从此按下快进键。",
    "庐山最高峰汉阳峰,海拔1474米;山是一座断块山,平地拔起在长江边。":
        "庐山最高峰汉阳峰,海拔一千四百七十四米,山是一座断块山,平地拔起在长江边。",
    "武夷主峰黄岗山,海拔2160.8米,是华东的屋脊。":
        "武夷主峰黄岗山,海拔两千一百六十点八米,是华东的屋脊。",
    "建窑烧出黑釉兔毫,宋人评为盏中之最。一窑火,要烧到一千三百度。":
        "建窑烧出黑釉兔毫,宋人评为盏中之最。一窑火,要烧到一千三百度。",
    "1998年8月,长江大水,九江大堤决口又合龙——全国驰援的那一年,城记住了。":
        "一九九八年八月,长江大水,九江大堤决口又合龙。全国驰援的那一年,城记住了。",
    "2019年,深圳被定位为“先行示范区”——四十五年的实验,还在继续。":
        "二〇一九年,深圳被定位为先行示范区。四十五年的实验,还在继续。",
    "1979年3月,宝安县改为深圳市——全县两万九千多人,等着一个新名字起跑。":
        "一九七九年三月,宝安县改为深圳市。全县两万九千多人,等着一个新名字起跑。",
    "四十五年前,这里只有三万人;今天,两千万人在这里生活——平均年龄,三十二岁半。":
        "四十五年前,这里只有三万人;今天,两千万人在这里生活,平均年龄,三十二岁半。",
    "两千多年前,闽越在这里筑城;今天,福建的水,一半从这里出发。":
        "两千多年前,闽越在这里筑城;今天,福建的水,一半从这里出发。",
    "两条江抱着一座老城,再把整个福建的水,送进东海。":
        "两条江抱一座老城,再把福建的水,送进东海。",
    "唐开元二十一年设福建经略使,福州、建州,各取一字。":
        "开元二十一年设福建经略使,福州建州,各取一字。",
}


def probe_dur(p):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=nw=1:nk=1", p], capture_output=True, text=True).stdout.strip()
    return float(out) if out else 0.0


async def synth(text, rate, path):
    import edge_tts
    com = edge_tts.Communicate(text, VOICE, rate=rate, volume="+0%", pitch="-2Hz")
    await com.save(path)


XF_FILM = 26 / 30.0     # 溶解片段在成片里的实际时长(ffmpeg 取帧整)


def film_starts(durs):
    """build.py 拼接后的成片章节实际起点"""
    last = len(durs) - 1
    starts = []
    t = 0.0
    for k, d in enumerate(durs):
        starts.append(t)
        piece = d - (0.8 if k > 0 else 0.0) - (0.8 if k < last else 0.0)
        t += piece + XF_FILM
    return starts


def build_lines(city):
    data = json.load(open(os.path.join(ROOT, "cities", city, "data.json"), encoding="utf-8"))
    durs = [c["dur"] for c in data["chapters"]]
    total_end = sum(durs) - 0.8 * 2 - 1.6 * max(0, len(durs) - 2) + XF_FILM * (len(durs) - 1)
    lines = []
    starts = film_starts(durs)
    n = 0
    for c, cs in zip(data["chapters"], starts):
        for (t0, t1, cn, en) in c.get("captions", []):
            n += 1
            win = (t1 - t0) + TAIL
            lines.append(dict(
                no=n, ch=c["idx"], t_abs=cs + t0, t0=t0, t1=t1, win=round(win, 2),
                text=SAY.get(cn, cn), caption=cn))
    # 允许向下一句的引导前借时(上限 1.2 s);硬顶 = 下一句 TTS 起点 - 0.10 s,
    # 杜绝两句旁白同响(字幕可以交叠,语音不可以)
    for i, it in enumerate(lines):
        nxt = lines[i + 1]["t_abs"] if i + 1 < len(lines) else total_end
        bleed = min(1.2, max(0.0, nxt - 0.15 - it["t_abs"] - it["win"]))
        it["win"] = round(it["win"] + bleed, 2)
        hard = round(nxt - 0.10 - it["t_abs"], 2)
        if it["win"] > hard:
            it["win"] = max(hard, round(it["t1"] - it["t0"], 2))
    return lines, total_end


def main():
    city = sys.argv[1]
    force = "--force" in sys.argv
    vdir = os.path.join(ROOT, "cities", city, "vo")
    os.makedirs(vdir, exist_ok=True)
    lines, total = build_lines(city)
    man_path = os.path.join(vdir, "manifest.json")
    old = json.load(open(man_path, encoding="utf-8")) if os.path.exists(man_path) else {}
    report = []
    for it in lines:
        path = os.path.join(vdir, f"line_{it['no']:03d}.mp3")
        if (not force and os.path.exists(path)
                and old.get(str(it["no"]), {}).get("text") == it["text"]
                and old[str(it["no"])]["dur"] <= it["win"] + 0.01):
            it["dur"] = old[str(it["no"])]["dur"]
            it["rate"] = old[str(it["no"])]["rate"]
            report.append(it)
            continue
        chosen = None
        for rate in [BASE_RATE] + FALLBACK:
            for attempt in range(5):
                try:
                    asyncio.run(synth(it["text"], rate, path))
                    break
                except Exception as e:
                    print(f"  ! retry {it['no']:03d} #{attempt} {type(e).__name__}", flush=True)
                    time.sleep(2 + 2 * attempt)
            d = probe_dur(path)
            if d <= it["win"] + 0.01 or rate == FALLBACK[-1]:
                chosen = (rate, d)
                break
            chosen = (rate, d)
        it["rate"], it["dur"] = chosen
        over = round(it["dur"] - it["win"], 2)
        report.append(it)
        flag = "  <-- OVER" if over > 0.05 else ""
        print(f"  {it['no']:03d} ch{it['ch']:02d} win={it['win']:.2f} dur={it['dur']:.2f} "
              f"rate={it['rate']}{flag}", flush=True)
    json.dump({str(it["no"]): dict(text=it["text"], dur=it["dur"], rate=it["rate"],
                                   t_abs=it["t_abs"], win=it["win"]) for it in report},
              open(man_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    overs = [it for it in report if it["dur"] - it["win"] > 0.05]
    print(f"[{city}] {len(report)} lines, {len(overs)} over-length")
    for it in overs:
        print(f"   OVER {it['no']:03d} +{it['dur']-it['win']:.2f}s : {it['text'][:36]}")


if __name__ == "__main__":
    main()
