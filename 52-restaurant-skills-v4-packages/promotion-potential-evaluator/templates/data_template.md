# 候选人评分表模板

## 数据表结构

### Sheet 1: 候选人评分（脚本输入）
| candidate_id | target_role | evidence_months | business_results | people_management | operations_execution | leadership | learning_agility | integrity |
|---|---|---|---|---|---|---|---|---|
| CAND-xxx | store_manager | 6 | 4.0 | 4.0 | 4.0 | 4.0 | 4.0 | 4.0 |

维度分均为 0-5，须附证据条目（见方法论的证据等级）；缺失维度不要填 0 冒充低分，整行留待补齐后校验。

### Sheet 2: 维度证据
| candidate_id | 维度 | 证据类型（多期数据/实例/多人评价） | 证据要点 | 正证或反证 |
|---|---|---|---|---|
| CAND-xxx | 带人育人 | 实例 | [填写可核记录] | 正证 |

### Sheet 3: 发展计划
| candidate_id | 低分维度 | 发展动作 | 责任人 | 复评日期 | 状态 |
|---|---|---|---|---:|---|
| CAND-xxx | [维度] | [具体动作] | [姓名] | [日期] | 待办 |

### Sheet 4: 跟踪表
| 检查点 | 计划证据 | 实际证据 | 偏差 | 结论 |
|---|---|---|---|---|
| 能力项1 | 数值或记录 | 数值或记录 | +/- | 达标/未达标 |

---
模板生成说明: 使用 openpyxl 生成空白模板；本文件为结构说明。
