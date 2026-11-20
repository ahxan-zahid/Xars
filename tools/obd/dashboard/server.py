"""OBD dashboard for any car in this repo: garage, live sessions, and history.

Start it, then do everything from the page:
  .venv/bin/python tools/obd/dashboard/server.py        → opens http://127.0.0.1:8050

- Garage: your cars (one per repo folder). Add a car: it copies _template/ and saves a profile.
- Start a session: pick the car and the adapter (or Demo). The live view shows the car's
  readings, and every live session is saved as a CSV in <Car>/obd/logs/, same as log.py.
- History: every saved session per car, with a full-session chart and a replay.

Read-only towards the car: it only asks for data, never clears codes or writes anything.
On connect it reads the car's identity (VIN if the car supports it, fuel type, OBD standard)
to check you picked the right car. The VIN is shown masked and saved only if you choose,
in <Car>/private/car.json, which git ignores.

Runs on the Mac, not in Docker: the adapter is Bluetooth, which Docker Desktop on macOS
can't reach. Uses only the standard library plus python-OBD from .venv/.
"""

import argparse
import csv
import glob
import json
import math
import queue
import random
import sys
import threading
import time
import webbrowser
from collections import deque
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # tools/obd/ → common.py (the shared OBD helpers)
sys.path.insert(0, str(HERE))

import garage  # noqa: E402

WEB_DIR = HERE / "web"
STATIC = {"/": "index.html", "/index.html": "index.html", "/app.js": "app.js", "/style.css": "style.css"}
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8"}
HISTORY_S = 900  # seconds of readings resent to a newly opened tab (matches the 15 min chart window)
IGNORE_PORTS = ("Bluetooth-Incoming-Port", "debug-console", "RONIN")


def _decode_api():
    """The decoder / learning page (tools/obd/decode/), if it's there. Read-only."""
    try:
        from decode import api
        return api
    except ImportError:
        return None


def _common():
    """The shared OBD helpers in tools/obd/common.py. Imported only for live sessions (needs python-OBD)."""
    import common
    return common


class Hub:
    """Passes readings from the session thread to every open browser tab."""

    def __init__(self):
        self.lock = threading.Lock()
        self.clients = set()
        self.marks_in = queue.Queue()  # marks typed on the page, waiting for the session thread
        self._clear({"status": "idle"})

    def _clear(self, meta):
        self.meta = meta
        self.latest = {}        # name -> (elapsed, value)
        self.history = deque()  # (elapsed, values) for the last HISTORY_S
        self.recent_marks = []
        while not self.marks_in.empty():
            self.marks_in.get()

    def reset(self, meta):
        """A new session (or none): every tab starts clean."""
        with self.lock:
            self._clear(meta)
            self._publish("reset", self.meta)

    def subscribe(self):
        q = queue.Queue(maxsize=20000)
        with self.lock:
            self.clients.add(q)
            snap = [("reset", self.meta)]
            first = self.history[0][0] if self.history else float("inf")
            for name, (at, v) in sorted(self.latest.items(), key=lambda kv: kv[1][0]):
                if at < first:
                    snap.append(("frame", {"elapsed": at, "values": {name: v}}))
            snap += [("frame", {"elapsed": e, "values": vals}) for e, vals in self.history]
            snap += [("mark", m) for m in self.recent_marks]
            # Queue the history while still holding the lock, so no live reading can slip in
            # between: a "now" point in the middle of the history made the page drop the rest.
            for event, data in snap:
                q.put_nowait(_sse(event, data))
        return q

    def unsubscribe(self, q):
        with self.lock:
            self.clients.discard(q)

    def _publish(self, event, data):
        msg = _sse(event, data)
        for q in list(self.clients):
            try:
                q.put_nowait(msg)
            except queue.Full:  # a tab that stopped reading; drop rather than block the car thread
                pass

    def set_meta(self, **kw):
        with self.lock:
            self.meta.update(kw)
            self._publish("meta", self.meta)

    def frame(self, elapsed, values):
        with self.lock:
            for k, v in values.items():
                self.latest[k] = (elapsed, v)
            if values:
                self.history.append((elapsed, values))
            while self.history and self.history[0][0] < elapsed - HISTORY_S:
                self.history.popleft()
            self._publish("frame", {"elapsed": elapsed, "values": values})

    def mark(self, elapsed, note, auto=False):
        m = {"elapsed": elapsed, "note": note, "auto": auto, "clock": datetime.now().strftime("%H:%M:%S")}
        with self.lock:
            self.recent_marks = (self.recent_marks + [m])[-300:]
            self._publish("mark", m)

    def take_marks(self):
        out = []
        while not self.marks_in.empty():
            out.append(self.marks_in.get())
        return out


