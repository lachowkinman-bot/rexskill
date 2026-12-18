---
name: video-factory
description: Produces a finished narrated video (short, promo, or talking-head explainer) from a topic, script, or storyboard need. Use when the user asks to make a video, short video, promo, talking-head explainer, 口播视频, or 宣传短片, including requests such as “做一个口播视频” or “生成一支宣传短片”. For visually rich work with B-roll, charts, or stylized animation, use video-factory-pro instead; the two skills are mutually exclusive per task. 协议 Apache-2.0；非作者本人分发或商用必须注明出处与作者署名：chowkinman（GitHub: lachowkinman-bot，https://github.com/lachowkinman-bot/rexskill）。
license: Apache-2.0
---

# video-factory

## Overview

Turn one topic into a finished narrated video. This skill is the single entry point for simple, fast video production: storyboard thinking, one narration channel, captions inside the composition, and one render. It does not run parallel video skills, because parallel TTS, caption, or render pipelines produce conflicting outputs.

## Configuration (read first; ask if missing)

Before stage 0, read `config.json` at this skill's root (filled in by the user) and resolve two values:

- `workspace_root` — video project workspace. Override: env `VIDEO_STUDIO_ROOT` or `--workspace-root`.
- `skills_root` — directory containing sibling skills. Override: env `SKILLS_ROOT` or `--skills-root`.

Precedence: CLI argument > env var (`VIDEO_STUDIO_ROOT` / `SKILLS_ROOT`) > `config.json`. **If a value is missing or empty, ASK the user for it. Do not guess or invent a path, and do not reuse a path remembered from another machine.** If `config.json` is missing entirely, ask the user to create it from the shipped template (keys `workspace_root`, `skills_root`) or to set the env vars.

Verify resolution without rendering (deterministic dry run):

```bash
python scripts/plan_pipeline.py --slug <slug>
# or with a user-supplied config:
python scripts/plan_pipeline.py --slug <slug> --config <path-to-config.json> --strict
```

Exit 2 means configuration/input is missing: stop and ask the user. Exit 3 under `--strict` means a sibling skill is missing under `skills_root`: ask where `skills_root` actually is.

Sibling skills are referenced **by skill name only** and resolved as `<skills_root>/<name>/SKILL.md` — the four pipeline siblings are `hyperframes`, `remotion-create`, `remotion-captions`, and `text-to-speech`. Read those files directly; never load them through the Skill tool, and never use a remembered absolute user path.

## Workspace layout (under `<workspace_root>`)

```
<workspace_root>/
├── src/                 # Remotion project: Root.tsx registers one Composition per video
├── public/audio/        # narration audio (read via staticFile)
├── public/captions/     # caption JSON (Caption[] format)
├── projects/<slug>/     # script.md / storyboard.md / scenes.json
└── out/                 # final video <slug>.mp4
```

## Pipeline (in order; do not skip stages or render in parallel)

**Stage 0 · Environment probe**: confirm Edge TTS works (`python -m edge_tts --list-voices`; default engine, no key); check env `ELEVENLABS_API_KEY` (optional premium route, only when the user explicitly asks). Tell the user which narration route will be used.

**Stage 1 · Storyboard (hyperframes)**: read `<skills_root>/hyperframes/SKILL.md` (topic breakdown) and, if present, `<skills_root>/hyperframes-creative/SKILL.md` (style/colour/rhythm templates). Write three artefacts into `projects/<slug>/`: `script.md` (narration per scene, target seconds), `storyboard.md` (shot / duration / visual / narration / caption keywords), `scenes.json` (structured spec consumed by stages 3–4). Produce documents only — **no HTML render project, no hyperframes render command**.

**Stage 2 · Narration (single TTS channel)**: default route is Edge TTS (voice `zh-CN-XiaoxiaoNeural`, word-timestamp JSON for stage 4; details in references/pipeline.md). Only when the user explicitly requests the premium route and `ELEVENLABS_API_KEY` is set, read `<skills_root>/text-to-speech/SKILL.md` and use its with_timestamps route. Offline fallback: read `<skills_root>/hyperframes-cli/SKILL.md` and use its local TTS. Measure every clip with ffprobe. Pick exactly one route before starting; never generate the same narration twice.

