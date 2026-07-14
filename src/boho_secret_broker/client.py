"""Cross-platform CLI for the OpenSSH forced-command broker."""

from __future__ import annotations

import argparse
import base64
import getpass
import hashlib
import json
import os
import platform
import re
import shutil
import stat
# OpenSSH is the intended transport; subprocess calls use argv and never a local shell.
import subprocess  # nosec B404
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import __version__
from .errors import ClientError


MAX_REQUEST_BYTES = 1_048_576
MAX_FILE_BYTES = 524_288
TOKEN_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{2,127}$")
LOWER_TOKEN_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{2,127}$")
FIELD_ID_RE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
REMOTE_COMMAND_RE = re.compile(r"^[/A-Za-z0-9._-]+(?: [A-Za-z0-9._/-]+)*$")


def current_uid() -> int:
    getter = getattr(os, "getuid", None)
    if getter is None:
        raise ClientError("unsupported_platform", "POSIX ownership checks are unavailable")
    return int(getter())


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def state_root() -> Path:
    override = os.environ.get("BOHO_SECRET_BROKER_STATE")
    if override:
        return Path(override).expanduser()
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
        return base / "BohoSecretBroker"
    if platform.system() == "Darwin":
        return Path.home() / "Library" / "Application Support" / "BohoSecretBroker"
    base = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state"))
    return base / "boho-secret-broker"


def default_config_path() -> Path:
    return state_root() / "config.json"


def ensure_private_regular_file(path: Path, description: str) -> None:
    try:
        info = path.lstat()
    except OSError as exc:
        raise ClientError("file_unavailable", f"{description} is unavailable") from exc
    if path.is_symlink() or not stat.S_ISREG(info.st_mode):
        raise ClientError("unsafe_file", f"{description} must be a regular file")
    if os.name != "nt":
        if info.st_uid != current_uid():
            raise ClientError("unsafe_owner", f"{description} must be owned by the current user")
        if info.st_mode & 0o077:
            raise ClientError("unsafe_permissions", f"{description} must not be accessible by group or others")


def ensure_safe_regular_file(path: Path, description: str) -> None:
    try:
        info = path.lstat()
    except OSError as exc:
        raise ClientError("file_unavailable", f"{description} is unavailable") from exc
    if path.is_symlink() or not stat.S_ISREG(info.st_mode):
        raise ClientError("unsafe_file", f"{description} must be a regular file")
    if os.name != "nt" and (info.st_uid != current_uid() or info.st_mode & 0o022):
        raise ClientError("unsafe_permissions", f"{description} ownership or permissions are unsafe")


def write_log(event: str, outcome: str = "info", **metadata: Any) -> None:
    if not re.fullmatch(r"[a-z][a-z0-9_]{1,63}", event):
        raise ClientError("invalid_log_event", "log event is invalid")
    record: dict[str, Any] = {
        "timestamp": utc_now(),
        "event": event,
        "outcome": outcome,
        "process_id": os.getpid(),
    }
    for key, value in metadata.items():
        if not re.fullmatch(r"[a-z][a-z0-9_]{1,63}", key):
            raise ClientError("invalid_log_metadata", "log metadata key is invalid")
        if value is None or isinstance(value, (str, bool, int)):
            record[key] = value
        elif isinstance(value, list) and all(isinstance(item, str) for item in value):
            record[key] = value
        else:
            raise ClientError("invalid_log_metadata", "log metadata value is invalid")
    try:
        log_dir = state_root() / "logs"
        log_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        log_path = log_dir / "client.jsonl"
        if log_path.exists() and log_path.stat().st_size > 1_048_576:
            previous = log_path.with_suffix(".jsonl.previous")
            shutil.copyfile(log_path, previous)
            previous.chmod(0o600)
            log_path.write_text("", encoding="utf-8")
        with log_path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, separators=(",", ":"), ensure_ascii=True) + "\n")
        log_path.chmod(0o600)
    except OSError as exc:
        raise ClientError("log_failed", "metadata log is unavailable") from exc


def read_json(path: Path, description: str, *, private: bool = False) -> dict[str, Any]:
    if private:
        ensure_private_regular_file(path, description)
    try:
        document = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError as exc:
        raise ClientError("file_not_found", f"{description} was not found") from exc
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ClientError("invalid_json", f"{description} is not valid UTF-8 JSON") from exc
    if not isinstance(document, dict):
        raise ClientError("invalid_json", f"{description} must be a JSON object")
    return document


