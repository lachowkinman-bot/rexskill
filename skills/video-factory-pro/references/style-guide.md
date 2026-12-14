# 风格指南（保真蒸馏自 lemo-opuscar STYLE.md 体系，MIT）

## 新增风格 preset 的 11 节模板（写进本文件再实现到工作区的 `src/lib/presets.ts`，即 `<workspace_root>/src/lib/presets.ts`，属工作区前置）

1. **Essence**：一句话说清这个风格是什么、**不是什么**。
2. **Materials & rendering**：画面质感（颗粒/描边/光影规则），QC 里 grain 参数取值。
3. **Colour logic**：调色板（bg/bgAlt/accent/accent2/text/muted 六槽位），配色逻辑而非色值堆砌。
4. **Type & subtitles**：字体族、字重、字幕底样式（透明度/圆角/描边）。
5. **Motion quality**：damping/stiffness/stagger 的"手感"（如瑞士排版=硬朗低阻尼，水墨=高阻尼慢入）。
6. **Camera grammar**：该风格允许的运镜与禁止项（表格式）。
7. **Sound palette**：配乐/音效的质感关键词（填 bgmPrompt/soundEffect 的语汇库）。
8. **Native moves**：该风格特有的画面语法（水墨=晕染扩散，像素=步进闪现）。
9. **Pitfalls**：该风格最容易犯的错（水墨=脏灰叠色，像素=非整数缩放糊边）。
10. **Engine**：需要哪些组件/着色器，性能注意。
11. **Variation space**：同风格下的合法变化维度（换主题不换语法）。

现役 5 preset（工作区 `src/lib/presets.ts`）与转场词：techBlue→wipe、warmLife→fold、inkWash→ink、swiss→cut、pixel→glitch。转场必须媒介原生（禁默认淡入淡出）；随技能打包的 `scripts/check-storyboard.mjs` 的 transition-preset 门按此映射强制校验，新增 preset 时必须同步更新该映射与门禁。

## 风格注入纪律（huobao 模式）

风格只从 preset 读，全片统一；生成式提示词（AI 图/BGM/SFX）由工具**前置拼接**风格描述，模型/agent 不自行发挥风格词，防漂移。

## 红线（lemo DIRECTOR §12）

参考其他作品只学语法：禁拷贝角色设计/旋律/标志性镜头/字体资产。新增 preset 的灵感来源记入 sources.md。
