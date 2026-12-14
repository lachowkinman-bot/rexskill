# 公式：富余、缺口与净节省

## 目录

- 符号
- 批次富余
- 接收缺口与到货前缺口
- 门槛与净节省
- 汇总对账

## 符号

- `D`：该门店-SKU 的 `daily_usage`（恒定均值）
- `R`：`reserved_qty`（门店-SKU 级，FEFO 先行分配）
- `L`：lead-days；`C`：cover-days；窗口 `H = L + C`
- 批次剩余天数 `d_i = expiry_date − as-of`（天）；`d_i ≤ 0` 的批次不可用
- 到货日 `A = as-of + L`

## 批次富余

1. 预留按 FEFO 分配后，批次 `i` 剩余 `q_i' = q_i − 预留分摊_i`。
2. 有效期内可消耗量按 FEFO 滚动：`consumable_i = min(q_i', max(0, D × d_i − Σ_{j<i} consumable_j))`。
   即较早批次先占用自身到期前的消耗能力，较晚批次只能用剩余能力。
3. **批次富余** `surplus_i = q_i' − consumable_i`。它同时满足：本店在该批到期前吃不完，且不是预留量。

例（`evals/fixtures/sample_inventory.csv`，as-of 2026-06-01）：Store-A YOGURT 两批，
`D=6`、`R=0`；06-05 批 `d=4`，可消耗 `min(40, 6×4)=24`，富余 `16`；
06-20 批可消耗 `min(30, 6×19−24)=30`，富余 `0`。富余只来自临期批，符合 FEFO。

## 接收缺口与到货前缺口

- 窗口内可用量：同样将各批次封顶天数改为 `min(d_i, H)` 复算可消耗量，
  再加上已由可用库存覆盖的预留量。
- **缺口** `need = max(0, R + D × H − 窗口内可用量)`。
- **到货前缺口**：将封顶改为 `min(d_i, L)` 复算，`gap = max(0, R + D × L − 在途期内可用量)`。
  gap > 0 表示货到之前就会断供，调拨建议不能消除它。

注意：出方门店自身也可能有缺口（如其批次在窗口后段到期）。富余与缺口按批次/窗口分别计算，
禁止同门店自调；自身缺口计入未满足清单。

## 门槛与净节省

批次富余依次通过：

1. 有效期：`(expiry_date − A) ≥ min-days-after-arrival`，否则计入被拦量。
2. 经济性（参数齐全时）：`unit_cost − transfer-cost-per-unit > 0`，否则计入不经济量。
3. 批量：每行分配量 ≥ `min-transfer-qty`；不足部分按情形计入低于最小批量量或未分配量。

- 单行净节省 `= 数量 × (unit_cost − transfer-cost-per-unit)`；缺任一参数时留空，不估算。
- 匹配顺序：出方批次按有效期升序；接收方按缺口降序；同 SKU、非本店。

## 汇总对账

每次输出应满足：

`富余总量 = 已建议量 + 有效期拦下量 + 不经济量 + 低于最小批量量 + 未分配量`

且 `过期量` 不在富余总量内（已在第一步剔除）。脚本回读输出 CSV 按行数与总量校验，
对账不平视为失败，不得交付。

字段口径以 `scripts/optimize_transfers.py` 的汇总 JSON 为准：
`donor_surplus_total`、`expired_qty`、`shelf_life_blocked_qty`、`uneconomic_qty`、
`below_min_qty`、`surplus_unallocated_qty`、`unmet_needs`、`pre_arrival_gaps`。