def load_host(config_path: Path, profile: str) -> dict[str, Any]:
    config = read_json(config_path.expanduser(), "broker config", private=True)
    if config.get("version") != 1 or not isinstance(config.get("hosts"), dict):
        raise ClientError("invalid_config", "broker config version or hosts is invalid")
    host_value = config["hosts"].get(profile)
    if not isinstance(host_value, dict):
        raise ClientError("unknown_host", f"host profile {profile!r} is not configured")
    host = dict(host_value)
    for key in ("host", "user", "identity_file", "known_hosts_file", "broker_command"):
        if not isinstance(host.get(key), str) or not host[key].strip():
            raise ClientError("invalid_config", f"host profile requires {key}")
    if not re.fullmatch(r"[A-Za-z0-9.-]+", host["host"]):
        raise ClientError("invalid_config", "host is invalid")
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*", host["user"]):
        raise ClientError("invalid_config", "user is invalid")
    if not REMOTE_COMMAND_RE.fullmatch(host["broker_command"]):
        raise ClientError("invalid_config", "broker_command contains unsafe characters")
    timeout = host.get("connect_timeout_seconds", 15)
    if not isinstance(timeout, int) or not 1 <= timeout <= 120:
        raise ClientError("invalid_config", "connect timeout must be between 1 and 120 seconds")
    host["connect_timeout_seconds"] = timeout
    identity = Path(host["identity_file"]).expanduser()
    known_hosts = Path(host["known_hosts_file"]).expanduser()
    if not identity.is_absolute() or not known_hosts.is_absolute():
        raise ClientError("invalid_config", "identity and known-hosts paths must be absolute")
    ensure_private_regular_file(identity, "broker identity")
    ensure_safe_regular_file(known_hosts, "known-hosts file")
    host["identity_file"] = str(identity)
    host["known_hosts_file"] = str(known_hosts)
    return host


