# 使用示例

样例文件均为合成数据（示例门店A，2026-01-01 至 2026-01-14），仅用于演示格式、口径与脚本行为，不是真实门店经营数据，不得把样例数字写成用户门店的结论。

## 示例1: 上传单店现金流数据做预警

**用户输入**:
```
上传了门店现金流表，帮我看看现金流预警，未来两周有没有风险
```

**执行**:
```bash
python scripts/validator.py --input examples/cashflow_sample.csv
python scripts/executor.py --input examples/cashflow_sample.csv --output-dir out --formats json,xlsx,docx
```

**样例结果（仅对样例文件成立）**: 验证通过（44 行、14 天、完整性 100%）；未含计划支出时风险等级为 yellow——期间最低余额 3110.00、期末余额 4860.00 均低于默认安全缓冲 5000.00，且最近 7 天合计净现金流 −3130.00；1 月 5 日（租金）与 1 月 10 日（工资）为负净大额日并被识别为流出异常。输出 `cashflow_report.xlsx`、`cashflow_report.docx` 与 `cashflow_analysis.json`。

## 示例2: 补上到期支出日历再预测

**用户输入**:
```
下周要发工资、付水电费，余额够吗？把计划支出算进去看看
```

**执行**:
```bash
python scripts/executor.py --input examples/cashflow_sample.csv --planned examples/planned_payments.csv --output-dir out --formats json
```

**样例结果（仅对样例文件成立）**: 含计划支出后升为 red——未来 14 天预测最低余额 −2860.00（中位数日净 +495.00，水电费、食材预付、工资、税费按到期日扣减）。结论须同时写明预测基线、到期构成与未决事项，不得只报“会穿仓”三个字。

## 示例3: 数据残缺时停下补数

**用户输入**:
```
帮我做现金流预警（只贴了一行：日期、流入，没有流出列和余额）
```

**执行**: 先跑验证，必需字段缺失/行数不足时退出码 1，停下并索要 `date`、`inflow`、`outflow` 三列完整数据（余额列或期初余额、类目、未来两周计划支出一并索要），不编造余额、不给等级。

---
注：以上金额与结论只对应合成样例；真实任务中必须用用户提供的同口径数据现算，并声明期间、阈值和是否含计划支出。
