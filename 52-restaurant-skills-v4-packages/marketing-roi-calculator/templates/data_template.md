# 数据表模板说明（空白）

`templates/template.xlsx` 为空白模板（无示例数据行），包含三个工作表：

- `说明`：口径提示。
- `活动数据输入`：表头为 CSV 必填/可选列，填好后导出 CSV 再运行计算脚本。
- `计算结果`：结果列名，与脚本输出字段对应（仅作列名参考，不回填）。

## 输入列

| 列名 | 必填 | 说明 |
|------|------|------|
| campaign | 是 | 活动名，一行一个活动与渠道的组合 |
| channel | 是 | 渠道，如 short-video-coupon、group-buying-platform |
| days | 是 | 活动天数，正整数 |
| spend | 是 | 门店承担的全部营销投入（投放费 + 门店承担的折扣/补贴） |
| revenue | 是 | 活动期归因收入（不是增量收入） |
| orders | 是 | 活动期归因订单数 |
| baseline_daily_revenue | 与 incremental_rate 二选一（优先前者） | 基线期日均收入，须与活动期同星期结构可比 |
| baseline_daily_orders | 否 | 基线期日均订单，仅用于增量订单数 |
| gross_margin_rate | 是 | 活动前毛利率，区间 (0, 1]，不得再含 spend 所含投入 |
| incremental_rate | 与 baseline_daily_revenue 二选一 | 归因收入中真正增量的比例，区间 [0, 1]，须注明来源 |

金额列填纯数字（不带货币符号和千分位符号以外的字符），由使用者按自有财务口径填写，本模板不含任何真实门店数据。