def _sse(event, data):
    return f"event: {event}\ndata: {json.dumps(data)}\n\n".encode()


class StallWatch:
    """Flags 'STALL?' when RPM falls to (almost) zero after the engine was running, as log.py does."""

    def __init__(self):
        self.was_running = False

    def check(self, rpm):
        if not isinstance(rpm, (int, float)):
            return False
        if rpm > 300:
            self.was_running = True
        elif self.was_running:
            self.was_running = False
            return True
        return False


def mask_vin(vin):
    return "•" * max(0, len(vin) - 6) + vin[-6:] if vin else None


# ---------------------------------------------------------------- data sources

class LiveSource(threading.Thread):
    """Reads the real car and saves the session. Reconnects by itself if the link drops."""

    def __init__(self, hub, car_id, port, label, odometer_km, everything=True):
        super().__init__(daemon=True)
        self.hub, self.car_id, self.port, self.label = hub, car_id, port, label
        self.odometer_km, self.everything = odometer_km, everything
        self.stop_flag = threading.Event()
        self.vin = None
        self.identity = {}

    def read_identity(self, conn):
        """Identity the car reports about itself, to check the right car was picked."""
        import obd
        from_value = _common().value_of
        sup = conn.supported_commands
        ident = {}
        for name, key in (("FUEL_TYPE", "fuel"), ("OBD_COMPLIANCE", "obd_standard")):
            if obd.commands[name] in sup:
                v = from_value(conn.query(obd.commands[name]))
                if v != "":
                    ident[key] = str(v)
        if obd.commands.VIN in sup:
            r = conn.query(obd.commands.VIN)
            v = r.value if not r.is_null() else None
            if isinstance(v, (bytes, bytearray)):
                v = v.decode("ascii", "ignore")
            v = "".join(ch for ch in str(v or "") if ch.isalnum())
            if len(v) >= 11:
                self.vin = v
        ident["vin_supported"] = obd.commands.VIN in sup
        if self.vin:
            ident["vin_masked"] = mask_vin(self.vin)
            known = garage.load_car(self.car_id).get("vin")
            if known:
                ident["vin_match"] = "this" if known == self.vin else "different"
            else:
                other = garage.find_car_by_vin(self.vin)
                ident["vin_match"] = f"other:{other}" if other else "unsaved"
        ident["supported_count"] = sum(1 for c in sup if c.mode == 1 and not c.name.startswith("PIDS_"))
        self.identity = ident
        return ident

    def run(self):
        import obd

        common = _common()
        f = writer = info = out = None
        start = None
        rows = 0
        stall = StallWatch()
        try:
            while not self.stop_flag.is_set():
                self.hub.set_meta(status="connecting", detail=f"Connecting on {self.port}")
                try:
                    conn, status = common.try_connect(self.port)
                except Exception as e:  # serial port vanished, etc.
                    conn, status = None, str(e)
                if conn is None:
                    self.hub.set_meta(status="connecting", detail=f"Not connected ({status}). Retrying…")
                    self.stop_flag.wait(3)
                    continue

                plan = common.ReadingPlan(conn, everything=self.everything)  # same readings as log.py
                if f is None:  # first connection: identity, then open the log file
                    ident = self.read_identity(conn)
                    d = garage.logs_dir(self.car_id)
                    d.mkdir(parents=True, exist_ok=True)
                    out = d / f"{datetime.now():%Y-%m-%d_%H%M%S}_{self.label}.csv"
                    info = out.with_suffix(".info.txt")
                    common.snapshot(conn, plan, info, "Start of log")
                    garage.write_session_meta(out, {
                        "source": "dashboard", "car": self.car_id, "label": self.label,
                        "started": datetime.now().isoformat(timespec="seconds"),
                        "odometer_km": self.odometer_km, "protocol": conn.protocol_name(),
                        "fuel_reported": ident.get("fuel"), "obd_standard": ident.get("obd_standard"),
                    })
                    cols = ["time", "elapsed_s"] + plan.columns + ["note"]
                    f = open(out, "w", newline="")
                    writer = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
                    writer.writeheader()
                    start = time.time()
                    print(f"Logging to {out}")
                self.hub.set_meta(
                    status="live", detail="", protocol=conn.protocol_name(),
                    supported=plan.columns, unsupported=plan.unsupported,
                    logfile=out.name, identity=self.identity,
                )

                empty_cycles = 0
                try:
                    while not self.stop_flag.is_set():
                        values = {c.name: common.value_of(conn.query(c)) for c in plan.next_cycle()}
                        rows += 1
                        elapsed = round(time.time() - start, 2)

                        notes = self.hub.take_marks()
                        if stall.check(values.get("RPM")):
                            notes.append("STALL?")
                            self.hub.mark(elapsed, "STALL?", auto=True)
                        for n in notes:
                            if n != "STALL?":
                                self.hub.mark(elapsed, n)

                        row = {"time": datetime.now().strftime("%H:%M:%S.%f")[:-3], "elapsed_s": elapsed,
                               **values, "note": "; ".join(notes)}
                        writer.writerow(row)
                        f.flush()

                        got = {k: v for k, v in values.items() if v != ""}
                        self.hub.frame(elapsed, got)
                        if got:
                            if empty_cycles >= 5:
                                self.hub.set_meta(status="live", detail="")
                            empty_cycles = 0
                        else:
                            empty_cycles += 1
                            if empty_cycles == 5:
                                self.hub.set_meta(status="nodata", detail="Adapter connected, but the car isn't answering. Ignition ON?")
                            if empty_cycles >= 5 and conn.status() != obd.OBDStatus.CAR_CONNECTED:
                                break  # link lost: reconnect
                            time.sleep(0.5)
                except Exception as e:
                    print(f"\nConnection error: {e}. Reconnecting…")
                finally:
                    if self.stop_flag.is_set() and info:  # stopped by the user: link is probably still up
                        try:
                            common.snapshot(conn, plan, info, "End of log")
                        except Exception:
                            pass
                    conn.close()
        finally:
            if f:
                f.close()
                took = time.time() - start
                garage.write_session_meta(out, {"ended": datetime.now().isoformat(timespec="seconds"), "rows": rows})
                with open(info, "a") as fi:
                    fi.write(f"== Summary ==\n{rows} rows in {took:.0f} s (dashboard)\n")
                print(f"Saved {rows} rows to {out}")

    def stop(self):
        self.stop_flag.set()


