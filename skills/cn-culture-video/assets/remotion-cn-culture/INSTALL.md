# cn-culture 组件包 · 安装与接线

本目录 7 个文件是 Remotion 渲染端的全部组件源码（与主系列保持同步的快照）：
`theme.ts`（色板/字体/工具）、`parts.tsx`（纸张/HUD/卷轴/字幕/印章/墨团/`ScrollView`）、`pages.tsx`（**8 种页型**：TitleInk/ThemeCard/PaintingPanel/**ScrollPanel**/QuoteScroll/RootList/EndCard + DataGraphic）、`graphics.tsx`（DataGraphic 变体 28 个：bagua/starchart/palaces/sichua/lineage/exam/schools/schoolsmap/caves/beasts/crafts/kilns/glaze/taotie/bronzeware/jade/jadeware/inkmountains/cunfa/jieqi/qihou/solar/kesi/buzi/**huigui**/**shuke**/**xiangzi**/facts）、**`cover.tsx`（成片封面页）**、`CultureVideo.tsx`（时序与音频装配）、`index.tsx`（composition 注册入口）。

> ★ **竖幅素材用 `ScrollPanel`，不要用 `PaintingPanel`**：`PaintingPanel` 是 `object-fit: cover`，
> 1663×2727 的竖幅绣像进 1620×770 宽画框会被裁成只剩腰身（坑 #63）；`ScrollPanel` 用 `contain` 完整显示、两侧露纸色（立轴/书叶版式）。
> ⚠ 新增页型必须**一并改流水线脚本**，否则新页型的图不会被解析/校验：
> `build_timeline.py`（解析图片 + PAD/MIN_DUR）、`check_content.py`（必填字段 + 图注 + 宽高比）、
> `check_consistency.py`（图注作品名检查）、`extract_frames.py`（抽帧）、`gen_script_docs.py`（剧本文档）。

## 安装

```bash
# 0) 已有 create-video 工程（见 references/env-bootstrap.md §2）
STUDIO=<你的 Remotion 工程路径>
mkdir -p $STUDIO/src/cn-culture
cp <技能目录>/assets/remotion-cn-culture/*.{ts,tsx} $STUDIO/src/cn-culture/
```

## 数据接线

- 组件**不内置任何内容**：每支片是一个 `data/<id>.json`（由流水线脚本 `prepare_render.py` 生成并同步素材到 `public/culture-img|audio|bgm|sfx/`）。
- `index.tsx` 静态 import 各 data json 并注册 `Culture-<id>` composition。新增一支片后需要在 index.tsx 加两行（import + DATAS 数组一项）。若尚未生成某 data json，先运行 prepare_render 或临时注释该 import，否则 TS 报 Cannot find module。
- 首帧前确认 `public/culture-fonts/` 有 4 个字体（fetch_fonts.py）、`public/culture-sfx/` 有 3 个音效（whoosh-fast.mp3 / impact-deep-whoosh.mp3 / wind-woosh-throw.mp3；缺失时把 CultureVideo.tsx 顶部 SFX 对应值设为 null 静音降级）。

## 渲染

```bash
cd $STUDIO
npx tsc --noEmit -p tsconfig.json 2>&1 | grep -v "src/wuxia"   # 工程里无关项目的旧报错可忽略
npx remotion render src/cn-culture/index.tsx Culture-<id> <输出.mp4> --concurrency=4
```

- 渲染前先跑技能的 `check_content.py <id>`（0 FAIL 才渲染）；`--concurrency` 按内存调：16GB→4 以内，32GB→6-8（OOM 崩溃就调低重跑，已有分段缓存）。
- **渲染后必须再跑 `qc_frames.py <成片.mp4> content/<id>.json`**（帧级「内容出画布」检查）：竖排多列的错位只在连续渲染下暴露，静帧看着正常（pitfall #21）。
- 首次渲染会下载 headless chrome（需联网，之后离线可渲）。

## 新增 DataGraphic 变体（新题材专属图形页）

