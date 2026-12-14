# 使用示例（虚构数据）

以测试夹具 `evals/fixtures/stores_week.csv`（10 家门店的营业额、在岗人数、订单数与上周营业额，均为虚构）为例。

## 示例：生成区域经理周报

**用户输入**：

```
帮我做区域经理周报，把10家门店的人效排个名，数据在这个文件里。
```

**执行**：

```bash
python scripts/rank_stores.py evals/fixtures/stores_week.csv --period "示例周" --output-csv ranking.csv --output-md report.md
```

脚本退出码为 0 后，报告给出：区域中位人效 7,000.00/人；门店07 以 8,000.00/人居首（需先核实是否缺员虚高）；营业额最高的门店04（210,000）人效 6,000.00/人、排名第 8；门店05 以 4,000.00/人末位且营业额环比 −9.9%，列为首要核实对象。

**交付物**：排名 CSV（rank、营业额、分母、人效、相对中位、环比、客单价）与 Markdown 周报。需要 Word 版时按 `templates/report_template.md` 结构改写，需要汇报版时按 `templates/presentation_template.md` 列纲，均不改动脚本算出的数字。

## 数据不全时

缺在岗人数/总工时、缺周期或门店营业天数不可比时，先向用户索要补齐并说明口径；脚本会以退出码 2 拒绝缺分母的表，不生成猜测排名。
