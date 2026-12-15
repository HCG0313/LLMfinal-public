"""Verify submitted files and replay recorded scoring without loading a model."""

import hashlib
import io
import json
from pathlib import Path
from runpy import run_path
import shutil
import subprocess
import sys
import tempfile
import zipfile
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent
PACKAGE = ROOT / "package"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require(condition, name):
    if not condition:
        raise SystemExit(f"FAIL: {name}")


def verify_training(pins, config, train):
    training = ROOT / "training"
    for name, expected in pins["source_pins"].items():
        if name.startswith("v5/"):
            path = training / "legacy-v5" / Path(name).name
            require(digest(path) == expected, name)
    inputs = list((training / "inputs").glob("*.zip"))
    by_hash = {digest(path): path for path in inputs}
    for key in ("package_sha256", "parent_zip_sha256"):
        require(config[key] in by_hash, key)
    with zipfile.ZipFile(by_hash[config["package_sha256"]]) as package:
        require(package.testzip() is None, "training input archive CRC")
        manifest = json.loads(package.read("MANIFEST.json"))
        require(set(package.namelist()) == set(manifest) | {"MANIFEST.json"}, "training input archive inventory")
        for name, expected in manifest.items():
            require(hashlib.sha256(package.read(name)).hexdigest() == expected, name)
        for name in ("RUN_TRAIN.py", "SELECTIVE_LOSS.py"):
            require((training / name).read_bytes() == package.read(name), name)
        data = package.read("DATASET19_6.zip")
        require(hashlib.sha256(data).hexdigest() == config["dataset_archive_sha256"], "training dataset ZIP")
        with zipfile.ZipFile(io.BytesIO(data)) as dataset:
            manifest = json.loads(dataset.read("MANIFEST.json"))
            require(dataset.testzip() is None and set(dataset.namelist()) == set(manifest) | {"MANIFEST.json"},
                    "training dataset archive inventory and CRC")
            for name, expected in manifest.items():
                require(hashlib.sha256(dataset.read(name)).hexdigest() == expected, name)
            require(dataset.read("TRAIN.json") == train, "original 48 training rows")
            require(dataset.read("DATA_SUMMARY.json") == (training / "DATA_SUMMARY.json").read_bytes(), "data summary")
    with zipfile.ZipFile(by_hash[config["parent_zip_sha256"]]) as parent:
        require(parent.testzip() is None, "V03 parent archive CRC")
        raw = parent.read("RESULT.json")
        require(hashlib.sha256(raw).hexdigest() == config["parent_result_sha256"], "V03 parent result")
        result = json.loads(raw)
        require(result["source_pins"] == pins["source_pins"], "V03 parent source lineage")
        for name in ("adapter_config.json", "adapter_model.safetensors"):
            require(hashlib.sha256(parent.read("ADAPTER/" + name)).hexdigest() == result["adapter_files"][name], name)


