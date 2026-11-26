"""Guided car tests in the terminal: fan, idle control, charging, warm-up, O2 sensor, throttle sensor,
fuel cut, gearbox, and self-tests/codes. Works for any petrol OBD-II car; per-car values come from
<car folder>/car.json.

The terminal tells you what to do at each step, watches the readings, and gives a verdict at the
end. Each run is saved to <car folder>/obd/logs/tests/ as a short report (.md) and the raw
readings (.csv, same shape as the logger's, plus a "step" column).

READ-ONLY. These are not actuator tests: nothing is sent that switches anything on in the car.
You make the change (shift to D, AC on, wait for the fan) and the test measures the response.
The one unusual request is a standard "which on-board tests do you support?" question (Mode 08,
PID 00) in the self-tests test; it asks for a list and controls nothing.

Usage (from the repo root):
  .venv/bin/python tools/obd/tests.py --list
  .venv/bin/python tools/obd/tests.py idle-load --car "EK Wagon" --port /dev/cu.OBDII-SPPDev
  .venv/bin/python tools/obd/tests.py fan --demo            pretend car, nothing saved
  .venv/bin/python tools/obd/tests.py fan --demo --speed 5  pretend car, 5x faster

While a test runs:  Enter = next (on steps that wait for you)   1 2 3 = answer
                    s = skip this step   q = stop the test
"""

import argparse
import csv
import queue
import sys
import threading
import time
from datetime import datetime, timedelta

import carprofile
import guided

SAFETY_ALWAYS = "The driver never touches the laptop while moving. Never run the engine in a closed garage."


# --------------------------------------------------------------------------- car access

class LiveCar:
    """Reads the real car through python-OBD. Read-only."""

    def __init__(self, port):
        import obd
        from common import connect, find_port, value_of

        self.obd, self.value_of = obd, value_of
        self.conn = connect(port or find_port())
        self.supported = {c.name for c in self.conn.supported_commands} | {"ELM_VOLTAGE"}
        self.protocol = self.conn.protocol_name()
        dec = obd.decoders.raw_string
        ecu = obd.ECU.ALL
        # "Which tests do you support?" requests. They return a list and control nothing.
        self.probes = {
            "MODE08_SUPPORT": obd.OBDCommand("MODE08_SUPPORT", "Supported on-board control tests", b"0800", 0, dec, ecu, False),
            "MODE06_SUPPORT": obd.OBDCommand("MODE06_SUPPORT", "Supported on-board monitor tests", b"0600", 0, dec, ecu, False),
        }

    def read(self, names, t, hint):
        out = {}
        for n in names:
            cmd = self.obd.commands[n] if n in self.obd.commands else None
            if cmd is None:
                continue
            try:
                out[n] = self.value_of(self.conn.query(cmd))
            except Exception as e:  # a dropped link shouldn't end the test; the gap shows in the data
                print(f"\n  (reading {n} failed: {e})")
        return {k: v for k, v in out.items() if v != ""}

    def once(self, name):
        obd = self.obd
        try:
            if name in self.probes:
                r = self.conn.query(self.probes[name], force=True)
                return None if r.is_null() else str(r.value)
            if name not in obd.commands:
                return None
            r = self.conn.query(obd.commands[name])
            if r.is_null():
                return None
            v = r.value
            if name == "STATUS":
                from obd.codes import BASE_TESTS, COMPRESSION_TESTS, SPARK_TESTS
                names = BASE_TESTS + (SPARK_TESTS if "spark" in str(v.ignition_type).lower() else COMPRESSION_TESTS)
                mons = {}
                for k in filter(None, names):
                    tst = getattr(v, k, None)
                    if tst is not None:
                        mons[k] = {"available": bool(tst.available), "complete": bool(tst.complete)}
                return {"mil": bool(v.MIL), "dtc_count": int(v.DTC_count), "ignition": str(v.ignition_type), "monitors": mons}
            if name in ("GET_DTC", "GET_CURRENT_DTC"):
                return [(c, d) for c, d in v]
            return self.value_of(r)
        except Exception as e:
            print(f"\n  (reading {name} failed: {e})")
            return None

    def close(self):
        self.conn.close()


class DemoCar:
    def __init__(self, profile):
        import sim
        self.sim = sim.Sim(profile)
        self.supported = None
        self.protocol = "Simulated (demo)"

    def read(self, names, t, hint):
        return self.sim.read(names, t, hint)

    def once(self, name):
        return self.sim.once(name)

    def close(self):
        pass


