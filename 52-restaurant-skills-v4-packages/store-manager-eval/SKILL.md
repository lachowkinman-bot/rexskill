---
name: store-manager-eval
description: Evaluates restaurant store managers against capability dimensions and builds targeted coaching plans from assessment scores or review records. Use when the user asks for 店长能力评估、店长评估、经理评估、店长考核、人才评估、多店管理中的店长辅导, or invokes store-manager-eval to score or compare managers, identify capability gaps, or set a 30/60/90-day improvement plan. Do not use for menu, ordering, weather, scheduling alone, or purely definitional questions about evaluation theory. 协议 Apache-2.0；非作者本人分发或商用必须注明出处与作者署名：chowkinman（GitHub: lachowkinman-bot，https://github.com/lachowkinman-bot/rexskill）。
license: Apache-2.0
---

# 店长能力评估与针对性辅导

## 概述

把分散的考核分数、巡店记录或面谈结论，转成可复核的维度评分、短板清单和带责任人/期限/验收口径的辅导计划。确定性计算交给脚本；判断与辅导对话由本技能完成。不编造分数、基线或标杆数字。

## 何时使用 / 不使用

- 使用：给一位或多位店长/经理打分、排名、找短板、制定针对性辅导或复评计划；用户说“运行 store-manager-eval”。
- 不使用：仅排班、订货、菜单与点餐、天气等日常事务；只问“什么是店长评估”的概念解释。
- 模糊请求（如“店长能力怎么样，帮我看看”但未说明对象、周期和数据）：先追问对象、评估周期、数据来源与维度口径，不要直接打分。

## 输入（缺什么就问，不猜）

必需：一行一位经理的记录，包含经理标识（可用代号）和以下五维分数（0–100）。列名可用英文规范名或下列中文别名。

| 规范列名 | 含义 | 可接受别名 |
|---|---|---|
| `manager_id` | 经理标识（代号或编号） | 店长ID、店长编号、经理ID、id |
| `operations` | 运营执行 | 运营执行、运营管理 |
| `people` | 人员管理与培训辅导 | 人员管理、培训辅导、团队管理 |
| `customer` | 顾客体验 | 顾客体验、服务体验 |
| `cost_control` | 成本与损耗控制 | 成本控制、损耗控制 |
| `communication` | 沟通与复盘 | 沟通复盘、沟通、复盘 |

可选：评估周期、门店代号、证据来源（考核表/巡店/培训记录/顾客反馈的时间与出处）、用户自定权重。缺任一必需列或任一分数为空时停下来向用户索取，**不用 0 填充缺失值，也不用均值代替缺失维度**。

## 核心流程

1. **校验**：先运行校验脚本（见下）。缺列、重复 `manager_id`、空值、非数值或超 0–100 范围时，报告具体行/列并停在补数环节，不进入评分。
2. **评分**：运行评分脚本得到加权总分与等级。自定义权重须五维齐全、非负且合计为 1；未给权重时用下节默认权重，并在报告中显式写明。
3. **找短板**：总分达标不能掩盖单维短板。任一维度低于维度下限（默认 60）即列入差距清单，附证据来源与一句可观察的行为表现，不写人格化标签。
4. **定根因**：对每个短板用 5Why 或“表现→直接原因→系统原因”区分能力问题、意愿问题与资源/流程问题（见 Gotchas），不要把排班、培训时长等系统因素误判为个人能力。
5. **定辅导计划**：每项差距给出一个 30 天内可执行动作、责任角色（直属上级为责任人、店长本人执行）、复盘节奏与验收口径（如复评该维度分数、巡店记录证据）。无差距时写维持与带教计划，不虚构问题。
6. **输出与复评**：按“输出结构”交付，并约定复评日期与复算方式，复评仍用同一脚本与同一权重，保证可比。

## 评分规则

- 默认权重：运营执行 0.30、人员管理 0.25、顾客体验 0.20、成本控制 0.15、沟通复盘 0.10，合计 1。
- 等级（基于加权总分）：≥85 优秀；≥合格线（默认 70）胜任；≥合格线−15 发展中；其余需重点辅导。
- 维度下限（默认 60）：低于下限的维度无论总分多高都进入差距清单与辅导计划。
- 分数必须是用户提供的评估结论或可追溯记录的量化结果；缺少证据的维度先补证据，不要凭印象填分。

## 运行脚本（scripts/）

所有路径用相对、正斜杠写法（如 `scripts/evaluate_store_managers.py`）；输入路径由命令行参数给出，不写死绝对路径。脚本仅用 Python 标准库，无第三方依赖。

```bash
python scripts/validate_assessment.py --input evals/fixtures/sample_scores.csv
python scripts/evaluate_store_managers.py --input evals/fixtures/sample_scores.csv --output out/store_manager_eval.json --csv-output out/store_manager_scorecard.csv
```

