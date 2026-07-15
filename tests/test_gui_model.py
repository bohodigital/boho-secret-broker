from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from boho_secret_broker.errors import ClientError
from boho_secret_broker.gui import DemoController
from boho_secret_broker.gui_model import (
    build_file_payload,
    build_store_payload,
    collect_gui_fields,
    demo_manifest,
    display_filename,
    validate_target_alias,
)


class GuiModelTests(unittest.TestCase):
    def test_demo_manifest_is_value_free_and_isolated(self) -> None:
        first = demo_manifest()
        second = demo_manifest()
        first["fields"][0]["label"] = "Changed"
        self.assertNotEqual(first, second)
        self.assertTrue(all("value" not in field for field in second["fields"]))

    def test_store_payload_masks_no_validation_bypass(self) -> None:
        payload = build_store_payload(
            demo_manifest(),
            {
                "account": "Example Operations",
                "token": "dummy-token",
                "environment": "Production",
            },
            False,
        )
        self.assertEqual(payload["action"], "store")
        self.assertEqual(payload["reference"], "example.service.primary")
        self.assertEqual([item["id"] for item in payload["fields"]], ["account", "token", "environment"])

    def test_required_value_is_enforced(self) -> None:
        with self.assertRaisesRegex(ClientError, "token is required"):
            collect_gui_fields(
                demo_manifest(),
                {"account": "Example", "token": "", "environment": "Production"},
            )

    def test_json_file_secret_is_validated(self) -> None:
        manifest = demo_manifest()
        manifest["fields"] = [
            {
                "id": "client_json",
                "kind": "file_secret",
                "label": "Client JSON",
                "content_format": "json",
                "required": True,
            }
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "client.json"
            path.write_text(json.dumps({"example": True}), encoding="utf-8")
            fields = collect_gui_fields(manifest, {"client_json": str(path)})
        self.assertEqual(json.loads(fields[0]["value"]), {"example": True})

    def test_file_payload_uses_alias_checksum_and_bounded_content(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "key.pem"
            path.write_bytes(b"dummy-key-material")
            payload = build_file_payload("example.service.signing-key", path, False)
        self.assertEqual(payload["action"], "put_file")
        self.assertEqual(payload["target"], "example.service.signing-key")
        self.assertEqual(len(payload["content_sha256"]), 64)
        self.assertNotIn(str(path), payload)

    def test_demo_controller_never_invokes_transport(self) -> None:
        controller = DemoController()
        with mock.patch("boho_secret_broker.client.invoke") as transport:
            response = controller.store(
                demo_manifest(),
                {
                    "account": "Example Operations",
                    "token": "dummy-token",
                    "environment": "Production",
                },
                False,
            )
        transport.assert_not_called()
        self.assertEqual(response["result"], "demo_not_sent")

    def test_display_filename_drops_parent_path(self) -> None:
        self.assertEqual(display_filename("/private/example/client.json"), "client.json")

    def test_demo_target_alias_validation_matches_real_client(self) -> None:
        with self.assertRaisesRegex(ClientError, "lowercase dotted identifier"):
            validate_target_alias("/server/path")


if __name__ == "__main__":
    unittest.main()
