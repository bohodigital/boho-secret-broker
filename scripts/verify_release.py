"""Fail closed when a release tree contains unexpected files or secret-like data."""

from __future__ import annotations

import re
import sys
from pathlib import Path


ALLOWED_SUFFIXES = {".py", ".md", ".json", ".toml"}
ALLOWED_NAMES = {".gitattributes", ".gitignore", "LICENSE", "MANIFEST.in"}
ALLOWED_PATHS = {
    Path(".github/workflows/gui-screenshots.yml"),
    Path("scripts/capture_gui_headless.sh"),
}
SECRET_PATTERNS = {
    "private key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "AWS access key": re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    "GitHub token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
    "Slack token": re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{20,}\b"),
}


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
