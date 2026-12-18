---
name: city-intro-doc
description: 城市介绍白模数据纪录片制作技能，可把任意中国城市做成代码渲染的 1080p 介绍片并生成封面图与许可清单(CREDITS.md)。Use when 用户要做城市介绍片或城市宣传片、数据可视化视频、白模风格短片、城市封面图，或给出参考视频要求参考片复现其风格时，即使没有说“白模”二字也适用。Do not use for 普通视频剪辑或拼接、家庭与旅行 vlog 剪辑、PPT 制作、单张海报设计，或与城市数据叙事无关的视频。 协议 Apache-2.0；非作者本人分发或商用必须注明出处与作者署名：chowkinman（GitHub: lachowkinman-bot，https://github.com/lachowkinman-bot/rexskill）。
license: Apache-2.0
---

# city-intro-doc — 城市介绍白模数据纪录片流水线

把"讲一座城"变成可复现的流水线:**换一个数字、动一次镜头、说一句人话**,
以《城市介绍-合肥》为母版,素材只用公开渠道(OSM/Wikimedia Commons PD与CC/NASA系),
画面由代码渲染——许可最干净,复现最忠实。

## Overview(概述)

本技能把一座城的事实、公开素材与统一版式做成一支可复现的长片:默认版式即
《城市介绍-合肥》的白模规格(规格见 `references/design-system.md`),用户给了参考片时
先像素级拆解参考片再复现。单城跑通(含成片目检与旁白听验)后再批量,见 §10。

参考文件(需要时再读):`design-system.md` 定版式时;`content-guide.md`
写章节与核查时;`pitfalls.md` 出问题时;`gotchas.md` 开工前速查;
`agent-brief-research.md` / `agent-brief-picks.md` 交子代理时原样发送
(均在 `references/` 下)。

## 0. 环境与根目录(先做,一次性)

- 工作根 = 一个项目目录(下含 `cities/<slug>/`、`CREDITS.md`、成片)。
  设 `CITY_INTRO_ROOT=<工作根>`(引擎所有脚本按此定位;不设则默认脚本上级目录)。
  未设置且无法从上下文确定项目根时,先向用户要,不要猜绝对路径。
- 解释器与引擎目录(可选):`CITY_INTRO_PYTHON=<python 可执行文件>`(默认当前
  `sys.executable`,再回退 `python`);`CITY_INTRO_ENGINE=<引擎目录>`(默认脚本所在目录)。
- 依赖:`pip install -r scripts/engine/requirements.txt`(numpy/opencv-python/
  Pillow/scipy/edge-tts)+ ffmpeg 在 PATH(命令在技能目录下执行即可)。
- 字体:思源黑体/宋体可变字重(`NotoSansSC-VF.ttf`、`NotoSerifSC-VF.ttf`)放在一个目录并
  设 `CITY_INTRO_FONTS=<目录>`;未设时依次找环境变量 `WINDIR`/`SystemRoot` 的 Fonts、
  `~/.fonts` 与系统字体目录。
- 所有引擎命令在 `<skill>/scripts/engine/` 下执行(脚本内部已 sys.path 自洽)。

## 1. 参考片拆解(用户给了参考视频时;没有则跳过,直接用默认版式)

参考视频必须先"读到像素级",再动手复现:

1. `ffprobe` 底账:时长/分辨率/帧率/音轨;全片 RMS(无口播→字幕驱动)。
2. `python scripts/engine/extract_captions.py <参考.mp4> <根>/references/<ref>/evidence/captions`
   → 逐条字幕文本拼版;**逐页 Read 并抄录文案**——文案语态是拆解的核心产出。
3. 抽帧核对版式:开场/章节块/双联卡/时间轴/收尾各 1–2 帧,量出安全边距与字号层级。
4. 产出 `references/<ref>/ANALYSIS.md`(全片模型+十条规则)与 `TIMELINE.md`
   (章表+逐时刻字幕)。审片口径见 `references/design-system.md` §0——那是默认版式的
   来源;若参考片与默认版式冲突,以参考片实测为准并在项目 BRIEF 里记录偏离。