def main():
    for name in ("README.md", "docs/reproduce.md", "docs/THIRD_PARTY_NOTICES.txt",
                 "prepare_runtime.py", "requirements-smoke.txt", "requirements-gpu.txt",
                 "training/RUN_TRAIN.py", "training/SELECTIVE_LOSS.py", "training/TRAIN.json",
                 "package/모델_평가/run_comparison.py", "package/모델_평가/score_comparison.py"):
        require((ROOT / name).is_file(), f"missing: {name}")
    manifest = json.loads((PACKAGE / "SHA256.json").read_bytes())
    for name, expected in manifest.items():
        path = (PACKAGE / name).resolve()
        require(path.is_relative_to(PACKAGE) and path.is_file(), name)
        require(digest(path) == expected, name)
    print(f"Package SHA-256: {len(manifest)} files verified")

    candidate = next(PACKAGE.glob("Step19_*/game_runtime/v10_preview.py"))
    research_zip = ROOT / "research/2026-12-14/B12/B12_public_evidence.zip"
    run_path(str(candidate))["read_archive_adapter"](research_zip)
    members = {
        "V10_TRAIN_ROWS.json": "e79479d198669ecb1c909f08e7c508adea8ae5ddab76396670208a8cff78a678",
        "RUN_V10_TRAINING.py": "53797597ad9bb95281d6727765966c80aadfee1b92b24aca7f5d1f2fcacf2cb9",
    }
    with zipfile.ZipFile(research_zip) as z:
        for filename, expected in members.items():
            paths = [n for n in z.namelist() if n.endswith("/" + filename)]
            require(len(paths) == 1, filename)
            content = z.read(paths[0])
            require(hashlib.sha256(content).hexdigest() == expected, filename)
            if filename.endswith(".json"):
                rows = json.loads(content)
                require(len(rows) == len({row["id"] for row in rows}) == 252, "252 V10 training rows")
    print("Default V10 Epoch 1 adapter, training code and 252 training rows verified")

    pins = json.loads(next(PACKAGE.glob("Step19_*/MODEL_PINS.json")).read_bytes())
    config = pins["step19_7"]
    archive = ROOT / "training" / config["archive"]
    require(archive.is_file(), f"missing V04 archive: {config['archive']}")
    require(digest(archive) == config["archive_sha256"], "V04 adapter archive")
    train = (ROOT / "training" / "TRAIN.json").read_bytes()
    require(len(json.loads(train)) == 48, "48 training rows")
    with zipfile.ZipFile(archive) as z:
        require(z.testzip() is None and z.read("TRAIN.json") == train, "training archive")
        result = z.read("RESULT.json")
        require(hashlib.sha256(result).hexdigest() == config["result_sha256"], "V04 training result hash")
        require((ROOT / "training" / "RESULT.json").read_bytes() == result, "submitted V04 training result")
        for name, expected in config["adapter_files"].items():
            require(hashlib.sha256(z.read("ADAPTER/" + name)).hexdigest() == expected, f"V04 {name}")
    print("V04 adapter and 48 training rows verified")
    verify_training(pins, config, train)
    print("Original training ZIP, V03 parent and legacy V5 files verified; no weight updates")

    ppt = ROOT / "presentation" / "final-presentation.pptx"
    require(digest(ppt) == "ecb2bb12fd5183fa3201a4e4571e7fd9c1433c2b3feca67b0dead9c0869033f4", "presentation hash")
    with zipfile.ZipFile(ppt) as z:
        require(z.testzip() is None and "ppt/presentation.xml" in z.namelist(), "PPTX")
        deck = ElementTree.fromstring(z.read("ppt/presentation.xml"))
        slides = deck.findall(".//{http://schemas.openxmlformats.org/presentationml/2006/main}sldId")
        require(len(slides) == 22, "presentation slide count")
        require(z.read("ppt/media/image1.png") == (ppt.parent / "presentation-cover.png").read_bytes(),
                "presentation cover must match the public preview")
    print("Final presentation verified")

    evaluation = next(PACKAGE.glob("*/score_comparison.py")).parent
    with tempfile.TemporaryDirectory() as temp:
        clone = Path(temp) / "evaluation"
        shutil.copytree(evaluation, clone)
        result = subprocess.run(
            [sys.executable, "-X", "utf8", "score_comparison.py", "report"],
            cwd=clone, capture_output=True, encoding="utf-8", check=True,
        )
        scores = json.loads(result.stdout)
        require(scores["base"]["semantic_points"] == 16, "base score")
        require(scores["adapter"]["semantic_points"] == 10, "adapter score")
    print("Stored evaluation reproduced: base 16/18, adapter 10/18")

    latest = next(ROOT.glob("research/2026-12-12/*B9_4_3*/SUMMARY.json"))
    summary = json.loads(latest.read_bytes())
    require(summary["upgraded"]["json_valid"] == 20, "B9-4-3 JSON count")
    require(summary["upgraded"]["structural_match"] == 7, "B9-4-3 structural count")
    require(summary["game_runtime_modified"] is False, "experimental scope")
    print("B9-4-3 summary verified; no GPU generation or game launch performed")


if __name__ == "__main__":
    main()
