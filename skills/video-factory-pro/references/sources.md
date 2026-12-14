# video-factory-pro 实践溯源表（含许可与复用政策）

研究记录：2026-10-04 的 README 摘要与本地源码保真蒸馏；原文缓存位置按 SKILL.md 的 Configuration 解析配置项 `refs_cache`（环境变量 `VIDEO_REFS_CACHE`），未配置时向用户索要，不写机器固定路径。

## 许可与复用政策

复用原则：下表项目只作方法论来源。本技能打包的脚本代码（`scripts/check-storyboard.mjs`、`scripts/qc.mjs`、`scripts/selftest.mjs`、`scripts/preflight.mjs`）为原创重写实现，未打包任何上游源文件、字体、角色或媒体资产；功能性 ffmpeg 参数为等价改写并在本表登记出处。

| 项目 | LICENSE | 对本技能的约束 |
|---|---|---|
| hypit-ai/hypit | Apache-2.0 改版，附带与标准 Apache 条款不同的额外使用限制 | **不逐字复用**，仅学方法论思想（词锚定、纯代码视觉）；不复制代码、文本与资产，不按标准 Apache-2.0 再分发其材料 |
| eternityspring/shuohao-skills | Apache-2.0 | 门禁机制与时长公式以原创代码重写实现，保留版权与出处 |
| eternityspring/reelbench-skills | Apache-2.0 | 拉片量测方法与 ffmpeg 功能性参数等价改写，保留出处（登记见仓库根 THIRD-PARTY.md） |
| lemomo-ai/lemo-opuscar | MIT | 导演/声音/可读性方法以原创表达重写实现，保留版权声明；其 DIRECTOR §12 红线同样适用（只学语法不拷资产） |
| chatfire-AI/huobao-drama | CC BY-NC-SA 4.0 | **不可逐字复用**（署名-非商业-相同共享与本技能 Apache-2.0 分发不兼容），仅学思想并完全重写表达，不复制提示词原文 |
| krillinai/OpenCreator | Apache-2.0 | 仅学方法论思想（模板与版本化），保留出处 |
| ItusiAI/Open-Magiviz | 无 License 文件，未声明授权 | 仅参考架构思路，不复制代码、文本与资产 |

## 打包审计

- 打包件：`scripts/*.mjs` 四个确定性脚本与 `evals/fixtures/` 两组合成 JSON 夹具，均为本技能原创内容；门禁断言与阈值（节拍折算、时长对账、构图 6 字段、转场映射、可读性公式）按方法论重写，代码未从上游逐字拷贝。
- 未打包：工作区的 `src/lib/` 风格与节拍库、`src/components/vis/` 渲染组件、`scripts/analyze-shots.mjs` 对标拉片脚本均为工作区前置，由 `scripts/preflight.mjs` 核查，不随技能分发。
- ffmpeg 滤镜表达式（blackdetect、loudnorm、scene 切点、tblend 运动曲线、tile 拼图）属于功能性调用参数，按上述来源改写后登记；如仓库根 THIRD-PARTY.md 尚未登记本条，以本表为技能内出处记录并在发布前补登。

## 实践 → 来源 → 落点

| 实践 | 来源 | 落点 |
|---|---|---|
| 词锚定视觉触发（画面绑定词级时间戳；禁止把秒数写死进脚本） | Hypit docs/quickstart | 工作区 anchors.ts + SKILL 阶段 5 |
| 默认"纯代码渲染视觉"（零模型调用也有丰富画面） | Hypit | vis 组件库为默认素材路 |
| beat flow（台词拍 4.5字/s + 动作拍 2.5s/拍；≤35字/句；hook 前 3 拍冷开场带运动；末拍悬念；每场≥1动作拍；动作禁引号） | shuohao novel-script | director.md §1 + check-storyboard 时长/锚点门 |
| 三层分镜（段≤15s→cut 2-5s→关键帧）+ 构图 6 字段（lens/cameraPosition/composition/eyeline/focus/stability）+ 运镜词表 | shuohao novel-storyboard | director.md §2 + storyboard schema + composition-6 门 |
| 节拍认领制（每拍恰好一个 cut 认领、连续）+ 时长对账 ±15% | shuohao | beat-claim / duration-reconcile 门 |
| 质量门机制（确定性断言、.gates.jsonl 审计、SKIP 语义、selftest 击穿用例、基准样例） | shuohao 全系列 | 打包 scripts/check-storyboard.mjs / selftest.mjs / evals/fixtures 基准 |
| 节奏 8 角色（hook/setup/build/beat/turn/payoff/breath/close；"观众此刻得到什么"；flatRun≥6 警报） | reelbench taxonomy | roles-known / hook-present / payoff-present 门 + director.md §1 |
| 对标拉片（scene 切点、tblend+signalstats YAVG 运动曲线、中位数去两端、运镜复核单向拦截、碎片并刀 0.3s、拉片联系表） | reelbench video-shots（Apache-2.0，方法与功能性参数等价改写） | analyze-shots.mjs（工作区前置）+ gates.md §4 |
| 纯代码逐帧渲染契约（render(t) 确定性、禁 Date.now/无种子随机、mulberry32 模式） | lemo-opuscar TECHNIQUE §2 | 工作区 ParticleField 种子 PRNG + director.md §3 |
| 导演硬规则（首3秒hook、主体≥1/3高、≥4种运镜、signature shot、媒介原生转场、预备-动作-跟随、失败清单） | lemo DIRECTOR §3/§7-§10 | director.md §1/§2/§3/§5 |
| 声音三层 + duck 8dB + 两处真静音 + J/L-cut + 两遍 loudnorm I=-14:TP=-1.2:LRA=11 | lemo TECHNIQUE §6/mux.sh | director.md §4 + qc.mjs 响度门 |
| 字幕可读性公式（汉字÷4.5+其他非空白÷15+1.5，且下限 1.8s；readcheck） | lemo readcheck.mjs | readability 门 |
| STYLE.md 11 节模板 + 媒介原生转场词表 | lemo styles/_template | style-guide.md + transition-preset 门 |
| shot schema（shotType/angle/movement/atmosphere + bgmPrompt/soundEffect 音频层） | huobao storyboards 表（思想重写） | storyboard schema + bgm 门 |
| 资产先行 + 风格前置统一注入（agent 不写风格词） | huobao stylePresets/image-prompt-tools | style-guide.md 注入纪律 + 阶段 3 |
| AI 素材提示词模式（一致性锚点 3-5 条、空景分层、道具白底三档比例） | shuohao novel-art | director.md §6 |
| 首尾帧双提示词（firstFrame/lastFrame） | Open-Magiviz + huobao（思想重写） | director.md §6（本机无生视频 API，先落 KenBurns 起止构图） |
| 素材资产化 + 引用追踪（manifest） | Open-Magiviz /library（思想重写） | manifest.json 约定 |
| 版本化不覆盖 + 模板复用（模板=配置+素材清单） | OpenCreator + Hypit 变体 | out/<slug>/v<N>/ + pipeline.md §6 |
| 4-agent 分工（改写→提取→分镜→提示词） | huobao Mastra agents | 阶段 1-3 的段落职责划分 |

未整合（原因见 v2.0 报告）：Hypit 64 并行渲染集群；图生视频（无 API）；huobao 提示词原文（NC 许可，仅思想）。
