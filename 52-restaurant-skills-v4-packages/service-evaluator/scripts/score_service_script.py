#!/usr/bin/env python3
"""Score restaurant staff service transcripts with an explainable first-pass rubric.

Input: a CSV or JSON file with one row per transcript. Required columns:
``scenario`` and ``transcript``. Optional: ``row_id``, ``employee_label``.

Allowed scenarios: 迎宾入座, 点单推荐, 用餐跟进, 投诉处理, 送别回访, 全流程.

Exit codes: 0 = scoring completed (low scores still succeed), 2 = input or
output error. The script only uses the Python standard library.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

ALLOWED_SCENARIOS = ["迎宾入座", "点单推荐", "用餐跟进", "投诉处理", "送别回访", "全流程"]

# Each cue group: (label, regex, suggestion when the cue is missing).
DIMENSIONS = {
    "礼貌规范": {
        "weight": 15,
        "groups": [
            ("问候语", r"您好|欢迎光临|晚上好|下午好|早上好|慢走|再见",
             "开头先问候，如“您好，欢迎光临”，送别场景可用“您慢走”。"),
            ("礼貌词", r"谢谢|感谢",
             "适当使用谢谢/感谢，如“谢谢您告诉我”。"),
            ("礼貌请求", r"请问|请坐|请这边|请稍等|请慢用|请慢走|请您放心",
             "用请字句式提出请求，如“请问几位”“请稍等”。"),
        ],
    },
    "需求探询": {
        "weight": 20,
        "groups": [
            ("人数确认", r"几位|请问.*位|一共几位|多少位",
             "先确认人数，如“请问几位？”"),
            ("口味偏好", r"口味|偏好|吃辣|辣吗|清淡|甜口|咸淡",
             "询问口味偏好，如“您能吃辣吗，口味偏清淡还是重一点？”"),
            ("忌口过敏", r"忌口|过敏|不吃|对[^，。]{0,6}过敏|有忌口吗",
             "点单前确认忌口与过敏，避免推荐后返工或发生风险。"),
            ("特殊需求", r"宝宝椅|儿童|老人|靠窗|安静|生日|特殊需要|需要什么帮助",
             "主动确认用餐场景的特殊需求，如宝宝椅、安静位置。"),
        ],
    },
    "推荐说明": {
        "weight": 15,
        "groups": [
            ("主动推荐", r"推荐|招牌|特色|畅销|建议您|给您推荐",
             "基于了解的需求主动推荐，而不是只报菜名。"),
            ("推荐依据", r"适合|根据您|考虑到|您喜欢|老人|小孩|清淡",
             "说明推荐依据，如“这道适合老人和小孩，口味清淡”。"),
            ("信息说明", r"口感|分量|做法|配料|现做|需要等|大概.*分钟|味道",
             "补充口感、分量、做法或等待时间，帮助顾客决策。"),
            ("过敏提醒", r"过敏|忌口|配料里|含有|如有忌口",
             "推荐时提醒主要配料与过敏原，如“这道含有花生，您看可以吗？”"),
        ],
    },
    "跟进确认": {
        "weight": 15,
        "groups": [
            ("上菜确认", r"上齐|好了|请慢用|慢用|菜到了|您的菜",
             "上菜时确认并提醒慢用，如“您的菜齐了，请慢用”。"),
            ("口味回访", r"合口味|味道怎么样|可以吗|满意吗|还习惯吗",
             "上菜后回访口味，如“您尝尝合不合口味？”"),
            ("需求追加", r"还需要|要不要|加水|续杯|随时叫我|有需要",
             "主动询问是否还要添水、加菜，如“还需要什么随时叫我”。"),
        ],
    },
    "问题处理": {
        "weight": 20,
        "groups": [
            ("倾听复述", r"我理解|您是说|听您说|您说的情况",
             "先复述并确认顾客的问题，如“我理解您是说上错菜了”。"),
            ("共情致歉", r"抱歉|对不起|让您久等|实在抱歉|很抱歉",
             "明确致歉，如“让您久等了，实在抱歉”。"),
            ("立即行动", r"马上|立即|我现在|这就去|马上为您",
             "说明立即行动，如“我马上联系后厨确认”。"),
            ("替代方案", r"换一|换成|重新为您|重新做|重新上|我来帮您处理",
             "给出可执行的替代方案，如“换一份不辣的重新为您上”。"),
            ("跟进闭环", r"告诉您|回来跟您确认|跟您确认|我会跟进|处理好.*确认",
             "承诺并确认处理结果，形成闭环，如“做好第一时间告诉您”。"),
        ],
    },
    "收尾邀请": {
        "weight": 15,
        "groups": [
            ("致谢", r"谢谢光临|感谢光临|谢谢您|感谢您",
             "离店时致谢，如“谢谢您的光临”。"),
            ("慢走提醒", r"慢走|请慢走|注意安全|路上小心",
             "提醒慢走，如“您慢走，路上小心”。"),
            ("再访邀请", r"欢迎再来|下次再来|期待.*再来|欢迎.*下次",
             "自然发出再访邀请，如“欢迎下次再来”。"),
        ],
    },
}

APPLICABLE = {
    "迎宾入座": ["礼貌规范", "需求探询"],
    "点单推荐": ["礼貌规范", "需求探询", "推荐说明"],
    "用餐跟进": ["礼貌规范", "跟进确认"],
    "投诉处理": ["礼貌规范", "问题处理"],
    "送别回访": ["礼貌规范", "收尾邀请"],
    "全流程": ["礼貌规范", "需求探询", "推荐说明", "跟进确认", "收尾邀请"],
}

COMPLAINT_CONTEXT_RE = re.compile(r"投诉|退菜|不好吃|有异味|上错|错单|烫伤|异物|结账错|等太久|上菜慢")

# (label, regex, points deducted from total, fix suggestion)
PENALTIES = [
    ("推诿归因", r"不关我事|不是我管|不归我管|是厨房的(问题|错)|后厨的问题|找厨房去|找后厨去", 15,
     "不要归因推诿；先认领问题：“我来帮您处理，我先确认清楚。”"),
    ("冷处理表述", r"等着吧|你自己看着办|爱吃不吃|没办法|不行就算了", 10,
     "避免冷处理；给出时间预期和下一步动作。"),
    ("指责顾客", r"你怎么(不|没)|都跟您说了多少遍|是你自己选的|谁让你", 10,
     "避免指责顾客；用复述问题加解决方案替代。"),
]


def fail(message: str) -> int:
    print(f"error: {message}", file=sys.stderr)
    return 2


def load_rows(path: Path) -> list[dict]:
    if not path.is_file():
        raise ValueError(f"input file not found: {path}")
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            if not reader.fieldnames:
                raise ValueError("CSV file has no header row")
            missing = [c for c in ("scenario", "transcript") if c not in reader.fieldnames]
            if missing:
                raise ValueError(f"CSV missing required column(s): {', '.join(missing)}")
            return list(reader)
    if suffix == ".json":
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        rows = data.get("rows") if isinstance(data, dict) else data
        if not isinstance(rows, list) or not rows or not all(isinstance(r, dict) for r in rows):
            raise ValueError("JSON input must be a list of objects or an object with a 'rows' list")
        missing = [c for c in ("scenario", "transcript") if any(c not in r for r in rows)]
        if missing:
            raise ValueError(f"JSON rows missing required field(s): {', '.join(sorted(set(missing)))}")
        return rows
    raise ValueError(f"unsupported input format '{suffix}'; use .csv or .json (convert .xlsx to .csv first)")


def applicable_dimensions(scenario: str, transcript: str) -> list[str]:
    dims = list(APPLICABLE[scenario])
    if scenario == "全流程" and COMPLAINT_CONTEXT_RE.search(transcript):
        dims.append("问题处理")
    return dims


def score_row(row: dict, index: int) -> dict:
    scenario = str(row.get("scenario") or "").strip()
    transcript = str(row.get("transcript") or "").strip()
    row_id = str(row.get("row_id") or f"row{index}").strip()
    if scenario not in ALLOWED_SCENARIOS:
        raise ValueError(
            f"{row_id}: unknown scenario '{scenario}'; allowed: {', '.join(ALLOWED_SCENARIOS)}"
        )
    if not transcript:
        raise ValueError(f"{row_id}: transcript is empty")

    dims = {}
    weighted_sum = 0.0
    weight_total = 0
    recommendations: list[str] = []
    for name in applicable_dimensions(scenario, transcript):
        spec = DIMENSIONS[name]
        matched, missing = [], []
        for label, pattern, suggestion in spec["groups"]:
            hit = re.search(pattern, transcript)
            if hit:
                matched.append({"cue": label, "evidence": hit.group(0)})
            else:
                missing.append(label)
                recommendations.append(f"[{name}] {suggestion}")
        score = round(100.0 * len(matched) / len(spec["groups"]), 1) if spec["groups"] else 0.0
        dims[name] = {
            "score": score,
            "weight": spec["weight"],
            "matched": matched,
            "missing": missing,
        }
        weighted_sum += score * spec["weight"]
        weight_total += spec["weight"]
    total = weighted_sum / weight_total if weight_total else 0.0

    penalties = []
    deduction = 0
    for label, pattern, points, suggestion in PENALTIES:
        hit = re.search(pattern, transcript)
        if hit:
            penalties.append({"type": label, "evidence": hit.group(0), "points": points})
            deduction += points
            recommendations.append(f"[{label}] {suggestion}")
    # "不知道/不清楚" is only a problem when no follow-up action is offered.
    if re.search(r"我不知道|不清楚", transcript) and not re.search(
        r"我确认一下|我帮您问|马上问|我去确认|帮您查一下", transcript
    ):
        penalties.append({"type": "推脱-未跟进", "evidence": "我不知道/不清楚且无跟进动作", "points": 5})
        deduction += 5
        recommendations.append("[推脱-未跟进] 不确定时要说明跟进行动，如“我确认一下，马上回复您”。")

    deduction = min(deduction, 30)
    total = max(0.0, round(total - deduction, 1))
    grade = "A" if total >= 90 else "B" if total >= 75 else "C" if total >= 60 else "D"
    sufficient = len(transcript) >= 30
    return {
        "row_id": row_id,
        "employee_label": str(row.get("employee_label") or "").strip(),
        "scenario": scenario,
        "total_score": total,
        "grade": grade,
        "evidence_sufficient": sufficient,
        "evidence_note": "" if sufficient else "转写过短（<30字），结果仅供参考，需结合完整记录人工复核。",
        "dimensions": dims,
        "penalties": penalties,
        "penalty_deduction": deduction,
        "recommendations": recommendations,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Score restaurant staff service transcripts (CSV/JSON input).")
    parser.add_argument("--input", required=True, help="input .csv or .json file with scenario/transcript columns")
    parser.add_argument("--output", default="", help="optional output .json path; prints to stdout when omitted")
    args = parser.parse_args(argv)

    try:
        rows = load_rows(Path(args.input))
        if not rows:
            return fail("input contains no data rows")
        scored = [score_row(row, i + 1) for i, row in enumerate(rows)]
    except (ValueError, json.JSONDecodeError, OSError) as exc:
        return fail(str(exc))

    result = {
        "input": args.input,
        "scenarios": ALLOWED_SCENARIOS,
        "summary": {
            "rows": len(scored),
            "mean_total_score": round(sum(r["total_score"] for r in scored) / len(scored), 1),
        },
        "rows": scored,
    }
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        out = Path(args.output)
        try:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(text + "\n", encoding="utf-8")
            # Output validation: the written file must parse and match the row count.
            check = json.loads(out.read_text(encoding="utf-8"))
            if len(check.get("rows", [])) != len(scored):
                return fail("output validation failed: row count mismatch")
        except OSError as exc:
            return fail(str(exc))
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
