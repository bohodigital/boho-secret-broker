from __future__ import annotations

import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from boho_secret_broker import authorized_key


@unittest.skipUnless(os.name == "posix", "authorized-key installer requires POSIX")
class AuthorizedKeyTests(unittest.TestCase):
    def test_installs_restricted_forced_command_and_is_idempotent(self) -> None:
        public_key = "ssh-ed25519 " + ("A" * 44) + " boho-secret-broker"
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            for _ in range(2):
                with mock.patch.object(authorized_key.Path, "home", return_value=home), mock.patch.object(
                    authorized_key.sys, "stdin", io.StringIO(public_key)
                ), mock.patch.object(authorized_key.sys, "stdout", new_callable=io.StringIO):
                    self.assertEqual(authorized_key.main([]), 0)
            text = (home / ".ssh" / "authorized_keys").read_text(encoding="utf-8")
            self.assertEqual(len(text.splitlines()), 1)
            self.assertTrue(text.rstrip().endswith(" boho-secret-broker"))
            self.assertIn('restrict,command="/usr/local/bin/boho-secret-broker-receiver"', text)
            self.assertEqual((home / ".ssh" / "authorized_keys").stat().st_mode & 0o777, 0o600)


if __name__ == "__main__":
    unittest.main()
