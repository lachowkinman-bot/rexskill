#!/usr/bin/env node
// Deterministic storyboard quality gate for video-factory-pro.
// Original implementation of the gate assertions documented in references/gates.md.
// Usage: node scripts/check-storyboard.mjs <storyboard.json> [--beats <beats.json>] [--strict-beats] [--no-log] [--log <path>] [--json]
// Exit codes: 0 = all gates pass (SKIP allowed unless --strict-beats), 2 = at least one gate fails, 1 = usage or IO error.
import { existsSync, readFileSync, appendFileSync } from "node:fs";
import { basename, dirname, join } from "node:path";

const PRESETS = ["techBlue", "warmLife", "inkWash", "swiss", "pixel"];
const PRESET_TRANSITIONS = {
  techBlue: "wipe",
  warmLife: "fold",
  inkWash: "ink",
  swiss: "cut",
  pixel: "glitch",
};
const ROLES = ["hook", "setup", "build", "accent", "turn", "payoff", "breather", "close"];
const COMPOSITION_FIELDS = ["lens", "cameraPosition", "composition", "eyeline", "focus", "stability"];
const SHOT_QUARTET = ["shotType", "angle", "movement", "atmosphere"];
const VISUAL_SOURCES = ["asset", "ai-image", "code"];

function usage() {
  return [
    "Usage: node scripts/check-storyboard.mjs <storyboard.json> [options]",
    "Options:",
    "  --beats <path>     beats.json to reconcile against (default: beats.json beside the storyboard)",
    "  --strict-beats     FAIL instead of SKIP when beats.json is missing",
    "  --log <path>       audit log path (default: .gates.jsonl beside the storyboard)",
    "  --no-log           do not append to the audit log",
    "  --json             print a JSON summary instead of text lines",
    "Exit codes: 0 pass, 2 gate failure, 1 usage or IO error.",
  ].join("\n");
}

function parseArgs(argv) {
  const opts = { storyboard: null, beats: null, strictBeats: false, logPath: null, noLog: false, json: false };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === "--help" || arg === "-h") return { opts, help: true };
    if (arg === "--strict-beats") { opts.strictBeats = true; continue; }
    if (arg === "--no-log") { opts.noLog = true; continue; }
    if (arg === "--json") { opts.json = true; continue; }
    if (arg === "--beats") {
      if (i + 1 >= argv.length) return { error: "--beats needs a value" };
      opts.beats = argv[i + 1]; i += 1; continue;
    }
    if (arg === "--log") {
      if (i + 1 >= argv.length) return { error: "--log needs a value" };
      opts.logPath = argv[i + 1]; i += 1; continue;
    }
    if (arg.startsWith("-")) return { error: `unknown option: ${arg}` };
    if (opts.storyboard) return { error: `unexpected extra argument: ${arg}` };
    opts.storyboard = arg;
  }
  return { opts };
}

function isNonEmptyString(value) {
  return typeof value === "string" && value.trim().length > 0;
}
function isFiniteNumber(value) {
  return typeof value === "number" && Number.isFinite(value);
}
function nonSpaceChars(text) {
  return [...text].filter((ch) => !/\s/.test(ch));
}
function countHan(text) {
  return [...text].filter((ch) => /^[\u3400-\u9fff\uf900-\ufaff]$/.test(ch)).length;
}
function narrationSeconds(text) {
  const chars = nonSpaceChars(text);
  const han = countHan(text);
  return han / 4.5 + (chars.length - han) / 15;
}

function collectCuts(data) {
  const cuts = [];
  const sections = Array.isArray(data?.sections) ? data.sections : [];
  for (const section of sections) {
    const sectionCuts = Array.isArray(section?.cuts) ? section.cuts : [];
    for (const cut of sectionCuts) cuts.push({ section, cut });
  }
  return { sections, cuts };
}

