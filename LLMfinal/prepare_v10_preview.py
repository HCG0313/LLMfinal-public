"""Prepare or launch a separate V10 research game without touching V07."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from prepare_runtime import ROOT, STAGE, digest, gpu_preflight, restore


sys.path.insert(0, str(STAGE / "game_runtime"))
from v10_preview import V10_ARM, V10_PORT, extract_adapter, validate_adapter


def prepare_stage(workspace, *, check_only=False):
    stage = workspace / "v10-preview-game"
    manifest_path = STAGE / "MANIFEST.json"
    manifest = json.loads(manifest_path.read_bytes())
    if not stage.exists():
        if check_only:
            raise ValueError("V10 runtime is missing; run restore first")
        shutil.copytree(STAGE, stage, ignore=shutil.ignore_patterns("__pycache__"))
    if digest(stage / "MANIFEST.json") != digest(manifest_path):
        raise ValueError("Preview workspace is from a different revision; use a new one")
    if any(not (stage / path).is_file() or digest(stage / path) != expected
           for path, expected in manifest.items()):
        raise ValueError("Preview source files differ; use a new workspace")
    return stage


def launch(workspace, stage, adapter):
    env = dict(os.environ, HOME=str(workspace), USERPROFILE=str(workspace))
    script = stage / "game_runtime" / "SCHOOL_GAME.py"
    print(f"Loopback-only research preview: http://127.0.0.1:{V10_PORT}/?demo=1", flush=True)
    return subprocess.call([sys.executable, "-X", "utf8", "-B", str(script),
                            "--model", V10_ARM, "--v10-adapter", str(adapter)],
                           cwd=stage, env=env)


def run_preview(action, workspace, source_home=None, allow_download=False):
    if workspace.is_relative_to(ROOT.parent) or (workspace / "v07-game").exists():
        raise ValueError("use a dedicated workspace outside the checkout and V07 workspace")
    if source_home and (workspace.is_relative_to(source_home / "LLM") or workspace == source_home):
        raise ValueError("the V10 workspace must not share the source model directory")
    if action not in {"prepare", "check", "launch"}:
        raise ValueError("unknown V10 action")
    archive_path = ROOT / "research" / "2026-12-14" / "B12" / "B12_public_evidence.zip"
    adapter = workspace / "v10-epoch1-adapter"
    if action == "prepare":
        extract_adapter(archive_path, adapter)
        if not restore(workspace, source_home, allow_download, False, include_legacy=False):
            return 1
        prepare_stage(workspace)
        print("V10_PREPARE_OK: checkpoint and runtime pinned; GPU inference not run")
        return 0
    if action == "launch" and not gpu_preflight():
        return 1
    validate_adapter(adapter)
    stage = prepare_stage(workspace, check_only=True)
    if not restore(workspace, None, False, True, include_legacy=False):
        return 1
    if action == "check":
        print("V10_CHECK_OK: checkpoint and runtime verified")
        return 0
    return launch(workspace, stage, adapter)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "check", "launch"))
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--source-home", type=Path)
    parser.add_argument("--download-public", action="store_true")
    args = parser.parse_args()
    workspace = args.workspace.resolve()
    source_home = args.source_home.resolve() if args.source_home else None
    if args.action != "prepare" and (source_home or args.download_public):
        parser.error("source and download options are only valid for prepare")
    try:
        return run_preview(args.action, workspace, source_home, args.download_public)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"V10 runtime: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