# --------------------------------------------------------------------------- terminal

def wrap(text, indent="  ", width=92):
    words, line, out = text.split(), indent, []
    for w in words:
        if len(line) + len(w) + 1 > width and line.strip():
            out.append(line)
            line = indent
        line += ("" if line == indent else " ") + w
    out.append(line)
    return "\n".join(out)


def show_step(run):
    s = run.step
    print(f"\n── Step {run.i + 1}/{len(run.test.steps)}: {s.title} " + "─" * max(4, 60 - len(s.title)))
    print(wrap(s.do))
    if s.safety:
        print(wrap("⚠ " + s.safety))
    keys = []
    if s.ask:
        keys += [f"{i + 1} = {a}" for i, a in enumerate(s.ask)]
    elif s.seconds is None and s.until is None:
        keys.append("Enter = next")
    if s.skippable:
        keys.append("s = skip")
    keys.append("q = stop")
    print("  [" + "   ".join(keys) + "]")


def live_line(run, values):
    s, rec = run.step, run.rec
    el = run.t - rec.t0
    if s.seconds and not s.ask:
        clock = f"{el:4.0f}/{s.seconds:.0f} s"
    else:
        clock = f"{el:4.0f} s"
    vals = "  ".join(f"{guided.NICE.get(k, k)} {v}{guided.UNITS.get(k, '')}" for k, v in values.items() if not isinstance(v, str))
    return f"\r  {clock}  {vals}"[:110].ljust(110)


def read_keys(q):
    for line in sys.stdin:
        q.put(line.strip().lower())


def handle_key(run, key, t):
    s = run.step
    if key in ("q", "quit", "stop"):
        run.act("abort", t)
    elif key in ("s", "skip"):
        if s.skippable or s.ask:
            run.act("skip", t)
        else:
            print("\n  This step can't be skipped. q stops the whole test.")
    elif key.isdigit() and s.ask and 1 <= int(key) <= len(s.ask):
        run.act("answer", t, s.ask[int(key) - 1])
    elif key == "":
        if s.ask:
            print("\n  Type a number to answer: " + ", ".join(f"{i + 1} = {a}" for i, a in enumerate(s.ask)))
        elif s.seconds is None and s.until is None:
            run.act("next", t)
        elif s.until is not None or s.max_seconds:
            run.act("next", t)  # steps that wait for a condition may be ended early by hand
        else:
            left = s.seconds - (t - run.rec.t0)
            print(f"\n  This step ends by itself in {left:.0f} s (s = skip, q = stop).")


# --------------------------------------------------------------------------- saving

