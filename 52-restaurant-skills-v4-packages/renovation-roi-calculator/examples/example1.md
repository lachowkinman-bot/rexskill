# 使用示例（合成演示数据）

## 示例1：用 fixture 复算两个方案

**用户输入**:

```
按 evals/fixtures/sample-renovation-input.json 算两个翻新方案，比较回本期。
```

**执行**:

1. 运行 `python scripts/validator.py --input evals/fixtures/sample-renovation-input.json` 预检（退出码 0）。
2. 运行 `python scripts/calculate_renovation_roi.py --input evals/fixtures/sample-renovation-input.json` 计算（退出码 0）。
3. 对照输出审读：全面翻新场景回本期 39.38 个月、超过 36 个月测算期，简单 ROI -8.57%、NPV -117306.7；厨房升级场景回本期 18.27 个月、ROI 31.33%、NPV 38403.18。
4. 按报告结构输出结论，并注明真实任务须核对剩余租期与补保守情景；以上数字为合成演示数据，不是真实门店结果。

## 示例2：数据不全时停下来索取

**用户输入**:

```
帮我算翻新ROI，预算60万。
```

**执行**:

1. 列明缺口：增量月营收及依据、增量毛利率、月增量运营费用、停业天数与停业前日均毛利、测算期与剩余租期。
2. 不猜测填充、不运行计算、不给出回本期数值；待用户补齐后按示例1流程执行。

## 示例3：输入缺字段时脚本拒绝计算

**用户输入**:

```
对 evals/fixtures/incomplete-renovation-input.json 运行计算。
```

**执行**:

1. 运行计算脚本，退出码 2，stderr 列出缺失的 `incremental_gross_margin_pct`、`incremental_monthly_opex`、`evaluation_horizon_months`。
2. 向用户索取缺失字段补齐后重跑，不手工凑数输出结果。
