# 素材收集与人工核验（质量的第一道门）

## 目录

- §1 配置化收集（collect_materials.py：检索词技巧、整本逐页渲染、限流与 Met 兜底）
- §1b 多源信源联邦（source_registry.py，第二条并排通道）
- §2 人工核验流程（高发错图模式清单）
- §3 定向补量 / §3b 台北故宫采集器（collect_npm.py）
- §4 台账与 LICENSE-LEDGER / §5 跨主题复用 / §6 挑 BGM（pick_bgm.py）

> 原则：**收集便宜，核验昂贵但必须做**。没有经过联览图人工核验的素材库不允许进 build_timeline。

## 1. 配置化收集（scripts/collect_materials.py）

新主题写一个 `<主题>.themes.json`（样例见脚本 docstring）：12-16 个子目录、每目录 ≤6 张、总 60-90 张/主题。子目录名用中文（直接成为图注素材）。

```bash
# ① 先看计划（不联网）
python scripts/collect_materials.py --config <主题>.themes.json --dry-run
# ② 真收（可重复跑：只补缺口，已在台账的标题不重复下载）
python scripts/collect_materials.py --config <主题>.themes.json
# ③ 只补某几个子目录 / 禁用 Met 兜底
python scripts/collect_materials.py --config <主题>.fill.json --only <主题> --no-met
```

配置文件格式：

```json
{ "cap": 6, "min_width": 900, "thumb_width": 1280, "sleep": 2.2, "out": "assets/reference",
  "themes": { "<主题id>": [ { "query": "检索词", "subdir": "子目录名", "met": "Met 兜底词 或 null" } ] } }
```

- `thumb_width` **默认 1280**：1920 极易触发 Commons 429（坑 #3）；
- `min_width` 900：太小的图进不了 1620×770 的画框；
- 脚本**自带全局节流**（两次 API 调用最小间隔 3s）与**网络层重试**（`Errno 2` / `IncompleteRead` 会退避重试，坑 #45）；
- 每个子目录完成就落台账（坑 #19），中断最多丢当前子目录；
- **`--dry-run` 是必须的**：先看计划再联网，能省掉大量无效请求。

**检索词技巧**（血泪经验）：
- **中文词常常一击即中**：`鹿王本生`、`山海经`、`天工开物`、`早春图`、`耕织图` ——古籍/书画/壁画类首选中文；
- **繁简体结果差别很大**：实测「耕织图」命中 4400px 的焦秉贞御制本，「耕織圖」繁体只命中 768×603 的缩略图。**先试简体**；
- 英文词适合器物与遗址：`ritual bronze Shang`、`Ming porcelain Jingdezhen`、`Yumen Pass`；
- 人物类先想画像来源：`Wu Daozi Confucius`、`Imperial Encyclopaedia <名>`（古今图书集成版画，PD 现成）；
- 大坑：**同名异物**。中文地名/人名重名极多（刑天→行天宮、精卫→汪精卫、昆仑→汽车品牌、敦煌飞天→香港展馆），收集后必须核验；
- 大坑二：**异国题材**。Commons 全文检索不认「中国」这个限定词——英文农业词会命中**夏威夷稻米磨坊**，英文雪景词会命中**美国沙丘**，节气词会命中**日本浮世绘**。核验时把「异国来源」单列一类检查项（坑 #51）；
- 有 Commons Category 的主题用 `list=categorymembers&cmtitle=Category:X` 整类抓最快（比全文搜索准）。
- ★ **`intitle:` 不能与 OR 组合**（坑 #65）：`srsearch=intitle:(A OR B)` → **0 命中**；只有纯全文 `(A OR B)` 可用。
  「标题命中量」必须**每个词单独查再相加**。
- ★ **探针词按「书名」选会系统性低估整类题材**（坑 #67）：Commons 的文件按**类别名/通称**命名——
  书法类文件叫《書法》《法帖》《王羲之》，不叫《自敘帖》。实测同一主题：按书名探针 15 → 按类别名探针 2226。
  **定探针要覆盖：书名 + 类别名 + 通称 + 技法/形制 + 来源/机构**，探针数固定，别只试书名。

