"""Log live engine data to a CSV file until you press Ctrl+C.

By default it logs EVERY live reading the car supports, in tiers, because
older cars answer only a few requests per second:
- every cycle: RPM, speed, throttle, intake pressure (+ airflow / fuel rate if supported)
- taking turns, one per cycle: coolant temp, fuel trims, O2, timing, load, voltage, fuel status...
- everything else the car supports: one every 2nd cycle
- readings that barely change (check-engine status, distance since codes cleared...):
  once at the start and once at the end, in <log>.info.txt next to the CSV.
The .info.txt also records how often each reading was actually updated.
Use --basic for just the core list (faster updates), or --only for a focused test.

Type a short note and press Enter to mark the moment in the log, e.g.
"D", "R", "P", "AC on", "stalled". A passenger should do this, or do it parked.
Rows where RPM falls to 0 after running are flagged "STALL?" automatically.

Read-only: it only asks the car for data.

Usage (from the repo root):
  .venv/bin/python tools/obd/log.py --car "EK Wagon" [--port PORT] [--label cold-start] [--basic | --only RPM,O2_B1S1]

Saves to <car folder>/obd/logs/. --car can be left out when only one car has a car.json.
"""

import argparse
import csv
import queue
import sys
import threading
import time
from datetime import datetime

import obd

from carprofile import find_car, log_dir
from common import ReadingPlan, connect, snapshot, value_of


def read_notes(q):
    for line in sys.stdin:
        if line.strip():
            q.put(line.strip())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--car", help='car folder name, e.g. "EK Wagon"')
    ap.add_argument("--port")
    ap.add_argument("--label", default="log", help="word for the file name, e.g. cold-start")
    ap.add_argument("--only", help="log just these readings, all every cycle, e.g. RPM,O2_B1S1 (for an O2 switching test)")
    ap.add_argument("--basic", action="store_true", help="log only the core readings (more updates per second)")
    args = ap.parse_args()
    logs = log_dir(find_car(args.car))

    only = None
    if args.only:
        only = [n.strip().upper() for n in args.only.split(",")]
        unknown = [n for n in only if n not in obd.commands]
        if unknown:
            print("Unknown reading names:", ", ".join(unknown))
            sys.exit(1)

    conn = connect(args.port)
    plan = ReadingPlan(conn, everything=not args.basic, only=only)
    if plan.unsupported:
        print("Not supported by this car, skipping:", ", ".join(plan.unsupported))
    if not plan.fast:
        print("No fast readings supported; can't log.")
        sys.exit(1)
    for line in plan.describe():
        print(line)

    out = logs / f"{datetime.now():%Y-%m-%d_%H%M%S}_{args.label}.csv"
    info = out.with_suffix(".info.txt")
    cols = ["time", "elapsed_s"] + plan.columns + ["note"]
    snapshot(conn, plan, info, "Start of log")

    notes = queue.Queue()
    threading.Thread(target=read_notes, args=(notes,), daemon=True).start()

    print(f"Logging to {out}")
    print("Type a note + Enter to mark a moment. Ctrl+C to stop.\n")
    start = time.time()
    was_running = False
    i = 0
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        try:
            while True:
                row = {"time": datetime.now().strftime("%H:%M:%S.%f")[:-3],
                       "elapsed_s": round(time.time() - start, 2)}
                for c in plan.next_cycle():
                    row[c.name] = value_of(conn.query(c))
                i += 1

                note = []
                while not notes.empty():
                    note.append(notes.get())
                rpm = row.get("RPM")
                if isinstance(rpm, float):
                    if rpm > 300:
                        was_running = True
                    elif was_running:
                        note.append("STALL?")
                        was_running = False
                row["note"] = "; ".join(note)
                w.writerow(row)
                f.flush()

                live = "  ".join(f"{k}={row[k]}" for k in ("RPM", "SPEED", "COOLANT_TEMP") if row.get(k) != "" and k in row)
                print(f"\r{row['elapsed_s']:>7}s  {live:60}", end="", flush=True)
                if row["note"]:
                    print(f"\n  marked: {row['note']}")
        except KeyboardInterrupt:
            pass
    took = time.time() - start
    cycle_s = took / i if i else None
    print("\nStopped. Reading end-of-log values...")
    try:
        snapshot(conn, plan, info, "End of log")
    except KeyboardInterrupt:
        pass
    conn.close()
    with open(info, "a", encoding="utf-8") as f:
        f.write(f"== Summary ==\n{i} rows in {took:.0f} s\n" + "\n".join(plan.describe(cycle_s)) + "\n")
    print(f"Saved {i} rows to {out}")
    print(f"Details and update rates in {info}")


if __name__ == "__main__":
    main()
