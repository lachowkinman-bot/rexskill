# 设备台账 CSV 模板

每台设备一行，表头固定如下（前六列必需，后三列可选）。日期统一 `YYYY-MM-DD`。

| 列名 | 必需 | 说明 | 示例（合成，请替换） |
|---|---|---|---|
| `equipment_id` | 是 | 设备唯一编号，店内不重复 | `EQ-EXAMPLE-001` |
| `store_id` | 否（连锁必填） | 所属门店编号 | `STORE-A` |
| `equipment_type` | 是 | `refrigeration` / `cooking` / `exhaust_hood` / `dishwashing` / `hvac` / `hot_water` / `other` | `refrigeration` |
| `install_date` | 是 | 安装日期 | `2022-01-15` |
| `last_maintenance_date` | 是 | 上次保养完成日期 | `2026-03-01` |
| `maintenance_interval_days` | 否 | 保养周期（天），有厂商要求时填厂商口径；空则按类型默认 | `90` |
| `failure_count_90d` | 是 | 近90天故障次数 | `1` |
| `downtime_hours_90d` | 是 | 近90天停机小时数 | `2` |
| `run_hours_90d` | 否 | 近90天运行计数（小时/循环数，注明口径） | `720` |

填写提醒：补不齐的历史字段先留空并在报告列「数据待补」，不要估填日期；同一设备编号只出现一行。
