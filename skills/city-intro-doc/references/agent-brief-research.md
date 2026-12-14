# 资料agent任务书 — 城市介绍系列(16城批次)

你是《城市介绍系列》白模数据纪录片的资料员兼编剧。一集 = `cities/<slug>/data.json`(单一事实源)。
本文件是完整规范;照办即可,不要偏离字段格式。

## 0. 必读文件(用 Read,按顺序)

先确认项目根:`$CITY_INTRO_ROOT`(含 `cities/<slug>/`);未设置时向用户要,
不要猜绝对路径。技能自带参考在技能目录 `references/` 下。

1. `$CITY_INTRO_ROOT/references/content-guide.md`(如项目内有副本;否则
   技能目录 `references/content-guide.md`)— 章节骨架/字幕语态/素材愿望清单
2. `$CITY_INTRO_ROOT/cities/nanping/data.json` — 成品范例(27章),所有字段的活样板
   (项目内无此范例时,以技能 `references/content-guide.md` 与本任务书字段表为准)
3. `$CITY_INTRO_ROOT/cities/<slug>/data.json` — TODO骨架(bbox/adcode等已算好)

## 1. 资料收集(WebSearch + WebFetch;中文维基 zh.wikipedia.org 优先,其次英文维基/政府公报)

逐项核实,每个数字记出处(页面标题+URL),**查不到的不写,绝不编造**:
- 得名典故(古籍原文引文,逐字核对)、建制沿革(当时称呼)
- 代表人物(一句话一人)、文脉物产(书院/窑/茶/工艺)
- 山:主峰名称+海拔;水:河流名称+数据(长度/流域/流量)
- 遗产名录(UNESCO/国保,列入年份)、近代大事(开埠/铁路/战役/灾害,措辞克制)
- 交通枢纽、支柱产业(城市天际线之外若企业无合规照片,写 map+markers 章)
- 面积、常住人口(注明口径:七普/2023末等)、GDP(注明年份)
- 政府官方定位语/城市口号(用于收尾)

小城(县/县级市)数据少的处理:用县级统计公报、镇级特色、物产规模、地理数据(河流/山脉)补;
确实没有的章节写成定性章(map/photo,数字用年份或地名数)。

## 2. 改写 data.json

- **26-28 章**,结构对照 content-guide §1 与 nanping 的叙事流:
  白描→得名→早期史→定型→人物→文脉→山→水→遗产→物产细节→近代→交通→生长(3D)→
  产业→大数字面积→大数字人口→…(城市特色章插入)→收束→收尾
- mode 分布(参照 nanping): `opening`×1、`map`×8-10、`photo`×12-14、`model3d`×1(生长章)、
  `contours`×1(山章,大数字=主峰海拔)、`night`×1(收尾)
- 倒数第2章 id=shoushu(收束,mode=model3d 或 map):母题句"两千多年前……今天……"+城市口号;num/sub/suben 留空字符串
- 最后一章 id=ending(收尾,mode=night):num/sub/suben/captions 全留空(版式自带片名);
  **end 字段必填**(骨架已有,替换 TODO):`title`=四字母题(如"山水相依")、`sub`=定位语
  (8字对仗,字间空格)、`en`=英文大写(与封面/收尾一致)、sources 保持原样
  (对照 nanping 最后两章原样)
- 每章字段:
  - `num` 字符串(数字主语,如 "78.9%"、"196"、"2.2万" ) + `sub`(如 "年 · 设郡") + `suben`
  - `name` 2-4字中文章名,`en` 大写英文短语
  - `dur` 6-16(收尾 16-18);sum(dur) **≥ 240+0.75×章数**(写 262-270s 最稳)
  - `captions` 1-3 句 `[t0,t1,cn,en]`:中文每句 **≤33字**(硬上限40);英文一行;
    数字在中文句里用阿拉伯数字(如 "384米"、"78.9%");一处只说一件事
- map 章附加字段(对照 nanping 同 mode 章):
  - `cam`: `[[lon,lat,alt],[lon,lat,alt]]` 起止视角;alt 2000-60000;围绕骨架城中心微调±0.03°,
    真实地标(桥/楼/湖)尽量用检索到的真实经纬度
  - `tick`(朝代/年代牌)、`rings`([lon,lat,r_m,sweep])、`markers`([lon,lat,label,en,side])、
    `routes`(参照 nanping 水章)按需
- photo 章附加字段:
  - `photo`: `"@意图"`(小写英文,自命名,如 @sanfang/@minjiang/@skyline)
  - `move`: "in"|"out"|"pan";`amt`: 0.1-0.25
  - `cards`(可选): `{"archive":{img,cn≤22,en,src},"live":{...}}` 历史卡自动黑白化
- 意图键总目录:覆盖 老城/地标/山水/物产/人物/老照片/天际线,全片 10-20 个不同意图
- 顶层 `series` 改 "<城简称> · <母题词> · 白模复现" 格式;`credit` 保持 nanping 格式换城名;
  **bbox/core/dem_bb/adcode/prov/out_name 禁止修改**

## 3. 交付 4 个文件到 `cities/<slug>/`

1. `data.json` — 改写骨架
2. `facts.md` — 数字出处清单表:`| 数字 | 章节 | 出处 | URL |`(渲染前事实核查用)
3. `wishlist.json` — `{"cats":["Commons英文分类名"...5-8个],"searches":["英文检索词"...12-18个]}`
   检索词覆盖:城市名+skyline、地标英文名、山水、物产、人物 portrait、老照片("<城> 1900")、天际线
4. `say.json` — `{}`(默认空;个别句子数字读法需语序调整时才填 `{"字幕原文":"口语读法"}`)

## 4. 自检到 PASS

```
CITY_INTRO_ROOT=<项目根> ${CITY_INTRO_PYTHON:-python} scripts/engine/validate_data.py <slug>
```

(Windows PowerShell:先 `$env:CITY_INTRO_ROOT="<项目根>"`,再运行同一命令;
`CITY_INTRO_PYTHON` 未设置时用当前 `python`。)
修到 **PASS**(WARN≤3;中文超33字的 WARN 必须清零——拆句或精简)。

## 5. 汇报(≤12行)

章数/总时长/开场焦点数字/母题/口号/3个最有趣事实/出处条数/wishlist检索词数/validate结果。
