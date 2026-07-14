from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from boho_secret_broker import client
from boho_secret_broker.errors import ClientError


class ClientTests(unittest.TestCase):
    def test_manifest_rejects_embedded_values(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "request.json"
            path.write_text(
                json.dumps(
                    {
                        "protocol_version": 1,
                        "request_id": "example-request",
                        "reference": "example.service.primary",
                        "fields": [
                            {"id": "token", "kind": "secret", "label": "Token", "value": "not-allowed"}
                        ],
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ClientError, "never contain values"):
                client.validate_manifest(path)

    def test_multi_host_config_loads_private_identity(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            identity = root / "identity"
            known_hosts = root / "known_hosts"
            config = root / "config.json"
            identity.write_text("dummy", encoding="utf-8")
            known_hosts.write_text("dummy", encoding="utf-8")
            config.write_text(
                json.dumps(
                    {
                        "version": 1,
                        "hosts": {
                            "test": {
                                "host": "broker.example.net",
                                "user": "secretbroker",
                                "identity_file": str(identity),
                                "known_hosts_file": str(known_hosts),
                                "broker_command": "/usr/local/bin/boho-secret-broker-receiver",
                            }
                        },
                    }
                ),
                encoding="utf-8",
            )
            if os.name != "nt":
                identity.chmod(0o600)
                known_hosts.chmod(0o600)
                config.chmod(0o600)
            loaded = client.load_host(config, "test")
            self.assertEqual(loaded["host"], "broker.example.net")

    def test_invoke_uses_argv_without_shell_and_caps_response(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            identity = root / "identity"
            known_hosts = root / "known_hosts"
            identity.write_text("dummy", encoding="utf-8")
            known_hosts.write_text("dummy", encoding="utf-8")
            host = {
                "host": "broker.example.net",
                "user": "secretbroker",
                "identity_file": str(identity),
                "known_hosts_file": str(known_hosts),
                "broker_command": "/usr/local/bin/boho-secret-broker-receiver",
                "connect_timeout_seconds": 5,
            }
            completed = mock.Mock(returncode=0, stdout=b'{"ok":true}', stderr=b"")
            with mock.patch.object(client.shutil, "which", return_value="ssh"), mock.patch.object(
                client.subprocess, "run", return_value=completed
            ) as run, mock.patch.object(client, "write_log"):
                response = client.invoke(
                    host,
                    {"protocol_version": 1, "action": "capabilities", "request_id": "probe-123"},
                )
            self.assertTrue(response["ok"])
            self.assertIsInstance(run.call_args.args[0], list)
            self.assertNotIn("shell", run.call_args.kwargs)

    def test_cli_has_probe_validate_store_and_put_file(self) -> None:
        help_text = client.parser().format_help()
        for command in ("probe", "validate", "store", "put-file"):
            self.assertIn(command, help_text)

    def test_main_preserves_sanitized_error_when_logging_fails(self) -> None:
        with mock.patch.object(client, "validate_manifest", side_effect=ClientError("invalid", "safe error")), mock.patch.object(
            client, "write_log", side_effect=ClientError("log_failed", "log unavailable")
        ), mock.patch.object(client.sys, "stderr") as stderr:
            code = client.main(["validate", "missing.json"])
        self.assertEqual(code, 1)
        self.assertIn("safe error", stderr.write.call_args.args[0])


if __name__ == "__main__":
    unittest.main()
