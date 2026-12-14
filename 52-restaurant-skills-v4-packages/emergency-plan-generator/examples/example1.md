# 使用示例

## 示例1: 用逐小时客流数据生成客流爆满预案

**用户输入**:
```text
春节高峰可能爆满，帮我按这份逐小时客流表做应急预案
```

**执行**:
```bash
python scripts/executor.py --input evals/fixtures/sample_peak.csv --scenario crowd_surge --output-dir output --date 2026-02-16 --capacity-per-staff-hour 20
python scripts/validator.py --plan output/emergency_plan.md --checklist output/action_checklist.csv
```

第一条命令退出码 0 时生成 output/emergency_plan.md、output/action_checklist.csv 和 output/run_summary.json，并打印峰值时段与缺口；第二条命令退出码 0 表示必填章节齐全、无未解决占位符。

**输出口径（以示例夹具复算）**:
- 峰值时段 12:00，预计客流 140 位，座位数 60，每座位客流 2.3333 位/座/小时。
- 服务能力假设为每名员工每小时 20 位（命令行给定、写入假设），峰值所需 7 人，峰值在岗 7 人，缺口 0。

## 示例2: 停电事件先处置后成文

**用户输入**:
```text
店里突然停电，冷链告警，帮我写停电应急预案
```

**执行顺序**:
1. 立即执行停电第一动作：记录断电时刻、冷链保持关门并记温、收银切离线流程。
2. 向用户索取座位数、逐小时客流或峰值数据；数据齐备后再运行脚本生成预案。
3. 用 scripts/validator.py 校验成稿，待确认项补齐前只作草案。

## 示例3: 燃气泄漏的先行指令

**用户输入**:
```text
闻到燃气味了，紧急计划怎么写？
```

**回答顺序**:
1. 先给安全指令：立即疏散到室外安全距离，清点人数，拨打 119；仅在安全前提下关气源，不开关电器、不返回取物。
2. 再说明事件稳定后如何补齐预案：确认疏散集合点、阀门位置（由熟悉现场者确认）、负责人和恢复营业的批准人。

**注**: 示例中的数字只来自夹具 CSV 和显式参数，实际执行时不把示例数字套用到其他门店。
