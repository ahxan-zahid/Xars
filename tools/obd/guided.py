"""Guided tests: step-by-step checks that watch live OBD readings while you do something to the car.

General for any petrol OBD-II car. Car-specific numbers (idle spec, lever positions, fan
temperature) come from the car's obd-profile.json; when one is missing, the tests use general
guidelines and say so in the result.

READ-ONLY. These are *not* actuator tests. A scan tool's actuator test commands the ECU to switch
something on (fan, fuel pump, idle valve). These tests never do that. *You* create the condition
(shift into D, switch the AC on, let the engine warm until the fan starts), and the test measures
how the engine and ECU react. See ACTUATOR_NOTE below for why, and what real actuator tests need.

This module holds no connection code, so the same tests run from the terminal (tests.py), from
the simulator (sim.py) and, later, from the dashboard.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass, field
from typing import Callable, Optional

ACTUATOR_NOTE = (
    "Real actuator tests (the scan tool tells the ECU to run the fan, click the idle valve, pulse an "
    "injector) are maker-specific commands. Standard OBD-II has only 'Mode 08' for this, and petrol "
    "cars almost never implement it; the Monitors test checks whether yours does. Guessing a maker's "
    "commands could do something unexpected, so these tools don't send any. To get real actuator "
    "tests: a scan tool that lists your exact model for 'bidirectional' or 'active' tests, or a "
    "specialist with the maker's tool."
)

# Verdicts, worst last. Wording is deliberately cautious: most limits are general guidelines.
VERDICTS = {
    "ok": "Looks normal",
    "info": "Info",
    "unknown": "Inconclusive",
    "check": "Worth checking",
    "fail": "Problem",
}
RANK = {"ok": 0, "info": 0, "unknown": 1, "check": 2, "fail": 3}
GENERAL = "general guideline, not this car's spec"

# Safety stop for tests that run the engine for a while: abort if the coolant reaches this.
COOLANT_STOP_C = 110

NICE = {"COOLANT_TEMP": "Coolant", "RPM": "Engine speed", "ELM_VOLTAGE": "Battery", "INTAKE_TEMP": "Intake air",
        "THROTTLE_POS": "Throttle", "INTAKE_PRESSURE": "Intake pressure", "O2_B1S1": "O2 sensor", "SPEED": "Speed",
        "FUEL_STATUS": "Fuel system"}
UNITS = {"COOLANT_TEMP": " °C", "RPM": " rpm", "ELM_VOLTAGE": " V", "INTAKE_TEMP": " °C", "THROTTLE_POS": " %",
         "INTAKE_PRESSURE": " kPa", "O2_B1S1": " V", "SPEED": " km/h"}


# --------------------------------------------------------------------------- data shapes

@dataclass
class Step:
    id: str
    title: str
    do: str                                  # what the person does, in plain words
    watch: list = field(default_factory=list)  # readings to ask for every cycle in this step
    seconds: Optional[float] = None          # ends by itself after this long
    ask: Optional[list] = None               # answer buttons; answering ends the step
    until: Optional[Callable] = None         # until(record, profile) -> True ends the step
    max_seconds: Optional[float] = None      # hard time limit for `until` / `ask` steps
    once: list = field(default_factory=list)  # readings to ask for once, at the start of the step
    expect: dict = field(default_factory=dict)  # {"engine": "running"|"off", "warm": True}
    safety: Optional[str] = None
    sim: dict = field(default_factory=dict)  # hints for the simulator only
    record: bool = True                      # False: a "get ready" step that isn't analysed
    skippable: bool = False


@dataclass
class Test:
    id: str
    name: str
    summary: str
    where: str                     # "parked" | "driving"
    minutes: str                   # rough duration, e.g. "3"
    why: str                       # what it tells you, for teaching
    steps: list
    analyse: Callable              # analyse(run) -> list[Finding]
    safety: list = field(default_factory=list)
    limits: list = field(default_factory=list)  # [(reading, threshold, message)]: abort if reading >= threshold


@dataclass
class Finding:
    label: str
    value: str
    verdict: str
    detail: str = ""
    basis: str = ""

    def as_dict(self):
        return {"label": self.label, "value": self.value, "verdict": self.verdict,
                "verdict_text": VERDICTS[self.verdict], "detail": self.detail, "basis": self.basis}


@dataclass
class StepRecord:
    id: str
    t0: float
    t1: Optional[float] = None
    samples: list = field(default_factory=list)  # [(t, {name: value})]
    answer: Optional[str] = None
    skipped: bool = False
    once: dict = field(default_factory=dict)

    def series(self, name):
        return [(t, v[name]) for t, v in self.samples if isinstance(v.get(name), (int, float))]

    def values(self, name):
        return [v for _, v in self.series(name)]

    def last(self, name):
        s = self.series(name)
        return s[-1][1] if s else None

    def duration(self):
        return (self.t1 if self.t1 is not None else (self.samples[-1][0] if self.samples else self.t0)) - self.t0


# --------------------------------------------------------------------------- helpers

def med(xs):
    return statistics.median(xs) if xs else None


def window(series, t0, t1):
    return [v for t, v in series if t0 <= t <= t1]


def tail(rec, name, seconds):
    s = rec.series(name)
    if not s:
        return []
    end = s[-1][0]
    return window(s, end - seconds, end)


def rate_hz(rec, name):
    s = rec.series(name)
    if len(s) < 2 or s[-1][0] <= s[0][0]:
        return None
    return (len(s) - 1) / (s[-1][0] - s[0][0])


def f0(x, unit=""):
    return "—" if x is None else f"{x:.0f}{unit}"


def f1(x, unit=""):
    return "—" if x is None else f"{x:.1f}{unit}"


def f2(x, unit=""):
    return "—" if x is None else f"{x:.2f}{unit}"


def stalled(rec):
    """True if RPM fell below 300 after the engine had been running in this step."""
    running = False
    for v in rec.values("RPM"):
        if v > 400:
            running = True
        elif running and v < 300:
            return True
    return False


def coarse_note(rec, name, need_hz):
    hz = rate_hz(rec, name)
    if hz is not None and hz < need_hz:
        return f" Readings came about {hz:.1f} times a second, so short dips can be missed."
    return ""


def lever_has(profile, pos):
    lever = profile.get("lever") or []
    return pos in lever


def is_auto(profile):
    return (profile.get("gearbox") or "").lower() in ("automatic", "cvt", "at")


# --------------------------------------------------------------------------- the run

class Run:
    """One run of one test: drives the steps, collects readings, then analyses them."""

    def __init__(self, test, profile, supported=None):
        self.test, self.profile = test, profile
        self.supported = supported  # set of reading names the car answers, or None = don't filter
        self.records = {}          # step id -> StepRecord
        self.order = []
        self.i = -1
        self.warnings = []
        self.marks = []            # (t, text) for the CSV note column
        self.aborted = None
        self.findings = None
        self.pending_once = []
        self.t = 0.0
        self._checked_expect = False

    # -- state
    @property
    def step(self):
        return self.test.steps[self.i] if 0 <= self.i < len(self.test.steps) else None

    @property
    def rec(self):
        s = self.step
        return self.records.get(s.id) if s else None

    @property
    def done(self):
        return self.findings is not None

    def watch(self):
        """Readings to ask for this cycle."""
        s = self.step
        if not s:
            return []
        names = list(s.watch)
        for name, _, _ in self.test.limits:
            if name not in names:
                names.append(name)
        if self.supported is not None:
            names = [n for n in names if n in self.supported or n == "ELM_VOLTAGE"]
        return names

    def unsupported_watch(self):
        if self.supported is None or not self.step:
            return []
        return [n for n in self.step.watch if n not in self.supported and n != "ELM_VOLTAGE"]

    # -- driving
    def start(self, t):
        self.t = t
        self.marks.append((t, f"TEST {self.test.id} start"))
        self._enter(0, t)

    def _enter(self, i, t):
        if self.rec and self.rec.t1 is None:
            self.rec.t1 = t
        self.i = i
        self._checked_expect = False
        if i >= len(self.test.steps):
            return self._finish(t)
        s = self.step
        self.records[s.id] = StepRecord(s.id, t)
        self.order.append(s.id)
        self.pending_once = list(s.once)
        self.marks.append((t, f"TEST {self.test.id}: {s.id}"))
        missing = self.unsupported_watch()
        if missing:
            self.warnings.append(f"{s.title}: the car doesn't report {', '.join(missing)}.")

    def feed(self, t, values):
        """Give the run the readings from one cycle. Advances steps that end by themselves."""
        if self.done:
            return
        self.t = t
        rec, s = self.rec, self.step
        rec.samples.append((t, dict(values)))
        for name, limit, msg in self.test.limits:
            v = values.get(name)
            if isinstance(v, (int, float)) and v >= limit:
                return self.abort(t, f"{NICE.get(name, name)} reached {v:g}{UNITS.get(name, '')}. {msg}")
        if not self._checked_expect and t - rec.t0 >= 4:
            self._checked_expect = True
            self._check_expect(s, rec)
        elapsed = t - rec.t0
        if s.seconds is not None and elapsed >= s.seconds and not s.ask:
            return self._enter(self.i + 1, t)
        if s.until and s.until(rec, self.profile):
            return self._enter(self.i + 1, t)
        if s.max_seconds is not None and elapsed >= s.max_seconds:
            rec.answer = rec.answer or "timed out"
            return self._enter(self.i + 1, t)

    def _check_expect(self, s, rec):
        e = s.expect
        rpm = rec.last("RPM")
        if e.get("engine") == "running" and rpm is not None and rpm < 400:
            self.warnings.append(f"{s.title}: the engine didn't seem to be running (RPM {rpm:.0f}).")
        if e.get("engine") == "off" and rpm is not None and rpm > 300:
            self.warnings.append(f"{s.title}: the engine seemed to be running (RPM {rpm:.0f}); this step wants it off.")
        cool = rec.last("COOLANT_TEMP")
        if e.get("warm") and cool is not None and cool < 70:
            self.warnings.append(f"{s.title}: the engine wasn't warm yet (coolant {cool:.0f} °C). Results may be off.")

    def act(self, action, t, value=None):
        """next | skip | answer | abort"""
        if self.done or not self.step:
            return
        if action == "abort":
            return self.abort(t, value or "Stopped by you.")
        if action == "answer" and self.step.ask:
            self.rec.answer = value
            self.marks.append((t, f"TEST {self.test.id}: {self.step.id} = {value}"))
            return self._enter(self.i + 1, t)
        if action == "skip":
            self.rec.skipped = True
            return self._enter(self.i + 1, t)
        if action == "next":
            return self._enter(self.i + 1, t)

    def abort(self, t, reason):
        self.aborted = reason
        self.marks.append((t, f"TEST {self.test.id} stopped: {reason}"))
        if self.rec and self.rec.t1 is None:
            self.rec.t1 = t
        self._finish(t)

    def _finish(self, t):
        self.i = len(self.test.steps)
        try:
            self.findings = self.test.analyse(self)
        except Exception as e:  # an analysis bug must not lose the recorded data
            self.findings = [Finding("Analysis", "error", "unknown", f"The analysis failed: {e!r}. The raw data is saved.")]
        if self.aborted:
            self.findings.insert(0, Finding("Stopped early", self.aborted, "check" if "Stopped by you" in self.aborted else "fail"))
        self.marks.append((t, f"TEST {self.test.id} end"))

    # -- once readings
    def take_once(self):
        out, self.pending_once = self.pending_once, []
        return out

    def give_once(self, name, value):
        if self.rec:
            self.rec.once[name] = value

    # -- results
    def get(self, step_id):
        r = self.records.get(step_id)
        return None if (r is None or r.skipped) else r

    def summary(self):
        if not self.findings:
            return "unknown"
        worst = max((f.verdict for f in self.findings), key=lambda v: RANK[v])
        return "ok" if RANK[worst] == 0 else worst

    def state(self):
        s = self.step
        rec = self.rec
        return {
            "test": self.test.id, "name": self.test.name, "done": self.done, "aborted": self.aborted,
            "step_index": self.i, "step_count": len(self.test.steps),
            "step": None if not s else {
                "id": s.id, "title": s.title, "do": s.do, "safety": s.safety, "ask": s.ask,
                "seconds": s.seconds, "max_seconds": s.max_seconds, "skippable": s.skippable,
                "elapsed": round(self.t - rec.t0, 1) if rec else 0, "watch": self.watch(),
                "manual": s.seconds is None and not s.ask and s.until is None,
            },
            "sim": s.sim if s else {},
            "warnings": list(self.warnings),
            "findings": [f.as_dict() for f in self.findings] if self.findings else None,
            "summary": self.summary() if self.done else None,
        }


# =========================================================================== the tests

# ---- 1. Monitors and codes ---------------------------------------------------------

def _monitors(profile):
    def analyse(run):
        out = []
        mil = run.get("bulb")
        if mil and mil.answer:
            if mil.answer == "It lit up":
                out.append(Finding("Check-engine bulb at key-on", "lights up", "ok",
                                   "The bulb works, so 'no light while driving' really means no active fault."))
            elif mil.answer == "It didn't light":
                out.append(Finding("Check-engine bulb at key-on", "didn't light", "check",
                                   "The bulb or its circuit may be dead, so the light can't warn you. Codes below are "
                                   "read directly from the ECU, so they still count."))
            else:
                out.append(Finding("Check-engine bulb at key-on", mil.answer, "unknown"))
        rec = run.get("read")
        o = rec.once if rec else {}
        st = o.get("STATUS")
        if isinstance(st, dict):
            out.append(Finding("Check-engine light (ECU says)", "ON" if st.get("mil") else "off",
                               "check" if st.get("mil") else "ok"))
            mons = st.get("monitors") or {}
            avail = {k: v for k, v in mons.items() if v.get("available")}
            incomplete = [k for k, v in avail.items() if not v.get("complete")]
            nice = lambda k: k.replace("_MONITORING", "").replace("_", " ").lower()
            if avail:
                out.append(Finding("Self-tests this ECU runs", f"{len(avail)}", "info",
                                   ", ".join(nice(k) for k in avail),
                                   "Readiness monitors: checks the ECU runs on itself while you drive."))
                out.append(Finding("Self-tests not yet finished", f"{len(incomplete)}", "info",
                                   (", ".join(nice(k) for k in incomplete) +
                                    ". Normal for a few drives after the battery was disconnected or codes were cleared; "
                                    "if it stays incomplete for weeks, that monitor's conditions are never met or it is failing.")
                                   if incomplete else "All finished."))
        elif "STATUS" in o:
            out.append(Finding("Monitor status", "no answer", "unknown", "The car didn't answer the status request."))
        for key, label in (("GET_DTC", "Stored fault codes"), ("GET_CURRENT_DTC", "Pending fault codes")):
            if key not in o:
                continue
            codes = o[key]
            if codes is None:
                out.append(Finding(label, "no answer", "unknown"))
            elif not codes:
                out.append(Finding(label, "none", "ok"))
            else:
                out.append(Finding(label, ", ".join(c for c, _ in codes), "check",
                                   "Each code is explained below." +
                                   (" Pending = seen once, not confirmed yet." if key == "GET_CURRENT_DTC" else "")))
                for c, d in codes:
                    out.append(_code_finding(c, d, run.profile, pending=key == "GET_CURRENT_DTC"))
        if o.get("FUEL_STATUS"):
            out.append(Finding("Fuel system status now", str(o["FUEL_STATUS"]), "info",
                               "Closed loop = the ECU is using the O2 sensor to fine-tune fuel (normal when warm)."))
        m8 = o.get("MODE08_SUPPORT")
        if "MODE08_SUPPORT" in o:
            tids = parse_support(m8, "48", "00")
            if tids:
                out.append(Finding("Standard actuator tests (Mode 08)", "TIDs " + ", ".join(f"{t:02X}" for t in tids), "info",
                                   "The ECU lists standard on-board control tests. Usually only an evaporative "
                                   "(EVAP) leak-test seal. We still don't run them: find what each one does for this "
                                   "car first.", ACTUATOR_NOTE))
            else:
                out.append(Finding("Standard actuator tests (Mode 08)", "none offered", "info",
                                   "Normal for petrol cars. Actuator tests (fan, idle valve, injectors) need the "
                                   "maker's own commands.", ACTUATOR_NOTE))
        if "MODE06_SUPPORT" in o:
            out.append(Finding("Detailed self-test results (Mode 06)",
                               "offered" if parse_support(o.get("MODE06_SUPPORT"), "46", "00") else "not offered", "info",
                               "Mode 06 holds the numbers behind each self-test (e.g. misfire counts). python-OBD reads "
                               "it on CAN cars only."))
        return out or [Finding("Monitors", "no data", "unknown", "Nothing came back from the car.")]

    return Test(
        id="monitors", name="Self-tests and codes",
        summary="Is the check-engine bulb working, which self-tests has the ECU finished, any stored or pending codes, "
                "and does the car offer standard actuator tests.",
        where="parked", minutes="1",
        why="The ECU runs its own checks ('readiness monitors') while you drive and stores a code when one fails. "
            "A pending code is a fault seen once and not yet confirmed. This test reads them without clearing anything.",
        steps=[
            Step("bulb", "Check-engine bulb", "Key OFF. Then turn the key to ON without starting, and watch the dash. "
                 "Does the orange check-engine (engine-shaped) light come on for a few seconds?",
                 ask=["It lit up", "It didn't light", "Not sure"], sim={"engine": "off"}),
            Step("read", "Read the ECU", "Leave the ignition ON (engine running is fine too). Reading…",
                 seconds=2, once=["STATUS", "GET_DTC", "GET_CURRENT_DTC", "FUEL_STATUS", "MODE08_SUPPORT", "MODE06_SUPPORT"],
                 sim={"engine": "off"}),
        ],
        analyse=analyse,
    )


def _code_finding(code, desc, profile, pending=False):
    """One fault code, explained by decode.describe() (cars-83's DTC library) when it's available."""
    label = f"{code}" + (" (pending)" if pending else "")
    try:
        from decode import describe
        d = describe(code, profile)
    except Exception:  # library missing or failed: fall back to python-OBD's one-line description
        d = None
    if not d or not d.get("valid"):
        return Finding(label, desc or "no description", "check",
                       "Look this code up for this exact model before buying parts.")
    title = d.get("title") or desc or "maker-specific code"
    parts = []
    if d.get("stop_driving"):
        parts.append("⚠ " + d["stop_driving"])
    if not d.get("title"):
        parts.append("Maker-specific: the meaning depends on the make and model, so it isn't guessed here.")
    if d.get("causes"):
        parts.append("Likely causes: " + "; ".join(d["causes"][:4]) + ".")
    if d.get("checks"):
        parts.append("Cheapest checks first: " + "; ".join(d["checks"][:3]) + ".")
    verdict = "fail" if d.get("severity") == "stop" else "check"  # conditional stop advice is still shown above
    return Finding(label, title, verdict, " ".join(parts), d.get("title_source") or "")


def parse_support(raw, reply_mode, pid):
    """Read a 'supported' bitmap out of a raw reply like '48 00 80 00 00 00'. Returns the IDs set."""
    if not raw:
        return []
    hexs = "".join(ch for ch in str(raw).upper() if ch in "0123456789ABCDEF")
    at = hexs.find(reply_mode + pid)
    if at < 0 or len(hexs) < at + 12:
        return []
    bits = int(hexs[at + 4: at + 12], 16)
    return [i + 1 for i in range(32) if bits & (1 << (31 - i)) and (i + 1) % 0x20]


# ---- 2. Idle control response --------------------------------------------------------

LOAD_STEPS_AUTO = [("D", "D, foot firmly on the brake"), ("R", "R, foot firmly on the brake")]


def _idle_load(profile):
    idle = profile.get("idle_rpm")
    auto = is_auto(profile)
    steps = [
        Step("listen", "Listen for the idle valve (optional)",
             "Engine OFF. Stand by the throttle body (where the intake hose meets the engine). A helper turns the key "
             "to ON, waits 5 s, then OFF. On many cars the idle-control valve or motor gives a short buzz or click "
             "each time.",
             ask=["Heard it", "Heard nothing", "Couldn't tell"], skippable=True, sim={"engine": "off"}),
        Step("base", "Warm idle, no load",
             "Start the engine (it must be fully warm). Lever in P" + ("" if auto else " (manual: neutral, clutch released)")
             + ", handbrake on, AC off, lights and blower off. Hands off. 30 seconds.",
             watch=["RPM", "INTAKE_PRESSURE", "COOLANT_TEMP"], seconds=30, expect={"engine": "running", "warm": True},
             sim={"engine": "idle", "load": None}),
    ]
    loads = []  # (step id, rest step before it)
    prev = "base"
    if auto:
        for pos, text in LOAD_STEPS_AUTO:
            steps.append(Step(pos, f"In {pos}", f"Foot FIRMLY on the brake. Move the lever to {text.split(',')[0]}. Keep the brake on. 20 seconds.",
                              watch=["RPM", "INTAKE_PRESSURE"], seconds=20, sim={"engine": "idle", "load": pos},
                              safety="Car in gear: keep your foot hard on the brake, handbrake on, nobody in front or behind."))
            loads.append((pos, prev))
            rest = f"{pos}_rest"
            steps.append(Step(rest, "Back to neutral", "Lever back to N (keep the brake on). 12 seconds.",
                              watch=["RPM", "INTAKE_PRESSURE"], seconds=12, sim={"engine": "idle", "load": None}))
            prev = rest
    if profile.get("has_ac", True):
        steps.append(Step("ac", "AC on", "Lever in P" + ("" if auto else "/neutral") + ". Switch the AC on (coldest, fan low). 30 seconds.",
                          watch=["RPM", "INTAKE_PRESSURE"], seconds=30, sim={"engine": "idle", "load": "AC"}))
        loads.append(("ac", prev))
        steps.append(Step("ac_rest", "AC off", "AC off. 15 seconds.", watch=["RPM", "INTAKE_PRESSURE"], seconds=15,
                          sim={"engine": "idle", "load": None}))
        prev = "ac_rest"
    steps.append(Step("elec", "Electrical load", "Headlights on, blower on full, rear demister on. 30 seconds.",
                      watch=["RPM", "INTAKE_PRESSURE"], seconds=30, sim={"engine": "idle", "load": "ELEC"}))
    loads.append(("elec", prev))
    steps.append(Step("elec_rest", "All off", "Switch them all off. 10 seconds.", watch=["RPM"], seconds=10,
                      sim={"engine": "idle", "load": None}))

    names = {"D": "Into D", "R": "Into R", "ac": "AC on", "elec": "Lights + blower + demister"}

    def analyse(run):
        out = []
        lis = run.get("listen")
        if lis and lis.answer:
            out.append(Finding("Idle valve sound at key ON/OFF", lis.answer,
                               "ok" if lis.answer == "Heard it" else "info",
                               "" if lis.answer == "Heard it" else
                               "Not hearing it proves nothing: not every type of idle valve makes a sound, and not "
                               "every ECU moves it at key-on."))
        base = run.get("base")
        if not base or not base.values("RPM"):
            return out + [Finding("Warm idle", "no RPM data", "unknown")]
        b = med(tail(base, "RPM", 15))
        if idle:
            diff = b - idle
            v = "ok" if abs(diff) <= 50 else "check" if abs(diff) <= 150 else "fail"
            out.append(Finding("Warm idle, no load", f"{b:.0f} rpm (spec {idle})", v,
                               f"{diff:+.0f} rpm from spec." + (" A high idle hides weak idle control and costs fuel." if diff > 50 else
                                                                 " A low idle leaves little margin when a load comes on." if diff < -50 else ""),
                               profile.get("sources", {}).get("idle_rpm_spec", "idle spec from the car's profile")))
        else:
            out.append(Finding("Warm idle, no load", f"{b:.0f} rpm", "info",
                               "Add this car's idle spec to obd-profile.json to compare against it."))
        mp = med(tail(base, "INTAKE_PRESSURE", 15))
        if mp is not None:
            out.append(Finding("Intake pressure at idle", f"{mp:.0f} kPa", "info" if mp <= 45 else "check",
                               "Most healthy petrol engines idle at about 25–40 kPa (strong vacuum). Higher can mean a vacuum "
                               "leak, worn engine, or late timing." if mp > 45 else "Strong vacuum: no sign of a big leak.", GENERAL))
        for sid, rest_id in loads:
            rec, rest = run.get(sid), run.get(rest_id)
            if not rec or not rest:
                continue
            out.append(_load_finding(names.get(sid, sid), rec, rest, idle))
        if any(stalled(r) for r in run.records.values()):
            out.append(Finding("Stall during the test", "yes", "fail",
                               "The engine died during the test. Note which step: that load is too much for the idle control."))
        return out

    return Test(
        id="idle-load", name="Idle control response",
        summary="Adds one load at a time (gear, AC, lights) and measures how far the idle dips and how fast it recovers.",
        where="parked", minutes="4",
        why="At idle the ECU keeps the engine turning by letting in a little extra air (through the idle-control valve) "
            "whenever a load comes on. If the valve is dirty or sticking, the RPM dips too far or stays low, and the "
            "engine can stall. This is the passive version of an 'idle valve actuator test'.",
        steps=steps, analyse=analyse,
        safety=["Never run the engine in a closed garage (carbon monoxide).",
                "Handbrake on. In D or R keep your foot hard on the brake. Nobody in front of or behind the car."],
        limits=[("COOLANT_TEMP", COOLANT_STOP_C, "Switch the engine off and let it cool.")],
    )


def _load_finding(label, rec, rest, idle):
    b = med(tail(rest, "RPM", 10))
    s = rec.series("RPM")
    if b is None or len(s) < 3:
        return Finding(label, "not enough data", "unknown")
    t0 = rec.t0
    early = window(s, t0, t0 + 6) or [v for _, v in s[:3]]
    low = min(early)
    dip = b - low
    settle = med(tail(rec, "RPM", 8)) if rec.duration() >= 12 else med([v for _, v in s[-3:]])
    t_low = next(t for t, v in s if v == low)
    rec_t = next((t for t, v in s if t >= t_low and v >= settle - 50), None)
    recover = None if rec_t is None else rec_t - t0
    m_rest, m_load = med(tail(rest, "INTAKE_PRESSURE", 10)), med(tail(rec, "INTAKE_PRESSURE", 8))
    parts = [f"Idle before {b:.0f}, lowest {low:.0f}, settled {settle:.0f} rpm."]
    if recover is not None:
        parts.append(f"Back within 50 rpm of settled after {recover:.1f} s.")
    if m_rest is not None and m_load is not None:
        parts.append(f"Intake pressure {m_rest:.0f} → {m_load:.0f} kPa (rises as the ECU adds air and the load grows).")
    if stalled(rec):
        v, why = "fail", "Stalled under this load."
    elif dip > 300 or (idle and settle < idle - 200):
        v, why = "fail", "Big dip or low settled idle: close to stalling."
    elif dip > 150 or (recover is not None and recover > 3) or (idle and settle < idle - 120):
        v, why = "check", "Dip is larger or slower than usual."
    else:
        v, why = "ok", "Small dip, quick recovery."
    return Finding(label, f"dip {dip:.0f} rpm", v, why + " " + " ".join(parts) + coarse_note(rec, "RPM", 3),
                   "general guideline: a healthy idle control usually keeps a dip under ~150 rpm and recovers in 1–2 s")


# ---- 3. Radiator fan ------------------------------------------------------------------

def _fan(profile):
    known = profile.get("fan_on_c")
    stop_c = min(COOLANT_STOP_C, (known + 8) if known else 108)
    watch = ["COOLANT_TEMP", "ELM_VOLTAGE", "RPM"]

    def fan_on(rec, prof):
        return False  # ends by the answer button or by the coolant limit

    steps = [
        Step("ready", "Warm, parked, idling",
             "Engine fully warm (driven at least 15 min). Park outside or somewhere well ventilated, P or neutral, "
             "handbrake on, everything electrical off. Open the bonnet if you want to see the fan. 10 seconds.",
             watch=watch, seconds=10, expect={"engine": "running", "warm": True},
             safety="The fan can start at any moment, even with the engine off on some cars. Keep hands, hair, sleeves "
                    "and ties clear. Never open the radiator cap when warm.",
             sim={"engine": "idle", "warm": True}),
    ]
    if profile.get("has_ac", True):
        steps += [
            Step("ac", "AC on", "Switch the AC on. Look or listen at the front of the car: did a fan start within about 10 s?",
                 watch=watch, ask=["A fan started", "No fan started", "Not sure"], sim={"engine": "idle", "load": "AC", "fan": True}),
            Step("ac_off", "AC off", "Switch the AC off. 20 seconds.", watch=watch, seconds=20, sim={"engine": "idle", "load": None}),
        ]
    steps += [
        Step("wait_on", "Wait for the fan",
             "Keep idling with everything off. Press 'Fan came on' the moment you hear or see the radiator fan start. "
             f"The test stops by itself if the coolant reaches {stop_c} °C. Stop sooner if the hot warning light comes on.",
             watch=watch, ask=["Fan came on"], until=fan_on, max_seconds=25 * 60, sim={"engine": "idle", "load": None}),
        Step("wait_off", "Fan running",
             "Keep idling. Press 'Fan stopped' when it switches off (or wait; this step ends after 4 minutes).",
             watch=watch, ask=["Fan stopped"], max_seconds=240, sim={"engine": "idle", "load": None}),
    ]

    def analyse(run):
        out = []
        ac = run.get("ac")
        if ac and ac.answer:
            out.append(Finding("Fan with AC on", ac.answer, "info",
                               "Many cars run a fan whenever the AC is on, but not all. A 'no' here is only a problem if "
                               "this car is known to do it (check the manual)."))
        on, off = run.get("wait_on"), run.get("wait_off")
        if not on:
            return out + [Finding("Fan switch-on", "not tested", "unknown")]
        temps = on.series("COOLANT_TEMP")
        if on.answer == "Fan came on":
            t_on = on.t1 or on.samples[-1][0]
            c_on = temps[-1][1] if temps else None
            if c_on is None:
                out.append(Finding("Fan switched on at", "no coolant data", "unknown"))
            elif known:
                v = "ok" if abs(c_on - known) <= 4 else "check"
                out.append(Finding("Fan switched on at", f"{c_on:.0f} °C (expected about {known} °C)", v,
                                   "" if v == "ok" else "Off by more than ~4 °C: the switch, sensor or ECU reading may be off.",
                                   profile.get("sources", {}).get("fan_on_c", "from the car's profile")))
            else:
                v = "ok" if c_on <= 105 else "check"
                out.append(Finding("Fan switched on at", f"{c_on:.0f} °C", v,
                                   "Typical for many petrol cars is about 90–105 °C." if v == "ok" else
                                   "Later than most cars. Check this car's spec before worrying.", GENERAL))
            if off:
                after = off.values("COOLANT_TEMP")
                if after and c_on is not None:
                    peak, end = max(after), after[-1]
                    v = "ok" if peak - c_on <= 3 and end <= c_on else "check"
                    out.append(Finding("Temperature after the fan started", f"peak {peak:.0f}, end {end:.0f} °C", v,
                                       "The fan pulled the temperature back down." if v == "ok" else
                                       "Kept climbing with the fan on: weak fan, blocked radiator fins, low coolant, or a "
                                       "thermostat or water pump problem."))
                if off.answer == "Fan stopped" and off.values("COOLANT_TEMP"):
                    out.append(Finding("Fan switched off at", f"{off.values('COOLANT_TEMP')[-1]:.0f} °C", "info",
                                       "Usually a few degrees below the switch-on temperature."))
            v_before = window(on.series("ELM_VOLTAGE"), t_on - 20, t_on - 2)
            v_after = window(off.series("ELM_VOLTAGE"), t_on + 1, t_on + 8) if off else []
            if len(v_before) >= 3 and len(v_after) >= 2:
                drop = med(v_before) - med(v_after)
                out.append(Finding("Battery voltage when the fan started", f"{drop:+.2f} V change" if drop < 0 else f"−{drop:.2f} V",
                                   "info",
                                   "A drop of about 0.1–0.3 V confirms a big electrical load (the fan motor) switched on "
                                   "at that moment." if drop >= 0.08 else
                                   "No clear voltage drop. If you're sure the fan started, fine; otherwise it may have been "
                                   "another fan or noise."))
        elif run.aborted and temps:
            out.append(Finding("Fan switch-on", f"no fan by {temps[-1][1]:.0f} °C", "fail",
                               "SWITCH THE ENGINE OFF and don't drive in slow traffic until this is fixed. Cheapest checks "
                               "first: fan fuse and relay, the fan's plug, coolant level (when cold). Then the fan motor and "
                               "the temperature switch or sensor that triggers it. A mechanic can do this quickly."))
        else:
            peak = max(v for _, v in temps) if temps else None
            if peak is not None and peak >= 102:
                out.append(Finding("Fan switch-on", f"no fan seen up to {peak:.0f} °C", "check",
                                   "Most fans have started by about 100–105 °C. Check this car's spec, then the fan fuse, relay "
                                   "and plug. Watch the temperature in slow traffic until this is understood."))
            else:
                out.append(Finding("Fan switch-on", f"no fan seen (coolant peaked {f0(peak, ' °C')})", "unknown",
                                   "The step ended before the fan started. If the coolant never got near 95–100 °C, the "
                                   "engine simply didn't get hot enough at idle (common in cool weather); try again on a warmer day."))
        return out

    return Test(
        id="fan", name="Radiator fan",
        summary="Lets the warm engine idle until the radiator fan switches on, then records the temperature and whether "
                "it pulls the temperature back down.",
        where="parked", minutes="5–25",
        why="At low speed there is no airflow through the radiator, so an electric fan does the job. If it never "
            "switches on, the engine overheats in traffic. A scan tool's 'fan actuator test' forces it on; here we "
            "wait for the ECU (or the fan's own temperature switch) to do it, which also tests that switch.",
        steps=steps, analyse=analyse,
        safety=["Never run the engine in a closed garage (carbon monoxide).",
                "Keep hands, hair and clothing away from the fan and belts.",
                "Never open the radiator or expansion-tank cap on a warm engine: hot coolant can spray out.",
                "Stop if the hot warning light comes on, or you see steam or smell coolant (sweet smell)."],
        limits=[("COOLANT_TEMP", stop_c, "Switch the engine off now: the fan didn't keep it cool.")],
    )


# ---- 4. Battery and charging ----------------------------------------------------------

def _started(rec, prof):
    v = rec.series("ELM_VOLTAGE")
    if len(v) < 4:
        return False
    dipped = any(x < 11.8 for _, x in v)
    end = v[-1][0]
    recent = window(v, end - 2, end)
    return dipped and len(recent) >= 2 and min(recent) >= 13.0


def _charging(profile):
    steps = [
        Step("rest", "Engine off", "Engine off for at least 10 minutes, everything off. Key to ON without starting. 10 seconds.",
             watch=["ELM_VOLTAGE"], seconds=10, sim={"engine": "off"}),
        Step("crank", "Start the engine", "Start the engine now. The test notices by itself when it has started.",
             watch=["ELM_VOLTAGE"], until=_started, max_seconds=30, sim={"engine": "crank"},
             safety="If it doesn't start within about 5 seconds of cranking, stop and wait 30 s before trying again."),
        Step("idle", "Idle, no load", "Idle with everything off. 30 seconds.", watch=["ELM_VOLTAGE", "RPM"], seconds=30,
             sim={"engine": "idle"}),
        Step("load", "Idle with loads", "Headlights on, blower full, rear demister on" +
             (", AC on" if profile.get("has_ac", True) else "") + ". 30 seconds.",
             watch=["ELM_VOLTAGE", "RPM"], seconds=30, sim={"engine": "idle", "load": "ELEC"}),
        Step("rev", "Loads on, 2,000 rpm", "Keep the loads on. Hold about 2,000 rpm in P or neutral for 20 seconds.",
             watch=["ELM_VOLTAGE", "RPM"], seconds=20, sim={"engine": "rev", "rpm": 2000, "load": "ELEC"}),
        Step("off", "Loads off", "Switch the loads off. Let it idle. 10 seconds.", watch=["ELM_VOLTAGE", "RPM"], seconds=10,
             sim={"engine": "idle"}),
    ]

    def analyse(run):
        out = []
        basis = "general guideline for a 12 V lead-acid battery; the adapter reads ~0.1–0.3 V below the battery terminals"
        r = run.get("rest")
        rv = med(r.values("ELM_VOLTAGE")) if r else None
        if rv is not None:
            v = "ok" if rv >= 12.4 else "check" if rv >= 12.1 else "fail"
            out.append(Finding("Battery at rest", f"{rv:.2f} V", v,
                               {"ok": "Well charged.", "check": "Partly charged: short trips, a weak battery, or a slow drain.",
                                "fail": "Low: battery flat or failing, or a drain with the car off."}[v]
                               + " Right after a drive, surface charge reads a little high.", basis))
        c = run.get("crank")
        if c:
            cv = c.values("ELM_VOLTAGE")
            low = min(cv) if cv else None
            if low is None or (rv is not None and low > rv - 0.3):
                out.append(Finding("Lowest voltage while cranking", "not caught", "unknown",
                                   "The dip is short; readings may have been too slow, or the adapter dropped out while cranking."
                                   + coarse_note(c, "ELM_VOLTAGE", 4)))
            else:
                v = "ok" if low >= 9.6 else "check"
                out.append(Finding("Lowest voltage while cranking", f"{low:.1f} V", v,
                                   "Healthy battery and starter." if v == "ok" else
                                   "Below ~9.6 V: weak battery, poor cable connections, or a heavy starter. "
                                   "Readings are spaced out, so the true low may be lower still.", basis))
            if c.answer == "timed out":
                out.append(Finding("Engine start", "not seen within 30 s", "unknown"))
        for sid, label, lo in (("idle", "Charging at idle", 13.4), ("load", "Charging at idle, loads on", 13.0),
                               ("rev", "Charging at 2,000 rpm, loads on", 13.4)):
            rec = run.get(sid)
            vals = tail(rec, "ELM_VOLTAGE", 15) if rec else []
            if not vals:
                continue
            x = med(vals)
            if x > 14.9:
                v, d = "fail", "Too high: the regulator may be overcharging, which boils the battery."
            elif x >= lo:
                v, d = "ok", "The alternator is charging."
            elif x >= lo - 0.4:
                v, d = "check", "On the low side: worn alternator or belt, poor earth, or a very flat battery soaking up current."
            else:
                v, d = "fail", "Not charging enough: alternator, its belt or wiring. Have it checked."
            out.append(Finding(label, f"{x:.2f} V", v, d, basis))
        return out

    return Test(
        id="charging", name="Battery and charging",
        summary="Battery at rest, the dip while cranking, and whether the alternator keeps up with lights, blower and "
                "demister at idle and at 2,000 rpm.",
        where="parked", minutes="3",
        why="The battery starts the car; the alternator then powers everything and recharges the battery. A weak "
            "alternator shows up at idle with big electrical loads on, exactly the winter-night situation.",
        steps=steps, analyse=analyse,
        safety=["Never run the engine in a closed garage (carbon monoxide).", "P or neutral and handbrake on while revving."],
    )


# ---- 5. Warm-up and thermostat --------------------------------------------------------

def _warm(rec, prof):
    s = rec.series("COOLANT_TEMP")
    if not s or s[-1][1] < 80:
        return False
    end = s[-1][0]
    last = window(s, end - 120, end)
    return end - rec.t0 >= 120 and len(last) >= 4 and max(last) - min(last) <= 6


def _warmup(profile):
    idle = profile.get("idle_rpm")
    steps = [
        Step("soak", "How long was it off?", "This test starts with a COLD engine. How long has the car been switched off?",
             ask=["6 hours or more", "2–6 hours", "Less than 2 hours"], sim={"engine": "off", "cold": True}),
        Step("cold", "Cold readings", "Key to ON, engine OFF. 15 seconds.",
             watch=["COOLANT_TEMP", "INTAKE_TEMP", "ELM_VOLTAGE"], seconds=15, expect={"engine": "off"},
             sim={"engine": "off", "cold": True}),
        Step("start", "Start and idle", "Start the engine. Leave it in P or neutral, foot off the pedal. 2 minutes.",
             watch=["RPM", "COOLANT_TEMP"], seconds=120, sim={"engine": "idle", "cold": True}),
        Step("warm", "Warm up", "Drive normally, or keep idling, until this step finishes by itself (coolant steady at "
             "80 °C or more for 2 minutes, or 25 minutes). If driving, a passenger watches this screen.",
             watch=["COOLANT_TEMP", "RPM", "SPEED"], until=_warm, max_seconds=25 * 60, sim={"engine": "idle", "cold": True}),
    ]

    def analyse(run):
        out = []
        soak = run.get("soak")
        cold = run.get("cold")
        if cold:
            ct, it = med(cold.values("COOLANT_TEMP")), med(cold.values("INTAKE_TEMP"))
            if ct is not None and it is not None:
                gap = ct - it
                long_soak = soak and soak.answer == "6 hours or more"
                if long_soak:
                    v = "ok" if abs(gap) <= 5 else "check" if abs(gap) <= 10 else "fail"
                    out.append(Finding("Cold: coolant vs intake air", f"{ct:.0f} vs {it:.0f} °C", v,
                                       "After a long rest both sensors should read about the outside temperature, so they "
                                       "should agree within a few degrees." + (
                                           "" if v == "ok" else f" They differ by {gap:+.0f} °C: one sensor (or its wiring) "
                                           "reads wrong. A coolant sensor reading too cold makes the ECU add fuel and "
                                           "raise the idle; too warm makes cold starts hard."), GENERAL))
                else:
                    out.append(Finding("Cold: coolant vs intake air", f"{ct:.0f} vs {it:.0f} °C", "info",
                                       "The engine hadn't rested long enough to compare the two sensors. Repeat after a night."))
            elif ct is not None:
                out.append(Finding("Cold coolant reading", f"{ct:.0f} °C", "info", "No intake air temperature to compare with."))
            rv = med(cold.values("ELM_VOLTAGE"))
            if rv is not None:
                out.append(Finding("Battery before start", f"{rv:.2f} V", "info"))
        st = run.get("start")
        if st and st.values("RPM"):
            fast = med(window(st.series("RPM"), st.t0 + 5, st.t0 + 35))
            end = med(tail(st, "RPM", 20))
            out.append(Finding("Cold fast idle", f"{f0(fast)} → {f0(end)} rpm over 2 min", "info",
                               "A cold engine idles faster, then the ECU lowers it as it warms." +
                               (f" Warm spec is {idle} rpm." if idle else "")))
        allc = []
        t_start = st.t0 if st else None
        for sid in ("start", "warm"):
            r = run.get(sid)
            if r:
                allc += r.series("COOLANT_TEMP")
        if allc and t_start is not None:
            t70 = next((t for t, v in allc if v >= 70), None)
            out.append(Finding("Time to reach 70 °C", "not reached" if t70 is None else f"{(t70 - t_start) / 60:.1f} min", "info",
                               "Depends a lot on weather and driving vs idling. Compare runs in similar weather."))
            jumps = [(a, b) for (ta, a), (tb, b) in zip(allc, allc[1:]) if tb - ta <= 15 and a - b >= 8]
            if jumps:
                out.append(Finding("Sudden coolant drops", f"{len(jumps)}", "check",
                                   "The reading fell 8 °C or more within seconds. Real coolant can't cool that fast: "
                                   "suspect the sensor, its plug or wiring (or an air pocket at the sensor)."))
            w = run.get("warm")
            plateau = med(tail(w, "COOLANT_TEMP", 120)) if w else None
            if plateau is not None:
                reached = w.answer != "timed out"
                if reached:
                    v = "ok" if 80 <= plateau <= 105 else "check"
                    d = "Settled in the normal warm range." if v == "ok" else "Settled outside the usual range."
                else:
                    v = "check" if plateau < 75 else "unknown"
                    d = ("Didn't reach a steady warm temperature in 25 minutes. If the engine was driven (not just idled), "
                         "a thermostat stuck open or a coolant sensor reading low is likely." if v == "check" else
                         "Still warming when the step ended.")
                out.append(Finding("Warm coolant temperature", f"{plateau:.0f} °C", v, d,
                                   "general guideline: most petrol engines settle at about 80–100 °C"))
        if any(stalled(r) for r in run.records.values()):
            out.append(Finding("Stall during warm-up", "yes", "fail",
                               "The engine died during warm-up. Look at the coolant temperature and RPM just before it in the CSV."))
        return out

    return Test(
        id="warmup", name="Cold start and warm-up",
        summary="Compares the coolant and intake-air sensors on a cold engine, then follows the warm-up to check the "
                "thermostat and the coolant sensor.",
        where="parked or driving", minutes="10–25",
        why="The ECU's coolant sensor decides how much extra fuel and idle speed a cold engine gets. If it reads wrong, "
            "the engine runs rich or idles badly. The thermostat keeps the engine at its working temperature; if it "
            "sticks open, the engine stays too cool and wastes fuel.",
        steps=steps, analyse=analyse,
        safety=["Never run the engine in a closed garage.", "If driving, the driver only drives: a passenger runs the laptop."],
        limits=[("COOLANT_TEMP", COOLANT_STOP_C, "Pull over safely and switch the engine off.")],
    )


# ---- 6. O2 sensor ---------------------------------------------------------------------

def _o2(profile):
    steps = [
        Step("idle", "Warm idle", "Engine fully warm. P or neutral, handbrake on, AC off. 20 seconds.",
             watch=["O2_B1S1", "RPM"], seconds=20, once=["FUEL_STATUS"], expect={"engine": "running"},
             sim={"engine": "idle", "warm": True}),
        Step("hold", "Hold 2,500 rpm", "Hold the engine steady at about 2,500 rpm for 30 seconds.",
             watch=["O2_B1S1", "RPM"], seconds=30, sim={"engine": "rev", "rpm": 2500}),
        Step("snap", "Snap the throttle", "Let it return to idle. Then three times, about 3 s apart: press the pedal "
             "quickly to about half and let go straight away. 15 seconds.",
             watch=["O2_B1S1", "RPM"], seconds=15, sim={"engine": "snap"}),
        Step("after", "Idle again", "Idle. 15 seconds.", watch=["O2_B1S1", "RPM"], seconds=15, sim={"engine": "idle"}),
    ]

    def analyse(run):
        out = []
        if run.supported is not None and "O2_B1S1" not in run.supported:
            return [Finding("Front O2 sensor", "not reported", "unknown",
                            "This car doesn't report a standard (narrowband) front O2 voltage. It may use a wideband sensor, "
                            "which needs a different test.")]
        i = run.get("idle")
        fs = i.once.get("FUEL_STATUS") if i else None
        if fs:
            closed = "closed loop" in str(fs).lower() and "open" not in str(fs).lower().split("closed")[0]
            out.append(Finding("Fuel control at warm idle", str(fs), "ok" if closed else "check",
                               "Closed loop: the ECU is using the O2 sensor." if closed else
                               "Not in closed loop when warm: the ECU is ignoring the O2 sensor (sensor fault, or not warm yet)."))
        h = run.get("hold")
        if h:
            vals, rpm = h.values("O2_B1S1"), med(h.values("RPM"))
            hz = rate_hz(h, "O2_B1S1")
            if len(vals) < 10:
                out.append(Finding("Switching at 2,500 rpm", "not enough readings", "unknown"))
            else:
                lo, hi = min(vals), max(vals)
                cross = sum(1 for a, b in zip(vals, vals[1:]) if (a - 0.45) * (b - 0.45) < 0)
                span = h.duration() or 30
                per10 = cross * 10 / span
                rate = f" Readings came {hz:.1f}× a second, so the true switching is likely faster than counted." if hz else ""
                if hi < 0.55 and lo > 0.3:
                    v, d = "fail", "Barely moves around the middle: a worn ('lazy') or cold sensor, or open loop."
                elif hi < 0.55:
                    v, d = "check", "Stays low (lean): a vacuum leak, low fuel pressure, or a sensor reading low."
                elif lo > 0.3:
                    v, d = "check", "Stays high (rich): too much fuel, a leaking injector, or a contaminated sensor."
                elif hi >= 0.7 and lo <= 0.25 and per10 >= 2:
                    v, d = "ok", "Swings rich and lean as it should."
                else:
                    v, d = "check", "Swings, but not fully or not often. Could be a tired sensor, or just slow readings."
                out.append(Finding("Switching at 2,500 rpm", f"{lo:.2f}–{hi:.2f} V, {per10:.1f} crossings per 10 s", v, d + rate,
                                   "general guideline for a narrowband sensor: roughly 0.1–0.9 V, switching about once a second or faster"))
                if rpm is not None and not 2000 <= rpm <= 3000:
                    out.append(Finding("Engine speed during the hold", f"{rpm:.0f} rpm", "info", "Aim for about 2,500 rpm next time."))
        s = run.get("snap")
        if s and len(s.values("O2_B1S1")) >= 5:
            vals = s.values("O2_B1S1")
            out.append(Finding("Snap: rich spike", f"max {max(vals):.2f} V", "ok" if max(vals) >= 0.8 else "check",
                               "Pressing the pedal should push it above ~0.8 V." if max(vals) < 0.8 else ""))
            out.append(Finding("Snap: lean dip on release", f"min {min(vals):.2f} V", "ok" if min(vals) <= 0.2 else "unknown",
                               "" if min(vals) <= 0.2 else "No clear dip: fuel cut may not happen in neutral on this car, or "
                               "the readings were too slow. The Fuel cut test checks this while driving."))
        return out

    return Test(
        id="o2", name="O2 sensor",
        summary="Checks that the front oxygen sensor swings between rich and lean and reacts to the throttle.",
        where="parked", minutes="2",
        why="The front O2 sensor tells the ECU whether the exhaust is rich (too much fuel) or lean. The ECU keeps "
            "correcting, so a healthy sensor flips back and forth between about 0.1 and 0.9 V. An old sensor gets slow, "
            "and the ECU then fuels less accurately, which wastes fuel.",
        steps=steps, analyse=analyse,
        safety=["P or neutral, handbrake on, nobody in front.", "Don't hold high revs for long with the car standing still."],
    )


# ---- 7. Throttle position sensor ------------------------------------------------------

def _tps(profile):
    steps = [
        Step("closed", "Foot off", "Ignition ON, engine OFF. Foot off the pedal. 8 seconds.",
             watch=["THROTTLE_POS"], seconds=8, expect={"engine": "off"}, sim={"engine": "off", "tps": "closed"}),
        Step("sweep", "Slow sweep", "Press the accelerator SLOWLY all the way to the floor (take about 5 s), hold 2 s, "
             "then let it up slowly (about 5 s). Press Next when your foot is off.",
             watch=["THROTTLE_POS"], max_seconds=60, sim={"engine": "off", "tps": "sweep"}),
        Step("closed2", "Foot off again", "Foot off. 8 seconds.", watch=["THROTTLE_POS"], seconds=8,
             sim={"engine": "off", "tps": "closed"}),
    ]

    def analyse(run):
        out = []
        c1, sw, c2 = run.get("closed"), run.get("sweep"), run.get("closed2")
        a = c1.values("THROTTLE_POS") if c1 else []
        if not a:
            return [Finding("Throttle sensor", "no data", "unknown")]
        closed = med(a)
        out.append(Finding("Closed throttle reading", f"{closed:.1f} %", "info",
                           "Raw sensor percentage. Closed usually reads above 0 (often about 5–20 %). Write it down: it's "
                           "the reference for any idle-screw or throttle-body work."))
        spread = max(a) - min(a)
        out.append(Finding("Steadiness when closed", f"±{spread / 2:.1f} %", "ok" if spread <= 1.0 else "check",
                           "" if spread <= 1.0 else "The reading wanders with the pedal still: worn sensor or a loose plug."))
        if sw:
            v = sw.values("THROTTLE_POS")
            if len(v) >= 6:
                full = max(v)
                out.append(Finding("Full throttle reading", f"{full:.1f} %", "ok" if full >= 70 else "check",
                                   "" if full >= 70 else "Low: the throttle may not open fully (cable slack, mat under the "
                                   "pedal), or the sensor is set wrong.", GENERAL))
                glitches = sum(1 for p, x, n in zip(v, v[1:], v[2:]) if abs(x - p) > 8 and abs(x - n) > 8 and (x - p) * (x - n) > 0)
                out.append(Finding("Smooth sweep", "no dropouts" if not glitches else f"{glitches} spike(s)",
                                   "ok" if not glitches else "check",
                                   "" if not glitches else "Sudden jumps during a slow sweep point to a worn track in the sensor."
                                   + coarse_note(sw, "THROTTLE_POS", 3)))
            else:
                out.append(Finding("Sweep", "too few readings", "unknown", coarse_note(sw, "THROTTLE_POS", 3)))
        b = c2.values("THROTTLE_POS") if c2 else []
        if b:
            back = med(b)
            d = back - closed
            out.append(Finding("Returns to closed", f"{back:.1f} % ({d:+.1f})", "ok" if abs(d) <= 1.0 else "check",
                               "Comes back to the same closed position." if abs(d) <= 1.0 else
                               "Doesn't return to the same place: sticky throttle (dirt, cable), or the sensor. Matters "
                               "because the ECU uses 'fully closed' to choose idle control and fuel cut."))
        return out

    return Test(
        id="tps", name="Throttle position sensor",
        summary="Engine off: reads the closed-throttle value, a slow sweep to full, and whether it comes back to the "
                "same closed value.",
        where="parked", minutes="1",
        why="The ECU needs to know exactly when your foot is off. 'Closed' switches on idle control and fuel cut when "
            "coasting; an automatic also uses throttle position to decide when to shift.",
        steps=steps, analyse=analyse,
        safety=["Engine OFF for this test."],
    )


# ---- 8. Deceleration fuel cut (driving) ----------------------------------------------

def _fuelcut(profile):
    w = ["RPM", "SPEED", "THROTTLE_POS", "O2_B1S1", "FUEL_STATUS"]
    steps = [
        Step("cruise", "Steady at about 50 km/h", "Passenger: tell the driver to hold a steady 50 km/h on a quiet, "
             "straight road with nobody close behind. Press Next when steady.",
             watch=w, max_seconds=180, sim={"engine": "drive", "speed": 50}),
        Step("coast", "Coast", "Driver: foot fully OFF the accelerator, stay in gear, no braking unless needed. "
             "10 seconds.", watch=w, seconds=10, sim={"engine": "coast"}),
    ]

    def analyse(run):
        c = run.get("coast")
        if not c or len(c.samples) < 4:
            return [Finding("Fuel cut", "not enough data", "unknown")]
        rows = [v for _, v in c.samples if isinstance(v.get("RPM"), (int, float)) and v["RPM"] > 1100]
        cut = [v for v in rows if "fuel cut" in str(v.get("FUEL_STATUS", "")).lower()
               or (isinstance(v.get("O2_B1S1"), (int, float)) and v["O2_B1S1"] < 0.15)]
        thr = med(c.values("THROTTLE_POS"))
        out = []
        if not rows:
            return [Finding("Fuel cut", "RPM fell too low", "unknown",
                            "Most ECUs cut fuel only above about 1,100–1,500 rpm. Start from a higher speed or a lower gear.")]
        if cut:
            out.append(Finding("Fuel cut when coasting", f"seen in {len(cut)} of {len(rows)} readings", "ok",
                               "The ECU stops injecting fuel when you coast: free distance."))
        else:
            out.append(Finding("Fuel cut when coasting", "not seen", "check",
                               "No sign of fuel cut. Possible: the throttle sensor isn't reading 'closed' (compare with the "
                               "closed value from the Throttle test), coasting RPM too low, or this ECU's strategy. "
                               "Repeat once before drawing conclusions."))
        if thr is not None:
            out.append(Finding("Throttle reading while coasting", f"{thr:.1f} %", "info",
                               "Should match the closed value from the Throttle test."))
        return out

    return Test(
        id="fuelcut", name="Fuel cut when coasting",
        summary="While driving: lift off at about 50 km/h and check that the ECU stops fuelling.",
        where="driving", minutes="2",
        why="When you lift off in gear, the wheels keep the engine turning, so it needs no fuel. Modern ECUs cut the "
            "injectors completely. If they don't, the car burns fuel on every slow-down and downhill.",
        steps=steps, analyse=analyse,
        safety=["A passenger runs the laptop; the driver only drives.",
                "Quiet road, nobody close behind, within the speed limit. Abandon the run if traffic builds up."],
    )


# ---- 9. Gearbox steady-speed check (driving) ------------------------------------------

def _gearbox(profile):
    w = ["RPM", "SPEED", "THROTTLE_POS"]
    steps = []
    for kmh in (40, 60, 80):
        steps.append(Step(f"to{kmh}", f"Get to {kmh} km/h", f"Driver: settle at a steady {kmh} km/h with a light, steady "
                          "foot. Passenger: press Next when it's steady (or Skip if it isn't safe or legal here).",
                          watch=w, max_seconds=180, record=False, skippable=True, sim={"engine": "drive", "speed": kmh}))
        steps.append(Step(f"s{kmh}", f"Hold {kmh} km/h", f"Hold a steady {kmh} km/h. 15 seconds.", watch=w, seconds=15,
                          skippable=True, sim={"engine": "drive", "speed": kmh, "steady": True}))

    def analyse(run):
        out, ratios = [], []
        for kmh in (40, 60, 80):
            r = run.get(f"s{kmh}")
            if not r:
                continue
            sp, rp = r.values("SPEED"), r.values("RPM")
            if len(sp) < 4 or len(rp) < 4:
                out.append(Finding(f"{kmh} km/h", "not enough data", "unknown"))
                continue
            sd_s, sd_r = statistics.pstdev(sp), statistics.pstdev(rp)
            ms, mr = statistics.mean(sp), statistics.mean(rp)
            ratio = mr / ms if ms > 5 else None
            if ratio:
                ratios.append((kmh, ratio))
            if sd_s > 2.5:
                out.append(Finding(f"{kmh} km/h", f"{mr:.0f} rpm, speed not steady (±{sd_s:.1f})", "unknown",
                                   "Speed varied too much to judge. Try again on a flatter stretch."))
            elif sd_r > 80 and sd_s <= 1.5:
                out.append(Finding(f"{kmh} km/h", f"{mr:.0f} rpm, wandering ±{sd_r:.0f}", "check",
                                   "RPM wanders while speed is steady: the gearbox may be slipping, or the lock-up clutch "
                                   "(if it has one) is engaging and releasing. Note whether the throttle was steady too."))
            else:
                out.append(Finding(f"{kmh} km/h", f"{mr:.0f} rpm ({ratio:.0f} rpm per km/h)", "ok" if ratio else "info",
                                   "Steady RPM at steady speed."))
        if len(ratios) >= 2:
            txt = ", ".join(f"{k}: {r:.0f}" for k, r in ratios)
            same = max(r for _, r in ratios) / min(r for _, r in ratios) <= 1.05
            out.append(Finding("RPM per km/h", txt, "info",
                               "Same ratio at each speed: the same (top) gear throughout." if same else
                               "The ratio changes between speeds: a shift (or lock-up) happened in between. "
                               "A lower number means a higher gear."))
        return out

    return Test(
        id="gearbox", name="Gearbox at steady speed",
        summary="While driving: holds 40, 60 and 80 km/h and checks that RPM stays steady at a steady speed.",
        where="driving", minutes="5",
        why="In one gear, RPM ÷ speed is fixed by the gears. If RPM drifts up and down while the speed stays steady, "
            "something is slipping. The ratio also shows which gear you're in and when it shifts.",
        steps=steps, analyse=analyse,
        safety=["A passenger runs the laptop; the driver only drives.",
                "Only at speeds that are legal and safe on that road. Skip a speed rather than force it."],
    )


BUILDERS = [_monitors, _idle_load, _fan, _charging, _warmup, _o2, _tps, _fuelcut, _gearbox]


def build_tests(profile):
    """All tests for this car, in a sensible order. Gearbox-specific steps adapt to the profile."""
    tests = [b(profile) for b in BUILDERS]
    if (profile.get("fuel") or "petrol").strip().lower() != "petrol":
        tests = [t for t in tests if t.id in ("monitors", "charging", "gearbox")]
    return {t.id: t for t in tests}
