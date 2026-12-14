# video-factory-pro 流水线操作细节

## 目录

- [§1 阶段 1 · beat flow 脚本格式](#1-阶段-1--beat-flow-脚本格式scriptmd)
- [§2 阶段 2 · storyboard.json schema](#2-阶段-2--storyboardjson-schema三层分镜与-check-storyboardmjs-的门一一对应)
- [§3 阶段 3 · 素材路由与资产化](#3-阶段-3--素材路由与资产化)
- [§4 阶段 5 · 词锚定 + 节拍动效](#4-阶段-5--词锚定--节拍动效组件用法)
- [§5 阶段 6 · QC 门禁与版本化](#5-阶段-6--qc-门禁与版本化)
- [§6 模板复用](#6-模板复用可选进阶)

前置：先运行 `node scripts/preflight.mjs`，按 SKILL.md 的 Configuration 解析 `workspace_root`（环境变量 `VIDEO_STUDIO_ROOT`）；`<slug>` 为选题短横线小写标识。字幕/配音命令沿用同级技能 `video-factory` 的 pipeline（按配置解析为 `<skills_root>/video-factory/references/pipeline.md` §2），本文件只写 2.0 增量。渲染组件（工作区 `src/lib/`、`src/components/vis/`）是工作区前置而非本技能打包件，缺失时按 preflight 提示向用户索要工作区路径。

## §1 阶段 1 · beat flow 脚本格式（script.md）

```markdown
# 口播 · <slug>（节奏：8 角色覆盖 hook→close）
## 拍 1 [动作|hook] （2.5s）冷开场钩子：黑屏+粒子汇聚
## 拍 2 [台词|setup] anchorWords: 增长, 红利 （约 4s）
2025 年最大的红利，是普通人也能量产内容。
## 拍 3 [动作|build] （2.5s）数据冲击：条形图生长
...
```

- 台词拍：单句 ≤35 字，时长 = 字数 ÷ 4.5 秒；动作拍固定按 2.5 秒/拍。
- 全片节拍覆盖检查：hook/setup/build/accent/turn/payoff/breather/close 尽量各就其位（30s 内短视频允许合并，但 hook 与 payoff 必须存在）。
- `anchorWords`：该句中可以触发画面切换/图表生长/高亮的 1-3 个词。

## §2 阶段 2 · storyboard.json schema（三层分镜，与 check-storyboard.mjs 的门一一对应）

```json
{
  "slug": "demo-pro",
  "preset": "techBlue",
  "bpm": 96,
  "fps": 30,
  "bgmPrompt": "minimal electronic, 96 bpm, ...（音频层，必填）",
  "sections": [
    {
      "sectionId": "sec01",
      "purpose": "hook",
      "cuts": [
        {
          "cutId": "c0101",
          "beats": [1, 1],
          "durationSec": 3.0,
          "shotType": "特写", "angle": "平视", "movement": "Push In", "atmosphere": "科技感/冷调",
          "composition": { "lens": "35mm 深景深", "cameraPosition": "正面居中", "composition": "中心构图", "eyeline": "直视观众", "focus": "标题", "stability": "stable" },
          "visualSource": "code",
          "visual": "NoiseGradient+ParticleField 底，主标题 spring 落定，节拍脉冲",
          "anchorWords": ["红利"],
          "narration": "红利来了",
          "transition": "wipe",
          "captionKeywords": ["红利"],
          "soundEffect": "soft riser"
        }
      ]
    }
  ]
}
```

- `purpose` ∈ 节奏 8 角色（hook/setup/build/accent/turn/payoff/breather/close），hook 与 payoff 必在。
- `beats` 认领节拍（配 beats.json 的 actionBeats/dialogueSeconds 做连续性 + ±15% 对账）；`beats.json` 缺失则相关门 SKIP（明示，不静默），加 `--strict-beats` 时改为 FAIL。beats.json 的 canonical 形状：`{"totalBeats": 4, "dialogueSeconds": 8, "actionBeats": 2}`，期望总时长 = dialogueSeconds + actionBeats×2.5；也接受 beats 数组或 dialogueBeats+actionBeats 的总拍数写法。每个 cut 的 `beats:[起,止]` 是闭区间，1..totalBeats 每拍恰好被一个 cut 认领。
- `visualSource`：`asset`（用户素材/AI 生图，走 KenBurns）| `ai-image` | `code`（vis 组件库）。
- `transition` 用 preset 原生语法：techBlue→wipe、warmLife→fold、inkWash→ink、swiss→cut、pixel→glitch；禁止 fade 等默认转场。门禁按本映射逐 cut 校验全片统一。
- `narration` 非空时必须给 `anchorWords`，且台词折算秒（汉字÷4.5 + 其他非空白÷15）≤ durationSec；readability 门再要求 durationSec ≥ max(1.8, 台词折算秒+1.5)。
- 产出后运行（在技能目录执行，脚本随技能打包）：`node scripts/check-storyboard.mjs <workspace_root>/projects/<slug>/storyboard.json --beats <workspace_root>/projects/<slug>/beats.json` —— 全门通过（exit 0）才进阶段 3，任一 FAIL（exit 2）先修分镜。默认会在 storyboard 同目录追加 `.gates.jsonl` 审计行。
- 基准参照（随技能打包的合成夹具，不依赖工作区）：`evals/fixtures/valid/` 应 exit 0、`evals/fixtures/invalid/` 应 exit 2，`node scripts/selftest.mjs` 一并验证。工作区的 `projects/pro-smoke/` 若存在仍是同类参照，但不是门禁的前置。

## §3 阶段 3 · 素材路由与资产化

- **A 用户素材**：拷入 `public/assets/<slug>/`，规范命名 `shot-<sectionId><cutNo>.<ext>`。
- **B AI 生图（可选，需 key）**：检测 `OPENAI_API_KEY`/`GEMINI_API_KEY`/`FAL_KEY`。提示词模式（源自 shuohao/huobao）：
  - 一致性锚点：每场景写 3-5 个具体可画细节（材质/光照/时段/色调），全片复用同一组锚点句。
  - 空景：只写环境不写人物名（"清晨厨房，逆光，蒸汽"），人物层另行生成。
  - 道具：纯白底 + 比例短语（"占画面 1/3"），便于抠图叠加。
  - 生成图统一 16:9 ≥1280px，落 assets 目录并登记 manifest。
- **C 纯代码视觉（默认）**：直接用工作区 `<workspace_root>/src/components/vis/` 组件组合，零模型调用；该目录是工作区前置，preflight 会核查，缺失时向用户索要工作区路径，不要回退到纯色块。
- **manifest.json**（引用追踪）：`{"assets":[{"file":"shot-sec0101.png","source":"user|ai-openai|ffmpeg-placeholder","usedBy":["c0101"]}]}`，交付时可报告未引用素材。

## §4 阶段 5 · 词锚定 + 节拍动效（组件用法）

下列 import 相对路径是工作区项目内的写法（`./lib/`、`./components/vis/` 位于 `<workspace_root>/src/`），属于工作区前置；本技能只打包确定性门禁脚本，不打包这些渲染组件。

```tsx
import { getPreset } from "./lib/presets";
import { useBeatPulse } from "./lib/beat";
import { useKeywordActive, useKeywordProgress } from "./lib/anchors";
import { KenBurns } from "./components/vis/KenBurns";
import { BarChart } from "./components/vis/InfoChart";

const preset = getPreset("techBlue");
// 说到"增长"时条形图生长（词级时间戳驱动）：
const progress = useKeywordProgress(captions, "增长");
<BarChart preset={preset} data={...} progress={progress} />
// 标题节拍脉冲（BPM 与 BGM 一致）：
<div style={{ transform: `scale(${useBeatPulse(96, 0.05)})` }} />
// 用户图片素材做 B-roll 底层：
<KenBurns src="assets/demo-pro/shot-sec0101.png" dir="in" />
```

- 确定性渲染：组件内禁止 `Date.now()`/`Math.random()`；需要随机用 `ParticleField` 同款种子 PRNG 模式。
- 版式规则：preset 之外的颜色不得出现；每 cut 至少一个视觉层（素材层/图形层/数据层三选一以上）。

## §5 阶段 6 · QC 门禁与版本化

```bash
npx remotion render <Slug> out/<slug>/v1/<slug>.mp4
node scripts/qc.mjs <workspace_root>/out/<slug>/v1/<slug>.mp4 --out-dir <workspace_root>/out/<slug>/v1/
```

qc.mjs 随技能打包，需要 ffmpeg 在 PATH 或 `FFMPEG_PATH`/`FFPROBE_PATH` 已设置（preflight 的 ffmpeg 检查）；exit 0 放行，exit 2 先修复再递增版本重渲。

- 门禁：无 >0.5s 黑帧；响度 -14 LUFS ±3（无音轨跳过）；拼图审片图生成。
- 可读性硬规则：单条字幕停留须 ≥ max(1.8s, 汉字÷4.5+其他非空白÷15+1.5秒)（短句合并到同段；与 readability 门的定义一致）。
- `.gates.jsonl` 追加记录；失败修复后按 `v2/ v3/` 递增重渲，不覆盖旧版（A/B 对比用）。
- 人工终检：Read 拼图 `<slug>-sheet.jpg`，检查版式/字幕/素材是否按分镜落位。

## §6 模板复用（可选进阶）

效果好的成片可反提为模板：`templates/<模板名>/template.json`（preset、bpm、节拍结构、cut 版式描述、素材清单）+ 引用的组件清单；下次同类型选题先套模板只重产内容层（源自 OpenCreator 模板画廊 + Hypit 变体复用）。
