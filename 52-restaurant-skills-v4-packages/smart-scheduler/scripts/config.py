"""智能排班默认配置。

字段约定（小时数据）：
- date: 日期（YYYY-MM-DD），可选但建议提供，用于区分工作日/周末与查重。
- hour: 小时，0-23，必需。
- orders: 该小时订单数，必需（无订单数时可用 footfall，执行前需改名为 orders）。
- footfall: 到店客流，可选。
"""

REQUIRED_FIELDS = ("hour", "orders")
OPTIONAL_FIELDS = ("date", "footfall")

# 每人每小时可承接订单数。门店应按自身人效替换此默认值。
DEFAULT_PRODUCTIVITY = 15.0

# 任意营业小时的最低在岗人数。
DEFAULT_MIN_STAFF = 1

# 数据完整性合格线（百分比）。
COMPLETENESS_THRESHOLD = 95.0
