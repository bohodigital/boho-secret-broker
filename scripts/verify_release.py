"""Fail closed when a release tree contains unexpected files or secret-like data."""

from __future__ import annotations

import re
import struct
import sys
from pathlib import Path


ALLOWED_SUFFIXES = {".py", ".md", ".json", ".toml"}
ALLOWED_NAMES = {".gitattributes", ".gitignore", "LICENSE", "MANIFEST.in"}
ALLOWED_PATHS = {
    Path(".github/ISSUE_TEMPLATE/bug.yml"),
    Path(".github/ISSUE_TEMPLATE/config.yml"),
    Path(".github/ISSUE_TEMPLATE/feature.yml"),
    Path(".github/dependabot.yml"),
    Path(".github/workflows/ci.yml"),
    Path(".github/workflows/gui-screenshots.yml"),
    Path("scripts/capture_gui_headless.sh"),
}
ALLOWED_PNGS = {
    Path("docs/images/boho-secret-broker-connection.png"),
    Path("docs/images/boho-secret-broker-file.png"),
    Path("docs/images/boho-secret-broker-overview.png"),
    Path("docs/images/boho-secret-broker-store.png"),
}
SECRET_PATTERNS = {
    "private key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "AWS access key": re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    "GitHub token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
    "Slack token": re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{20,}\b"),
}
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
PNG_METADATA_CHUNKS = {b"eXIf", b"iCCP", b"iTXt", b"tEXt", b"tIME", b"zTXt"}


def validate_png(path: Path, relative: Path) -> list[str]:
    """Validate the exact public screenshots and reject embedded metadata."""
    raw = path.read_bytes()
    failures: list[str] = []
    if len(raw) > 2_500_000:
        failures.append(f"PNG exceeds 2.5 MB: {relative}")
    if not raw.startswith(PNG_SIGNATURE):
        return [f"invalid PNG signature: {relative}"]
    offset = len(PNG_SIGNATURE)
    saw_header = False
    saw_end = False
    while offset + 12 <= len(raw):
        length = struct.unpack(">I", raw[offset : offset + 4])[0]
        chunk_type = raw[offset + 4 : offset + 8]
        chunk_end = offset + 12 + length
        if chunk_end > len(raw):
            failures.append(f"truncated PNG chunk: {relative}")
            break
        if chunk_type in PNG_METADATA_CHUNKS:
            failures.append(f"PNG metadata chunk is not allowed: {relative}")
        if chunk_type == b"IHDR":
            width, height = struct.unpack(">II", raw[offset + 8 : offset + 16])
            if (width, height) != (1180, 720):
                failures.append(f"unexpected PNG dimensions: {relative}")
            saw_header = True
        if chunk_type == b"IEND":
            saw_end = True
            break
        offset = chunk_end
    if not saw_header or not saw_end:
        failures.append(f"PNG is missing required chunks: {relative}")
    return failures


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    failures: list[str] = []
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if ".git" in relative.parts:
            continue
        if path.is_symlink():
            failures.append(f"symbolic link is not allowed: {relative}")
            continue
        if path.is_dir():
            if path.name in {
                ".git",
                ".mypy_cache",
                ".pytest_cache",
                ".ruff_cache",
                "__pycache__",
                "build",
                "dist",
            } or path.name.endswith(".egg-info"):
                failures.append(f"generated/private directory is not allowed: {relative}")
            continue
        if path.suffix.lower() == ".png":
            if relative not in ALLOWED_PNGS:
                failures.append(f"unexpected PNG: {relative}")
            else:
                failures.extend(validate_png(path, relative))
            continue
        if (
            relative not in ALLOWED_PATHS
            and path.name not in ALLOWED_NAMES
            and path.suffix not in ALLOWED_SUFFIXES
        ):
            failures.append(f"unexpected file type: {relative}")
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            failures.append(f"non-UTF-8 file: {relative}")
            continue
        for label, pattern in SECRET_PATTERNS.items():
            if pattern.search(text):
                failures.append(f"{label} pattern found: {relative}")
    if failures:
        for failure in failures:
            print(failure, file=sys.stderr)
        return 1
    print("release tree contains only expected UTF-8 source and documentation files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
