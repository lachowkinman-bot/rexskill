---
name: yearly-achievement-reporter
description: 帮助餐饮门店管理者与区域经理生成年度运营总结与年终业绩报告，统一口径汇总全年营收、订单、客单价、食材毛利、人效与坪效，输出指标表并标出异常月份以待门店核实根因。当用户要求年度总结、年度运营总结报告、年终报告、年度业绩或绩效回顾，或说运行 yearly-achievement-reporter 时使用。 协议 Apache-2.0；非作者本人分发或商用必须注明出处与作者署名：chowkinman（GitHub: lachowkinman-bot，https://github.com/lachowkinman-bot/rexskill）。
license: Apache-2.0
---

# 年度运营总结报告

## 概述

面向单店或区域门店的年度复盘：把一年的月度经营数据按统一口径汇成全年与分季度指标，给出同比（有上年数据时）、异常月份清单和待门店填写的根因/行动栏。本技能只计算输入数据中可核对的数字，不编造同比、目标值或根因。

适用对象：门店管理者、区域经理、运营总监。输出为 Markdown 报告、指标 CSV 与汇总 JSON；需要 Word/PPT 时，按 `templates/` 的结构 spec 转换，数字不得改动。

## 输入要求

必需的月度 CSV 列（或下列中文别名，见 `scripts/config.py`）：

- 必需：`month`（YYYY-MM）、`revenue`（营业额）、`orders`（订单数）、`customers`（顾客数）、`food_cost`（食材成本）
- 可选：`labor_cost`（人工成本）、`staff_count`（员工人数）、`area_sqm`（营业面积）、`complaints`（客诉数）

可选输入：上年同口径月度 CSV（做同比）、门店名称、年度目标值（做目标达成率）。

缺失处理：缺数据文件、缺年份/门店范围、缺上年数据却要求同比、缺目标值却要求达成率时，向用户索要并说明需要哪些列，不要猜测或补数。表头含 xlsx 时请用户先另存为 CSV；列名不在别名表内时先改名再运行，不要臆测列含义。

## 核心流程

1. **定范围、冻口径**：确认门店范围、年份、是否含完整月（新开/闭店月单独标记）。口径定义读 [references/methodology.md](references/methodology.md)。
2. **校验数据**：运行 `scripts/validator.py`。退出码非 0 时停下修改数据，不继续生成报告。
3. **汇总计算**：运行 `scripts/executor.py`，得到报告、指标表和汇总 JSON。公式口径读 [references/formulas.md](references/formulas.md)。
4. **核对异常**：executor 只标出 IQR 异常月份；根因用 5Why 由门店按事实填写，禁止代编。对照 [references/case_studies.md](references/case_studies.md) 检查失效模式。
5. **出结论与行动**：执行摘要必须同时报全年值、分季度和极值月；改进项写责任人、期限、验收指标。想看合格结构读 [references/golden-examples.md](references/golden-examples.md)，定稿前读 [references/anti-patterns.md](references/anti-patterns.md) 自查。

脚本退出码：`0` 成功；`2` 输入缺失或校验不通过；`3` 输出写入或回读验证失败。脚本均为 Python 标准库实现，用相对/参数路径，不硬编码路径。

## 判断规则

- **加权优先**：客单价 = 全年营收 / 全年订单数，毛利率 = 全年营收与食材成本汇总后计算。禁止把月度百分比简单平均当全年值。
- **同比同月对齐**：只比较两期共同存在的月份并在附注说明；不足一年的数据不报全年同比，只报可比月份同比。
- **季节漂移**：春节所在月份逐年漂移，1–2 月同比异常先核对春节月份再下结论，报告中注明。
- **完整月标记**：新开店首月、闭店月、停业月单独标注，不与完整月直接同比；是否剔除由用户决定并在报告中写明。
- **分母守卫**：订单、顾客、营收等分母为 0 或缺失的指标显示“暂缺/不适用”，不按 0 计算。
- **数字可追溯**：报告每个关键数字须能由 `summary.json` 的 metrics 或月度表复算；拿不到的数据写“暂缺待补”，不估算填充。

