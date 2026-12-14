#!/usr/bin/env python3
"""Configuration for cashflow-warning-system.

Shared by scripts/executor.py and scripts/validator.py. Paths in this
skill are always relative and use forward slashes; monetary amounts are
whatever currency unit the user's export already uses (no conversion).
"""

# Data-quality threshold (percent) for required fields, see validator.py.
COMPLETENESS_THRESHOLD = 95.0

# Fewer daily rows than this is too short to call a trend or a warning.
MIN_ROWS = 7

# Default liquidity buffer: an ending/minimum balance below this is yellow
# even when the balance is still positive. Override with --safety-buffer.
DEFAULT_SAFETY_BUFFER = 5000.0

# Days ahead included in the rolling projection when --planned is absent
# (median daily net only) or present (median daily net minus planned dues).
DEFAULT_HORIZON_DAYS = 14

# Balance-consistency tolerance when checking balance_t == balance_{t-1} + net_t.
BALANCE_TOLERANCE = 0.01

# Canonical field -> accepted aliases in uploaded files (Chinese or English).
FIELD_ALIASES = {
    "date": ["date", "日期", "交易日期", "时间"],
    "store": ["store", "store_name", "门店", "店铺", "门店名称"],
    "category": ["category", "类目", "项目", "支出类别", "收支类别", "摘要类别"],
    "inflow": ["inflow", "income", "cash_inflow", "现金流入", "流入", "收入", "回款"],
    "outflow": ["outflow", "expense", "cash_outflow", "现金流出", "流出", "支出"],
    "balance": ["balance", "closing_balance", "余额", "期末余额", "账户余额", "可用余额"],
    "note": ["note", "remark", "备注", "说明"],
}

REQUIRED_FIELDS = ["date", "inflow", "outflow"]
OPTIONAL_FIELDS = ["store", "category", "balance", "note"]

# Planned-payment file (--planned): fields due_date/amount are required.
PLANNED_FIELD_ALIASES = {
    "date": ["date", "due_date", "到期日", "日期", "计划日期"],
    "amount": ["amount", "planned_amount", "金额", "计划金额", "应付金额"],
    "category": ["category", "类目", "项目", "支出类别"],
    "note": ["note", "remark", "备注", "说明"],
}

# Risk-grading thresholds (see references/methodology.md for the rationale;
# every threshold is overridable from the executor CLI and must be restated
# in the delivered report).
RISK_RULES = {
    "red": "最低余额 < 0，或含计划支出后的预测最低余额 < 0",
    "yellow": "最低/期末余额 < 安全缓冲，或负净天数占比 >= 40%，或最近7天合计净现金流 < 0",
    "green": "以上均未触发（余额已知时）；余额未知时只能给流量趋势判断，不得断言可支付余额充足",
}

# First actions per outflow category keyword. Starting points for a human
# check, not conclusions: confirm the cause and the due-date pattern first.
CATEGORY_ACTIONS = {
    "租金": "核对租金到期日与工资/采购付款日是否叠加，错峰安排或预留专户缓冲",
    "工资": "按发薪日倒排回款与预付节奏，避免发薪日与租金日同日大额流出",
    "人力": "按发薪日倒排回款与预付节奏，避免发薪日与租金日同日大额流出",
    "食材": "核对采购结算周期与外卖/团购回款滞后天数，缩短付款账期或拆单",
    "采购": "核对采购结算周期与外卖/团购回款滞后天数，缩短付款账期或拆单",
    "平台": "逐平台对账结算单与到账日，单列滞后回款，不把下单日当到账日",
    "外卖": "逐平台对账结算单与到账日，单列滞后回款，不把下单日当到账日",
    "会员": "把储值预收与实际核销分开列示，避免把未履约预收当可用现金",
    "税费": "按申报期预提税费并设到期提醒，避免集中补缴击穿当期余额",
    "水电": "核对账单周期与抄表日，预提月度能耗避免单月峰值误判",
    "能耗": "核对账单周期与抄表日，预提月度能耗避免单月峰值误判",
    "装修": "单列一次性投入并标注非经常性，不与日常经营净现金流混算",
    "设备": "单列一次性投入并标注非经常性，不与日常经营净现金流混算",
}

CONFIG = {
    "completeness_threshold": COMPLETENESS_THRESHOLD,
    "min_rows": MIN_ROWS,
    "default_safety_buffer": DEFAULT_SAFETY_BUFFER,
    "default_horizon_days": DEFAULT_HORIZON_DAYS,
    "balance_tolerance": BALANCE_TOLERANCE,
    "required_fields": REQUIRED_FIELDS,
    "optional_fields": OPTIONAL_FIELDS,
    "field_aliases": FIELD_ALIASES,
    "planned_field_aliases": PLANNED_FIELD_ALIASES,
    "risk_rules": RISK_RULES,
    "category_actions": CATEGORY_ACTIONS,
}

if __name__ == "__main__":
    import json

    print(json.dumps(CONFIG, ensure_ascii=False, indent=2))
