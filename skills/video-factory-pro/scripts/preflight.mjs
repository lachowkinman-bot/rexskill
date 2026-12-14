#!/usr/bin/env node
// Configuration and prerequisite preflight for video-factory-pro.
// Resolution order for workspace_root / skills_root / refs_cache:
//   CLI flags (--workspace-root, --skills-root, --refs-cache)
//   > config file (--config <path>, else VIDEO_FACTORY_PRO_CONFIG, else config.json beside SKILL.md)
//   > environment (VIDEO_STUDIO_ROOT, SKILLS_ROOT, VIDEO_REFS_CACHE)
//   > unset (ask the user; never guess a machine-specific path)
// Exit codes: 0 = required checks pass, 2 = a required check fails, 1 = usage error.
import { existsSync, readFileSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const skillRoot = dirname(dirname(fileURLToPath(import.meta.url)));

function usage() {
  return [
    "Usage: node scripts/preflight.mjs [options]",
    "Options:",
    "  --config <path>          config.json with workspace_root / skills_root / refs_cache",
    "  --workspace-root <path>  video workspace root (rendering stages)",
    "  --skills-root <path>     parent directory that contains the sibling skill video-factory",
    "  --refs-cache <path>      optional local cache of upstream methodology sources",
    "  --require-workspace      missing workspace_root is a failure, not a warning",
    "  --require-ffmpeg         missing ffmpeg/ffprobe is a failure, not a warning",
    "  --json                   print a JSON report",
    "Exit codes: 0 required checks pass, 2 required check failed, 1 usage error.",
  ].join("\n");
}

function parseArgs(argv) {
  const opts = {
    config: null, workspaceRoot: null, skillsRoot: null, refsCache: null,
    requireWorkspace: false, requireFfmpeg: false, json: false,
  };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === "--help" || arg === "-h") return { opts, help: true };
    if (arg === "--require-workspace") { opts.requireWorkspace = true; continue; }
    if (arg === "--require-ffmpeg") { opts.requireFfmpeg = true; continue; }
    if (arg === "--json") { opts.json = true; continue; }
    if (arg === "--config" || arg === "--workspace-root" || arg === "--skills-root" || arg === "--refs-cache") {
      if (i + 1 >= argv.length) return { error: `${arg} needs a value` };
      const key = { "--config": "config", "--workspace-root": "workspaceRoot", "--skills-root": "skillsRoot", "--refs-cache": "refsCache" }[arg];
      opts[key] = argv[i + 1]; i += 1; continue;
    }
    if (arg.startsWith("-")) return { error: `unknown option: ${arg}` };
    return { error: `unexpected argument: ${arg}` };
  }
  return { opts };
}

function loadConfig(opts) {
  const candidates = [];
  if (opts.config) candidates.push({ path: opts.config, source: "--config" });
  if (process.env.VIDEO_FACTORY_PRO_CONFIG) candidates.push({ path: process.env.VIDEO_FACTORY_PRO_CONFIG, source: "VIDEO_FACTORY_PRO_CONFIG" });
  candidates.push({ path: join(skillRoot, "config.json"), source: "config.json beside SKILL.md" });
  for (const candidate of candidates) {
    if (!existsSync(candidate.path)) {
      if (candidate.source !== "config.json beside SKILL.md") {
        return { data: null, source: candidate.source, path: candidate.path, error: "config file not found" };
      }
      continue;
    }
    try {
      return { data: JSON.parse(readFileSync(candidate.path, "utf8")), source: candidate.source, path: candidate.path, error: null };
    } catch (err) {
      return { data: null, source: candidate.source, path: candidate.path, error: `config is not valid JSON: ${err.message}` };
    }
  }
  return { data: null, source: null, path: null, error: null };
}

