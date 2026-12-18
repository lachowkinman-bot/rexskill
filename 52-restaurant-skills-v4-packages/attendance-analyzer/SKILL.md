---
name: attendance-analyzer
description: "Analyzes restaurant attendance and labor productivity （考勤分析、人效分析） from CSV/XLSX exports by comparing scheduled vs actual hours, overtime, absence and revenue per labor hour. Use when the user asks to analyze employee attendance, work hours, scheduled vs actual punches, overtime or 人效/工时效率 for a single store, or to turn an attendance export into a summary and action list. Keywords: 考勤， 工时， 排班， 人效， 员工效率， attendance, overtime, labor productivity." 协议 Apache-2.0；非作者本人分发或商用必须注明出处与作者署名：chowkinman（GitHub: lachowkinman-bot，https://github.com/lachowkinman-bot/rexskill）。
license: Apache-2.0
---

# Attendance Analyzer — 员工考勤与工时效率关联分析

## Overview

分析单店餐饮门店的考勤与工时效率：把排班工时、实际工时、缺勤、加班与门店营业额放在同一时间口径下对账，给出可复测的数值结论和改进清单。本技能处理已汇总的行级数据（每行一人一日），不读取打卡机原始流水，也不做工资结算或劳动法认定。

输出以确定性脚本算出的 JSON 汇总为准，再据此填充 `templates/` 中的空白模板或撰写 Markdown 报告。不要凭直觉编造工时、营业额或百分比。

## Inputs — 必须先拿到的数据

缺任何一项先向用户要，不要猜路径、周期或口径：

| 字段 | 必需 | 说明 |
|---|---|---|
| `date`（日期） | 是 | `YYYY-MM-DD`，至少连续 7 天且含一个周末 |
| `employee_id`（员工编号/工号） | 是 | 用编号不用真实姓名；无编号时请用户脱敏后再传 |
| `scheduled_hours`（排班工时） | 是 | 当日计划工时 |
| `actual_hours`（实际工时） | 是 | 当日实际出勤工时（口径需注明是否含休息时间） |
| `absence_hours`（缺勤工时） | 否 | 无此列时脚本跳过缺勤汇总，不推算 |
| `revenue`（营业额） | 否 | 门店日级营业额，同一天各员工行重复出现时脚本按日去重，不逐行相加 |
| `orders`（订单数） | 否 | 同为日级口径，按日去重 |

支持 `.csv`（脚本直读）。`.xlsx` 需先在本地另存为 CSV，或由用户粘贴表格文本转成 CSV；粘贴文本含分隔符不一致时，先请用户确认列名再清洗。

中英文列名别名见脚本 `analyze_attendance.py` 中的映射；列名不在映射内时请用户改名，不要静默猜测列含义。

## Workflow

### 1. 接收与隐私检查

- 确认文件路径由用户经参数/上传给出；本技能不含硬编码绝对路径，缺路径就问。
- 检查是否含真实姓名、手机号等个人信息；有则停下，要求脱敏或改用工号。

### 2. 验证与计算（确定性脚本）

在技能目录下运行（相对路径，示意）：

```bash
python scripts/validator.py --input <考勤文件>.csv
python scripts/analyze_attendance.py --input <考勤文件>.csv --output out/summary.json
```

- `scripts/validator.py`：只查完整性与必需列，输出判定 JSON。退出码 `0` 通过、`1` 完整性不达标、`2` 输入错误（缺文件/缺列/空表）。
- `scripts/analyze_attendance.py`：算总排班/实际工时、加班工时、短缺工时、缺勤、按员工与按日汇总、营业额去重后的每小时营业额（人效），并在写出输出后回读校验 JSON。退出码同上，`1` 还含输出校验失败。
- 脚本报错时原样转述缺失列/行号给用户补数据，不要绕过验证直接下结论。

### 3. 解释指标（先对口径，再谈结论）

每次引用指标必须同时给出分子、分母和周期。判断规则：

- 人效用工时做分母，不用人数：`营业额 / 实际工时` 反映实际产出效率，`营业额 / 排班工时` 反映排班规划效率，两者都要报，不混用。
- 加班按行取正差额逐行相加（`max(实际-排班, 0)`），不能用净差额抵消缺勤，两者分开报。
- 只看 7 天以内、或周期不含周末的数据，只能描述现状，不能下“效率提升/恶化”结论。
- 跨午夜班次按归属日期说明口径；营业额与工时日期必须同口径后再算人效。
- 兼职、临时工与全职分开看利用率，合并平均会掩盖过载个体。

