---
name: review-detective
description: 当用户需要分析餐厅差评、昨日差评或近期负面评价时使用：运行 review-detective、自动分析昨日差评关键词、评价分析、评论侦探、评价挖掘，或要求基于服务补救体系做差评关键词与主题归因并输出 .docx/.xlsx。不用于差评概念问答、好评营销文案、订位订餐或人效/库存等其他运营报表。 协议 Apache-2.0；非作者本人分发或商用必须注明出处与作者署名：chowkinman（GitHub: lachowkinman-bot，https://github.com/lachowkinman-bot/rexskill）。
license: Apache-2.0
---

# Review Detective — 差评关键词分析

## 概述

把一批负面评论洗成可行动的结论：先验数据，再按主题（等待/服务/口味/卫生等）计数并附脱敏证据，最后用 5Why 找根因、给改进清单。关键词高频只是线索，不是根因结论。

黄金模式（有效做法）：`主题计数 + 占比 + 脱敏原文证据 + 5Why + 责任人/验收标准`，五样齐全才算完成。
失败模式（无效做法）：只看星级均值、只报词频不给证据、样本只有几条就报占比、小样本叠加重复导出。

## 输入（缺一不可先问清）

必需：评价文本（.csv/.json/.txt 文件或粘贴文本），列名见 `scripts/config.py` 的 `FIELD_ALIASES`（如 `review_text`/评价内容、`rating`/评分、`date`/日期、`platform`/平台）。

开始前确认四件事，缺失则先问、不要编造：

1. 时间范围：昨日、近 7 天还是自定义区间？
2. 负面口径：有评分时默认 `rating <= 2`（可被用户改）；无评分列时只能把输入整体当候选差评，并在报告中声明口径未验证。
3. 平台范围：单平台还是多平台合并？多平台合并必须分列占比。
4. 样本量：N<30 时只能报“线索与原话”，不得报确定性占比结论（见 Gotchas）。

无样例格式时指向 [examples/sample_bad_reviews.csv](examples/sample_bad_reviews.csv)（合成数据，仅演示格式）。

## 工作流

### 1. 验证数据

```bash
python scripts/validator.py --input examples/sample_bad_reviews.csv --min-rows 5
```

期望退出码 0（允许警告，如疑似个人信息、重复文本）。退出码 1 = 必需字段缺失/完整性 <95%，停下让用户补数，不要硬跑分析。退出码 2 = 文件不存在/格式不支持，先改存为 .csv/.json。

### 2. 跑主题分析

```bash
python scripts/executor.py --input examples/sample_bad_reviews.csv --output-dir out --formats json,xlsx,docx
```

脚本逻辑（`scripts/executor.py` + `scripts/config.py`，仅用标准库计数，.xlsx/.docx 用可选库）：

- 负面过滤：有评分取 `rating <= 2`；无评分行保留并在元数据单列计数。
- 去重：完全相同的评价文本只计一次（防重复导出刷量）。
- 主题计数：一条差评在同一主题内只计一次；不同主题可重叠，所以主题占比之和可以超过 100%，必须在报告中注明。
- 关键词计数：同一评论同一关键词只计一次（`scripts/config.py` 的 `THEMES`）。
- 脱敏：手机号、邮箱、长编号在计数后于所有证据输出中替换，原始文件不要外传。
- 未命中：`unmatched_count` 单独报告，未命中现有词库的差评要人工通读后归类，不要默认归入最大主题。

### 3. 根因分析（每个头部主题做一次 5Why）

对占比最高的 1–3 个主题逐个 5Why：表面原话 → 直接原因（如高峰期排班缺位）→ 系统原因（流程/培训/动线）→ 可验证证据（排班表、出餐记录、留样、卫生检查表）。没有门店内部证据时，只能写“待核实假设”，不能写成已确认根因。

改进建议分三档，每档写清责任人、时限、验收标准：

- 短期（本周可做）：如高峰时段加一名传菜/迎宾、先修异味/座位等可逆项。
- 中期（1–4 周）：排班与动线改造、服务响应时限与抽查机制。
- 长期（系统性）：培训体系、出品标准与留样复盘、差评周报闭环（PDCA）。

### 4. 输出交付物

报告结构（.docx）：执行摘要（N、口径、头部主题）→ 主题证据（每主题计数/占比/关键词/脱敏原话）→ 5Why 与改进方案 → 跟踪清单（责任人/截止日/验收标准）→ 局限（小样本、未命中条数、口径缺口）。

数据表（.xlsx）：`概览`（口径与 N）/ `主题统计`（计数、占比、关键词、首要行动、证据）/ `关键词`（命中评论数）/ `证据摘录`（脱敏原文）/ `改进清单`。

