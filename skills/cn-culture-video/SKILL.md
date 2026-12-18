---
name: cn-culture-video
description: Produces Chinese-culture ink-and-pastel promo videos from public-domain material using Remotion, edge-tts narration and CC BY BGM. Use when the user asks for 中国文化短片、水墨粉彩、公版素材、Remotion 宣传片、选题评估 or 字幕时序 work — e.g. making a Dunhuang, Shanhaijing or heritage short, picking the next series topic, collecting or verifying PD assets, or fixing captions, covers and environment setup. Not applicable to ordinary video editing or effects packaging, vertical social-media clips, or commercial productions that require non-PD copyrighted material. 协议 Apache-2.0；非作者本人分发或商用必须注明出处与作者署名：chowkinman（GitHub: lachowkinman-bot，https://github.com/lachowkinman-bot/rexskill）。
license: Apache-2.0
---

# 水墨粉彩文化短片流水线（cn-culture-video）

> 版本 3.8 —— 完整版本史在技能包之外的 `docs/cn-culture-video-CHANGELOG.md`（仓库级文档，不随技能包分发）。
> 跨机器可移植：脚本靠环境变量定位，无硬编码机器路径；缺参数就问用户，不要猜路径。

## 概述

为「中国文化系列」用程序化合成制作 1920×1080@30、6:30–7:05 的水墨粉彩宣传短片：
公版素材（PD/CC0/CC BY）+ Remotion 组件 + edge-tts 旁白 + CC BY BGM。
**不适用**：普通剪辑/特效包装、竖屏或方屏社媒切片、需要非公版素材的商业片。

环境变量约定（全部脚本共用）：

| 变量 | 含义 | 缺省 |
|---|---|---|
| `CN_VIDEO_ROOT` | 内容项目根（含 `content/`、`assets/`） | `./`（或从脚本位置反推项目根，脚本各自实现） |
| `CN_VIDEO_STUDIO` | Remotion 工程根（含 `package.json`、`src/cn-culture/`） | 无默认值；缺失时先问用户要工程路径 |
| `CN_VIDEO_FFMPEG` / `CN_VIDEO_FFPROBE` | 系统 ffmpeg/ffprobe 完整路径 | PATH → Remotion 内置 compositor |
| `CN_VIDEO_PYTHON` | 跑联览图/抽帧等脚本的解释器 | `python`；仅当 cv2 只装在某个 venv 里时，才设为那个 venv 的解释器全路径 |

## 生产原则（不可协商）

1. **成片优先代码制作。** 程序化组件（Remotion/SVG/Canvas：巨字卡、印章、数字卡、
   专属 DataGraphic 变体、程序化纹样/釉面/皴法）> 可复用公版图（真实物证）> 人工排版字。
   每支片至少新增 1 个程序化图形资产并同步进 `assets/remotion-cn-culture/` 快照。
2. **每轮成片必须回流。** 跑完一支片：新坑进 `references/pitfall-fixes.md`（症状→根因→修复）；
   有效方案固化进脚本/组件；`references/style-spec.md` 补参数；快照同步（`scripts/sync_skill_snapshot.py`）；
   新片若新增素材子目录，只往项目 `assets/reference/_qa_registry.json`（数据文件）加条目，不改脚本表（坑 #32）。
   回流未完成的片子不算交付。

## 第 0 步：环境自举

```bash
python scripts/env_probe.py        # 0 FAIL 才开工，WARN 评估放行
python scripts/env_probe.py --help # 只看用法（不跑探测）
```

在项目根运行，或先设 `CN_VIDEO_ROOT` / `CN_VIDEO_STUDIO`（写法见 `references/env-bootstrap.md`）。
从零搭建（Node/Python/ffmpeg/字体/Remotion 工程）读 `references/env-bootstrap.md`；
已有工程缺组件时，把 `assets/remotion-cn-culture/` 的文件拷进 `<STUDIO>/src/cn-culture/`，
接线见该目录的 INSTALL.md。

★ **脚本默认跑项目侧那份**（`<项目根>/scripts/*.py`），别拿技能包副本当项目根（坑 #47）；
确需用技能版时先设 `CN_VIDEO_ROOT=<项目根>`。
★ **联览图/抽帧要用带 cv2 的解释器**：主解释器常没装 cv2 → 把它设为 `CN_VIDEO_PYTHON`
（`CN_VIDEO_PYTHON` 未设时默认 `python`），再用它跑 `contact_sheet.py` / `extract_frames.py`；
也可直接给主解释器 `python -m pip install opencv-python`。

## 流水线（每支片，核心决策；细节在所列 reference 里）

