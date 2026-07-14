"""Create and enroll a cross-platform forced-command broker identity."""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import shutil
# OpenSSH, ssh-keygen, and the ACL utility are invoked with argv and no local shell.
import subprocess  # nosec B404
import sys
from pathlib import Path

from .client import default_config_path


PROFILE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
REMOTE_COMMAND_RE = re.compile(r"^/[A-Za-z0-9._/-]+(?: [A-Za-z0-9._/-]+)*$")


def restrict_private_key(path: Path) -> None:
    path.chmod(0o600)
    if os.name != "nt":
        return
    icacls = shutil.which("icacls")
    username = os.environ.get("USERNAME")
    domain = os.environ.get("USERDOMAIN")
    if not icacls or not username:
        raise RuntimeError("unable to locate icacls or current Windows username")
    principal = f"{domain}\\{username}" if domain else username
    result = subprocess.run(  # nosec B603
        [icacls, str(path), "/inheritance:r", "/grant:r", f"{principal}:(F)"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError("unable to restrict the private-key ACL")


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("--host", required=True)
    result.add_argument("--user", required=True)
    result.add_argument("--bootstrap-identity", type=Path, required=True)
    result.add_argument("--known-hosts", type=Path, default=Path.home() / ".ssh" / "known_hosts")
    result.add_argument("--config", type=Path, default=default_config_path())
    result.add_argument("--host-profile", default="default")
    result.add_argument("--connect-timeout-seconds", type=int, default=15)
    result.add_argument("--receiver-command", default="/usr/local/bin/boho-secret-broker-receiver")
    result.add_argument("--installer-command", default="/usr/local/bin/boho-secret-broker-install-key")
    return result


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        if not re.fullmatch(r"[A-Za-z0-9.-]+", args.host):
            raise RuntimeError("host is invalid")
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*", args.user):
            raise RuntimeError("user is invalid")
        if not PROFILE_RE.fullmatch(args.host_profile):
            raise RuntimeError("host-profile is invalid")
        if not 1 <= args.connect_timeout_seconds <= 120:
            raise RuntimeError("connect timeout must be between 1 and 120 seconds")
        if not REMOTE_COMMAND_RE.fullmatch(args.receiver_command):
            raise RuntimeError("receiver-command is invalid")
        if not REMOTE_COMMAND_RE.fullmatch(args.installer_command):
            raise RuntimeError("installer-command is invalid")
        bootstrap = args.bootstrap_identity.expanduser().resolve(strict=True)
        known_hosts = args.known_hosts.expanduser().resolve(strict=True)
        if not bootstrap.is_file() or bootstrap.is_symlink():
            raise RuntimeError("bootstrap identity was not found or is unsafe")
        if not known_hosts.is_file() or known_hosts.is_symlink():
            raise RuntimeError("known-hosts file was not found or is unsafe")
        ssh = shutil.which("ssh")
        keygen = shutil.which("ssh-keygen")
        if not ssh or not keygen:
            raise RuntimeError("OpenSSH ssh and ssh-keygen are required")
        config_path = args.config.expanduser().absolute()
        root = config_path.parent
        root.mkdir(parents=True, exist_ok=True, mode=0o700)
        if root.is_symlink() or not root.is_dir():
            raise RuntimeError("config directory is unsafe")
        identity = root / f"id_ed25519_{args.host_profile}"
        if identity.exists() or identity.is_symlink():
            if identity.is_symlink() or not identity.is_file():
                raise RuntimeError("existing broker identity is unsafe")
        else:
            generated = subprocess.run(  # nosec B603
                [
                    keygen, "-q", "-t", "ed25519", "-a", "100", "-N", "",
                    "-C", "boho-secret-broker", "-f", str(identity),
                ],
                check=False,
            )
            if generated.returncode != 0:
                raise RuntimeError("ssh-keygen failed")
        restrict_private_key(identity)
        public_key_path = identity.with_suffix(".pub")
        if public_key_path.is_symlink() or not public_key_path.is_file():
            raise RuntimeError("broker public key is unsafe")
        public_key = public_key_path.read_text(encoding="ascii").strip()
        if not re.fullmatch(r"ssh-ed25519 [A-Za-z0-9+/=]+ boho-secret-broker", public_key):
            raise RuntimeError("generated public key has an unexpected format")
        installed = subprocess.run(  # nosec B603
            [
                ssh, "-T", "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes",
                "-o", "StrictHostKeyChecking=yes",
                "-o", f"ConnectTimeout={args.connect_timeout_seconds}",
                "-o", f"UserKnownHostsFile={known_hosts}",
                "-i", str(bootstrap), f"{args.user}@{args.host}",
                f"{args.installer_command} --receiver-command {args.receiver_command}",
            ],
            input=public_key.encode("ascii"),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=args.connect_timeout_seconds + 30,
            check=False,
        )
        if installed.returncode != 0:
            raise RuntimeError("unable to enroll the forced-command public key")
        config: dict[str, object] = {"version": 1, "hosts": {}}
        if config_path.exists() or config_path.is_symlink():
            if config_path.is_symlink() or not config_path.is_file():
                raise RuntimeError("existing config is unsafe")
            loaded = json.loads(config_path.read_text(encoding="utf-8-sig"))
            if not isinstance(loaded, dict) or loaded.get("version") != 1 or not isinstance(loaded.get("hosts"), dict):
                raise RuntimeError("existing config is invalid")
            config = loaded
        hosts = config["hosts"]
        if not isinstance(hosts, dict):
            raise RuntimeError("existing config hosts are invalid")
        hosts[args.host_profile] = {
            "host": args.host,
            "user": args.user,
            "identity_file": str(identity),
            "known_hosts_file": str(known_hosts),
            "broker_command": args.receiver_command,
            "connect_timeout_seconds": args.connect_timeout_seconds,
        }
        temporary = root / f".{config_path.name}.{secrets.token_hex(8)}.tmp"
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
                stream.write(json.dumps(config, indent=2) + "\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, config_path)
        except Exception:
            temporary.unlink(missing_ok=True)
            raise
        config_path.chmod(0o600)
        print(json.dumps({"ok": True, "host_profile": args.host_profile, "config": str(config_path)}))
        return 0
    except (OSError, json.JSONDecodeError, RuntimeError) as exc:
        sys.stderr.write(f"Error: {exc}\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
