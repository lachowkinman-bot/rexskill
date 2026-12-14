#!/usr/bin/env node
// Post-render QC gate for video-factory-pro: black frames, loudness, contact sheet.
// Original wrapper around ffmpeg/ffprobe; no upstream code is bundled.
// Usage: node scripts/qc.mjs <video.mp4> [--out-dir <dir>] [--ffmpeg <path>] [--ffprobe <path>] [--no-sheet] [--json]
// ffmpeg/ffprobe resolution: --ffmpeg/--ffprobe, then FFMPEG_PATH/FFPROBE_PATH, then PATH.
// Exit codes: 0 pass, 2 gate failure or missing prerequisite, 1 usage or IO error.
import { existsSync, appendFileSync, writeFileSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { basename, dirname } from "node:path";

function usage() {
  return [
    "Usage: node scripts/qc.mjs <video.mp4> [options]",
    "Options:",
    "  --out-dir <dir>    where qc.json and the contact sheet are written (default: beside the video)",
    "  --ffmpeg <path>    ffmpeg executable (default: FFMPEG_PATH, then PATH)",
    "  --ffprobe <path>   ffprobe executable (default: FFPROBE_PATH, then PATH)",
    "  --no-sheet         skip contact-sheet generation",
    "  --json             print the qc result as JSON",
    "Exit codes: 0 pass, 2 gate failure or missing prerequisite, 1 usage or IO error.",
  ].join("\n");
}

function parseArgs(argv) {
  const opts = { video: null, outDir: null, ffmpeg: null, ffprobe: null, noSheet: false, json: false };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === "--help" || arg === "-h") return { opts, help: true };
    if (arg === "--no-sheet") { opts.noSheet = true; continue; }
    if (arg === "--json") { opts.json = true; continue; }
    if (arg === "--out-dir" || arg === "--ffmpeg" || arg === "--ffprobe") {
      if (i + 1 >= argv.length) return { error: `${arg} needs a value` };
      const key = arg === "--out-dir" ? "outDir" : (arg === "--ffmpeg" ? "ffmpeg" : "ffprobe");
      opts[key] = argv[i + 1]; i += 1; continue;
    }
    if (arg.startsWith("-")) return { error: `unknown option: ${arg}` };
    if (opts.video) return { error: `unexpected extra argument: ${arg}` };
    opts.video = arg;
  }
  return { opts };
}

function toolWorks(cmd) {
  const res = spawnSync(cmd, ["-version"], { encoding: "utf8" });
  return !res.error && res.status === 0;
}

function runTool(cmd, args) {
  return spawnSync(cmd, args, { encoding: "utf8", maxBuffer: 32 * 1024 * 1024 });
}

function parseBlackEvents(stderrText) {
  const events = [];
  const re = /black_start:([\d.]+) black_end:([\d.]+) black_duration:([\d.]+)/g;
  let match = re.exec(stderrText);
  while (match) {
    events.push({ start: Number(match[1]), end: Number(match[2]), duration: Number(match[3]) });
    match = re.exec(stderrText);
  }
  return events;
}

function parseLoudnormInputI(stderrText) {
  const start = stderrText.lastIndexOf("{");
  const end = stderrText.lastIndexOf("}");
  if (start < 0 || end <= start) return null;
  try {
    const parsed = JSON.parse(stderrText.slice(start, end + 1));
    const value = Number(parsed.input_i);
    return Number.isFinite(value) ? value : null;
  } catch {
    return null;
  }
}

function parseStreams(jsonText) {
  try {
    const parsed = JSON.parse(jsonText);
    return Array.isArray(parsed.streams) ? parsed.streams : [];
  } catch {
    return null;
  }
}

function parseDuration(jsonText) {
  try {
    const parsed = JSON.parse(jsonText);
    const value = Number(parsed.format?.duration);
    return Number.isFinite(value) && value > 0 ? value : null;
  } catch {
    return null;
  }
}

