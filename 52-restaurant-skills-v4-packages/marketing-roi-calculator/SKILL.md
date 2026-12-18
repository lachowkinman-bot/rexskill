---
name: marketing-roi-calculator
description: 面向餐饮门店的营销投入产出测算技能，计算活动增量收入、增量毛利、ROI 与盈亏平衡点，并按渠道给出扩量、优化复测或暂停建议。当用户询问营销ROI、营销费用投入产出比、营销回报、ROI计算，或问某次促销、团购、短视频投放是否划算、要求做活动复盘或比较渠道效果时使用。不用于食材成本、人效排班、库存预警等非营销支出分析。 协议 Apache-2.0；非作者本人分发或商用必须注明出处与作者署名：chowkinman（GitHub: lachowkinman-bot，https://github.com/lachowkinman-bot/rexskill）。
license: Apache-2.0
---

# 营销费用投入产出比

## 概述

为餐饮门店测算一次营销活动到底赚没赚：把活动期收入与可比基线相减得到增量收入，乘毛利率得到增量毛利，再与门店承担的全部营销投入比较。结论落到每个活动/渠道一行，不用归因收入冒充增量。

不触发的情形：食材成本、人效排班、库存预警等非营销问题；仅问概念定义时可简答但不运行计算。

## 输入要求

一行 CSV 为一个“活动 × 渠道”组合，列定义见 `templates/data_template.md`。必填：`campaign`、`channel`、`days`、`spend`、`revenue`、`orders`、`gross_margin_rate`；增量口径二选一：

- `baseline_daily_revenue`（优先，与 `revenue` 同口径、同星期结构；可选 `baseline_daily_orders`）
- `incremental_rate`（归因增量法，[0, 1]，须注明对照估计来源）

缺字段时向用户索取，不要猜基线、毛利率或增量比例。用户只给总数时同样处理：缺基线或毛利率就说明缺什么、为什么算不了。

口径约束（开算前确认并写进报告）：

- `spend` 必须含门店承担的全部营销投入（投放费 + 门店承担的折扣/补贴，含活动期额外用工如有）。
- `gross_margin_rate` ∈ (0, 1]，不得再含已进 `spend` 的项目；每笔成本只计一次。
- 资金单位由用户按自有财务口径填写纯数字，不在本技能中设定任何金额标准。

## 核心流程

1. 确认范围：活动、渠道、周期，以及 `revenue` 与基线是否同口径（都为全店收入，或都为同一渠道收入），基线星期构成是否可比。不可比时先换基线或改归因增量法并标注。
2. 选增量方法：有可比基线用基线法；只有归因数据且增量比例有来源才用归因增量法。选定后全程统一，混用时分行标注 `method` 并分开比较。
3. 运行计算脚本（路径用正斜杠，先把用户数据导出为 CSV）：

   ```bash
   python scripts/calc_marketing_roi.py --input evals/fixtures/marketing_campaigns.csv
   python scripts/calc_marketing_roi.py --input <用户CSV路径> --output <输出JSON路径>
   ```

4. 解读输出：逐行看增量毛利、净收益、ROI、盈亏平衡增量收入与建议代码，再看合计；合计为正也要点名亏损行。临界行做增量腰斩敏感性，翻负则标注结论脆弱。
5. 按 `templates/report_template.md` 组织报告：结论摘要（注明增量口径）、口径与假设、按渠道结果表、盈亏平衡与敏感性、建议与下一步、数据来源。数字以脚本输出为准，不手改关键结果。

脚本说明：`scripts/calc_marketing_roi.py` 为纯标准库实现，argparse 参数为 `--input`（必填）与 `--output`（可选，写入后自动重读校验）；退出码 0 成功、2 输入缺失或不合法、1 输出/IO 失败。先算盈亏平衡（`spend / gross_margin_rate`）再与实际增量比较。公式与阈值见 [references/formulas.md](references/formulas.md)，需按渠道拆解和选基线细节时读 [references/methodology.md](references/methodology.md)。

## 判断规则

| ROI | 建议代码 | 动作 |
|-----|----------|------|
| ≥ 0.50 且增量收入 > 0 | scale-and-retest | 谨慎扩量并以新数据复测，不直接放大预算 |
| [0, 0.50) | optimize-and-retest | 优化定向或权益后小额复测；做腰斩敏感性 |
| < 0 或增量收入 ≤ 0 | pause-and-revise | 暂停并复盘假设（口径、定向、权益） |
| spend = 0，ROI 为 null | no-spend-no-roi | 先核对投入是否漏记，不下扩量结论 |

ROAS（归因收入/spend）只作对照展示，永远不当中 ROI 结论。

## Gotchas 常见错误

1. **把归因收入当增量。** 失败现象：团购归因收入 30000、ROAS=6.0 就报成功，实际基线期望 26600、增量仅 3400、ROI=−0.626。原因：归因含自然客流。修复：基线法扣基线期望，或用有来源的 incremental_rate 折算。
2. **用收入代替毛利。** 失败现象：增量收入大于 spend 就判赚钱。原因：收入要乘毛利率，如增量 8000、毛利率 0.5、spend 5000 时增量毛利仅 4000。修复：看增量毛利与盈亏平衡增量收入。
3. **基线星期不可比。** 失败现象：活动跑周末却拿周中低基线日均，ROI 虚高。原因：星期客流结构不同。修复：基线覆盖相同星期构成并写明理由，收入统计覆盖券核销窗口。
4. **spend 漏记或重复计。** 失败现象：只计投放费漏掉门店补贴，ROI 虚高；或佣金进 spend 又进毛利率，虚低。原因：成本归属不清。修复：逐项列 spend 构成，毛利率排除已计入项。
5. **多渠道重复归因同一订单。** 失败现象：各渠道收入都好看、合计大于全店实际。原因：未按订单去重。修复：一单只归一渠道，基线法用全店口径核对总量。
6. **只看合计。** 失败现象：合计 ROI 为正就全量续投。原因：赚钱渠道掩盖亏损渠道。修复：逐行给建议，混方法行分开比较。更多对照见 [references/anti-patterns.md](references/anti-patterns.md) 与真实算例 [references/golden-examples.md](references/golden-examples.md)：需要验算或向用户解释“为什么不用收入直接判”时读这两份。

## 输出前自检

- [ ] 每行 method 已标注，基线或增量比例来源写明。
- [ ] spend 构成完整，且与毛利率无重复计。
- [ ] 已看逐行 ROI 与盈亏平衡，不只看合计与 ROAS。
- [ ] 临界行已做腰斩敏感性，结论脆弱的行已标注。
- [ ] 脚本退出码为 0；退出码 2 时只报告缺失字段，不编造结果。
- [ ] 报告数字与脚本输出一致，合成算例未冒充真实业绩。

## 参考文件

- [references/formulas.md](references/formulas.md)：公式、阈值、合计与敏感性——算之前读。
- [references/methodology.md](references/methodology.md)：选基线、定 spend 口径、归因去重——口径存疑时读。
- [references/golden-examples.md](references/golden-examples.md)：合成算例验算——需要对照或解释结论时读。
- [references/anti-patterns.md](references/anti-patterns.md)：失败对照——自检或复盘踩坑时读。
- `templates/template.xlsx`、`templates/template.docx`：空白交付模板（无真实数据），写报告时套用。

模糊或缺数据请求的处理见 `evals/evals.json` 中 ambiguous 与 missing-input 用例：先澄清或索取字段，不要猜。
