"""Pin the research adapter independently of the V07 submission model."""

import hashlib
import json
from pathlib import Path
from zipfile import ZipFile


V10_ARM = "v10_epoch1"
V10_NAME = "buffett_v10_financial_epoch1"
V10_PORT = 8768
MEMBER_ROOT = (
    "outputs/STEP_B11_6_2_SCHOOL_V10_QLORA_FIXED_20261214_193635_CciP9v/"
    "V10_FINANCIAL_EPOCH1"
)
PINS = {
    "adapter_config.json": "af217df8159ca2fe08d60a0e4d8ca23bbacd7794a73988831775087b4aca8ddb",
    "adapter_model.safetensors": "c7ccc4a72ee84156c4f425f2a22c0ee1360c7f917bba8919eed09d6b4519fb0e",
}


def validate_adapter(directory):
    directory = Path(directory)
    for name, expected in PINS.items():
        artifact = directory / name
        if not artifact.is_file() or artifact.is_symlink():
            raise ValueError(f"Missing or unsafe V10 file: {name}")
        with artifact.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                raise ValueError(f"V10 checkpoint hash mismatch: {name}")
    cfg = json.loads((directory / "adapter_config.json").read_bytes())
    if (cfg.get("peft_type"), cfg.get("task_type"), cfg.get("r"), cfg.get("lora_alpha"),
        set(cfg.get("target_modules", ()))) != ("LORA", "CAUSAL_LM", 8, 16, {"q_proj", "v_proj"}):
        raise ValueError("V10 adapter configuration mismatch")
    return directory


def read_archive_adapter(archive_path):
    with ZipFile(archive_path) as archive:
        members = [f"{MEMBER_ROOT}/{name}" for name in PINS]
        available = archive.namelist()
        if any(available.count(member) != 1 for member in members):
            raise ValueError("V10 archive members must each occur once")
        blobs = {name: archive.read(f"{MEMBER_ROOT}/{name}") for name in PINS}
    for name, blob in blobs.items():
        if hashlib.sha256(blob).hexdigest() != PINS[name]:
            raise ValueError(f"V10 archive member hash mismatch: {name}")
    return blobs


def extract_adapter(archive_path, directory):
    directory = Path(directory)
    if directory.exists():
        return validate_adapter(directory)
    blobs = read_archive_adapter(archive_path)
    directory.mkdir(parents=True)
    for name, blob in blobs.items():
        with (directory / name).open("xb") as target:
            target.write(blob)
    return validate_adapter(directory)