DEMO_FAST = ("RPM", "SPEED", "THROTTLE_POS", "INTAKE_PRESSURE")
DEMO_SLOW = ("COOLANT_TEMP", "SHORT_FUEL_TRIM_1", "LONG_FUEL_TRIM_1", "O2_B1S1", "TIMING_ADVANCE",
             "ENGINE_LOAD", "CONTROL_MODULE_VOLTAGE", "INTAKE_TEMP", "ELM_VOLTAGE")


class DemoSource(threading.Thread):
    """Simulated data so the dashboard can be seen without a car. Never saved."""

    def __init__(self, hub, idle_rpm=850):
        super().__init__(daemon=True)
        self.hub, self.idle_rpm = hub, idle_rpm or 800
        self.stop_flag = threading.Event()

    def run(self):
        self.hub.set_meta(status="demo", detail="Simulated data, not from the car", protocol="Simulated",
                          supported=list(DEMO_FAST + DEMO_SLOW), unsupported=[], logfile=None)
        start = time.time()
        i = 0
        speed = 0.0
        coolant = 32.0
        while not self.stop_flag.is_set():
            t = time.time() - start
            phase = t % 90  # 0-20 idle, 20-35 accelerate, 35-60 cruise, 60-75 slow down, 75-90 stopped in gear
            if 20 <= phase < 35:
                target, thr = 62, 32 + 8 * math.sin(t)
            elif 35 <= phase < 60:
                target, thr = 58 + 6 * math.sin(t / 5), 14 + 3 * math.sin(t / 3)
            else:
                target, thr = 0, 0
            speed = max(0.0, speed + (target - speed) * (0.06 if target > speed else 0.08))
            coolant += (88 - coolant) * 0.004
            idle = self.idle_rpm + max(0, (60 - coolant)) * 9  # cold fast idle that settles as it warms
            if speed < 3:
                rpm = idle - (70 if phase >= 75 else 0)
            else:
                ratio = 72 if speed < 22 else 44 if speed < 42 else 30  # made-up gearing shape
                rpm = max(idle, speed * ratio + thr * 12)
            rpm += random.uniform(-15, 15)
            o2 = ((0.75 if math.sin(t * 6) > 0 else 0.15) + random.uniform(-0.05, 0.05)) if coolant > 55 else 0.45
            slow_vals = {
                "COOLANT_TEMP": round(coolant, 1),
                "SHORT_FUEL_TRIM_1": round(2.5 * math.sin(t / 2) + random.uniform(-1, 1), 1),
                "LONG_FUEL_TRIM_1": 3.9,
                "O2_B1S1": round(o2, 3),
                "TIMING_ADVANCE": round(10 + thr * 0.3 + (8 if speed > 3 else 0), 1),
                "ENGINE_LOAD": round(min(100, 18 + thr * 1.8), 1),
                "CONTROL_MODULE_VOLTAGE": round(14.1 + random.uniform(-0.05, 0.05), 2),
                "INTAKE_TEMP": 31.0,
                "ELM_VOLTAGE": round(14.0 + random.uniform(-0.05, 0.05), 1),
            }
            values = {"RPM": round(rpm), "SPEED": round(speed), "THROTTLE_POS": round(max(0, thr) + 12.5, 1),
                      "INTAKE_PRESSURE": round(33 + thr * 1.6 + random.uniform(-1, 1))}
            name = DEMO_SLOW[i % len(DEMO_SLOW)]
            values[name] = slow_vals[name]
            i += 1
            for n in self.hub.take_marks():
                self.hub.mark(round(t, 2), n)
            self.hub.frame(round(t, 2), values)
            self.stop_flag.wait(0.35)

    def stop(self):
        self.stop_flag.set()


