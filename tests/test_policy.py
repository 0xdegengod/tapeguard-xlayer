import unittest

from tapeguard.netlist import majority_bits
from tapeguard.policy import POLICY_PRESETS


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


if __name__ == "__main__":
    unittest.main()
