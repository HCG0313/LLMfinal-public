"""Restore exact V10 research inputs from the owner's two original B12 archives.
No model download, training, inference, or modification of existing workspaces.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import stat
import zipfile
from collections import Counter
import io

B12_SHA = "3009c9c778325adf046cd1444eb03f63f69b5be62e7570e5e69ce27addab8df4"
CONSOLIDATED_SHA = "7cde665ebec2c4fa0efa5fdf68958783a0dec7cd181fc01ab9cd7eec2fa56878"
SCRIPT_SHA = "53797597ad9bb95281d6727765966c80aadfee1b92b24aca7f5d1f2fcacf2cb9"
ROWS_SHA = "e79479d198669ecb1c909f08e7c508adea8ae5ddab76396670208a8cff78a678"
RETENTION_SHA = "5e9e81133c16db44f6d38b989ea57f550583103daba281fbc175727e765c7c55"
MODEL_PINS_SHA = "859a6ca9ec4bb1831ab4a8a497a456f2969f36f5b45271d8d7ed1afb82aba591"
TRAIN_STAGE = "outputs/STEP_B11_6_2_SCHOOL_V10_QLORA_FIXED_20261214_193635_CciP9v"
MODEL_PINS = "LLM/_UPGRADE_STAGE_STEP19_9_6_2_V07_20261211/MODEL_PINS.json"
RETENTION = "B11_5_3_RETENTION_REVIEW_20261214_191923_FmlSyB.zip"
STAGES = {
    "STEP_B11_6_1_SCHOOL_V10_ADVANCED_DATASET_20261214_193145_044708": 11,
    "STEP_B11_4_SCHOOL_QLORA_20261214_183633_7rwdRW": 18,
    "STEP_B9_4_3_SCHOOL_COMPACT_MENTOR_20261212_212752_949778": 12,
    "STEP_B8_2_2_SCHOOL_CORRECTION_DESIGN_20261212_202743_770630": 6,
    "STEP_B11_3_SCHOOL_TARGETED_FINANCIAL_SFT_DATASET_20261214_183000_667539": 11,
    "STEP_B8_3_4_4_SCHOOL_EXTENDED_LINEAGE_20261212_205024_571054": 9,
    "STEP_B11_5_3_SCHOOL_RETENTION_20261214_191923_FmlSyB": 15,
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def checked_read(archive, name):
    path = PurePosixPath(name)
    meta = archive.getinfo(name)
    require(not path.is_absolute() and ".." not in path.parts and
            str(path) == name and ":" not in name and "\\" not in name and
            not meta.is_dir() and not stat.S_ISLNK(meta.external_attr >> 16),
            "unsafe archive member: " + name)
    return archive.read(name)


def verify_archive(archive, manifest_name, count):
    manifest = json.loads(checked_read(archive, manifest_name))["files"]
    names = archive.namelist()
    require(len(names) == len(set(names)) and set(names) == set(manifest) | {manifest_name}
            and len(manifest) == count, "archive inventory mismatch")
    for name, record in manifest.items():
        data = checked_read(archive, name)
        require(len(data) == record["bytes"] and sha(data) == record["sha256"], name)
    return manifest


def recover(b12_path, consolidated_path, target):
    target = target.resolve()
    require(not target.exists() and target.parent.is_dir(), "choose a new workspace in an existing parent")
    require(digest(b12_path) == B12_SHA, "B12 original SHA-256 mismatch")
    require(digest(consolidated_path) == CONSOLIDATED_SHA, "consolidated SHA-256 mismatch")
    files = {}
    with zipfile.ZipFile(b12_path) as b12, zipfile.ZipFile(consolidated_path) as merged:
        verify_archive(b12, "B12_ARCHIVE_MANIFEST.json", 521)
        verify_archive(merged, "CONSOLIDATION_MANIFEST.json", 1631)
        pins = json.loads(checked_read(b12, TRAIN_STAGE + "/SOURCE_PINS.json"))
        previous = {PurePosixPath(k).name: v for k, v in pins["previous_sources"].items()}
        require(set(previous) == set(STAGES) and len(pins["previous_sources"]) == len(STAGES), "source stage inventory")
        for stage, count in STAGES.items():
            prefix = "outputs/" + stage + "/"
            raw = checked_read(b12, prefix + "MANIFEST.json")
            entries = json.loads(raw)["files"]
            require(entries == previous[stage] and len(entries) == count, "stage manifest mismatch: " + stage)
            files["LLM/" + prefix + "MANIFEST.json"] = raw
            for name, expected in entries.items():
                path = prefix + name
                data = checked_read(b12, path)
                require(sha(data) == expected, path)
                files["LLM/" + path] = data
        nested = files["LLM/outputs/" + next(s for s in STAGES if "RETENTION" in s) + "/" + RETENTION]
        require(sha(nested) == RETENTION_SHA, "retention archive SHA-256 mismatch")
        with zipfile.ZipFile(io.BytesIO(nested)) as review:
            meta = json.loads(checked_read(review, "REVIEW_MANIFEST.json"))
            require(len(review.namelist()) == 3 and set(review.namelist()) == set(meta["files"]) | {"REVIEW_MANIFEST.json"}, "retention inventory")
            for name, expected in meta["files"].items():
                require(sha(checked_read(review, name)) == expected, name)
        prefix = "LLM/outputs/" + next(s for s in STAGES if "ADVANCED_DATASET" in s) + "/"
        rows_raw = files[prefix + "V10_TRAIN_ROWS.json"]
        rows = json.loads(rows_raw)
        features = json.loads(files[prefix + "V10_TOKENIZED_ROWS.json"])
        require(sha(rows_raw) == ROWS_SHA and len(rows) == len(features) == 252 and
                len({r["id"] for r in rows}) == 252 and {r["id"] for r in rows} == {r["id"] for r in features}, "training row mismatch")
        require(Counter(r["dataset_group"] for r in rows) == {"v09_replay": 111, "financial_knowledge": 55, "historical_judgment": 50, "advanced_correction": 36}, "training groups mismatch")
        require(sum(sum(t != -100 for t in r["labels"][1:]) for r in features) == 21853, "stored assistant tokens mismatch")
        script = checked_read(b12, TRAIN_STAGE + "/RUN_V10_TRAINING.py")
        require(sha(script) == SCRIPT_SHA, "training script SHA-256 mismatch")
        files["LLM/outputs/V10_RETRAIN_RUN/RUN_V10_TRAINING.py"] = script
        raw = checked_read(merged, MODEL_PINS)
        require(sha(raw) == MODEL_PINS_SHA, "historical MODEL_PINS mismatch")
        require(json.loads(raw)["source_pins"] == pins["base_model_pins"], "base pins mismatch")
        files[MODEL_PINS] = raw
    require(len(files) == 91, "restored file inventory mismatch")
    target.mkdir(exist_ok=False)
    for name, data in files.items():
        dest = target.joinpath(*PurePosixPath(name).parts)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as stream:
            stream.write(data)
        require(digest(dest) == sha(data), name)
    report = {"status": "INPUTS_RESTORED", "source_stage_counts": STAGES,
              "source_members": 82, "stage_manifests": 7, "restored_payload_files": 91,
              "training_rows": 252, "stored_assistant_tokens_per_epoch": 21853,
              "files": {name: sha(data) for name, data in files.items()},
              "base_and_legacy_model_files_restored": False, "tokenizer_reexecuted": False,
              "training_executed": False, "production_approved": False}
    with (target / "RECOVERY_REPORT.json").open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
    print("V10_INPUTS_RESTORED: 82 source members + 7 manifests + 1 original script + 1 historical model pin = 91")
    print("252 rows; 21853 stored assistant tokens per epoch. No model load or training.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--b12", type=Path, required=True)
    parser.add_argument("--consolidated", type=Path, required=True)
    parser.add_argument("--workspace", type=Path, required=True)
    args = parser.parse_args()
    try:
        recover(args.b12, args.consolidated, args.workspace)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        parser.exit(1, f"FAIL: {exc}\n")


if __name__ == "__main__":
    main()
