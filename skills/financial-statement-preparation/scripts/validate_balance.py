#!/usr/bin/env python3
"""Assert the three-statement tie-outs on build_statements.py output.

Checks: trial-balance period and ending debit=credit; balance sheet
assets = liabilities + equity; profit-statement cumulative net profit
equals the 3103 本年利润 ending credit balance; the 3103 movement equals
the period profit-and-loss movement; bank deposit in the trial balance
and balance sheet equals the last bank-statement balance.

Usage: --normalized DIR (extract output) --statements DIR (build output).
Exit codes: 0 all checks pass, 1 any check fails, 2 input/IO error.
"""
from __future__ import annotations

import argparse
import csv
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

CENT = Decimal("0.01")
PL_PREFIXES = ("5001", "5051", "5301", "5401", "5402", "5403", "5601", "5602", "5603", "5711", "5712", "5801")


def D(raw) -> Decimal:
    if raw is None or str(raw).strip() in ("", "-"):
        return Decimal("0.00")
    try:
        return Decimal(str(raw).replace(",", "")).quantize(CENT)
    except InvalidOperation:
        raise ValueError(f"cannot parse amount {raw!r}") from None


def read_csv(path: Path):
    with path.open(newline="", encoding="utf-8-sig") as fh:
        return [{(k or "").strip(): (v.strip() if isinstance(v, str) else v) for k, v in r.items()}
                for r in csv.DictReader(fh)]


def by_item(rows, key="item"):
    return {r.get(key, ""): r for r in rows}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--normalized", required=True, help="directory from extract_ledgers.py (needs bank_statement.csv)")
    ap.add_argument("--statements", required=True, help="directory written by build_statements.py")
    ap.add_argument("--tolerance", default="0.01", help="absolute tolerance per check (default 0.01)")
    args = ap.parse_args(argv)
    try:
        tol = Decimal(args.tolerance)
    except InvalidOperation:
        print(f"error: bad --tolerance {args.tolerance!r}", file=sys.stderr)
        return 2

    norm, stat = Path(args.normalized), Path(args.statements)
    needed = [stat / "trial_balance.csv", stat / "profit_statement.csv",
              stat / "balance_sheet.csv", norm / "bank_statement.csv"]
    for p in needed:
        if not p.is_file():
            print(f"error: required file not found: {p}", file=sys.stderr)
            return 2
    try:
        trial = read_csv(stat / "trial_balance.csv")
        profit = by_item(read_csv(stat / "profit_statement.csv"))
        balance = by_item(read_csv(stat / "balance_sheet.csv"))
        bank = read_csv(norm / "bank_statement.csv")
    except Exception as exc:  # noqa: BLE001
        print(f"error: {exc}", file=sys.stderr)
        return 2

    checks: list[tuple[str, Decimal, Decimal, str]] = []

    def near(a, b):
        return abs(a - b) <= tol

    per_d = sum((D(r.get("period_debit")) for r in trial), Decimal("0"))
    per_c = sum((D(r.get("period_credit")) for r in trial), Decimal("0"))
    checks.append(("trial period debit == credit", per_d, per_c, ""))
    end_d = sum((D(r.get("ending_debit")) for r in trial), Decimal("0"))
    end_c = sum((D(r.get("ending_credit")) for r in trial), Decimal("0"))
    checks.append(("trial ending debit == credit", end_d, end_c, ""))

    def bamt(label):
        row = balance.get(label)
        return D(row.get("amount")) if row else None

    assets, le_total = bamt("资产总计"), bamt("负债和所有者权益总计")
    if assets is None or le_total is None:
        checks.append(("balance sheet totals present", Decimal("0"), Decimal("1"), "资产总计/负债和所有者权益总计 rows missing"))
    else:
        checks.append(("assets == liabilities + equity", assets, le_total, ""))

    cash_components = bamt("货币资金")
    bank_bs, cash_bs = bamt("银行存款"), bamt("库存现金")
    if None not in (cash_components, bank_bs, cash_bs):
        checks.append(("货币资金 == 银行存款 + 库存现金", cash_components, bank_bs + cash_bs, ""))

    trial_by_code = {r.get("account_code", ""): r for r in trial}
    row3103 = trial_by_code.get("3103")
    if row3103 is None or "净利润" not in profit:
        checks.append(("3103 本年利润 row and 净利润 line present", Decimal("0"), Decimal("1"), "missing 3103 or 净利润"))
    else:
        ending3103_credit = D(row3103.get("ending_credit")) - D(row3103.get("ending_debit"))
        opening3103_credit = D(row3103.get("opening_credit")) - D(row3103.get("opening_debit"))
        net_profit = D(profit["净利润"].get("cumulative_amount"))
        checks.append(("profit cumulative 净利润 == 3103 ending credit balance", net_profit, ending3103_credit, ""))
        pl_period_profit = Decimal("0.00")
        for code, r in trial_by_code.items():
            if any(code.startswith(p) for p in PL_PREFIXES):
                pl_period_profit += D(r.get("period_credit")) - D(r.get("period_debit"))
        checks.append(("3103 movement == period P&L profit", ending3103_credit - opening3103_credit, pl_period_profit, ""))

    row1002 = trial_by_code.get("1002")
    if not bank:
        checks.append(("bank statement present", Decimal("0"), Decimal("1"), "bank_statement.csv has no rows"))
    else:
        last = max(bank, key=lambda r: r.get("date", ""))
        bank_last = D(last.get("balance"))
        if row1002 is None or bank_bs is None:
            checks.append(("bank deposit rows present", Decimal("0"), Decimal("1"), "missing 1002 or 银行存款"))
        else:
            bank_trial = D(row1002.get("ending_debit")) - D(row1002.get("ending_credit"))
            checks.append(("trial 1002 == bank statement ending balance", bank_trial, bank_last, f"bank date {last.get('date','')}"))
            checks.append(("balance sheet 银行存款 == bank statement ending balance", bank_bs, bank_last, ""))

    retained = bamt("未分配利润")
    if retained is not None and row3103 is not None:
        row3104 = trial_by_code.get("3104")
        undistributed_opening = Decimal("0.00")
        if row3104:
            undistributed_opening = (D(row3104.get("ending_credit")) - D(row3104.get("ending_debit")))
        calc_retained = undistributed_opening + (D(row3103.get("ending_credit")) - D(row3103.get("ending_debit")))
        checks.append(("未分配利润 == 3104 ending + 3103 ending", retained, calc_retained, ""))

    failures = 0
    for name, actual, expected, note in checks:
        ok = near(actual, expected)
        status = "PASS" if ok else "FAIL"
        if not ok:
            failures += 1
        line = f"{status} {name}: actual={actual} expected={expected}" + (f" ({note})" if note else "")
        print(line, file=sys.stderr if not ok else sys.stdout)
    if failures:
        print(f"FAIL: {failures} check(s) failed", file=sys.stderr)
        return 1
    print(f"OK: all {len(checks)} reconciliation checks passed (tolerance {tol})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
