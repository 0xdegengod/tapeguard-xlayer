import unittest

from tapeguard.tapeout import AREA_CODE, canonical_name, parse_input


class ParseInputTests(unittest.TestCase):
    def test_canonical_xlayer_name(self):
        parsed = parse_input("tape://6.2.272.tape/index.html")
        self.assertEqual(parsed["kind"], "name")
        self.assertEqual(parsed["token_id"], 6)
        self.assertEqual(parsed["area"], AREA_CODE)
        self.assertEqual(parsed["cpu_index"], 272)
        self.assertEqual(parsed["path"], "/index.html")
        self.assertEqual(canonical_name(6, 272), "6.2.272.tape")

    def test_shorthand_and_processor_circuit(self):
        self.assertEqual(parse_input("#6@2.272")["cpu_index"], 272)
        circuit = parse_input("0x57F319CF056F72F48cF1dbb670F2A3DB007Aa355#3")
        self.assertEqual(circuit["kind"], "circuit")
        self.assertEqual(circuit["processor"], "0x57f319cf056f72f48cf1dbb670f2a3db007aa355")
        self.assertEqual(circuit["token_id"], 3)

    def test_container_address_with_path(self):
        parsed = parse_input("0x43Eb520b45AAEDc24ED4cA3Ab29a6b384CF56956/assets/app.js")
        self.assertEqual(parsed["kind"], "container")
        self.assertEqual(parsed["container"], "0x43eb520b45aaedc24ed4ca3ab29a6b384cf56956")
        self.assertEqual(parsed["path"], "/assets/app.js")


if __name__ == "__main__":
    unittest.main()
