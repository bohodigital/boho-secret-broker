"""POSIX forced-command receiver for encrypted records and policy-gated files."""

from __future__ import annotations

import argparse
import json
import os
import secrets
import shutil
import stat
# KeePassXC is invoked with argv and never through a shell.
import subprocess  # nosec B404
import sys
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from . import __version__
from .errors import BrokerError
from .policy import normalize_targets, validate_content
from .protocol import (
    MAX_MANAGED_FILE_BYTES,
    MAX_REQUEST_BYTES,
    PROTOCOL_VERSION,
    read_request,
    validate_request,
)

try:
    import fcntl
except ModuleNotFoundError:  # pragma: no cover - importable on non-POSIX clients
    fcntl = None  # type: ignore[assignment]


DATA_ROOT = Path(os.environ.get("BOHO_SECRET_BROKER_DATA_ROOT", "/var/lib/boho-secret-broker"))
RUNTIME_ROOT = Path(os.environ.get("BOHO_SECRET_BROKER_RUNTIME_ROOT", str(DATA_ROOT / "runtime")))
VAULT_PATH = Path(os.environ.get("BOHO_SECRET_BROKER_VAULT", str(DATA_ROOT / "secrets.kdbx")))
KEY_FILE_PATH = Path(os.environ.get("BOHO_SECRET_BROKER_KEY_FILE", str(DATA_ROOT / "secrets.keyfile")))
VAULT_LOCK_PATH = Path(os.environ.get("BOHO_SECRET_BROKER_VAULT_LOCK", str(DATA_ROOT / ".vault.lock")))
VAULT_BACKUP_PATH = Path(os.environ.get("BOHO_SECRET_BROKER_VAULT_BACKUP", str(DATA_ROOT / "secrets.previous.kdbx")))
FILE_LOCK_PATH = Path(os.environ.get("BOHO_SECRET_BROKER_FILE_LOCK", str(RUNTIME_ROOT / ".managed-files.lock")))
FILE_TARGETS_PATH = Path(os.environ.get("BOHO_SECRET_BROKER_FILE_TARGETS", "/etc/boho-secret-broker/file-targets.json"))
AUDIT_PATH = Path(os.environ.get("BOHO_SECRET_BROKER_AUDIT", str(RUNTIME_ROOT / "audit.jsonl")))
KEEPASSXC_CLI = os.environ.get("BOHO_SECRET_BROKER_KEEPASSXC_CLI", "/usr/bin/keepassxc-cli")


def current_uid() -> int:
    getter = getattr(os, "getuid", None)
    if getter is None:
        raise BrokerError("unsupported_receiver", "POSIX ownership checks are unavailable")
    return int(getter())


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def private_directory(path: Path) -> None:
    if path.exists() or path.is_symlink():
        info = path.lstat()
        if path.is_symlink() or not stat.S_ISDIR(info.st_mode) or info.st_uid != current_uid():
            raise BrokerError("unsafe_state", "receiver state directory is unsafe")
    else:
        path.mkdir(parents=True, exist_ok=False, mode=0o700)
    path.chmod(0o700)


def private_file(path: Path) -> None:
    if not path.exists() and not path.is_symlink():
        return
    info = path.lstat()
    if path.is_symlink() or not stat.S_ISREG(info.st_mode) or info.st_uid != current_uid() or info.st_nlink != 1:
        raise BrokerError("unsafe_state", "receiver state file is unsafe")
    path.chmod(0o600)


def require_posix() -> None:
    if fcntl is None or os.name != "posix":
        raise BrokerError("unsupported_receiver", "receiver requires a POSIX host")


