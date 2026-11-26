"""Tests for the decoder. Run from the repo root:  python3 -m unittest tools.obd.decode.test_decode -v

The analyser test uses a synthetic drive (not real car data) built so the expected findings are known.
"""

from __future__ import annotations

import csv
import math
import tempfile
import unittest
from pathlib import Path

from . import drive, dtc, learn, raw, readings


class TestDTC(unittest.TestCase):
    def test_bytes_to_code(self):
        self.assertEqual(dtc.from_bytes(0x01, 0x71), "P0171")
        self.assertEqual(dtc.from_bytes(0x41, 0x23), "C0123")
        self.assertEqual(dtc.from_bytes(0x81, 0x00), "B0100")
        self.assertEqual(dtc.from_bytes(0xC1, 0x00), "U0100")
        self.assertEqual(dtc.from_bytes(0x1A, 0x00), "P1A00")

    def test_generic_vs_maker(self):
        self.assertTrue(dtc.is_generic("P0171"))
        self.assertTrue(dtc.is_generic("P2135"))
        self.assertFalse(dtc.is_generic("P1500"))
        self.assertFalse(dtc.is_generic("P3000"))
        self.assertTrue(dtc.is_generic("P3400"))
        self.assertFalse(dtc.is_generic("B1234"))
        self.assertTrue(dtc.is_generic("U0100"))

    def test_describe(self):
        d = dtc.describe("p0171")
        self.assertTrue(d["valid"])
        self.assertEqual(d["guidance"], "lean")
        self.assertIn("Vacuum leak", d["causes"][0])
        self.assertEqual(dtc.describe("P0303")["guidance"], "misfire")
        self.assertIn("cylinder 3", dtc.describe("P0303")["meaning"])
        self.assertIsNotNone(dtc.describe("P0301")["stop_driving"])
        self.assertEqual(dtc.describe("P0135")["guidance"], "o2_heater")
        self.assertEqual(dtc.describe("P0133")["guidance"], "o2_signal")

    def test_maker_code_not_guessed(self):
        d = dtc.describe("P1500")
        self.assertIsNone(d["title"])
        self.assertIsNone(d["guidance"])
        self.assertIn("Maker-specific", d["note"])

    def test_invalid(self):
        self.assertFalse(dtc.describe("X1234")["valid"])
        self.assertFalse(dtc.describe("P01")["valid"])


class TestRaw(unittest.TestCase):
    def v(self, h):
        return raw.decode_raw(h)["value"]

    def test_formulas(self):
        self.assertEqual(self.v("41 0C 1A F8"), 1726)
        self.assertEqual(self.v("410C1AF8"), 1726)
        self.assertEqual(self.v("41 05 7B"), 83)
        self.assertEqual(self.v("41 05 00"), -40)
        self.assertEqual(self.v("41 06 80"), 0)
        self.assertAlmostEqual(self.v("41 07 94"), 15.625)
        self.assertAlmostEqual(self.v("41 0E 80"), 0)
        self.assertAlmostEqual(self.v("41 11 FF"), 100)
        self.assertAlmostEqual(self.v("41 14 52 80"), 0.41)
        self.assertAlmostEqual(self.v("41 42 37 0A"), 14.09)

    def test_headers(self):
        self.assertEqual(self.v("7E8 04 41 0C 1A F8"), 1726)
        self.assertEqual(self.v("48 6B 10 41 0B 23 C6"), 35)
        self.assertIn("K-line", raw.decode_raw("48 6B 10 41 0B 23 C6")["framing"])

    def test_codes(self):
        self.assertEqual(self.v("43 01 71 03 01 00 00"), ["P0171", "P0301"])
        self.assertEqual(self.v("7E8 06 43 02 01 71 03 01"), ["P0171", "P0301"])
        self.assertEqual(self.v("43 00 00 00 00 00 00"), [])

    def test_status(self):
        s = self.v("41 01 81 07 65 04")
        self.assertTrue(s["mil"])
        self.assertEqual(s["dtc_count"], 1)
        self.assertEqual(s["incomplete"], ["Evaporative system (EVAP)"])
        self.assertEqual(self.v("41 01 00 07 65 00")["incomplete"], [])

    def test_supported(self):
        sup = [x["pid"] for x in self.v("41 00 BE 3E B8 11")["supported"]]
        self.assertEqual(sup[:4], ["01", "03", "04", "05"])
        self.assertIn("0C", sup)

    def test_freeze_frame(self):
        r = raw.decode_raw("42 0C 00 0D 48")
        self.assertEqual(r["mode"], "02")
        self.assertEqual(r["value"], 850)

    def test_errors(self):
        for bad in ("", "01 0C", "7F 01 12", "41 0C 1A", "41 0C 1"):
            with self.assertRaises(raw.RawError):
                raw.decode_raw(bad)


class TestReadings(unittest.TestCase):
    def test_general_and_car(self):
        e = readings.explain("RPM", {"idle_rpm_spec": 850, "sources": {"idle_rpm_spec": "label"}})
        self.assertIn("850", e["car_range"])
        self.assertEqual(e["source"], "label")
        self.assertIsNone(readings.explain("RPM")["car_range"])
        self.assertIn("UNVERIFIED", readings.explain("RPM", {"idle_rpm_spec": 850, "unverified": ["idle_rpm_spec"]})["source"])
        self.assertFalse(readings.explain("NOT_A_THING")["known"])

    def test_every_pid_has_explanation(self):
        for pid, (name, *_rest) in raw.PIDS.items():
            self.assertTrue(readings.explain(name)["known"], name)


