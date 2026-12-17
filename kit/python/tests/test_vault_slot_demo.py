from __future__ import annotations

import hashlib
import hmac
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "examples" / "vault-slot-demo" / "scripts" / "vault-slot-demo__app.py"


class VaultSlotDemoTests(unittest.TestCase):
    def _run(self, view: str, extra_env: dict[str, str]) -> list[dict]:
        env = dict(os.environ)
        env.update(extra_env)
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), view],
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        return json.loads(proc.stdout)

    def test_overview_reads_default_and_custom_slot_envs_and_settings(self) -> None:
        secret = "sk-demo-" + "vault-slot-98765"
        custom = "whsec_custom_12345"
        rows = self._run(
            "overview",
            {
                "BOLT_VAULT_API_TOKEN": secret,
                "BOLT_VAULT_DEMO_SIGNING_SECRET": custom,
                "BOLT_SETTING_ENVIRONMENT": "production",
            },
        )
        self.assertEqual(len(rows), 3)
        expected_hmac = hmac.new(
            secret.encode("utf-8"),
            b"bolt-vault-demo:production",
            hashlib.sha256,
        ).hexdigest()[:16]
        expected_fp = hashlib.sha256(secret.encode("utf-8")).hexdigest()[:12]

        self.assertEqual(rows[0]["kpi_value"], f"hmac:{expected_hmac}")
        self.assertIn(expected_fp, rows[0]["kpi_note"])
        self.assertEqual(rows[0]["kpi_badge"], "Active")
        self.assertEqual(rows[1]["kpi_badge"], "Custom env")
        self.assertEqual(rows[2]["kpi_value"], "PRODUCTION")

    def test_inspect_view_computes_proofs_and_omits_optional_leak_when_unset(self) -> None:
        secret = "sk-demo-only-token"
        rows = self._run(
            "inspect",
            {
                "BOLT_VAULT_API_TOKEN": secret,
                "BOLT_SETTING_ENVIRONMENT": "staging",
            },
        )
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["f1"], "BOLT_VAULT_API_TOKEN")
        self.assertIn(f"LEAK_TEST_RAW={secret}", rows[0]["body"])
        self.assertEqual(rows[1]["f2"], "Unset")
        self.assertNotIn("LEAK_TEST_RAW=", rows[1]["body"])


if __name__ == "__main__":
    unittest.main()
