"""Pure managed-file policy normalization and payload validation."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .errors import BrokerError
from .protocol import LOWER_TOKEN_RE, MAX_MANAGED_FILE_BYTES


def normalize_targets(document: object) -> dict[str, dict[str, Any]]:
    """Normalize a parsed version-1 target policy without touching the filesystem."""
    if not isinstance(document, dict) or document.get("version") != 1:
        raise BrokerError("invalid_policy", "managed-file policy version is invalid")
    targets = document.get("targets")
    if not isinstance(targets, dict):
        raise BrokerError("invalid_policy", "managed-file policy has no targets")
    normalized: dict[str, dict[str, Any]] = {}
    for target_id, value in targets.items():
        if not isinstance(target_id, str) or not LOWER_TOKEN_RE.fullmatch(target_id):
            raise BrokerError("invalid_policy", "managed-file policy contains an invalid target id")
        if not isinstance(value, dict) or not isinstance(value.get("path"), str):
            raise BrokerError("invalid_policy", f"target {target_id} has no path")
        destination = Path(value["path"])
        if not destination.is_absolute() or ".." in destination.parts:
            raise BrokerError("invalid_policy", f"target {target_id} path must be absolute")
        mode = value.get("mode", "0600")
        if not isinstance(mode, str) or not re.fullmatch(r"0[46]00", mode):
            raise BrokerError("invalid_policy", f"target {target_id} mode must be 0400 or 0600")
        max_bytes = value.get("max_bytes", MAX_MANAGED_FILE_BYTES)
        if not isinstance(max_bytes, int) or not 1 <= max_bytes <= MAX_MANAGED_FILE_BYTES:
            raise BrokerError("invalid_policy", f"target {target_id} max_bytes is invalid")
        content_format = value.get("content_format", "binary")
        if content_format not in {"binary", "json", "utf8"}:
            raise BrokerError("invalid_policy", f"target {target_id} content_format is invalid")
        normalized[target_id] = {
            "path": destination,
            "mode": int(mode, 8),
            "max_bytes": max_bytes,
            "content_format": content_format,
            "allow_overwrite": value.get("allow_overwrite", False) is True,
            "backup": value.get("backup", True) is True,
        }
    return normalized


def validate_content(content: bytes, policy: dict[str, Any]) -> None:
    """Validate managed-file bytes against a normalized host policy."""
    if len(content) > policy["max_bytes"]:
        raise BrokerError("file_too_large", "managed file exceeds target size limit")
    if policy["content_format"] == "binary":
        return
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise BrokerError("invalid_file", "managed file must be valid UTF-8") from exc
    if policy["content_format"] == "json":
        try:
            json.loads(text)
        except json.JSONDecodeError as exc:
            raise BrokerError("invalid_file", "managed file must contain valid JSON") from exc
