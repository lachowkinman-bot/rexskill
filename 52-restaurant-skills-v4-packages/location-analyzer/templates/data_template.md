# 选址数据表模板（与 scripts/location_score.py 输入对齐）

## 输入表：候选点位（CSV/XLSX 一行一个点位）

| 字段 | 必填 | 说明 |
|---|---|---|
| `site_id` | 是 | 点位编号，同批唯一 |
| `site_name` | 是 | 点位名称 |
| `footfall_daily` | 是 | 门口日均路过人流，注明统计时段与天数 |
| `target_ratio` | 是 | 目标客群占比，0–1 |
| `avg_spend` | 是 | 预期客单金额，按自身业态估 |
| `rent_monthly` | 是 | 月租金，注明是否含物业费 |
| `area_sqm` | 是 | 营业面积（㎡） |
| `competitors_500m` | 是 | 500 米内同类竞品数，整数 |
| `conversion_rate` | 是 | 有效人流→进店顾客转化率，0–1，注明来源 |

空白输入示例表（无真实点位数据，只留表头）：

| site_id | site_name | footfall_daily | target_ratio | avg_spend | rent_monthly | area_sqm | competitors_500m | conversion_rate |
|---|---|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |  |  |

## 输出表：评分结果（由脚本生成，不手工填分）

| 排名 | 点位 | 六维单项分（人流/客群/消费力/租金/竞争/转化） | 总分 | 评级 | 有效人流/日 | 租金占比 | 红旗 |
|---|---|---|---|---|---|---|---|
| 1 |  |  |  |  |  |  |  |
