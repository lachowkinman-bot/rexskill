# 使用示例

## 示例1：用合成 fixture 跑通全流程（可核对）

**用户输入**：

```text
三个铺面选哪个？数据在 evals/fixtures/candidate_sites.csv 里。
```

**执行**：

```bash
python scripts/location_score.py --input evals/fixtures/candidate_sites.csv --output-json out.json --output-md out.md
```

**预期输出**（退出码 0，分数可手工复核见 `references/formulas.md`）：

- S01 主街口 80.0，优先验证
- S02 社区底商 71.0，可谈判
- S03 车站枢纽点 38.0，不建议；租金占比约 46% 与目标客群占比 0.25 构成红旗

## 示例2：数据不全时先问清

**用户输入**：「帮我选址，这个铺面怎么样？」

**执行**：不直接评分；索要上表必填字段（人流及统计口径、目标客群占比、客单、租金、面积、竞品数、转化率来源），齐全后再跑脚本。

## 示例3：缺列文件被拒绝

**用户输入**：上传只有 `site_id, site_name, footfall_daily, target_ratio` 的表要求出报告。

**执行**：脚本退出码 1，错误点名缺失列；向用户说明缺哪些字段，不猜数补齐、不生成误导性报告。
