# 促销清单输入模板（空白）

复制下方表头填写，一行一场活动。日期为示例占位，填写时替换为本轮排期的实际原定档期。

```csv
campaign_id,campaign_name,region,stores,start_date,end_date,priority,prep_lead_days,inflexible
示例活动编号,活动名称,区域,门店编号示例,2026-09-07,2026-09-13,3,7,no
```

## 字段说明

| 列名 | 必填 | 填写要求 |
|---|---|---|
| `campaign_id` | 是 | 唯一编号，不可与其它行重复 |
| `campaign_name` | 是 | 活动名称 |
| `region` | 是 | 区域名，如华东、华南 |
| `stores` | 是 | 多门店用分号分隔，如 `S001;S002` |
| `start_date` | 是 | 原定起始日，`YYYY-MM-DD` |
| `end_date` | 是 | 原定结束日，不得早于起始日 |
| `priority` | 是 | 整数，越大越优先保留原定档期 |
| `prep_lead_days` | 否 | 本场提前量天数，缺省用脚本默认值 7 |
| `inflexible` | 否 | `yes` 表示档期不可移动，缺省为 `no` |

## 黑窗清单模板（可选）

```csv
date,region,label
2026-10-01,,停促销日期示例
```

`region` 为空表示全局黑窗，填写区域名表示仅该区域停促销；`label` 写明原因，如节庆高峰、门店装修。

## 原始数据表结构（转表格时）

| 工作表 | 列 |
|---|---|
| 促销清单 | campaign_id、campaign_name、region、stores、start_date、end_date、priority、prep_lead_days、inflexible |
| 黑窗清单 | date、region、label |