class ReplaySource(threading.Thread):
    """Plays back a saved session at its original pace (or faster)."""

    def __init__(self, hub, path, speed):
        super().__init__(daemon=True)
        self.hub, self.path, self.speed = hub, Path(path), speed
        self.stop_flag = threading.Event()

    def run(self):
        rows = garage.read_rows(self.path)
        cols = [c for c in (rows[0].keys() if rows else []) if c not in ("time", "elapsed_s", "note")]
        have = [c for c in cols if any(r.get(c) not in ("", None) for r in rows)]
        self.hub.set_meta(status="replay", detail=f"{self.path.name} at {self.speed:g}×", protocol="Replay",
                          supported=have, unsupported=[], logfile=self.path.name, speed=self.speed)
        t0 = time.time()
        for row in rows:
            if self.stop_flag.is_set():
                return
            try:
                e = float(row["elapsed_s"])
            except (KeyError, ValueError, TypeError):
                continue
            wait = t0 + e / self.speed - time.time()
            if wait > 0 and self.stop_flag.wait(wait):
                return
            values = {}
            for c in have:
                try:
                    values[c] = float(row[c])
                except (TypeError, ValueError):
                    pass
            for note in filter(None, (n.strip() for n in (row.get("note") or "").split(";"))):
                self.hub.mark(e, note, auto=note == "STALL?")
            for n in self.hub.take_marks():  # marks during a replay are shown, not saved
                self.hub.mark(e, n)
            self.hub.frame(e, values)
        self.hub.set_meta(status="ended", detail=f"End of {self.path.name}")

    def stop(self):
        self.stop_flag.set()


