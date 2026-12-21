import tempfile
import unittest
from pathlib import Path

from gardenwater.main import load_config


class ConfigTests(unittest.TestCase):
    def _load(self, text):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "c.toml"
            p.write_text(text)
            return load_config(p)

    def test_defaults_include_ac_in3(self):
        pins = load_config(None)["pins"]
        self.assertEqual(
            (pins["ac_in1"], pins["ac_in2"], pins["ac_in3"], pins["ac_in4"]), (12, 16, 20, 21))

    def test_dc_defaults(self):
        c = load_config(None)
        pins = c["pins"]
        self.assertEqual((pins["dc_in1"], pins["dc_in2"], pins["dc_in3"], pins["dc_in4"]), (24, 25, 8, 7))
        self.assertTrue(c["inputs"]["dc_active_low"])

    def test_dc_pin_conflict_rejected(self):
        with self.assertRaises(ValueError):
            self._load("[pins]\ndc_in1 = 12\n")

    def test_relay_defaults(self):
        pins = load_config(None)["pins"]
        self.assertEqual((pins["rel1_card1"], pins["rel2_card1"], pins["rel1_card2"], pins["rel2_card2"]),
                         (14, 15, 18, 23))

    def test_old_relay_keys_ignored(self):
        pins = self._load("[pins]\nrel1 = 23\nrel4 = 15\n")["pins"]
        self.assertNotIn("rel1", pins)
        self.assertNotIn("rel4", pins)
        self.assertEqual(pins["rel1_card1"], 14)  # neue Standardbelegung

    def test_duplicate_gpio_rejected(self):
        with self.assertRaises(ValueError):
            self._load("[pins]\nrel1_card1 = 23\n")

    def test_new_keys(self):
        self.assertEqual(self._load("[pins]\nac_in1 = 5\n")["pins"]["ac_in1"], 5)

    def test_legacy_keys_still_work(self):
        pins = self._load("[pins]\nac1 = 5\nac4 = 6\n")["pins"]
        self.assertEqual((pins["ac_in1"], pins["ac_in4"]), (5, 6))
        self.assertNotIn("ac1", pins)

    def test_new_key_wins_over_legacy(self):
        self.assertEqual(self._load("[pins]\nac1 = 5\nac_in1 = 27\n")["pins"]["ac_in1"], 27)


if __name__ == "__main__":
    unittest.main()
