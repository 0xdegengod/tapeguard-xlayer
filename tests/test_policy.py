import unittest

from tapeguard.netlist import majority_bits
from tapeguard.policy import POLICY_PRESETS, evaluate_preset
from tapeguard.tapeout import policy_check


class PolicyTests(unittest.TestCase):
    def test_majority_reference(self):
        self.assertEqual(majority_bits([0, 0, 0]), 0)
        self.assertEqual(majority_bits([1, 0, 0]), 0)
        self.assertEqual(majority_bits([1, 1, 0]), 1)
        self.assertEqual(majority_bits([1, 1, 1]), 1)

    def test_preset_points_at_orderguard_majority(self):
        preset = POLICY_PRESETS["majority-3"]
        self.assertEqual(preset["reference_circuit_id"], 3)
        self.assertEqual(preset["input_labels"], ["ui_hash_known", "within_limit", "destination_allowed"])

    def test_policy_rejects_non_binary_signal(self):
        with self.assertRaises(ValueError):
            policy_check(None, "0x57F319CF056F72F48cF1dbb670F2A3DB007Aa355", 3, [2, 1, 0])

    def test_majority_preset_rejects_custom_circuit(self):
        with self.assertRaises(ValueError):
            evaluate_preset(
                None,
                "majority-3",
                [True, True, False],
                processor="0x0000000000000000000000000000000000000001",
                circuit_id=3,
            )


if __name__ == "__main__":
    unittest.main()
