---
name: meeting-briefing-gen
description: Generates restaurant store-manager meeting data briefings that summarise per-store revenue, orders, weighted average ticket and previous-period change, with flagged drops and a fill-in action list. 当用户需要为店长会议或区域例会准备关键数据简报、会议报告/PPT提纲，并指出各门店环比异常与待办行动时使用，关键词包括店长会议、会议简报、数据简报、简报生成、经营简报。 协议 Apache-2.0；非作者本人分发或商用必须注明出处与作者署名：chowkinman（GitHub: lachowkinman-bot，https://github.com/lachowkinman-bot/rexskill）。
license: Apache-2.0
---

# 店长会议关键数据简报

## 概述

把多门店同口径经营数据（营业额、订单数、可选投诉数与上期对比值）聚合为一份可直接开会的简报：先给总览与门店排名，再标出环比异常门店，最后留待会议填写责任人与截止日期的行动清单。

边界：这不是会议纪要转写，也不是单店人效/食材成本诊断。若用户只要定义、理论或会议录音纪要，不用本技能。

## 输入与缺失处理

必需字段：门店、日期、营业额、订单数（英文 `store,date,revenue,orders` 或中文表头均可）。可选：投诉数、上期营业额、上期订单数（有则做同门店环比）。

- 缺数据、缺期间或缺字段时，向用户索要，不要猜门店名、期间天数、目标值或责任人。
- 粘贴文本先让用户存为 CSV；`.xlsx` 需先导出 CSV 再跑脚本（脚本只读 CSV，避免依赖未声明的库）。
- 先确认口径统一：营业额是否含税、是否已冲减退款、统计天数是否一致。口径混用时先停下来核对，不要直接对比。

## 工作流程

1. **核对口径与期间**：同一对比须同天数、同含税口径；本期只有部分天数时标注“不可直接环比”。
2. **聚合验证（跑脚本）**：用下面的确定性脚本校验必填列、计算每店合计与加权客单价、算环比并标记超过阈值的下降门店。脚本退出码非 0 时按其报错向用户索要/修正数据，不要绕过。
3. **解读异常**：脚本的阈值提示（如营业额环比下降 ≥10%）只是“值得在会上问”的信号，不是根因结论。用 5Why 把原因写成待确认问题（口径？营业天数？天气/活动？排班？），等门店确认。
4. **成稿**：按“执行摘要 → 门店明细表 → 异常与需确认事项 → 数据质量说明 → 行动清单（责任人/截止日期待填）”组织，套用 `templates/report_template.md`（Word 结构）或 `templates/presentation_template.md`（PPT 页序）。
5. **交付前复核**：总营业额/总订单可与脚本 JSON 汇总对账；推测必须标“待确认”；行动项有门店、问题、待填的责任人与验收标准。

黄金/失败对照的版式与写法见 [references/golden-examples.md](references/golden-examples.md)：好的简报是“一页总览先行 + 异常门店单列 + 行动落到人”，失败版式只有排名没有环比口径、或把推测写成结论。

演示数据（虚构门店，仅示版式）：总营业额 71600.00、加权客单价 40.16，示例门店C 环比 -24.9% 被标红并进入行动清单。

## 脚本

`scripts/generate_briefing.py`（纯标准库，无 pandas 依赖）：

```bash
python scripts/generate_briefing.py --input <门店数据.csv> --output <简报.md> \
  [--json-summary <汇总.json>] [--alert-drop-pct 10]
```

- 输出 Markdown 简报（不要声称已生成 `.pptx/.docx`，除非在本地办公软件中真的转换并打开核对过）。
- 退出码：`0` 成功（警告会写进简报的数据质量说明）；`2` 输入缺失/缺列/数值非法；`1` 输出写入失败。
- 冒烟夹具：`evals/fixtures/sample_store_week.csv`（3 家虚构门店，预期退出码 0、1 家异常门店、完整性 100%，并提示天数只有 3 天）。

## 参考资料

只读一层，需要时按下列触发条件打开：

- [references/methodology.md](references/methodology.md) — 需要完整分析框架（描述/诊断/预测/规范四层）与成功标准时。
- [references/formulas.md](references/formulas.md) — 计算客单价、环比、坪效、人效、翻台率或设定异常阈值时。
- [references/anti-patterns.md](references/anti-patterns.md) — 简报出现只看排名、样本太短、行动无闭环等征兆时。
- [references/golden-examples.md](references/golden-examples.md) — 需要一页总览范例或对失败版式的改法时。
- [templates/report_template.md](templates/report_template.md) — 输出 Word 报告结构时。
- [templates/presentation_template.md](templates/presentation_template.md) — 输出 PPT 页序时。
- [examples/example1.md](examples/example1.md) — 需要一次完整调用的输入/输出对照时。

## Gotchas

真实失败 → 原因 → 修复：

1. **对比期天数不等却直接算环比** → 本期 3 天对上期 7 天必然“下降” → 先核对 `days`，天数不等就标不可比；趋势结论建议至少 7 天数据。
2. **客单价取“各店客单价的平均”** → 大店小店同权，结果失真 → 只能用 Σ营业额÷Σ订单数（脚本口径），不要二次平均。
3. **营业额口径混用**（含税/不含税、退款未冲减混在一起） → 门店间不可比 → 成稿前确认口径并在简报注明；混用时停手核对。
4. **把阈值提示写成根因**（如“客流下降是因为天气”） → 数据里根本没天气字段，是编造 → 写成待店长确认的问题，外部因素只在门店确认后回填。
5. **只有排名、没有行动闭环** → 会开完问题还在 → 每个异常门店在行动清单占一行，责任人/截止日期/验收标准“待填”，不要替用户编人名。
6. **把空模板文件冒充交付物**（旧版 `.docx/.xlsx` 只是文本占位、脚本只打日志不写文件） → 用户打不开或内容为空 → 只交付脚本真实写出的 Markdown；需 Word/PPT 时明说需本地转换，不要假称已生成。
7. **无数据就生成“看起来合理”的简报** → 全是编造数字 → 缺数据时只索要 `store,date,revenue,orders` 的 CSV 并说明缺什么。

## 质量检查

- [ ] 期间相同口径、对比天数一致性已核对并在简报注明。
- [ ] 总计与脚本汇总对账：总营业额、总订单、加权客单价、环比可复算。
- [ ] 每个数字都能追溯到输入行；无输入来源的数字一律不写。
- [ ] 推测与事实分开标注；异常给出待确认问题而非断言根因。
- [ ] 行动清单每行有门店与问题列，责任人/日期为待填而非编造。
- [ ] 已声明交付格式与脚本真实输出一致（Markdown），未假称 `.pptx/.docx`。
