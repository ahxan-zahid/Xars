"""Shared helpers for the OBD tools (any car). Read-only: nothing here writes to the car.

Where logs go and per-car settings: see carprofile.py.
"""

import glob
import sys
from datetime import datetime
from pathlib import Path

import obd


# Readings to log, in tiers, because older cars answer only a few requests per second.
# FAST ones are read every cycle. SLOW ones take turns, one per cycle.
FAST = ["RPM", "SPEED", "THROTTLE_POS", "INTAKE_PRESSURE"]
SLOW = [
    "COOLANT_TEMP", "SHORT_FUEL_TRIM_1", "LONG_FUEL_TRIM_1", "O2_B1S1",
    "TIMING_ADVANCE", "ENGINE_LOAD", "CONTROL_MODULE_VOLTAGE", "INTAKE_TEMP",
    "ELM_VOLTAGE",  # the adapter's own reading of battery voltage (ATRV); works on any ELM327
]

# "Log everything" mode (the default) adds:
FAST_EXTRA = ["MAF", "FUEL_RATE"]  # direct airflow / fuel use: key for economy, if the car has them
SLOW_EXTRA = ["FUEL_STATUS"]       # open loop / closed loop: tells us when the fuel estimate is valid
# ...every other live reading the car supports, as a REST tier: one of them every REST_EVERY cycles.
REST_EVERY = 2
# ...and these, read once at the start and once at the end of a log (saved to <log>.info.txt),
# because they describe the car or barely change. DISTANCE_SINCE_DTC_CLEAR at start vs end
# gives the km driven during the log, from the car's own count.
ONCE = [
    "STATUS", "FREEZE_DTC", "FUEL_TYPE", "OBD_COMPLIANCE", "O2_SENSORS", "O2_SENSORS_ALT",
    "AUX_INPUT_STATUS", "DISTANCE_W_MIL", "DISTANCE_SINCE_DTC_CLEAR", "WARMUPS_SINCE_DTC_CLEAR",
    "TIME_SINCE_DTC_CLEARED", "RUN_TIME_MIL", "STATUS_DRIVE_CYCLE", "MAX_VALUES", "MAX_MAF", "EMISSION_REQ",
]
# Never logged: the "which PIDs are supported" bitmaps (not data), and mode 09 (VIN etc., private).


