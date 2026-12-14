# 使用示例

## 示例1: 已有课程表，生成正式交付物

**用户输入**：提供一份课程表 CSV（字段含 day、module、topic、trainer_role、duration_hours、assessment），要求生成可执行培训计划。

**执行**：
1. 运行 `python scripts/validator.py --input <课程表路径>`，退出码 0 后再生成。
2. 运行 `python scripts/executor.py --input <课程表路径> --output-dir out --formats xlsx,docx`。
3. 回读校验通过后交付三张工作表（培训计划/考核签核/跟踪表）与 Word 文档，并说明待门店确认项。

## 示例2: 只有口头需求，先确认再编排

**用户输入**：`帮我给新服务员做个培训计划`

**执行**：先确认岗位细类、培训天数、每日可用时段（避开高峰）、带教角色与考核门槛；信息齐全后再按 `references/methodology.md` 编排，不用他店标准顶替本店 SOP。

## 示例3: 输入不完整

**用户输入**：课程表缺 trainer_role 列或某行 duration_hours 为空。

**执行**：运行校验脚本，按行号与字段名报告问题，补齐后重新校验；不跳过校验直接生成。
