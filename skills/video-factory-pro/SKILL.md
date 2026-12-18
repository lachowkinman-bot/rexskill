---
name: video-factory-pro
description: Produces rich-visual short videos with beat-flow scripts, three-layer storyboards, word-anchored B-roll and charts, Ken Burns motion, particles, infographics, style presets, deterministic quality gates, benchmark shot analysis and multi-version iteration. Use when the user asks for richer visuals, charts or infographics, B-roll, a short-drama feel, a shoppable-montage style, stylized animation, data-visualization video, benchmarking against a reference video, or comparing multiple versions. For plain talking-head subtitles with fast output use video-factory instead; one video task uses only one of the two skills. 协议 Apache-2.0；非作者本人分发或商用必须注明出处与作者署名：chowkinman（GitHub: lachowkinman-bot，https://github.com/lachowkinman-bot/rexskill）。
license: Apache-2.0
---

# video-factory-pro：画面丰富版流水线

## Overview

This skill upgrades a plain talking-head-plus-subtitles video into a visually rich one (assets, charts, infographics, B-roll, stylized motion) and backs quality with deterministic gates instead of model self-review. It builds on the sibling skill `video-factory` and adds a beat-flow script layer, a three-layer storyboard, word-anchored visuals, a component library, style presets, post-render QC, benchmark shot analysis, and multi-version iteration. Methodology and licenses are audited in [references/sources.md](references/sources.md); the bundled gate assertions are original rewrites of that methodology.

## 与 video-factory 的分工（互斥，硬性）

- 单任务互斥：一个视频任务只走 `video-factory` 或本技能之一，不嵌套、不接力；路由在阶段 0 判断，明确只要口播加字幕快速出片时交回 `video-factory`。
- v1 的冲突条款继续生效：禁用 Skill 工具调用子技能（指令一律 Read 文件）、禁 hyperframes 渲染路由、TTS/字幕/渲染各只有一条通道（见同级技能 pipeline 的冲突条款）。
- 字幕与配音规则与 v1 一致：默认 Edge TTS（晓晓，字级时间戳），ElevenLabs 仅在用户明确要求时使用，兜底通道以同级技能 pipeline 为准。详见 Configuration 中解析出的 `<skills_root>/video-factory/references/pipeline.md` §2。

## Configuration

所有机器路径都来自配置，不写死、不猜测。解析顺序：CLI 参数 > 配置文件（`--config`、`VIDEO_FACTORY_PRO_CONFIG`、技能目录下的 `config.json`）> 环境变量 > 未设置。模板见 [config.example.json](config.example.json)（复制为 `config.json` 后填本机路径）。

| 配置项 | 环境变量 | 含义 |
|---|---|---|
| `workspace_root` | `VIDEO_STUDIO_ROOT` | 视频工作区根：`src/lib/`、`src/components/vis/`、`projects/`、`out/` 所在处（渲染阶段需要） |
| `skills_root` | `SKILLS_ROOT` | 同级技能的父目录；同级技能按名解析为 `<skills_root>/video-factory/references/pipeline.md` |
| `refs_cache` | `VIDEO_REFS_CACHE` | 可选：上游方法论来源的本地缓存根，只读参考 |

任一必需路径未配置或指向不存在的目录时，向用户索要正确路径并请其确认，不要猜默认路径。进入需要工作区的阶段前先运行预检：`node scripts/preflight.mjs`（可加 `--require-workspace --require-ffmpeg`）；它逐项报告缺失的前置与修复方式。

## Bundled scripts

确定性门禁随本技能打包，在技能目录执行即可，不依赖工作区：

| 脚本 | 用途 | 退出码 |
|---|---|---|
| `scripts/check-storyboard.mjs` | 分镜质量门（17 组断言，含时长对账 ±15%、hook/payoff、节拍认领连续、构图 6 字段、preset 转场词表）；默认在分镜同目录追加 `.gates.jsonl` 审计行 | 0 通过 / 2 门禁失败 / 1 用法或 IO 错误 |
| `scripts/qc.mjs` | 渲染后 QC：>0.5s 黑帧、响度 -14 LUFS ±3（无音轨 SKIP）、12 宫格拼图；写 `qc.json` 并追加 `.gates.jsonl`；需要 ffmpeg（`FFMPEG_PATH` 或 PATH） | 0 通过 / 2 失败或前置缺失 / 1 用法错误 |
| `scripts/selftest.mjs` | 对打包夹具自检：valid 夹具 exit 0、invalid 夹具 exit 2，另覆盖 qc 缺输入与 preflight | 0 全对 / 1 有不一致 |
| `scripts/preflight.mjs` | 解析配置并核查工作区前置（渲染组件、对标拉片脚本、同级技能、ffmpeg），缺失时说明要装什么 | 0 必需项通过 / 2 必需项失败 / 1 用法错误 |

