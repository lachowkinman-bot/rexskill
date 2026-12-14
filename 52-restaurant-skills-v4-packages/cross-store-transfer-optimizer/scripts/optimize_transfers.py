#!/usr/bin/env python3
"""Generate cross-store ingredient transfer proposals from an inventory CSV.

Deterministic greedy FEFO matching (stdlib only):
  1. Allocate reserved quantity FEFO, then expected consumption before each
     lot's expiry (constant daily usage). Leftover per lot is donor surplus.
  2. Receiver need = reserved + daily_usage * (lead_days + cover_days)
     minus stock usable within that horizon.
  3. Gates, in order: expiry on/before as-of (unusable) -> shelf life left
     after arrival -> unit economics -> minimum transfer quantity.
  4. Match eligible donor lots (earliest expiry first) to receivers with the
     largest remaining need (same SKU, different store).

Exit codes: 0 success, 2 input/validation error, 1 output/IO failure.
No input is guessed: --as-of, --lead-days and --cover-days are required.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path

REQUIRED_COLUMNS = {"store_id", "sku", "on_hand_qty", "daily_usage", "expiry_date"}
OPTIONAL_COLUMNS = {"reserved_qty", "unit_cost"}


class InputError(Exception):
    pass


def parse_decimal(value: str, field: str, row_no: int) -> Decimal:
    try:
        return Decimal(value.strip())
    except InvalidOperation:
        raise InputError(f"row {row_no}: {field} is not a number: {value!r}") from None


def num(value: Decimal):
    return int(value) if value == value.to_integral_value() else float(value)


def load_inventory(path: Path) -> dict[tuple[str, str], list[dict]]:
    if not path.is_file():
        raise InputError(f"inventory file not found: {path}")
    try:
        with path.open(newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh)
            if reader.fieldnames is None:
                raise InputError("inventory CSV has no header row")
            headers = {h.strip() for h in reader.fieldnames}
            missing = REQUIRED_COLUMNS - headers
            if missing:
                raise InputError(f"inventory CSV missing required column(s): {sorted(missing)}")
            rows = list(reader)
    except OSError as exc:
        raise InputError(f"cannot read inventory CSV: {exc}") from exc
    if not rows:
        raise InputError("inventory CSV has no data rows")

    lots: dict[tuple[str, str, date], dict] = {}
    for idx, row in enumerate(rows, start=2):  # header is row 1
        store = (row.get("store_id") or "").strip()
        sku = (row.get("sku") or "").strip()
        if not store or not sku:
            raise InputError(f"row {idx}: store_id and sku must not be empty")
        for field in ("on_hand_qty", "daily_usage"):
            if row.get(field) in (None, ""):
                raise InputError(f"row {idx}: {field} must not be empty")
        on_hand = parse_decimal(row["on_hand_qty"], "on_hand_qty", idx)
        daily = parse_decimal(row["daily_usage"], "daily_usage", idx)
        reserved_raw = (row.get("reserved_qty") or "0").strip()
        reserved = parse_decimal(reserved_raw, "reserved_qty", idx) if reserved_raw else Decimal(0)
        unit_raw = (row.get("unit_cost") or "").strip()
        unit_cost = parse_decimal(unit_raw, "unit_cost", idx) if unit_raw else None
        for field, val in (("on_hand_qty", on_hand), ("daily_usage", daily), ("reserved_qty", reserved)):
            if val < 0:
                raise InputError(f"row {idx}: {field} must not be negative: {val}")
        if unit_cost is not None and unit_cost < 0:
            raise InputError(f"row {idx}: unit_cost must not be negative: {unit_cost}")
        try:
            expiry = date.fromisoformat((row.get("expiry_date") or "").strip())
        except ValueError:
            raise InputError(
                f"row {idx}: expiry_date must be YYYY-MM-DD: {row.get('expiry_date')!r}"
            ) from None
        key = (store, sku, expiry)
        if key in lots:
            if lots[key]["unit_cost"] != unit_cost:
                raise InputError(f"row {idx}: duplicate {store}/{sku}/{expiry} with different unit_cost")
            lots[key]["qty"] += on_hand
            lots[key]["reserved"] += reserved
        else:
            lots[key] = {
                "store": store, "sku": sku, "expiry": expiry, "qty": on_hand,
                "daily_usage": daily, "reserved": reserved, "unit_cost": unit_cost,
            }

    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for lot in lots.values():
        groups[(lot["store"], lot["sku"])].append(lot)
    for group_lots in groups.values():
        # daily_usage / reserved are store-SKU level; rows must agree.
        usages = {lot["daily_usage"] for lot in group_lots}
        if len(usages) > 1:
            store_sku = (group_lots[0]["store"], group_lots[0]["sku"])
            raise InputError(f"{store_sku}: conflicting daily_usage values across lots: {sorted(usages)}")
        group_lots.sort(key=lambda lot: lot["expiry"])
        # Reserved is only meaningful once per store-SKU: it is carried on the
        # earliest lot by the loader merge only if input repeats it per lot it
        # would double count, so take the max declared reserved for the group
        # and allocate it FEFO below.
        group_lots[0]["reserved"] = max(lot["reserved"] for lot in group_lots)
        for lot in group_lots[1:]:
            lot["reserved"] = Decimal(0)
    return dict(groups)


def allocate_consumption(lots: list[dict], daily: Decimal, caps: list[int]) -> list[Decimal]:
    """FEFO expected consumption per lot given a per-lot day cap."""
    consumed_prior = Decimal(0)
    consumable = []
    for lot, cap in zip(lots, caps):
        capacity_left = daily * cap - consumed_prior
        take = min(lot["qty_after_reserved"], max(Decimal(0), capacity_left))
        consumable.append(take)
        consumed_prior += take
    return consumable


def build_plan(groups, as_of: date, lead_days: int, cover_days: int,
               min_days_after_arrival: int, transfer_cost, min_transfer: Decimal):
    arrival = as_of + timedelta(days=lead_days)
    horizon = lead_days + cover_days
    expired_qty = Decimal(0)
    donor_lots = []
    receivers = []  # dicts with need_remaining
    pre_arrival_gaps = []

    for (store, sku), lots in sorted(groups.items()):
        daily = lots[0]["daily_usage"]
        reserved_total = lots[0]["reserved"]
        live = [lot for lot in lots if lot["expiry"] > as_of]
        expired_qty += sum((lot["qty"] for lot in lots if lot["expiry"] <= as_of), Decimal(0))

        # 1) Reserved allocated FEFO over live lots.
        remaining_reserved = reserved_total
        for lot in lots:
            lot["qty_after_reserved"] = lot["qty"]
        for lot in live:
            take = min(lot["qty"], remaining_reserved)
            lot["qty_after_reserved"] = lot["qty"] - take
            remaining_reserved -= take
        reserved_allocated = reserved_total - remaining_reserved

        days_left = [(lot["expiry"] - as_of).days for lot in live]
        consumable_full = allocate_consumption(live, daily, days_left)
        for lot, cons in zip(live, consumable_full):
            lot["surplus"] = lot["qty_after_reserved"] - cons

        # 2) Receiver need over the horizon.
        consumable_horizon = allocate_consumption(
            live, daily, [min(d, horizon) for d in days_left])
        usable_horizon = reserved_allocated + sum(consumable_horizon, Decimal(0))
        need = max(Decimal(0), reserved_total + daily * horizon - usable_horizon)
        if need > 0:
            receivers.append({"store": store, "sku": sku, "need_remaining": need})

        consumable_pre = allocate_consumption(
            live, daily, [min(d, lead_days) for d in days_left])
        gap = (reserved_total + daily * lead_days) - (
            reserved_allocated + sum(consumable_pre, Decimal(0)))
        if gap > 0:
            pre_arrival_gaps.append({"store": store, "sku": sku, "gap_qty": num(gap)})

        for lot in live:
            if lot["surplus"] > 0:
                donor_lots.append({
                    "store": store, "sku": sku, "expiry": lot["expiry"],
                    "surplus": lot["surplus"], "unit_cost": lot["unit_cost"],
                })

    donor_surplus_total = sum((d["surplus"] for d in donor_lots), Decimal(0))
    shelf_blocked = Decimal(0)
    uneconomic = Decimal(0)
    eligible = []
    for lot in donor_lots:
        if (lot["expiry"] - arrival).days < min_days_after_arrival:
            shelf_blocked += lot["surplus"]
        elif (transfer_cost is not None and lot["unit_cost"] is not None
              and lot["unit_cost"] - transfer_cost <= 0):
            uneconomic += lot["surplus"]
        else:
            eligible.append(lot)
    eligible.sort(key=lambda d: (d["expiry"], d["sku"], d["store"]))

    receivers_by_sku: dict[str, list[dict]] = defaultdict(list)
    for recv in receivers:
        receivers_by_sku[recv["sku"]].append(recv)
    for sku_receivers in receivers_by_sku.values():
        sku_receivers.sort(key=lambda r: (-r["need_remaining"], r["store"]))

    proposals = []
    below_min = Decimal(0)
    unallocated = Decimal(0)
    for lot in eligible:
        remaining = lot["surplus"]
        for recv in receivers_by_sku.get(lot["sku"], []):
            if remaining <= 0:
                break
            if recv["store"] == lot["store"] or recv["need_remaining"] <= 0:
                continue
            qty = min(remaining, recv["need_remaining"])
            if qty < min_transfer:
                if remaining < min_transfer:
                    below_min += remaining
                    remaining = Decimal(0)
                continue  # receiver need too small; try a larger-need receiver
            net_unit = None
            if lot["unit_cost"] is not None and transfer_cost is not None:
                net_unit = lot["unit_cost"] - transfer_cost
            proposals.append({
                "from_store": lot["store"], "to_store": recv["store"], "sku": lot["sku"],
                "expiry_date": lot["expiry"].isoformat(), "arrival_date": arrival.isoformat(),
                "transfer_qty": qty, "unit_cost": lot["unit_cost"],
                "transfer_cost_per_unit": transfer_cost,
                "net_saving_total": (qty * net_unit) if net_unit is not None else None,
            })
            remaining -= qty
            recv["need_remaining"] -= qty
        if remaining > 0:
            # Leftover with no eligible receiver: below-minimum if too small
            # to ship, otherwise simply unallocated. (When below_min was
            # already incremented above, remaining was set to 0.)
            if remaining < min_transfer:
                below_min += remaining
            else:
                unallocated += remaining

    unmet = [
        {"store": r["store"], "sku": r["sku"], "unmet_qty": num(r["need_remaining"])}
        for r in receivers if r["need_remaining"] > 0
    ]
    unmet.sort(key=lambda r: (r["sku"], r["store"]))
    total_qty = sum((p["transfer_qty"] for p in proposals), Decimal(0))
    total_net = sum((p["net_saving_total"] for p in proposals if p["net_saving_total"] is not None), Decimal(0))
    summary = {
        "as_of": as_of.isoformat(), "arrival_date": arrival.isoformat(),
        "lead_days": lead_days, "cover_days": cover_days, "horizon_days": horizon,
        "proposal_count": len(proposals), "total_transfer_qty": num(total_qty),
        "total_net_saving": num(total_net),
        "donor_surplus_total": num(donor_surplus_total),
        "expired_qty": num(expired_qty),
        "shelf_life_blocked_qty": num(shelf_blocked),
        "uneconomic_qty": num(uneconomic),
        "below_min_qty": num(below_min),
        "surplus_unallocated_qty": num(unallocated),
        "unmet_needs": unmet,
        "unmet_need_total": num(sum((Decimal(str(u["unmet_qty"])) for u in unmet), Decimal(0))),
        "pre_arrival_gaps": sorted(pre_arrival_gaps, key=lambda g: (g["sku"], g["store"])),
    }
    return proposals, summary


def fmt(value):
    if value is None:
        return ""
    if isinstance(value, Decimal):
        return format(value.normalize(), "f") if value == value.normalize() else str(value)
    return str(value)


def write_and_verify(output: Path, proposals: list[dict], summary: dict) -> None:
    fields = ["from_store", "to_store", "sku", "expiry_date", "arrival_date",
              "transfer_qty", "unit_cost", "transfer_cost_per_unit", "net_saving_total"]
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for prop in proposals:
            writer.writerow({f: fmt(prop[f]) for f in fields})
    with output.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    written_qty = sum((Decimal(r["transfer_qty"]) for r in rows), Decimal(0))
    if len(rows) != summary["proposal_count"] or written_qty != Decimal(str(summary["total_transfer_qty"])):
        raise RuntimeError("output verification failed: written file does not match summary")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--inventory", required=True, help="inventory CSV path")
    parser.add_argument("--output", required=True, help="proposals CSV output path")
    parser.add_argument("--as-of", required=True, help="planning date YYYY-MM-DD")
    parser.add_argument("--lead-days", required=True, type=int, help="transfer lead time in days")
    parser.add_argument("--cover-days", required=True, type=int, help="receiver days-of-cover target after arrival")
    parser.add_argument("--min-transfer-qty", type=float, default=5,
                        help="minimum quantity per transfer (default: 5)")
    parser.add_argument("--min-days-after-arrival", type=int, default=2,
                        help="minimum shelf days left on arrival (default: 2)")
    parser.add_argument("--transfer-cost-per-unit", type=float, default=None,
                        help="transfer cost per unit; omit to disable the economics gate")
    args = parser.parse_args(argv)

    try:
        as_of = date.fromisoformat(args.as_of)
    except ValueError:
        print(f"error: --as-of must be YYYY-MM-DD: {args.as_of!r}", file=sys.stderr)
        return 2
    if args.lead_days < 0 or args.cover_days < 0 or args.min_days_after_arrival < 0:
        print("error: --lead-days, --cover-days and --min-days-after-arrival must be >= 0", file=sys.stderr)
        return 2
    if args.min_transfer_qty <= 0:
        print("error: --min-transfer-qty must be > 0", file=sys.stderr)
        return 2
    if args.transfer_cost_per_unit is not None and args.transfer_cost_per_unit < 0:
        print("error: --transfer-cost-per-unit must be >= 0", file=sys.stderr)
        return 2

    try:
        groups = load_inventory(Path(args.inventory))
        transfer_cost = Decimal(str(args.transfer_cost_per_unit)) if args.transfer_cost_per_unit is not None else None
        proposals, summary = build_plan(
            groups, as_of, args.lead_days, args.cover_days,
            args.min_days_after_arrival, transfer_cost, Decimal(str(args.min_transfer_qty)))
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    try:
        write_and_verify(Path(args.output), proposals, summary)
    except (OSError, RuntimeError) as exc:
        print(f"error: failed to write/verify output: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
