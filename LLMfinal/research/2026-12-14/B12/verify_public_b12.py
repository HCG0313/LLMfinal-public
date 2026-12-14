"""Verify the redacted B12 evidence and optionally extract it without running model code."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import stat
import zipfile


def require(condition, message):
    if not condition:
        raise SystemExit(f"FAIL: {message}")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_item(archive, name):
    return json.loads(archive.read(name))


def locate(manifest, *parts):
    candidates = [name for name in manifest if all(part in name for part in parts)]
    require(len(candidates) == 1, "expected one match for " + ", ".join(parts))
    return candidates[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extract", type=Path, help="new output directory outside this checkout")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    target = args.extract.resolve() if args.extract else None
    if target:
        require(not target.exists() and not target.is_relative_to(root.parents[3]), "use a new directory outside the checkout")
    with zipfile.ZipFile(root / "B12_public_evidence.zip") as archive:
        manifest = read_item(archive, "PUBLIC_MANIFEST.json")
        names = archive.namelist()
        require(len(names) == len(set(names)) and set(names) == set(manifest) | {"PUBLIC_MANIFEST.json"}, "ZIP inventory")
        for name, expected in manifest.items():
            path = PurePosixPath(name)
            meta = archive.getinfo(name)
            require(not path.is_absolute() and path.parts[0] == "outputs" and ".." not in path.parts
                    and ":" not in name and "\\" not in name and not stat.S_ISLNK(meta.external_attr >> 16), name)
            data = archive.read(name)
            require(len(data) == expected["bytes"] and sha(data) == expected["sha256"], name)

        train = read_item(archive, locate(manifest, "STEP_B11_6_1_", "/V10_TRAIN_ROWS.json"))
        require(len(train) == len({row["id"] for row in train}) == 252, "V10 unique training rows")
        checkpoints = read_item(archive, locate(manifest, "STEP_B12_1_", "/CHECKPOINT_REPORT.json"))
        require(len(checkpoints) == 5, "five research checkpoints")
        for record in checkpoints.values():
            name = record["relative_directory"] + "/adapter_model.safetensors"
            require(sha(archive.read(name)) == record["files"]["adapter_model.safetensors"]["sha256"], name)
        cases = [locate(manifest, "STEP_B11_6_5_3_", f"/ACTUAL_{case}.json")
                 for case in ("SH02", "SH35", "SH41", "SH51")]
        responses = [row for name in cases for row in read_item(archive, name)]
        require(len(responses) == 8 and all(row["technical_pass"] and not row["production_approved"]
                                           for row in responses), "eight archived API responses")

        if target:
            target.mkdir(parents=True, exist_ok=False)
            for name in manifest:
                dest = target.joinpath(*PurePosixPath(name).parts)
                dest.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(name) as source, dest.open("xb") as sink:
                    shutil.copyfileobj(source, sink)
    print(f"Public B12: {len(manifest)} verified files, 252 training rows, 5 checkpoints, 8 archived API responses")
    print("No training or GPU inference performed.")


if __name__ == "__main__":
    main()
