# Third-party components

This repository is licensed Apache-2.0 (see `LICENSE`, `NOTICE`).
Any upstream component bundled into a skill keeps its own license; entries
below record them. A component that cannot be redistributed under a
compatible license is either not bundled or isolated out of the skill.

Format per entry:

```
### <component>
- Where: <skill>/<path>
- Upstream: <project / author>
- License: <SPDX id or name>
- Notes: <attribution requirements, modifications>
```

## Registry

### video-factory-pro deterministic gate scripts

- Where: video-factory-pro-v2.2/video-factory-pro/scripts/check-storyboard.mjs,
  qc.mjs, selftest.mjs, preflight.mjs (and evals/fixtures/ synthetic JSON)
- Upstream: methodology distilled from eternityspring/shuohao-skills
  (Apache-2.0), eternityspring/reelbench-skills (Apache-2.0),
  lemomo-ai/lemo-opuscar (MIT), with ideas-only input from
  hypit-ai/hypit (modified Apache-2.0), chatfire-AI/huobao-drama
  (CC BY-NC-SA 4.0), krillinai/OpenCreator (Apache-2.0), and
  ItusiAI/Open-Magiviz (no license file)
- License: Apache-2.0 (this repository)
- Notes: Original rewrites implementing the methodology (gate assertions,
  duration formulas, readability formula, preset transition map, ffmpeg
  blackdetect/loudnorm measurement parameters). No upstream source files,
  text, fonts, characters, or media assets are bundled; CC BY-NC-SA and
  the modified/unlicensed upstreams contributed ideas only and were fully
  rewritten. Full audit in the skill's references/sources.md.