def save(run, profile, car_name, started, out_dir, protocol):
    stamp = started.strftime("%Y-%m-%d_%H%M%S")
    base = out_dir / f"{stamp}_test-{run.test.id}"
    names = []
    for rid in run.order:
        for _, v in run.records[rid].samples:
            for k in v:
                if k not in names:
                    names.append(k)
    marks = sorted(run.marks, key=lambda m: m[0])
    with open(base.with_suffix(".csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["time", "elapsed_s", "step"] + names + ["note"])
        mi = 0
        for rid in run.order:
            for t, v in run.records[rid].samples:
                note = []
                while mi < len(marks) and marks[mi][0] <= t:
                    note.append(marks[mi][1].replace(";", ","))
                    mi += 1
                clock = (started + timedelta(seconds=t)).strftime("%H:%M:%S.%f")[:-3]
                w.writerow([clock, round(t, 2), rid] + [v.get(n, "") for n in names] + ["; ".join(note)])

    lines = [
        f"# {run.test.name}: {guided.VERDICTS[run.summary()]}",
        "",
        f"- Car: {car_name}",
        f"- Date: {started:%Y-%m-%d %H:%M}",
        f"- Connection: {protocol}",
        f"- Raw readings: `{base.with_suffix('.csv').name}`",
        "",
        run.test.why,
        "",
        "| Check | Result | Verdict | Notes |",
        "|-------|--------|---------|-------|",
    ]
    for f in run.findings:
        note = f.detail + (f" *Basis: {f.basis}.*" if f.basis else "")
        lines.append(f"| {f.label} | {f.value} | {guided.VERDICTS[f.verdict]} | {note.replace('|', '/')} |")
    if run.warnings:
        lines += ["", "**Warnings during the test**", ""] + [f"- {w}" for w in run.warnings]
    answers = [(run.records[r].id, run.records[r].answer) for r in run.order if run.records[r].answer]
    if answers:
        lines += ["", "**Answers**", ""] + [f"- {sid}: {a}" for sid, a in answers]
    lines += ["", "Verdicts follow general guidelines unless the notes say the limit came from this car's car.json. "
              "\"Worth checking\" means look closer, not replace a part.", ""]
    base.with_suffix(".md").write_text("\n".join(lines), encoding="utf-8")
    return base


def print_results(run):
    print("\n\n══ Results: " + run.test.name + " ══")
    width = max(len(f.label) for f in run.findings) if run.findings else 10
    for f in run.findings:
        print(f"  {guided.VERDICTS[f.verdict]:15} {f.label:{width}}  {f.value}")
        if f.detail:
            print(wrap(f.detail, indent=" " * (19 + width)))
    for w in run.warnings:
        print(wrap("⚠ " + w))
    print(f"\n  Overall: {guided.VERDICTS[run.summary()]}")


# --------------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description="Guided, read-only car tests.")
    ap.add_argument("test", nargs="?", help="test id (see --list)")
    ap.add_argument("--list", action="store_true", help="list the tests")
    ap.add_argument("--car", help='car folder, e.g. "EK Wagon" (optional when only one car has a car.json)')
    ap.add_argument("--port", help="adapter port, e.g. /dev/cu.OBDII-SPPDev or socket://192.168.0.10:35000")
    ap.add_argument("--demo", action="store_true", help="pretend car; nothing is saved")
    ap.add_argument("--speed", type=float, default=1.0, help="demo only: run this many times faster")
    args = ap.parse_args()

    car_dir = carprofile.find_car(args.car)
    profile = carprofile.load_profile(car_dir)
    tests = guided.build_tests(profile)

    if args.list or not args.test:
        print(f"Guided tests for {profile['name']} ({car_dir.name}/car.json):\n")
        for t in tests.values():
            print(f"  {t.id:10} {t.name}  ·  {t.where}, about {t.minutes} min")
            print(wrap(t.summary, indent=" " * 13))
        missing = [k for k in ("gearbox", "idle_rpm_spec") if not profile.get(k)]
        if missing:
            print(f"\n  car.json has no {', '.join(missing)}: the tests will use general guidelines.")
        print("\nRun one:  .venv/bin/python tools/obd/tests.py <id>  (add --demo to try it without the car)")
        return
    if args.test not in tests:
        print(f"No test {args.test!r}. Tests: {', '.join(tests)}")
        sys.exit(1)
    test = tests[args.test]

    print(f"\n{test.name}  ·  {profile['name']}  ·  {test.where}, about {test.minutes} min")
    print(wrap(test.why))
    print("\nSafety:")
    for s in test.safety + [SAFETY_ALWAYS]:
        print(wrap("• " + s))
    if test.where == "driving":
        print(wrap("This test is done while driving: a PASSENGER runs the laptop."))

    car = DemoCar(profile) if args.demo else LiveCar(args.port)
    speed = max(0.1, args.speed) if args.demo else 1.0
    run = guided.Run(test, profile, car.supported)
    started = datetime.now()
    t0 = time.time()
    clock = lambda: (time.time() - t0) * speed

    keys = queue.Queue()
    threading.Thread(target=read_keys, args=(keys,), daemon=True).start()
    input("\nPress Enter to start (Ctrl+C to cancel)… ") if sys.stdin.isatty() else None

    run.start(clock())
    shown = None
    try:
        while not run.done:
            if run.i != shown:
                shown = run.i
                show_step(run)
            for name in run.take_once():
                run.give_once(name, car.once(name))
            t = clock()
            values = car.read(run.watch(), t, run.step.sim)
            run.feed(clock(), values)
            if run.done:
                break
            if run.i == shown and values:
                print(live_line(run, values), end="", flush=True)
            while not keys.empty() and not run.done:
                handle_key(run, keys.get(), clock())
            if args.demo:
                time.sleep(0.3 / speed)
            elif not values:
                time.sleep(0.3)  # nothing to read in this step (e.g. waiting for an answer)
    except KeyboardInterrupt:
        run.act("abort", clock(), "Stopped with Ctrl+C.")
    finally:
        car.close()

    print_results(run)
    if args.demo:
        print("\n  Demo: simulated numbers, nothing saved.")
        return
    base = save(run, profile, profile["name"], started, carprofile.log_dir(car_dir, "tests"), car.protocol)
    print(f"\n  Saved {base.with_suffix('.md')}\n    and {base.with_suffix('.csv')}")


if __name__ == "__main__":
    main()