| 步 | 产出 | 怎么做（脚本在 `scripts/`，用法看各自 `--help`/docstring） | 细节读 |
|---|---|---|---|
| 1 选题定案 | 四要素 + 五章 | 先查 `references/series-catalog.md` 已占色/已做片/已用巨字；候选主题用固定五维尺子排序：`scripts/score_topics.py --config <topics.json>`（`--config` 必填，缺配置先问用户；量级 <40 硬淘汰）。选色跑 `scripts/preflight_design.py colors --cand "#XXXXXX"`——撞色闸门只比 hex 完全相等，近色会静默通过（坑 #68） | `references/topic-scoring.md`、`references/series-catalog.md` §8 |
| 1b 挑 BGM | 新曲（不与已用重复） | `scripts/pick_bgm.py --season` 按乐器/情绪/时长筛（曲库无「琵琶/古筝」词，中国风用 Lute/Recorder/Flute 标注）；`--download "<曲名>"` 下载并 ffprobe 校验 | `references/material-sources.md` §6 |
| 2 素材收集+核验 | `assets/reference/<主题>/` + 台账 | `scripts/collect_materials.py --config <主题>.themes.json --dry-run` 先看计划 → 真收；Commons/Met 不够时的多源通道见 material-sources §1b；明清题材走整本 djvu/pdf 逐页渲染；然后 `audit_license.py` → `qc_assets.py` → `check_attribution.py` → `contact_sheet.py` 联览图人工核验 → `verify_assets.py` | `references/material-sources.md` |
| 3 剧本 | `content/<id>.src.json` | 按 `references/style-spec.md` 页型写；`scripts/narration_stats.py` 核字数/时长，`scripts/trim_narration.py` 修旁白。页型按素材形态：竖幅 → `ScrollPanel`（contain 立轴），横幅 → `PaintingPanel`（cover，坑 #63）。引文写完跑 `scripts/preflight_design.py quotes --src content/<id>.src.json` 预演断列（坑 #25 #70） | `references/style-spec.md` |
| 4 旁白 | `assets/narration/<id>/` + durations + `<pageId>.cues.json` | `scripts/make_narration.py <id>`：文案哈希守卫（改词自动重合成）；抓 edge-tts 词级时间戳生成字幕时序 cue（坑 #31 #29） | `references/style-spec.md` §2 |
| 5 时间轴 | `content/<id>.json` | `scripts/make_beatgrid.py`（可选）→ `scripts/build_timeline.py` → `scripts/prepare_render.py <id>`（**带 id**，不带参数会重刷全部主题） | `references/style-spec.md` |
| 5b 预检 | 0 FAIL 放行 | `scripts/check_content.py <id>`（映射落空/缺 mp3/引文超长/宽高比等） | `references/quality-gates.md` |
| 6 渲染 | `out/成片/<中文名>-水墨粉彩.mp4` | 注册 composition 后：**先删旧成片**（`scripts/organize_out.py` 不覆盖同名文件）→ `npx remotion render … Culture-<id>` → `scripts/organize_out.py` 归档 | `assets/remotion-cn-culture/INSTALL.md` |
| 6b 封面 | `out/封面/<同名>.png` | `scripts/render_covers.py`（与成片同名配对）；改过 data json 必须重渲封面 | INSTALL.md |
| 7 QC+交付 | 通过的成片 + 四处登记 | 别手动逐个跑闸门：`scripts/run_gates.py` 一次跑完机器可判的门并出总表 | `references/quality-gates.md` |

失败必须分级（`run_gates.py` 已内置）：**阻塞** = 本片问题，退出码 1 必修；
**历史遗留** = 已交付冻结旧片（`assets/reference/_legacy_films.json` 登记）的既有问题，不阻塞新片；
素材体检另分入库门与交付门（FAIL 图真进了成片才阻塞交付）。

## 关键数字

- 旁白：zh-CN-XiaoxiaoNeural，rate **-8%**，≈**4.15 字/秒**（含标点），全片 **325–335 秒**，口播数字用汉字。
- 成片：1920×1080@30fps，**390–425 秒**；约 33 页（含 5 个呼吸页）；5 章。
- 素材：12–16 子目录 × ≤6 张，收 60–90 张，人工核验后留 45–60 张；thumb_width 1280、间隔 2.2s。
- 引文 ≤27 字；数观正好 4 项且数字可查证；巨字卡字号按字数 430/330/260。
- 安全区：字幕 y≥926 禁入正文；图形中心 cy 530–570、半径 ≤330；引文列长 ≤9；古画框 bottom=190。
- 页型：横幅/近方形古画 → `PaintingPanel`；**竖幅 → `ScrollPanel`**（不裁切）。

## 质量门（全部通过才算交付）