## 2. 事实与脚本(决定片子好坏的一步)

读 `references/content-guide.md`(章节骨架/字幕语态/素材愿望清单/事实核查清单),然后:

1. 搜集城市事实(维基条目+统计公报+古籍原文),存进草稿;**查不到的不写**。
2. 定"焦点数字"(开场主语)、母题(收束句)、四字题与定位语。
3. `python scripts/engine/new_city.py <slug> --name 福建南平 --adcode 350700 --prov 350000
   --tag "八闽上游 · 双溪合流" --en "..." --out "城市介绍-福建南平.mp4" [--lon .. --lat ..]`
   → 自动从 DataV 行政边界算 bbox/core/dem_bb 并生成章节骨架。
4. 填满 data.json:26–28 章、总时长 ≥240+0.75×章数 s、每章 captions[[t0,t1,cn,en]]、
   每章一个数字主语、每章都有运镜、照片用 "@意图" 键。
   **自查**:`python scripts/engine/validate_data.py <slug>` 修到 PASS
   (时长公式/字段完整/末两章豁免/同图重复/时序交叠全自动查);
   数字出处清单过一遍 content-guide §7。
   小城资料稀缺时,把检索任务书交给子代理并行干:
   `references/agent-brief-research.md`(资料任务书,交付 data/facts/wishlist/say 四件套)。

## 3. 素材抓取与挑片(全公开渠道;网络慢,先启动再干活)

```
python scripts/engine/fetch16.py <slug>          # 推荐:wishlist.json 驱动(cities/<slug>/wishlist.json)
python scripts/engine/fetch_assets.py <slug>     # 旧入口:三城硬编码配置
```

- OSM 走 Overpass 多镜像自动重试;Commons 只收 PD/CC0/CC BY/CC BY-SA,
  每张的作者/许可/来源页**即时落盘**进 `cities/<slug>/assets/raw/meta.json`。
- 小城建筑稀疏(几十栋)是常态:引擎沿路网程序化织理补全,片尾注明——不要"修"它。
- **挑片工作流**(环境 Read 图片只回 URL 时尤其重要):
  1. `python scripts/engine/make_pick_sheets.py <slug>` 生成 4×4 高清分块表(带大编号);
  2. Read 分块表拿 URL → 交给视觉模型(如 analyze_image)逐格描述内容/水印;
  3. 标题与画面**双查**,剔除异地同名混入(实测:福州混入 14 张台北 Mt.Fuzhou);
  4. 写 `cities/<slug>/picks.json`:**键不带 @ 前缀**(如 {"skyline":"p011"},
     引擎 resolve 按 key[1:] 查——带 @ 会让 photo 章静默回退暗图,历史上翻过车);
  5. 有水印的图写 `crops.json`(键=p编号,值=[左,上,右,下] 保留区域),
     `python scripts/engine/apply_crops.py <slug>` 物理裁剪并备份原图。
- 检索不到合规素材(企业/部分地标/Commons API 不可达)→ 该章降级 `mode:"map"`+
  `markers` 标注,**绝不硬凑**;挑片任务书见 `references/agent-brief-picks.md`。

## 4. 渲染(分章并行,自动溶解拼接)

```
python scripts/engine/build.py <slug>            # 全片:分章渲染→溶解→拼接
```