未打包、属于工作区前置（preflight 会核查并提示安装）：工作区内的 `<workspace_root>/scripts/analyze-shots.mjs` 对标拉片脚本，以及工作区的 `src/lib/`（presets/beat/anchors）与 `src/components/vis/`（NoiseGradient / ParticleField / KenBurns / InfoChart）渲染组件。

## References（按需读取）

- [references/director.md](references/director.md)：写 beat flow、镜头语言、声音设计或 AI 素材提示词时读。
- [references/pipeline.md](references/pipeline.md)：产出 `storyboard.json` / `beats.json`、登记素材或接线渲染组件时读（含 schema 与 beats.json 形状）。
- [references/gates.md](references/gates.md)：运行或向用户解释门禁、做对标拉片复核时读（含每道门断言与阈值）。
- [references/style-guide.md](references/style-guide.md)：选定或新增风格 preset、核对转场词表时读。
- [references/sources.md](references/sources.md)：涉及出处、许可证或能否复用某段上游材料时读。

## 流水线（七段，按序执行）

**阶段 0 · 路由与能力探测**：任务明确是纯图文快速出片则交回 `video-factory`。否则探测素材来源：a) 用户提供了图片/视频素材；b) 系统存在生图 key（`OPENAI_API_KEY` / `GEMINI_API_KEY` / `FAL_KEY`，AI 生图可选路）；c) 都没有则默认纯代码视觉路（工作区 vis 组件库，零模型调用）。把所选素材路告知用户。需要工作区时先跑 preflight。

**阶段 1 · 想 · beat flow 脚本**：在 v1 拆题方法之上，`script.md` 升级为节拍流：`[台词拍]`（≤35 字/句，按 4.5 字/秒折算）与 `[动作拍]`（每场 ≥1 个，按 2.5 秒/拍折算）交替，一拍不得兼有；第一拍必须是冷开场钩子，结尾必须有钩子或悬念；每句台词标注 `anchorWords`。用节奏 8 角色（hook/setup/build/accent/turn/payoff/breather/close）检查覆盖（30s 内可合并，但 hook 与 payoff 必须存在），同时产出机器可读的 `beats.json`。细则见 [references/director.md](references/director.md) 与 [references/pipeline.md](references/pipeline.md) §1。

**阶段 1.5 · 对标拉片（可选）**：用户给出标杆视频时，用工作区脚本 `analyze-shots.mjs` 量测切点/镜长/运动量并生成拉片联系表（preflight 负责核查该脚本在工作区内，缺失时告知用户需安装，不要编造量测）；agent 补判 size/camera/rhythm 并做运镜复核，把节奏角色序列与镜长分布映射为本次分镜的节奏模板。规则见 [references/gates.md](references/gates.md) §4。

**阶段 2 · 骨架 · 三层分镜**：产出 `<workspace_root>/projects/<slug>/storyboard.json`：`sections`（≤15s）→ `cuts`（2-5s）→ 每 cut 一个关键帧。每 cut 必填 `beats:[起,止]`（认领节拍）、`shotType/angle/movement/atmosphere`、构图 6 字段、`visualSource`（asset|ai-image|code）、`visual`、`narration`、`anchorWords`、`transition`（preset 媒介原生转场）、`captionKeywords`；顶层必填 `bgmPrompt`，音效按 cut 填 `soundEffect`。产出后必须跑 `node scripts/check-storyboard.mjs <storyboard.json> --beats <beats.json>` 并 exit 0 才能进阶段 3。schema 与 beats.json 形状见 [references/pipeline.md](references/pipeline.md) §2，门全表见 [references/gates.md](references/gates.md) §1。

**阶段 3 · 素材**：按阶段 0 路由执行；所有素材（含代码生成的占位图）落 `public/assets/<slug>/` 并登记 `manifest.json`（文件/来源/被哪些 cut 引用）。AI 生图提示词模式：每场景 3-5 个一致性锚点、空景分层（环境描述禁人物名）、道具白底加比例短语，见 [references/director.md](references/director.md) §6。无素材库、无生图 key 时必须用工作区 vis 组件库把画面做丰富，禁止退回纯色块加文字的 v1 外观。

