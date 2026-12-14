# 使用示例

## 示例 1：上传一周考勤 CSV 做人效分析

**用户输入**：

```
我有一周排班工时和实际工时（含营业额），帮我分析考勤和人效
```

**执行**：

```bash
python scripts/validator.py --input attendance.csv
python scripts/analyze_attendance.py --input attendance.csv --output out/summary.json
```

两个脚本退出码均为 0 后，按 JSON 汇总撰写报告并填充 `templates/` 模板；数值口径（分母、按日去重）写进报告。

合成样例 `evals/fixtures/sample_attendance.csv` 的结果：21 行、7 天，总排班 140 小时、实际 138 小时、加班 7 小时、缺勤 8 小时，按日去重营业额 67300、每小时营业额 487.68；2026-06-05 为加班峰值日（5 小时），EMP002 在 2026-06-07 缺勤 8 小时。

## 示例 2：数据缺列时不硬算

**用户输入**：只有实际工时、没有排班工时的表。

**执行**：validator 退出码 2，指出缺 `scheduled_hours`，请用户补列重传；不输出任何人效结论。

## 示例 3：无数据时先要数据

**用户输入**：

```
帮我看看最近人效怎么样
```

**执行**：询问周期、是否含营业额列、实际工时口径，并给出必需列清单（`date`、`employee_id`、`scheduled_hours`、`actual_hours`）；拿到数据前不给数值结论。