- `scripts/validate_assessment.py`：校验必需列、重复标识、完整性（默认门槛 95%）与分数范围。退出码：0 通过，2 校验失败，1 文件/解析错误。
- `scripts/evaluate_store_managers.py`：计算总分、等级、短板差距与 30 天辅导动作，写出 JSON（可用 `--csv-output` 另写 CSV 记分卡）。可选参数：`--weights operations=0.3,people=0.25,customer=0.2,cost_control=0.15,communication=0.1`、`--pass-score`、`--dimension-floor`。退出码含义同上；校验失败时不写出分数文件。

退出码非 0 时向用户报告 stderr 中的具体行列错误，修复输入或参数后重跑，不要改脚本来迁就脏数据。

## 参考资料（何时读）

- [references/methodology.md](references/methodology.md)：需要维度定义、评估节奏或成功标准口径时读。
- [references/golden-examples.md](references/golden-examples.md)：需要对照好的行为模式（而非数字）校准差距描述时读；所列品牌仅为模式参考，不含真实经营数据。
- [references/anti-patterns.md](references/anti-patterns.md)：下结论前、或发现“总分掩盖短板”等苗头时读。
- [references/formulas.md](references/formulas.md)：需要完整性、环比、IQR 异常值等公式口径时读。
- [references/case_studies.md](references/case_studies.md)：需要综合提炼的模式案例启发思路时读；案例数字已去除，不得当作真实门店数据引用。
- [templates/report_template.md](templates/report_template.md)：组装报告正文结构时读；[templates/data_template.md](templates/data_template.md)：组装数据表结构时读。
- [examples/example1.md](examples/example1.md)：需要完整对话样例时读。

空白模板文件 `templates/template.xlsx`、`templates/template.docx` 可作交付物底板，表头/章节已预置，不得把示例代号当真实数据填入对外版本。

## 输出结构

1. **记分卡**：经理代号、五维分、加权总分与等级、所用权重与合格线、单维低于下限的差距清单。
2. **证据说明**：每项分数的数据来源与周期；无证据的维度标注“待补”，不给结论。
3. **辅导计划表**：差距维度、30 天动作、责任角色、复盘节奏、验收证据、复评日期。
4. **报告正文**（按模板）：执行摘要 → 详细分析 → 改进方案 → 跟踪计划。需要 `.xlsx`/`.docx` 交付时用空白模板填充以上内容，脚本的 JSON/CSV 是可复算的中间结果。

## Gotchas

- **失败**：只用一周或少数几次观察就给能力定级。**原因**：样本覆盖不了工作日/周末与不同班次，结论被偶然因素带偏。**修复**：向用户确认评估周期与样本量；周期不足时只给“初步观察”，不给等级。
- **失败**：用总分达标掩盖某个维度已低于下限。**原因**：加权平均把短板摊薄。**修复**：报告必须单独列出低于维度下限的维度并配辅导动作（脚本的 `gaps` 输出即按此生成）。
- **失败**：缺失维度被填 0 或填平均分后照常排名。**原因**：把“没有数据”误当“能力为零”。**修复**：先跑校验脚本，缺列/空值就停下索取数据，绝不替用户补分。
- **失败**：把系统问题（排班不合理、培训无人带）判为经理个人能力差。**原因**：只看单维分数，不问产生分数的过程。**修复**：对每个短板追问直接原因与系统原因，辅导计划中区分“他的动作”与“上级要给的支持”。
- **失败**：评估结论写成“管理能力不足”一类无法验证的标签，且无后续动作。**原因**：结论不可观察、无责任人与期限。**修复**：改写为可观察行为 + 30 天动作 + 验收证据（如巡店表、培训签到与复评分数）。
- **失败**：拿参考资料里的品牌案例数字当本店目标或考核线。**原因**：模式案例不是真实门店数据。**修复**：只借行为模式，目标线由用户基线与本店历史数据确定，并在报告中注明口径。

## 输出前自检

- [ ] 每个分数都有来源与周期，缺失维度已标注“待补”而非填 0。
- [ ] 权重合计为 1、合格线与维度下限已写明，等级与脚本输出一致。
- [ ] 每项低于下限的维度都有辅导动作、责任角色、期限与验收证据。
- [ ] 未引用未经核验的品牌数字，未使用真实姓名或真实经营数据（示例代号除外）。
- [ ] 已运行脚本且退出码为 0；失败时已向用户说明具体行列错误。

## 示例对话

```text
用户：运行 store-manager-eval，帮我看看这几位店长谁需要重点辅导。
助手：先校验输入文件 → 退出码 0 后评分，报告总分/等级，并单独列出低于维度下限的维度与 30 天辅导动作。
```