1. graphics.tsx 里仿照 `Caves/Beasts/Crafts` 写组件：`GraphicShell` 包底（自动 HUD+字幕），SVG 画图，入场用 ease()；
2. 安全区：中心 cy≈530-570，半径 ≤330；出圈说明文字放节点下方 note；
3. `DataGraphic` 的 switch 加一个 case；src.json 里 `{"type":"DataGraphic","variant":"<新名>"}`。
4. **优先程序化生成**（生产原则）：能用代码参数化复现的视觉（纹理/纹样/釉面/开片/图谱）一律写代码组件，不去凑素材图；参考实现 `Glaze`（六种釉面全部由 PRNG + SVG 生成）与 `Kilns`（窑口朝代轴 + 釉色谱表）。
5. 组件标题/副标题由 `GraphicShell` 画在 top≈130-215，**新组件主体必须从 y≥235 起排**，否则会压住标题。

### 几何底线（写新变体前先看，坑 #48 #49 #50）

| 坑 | 症状 | 做法 |
|---|---|---|
| **径向文字倒置** | 圆盘左下半圈的名字与度数是倒着的（180° 渲染成「。081」） | 角度 θ∈(90°,270°) 时旋转角用 `θ-180`；**度数标注与名称标注用同一套规则** |
| **归一化基准取错端点** | 曲线/填充冲出绘图区，盖住页面标题 | 归一化端点取**数据真实极值**（如圭表影长：冬至最长、夏至最短），不是随手挑一个 |
| **跨首尾的分组** | 分组括号框住整行，把别的组压没了 | 需要成组展示时，按**分组的自然起点**排序（节气按立春 315° 开头），保证每组连续 |
| **黄经→日序换算** | 点跑到坐标轴外（算出负数日序） | `day = 80 + deg×365/360`，超过 365 再回绕，**不要对 deg>180 直接减 360** |

**渲完必须先出静帧目检**（比整片重渲便宜几个数量级）：

```bash
cd <STUDIO>
npx remotion still src/cn-culture/index.tsx Culture-<id> out.png --frame=<帧号>
```

帧号从 `content/<id>.json` 里该页的 `startFrame` 取（静帧取页起点 +120 帧，让入场动画走完）。
6. **竖排多列不要靠 flex 居中**：用 `VerticalText` 的 `anchor="center"`（显式算 left + 夹在安全区）。竖排子项的内在宽度在连续帧增量重排下会失准，整块文字会左移出画布（pitfall #21）。
7. **竖排断列要避标点**：切分走 `splitVertical(text, columns)`（parts.tsx 导出），断点吸附到最近的逗读/句读之后，且任何一列都不以标点开头。引文优先选可断读的短句（pitfall #25）。

### 已有的程序化资产（可直接复用/改写）

| 变体 | 用途 | 依赖 |
|---|---|---|
| `glaze` | 六种釉面样本墙（开片/金丝铁线/兔毫/油滴/乳浊斑/缠枝） | `mulberry32` 确定性 PRNG + `blobPath` |
| `kilns` | 窑口朝代时间轴 + 釉色谱表 | 纯数据 + SVG |
| `taotie` | 饕餮（兽面）纹拆解图 + 雷纹地纹 + 四种地纹小样 | `spiralPath` 方螺旋 + 对称镜像 |
| `bronzeware` | 青铜器型谱（六类用途 × 器型卡片） | 纯数据 + SVG |
| `jade` | 玉料六观（白/青/糖/墨/受沁/冰裂，程序化玉质纹理） | `blobPath` 棉絮与沁斑 + `crackEdges` 冰裂 |
| `jadeware` | 玉器形制谱（五组用途横带） | 纯数据 + SVG |
| `inkmountains` | 五重水墨山峦（远淡近浓）+ 层间云气 + 积墨副脊 + 苔点 | `ridgePoints`/`ridgePath` + `mulberry32` |
| `cunfa` | 六种皴法笔触谱（披麻/斧劈/雨点/折带/卷云/解索） | `mulberry32` + SVG path |

## 封面页（每支成片一张海报）

`cover.tsx` 导出 `Cover`，注册为单帧 composition `Culture-cover-<id>`（1920×1080）：

