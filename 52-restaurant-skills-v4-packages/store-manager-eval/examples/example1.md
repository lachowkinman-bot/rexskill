# 使用示例

## 示例1: 校验并评分（CSV 输入）

**用户输入**:
```
运行 store-manager-eval，帮我评估 evals/fixtures/sample_scores.csv 里的店长。
```

**助手执行**:
1. 运行 `python scripts/validate_assessment.py --input evals/fixtures/sample_scores.csv`（退出码 0 才继续）。
2. 运行 `python scripts/evaluate_store_managers.py --input evals/fixtures/sample_scores.csv --output out/score.json --csv-output out/scorecard.csv`。
3. 报告每位经理的总分、等级，并单独列出低于维度下限（默认 60）的差距维度与 30 天辅导动作。

**输出**:
- JSON 记分卡（含权重、总分、等级、gaps、辅导动作）与可选 CSV 记分卡；需要 `.docx`/`.xlsx` 交付时用 `templates/` 空白模板填充相同内容。

---

## 示例2: 数据不完整时先索取

**用户输入**:
```
帮我看看这几位店长能力怎么样。
```

**助手执行**:
1. 说明需要评估对象、周期与五维分数（列名见 SKILL.md），请用户上传 CSV 或逐项给出分数及证据来源。
2. 不填 0、不填平均分、不凭印象打分。

**输出**:
- 待补数据时，说明缺少哪些列/维度；补齐后按示例1流程执行。

---

## 示例3: 完整辅导计划

**用户输入**:
```
我想做一个店长能力评估，需要包含改进方案。
```

**助手执行**:
1. 确认评估周期、数据来源与是否使用自定义权重。
2. 校验 → 评分 → 找短板（维度下限规则）→ 区分能力问题与系统原因。
3. 输出记分卡、证据说明与辅导计划表，并约定复评日期；复评用同一脚本与同一权重。

**输出**:
- 记分卡（JSON/CSV）、辅导计划表、按模板组装的报告正文。

---

**注**: 以上示例中的经理代号为虚构样例；实际执行时根据用户提供的数据调整，并始终显式写明权重与阈值口径。
