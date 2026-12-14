# 数据表模板（template.xlsx）

工作簿含三张表。数字来源为 scripts/predict_purchase.py 输出，不要手改公式外数字。

## 表1：明日采购预测

| 列 | 含义 |
|---|---|
| ingredient/食材 | 食材名称 |
| unit/单位 | 单位（如 kg），同食材内必须一致 |
| forecast_quantity/预测需求 | 基线 x 客流调整系数 |
| safety_quantity/安全库存量 | 预测 x 安全比例（保质期<=1天为0） |
| loss_quantity/预期损耗量 | 预测 x 损耗比例 |
| current_stock/当前库存 | 库存快照数量（注明快照日期） |
| on_order/在途数量 | 已订未到数量 |
| net_requirement_before_pack/整包前净需求 | 总需求减库存与在途，最低0 |
| pack_size/包装规格 | 整包数量，缺省不取整 |
| purchase_quantity/建议采购量 | 包装向上取整后的建议量 |
| projected_end_stock/预计日末库存 | 库存+在途+采购-预测-损耗 |
| basis/基线依据 | 同星期中位数或总体中位数及样本数 |
| confidence/置信度 | 高/中/低 |
| warnings/警告 | 单位、样本、快照等风险说明 |

## 表2：历史用量输入

date, ingredient, quantity, unit（日期, 食材, 用量, 单位）。
同一食材同一日期一行；不要混填单位。

## 表3：库存快照输入

ingredient, current_stock, on_order, unit, pack_size, shelf_life_days, min_order。
