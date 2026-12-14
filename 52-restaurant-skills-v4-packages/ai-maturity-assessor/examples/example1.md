# 使用示例（合成示例）

以下门店与数据均为示意，不代表真实企业。

## 示例 1：结构化输入评分

**用户输入**：提供六维度评分 JSON（见 `evals/fixtures/sample_scores.json`），每维度含分数、证据、受访人数。

**执行**：

```bash
python scripts/maturity_score.py --input evals/fixtures/sample_scores.json
```

**输出要点**：

- 总分 2.55，等级 2 级（探索级），置信度高（证据齐全、每维度受访 ≥5 人）
- 最弱维度：AI 场景应用（2 级，与运营融合、度量并列最低）
- 路线图先补 AI 场景试点记录与运营融合（系统打通），再议推广

## 示例 2：自评虚高输入

**用户输入**：店长自评 AI 场景 5 级、数据基础 4 级，但证据为空、每维度仅 1-2 人受访（见 `evals/fixtures/inflated_scores.json`）。

**执行**：同样命令运行脚本。

**输出要点**：

- 证据不足维度被封顶 2 级（告警 `evidence-insufficient`）
- 小样本告警（`small-sample`），置信度低；维度差距告警
- 报告不直接给「成熟」结论，先列补证据与补访清单

## 示例 3：输入不完整

**用户输入**：只提供五个维度，缺度量与风险治理（见 `evals/fixtures/incomplete_scores.json`）。

**执行**：脚本以退出码 2 报错「缺少维度: measurement_risk」。

**处理**：向用户列明缺失维度，请补齐或明确按无证据计 2 级后复算；不要跳过缺失维度直接出总分。