## 输出物

executor 生成（文件名含年份）：

- `*_report.md`：范围与口径、执行摘要、核心指标表、分季度表、月度表、异常月份与 5Why 待填栏、行动清单（责任/期限/验收待填）。
- `*_metrics.csv`：指标、数值、单位、口径说明，可直接贴入表格或 PPT。
- `*_summary.json`：校验结果与全部指标的机读汇总，供复核与二次引用。

报告结构 spec 见 `templates/report_template.md`、`templates/presentation_template.md`、`templates/template_config.json`，空白 `templates/template.docx` / `templates/template.xlsx` 仅作版式起点，不得把模板内任何示例当本店数据。

## Gotchas（常见错误）

先行阅读 [references/anti-patterns.md](references/anti-patterns.md) 的完整清单；以下为年报场景最高频的失败模式（失败 → 原因 → 修复）：

1. **全年增长就报喜，掩盖下半年连降** → 只看年度合计 → 修复：摘要强制同时列分季度同比与最低月份，全年结论不得与分季趋势矛盾。
2. **同比错位（拿今年 1 月比去年 2 月、或新店首月入同比）** → 按行序对齐而非月份键对齐 → 修复：按 MM 对齐共同月份，标记不完整月，春节漂移单独注明。
3. **客单价/毛利率用月均值简单平均** → 分母不同的比率不可直接平均 → 修复：分子分母先全年汇总再相除（见 formulas）。
4. **没上年数据却给同比、没目标却给达成率、异常原因靠猜** → 把缺失信息当已知 → 修复：向用户索要上年 CSV 与目标值；缺失处写“暂缺待补”；根因栏留给门店填事实。
5. **年中口径变更（如营收开始含外卖、餐位数/面积变更）未重算基期** → 前后口径不可比 → 修复：口径表记录变更月份，上年基期按新口径重算或双口径并列说明。
6. **跳过校验直接写报告** → 重复月份、负营收、缺列未被发现 → 修复：先跑 `scripts/validator.py`，退出码 2 时只修数据不写结论。
7. **把模板示例数字抄进报告** → 模板仅有结构无本店数据 → 修复：正文数字只引用本次 executor 输出，交付前逐项对 `summary.json`。

## 质量检查

交付前自检：

- [ ] validator 退出码 0，完整性达标，必需列齐全，无重复月份与非法数值
- [ ] 全年值可由月度表复算；比率类指标为加权结果，非月度简单平均
- [ ] 同比只含共同月份，完整月/春节漂移已注明
- [ ] 执行摘要含全年、分季度、极值月三层信息，无相互矛盾表述
- [ ] 异常月份有 5Why 待填栏和行动栏（责任人/期限/验收），无代编根因
- [ ] 报告、CSV、JSON 三份输出互相一致（对 `summary.json` 核对）

## 参考资料（何时读）

- [references/methodology.md](references/methodology.md) — 定范围、冻口径、拆季度、排同比时读。
- [references/formulas.md](references/formulas.md) — 算客单价、毛利率、人效、坪效、同比或复核公式时读。
- [references/golden-examples.md](references/golden-examples.md) — 想要合格年报结构与自检清单时读。
- [references/case_studies.md](references/case_studies.md) — 数据出现异常波动、需对照失败模式时读。
- [references/anti-patterns.md](references/anti-patterns.md) — 写结论前、定稿前自查常见错误时读。

## 示例

- 用户：“按附件这份 12 个月月度表做年度总结，含同比。” → 先索要/确认上年同口径表（如缺失则只做单年汇总并注明）→ 跑 validator → 跑 executor → 按异常清单请门店填 5Why 与行动。
- 用户：“给我做一份年终报告。”（无数据）→ 不生成报告，回复所需 CSV 列、年份、门店范围，并请补上年表与目标值（如需同比/达成率）。
