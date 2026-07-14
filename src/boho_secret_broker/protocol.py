"""Versioned request parsing and validation shared by broker receivers."""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import re
import secrets
import sys
from typing import Any

from .errors import BrokerError


PROTOCOL_VERSION = 1
MAX_REQUEST_BYTES = 1_048_576
MAX_FIELDS = 32
MAX_FIELD_VALUE_BYTES = 262_144
MAX_MANAGED_FILE_BYTES = 524_288
LOWER_TOKEN_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{2,127}$")
FIELD_ID_RE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{2,127}$")
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")


def read_request(stream: Any | None = None) -> dict[str, Any]:
    """Read exactly one bounded UTF-8 JSON request object."""
    if stream is None:
        stream = sys.stdin.buffer
    raw = stream.read(MAX_REQUEST_BYTES + 1)
    if len(raw) > MAX_REQUEST_BYTES:
        raise BrokerError("request_too_large", "request exceeds the size limit")
    if not raw:
        raise BrokerError("empty_request", "request body is empty")
    try:
        payload = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BrokerError("invalid_json", "request must be one UTF-8 JSON object") from exc
    if not isinstance(payload, dict):
        raise BrokerError("invalid_json", "request must be a JSON object")
    return payload


def validate_request(payload: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize one protocol-v1 request."""
    if payload.get("protocol_version") != PROTOCOL_VERSION:
        raise BrokerError("unsupported_protocol", f"protocol_version must be {PROTOCOL_VERSION}")
    action = payload.get("action")
    if action not in {"capabilities", "status", "store", "put_file"}:
        raise BrokerError("invalid_action", "action is not supported")
    request_id = payload.get("request_id")
    if not isinstance(request_id, str) or not REQUEST_ID_RE.fullmatch(request_id):
        raise BrokerError("invalid_request_id", "request_id is invalid")
    if action in {"capabilities", "status"}:
        return {"action": action, "request_id": request_id}
    if action == "put_file":
        return validate_file_request(payload, request_id)
    reference = payload.get("reference")
    if not isinstance(reference, str) or not LOWER_TOKEN_RE.fullmatch(reference):
        raise BrokerError("invalid_reference", "reference must be a lowercase dotted identifier")
    allow_overwrite = payload.get("allow_overwrite", False)
    if not isinstance(allow_overwrite, bool):
        raise BrokerError("invalid_overwrite", "allow_overwrite must be boolean")
    fields = payload.get("fields")
    if not isinstance(fields, list) or not 1 <= len(fields) <= MAX_FIELDS:
        raise BrokerError("invalid_fields", f"fields must contain between 1 and {MAX_FIELDS} items")
    normalized: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in fields:
        if not isinstance(item, dict):
            raise BrokerError("invalid_fields", "each field must be an object")
        field_id = item.get("id")
        value = item.get("value")
        if not isinstance(field_id, str) or not FIELD_ID_RE.fullmatch(field_id):
            raise BrokerError("invalid_field_id", "a field id is invalid")
        if field_id in seen:
            raise BrokerError("duplicate_field", "field ids must be unique")
        if not isinstance(value, str):
            raise BrokerError("invalid_field_value", f"field {field_id} must be text")
        if len(value.encode("utf-8")) > MAX_FIELD_VALUE_BYTES:
            raise BrokerError("field_too_large", f"field {field_id} exceeds the size limit")
        seen.add(field_id)
        normalized.append({"id": field_id, "value": value})
    return {
        "action": action,
        "request_id": request_id,
        "reference": reference,
        "allow_overwrite": allow_overwrite,
        "fields": normalized,
    }


def validate_file_request(payload: dict[str, Any], request_id: str) -> dict[str, Any]:
    """Validate and decode one policy-targeted managed-file request."""
    target = payload.get("target")
    encoded = payload.get("content_b64")
    digest = payload.get("content_sha256")
    overwrite = payload.get("allow_overwrite", False)
    if not isinstance(target, str) or not LOWER_TOKEN_RE.fullmatch(target):
        raise BrokerError("invalid_target", "target must be a lowercase dotted identifier")
    if not isinstance(encoded, str):
        raise BrokerError("invalid_content", "content_b64 must be text")
    if not isinstance(digest, str) or not SHA256_RE.fullmatch(digest):
        raise BrokerError("invalid_checksum", "content_sha256 must be a lowercase SHA-256 digest")
    if not isinstance(overwrite, bool):
        raise BrokerError("invalid_overwrite", "allow_overwrite must be boolean")
    try:
        content = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise BrokerError("invalid_content", "content_b64 is invalid") from exc
    if len(content) > MAX_MANAGED_FILE_BYTES:
        raise BrokerError("file_too_large", "managed file exceeds the size limit")
    if not secrets.compare_digest(hashlib.sha256(content).hexdigest(), digest):
        raise BrokerError("checksum_mismatch", "managed file checksum does not match")
    return {
        "action": "put_file",
        "request_id": request_id,
        "target": target,
        "content": content,
        "allow_overwrite": overwrite,
    }
