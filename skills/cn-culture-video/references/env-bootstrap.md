# 环境自举：任意新电脑从零到可渲染

## 目录

- §0 安装与核心约定（环境变量） / §1 基础依赖 / §2 Remotion 工程 / §3 字体
- §4 内容项目根 / §5 自检 / §6 已知平台差异

> 目标：任何一台 Windows/Mac 电脑，按本文走完 §1-§5 后 `python scripts/env_probe.py` 全部 PASS，即可产出与原系列同等质量的成片。

## 0. 安装与核心约定

**安装**：把本技能目录整体放到技能发现目录之一即算装好：

| 平台 | 路径 |
|---|---|
| Windows | `%USERPROFILE%\.agents\skills\cn-culture-video\` |
| macOS / Linux | `~/.agents/skills/cn-culture-video/` |
| 仅某项目 | `<项目>/.agents/skills/cn-culture-video/` |

**核心约定**：本技能脚本**不硬编码任何机器路径**，靠三个环境变量定位：

- `CN_VIDEO_ROOT` — 内容项目根（content/、assets/ 所在目录；缺省=当前工作目录）
- `CN_VIDEO_STUDIO` — Remotion 工程根（含 package.json、src/cn-culture/、public/）
- `CN_VIDEO_FFMPEG` / `CN_VIDEO_FFPROBE` — 可选，缺省按 PATH → Remotion 内置 compositor 顺序探测
- `CN_VIDEO_PYTHON` — 可选，跑联览图/抽帧等脚本的解释器，缺省 `python`；仅当 cv2 只装在某个 venv 里时才设为那个 venv 的解释器

```bash
export CN_VIDEO_ROOT='./cn-video/my-series'        # 换成你机器上内容项目根的实际路径（本文用相对示例）
export CN_VIDEO_STUDIO='./cn-video/video-studio'
```

## 1. 基础依赖

1. **Node.js 18+**：nodejs.org （Remotion 4 要求）
2. **Python 3.10+**：
   ```bash
   python -m pip install -U pip edge-tts numpy librosa pillow opencv-python
   ```
   ⚠️ 用 `python -m pip`，不要用裸 `pip`（可能指向另一个解释器）。cv2 也可放独立 venv，用哪个解释器跑联览图就装在哪个里。
3. **ffmpeg**（含 ffprobe）：Windows 下载 gyan.dev 构建包解压加 PATH；或 `winget install Gyan.FFmpeg`；Mac `brew install ffmpeg`。

## 2. Remotion 工程（首次 10 分钟）

```bash
mkdir -p cn-video && cd cn-video
npx create-video@latest video-studio    # 选 blank / TypeScript 模板
cd video-studio
npm install                             # 确认含 remotion @remotion/cli react react-dom
mkdir -p src/cn-culture public/culture-fonts public/culture-img public/culture-audio public/culture-bgm public/culture-sfx
```

然后把**本技能 `assets/remotion-cn-culture/` 的 8 个文件**（theme.ts / parts.tsx / pages.tsx / graphics.tsx / cover.tsx / CultureVideo.tsx / index.tsx + INSTALL.md）拷进 `src/cn-culture/`。详见该目录 `INSTALL.md`。

SFX：需要 8 个转场音效（whoosh/impact 类）。可从项目旧机拷贝 `assets/sfx/`，或用任意免费商用音效库替换，文件名需与 `CultureVideo.tsx` 顶部 SFX 常量一致（whoosh-fast / impact-deep-whoosh / wind-woosh-throw）。没有音效时把这三个条目设为 `null` 即可静音降级，不影响渲染。

## 3. 字体（OFL，4 个）

```bash
python <技能目录>/scripts/fetch_fonts.py        # 需设 CN_VIDEO_STUDIO
```

失败时按脚本打印的手动链接补齐；文件名必须与 theme.ts 引用一致（MaShanZheng-Regular.ttf / NotoSerifSC-Black.otf / NotoSerifSC-Regular.otf / LXGWWenKai-Regular.ttf）。

## 4. 内容项目根

```bash
export CN_VIDEO_ROOT='./cn-video/my-series'
mkdir -p $CN_VIDEO_ROOT/{content,docs}
mkdir -p $CN_VIDEO_ROOT/assets/{reference,music/candidates,narration,sfx}
```

- **BGM 曲库**：从 incompetech.com / PeriTune 下载 CC BY 4.0 曲目放 `assets/music/candidates/`（下载后必须 ffprobe 验证——文件 3329B = 404 错误页）；或直接从旧机拷贝现成曲库。曲目授权都是 CC BY 4.0，片内署名即可，允许跨机器复制。
- 图片素材**不需要**预置——按 SKILL.md 流水线 Step 2 现场收集（素材库可跨机复制，`_metadata.jsonl` 随行走）。
- 老项目迁移 checklist：`content/*.src.json`、`assets/reference/`（含 `_metadata.jsonl` 与 LICENSE-LEDGER.md）、`assets/music/`、`ref-analysis/beatgrid-*.json`、`docs/`。

## 5. 自检

```bash
python <技能目录>/scripts/env_probe.py
```

必须 0 FAIL 才开工（WARN 项评估后可放行）。每台新机器、每次大版本更新后都先跑一遍。

## 6. 已知平台差异

| 项 | Windows | Mac/Linux |
|---|---|---|
| ffmpeg | PATH 或 Remotion compositor 内置 exe（**内置版是精简构建，不支持 raw muxer**） | `brew install ffmpeg` / 包管理器 |
| 路径分隔 | Git Bash 用正斜杠+单引号；Python 内用 os.path | 正常 |
| 控制台编码 | GBK，中文输出花屏（文件内容不受影响） | UTF-8 |
| cv2 中文路径 | 必须 imdecode/imencode（scripts 已封装） | 同样适用 |
| Remotion chrome headless | 首次渲染自动下载 | 同左（需网络） |

Windows 的具体坑（GBK、PowerShell 引号、可恢复删除流程、Remotion 精简 ffmpeg 等）见 **windows-notes.md**。
