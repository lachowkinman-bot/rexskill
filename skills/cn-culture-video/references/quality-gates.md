# 质量门（完整版，交付前逐门核对）

> 何时读：Step 7 质检与交付时。SKILL.md 只留门的总表，本文件是每道门的判据与出处（坑号见 pitfall-fixes.md）。
> 机器可判的门一次跑完：`scripts/run_gates.py`（`--quick` 跳过耗时素材体检）。
> 失败分级：**阻塞** = 本片问题，退出码 1 必修；**历史遗留** = 已交付冻结旧片
> （`assets/reference/_legacy_films.json` 登记）的既有问题，如实显示但不阻塞新片；
> 素材体检分入库门（库里 FAIL）与交付门（FAIL 图真进了成片才阻塞）。

1. `env_probe.py` 0 FAIL（WARN 评估放行）。
2. 素材联览图**人工**核验完成：错图已删、台账已同步，动台账前先备份（坑 #1）。
3. `qc_assets.py <主题>` 0 FAIL。**扫到 0 张判 FAIL**，不算通过（坑 #36）；
   该主题台账无 `title` 字段时「题材相符」检查无效，脚本显式 WARN，别当已核过（坑 #38）。
4. 旁白总时长 325–335s（速率口径：含标点 ≈4.15 字/秒，坑 #18）。
5. `check_content.py <id>` 0 FAIL（映射落空 / #N 越界 / 重复用图 / 缺 mp3 / 引文超长 /
   静态排版超长 / 素材宽高比）。
6. `qc_check.py` 通过：成片 390–425s（系列规格 6:30–7:05，可 `--min-sec/--max-sec` 覆盖）、
   1920×1080@30、h264+aac；黑帧/静音真检测，滤镜不支持会明写「跳过」——看到跳过就不算查过（坑 #37）。
7. `qc_frames.py <成片.mp4> content/<id>.json` 通过：每页抽 2 帧查出画布/压字幕区。
   **必须查成片不查静帧**（竖排错位只在连续渲染暴露，坑 #21）。
8. `extract_frames.py` 抽 10–14 帧目检：字幕不压正文、图形不出安全区、图注与图相符、
   无错图黑帧、片尾含 BGM credit。**必须抽到片尾最后一刻**（最后 2–3 秒，坑 #42）。
9. 音画名三者一致：图注、字幕、语音里的作品名与数字一致；改文案后确认音频真换过
   （看 `make_narration.py` 的「重合成」日志，坑 #29）。
10. 字幕与语音同步：抽 2–3 帧核对（时刻取 `content/<id>.json` 里 `captionCues[].start`）。
    无 `captionCues` ≠ 没重合成，先查渲染输入那份 json，再依次排：(a) 旁白没重合成；
    (b) cue 没落盘；(c) `build_timeline.py` 没重跑；(d) 渲染用 data json 没同步（`prepare_render.py`）。（坑 #41）
11. 分块一致性 + 接线审计：`scripts/test_chunk_consistency.py`——`theme.ts` 的 `chunkText`
    与 `make_narration.py` 的 `chunk_text` 逐字同规则；除 `theme.ts` 外不得有第二套分块；
    每个 `<CaptionBar>` 必须透传 `cues=`。语料 <10 条直接报错，不许兜底样例冒充（坑 #33 #40）。
12. `scripts/check_consistency.py` 0 FAIL：(a) mp3.sha1 vs 文案哈希（坑 #29）、
    (b) cue 文本 vs `chunkText(narration)`（坑 #33）、(c) 数观值 vs 口播数字（坑 #23）、
    (d) 图注作品名 vs 旁白；另加成片新鲜度（成片早于组件/data json = 用旧组件渲的，坑 #21）。
13. 封面齐备：`qc_covers.py` 通过——配对、1920×1080、非纯色、新鲜度（封面不早于该片 data json）。
    改过 data json 必须重渲封面（坑 #37 #38）。
14. 署名已履行：`check_attribution.py` 通过。文件级 CC BY 图须在片尾 EndCard 页级
    `image_credit` 写**作者名 + 许可标识**（独立一行、与 HUD 署名错开，坑 #42 #69；
    顶层写会被 `build_timeline.py` 丢掉）；BGM 的 `music_credit` 必须带许可标识。
    **许可审计绿 ≠ 署名已履行**（坑 #38 #39）。暂缓补署名走显式例外登记，不静默放过。
15. 修复发布 = 改代码 + **重渲受影响旧片**：用第 12 条的新鲜度检查确认；
    「代码修了、片子没跟上」是本系列最大的坑群来源（坑 #21 #34）。
16. 台账诚实：宁可标「来源不可考」，不得编造 URL。
17. 制作前预检：`scripts/preflight_design.py`——`selftest` → `quotes --src content/<id>.src.json`
    （引文竖排断列预演，坑 #70）→ `colors --cand "#XXXXXX"`（与已占色比 Δmax/ΔH/ΔL，坑 #68）。
    这两条是闸门查不出来的盲区，必须在写文案/选色时就跑。
18. 归档与登记：`organize_out.py` 归档（**不覆盖同名成片**，重渲前先删旧片，见 windows-notes.md §9b）；
    交付登记四处：README 表格、LICENSE-LEDGER.md、剧本分镜文档、（若在主系列）项目记忆状态行。
