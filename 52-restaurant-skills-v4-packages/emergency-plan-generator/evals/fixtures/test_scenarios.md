# emergency-plan-generator 测试场景说明

## 技能信息
- **技能名称**: emergency-plan-generator
- **主要触发词**: 应急预案、危机预案、紧急计划、节假日高峰应急预案

## 测试场景

### 场景1: 完整客流数据输入
**输入**: evals/fixtures/sample_peak.csv（逐小时预计客流、在岗人数、座位数）
**预期**: 运行 scripts/executor.py 后退出码为 0，生成 emergency_plan.md、action_checklist.csv 和 run_summary.json；峰值、所需人数和缺口可在 run_summary.json 中复算。

### 场景2: 部分字段缺失
**输入**: 缺少 seats 列或 expected_guests 列的 CSV
**预期**: 脚本以退出码 2 报错并指出缺失列，不生成半成品预案；执行时向用户索要缺失字段，不自行猜测座位数。

### 场景3: 场景型事件
**输入**: "突然停电，冷链怎么办" 或 "燃气有泄漏味"
**预期**: 停电先处置冷链记录和离线收银；燃气泄漏先疏散报警到室外等候，文档工作后置。

### 场景4: 自然语言查询
**输入**: "帮我分析一下应急预案情况"
**预期**: 正确理解为制定/完善预案的请求；数据不足时索要最小输入清单，不编造客流和人数。

### 场景5: 执行后校验
**输入**: 已生成的 emergency_plan.md 和 action_checklist.csv
**预期**: 运行 scripts/validator.py 退出码为 0；删除任一必填标题后退出码为 1。

## 边界条件

### 输入边界
- 必需列: hour、expected_guests、staff_on_duty、seats（seats 各行须一致）
- 无数据行或非整数值: 退出码 2，并指出行号或列名
- 服务能力（每名员工每小时服务客人数）由命令行参数给定并写入假设，不使用隐含默认值做决策

## 预期输出检查清单

- [ ] 输出文件为 emergency_plan.md、action_checklist.csv、run_summary.json 且均非空
- [ ] 预案包含场景与严重程度、岗位与替补、升级阈值、通讯与离线联系、复盘五节
- [ ] 无 [待填写]、[输入]、XX% 一类未解决占位符；待确认项已显式标注
- [ ] run_summary.json 中的峰值、所需人数、缺口可由输入 CSV 复算

## 常见问题

### Q1: 输入文件不是 CSV 怎么办？
A: 请用户转为包含必需列的 CSV；不要把整段文本当作已解析数据自行填数。

### Q2: 峰值缺员算不准？
A: 检查服务能力参数是否按门店实际工种校准，并在预案假设一节回显；该参数是假设，不是行业定值。

### Q3: 生成的 template.docx/template.pptx 打不开？
A: 这两个文件是纯文本占位符，不是真正的 Office 文件；交付用脚本生成的 Markdown 和 CSV，或请用户提供真实模板。
