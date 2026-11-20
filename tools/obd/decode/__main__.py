"""Command line for the decoder. Run from the repo root:

  .venv/bin/python -m tools.obd.decode code P0171
  .venv/bin/python -m tools.obd.decode raw "41 0C 1A F8"
  .venv/bin/python -m tools.obd.decode reading LONG_FUEL_TRIM_1 --car "EK Wagon"
  .venv/bin/python -m tools.obd.decode analyse "EK Wagon/obd/logs/<file>.csv" --car "EK Wagon"
  .venv/bin/python -m tools.obd.decode serve            (web page on http://127.0.0.1:8051/decode/)
  .venv/bin/python -m tools.obd.decode clear --car "EK Wagon" [--adapter /dev/cu.XXXX]
                                                         (WRITES to the car: clears engine codes, after checks and
                                                          your typed confirmation. See clearcodes.py.)

(Plain `python3` works too: python-OBD is only used, if present, for the full code-title list.)
"""

from __future__ import annotations

import argparse
import json
import sys

from . import api, drive, dtc, raw, readings


def _profile(car):
    if not car:
        return None
    return api._profile(car)


def _print_code(d):
    if not d.get("valid"):
        print(d.get("error"))
        return
    print(f"{d['code']}: {d.get('title') or '(no generic title)'}")
    if d.get("title_source"):
        print(f"  title from: {d['title_source']}")
    for s in d["structure"]:
        print(f"  {s['char']:4} {s['means']}")
    if d.get("note"):
        print("  " + d["note"])
    if d.get("stop_driving"):
        print(f"\n  !! {d['stop_driving']}")
    if d.get("meaning"):
        print(f"\n  {d['meaning']}\n  Severity: {d['severity_text']}")
        print("  Likely causes (general, most common first):")
        for c in d["causes"]:
            print(f"    - {c}")
    print("  Checks (cheapest first):")
    for c in d["checks"]:
        print(f"    - {c}")
    if d.get("diy"):
        print(f"  DIY: {d['diy']}")
    if d.get("watch"):
        print(f"  Watch live: {', '.join(d['watch'])}")
    print(f"  {d['always']}")


def _print_snapshot(s):
    st = s.get("status") or {}
    print(f"  Check-engine light: {'ON' if st.get('mil') else 'off'}   codes counted by the ECU: {st.get('dtc_count', '?')}")
    for kind in ("stored", "pending"):
        for c in s[kind]:
            e = s["codes_explained"].get(c, {})
            print(f"  {kind:8} {c}  {e.get('title') or '(maker-specific: look up for this model)'}")
            if e.get("stop_driving"):
                print(f"           !! {e['stop_driving']}")
    if s.get("freeze_frame_code"):
        print(f"  Freeze frame (saved when {s['freeze_frame_code']} was set):")
        for k, v in s["freeze_frame"].items():
            print(f"           {k:20} {v}")
    if st.get("incomplete"):
        print(f"  Self-tests not complete: {', '.join(st['incomplete'])}")
    if s.get("distance_since_clear_km") is not None:
        print(f"  Distance since codes were last cleared: {s['distance_since_clear_km']} km")
    print(f"  Engine {s.get('rpm')} rpm, speed {s.get('speed')} km/h, battery {s.get('battery_v')} V")


