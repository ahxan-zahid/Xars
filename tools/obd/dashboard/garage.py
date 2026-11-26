"""The garage: cars and their saved OBD sessions, read from the repo's car folders.

Each top-level folder with a README.md or car.json is a car (except _template, learning, tools).
  <Car>/car.json                 public profile (safe to commit)
  <Car>/private/car.json         registration number, VIN (gitignored: never committed)
  <Car>/obd/logs/*.csv           session logs (from log.py or the dashboard)
  <Car>/obd/logs/*.session.json  session details written by the dashboard (odometer, label...)
"""

import csv
import json
import re
import shutil
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TEMPLATE = ROOT / "_template"
NOT_CARS = {"_template", "learning", "tools", "private", "node_modules"}

# Fields the garage form edits. Other keys in car.json (e.g. fan_on_c, sources, used by the
# guided tests in tools/obd/) are kept exactly as they are, including explicit nulls.
PUBLIC_FIELDS = ["name", "make", "model", "year", "model_code", "engine", "fuel", "transmission", "gearbox",
                 "drive", "colour", "idle_rpm_spec", "tach_max_rpm", "lever", "has_ac", "notes"]
GEARBOXES = ("automatic", "cvt", "manual")
PRIVATE_FIELDS = ["registration", "vin"]
NUMERIC = {"year", "idle_rpm_spec", "tach_max_rpm"}

_summary_cache = {}


class GarageError(ValueError):
    pass


def _read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def car_dirs():
    out = []
    for d in sorted(ROOT.iterdir()):
        if not d.is_dir() or d.name.startswith((".", "_")) or d.name in NOT_CARS:
            continue
        if (d / "car.json").exists() or (d / "README.md").exists():
            out.append(d)
    return out


def car_dir(car_id):
    """The folder for a car id, only if it is a real car folder (no path tricks)."""
    for d in car_dirs():
        if d.name == car_id:
            return d
    raise GarageError(f"No car called {car_id!r}")


def logs_dir(car_id):
    return car_dir(car_id) / "obd" / "logs"


def default_lever(transmission, gearbox=None):
    t = (transmission or "").lower()
    if gearbox == "manual" or (not gearbox and ("manual" in t or re.search(r"\b\d\s*mt\b", t))):
        return ["N", "1", "2", "3", "4", "5", "R"]
    return ["P", "R", "N", "D"]


def load_car(car_id, private=True):
    d = car_dir(car_id)
    pub = _read_json(d / "car.json")
    car = {"id": d.name, "name": pub.get("name") or d.name, "has_profile": (d / "car.json").exists()}
    for k in PUBLIC_FIELDS:
        if k in pub:
            car[k] = pub[k]
    if not car.get("tach_max_rpm"):
        car["tach_max_rpm"] = 8000
    if not car.get("lever"):
        car["lever"] = default_lever(car.get("transmission"), car.get("gearbox"))
    car["unverified"] = pub.get("unverified", [])
    if private:
        priv = _read_json(d / "private" / "car.json")
        for k in PRIVATE_FIELDS:
            if priv.get(k):
                car[k] = priv[k]
    return car


def _clean(fields, data):
    out = {}
    for k in fields:
        if k not in data:
            continue
        v = data[k]
        if isinstance(v, str):
            v = v.strip()[:200] or None  # blank = unknown = null, never a guess
        if k in NUMERIC:
            if v in ("", None):
                v = None
            else:
                try:
                    v = int(float(v))
                except (TypeError, ValueError):
                    raise GarageError(f"{k.replace('_', ' ')} must be a number")
        if k == "has_ac":
            v = None if v in ("", None) else bool(v) and v not in ("false", "no", "0")
        if k == "gearbox" and v not in GEARBOXES:
            v = None
        if k == "lever":
            if isinstance(v, str):
                v = [x for x in re.split(r"[\s,]+", v.upper()) if x]
            v = [str(x)[:4] for x in (v or [])][:10] or None
        out[k] = v
    return out


def save_car(car_id, data):
    """Update a car's profile. Public fields go to car.json, private ones to private/car.json."""
    d = car_dir(car_id)
    pub = _read_json(d / "car.json")
    pub.update(_clean(PUBLIC_FIELDS, data))  # merge: keys the form doesn't edit stay untouched
    if not pub.get("name"):
        pub["name"] = d.name
    if not pub.get("id"):  # short id used by the other OBD tools, e.g. "ek-wagon"
        pub["id"] = re.sub(r"[^a-z0-9]+", "-", d.name.lower()).strip("-")
    _write_json(d / "car.json", pub)
    priv_new = _clean(PRIVATE_FIELDS, data)
    if priv_new:
        priv = _read_json(d / "private" / "car.json")
        priv.update(priv_new)
        priv = {k: v for k, v in priv.items() if v}
        _write_json(d / "private" / "car.json", priv)
    return load_car(car_id)


def create_car(data):
    """New car folder, copied from _template/ as the repo's CLAUDE.md asks, then its profile."""
    name = str(data.get("name", "")).strip()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _\-]{0,40}", name):
        raise GarageError("Name: letters, numbers, spaces and dashes only (it becomes the folder name)")
    if name in NOT_CARS or (ROOT / name).exists():
        raise GarageError(f"A folder called {name!r} already exists")
    shutil.copytree(TEMPLATE, ROOT / name)
    return save_car(name, data)


