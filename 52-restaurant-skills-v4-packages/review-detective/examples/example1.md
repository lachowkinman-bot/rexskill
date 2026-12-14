# 使用示例

## 示例1: 用样例文件跑完整流程

**用户输入**:
```
用 examples/sample_bad_reviews.csv 跑一次昨日差评分析，输出 .xlsx 和 .docx
```

**执行**:
```bash
python scripts/validator.py --input examples/sample_bad_reviews.csv --min-rows 5
python scripts/executor.py --input examples/sample_bad_reviews.csv --output-dir out --formats json,xlsx,docx
```

**输出**:
- `out/review_analysis.json`：口径、N、主题计数与占比、关键词、脱敏证据
- `out/review_analysis.xlsx`：概览/主题统计/关键词/证据摘录/改进清单
- `out/review_analysis.docx`：报告正文

注意：样例只有15条（N<30），报告只能作线索使用，正式结论须补足样本并标注局限。其中一条含合成手机号，输出中应已被脱敏替换。

---

## 示例2: 粘贴文本（无评分列）

**用户输入**:
```
贴了10条差评文本，没有平台和日期，帮我归因
```

**执行要点**:
1. 先把文本存为 .txt（一行一条）或按 `date,platform,rating,review_text` 表头存为 .csv。
2. 明确说明：无评分列时口径未验证，无日期/平台时不能分时段、分平台比较。
3. 只报主题条数与脱敏原话，不报确定性占比结论。

---

## 示例3: 缺数据时先问清

**用户输入**:
```
运行review-detective
```

**执行要点**: 先索要差评文件或粘贴文本，并确认时间范围、平台范围与负面口径；不凭空生成报告。可提示用户参考 `examples/sample_bad_reviews.csv` 的格式。