def run_keepass(args: list[str], stdin_text: str | None = None) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(  # nosec B603
            [KEEPASSXC_CLI, *args],
            input=stdin_text,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise BrokerError("vault_unavailable", "KeePassXC backend is unavailable") from exc


def initialize_vault() -> None:
    require_posix()
    private_directory(DATA_ROOT)
    private_directory(RUNTIME_ROOT)
    if VAULT_PATH.exists() != KEY_FILE_PATH.exists():
        raise BrokerError("vault_inconsistent", "vault and keyfile must both exist or both be absent")
    if VAULT_PATH.exists():
        private_file(VAULT_PATH)
        private_file(KEY_FILE_PATH)
        private_file(VAULT_BACKUP_PATH)
        return
    key_fd = os.open(KEY_FILE_PATH, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(key_fd, "wb") as stream:
            stream.write(secrets.token_bytes(64))
            stream.flush()
            os.fsync(stream.fileno())
        result = run_keepass(["db-create", "--quiet", "--set-key-file", str(KEY_FILE_PATH), str(VAULT_PATH)])
        if result.returncode != 0 or not VAULT_PATH.exists():
            KEY_FILE_PATH.unlink(missing_ok=True)
            VAULT_PATH.unlink(missing_ok=True)
            raise BrokerError("vault_initialization_failed", "failed to initialize encrypted vault")
        private_file(VAULT_PATH)
        private_file(KEY_FILE_PATH)
    except Exception:
        KEY_FILE_PATH.unlink(missing_ok=True)
        raise


@contextmanager
def lock(path: Path) -> Iterator[None]:
    require_posix()
    private_directory(path.parent)
    private_file(path)
    flags = os.O_RDWR | os.O_CREAT
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(path, flags, 0o600)
    except OSError as exc:
        raise BrokerError("unsafe_state", "receiver lock file is unsafe") from exc
    try:
        with os.fdopen(fd, "r+") as stream:
            flock = getattr(fcntl, "flock")
            exclusive = getattr(fcntl, "LOCK_EX")
            flock(stream.fileno(), exclusive)
            yield
    finally:
        private_file(path)


def audit(event: str, request: dict[str, Any], outcome: str) -> None:
    private_directory(RUNTIME_ROOT)
    private_file(AUDIT_PATH)
    record = {
        "timestamp": utc_now(),
        "event": event,
        "outcome": outcome,
        "request_id": request.get("request_id", "unknown"),
        "reference": request.get("reference"),
        "target": request.get("target"),
        "field_ids": [item["id"] for item in request.get("fields", [])],
    }
    flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(AUDIT_PATH, flags, 0o600)
    except OSError as exc:
        raise BrokerError("unsafe_state", "receiver audit file is unsafe") from exc
    with os.fdopen(fd, "a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, separators=(",", ":"), ensure_ascii=True) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    private_file(AUDIT_PATH)


def entry_exists(reference: str) -> bool:
    result = run_keepass([
        "show", "--quiet", "--no-password", "--key-file", str(KEY_FILE_PATH),
        "--attributes", "Title", str(VAULT_PATH), reference,
    ])
    return result.returncode == 0


def store_secret(request: dict[str, Any]) -> dict[str, Any]:
    initialize_vault()
    reference = request["reference"]
    captured_at = utc_now()
    secret_document = {
        "format": "boho-secret-broker-record-v1",
        "reference": reference,
        "captured_at": captured_at,
        "fields": {item["id"]: item["value"] for item in request["fields"]},
    }
    value = json.dumps(secret_document, separators=(",", ":"), ensure_ascii=True)
    notes = json.dumps(
        {
            "format": "boho-secret-broker-metadata-v1",
            "request_id": request["request_id"],
            "captured_at": captured_at,
            "field_ids": [item["id"] for item in request["fields"]],
        },
        separators=(",", ":"),
        ensure_ascii=True,
    )
    with lock(VAULT_LOCK_PATH):
        exists = entry_exists(reference)
        if exists and not request["allow_overwrite"]:
            audit("store", request, "rejected_existing")
            raise BrokerError("reference_exists", "reference exists; explicitly enable overwrite to rotate")
        private_file(VAULT_BACKUP_PATH)
        temporary_backup = VAULT_BACKUP_PATH.with_name(
            f".{VAULT_BACKUP_PATH.name}.{secrets.token_hex(8)}.tmp"
        )
        try:
            shutil.copyfile(VAULT_PATH, temporary_backup, follow_symlinks=False)
            temporary_backup.chmod(0o600)
            os.replace(temporary_backup, VAULT_BACKUP_PATH)
        except OSError as exc:
            temporary_backup.unlink(missing_ok=True)
            raise BrokerError("vault_backup_failed", "unable to create encrypted vault backup") from exc
        private_file(VAULT_BACKUP_PATH)
        operation = "edit" if exists else "add"
        result = run_keepass(
            [
                operation, "--quiet", "--no-password", "--key-file", str(KEY_FILE_PATH),
                "--notes", notes, "--password-prompt", str(VAULT_PATH), reference,
            ],
            value + "\n",
        )
        value = ""
        secret_document.clear()
        if result.returncode != 0:
            shutil.copy2(VAULT_BACKUP_PATH, VAULT_PATH, follow_symlinks=False)
            private_file(VAULT_PATH)
            audit("store", request, "backend_failure")
            raise BrokerError("vault_write_failed", "vault write failed and backup was restored")
        audit("store", request, "rotated" if exists else "created")
    return {
        "ok": True,
        "action": "store",
        "request_id": request["request_id"],
        "reference": reference,
        "field_ids": [item["id"] for item in request["fields"]],
        "field_count": len(request["fields"]),
        "result": "rotated" if exists else "created",
    }


def safe_policy_file(path: Path) -> None:
    try:
        info = path.lstat()
    except OSError as exc:
        raise BrokerError("policy_unavailable", "managed-file policy is unavailable") from exc
    if path.is_symlink() or not stat.S_ISREG(info.st_mode):
        raise BrokerError("unsafe_policy", "managed-file policy must be a regular file")
    if info.st_uid not in {0, current_uid()} or info.st_mode & 0o022:
        raise BrokerError("unsafe_policy", "managed-file policy ownership or permissions are unsafe")


def load_targets() -> dict[str, dict[str, Any]]:
    safe_policy_file(FILE_TARGETS_PATH)
    try:
        document = json.loads(FILE_TARGETS_PATH.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BrokerError("invalid_policy", "managed-file policy is not valid UTF-8 JSON") from exc
    return normalize_targets(document)


def safe_parent(parent: Path) -> None:
    try:
        info = parent.lstat()
        resolved = parent.resolve(strict=True)
    except OSError as exc:
        raise BrokerError("unsafe_target", "managed-file target directory is unavailable") from exc
    if not stat.S_ISDIR(info.st_mode) or parent.is_symlink() or resolved != parent:
        raise BrokerError("unsafe_target", "managed-file target directory may not use symbolic links")
    if info.st_uid != current_uid() or info.st_mode & 0o022:
        raise BrokerError("unsafe_target", "managed-file target directory ownership or permissions are unsafe")


def safe_existing(path: Path, max_bytes: int) -> bool:
    if not path.exists() and not path.is_symlink():
        return False
    try:
        info = path.lstat()
    except OSError as exc:
        raise BrokerError("unsafe_target", "managed-file destination cannot be inspected") from exc
    if path.is_symlink() or not stat.S_ISREG(info.st_mode):
        raise BrokerError("unsafe_target", "managed-file destination must be a regular file")
    if info.st_uid != current_uid() or info.st_nlink != 1 or info.st_size > max_bytes:
        raise BrokerError("unsafe_target", "managed-file destination ownership, links, or size are unsafe")
    return True


def atomic_write(destination: Path, content: bytes, mode: int) -> None:
    parent = destination.parent
    temporary = parent / f".{destination.name}.broker-{secrets.token_hex(8)}.tmp"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(temporary, flags, mode)
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.chmod(mode)
        os.replace(temporary, destination)
        destination.chmod(mode)
        directory_fd = os.open(parent, os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    except OSError as exc:
        temporary.unlink(missing_ok=True)
        raise BrokerError("file_write_failed", "managed-file atomic write failed") from exc


def put_file(request: dict[str, Any]) -> dict[str, Any]:
    targets = load_targets()
    policy = targets.get(request["target"])
    if policy is None:
        audit("put_file", request, "rejected_unknown_target")
        raise BrokerError("unknown_target", "managed-file target is not allowed")
    content = request["content"]
    validate_content(content, policy)
    destination: Path = policy["path"]
    safe_parent(destination.parent)
    with lock(FILE_LOCK_PATH):
        exists = safe_existing(destination, policy["max_bytes"])
        if exists and not (policy["allow_overwrite"] and request["allow_overwrite"]):
            audit("put_file", request, "rejected_existing")
            raise BrokerError("file_exists", "client and host policy must allow overwrite")
        if exists and policy["backup"]:
            backup = destination.parent / f".{destination.name}.previous"
            safe_existing(backup, policy["max_bytes"])
            atomic_write(backup, destination.read_bytes(), policy["mode"])
        atomic_write(destination, content, policy["mode"])
    size = len(content)
    request["content"] = b""
    audit("put_file", request, "rotated" if exists else "created")
    return {
        "ok": True,
        "action": "put_file",
        "request_id": request["request_id"],
        "target": request["target"],
        "size_bytes": size,
        "checksum_verified": True,
        "result": "rotated" if exists else "created",
    }


def capabilities(request: dict[str, Any]) -> dict[str, Any]:
    try:
        count = len(load_targets())
        files_ready = True
    except BrokerError:
        count = 0
        files_ready = False
    return {
        "ok": True,
        "action": "capabilities",
        "request_id": request["request_id"],
        "protocol_version": PROTOCOL_VERSION,
        "actions": ["capabilities", "status", "store", "put_file"],
        "managed_files_ready": files_ready,
        "managed_file_target_count": count,
        "max_managed_file_bytes": MAX_MANAGED_FILE_BYTES,
        "max_request_bytes": MAX_REQUEST_BYTES,
        "result": "ok",
    }


def status(request: dict[str, Any]) -> dict[str, Any]:
    initialize_vault()
    result = run_keepass([
        "db-info", "--quiet", "--no-password", "--key-file", str(KEY_FILE_PATH), str(VAULT_PATH),
    ])
    if result.returncode != 0:
        raise BrokerError("vault_unhealthy", "vault health check failed")
    return {
        "ok": True,
        "action": "status",
        "request_id": request["request_id"],
        "vault_ready": True,
        "result": "ok",
    }


def main(argv: list[str] | None = None) -> int:
    os.umask(0o077)
    arguments = sys.argv[1:] if argv is None else argv
    if arguments:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--version", action="version", version=__version__)
        parser.add_argument("--check-policy", action="store_true")
        options = parser.parse_args(arguments)
        if options.check_policy:
            try:
                count = len(load_targets())
                print(json.dumps({"ok": True, "target_count": count}))
                return 0
            except BrokerError as exc:
                print(json.dumps({"ok": False, "error_code": exc.code, "error": str(exc)}))
                return 1
    request: dict[str, Any] = {}
    try:
        request = validate_request(read_request())
        handlers = {
            "capabilities": capabilities,
            "status": status,
            "store": store_secret,
            "put_file": put_file,
        }
        response = handlers[request["action"]](request)
        sys.stdout.write(json.dumps(response, separators=(",", ":"), ensure_ascii=True) + "\n")
        return 0
    except BrokerError as exc:
        response = {
            "ok": False,
            "request_id": request.get("request_id", "unknown"),
            "error_code": exc.code,
            "error": str(exc),
        }
        sys.stdout.write(json.dumps(response, separators=(",", ":"), ensure_ascii=True) + "\n")
        return 1
    except Exception:
        response = {
            "ok": False,
            "request_id": request.get("request_id", "unknown"),
            "error_code": "unexpected_failure",
            "error": "unexpected broker failure; inspect receiver logs locally",
        }
        sys.stdout.write(json.dumps(response, separators=(",", ":"), ensure_ascii=True) + "\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
