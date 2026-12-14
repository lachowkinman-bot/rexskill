# -*- coding: utf-8 -*-
"""collect_npm.py 离线自测：用官方字段 schema 的夹具验证解析/过滤/许可/署名/落盘逻辑。

为什么需要它：台北故宮主数据源（odapi.npm.gov.tw / digitalarchive.npm.gov.tw）在机房 IP 上
常被 Cloudflare 拦截，无法联网跑通；本自测保证「拿到数据后」的处理链路是可靠的。
字段 schema 来源：data.gov.tw 資料集 169548（國立故宮博物院拓片類文物）resourceField 定义。

用法: python scripts/test_collect_npm.py
"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import collect_npm as C  # noqa: E402

FIX = {
    "data": [
        {
            "identifier": "故畫000199N000000000", "name": "宋人浴鵝圖 軸", "category": "繪畫",
            "size": "本幅181.4x98.2", "era": "宋960 1279", "desc": "描述",
            "url": "https://digitalarchive.npm.gov.tw/Collection/Detail/13997?dep=P",
            "imageUrl_s": "https://img.npm.gov.tw/s/199.jpg",
            "imageUrl_m": "https://img.npm.gov.tw/m/199.jpg",
        },
        {
            "identifier": "故畫001254N000000008", "name": "歷代集繪 冊 無款桃花", "category": "繪畫",
            "size": "本幅25.2x25.3", "era": "宋", "desc": "桃花",
            "url": "https://digitalarchive.npm.gov.tw/Collection/Detail/14519?dep=P",
            "imageUrl_s": "https://img.npm.gov.tw/s/1254.jpg",
            "imageUrl_m": "https://img.npm.gov.tw/m/1254.jpg",
        },
        {
            "identifier": "故畫000321N000000000", "name": "早春圖", "category": "繪畫",
            "size": "本幅158.3x108.1", "era": "北宋", "desc": "郭熙",
            "url": "https://digitalarchive.npm.gov.tw/Collection/Detail/3001?dep=P",
            "imageUrl_s": "https://img.npm.gov.tw/s/321.jpg",
            "imageUrl_m": "https://img.npm.gov.tw/m/321.jpg",
        },
    ]
}
JPEG = b"\xff\xd8\xff\xe0" + b"0" * 20000 + b"\xff\xd9"


def main():
    fix_bytes = json.dumps(FIX, ensure_ascii=False).encode("utf-8")

    def fake_fetch(url, opener, timeout=45, retries=3):
        return fix_bytes if ".json" in url else JPEG

    C.fetch = fake_fetch
    tmp = tempfile.mkdtemp(prefix="npmtest_")
    out = os.path.join(tmp, "assets", "reference")
    os.makedirs(out, exist_ok=True)
    cfg = {"out": out, "root": tmp, "cap": 2, "sleep": 0, "tier": "m"}
    C.collect("shanshui", [{"subdir": "北宋郭熙", "category": "paintings", "keyword": "早春圖"}], cfg)

    led = [json.loads(l) for l in open(os.path.join(out, "_metadata.jsonl"), encoding="utf-8")]
    print("\n== 自测结果 ==")
    print("台账条数:", len(led))
    for r in led:
        print("  ", r["file"])
        print("     title:", r["title"], "| identifier:", r["identifier"], "| era:", r["era"])
        print("     license:", r["license"][:44])
        print("     attribution:", r["attribution"])

    assert len(led) == 1, "关键词过滤应只留「早春圖」"
    assert led[0]["identifier"] == "故畫000321N000000000", "文物統一編號应写入台账"
    assert led[0]["attribution"].startswith("早春圖。國立故宮博物院"), "CC BY 署名串格式"
    assert "m/321.jpg" in led[0]["url"], "tier=m 应取 imageUrl_m（600万像素，需署名）"
    assert os.path.getsize(os.path.join(tmp, led[0]["file"])) > 8000, "图档应落盘"
    assert led[0]["source"] == "npm"
    assert led[0]["file"].startswith("assets/reference/shanshui/"), "台账路径应相对项目根"
    print("\n✓ 解析 / 关键词过滤 / 层级选图 / 许可与署名 / 落盘 / 台账字段 全部通过")
    print("  （网络可达性由 collect_npm.py --probe 单独报告）")


if __name__ == "__main__":
    main()
