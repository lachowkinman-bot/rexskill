---
name: cross-store-transfer-optimizer
description: 跨店调拨与门店间原料余缺调剂的确定性测算：按批次有效期、已预留量、到货提前期和转移经济性生成调拨建议（来源店、目标店、SKU、数量、到货日）及未满足缺口清单。当用户提出跨店调拨、库存调拨、门店调拨、A店富余B店缺货、临期原料转店或要求输出调拨清单时使用。不用于向供应商采购下单、单店安全库存预警或成本核算。 协议 Apache-2.0；非作者本人分发或商用必须注明出处与作者署名：chowkinman（GitHub: lachowkinman-bot，https://github.com/lachowkinman-bot/rexskill）。
license: Apache-2.0
---

# 跨店调拨原料优化

## 概述

把各门店的分批次库存换算成可调拨富余与窗口缺口，生成带批次有效期和到货日的调拨建议。脚本只做确定性测算（贪心 FEFO 匹配），不做冷链、车辆和收货班次的现场承诺——这些必须人工确认后才发运。

不适用：向供应商下单补货、单店安全库存预警、食材成本核算、跨公司结算。只有一个门店的数据时不要输出调拨建议。

## 输入要求

向用户索取缺失项，不要猜测门店、日期或用量：

| 字段 | 必需 | 说明 |
|---|---|---|
| `store_id`,`sku`,`on_hand_qty`,`daily_usage`,`expiry_date` | 是 | 每个门店-SKU-批次一行；`expiry_date` 为 YYYY-MM-DD |
| `reserved_qty` | 否（默认 0） | 已承诺/已下单需求，按门店-SKU 计，填在该组合任一行，不要逐批次重复（脚本取最大值防重复计） |
| `unit_cost` | 否 | 每单位货值；缺失时跳过经济性门槛，净节省留空 |
| `--as-of` | 是 | 测算基准日 |
| `--lead-days` | 是 | 调拨在途天数（到货日 = as-of + lead-days） |
| `--cover-days` | 是 | 到货后目标覆盖天数；缺口窗口 = lead-days + cover-days |
| `--transfer-cost-per-unit` | 否 | 每单位转移成本；缺失时不做经济性过滤，须在交付中注明 |

可选参数：`--min-transfer-qty`（默认 5）、`--min-days-after-arrival`（默认 2）。

## 核心流程

1. **校验输入**：必需列齐全、数量非负、日期合法、同店同 SKU 各批次 `daily_usage` 一致。缺列或缺参数时停下向用户索取，不生成建议。
2. **算富余与缺口**（公式见 `references/formulas.md`）：先按 FEFO 分配 `reserved_qty`，再扣有效期内预期消耗，剩余才是批次富余；缺口 = 窗口需求 − 窗口内可用库存。
3. **过门槛**：有效期当日及已过期的批次不可用；到货后剩余有效期低于门槛的批次不调；货值不高于单位转移成本的批次不调；单次数量低于最小调拨量的不调。
4. **匹配**：运行 `scripts/optimize_transfers.py`（见下）。同一门店-SKU 可以同时有富余批次和窗口后段缺口，禁止自调。
5. **人工门检**：冷链条件、车辆容量、接收店收货班次、批号/温控记录由当班人员确认；任一不通过就删行并注明原因，不要改数量绕过门槛。
6. **输出与跟踪**：交付调拨建议表 + 汇总（已调、被门槛拦下、未满足缺口、到货前缺口提示）；无接收方的富余、被拦批次、过期批次分别列明，不得混入建议数量。发运后按执行状态回写（已发起/在途/已收货/差异）。

## 运行脚本

```bash
python scripts/optimize_transfers.py \
  --inventory <inventory.csv> --output <proposals.csv> \
  --as-of 2026-06-01 --lead-days 1 --cover-days 3 \
  --min-transfer-qty 5 --min-days-after-arrival 2 \
  --transfer-cost-per-unit 0.5
```

- 路径用用户提供的相对/绝对路径均可，但不要把本机绝对路径写进交付物。
- 退出码：`0` 成功（stdout 输出汇总 JSON，文件已回读校验行数与总量）；`2` 输入校验失败（stderr 指明行/列，修正后重跑）；`1` 输出写入或校验失败。
- 无合格调拨时仍 exit 0 且只写表头，汇总中的未满足缺口照常输出——不要据此编造建议。
- 脚本输出 CSV 是数字口径的唯一来源；生成 xlsx/docx 报告时（结构见 `templates/report_template.md`、`templates/data_template.md`）引用其数值，不要手改。

## 判断规则速览

- 富余只认"扣预留、扣有效期内消耗后"的剩余；库存总量高不等于富余。
- 接收缺口按窗口（lead + cover）计算；到货前的缺口（`pre_arrival_gaps`）调拨救不了，须单独提示采购/紧急补货。
- 批次按 FEFO（先到期先调）匹配，接收方按缺口从大到小；这是贪心近似，不宣称为全局最优。
- `daily_usage` 按恒定均值处理；周末高峰等日内差异无法表达时，在交付中注明该假设，不要把均值当预测。

## Gotchas（常见错误：失败 → 原因 → 修复）

1. **库存总量高就当富余整批调走** → 未扣已预留量，出方随即缺货。例：A 店鸡蛋总量 30 但预留 20，真正富余为 0。修复：先 FEFO 分配预留，再算有效期内消耗，剩余才是富余。
2. **把临期批调到缺货店"抢救"** → 到货后剩余天数不够接收店用完，浪费只是换了地点。修复：`min-days-after-arrival` 门槛拦下单独列示（走促销、加工或报损审批），不进建议表。
3. **把过期批也算进可用库存** → 账面缺口被低估，同时有误发风险。修复：有效期当日及之前视为不可用，单独计入 `expired_qty`。
4. **低值货也调** → 单位货值低于转移成本，调得越多亏得越多。修复：经济性门槛（unit_cost ≤ transfer cost 时整批不调）；未提供转移成本时必须注明未过滤。
5. **小量多次调拨** → 单次低于最小批量，每趟固定成本吃掉节省。修复：`min-transfer-qty`，凑不齐的富余留作未分配并列明，不硬凑。
6. **用恒定均值冒充预测** → 周末用量远高于均值，接收店到货后仍断货或出方周末被掏空。修复：输入端按时段拆 `daily_usage` 或缩短窗口，并在交付中写明恒定用量假设。
7. **建议发出就当完成** → 无在途/收货确认，账实不符、温控无记录。修复：每行带到货日与执行状态跟踪，收货差异回写后再结案；冷链与容量未人工确认不得发运（脚本不覆盖此项）。

## 参考资料

- [references/methodology.md](references/methodology.md)：解释富余/缺口判定、FEFO、有效期与经济性门槛、人工门检边界时读。
- [references/formulas.md](references/formulas.md)：需要复算富余、缺口、净节省或核对脚本输出时读。
- [references/golden-examples.md](references/golden-examples.md)：需要用具体数字示例讲清或校对一次调拨时读（合成示例，非真实经营数据）。
- [references/anti-patterns.md](references/anti-patterns.md)：生成建议前自检、或向用户解释为何某批次不调时读。
- [examples/example1.md](examples/example1.md)：需要一次完整调用的输入/输出样例时读。
