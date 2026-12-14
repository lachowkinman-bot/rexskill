#!/usr/bin/env python3
"""Build a unified multi-store regional promotion schedule.

Reads a promotion list (CSV) and an optional blackout list (CSV),
places fixed-date campaigns first, then schedules the rest by
priority, shifting start dates forward (duration unchanged) until
store overlap/gap, regional concurrency, blackout and lead-time
rules all pass. Writes schedule.csv, conflicts.csv, schedule.md
and summary.json to the output directory.

Exit codes:
  0  every campaign scheduled (rescheduling allowed)
  2  invalid input or arguments
  3  valid input but unresolved conflicts / no feasible slot remain
  4  output write failure
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

REQUIRED_COLUMNS = [
    "campaign_id",
    "campaign_name",
    "region",
    "stores",
    "start_date",
    "end_date",
    "priority",
]
TRUE_VALUES = {"yes", "true", "1", "y", "是"}
FALSE_VALUES = {"no", "false", "0", "n", "否", ""}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class InputError(Exception):
    """User-fixable input problem (exit 2)."""


def parse_date(value: str, where: str) -> date:
    text = (value or "").strip()
    if not DATE_RE.match(text):
        raise InputError(f"{where}: date must be YYYY-MM-DD, got {value!r}")
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise InputError(f"{where}: invalid date {value!r} ({exc})") from exc


def parse_int(value: str, where: str) -> int:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError) as exc:
        raise InputError(f"{where}: expected integer, got {value!r}") from exc


def read_csv(path: Path, required: list[str]) -> list[dict]:
    if not path.is_file():
        raise InputError(f"input file not found: {path}")
    try:
        with path.open(newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            fields = [c.strip() for c in (reader.fieldnames or [])]
        missing = [c for c in required if c not in fields]
    except OSError as exc:
        raise InputError(f"cannot read {path}: {exc}") from exc
    if missing:
        raise InputError(f"{path}: missing required column(s): {', '.join(missing)}")
    rows = []
    with path.open(newline="", encoding="utf-8-sig") as handle:
        for line_no, raw in enumerate(csv.DictReader(handle), start=2):
            if raw is None or all(v is None or str(v).strip() == "" for v in raw.values()):
                continue
            rows.append((line_no, {k.strip(): (v or "").strip() if isinstance(v, str) else v
                                   for k, v in raw.items() if k is not None}))
    return rows


def load_campaigns(path: Path) -> list[dict]:
    rows = read_csv(path, REQUIRED_COLUMNS)
    if not rows:
        raise InputError(f"{path}: no campaign rows found")
    campaigns = []
    seen_ids = set()
    for line_no, row in rows:
        where = f"{path} line {line_no}"
        campaign_id = row.get("campaign_id", "")
        if not campaign_id:
            raise InputError(f"{where}: campaign_id is empty")
        if campaign_id in seen_ids:
            raise InputError(f"{where}: duplicate campaign_id {campaign_id!r}")
        seen_ids.add(campaign_id)
        stores = [s.strip() for s in re.split(r"[;；|]", row.get("stores", "")) if s.strip()]
        if not stores:
            raise InputError(f"{where}: stores is empty for campaign {campaign_id}")
        start = parse_date(row.get("start_date", ""), f"{where} start_date")
        end = parse_date(row.get("end_date", ""), f"{where} end_date")
        if end < start:
            raise InputError(f"{where}: end_date {end} is before start_date {start}")
        prep_lead = None
        if row.get("prep_lead_days"):
            prep_lead = parse_int(row["prep_lead_days"], f"{where} prep_lead_days")
            if prep_lead < 0:
                raise InputError(f"{where}: prep_lead_days must be >= 0")
        raw_flag = (row.get("inflexible") or "").strip().lower()
        if raw_flag in TRUE_VALUES:
            inflexible = True
        elif raw_flag in FALSE_VALUES:
            inflexible = False
        else:
            raise InputError(f"{where}: inflexible must be yes/no, got {row.get('inflexible')!r}")
        campaigns.append({
            "campaign_id": campaign_id,
            "campaign_name": row.get("campaign_name", ""),
            "region": row.get("region", ""),
            "stores": stores,
            "requested_start": start,
            "requested_end": end,
            "duration_days": (end - start).days + 1,
            "priority": parse_int(row.get("priority", ""), f"{where} priority"),
            "prep_lead_days": prep_lead,
            "inflexible": inflexible,
        })
        if not campaigns[-1]["campaign_name"] or not campaigns[-1]["region"]:
            raise InputError(f"{where}: campaign_name and region must not be empty")
    return campaigns


def load_blackouts(path: Path | None) -> list[dict]:
    if path is None:
        return []
    rows = read_csv(path, ["date"])
    blackouts = []
    for line_no, row in rows:
        where = f"{path} line {line_no}"
        blackouts.append({
            "date": parse_date(row.get("date", ""), f"{where} date"),
            "region": row.get("region", ""),  # empty means global
            "label": row.get("label", ""),
        })
    return blackouts


def date_range_inclusive(start: date, end: date):
    day = start
    while day <= end:
        yield day
        day += timedelta(days=1)


def find_reasons(campaign, start, placed, blackouts, params, as_of):
    """Return rule violations for placing campaign at start against placed list."""
    end = start + timedelta(days=campaign["duration_days"] - 1)
    reasons = []
    prep_lead = campaign["prep_lead_days"]
    if prep_lead is None:
        prep_lead = params["default_prep_lead_days"]
    if as_of is not None and (start - as_of).days < prep_lead:
        reasons.append(
            f"prep_lead: scheduled_start {start} is {(start - as_of).days}d after "
            f"as_of {as_of}, need >= {prep_lead}d"
        )
    for blackout in blackouts:
        if blackout["date"] >= start and blackout["date"] <= end and (
            blackout["region"] == "" or blackout["region"] == campaign["region"]
        ):
            label = blackout["label"] or "blackout"
            reasons.append(f"blackout:{blackout['date']} ({label})")
    for day in date_range_inclusive(start, end):
        region_count = sum(
            1 for p in placed
            if p["region"] == campaign["region"] and p["scheduled_start"] <= day <= p["scheduled_end"]
        )
        if region_count >= params["max_per_region"]:
            reasons.append(
                f"region_concurrency:{day} region {campaign['region']} already has "
                f"{region_count} campaign(s), limit {params['max_per_region']}"
            )
            break
    for other in placed:
        shared = sorted(set(campaign["stores"]) & set(other["stores"]))
        if not shared:
            continue
        other_start = other["scheduled_start"]
        other_end = other["scheduled_end"]
        if start <= other_end and other_start <= end:
            if params["max_per_store"] == 1:
                reasons.append(
                    f"store_overlap: store(s) {','.join(shared)} overlap with "
                    f"{other['campaign_id']} ({other_start}..{other_end})"
                )
        else:
            if end < other_start:
                gap = (other_start - end).days - 1
            else:
                gap = (start - other_end).days - 1
            if gap < params["min_gap_days"]:
                reasons.append(
                    f"store_gap: store(s) {','.join(shared)} gap to "
                    f"{other['campaign_id']} is {gap}d, need >= {params['min_gap_days']}d"
                )
    # Per-store daily cap matters when max_per_store > 1 (with 1, the
    # store_overlap reasons above already cover the same violations).
    if params["max_per_store"] > 1:
        capped = False
        for day in date_range_inclusive(start, end):
            if capped:
                break
            for store in campaign["stores"]:
                count = sum(
                    1 for p in placed
                    if store in p["stores"] and p["scheduled_start"] <= day <= p["scheduled_end"]
                )
                if count >= params["max_per_store"]:
                    reasons.append(
                        f"store_concurrency:{day} store {store} already has "
                        f"{count} campaign(s), limit {params['max_per_store']}"
                    )
                    capped = True
                    break
    return reasons


def schedule(campaigns, blackouts, params, as_of):
    placed = []
    results = {}

    def record(campaign, status, scheduled_start, reasons_at_requested):
        if scheduled_start is None:
            scheduled_end = None
            shift = None
        else:
            scheduled_end = scheduled_start + timedelta(days=campaign["duration_days"] - 1)
            shift = (scheduled_start - campaign["requested_start"]).days
        row = {
            "campaign_id": campaign["campaign_id"],
            "campaign_name": campaign["campaign_name"],
            "region": campaign["region"],
            "stores": ";".join(campaign["stores"]),
            "priority": campaign["priority"],
            "requested_start": campaign["requested_start"].isoformat(),
            "requested_end": campaign["requested_end"].isoformat(),
            "scheduled_start": scheduled_start.isoformat() if scheduled_start else "",
            "scheduled_end": scheduled_end.isoformat() if scheduled_end else "",
            "duration_days": campaign["duration_days"],
            "status": status,
            "shift_days": shift if shift is not None else "",
            "reasons": reasons_at_requested,
            "prep_lead_days": campaign["prep_lead_days"]
            if campaign["prep_lead_days"] is not None else params["default_prep_lead_days"],
            "lead_checked": "yes" if as_of is not None else "not_checked",
        }
        results[campaign["campaign_id"]] = row
        return row

    def place(campaign, start):
        placed.append({
            "campaign_id": campaign["campaign_id"],
            "region": campaign["region"],
            "stores": campaign["stores"],
            "scheduled_start": start,
            "scheduled_end": start + timedelta(days=campaign["duration_days"] - 1),
        })

    fixed = [c for c in campaigns if c["inflexible"]]
    flexible = [c for c in campaigns if not c["inflexible"]]
    for campaign in fixed:
        reasons = find_reasons(campaign, campaign["requested_start"], placed, blackouts, params, as_of)
        place(campaign, campaign["requested_start"])
        record(campaign, "unresolved_conflict" if reasons else "scheduled",
               campaign["requested_start"], reasons)

    flexible.sort(key=lambda c: (-c["priority"], c["requested_start"], c["campaign_id"]))
    for campaign in flexible:
        prep_lead = campaign["prep_lead_days"]
        if prep_lead is None:
            prep_lead = params["default_prep_lead_days"]
        earliest = campaign["requested_start"]
        if as_of is not None:
            earliest = max(earliest, as_of + timedelta(days=prep_lead))
        reasons_at_requested = find_reasons(
            campaign, campaign["requested_start"], placed, blackouts, params, as_of)
        found = None
        for offset in range(0, params["search_window_days"] + 1):
            candidate = earliest + timedelta(days=offset)
            if not find_reasons(campaign, candidate, placed, blackouts, params, as_of):
                found = candidate
                break
        if found is None:
            record(campaign, "unscheduled", None,
                   reasons_at_requested + ["no_feasible_slot_within_search_window"])
        else:
            place(campaign, found)
            record(campaign, "scheduled" if found == campaign["requested_start"] else "rescheduled",
                   found, reasons_at_requested)

    ordered = [results[c["campaign_id"]] for c in campaigns]
    validation_conflicts = validate_all(placed, blackouts, params, as_of, {c["campaign_id"]: c for c in campaigns})
    return ordered, validation_conflicts


def validate_all(placed, blackouts, params, as_of, by_id):
    conflicts = []
    for i, current in enumerate(placed):
        campaign = by_id[current["campaign_id"]]
        reasons = find_reasons(
            campaign, current["scheduled_start"],
            [p for j, p in enumerate(placed) if j != i],
            blackouts, params, as_of)
        for reason in reasons:
            conflicts.append({"campaign_id": current["campaign_id"], "issue": reason})
    return conflicts


def write_outputs(rows, validation_conflicts, params, as_of, output_dir: Path):
    output_dir.mkdir(parents=True, exist_ok=True)
    counts = defaultdict(int)
    for row in rows:
        counts[row["status"]] += 1
    schedule_fields = [
        "campaign_id", "campaign_name", "region", "stores", "priority",
        "requested_start", "requested_end", "scheduled_start", "scheduled_end",
        "duration_days", "status", "shift_days", "prep_lead_days", "lead_checked",
    ]
    with (output_dir / "schedule.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=schedule_fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row[k] for k in schedule_fields})
    with (output_dir / "conflicts.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["campaign_id", "campaign_name", "status", "issue_types",
                         "detail", "requested_start", "requested_end",
                         "scheduled_start", "scheduled_end", "shift_days"])
        for row in rows:
            reasons = row["reasons"]
            if row["status"] != "scheduled" or reasons:
                issue_types = ";".join(sorted({r.split(":", 1)[0] for r in reasons}))
                writer.writerow([
                    row["campaign_id"], row["campaign_name"], row["status"], issue_types,
                    " | ".join(reasons), row["requested_start"], row["requested_end"],
                    row["scheduled_start"], row["scheduled_end"], row["shift_days"],
                ])
    summary = {
        "total_campaigns": len(rows),
        "counts_by_status": dict(counts),
        "as_of": as_of.isoformat() if as_of else None,
        "params": params,
        "validation_conflicts": validation_conflicts,
        "campaigns": rows,
    }
    (output_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# 区域促销统一排期结果",
        "",
        f"- 基准日: {as_of.isoformat() if as_of else '未提供（提前量未检查）'}",
        f"- 规则: 同店每日上限 {params['max_per_store']}，同区域每日上限 {params['max_per_region']}，"
        f"同店最小间隔 {params['min_gap_days']} 天，默认提前量 {params['default_prep_lead_days']} 天",
        f"- 汇总: 共 {len(rows)} 场，"
        + "，".join(f"{k} {v} 场" for k, v in sorted(counts.items())),
        f"- 复检冲突: {len(validation_conflicts)} 项",
        "",
        "## 统一排期总表",
        "",
        "| 活动编号 | 活动名称 | 区域 | 门店 | 原定日期 | 排定日期 | 状态 | 平移天数 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        name = row["campaign_name"].replace("|", "/")
        requested = f"{row['requested_start']} 至 {row['requested_end']}"
        scheduled = (f"{row['scheduled_start']} 至 {row['scheduled_end']}"
                     if row["scheduled_start"] else "未排定")
        lines.append(
            f"| {row['campaign_id']} | {name} | {row['region']} | {row['stores']} | "
            f"{requested} | {scheduled} | {row['status']} | {row['shift_days']} |")
    lines += ["", "## 冲突与调期说明", ""]
    mentioned = False
    for row in rows:
        if row["reasons"]:
            mentioned = True
            detail = "; ".join(row["reasons"])
            lines.append(f"- {row['campaign_id']}（{row['status']}）：{detail}")
    if not mentioned:
        lines.append("- 无调期或冲突记录。")
    lines += ["", "## 未解决冲突", ""]
    unresolved = [r for r in rows if r["status"] in {"unresolved_conflict", "unscheduled"}]
    if unresolved:
        for row in unresolved:
            lines.append(f"- {row['campaign_id']} {row['campaign_name']}：状态 {row['status']}，"
                         "需人工决定提前、取消或缩短。")
    else:
        lines.append("- 无未解决冲突。")
    lines.append("")
    (output_dir / "schedule.md").write_text("\n".join(lines), encoding="utf-8")
    return counts


def build_parser():
    parser = argparse.ArgumentParser(
        description="Build a unified multi-store regional promotion schedule.")
    parser.add_argument("--input", required=True, help="promotion list CSV")
    parser.add_argument("--blackout", default=None, help="blackout dates CSV (optional)")
    parser.add_argument("--as-of", default=None, help="reference date YYYY-MM-DD for lead-time checks")
    parser.add_argument("--output-dir", required=True, help="output directory")
    parser.add_argument("--max-per-store", type=int, default=1)
    parser.add_argument("--max-per-region", type=int, default=2)
    parser.add_argument("--min-gap-days", type=int, default=1)
    parser.add_argument("--default-prep-lead-days", type=int, default=7)
    parser.add_argument("--search-window-days", type=int, default=180)
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    params = {
        "max_per_store": args.max_per_store,
        "max_per_region": args.max_per_region,
        "min_gap_days": args.min_gap_days,
        "default_prep_lead_days": args.default_prep_lead_days,
        "search_window_days": args.search_window_days,
    }
    for key, value in params.items():
        minimum = 1 if key in {"max_per_store", "max_per_region"} else 0
        if value < minimum:
            print(f"error: --{key.replace('_', '-')} must be >= {minimum}", file=sys.stderr)
            return 2
    try:
        as_of = parse_date(args.as_of, "--as-of") if args.as_of else None
        campaigns = load_campaigns(Path(args.input))
        blackouts = load_blackouts(Path(args.blackout) if args.blackout else None)
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    rows, validation_conflicts = schedule(campaigns, blackouts, params, as_of)
    try:
        counts = write_outputs(rows, validation_conflicts, params, as_of, Path(args.output_dir))
        for name in ("schedule.csv", "conflicts.csv", "schedule.md", "summary.json"):
            written = Path(args.output_dir) / name
            if not written.is_file() or written.stat().st_size == 0:
                raise OSError(f"output missing or empty: {name}")
    except OSError as exc:
        print(f"error: cannot write outputs: {exc}", file=sys.stderr)
        return 4
    unresolved = counts.get("unresolved_conflict", 0) + counts.get("unscheduled", 0)
    print(f"total={len(rows)} scheduled={counts.get('scheduled', 0)} "
          f"rescheduled={counts.get('rescheduled', 0)} unresolved={unresolved} "
          f"validation_conflicts={len(validation_conflicts)}")
    if unresolved or validation_conflicts:
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
