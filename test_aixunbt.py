"""Offline tests: no Bluetooth and no bleak needed.   python -m unittest"""
import unittest

import aixunbt

# Status read from a real extractor (firmware 1.01 or 1.02).
OFF = bytes.fromhex("30 01 01 39 0D 04 00 0A 00 00 01 14 34 24 00 01 03 E8")
ON = bytes.fromhex("30 01 01 39 0D 04 01 00 00 00 02 5A 37 12 00 00 03 E8")


class Packets(unittest.TestCase):
    def test_hello(self):
        self.assertEqual(aixunbt.hello("AIXUNBT").hex(" "), "31 07 41 49 58 55 4e 42 54 30 01 01")

    def test_hello_rejects_names_the_firmware_cannot_hold(self):
        for name in ("", "x" * 32):
            with self.assertRaises(ValueError):
                aixunbt.hello(name)

    def test_commands(self):
        for action, value, expected in (
            ("on", 0, "36 01 01"),
            ("off", 0, "40 01 37"),
            ("speed", 40, "3d 01 28"),
            ("light", 0, "10 02 5c 00"),
            ("light", 2, "10 02 5e 00"),
            ("brightness", 100, "3c 03 64 00 00"),
        ):
            with self.subTest(action=action, value=value):
                self.assertEqual(aixunbt.command(action, value).hex(" "), expected)

    def test_values_out_of_range(self):
        for action, value in (("speed", 101), ("speed", -1), ("brightness", 101), ("light", 3)):
            with self.subTest(action=action, value=value), self.assertRaises(ValueError):
                aixunbt.command(action, value)


class Status(unittest.TestCase):
    def test_off(self):
        state = aixunbt.decode(OFF)
        self.assertEqual(
            {k: state[k] for k in ("paired", "on", "speed", "attached", "light", "brightness", "filter_life")},
            {"paired": False, "on": False, "speed": 10, "attached": False, "light": 1, "brightness": 20,
             "filter_life": 1000})
        self.assertAlmostEqual(state["filter_hours"], 1 + 36 / 60 + 52 / 3600)

    def test_on_without_airflow(self):
        state = aixunbt.decode(ON)
        self.assertTrue(state["on"])
        self.assertEqual((state["speed"], state["light"]), (0, 2))

    def test_hours_are_big_endian(self):
        self.assertAlmostEqual(aixunbt.decode(OFF[:14] + b"\x01\x02" + OFF[16:])["filter_hours"],
                               258 + 36 / 60 + 52 / 3600)

    def test_length_may_exceed_the_data(self):
        # A station is stored but not attached: its name is counted and not sent.
        data = OFF[:4] + bytes([0x0D + 8]) + OFF[5:]
        self.assertEqual(aixunbt.decode(data), aixunbt.decode(OFF))

    def test_attached_to_a_station(self):
        # The station's name and its own 39 record follow; they must not replace the extractor's state.
        name = b"T420D_01"
        station = bytes.fromhex("39 0E 02 00 02 5E 01 5E 01 14 00 00 00 00 00 00")
        data = b"\x30\x01\x02\x39" + bytes([0x0D + len(name)]) + bytes.fromhex("04 01 28 01") + OFF[9:] + name + station
        state = aixunbt.decode(data)
        self.assertEqual((state["paired"], state["on"], state["speed"], state["attached"]), (True, True, 40, True))

    def test_not_an_extractor(self):
        for data in (b"", b"CHAR1_VALUE", bytes.fromhex("30 01 02 39 0E 02 00") + bytes(12)):
            with self.subTest(data=data):
                self.assertIsNone(aixunbt.decode(data))


if __name__ == "__main__":
    unittest.main()
