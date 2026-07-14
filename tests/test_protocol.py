from __future__ import annotations

import io
import json
import unittest

from boho_secret_broker.errors import BrokerError
from boho_secret_broker.protocol import read_request, validate_request


class ProtocolTests(unittest.TestCase):
    def test_read_request_accepts_utf8_bom(self) -> None:
        payload = {"protocol_version": 1, "action": "status", "request_id": "status-123"}
        stream = io.BytesIO(b"\xef\xbb\xbf" + json.dumps(payload).encode("utf-8"))
        self.assertEqual(read_request(stream), payload)

    def test_store_request_is_normalized(self) -> None:
        request = validate_request(
            {
                "protocol_version": 1,
                "action": "store",
                "request_id": "store-123",
                "reference": "example.service.primary",
                "fields": [{"id": "token", "value": "dummy-value"}],
            }
        )
        self.assertEqual(request["reference"], "example.service.primary")
        self.assertFalse(request["allow_overwrite"])
        self.assertEqual(request["fields"], [{"id": "token", "value": "dummy-value"}])

    def test_unknown_action_is_rejected(self) -> None:
        with self.assertRaisesRegex(BrokerError, "not supported"):
            validate_request(
                {"protocol_version": 1, "action": "shell", "request_id": "request-123"}
            )


if __name__ == "__main__":
    unittest.main()
