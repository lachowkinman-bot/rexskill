#!/usr/bin/env python3
"""Score restaurant QSC (Quality / Service / Cleanliness) check sheets.

Deterministic, stdlib-only. Reads a CSV check sheet, validates every row
before writing anything, computes per-dimension and weighted overall
scores per store, flags critical-item failures, and verifies its own
output by re-reading it.

Input CSV columns (header row required, utf-8 / utf-8-sig):
    required: store_id, dimension, max_score, score
    optional: check_date (YYYY-MM-DD), item_name, critical (1/0, yes/no,
              true/false, Y/N, 是/否), inspector, evidence
dimension accepts Q/Quality/质量, S/Service/服务, C/Cleanliness/清洁
(case-insensitive).

Exit codes: 0 = success, 2 = input/argument invalid (no output written),
1 = output write or output verification failed.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

DIMENSIONS = ("Q", "S", "C")
DIMENSION_ALIASES = {
    "q": "Q",
    "quality": "Q",
    "质量": "Q",
    "s": "S",
    "service": "S",
    "服务": "S",
    "c": "C",
    "cleanliness": "C",
    "clean": "C",
    "清洁": "C",
}
REQUIRED_COLUMNS = ("store_id", "dimension", "max_score", "score")
OPTIONAL_COLUMNS = ("check_date", "item_name", "critical", "inspector", "evidence")
CRITICAL_TRUE = {"1", "true", "yes", "y", "是"}
CRITICAL_FALSE = {"0", "false", "no", "n", "否", ""}
DEFAULT_WEIGHTS = {"Q": 1 / 3, "S": 1 / 3, "C": 1 / 3}


def parse_weights(raw: str | None) -> dict[str, float]:
    """Parse --weights 'Q=0.4,S=0.3,C=0.3'; raise ValueError on any problem."""
    if raw is None:
        return dict(DEFAULT_WEIGHTS)
    weights: dict[str, float] = {}
    for part in raw.split(","):
        part = part.strip()
        if not part or "=" not in part:
            raise ValueError(f"weights 格式错误: {part!r}，应如 Q=0.4,S=0.3,C=0.3")
        dim_raw, value_raw = part.split("=", 1)
        dim = DIMENSION_ALIASES.get(dim_raw.strip().lower())
        if dim is None:
            raise ValueError(f"weights 中未知维度: {dim_raw.strip()!r}（只能是 Q/S/C）")
        if dim in weights:
            raise ValueError(f"weights 中维度重复: {dim}")
        try:
            value = float(value_raw.strip())
        except ValueError:
            raise ValueError(f"weights 中 {dim} 的值不是数字: {value_raw.strip()!r}") from None
        if value < 0:
            raise ValueError(f"weights 中 {dim} 的值不能为负数: {value}")
        weights[dim] = value
    missing = [d for d in DIMENSIONS if d not in weights]
    if missing:
        raise ValueError(f"weights 缺少维度 {missing}，给出 --weights 时须同时给出 Q/S/C")
    total = sum(weights.values())
    if abs(total - 1.0) > 1e-6:
        raise ValueError(f"weights 之和须为 1.0，当前为 {total:.6g}")
    return weights


def parse_critical(raw: str, row_no: int) -> bool:
    value = raw.strip().lower()
    if value in CRITICAL_TRUE:
        return True
    if value in CRITICAL_FALSE:
        return False
    raise ValueError(f"第 {row_no} 行 critical 值无法识别: {raw!r}（用 1/0 或 是/否）")


def load_rows(input_path: Path) -> tuple[list[dict], list[str], list[str]]:
    """Read and validate all rows. Returns (rows, errors, warnings).

    Every problem is collected with its 1-based CSV line number so the
    caller can fix the sheet in one pass instead of one error at a time.
    """
    errors: list[str] = []
    warnings: list[str] = []
    rows: list[dict] = []
    seen_keys: dict[tuple, int] = {}

    with input_path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None:
            return [], ["文件为空：缺少表头行"], warnings
        fieldnames = [name.strip() if name else name for name in reader.fieldnames]
        missing_cols = [c for c in REQUIRED_COLUMNS if c not in fieldnames]
        if missing_cols:
            return [], [f"缺少必需列 {missing_cols}，必需列为 {list(REQUIRED_COLUMNS)}"], warnings
        unknown_cols = [c for c in fieldnames if c not in REQUIRED_COLUMNS + OPTIONAL_COLUMNS]
        if unknown_cols:
            warnings.append(f"未识别的列将被忽略: {unknown_cols}")

        for line_no, raw in enumerate(reader, start=2):
            if raw is None or all(v is None or str(v).strip() == "" for v in raw.values()):
                continue
            row = {(k.strip() if k else k): (v.strip() if isinstance(v, str) else v)
                   for k, v in raw.items() if k is not None}

            store_id = row.get("store_id") or ""
            if not store_id:
                errors.append(f"第 {line_no} 行 store_id 为空")
                continue
            dim = DIMENSION_ALIASES.get((row.get("dimension") or "").lower())
            if dim is None:
                errors.append(
                    f"第 {line_no} 行 dimension 无法识别: {row.get('dimension')!r}"
                    "（只能是 Q/质量、S/服务、C/清洁）"
                )
                continue
            try:
                max_score = float(row.get("max_score") or "")
                score = float(row.get("score") or "")
            except ValueError:
                errors.append(f"第 {line_no} 行 max_score/score 不是数字: "
                              f"max_score={row.get('max_score')!r} score={row.get('score')!r}")
                continue
            if max_score <= 0:
                errors.append(f"第 {line_no} 行 max_score 必须大于 0，当前为 {max_score:g}")
                continue
            if score < 0 or score > max_score:
                errors.append(f"第 {line_no} 行 score={score:g} 超出范围，应在 0 到 max_score={max_score:g} 之间")
                continue
            try:
                critical = parse_critical(row.get("critical") or "", line_no)
            except ValueError as exc:
                errors.append(str(exc))
                continue

            item_name = row.get("item_name") or ""
            check_date_raw = row.get("check_date") or ""
            check_date = None
            if check_date_raw:
                try:
                    check_date = date.fromisoformat(check_date_raw)
                except ValueError:
                    warnings.append(f"第 {line_no} 行 check_date 不是 YYYY-MM-DD: {check_date_raw!r}，已忽略该日期")
            if item_name and check_date_raw:
                key = (store_id, dim, item_name, check_date_raw)
                if key in seen_keys:
                    errors.append(
                        f"第 {line_no} 行与第 {seen_keys[key]} 行重复"
                        f"（store_id+dimension+item_name+check_date 相同: {key}）"
                    )
                    continue
                seen_keys[key] = line_no

            rows.append({
                "store_id": store_id,
                "dimension": dim,
                "item_name": item_name,
                "max_score": max_score,
                "score": score,
                "critical": critical,
                "check_date": check_date,
                "inspector": row.get("inspector") or "",
                "evidence": row.get("evidence") or "",
            })

    if not errors and not rows:
        errors.append("文件中没有有效数据行")
    return rows, errors, warnings


def grade_for(overall_percent: float) -> str:
    if overall_percent >= 90:
        return "A"
    if overall_percent >= 80:
        return "B"
    if overall_percent >= 70:
        return "C"
    return "D"


def score_stores(rows: list[dict], weights: dict[str, float], critical_threshold: float,
                 allow_missing: bool) -> tuple[list[dict], list[str], list[str]]:
    """Aggregate rows per store. Returns (stores, errors, warnings)."""
    errors: list[str] = []
    warnings: list[str] = []
    by_store: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        by_store[row["store_id"]].append(row)

    stores: list[dict] = []
    for store_id in sorted(by_store):
        store_rows = by_store[store_id]
        present = [d for d in DIMENSIONS if any(r["dimension"] == d for r in store_rows)]
        missing = [d for d in DIMENSIONS if d not in present]
        if missing and not allow_missing:
            errors.append(
                f"门店 {store_id} 缺少维度 {missing} 的检查项；"
                "补齐三维度数据，或确认只比部分维度时加 --allow-missing-dimensions"
            )
            continue
        if missing:
            warnings.append(f"门店 {store_id} 缺少维度 {missing}，总分仅按已有维度折算（权重已重新归一）")

        dimensions: dict[str, dict] = {}
        for dim in present:
            dim_rows = [r for r in store_rows if r["dimension"] == dim]
            obtained = sum(r["score"] for r in dim_rows)
            maximum = sum(r["max_score"] for r in dim_rows)
            dimensions[dim] = {
                "obtained": round(obtained, 2),
                "max": round(maximum, 2),
                "percent": round(obtained / maximum * 100, 1) if maximum else 0.0,
                "items": len(dim_rows),
                "lost": round(maximum - obtained, 2),
            }
            if len(dim_rows) < 3:
                warnings.append(f"门店 {store_id} 的 {dim} 维度只有 {len(dim_rows)} 个检查项，样本偏少仅供参考")

        weight_total = sum(weights[d] for d in present)
        if weight_total <= 0:
            errors.append(f"门店 {store_id} 已有维度的权重之和为 0，无法折算总分")
            continue
        effective_weights = {d: round(weights[d] / weight_total, 6) for d in present}
        overall_raw = sum(dimensions[d]["percent"] * (weights[d] / weight_total) for d in present)
        overall = round(overall_raw, 1)

        critical_failures = []
        for r in store_rows:
            if r["critical"]:
                rate = r["score"] / r["max_score"]
                if rate < critical_threshold:
                    critical_failures.append({
                        "dimension": r["dimension"],
                        "item_name": r["item_name"] or "(未命名检查项)",
                        "score": r["score"],
                        "max_score": r["max_score"],
                        "rate": round(rate, 3),
                        "evidence": r["evidence"],
                    })
        if not any(r["critical"] for r in store_rows):
            warnings.append(f"门店 {store_id} 没有标记任何 critical=1 的关键项，关键项封顶规则不会生效")

        dates = sorted(r["check_date"] for r in store_rows if r["check_date"] is not None)
        if dates and (dates[-1] - dates[0]).days < 7:
            warnings.append(
                f"门店 {store_id} 检查日期范围不足 7 天"
                f"（{dates[0].isoformat()} 至 {dates[-1].isoformat()}），结论只代表本次检查"
            )

        deductions = sorted(
            (r for r in store_rows if r["score"] < r["max_score"]),
            key=lambda r: (-(r["max_score"] - r["score"]), r["score"] / r["max_score"], r["item_name"]),
        )[:5]
        top_deductions = [{
            "dimension": r["dimension"],
            "item_name": r["item_name"] or "(未命名检查项)",
            "score": r["score"],
            "max_score": r["max_score"],
            "lost": round(r["max_score"] - r["score"], 2),
            "critical": r["critical"],
            "evidence": r["evidence"],
        } for r in deductions]

        grade = grade_for(overall)
        capped = bool(critical_failures) and grade != "D"
        if critical_failures:
            grade = "D"
        stores.append({
            "store_id": store_id,
            "overall_percent": overall,
            "grade": grade,
            "grade_capped_by_critical": capped,
            "critical_fail": bool(critical_failures),
            "missing_dimensions": missing,
            "effective_weights": effective_weights,
            "dimensions": dimensions,
            "item_count": len(store_rows),
            "critical_failures": critical_failures,
            "top_deductions": top_deductions,
        })

    stores.sort(key=lambda s: (-s["overall_percent"], len(s["critical_failures"]), s["store_id"]))
    for index, store in enumerate(stores, start=1):
        store["rank"] = index
    # rank first for readable JSON
    stores = [{"rank": s.pop("rank"), **s} for s in stores]
    return stores, errors, warnings


def build_result(input_path: Path, stores: list[dict], weights: dict[str, float],
                 critical_threshold: float, warnings: list[str], item_count: int) -> dict:
    overalls = [s["overall_percent"] for s in stores]
    return {
        "source_file": input_path.name,
        "weights": {d: round(weights[d], 6) for d in DIMENSIONS},
        "critical_threshold": critical_threshold,
        "grade_rule": "A>=90, B>=80, C>=70, D<70; 有关键项得分率低于 critical_threshold 时总评级封顶为 D",
        "stores": stores,
        "warnings": warnings,
        "summary": {
            "store_count": len(stores),
            "item_count": item_count,
            "mean_overall_percent": round(sum(overalls) / len(overalls), 1) if overalls else 0.0,
            "best_store": stores[0]["store_id"] if stores else None,
            "lowest_store": stores[-1]["store_id"] if stores else None,
        },
    }


def write_json(result: dict, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="\n") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def write_csv(result: dict, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fields = ["rank", "store_id", "overall_percent", "grade", "critical_fail",
              "q_percent", "s_percent", "c_percent", "critical_failures", "item_count"]
    with output_path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for s in result["stores"]:
            dims = s["dimensions"]
            writer.writerow({
                "rank": s["rank"],
                "store_id": s["store_id"],
                "overall_percent": s["overall_percent"],
                "grade": s["grade"],
                "critical_fail": str(s["critical_fail"]).lower(),
                "q_percent": dims.get("Q", {}).get("percent", ""),
                "s_percent": dims.get("S", {}).get("percent", ""),
                "c_percent": dims.get("C", {}).get("percent", ""),
                "critical_failures": len(s["critical_failures"]),
                "item_count": s["item_count"],
            })


def verify_output(output_path: Path, fmt: str, expected_stores: int) -> list[str]:
    """Re-read the written output and check it against the computed result."""
    problems: list[str] = []
    try:
        if fmt == "json":
            with output_path.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
            loaded = data.get("stores")
            if not isinstance(loaded, list) or len(loaded) != expected_stores:
                problems.append(f"输出校验失败：JSON 中门店数应为 {expected_stores}")
            elif any("overall_percent" not in s or "grade" not in s for s in loaded):
                problems.append("输出校验失败：JSON 门店记录缺少 overall_percent/grade")
        else:
            with output_path.open("r", encoding="utf-8-sig", newline="") as fh:
                loaded_rows = list(csv.reader(fh))
            if len(loaded_rows) != expected_stores + 1:
                problems.append(f"输出校验失败：CSV 行数应为门店数+表头，实际 {len(loaded_rows)} 行")
    except (OSError, json.JSONDecodeError) as exc:
        problems.append(f"输出校验失败：无法重新读取输出文件（{exc}）")
    if output_path.exists() and output_path.stat().st_size == 0:
        problems.append("输出校验失败：输出文件为空")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="计算餐饮门店 QSC（质量/服务/清洁）检查评分：输入检查表 CSV，输出各门店总分、分维度得分与扣分项。"
    )
    parser.add_argument("--input", required=True, help="输入检查表 CSV 路径，如 qsc_check.csv")
    parser.add_argument("--output", required=True, help="输出路径，如 scores.json 或 scores.csv")
    parser.add_argument("--format", choices=("json", "csv"), default="json",
                        help="输出格式（默认 json；csv 仅含各门店总分与分维度得分行）")
    parser.add_argument("--weights", default=None,
                        help="三维度权重，如 'Q=0.4,S=0.3,C=0.3'，之和须为 1；不给时默认三维度等权")
    parser.add_argument("--critical-threshold", type=float, default=0.6,
                        help="关键项得分率低于此值即触发封顶（默认 0.6）")
    parser.add_argument("--allow-missing-dimensions", action="store_true",
                        help="允许门店缺少某些维度（总分按已有维度重新归一权重，并在结果中标注）")
    args = parser.parse_args(argv)

    try:
        weights = parse_weights(args.weights)
    except ValueError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2
    if not 0 < args.critical_threshold <= 1:
        print(f"错误：--critical-threshold 须在 (0, 1] 之间，当前为 {args.critical_threshold}", file=sys.stderr)
        return 2

    input_path = Path(args.input)
    if input_path.suffix.lower() != ".csv":
        print(f"错误：输入必须是 .csv 文件，当前为 {args.input!r}", file=sys.stderr)
        return 2
    if not input_path.is_file():
        print(f"错误：输入文件不存在或不是文件: {args.input}", file=sys.stderr)
        return 2

    try:
        rows, errors, warnings = load_rows(input_path)
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        print(f"错误：读取输入失败（{exc}）", file=sys.stderr)
        return 2
    if errors:
        for err in errors:
            print(f"输入错误：{err}", file=sys.stderr)
        return 2

    stores, errors, score_warnings = score_stores(
        rows, weights, args.critical_threshold, args.allow_missing_dimensions)
    warnings.extend(score_warnings)
    if errors:
        for err in errors:
            print(f"输入错误：{err}", file=sys.stderr)
        return 2
    if not stores:
        print("错误：没有任何门店可以评分", file=sys.stderr)
        return 2

    result = build_result(input_path, stores, weights, args.critical_threshold, warnings, len(rows))
    output_path = Path(args.output)
    try:
        if args.format == "json":
            write_json(result, output_path)
        else:
            write_csv(result, output_path)
    except OSError as exc:
        print(f"错误：写入输出失败（{exc}）", file=sys.stderr)
        return 1

    problems = verify_output(output_path, args.format, len(stores))
    if problems:
        for problem in problems:
            print(problem, file=sys.stderr)
        return 1

    for warning in warnings:
        print(f"警告：{warning}", file=sys.stderr)
    print(f"已完成 {len(stores)} 家门店评分（{len(rows)} 个检查项），输出: {output_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