function runGates(data, beatsData, beatsSource) {
  const results = [];
  const add = (id, status, detail) => results.push({ id, status, detail });
  const pass = (id, detail) => add(id, "PASS", detail);
  const fail = (id, detail) => add(id, "FAIL", detail);
  const skip = (id, detail) => add(id, "SKIP", detail);

  // top
  const topProblems = [];
  if (!isNonEmptyString(data?.slug)) topProblems.push("slug missing");
  if (!isNonEmptyString(data?.preset)) topProblems.push("preset missing");
  else if (!PRESETS.includes(data.preset)) topProblems.push(`preset '${data.preset}' not in ${PRESETS.join(",")}`);
  if (!isFiniteNumber(data?.bpm) || data.bpm <= 0) topProblems.push("bpm missing or not positive");
  if (!isFiniteNumber(data?.fps) || data.fps <= 0) topProblems.push("fps missing or not positive");
  if (topProblems.length) fail("top", topProblems.join("; "));
  else pass("top", `slug=${data.slug} preset=${data.preset} bpm=${data.bpm} fps=${data.fps}`);

  // bgm
  if (isNonEmptyString(data?.bgmPrompt) && nonSpaceChars(data.bgmPrompt).length >= 8) {
    pass("bgm", "bgmPrompt present (>= 8 non-space chars)");
  } else {
    fail("bgm", "bgmPrompt missing or shorter than 8 non-space chars");
  }

  const { sections, cuts } = collectCuts(data);
  if (!Array.isArray(data?.sections) || data.sections.length === 0) {
    fail("roles-known", "sections missing or empty");
  } else {
    const unknown = sections.filter((s) => !ROLES.includes(s?.purpose)).map((s) => String(s?.purpose));
    if (unknown.length) fail("roles-known", `unknown purpose value(s): ${unknown.join(", ")}`);
    else pass("roles-known", `purposes within the 8-role set (${sections.length} section(s))`);
  }
  const purposes = sections.map((s) => s?.purpose);
  if (purposes.includes("hook")) pass("hook-present", "a hook section exists");
  else fail("hook-present", "no section with purpose hook");
  if (purposes.includes("payoff")) pass("payoff-present", "a payoff section exists");
  else fail("payoff-present", "no section with purpose payoff");

  // beat-claim and duration-reconcile
  if (!beatsData) {
    const detail = "beats.json not found (looked beside the storyboard); supply --beats";
    if (optsGlobal.strictBeats) {
      fail("beat-claim", detail);
      fail("duration-reconcile", detail);
    } else {
      skip("beat-claim", detail);
      skip("duration-reconcile", detail);
    }
  } else {
    let totalBeats = null;
    if (Number.isInteger(beatsData.totalBeats) && beatsData.totalBeats > 0) totalBeats = beatsData.totalBeats;
    else if (Array.isArray(beatsData.beats) && beatsData.beats.length > 0) totalBeats = beatsData.beats.length;
    else if (Number.isInteger(beatsData.dialogueBeats) && Number.isInteger(beatsData.actionBeats)) {
      totalBeats = beatsData.dialogueBeats + beatsData.actionBeats;
    }
    if (totalBeats === null) {
      fail("beat-claim", "beats.json lacks totalBeats (or beats list / dialogueBeats+actionBeats)");
    } else {
      const counts = new Map();
      const problems = [];
      for (let b = 1; b <= totalBeats; b += 1) counts.set(b, 0);
      for (const { cut } of cuts) {
        const range = cut?.beats;
        const label = isNonEmptyString(cut?.cutId) ? cut.cutId : "(no cutId)";
        if (!Array.isArray(range) || range.length !== 2 || !Number.isInteger(range[0]) || !Number.isInteger(range[1]) || range[0] > range[1]) {
          problems.push(`${label}: beats must be [start,end] integers`);
          continue;
        }
        for (let b = range[0]; b <= range[1]; b += 1) {
          if (b < 1 || b > totalBeats) problems.push(`${label}: beat ${b} out of range 1..${totalBeats}`);
          else counts.set(b, counts.get(b) + 1);
        }
      }
      const unclaimed = [...counts.entries()].filter(([, n]) => n === 0).map(([b]) => b);
      const duplicated = [...counts.entries()].filter(([, n]) => n > 1).map(([b]) => b);
      if (unclaimed.length) problems.push(`unclaimed beat(s): ${unclaimed.join(",")}`);
      if (duplicated.length) problems.push(`beat(s) claimed more than once: ${duplicated.join(",")}`);
      if (problems.length) fail("beat-claim", problems.join("; "));
      else pass("beat-claim", `beats 1..${totalBeats} each claimed exactly once`);
    }

    if (!isFiniteNumber(beatsData.dialogueSeconds) || !isFiniteNumber(beatsData.actionBeats)) {
      fail("duration-reconcile", "beats.json needs numeric dialogueSeconds and actionBeats");
    } else {
      const expected = beatsData.dialogueSeconds + beatsData.actionBeats * 2.5;
      const actual = cuts.reduce((sum, { cut }) => sum + (isFiniteNumber(cut?.durationSec) ? cut.durationSec : 0), 0);
      if (expected <= 0) {
        fail("duration-reconcile", `expected total ${expected}s is not positive`);
      } else {
        const deviation = Math.abs(actual - expected) / expected;
        if (deviation > 0.15) {
          fail("duration-reconcile", `cuts total ${actual.toFixed(2)}s vs expected ${expected.toFixed(2)}s (deviation ${(deviation * 100).toFixed(1)}% > 15%)`);
        } else {
          pass("duration-reconcile", `cuts total ${actual.toFixed(2)}s vs expected ${expected.toFixed(2)}s (deviation ${(deviation * 100).toFixed(1)}% <= 15%)`);
        }
      }
    }
  }

  // cut-duration
  const badDuration = cuts.filter(({ cut }) => !isFiniteNumber(cut?.durationSec) || cut.durationSec < 2 || cut.durationSec > 5)
    .map(({ cut }) => `${isNonEmptyString(cut?.cutId) ? cut.cutId : "(no cutId)"}=${String(cut?.durationSec)}`);
  if (cuts.length === 0) fail("cut-duration", "no cuts found");
  else if (badDuration.length) fail("cut-duration", `cut(s) outside 2-5s: ${badDuration.join(", ")}`);
  else pass("cut-duration", `${cuts.length} cut(s), each within 2-5s`);

  // segment-cap
  const overCap = [];
  for (const section of sections) {
    const sum = (Array.isArray(section?.cuts) ? section.cuts : []).reduce((s, c) => s + (isFiniteNumber(c?.durationSec) ? c.durationSec : 0), 0);
    if (sum > 15) overCap.push(`${String(section?.sectionId)}=${sum.toFixed(2)}s`);
  }
  if (overCap.length) fail("segment-cap", `section(s) over 15s: ${overCap.join(", ")}`);
  else pass("segment-cap", "every section <= 15s");

  // shot-quartet
  const badQuartet = cuts.filter(({ cut }) => SHOT_QUARTET.some((f) => !isNonEmptyString(cut?.[f])))
    .map(({ cut }) => String(cut?.cutId));
  if (badQuartet.length) fail("shot-quartet", `cut(s) missing shotType/angle/movement/atmosphere: ${badQuartet.join(", ")}`);
  else pass("shot-quartet", "shotType/angle/movement/atmosphere present on every cut");

  // composition-6
  const badComposition = cuts.filter(({ cut }) => !cut?.composition || COMPOSITION_FIELDS.some((f) => !isNonEmptyString(cut.composition[f])))
    .map(({ cut }) => String(cut?.cutId));
  if (badComposition.length) fail("composition-6", `cut(s) missing composition fields (${COMPOSITION_FIELDS.join(",")}): ${badComposition.join(", ")}`);
  else pass("composition-6", "composition 6 fields present on every cut");

  // visual-source
  const badVisual = cuts.filter(({ cut }) => !VISUAL_SOURCES.includes(cut?.visualSource)
    || !isNonEmptyString(cut?.visual) || nonSpaceChars(cut.visual).length < 8)
    .map(({ cut }) => String(cut?.cutId));
  if (badVisual.length) fail("visual-source", `cut(s) with bad visualSource or visual shorter than 8 chars: ${badVisual.join(", ")}`);
  else pass("visual-source", "visualSource valid and visual described on every cut");

  // transition-preset
  const nativeTransition = PRESET_TRANSITIONS[data?.preset];
  if (!nativeTransition) {
    fail("transition-preset", `unknown preset '${String(data?.preset)}', cannot check native transition`);
  } else {
    const badTransition = cuts.filter(({ cut }) => cut?.transition !== nativeTransition)
      .map(({ cut }) => `${String(cut?.cutId)}=${String(cut?.transition)}`);
    if (badTransition.length) fail("transition-preset", `transition must be '${nativeTransition}' for preset ${data.preset}: ${badTransition.join(", ")}`);
    else pass("transition-preset", `every transition is the preset-native '${nativeTransition}'`);
  }

  // anchor-when-narration
  const badAnchor = cuts.filter(({ cut }) => isNonEmptyString(cut?.narration)
    && (!Array.isArray(cut?.anchorWords) || cut.anchorWords.filter(isNonEmptyString).length === 0))
    .map(({ cut }) => String(cut?.cutId));
  if (badAnchor.length) fail("anchor-when-narration", `cut(s) with narration but no anchorWords: ${badAnchor.join(", ")}`);
  else pass("anchor-when-narration", "cuts with narration carry anchorWords");

  // narration-fits
  const badFit = [];
  for (const { cut } of cuts) {
    if (!isNonEmptyString(cut?.narration) || !isFiniteNumber(cut?.durationSec)) continue;
    const needed = narrationSeconds(cut.narration);
    if (needed > cut.durationSec + 1e-9) badFit.push(`${String(cut.cutId)} needs ${needed.toFixed(2)}s > ${cut.durationSec}s`);
  }
  if (badFit.length) fail("narration-fits", badFit.join("; "));
  else pass("narration-fits", "narration fits its cut at 4.5 Han chars/s (15 other chars/s)");

  // readability: durationSec >= max(1.8, Han/4.5 + other/15 + 1.5) when narration is present.
  const badRead = [];
  for (const { cut } of cuts) {
    if (!isFiniteNumber(cut?.durationSec)) continue;
    let needed = 1.8;
    if (isNonEmptyString(cut.narration)) needed = Math.max(1.8, narrationSeconds(cut.narration) + 1.5);
    if (cut.durationSec + 1e-9 < needed) badRead.push(`${String(cut.cutId)} ${cut.durationSec}s < ${needed.toFixed(2)}s`);
  }
  if (badRead.length) fail("readability", badRead.join("; "));
  else pass("readability", "captions stay readable (>= 1.8s, and narration + 1.5s buffer)");

  // caption-keywords
  const badCaption = cuts.filter(({ cut }) => !Array.isArray(cut?.captionKeywords) || cut.captionKeywords.filter(isNonEmptyString).length === 0)
    .map(({ cut }) => String(cut?.cutId));
  if (badCaption.length) fail("caption-keywords", `cut(s) without captionKeywords: ${badCaption.join(", ")}`);
  else pass("caption-keywords", "every cut has captionKeywords for highlight");

  return results;
}

