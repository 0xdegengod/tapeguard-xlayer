import unittest

from tapeguard.netlist import NandGate, Netlist, eval_combinational, pack_inputs, parse, serialize, unpack_outputs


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


if __name__ == "__main__":
    unittest.main()
