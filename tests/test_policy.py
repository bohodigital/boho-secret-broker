from __future__ import annotations

import os
import unittest
from pathlib import Path

from boho_secret_broker.errors import BrokerError
from boho_secret_broker.policy import normalize_targets, validate_content


class PolicyTests(unittest.TestCase):
    @unittest.skipUnless(os.name == "posix", "receiver target paths are POSIX paths")
    def test_target_policy_is_normalized(self) -> None:
        targets = normalize_targets(
            {
                "version": 1,
                "targets": {
                    "example.service.config": {
                        "path": "/var/lib/example/config.json",
                        "mode": "0400",
                        "max_bytes": 2048,
                        "content_format": "json",
                        "allow_overwrite": True,
                        "backup": False,
                    }
                },
            }
        )
        target = targets["example.service.config"]
        self.assertEqual(target["path"], Path("/var/lib/example/config.json"))
        self.assertEqual(target["mode"], 0o400)
        self.assertTrue(target["allow_overwrite"])
        self.assertFalse(target["backup"])
        validate_content(b'{"dummy":true}', target)

    def test_relative_target_path_is_rejected(self) -> None:
        with self.assertRaisesRegex(BrokerError, "absolute"):
            normalize_targets(
                {
                    "version": 1,
                    "targets": {"example.service.config": {"path": "relative/config.json"}},
                }
            )


if __name__ == "__main__":
    unittest.main()