```bash
npx remotion still src/cn-culture/index.tsx Culture-cover-<id> out/封面/<片名>.png
# 或一次出全套：
python <技能>/scripts/render_covers.py --sheet
```

- 版式：左上系列名 + 主题色墨晕 → 巨字（毛笔）+ 竖排副题 + 红方印 → 片名 + 五章 → 底部信息（时长/章数/解说段数）→ 右侧三张册页配图（取各片 PaintingPanel 首图）。
- **封面文件名必须与成片同名**（`xxx-水墨粉彩.png` ↔ `xxx-水墨粉彩.mp4`）以便配对；`data.title` 里可能有「/」（如 `中国道家/道教`）而成片名没有，**封面显示与文件名都要去掉斜杠**。
- 封面是**静帧**：不能用带淡入动画的组件（frame 0 时 opacity=0 会全空）——用 `delay={-8}` 复用 `Seal`，竖排文字自己写 `writing-mode: vertical-rl`。
- 配图要 `object-fit: cover` 裁切，否则细长手卷会被拉变形。

> **画山形别用包围盒渐变**：`linearGradient` 按整条闭合路径的包围盒分布，山越高包围盒越大、脊线墨越淡，多层叠加会变成一排「暗色透镜」。正解是**半透明墨色平涂叠压**（`fillOpacity` 随远近递进）+ 清晰脊线 + 两三道**平行副脊**（同 seed 偏移）造积墨的层峦感（pitfall #28）。

## 与主系列的同步

主系列工程就是你用 `CN_VIDEO_STUDIO` 指向的 Remotion 工程，其组件目录为 `<STUDIO>/src/cn-culture/`。**在任一侧修改了组件，必须同步拷贝到另一侧**，否则两边渲染风格漂移。同步后跑一支最短的现有片回归确认。

`scripts/sync_skill_snapshot.py --project <工程>/src/cn-culture --skill <技能>/assets/remotion-cn-culture [--write]` 可一键对齐。

## 组件变更记录

| 日期 | 组件 | 变更 | 原因 |
|---|---|---|---|
| 2026-10-26 | `graphics.tsx` | 删除内联分块实现，改 `import { chunkText } from "./theme"`；`<CaptionBar>` 补 `cues={page.captionCues}` | 坑 #40：DataGraphic 页的分块与规范全不一致（45/45 页），且页型从不用 cue → 字幕切换点最大偏 6.39s |
| 2026-10-26 | `theme.ts` | `PageData` 新增可选 `image_credit?: string` | 坑 #39：CC BY 素材入片但片尾没有作者署名 |
| 2026-10-26 | `pages.tsx` | `EndCard` **删掉重复的居中署名行**（与 HUD 右下角署名行在片尾淡入时重叠成乱码，12 支全中）；新增 `image_credit` 行放 `bottom: 62`（与 HUD 署名行错开） | 坑 #42：每支成片最后 2.7 秒底部两行叠成一团 |
| 2026-10-27 | `parts.tsx` / `pages.tsx` / `theme.ts` | 新增 **`ScrollView`** 组件 + **`ScrollPanel`** 页型（`object-fit: contain`，居中留白，仿立轴/书叶）；`PageData` 的 type 联合加 `"ScrollPanel"` | 坑 #63：明清刊本的绣像/书叶几乎全是竖幅，`PaintingPanel` 的 cover 会把它们裁成只剩腰身 |
| 2026-10-27 | `graphics.tsx` | 新增 3 个 DataGraphic 变体：**`huigui`**（四书回数刻度对照）/ **`shuke`**（刻书四道：写样反字→刻版→刷印→装帧）/ **`xiangzi`**（绣像谱：书叶人物线描 + 竖题签） | 第 15 支《中国四大名著》需要「回目 / 刊刻 / 绣像」三处可程序化的图 |

> ⚠ 改完组件后**必须重渲受影响的成片**（`check_consistency.py` 的新鲜度检查会告诉你哪几支过期）——「代码修了、片子没跟上」等于没修（坑 #21 #34）。