class Sessions:
    """At most one session at a time: one adapter, one car."""

    def __init__(self, hub):
        self.hub = hub
        self.source = None
        self.lock = threading.Lock()

    def stop(self):
        with self.lock:
            src, self.source = self.source, None
        if src:
            src.stop()
            src.join(timeout=8)
        self.hub.reset({"status": "idle"})

    def start(self, req):
        kind = req.get("kind")
        car_id = req.get("car")
        car = garage.load_car(car_id, private=False) if car_id else None
        if car:  # the plate is shown in the live header; the VIN never leaves the server
            car["registration"] = garage.load_car(car_id).get("registration")
        if kind in ("live", "replay") and not car:
            raise garage.GarageError("Pick a car first")
        label = "".join(ch for ch in str(req.get("label") or "dash") if ch.isalnum() or ch in "-_")[:30] or "dash"
        odo = req.get("odometer_km")
        odo = int(float(odo)) if odo not in (None, "") else None

        session = {"kind": kind, "car": car, "label": label, "started": datetime.now().isoformat(timespec="seconds")}
        # Check everything before stopping the current session, so a bad request can't end a drive.
        if kind == "live":
            port = str(req.get("port") or "").strip()
            if not port:
                raise garage.GarageError("Choose the adapter's port")
            src = LiveSource(self.hub, car_id, port, label, odo, everything=not req.get("basic"))
        elif kind == "demo":
            src = DemoSource(self.hub, (car or {}).get("idle_rpm_spec"))
        elif kind == "replay":
            path = garage.session_path(car_id, req.get("file"))
            session["file"] = path.name
            src = ReplaySource(self.hub, path, max(float(req.get("speed") or 1), 0.1))
        else:
            raise garage.GarageError("Unknown session kind")
        self.stop()
        self.hub.reset({"status": "starting", "session": session})
        with self.lock:
            self.source = src
        src.start()
        return session

    def save_identity(self, fields):
        """Save what the car reported (VIN, fuel) to the session's car profile, if the owner asks."""
        src = self.source
        if not isinstance(src, LiveSource):
            raise garage.GarageError("No live session")
        data = {}
        if "vin" in fields and src.vin:
            data["vin"] = src.vin
        if "fuel" in fields and src.identity.get("fuel"):
            data["fuel"] = src.identity["fuel"]
        car = garage.save_car(src.car_id, data)
        if "vin" in data:
            src.identity["vin_match"] = "this"
            self.hub.set_meta(identity=src.identity)
        return car


def list_ports():
    ports = [p for p in glob.glob("/dev/cu.*") if not any(x in p for x in IGNORE_PORTS)]
    likely = ("obd", "elm", "usbserial", "wchusb", "slab", "spp")
    return [{"path": p, "likely": any(k in p.lower() for k in likely)} for p in sorted(ports)]


# ---------------------------------------------------------------- web server