**整本刊本的逐页渲染（明清题材必备）**：
明清刊本的**零散单幅 jpg 普遍只有 300–900px 宽**（过不了 min_width=900），
而**整本 djvu/pdf 的逐页渲染有 ≈960×1353**（坑 #64）。端点规律：

```
…/<file>.djvu/page<N>-<W>px-<file>.jpg
```

取法：先 `action=query&prop=imageinfo&iiprop=url&iiurlwidth=960` 拿第 1 页 thumburl，
再把 `page1-` 替换成 `pageN-`（pdf 同样适用）。配套实现在项目侧 `scripts/source_registry.py`
的 `page_image_urls()` / `collect_pages()`（技能包不自带该脚本，项目侧有才可用），配置里加 `"pages": true` 即可。

**限流纪律**：thumb_width=1280（1920 极易 429）、下载间隔 2.2s、429 指数退避 25s×n 已内置；一轮跑完想补量，歇几分钟再跑第二轮（同一配置重跑只补缺口）。

**Met 兜底**：搜索走 `v1.1/search`（旧 `v1/search` 已于 2026-10-01 下线）；对象详情走 `v1/objects/<id>`——**不能加 `.json` 后缀**（加了返回 400「could not parse objectID」）。
**Met 全文检索会命中画作**：`q=` 找的是标题/描述，"jade mountain" 会匹配画名 "Mountain"。兜底词务必带材质与工艺限定（如 "jade bi disc China"），并在收后人工核验中重点排查画作/星盘/二维码等同名异物（见 pitfall #22）。

## 1b. 多源信源联邦（`scripts/source_registry.py`）

Commons + Met 两个源不够用时的**并排第二条通道**：注册表 + 适配器 + 许可判定 + 采集落盘，
**与 `collect_materials.py` 共用同一份台账**（字段格式逐字一致，见坑 #62）。
★ `source_registry.py` 是**项目侧脚本，技能包不自带**：项目根没有这份脚本时别照抄下面的命令，
改走 `collect_materials.py` 主通道（坑 #44：文档命令必须先验证脚本存在）。

```bash
# 自检：哪些源在本机可达（端点 + robots 口径一起报）
python scripts/source_registry.py --probe
# 单源检索（不落盘），看许可字段与分辨率
python scripts/source_registry.py --search cma --query "Chinese calligraphy" --limit 5
# 配置化采集（与 collect_materials.py 同形，只多一个 source 字段）
python scripts/source_registry.py --collect <主题>.sources.json --dry-run
python scripts/source_registry.py --collect <主题>.sources.json
```

- **免注册可达 9 源**：Commons / Met(v1.1) / Cleveland Open Access / Europeana(`api2demo`) /
  Rijksmuseum(OAI-PMH) / Internet Archive / BHL(**仅 OAI**) / NASA / LibriVox。
- **需注册 key 故跳过**：Smithsonian / NYPL / Freesound / Jamendo。
- **robots 硬约束**：Openverse 的 `/v1/images/`、`/v1/audio/` 被 `User-agent: *` 禁 →
  **只作线索发现，不下载**；BHL 的 API/search/pageimage/download 被禁 → **只走 `/oai`**（图像转 archive.org）。
- **落盘规则必须与旧采集器一致**：台账 `file` = **项目根相对路径**、文件名按子目录已有张数**续号**
  （`{子目录}_{已有+1:02d}.jpg`，已存在就顺延）→ 两个采集器交替跑**不会互相覆盖**。
- **CMYK 四通道 JPEG 会让模型会话直接崩**（坑 #55）→ 采集时用 Pillow 判 `Image.mode` 转 RGB，无 Pillow 则剔除。
- 完整的信源清单、许可字段位置、限流与检索经验见**项目侧** `docs/06-信源清单.md`；
  **选题排序**用固定五维尺子（`scripts/score_topics.py` + `topic_rubric.json`，
  口径与回溯校验见项目侧 `docs/07-选题评估维度.md`）。

## 2. 人工核验流程（每主题约 10 分钟，跳过必出事故）

