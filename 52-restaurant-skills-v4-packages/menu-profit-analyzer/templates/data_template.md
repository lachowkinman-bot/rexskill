# 品项明细与结果表模板

## 输入表（每个品项一行）

| dish 品项 | category 分类 | price 售价 | food_cost 单份食材成本 | units_sold 销量 |
|---|---|---|---|---|
| 品项占位（替换为实际菜名） | 分类占位 | 数值 | 数值 | 非负整数 |

周期与口径说明行（填写在报告附件，不要混入数据行）：数据周期、门店范围、食材成本是否含辅料、套餐与折扣品的处理方式。

## 结果表（由脚本输出，字段不可删改含义）

| 字段 | 含义 |
|---|---|
| menu_mix_pct | 销量占比 |
| contribution_margin | 单品边际贡献（售价减单份食材成本） |
| food_cost_pct / gross_margin_pct | 食物成本率 / 毛利率 |
| total_contribution / revenue | 单品总贡献 / 单品营收 |
| contribution_share_pct / revenue_share_pct | 贡献占比 / 营收占比 |
| popularity / margin_level | 受欢迎程度高低 / 贡献高低 |
| quadrant | star / plowhorse / puzzle / dog |

## 工作簿建议结构（手工整理报告时）

1. 口径与阈值：周期、成本定义、受欢迎阈值、边际贡献阈值及其算法
2. 品项明细：输入字段加结果字段全表
3. 象限汇总：四象限品项清单与计数
4. 行动与复测清单：品项、拟采取的单一变量动作、负责人、复测周期、回滚条件

说明：结果表以 `scripts/analyze_menu_profit.py` 的输出 CSV 为准，本模板只用于组织手工报告。
