# -*- coding: utf-8 -*-
"""voice16.py — voice.py 的16城包装:自动数字转汉字(num2cn) + 每城 say.json 覆盖
用法: python engine/voice16.py <slug> [--force]
不修改技能引擎文件;SayMap 注入 voice.SAY 后调 voice.main()
"""
import json, os, re, sys

ENG = os.environ.get("CITY_INTRO_ENGINE", os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ENG)
os.chdir(ENG)
os.environ.setdefault("CITY_INTRO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import voice  # noqa: E402

CN9 = "零一二三四五六七八九"


def _int_read(x):
    """0-9999 整数中文读法:尾零不念,中段零折叠(105→一百零五)"""
    if x == 0:
        return CN9[0]
    s = str(x)
    n = len(s)
    units = ["", "十", "百", "千"]
    out, pending_zero = [], False
    for i, ch in enumerate(s):
        d = int(ch)
        pos = n - 1 - i
        if d == 0:
            if out:
                pending_zero = True
            continue
        if pending_zero:
            out.append(CN9[0])
            pending_zero = False
        out.append(CN9[d] + units[pos])
    r = "".join(out)
    return r[1:] if r.startswith("一十") else r


def _num_read(x):
    """任意非负整数:万/亿分组数值读法(200030001→二亿零三万零一)"""
    if x < 10000:
        return _int_read(x)
    yi, rest = divmod(x, 100000000)
    wan, r2 = divmod(rest, 10000)
    parts = []
    if yi:
        parts.append(_int_read(yi) + "亿")
    if wan:
        parts.append(("零" if yi and wan < 1000 else "") + _int_read(wan) + "万")
    if r2:
        parts.append(("零" if (yi or wan) and r2 < 1000 else "") + _int_read(r2))
    return "".join(parts)


def _year_read(y):
    """年份逐位读:1998→一九九八;公元前/三位数逐位"""
    return "".join(CN9[int(ch)] for ch in str(y))


def num2cn(text):
    """把句中的阿拉伯数字转成中文读法(供 TTS)"""
    def repl(m):
        s = m.group(0)
        num = s[:-1] if s.endswith("%") else s
        try:
            f = float(num)
        except ValueError:
            return s
        is_pct = s.endswith("%")
        # 小数
        if "." in num:
            ip, dp = num.split(".")
            ip_cn = _int_read(int(ip)) if ip else CN9[0]
            dp_cn = "".join(CN9[int(ch)] for ch in dp)
            body = ip_cn + "点" + dp_cn
        else:
            iv = int(f)
            after = text[m.end():m.end() + 2]
            # 年份:4位+年 → 逐位读
            if 1000 <= iv <= 2199 and after.startswith("年"):
                body = _year_read(iv)
            elif iv >= 10 and after.startswith("月") and iv <= 12:
                body = _int_read(iv)
            elif iv >= 10 and after.startswith("日") and iv <= 31:
                body = _int_read(iv)
            else:
                body = _num_read(iv)
        return ("百分之" + body) if is_pct else body

    return re.sub(r"\d+(?:\.\d+)?%?", repl, text)


class SayMap(dict):
    """SAY.get(cn, cn) 拦截:先 per-city 覆盖,再自动 num2cn"""

    def get(self, k, d=None):
        if k in self:
            return self[k]
        return num2cn(k) if k else d


def main():
    city = sys.argv[1]
    say_path = os.path.join(voice.ROOT, "cities", city, "say.json")
    merged = {}
    if os.path.exists(say_path):
        merged.update(json.load(open(say_path, encoding="utf-8")))
    voice.SAY = SayMap(merged)
    sys.argv = ["voice.py", city] + (["--force"] if "--force" in sys.argv else [])
    voice.main()


if __name__ == "__main__":
    main()
