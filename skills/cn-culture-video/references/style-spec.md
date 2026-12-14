# 风格规范：水墨粉彩文化短片（不可破坏的底线）

## 目录

- §1 src.json 结构 / §2 页型与内容规范（含旁白与字幕时序） / §3 安全区
- §4 主题色库 / §5 BGM 与节拍 / §6 视觉实现优先级 / §7 版权红线 / §8 片尾版式底线

> 成片 = 1920×1080@30fps，宣纸底 #E3DFD2 + 主题色，泼墨片头 / 词根列表 / 古画 Ken Burns / 竖排引文 / 数字事实卡 / 回纹角饰 HUD / 卷轴横扫章节转场 / 折扇片尾。视觉语言由 `assets/remotion-cn-culture/` 共享组件保证——**新题材永远不要另写页面组件，只允许新增 DataGraphic 变体**。

## 1. src.json 结构

顶层：`id / title / theme / bgm / music_credit / pages[]`。theme 字段：

```json
{
  "primary": "#9C4A2F",   // 主题色（深色，避开已用色；决定整片气质）
  "soft": "#7C9A8A",      // 主色↔纸色的中间调（accent 同值）
  "seal": "万象敦煌",      // 四字印章，全片复现
  "giant": "煌",           // 片头 420px 毛笔巨字（单字）
  "series": "中国文化",
  "subtitle": "敦煌 · 壁画",
  "chapterLabel": ["第壹章","第贰章","第叁章","第肆章","第伍章"]
}
```

页面序列模板（约 30 页 → 7 分钟）：
`TitleInk`（旁白30-40字）→ `RootList` 序章 6 项 → `DataGraphic variant=facts`「数观」→ ×5 章：`ThemeCard`（章节字卡，narration 必须空串）+ 2-4 内容页 → `EndCard`（35 字左右收束）。

## 2. 页型与内容规范

| 页型 | 字段 | 规范 |
|---|---|---|
| TitleInk | narration | 2 句开场，含一个巨量数字对比，30-40 字 |
| RootList | title/sub/items | 5-6 项；label ≤4 字（竖排 44px），note ≤14 字 |
| ThemeCard | chapter/char/sub | char 3 字=430px / 4 字=330px / ≥5 字=260px（组件自动分档）；sub 竖排 ≤10 字 |
| PaintingPanel | images/caption/narration | 1-2 图；两图 caption 用「甲 · 乙」自动拆分；narration 60-75 字；图注必须与图相符 |
| **ScrollPanel**（立轴/书叶版式） | images/caption/narration | 同 PaintingPanel，但**图用 contain 完整显示、两侧露纸色**。★ **素材是竖幅（绣像/书叶/立轴）时必须用它**——PaintingPanel 用 cover，1663×2727 的竖幅会被裁成只剩腰身（pitfall #63）。老片没有该页型，新片按需选用 |
| QuoteScroll | quote/source/narration | 引文 ≤27 字（竖排 3 列内，列长 9 组件控制）；必须公版古籍；narration ≤70 字含阐释 |
| DataGraphic | variant/title/sub/items/narration | facts：4 项 value/unit/label/note，数字必须可查证 |
| EndCard | narration | 收束呼应片头，35 字左右 |

**旁白**（edge-tts 晓晓 zh-CN-XiaoxiaoNeural，rate -8%）：
- 速率 ≈ **4.15 字/秒**；全片旁白目标 **325-335 秒**（≈1350 字）→ 成片 6:30-7:05。
- 页间 PAD 由 build_timeline.py 决定（PaintingPanel +2.8s / QuoteScroll +2.8s / facts +3.4s / RootList +2.2s / ThemeCard 2.6s / EndCard 12s / 章末呼吸 1.3s）。
- 数字口播用汉字（"四万五千平方米"），TTS 读阿拉伯数字不可控。
- **字幕时序由真实语音驱动**：`make_narration.py` 合成时抓 edge-tts 的 WordBoundary 词级时间戳，算出每个字幕块的真实起止落盘 `<pageId>.cues.json`；`build_timeline.py` 带进 `captionCues`；`CaptionBar` 按 cue 取字。**绝不要按「整页时长 ÷ 块数」均分**——那会让字幕与语音错位、字幕跳着走（pitfall #31）。`theme.ts` 的 `chunkText` 与 `make_narration.py` 的 `chunk_text` 必须同规则。
- 成片前核对每页 narration 时长（durations.json），单页 >25s 说明太长要修剪。

