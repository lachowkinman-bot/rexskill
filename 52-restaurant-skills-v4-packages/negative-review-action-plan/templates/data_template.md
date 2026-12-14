# 数据表模板（与 scripts/analyze_reviews.py 输出列对应）

## 输入（reviews.csv）

必需列：`date, store, rating, review_text`（中文别名：日期/门店/评分/评价内容），可选 `platform`。

| date | store | platform | rating | review_text |
|------|-------|----------|--------|-------------|
| [日期] | [门店，用户填写] | [平台] | [1-5] | [原文，交付时脱敏] |

## 输出证据表（action_plan.csv，脚本生成）

| store | primary_theme | matched_themes | negative_count | store_total_reviews | store_negative_rate_pct | share_of_all_negatives_pct | severity | first_seen | last_seen | sample_review_redacted | root_cause_to_fill | action_to_fill | owner_role_to_fill | deadline_to_fill | verification_to_fill |
|-------|---------------|----------------|----------------|---------------------|-------------------------|----------------------------|----------|-----------|-----------|------------------------|--------------------|----------------|------------------|------------------|----------------------|
| [ ] | [ ] | [ ] | [ ] | [ ] | [ ] | [ ] | [P0/P1/P2] | [ ] | [ ] | [脱敏样本] | [待填] | [待填] | [待填] | [待填] | [待填] |

说明：根因/动作/责任/期限/验证五列由执行者填，脚本不自动生成；`templates/template.xlsx` 为同结构的空白工作簿（使用说明/差评明细/行动计划三表，仅表头）。