function pick(cliValue, configData, configKey, envName, envValue) {
  if (cliValue) return { value: cliValue, source: "CLI" };
  const fromConfig = configData && typeof configData[configKey] === "string" ? configData[configKey].trim() : "";
  if (fromConfig) return { value: fromConfig, source: `config.${configKey}` };
  if (envValue) return { value: envValue, source: envName };
  return { value: null, source: "unset" };
}

function toolWorks(cmd) {
  const res = spawnSync(cmd, ["-version"], { encoding: "utf8" });
  return !res.error && res.status === 0;
}

function main(argv) {
  const parsed = parseArgs(argv);
  if (parsed.help) { process.stdout.write(`${usage()}\n`); return 0; }
  if (parsed.error) {
    process.stderr.write(`${parsed.error}\n${usage()}\n`);
    return 1;
  }
  const opts = parsed.opts;
  const checks = [];
  const add = (id, status, detail, hint) => checks.push({ id, status, detail, ...(hint ? { hint } : {}) });

  const nodeMajor = Number(process.versions.node.split(".")[0]);
  if (nodeMajor >= 18) add("node", "PASS", `node ${process.versions.node}`);
  else add("node", "FAIL", `node ${process.versions.node} is older than 18`, "Install Node.js 18 or newer and put node on PATH.");

  for (const name of ["check-storyboard.mjs", "qc.mjs", "selftest.mjs", "preflight.mjs"]) {
    const p = join(skillRoot, "scripts", name);
    if (existsSync(p)) add(`bundled-${name}`, "PASS", `scripts/${name} present`);
    else add(`bundled-${name}`, "FAIL", `scripts/${name} missing`, "Reinstall this skill so its bundled scripts are present.");
  }
  if (existsSync(join(skillRoot, "SKILL.md"))) add("skill-md", "PASS", "SKILL.md present");
  else add("skill-md", "FAIL", "SKILL.md missing beside scripts/", "Run preflight from an intact skill directory.");

  const config = loadConfig(opts);
  if (config.error) {
    add("config", "FAIL", config.error, "Fix the config file, copy config.example.json to config.json and fill it in, or unset the config env var.");
  } else if (config.data) {
    add("config", "PASS", `loaded from ${config.source}`);
  } else {
    add("config", "WARN", "no config.json found; env vars and CLI flags still apply", "Copy config.example.json to config.json if you prefer a file over env vars.");
  }
  const cfg = config.data || {};
  const workspace = pick(opts.workspaceRoot, cfg, "workspace_root", "VIDEO_STUDIO_ROOT", process.env.VIDEO_STUDIO_ROOT);
  const skills = pick(opts.skillsRoot, cfg, "skills_root", "SKILLS_ROOT", process.env.SKILLS_ROOT);
  const refs = pick(opts.refsCache, cfg, "refs_cache", "VIDEO_REFS_CACHE", process.env.VIDEO_REFS_CACHE);

  if (!workspace.value) {
    const status = opts.requireWorkspace ? "FAIL" : "WARN";
    add("workspace_root", status, "not configured; bundled gates run without it, rendering stages need it",
      "Ask the user for the workspace path, then set VIDEO_STUDIO_ROOT or workspace_root in config.json. Do not guess a path.");
  } else if (!existsSync(workspace.value)) {
    add("workspace_root", opts.requireWorkspace ? "FAIL" : "WARN", `configured (${workspace.source}) but not found on disk`,
      "Ask the user to confirm the path, or fix VIDEO_STUDIO_ROOT / workspace_root.");
  } else {
    add("workspace_root", "PASS", `resolved via ${workspace.source}`);
    const needed = [
      ["workspace-scripts-qc", join(workspace.value, "scripts", "qc.mjs"), "rendering QC helper in the workspace (the bundled scripts/qc.mjs is the fallback)"],
      ["workspace-scripts-analyze-shots", join(workspace.value, "scripts", "analyze-shots.mjs"), "benchmark shot analysis; install or copy it into <workspace_root>/scripts/"],
      ["workspace-src-lib-presets", join(workspace.value, "src", "lib", "presets.ts"), "style presets for the rendering stages"],
      ["workspace-src-beat", join(workspace.value, "src", "lib", "beat.ts"), "beat pulse helper for the rendering stages"],
      ["workspace-src-anchors", join(workspace.value, "src", "lib", "anchors.ts"), "word-anchor helpers for the rendering stages"],
      ["workspace-vis-components", join(workspace.value, "src", "components", "vis"), "Ken Burns / particles / infographic components for the rendering stages"],
    ];
    for (const [id, p, hint] of needed) {
      if (existsSync(p)) add(id, "PASS", "present in workspace");
      else add(id, "WARN", "missing in workspace", `Rendering stages need this. ${hint}.`);
    }
  }

  if (!skills.value) {
    add("skills_root", "WARN", "not configured; needed only to resolve the sibling skill video-factory",
      "Ask the user for the skills root, then set SKILLS_ROOT or skills_root in config.json.");
  } else {
    const siblingPipeline = join(skills.value, "video-factory", "references", "pipeline.md");
    if (existsSync(siblingPipeline)) add("sibling-video-factory", "PASS", "skills_root/video-factory/references/pipeline.md present");
    else add("sibling-video-factory", "WARN", "sibling video-factory pipeline not found under skills_root",
      "Install the sibling skill named video-factory under skills_root, or fix SKILLS_ROOT / skills_root.");
  }

  if (!refs.value) {
    add("refs_cache", "WARN", "not configured; optional, only used to consult upstream methodology sources locally",
      "Set VIDEO_REFS_CACHE / refs_cache only if you keep a local source cache.");
  } else if (existsSync(refs.value)) {
    add("refs_cache", "PASS", `resolved via ${refs.source}`);
  } else {
    add("refs_cache", "WARN", `configured (${refs.source}) but not found on disk`, "Fix VIDEO_REFS_CACHE / refs_cache or ignore it; no gate needs it.");
  }

  const ffmpeg = process.env.FFMPEG_PATH || "ffmpeg";
  const ffprobe = process.env.FFPROBE_PATH || "ffprobe";
  const ffmpegOk = toolWorks(ffmpeg);
  const ffprobeOk = toolWorks(ffprobe);
  if (ffmpegOk && ffprobeOk) {
    add("ffmpeg", "PASS", "ffmpeg and ffprobe runnable");
  } else {
    const missing = !ffmpegOk ? "ffmpeg" : "ffprobe";
    add("ffmpeg", opts.requireFfmpeg ? "FAIL" : "WARN", `${missing} not runnable`,
      `Install ffmpeg and put it on PATH, or set ${missing === "ffmpeg" ? "FFMPEG_PATH" : "FFPROBE_PATH"}. Needed for QC and benchmark shot analysis.`);
  }

  const report = {
    ok: !checks.some((c) => c.status === "FAIL"),
    config: { workspace_root: workspace.value, skills_root: skills.value, refs_cache: refs.value },
    sources: { workspace_root: workspace.source, skills_root: skills.source, refs_cache: refs.source },
    checks,
  };
  if (opts.json) {
    process.stdout.write(`${JSON.stringify(report, null, 2)}\n`);
  } else {
    for (const check of checks) {
      process.stdout.write(`[${check.status}] ${check.id}: ${check.detail}\n`);
      if (check.hint && check.status !== "PASS") process.stdout.write(`       hint: ${check.hint}\n`);
    }
    const fails = checks.filter((c) => c.status === "FAIL").length;
    const warns = checks.filter((c) => c.status === "WARN").length;
    process.stdout.write(`Summary: ${checks.length} check(s), ${fails} FAIL, ${warns} WARN -> exit ${report.ok ? 0 : 2}\n`);
  }
  return report.ok ? 0 : 2;
}

process.exit(main(process.argv.slice(2)));
