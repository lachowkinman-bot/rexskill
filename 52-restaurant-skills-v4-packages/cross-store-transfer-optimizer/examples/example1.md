# 示例：一次完整的跨店调拨测算

输入：`evals/fixtures/sample_inventory.csv`（合成数据），参数
as-of 2026-06-01、lead-days 1、cover-days 3、min-transfer-qty 5、
min-days-after-arrival 2、transfer-cost-per-unit 0.5。

```bash
python scripts/optimize_transfers.py \
  --inventory evals/fixtures/sample_inventory.csv \
  --output proposals.csv \
  --as-of 2026-06-01 --lead-days 1 --cover-days 3 \
  --min-transfer-qty 5 --min-days-after-arrival 2 \
  --transfer-cost-per-unit 0.5
```

输出建议（节录，与 `evals/fixtures/expected_proposals.csv` 一致）：

| from | to | sku | expiry | arrival | qty | net_saving |
|---|---|---|---|---|---|---|
| Store-A | Store-B | YOGURT | 2026-06-05 | 2026-06-02 | 16 | 88 |
| Store-A | Store-B | MILK | 2026-06-06 | 2026-06-02 | 40 | 300 |
| Store-A | Store-C | MILK | 2026-06-06 | 2026-06-02 | 5 | 37.5 |

同次汇总要点：建议 3 行共 61；富余总量 96 = 已建议 61 + 有效期拦下 17
（CHICKEN 临期批到货后只剩 1 天）+ 不经济 10（SCALLION 货值低于转移成本）
+ 低于最小批量 3（CHEESE）+ 未分配 5（MILK 无更多接收方）；
过期 15（TOFU）单独计列。未满足缺口与到货前缺口按汇总 JSON 输出，
复算依据见 `references/golden-examples.md`。

后续动作（脚本外）：人工确认冷链、容量、收货班次后发运，
按 `templates/data_template.md` 表 4 回写执行状态。
