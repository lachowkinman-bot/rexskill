# 质量门清单（保真蒸馏 + 本地实现对照）

原则（shuohao）：门是**确定性脚本断言**，不是模型自觉；缺上游数据记 SKIP，绝不静默通过；每次校验追加 `.gates.jsonl`（run 行 + fail 行），复盘看哪道门最常响。`scripts/check-storyboard.mjs`、`scripts/qc.mjs`、`scripts/selftest.mjs`、`scripts/preflight.mjs` 随本技能打包（原创实现，见 sources.md 的打包审计），不需要工作区即可运行门禁；渲染组件与对标拉片脚本仍是工作区前置，由 preflight 核查。

## §1 分镜阶段门（`scripts/check-storyboard.mjs`，阶段 2 产出后必须全绿）

| 门 id | 断言 | 来源 |
|---|---|---|
| top | slug/preset/bpm/fps 齐备，preset ∈ 已知 5 种 | shuohao schema 门 |
| bgm | 顶层 bgmPrompt ≥8 字 | huobao 音频层 |
| roles-known / hook-present / payoff-present | purpose ∈ 节奏 8 角色；hook 与 payoff 必在 | reelbench §5 |
| beat-claim | 每拍恰好被一个 cut 认领、连续无洞（缺 beats.json → SKIP） | shuohao 门 |
| cut-duration | 每 cut 2-5s | shuohao |
| segment-cap | 每段 ≤15s | shuohao/huobao（8-15s） |
| duration-reconcile | Σcuts vs 台词秒+动作拍×2.5 偏差 ≤15% | shuohao tolerance |
| shot-quartet | shotType/angle/movement/atmosphere 齐备 | huobao 四件套 |
| composition-6 | 构图 6 字段全填 | shuohao |
| visual-source | visualSource ∈ asset/ai-image/code 且 visual ≥8 字 | 本地（素材路由） |
| transition-preset | transition 必须是 preset 原生语法 | lemo §8 |
| anchor-when-narration | 有台词必有 anchorWords | Hypit 词锚定 |
| narration-fits | 台词折算秒 ≤ cut 时长 | shuohao |
| readability | durationSec ≥ max(1.8, 汉字÷4.5+其他非空白÷15+1.5)（有台词时） | lemo readcheck.mjs |
| caption-keywords | 每 cut 有高亮关键词 | 本地 |

运行（技能目录内执行）：`node scripts/check-storyboard.mjs <workspace_root>/projects/<slug>/storyboard.json --beats <workspace_root>/projects/<slug>/beats.json`（全绿 exit 0，失败 exit 2，用法/IO 错误 exit 1；日志默认追加在 storyboard 同目录的 `.gates.jsonl`，`--no-log` 可关；缺 beats.json 时 beat-claim 与 duration-reconcile 记 SKIP，加 `--strict-beats` 改 FAIL）。beats.json 形状与认领规则见 pipeline.md §2。
自检：`node scripts/selftest.mjs` —— 打包的合成夹具 `evals/fixtures/valid/` 必须 exit 0、`evals/fixtures/invalid/` 必须 exit 2，并覆盖 qc 缺输入与 preflight 两条路径；工作区的 `projects/pro-smoke/` 若存在仍可作同类参照，但不是自检前置。

## §2 渲染后门（打包的 `scripts/qc.mjs`，阶段 6 必跑）

运行：`node scripts/qc.mjs <workspace_root>/out/<slug>/v<N>/<slug>.mp4 --out-dir <workspace_root>/out/<slug>/v<N>/`。需要 ffmpeg（PATH 或 `FFMPEG_PATH`）；ffprobe 可选，缺失时回退解析 ffmpeg 的输入信息。exit 0 放行，exit 2 为门禁失败或前置缺失，exit 1 为用法/IO 错误。

- blackdetect：无 >0.5s 黑帧（`blackdetect=d=0.5:pix_th=0.10`）。
- loudness：`loudnorm=print_format=json` 测 input_i，目标 -14 LUFS ±3（lemo 判定带 [-15,-13]）；无音轨时 SKIP 不算失败；超标用两遍 loudnorm `I=-14:TP=-1.2:LRA=11` 重混。
- contact sheet：均匀 12 帧 4x3 拼图，人工终检版式/字幕/素材落位。
- 产物：`qc.json` + `.gates.jsonl` 追加；失败修复后按 `out/<slug>/v<N+1>/` 重渲，不覆盖。

## §3 逐镜抽查（可选，lemo still.mjs 思路）

关键动作帧条：对关键 cut 以 0.2s 间隔抽帧平铺（`npx remotion still <Comp> out/<slug>/f<N>.png --frame=<n>` + ffmpeg tile），检查动效跟随与构图。

## §4 对标拉片（可选阶段，机制源自 reelbench video-shots，Apache-2.0）

该拉片脚本**未随技能打包**，属于工作区前置：`<workspace_root>/scripts/analyze-shots.mjs`，由 `node scripts/preflight.mjs` 核查。缺失时不要编造量测结果，告知用户需要安装/拷贝该工作区脚本或提供 `workspace_root`。给标杆视频 → `-shots.json`（代码量测：切点/时长/运动量中位数；模型判断字段 size/camera/rhythm 由 agent 补判并标注）+ 12 宫格拉片联系表。等价的 ffmpeg 量测参数（改写自上述来源的功能性参数，登记见 sources.md 打包审计）：
- 切点：`ffmpeg -i in.mp4 -an -vf "scale=320:-2,select='gt(scene,0.3)',metadata=print:file=<cuts>" -f null -`（暗片阈值 0.15）
- 运动曲线：`fps=5,scale=64:36,tblend=all_mode=difference,signalstats,metadata=print:file=<track>`（0.2s/点 YAVG）
- 运镜复核（模型判断后回验）：camera 属强运动档但区间运动中位数 <1.5 → 拦截 motionTooStill；镜长 <1s 跳过复核；单向拦截（只拦"声称动实测≈0"，不拦"声称 static 实测高"——主体运动本身会抬帧差）。
- 碎片并刀：切点距上一边界 <0.3s 并入前镜；边界门：手改 start 必须落在切点 ±0.1s 内。
- 拉片映射进分镜：把标杆的节奏角色序列与镜长分布对照 storyboard 的 sections（hook 位置/payoff 前是否有 setup/build/flatRun）。

## §5 TTS 回转写校验（可选增强，lemo asr_check）

配音生成后用 faster-whisper 回转写，字符相似度 ≥0.92 通过；`lines.json` 可加 `asr` 字段覆盖专有名词/数字读法。本机 Edge TTS 已有词级时间戳兜底对齐，此项用于高要求交付。