模板与结构说明见 [templates/data_template.md](templates/data_template.md)、[templates/report_template.md](templates/report_template.md) 和 [templates/template_config.json](templates/template_config.json)。输出前对照自检：口径已声明、证据已脱敏、主题占比注明可重叠、小样本已标注、每条建议可验收。

## Gotchas / 常见错误（差评分析特有）

1. **只数星级，不读文本**。1 星均值下降可能是同一类问题（如出餐慢）集中爆发；星级只做过滤口径，归因必须落到主题+原话。
2. **有情感判断，无证据引用**。写“服务态度差”却不引原文、不给计数，门店无法整改。每个主题至少给脱敏原话与命中条数。
3. **小样本硬报占比**。N=8 时“占 37.5%”是假精确。N<30 只报条数与原话，并写明“小样本，仅作线索”；要占比结论先补数据。
4. **个人信息原样外传**。差评里常带手机号、姓名、订单号、过敏/疾病细节。输出前统一脱敏（脚本已处理手机号/邮箱/长编号，自由文本仍需人工扫一遍）。
5. **重复导出/刷评当真实声音**。同文本多条、跨平台重复搬运会把某个主题刷成“第一问题”。先去重，疑似刷评单独标注。
6. **否定与反讽误判**。“不难吃”“慢得要命”等按子串命中会误判主题；词库计数后必须人工抽读证据，必要时在报告中标注“疑似反讽/否定，需复核”。
7. **把“昨日”算错**。跨平台导出日期口径不一（发表日 vs 抓取日、时区临界）。先确认日期字段含义，再按日切分，不要默默合并。
8. **词频高就等于根因**。“等了很久”多只说明等待感受多；根因可能是排班、动线或爆单接单策略，必须用门店记录做 5Why 验证。
9. **多平台混算不分列**。不同平台人群与评分尺度不同，合并占比会掩盖渠道问题；平台间至少分列计数。
10. **引用真实顾客原话不脱敏再归档**。报告与表格只留脱敏文本；需要回访的联系方式走门店原有客服渠道，不写进交付物。

更多反模式见 [references/anti-patterns.md](references/anti-patterns.md)。

## 参考资料（读法）

- 方法论与指标口径：[references/methodology.md](references/methodology.md) — 何时读：确定分析维度与差评率等指标口径时。
- 黄金案例模式：[references/golden-examples.md](references/golden-examples.md) — 何时读：想要“好输出长什么样”的参照时；其中品牌案例为模式示意，不引用其数字作本店结论。
- 标杆案例拆解：[references/case_studies.md](references/case_studies.md) — 何时读：需要对照主题归因与服务补救写法的案例时。
- 反模式清单：[references/anti-patterns.md](references/anti-patterns.md) — 何时读：输出前自检、或不确定结论是否踩坑时。
- 公式：[references/formulas.md](references/formulas.md) — 何时读：核对差评率、主题占比、环比等计算口径时。

## 脚本

- `scripts/config.py`：字段别名、负面口径（`NEGATIVE_MAX_RATING=2`）、主题词库、每主题首要行动模板。运行 `python scripts/config.py` 可打印当前配置 JSON。
- `scripts/validator.py`：标准库实现的 CSV/JSON 数据校验（必需字段、完整性、评分范围、重复、疑似个人信息）。退出码 0 通过 / 1 数据不达标 / 2 输入不可用。
- `scripts/executor.py`：标准库实现主题与关键词计数、脱敏证据、未命中统计；`.xlsx` 需 openpyxl、`.docx` 需 python-docx，缺库时以退出码 2 明确报错不写假文件。退出码 0 完成 / 1 无可用负面评论 / 2 输入或依赖问题。

路径一律用相对路径与正斜杠（示例：`scripts/executor.py --input examples/sample_bad_reviews.csv`）。大文件（.xlsx 输入）请先在 Excel 另存为 .csv 再跑；粘贴文本可先存为 .txt（一行一条）输入。

## 质量检查

- [ ] 口径已声明（评分阈值、无评分处理、日期范围、平台范围）
- [ ] N、去重数、未命中数已报告；小样本已标注局限
- [ ] 每个头部主题有计数、占比、关键词与脱敏证据；重叠计数已注明
- [ ] 头部主题已做 5Why，区分“已证实根因”与“待核实假设”
- [ ] 改进清单有责任人、时限与验收标准；.xlsx/.docx 均可正常打开
- [ ] 无个人信息原文、无编造的平台/日期/评分字段

## 文件结构

```
review-detective/
├── SKILL.md
├── scripts/        # config.py / validator.py / executor.py
├── references/     # methodology / golden-examples / case_studies / anti-patterns / formulas
├── templates/      # report/data 模板说明与模板文件
├── examples/       # example1.md 与 sample_bad_reviews.csv 合成样例
└── evals/          # evals.json + fixtures/（原 tests 迁入，含 assertions.json）
```
