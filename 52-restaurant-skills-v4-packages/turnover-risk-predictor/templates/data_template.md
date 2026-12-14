# 数据模板：一行一员工

## 列定义（英文标准名 / 中文别名）

| 标准字段 | 中文别名（任选一列） | 必需 | 填写口径 |
|---|---|---:|---|
| employee_id | 工号、员工编号 | 是 | 内部编号，不要填姓名 |
| store | 门店、门店名称 | 是 | 门店名或门店编码 |
| tenure_months | 在职月数、工龄月数、司龄月数 | 是 | 快照日时的在职月数 |
| absence_days_30d | 近30天缺勤天数、缺勤天数 | 是 | 快照日前30天 |
| overtime_hours_30d | 近30天加班小时、加班小时 | 是 | 快照日前30天合计小时 |
| satisfaction_1_5 | 满意度、员工满意度 | 是 | 1-5分；另注明调查时间与回收率 |
| night_shifts_30d | 近30天夜班次数、夜班次数 | 否 | 快照日前30天 |
| schedule_changes_30d | 近30天排班变更次数、排班变更次数 | 否 | 临时改班/换班次数 |
| performance_score | 绩效评分、绩效分数 | 否 | 0-100分；5分制须先折算并注明 |
| pay_ratio_to_market | 薪资竞争力、薪酬市场比 | 否 | 如0.9表示为市场同岗水平的90% |
| training_completed | 培训完成、是否完成培训 | 否 | 1=已完成，0=未完成 |
| promotion_wait_months | 晋升等待月数、距上次晋升月数 | 否 | 距入职或上次晋升月数 |
| left_90d | 90天内是否离职 | 否 | 事后标签，仅校准；预测当期留空 |

## 示例行（合成数据，无真实个人信息）

```csv
employee_id,store,tenure_months,absence_days_30d,overtime_hours_30d,night_shifts_30d,schedule_changes_30d,performance_score,satisfaction_1_5,pay_ratio_to_market,training_completed,promotion_wait_months
E001,门店A,3,6,38,8,4,55,2,0.85,0,14
E003,门店A,18,1,18,4,1,82,4,1.05,1,6
```

## 提交前检查

- 工号不重复、门店不为空；量表、单位、30天时间窗已确认。
- 不要加入姓名、身份证号、住址、健康细节等与评分无关的敏感列。
- 预测当期不要填写 `left_90d` 或任何离职申请、最后工作日信息。