def list_cars():
    out = []
    for d in car_dirs():
        car = load_car(d.name)
        sessions = list_sessions(d.name)
        car["session_count"] = len(sessions)
        car["last_session"] = sessions[0]["started"] if sessions else None
        car["logged_s"] = round(sum(s.get("duration_s") or 0 for s in sessions))
        out.append(car)
    return out


def find_car_by_vin(vin):
    for d in car_dirs():
        if _read_json(d / "private" / "car.json").get("vin") == vin:
            return d.name
    return None


# ------------------------------------------------------------------ sessions

SAFE_FILE = re.compile(r"[\w\-. ]+\.csv")


def session_path(car_id, file):
    if not SAFE_FILE.fullmatch(file or ""):
        raise GarageError("Bad session name")
    p = logs_dir(car_id) / file
    if not p.is_file():
        raise GarageError("No such session")
    return p


def _started_from_name(path):
    m = re.match(r"(\d{4}-\d{2}-\d{2})_(\d{2})(\d{2})(\d{2})", path.name)
    if m:
        return f"{m.group(1)}T{m.group(2)}:{m.group(3)}:{m.group(4)}"
    return datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="seconds")


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def read_rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def summarize(path):
    """Key numbers for one session CSV. Cached until the file changes."""
    st = path.stat()
    key = (str(path), st.st_mtime, st.st_size)
    if key in _summary_cache:
        return _summary_cache[key]
    rows = read_rows(path)
    meta = _read_json(path.with_suffix(".session.json"))
    cols = [c for c in (rows[0].keys() if rows else []) if c not in ("time", "elapsed_s", "note")]
    have = {c for c in cols if any(r.get(c) not in ("", None) for r in rows)}
    dist = 0.0
    last_e = last_v = None
    rpm_running, coolant, speeds, marks = [], [], [], []
    for r in rows:
        e = _num(r.get("elapsed_s"))
        v = _num(r.get("SPEED"))
        if e is not None and v is not None:
            if last_e is not None and 0 < e - last_e < 10:
                dist += (v + last_v) / 2 * (e - last_e) / 3600
            last_e, last_v = e, v
            speeds.append(v)
        rpm = _num(r.get("RPM"))
        if rpm is not None and rpm > 300:
            rpm_running.append(rpm)
        c = _num(r.get("COOLANT_TEMP"))
        if c is not None:
            coolant.append(c)
        for n in filter(None, (x.strip() for x in (r.get("note") or "").split(";"))):
            marks.append({"elapsed": e, "note": n, "auto": n == "STALL?"})
    s = {
        "file": path.name,
        "label": meta.get("label") or re.sub(r"^\d{4}-\d{2}-\d{2}_\d{6}_?", "", path.stem) or "log",
        "started": meta.get("started") or _started_from_name(path),
        "duration_s": _num(rows[-1].get("elapsed_s")) if rows else 0,
        "rows": len(rows),
        "source": meta.get("source", "log.py"),
        "odometer_km": meta.get("odometer_km"),
        "protocol": meta.get("protocol"),
        "distance_km": round(dist, 2) if speeds else None,
        "max_speed": max(speeds) if speeds else None,
        "min_running_rpm": min(rpm_running) if rpm_running else None,
        "max_rpm": max(rpm_running) if rpm_running else None,
        "max_coolant": max(coolant) if coolant else None,
        "stalls": sum(1 for m in marks if m["auto"]),
        "mark_count": len(marks),
        "readings": sorted(have),
        "has_info": path.with_suffix(".info.txt").exists(),
    }
    _summary_cache[key] = s
    return s


def list_sessions(car_id):
    d = logs_dir(car_id)
    if not d.is_dir():
        return []
    out = [summarize(p) for p in d.glob("*.csv")]
    return sorted(out, key=lambda s: s["started"], reverse=True)


def session_detail(car_id, file, max_points=4000):
    """Summary, marks and the readings as columns (thinned to max_points rows) for the history chart."""
    p = session_path(car_id, file)
    s = dict(summarize(p))
    rows = read_rows(p)
    # Thin long logs into buckets, keeping each reading's last value in the bucket. Slow readings
    # appear only every few rows, so taking every nth row would lose them.
    step = max(1, -(-len(rows) // max_points))
    keep = [c for c in s["readings"] if any(_num(r.get(c)) is not None for r in rows[:2000] + rows[-2000:])]
    series = {"elapsed": []}
    series.update({c: [] for c in keep})
    for i in range(0, len(rows), step):
        bucket = rows[i:i + step]
        series["elapsed"].append(_num(bucket[-1].get("elapsed_s")))
        for c in keep:
            v = None
            for r in reversed(bucket):
                v = _num(r.get(c))
                if v is not None:
                    break
            series[c].append(v)
    s["text_readings"] = [c for c in s["readings"] if c not in keep]  # e.g. FUEL_STATUS: words, not numbers
    s["series"] = series
    s["marks"] = []
    for r in rows:
        for n in filter(None, (x.strip() for x in (r.get("note") or "").split(";"))):
            s["marks"].append({"elapsed": _num(r.get("elapsed_s")), "note": n, "auto": n == "STALL?"})
    info = p.with_suffix(".info.txt")
    s["info"] = info.read_text(encoding="utf-8")[:20000] if info.exists() else None
    return s


def write_session_meta(csv_path, data):
    p = Path(csv_path).with_suffix(".session.json")
    meta = _read_json(p)
    meta.update(data)
    _write_json(p, meta)