def make_handler(hub, sessions, http_port):
    allowed_hosts = {f"127.0.0.1:{http_port}", f"localhost:{http_port}"}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):  # keep the terminal quiet
            pass

        def _host_ok(self):
            # Blocks "DNS rebinding": another website pretending to be localhost to read this page's data.
            if self.headers.get("Host") in allowed_hosts:
                return True
            self.send_error(403)
            return False

        def _json(self, data, code=200):
            body = json.dumps(data).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if not self._host_ok():
                return
            path = unquote(urlparse(self.path).path)
            try:
                if path == "/events":
                    return self.events()
                if path == "/api/cars":
                    return self._json(garage.list_cars())
                if path == "/api/ports":
                    return self._json(list_ports())
                if path == "/api/session":
                    return self._json(hub.meta)
                parts = path.strip("/").split("/")
                if parts[:2] == ["api", "cars"] and len(parts) == 3:
                    car = garage.load_car(parts[2])
                    car["sessions"] = garage.list_sessions(parts[2])
                    return self._json(car)
                if parts[:2] == ["api", "cars"] and len(parts) == 5 and parts[3] == "sessions":
                    return self._json(garage.session_detail(parts[2], parts[4]))
                if parts[:2] == ["files", "cars"] and len(parts) == 4:  # raw CSV download
                    p = garage.session_path(parts[2], parts[3])
                    body = p.read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", "text/csv")
                    self.send_header("Content-Disposition", f'attachment; filename="{p.name}"')
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    return self.wfile.write(body)
            except garage.GarageError as e:
                return self._json({"error": str(e)}, 404)
            dec = _decode_api()  # fault codes, reading explainer, session analysis: tools/obd/decode/
            if dec and path.startswith("/api/decode"):
                q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
                code, data = dec.handle(path, q)
                return self._json(data, code)
            if dec and path.startswith("/decode"):
                found = dec.static(path)
                if found:
                    body, ctype = found
                    self.send_response(200)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    return self.wfile.write(body)
            name = STATIC.get(path)
            if not name:
                return self.send_error(404)
            body = (WEB_DIR / name).read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", TYPES[Path(name).suffix])
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def events(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            q = hub.subscribe()
            try:
                while True:
                    try:
                        msg = q.get(timeout=10)
                    except queue.Empty:
                        msg = b": ping\n\n"
                    self.wfile.write(msg)
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                pass
            finally:
                hub.unsubscribe(q)

        def do_POST(self):
            self._write("POST")

        def do_PUT(self):
            self._write("PUT")

        def _write(self, method):
            if not self._host_ok():
                return
            # Requiring JSON blocks other websites from posting here (browsers send a preflight first).
            if not self.headers.get("Content-Type", "").startswith("application/json"):
                return self.send_error(415)
            try:
                length = min(int(self.headers.get("Content-Length", 0)), 20000)
                body = json.loads(self.rfile.read(length) or b"{}")
                if not isinstance(body, dict):
                    raise ValueError
            except ValueError:
                return self._json({"error": "Bad request"}, 400)
            path = unquote(urlparse(self.path).path)
            parts = path.strip("/").split("/")
            try:
                if method == "POST" and path == "/mark":
                    note = str(body.get("note", "")).strip().replace(";", ",").replace("\n", " ")[:60]
                    if note:
                        hub.marks_in.put(note)
                    return self._json({"ok": True})
                if method == "POST" and path == "/api/cars":
                    return self._json(garage.create_car(body), 201)
                if method == "PUT" and parts[:2] == ["api", "cars"] and len(parts) == 3:
                    return self._json(garage.save_car(parts[2], body))
                if method == "POST" and path == "/api/session/start":
                    return self._json(sessions.start(body))
                if method == "POST" and path == "/api/session/stop":
                    sessions.stop()
                    return self._json({"ok": True})
                if method == "POST" and path == "/api/session/save-identity":
                    return self._json(sessions.save_identity(body.get("fields") or []))
            except garage.GarageError as e:
                return self._json({"error": str(e)}, 400)
            except (TypeError, ValueError) as e:
                return self._json({"error": f"Bad value: {e}"}, 400)
            self.send_error(404)

    return Handler


def main():
    ap = argparse.ArgumentParser(description="OBD dashboard: garage, live sessions, history (read-only).")
    ap.add_argument("--http-port", type=int, default=8050)
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--demo", metavar="CAR", nargs="?", const="", help="start a demo session right away")
    args = ap.parse_args()

    hub = Hub()
    sessions = Sessions(hub)
    server = ThreadingHTTPServer(("127.0.0.1", args.http_port), make_handler(hub, sessions, args.http_port))
    server.daemon_threads = True
    url = f"http://127.0.0.1:{args.http_port}"
    print(f"Dashboard: {url}   (Ctrl+C to stop)")
    if args.demo is not None:
        sessions.start({"kind": "demo", "car": args.demo or None})
    if not args.no_browser:
        threading.Timer(0.6, webbrowser.open, args=(url,)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping…")
    finally:
        sessions.stop()
        server.server_close()


if __name__ == "__main__":
    main()
