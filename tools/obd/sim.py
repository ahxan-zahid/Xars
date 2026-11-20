"""A pretend car for trying the guided tests without a car (tests.py --demo).

It reacts to each test step's `sim` hints (engine off / idle / rev, a load switched on, a
cold start...). Numbers are made up to look plausible. They are NOT measurements of any car,
and nothing from the simulator is saved as a real log.

Warm-up and heat-up run about 10x faster than a real engine, so the long tests finish in minutes.
"""

import math
import random

FUEL_CUT = "Open loop due to engine load OR fuel cut due to deceleration"
CLOSED = "Closed loop, using oxygen sensor feedback to determine fuel mix"


class Sim:
    DIPS = {"D": 120, "R": 170, "AC": 90, "ELEC": 50}
    SETTLE = {"D": -40, "R": -50, "AC": 40, "ELEC": 0}

    def __init__(self, profile, seed=1):
        self.idle = profile.get("idle_rpm") or 800
        self.rng = random.Random(seed)
        self.coolant = 88.0
        self.iat = 24.0
        self.fan = False
        self.hint_key = None
        self.t_change = 0.0
        self.t_last = None
        self.engine = "idle"
        self.speed = 0.0
        self.rpm = float(self.idle)
        self.cold_started = False

    def _noise(self, a):
        return self.rng.uniform(-a, a)

    def read(self, names, t, hint):
        """Values for these reading names at time t, given the current step's hint."""
        key = repr(sorted(hint.items()))
        if key != self.hint_key:
            self.hint_key, self.t_change = key, t
            if hint.get("cold") and hint.get("engine") == "off" and not self.cold_started:
                self.coolant, self.iat = 21.0, 20.0
        dt = 0.0 if self.t_last is None else min(2.0, t - self.t_last)
        self.t_last = t
        since = t - self.t_change
        eng = hint.get("engine", self.engine)
        if eng != "crank" or since > 2.5:
            self.engine = eng
        load = hint.get("load")
        running = self.engine not in ("off",) and not (eng == "crank" and since < 1.5)
        if eng == "crank" and since >= 1.5:
            self.cold_started = True

        # temperatures (fast-forwarded)
        if running:
            target = 104 if self.coolant > 80 else 95
            rate = 0.35 if self.coolant < 80 else 0.08
            if self.fan:
                self.coolant -= 0.12 * dt * 10 / 10
            else:
                self.coolant += rate * dt if self.coolant < target else 0
        if not self.fan and self.coolant >= 99:
            self.fan = True
        elif self.fan and self.coolant <= 94:
            self.fan = False
        fan_on = self.fan or (load == "AC" and hint.get("fan"))

        # rpm
        cold_extra = max(0.0, 70 - self.coolant) * 6
        base = self.idle + cold_extra
        if eng in ("off",):
            rpm = 0.0
        elif eng == "crank":
            rpm = 0.0 if since < 1.5 else 1300 * math.exp(-(since - 1.5) / 3) + base
        elif eng == "rev":
            rpm = hint.get("rpm", 2500) + self._noise(40)
        elif eng == "snap":
            ph = since % 3
            rpm = base + (1700 * math.exp(-ph / 0.5) if ph < 1.5 else 0)
        elif eng in ("drive", "coast"):
            if eng == "drive":
                self.speed += (hint.get("speed", 50) - self.speed) * min(1, dt * 0.4)
            else:
                self.speed = max(0, self.speed - 1.6 * dt)
            ratio = 75 if self.speed < 20 else 45 if self.speed < 42 else 31
            rpm = max(base, self.speed * ratio) + self._noise(25)
        else:
            rpm = base
            if load in self.DIPS:
                dip = self.DIPS[load] * math.exp(-since / 0.9)
                rpm += self.SETTLE[load] * (1 - math.exp(-since / 0.9)) - dip * min(1, since / 0.3)
            if fan_on:
                rpm += 20
            rpm += self._noise(12)
        self.rpm = rpm

        # electrics
        if eng == "off" or (eng == "crank" and since < 0.3):
            volt = 12.55
        elif eng == "crank" and since < 1.5:
            volt = 10.3 + self._noise(0.2)
        else:
            volt = 14.15 - (0.35 if load == "ELEC" and eng != "rev" else 0.1 if load == "ELEC" else 0) - (0.22 if fan_on else 0)
        volt += self._noise(0.03)

        # throttle
        tps_closed = 12.5
        if hint.get("tps") == "sweep":
            ph = since
            frac = ph / 5 if ph < 5 else 1 if ph < 7 else max(0, 1 - (ph - 7) / 5)
            tps = tps_closed + frac * (88 - tps_closed)
        elif eng == "rev":
            tps = 22
        elif eng == "snap":
            tps = tps_closed + (40 if since % 3 < 0.4 else 0)
        elif eng == "drive":
            tps = 18 + self._noise(1)
        else:
            tps = tps_closed
        tps += self._noise(0.2)

        # O2 and fuel status
        cut = eng == "coast" and rpm > 1100
        if not running or self.coolant < 55:
            o2, fs = 0.45, "Open loop due to insufficient engine temperature"
        elif cut:
            o2, fs = 0.04, FUEL_CUT
        elif eng == "snap":
            ph = since % 3
            o2, fs = (0.88 if ph < 0.8 else 0.08 if ph < 1.6 else 0.5), CLOSED
        else:
            hz = 1.0 if eng in ("rev", "drive") else 0.5
            o2, fs = (0.78 if math.sin(t * 2 * math.pi * hz) > 0 else 0.14), CLOSED
        o2 += self._noise(0.04)

        vals = {
            "RPM": round(max(0.0, rpm)), "COOLANT_TEMP": round(self.coolant, 1), "INTAKE_TEMP": round(self.iat + (8 if running else 0)),
            "ELM_VOLTAGE": round(volt, 2), "CONTROL_MODULE_VOLTAGE": round(volt + 0.1, 2),
            "THROTTLE_POS": round(tps, 1), "O2_B1S1": round(max(0.0, o2), 3), "FUEL_STATUS": fs,
            "SPEED": round(self.speed), "INTAKE_PRESSURE": round((32 if running else 101) + (8 if load in self.DIPS else 0) + self._noise(1)),
        }
        return {n: vals[n] for n in names if n in vals}

    def once(self, name):
        if name == "STATUS":
            mons = {k: {"available": True, "complete": k != "CATALYST_MONITORING"} for k in
                    ("MISFIRE_MONITORING", "FUEL_SYSTEM_MONITORING", "COMPONENT_MONITORING",
                     "CATALYST_MONITORING", "OXYGEN_SENSOR_MONITORING", "OXYGEN_SENSOR_HEATER_MONITORING")}
            return {"mil": False, "dtc_count": 0, "ignition": "spark", "monitors": mons}
        if name in ("GET_DTC", "GET_CURRENT_DTC"):
            return []
        if name == "FUEL_STATUS":
            return CLOSED
        return None  # MODE08_SUPPORT / MODE06_SUPPORT: no answer, like most petrol cars
