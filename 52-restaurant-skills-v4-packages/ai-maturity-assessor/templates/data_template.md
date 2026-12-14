# 评分输入模板

结构化输入（JSON 或 CSV）字段如下；JSON 示例见 `evals/fixtures/sample_scores.json`，CSV 列名与 JSON 字段一致。

| 字段 | 必填 | 说明 |
|------|------|------|
| `dimension` | 是 | 维度键：`strategy_governance`、`data_foundation`、`ai_scenarios`、`people_skills`、`operations_integration`、`measurement_risk` |
| `score` | 是 | 自评分，1-5，可为数值或数字字符串 |
| `evidence` | 是 | 可核查证据描述（制度、记录、报表出处）；为空或过短时分数封顶 2 级 |
| `respondents` | 是 | 该维度受访人数；<5 人标低置信度 |

文件头信息（JSON 顶层或报告首页）：`store_scope`（单店/区域/品牌，示例须注明合成）、`period`（证据对应周期）。

CSV 最小示例：

```csv
dimension,score,evidence,respondents
strategy_governance,3,有年度数字化规划文档含预算与责任人页,8
data_foundation,3,POS 与会员数据每周对账记录完整率约九成六,10
ai_scenarios,2,点单推荐单店试点记录无效果对比,6
people_skills,3,两轮培训签到与抽查考核记录,12
operations_integration,2,库存排班靠人工表格交接的现状记录,7
measurement_risk,2,月度经营报表无 AI 专项度量记录,5
```
