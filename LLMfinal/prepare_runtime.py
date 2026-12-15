"""Restore pinned V07 assets without changing the submitted files."""

import argparse
from dataclasses import dataclass
import importlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import NamedTemporaryFile, TemporaryDirectory
from urllib.parse import quote
from urllib.request import urlopen

from verify_submission import digest, ROOT

STAGE = next((ROOT / "package").glob("Step19_*"))
BASE_REVISION = "1cfa9a7208912126459214e8b04321603b3df60c"


@dataclass(frozen=True)
class Asset:
    path: Path
    sha256: str
    source: Path | None = None
    url: str | None = None


def public_asset(path, expected, repo, revision, filename):
    url = f"https://huggingface.co/{repo}/resolve/{revision}/{quote(filename)}"
    return Asset(path, expected, url=url)


def assets():
    pins = json.loads((STAGE / "MODEL_PINS.json").read_bytes())
    llm = Path("LLM")
    for name, expected in pins["source_pins"].items():
        kind, filename = name.split("/", 1)
        path = llm / "step15-probe.iX9mF8xW" / name
        if kind == "base":
            yield public_asset(path, expected, "Qwen/Qwen3-4B", BASE_REVISION, filename)
        else:
            yield Asset(path, expected, ROOT / "training" / "legacy-v5" / filename)
    archive = pins["step19_7"]["archive"]
    yield Asset(llm / "outputs" / archive, pins["step19_7"]["archive_sha256"],
                ROOT / "training" / archive)
    search_pins = STAGE / "game_runtime" / "rag_runtime" / "SEARCH_PINS.json"
    search = json.loads(search_pins.read_bytes())
    for key in ("e5_model", "ce_model"):
        spec = search[key]
        repo, revision = spec["repo"], spec["revision"]
        path = llm / "rag-model-cache" / ("models--" + repo.replace("/", "--")) / "snapshots" / revision
        for name, expected in spec["file_sha256"].items():
            yield public_asset(path / name, expected, repo, revision, name)


def checked_copy(source, dest, expected):
    dest.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=dest.parent, prefix=".restore-", delete=False) as tmp:
        temp = Path(tmp.name)
        try:
            with tmp:
                shutil.copyfileobj(source, tmp, length=1024 * 1024)
            if digest(temp) != expected:
                raise ValueError("download or source SHA-256 differs")
            # Windows rename does not replace a destination; on POSIX a hard link provides the same guard.
            if os.name == "nt":
                temp.rename(dest)
            else:
                os.link(temp, dest)
        finally:
            temp.unlink(missing_ok=True)


def restore(workspace, source_home, allow_download, check_only):
    errors = []
    for asset in assets():
        dest = workspace / asset.path
        try:
            if dest.exists() or dest.is_symlink():
                if not dest.is_file() or digest(dest) != asset.sha256:
                    raise ValueError("existing file differs; it was not overwritten")
            elif check_only:
                raise FileNotFoundError("missing")
            else:
                source = asset.source
                if source_home and not source and (source_home / asset.path).is_file():
                    source = source_home / asset.path
                if source:
                    with source.open("rb") as handle:
                        checked_copy(handle, dest, asset.sha256)
                elif allow_download:
                    with urlopen(asset.url, timeout=120) as handle:
                        checked_copy(handle, dest, asset.sha256)
                else:
                    raise FileNotFoundError("missing; use --source-home or --download-public")
            print(f"OK {asset.path}", flush=True)
        except (OSError, ValueError) as exc:
            errors.append(asset.path)
            print(f"FAIL {asset.path}: {exc}", file=sys.stderr, flush=True)
    return not errors


def smoke():
    # The archived tests create temporary game sessions next to the runtime.
    with TemporaryDirectory(prefix="llmfinal-smoke-") as home:
        stage = Path(home) / "stage"
        shutil.copytree(STAGE, stage, ignore=shutil.ignore_patterns("__pycache__"))
        return subprocess.call([sys.executable, "-X", "utf8", "-B", "-m", "unittest", "-v",
                                "test_investment_game.InvestmentTests", "test_investment_game.DemoTests",
                                "test_investment_game.ApiTests", "test_investment_game.ProgressApiTests"],
                               cwd=stage / "game_runtime")


