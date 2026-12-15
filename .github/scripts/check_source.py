"""Read-only syntax and local-link checks for the tracked submission.

The link checker supports inline Markdown links/images and quoted HTML href/src
in tracked Markdown documents. It is not a full Markdown renderer and does
not fetch external URLs.
"""
import json
import posixpath
import re
import subprocess
import unicodedata
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
DOCS = (
    "README.md",
    "LLMfinal/README.md",
    "LLMfinal/docs/README.md",
    "LLMfinal/docs/reproduce.md",
    "LLMfinal/docs/architecture.md",
    "LLMfinal/docs/data-inventory.md",
    "LLMfinal/docs/development-log.md",
    "LLMfinal/package/README.md",
    "LLMfinal/presentation/README.md",
    "LLMfinal/training/README.md",
    "LLMfinal/training/v10-epoch1/README.md",
    "LLMfinal/research/README.md",
    "LLMfinal/research/v10-game-preview/README.md",
    "LLMfinal/research/2026-12-14/B12/README.md",
    "LLMfinal/research/2026-12-15/B13.md",
)
FENCE = re.compile(r"^\s{0,3}(" + chr(96) + r"{3,}|~{3,})")
INLINE = re.compile(r"\]\(([^)\n]+)\)|(?:href|src)=[\"']([^\"']+)[\"']")
HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(.+?)\s*$")


def prose(content):
    fence = None
    for line in content.splitlines():
        match = FENCE.match(line)
        if match:
            marker = match.group(1)
            if fence is None:
                fence = marker
            elif marker[0] == fence[0] and len(marker) >= len(fence):
                fence = None
            continue
        if fence is None:
            yield line


def anchors(content):
    result = set()
    for line in prose(content):
        heading = HEADING.match(line)
        if heading:
            name = heading.group(1).strip().rstrip("#").strip().lower()
            name = "".join(ch for ch in name if unicodedata.category(ch)[0] in "LN" or ch in "_- ")
            slug = name.replace(" ", "-")
            candidate = slug
            index = 1
            while candidate in result:
                candidate = f"{slug}-{index}"
                index += 1
            result.add(candidate)
    return result


def local_links(content):
    for line in prose(content):
        for match in INLINE.finditer(line):
            raw = (match.group(1) or match.group(2)).strip()
            if raw.startswith("<") and raw.endswith(">"):
                raw = raw[1:-1]
            parsed = urlsplit(raw)
            if not parsed.scheme and not parsed.netloc:
                yield raw, parsed


def check_links(root, files, docs):
    directories = {str(parent) for name in files for parent in PurePosixPath(name).parents}
    errors = []
    count = 0
    for name in docs:
        if name not in files:
            errors.append(f"{name}: required document missing")
            continue
        for raw, parsed in local_links((root / name).read_text(encoding="utf-8-sig")):
            count += 1
            path = unquote(parsed.path)
            target = posixpath.normpath(posixpath.join(posixpath.dirname(name), path)) if path else name
            if target not in files and target not in directories:
                errors.append(f"{name}: broken local link {raw}")
                continue
            if parsed.fragment:
                document = target if target in files else target.rstrip("/") + "/README.md"
                if document in files and document.lower().endswith(".md"):
                    if unquote(parsed.fragment) not in anchors((root / document).read_text(encoding="utf-8-sig")):
                        errors.append(f"{name}: unknown heading {raw}")
    return count, errors


def main():
    raw = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    files = {name for name in raw.decode("utf-8").split("\0") if name}
    errors = []
    counts = {"Python": 0, "JSON": 0}
    for name in sorted(files):
        path = ROOT / name
        try:
            if name.endswith(".py"):
                compile(path.read_bytes(), name, "exec", dont_inherit=True)
                counts["Python"] += 1
            elif name.endswith(".json"):
                json.loads(path.read_text(encoding="utf-8-sig"))
                counts["JSON"] += 1
        except (OSError, UnicodeError, ValueError, SyntaxError) as exc:
            errors.append(f"{name}: {exc}")
    docs = sorted(set(DOCS) | {name for name in files if name.lower().endswith(".md")})
    links, link_errors = check_links(ROOT, files, docs)
    errors.extend(link_errors)
    print(f"Parsed {counts['Python']} Python files and {counts['JSON']} JSON files.")
    print(f"Checked {links} local links in {len(docs)} tracked Markdown documents.")
    if errors:
        for error in errors:
            print(f"FAIL: {error}")
        return 1
    print("Source and document checks passed; no model generation performed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