## 3. 安全区（任何新变体/改动都要遵守）

- 字幕条为无底色双层描边浮层（CaptionBar zIndex40），**字幕区 y≥926 不得进正文**；
- 图形页中心 cy≈530-570，节点分布半径 ≤330，节点文字超出圆外时放 note（17px，INK2 色）；
- 引文列长 ≤9 字；古画框 bottom=190；HUD 底行（credit）自动渲染，勿遮挡。
- **竖排多列必须显式定位**：引文等竖排块一律用 `VerticalText` 的 `anchor="center"`（按列数算 left + 夹在安全区内），**不得靠 flex 居中**——竖排子项的内在宽度在连续帧增量重排下会失准，整块文字会左移出画布（pitfall #21）。新增竖排组件同理。
- **竖排断列必须避标点**：竖排切分走 `splitVertical(text, columns)`（parts.tsx），断点吸附到最近的逗读/句读之后、且任何一列都不以标点开头。**引文文案优先选可断读的短句**（≤2 列、每列 6-9 字），不要把多个分句硬塞进一列（pitfall #25）。
- **素材宽高比**：进 `PaintingPanel` 的图宽高比不得 >8:1（手卷整卷缩略图是 1280×51 这类细条，会缩成一条线或被 cover 裁糊）；要"手卷感"用 Commons 的局部放大段（`…-detail.jpg` / `…(Start).jpg` / `…(End).jpg`）。`check_content.py` 渲染前拦截（pitfall #27）。
- **竖幅素材优先走整本逐页渲染**：明清刊本的零散单幅 jpg 常只有 300–900px 宽（过不了 min_width=900），整本 djvu/pdf 的逐页渲染才有 ≈960×1353（pitfall #64）；端点规律 `…/<file>.djvu/page<N>-<W>px-<file>.jpg`。
- **程序化图形的几何底线**（新增变体时照抄，坑 #48 #49 #50）：
  - **径向文字按象限翻转**：角度 θ 落在 (90°,270°) 时旋转角用 `θ-180`，否则左下半圈的名字与度数是**倒着**的（180° 会渲染成「。081」）。度数标注与名称标注必须用同一套规则。
  - **归一化基准取实际极值**：曲线的最大/最小端点按数据真实极值定（圭表影长是**冬至最长、夏至最短**，不是春分），基准取错会让归一化值 >1、填充色冲出绘图区盖住标题。
  - **成组展示时排序基准要让组连续**：按单一字段排序会把"跨首尾"的一组截断（春包含 315° 的立春与 0° 的春分），分组区间会框住整行；应按**分组的自然起点**排序（节气按立春 315° 开头）。
  - **新变体先出静帧目检再渲整片**：`npx remotion still src/cn-culture/index.tsx Culture-<id> out.png --frame=<帧号>`。静帧一次就能抓出上述三类几何错误，成本远低于整片重渲。
  - 圆盘类变体的**最外半径 ≤330**（节气候盘 R_LABEL=308，文字径向占 ±22），外圈文字不得越过 y=926 字幕区。

## 4. 主题色库（已占用 13 色，新片不得复用）

黛青 #2F4B55 · 紫檀 #5B3A6E · 朱砂 #B33A2B · 赭金 #9A6B2F · 墨灰 #3B3234 · 敦煌土红 #9C4A2F · 苍绿 #2E5648 · 靛青 #2C4E72 · 天青 #3E7484 · 铜绿 #3F6B5C · 青玉 #6F7F8C · 赭石深褐 #6B5B3E · **艾绿 #4F6B3A（二十四节气）**