function flatRunWarnings(data) {
  const warnings = [];
  const sections = Array.isArray(data?.sections) ? data.sections : [];
  let runRole = null;
  let runLength = 0;
  for (const section of sections) {
    if (section?.purpose && section.purpose === runRole) runLength += 1;
    else { runRole = section?.purpose; runLength = 1; }
    if (runLength >= 6) warnings.push(`flatRun: ${runLength} consecutive sections with purpose '${runRole}'`);
  }
  return warnings;
}

let optsGlobal = { strictBeats: false };

function main(argv) {
  const parsed = parseArgs(argv);
  if (parsed.help) { process.stdout.write(`${usage()}\n`); return 0; }
  if (parsed.error || !parsed.opts.storyboard) {
    process.stderr.write(`${parsed.error ? `${parsed.error}\n` : "missing storyboard path\n"}${usage()}\n`);
    return 1;
  }
  const opts = parsed.opts;
  optsGlobal = opts;

  if (!existsSync(opts.storyboard)) {
    process.stderr.write(`storyboard not found: ${basename(opts.storyboard)}\n`);
    return 1;
  }
  let data;
  try {
    data = JSON.parse(readFileSync(opts.storyboard, "utf8"));
  } catch (err) {
    const results = [{ id: "top", status: "FAIL", detail: `storyboard is not valid JSON: ${err.message}` }];
    emit(results, [], opts, null);
    return 2;
  }

  let beatsData = null;
  let beatsPath = opts.beats;
  if (!beatsPath) {
    const sibling = join(dirname(opts.storyboard), "beats.json");
    if (existsSync(sibling)) beatsPath = sibling;
  }
  if (beatsPath) {
    if (!existsSync(beatsPath)) {
      process.stderr.write(`beats file not found: ${basename(beatsPath)}\n`);
      return 1;
    }
    try {
      beatsData = JSON.parse(readFileSync(beatsPath, "utf8"));
    } catch (err) {
      const results = [{ id: "beat-claim", status: "FAIL", detail: `beats.json is not valid JSON: ${err.message}` }];
      emit(results, [], opts, beatsPath);
      return 2;
    }
  }

  const results = runGates(data, beatsData, beatsPath);
  const warnings = flatRunWarnings(data);
  emit(results, warnings, opts, beatsPath);
  const anyFail = results.some((r) => r.status === "FAIL");
  return anyFail ? 2 : 0;
}

