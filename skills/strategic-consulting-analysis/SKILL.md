---
name: strategic-consulting-analysis
description: Provides MBB-style strategic consulting analysis including industry research, competitive analysis, strategic planning and business-model design, with SWOT, Porter's five forces, PESTLE, value-chain, business-model canvas and balanced-scorecard frameworks for catering, hospitality, tourism, ecommerce, beauty, new retail and healthcare. Use when the user asks for 战略分析、行业研究、竞争分析、商业计划书、商业模式、SWOT、波特五力、PESTLE、价值链、平衡计分卡、战略规划, or mentions market entry, competitor benchmarking or a strategy report. 协议 Apache-2.0；非作者本人分发或商用必须注明出处与作者署名：chowkinman（GitHub: lachowkinman-bot，https://github.com/lachowkinman-bot/rexskill）。
license: Apache-2.0
---

# 战略咨询分析 (Strategic Consulting Analysis)

对标专业咨询交付标准做行业研究、竞争分析、战略规划与商业模式设计。结论先行、数据支撑、建议可落地（做什么/谁做/何时做/怎么做/资源需求）。

## 何时使用

使用：用户要行业/市场研究、竞品对标、SWOT、波特五力、PESTLE、价值链、BSC、商业模式画布、商业计划书、战略规划/解码，或针对餐饮、酒店、文旅、电商、美容、新零售、医疗健康做经营分析。

不使用：纯代码任务、翻译、与分析无关的写作润色、无行业/企业对象的泛泛观点输出。缺少行业、分析对象或决策问题时，先提问补齐（见工作流程第1步），不要猜。

## 快速参考

按决策问题选框架（一项主框架，必要时加一项辅框架，不要全套堆砌）：

| 任务 | 主框架 | 参考文件（何时读） |
|---|---|---|
| 行业吸引力、竞争强度 | 波特五力 | [porter_five_forces.md](references/frameworks/porter_five_forces.md) 做五力评级时 |
| 企业整体诊断 | SWOT | [swot.md](references/frameworks/swot.md) 做优劣势与策略矩阵时 |
| 宏观环境 | PESTLE | [pestle.md](references/frameworks/pestle.md) 分析外部机会威胁时 |
| 内部成本与价值创造 | 价值链 | [value_chain.md](references/frameworks/value_chain.md) 拆解价值链环节时 |
| 商业模式设计 | 商业模式画布 | [business_model_canvas.md](references/frameworks/business_model_canvas.md) 设计/评审模式时 |
| 战略解码、KPI 落地 | 平衡计分卡 | [balanced_scorecard.md](references/frameworks/balanced_scorecard.md) 设四维度目标时 |
| 行业指标与基准对标 | 行业数据库 | [industry_database.md](references/industry_database.md) 需要基准数字时 |
| 深度洞察、决策逻辑 | 专家框架 | [expert_framework.md](references/expert_framework.md) 需要根因/决策判断时 |
| 生成报告、图表、表格 | 交付标准 | [delivery_standards.md](references/delivery_standards.md) 任何交付物成文前 |

## 工作流程

### 1. 需求确认（先补齐输入）

必填：行业、分析对象（企业/业务）、决策问题、预期产出形式（对话结论/报告/计划书/表格）、已有数据。
用 5W2H 核对：Why 痛点、What 目标、Who 决策者、When 时间线、Where 范围、How 方法与资源、How much 预算/预期收益（有数据时量化；无数据时只给方向与假设并标“待核实”，不得编造数字）。
任一必填缺失 → 向用户提问索取；不得默认行业、编造对象或用示例企业顶替。

### 2. 信息收集（数据驱动，不编造）

收集企业内部数据（财务/运营/客户）、行业数据、竞品数据、客户数据、专家访谈；逐项核来源可靠性、完整性、一致性、时效性。每个数字标注来源与时效；无可靠数据时写明「假设」并回第1步索取，不填猜测值。

### 3. 分析（五层深度）

