# 调拨工作簿结构（xlsx 四表）

脚本输出 CSV 为数值来源；拼成工作簿时逐表引用，不另行计算。

## 表 1：调拨建议

| from_store | to_store | sku | expiry_date | arrival_date | transfer_qty | unit_cost | transfer_cost_per_unit | net_saving_total |
|---|---|---|---|---|---|---|---|---|

## 表 2：供需汇总

每门店-SKU 一行：库存总量、窗口内可用、缺口、批次富余、归类
（已建议/有效期拦下/不经济/低于最小批量/未分配/过期）。

## 表 3：未满足与风险

- 未满足缺口清单（unmet_needs）
- 到货前缺口（pre_arrival_gaps）：调拨不能消除，须提示采购
- 过期量（expired_qty）与有效期拦下量单独成行，不与建议混排

## 表 4：执行跟踪

| from_store | to_store | sku | expiry_date | qty | 发起日 | 在途/到货日 | 收货数量 | 差异 | 状态 |
|---|---|---|---|---|---|---|---|---|---|

状态取值：待确认 / 已发起 / 在途 / 已收货 / 有差异 / 已取消（含原因）。
