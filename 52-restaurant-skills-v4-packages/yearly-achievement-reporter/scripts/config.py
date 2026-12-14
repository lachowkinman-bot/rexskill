"""Shared column schema for the yearly achievement reporter scripts.

Canonical columns are English names; a small exact-match alias table accepts
common Chinese headers. Anything not in the table must be renamed by the user
before running -- the scripts never guess what an unknown column means.
"""

REQUIRED_COLUMNS = ["month", "revenue", "orders", "customers", "food_cost"]

OPTIONAL_COLUMNS = ["labor_cost", "staff_count", "area_sqm", "complaints"]

# canonical name -> accepted header spellings (compared stripped, lowercased)
HEADER_ALIASES = {
    "month": {"month", "月份", "日期", "年月"},
    "revenue": {"revenue", "营业额", "营收", "销售额"},
    "orders": {"orders", "订单数", "订单量"},
    "customers": {"customers", "顾客数", "客流量", "来客数"},
    "food_cost": {"food_cost", "食材成本", "食材费用"},
    "labor_cost": {"labor_cost", "人工成本", "人工费用"},
    "staff_count": {"staff_count", "员工人数", "员工数"},
    "area_sqm": {"area_sqm", "营业面积", "面积"},
    "complaints": {"complaints", "投诉数", "客诉数"},
}

COLUMN_LABELS = {
    "month": "月份",
    "revenue": "营业额",
    "orders": "订单数",
    "customers": "顾客数",
    "food_cost": "食材成本",
    "labor_cost": "人工成本",
    "staff_count": "员工人数",
    "area_sqm": "营业面积",
    "complaints": "客诉数",
}

COMPLETENESS_THRESHOLD = 95.0


def normalize_header(header):
    """Map a raw CSV header to its canonical column name, or None if unknown."""
    if header is None:
        return None
    key = str(header).strip().lower()
    for canonical, aliases in HEADER_ALIASES.items():
        if key in aliases:
            return canonical
    return None