def invoke(host: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    ssh = shutil.which("ssh")
    if not ssh:
        raise ClientError("ssh_unavailable", "OpenSSH client was not found on PATH")
    encoded = json.dumps(payload, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    if len(encoded) > MAX_REQUEST_BYTES:
        raise ClientError("request_too_large", "serialized request exceeds the size limit")
    command = [
        ssh,
        "-T",
        "-o", "BatchMode=yes",
        "-o", "IdentitiesOnly=yes",
        "-o", "StrictHostKeyChecking=yes",
        "-o", f"ConnectTimeout={host['connect_timeout_seconds']}",
        "-o", f"UserKnownHostsFile={host['known_hosts_file']}",
        "-i", host["identity_file"],
        f"{host['user']}@{host['host']}",
        host["broker_command"],
    ]
    write_log(
        "ssh_started",
        action=payload.get("action"),
        request_id=payload.get("request_id"),
        size_bytes=len(encoded),
    )
    try:
        result = subprocess.run(  # nosec B603
            command,
            input=encoded,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=host["connect_timeout_seconds"] + 30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        write_log("ssh_failed", "failure", action=payload.get("action"), request_id=payload.get("request_id"))
        raise ClientError("ssh_failed", "SSH transport failed") from exc
    write_log(
        "ssh_completed",
        "success" if result.returncode == 0 else "failure",
        action=payload.get("action"),
        request_id=payload.get("request_id"),
        exit_code=result.returncode,
        stdout_present=bool(result.stdout.strip()),
        stderr_present=bool(result.stderr.strip()),
    )
    if len(result.stdout) > 65_536:
        raise ClientError("invalid_response", "broker response exceeds the size limit")
    try:
        response = json.loads(result.stdout.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ClientError("invalid_response", "broker returned an invalid response") from exc
    if not isinstance(response, dict):
        raise ClientError("invalid_response", "broker returned an invalid response")
    if result.returncode != 0 or response.get("ok") is not True:
        code = response.get("error_code", "broker_rejected")
        message = response.get("error", "broker rejected the request")
        if not isinstance(code, str) or not isinstance(message, str):
            raise ClientError("invalid_response", "broker returned an invalid error")
        raise ClientError(code, message)
    return response


def validate_manifest(path: Path) -> dict[str, Any]:
    manifest = read_json(path.expanduser(), "request manifest")
    if manifest.get("protocol_version") != 1:
        raise ClientError("invalid_manifest", "manifest protocol_version must be 1")
    request_id = manifest.get("request_id")
    reference = manifest.get("reference")
    if not isinstance(request_id, str) or not TOKEN_RE.fullmatch(request_id):
        raise ClientError("invalid_manifest", "manifest request_id is invalid")
    if not isinstance(reference, str) or not LOWER_TOKEN_RE.fullmatch(reference):
        raise ClientError("invalid_manifest", "manifest reference is invalid")
    fields = manifest.get("fields")
    if not isinstance(fields, list) or not 1 <= len(fields) <= 32:
        raise ClientError("invalid_manifest", "manifest fields must contain between 1 and 32 items")
    seen: set[str] = set()
    for field in fields:
        if not isinstance(field, dict):
            raise ClientError("invalid_manifest", "each manifest field must be an object")
        field_id = field.get("id")
        kind = field.get("kind")
        if not isinstance(field_id, str) or not FIELD_ID_RE.fullmatch(field_id):
            raise ClientError("invalid_manifest", "manifest field id is invalid")
        if field_id in seen:
            raise ClientError("invalid_manifest", "manifest field ids must be unique")
        if kind not in {"secret", "text", "file_secret", "choice"}:
            raise ClientError("invalid_manifest", f"manifest field {field_id} kind is invalid")
        options = field.get("options")
        if kind == "choice" and (
            not isinstance(options, list)
            or not options
            or not all(isinstance(option, str) for option in options)
        ):
            raise ClientError("invalid_manifest", f"choice field {field_id} requires text options")
        if "value" in field:
            raise ClientError("manifest_contains_value", "request manifests must never contain values")
        seen.add(field_id)
    return manifest


def collect_fields(manifest: dict[str, Any]) -> list[dict[str, str]]:
    values: list[dict[str, str]] = []
    for field in manifest["fields"]:
        label = field.get("label", field["id"])
        kind = field["kind"]
        if kind == "secret":
            value = getpass.getpass(f"{label}: ")
        elif kind == "file_secret":
            selected = Path(input(f"{label} (local file): ").strip()).expanduser()
            try:
                raw = selected.read_bytes()
            except OSError as exc:
                raise ClientError("file_unavailable", f"unable to read file for field {field['id']}") from exc
            if len(raw) > 262_144:
                raise ClientError("file_too_large", f"file for field {field['id']} exceeds 256 KiB")
            try:
                value = raw.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise ClientError("invalid_file", f"file for field {field['id']} must be UTF-8 text") from exc
            if field.get("content_format") == "json":
                try:
                    json.loads(value)
                except json.JSONDecodeError as exc:
                    raise ClientError("invalid_file", f"file for field {field['id']} must contain valid JSON") from exc
        elif kind == "choice":
            options = field["options"]
            print(f"{label}: " + ", ".join(options))
            value = input("Choice: ")
            if value not in options:
                raise ClientError("invalid_choice", f"value for field {field['id']} is not allowed")
        else:
            value = input(f"{label}: ")
        if field.get("required", True) and not value:
            raise ClientError("required_field", f"field {field['id']} is required")
        values.append({"id": field["id"], "value": value})
    return values


def request_id(prefix: str) -> str:
    return f"{prefix}-{int(datetime.now(timezone.utc).timestamp() * 1000)}"


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description=__doc__)
    root.add_argument("--version", action="version", version=__version__)
    root.add_argument("--config", type=Path, default=default_config_path())
    root.add_argument("--host-profile", default="default")
    root.add_argument("--json", action="store_true", dest="json_output")
    commands = root.add_subparsers(dest="command", required=True)
    commands.add_parser("probe", help="report receiver capabilities without reading secrets")
    validate = commands.add_parser("validate", help="validate a value-free intake manifest")
    validate.add_argument("manifest", type=Path)
    store = commands.add_parser("store", help="interactively store a secret record")
    store.add_argument("manifest", type=Path)
    store.add_argument("--allow-overwrite", action="store_true")
    put_file = commands.add_parser("put-file", help="deliver a small file to a policy target")
    put_file.add_argument("target")
    put_file.add_argument("file", type=Path)
    put_file.add_argument("--allow-overwrite", action="store_true")
    return root


def print_result(response: dict[str, Any], json_output: bool) -> None:
    if json_output:
        print(json.dumps(response, separators=(",", ":"), ensure_ascii=True))
        return
    action = response.get("action", "request")
    result = response.get("result", "ok")
    print(f"{action}: {result}")


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        if args.command == "validate":
            manifest = validate_manifest(args.manifest)
            response = {
                "ok": True,
                "action": "validate",
                "request_id": manifest["request_id"],
                "reference": manifest["reference"],
                "field_ids": [field["id"] for field in manifest["fields"]],
            }
            print_result(response, args.json_output)
            return 0
        host = load_host(args.config, args.host_profile)
        if args.command == "probe":
            response = invoke(
                host,
                {"protocol_version": 1, "action": "capabilities", "request_id": request_id("probe")},
            )
        elif args.command == "store":
            manifest = validate_manifest(args.manifest)
            response = invoke(
                host,
                {
                    "protocol_version": 1,
                    "action": "store",
                    "request_id": manifest["request_id"],
                    "reference": manifest["reference"],
                    "allow_overwrite": args.allow_overwrite or manifest.get("allow_overwrite", False),
                    "fields": collect_fields(manifest),
                },
            )
        else:
            if not LOWER_TOKEN_RE.fullmatch(args.target):
                raise ClientError("invalid_target", "target must be a lowercase dotted identifier")
            try:
                content = args.file.expanduser().read_bytes()
            except OSError as exc:
                raise ClientError("file_unavailable", "unable to read the selected file") from exc
            if len(content) > MAX_FILE_BYTES:
                raise ClientError("file_too_large", "selected file exceeds 512 KiB")
            response = invoke(
                host,
                {
                    "protocol_version": 1,
                    "action": "put_file",
                    "request_id": request_id("put-file"),
                    "target": args.target,
                    "content_b64": base64.b64encode(content).decode("ascii"),
                    "content_sha256": hashlib.sha256(content).hexdigest(),
                    "allow_overwrite": args.allow_overwrite,
                },
            )
            content = b""
        print_result(response, args.json_output)
        return 0
    except ClientError as exc:
        try:
            write_log("client_failed", "failure", command=args.command, error_code=exc.code)
        except ClientError:
            pass
        if args.json_output:
            print(json.dumps({"ok": False, "error_code": exc.code, "error": str(exc)}))
        else:
            sys.stderr.write(f"Error [{exc.code}]: {exc}\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
