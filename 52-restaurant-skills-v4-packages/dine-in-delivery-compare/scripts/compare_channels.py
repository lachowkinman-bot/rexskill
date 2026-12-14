#!/usr/bin/env python3
"""Deterministic dine-in vs delivery channel comparison.

Reads a user-supplied CSV/TSV/JSON file, validates it, and computes
per-channel orders, revenue, average ticket, shares, rating, wait time
and (when item data is present) item quantity shares. Standard library
only; no paths or data are hardcoded.

Two row modes are accepted:
  * aggregated: an ``orders`` column is present; each row is a group
    (e.g. one day x channel). Rating/wait are weighted by orders, or by
    an explicit ``rating_n`` column for rating when provided.
  * order_level: no ``orders`` column; each row is one order.

Exit codes: 0 success; 2 input/usage validation error; 1 output or
unexpected internal error.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

CHANNEL_ALIASES = {"channel", "渠道", "用餐方式", "方式"}
DATE_ALIASES = {"date", "日期", "day"}
ORDERS_ALIASES = {"orders", "订单数", "订单量", "order_count", "ordercount"}
REVENUE_ALIASES = {"revenue", "营业额", "销售额", "金额", "amount", "收入", "实收"}
ITEM_ALIASES = {"item", "菜品", "商品", "品类", "产品"}
QUANTITY_ALIASES = {"quantity", "数量", "销量", "份数", "qty"}
RATING_ALIASES = {"rating", "满意度", "评分", "ratingscore", "rating_score"}
RATING_N_ALIASES = {"rating_n", "评分人数", "评价数", "ratingcount", "rating_count"}
WAIT_ALIASES = {
    "wait_min", "等待分钟", "等待时长", "出餐等待", "配送时长",
    "等待", "wait", "waitminutes",
}

DINE_IN_VALUES = {"堂食", "店内", "dinein", "instore", "dine", "in-store"}
DELIVERY_VALUES = {"外卖", "外送", "delivery", "takeaway", "takeout", "take-out"}


class InputError(Exception):
    """Raised for any user-input validation failure (exit code 2)."""


def _norm_key(key: object) -> str:
    return str(key).strip().lower().replace(" ", "").replace("_", "")


def _alias_index(headers: list[str], aliases: set[str]) -> str | None:
    wanted = {_norm_key(a) for a in aliases}
    for header in headers:
        if _norm_key(header) in wanted:
            return header
    return None


def _norm_channel(value: object) -> str | None:
    text = str(value).strip().lower().replace("_", "").replace("-", "").replace(" ", "")
    if text in {_norm_key(v) for v in DINE_IN_VALUES}:
        return "dine_in"
    if text in {_norm_key(v) for v in DELIVERY_VALUES}:
        return "delivery"
    return None


def _parse_number(value: object, field: str, where: str, errors: list[str]) -> float | None:
    if value is None or (isinstance(value, str) and value.strip() == ""):
        return None
    try:
        return float(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        errors.append(f"{where}: field '{field}' is not numeric: {value!r}")
        return None


def load_rows(path: Path) -> tuple[list[dict], list[str]]:
    if not path.is_file():
        raise InputError(f"input file not found: {path}")
    suffix = path.suffix.lower()
    try:
        if suffix == ".json":
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            rows = data.get("rows") if isinstance(data, dict) else data
            if not isinstance(rows, list) or not rows or not all(isinstance(r, dict) for r in rows):
                raise InputError("JSON input must be a non-empty list of objects or {'rows': [...]}")
            headers = list(rows[0].keys())
            for row in rows[1:]:
                for key in row:
                    if key not in headers:
                        headers.append(key)
            return rows, headers
        if suffix in {".csv", ".tsv"}:
            text = path.read_text(encoding="utf-8-sig")
            delimiter = "\t" if suffix == ".tsv" else ","
            reader = csv.DictReader(text.splitlines(), delimiter=delimiter)
            if not reader.fieldnames:
                raise InputError("input file has no header row")
            rows = [dict(r) for r in reader if any((v or "").strip() for v in r.values())]
            if not rows:
                raise InputError("input file contains no data rows")
            return rows, list(reader.fieldnames)
    except UnicodeDecodeError as exc:
        raise InputError(f"input file is not valid UTF-8 text: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise InputError(f"input JSON is invalid: {exc}") from exc
    raise InputError(f"unsupported input extension '{suffix}'; use .csv, .tsv or .json")


def compare(rows: list[dict], headers: list[str]) -> dict:
    errors: list[str] = []
    warnings: list[str] = []

    col = {
        "channel": _alias_index(headers, CHANNEL_ALIASES),
        "date": _alias_index(headers, DATE_ALIASES),
        "orders": _alias_index(headers, ORDERS_ALIASES),
        "revenue": _alias_index(headers, REVENUE_ALIASES),
        "item": _alias_index(headers, ITEM_ALIASES),
        "quantity": _alias_index(headers, QUANTITY_ALIASES),
        "rating": _alias_index(headers, RATING_ALIASES),
        "rating_n": _alias_index(headers, RATING_N_ALIASES),
        "wait": _alias_index(headers, WAIT_ALIASES),
    }
    if col["channel"] is None:
        raise InputError(f"missing required channel column (accepted: {sorted(CHANNEL_ALIASES)}); found: {headers}")
    if col["revenue"] is None:
        raise InputError(f"missing required revenue column (accepted: {sorted(REVENUE_ALIASES)}); found: {headers}")

    aggregated = col["orders"] is not None
    mode = "aggregated" if aggregated else "order_level"
    if col["item"] and aggregated and col["quantity"] is None:
        warnings.append("aggregated rows with item but no quantity column: quantity defaults to orders for that row")

    buckets: dict[str, dict] = {}
    unknown_channels: Counter = Counter()
    rating_max: float | None = None

    def bucket(name: str) -> dict:
        if name not in buckets:
            buckets[name] = {
                "orders": 0.0, "revenue": 0.0, "rows": 0,
                "rating_weighted": 0.0, "rating_n": 0.0,
                "wait_weighted": 0.0, "wait_n": 0.0,
                "items": Counter(), "dates": set(),
            }
        return buckets[name]

    for idx, row in enumerate(rows, start=2):  # +1 for header, +1 header row itself
        where = f"row {idx}"
        channel = _norm_channel(row.get(col["channel"], ""))
        if channel is None:
            raw = str(row.get(col["channel"], "")).strip()
            if raw:
                unknown_channels[raw] += 1
            else:
                errors.append(f"{where}: empty channel value")
            continue
        b = bucket(channel)
        b["rows"] += 1

        if col["date"]:
            date_value = str(row.get(col["date"], "")).strip()
            if date_value:
                b["dates"].add(date_value)

        if aggregated:
            orders = _parse_number(row.get(col["orders"]), "orders", where, errors)
            if orders is None:
                errors.append(f"{where}: missing orders value")
                continue
        else:
            orders = 1.0
        revenue = _parse_number(row.get(col["revenue"]), "revenue", where, errors)
        if revenue is None:
            errors.append(f"{where}: missing revenue value")
            continue
        if orders < 0 or revenue < 0:
            errors.append(f"{where}: orders/revenue must be >= 0 (orders={orders}, revenue={revenue})")
            continue
        if aggregated and orders == 0 and revenue > 0:
            errors.append(f"{where}: revenue > 0 with orders == 0 is inconsistent")
            continue
        b["orders"] += orders
        b["revenue"] += revenue

        if col["rating"]:
            rating = _parse_number(row.get(col["rating"]), "rating", where, errors)
            if rating is not None:
                if rating < 0 or rating > 100:
                    errors.append(f"{where}: rating out of range (expected 0-5 or 0-100): {rating}")
                else:
                    rating_max = rating if rating_max is None else max(rating_max, rating)
                    weight = orders
                    if col["rating_n"]:
                        rn = _parse_number(row.get(col["rating_n"]), "rating_n", where, errors)
                        if rn is not None:
                            weight = rn
                    b["rating_weighted"] += rating * weight
                    b["rating_n"] += weight

        if col["wait"]:
            wait = _parse_number(row.get(col["wait"]), "wait_min", where, errors)
            if wait is not None:
                if wait < 0:
                    errors.append(f"{where}: wait_min must be >= 0: {wait}")
                else:
                    b["wait_weighted"] += wait * orders
                    b["wait_n"] += orders

        if col["item"]:
            item = str(row.get(col["item"], "")).strip()
            if item:
                if col["quantity"]:
                    quantity = _parse_number(row.get(col["quantity"]), "quantity", where, errors)
                    if quantity is None or quantity < 0:
                        errors.append(f"{where}: item quantity missing or negative")
                        continue
                else:
                    quantity = orders
                b["items"][item] += quantity

    if errors:
        raise InputError("input validation failed:\n- " + "\n- ".join(errors[:20]))
    if unknown_channels:
        raise InputError(
            "unrecognized channel value(s) " + ", ".join(sorted(unknown_channels))
            + "; expected dine-in values (堂食/dine-in) or delivery values (外卖/delivery)"
        )
    for needed in ("dine_in", "delivery"):
        if needed not in buckets or buckets[needed]["orders"] <= 0:
            raise InputError(f"channel '{needed}' has no rows/orders; both dine_in and delivery are required for a comparison")

    total_orders = sum(b["orders"] for b in buckets.values())
    total_revenue = sum(b["revenue"] for b in buckets.values())
    if total_orders <= 0 or total_revenue <= 0:
        raise InputError("totals must be > 0")

    channels: dict[str, dict] = {}
    for name in ("dine_in", "delivery"):
        b = buckets[name]
        total_item_qty = sum(b["items"].values())
        channels[name] = {
            "orders": _clean_number(b["orders"]),
            "revenue": round(b["revenue"], 2),
            "order_share_pct": round(b["orders"] / total_orders * 100, 2),
            "revenue_share_pct": round(b["revenue"] / total_revenue * 100, 2),
            "avg_ticket": round(b["revenue"] / b["orders"], 2) if b["orders"] else None,
            "avg_rating": round(b["rating_weighted"] / b["rating_n"], 2) if b["rating_n"] else None,
            "rating_n": _clean_number(b["rating_n"]),
            "avg_wait_min": round(b["wait_weighted"] / b["wait_n"], 2) if b["wait_n"] else None,
            "wait_n": _clean_number(b["wait_n"]),
            "distinct_dates": len(b["dates"]),
            "date_min": min(b["dates"]) if b["dates"] else None,
            "date_max": max(b["dates"]) if b["dates"] else None,
            "top_items": [
                {
                    "item": item,
                    "quantity": _clean_number(qty),
                    "quantity_share_pct": round(qty / total_item_qty * 100, 2) if total_item_qty else None,
                }
                for item, qty in b["items"].most_common(10)
            ],
        }
        if b["rating_n"] and b["rating_n"] < 30:
            warnings.append(f"{name}: rating_n={_clean_number(b['rating_n'])} < 30; treat rating difference as low-confidence")
        if col["wait"] and b["wait_n"] and b["wait_n"] < 30:
            warnings.append(f"{name}: wait_n={_clean_number(b['wait_n'])} < 30; treat wait difference as low-confidence")

    dine, delivery = channels["dine_in"], channels["delivery"]
    all_dates = buckets["dine_in"]["dates"] | buckets["delivery"]["dates"]
    if col["date"] and all_dates and len(all_dates) < 7:
        warnings.append(f"period covers {len(all_dates)} distinct date(s) (< 7); do not generalize to a full week")
    if buckets["dine_in"]["dates"] != buckets["delivery"]["dates"] and all_dates:
        warnings.append("channels cover different date sets; differences may reflect period, not preference")
    if rating_max is not None and rating_max > 5:
        warnings.append("rating values exceed 5; scale is probably 0-100, report the scale explicitly")

    def diff(key):
        return None if dine[key] is None or delivery[key] is None else round(delivery[key] - dine[key], 2)

    ticket_pct = None
    if dine["avg_ticket"]:
        ticket_pct = round((delivery["avg_ticket"] - dine["avg_ticket"]) / dine["avg_ticket"] * 100, 2)

    return {
        "mode": mode,
        "rows": len(rows),
        "period": {"date_min": min(all_dates) if all_dates else None,
                   "date_max": max(all_dates) if all_dates else None,
                   "distinct_dates": len(all_dates)},
        "totals": {"orders": _clean_number(total_orders), "revenue": round(total_revenue, 2)},
        "channels": channels,
        "comparison_delivery_minus_dine_in": {
            "order_share_pp": round(delivery["order_share_pct"] - dine["order_share_pct"], 2),
            "revenue_share_pp": round(delivery["revenue_share_pct"] - dine["revenue_share_pct"], 2),
            "avg_ticket_pct": ticket_pct,
            "avg_rating": diff("avg_rating"),
            "avg_wait_min": diff("avg_wait_min"),
            "wait_note": "Wait definitions may differ (dine-in: seated-to-served; delivery: order-to-door). State each definition; do not rank a channel on wait alone.",
        },
        "warnings": warnings,
    }


def _clean_number(value: float):
    return int(value) if float(value).is_integer() else round(float(value), 2)


def render_markdown(result: dict) -> str:
    lines = [
        "# 堂食 vs 外卖渠道对比（脚本输出）",
        "",
        f"- 数据模式: {result['mode']}；行数: {result['rows']}",
        f"- 期间: {result['period']['date_min']} 至 {result['period']['date_max']}"
        f"（{result['period']['distinct_dates']} 个日期）",
        "",
        "| 渠道 | 订单数 | 订单份额% | 营业额 | 营收份额% | 客单价 | 平均评分(n) | 平均等待分钟(n) |",
        "|---|---:|---:|---:|---:|---:|---|---:|",
    ]
    labels = {"dine_in": "堂食 dine_in", "delivery": "外卖 delivery"}
    for name in ("dine_in", "delivery"):
        c = result["channels"][name]
        lines.append(
            f"| {labels[name]} | {c['orders']} | {c['order_share_pct']} | {c['revenue']} "
            f"| {c['revenue_share_pct']} | {c['avg_ticket']} | {c['avg_rating']} ({c['rating_n']}) "
            f"| {c['avg_wait_min']} ({c['wait_n']}) |"
        )
    comp = result["comparison_delivery_minus_dine_in"]
    lines += [
        "",
        "## 差异（外卖 − 堂食）",
        "",
        f"- 订单份额差: {comp['order_share_pp']} 个百分点",
        f"- 营收份额差: {comp['revenue_share_pp']} 个百分点",
        f"- 客单价差异: {comp['avg_ticket_pct']}%",
        f"- 评分差: {comp['avg_rating']}",
        f"- 等待差: {comp['avg_wait_min']} 分钟（口径须注明，见 JSON 的 wait_note）",
        "",
        "## 警告",
        "",
    ]
    lines += [f"- {w}" for w in result["warnings"]] or ["- 无"]
    lines.append("")
    return "\n".join(lines)


def write_checked(path_text: str, content: str, *, is_json: bool) -> Path:
    path = Path(path_text)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    if not path.is_file() or path.stat().st_size == 0:
        raise RuntimeError(f"output was not written: {path}")
    if is_json:
        json.loads(path.read_text(encoding="utf-8"))  # re-parse as output validation
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compare dine-in vs delivery orders/revenue/ticket/rating/wait/item preference from a user-supplied CSV/TSV/JSON file."
    )
    parser.add_argument("--input", required=True, help="input .csv/.tsv/.json path supplied by the user (never guessed)")
    parser.add_argument("--output-json", help="optional path for the full JSON result")
    parser.add_argument("--output-markdown", help="optional path for a Markdown summary table")
    args = parser.parse_args(argv)

    try:
        rows, headers = load_rows(Path(args.input))
        result = compare(rows, headers)
        if args.output_json:
            write_checked(args.output_json, json.dumps(result, ensure_ascii=False, indent=2) + "\n", is_json=True)
        if args.output_markdown:
            write_checked(args.output_markdown, render_markdown(result), is_json=False)
    except InputError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"ERROR: cannot read/write file: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:  # keep exit-code contract explicit
        print(f"ERROR: unexpected failure ({type(exc).__name__}): {exc}", file=sys.stderr)
        return 1

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