**Stage 3 · Composition (remotion-create)**: read `<skills_root>/remotion-create/SKILL.md` and, if present, `<skills_root>/remotion-best-practices/SKILL.md`. Build the Composition in `src/` from `scenes.json`, mount audio with `<Audio src={staticFile(...)}>`, set durations from measured audio (frames = seconds × fps), and register it in `Root.tsx`.

**Stage 4 · Captions (remotion-captions)**: read `<skills_root>/remotion-captions/SKILL.md` and `<skills_root>/remotion-captions/display-captions.md`. Inline the `Caption[]` data into the `BasicCaptions` component inside the stage-3 Composition, with unified font/size/colour/position; highlight `captionKeywords` from `scenes.json` using word timestamps (see references/pipeline.md). Captions render with the composition — there is no second caption pass.

**Stage 5 · Render and check (once)**: from `<workspace_root>`, render once (`npx remotion render <CompositionId> out/<slug>.mp4`). Verify with ffprobe that total duration matches the narration, and extract 2–3 stills (`npx remotion still ... --frame=N`) to check visuals and captions. Report artefact paths to the user. If rendering fails, read `<skills_root>/remotion-render/SKILL.md` (by name, under `skills_root`) for parameters.

## Conflict rules (must hold)

0. **Mutually exclusive with video-factory-pro**: if the task needs rich visuals (images, charts/infographics, B-roll, drama feel, stylized animation), recommend `/video-factory-pro` and stop this flow. One task uses exactly one of the two skills; neither calls the other.
1. **Single entry point**: video-making requests go through this skill, not a look-alike sibling skill chosen by wording.
2. **Read sibling files; do not Skill-invoke them**: instructions come from reading the `SKILL.md` files listed above. Do not load overlapping video skills (hyperframes routing, embedded-captions, media-use, general-video, etc.) — they create double TTS / double captions / double render.
3. **Single channels**: storyboard = hyperframes documents only; TTS = Edge TTS by default (premium route only on explicit request; offline fallback last); captions = remotion-captions; render = Remotion, exactly once.
4. **No hyperframes rendering**: no `hyperframes render/preview/studio/check` and no hyperframes HTML project in this pipeline.
5. **No two-pass captions**: never render a caption-free video and burn captions in with ffmpeg afterwards.
6. All artefacts go under `<workspace_root>`; report progress after each stage before continuing.

## Gotchas

- **Double TTS** — Failure: two engines (or one engine run twice) generate the same narration, so durations and timestamps disagree. Cause: a sibling skill's TTS route ran alongside stage 2. Fix: choose one route at stage 0, generate once, and if a clip must be regenerated, delete the old audio and its word-timestamp JSON together.
- **Double captions** — Failure: captions burned in twice (misaligned or doubled text). Cause: rendering without captions, then adding captions with ffmpeg or a second caption skill. Fix: put captions inside the Composition (stage 4) and render once; never add a second caption pass.
- **Double rendering** — Failure: hyperframes render plus Remotion render (or two Remotion renders for captions) doubles cost and desyncs audio. Cause: treating hyperframes as a renderer instead of a storyboard method. Fix: hyperframes produces documents only; the one Remotion render at stage 5 is the only render.
- **Missing config** — Failure: planner exits 2, or work lands in the wrong workspace. Cause: `config.json` values empty and env vars `VIDEO_STUDIO_ROOT` / `SKILLS_ROOT` unset. Fix: ask the user for both values, fill `config.json` (or set the env vars), and re-run `python scripts/plan_pipeline.py --slug <slug>` until it exits 0. Never invent a remembered absolute path.
- **Stale output** — Failure: an old `out/<slug>.mp4` from a previous run is mistaken for the new render. Cause: a failed/changed render left the previous file in place. Fix: after rendering, check the file timestamp, compare ffprobe duration with the measured narration total, and inspect fresh stills before reporting success.

## References

- Read [references/pipeline.md](references/pipeline.md) when executing stages 2–4: TTS routes, timestamp-to-Caption conversion, CJK segmentation, and per-word highlight component details.
- Read [references/conflicts.md](references/conflicts.md) when a request overlaps another video skill: the ownership matrix, forbidden calls, and trigger priority.
