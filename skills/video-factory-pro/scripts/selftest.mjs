#!/usr/bin/env node
// Self-test for the bundled deterministic gates, driven by synthetic fixtures.
// Valid fixture must exit 0; deliberately invalid fixture must exit 2;
// qc.mjs on a missing input must exit 2; preflight without a workspace must exit 0.
// Usage: node scripts/selftest.mjs
// Exit codes: 0 = every expectation matched, 1 = at least one mismatch.
import { spawnSync } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const skillRoot = dirname(dirname(fileURLToPath(import.meta.url)));
const scriptsDir = join(skillRoot, "scripts");
const fixturesDir = join(skillRoot, "evals", "fixtures");

function run(scriptName, args) {
  const res = spawnSync(process.execPath, [join(scriptsDir, scriptName), ...args], { encoding: "utf8" });
  return { status: res.status, stdout: res.stdout || "", stderr: res.stderr || "" };
}

function lastSummaryLine(text) {
  const lines = text.trim().split("\n").filter(Boolean);
  return lines.length ? lines[lines.length - 1] : "(no output)";
}

function main() {
  const cases = [];
  const expect = (name, actual, wanted, summary) => {
    const ok = actual === wanted;
    cases.push(ok);
    process.stdout.write(`[${ok ? "PASS" : "FAIL"}] ${name}: exit ${actual} (expected ${wanted}) - ${summary}\n`);
  };

  const valid = run("check-storyboard.mjs", [
    join(fixturesDir, "valid", "storyboard.json"),
    "--beats", join(fixturesDir, "valid", "beats.json"),
    "--no-log",
  ]);
  expect("check-storyboard valid fixture", valid.status, 0, lastSummaryLine(valid.stdout));

  const invalid = run("check-storyboard.mjs", [
    join(fixturesDir, "invalid", "storyboard.json"),
    "--beats", join(fixturesDir, "invalid", "beats.json"),
    "--no-log",
  ]);
  expect("check-storyboard invalid fixture", invalid.status, 2, lastSummaryLine(invalid.stdout));

  const scratchDir = mkdtempSync(join(tmpdir(), "video-factory-pro-selftest-"));
  try {
    const qcMissing = run("qc.mjs", [join(fixturesDir, "valid", "missing-video.mp4"), "--out-dir", scratchDir, "--no-sheet"]);
    expect("qc missing input", qcMissing.status, 2, lastSummaryLine(qcMissing.stdout));
  } finally {
    rmSync(scratchDir, { recursive: true, force: true });
  }

  const preflight = run("preflight.mjs", []);
  expect("preflight bundled-only", preflight.status, 0, lastSummaryLine(preflight.stdout));

  const allOk = cases.every(Boolean);
  process.stdout.write(`Summary: selftest ${allOk ? "PASS" : "FAIL"} (${cases.filter(Boolean).length}/${cases.length}) -> exit ${allOk ? 0 : 1}\n`);
  return allOk ? 0 : 1;
}

process.exit(main());
