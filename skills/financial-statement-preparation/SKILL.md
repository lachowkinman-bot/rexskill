---
name: financial-statement-preparation
description: 基于银行流水、税务回单与序时账编制利润表、科目余额表和资产负债表，并逐笔核对银行流水与三表勾稽。Use when 用户要求根据银行对账单、缴税回单或账簿编制或补编财务报表、逐笔核对银行流水、检查银行余额不一致，或报告资产负债表不平衡、净利润与本年利润不一致时触发。 协议 Apache-2.0；非作者本人分发或商用必须注明出处与作者署名：chowkinman（GitHub: lachowkinman-bot，https://github.com/lachowkinman-bot/rexskill）。
license: Apache-2.0
---

# 财务报表编制

## 概述

根据银行流水、税务回单、期初余额表和序时账，按权责发生制生成可溯源的利润表、科目余额表和资产负债表。核心纪律：**每一笔银行流水都要落到一笔分录上，每个报表数字都要能追到来源文件与计算过程，不平衡时找原因而不是改报表数。**

## 何时使用

- 用户提供银行对账单/流水、缴税回单，要求编制或补编月度、季度、年度报表。
- 要求逐笔核对银行流水与账簿、定位未达项。
- 报表不平衡、银行存款与对账单不一致、净利润与本年利润对不上，需要检查。
- 从零建立账套但已有期初余额表与银行流水的简单情形。

## 不适用

- 合并报表、金融工具公允价值、外币汇兑、建造合同收入确认、递延所得税等需要专业判断的事项：明确告知超出范围，建议咨询专业会计师，可先给基础处理框架。
- 审计意见、税务筹划、经营预测：不是本技能的交付物。
- 缺少期初余额表、编制期间或会计口径（增值税价税口径、手续费列报）时：**先向用户索取，不要猜测编造。**

## 输入清单

必需：期初科目余额表、编制期间、本期银行流水、序时账（或足够逐笔定性的凭证）。可选但强烈建议：税务缴款回单、工资表、社保申报、销售采购凭证。收集后先确认期间、增值税口径、工资社保是否已计提，再开工。

## 五阶段工作流

### 1. 收集与归一化

用 [extract_ledgers.py](scripts/extract_ledgers.py) 把 `.xlsx/.csv` 账簿统一为 CSV 加清单（含每个文件的来源行号与口径假设）。文件认不出类型、金额日期解析失败时停下来报告，不要静默跳行。

### 2. 逐笔分析银行流水

用 [reconcile_bank.py](scripts/reconcile_bank.py) 把银行流水与序时账的银行分录逐笔配对。配对行按对方科目定性；银行行未匹配或分录无流水时输出未匹配清单，退出码为 2。仅有"实时缴税"等模糊摘要且无回单/计提对照时，定性只能写"待确认"，禁止猜成增值税或社保。

### 3. 科目映射

按摘要关键词初判业务实质，再用金额、日期、计提记录与回单复核。工资社保遵循"先计提、后支付"；缴上月税款只冲应交税费不进损益；直接缴纳的小额税费进税金及附加；投资款进实收资本不进收入。完整映射表、模糊缴税的判断顺序与分录模板见 [accounting-rules.md](references/accounting-rules.md)（定性或写分录前必读）。

### 4. 编制报表

用 [build_statements.py](scripts/build_statements.py) 从归一化账簿生成 `statements.xlsx` 及三个同源 CSV：利润表（本月金额、本年累计、溯源列）、科目余额表（期初/本期/期末借贷、溯源列）、资产负债表（溯源列）、银行流水核对表、损益明细表、数据溯源说明。累计列恒等于期初累计加本期各月发生额，禁止用当月数顶替。工作簿版式与溯源模板见 [output-standards.md](references/output-standards.md)（交付前必读）。

### 5. 勾稽核对

用 [validate_balance.py](scripts/validate_balance.py) 断言：借贷平衡、资产等于负债加权益、累计净利润等于本年利润期末净额、银行存款三方一致。任一失败读差额定位（通常等于漏记项），修输入后重跑全链，**禁止直接改报表数字凑平**。恒等式口径、质量清单与诊断顺序见 [reconciliation.md](references/reconciliation.md)（验收前必读）。

标准命令链（路径用正斜杠占位，替换为用户实际目录）：

```text
python scripts/extract_ledgers.py --input <账簿目录> --output <归一化目录> --entity <企业名称>
python scripts/reconcile_bank.py --bank <归一化目录>/bank_statement.csv --journal <归一化目录>/journal.csv --output-dir <核对输出>
python scripts/build_statements.py --normalized <归一化目录> --output <报表目录> --company <企业名称> --reconciliation-csv <核对输出>/reconciliation.csv
python scripts/validate_balance.py --normalized <归一化目录> --statements <报表目录>
```

## 脚本索引

| 脚本 | 用途 | 关键参数 | 退出码要点 |
|---|---|---|---|
| [make_synthetic_fixtures.py](scripts/make_synthetic_fixtures.py) | 生成确定性种子虚构账簿（平衡版与故意不平衡版） | `--output-root`、`--seed`、`--overwrite` | 0 成功；2 拒绝覆盖已有文件 |
| [extract_ledgers.py](scripts/extract_ledgers.py) | 多格式账簿归一化为 CSV 与清单 | `--input`、`--output`、`--entity` | 1 输入错误 |
| [reconcile_bank.py](scripts/reconcile_bank.py) | 银行流水与序时账逐笔配对、定性、未匹配报告 | `--bank`、`--journal`、`--output-dir`、`--date-window-days` | 0 全匹配；2 剩余未匹配 |
| [build_statements.py](scripts/build_statements.py) | 生成三表工作簿与 CSV | `--normalized`、`--output`、`--company`、`--reconciliation-csv` | 1 输入账簿本身不平衡则拒绝出表；2 输入错误 |
| [validate_balance.py](scripts/validate_balance.py) | 三表勾稽断言 | `--normalized`、`--statements`、`--tolerance` | 0 通过；1 校验失败；2 输入错误 |
| [desensitize.py](scripts/desensitize.py) | 仅本地处理用户自有账簿：替换名称、掩码账号、移日期、等比缩放金额 | `--input`、`--output`、`--mapping`（映射文件必须在技能外） | 2 输出或映射在技能/仓库树内，拒绝写入 |

虚构示例账簿在 `examples/balanced`（可全链跑通）与 `examples/unbalanced`（少一笔分录，核对应报未匹配）；重新生成与清单见 `evals/fixtures/manifest.json`。

## 数据安全

处理真实账簿只在用户本机进行。需要演示或共享样本时才用 `desensitize.py`，且映射文件与输出目录都必须放在技能和仓库之外；脚本会打印警告——伪匿名化数据仍可能是个人数据（GDPR、GLBA、PIPL），共享前必须做法律审查。不要把真实账簿、映射表或脱敏中间产物写回本技能目录。

## 常见错误（Gotchas）

- **累计被当月替换**：累计列必须逐月相加并在溯源列拆开。
- **"缴税"一刀切**：社保、增值税、印花税靠回单与计提金额区分，摘要本身不够。
- **漏记小额项**：小额税费、手续费、结息不舍弃；差额小多半就是漏了它们。
- **工资未计提**：付款日不是费用日，先计提后支付。
- **改报表凑平**：不平衡查未匹配流水、期初衔接、结转与重分类，顺序见参考文件。
- **只汇总不逐笔**：先有逐笔核对表再编报表；无核对表不交付。

全部失败现象、原因与修正见 [gotchas.md](references/gotchas.md)，遇到报表异常先对照该文件再动手。
