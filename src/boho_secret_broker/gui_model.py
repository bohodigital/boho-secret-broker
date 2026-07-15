"""Side-effect-free helpers shared by the graphical broker client."""

from __future__ import annotations

import base64
import hashlib
import json
from copy import deepcopy
from pathlib import Path
from typing import Any, Mapping

from .client import FIELD_ID_RE, LOWER_TOKEN_RE, MAX_FILE_BYTES, TOKEN_RE, request_id
from .errors import ClientError


DEMO_MANIFEST: dict[str, Any] = {
    "protocol_version": 1,
    "request_id": "example-service-onboarding",
    "reference": "example.service.primary",
    "title": "Example service credential",
    "description": "Create or rotate one encrypted record without exposing its values.",
    "allow_overwrite": False,
    "fields": [
        {
            "id": "account",
            "kind": "text",
            "label": "Account label",
            "help": "A neutral name used inside the encrypted record.",
            "required": True,
        },
        {
            "id": "token",
            "kind": "secret",
            "label": "API token",
            "help": "Masked in the interface and never placed in command arguments.",
            "required": True,
        },
        {
            "id": "environment",
            "kind": "choice",
            "label": "Environment",
            "help": "A reviewed label, not a receiver path or command.",
            "required": True,
            "options": ["Production", "Staging", "Development"],
        },
    ],
}


def demo_manifest() -> dict[str, Any]:
    """Return a fresh, value-free manifest for offline demonstrations."""
    return deepcopy(DEMO_MANIFEST)


def validate_gui_manifest(manifest: Mapping[str, Any]) -> None:
    """Defensively validate manifests passed to GUI payload helpers."""
    if manifest.get("protocol_version") != 1:
        raise ClientError("invalid_manifest", "manifest protocol_version must be 1")
    if not isinstance(manifest.get("request_id"), str) or not TOKEN_RE.fullmatch(
        manifest["request_id"]
    ):
        raise ClientError("invalid_manifest", "manifest request_id is invalid")
    if not isinstance(manifest.get("reference"), str) or not LOWER_TOKEN_RE.fullmatch(
        manifest["reference"]
    ):
        raise ClientError("invalid_manifest", "manifest reference is invalid")
    fields = manifest.get("fields")
    if not isinstance(fields, list) or not 1 <= len(fields) <= 32:
        raise ClientError("invalid_manifest", "manifest fields must contain between 1 and 32 items")
    seen: set[str] = set()
    for field in fields:
        if not isinstance(field, dict):
            raise ClientError("invalid_manifest", "each manifest field must be an object")
        field_id = field.get("id")
        if not isinstance(field_id, str) or not FIELD_ID_RE.fullmatch(field_id):
            raise ClientError("invalid_manifest", "manifest field id is invalid")
        if field_id in seen:
            raise ClientError("invalid_manifest", "manifest field ids must be unique")
        if field.get("kind") not in {"secret", "text", "file_secret", "choice"}:
            raise ClientError("invalid_manifest", f"manifest field {field_id} kind is invalid")
        if field.get("kind") == "choice" and (
            not isinstance(field.get("options"), list)
            or not field["options"]
            or not all(isinstance(option, str) for option in field["options"])
        ):
            raise ClientError("invalid_manifest", f"choice field {field_id} requires text options")
        if "value" in field:
            raise ClientError("manifest_contains_value", "request manifests must never contain values")
        seen.add(field_id)


def collect_gui_fields(
    manifest: Mapping[str, Any], values: Mapping[str, str]
) -> list[dict[str, str]]:
    """Convert GUI field state into a validated protocol field list."""
    validate_gui_manifest(manifest)
    collected: list[dict[str, str]] = []
    for field in manifest["fields"]:
        field_id = field["id"]
        raw_value = values.get(field_id, "")
        if not isinstance(raw_value, str):
            raise ClientError("invalid_field_value", f"field {field_id} must be text")
        value = raw_value
        if field["kind"] == "file_secret" and raw_value:
            path = Path(raw_value).expanduser()
            try:
                content = path.read_bytes()
            except OSError as exc:
                raise ClientError("file_unavailable", f"unable to read file for field {field_id}") from exc
            if len(content) > 262_144:
                raise ClientError("file_too_large", f"file for field {field_id} exceeds 256 KiB")
            try:
                value = content.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise ClientError("invalid_file", f"file for field {field_id} must be UTF-8 text") from exc
            if field.get("content_format") == "json":
                try:
                    json.loads(value)
                except json.JSONDecodeError as exc:
                    raise ClientError(
                        "invalid_file", f"file for field {field_id} must contain valid JSON"
                    ) from exc
            content = b""
        if field.get("required", True) and not value:
            raise ClientError("required_field", f"field {field_id} is required")
        if field["kind"] == "choice" and value not in field.get("options", []):
            raise ClientError("invalid_choice", f"value for field {field_id} is not allowed")
        if len(value.encode("utf-8")) > 262_144:
            raise ClientError("field_too_large", f"field {field_id} exceeds 256 KiB")
        collected.append({"id": field_id, "value": value})
        value = ""
    return collected


def build_store_payload(
    manifest: Mapping[str, Any], values: Mapping[str, str], allow_overwrite: bool
) -> dict[str, Any]:
    """Build one protocol-v1 store payload from GUI state."""
    if not isinstance(allow_overwrite, bool):
        raise ClientError("invalid_overwrite", "allow_overwrite must be boolean")
    return {
        "protocol_version": 1,
        "action": "store",
        "request_id": manifest.get("request_id"),
        "reference": manifest.get("reference"),
        "allow_overwrite": allow_overwrite or manifest.get("allow_overwrite", False) is True,
        "fields": collect_gui_fields(manifest, values),
    }


def build_file_payload(target: str, path: Path, allow_overwrite: bool) -> dict[str, Any]:
    """Build one checksummed, alias-targeted managed-file payload."""
    if not LOWER_TOKEN_RE.fullmatch(target):
        raise ClientError("invalid_target", "target must be a lowercase dotted identifier")
    try:
        content = path.expanduser().read_bytes()
    except OSError as exc:
        raise ClientError("file_unavailable", "unable to read the selected file") from exc
    if len(content) > MAX_FILE_BYTES:
        raise ClientError("file_too_large", "selected file exceeds 512 KiB")
    payload = {
        "protocol_version": 1,
        "action": "put_file",
        "request_id": request_id("put-file"),
        "target": target,
        "content_b64": base64.b64encode(content).decode("ascii"),
        "content_sha256": hashlib.sha256(content).hexdigest(),
        "allow_overwrite": allow_overwrite,
    }
    content = b""
    return payload


def validate_target_alias(target: str) -> None:
    """Validate a managed-file alias without reading a local file."""
    if not LOWER_TOKEN_RE.fullmatch(target):
        raise ClientError("invalid_target", "target must be a lowercase dotted identifier")


def display_filename(path_text: str) -> str:
    """Return a filename-only display string so compact UI never exposes parent paths."""
    if not path_text:
        return "No file selected"
    return Path(path_text).name or "Selected file"
