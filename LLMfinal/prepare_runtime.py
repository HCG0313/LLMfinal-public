"""Run the V10 game; retain the pinned V04 evaluation for historical comparison."""

import argparse
from dataclasses import dataclass
from http.client import IncompleteRead
import importlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import NamedTemporaryFile, TemporaryDirectory
from time import sleep
from urllib.error import HTTPError, URLError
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


class AssetHashMismatch(ValueError):
    pass


def public_asset(path, expected, repo, revision, filename):
    url = f"https://huggingface.co/{repo}/resolve/{revision}/{quote(filename)}"
    return Asset(path, expected, url=url)


def assets(include_legacy=True):
    pins = json.loads((STAGE / "MODEL_PINS.json").read_bytes())
    llm = Path("LLM")
    for name, expected in pins["source_pins"].items():
        kind, filename = name.split("/", 1)
        path = llm / "step15-probe.iX9mF8xW" / name
        if kind == "base":
            yield public_asset(path, expected, "Qwen/Qwen3-4B", BASE_REVISION, filename)
        elif include_legacy:
            yield Asset(path, expected, ROOT / "training" / "legacy-v5" / filename)
    if include_legacy:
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
                raise AssetHashMismatch("download or source SHA-256 differs")
            # Windows rename does not replace a destination; on POSIX a hard link provides the same guard.
            if os.name == "nt":
                temp.rename(dest)
            else:
                os.link(temp, dest)
        finally:
            temp.unlink(missing_ok=True)


def download_public(asset, dest):
    print(f"Downloading {asset.path} from the pinned public revision", flush=True)
    for attempt in range(3):
        try:
            with urlopen(asset.url, timeout=120) as handle:
                checked_copy(handle, dest, asset.sha256)
            return
        except (URLError, TimeoutError, ConnectionError, IncompleteRead) as exc:
            if (attempt == 2 or isinstance(exc, HTTPError)
                    and exc.code not in {408, 429, 500, 502, 503, 504}):
                raise
            print(f"Retry {attempt + 1}/2 for {asset.path}: {exc}", file=sys.stderr, flush=True)
            sleep(2 ** attempt)


def restore(workspace, source_home, allow_download, check_only, *, include_legacy=True):
    errors = []
    for asset in assets(include_legacy):
        dest = workspace / asset.path
        try:
            if dest.exists() or dest.is_symlink():
                if not dest.is_file() or digest(dest) != asset.sha256:
                    raise ValueError("existing file differs; it was not overwritten")
            elif check_only:
                raise FileNotFoundError("missing")
            else:
                cached = source_home / asset.path if source_home else None
                if asset.source:
                    with asset.source.open("rb") as handle:
                        checked_copy(handle, dest, asset.sha256)
                elif cached and cached.is_file():
                    try:
                        with cached.open("rb") as handle:
                            checked_copy(handle, dest, asset.sha256)
                    except AssetHashMismatch:
                        if not allow_download:
                            raise
                        print(f"Skip mismatched cache {asset.path}; using public download", file=sys.stderr, flush=True)
                        download_public(asset, dest)
                elif allow_download:
                    download_public(asset, dest)
                else:
                    raise FileNotFoundError("missing; use --source-home or --download-public")
            print(f"OK {asset.path}", flush=True)
        except (OSError, ValueError, IncompleteRead) as exc:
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


