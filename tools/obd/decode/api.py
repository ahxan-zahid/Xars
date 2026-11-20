"""HTTP glue for the decoder/learning page, so any server can mount it.

    handle(path, query) -> (status, dict)               for GET /api/decode/...
    handle_post(path, body, headers) -> (status, dict)  for POST /api/decode/car-codes/... (talks to the car)
    static(path)        -> (bytes, content_type)        for GET /decode/... (or None if not ours)

`query` is a dict of single values (e.g. from urllib.parse.parse_qs, first item of each).
GET endpoints are read-only and never talk to the car. The two POST endpoints use the live connection that
the hosting server registers with register_live(); only /car-codes/clear writes to the car (mode 04), behind
the checks in clearcodes.py and the typed confirmation word.
"""

from __future__ import annotations

import sys
from pathlib import Path

import json
from urllib.parse import urlparse

from . import clearcodes
from . import drive as _drive
from . import dtc, learn, raw, readings

HERE = Path(__file__).resolve().parent
WEB = HERE / "web"
OBD_DIR = HERE.parent
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml"}


# ---------------------------------------------------------------- live connection (registered by the host server)
_LIVE = {"run": None, "car": None}


def register_live(run, current_car):
    """The dashboard calls this once at start-up.
    run(fn) -> fn(conn)'s result: runs fn on the live python-OBD connection, in turn with the session's own polling
             (never two queries at once). Raises LookupError if no live connection is open.
    current_car() -> the car folder id of the open session, or None.
    """
    _LIVE["run"], _LIVE["car"] = run, current_car


def live_status():
    if not _LIVE["run"]:
        return {"live": False, "enabled": False,
                "why": "Reading and clearing codes from this page isn't enabled: the dashboard is kept read-only for now "
                       "(owner's choice, 2026-11-20), so the evidence (codes, freeze frame, self-tests) stays intact. "
                       "To read stored codes, run scan.py. Clearing is available only from the command line, with the "
                       "same checks and typed confirmation: .venv/bin/python -m tools.obd.decode clear --car \"<car>\""}
    car = _LIVE["car"]() if _LIVE["car"] else None
    return {"live": car is not None, "car": car,
            "why": None if car else "No live session. Start one from the dashboard with the adapter connected."}


def _same_origin(headers):
    """Write requests must come from this page: JSON body, and Origin (if sent) on localhost."""
    ctype = (headers.get("Content-Type") or "").split(";")[0].strip().lower()
    if ctype != "application/json":
        return False
    origin = headers.get("Origin")
    if origin:
        host = urlparse(origin).hostname
        if host not in ("127.0.0.1", "localhost"):
            return False
    return True


def handle_post(path, body, headers):
    p = path.split("?", 1)[0].rstrip("/")
    if p not in ("/api/decode/car-codes/read", "/api/decode/car-codes/clear"):
        return 404, {"error": "Unknown decode endpoint"}
    if not _same_origin(headers):
        return 403, {"error": "Refused: not sent by this page"}
    try:
        data = json.loads(body or b"{}")
        car_dir = _car_dir(data.get("car"))
    except (ValueError, LookupError) as e:
        return 400, {"error": str(e)}
    if car_dir is None:
        return 400, {"error": "Choose the car first"}
    st = live_status()
    if not st["live"]:
        return 409, {"error": st["why"]}
    if st["car"] != car_dir.name:
        return 409, {"error": f"The live session is for {st['car']!r}, not {car_dir.name!r}. Pick that car, or start a "
                              "session for this one."}
    try:
        if p.endswith("/read"):
            snap = _LIVE["run"](clearcodes.snapshot)
            return 200, {"snapshot": snap, "blockers": clearcodes.blockers(snap), "guidance": clearcodes.guidance()}
        res = _LIVE["run"](lambda conn: clearcodes.clear(conn, car_dir, data.get("confirm")))
        return 200, res
    except LookupError as e:
        return 409, {"error": str(e) or "No live connection"}


def _carprofile():
    if str(OBD_DIR) not in sys.path:
        sys.path.insert(0, str(OBD_DIR))
    import carprofile  # tools/obd/carprofile.py (shared, owned by the guided-tests work)
    return carprofile


def _car_dir(car_id):
    if not car_id:
        return None
    for d in _carprofile().car_folders():
        if d.name == car_id:
            return d
    raise LookupError(f"No car called {car_id!r}")


def _profile(car_id):
    d = _car_dir(car_id)
    return _carprofile().load_profile(d) if d else None


def _logs(car_dir):
    d = car_dir / "obd" / "logs"
    return sorted(d.glob("*.csv"), reverse=True) if d.is_dir() else []


def cars():
    out = []
    for d in _carprofile().car_folders():
        if d.name == "private":
            continue
        p = _carprofile().load_profile(d)
        out.append({"id": d.name, "name": p.get("name"), "logs": len(_logs(d))})
    return out


def handle(path, query=None):
    q = query or {}
    try:
        p = path.split("?", 1)[0].rstrip("/")
        if p == "/api/decode/dtc":
            return 200, dtc.describe(q.get("code", ""), _profile(q.get("car")))
        if p == "/api/decode/dtc/search":
            return 200, {"results": dtc.search(q.get("q", ""))}
        if p == "/api/decode/reading":
            return 200, readings.explain(q.get("name", ""), _profile(q.get("car")))
        if p == "/api/decode/readings":
            return 200, {"readings": readings.all_readings(_profile(q.get("car")))}
        if p == "/api/decode/raw":
            try:
                return 200, raw.decode_raw(q.get("hex", ""))
            except raw.RawError as e:
                return 200, {"error": str(e)}
        if p == "/api/decode/raw/examples":
            return 200, {"examples": [{"hex": h, "label": l} for h, l in raw.EXAMPLES]}
        if p == "/api/decode/lessons":
            return 200, {"lessons": learn.lessons(_profile(q.get("car")))}
        if p == "/api/decode/glossary":
            return 200, {"terms": learn.glossary()}
        if p == "/api/decode/quiz":
            return 200, {"questions": learn.glossary_quiz(int(q.get("n", 5)))}
        if p == "/api/decode/progress":
            return 200, {"markdown": learn.progress_md()}
        if p == "/api/decode/car-codes/available":
            return 200, live_status()
        if p == "/api/decode/cars":
            return 200, {"cars": cars()}
        if p == "/api/decode/logs":
            d = _car_dir(q.get("car"))
            return 200, {"logs": [{"file": f.name, "kb": round(f.stat().st_size / 1024)} for f in _logs(d)] if d else []}
        if p == "/api/decode/analyse":
            d = _car_dir(q.get("car"))
            name = q.get("log", "")
            match = [f for f in _logs(d)] if d else []
            match = [f for f in match if f.name == name]  # only files listed in that car's logs folder
            if not match:
                return 404, {"error": "No such log for this car"}
            return 200, _drive.analyse(match[0], _carprofile().load_profile(d))
        return 404, {"error": "Unknown decode endpoint"}
    except LookupError as e:
        return 404, {"error": str(e)}
    except (ValueError, OSError) as e:
        return 400, {"error": str(e)}


def static(path):
    """Serve /decode/<file> from decode/web/. Only plain file names: no folders, no '..'."""
    p = path.split("?", 1)[0]
    if p in ("/decode", "/decode/"):
        p = "/decode/index.html"
    if not p.startswith("/decode/"):
        return None
    name = p[len("/decode/"):]
    if "/" in name or name.startswith("."):
        return None
    f = WEB / name
    if not f.is_file() or f.suffix not in TYPES:
        return None
    return f.read_bytes(), TYPES[f.suffix]
