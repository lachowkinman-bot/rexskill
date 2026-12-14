# video-factory 冲突矩阵

本流水线与其他已安装视频技能职责重叠的部分必须由本技能独占。冲突来源：HyperFrames 自带完整渲染管线与其路由层（`hyperframes` 技能会把请求改路由到 embedded-captions / slideshow / general-video 等子工作流），ElevenLabs 与 HyperFrames 各有一条 TTS 通道，Remotion 官方与 HyperFrames 各有一套字幕方案。

## 职责独占表

| 职责 | 本流水线唯一通道 | 被排除的并行方案 |
|---|---|---|
| 选题→脚本→分镜 | HyperFrames 技能的拆解方法（纯文档产物） | — |
| TTS 配音 | Edge TTS 晓晓（默认，免 Key）；用户明确要求时走 ElevenLabs with_timestamps | media-use 的 voice 通道、hyperframes tts 主路（仅离线兜底） |
| 字幕 | remotion-captions（@remotion/captions + BasicCaptions） | embedded-captions（HyperFrames 抠图字幕）、ffmpeg 压字幕 |
| 渲染 | Remotion `npx remotion render`，仅一次 | hyperframes render/preview/studio、两段式渲染（先无字幕再压字幕） |
| 媒体素材（BGM/SFX/图） | 用户提供的素材 + Remotion 内组合 | media-use 的 resolve 动词 |

## 禁止调用清单（video-factory 执行期间）

- **Skill 工具调用任何技能**——子技能指令一律 Read 文件获得（这是防冲突的关键机制：Skill 工具加载的技能会各自接管流程）。
- `hyperframes render|preview|studio|check|lint`、hyperframes HTML 工程创建——HyperFrames 仅用于"想"。
- `embedded-captions`、`media-use`、`general-video`、`video-editing`、`video-shotcraft`、`remotion-video-creation`、`music-to-video`、`slideshow`、`faceless-explainer`、`product-launch-video`、`talking-head-recut`、`pr-to-video`、`remotion-to-hyperframes` 的独立执行。
- remotion-dev 官方技能（remotion-create/remotion-render/remotion-best-practices/remotion-multimedia，按名称在 `<skills_root>/<name>/SKILL.md` 解析）**允许 Read 文件取规则**，但不得由它们接管入口流程。

## 触发优先级

- 用户输入 `/video-factory` 或描述视频制作意图 → 本技能接管全程。
- 用户明确只要单项工件（如"只要字幕文件""只要配音"）→ 不启动本技能的完整成片流水线；只交付该工件（或说明先做完整视频再提取），不切换到其他视频技能。
- 用户明确点名要用其他技能（如"用 embedded-captions 做"）→ 尊重用户，本技能让位并提示该技能与流水线的产物不互通。
