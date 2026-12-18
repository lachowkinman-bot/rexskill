---
name: training-plan-gen
description: Generates editable new-employee onboarding training plans for a single restaurant store, including day-by-day schedules, trainer assignments, and assessment sign-off checklists in Word and Excel. Use when the user asks for 新员工入职培训计划、培训计划、训练计划、员工培训安排、培训体系设计或运行 training-plan-gen, for example to plan a new hire's first week, mentor pairing, or competency assessment. 协议 Apache-2.0；非作者本人分发或商用必须注明出处与作者署名：chowkinman（GitHub: lachowkinman-bot，https://github.com/lachowkinman-bot/rexskill）。
license: Apache-2.0
---

# 新员工入职培训计划生成

## 概述

为餐饮单店生成可直接执行的新员工入职培训计划：按天编排模块、时段与带教角色，给出考核方式和独立上岗签核门槛，并输出可编辑的 Word 与 Excel 交付物。不编造员工姓名、门店信息、SOP 条款或考核标准——缺什么就向用户要什么。

适用对象：单店店长、区域经理、负责带教的新员工直属负责人。

## 需要先确认的输入

缺少关键输入时先提问，不猜测、不套用他店标准：

- 岗位（服务员、收银、后厨学徒等）与培训天数、每天可用时段（须避开高峰）
- 带教负责人角色（及带教与学员人数比）
- 必修模块来源：门店现有 SOP、卫生与食品安全要求（由用户提供原文或要点）
- 考核方式与独立上岗门槛（例如食品安全模块须全员考核通过）
- 已有排班或课程表文件（如有，CSV/JSON 均可）

只有岗位和天数、其余未知时，输出标注为「待门店确认」的草案框架，并把待确认项列成清单；不要把草案说成可直接上岗的正式计划。

## References（何时读）

- [references/methodology.md](references/methodology.md) — 编排培训计划的方法框架时读：模块划分、带教节奏、独立上岗门槛的通用结构。
- [references/golden-examples.md](references/golden-examples.md) — 需要成功模式参照时读：站位轮训、师带徒、签核门槛等可借鉴做法及取舍。
- [references/case_studies.md](references/case_studies.md) — 需要对照典型模式卡片时读（只借鉴机制，不引用未经核实的数字）。
- [references/anti-patterns.md](references/anti-patterns.md) — 方案成形前自检时读：十种失败模式及预警信号。
- [references/formulas.md](references/formulas.md) — 计算完成率、通过率、达标用时、留存率等指标或写 Excel 公式时读。

## 工作流程

1. **收集输入**：按上节清单向用户确认岗位、天数、时段、带教角色、模块来源、考核门槛。用户已提供 CSV/JSON 课程表时直接用该文件，不另行编排。
2. **校验输入**：运行 `scripts/validator.py`（见下）。校验不通过时先报告缺失字段或错误行号，修正后再生成，不跳过校验。
3. **黄金与失败模式对照**：读 `references/golden-examples.md` 与 `references/anti-patterns.md`，用成功模式（小步轮训、带教签核、考核门控）替换失败模式（一日灌完、只签到不考核、高峰期带教）。
4. **编排计划**：按天列模块/主题、带教角色、时长、考核方式；食品安全与卫生类模块前置且单独考核。理论依据只作解释：分布式练习与即时反馈比集中灌输更易形成可上岗技能。
5. **生成交付物**：运行 `scripts/executor.py` 输出 Excel 与 Word；脚本会回读校验输出，失败时按其退出码报告，不交付半成品。
6. **交付说明**：说明计划覆盖的天数与模块数、待门店确认项、考核门槛，并提醒在跟踪表里记录实际时长与签核结果供复盘。

## 确定性脚本

路径均为相对路径、由命令行参数传入；不读取固定绝对路径，不按操作系统猜测位置。

```bash
python scripts/validator.py --input evals/fixtures/sample_onboarding.csv
python scripts/executor.py --input evals/fixtures/sample_onboarding.csv --output-dir out --formats xlsx,docx
```

- `scripts/validator.py`：纯标准库。校验必填字段齐全、每行非空、`day` 为正整数、`duration_hours` 为正数、`(day, module, topic)` 不重复。退出码 `0` 通过，`3` 输入错误（错误信息含行号与字段名）。
- `scripts/executor.py`：校验后生成交付物并回读验证。退出码 `0` 成功，`3` 输入错误，`4` 输出生成或回读校验失败。二进制模板见 `templates/template.xlsx`、`templates/template.docx`，结构配置见 `templates/template_config.json`。
- `scripts/config.py`：必填字段、默认标题与退出码常量，两个脚本共用。

输入文件字段：`day, module, topic, trainer_role, duration_hours, assessment`（必填），`sign_off`（可选）。JSON 输入为对象数组或 `{"rows": [...]}` 之一。

## 输出规格

- **Excel（.xlsx）**：`培训计划`（按天行）、`考核签核`（每模块考核方式与签核栏）、`跟踪表`（计划/实际时长、完成情况）。
- **Word（.docx）**：标题、输入来源与待确认项、日程表、考核与独立上岗门槛、跟踪复盘清单。
- 报告不出现输入文件中没有的人名、店名或标准数值；示例门槛一律标注「须由门店按自身 SOP 确认」。

## 质量检查

- [ ] 必填字段齐全，校验脚本退出码为 0
- [ ] 每个模块有带教角色、时长与考核方式，不留空泛条目
- [ ] 高峰时段没有安排带教或轮训
- [ ] 独立上岗门槛明确，且不以出勤代替考核
- [ ] 输出文件回读校验通过，工作表/表格行数与输入一致
- [ ] 待确认项已单独列出，没有把草案冒充正式计划

## Gotchas（常见错误：失败 → 原因 → 修复）

| 失败现象 | 原因 | 修复 |
|---|---|---|
| 第一天发完全部 SOP，第二天开始独立上岗满堂灌 | 把交付文档当培训本身，缺少分日练习与反馈 | 按天拆小模块，每模块配练习或观察任务，带教当日复盘 |
| 学员出勤满勤即签核独立上岗 | 用到课代替达标，考核门槛缺失 | 设置模块考核与签核栏，食品安全类模块单独全员考核 |
| 培训排在午市/晚市高峰，带教无暇指导 | 排期未与营业节奏对齐 | 先向用户确认每日可用时段，高峰时段不排带教 |
| 校验被跳过，缺字段的课程表混进正式计划 | 只生成不校验，空值被静默带过 | 先跑 `scripts/validator.py`，退出码 3 时按行号补齐再生成 |
| 脚本因缺少第三方库无法运行 | 旧脚本硬依赖未安装的包 | 脚本只用标准库读写 CSV/JSON；生成 xlsx/docx 时才用 openpyxl/python-docx，缺库时明确报错退出码 4 |
| 用模板占位文件冒充成品文档 | 模板文件实为纯文本，打开即损坏或为空 | 使用 `templates/` 下可正常打开的真实空白模板，生成后回读校验行数 |

## 成功与失败模式速览

- 成功模式：站位轮训逐岗过关、师带徒一对一结对、每段达标签核后才进下一岗（详见 `references/golden-examples.md`）。
- 失败模式：只讲不练、无带教人、只签到不考核、计划与高峰时段冲突、培训后无人跟踪（详见 `references/anti-patterns.md`）。
- 案例卡片只借鉴机制，不复述任何未经核实的提升比例（见 `references/case_studies.md` 与 `references/formulas.md` 中指标口径）。
