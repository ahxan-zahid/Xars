"""One-off check: what does the car support?

Reports the protocol, adapter voltage, check-engine status, stored fault codes,
and the list of supported live readings (PIDs). Saves a copy in <car folder>/obd/logs/.

Read-only. It never clears codes and doesn't read the VIN.

Usage (from the repo root):  .venv/bin/python tools/obd/scan.py --car "EK Wagon" [--port PORT]
"""

import argparse
from datetime import datetime

import obd

from carprofile import find_car, log_dir
from common import connect, value_of


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--car", help='car folder name, e.g. "EK Wagon"')
    ap.add_argument("--port")
    args = ap.parse_args()
    logs = log_dir(find_car(args.car))

    conn = connect(args.port)
    lines = [
        f"Scan time: {datetime.now():%Y-%m-%d %H:%M:%S}",
        f"Protocol: {conn.protocol_name()} (id {conn.protocol_id()})",
        f"Adapter: {value_of(conn.query(obd.commands.ELM_VERSION))}",
        f"Battery voltage at adapter: {value_of(conn.query(obd.commands.ELM_VOLTAGE))} V",
    ]

    status = conn.query(obd.commands.STATUS)
    if not status.is_null():
        s = status.value
        lines.append(f"Check-engine light (MIL) on: {s.MIL}, stored code count: {s.DTC_count}")

    dtcs = conn.query(obd.commands.GET_DTC)
    if dtcs.is_null():
        lines.append("Stored fault codes: no answer")
    elif not dtcs.value:
        lines.append("Stored fault codes: none")
    else:
        lines.append("Stored fault codes:")
        lines += [f"  {code}  {desc}" for code, desc in dtcs.value]

    lines.append(f"Fuel system status: {value_of(conn.query(obd.commands.FUEL_STATUS))}")

    supported = sorted(
        (c for c in conn.supported_commands if c.mode == 1 and c.pid not in (0x00, 0x20, 0x40, 0x60, 0x80, 0xA0, 0xC0)),
        key=lambda c: c.pid,
    )
    lines.append(f"\nSupported live readings ({len(supported)}):")
    for c in supported:
        lines.append(f"  {c.name:28} {c.desc:40} now: {value_of(conn.query(c))}")

    conn.close()
    report = "\n".join(lines)
    print("\n" + report)

    out = logs / f"scan_{datetime.now():%Y-%m-%d_%H%M%S}.txt"
    out.write_text(report + "\n", encoding="utf-8")
    print(f"\nSaved to {out}")


if __name__ == "__main__":
    main()