交付前逐门核对 `references/quality-gates.md`（18 道门的判据与坑号出处）；要点：
`env_probe` 0 FAIL → 素材联览图人工核验 → `qc_assets`/`check_content` 0 FAIL →
旁白时长达标 → `qc_check`（时长/规格/黑帧静音真检测）→ `qc_frames` 查成片 →
抽帧目检抽到片尾最后一刻 → 音画名三者一致 → 字幕时序同步 →
`test_chunk_consistency` + `check_consistency` 0 FAIL（含成片新鲜度）→
`qc_covers` 封面齐备 → `check_attribution` 署名履行 → 修复后重渲受影响旧片 →
台账诚实（宁可「来源不可考」，不得编造）→ `organize_out` 归档 + 四处登记。

Windows 平台坑集中，动手前扫一眼 `references/windows-notes.md`（GBK 花屏、PowerShell 引号、
`rm --` 可恢复删除独占一条命令、Remotion 精简 ffmpeg 要换系统 ffmpeg 等）。

## Gotchas（真实失败 → 根因 → 修法；完整 70 条见 references/pitfall-fixes.md）

- **闸门静默失效**：指错根就「0 FAIL」通过、扫到 0 张也算通过 → 根路径运行时解析 + 自检 + 反向验证（#36 #38）。
- **代码修了、片子没跟上**：改组件后不重渲旧片，缺陷留在成片里 → 用 `check_consistency` 新鲜度兜底（#21 #34）。
- **字幕整页均分**：无 cue 时退回均分与语音错位 → edge-tts 词级时间戳驱动 `captionCues`；无 cue 先查渲染输入 json，别先怪旁白（#31 #41）。
- **竖幅被裁成腰身**：`PaintingPanel` 的 cover 裁竖图 → 竖幅走 `ScrollPanel`（#63）。
- **撞色只比 hex 相等**：近色静默通过 → 选色跑 `preflight_design.py colors` 看 Δmax/ΔH/ΔL（#68）。
- **许可绿 ≠ 署名履行**：CC BY 图必须片尾页级 `image_credit` 写作者+许可，审计只看类型（#39 #69）。
- **同名异物/异国图混入**：中文器物名命中西洋画作、夏威夷/日本图 → 逐子目录读标题核验，只收中国来源（#22 #51）。
- **归档不覆盖同名片**：重渲不删旧片会把上一版当成品交付 → 先删旧片再 `organize_out`（windows-notes §9b）。
- **文档命令脚本没实现**：写进文档的命令必须先跑一遍再写（#44）。

列表之外的坑 → `references/pitfall-fixes.md` 开头的「五步排查法」，修完按症状→根因→修复回填。

## References（何时读哪份；均一层深度，细节不要回灌本文件）

| 文件 | 何时读 |
|---|---|
| `references/style-spec.md` | 写剧本/选页型/定安全区与节奏参数时 |
| `references/material-sources.md` | 收集素材、多源通道、人工核验、台账与 BGM 规范时 |
| `references/series-catalog.md` | 开新片前查已占色/巨字/变体/BGM 与待做清单、选题排序时 |
| `references/topic-scoring.md` | 跑 `score_topics.py`、改探针或改量尺时 |
| `references/quality-gates.md` | Step 5b 预检与 Step 7 交付逐门核对时 |
| `references/pitfall-fixes.md` | 遇到任何坑、按五步排查法定位时 |
| `references/windows-notes.md` | 在 Windows/PowerShell 上操作、删除、切目录、调 ffmpeg 时 |
| `references/env-bootstrap.md` | 新电脑从零搭建环境/工程/字体时 |
| `references/eval-report.md` | 查看或复跑双盲 eval 方法与结论时 |
| `assets/remotion-cn-culture/INSTALL.md` | 装组件、接线、新增 DataGraphic 变体、渲封面时 |
| `scripts/score_topics.py` + `evals/fixtures/synthetic_topics.json` | 离线验证五维尺子与硬门槛（合成数据，勿混真实项目数据） |

## 迭代本技能（维护者读）

- 新坑先追加 `references/pitfall-fixes.md`，再决定固化进脚本——经验先落文档再进代码。
- 改 Remotion 组件后同步 `assets/remotion-cn-culture/` 快照，两边渲染不能风格漂移。
- 改脚本保持零硬编码机器路径（新路径一律走上面四个环境变量）；写进文档的命令先跑一遍（坑 #44）。
- 改 `style-spec.md` 安全区/节奏参数属破坏性变更：用一支老片回归重渲对比后再合入。
- 版本史维护在技能包之外的 `docs/cn-culture-video-CHANGELOG.md`；本文件顶部只留当前版本一行。