```bash
# ① 联览图（需 cv2）
python <技能>/scripts/contact_sheet.py assets/reference/<主题> out/质检/<主题>/_qc_<主题>_sheet.jpg

# ② 台账标题逐条核对（比联览图更快定位"它到底是什么"）
python -c "import json;[print(r['file'],'|',r['title'][:70]) for r in map(json.loads,open('assets/reference/_metadata.jsonl',encoding='utf-8')) if r.get('theme')=='<主题>']"

# ③ 素材体检（宽高比 / 尺寸 / 台账一致 / 标题与目录题材是否对得上）
python <技能>/scripts/qc_assets.py <主题>
```

用看图工具打开联览图逐格看 + 对照台账标题。**高发错图模式清单**（见到即删）：
1. 同名异物（§1 所列）；
2. **异国来源**（坑 #51）——夏威夷/美国/日本/德国的图进了中国题材。节气、历法、十二月令这类**东亚共享题材**尤其要查：本系列口径是**只收中国来源**，日/韩来源一律剔除并在台账注明；
3. 现代游客照/民宿照/村镇实拍混进历史主题；
4. **拼图商品照**（标题含 "pcs 璀璨敦煌系列" 这类——画面对但布满拼图纹理，上片即穿帮）；
5. 透明 PNG 转 JPG 的**黑底图**；
6. 地图/国旗/徽章/邮票（脚本 TITLE_BLOCK 兜底，仍会有漏网）；
7. 现代数字画风的"古风插画"（无法确认许可或风格违和）——古典题材优先选版画/拓片/公版扫描；**现代数字信息图**（黑底、3D 地球、发光字体）同样出局——它既违和又常与自绘的程序化图形重复；
8. **图注与画面对不上**：旁白里点名的物件（年历图／青团／饺子）与画面里的东西不是一回事（坑 #52）→ 对不上就**改旁白**，别改图注糊弄。

删除动作：删 jpg → **同步删台账条目**（用 `audit_license.py --sync` 自动对齐，别手改 jsonl）→ **先备份台账**再动（`audit_license.py --sync` 会自动备份，事故史见 pitfall-fixes.md #1）。
★ `rm -- "<路径>"` 一次可带多个目标，但**必须独占一条命令**（本地安全策略，见 windows-notes.md §9）。

★ **目录名 ≠ 内容**：子目录名只是检索意图，Commons 搜"画家名+题材"会返回所有提到该画家的作品——**清人仿作、同时代他人作品、外国静物都会混进来**。所以第 ② 步必须**逐张读标题**，不能只看画面"像不像"。
★ **手卷整卷缩略图是细条**（宽高比可达 20:1）：要"手卷感"用 Commons 的局部放大段（`…-detail.jpg` / `…(Start).jpg` / `…(End).jpg` / `…(Bridge).jpg`），`qc_assets.py` 与 `check_content.py` 都会按宽高比拦截。

## 3. 定向补量

核验后必然出现空子目录。先列出缺口：
```bash
python -c "import glob,os;[print(t,s) for t in os.listdir('assets/reference') if os.path.isdir('assets/reference/'+t) for s in os.listdir('assets/reference/'+t) if os.path.isdir('assets/reference/'+t+'/'+s) and not glob.glob('assets/reference/'+t+'/'+s+'/*.jpg')]"
```
三种补法（按优先级）：
1. 换更可靠的中文查询词再跑一轮；
2. Commons Category 整类抓取；
3. 已知公版名件直接按 `File:文件名` 精确取（api action=query&titles=File:X&prop=imageinfo）——最准，适合标志性文物（如《鹿王本生故事畫》6496px PD）。

★ **重收前先 `audit_license.py --sync`**：采集脚本按 `title` 去重，旧台账里的标题会把 Commons 结果全部跳过；不先清台账，重收会一路"收不到"。
★ **重收要拿掉 `met` 兜底**：兜底只在 Commons 不足时触发，而那正是检索词质量最差的时刻；且 Met 全文检索会直接命中西洋画作（pitfall #24）。宁可子目录空着，也不要西洋画进片。

## 3b. 台北故宫（scripts/collect_npm.py）

台北故宫是书画类最大的公版池（分类计数：繪畫 16697 / 法書 5763 / 陶瓷器 24201 / 玉器 12327 / 銅器 6236 …合计 108670）。