function emit(results, warnings, opts, beatsPath) {
  const fails = results.filter((r) => r.status === "FAIL");
  const skips = results.filter((r) => r.status === "SKIP");
  if (opts.json) {
    process.stdout.write(`${JSON.stringify({
      storyboard: basename(opts.storyboard),
      beats: beatsPath ? basename(beatsPath) : null,
      ok: fails.length === 0,
      gates: results,
      warnings,
    }, null, 2)}\n`);
  } else {
    for (const r of results) process.stdout.write(`[${r.status}] ${r.id}: ${r.detail}\n`);
    for (const w of warnings) process.stdout.write(`[WARN] ${w}\n`);
    process.stdout.write(`Summary: ${results.length} gate(s), ${fails.length} FAIL, ${skips.length} SKIP, ${warnings.length} warning(s) -> exit ${fails.length ? 2 : 0}\n`);
  }
  if (!opts.noLog) {
    const logPath = opts.logPath || join(dirname(opts.storyboard), ".gates.jsonl");
    const stamp = new Date().toISOString();
    const lines = [`${JSON.stringify({ ts: stamp, event: "run", storyboard: basename(opts.storyboard), beats: beatsPath ? basename(beatsPath) : null })}`];
    for (const f of fails) lines.push(JSON.stringify({ ts: stamp, event: "fail", gate: f.id, detail: f.detail }));
    for (const s of skips) lines.push(JSON.stringify({ ts: stamp, event: "skip", gate: s.id, detail: s.detail }));
    try { appendFileSync(logPath, `${lines.join("\n")}\n`, "utf8"); } catch { /* audit log is best-effort */ }
  }
}

process.exit(main(process.argv.slice(2)));
