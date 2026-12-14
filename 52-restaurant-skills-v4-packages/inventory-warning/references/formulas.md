# 每周库存周转异常预警 - 计算公式

## 目录

- 必填字段与账实平衡
- 核心指标
- 预警分级规则
- 消耗环比异常
- worked example（合成示意）
- Excel 对照公式

## 必填字段与账实平衡

逐 SKU 一周一行，数量单位须全表统一：

| 字段 | 必填 | 含义 |
|------|------|------|
| sku / item_name | sku 必填 | 物料编码 / 名称 |
| opening_qty | 是 | 期初库存量 |
| inbound_qty | 是 | 本周入库量 |
| consumed_qty | 是 | 本周消耗（出库到厨房/售出）量 |
| closing_qty | 是 | 期末库存量 |
| prev_consumed_qty | 否 | 上周（同类周）消耗量，算环比骤变用 |
| lead_time_days | 否 | 订货提前期天数，缺货判定用 |
| safety_stock_qty | 否 | 安全库存量，低库存判定用 |

账实平衡（每行先算）：

```text
应有期末 = opening_qty + inbound_qty - consumed_qty
imbalance_qty = closing_qty - 应有期末
```

`imbalance_qty != 0` 记 `inventory-imbalance`：可能为漏记出入库、未记损耗、盘点误差或单位混写，先核查再分析。

## 核心指标

```text
平均库存 avg_qty = (opening_qty + closing_qty) / 2
周转率 turnover_rate = consumed_qty / avg_qty          （avg_qty = 0 时无意义，记 null）
日均消耗 = consumed_qty / 7
可用天数 available_days = closing_qty / 日均消耗 = closing_qty * 7 / consumed_qty
                                                     （consumed_qty = 0 时记 null，另按呆滞判读）
```

说明：

- 周转率高通常伴随可用天数低。缺货判断看可用天数，不看周转率单个指标。
- 鲜品与干货的合理可用天数不同，超储阈值也应分品类设定；脚本默认 30 天只是一个可覆盖的起点。
- 若有多个同类周数据，可用周均消耗代替单周消耗算可用天数，并在报告注明口径；脚本按单周口径计算。

## 预警分级规则

脚本 `scripts/inventory_warning.py` 的实现（优先级：严重 > 预警 > 提示 > 正常）：

| 等级 | 标志 flag | 规则 |
|------|-----------|------|
| 严重 | stockout-risk | `available_days < lead_time_days`（行内提前期优先，其次 CLI `--lead-time-days`） |
| 预警 | critical-days | 无可用提前期且 `available_days < --critical-days`（默认 3） |
| 预警 | low-stock | `safety_stock_qty` 已提供且 `closing_qty <= safety_stock_qty` |
| 预警 | stagnant | `consumed_qty = 0` 且 `closing_qty > 0`（呆滞风险） |
| 预警 | inventory-imbalance | `imbalance_qty != 0` |
| 提示 | overstock | `available_days > --overstock-days`（默认 30） |
| 提示 | consumption-surge / consumption-drop | `consumed_qty > 2 * prev_consumed_qty` / `< 0.5 * prev_consumed_qty` |
| 提示 | empty-stock | `consumed_qty = 0` 且 `closing_qty = 0`（多为停用 SKU，需确认而非自动预警） |

同一 SKU 可命中多条标志，等级取最高，报告中逐条列出标志与数值。

## 消耗环比异常

```text
消耗变化率 = (consumed_qty - prev_consumed_qty) / prev_consumed_qty
```

骤增先核对：客流、活动、菜单变更、漏记上周消耗。骤降先核对：停售、漏记本周出库、盘点把消耗算少。同类周定义（普通周/活动周/节假日周）须在报告注明，不可跨类直接比。

## worked example（合成示意）

以下为虚构示例行，仅演示算法，非真实门店数据：

| sku | 期初 | 入库 | 消耗 | 期末 | 上周消耗 | 提前期 | 安全库存 |
|-----|------|------|------|------|----------|--------|----------|
| SKU-004 青菜（示例） | 80 | 70 | 140 | 10 | 135 | 1 | 15 |

- 账实：应有期末 = 80+70−140 = 10，与期末一致，`imbalance_qty = 0`。
- 平均库存 = (80+10)/2 = 45；周转率 = 140/45 = 3.1111。
- 可用天数 = 10*7/140 = 0.5 天 < 提前期 1 天 → `stockout-risk` 严重。
- 同时期末 10 ≤ 安全库存 15 → `low-stock` 预警。结论：到货前缺货，建议动作须写清补货到货日是否赶得上 0.5 天耗尽点。

## Excel 对照公式

假设列位：A=sku，B=期初，C=入库，D=消耗，E=期末，F=上周消耗，G=提前期，H=安全库存。

```excel
应有期末 =B2+C2-D2
imbalance =E2-(B2+C2-D2)
平均库存 =(B2+E2)/2
周转率 =IF((B2+E2)/2=0,"",D2/((B2+E2)/2))
可用天数 =IF(D2=0,"",E2*7/D2)
可用天数<提前期 =IF(AND(D2>0,G2<>""),E2*7/D2<G2,"")
期末≤安全库存 =IF(H2<>"",E2<=H2,"")
```
