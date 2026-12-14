#!/usr/bin/env python3
"""Generate a deterministic strategic-analysis report outline.

The outline is a fixed scaffold (no dates, no randomness, no invented
numbers): fill the [待填] cells with sourced data. It needs only the
Python 3 standard library -- no Node, Word or PowerPoint required.

Exit codes:
    0  outline written (to stdout, or to --output)
    2  invalid or missing arguments (industry / target / frameworks)
    1  output could not be written

Examples:
    python scripts/generate_outline.py --industry ecommerce --target "示例企业"
    python scripts/generate_outline.py --industry 餐饮 --target "示例餐饮品牌" \
        --frameworks swot,porter --format json --output outline.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# key -> (中文名, 关键指标, 参考文件)
INDUSTRIES: dict[str, tuple[str, tuple[str, ...], str]] = {
    "catering": (
        "餐饮",
        ("翻台率", "客单价", "坪效", "食材成本率", "人工成本率", "租金占比",
         "毛利率", "净利率", "同店增长", "关店率", "会员复购率", "外卖占比"),
        "references/industries/catering.md",
    ),
    "hospitality": (
        "酒店",
        ("RevPAR", "ADR", "OCC", "GOPPAR", "CPOR", "劳动生产率",
         "客户满意度", "NPS", "会员占比", "直销占比", "OTA占比"),
        "references/industries/hospitality.md",
    ),
    "tourism": (
        "文旅",
        ("客流量", "人均消费", "停留时长", "复游率", "二消占比",
         "满意度", "NPS", "媒体曝光量", "IP价值"),
        "references/industries/tourism.md",
    ),
    "ecommerce": (
        "电商",
        ("GMV", "转化率", "客单价", "CAC", "LTV", "ROI", "复购率",
         "退货率", "库存周转", "物流时效", "客服响应时间"),
        "references/industries/ecommerce.md",
    ),
    "beauty": (
        "美容",
        ("客单价", "复购率", "会员留存", "项目渗透率", "单店产出",
         "人工成本率", "产品成本率", "客户满意度"),
        "references/industries/beauty.md",
    ),
    "new_retail": (
        "新零售",
        ("履约时效", "SKU丰富度", "库存周转", "损耗率", "客单价",
         "订单密度", "配送成本", "毛利率"),
        "references/industries/new_retail.md",
    ),
    "healthcare": (
        "医疗健康",
        ("床位使用率", "平均住院日", "门诊量", "手术量", "药占比",
         "耗材占比", "医疗质量指标", "患者满意度"),
        "references/industries/healthcare.md",
    ),
}

INDUSTRY_ALIASES = {name: key for key, (name, _, _) in INDUSTRIES.items()}
INDUSTRY_ALIASES.update({
    "酒店住宿": "hospitality",
    "旅游": "tourism",
    "文化旅游": "tourism",
    "电子商务": "ecommerce",
    "医疗": "healthcare",
    "健康": "healthcare",
})

# key -> (中文名, 参考文件, 表格行标签)
FRAMEWORKS: dict[str, tuple[str, str, tuple[str, ...]]] = {
    "swot": (
        "SWOT分析",
        "references/frameworks/swot.md",
        ("优势 (Strengths)", "劣势 (Weaknesses)", "机会 (Opportunities)", "威胁 (Threats)"),
    ),
    "porter": (
        "波特五力分析",
        "references/frameworks/porter_five_forces.md",
        ("供应商议价能力", "购买者议价能力", "新进入者威胁", "替代品威胁", "行业内竞争"),
    ),
    "pestle": (
        "PESTLE宏观环境分析",
        "references/frameworks/pestle.md",
        ("政治 (Political)", "经济 (Economic)", "社会 (Social)",
         "技术 (Technological)", "法律 (Legal)", "环境 (Environmental)"),
    ),
    "value_chain": (
        "价值链分析",
        "references/frameworks/value_chain.md",
        ("进料物流", "生产运营", "出货物流", "营销销售", "售后服务",
         "基础设施", "人力资源", "技术开发", "采购"),
    ),
    "business_model_canvas": (
        "商业模式画布",
        "references/frameworks/business_model_canvas.md",
        ("客户细分", "价值主张", "渠道通路", "客户关系", "收入来源",
         "核心资源", "关键业务", "重要合作", "成本结构"),
    ),
    "balanced_scorecard": (
        "平衡计分卡 (BSC)",
        "references/frameworks/balanced_scorecard.md",
        ("财务维度", "客户维度", "内部流程维度", "学习与成长维度"),
    ),
}

DEFAULT_FRAMEWORKS = ("swot", "porter")


def normalize_industry(value: str) -> str:
    key = INDUSTRY_ALIASES.get(value.strip(), value.strip().lower())
    if key not in INDUSTRIES:
        raise argparse.ArgumentTypeError(
            f"unknown industry {value!r}; choices: {', '.join(sorted(INDUSTRIES))} "
            f"(or Chinese names: {', '.join(INDUSTRY_ALIASES)})"
        )
    return key


def parse_frameworks(value: str) -> tuple[str, ...]:
    keys = tuple(part.strip().lower() for part in value.split(",") if part.strip())
    if not keys:
        raise argparse.ArgumentTypeError("--frameworks must name at least one framework")
    unknown = [k for k in keys if k not in FRAMEWORKS]
    if unknown:
        raise argparse.ArgumentTypeError(
            f"unknown framework(s) {unknown}; choices: {', '.join(sorted(FRAMEWORKS))}"
        )
    # De-duplicate while preserving the caller's order (deterministic output).
    return tuple(dict.fromkeys(keys))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate a deterministic strategic-analysis report outline."
    )
    parser.add_argument(
        "--industry", required=True, type=normalize_industry,
        help="industry key or Chinese name (catering/hospitality/tourism/ecommerce/"
             "beauty/new_retail/healthcare, or 餐饮/酒店/文旅/电商/美容/新零售/医疗健康)",
    )
    parser.add_argument(
        "--target", required=True,
        help="target company/business the analysis is about (required; never guessed)",
    )
    parser.add_argument(
        "--frameworks", type=parse_frameworks, default=DEFAULT_FRAMEWORKS,
        help="comma-separated frameworks: swot,porter,pestle,value_chain,"
             "business_model_canvas,balanced_scorecard (default: swot,porter)",
    )
    parser.add_argument(
        "--format", choices=("md", "json"), default="md",
        help="output format (default: md)",
    )
    parser.add_argument(
        "--output",
        help="output file path (default: stdout). Parent directories are created.",
    )
    return parser


def _table(dimensions: tuple[str, ...]) -> list[str]:
    lines = ["| 维度 | 结论（待填，结论先行） | 数据支撑 | 数据来源/时效 |", "|---|---|---|---|"]
    lines.extend(f"| {d} | [待填] | [待填：数字或定性证据] | [待填] |" for d in dimensions)
    return lines


def render_markdown(target: str, industry_key: str, frameworks: tuple[str, ...]) -> str:
    ind_name, indicators, ind_ref = INDUSTRIES[industry_key]
    out: list[str] = [
        f"# {target}战略分析报告大纲",
        "",
        f"- 行业：{ind_name}（见 `{ind_ref}`）",
        f"- 分析对象：{target}",
        "- 说明：本大纲为确定性骨架，不含预填数字；每个结论须标注数据来源与时效，",
        "  无数据处先标记为假设并向需求方索取，不得编造。",
        "",
        "## 1. 执行摘要",
        "",
        "- 核心发现（3-5条，结论先行）：[待填]",
        "- 战略建议（3-5条）：[待填]",
        "- 预期收益（量化）：[待填]",
        "- 关键风险（Top 3）：[待填]",
        "",
        "## 2. 行业分析",
        "",
        f"参考 `{ind_ref}` 的关键指标逐项填数（无来源不填数）：",
        "",
        *_table(indicators),
        "",
        "- 市场规模与增长：[待填]",
        "- 市场结构与集中度：[待填]",
        "- 趋势与关键驱动因素：[待填]",
        "",
    ]
    section = 3
    for key in frameworks:
        name, ref, dimensions = FRAMEWORKS[key]
        out += [f"## {section}. {name}", "", f"参考 `{ref}`：", "", *_table(dimensions), ""]
        section += 1
    out += [
        f"## {section}. 战略建议（CREATE 检查）",
        "",
        "- Contrast 对比：与竞品/标杆的选项对比 [待填]",
        "- Explain 解释：根因与逻辑链（现象→问题→根因→影响→对策）[待填]",
        "- Alternative 备选：多方案及评估矩阵 [待填]",
        "- Trade-off 权衡：资源、风险收益、短期长期 [待填]",
        "- Risk-aware 风险：风险矩阵、应对与监控机制 [待填]",
        "- Experimental 推演：情景/敏感性假设 [待填]",
        "",
        "每条建议须包含：做什么、谁来做、何时做、怎么做、资源需求。",
        "",
        f"## {section + 1}. 风险与应对",
        "",
        *_table(("风险识别", "风险评估（概率×影响）", "应对策略", "监控机制")),
        "",
        f"## 附录：数据来源与假设",
        "",
        *_table(("内部数据（财务/运营/客户）", "行业数据与基准", "竞品数据", "关键假设")),
        "",
    ]
    return "\n".join(out)


def render_json(target: str, industry_key: str, frameworks: tuple[str, ...]) -> str:
    ind_name, indicators, ind_ref = INDUSTRIES[industry_key]
    payload = {
        "target": target,
        "industry": {
            "key": industry_key,
            "name": ind_name,
            "key_indicators": list(indicators),
            "reference": ind_ref,
        },
        "frameworks": [
            {
                "key": key,
                "name": FRAMEWORKS[key][0],
                "reference": FRAMEWORKS[key][1],
                "dimensions": list(FRAMEWORKS[key][2]),
            }
            for key in frameworks
        ],
        "sections": (
            ["执行摘要", "行业分析"]
            + [FRAMEWORKS[k][0] for k in frameworks]
            + ["战略建议（CREATE 检查）", "风险与应对", "附录：数据来源与假设"]
        ),
        "note": "Deterministic scaffold: no pre-filled numbers; fill each cell with sourced data.",
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    target = args.target.strip()
    if not target:
        parser.error("--target must not be empty (ask the user for the target instead of guessing)")

    frameworks = tuple(args.frameworks)
    if args.format == "json":
        text = render_json(target, args.industry, frameworks)
    else:
        text = render_markdown(target, args.industry, frameworks)
    if not text.endswith("\n"):
        text += "\n"

    if not args.output:
        sys.stdout.write(text)
        return 0
    try:
        output_path = Path(args.output)
        if output_path.parent and str(output_path.parent) not in ("", "."):
            output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(text, encoding="utf-8")
    except OSError as exc:
        print(f"error: cannot write output {args.output!r}: {exc}", file=sys.stderr)
        return 1
    print(f"written: {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
