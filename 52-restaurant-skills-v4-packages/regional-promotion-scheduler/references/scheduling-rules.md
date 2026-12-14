# 排期规则与输入字段

## 目录

- 输入字段
- 日期与时长公式
- 四类冲突规则
- 排定算法
- 脚本参数与退出码

## 输入字段

促销清单为 CSV（UTF-8，首行表头）。必需列：

| 列名 | 必填 | 说明 |
|---|---|---|
| `campaign_id` | 是 | 活动唯一编号，重复直接报错 |
| `campaign_name` | 是 | 活动名称，输出原样保留 |
| `region` | 是 | 区域名，如华东、华南 |
| `stores` | 是 | 门店编号，多个用分号分隔，如 `S001;S002` |
| `start_date` | 是 | 原定起始日，`YYYY-MM-DD` |
| `end_date` | 是 | 原定结束日，`YYYY-MM-DD`，不得早于起始日 |
| `priority` | 是 | 整数，越大越优先 |

可选列：`prep_lead_days`（本场提前量天数，整数）、`inflexible`（`yes`/`no`，是否不可移动）。

黑窗清单为 CSV，必需列 `date`（`YYYY-MM-DD`），可选列 `region`（为空表示全局黑窗）、`label`（黑窗原因说明）。

空行忽略；任一行字段缺失、日期非法、门店为空、优先级非整数时，脚本报出行号与字段名并以退出码 2 终止。

## 日期与时长公式

```text
duration_days = end_date - start_date + 1
平移时 scheduled_end = scheduled_start + duration_days - 1（时长不变）
shift_days = scheduled_start - start_date（天数差）
```

日期重叠（闭区间）：

```text
overlap(a, b) = a.scheduled_start <= b.scheduled_end AND b.scheduled_start <= a.scheduled_end
```

相邻间隔（同一门店前后两场不重叠时）：

```text
gap_days = next.scheduled_start - prev.scheduled_end - 1
合格条件：gap_days >= min_gap_days
```

## 四类冲突规则

1. **同店重叠**：同一门店在同一天被两场活动覆盖，默认上限 `--max-per-store 1`。
2. **同店间隔不足**：同一门店相邻两场活动的 `gap_days` 小于最小间隔（默认 1 天）。
3. **区域并发超限**：同一区域某一天的活动数超过 `--max-per-region`（默认 2）。
4. **黑窗与提前量**：活动窗口内出现全局或本区域黑窗日；或 `scheduled_start - as_of < prep_lead_days`（提前量不足），提前量取本场 `prep_lead_days`，缺省用 `--default-prep-lead-days`（默认 7）。

## 排定算法

1. 固定档活动先按原定日期落位并参与后续占用计算；固定档之间冲突时记为未解决冲突，不平移。
2. 其余活动按优先级降序、原定起始日升序、活动编号升序逐场排定。
3. 每场从原定起始日开始逐日后移（下限为基准日加提前量），检查四类规则，第一个全通过日期即排定日。
4. 向后搜索上限为 `--search-window-days`（默认 180 天）；窗口内无可行日期则记为 `unscheduled`，不强行落位。
5. 全部排定后做配对全量复检，复检冲突写入 `summary.json` 的 `validation_conflicts`。

状态取值：`scheduled`（原期排定）、`rescheduled`（已平移）、`unresolved_conflict`（固定档撞期）、`unscheduled`（无可行档期）。

## 脚本参数与退出码

脚本：`scripts/build_schedule.py`

| 参数 | 默认 | 说明 |
|---|---|---|
| `--input` | 必填 | 促销清单 CSV 路径 |
| `--blackout` | 无 | 黑窗清单 CSV 路径 |
| `--as-of` | 无 | 基准日期 `YYYY-MM-DD`；提供时启用提前量检查，建议排期时必填 |
| `--output-dir` | 必填 | 输出目录，不存在时创建 |
| `--max-per-store` | 1 | 同店同日最大活动数 |
| `--max-per-region` | 2 | 同区域同日最大活动数 |
| `--min-gap-days` | 1 | 同店相邻活动最小间隔天数 |
| `--default-prep-lead-days` | 7 | 默认提前量天数 |
| `--search-window-days` | 180 | 平移搜索窗口天数 |

退出码：`0` 全部已排定（可含平移）；`2` 输入/参数错误；`3` 存在未解决冲突或无可行档期；`4` 输出写入失败。

输出文件：`schedule.csv`、`conflicts.csv`、`schedule.md`、`summary.json`。路径一律用相对/正斜杠写法，由命令行参数定位，不在脚本内写死目录。