**阶段 4 · 说**：与 v1 完全相同（默认 Edge TTS 晓晓生成配音与字级时间戳 `words.json`，ffprobe 实测时长回填分镜）。

**阶段 5 · 动 + 字（合并渲染，只渲染一次）**：选定 `preset`（techBlue/warmLife/inkWash/swiss/pixel）全片统一；用工作区 `src/lib/beat.ts` 的 BPM 脉冲做动效吸附，`src/lib/anchors.ts` 的词级时间戳绑定把 B-roll/信息图生长绑到台词关键词；每 cut 按 storyboard 实现一个 Sequence，素材走 `KenBurns`、数据走 `InfoChart`。字幕沿用 v1 组件并遵守可读性硬规则：停留 ≥1.8s，且当台词非空时 ≥ 台词折算秒+1.5 秒。组件接线见 [references/pipeline.md](references/pipeline.md) §4。

**阶段 6 · QC 与版本化**：`node scripts/qc.mjs <workspace_root>/out/<slug>/v<N>/<slug>.mp4 --out-dir <workspace_root>/out/<slug>/v<N>/` —— 门：无 >0.5s 黑帧、响度在目标带内（无音轨 SKIP）、12 宫格拼图生成；结果写 `qc.json` 与 `.gates.jsonl`（追加不覆盖）。失败则修复后按版本号递增重渲，不覆盖旧版；交付时给出拼图审片图与门禁结果。

## 工作区布局（按 Configuration 解析的根）

```
<workspace_root>/
├── src/lib/            # 工作区前置：presets.ts / beat.ts / anchors.ts
├── src/components/vis/ # 工作区前置：NoiseGradient / ParticleField / KenBurns / InfoChart
├── public/assets/<slug>/   # 阶段 3 素材库 + manifest.json
├── projects/<slug>/        # script.md / beats.json / storyboard.json / .gates.jsonl
└── out/<slug>/v<N>/        # 版本化输出，不覆盖
```

## Gotchas

- 分镜门显示 SKIP 就当通过：缺 `beats.json` 时 beat-claim 与 duration-reconcile 是 SKIP 不是 PASS。给齐 beats.json 或加 `--strict-beats`；认领必须逐拍恰好一次且总长对账 ±15%。
- 每道门单独修、不要绕：失败多半是真实问题（台词塞不进 cut、构图缺项、转场用了 fade、hook/payoff 缺席）。缩短台词、拆 cut、补字段、换 preset 原生转场，然后重跑 `check-storyboard.mjs` 到 exit 0 再进阶段 3。
- 转场黑帧：默认淡入淡出及部分转场实现会留黑帧。用 preset 媒介原生转场词（见 style-guide），阶段 6 用 `qc.mjs` 的 blackdetect 门兜底，>0.5s 黑帧必须修。
- 渲染不可复现：组件里出现系统时钟或无种子随机调用会漂移。用种子 PRNG（如 mulberry32 模式）；生成的占位与粒子位置只由种子决定。
- 台词或字幕读不完：只满足 narration-fits 仍可能违反 readability（差 1.5s 缓冲）。缩短单句（≤35 字）、给 cut 留足停留（≥1.8s 且 ≥折算秒+1.5），或把长句拆成相邻两拍。
- AI 素材风格漂移：每场景的一致性锚点句必须全片复用原组，风格词只从 preset 前置注入，不要在单条提示词里自行发挥风格形容词；空景提示词只写环境、不写人物名（见 director.md §6）。
- 节奏发平：连续 ≥6 段同一种节奏角色是 flatRun 警报。调整 purpose 分布并保证 setup/build 在 payoff 之前出现；对照阶段 1.5 的标杆节奏序列复核。
- 把工作区组件当打包件：`src/lib/` 与 `src/components/vis/` 不在本技能内。缺失时跑 preflight，按提示向用户索要 `workspace_root` 并请其确认，不要猜路径、不要在无组件时退回纯色块版。
- 响度单遍处理后仍偏：单遍 loudnorm 常偏离目标。用两遍 `I=-14:TP=-1.2:LRA=11` 重混后重跑 `qc.mjs`；无音轨时该门是 SKIP，向用户明示而不是宣称通过。