def gpu_preflight(*, require_bf16=False):
    try:
        import torch

        if not torch.cuda.is_available():
            raise RuntimeError(f"CUDA unavailable in torch {torch.__version__}; check the GPU, driver and CUDA wheel")
        if require_bf16 and not torch.cuda.is_bf16_supported():
            raise RuntimeError("CUDA BF16 support is required for V10; use a compatible GPU and PyTorch build")
        for name in ("fastapi", "uvicorn", "transformers", "peft", "accelerate",
                     "sentencepiece", "numpy", "jinja2", "safetensors"):
            importlib.import_module(name)
        import bitsandbytes as bnb

        dtype = torch.bfloat16 if require_bf16 else torch.float16
        sample = torch.arange(4096, device="cuda", dtype=dtype)
        packed, state = bnb.functional.quantize_4bit(sample, quant_type="nf4")
        if not torch.isfinite(bnb.functional.dequantize_4bit(packed, state)).all().item():
            raise RuntimeError("NF4 CUDA check returned a non-finite value")
        if require_bf16:
            layer = bnb.nn.Linear4bit(64, 64, compute_dtype=dtype, quant_type="nf4", compress_statistics=True)
            with torch.inference_mode():
                result = layer.to("cuda")(torch.ones((1, 64), device="cuda", dtype=dtype))
            if result.shape != (1, 64) or not torch.isfinite(result).all().item():
                raise RuntimeError("BF16 NF4 linear check did not produce a finite output")
    except (ImportError, RuntimeError, OSError, AttributeError, ValueError) as exc:
        print(f"GPU preflight failed: {exc}", file=sys.stderr)
        return False
    precision = ", BF16 supported" if require_bf16 else ""
    print(f"GPU preflight OK: {torch.cuda.get_device_name(0)}, torch {torch.__version__}, NF4{precision}", flush=True)
    return True


def prepare_verified_stage(workspace, directory, *, label, check_only=False):
    """Copy a runtime once; reject stale or redirected manifest members before reuse."""
    stage = workspace / directory
    manifest_path = STAGE / "MANIFEST.json"
    manifest = json.loads(manifest_path.read_bytes())
    if stage.is_symlink() or (stage.exists() and not stage.is_dir()):
        raise ValueError(f"{label} runtime path is not a regular directory")
    if not stage.exists():
        if check_only:
            raise ValueError(f"{label} runtime is missing; run restore first")
        shutil.copytree(STAGE, stage, ignore=shutil.ignore_patterns("__pycache__"))
    stage_root = stage.resolve()
    stage_manifest = stage / "MANIFEST.json"
    if (stage_manifest.is_symlink() or not stage_manifest.is_file()
            or digest(stage_manifest) != digest(manifest_path)):
        raise ValueError(f"{label} workspace is from a different revision; use a new one")
    for name, expected in manifest.items():
        member = stage / name
        if (not member.resolve().is_relative_to(stage_root) or member.is_symlink()
                or not member.is_file() or digest(member) != expected):
            raise ValueError(f"{label} source files differ; use a new workspace: {name}")
    return stage


def run_evaluation(workspace, output):
    stage = prepare_verified_stage(workspace, "v07-game", label="V04 evaluation")
    runtime = stage / "game_runtime"
    evaluation = next((ROOT / "package").glob("*/run_comparison.py"))
    args = [str(evaluation), "--runtime", str(runtime), "--output", str(output)]
    env = dict(os.environ, HOME=str(workspace), USERPROFILE=str(workspace))
    return subprocess.call([sys.executable, "-X", "utf8", "-B", *args], cwd=stage, env=env)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("preflight", "check", "restore", "launch", "smoke", "evaluate"))
    parser.add_argument("--workspace", type=Path)
    parser.add_argument("--source-home", type=Path)
    parser.add_argument("--download-public", action="store_true")
    parser.add_argument("--output", type=Path, help="new output directory for evaluate")
    args = parser.parse_args(argv)
    if args.action != "restore" and (args.source_home or args.download_public):
        parser.error("download and source options only apply to restore")
    if (args.action == "evaluate") != bool(args.output):
        parser.error("--output is required for evaluate and only applies to evaluate")
    if args.action == "preflight":
        return 0 if gpu_preflight(require_bf16=True) else 1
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
    if args.action in ("restore", "check", "launch"):
        from prepare_v10_preview import run_preview

        action = "prepare" if args.action == "restore" else args.action
        try:
            return run_preview(action, workspace, args.source_home.resolve() if args.source_home else None,
                               args.download_public)
        except (OSError, ValueError) as exc:
            parser.exit(1, f"V10 runtime: {exc}\n")
    if (workspace / "v10-preview-game").exists() or (workspace / "v10-epoch1-adapter").exists():
        parser.error("historical V04 evaluation must use a separate workspace")
    if not gpu_preflight():
        return 1
    if not restore(workspace, None, False, True):
        return 1
    try:
        return run_evaluation(workspace, output)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"V04 evaluation runtime: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