公式与分母定义见 [references/formulas.md](references/formulas.md)（计算任何指标前读）。

### 4. 诊断根因

数值异常（加班集中、缺勤集中、某日人效骤降）才做 5Why，并把每层原因落到可核查的记录上（哪天、哪类班次、是否周末）。方法框架见 [references/methodology.md](references/methodology.md)（设计分析维度时读）；常见误判见 [references/anti-patterns.md](references/anti-patterns.md)（下结论前读）。

### 5. 输出交付物

以脚本 JSON 为唯一数值来源，结构如下：

- 执行摘要：周期、总工时、加班/缺勤、每小时营业额、3 条以内核心发现。
- 详细分析：按日与按员工表、周末/工作日对比、异常日标注。
- 改进清单：行动项、责任角色、复测指标与日期（如“下周同口径复测加班工时”）。
- 跟踪表：计划值、实际值、偏差与是否达标。

落盘形式：填充 `templates/template.xlsx`（执行摘要/原始数据/分析结果/改进方案/跟踪表）与 `templates/template.docx`（封面/执行摘要/详细分析/改进建议/附录），列定义见 `templates/data_template.md`、`templates/report_template.md` 与 `templates/template_config.json`；无办公软件环境时直接交 Markdown 报告，数值仍来自同一份 JSON。脚本本身只产出 JSON 汇总，不要声称脚本直接生成了 xlsx/docx。

## References — 按需读取

- [references/methodology.md](references/methodology.md)：首次设计分析或确定维度时读。
- [references/formulas.md](references/formulas.md)：计算/复核任一指标时读。
- [references/golden-examples.md](references/golden-examples.md)：需要对照好的做法模式时读（为可迁移模式，非未核实的品牌经营数据）。
- [references/case_studies.md](references/case_studies.md)：需要具体场景推演时读（合成教学场景，非真实门店数据）。
- [references/anti-patterns.md](references/anti-patterns.md)：给出建议前、排查异常结论时读。

## Scripts

- `scripts/analyze_attendance.py`：标准库实现的确定性计算（argparse 参数 `--input`、`--output`、`--min-completeness`），显式退出码，输出回读校验。
- `scripts/validator.py`：标准库实现的数据完整性闸门，复用同一套列映射与解析规则。

## Gotchas

| 失败现象 | 原因 | 修复 |
|---|---|---|
| 人效忽高忽低、与体感不符 | 分母一会儿用人数一会儿用工时，或营业额逐行相加重复计数 | 固定用人时分母；日级营业额先按日去重再计算 |
| 加班很多却算出“没加班” | 用实际减排班的净差额，把缺勤抵消掉加班 | 加班与短缺逐行取正差额分开汇总 |
| 只看两三天就断言周末人效差 | 样本不含完整周周期，周末/工作日混比 | 至少 7 天含周末；不足时只报现状并注明局限 |
| 夜班后半段工时记到次日 | 打卡日期归属与营业额日期错位 | 先统一归属口径再对账，报告中写明口径 |
| 拿营业额缺失的表硬算人效 | 无营业额列却推算每小时产出 | 无营业额只报工时结构，建议补当日营业额后复算 |
| 报告带真实姓名被转发泄露 | 原始导出未脱敏 | 停报并要求工号替换；汇总只用员工编号 |
| 依赖 pandas 的旧脚本在本机跑不起来 | 环境无 pandas，且旧执行器对 docx 只打日志不写文件 | 改用标准库脚本；交付物由 JSON 填充模板生成并回读校验 |

## Templates & Examples

- `templates/template.xlsx`、`templates/template.docx`：空白模板（无真实数据），按上节结构填充。
- `templates/` 下的 Markdown 说明与 `template_config.json`：列结构与分页/样式配置。
- [examples/example1.md](examples/example1.md)：用户想要完整走一遍流程时读。

## Boundaries

- 纯概念问题（如“什么是人效”）简短答概念即可，不要强行索要数据跑分析。
- 工资核算、社保、劳动争议认定不在本技能范围，说明边界后建议走人事/法务口径。
- 用户只给口头描述、无任何数据时，请其提供 CSV 或粘贴表格；在拿到数据前不给数值结论。
