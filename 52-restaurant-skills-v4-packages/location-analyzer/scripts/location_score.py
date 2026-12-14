#!/usr/bin/env python3
"""Score and rank candidate restaurant sites from a CSV table.

Deterministic, standard-library only. Exit codes:
  0  success (outputs written and verified non-empty)
  1  data validation failure (missing column/value, non-numeric, out of range,
     duplicate site_id, bad weights)
  2  input/output error (file missing/unreadable, unwritable output,
     no output option given)

Required CSV columns:
  site_id, site_name, footfall_daily, target_ratio, avg_spend,
  rent_monthly, area_sqm, competitors_500m, conversion_rate
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

REQUIRED_COLUMNS = [
    "site_id", "site_name", "footfall_daily", "target_ratio", "avg_spend",
    "rent_monthly", "area_sqm", "competitors_500m", "conversion_rate",
]

DEFAULT_WEIGHTS = {
    "footfall": 0.25,
    "target_match": 0.20,
    "spend_power": 0.15,
    "rent_burden": 0.20,
    "competition": 0.10,
    "conversion": 0.10,
}


def tier(value, thresholds):
    """Score descending thresholds: first threshold met wins. 0 if none."""
    for cut, score in thresholds:
        if value >= cut:
            return score
    return 0


def tier_rent(ratio):
    """Lower rent ratio is better."""
    if ratio is None:
        return 0
    if ratio <= 0.10:
        return 10
    if ratio <= 0.15:
        return 8
    if ratio <= 0.20:
        return 6
    if ratio <= 0.25:
        return 4
    if ratio <= 0.35:
        return 2
    return 1


def tier_competition(count):
    if count <= 0:
        return 10
    if count == 1:
        return 8
    if count == 2:
        return 6
    if count <= 4:
        return 4
    if count <= 6:
        return 2
    return 1


def rating(total):
    if total >= 75:
        return "优先验证"
    if total >= 60:
        return "可谈判"
    if total >= 45:
        return "谨慎"
    return "不建议"


def parse_float(row, field, line_no, errors):
    raw = (row.get(field) or "").strip()
    if raw == "":
        errors.append(f"line {line_no}: field '{field}' is empty")
        return None
    try:
        return float(raw)
    except ValueError:
        errors.append(f"line {line_no}: field '{field}' is not numeric: {raw!r}")
        return None


def load_sites(path):
    """Return (sites, errors). errors non-empty means validation failed."""
    errors = []
    sites = []
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None:
            return [], [f"{path}: empty header row"]
        missing = [c for c in REQUIRED_COLUMNS if c not in reader.fieldnames]
        if missing:
            return [], [f"missing required column(s): {', '.join(missing)}"]
        seen = set()
        for idx, row in enumerate(reader, start=2):
            if row is None or all((v or "").strip() == "" for v in row.values()):
                continue
            site_id = (row.get("site_id") or "").strip()
            site_name = (row.get("site_name") or "").strip()
            if not site_id:
                errors.append(f"line {idx}: field 'site_id' is empty")
            elif site_id in seen:
                errors.append(f"line {idx}: duplicate site_id '{site_id}'")
            seen.add(site_id)
            if not site_name:
                errors.append(f"line {idx}: field 'site_name' is empty")

            footfall = parse_float(row, "footfall_daily", idx, errors)
            target = parse_float(row, "target_ratio", idx, errors)
            spend = parse_float(row, "avg_spend", idx, errors)
            rent = parse_float(row, "rent_monthly", idx, errors)
            area = parse_float(row, "area_sqm", idx, errors)
            conv = parse_float(row, "conversion_rate", idx, errors)
            comp_raw = (row.get("competitors_500m") or "").strip()
            competitors = None
            if comp_raw == "":
                errors.append(f"line {idx}: field 'competitors_500m' is empty")
            else:
                try:
                    competitors = int(float(comp_raw))
                    if float(comp_raw) != competitors:
                        errors.append(f"line {idx}: 'competitors_500m' must be an integer: {comp_raw!r}")
                except ValueError:
                    errors.append(f"line {idx}: field 'competitors_500m' is not numeric: {comp_raw!r}")

            def check(cond, msg):
                if cond:
                    errors.append(f"line {idx}: {msg}")

            check(footfall is not None and footfall < 0, "'footfall_daily' must be >= 0")
            check(target is not None and not (0.0 <= target <= 1.0), "'target_ratio' must be between 0 and 1")
            check(spend is not None and spend <= 0, "'avg_spend' must be > 0")
            check(rent is not None and rent < 0, "'rent_monthly' must be >= 0")
            check(area is not None and area <= 0, "'area_sqm' must be > 0")
            check(conv is not None and not (0.0 <= conv <= 1.0), "'conversion_rate' must be between 0 and 1")
            check(competitors is not None and competitors < 0, "'competitors_500m' must be >= 0")

            if errors:
                continue
            sites.append({
                "site_id": site_id,
                "site_name": site_name,
                "footfall_daily": footfall,
                "target_ratio": target,
                "avg_spend": spend,
                "rent_monthly": rent,
                "area_sqm": area,
                "competitors_500m": competitors,
                "conversion_rate": conv,
            })
    if not sites and not errors:
        errors.append("no data rows found")
    return sites, errors


def load_weights(path):
    """Return (weights, error)."""
    if path is None:
        return dict(DEFAULT_WEIGHTS), None
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as exc:
        return None, f"cannot read weights file: {exc}"
    except json.JSONDecodeError as exc:
        return None, f"weights file is not valid JSON: {exc}"
    if not isinstance(data, dict):
        return None, "weights file must be a JSON object"
    keys = set(data)
    expected = set(DEFAULT_WEIGHTS)
    if keys != expected:
        return None, f"weights keys must be exactly {sorted(expected)}, got {sorted(keys)}"
    try:
        weights = {k: float(v) for k, v in data.items()}
    except (TypeError, ValueError):
        return None, "weights values must be numeric"
    if any(v < 0 for v in weights.values()):
        return None, "weights must be >= 0"
    total = sum(weights.values())
    if abs(total - 1.0) > 1e-6:
        return None, f"weights must sum to 1.0, got {total}"
    return weights, None


def score_site(site, weights, days_per_month):
    effective = site["footfall_daily"] * site["target_ratio"]
    expected_daily = effective * site["conversion_rate"] * site["avg_spend"]
    expected_monthly = expected_daily * days_per_month
    rent_ratio = (site["rent_monthly"] / expected_monthly) if expected_monthly > 0 else None

    crit = {
        "footfall": tier(site["footfall_daily"],
                         ((4000, 10), (2500, 8), (1500, 6), (800, 4), (400, 2), (0, 0 if site["footfall_daily"] == 0 else 1))),
        "target_match": tier(site["target_ratio"],
                             ((0.80, 10), (0.65, 8), (0.50, 6), (0.35, 4), (0.20, 2), (0, 0 if site["target_ratio"] == 0 else 1))),
        "spend_power": tier(site["avg_spend"],
                            ((80, 10), (60, 8), (45, 6), (30, 4), (20, 2), (0, 1))),
        "rent_burden": tier_rent(rent_ratio),
        "competition": tier_competition(site["competitors_500m"]),
        "conversion": tier(site["conversion_rate"],
                           ((0.20, 10), (0.15, 8), (0.10, 6), (0.06, 4), (0.03, 2), (0, 0 if site["conversion_rate"] == 0 else 1))),
    }
    total = round(sum(crit[k] * weights[k] for k in crit) * 10, 1)

    flags = []
    if rent_ratio is not None and rent_ratio > 0.30:
        flags.append(f"租金占比 {rent_ratio:.2%} > 30%")
    if rent_ratio is None:
        flags.append("预期月营收为 0，租金占比无法计算")
    if effective < 800:
        flags.append(f"有效人流 {effective:.0f}/日 < 800")
    if site["competitors_500m"] >= 7:
        flags.append(f"500米内竞品 {site['competitors_500m']} 家")
    if site["footfall_daily"] >= 4000 and site["target_ratio"] < 0.35:
        flags.append("总人流高但目标客群占比 < 0.35（过境人流风险）")

    return {
        **site,
        "effective_footfall_daily": round(effective, 1),
        "expected_daily_customers": round(effective * site["conversion_rate"], 1),
        "expected_daily_revenue": round(expected_daily, 2),
        "expected_monthly_revenue": round(expected_monthly, 2),
        "rent_ratio": (round(rent_ratio, 4) if rent_ratio is not None else None),
        "sales_per_sqm_monthly": (round(expected_monthly / site["area_sqm"], 2) if site["area_sqm"] else None),
        "criterion_scores": crit,
        "total_score": total,
        "rating": rating(total),
        "red_flags": flags,
    }


def render_md(scored, weights, days_per_month):
    lines = [
        "# 选址评分结果",
        "",
        f"- 点位数：{len(scored)}；每月营业天数假设：{days_per_month}",
        f"- 权重：{ {k: weights[k] for k in sorted(weights)} }",
        "",
        "| 排名 | 点位 | 总分 | 评级 | 有效人流/日 | 预期日营收 | 租金占比 | 红旗 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for rank, s in enumerate(scored, 1):
        ratio = f"{s['rent_ratio']:.2%}" if s["rent_ratio"] is not None else "n/a"
        flags = "; ".join(s["red_flags"]) if s["red_flags"] else "-"
        lines.append(
            f"| {rank} | {s['site_name']} ({s['site_id']}) | {s['total_score']:.1f} | {s['rating']} "
            f"| {s['effective_footfall_daily']:.0f} | {s['expected_daily_revenue']:.0f} | {ratio} | {flags} |"
        )
    lines += ["", "## 单项分明细", ""]
    header = "| 点位 | " + " | ".join(DEFAULT_WEIGHTS) + " |"
    lines.append(header)
    lines.append("|" + "---|" * (len(DEFAULT_WEIGHTS) + 1))
    for s in scored:
        cells = " | ".join(str(s["criterion_scores"][k]) for k in DEFAULT_WEIGHTS)
        lines.append(f"| {s['site_name']} | {cells} |")
    lines.append("")
    return "\n".join(lines)


def write_output(path_str, text):
    path = Path(path_str)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    if not path.is_file() or path.stat().st_size == 0:
        raise OSError(f"output was not created or is empty: {path}")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Score candidate restaurant sites from a CSV table.")
    ap.add_argument("--input", required=True, help="input CSV of candidate sites")
    ap.add_argument("--output-json", help="write scored results as JSON to this path")
    ap.add_argument("--output-md", help="write a Markdown summary to this path")
    ap.add_argument("--weights", help="JSON file with criterion weights summing to 1.0")
    ap.add_argument("--days-per-month", type=int, default=30, help="assumed operating days per month (default 30)")
    args = ap.parse_args(argv)

    if not args.output_json and not args.output_md:
        ap.error("at least one of --output-json / --output-md is required")
    if args.days_per_month <= 0:
        print("error: --days-per-month must be > 0", file=sys.stderr)
        return 2

    weights, w_err = load_weights(args.weights)
    if w_err:
        print(f"error: {w_err}", file=sys.stderr)
        return 1

    in_path = Path(args.input)
    if not in_path.is_file():
        print(f"error: input file not found: {args.input}", file=sys.stderr)
        return 2
    try:
        sites, errors = load_sites(in_path)
    except OSError as exc:
        print(f"error: cannot read input: {exc}", file=sys.stderr)
        return 2
    if errors:
        for err in errors:
            print(f"error: {err}", file=sys.stderr)
        return 1

    scored = sorted(
        (score_site(s, weights, args.days_per_month) for s in sites),
        key=lambda s: (-s["total_score"], s["site_id"]),
    )

    try:
        if args.output_json:
            payload = {
                "weights": weights,
                "days_per_month": args.days_per_month,
                "sites": scored,
            }
            write_output(args.output_json, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
        if args.output_md:
            write_output(args.output_md, render_md(scored, weights, args.days_per_month) + "\n")
    except OSError as exc:
        print(f"error: cannot write output: {exc}", file=sys.stderr)
        return 2

    for rank, s in enumerate(scored, 1):
        flags = "; ".join(s["red_flags"]) if s["red_flags"] else "-"
        print(f"{rank}. {s['site_name']} ({s['site_id']}) score={s['total_score']:.1f} "
              f"rating={s['rating']} effective_footfall={s['effective_footfall_daily']:.0f} flags={flags}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
