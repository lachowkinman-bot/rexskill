# 导演方法论（保真蒸馏）

来源与许可：lemo-opuscar（MIT）、shuohao-skills（Apache-2.0）、huobao-drama（CC BY-NC-SA，仅学思想并重写）、Hypit（改版 Apache-2.0，仅学思想）。本地原文如需查阅，按 SKILL.md 的 Configuration 解析配置项 `refs_cache`（环境变量 `VIDEO_REFS_CACHE`）；未配置时向用户索要路径，不猜测。lemo §12 红线适用：参考只学语法，禁止拷角色/旋律/镜头/字体。

## 1. 故事结构（lemo DIRECTOR.md §3 + shuohao novel-script）

- 首 3 秒 hook（冷开场 + 具象 + 带运动，如"抱箱在雾里跑"而非静物特写）；一个主体/一个目标/一个转折；结尾回扣开场或留悬念（最后一拍必须是 cliff）。
- beat flow：`[台词拍]` 与 `[动作拍]` 交替，一拍不得兼有；台词秒 = 非空白字符 ÷ 4.5（标点计时间）；动作秒 = 拍数 × 2.5；单句 ≤35 字；每场 ≥1 个动作拍（防"广播剧"）；动作描述禁引号、只写常见动作（禁精确物理交互/微表情）。
- 节奏 8 角色（reelbench taxonomy §5）：hook（反常/冲突/直接给结果，开篇 3-5s）/ setup / build / beat（重音插特写）/ turn / payoff / breath / close——判定标准是"观众此刻得到什么"；30s 内短视频允许合并，但 hook 与 payoff 必须存在；连 ≥6 镜同角色 = flatRun 节奏警报。分镜 JSON 中 `beat` 记作 `accent`、`breath` 记作 `breather`，词表以 pipeline.md §2 为准，门禁脚本只认 canonical 词表。

## 2. 镜头语言（lemo §8 + shuohao 分镜词表）

- ≥4 种运镜搭配；至少一个 signature shot；关键时刻主体占画面高 ≥1/3。
- 6 构图字段每镜必填：lens（如"50mm 标准，中浅景深"）/ cameraPosition（"谁+平视正面"）/ composition（三分法/中心/对角线/对称）/ eyeline / focus / stability（stable/slight-shake/handheld）。
- 运镜词表（shuohao H3 词表，可直接用作 movement 值）：Static Shot / Push In / Pull Out / Zoom In Out / Pan Left Right / Truck Left Right / Tilt Up Down / Pedestal Up Down / Arc Shot / Tracking Shot / Shake Slightly Strongly / POV / Roll Clockwise Counterclockwise。
- 转场用媒介原生语法（inkWash→墨晕、warmLife→折纸、pixel→glitch…），禁默认淡入淡出；转场黑帧是常见事故（见 §5）。

## 3. 动效表演（lemo §9）

- 预备-动作-跟随三段式；姿态过渡用关键帧+缓动，禁止 if 分支硬切姿态（单帧喜剧 pop 例外）。
- 确定性渲染：禁 `Date.now()`/`Math.random()`，随机一律种子 PRNG（mulberry32 模式；工作区组件 ParticleField 若缺失，按同一模式自行实现，preflight 会提示缺失）。
- 主体 12fps 步进、相机 24/30fps 平滑的分离手法可营造定格动画质感。

## 4. 声音（lemo TECHNIQUE §6 + DIRECTOR §6）

- 三层：ambience（环境）/ foley（动效拟音）/ music（配乐）；音乐在台词下 duck 约 8dB。
- 全片安排**两处真静音**：转折点前、情感峰值前；静音后的第一个声音最重要。
- J-cut（下一镜声音提前入）/ L-cut（上一镜声音越过切点）让剪辑"听起来顺"；音频不跟随主体是常见事故。
- 混音目标：两遍 loudnorm `I=-14:TP=-1.2:LRA=11`（单遍会偏 0.5LU）；I∉[-15,-13] 或 Peak>-1 即警告（lemo mux.sh 参数）。

## 5. 常见失败清单（lemo §10，交付前逐条过）

主体过小或贴边 / 同色叠字（文字压在同色背景）/ 字幕挡主体 / 转场黑帧 / 特效不跟随主体 / 静音段过长 / 节奏平（flatRun）。

## 6. AI 素材一致性（shuohao novel-art + huobao，提示词重写实现）

- 每场景 3-5 个**一致性锚点**：具体可画可核对（`补丁船篷：篷布右后角深色方形补丁，漏下一道光缝`），全片复用同一组锚点句。
- 空景：prompt 明写 empty scene with no people，negative 以 people/human figures 打底；光照/时段每状态一条完整独立提示词。
- 道具：白底 + 比例短语（handheld/tabletop/furniture scale 三档）+ 禁 hands/fingers；变体用 variantOf+changes。
- 风格由工具统一前置注入每条提示词，agent/模型不自行发挥风格词（huobao 注入模式）。
- 首尾帧：每镜生成 firstFrame/lastFrame 双提示词，图生视频用（本机无生视频 API 时，首尾帧图仍可用于 KenBurns 推拉的起止构图）。