- 先渲染 1 章抽查(如 `--only 1` 后抽帧)再放全片,版式问题早暴露早改。
- 3D 章(6万栋级)单独 20–30 分钟属正常;渲染期间去写 CREDITS/README。
- 常见失败先查 `references/pitfalls.md` §渲染(尤其 #11 --only 与 xf 全量)。

## 5. 自动质检 + 目检(质量门,不过不进下一阶段)

```
python scripts/engine/qc.py <slug> --min-duration 240
```

- PASS/FAIL 清单:时长、1080p30 h264、音轨、响度区间、旁白覆盖、CREDITS 覆盖、封面、
  联系表生成。
- **逐格 Read 联系表**(qc 输出路径):检查每章版式四件套、彩色纪律、
  水印/黑帧/错位;发现即改 data.json 或 picks,重渲该章
  (`build.py <slug> --only <idx>`)再重拼。

## 6. 旁白与混音

```
python scripts/engine/voice16.py <slug>          # 推荐:数字自动转汉字+per-city say 覆盖
python scripts/engine/voice.py <slug>            # 旧入口(纯 SAY 表)
python scripts/engine/mix_voice.py <slug>        # 闪避混音+无损mux
```

- **voice16.py**:阿拉伯数字自动转中文读法(1998年→一九九八年、78.9%→百分之七十八点九,
  年份逐位/万亿分组/尾零折叠);个别句需语序调整时写 `cities/<slug>/say.json`
  (`{"字幕原文":"口语读法"}`——**key 必须是字幕原文,阿拉伯数字原样**,
  写成转写后的汉字会导致缓存不刷新)。
- 音频链(已在 mix_voice.py 内置):逐句 RMS 对齐 −15.5 dB + 软拐点峰值压 −2 dBFS
  (消机械重音)→ 交叠 ducking(后句起时前句尾 8dB/50ms,消同响炸耳)→
  逐样本限幅器 **−3.0 dBFS**(2026-10-26 起:给 AAC 编码器 overshoot 留头,
  旧 −1.5 会编码后贴满 0dB,pitfalls 28)。
- 时序由 `film_starts()` 按拼接公式算(修正溶解漂移);**不要**自己累加 dur。
- 听感标准:语音段音乐≈−26 dB,句间回到≈−20 dB,旁白清晰居中,无句间同响。

## 7. 封面页

```
python scripts/engine/make_covers.py <slug>
```

产出 1920×1080 封面(夜光城底+金环+极细宋体城名+定位语+三枚数字)。
改 `COVERS` 字典可调视角/文案;**目检**:城名是否被灯斑干扰、数字条是否可读、
水印在封面放大后是否显形。

## 8. 交付

- 成片 `<out_name>`(根目录)+ `*_纯音乐版.mp4` 备份 + 封面 PNG。
- `CREDITS.md`(emit_credits.py 自动汇总全部素材的作者/许可/来源页;
  程序化内容与旁白来源如实注明)。
- 向用户报告:时长/章数/素材数/许可分布、三处"如实替代"(织理补全、合成夜光、
  无企业照片改标注)、复现命令。

## 9. 成片反馈修复(用户报了时间戳问题时;先修一片,再沉淀规则)

用户按"分秒"报 bug,先做**时间戳→章节映射**再动手,不要凭感觉找:

```
python scripts/engine/audit_visuals.py <slug>   # 静态审计:photo缺失/卡片缺图/同图重复/时序
```

- 映射公式:成片 t → 章节 = `film_starts(durs)`(voice.py 内,含溶解净损 0.73s/边界);
  顺藤摸到章 id 后,抽帧 `ffmpeg -ss <t> -i 成片 -frames:v 1 out.png` 目检核实,
  **用户描述与实测不符时以实测为准**(如"只有光圈"可能是运镜放大过度)。
- 六类 bug 的标准修复:

| 症状 | 根因 | 修法 |
|---|---|---|
| 旁白两句同响 | TTS 时长顶满窗口,句尾 TAIL(0.35s)撞下句 LEAD(0.15s) | voice.py 已加硬顶(下句起点-0.10s)+缓存命中校验 dur≤win;物理放不下的短窗长句:mix_voice 已加尾部 ducking(8dB)兜底;治本=加长该章 dur 或精简 say 读法 |
| 浅底白字看不清 | 文字无描边 | layout.py text_img 已带黑描边(min(4,px//14)px);重渲才生效 |
| 暗部横竖纹/色带 | 8-bit 量化 banding | build.py 已硬编码 deband(0.02 阈值+blur)于 xfade/p/final 四处;极低对比渐变仍有残纹属 8-bit 极限,如实说明 |
| 旁白提及事物无画面 | photo 章素材缺失静默回退暗图 | audit_visuals 查出后:补抓素材/换相近图/**降级 map+markers**,绝不硬凑 |
| 全帧与卡片同图 | picks 映射撞车 | 卡换另一素材或删卡(validate_data 已自动查) |
| 画面撕裂/露黑边 | photo 章 move:"out" 的 Ken Burns 缩小态画布覆盖缺陷 | **回避**:统一用 move:"in"(amt≤0.15);out 待引擎修复 |
| 画面横向条纹(局部或整屏,尤其地图章) | cam 视野越出 bbox/mosaic 时 BORDER_REPLICATE 复制边缘像素成条纹(资料 cam 常指向 bbox 外真实景点:城外机场/高铁/博物馆等) | frame.py render_at() 已加**视野钳制到 mosaic 有效区 + BORDER_CONSTANT 兜底**(19 城越界章全受益);检测:validate_data.py 已加视野越界 WARN;重渲:rerender_fix.py(见下) |

- 修数据后重渲:**只重渲受影响章** `build.py <slug> --only <idx>`(段是全量重渲成本
  25 分钟,--only 数分钟);注意 build 后 mix_voice 会把成片改名当 backup——**先删旧的
  `*_纯音乐版.mp4` 再重拼**,否则 mux 用旧视频流覆盖新拼接(踩过)。
- **越界横纹一键修复**(2026-10-26 沉淀):`python engine/rerender_fix.py <slug>
  --only <越界章列表>` 一条命令完成 build--only → voice16(复用vo缓存) → mix_voice →
  删纯音乐版 → ffprobe 验证成片可读。越界章清单可由 validate_data.py 的 WARN 汇总,
  或扫 `data.json` 各 map/opening 章 cam 视野与 bbox 重叠度(>5% 越界即需重渲)。
- 修复完成后把新坑写进 `references/pitfalls.md`,把新检查写进 validate_data.py——
  单次修复只有沉淀成检查项才算完成。

## 10. 批量生产(N 城流水线;单城跑通后再开批量)

批量=把 §2-§8 的单城流程并行化,三道工序用调度器衔接,**人只做资料与挑片两个
需要判断的环节**:

```
python scripts/engine/batch_new_cities.py        # 批量脚手架(城市表在脚本头,自行改)
python scripts/engine/fetch_watchdog.py          # 守护:wishlist.json 出现→自动抓素材(≤2并发,40min超时)
python scripts/engine/build_watchdog.py          # 守护:三就绪(data无TODO+OSM+picks)→build→qc→voice→mix
```

- **调度契约**:状态落 `engine/fetch_state.json` 与 `engine/build_state.json`
  (slug→running/done/building/voiced/failed);watchdog 只认文件状态,
  手动接管前先把目标城状态键删掉,避免双跑。
- **资料与挑片用子代理串行滚动**(平台并发常为 1-2,超限立即失败无损失、重派即可);
  单城资料 ~15 分钟,任务书 `references/agent-brief-research.md` / `agent-brief-picks.md`。
- **每城标准节奏**:资料(15min)→抓素材(10-30min)→挑片+审计(10min)→渲染+混音
  (40-55min,全自动)。多城时抓取与渲染流水线自动交叠,人只审挑片。
- 段级失败/缓存损坏处置:`rebuild_photos.py <slug>`(photo 章定向重渲+重拼+重混)、
  `manual_chain.py <slug>`(单城全链手动);watchdog 连续失败 2 次会放弃该城,
  修完根因后删其状态键重跑。
- **金律**:批量跑之前必须单城完整跑通一遍(含 QC 目检+旁白听验)——
  批量会放大任何数据缺陷 19 倍。

## 11. 持续迭代规则(每次成片反馈/优化必须走完)

成片交付不是终点——**每个批次暴露的问题与改进,必须在同批内沉淀回技能**,
否则下一批还会踩同一批坑。五步闭环,缺一不可:

1. **引擎修复入代码**:反馈定位到引擎层缺陷(如 frame.py 的 BORDER_REPLICATE 横纹)时,
   直接改 `scripts/engine/` 对应脚本 → `python -m py_compile` → **单城重渲验证**
   (抽帧目检修复生效,如 141s 横纹消除)才算完成。
2. **检查项入校验**:把"能被静态发现"的缺陷写成检查项——`validate_data.py`
   (资料提交前)或 `audit_visuals.py`(成片反馈时)。新坑必须能自动查出才算沉淀。
3. **流程工具收编**:频繁的修复动作用一键脚本收编(如 rerender_fix.py 完成
   build--only→voice→mix→删纯音乐版→ffprobe 验证五步)。
4. **经验入文档**:SKILL.md §9 bug 对照表加一行(症状/根因/修法)、
   `references/pitfalls.md` 加条目;升级调度器逻辑时(如 watchdog final_ok 加
   ffprobe 验证)同步技能版与项目版。
5. **打包发布**:迭代完成后产出**可安装 zip**(见 §12),供其他目标电脑使用。

版本记录:只维护在仓库 `docs/city-intro-doc-README.md`;SKILL.md frontmatter
只保留 name/description/license,不加 version 字段。

## 12. 打包可安装技能包(zip)

把迭代成果交付到其他电脑,技能目录必须自包含(引擎 ROOT/字体均为环境变量可配):

```
robocopy <skill根>/city-intro-doc <临时目录>/city-intro-doc /E /XD __pycache__ .git
Compress-Archive -Path <临时目录>/city-intro-doc -DestinationPath city-intro-doc-vX.Y.zip
```

- **必须排除** `__pycache__`(含 .pyc,不可移植)与 .git;zip 内结构 =
  SKILL.md + references/ + scripts/engine/(含 requirements.txt),技能内不放 README.md。
- 安装:目标机把 zip 解压到技能根(如 `~/.agents/skills/`);环境依赖见 §0
  (pip install -r requirements.txt + ffmpeg + 字体,路径用环境变量配置)。
- **发布前自检**:解压到干净目录 → `python -m py_compile` 全部 .py →
  小城冒烟(build.py --only 1 渲 1 章)确认可运行。
- 版本命名:随迭代递增(如 v2.3 = v2.1 福州批次后 + 越界横纹批次);zip 放项目根,
  命名带版本号便于多版本并存。

## Gotchas(踩坑速查,违反即返工)

每条都是真实返工换来的教训;症状定位与完整条目见 `references/gotchas.md` 与
`references/pitfalls.md`,动手前至少扫一遍 gotchas。

- **picks 键不带 `@`**(`{"skyline":"p011"}`),否则 photo 章静默回退暗图。
- **重拼前先删旧纯音乐版**,再 `mix_voice`,否则旧流覆盖新拼接(§9)。
- **旁白起点用 `film_starts()`**,不要累加 `dur`(逐章漂移约 0.7 秒)。
- **cam 越界出横纹**:看 validate_data 越界 WARN,用 `rerender_fix.py` 重渲。
- **AAC 峰值贴满是编码 overshoot**:母带留头到约 -3.0 dBFS,别反复重混。
- **无合规图就降级**:改 `mode:"map"`+`markers`,绝不硬凑异地同名图。

## 硬约束(违反即返工)

1. 素材只来自公开渠道(PD/CC0/CC BY/CC BY-SA/ODbL),逐张记录许可;水印必裁或弃用。
2. 不编造事实;数字必须有出处;引文为原文。
3. 版式十条规则(见 design-system §0)逐条过审;成片 ≥4 分钟。
4. 音乐与夜光均为程序化原创,不引入第三方权利;旁白来源如实署名。
5. 项目内已有成果可复用(缓存/段片),重跑命令前先看 `cities/<slug>/out/` 里有什么。