class ReadingPlan:
    """Decides which readings to ask for in each cycle, for the readings this car supports."""

    def __init__(self, conn, everything=True, only=None):
        sup = conn.supported_commands

        def have(names):
            return [obd.commands[n] for n in names if n in obd.commands and obd.commands[n] in sup]

        if only:
            self.fast, self.slow, self.rest, self.once = have(only), [], [], []
            self.unsupported = [n for n in only if obd.commands[n] not in sup]
        else:
            self.fast, self.slow = have(FAST), have(SLOW)
            self.rest, self.once = [], []
            if everything:
                self.fast += have(FAST_EXTRA)
                self.slow += have(SLOW_EXTRA)
                self.once = have(ONCE)
                taken = {c.name for c in self.fast + self.slow + self.once}
                self.rest = sorted(
                    (c for c in sup if c.mode == 1 and not c.name.startswith("PIDS_") and c.name not in taken),
                    key=lambda c: c.pid,
                )
            self.unsupported = [n for n in FAST + SLOW if obd.commands[n] not in sup]
        self.i = 0

    @property
    def columns(self):
        return [c.name for c in self.fast + self.slow + self.rest]

    def next_cycle(self):
        """The readings to query in the next cycle."""
        cmds = list(self.fast)
        if self.slow:
            cmds.append(self.slow[self.i % len(self.slow)])
        if self.rest and self.i % REST_EVERY == 0:
            cmds.append(self.rest[(self.i // REST_EVERY) % len(self.rest)])
        self.i += 1
        return cmds

    def describe(self, cycle_s=None):
        """Lines saying which readings are in which tier and, if known, how often each was updated."""
        def every(n):
            return f", each about every {cycle_s * n:.1f} s" if cycle_s else ""
        out = [f"Every cycle ({len(self.fast)}{every(1)}): " + ", ".join(c.name for c in self.fast)]
        if self.slow:
            out.append(f"Taking turns ({len(self.slow)}{every(len(self.slow))}): " + ", ".join(c.name for c in self.slow))
        if self.rest:
            out.append(f"Everything else ({len(self.rest)}{every(REST_EVERY * len(self.rest))}): "
                       + ", ".join(c.name for c in self.rest))
        if self.once:
            out.append(f"Start and end only ({len(self.once)}): " + ", ".join(c.name for c in self.once))
        return out


def snapshot(conn, plan, path, heading):
    """Append the start-and-end-only readings (and adapter info) to the log's .info.txt file."""
    lines = [f"== {heading} ({datetime.now():%Y-%m-%d %H:%M:%S}) =="]
    if heading.startswith("Start"):
        lines += [
            f"Protocol: {conn.protocol_name()} (id {conn.protocol_id()})",
            f"Adapter: {value_of(conn.query(obd.commands.ELM_VERSION))}",
        ] + plan.describe()
    for c in plan.once:
        lines.append(f"{c.name:26} {value_of(conn.query(c))}")
    with open(path, "a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n\n")


# Serial ports on a Mac that are never the OBD adapter.
IGNORE_PORTS = ("Bluetooth-Incoming-Port", "debug-console", "RONIN")
# Words in a port's name or description that suggest an OBD adapter (USB chips: FTDI, CH340, CP210x).
LIKELY_WORDS = ("obd", "elm", "usbserial", "wchusb", "slab", "spp", "ch340", "cp210", "ftdi")


def list_ports():
    """Serial ports that could be the adapter: [{"path", "label", "likely"}], on macOS, Windows or Linux.

    On Windows a paired Bluetooth Classic adapter gets two COM ports, both called
    "Standard Serial over Bluetooth link". Only the *outgoing* one reaches the adapter; its
    hardware id contains the adapter's Bluetooth address, while the incoming one has 000000000000.
    """
    if sys.platform == "darwin":
        paths = [p for p in glob.glob("/dev/cu.*") if not any(x in p for x in IGNORE_PORTS)]
        return [{"path": p, "label": p, "likely": any(k in p.lower() for k in LIKELY_WORDS)} for p in sorted(paths)]

    from serial.tools import list_ports as lp  # pyserial, installed with python-OBD

    out = []
    for info in lp.comports():
        text = f"{info.device} {info.description} {info.hwid}".lower()
        bluetooth = "bluetooth" in text or "bthenum" in text
        if bluetooth and "000000000000" in text:
            continue  # Windows' incoming Bluetooth port: never the adapter
        if sys.platform.startswith("linux") and not (bluetooth or "usb" in text or "rfcomm" in text):
            continue  # skip the built-in /dev/ttyS* ports Linux always lists
        likely = bluetooth or any(k in text for k in LIKELY_WORDS)
        out.append({"path": info.device, "label": f"{info.device} ({info.description})", "likely": likely})
    if sys.platform.startswith("linux"):  # Bluetooth bound with `rfcomm bind` doesn't always show in comports()
        known = {p["path"] for p in out}
        out += [{"path": p, "label": p, "likely": True} for p in sorted(glob.glob("/dev/rfcomm*")) if p not in known]
    return sorted(out, key=lambda p: p["path"])


def find_port():
    """Guess the adapter's port. Returns a port string, or exits with advice."""
    ports = list_ports()
    likely = [p for p in ports if p["likely"]]
    if len(likely) == 1:
        return likely[0]["path"]
    if len(ports) == 1:
        return ports[0]["path"]
    print("Couldn't pick the adapter's port automatically.")
    print("Ports found:" + ("".join(f"\n  {p['label']}" for p in ports) if ports else " none"))
    print("Run again with --port, e.g.:")
    if sys.platform == "win32":
        print("  --port COM5                           (Bluetooth after pairing, or USB cable: see Device Manager)")
    elif sys.platform == "darwin":
        print("  --port /dev/cu.OBDII-SPPDev           (Bluetooth, after pairing)")
        print("  --port /dev/cu.usbserial-XXXX         (USB cable)")
    else:
        print("  --port /dev/rfcomm0                   (Bluetooth, after pairing and `rfcomm bind`)")
        print("  --port /dev/ttyUSB0                   (USB cable)")
    print("  --port socket://192.168.0.10:35000    (Wi-Fi adapter, after joining its network)")
    sys.exit(1)


def try_connect(port):
    """Open a connection. Returns (conn, status); conn is None if it failed."""
    print(f"Connecting on {port} (ignition must be ON)...")
    conn = obd.OBD(port, fast=False, timeout=1.0)
    if not conn.is_connected():
        status = str(conn.status())
        conn.close()
        return None, status
    print(f"Connected. Protocol: {conn.protocol_name()} (id {conn.protocol_id()})")
    return conn, str(conn.status())


def connect(port=None):
    conn, status = try_connect(port or find_port())
    if conn is None:
        print(f"Not connected. Status: {status}")
        print("Check: ignition ON, adapter fully pushed in, adapter paired / Wi-Fi joined.")
        sys.exit(1)
    return conn


def value_of(response):
    """Turn a python-OBD response into a plain number or string for CSV."""
    if response is None or response.is_null():
        return ""
    v = response.value
    if hasattr(v, "magnitude"):
        return round(float(v.magnitude), 3)
    if hasattr(v, "MIL"):  # the STATUS reading
        return f"MIL on: {v.MIL}, stored codes: {v.DTC_count}"
    if isinstance(v, (list, tuple)):
        return " / ".join(str(x) for x in v if x not in ("", None))
    return str(v)
