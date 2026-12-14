# rexskill

综合技能仓库 / consolidated collection of Claude / Agent Skills.

本仓库包含 **61 个技能**：9 个独立技能 + 52 个餐饮运营技能集合。每个技能都是自包含目录，可直接复制到你的技能目录复用。

## 目录结构

```
rexskill/
├── skills/                          # 9 个独立技能
│   ├── catering-operations-expert/   # 餐饮运营绩效专家
│   ├── city-intro-doc/              # 城市介绍白模数据纪录片流水线
│   ├── cn-culture-video/            # 中国文化水墨粉彩短片流水线
│   ├── financial-statement-preparation/  # 财务报表编制
│   ├── skill-from-masters/          # 用实践专家案例创建技能
│   ├── strategic-consulting-analysis/     # 战略咨询分析
│   ├── talent-inventory-expert/     # 人才盘点
│   ├── video-factory/               # 四工具视频流水线（基础版）
│   └── video-factory-pro/           # 视频流水线 2.0（画面丰富版）
└── 52-restaurant-skills-v4-packages/ # 餐饮运营技能集合（52 个子技能）
    └── <skill-name>/                # 每个子技能同样自包含
```

## 单个技能的结构

```
<skill-name>/
├── SKILL.md          # 必需：frontmatter(name/description/license) + 核心流程
├── references/       # 按需加载的参考资料（一层深度）
├── scripts/          # 确定性任务的可执行脚本（正斜杠路径、明确退出码）
├── assets/           # 输出用的模板/资源（如有）
├── templates/        # 报告/数据模板（如有）
└── evals/            # evals.json（触发/不触发/执行用例）+ fixtures
```

## 安装与复用

1. 复制任意技能目录到你的技能位置：
   - Claude Code：`~/.claude/skills/<skill-name>/`（个人）或项目内 `.claude/skills/<skill-name>/`
   - 其他 Agent Skills 兼容工具：放到其 skills 目录即可
2. 集合中的子技能同样逐个复制，例如：
   `52-restaurant-skills-v4-packages/review-detective/` → `~/.claude/skills/review-detective/`
3. 依赖：Python 3.10+；部分技能的可选依赖（openpyxl / python-docx / python-pptx / ffmpeg / node）见各技能 `SKILL.md`。
4. 缺参数时技能会向你询问（不猜路径）；需要配置的技能提供 `config.json` 模板。

## 评估

每个技能带 `evals/evals.json`：`trigger`（应触发）、`no-trigger`（不应触发）、`execution`（可执行断言）。可用于回归测试你自己的改动。

## 许可证

Apache-2.0，见 `LICENSE`。商用与再分发允许，但必须保留 `NOTICE` 中的署名（Copyright 2026 chowkinman）。捆绑的上游组件遵循其各自许可证，见 `THIRD-PARTY.md`。
