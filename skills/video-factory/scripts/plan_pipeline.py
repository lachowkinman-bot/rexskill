#!/usr/bin/env python3
"""Dry-run planner for the video-factory pipeline.

Resolves ``workspace_root`` and ``skills_root`` (CLI > environment >
config.json), then prints a JSON plan for one slug. It never renders,
never synthesizes speech, and never writes project files unless an
explicit ``--output`` path is given.

Exit codes:
    0  plan produced
    2  missing or invalid input/configuration (ask the user)
    3  --strict was given and a required sibling skill is missing
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

REQUIRED_SKILLS = ("hyperframes", "remotion-create", "remotion-captions", "text-to-speech")
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
ENV_FOR = {
    "workspace_root": "VIDEO_STUDIO_ROOT",
    "skills_root": "SKILLS_ROOT",
}


def load_config(config_path: Path, explicit: bool) -> dict:
    """Load config.json; a missing default config is treated as empty."""
    if not config_path.exists():
        if explicit:
            raise ValueError(f"config file not found: {config_path.as_posix()}")
        return {}
    try:
        data = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"could not read config file {config_path.as_posix()}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"config file must contain a JSON object: {config_path.as_posix()}")
    return data


def resolve_value(label: str, cli_value: str | None, config: dict) -> str | None:
    """Resolve one value: CLI argument, then environment, then config."""
    if cli_value and cli_value.strip():
        return cli_value.strip()
    env_value = os.environ.get(ENV_FOR[label], "").strip()
    if env_value:
        return env_value
    config_value = config.get(label)
    if isinstance(config_value, str) and config_value.strip():
        return config_value.strip()
    return None


def posix(path: Path) -> str:
    return path.as_posix()


def build_plan(slug: str, workspace_root: str, skills_root: str, config_path: Path) -> dict:
    workspace = Path(workspace_root).expanduser()
    if not workspace.is_absolute():
        workspace = (Path.cwd() / workspace)
    skills = Path(skills_root).expanduser()
    if not skills.is_absolute():
        skills = (Path.cwd() / skills)

    project_dir = workspace / "projects" / slug
    sibling_skills = {}
    missing_skills = []
    for name in REQUIRED_SKILLS:
        skill_md = skills / name / "SKILL.md"
        exists = skill_md.is_file()
        sibling_skills[name] = {"skill_md": posix(skill_md), "exists": exists}
        if not exists:
            missing_skills.append(name)

    output_video = workspace / "out" / f"{slug}.mp4"
    plan = {
        "slug": slug,
        "dry_run": True,
        "config_path": posix(config_path),
        "workspace_root": posix(workspace),
        "skills_root": posix(skills),
        "paths": {
            "project_dir": posix(project_dir),
            "script": posix(project_dir / "script.md"),
            "storyboard": posix(project_dir / "storyboard.md"),
            "scenes": posix(project_dir / "scenes.json"),
            "src_dir": posix(workspace / "src"),
            "audio_dir": posix(workspace / "public" / "audio"),
            "captions_dir": posix(workspace / "public" / "captions"),
            "captions_file": posix(workspace / "public" / "captions" / f"{slug}.json"),
            "output_dir": posix(workspace / "out"),
            "output_video": posix(output_video),
        },
        "sibling_skills": sibling_skills,
        "missing_skills": missing_skills,
        "stages": [
            {"stage": 0, "name": "environment-probe"},
            {"stage": 1, "name": "storyboard", "skill": "hyperframes"},
            {
                "stage": 2,
                "name": "narration",
                "skill": "text-to-speech",
                "note": "only for the explicitly requested premium TTS route",
            },
            {"stage": 3, "name": "composition", "skill": "remotion-create"},
            {
                "stage": 4,
                "name": "captions",
                "skill": "remotion-captions",
                "captions_inside_composition": True,
            },
            {"stage": 5, "name": "render", "output_video": posix(output_video)},
        ],
        "invariants": {
            "tts_channels": 1,
            "render_count": 1,
            "captions_inside_composition": True,
            "hyperframes_render": False,
        },
    }
    return plan


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Resolve video-factory config and print a dry-run pipeline plan (no rendering).",
        epilog="Exit codes: 0 ok, 2 missing/invalid config or slug (ask the user), "
        "3 strict mode with a missing sibling skill.",
    )
    parser.add_argument("--slug", required=True, help="lowercase-hyphen video slug, e.g. example-topic")
    parser.add_argument("--config", default=None, help="path to config.json (default: config.json at the skill root)")
    parser.add_argument("--workspace-root", default=None, help="overrides VIDEO_STUDIO_ROOT and config workspace_root")
    parser.add_argument("--skills-root", default=None, help="overrides SKILLS_ROOT and config skills_root")
    parser.add_argument("--output", default=None, help="optional path to also write the JSON plan to")
    parser.add_argument("--strict", action="store_true", help="exit 3 when a required sibling SKILL.md is missing")
    args = parser.parse_args(argv)

    if not SLUG_RE.match(args.slug):
        print(f"error: --slug '{args.slug}' must be lowercase letters/digits joined by single hyphens; ask the user for a valid slug", file=sys.stderr)
        return 2

    explicit_config = args.config is not None
    if explicit_config:
        config_path = Path(args.config).expanduser()
    else:
        config_path = Path(__file__).resolve().parent.parent / "config.json"

    try:
        config = load_config(config_path, explicit_config)
    except ValueError as exc:
        print(f"error: {exc}; ask the user for a valid config.json", file=sys.stderr)
        return 2

    workspace_root = resolve_value("workspace_root", args.workspace_root, config)
    skills_root = resolve_value("skills_root", args.skills_root, config)
    missing = []
    if not workspace_root:
        missing.append("workspace_root (pass --workspace-root, set VIDEO_STUDIO_ROOT, or fill config.json)")
    if not skills_root:
        missing.append("skills_root (pass --skills-root, set SKILLS_ROOT, or fill config.json)")
    if missing:
        print("error: missing configuration: " + "; ".join(missing), file=sys.stderr)
        print("error: ask the user for these values; do not guess a path", file=sys.stderr)
        return 2

    plan = build_plan(args.slug, workspace_root, skills_root, config_path)
    text = json.dumps(plan, ensure_ascii=False, indent=2)
    print(text)

    if args.output:
        output_path = Path(args.output).expanduser()
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(text + "\n", encoding="utf-8")
        except OSError as exc:
            print(f"error: could not write --output {output_path.as_posix()}: {exc}", file=sys.stderr)
            return 2

    if args.strict and plan["missing_skills"]:
        print(
            "error: missing sibling skill(s) under skills_root: " + ", ".join(plan["missing_skills"]),
            file=sys.stderr,
        )
        return 3
    if plan["missing_skills"]:
        print(
            "warning: sibling skill(s) not found (plan only): " + ", ".join(plan["missing_skills"]),
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