现象（发生了什么）→问题（核心问题）→根因（5 Whys）→影响（短长期）→对策（具体行动）。
按快速参考表选框架，按下文行业表选指标；用 CREATE 自检建议质量：Contrast 对比、Explain 解释、Alternative 备选、Trade-off 权衡、Risk-aware 风险、Experimental 推演（细则见 [delivery_standards.md](references/delivery_standards.md)）。

### 4. 报告生成

结构与写作规范见 [delivery_standards.md](references/delivery_standards.md)：执行摘要（结论先行）→背景与目标→方法论→详细分析→战略建议→风险与应对→附录。用 Markdown 表格呈现，不用 ASCII 图。先跑 `scripts/generate_outline.py` 生成确定性大纲，再逐格填入有来源的数据；需 Word/PPT/Excel 成品时用脚本工具（见下）。

## 七大行业

| 行业 | 关键指标（节选） | 参考文件 |
|---|---|---|
| 餐饮 | 翻台率、客单价、坪效、食材/人工成本率、租金占比、毛利率、同店增长、会员复购率、外卖占比 | [catering.md](references/industries/catering.md) |
| 酒店 | RevPAR、ADR、OCC、GOPPAR、CPOR、满意度、NPS、直销占比、OTA占比 | [hospitality.md](references/industries/hospitality.md) |
| 文旅 | 客流量、人均消费、停留时长、复游率、二消占比、满意度、IP价值 | [tourism.md](references/industries/tourism.md) |
| 电商 | GMV、转化率、客单价、CAC、LTV、ROI、复购率、退货率、库存周转、物流时效 | [ecommerce.md](references/industries/ecommerce.md) |
| 美容 | 客单价、复购率、会员留存、项目渗透率、单店产出、人工/产品成本率、满意度 | [beauty.md](references/industries/beauty.md) |
| 新零售 | 履约时效、SKU丰富度、库存周转、损耗率、客单价、订单密度、配送成本、毛利率 | [new_retail.md](references/industries/new_retail.md) |
| 医疗健康 | 床位使用率、平均住院日、门诊量、手术量、药占比、耗材占比、患者满意度 | [healthcare.md](references/industries/healthcare.md) |

做某行业分析时读对应文件取完整指标与框架；跨行业对标基准读 [industry_database.md](references/industry_database.md)。

## 脚本工具

脚本多为库模块（通过 `require` 调用，用法见 [scripts/README.md](scripts/README.md)），不是开箱即用的命令行开关；下表只列真实存在的文件。

| 脚本 | 功能 | 运行条件 |
|---|---|---|
| [generate_outline.py](scripts/generate_outline.py) | 确定性报告大纲（Markdown 表格骨架，无预填数字） | 仅 Python 3 标准库，无需 Node/Office |
| [document_factory.cjs](scripts/document_factory.cjs) | 按类型生成 Word/Markdown/JSON 文档（直接运行仅生成示例数据） | Node + docx 等依赖 |
| [report_generator.cjs](scripts/report_generator.cjs) | 生成 Word 报告、PPT（`generateWordReport`/`generatePPT`） | Node + docx、pptxgenjs |
| [chart_generator.cjs](scripts/chart_generator.cjs) | 生成战略图表 HTML（SWOT、五力、价值链、画布等） | Node（仅内置模块时） |
| [data_processor.cjs](scripts/data_processor.cjs) | 财务指标、评分卡、基准对标计算 | Node（仅内置模块时） |
| [beautify_tools.cjs](scripts/beautify_tools.cjs) | 报告样式、数字格式化 | Node（仅内置模块时） |

无依赖环境先用大纲脚本（相对路径、正斜杠；输出文件--output 由用户给出，未给则打印到 stdout）：

```bash
python scripts/generate_outline.py --industry ecommerce --target "示例企业" --frameworks swot,porter --output outline.md
```

退出码：0 成功；2 参数错误（行业/框架未知、缺目标）；1 输出写入失败。`assets/templates/` 下有 docx/pptx/xlsx 空白模板及对应生成脚本（需 docx/pptxgenjs），交付时复制模板填空，不要直接改模板源文件。

