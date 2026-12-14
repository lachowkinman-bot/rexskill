# 筛选结果表结构

## 工作表一：筛选清单

| 列 | 说明 |
|---|---|
| idea_id | 批次内唯一编号 |
| title | 想法标题 |
| submitter | 提交人（用代号，不写真实个人信息） |
| category | 类别 |
| description | 做法描述 |
| impact / feasibility / effort / risk | 四项 1–5 分 |
| score | 综合分（脚本公式） |
| grade | A/B/C/D |
| decision | 优先试点 / 小范围试点 / 储备 / 暂不采纳 / 安全复核 / 合并 |
| duplicate_of | 合并指向的编号，无则留空 |
| safety_review | yes/no |

## 工作表二：试点跟踪

| 列 | 说明 |
|---|---|
| idea_id | 对应筛选清单编号 |
| pilot_owner | 试点负责人 |
| pilot_period | 试点周期（起止日期） |
| success_metric | 试点前定好的验收指标 |
| result | 试点结果 |
| next_step | 推广 / 迭代 / 关闭 |

## 工作表三：反馈记录

| 列 | 说明 |
|---|---|
| idea_id | 对应筛选清单编号 |
| submitter | 提交人 |
| conclusion | 结论与一句话理由 |
| feedback_date | 反馈日期 |