（对应 13 支已交付成片；完整目录见 **series-catalog.md**。⚠ `check_content.py` 的撞色闸门现已**从项目 `content/*.json` 运行时推导**已占色，不靠这张表——手维护的表必然过期，坑 #32。）

选色方法：从该主题的器物/颜料色取深色（瓷器→天青、青铜→铜绿、漆器→剔红），primary 保持低明度高饱和的传统色；soft = primary 与 PAPER #E3DFD2 的插值中间调；粉彩阶一律用 `hexLerp(primary, PAPER, 0.1~0.3)` 生成，不写死色值。

## 5. BGM 与节拍

- 只用 CC BY 4.0（incompetech / PeriTune）或 CC0 曲目；曲长可短于片长（组件 loop 播放）；`music_credit` 格式固定：`Music: "<曲名>" by <作者> (<来源>) — CC BY 4.0`，会自动进 HUD 与片尾署名。
- 每片生成 `ref-analysis/beatgrid-<id>.json`（make_beatgrid.py，librosa）；章节卡伸缩吸附节拍 tol=0.30s；beatgrid 只覆盖单曲循环内，循环外吸附自然退化，可接受。

## 6. 视觉实现优先级（代码优先）

新片做画面时按此顺序选型，**越靠前越优先**：

1. **程序化组件**：巨字卡、印章、词根列表、数字事实卡、专属 DataGraphic 变体，以及程序化纹样/釉面/开片/水波等参数化纹理——全部用 Remotion + SVG/Canvas 代码生成。
2. **公版素材图**：只用于代码无法复现的真实物证（器物原貌、书画原迹、遗址实景、老照片）。
3. **人工排版**：仅限字幕与片尾署名。

判据：能用矢量/参数化复现的一律复现（省素材、风格统一、便于换色）；实拍器物细节永远优先用真图。每支片至少新增 1 个程序化图形资产，并同步 `assets/remotion-cn-culture/` 快照。

## 7. 版权红线

- 图片仅收 Wikimedia Commons PD/CC0/CC BY（脚本自动过滤 NC/ND/Fair use）+ Met Open Access CC0；
- **北京故宫"名画记"高清扫描有版权，禁用**；现代博物馆实拍只用馆方标注 CC0 的官方图；
- 引文文本必须公版（作者逝世 ≥70 年或古代典籍）；解说词原创；
- 台账 `_metadata.jsonl` + LICENSE-LEDGER.md 必须与磁盘实况一致——**宁可标注"来源不可考"，不得编造 URL**；
- ★ **CC BY 素材必须片内署名**：成片用到的文件级 CC BY 图，作者名 + 许可标识写进**片尾 EndCard 页**的 `image_credit`（独立一行，`bottom: 62`，**不要并进 HUD 署名**——HUD 那行每页都有且是单行满宽；两行必须错开，否则片尾淡入时叠成一团，坑 #42）。BGM 的 `music_credit` 走 HUD 与片尾。**许可类型合规 ≠ 署名已履行**（坑 #39）。

## 8. 片尾（EndCard）版式底线

- 折扇 + 左侧竖排系列名 + 红方印 + 底部署名；
- **署名只画一次**：统一由 HUD 呈现（右下角，每页都有）。⚠ 别在 EndCard 里再画一条居中署名——两条的淡入都挂在 `attrOp` 上，会在片尾最后 2-3 秒**叠成一团**（坑 #42）；
- ⚠ `useVideoConfig()` 在 `<Sequence>` 内返回的是**该 Sequence 的 `durationInFrames`**（不是整片）——页内淡入动画要按**本页时长**算（坑 #42）；
- 抽帧目检**必须抽到片尾最后一刻**（最后 2-3 秒），片尾类缺陷只在那几秒出现。