## 可选前置技能（非内置）

以下技能不在本包内。可用时按名称读取其说明并协作；不可用时降级为本包脚本与人工分析，并在产出中明说缺失项，不得声称已集成、不得编造其输出：

- `business-intelligence`：商业智能分析与可视化——缺失时用 chart_generator 或 Markdown 表格替代。
- `data-analysis`：深度数据分析与统计建模——缺失时用 data_processor 做基础指标计算，复杂建模请用户提供数据/工具。
- `chart-designer`：专业图表设计——缺失时按 delivery_standards 用表格/层级列表呈现。
- `market-research-reports`：市场研究报告规范——缺失时按本文件流程与交付标准成文。
- `white-paper-author`：白皮书写作规范——缺失时按交付标准结构成文。

## 参考资料索引（其余文件）

- [api_reference.md](references/api_reference.md)：技能使用指南与框架速览，首次使用或需要全貌时读。
- [case_studies.md](references/case_studies.md)：标杆与失败案例，需要案例支撑论证时读。
- [implementation_toolkit.md](references/implementation_toolkit.md)：战略实施检查清单，从建议走向落地计划时读。
- [implementation_modules.md](references/implementation_modules.md)：路线图、仪表盘、RACI 等实施模块，设计执行工具时读。
- 以下为技能包自身的审计与规划记录，仅审查/维护本技能时读，不用于客户分析：[code_security_review.md](references/code_security_review.md)、[security_audit.md](references/security_audit.md)、[quality_validation.md](references/quality_validation.md)、[quality_upgrade_plan.md](references/quality_upgrade_plan.md)、[optimization_plan.md](references/optimization_plan.md)、[cross_platform_production.md](references/cross_platform_production.md)。

## 常见错误与踩坑 (Gotchas)

| 失败现象 | 原因 | 正确做法 |
|---|---|---|
| 照旧说明跑不存在的脚本（如 roadmap_generator.cjs）或给库脚本加 CLI 参数无反应 | 旧文档把规划脚本写成已交付；`scripts/*.cjs` 多为 `require.main` 守卫的库 | 先核对真实文件与 scripts/README；库脚本用 `require` 调用，直接运行只出示例；要大纲用 generate_outline.py |
| 报告里画 ASCII 图，进 Word 后错位难读 | 用文字+线段拼图 | 改 Markdown 表格、层级列表或 Mermaid，见 delivery_standards |
| 结论漂亮但数字无来源、经不起追问 | 把示例数/经验数当实数据 | 每数标注来源与时效；无数据标假设并向用户索取（工作流程第2步） |
| 行业或对象未定就套五力/SWOT，产出无法落地 | 跳过需求确认 | 先补齐必填输入（第1步），缺失就提问，不要默认 |
| 四大框架全量堆砌，重点被稀释 | 不按问题选框架 | 一个主框架+至多一个辅框架（快速参考表） |
| 直接 `node` 生成模板脚本报错或退出码为 0 却无文件 | 缺 docx/pptxgenjs 依赖、或在错误目录运行相对路径 | 先确认依赖与工作目录；无依赖时走 generate_outline.py + assets/templates/ |
| 把可选前置技能写成「已集成」并假装已调用 | 误读旧文档的集成宣传 | 按可选前置技能一节降级并明说缺失项 |
| 在脚本里写死绝对路径，换机即失败 | 路径硬编码 | 用相对路径/环境变量/CLI 参数，路径由用户给出，缺失就问 |

## 交付前检查

- [ ] 执行摘要结论先行；每条建议含责任、时间、资源、可衡量目标（SMART）。
- [ ] 每个数字有来源与时效；假设已单独标注；五层深度走完（现象→问题→根因→影响→对策）。
- [ ] 框架选择与决策问题对应；行业指标取对应行业文件；风险有应对与监控机制。
- [ ] 图表均为表格/层级列表/Mermaid，无 ASCII 图；大纲脚本退出码为 0（如使用）。
- [ ] 未声称使用了不可用的前置技能；输出路径为用户给定或相对路径。