def gpu_preflight():
    try:
        import torch

        if not torch.cuda.is_available():
            raise RuntimeError(f"CUDA unavailable in torch {torch.__version__}; check the GPU, driver and CUDA wheel")
        for name in ("fastapi", "uvicorn", "transformers", "peft", "accelerate", "sentencepiece", "numpy"):
            importlib.import_module(name)
        import bitsandbytes as bnb

        sample = torch.arange(4096, device="cuda", dtype=torch.float16)
        packed, state = bnb.functional.quantize_4bit(sample, quant_type="nf4")
        if not torch.isfinite(bnb.functional.dequantize_4bit(packed, state)).all().item():
            raise RuntimeError("NF4 CUDA check returned a non-finite value")
    except (ImportError, RuntimeError, OSError, AttributeError, ValueError) as exc:
        print(f"GPU preflight failed: {exc}", file=sys.stderr)
        return False
    print(f"GPU preflight OK: {torch.cuda.get_device_name(0)}, torch {torch.__version__}, NF4", flush=True)
    return True


def verify_staged_game(stage):
    reference = (STAGE / "MANIFEST.json").read_bytes()
    staged_manifest = stage / "MANIFEST.json"
    if not staged_manifest.is_file() or staged_manifest.read_bytes() != reference:
        raise ValueError("staged game manifest differs; choose a new --workspace without overwriting the old one")
    for relative, expected in json.loads(reference).items():
        target = stage / relative
        if not target.is_file() or digest(target) != expected:
            raise ValueError(f"staged game file missing or changed: {relative}; choose a new --workspace")


def run_from_workspace(action, workspace, output=None):
    stage = workspace / "v07-game"
    if not stage.exists():
        shutil.copytree(STAGE, stage, ignore=shutil.ignore_patterns("__pycache__"))
    verify_staged_game(stage)
    runtime = stage / "game_runtime"
    if action == "evaluate":
        evaluation = next((ROOT / "package").glob("*/run_comparison.py"))
        args = [str(evaluation), "--runtime", str(runtime), "--output", str(output)]
    else:
        args = [str(runtime / "SCHOOL_GAME.py"), "--model", "step19_7"]
    env = dict(os.environ, HOME=str(workspace), USERPROFILE=str(workspace))
    return subprocess.call([sys.executable, "-X", "utf8", "-B", *args], cwd=stage, env=env)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("preflight", "check", "restore", "launch", "smoke", "evaluate"))
    parser.add_argument("--workspace", type=Path)
    parser.add_argument("--source-home", type=Path)
    parser.add_argument("--download-public", action="store_true")
    parser.add_argument("--output", type=Path, help="new output directory for evaluate")
    args = parser.parse_args()
    if args.action != "restore" and (args.source_home or args.download_public):
        parser.error("download and source options only apply to restore")
    if (args.action == "evaluate") != bool(args.output):
        parser.error("--output is required for evaluate and only applies to evaluate")
    if args.action == "preflight":
        return 0 if gpu_preflight() else 1
    if args.action == "smoke":
        print("CPU game/API smoke: simulated mentor answers; no LLM generation.", flush=True)
        return smoke()
    if not args.workspace:
        parser.error("--workspace is required for check, restore, launch, and evaluate")
    workspace = args.workspace.resolve()
    if workspace.is_relative_to(ROOT.parent):
        parser.error("choose a workspace outside the Git checkout")
    output = args.output.resolve() if args.output else None
    if output and (output.exists() or output.is_relative_to(ROOT.parent)):
        parser.error("choose a new evaluation output directory outside the Git checkout")
    if args.action in ("launch", "evaluate") and not gpu_preflight():
        return 1
    if not restore(workspace, args.source_home, args.download_public, args.action != "restore"):
        return 1
    try:
        if args.action in ("launch", "evaluate"):
            return run_from_workspace(args.action, workspace, output)
        if args.action == "check" and (workspace / "v07-game").exists():
            verify_staged_game(workspace / "v07-game")
    except (OSError, ValueError) as exc:
        print(f"Runtime workspace verification failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
