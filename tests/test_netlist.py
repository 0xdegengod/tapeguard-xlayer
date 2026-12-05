import unittest

from tapeguard.netlist import MAX_LOCAL_INPUTS, NandGate, Netlist, NetlistError, eval_combinational, pack_inputs, parse, sample_inputs, serialize, unpack_outputs


class NetlistTests(unittest.TestCase):
    def and_netlist(self):
        # out = a & b built from two NANDs: t=NAND(a,b); out=NAND(t,const1)
        return Netlist(2, 1, (NandGate("NAND", 2, 3), NandGate("NAND", 4, 1)))

    def test_parse_serialize_roundtrip(self):
        nl = self.and_netlist()
        raw = serialize(nl)
        parsed = parse(raw, 2, 1)
        self.assertEqual(parsed, nl)
        self.assertEqual(parsed.outputs, (5,))

    def test_eval_and(self):
        nl = parse(serialize(self.and_netlist()), 2, 1)
        self.assertEqual(eval_combinational(nl, [1, 1]), [1])
        self.assertEqual(eval_combinational(nl, [1, 0]), [0])
        self.assertEqual(eval_combinational(nl, [0, 1]), [0])
        self.assertEqual(eval_combinational(nl, [0, 0]), [0])

    def test_pack_unpack_bits(self):
        self.assertEqual(pack_inputs([1, 0, 1]), bytes([0b101]))
        self.assertEqual(unpack_outputs(bytes([0b101]), 3), [1, 0, 1])

    def test_rejects_future_reference(self):
        nl = Netlist(1, 1, (NandGate("NAND", 2, 4),))
        with self.assertRaises(Exception):
            serialize(nl)

    def test_sample_inputs_respects_row_limit(self):
        rows = sample_inputs(3, 1)
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(rows[0]), 3)
        self.assertEqual(len(sample_inputs(3, 5)), 5)

    def test_sample_inputs_rejects_oversized_input_space(self):
        with self.assertRaises(NetlistError):
            sample_inputs(MAX_LOCAL_INPUTS + 1, 8)


if __name__ == "__main__":
    unittest.main()
