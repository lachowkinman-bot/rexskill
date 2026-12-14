# video-factory pipeline details

## 目录 (Contents)

- [§1 Stage 1 outputs](#1-stage-1--想的产出格式)
- [§2 Stage 2 narration routes](#2-stage-2--说的三条路)
- [§3 Stages 3+4 composition and captions](#3-stage-34--动与字合体)
- [§4 Stage 5 render and check](#4-stage-5--渲染与验收)

Preamble: resolve `workspace_root` and `skills_root` first (CLI > env `VIDEO_STUDIO_ROOT` / `SKILLS_ROOT` > `config.json`; ask the user if either value is missing — see SKILL.md). Run the commands below from `<workspace_root>`; `<slug>` is a lowercase-hyphen topic id. Sibling skills are read by name at `<skills_root>/<name>/SKILL.md`.

## §1 Stage 1 · 想的产出格式

`scenes.json` structure (the only input stages 3 and 4 consume):

```json
{
  "slug": "example-topic",
  "title": "视频标题",
  "style": { "palette": ["#0f172a", "#38bdf8", "#f8fafc"], "fontFamily": "sans-serif", "mood": "科技感/明快" },
  "fps": 30,
  "scenes": [
    {
      "sceneId": "s01",
      "narration": "这一镜的口播文案",
      "visual": "画面元素与动效描述（文字动效/图片/图形/转场）",
      "captionKeywords": ["高亮词1", "高亮词2"]
    }
  ]
}
```

`storyboard.md` columns: shot | duration (s) | visual | narration | caption keywords. Durations are estimates; backfill with measured narration durations after stage 2.

## §2 Stage 2 · 说的三条路

Pick exactly one route (single TTS channel). Details for routes 2 and 3 are in the named sibling skill, resolved under `skills_root`.

### Default route: Edge TTS Xiaoxiao (no key, online)

Per scene (each `narration` in `scenes.json`), from `<workspace_root>`:

```bash
python scripts/edge_tts_gen.py "<narration>" \
  public/audio/<slug>-<sceneId>.mp3 \
  public/captions/<slug>-<sceneId>-words.json
```

- Voice fixed to `zh-CN-XiaoxiaoNeural`; use `--voice` to change voice/language (`python -m edge_tts --list-voices`).
- Rate `--rate=-10%`~`+20%`; pauses come from punctuation (longer pauses: add commas/ellipses in the narration).
- The script also emits a **word-level timestamp JSON** (WordBoundary events, `{text,startMs,endMs}` list) — the preferred alignment source for stage 4.
- Dependency: install `edge-tts` if missing; needs network.

### Optional route: premium TTS (explicit user request + `ELEVENLABS_API_KEY` set)

Read `<skills_root>/text-to-speech/SKILL.md` and follow its with_timestamps route. Request shape: POST to the provider's text-to-speech with-timestamps endpoint (base URL from that skill / env, e.g. `<api-base>/v1/text-to-speech/<voice_id>/with_timestamps`), header with the API key env var, JSON body `{"text":"<narration>","model_id":"eleven_multilingual_v2","voice_settings":{"stability":0.5,"similarity_boost":0.75,"style":0.0,"speed":1.0}}`, response saved to `public/captions/<slug>-<sceneId>-raw.json`.

- Voice list: from the provider's voices endpoint using the same key env var; record the chosen `voice_id` in `scenes.json` style.
- Response contains `audio_base64` and `alignment: {characters[], character_start_times_seconds[], character_end_times_seconds[]}`.
- Save audio by extracting only the `audio_base64` field (node/jq), not by decoding the whole file: `public/audio/<slug>-<sceneId>.mp3`.
- Measure duration: `ffprobe -v error -show_entries format=duration -of csv=p=0 public/audio/<slug>-<sceneId>.mp3`, then backfill storyboard durations; frames = `Math.ceil(seconds × fps)`.

### Fallback route (Edge TTS unavailable, e.g. offline)

1. Read `<skills_root>/hyperframes-cli/SKILL.md` and use its built-in local TTS to write `public/audio/` (local Kokoro, no key, no network). Typical shape: `npx hyperframes tts -v zf_xiaobei -o public/audio/<slug>-<sceneId>.wav "<narration>"` (Chinese voice `zf_xiaobei`, `-s` for speed).
   - If it reports that `kokoro-onnx` is not installed: install it (`python -m pip install kokoro-onnx soundfile`) and point `HYPERFRAMES_PYTHON` at the interpreter that has it installed. Ask the user which interpreter that is if unknown — do not guess a machine-specific path.
2. If built-in TTS is also unavailable, generate silent placeholder audio: `ffmpeg -f lavfi -i anullsrc=r=44100:cl=mono -t <estimate> -b:a 128k public/audio/<slug>-<sceneId>.mp3` (estimate = Chinese characters ÷ 4.5 chars/sec).
3. Caption timeline: run `node scripts/build-captions.mjs projects/<slug>/scenes.json public/audio public/captions/<slug>.json`. Alignment priority: `<slug>-<sceneId>-words.json` (real alignment) if present; otherwise punctuation/length segmentation weighted over measured durations. Mark silent placeholders in the delivery note as “needs re-render after real narration”.

### Alignment → Caption[] conversion (common output of all routes)

Target format (`@remotion/captions` `Caption`, stored in `public/captions/<slug>.json`):

```ts
{ text: string; startMs: number; endMs: number; timestampMs: number | null; confidence: number | null }
```

Rules:

- **Default (edge-tts)**: `build-captions.mjs` consumes `words.json` directly — punctuation-restored segmentation (≤12 chars), `startMs` = first word start, `endMs` = last word end, `timestampMs` = segment midpoint.
- **Premium route**: merge the response `alignment` characters into the same words-JSON structure, then reuse `build-captions.mjs`.
- **Estimated fallback**: no word data → punctuation/length segmentation weighted over measured audio duration.
- **Chinese segmentation**: prefer breaks at ，。！？、；…：— ; split segments over 12 chars at natural flow points; keep original spacing inside a segment.
- English/mixed: split on word boundaries (spaces), same start/end rules.
- Concatenate all scenes into one array (later scenes offset by the cumulative duration of earlier scenes).

## §3 Stages 3+4 · 动与字合体

- Composition skeleton: one file `src/<Slug>.tsx`, registered in `Root.tsx` with `id=<Slug>`. One sub-component per scene, chained with `<Sequence from={...} durationInFrames={...}>` using backfilled durations.
- Audio: `import { Audio, staticFile } from "remotion"` and place `<Audio src={staticFile("audio/<slug>-<sceneId>.mp3")} />` inside the matching Sequence.
- Captions: read `<skills_root>/remotion-captions/display-captions.md`, take the `BasicCaptions` element source (see the remotion.dev captions element docs) into `src/basic-captions.tsx` unmodified; **inline** the caption data into its `captions` prop (do not pass a variable name — the editor rewrites the array literal; paste from `public/captions/<slug>.json`).
- Unified style: font/size/colour/position come from the `BasicCaptions` `style` prop (example: bottom offset 120px, width 900, centred for a 1920-wide canvas); `scenes.json` `style.palette` applies globally.
- Keyword highlight: words matching a scene's `captionKeywords` are recoloured/bolded inside their Caption window (if `BasicCaptions` cannot style single words, implement a per-word colouring component in that Sequence from `useCurrentFrame()` and `timestampMs`, following the remotion-captions rules).
- Add dependencies with `npx remotion add <pkg>` (e.g. `@remotion/media`, `@remotion/captions`).

## §4 Stage 5 · 渲染与验收

```bash
npx remotion render <Slug> out/<slug>.mp4
npx remotion still <Slug> out/<slug>-check.png --frame=30
ffprobe -v error -show_entries format=duration -of csv=p=0 out/<slug>.mp4
```

Acceptance: video duration = total narration duration (±0.5s); stills show unified caption style with keywords highlighted; lip/sync — caption `startMs` matches the Sequence audio start. Render exactly once. On failure, read `<skills_root>/remotion-render/SKILL.md` for parameters.
