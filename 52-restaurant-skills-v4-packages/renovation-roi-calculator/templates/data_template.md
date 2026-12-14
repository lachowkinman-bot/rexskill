# 翻新 ROI 数据表模板（空白）

## 输入表（脚本输入口径，JSON 或 CSV 二选一）

| 字段 | 含义 | 备注 |
|---|---|---|
| scenario | 场景名称 | 非空、不可重复 |
| renovation_capex | 翻新一次性投入 | 同一币种，与停业损失合并为初始投入 |
| incremental_monthly_revenue | 预计每月增量营收 | 须说明估计依据 |
| incremental_gross_margin_pct | 增量毛利率 | 小数形式，0.35 表示 35% |
| incremental_monthly_opex | 每月增量运营费用 | 确无增量时填 0 |
| closure_days | 停业天数 | 不停业填 0 |
| baseline_daily_gross_profit | 停业前日均毛利 | 停业大于 0 时必填 |
| one_time_disruption_loss | 一次性停业/迁移损失 | 没有则填 0 |
| evaluation_horizon_months | 测算期月数 | 不超过可确定的经营期 |
| annual_discount_rate | 年折现率 | 小数形式；缺省按 0 计算并注明 |

## 结果表（由 scripts/calculate_renovation_roi.py 输出，手工填写须与脚本一致）

| 场景 | 月净增量 | 初始投入 | 回本期（月） | 简单 ROI | NPV | 结论提示 |
|---|---|---|---|---|---|---|
| [待填] | [待填] | [待填] | [待填] | [待填] | [待填] | [待填] |

---

模板生成说明：输入表头与 `templates/template.xlsx` 的「ROI输入」表一致；金额须为同一币种，毛利率与折现率填小数。空格「[待填]」不得作为计算输入传入脚本。
