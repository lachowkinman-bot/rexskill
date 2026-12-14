# 使用示例

## 示例 1：有 CSV 数据，核算并选型

**用户输入**:

```text
这是我们店一周的外卖包装用量和订单数，帮我看单均包装成本，
汤品漏液还不少，顺便给个换包装的建议。
```

**执行**:

1. 检查 CSV 必填列，不编造缺失的单位成本。
2. 运行脚本（路径由用户给出，阈值先向用户确认，本例用 0.08 演示）：

   ```bash
   python scripts/analyze_packaging.py --input <用户CSV路径> --output-dir <输出目录> --max-cost-rate 0.08
   ```

3. 读输出的 JSON/Markdown/CSV，按品类给保留/更换/待试点建议，并设计试点对照。

**输出**:

- `packaging_analysis.json`、`packaging_report.md`、`packaging_summary.csv`
- 报告中的未决项（如营收或补偿数据缺失、样本周期）

## 示例 2：只有口头描述，没有数据

**用户输入**:

```text
包装优化一下，最近炸鸡到手都回潮了。
```

**执行**:

1. 先按属性分型给方向性提示：炸物要透气防冷凝水，不要全密封闷着。
2. 列出需要用户补的数据：各品类组件、每单用量、单位成本、订单数、漏液与投诉记录。
3. 在数据补齐前只给定性建议，并明确标注未经数据验证，不承诺节省金额。

## 示例 3：缺单位成本的输入应被拒绝

**用户输入**:

```text
用 evals/fixtures/packaging_missing_cost.csv 帮我算包装成本。
```

**预期**:

- 脚本以退出码 2 报错，如 `row 2: field 'unit_cost' is blank; ask the user to supply it...`
- 助手向用户索要缺失的单位成本，不用估值填空，补齐后再重跑。

## 注意

`evals/fixtures/packaging_sample.csv` 为虚构演示数据，示例里的阈值和金额只用于演示算法，不能当成门店的真实结论或行业标准。
