"""Install a dedicated forced-command public key on a receiver account."""

from __future__ import annotations

import argparse
import os
import re
import secrets
import stat
import sys
from pathlib import Path


PUBLIC_KEY_RE = re.compile(r"^ssh-ed25519 [A-Za-z0-9+/=]+ boho-secret-broker$")
COMMAND_RE = re.compile(r"^/[A-Za-z0-9._/-]+(?: [A-Za-z0-9._/-]+)*$")


def current_uid() -> int:
    getter = getattr(os, "getuid", None)
    if getter is None:
        raise RuntimeError("POSIX ownership checks are unavailable")
    return int(getter())


def atomic_write(path: Path, content: str) -> None:
    temporary = path.parent / f".{path.name}.{secrets.token_hex(8)}.tmp"
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        path.chmod(0o600)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--receiver-command",
        default="/usr/local/bin/boho-secret-broker-receiver",
    )
    args = parser.parse_args(argv)
    if os.name != "posix":
        parser.error("authorized-key installation requires a POSIX receiver")
    if not COMMAND_RE.fullmatch(args.receiver_command):
        parser.error("receiver-command is invalid")
    public_key = sys.stdin.read(16_384).strip()
    if not PUBLIC_KEY_RE.fullmatch(public_key):
        sys.stderr.write("Rejected invalid broker public key.\n")
        return 1
    ssh_dir = Path.home() / ".ssh"
    if ssh_dir.exists():
        info = ssh_dir.lstat()
        if ssh_dir.is_symlink() or not stat.S_ISDIR(info.st_mode) or info.st_uid != current_uid():
            sys.stderr.write("Unsafe SSH directory.\n")
            return 1
    else:
        ssh_dir.mkdir(mode=0o700)
    ssh_dir.chmod(0o700)
    authorized_keys = ssh_dir / "authorized_keys"
    if authorized_keys.exists() or authorized_keys.is_symlink():
        info = authorized_keys.lstat()
        if authorized_keys.is_symlink() or not stat.S_ISREG(info.st_mode) or info.st_uid != current_uid():
            sys.stderr.write("Unsafe authorized_keys file.\n")
            return 1
        existing = authorized_keys.read_text(encoding="utf-8")
    else:
        existing = ""
    line = f'restrict,command="{args.receiver_command}" {public_key}'
    broker_lines = [item for item in existing.splitlines() if item.endswith(" boho-secret-broker")]
    if broker_lines and line not in broker_lines:
        sys.stderr.write("A different broker key is already installed; rotate it manually.\n")
        return 1
    lines = existing.splitlines()
    if line not in lines:
        lines.append(line)
        atomic_write(authorized_keys, "\n".join(lines) + "\n")
    else:
        authorized_keys.chmod(0o600)
    sys.stdout.write("Broker public key installed.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
