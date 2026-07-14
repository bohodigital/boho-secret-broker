from __future__ import annotations

import base64
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from boho_secret_broker import receiver
from boho_secret_broker.errors import BrokerError


class ReceiverTests(unittest.TestCase):
    def file_payload(self, content: bytes = b"dummy-key-material\n") -> dict[str, object]:
        return {
            "protocol_version": 1,
            "action": "put_file",
            "request_id": "file-request-123",
            "target": "example.service.key",
            "content_b64": base64.b64encode(content).decode("ascii"),
            "content_sha256": hashlib.sha256(content).hexdigest(),
            "allow_overwrite": False,
        }

    def test_checksum_mismatch_is_rejected(self) -> None:
        payload = self.file_payload()
        payload["content_sha256"] = "0" * 64
        with self.assertRaisesRegex(BrokerError, "checksum"):
            receiver.validate_request(payload)

    def test_invalid_request_does_not_echo_content(self) -> None:
        marker = "DO-NOT-ECHO-THIS"
        with mock.patch.object(receiver.sys, "stdin") as stdin, mock.patch.object(
            receiver.sys, "stdout", new_callable=io.StringIO
        ) as stdout:
            stdin.buffer = io.BytesIO((marker + "{").encode())
            code = receiver.main([])
        self.assertEqual(code, 1)
        self.assertNotIn(marker, stdout.getvalue())

    @unittest.skipUnless(receiver.fcntl is not None, "requires POSIX file locking")
    def test_private_atomic_file_create_and_rotation(self) -> None:
        first = b"first-dummy-key\n"
        second = b"second-dummy-key\n"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target_dir = root / "target"
            runtime = root / "runtime"
            target_dir.mkdir(mode=0o700)
            destination = target_dir / "key.pem"
            policy = root / "targets.json"
            policy.write_text(
                json.dumps(
                    {
                        "version": 1,
                        "targets": {
                            "example.service.key": {
                                "path": str(destination),
                                "mode": "0600",
                                "max_bytes": 1024,
                                "content_format": "utf8",
                                "allow_overwrite": True,
                                "backup": True,
                            }
                        },
                    }
                ),
                encoding="utf-8",
            )
            policy.chmod(0o600)
            patches = (
                mock.patch.object(receiver, "FILE_TARGETS_PATH", policy),
                mock.patch.object(receiver, "RUNTIME_ROOT", runtime),
                mock.patch.object(receiver, "FILE_LOCK_PATH", runtime / ".file.lock"),
                mock.patch.object(receiver, "AUDIT_PATH", runtime / "audit.jsonl"),
            )
            for patch in patches:
                patch.start()
            try:
                created = receiver.validate_request(self.file_payload(first))
                self.assertEqual(receiver.put_file(created)["result"], "created")
                rotated_payload = self.file_payload(second)
                rotated_payload["allow_overwrite"] = True
                rotated = receiver.validate_request(rotated_payload)
                self.assertEqual(receiver.put_file(rotated)["result"], "rotated")
            finally:
                for patch in reversed(patches):
                    patch.stop()
            self.assertEqual(destination.read_bytes(), second)
            self.assertEqual((target_dir / ".key.pem.previous").read_bytes(), first)
            self.assertEqual(destination.stat().st_mode & 0o777, 0o600)
            audit = (runtime / "audit.jsonl").read_text(encoding="utf-8")
            self.assertNotIn(first.decode().strip(), audit)
            self.assertNotIn(second.decode().strip(), audit)
            self.assertNotIn(str(destination), audit)

    @unittest.skipUnless(receiver.fcntl is not None, "requires POSIX filesystem")
    def test_symlink_destination_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target_dir = root / "target"
            target_dir.mkdir(mode=0o700)
            real = target_dir / "real"
            real.write_text("dummy", encoding="utf-8")
            link = target_dir / "key"
            link.symlink_to(real)
            with self.assertRaisesRegex(BrokerError, "regular file"):
                receiver.safe_existing(link, 1024)

    @unittest.skipUnless(receiver.fcntl is not None, "requires POSIX permissions")
    def test_world_writable_policy_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            policy = Path(directory) / "targets.json"
            policy.write_text('{"version":1,"targets":{}}', encoding="utf-8")
            policy.chmod(0o666)
            with self.assertRaisesRegex(BrokerError, "permissions"):
                receiver.safe_policy_file(policy)

    @unittest.skipUnless(receiver.fcntl is not None, "requires POSIX file locking")
    def test_symlink_lock_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            real = root / "real.lock"
            real.write_text("", encoding="utf-8")
            link = root / "link.lock"
            link.symlink_to(real)
            with self.assertRaisesRegex(BrokerError, "state file"):
                with receiver.lock(link):
                    pass


if __name__ == "__main__":
    unittest.main()