```bash
python <技能>/scripts/collect_npm.py --probe          # 可达性诊断（先跑这个）
python <技能>/scripts/collect_npm.py --config themes.json --proxy <本机代理 host:port>
```

- 主数据源：官方 Open Data JSON（`odapi.npm.gov.tw/data/open/api/v1/digitalCollection/<category>.json`），详情页/IIIF 兜底；
- 许可分档：**100 万像素 = CC0 免署名**；**600 万像素 = CC BY 4.0 需署名**（`<品名>。國立故宮博物院，臺北，CC BY 4.0 @ www.npm.gov.tw`）；
- ⚠️ **可达性**：`odapi` 与 `digitalarchive` 主机常被 Cloudflare WAF 拦（握手超时 / 403 JS 挑战），`data.gov.tw` 可达但只托管指向 odapi 的链接、不含图档本体。**本机被拦时先 `--probe` 确认，再决定换网络 / 配 `--proxy` / 改走 Commons+Met**，不要反复重试。
- 离线自测：`python <技能>/scripts/test_collect_npm.py`（关键词过滤 / 层级选图 / 许可与署名串 / 落盘 / 台账字段），不联网也能验代码正确性。

## 4. 台账（_metadata.jsonl）与 LICENSE-LEDGER.md

- 每行：file/theme/subdir/query/title/url/page/license/artist/source。file 字段统一 `assets/reference/...` 前缀相对路径；
- 主题目录名 = 主题 id；子目录名可中文；
- 交付前更新 LICENSE-LEDGER.md：新 BGM 行、图片来源说明、水印/错图处理记录——**诚实记录**（宁可"来源不可考"，不得编造 URL）。
- ★ **证据强度要分档**（坑 #38）：台账的 `license` 字段有两种写法——**文件级**（具体许可 + `artist` + `url`，可逐条回溯）与**批次级**（`PD / CC0 / CC BY（收集时经 collect 脚本许可过滤核验）` 这种聚合声明，只能证明**采集时**过滤过）。`audit_license.py` 会分档输出——**别把「审计绿」读成「每张都逐文件验过」**。
- ★ **没有 `title` 字段 = 题材相符检查对整支无效**（坑 #38）：台账事故后批量重建的条目往往只剩 `file/license/note/source/subdir`，`qc_assets.py` 会显式 WARN——此时只能靠**人工核图**，机器判不了。
- ★ **CC BY 必须片内署名**（坑 #39）：`audit_license.py` 只判许可类型，**不管署名有没有履行**。成片用到的文件级 CC BY 图，作者名 + 许可标识要写进**片尾 EndCard 页**的 `image_credit`；`check_attribution.py` 负责核对。台账里**有 `artist` ≠ 片里有署名**。

## 5. 跨主题复用

素材按主题目录存放但**允许跨主题引用**（如做"古代天文"可直接复用 dunhuang/星图甲 的敦煌星图）。复用时在 src.json 里写对方主题路径，成片注脚仍由组件统一标注公版来源。

## 6. 挑 BGM（scripts/pick_bgm.py）

**别盲试曲名。** incompetech 的直链 `.../mp3-royaltyfree/<曲名>.mp3` 对不存在的名字一律 404（实测 26 个候选里 20 个 404），而目录页 `music.html` 是 JS 壳、grep 不到曲名。唯一可靠的入口是机器可读全量目录：

```
incompetech.com/music/royalty-free/pieces.json      # 1443 首
#   title / filename / length / bpm / instruments / feel / description
```

```bash
python scripts/pick_bgm.py --season --top 15                # 偏「时序/节气」：柔和、笛箫弦乐、2-5.5 分钟
python scripts/pick_bgm.py --download "Ripples"              # 下载 + ffprobe 校验时长与大小
```

- **已用曲自动排除**：从项目 `content/*.src.json` 的 `music_credit` 解析曲名（不靠手维护表，坑 #32 同型）；
- 下载后**必须 ffprobe 校验**（3329B = 错误页）；文件名统一 `km-<曲名小写>.mp3`；
- 署名格式固定：`Music: "<曲名>" by <作者> (incompetech.com) — CC BY 4.0`，必须同时进 HUD 底行与片尾；
- 片长可短于片长（组件 loop 播放），但建议 ≥90s，否则循环感明显。