class TestLearn(unittest.TestCase):
    def test_lessons_reference_real_things(self):
        for L in learn.lessons({"name": "Test car", "transmission": "3-speed automatic"}):
            for t in L["try"]:
                if t["kind"] == "raw":
                    raw.decode_raw(t["value"])
                elif t["kind"] == "code":
                    self.assertTrue(dtc.describe(t["value"])["valid"])
                elif t["kind"] == "reading":
                    self.assertTrue(readings.explain(t["value"])["known"])
            for q in L["quiz"]:
                self.assertLess(q["answer"], len(q["options"]))

    def test_reading_lessons_exist(self):
        ids = {L["id"] for L in learn.LESSONS}
        for r in readings.R.values():
            if r.get("lesson"):
                self.assertIn(r["lesson"], ids)

    def test_glossary_terms_used_exist(self):
        terms = {g["term"] for g in learn.glossary()}
        if not terms:
            self.skipTest("no glossary")
        used = {t for g in dtc.G.values() for t in g["terms"]} | {t for r in readings.R.values() for t in r["terms"]}
        self.assertEqual(used - terms, set())

    def test_quiz(self):
        for q in learn.glossary_quiz(5, seed=1):
            self.assertEqual(len(q["options"]), 4)


def synthetic_drive(path):
    """Cold start, warm-up, drive, idle stops in D and R. Lean at idle (+14% total), fine at cruise.
    Idle sags in R and stalls once, warm, at about 12 minutes."""
    cols = ["time", "elapsed_s", "RPM", "SPEED", "THROTTLE_POS", "INTAKE_PRESSURE", "COOLANT_TEMP",
            "SHORT_FUEL_TRIM_1", "LONG_FUEL_TRIM_1", "O2_B1S1", "CONTROL_MODULE_VOLTAGE", "FUEL_STATUS", "note"]
    rows, t = [], 0.0
    slow = ["COOLANT_TEMP", "SHORT_FUEL_TRIM_1", "LONG_FUEL_TRIM_1", "O2_B1S1", "CONTROL_MODULE_VOLTAGE", "FUEL_STATUS"]
    i = 0
    plan = [("P", 120, "idle"), ("D", 300, "drive"), ("D", 60, "idle"), ("D", 180, "drive"), ("R", 50, "idle"),
            ("R", 1, "stall"), ("P", 30, "idle"), ("D", 240, "drive"), ("D", 60, "idle")]
    for lever, dur, kind in plan:
        first = True
        end = t + dur
        while t < end:
            cool = min(90, 15 + t / 6)
            r = {"time": "", "elapsed_s": round(t, 1), "note": lever if first else ""}
            first = False
            if kind == "idle":
                base = 850 if lever in ("P", "N") else (680 if lever == "R" else 760)
                r.update(RPM=base + 25 * math.sin(t), SPEED=0, THROTTLE_POS=14, INTAKE_PRESSURE=33)
                stft, ltft = 4, 10
            elif kind == "drive":
                r.update(RPM=2200, SPEED=55, THROTTLE_POS=24, INTAKE_PRESSURE=55)
                stft, ltft = -6, 8   # total +2: fine at cruise; LTFT is shared, STFT does the difference
            else:
                r.update(RPM=0, SPEED=0, THROTTLE_POS=14, INTAKE_PRESSURE=100)
                r["note"] = "STALL?"
                stft, ltft = 0, 10
            vals = {"COOLANT_TEMP": cool, "SHORT_FUEL_TRIM_1": stft, "LONG_FUEL_TRIM_1": ltft,
                    "O2_B1S1": 0.45 + 0.35 * math.sin(t * 2.3), "CONTROL_MODULE_VOLTAGE": 14.1 if r["RPM"] else 12.3,
                    "FUEL_STATUS": "Closed loop, using oxygen sensor feedback" if cool > 60 else "Open loop due to insufficient engine temperature"}
            k = slow[i % len(slow)]
            r[k] = vals[k]
            if kind == "stall" or (i % 3 == 0):  # make trims a bit denser for the test
                r["SHORT_FUEL_TRIM_1"], r["LONG_FUEL_TRIM_1"] = stft, ltft
            rows.append(r)
            i += 1
            t += 1.0
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


class TestAnalyse(unittest.TestCase):
    def test_synthetic_drive(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "drive.csv"
            synthetic_drive(p)
            a = drive.analyse(p, {"name": "Test", "idle_rpm_spec": 850, "lever": ["P", "R", "N", "D", "2", "L"]})
        by = {f["id"]: f for f in a["findings"]}
        self.assertEqual(by["trims"]["title"], "Lean at idle, better at speed")
        self.assertEqual(len(a["stalls"]), 1)
        st = a["stalls"][0]
        self.assertEqual(st["lever"], "R")
        self.assertGreaterEqual(st["coolant"], 75)
        self.assertTrue(10 < st["minutes_since_start"] < 14)
        self.assertEqual(by["idle"]["verdict"], "check")
        self.assertIn("R", a["idle_by_lever"])
        self.assertLess(a["idle_by_lever"]["R"]["median"], a["idle_by_lever"]["P"]["median"])
        self.assertEqual(a["safety"], [])
        self.assertGreater(a["overview"]["distance_km"], 5)

    def test_refuses_private(self):
        with self.assertRaises(ValueError):
            drive.analyse(Path("x/private/log.csv"))


if __name__ == "__main__":
    unittest.main()
