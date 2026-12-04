import unittest

from tapeguard.abi import decode_result, encode_call


class AbiTests(unittest.TestCase):
    def test_encode_call_static_and_dynamic(self):
        data = encode_call(
            "0x12345678",
            ["address", "uint256", "string"],
            ["0x00000000000000000000000000000000000000aa", 7, "tape"],
        )
        self.assertTrue(data.startswith("0x12345678"))
        # Three head words: address, uint, offset to the string tail.
        self.assertEqual(data[10 + 64 * 2 : 10 + 64 * 3], f"{0x60:064x}")
        self.assertIn("74617065", data)  # "tape"

    def test_decode_bool_and_address(self):
        self.assertEqual(decode_result(["bool"], "0x" + "0" * 63 + "1"), [True])
        self.assertEqual(
            decode_result(["address"], "0x" + "0" * 24 + "57f319cf056f72f48cf1dbb670f2a3db007aa355"),
            ["0x57f319cf056f72f48cf1dbb670f2a3db007aa355"],
        )

    def test_decode_string_array(self):
        hexdata = "0x" + "".join(
            [
                f"{32:064x}",   # offset to array
                f"{2:064x}",    # array length
                f"{64:064x}",   # first element offset (relative to element block)
                f"{128:064x}",  # second element offset
                f"{1:064x}",    # first string length
                "61".ljust(64, "0"),
                f"{1:064x}",    # second string length
                "62".ljust(64, "0"),
            ]
        )
        self.assertEqual(decode_result(["string[]"], hexdata), [["a", "b"]])


if __name__ == "__main__":
    unittest.main()
