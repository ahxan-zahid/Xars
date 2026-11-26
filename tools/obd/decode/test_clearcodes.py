"""Tests for clearing codes, against a fake car. Needs python-OBD (.venv):
    .venv/bin/python -m unittest tools.obd.decode.test_clearcodes -v
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

try:
    import obd
except ImportError:  # pragma: no cover
    obd = None

from . import clearcodes


class Resp:
    def __init__(self, value=None, data=None):
        self.value = value
        self.messages = [type("M", (), {"data": bytearray(data)})()] if data is not None else []

    def is_null(self):
        return self.value is None


class Status:
    def __init__(self, mil, count):
        self.MIL, self.DTC_count = mil, count
        self.CATALYST_MONITORING = type("T", (), {"available": True, "complete": True})()


class FakeCar:
    """Answers like an ECU. `stored` codes; clear_reply = bytes the ECU sends to mode 04; sticky = code returns."""

    def __init__(self, stored=("P0171",), rpm=0, speed=0, clear_reply=b"\x44", sticky=False, mil=True):
        self.stored, self.rpm, self.speed = list(stored), rpm, speed
        self.clear_reply, self.sticky, self.mil = clear_reply, sticky, mil
        self.sent = []
        self.supported_commands = set()
        self.files_when_cleared = None
        self.car_dir = None

    def protocol_name(self):
        return "ISO 9141-2"

    def query(self, cmd, force=False):
        self.sent.append(cmd.name)
        c = obd.commands
        if cmd == c.CLEAR_DTC:
            if self.car_dir:
                self.files_when_cleared = sorted(p.name for p in (Path(self.car_dir) / "obd" / "logs").glob("*.json"))
            if self.clear_reply[:1] == b"\x44" and not self.sticky:
                self.stored, self.mil = [], False
            return Resp(None, self.clear_reply)
        if cmd == c.STATUS:
            return Resp(Status(self.mil, len(self.stored)))
        if cmd == c.GET_DTC:
            return Resp([(x, "") for x in self.stored])
        if cmd == c.GET_CURRENT_DTC:
            return Resp([])
        if cmd == c.RPM:
            return Resp(self.rpm)
        if cmd == c.SPEED:
            return Resp(self.speed)
        return Resp(None)


@unittest.skipIf(obd is None, "python-OBD not installed")
class TestClear(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.car = Path(self.tmp.name) / "Test Car"
        self.car.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def files(self):
        d = self.car / "obd" / "logs"
        return sorted(p.name for p in d.glob("*.json")) if d.exists() else []

    def run_clear(self, car, word="CLEAR"):
        car.car_dir = self.car
        return clearcodes.clear(car, self.car, word, wait_s=0)

    def test_success(self):
        car = FakeCar()
        r = self.run_clear(car)
        self.assertEqual(r["outcome"], "cleared")
        self.assertTrue(r["done"])
        self.assertEqual(car.sent.count("CLEAR_DTC"), 1)
        self.assertEqual(len(car.files_when_cleared), 1, "evidence must be saved BEFORE the clear is sent")
        self.assertIn("before-clear", car.files_when_cleared[0])
        before = json.loads((self.car / "obd" / "logs" / car.files_when_cleared[0]).read_text(encoding="utf-8"))
        self.assertEqual(before["stored"], ["P0171"])
        self.assertEqual(len(self.files()), 2)

    def test_engine_running_blocks(self):
        car = FakeCar(rpm=820)
        r = self.run_clear(car)
        self.assertEqual(r["outcome"], "blocked")
        self.assertNotIn("CLEAR_DTC", car.sent)
        self.assertEqual(self.files(), [])

    def test_moving_blocks(self):
        car = FakeCar(speed=12)
        self.assertEqual(self.run_clear(car)["outcome"], "blocked")
        self.assertNotIn("CLEAR_DTC", car.sent)

    def test_nothing_to_clear_blocks(self):
        car = FakeCar(stored=(), mil=False)
        r = self.run_clear(car)
        self.assertEqual(r["outcome"], "blocked")
        self.assertIn("nothing to clear", r["message"])
        self.assertNotIn("CLEAR_DTC", car.sent)

    def test_wrong_word(self):
        for w in ("", "clear", "yes", "CLEAR!"):
            car = FakeCar()
            self.assertEqual(self.run_clear(car, w)["outcome"], "not_confirmed")
            self.assertNotIn("CLEAR_DTC", car.sent)
        self.assertEqual(self.files(), [])

    def test_ecu_refuses(self):
        car = FakeCar(clear_reply=b"\x7f\x04\x22")
        r = self.run_clear(car)
        self.assertEqual(r["outcome"], "refused")
        self.assertFalse(r["done"])
        self.assertIn("conditions not correct", r["message"])

    def test_code_comes_back(self):
        car = FakeCar(sticky=True)
        r = self.run_clear(car)
        self.assertEqual(r["outcome"], "came_back")
        self.assertFalse(r["done"])
        self.assertIn("P0171", r["message"])

    def test_never_reads_vin(self):
        car = FakeCar()
        self.run_clear(car)
        self.assertFalse([n for n in car.sent if n in ("VIN", "ELM_VERSION") or n.startswith("PIDS_9")])


if __name__ == "__main__":
    unittest.main()