def _clear_cli(car, adapter):
    """Interactive, two-step: show what's stored, explain, then clear only on the typed confirmation word."""
    import os
    from . import clearcodes
    if not car:
        print('Say which car: --car "EK Wagon"')
        return 1
    car_dir = api._car_dir(car)
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import common  # tools/obd/common.py: connection helpers (read-only themselves)
    conn = common.connect(adapter)
    try:
        print("\nReading codes (read-only)...")
        snap = clearcodes.snapshot(conn)
        _print_snapshot(snap)
        bl = clearcodes.blockers(snap)
        if bl:
            print("\nNot clearing:")
            for b in bl:
                print(f"  - {b}")
            return 1
        g = clearcodes.guidance()
        print("\nClearing codes erases:")
        for x in g["erases"]:
            print(f"  - {x}")
        print("It makes sense:")
        for x in g["when"]:
            print(f"  - {x}")
        print("Don't clear:")
        for x in g["when_not"]:
            print(f"  - {x}")
        print("\nEverything above will be saved to the car's obd/logs/ folder first.")
        word = input(f"Type {g['confirm_word']} to clear the codes, or press Enter to cancel: ")
        res = clearcodes.clear(conn, car_dir, word)
        print(f"\n{res['outcome'].upper()}: {res['message']}")
        if res.get("before_file"):
            print(f"Saved before: {res['before_file']}\nSaved after:  {res['after_file']}")
        if res.get("next"):
            print(res["next"])
        return 0 if res["done"] else 1
    finally:
        conn.close()


def main(argv=None):
    ap = argparse.ArgumentParser(prog="decode", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["code", "search", "raw", "reading", "analyse", "serve", "clear"])
    ap.add_argument("arg", nargs="?", default="")
    ap.add_argument("--car")
    ap.add_argument("--json", action="store_true", help="print JSON instead of text")
    ap.add_argument("--port", type=int, default=8051, help="web page port (serve)")
    ap.add_argument("--adapter", help="OBD adapter port for clear, e.g. /dev/cu.OBDII-SPPDev (default: auto-detect)")
    a = ap.parse_args(argv)
    prof = _profile(a.car)

    if a.what == "clear":
        return _clear_cli(a.car, a.adapter)
    if a.what == "serve":
        from .serve import run
        return run(a.port)
    if a.what == "code":
        d = dtc.describe(a.arg, prof)
        return print(json.dumps(d, indent=2)) if a.json else _print_code(d)
    if a.what == "search":
        for h in dtc.search(a.arg):
            print(f"{h['code']}  {h['title']}{'  [guidance]' if h['guided'] else ''}")
        return
    if a.what == "raw":
        try:
            d = raw.decode_raw(a.arg)
        except raw.RawError as e:
            print(e)
            return 1
        if a.json:
            return print(json.dumps(d, indent=2))
        print(d["intro"])
        print(d["framing"])
        print(f"{d.get('name')}: {json.dumps(d.get('value'))} {d.get('unit', '')}")
        for s in d.get("steps", []):
            print(f"  {s}")
        if d.get("leftover"):
            print(f"  leftover {d['leftover']}: {d['leftover_note']}")
        return
    if a.what == "reading":
        d = readings.explain(a.arg, prof)
        if a.json:
            return print(json.dumps(d, indent=2))
        print(f"{d['title']} [{d['name']}]\n  {d['meaning']}")
        if d.get("tells_you"):
            print(f"  Tells you: {d['tells_you']}")
        print(f"  Normal: {d.get('general_range')} ({d.get('general_range_basis', '')})")
        if d.get("car_range"):
            print(f"  This car: {d['car_range']} (source: {d['source']})")
        return
    if a.what == "analyse":
        d = drive.analyse(a.arg, prof)
        if a.json:
            return print(json.dumps(d, indent=2, default=str))
        if d.get("error"):
            print(d["error"])
            return 1
        ov = d["overview"]
        print(f"{d['file']}: {ov['duration_min']} min, {ov['distance_km']} km, {ov['rows']} rows (cycle {ov['cycle_s']} s)")
        for f in d["safety"] + d["findings"]:
            print(f"\n[{f['verdict'].upper()}] {f['title']}: {f['value']}\n  {f['detail']}")
            for x in f["alternatives"]:
                print(f"    - {x}")
            if f.get("next_check"):
                print(f"  Next: {f['next_check']}")
        print(f"\n{d['caveat']}")


if __name__ == "__main__":
    sys.exit(main())
