"""Per-car settings for the shared OBD tools.

The tools in tools/obd/ work for any car. What differs between cars lives in that car's
folder, in `car.json` (start from `_template/car.json`). Leave a value as null when it isn't
known: the tests then fall back to general guidelines and say so.

Private details (registration number, VIN) go in `<car>/private/car.json`, which git ignores.
This loader never reads that file.
"""

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
NOT_CARS = {"_template", "learning", "tools"}

DEFAULTS = {
    "id": None,
    "name": None,              # shown in reports and the dashboard
    "fuel": "Petrol",          # the guided tests are written for petrol engines
    "transmission": None,      # free text, e.g. "3-speed automatic"
    "gearbox": None,           # automatic | cvt | manual  (the tests use this one)
    "lever": None,             # automatic/CVT lever positions, e.g. ["P", "R", "N", "D", "2", "L"]
    "idle_rpm_spec": None,     # warm idle spec, from the car's label or the manual
    "has_ac": True,
    "fan_on_c": None,          # coolant temp at which the radiator fan switches on, only if from a manual
    "tach_max_rpm": 8000,      # dashboard display range only, not a redline
    "sources": {},             # where each value came from, e.g. {"idle_rpm_spec": "label under the bonnet"}
    "unverified": [],          # keys whose values are still guesses
}


def car_folders():
    return sorted(p for p in REPO.iterdir()
                  if p.is_dir() and not p.name.startswith((".", "_")) and p.name not in NOT_CARS)


def find_car(name=None):
    """The car folder to use. With no name: the only car that has a car.json (or the only car)."""
    cars = car_folders()
    if name:
        p = Path(name)
        if p.is_dir() and p.resolve().parent == REPO:
            return p.resolve()
        for c in cars:
            if c.name.lower() == name.lower():
                return c
        print(f"No car folder called {name!r}. Cars: {', '.join(c.name for c in cars) or 'none'}")
        sys.exit(1)
    with_profile = [c for c in cars if (c / "car.json").exists()]
    if len(with_profile) == 1:
        return with_profile[0]
    if len(cars) == 1:
        return cars[0]
    print('Which car? Run again with --car, e.g. --car "EK Wagon".')
    print("Cars:", ", ".join(c.name for c in cars) or "none")
    sys.exit(1)


def load_profile(car_dir):
    car_dir = Path(car_dir)
    prof = dict(DEFAULTS)
    path = car_dir / "car.json"
    if path.exists():
        prof.update({k: v for k, v in json.loads(path.read_text(encoding="utf-8")).items() if not k.startswith("_")})
    prof["name"] = prof["name"] or car_dir.name
    prof["folder"] = str(car_dir)
    # Accept the older key names too.
    prof["idle_rpm"] = prof.get("idle_rpm_spec") or prof.get("idle_rpm")
    return prof


def log_dir(car_dir, *sub):
    d = Path(car_dir).joinpath("obd", "logs", *sub)
    d.mkdir(parents=True, exist_ok=True)
    return d
