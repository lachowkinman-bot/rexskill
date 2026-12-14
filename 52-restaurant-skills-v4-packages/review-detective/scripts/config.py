#!/usr/bin/env python3
"""Configuration and taxonomy for review-detective.

Shared by scripts/executor.py and scripts/validator.py. Paths in this
skill are always relative and use forward slashes.
"""

# A review counts as negative when its rating is present and <= this value.
NEGATIVE_MAX_RATING = 2

# Minimum number of negative reviews before theme shares are treated as
# more than anecdotal. Below this, reports must flag "small sample".
MIN_REVIEWS_FOR_SHARE = 30

# Data-quality threshold (percent) for required fields, see validator.py.
COMPLETENESS_THRESHOLD = 95.0

# Canonical field -> accepted aliases in uploaded files (Chinese or English).
FIELD_ALIASES = {
    "date": ["date", "日期", "评价日期", "时间"],
    "platform": ["platform", "平台", "来源", "渠道"],
    "rating": ["rating", "star", "stars", "评分", "星级", "评价星级"],
    "review_text": ["review_text", "review", "content", "text", "评论", "评价内容", "差评内容", "评价"],
}

REQUIRED_FIELDS = ["review_text"]

# Theme taxonomy: theme -> keyword substrings. A review is counted once
# per theme even if several of its keywords hit. Keep keywords concrete
# (phrases from real review wording), not single ambiguous characters.
THEMES = {
    "等待慢/出餐慢": ["等了很久", "等位", "排队", "出餐慢", "上菜慢", "上菜太慢", "催了", "催单", "还没上", "没上菜", "等待", "太慢了", "慢得要命"],
    "服务态度": ["态度差", "态度不好", "态度冷漠", "不理人", "没人理", "不理", "语气", "敷衍", "服务差", "服务态度", "不耐烦", "叫半天", "没人应"],
    "口味品质": ["难吃", "太咸", "太淡", "没味道", "不好吃", "凉了", "不新鲜", "变质", "剩菜", "夹生", "没味"],
    "卫生": ["不干净", "卫生差", "卫生不好", "头发", "污渍", "油腻", "脏", "蟑螂", "老鼠"],
    "环境设施": ["环境差", "太吵", "噪音", "座位挤", "空调"],
    "分量/性价比感知": ["分量太少", "分量少", "太少", "不值", "性价比低", "太贵", "贵了", "量少"],
    "点单/结账流程": ["点单", "结账", "排长队", "买单", "下单失败", "系统", "小程序"],
}

# Generic first actions per theme. These are starting points for a human
# 5Why check, not conclusions: confirm the root cause with evidence first.
THEME_ACTIONS = {
    "等待慢/出餐慢": "核对高峰排班与出餐动线，统计各时段等待时长并设预警线",
    "服务态度": "回访当班排班与培训记录，设响应时限（如3分钟内有人应答）并抽查",
    "口味品质": "复盘留样与出品标准，抽查当班备菜时间与口味一致性",
    "卫生": "按区域做卫生检查表并拍照留痕，问题区域当班整改复查",
    "环境设施": "记录时段/桌位证据，先修可逆项（座位、噪音源、空调）再评估投入",
    "分量/性价比感知": "核对克重与摆盘标准，统一出品称量，避免同价不同量",
    "点单/结账流程": "还原点单到结账链路，定位卡点时段，增设引导或自助结账",
}

CONFIG = {
    "negative_max_rating": NEGATIVE_MAX_RATING,
    "min_reviews_for_share": MIN_REVIEWS_FOR_SHARE,
    "completeness_threshold": COMPLETENESS_THRESHOLD,
    "required_fields": REQUIRED_FIELDS,
    "field_aliases": FIELD_ALIASES,
    "themes": THEMES,
    "theme_actions": THEME_ACTIONS,
}

if __name__ == "__main__":
    import json

    print(json.dumps(CONFIG, ensure_ascii=False, indent=2))
