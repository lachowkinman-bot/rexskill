# QSC 检查表输入模板（CSV）

按此结构整理检查数据，再用 `scripts/score_qsc.py` 评分。不要自创列名替代下列必需列。

## 列定义

| 列 | 必需 | 说明 |
|---|---|---|
| store_id | 是 | 门店编号，如 STORE-A |
| dimension | 是 | Q/质量、S/服务、C/清洁（脚本大小写不敏感） |
| max_score | 是 | 该项满分，须大于 0 |
| score | 是 | 该项得分，须在 0 到 max_score 之间 |
| check_date | 否 | 检查日期，格式 YYYY-MM-DD |
| item_name | 否 | 检查项名称；给出后同店同维度同项同日不允许重复 |
| critical | 否 | 1/0（或 是/否、yes/no）；1 表示关键项 |
| inspector | 否 | 检查员编号/工号占位，不要填真实姓名做示例时用编号 |
| evidence | 否 | 照片或记录编号，扣分项建议必备 |

## 示例行

```csv
store_id,check_date,dimension,item_name,max_score,score,critical,inspector,evidence
STORE-A,2026-06-01,Q,食材新鲜度,10,9,1,inspector-1,记录示例-E01
STORE-A,2026-06-01,C,餐具清洗消毒,10,10,1,inspector-1,记录示例-E02
```

## 评分命令

在技能根目录执行，输入输出路径按用户实际文件替换：

```text
python scripts/score_qsc.py --input <检查表.csv> --output <scores.json>
python scripts/score_qsc.py --input <检查表.csv> --output <scores.csv> --format csv
python scripts/score_qsc.py --input <检查表.csv> --output <scores.json> --weights "Q=0.4,S=0.3,C=0.3"
```

退出码：0 成功；2 输入或参数无效（不产出输出，按行号错误修数据）；1 输出写入或校验失败。
