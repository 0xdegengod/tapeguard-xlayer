"""Live X Layer checks. Run explicitly with TAPEGUARD_LIVE=1; these make real eth_call reads."""

import os
import unittest

from tapeguard.deweb import audit_site
from tapeguard.rpc import XLayerRPC
from tapeguard.tapeout import resolve_input, verify_circuit

LIVE = os.environ.get("TAPEGUARD_LIVE") == "1"


@unittest.skipUnless(LIVE, "set TAPEGUARD_LIVE=1 to run read-only X Layer checks")
class LiveXLayerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rpc = XLayerRPC(timeout=25.0)

    def test_resolve_known_deweb_name(self):
        result = resolve_input(self.rpc, "6.2.272.tape")
        self.assertEqual(result.token_id, 6)
        self.assertEqual(result.cpu_index, 272)
        self.assertIsNotNone(result.container)
        self.assertIn(result.status, {"ok", "unpaid", "not-opened"})

    def test_verify_orderguard_majority_circuit(self):
        result = verify_circuit(
            self.rpc,
            "0x57F319CF056F72F48cF1dbb670F2A3DB007Aa355",
            3,
            max_rows=8,
        )
        self.assertEqual(result["verdict"], "verified")
        self.assertEqual(result["rows_checked"], 8)
        self.assertTrue(result["exhaustive"])
        self.assertEqual(result["mismatches"], [])

    def test_audit_known_deweb_container(self):
        resolution = resolve_input(self.rpc, "6.2.272.tape")
        self.assertIsNotNone(resolution.container)
        result = audit_site(self.rpc, resolution.container, max_files=2)
        self.assertGreater(result["files_audited"], 0)
        self.assertEqual(result["verified_files"], result["counts"]["ok"])
        self.assertIn(result["verdict"], {"verified", "review"})
        self.assertTrue(all(store["ok"] for store in result["stores"]))


if __name__ == "__main__":
    unittest.main()