function parseFfmpegInfo(stderrText) {
  let duration = null;
  const label = "Duration:";
  const idx = stderrText.indexOf(label);
  if (idx >= 0) {
    const rest = stderrText.slice(idx + label.length, idx + label.length + 32).trim();
    const parts = rest.split(":");
    if (parts.length >= 3) {
      const seconds = Number(parts[0]) * 3600 + Number(parts[1]) * 60 + Number.parseFloat(parts[2]);
      duration = Number.isFinite(seconds) && seconds > 0 ? seconds : null;
    }
  }
  return { duration, hasAudio: stderrText.includes("Audio:") };
}

function joinPath(dir, name) {
  return dir.endsWith("/") || dir.endsWith("\\") ? `${dir}${name}` : `${dir}/${name}`;
}

function main(argv) {
  const parsed = parseArgs(argv);
  if (parsed.help) { process.stdout.write(`${usage()}\n`); return 0; }
  if (parsed.error || !parsed.opts.video) {
    process.stderr.write(`${parsed.error ? `${parsed.error}\n` : "missing video path\n"}${usage()}\n`);
    return 1;
  }
  const opts = parsed.opts;
  const ffmpeg = opts.ffmpeg || process.env.FFMPEG_PATH || "ffmpeg";
  const ffprobe = opts.ffprobe || process.env.FFPROBE_PATH || "ffprobe";
  const outDir = opts.outDir || dirname(opts.video) || ".";
  const videoBase = basename(opts.video);
  const stem = videoBase.replace(/\.[^.]+$/, "");
  const result = { video: videoBase, ok: false, blackdetect: null, loudness: null, contactSheet: null, problems: [] };

  const finish = (code) => {
    result.ok = code === 0;
    if (opts.json) {
      process.stdout.write(`${JSON.stringify(result, null, 2)}\n`);
    } else {
      process.stdout.write(`[blackdetect] ${result.blackdetect ? result.blackdetect.status : "n/a"}${result.blackdetect ? `: ${result.blackdetect.detail}` : ""}\n`);
      process.stdout.write(`[loudness] ${result.loudness ? result.loudness.status : "n/a"}${result.loudness ? `: ${result.loudness.detail}` : ""}\n`);
      if (!opts.noSheet) {
        process.stdout.write(`[contact-sheet] ${result.contactSheet ? result.contactSheet.status : "n/a"}${result.contactSheet ? `: ${result.contactSheet.detail}` : ""}\n`);
      }
      for (const problem of result.problems) process.stdout.write(`[FAIL] ${problem}\n`);
      process.stdout.write(`Summary: qc ${code === 0 ? "PASS" : "FAIL"} -> exit ${code}\n`);
    }
    try {
      writeFileSync(joinPath(outDir, "qc.json"), `${JSON.stringify(result, null, 2)}\n`, "utf8");
      const stamp = new Date().toISOString();
      const lines = [JSON.stringify({ ts: stamp, event: "qc-run", video: videoBase, ok: result.ok })];
      for (const problem of result.problems) lines.push(JSON.stringify({ ts: stamp, event: "qc-fail", detail: problem }));
      appendFileSync(joinPath(outDir, ".gates.jsonl"), `${lines.join("\n")}\n`, "utf8");
    } catch {
      // Report writing is best-effort; the exit code already carries the verdict.
    }
    return code;
  };

  if (!existsSync(opts.video)) {
    result.blackdetect = { status: "FAIL", detail: "input video not found" };
    result.problems.push("input video not found; pass an existing rendered mp4 path");
    return finish(2);
  }
  const ffmpegOk = toolWorks(ffmpeg);
  const ffprobeOk = toolWorks(ffprobe);
  if (!ffmpegOk) {
    result.blackdetect = { status: "FAIL", detail: "ffmpeg not found" };
    result.problems.push("ffmpeg not found; install ffmpeg and put it on PATH, or set FFMPEG_PATH");
    return finish(2);
  }

  // blackdetect: fail on any black segment longer than 0.5s.
  const blackRun = runTool(ffmpeg, ["-i", opts.video, "-vf", "blackdetect=d=0.5:pix_th=0.10", "-an", "-f", "null", "-"]);
  const blackStderr = `${blackRun.stderr || ""}`;
  const events = parseBlackEvents(blackStderr);
  const longEvents = events.filter((e) => e.duration > 0.5);
  if (longEvents.length) {
    result.blackdetect = { status: "FAIL", detail: `${longEvents.length} black segment(s) over 0.5s`, events: longEvents };
    result.problems.push(`black frames over 0.5s: ${longEvents.map((e) => `${e.start.toFixed(2)}-${e.end.toFixed(2)}s`).join(", ")}`);
  } else {
    result.blackdetect = { status: "PASS", detail: "no black segment over 0.5s", events };
  }

  // loudness: target -14 LUFS +/- 3; skipped (not failed) when there is no audio stream.
  // Probe with ffprobe when available; otherwise fall back to parsing ffmpeg -i info.
  let probeFailed = false;
  let hasAudio = false;
  let duration = null;
  if (ffprobeOk) {
    const probeRun = runTool(ffprobe, ["-v", "quiet", "-show_streams", "-show_format", "-of", "json", opts.video]);
    const streams = parseStreams(probeRun.stdout || "");
    if (streams === null) probeFailed = true;
    else {
      hasAudio = streams.some((s) => s.codec_type === "audio");
      duration = parseDuration(probeRun.stdout || "");
    }
  } else {
    const infoRun = runTool(ffmpeg, ["-i", opts.video]);
    const info = parseFfmpegInfo(`${infoRun.stderr || ""}`);
    hasAudio = info.hasAudio;
    duration = info.duration;
  }
  if (probeFailed) {
    result.loudness = { status: "FAIL", detail: "ffprobe output could not be parsed" };
    result.problems.push("ffprobe output could not be parsed");
  } else if (!hasAudio) {
    result.loudness = { status: "SKIP", detail: "no audio stream; loudness gate skipped" };
  } else {
    const loudRun = runTool(ffmpeg, ["-i", opts.video, "-vn", "-af", "loudnorm=print_format=json", "-f", "null", "-"]);
    const inputI = parseLoudnormInputI(`${loudRun.stderr || ""}`);
    if (inputI === null) {
      result.loudness = { status: "FAIL", detail: "loudnorm measurement missing from ffmpeg output" };
      result.problems.push("loudnorm measurement missing; check the audio stream with ffprobe");
    } else if (inputI < -17 || inputI > -11) {
      result.loudness = { status: "FAIL", detail: `integrated loudness ${inputI} LUFS outside -14 +/- 3`, inputI };
      result.problems.push(`loudness ${inputI} LUFS outside -17..-11; re-mix with two-pass loudnorm I=-14:TP=-1.2:LRA=11`);
    } else {
      result.loudness = { status: "PASS", detail: `integrated loudness ${inputI} LUFS within -14 +/- 3`, inputI };
    }
  }

  // contact sheet: 12 evenly spaced frames tiled 4x3 for human review.
  if (!opts.noSheet) {
    const sheetPath = joinPath(outDir, `${stem}-sheet.jpg`);
    if (!duration) {
      result.contactSheet = { status: "SKIP", detail: "duration unknown; contact sheet skipped" };
    } else {
      const fps = (13 / duration).toFixed(6);
      const sheetRun = runTool(ffmpeg, ["-i", opts.video, "-vf", `fps=${fps},scale=320:180,tile=4x3`, "-frames:v", "1", "-y", sheetPath]);
      if (sheetRun.error || sheetRun.status !== 0 || !existsSync(sheetPath)) {
        result.contactSheet = { status: "FAIL", detail: `ffmpeg could not build ${basename(sheetPath)}` };
        result.problems.push("contact sheet generation failed; see ffmpeg output above when run manually");
      } else {
        result.contactSheet = { status: "PASS", detail: basename(sheetPath), path: basename(sheetPath) };
      }
    }
  }

  const failed = result.problems.length > 0;
  return finish(failed ? 2 : 0);
}

process.exit(main(process.argv.slice(2)));
