# Decoder and learning

Explains what the car's OBD data means, and teaches the ideas behind it. Works for any car in this repo. Everything is **read-only** except one feature, **Clear codes** (`clearcodes.py`), which writes to the car only after safety checks and a typed confirmation. It reads saved logs and `car.json`, and never reads `<car>/private/` or the VIN.

The decoding parts use only the standard library. python-OBD is used if it's installed, to read its table of official code titles at run time; reading and clearing codes on the car needs it.

## What's in it

| Part | File | What it does |
|------|------|--------------|
| Codes | `dtc.py` | Decodes any trouble code's structure (P/C/B/U, generic or maker-specific, area). Gives the official title for generic codes. For about 220 common codes (plus all U0xxx network codes) it adds plain-language guidance: meaning, likely causes (general, most common first), checks (cheapest first), severity, stop-driving advice and DIY safety. **Maker-specific codes (P1xxx etc.) are never guessed.** |
| Readings | `readings.py` | Every live reading: what it is, what it tells you, a *general* normal range, and a *this-car* value only when `car.json` has one (with its source, marked UNVERIFIED if listed so) |
| Raw decoder | `raw.py` | Turns the adapter's hex reply into a value and shows the maths. Handles mode 01 live data, mode 02 freeze frames, modes 03/07/0A codes, PID 01 (check-engine light and self-tests), supported-PID bitmaps, and CAN or K-line headers |
| Drive analyser | `drive.py` | One whole saved drive: fuel trims by condition (warm idle vs cruise, the vacuum-leak pattern), idle per lever position, what led up to each stall, overheating and charging flags, warm-up, driving style, fuel used (if MAF or fuel rate exist) |
| Learn | `learn.py` | 9 short lessons linked to the tools and to the selected car, quizzes, and the glossary read live from `learning/glossary.md` |
| Clear codes | `clearcodes.py` | **Writes to the car** (mode 04). Reads and saves the codes, freeze frame and self-test status first, then clears. Refuses if the engine is running, the car is moving, or there's nothing to clear; needs the typed word `CLEAR`. Afterwards it reads again and reports what really happened (cleared / refused / came back) |
| Web | `api.py`, `web/` | The page (6 tabs) and its JSON API |

Focused step-by-step tests (O2 switching, idle under load, fan, charging, TPS sweep...) live in `../guided.py`. The analyser points to them rather than repeating them.

## Use it

From the repo root:

```sh
.venv/bin/python -m tools.obd.decode serve                     # page at http://127.0.0.1:8051/decode/
.venv/bin/python -m tools.obd.decode code P0171 --car "EK Wagon"
.venv/bin/python -m tools.obd.decode search misfire
.venv/bin/python -m tools.obd.decode raw "41 0C 1A F8"
.venv/bin/python -m tools.obd.decode reading LONG_FUEL_TRIM_1 --car "EK Wagon"
.venv/bin/python -m tools.obd.decode analyse "EK Wagon/obd/logs/<file>.csv" --car "EK Wagon"
.venv/bin/python -m tools.obd.decode clear --car "EK Wagon"    # read, explain, then clear on typed CLEAR (key ON, engine OFF)
.venv/bin/python -m unittest tools.obd.decode.test_decode tools.obd.decode.test_clearcodes   # tests
```

Page deep links: `/decode/?car=EK%20Wagon#codes/P0171`, `#raw/41 0C 1A F8`, `#reading/RPM`, `#learn/trims`, `#analyse/<log file>`, `#glossary/<term>`.

## For other tools (Python)

```python
from decode import describe, explain, analyse, decode_raw   # with tools/obd on sys.path
describe("P0171", profile)          # code → dict (meaning, causes, checks, severity, stop_driving, watch, terms)
explain("SHORT_FUEL_TRIM_1", profile)  # reading → dict (title, meaning, general_range, car_range, source)
analyse(csv_path, profile)          # drive → dict (overview, safety, findings, stalls, idle_by_lever, trims, series)
decode_raw("41 0C 1A F8")           # hex → dict (value, unit, steps, roles)
```

To mount the page in another server: send `GET /api/decode/*` to `decode.api.handle(path, query)`, which returns `(status, dict)`, and `GET /decode/*` to `decode.api.static(path)`, which returns `(bytes, content_type)` or `None`.

## Clearing codes: when and when not

Clearing **doesn't fix anything**: if the fault is still there, the code comes back. It erases the stored and pending codes, the freeze frame, and the self-test results (they restart as "not complete" until normal driving reruns them). On some cars it also resets learned values such as fuel trims and idle. Generic OBD reaches only the engine computer, not ABS or airbags, and on many cars not the gearbox.

- **Do:** after a repair, to see whether the fault returns. Write the code and freeze frame down first (the tool saves them for you: `<car>/obd/logs/*_codes-before-clear.json` and `*_codes-after-clear.json`).
- **Don't:** before diagnosing (it destroys the evidence); before an emissions test or a sale (incomplete self-tests show it); with a **flashing** check-engine light (severe misfire: stop driving).
- **The web dashboard is kept read-only for now** (owner's choice, 2026-11-20: the car has never shown a check-engine light, and the evidence should stay intact until a scan finds and records codes). Clearing is available only from the command line. The page's "In the car" panel says so. The hook for enabling it later, `api.register_live(run, current_car)` plus the POST route, exists but isn't wired into the dashboard; ask the owner before wiring it, even read-only.

## How far can trust go

- **Code titles** for generic codes are standard (SAE J2012). High confidence.
- **Hex formulas** are the standard SAE J1979 ones. High confidence. The tests check them against worked examples.
- **Causes, checks and normal ranges** are *general* for petrol cars. They are ranked by how common they are in general, not for this car. They are leads to check, never a diagnosis.
- **Analyser verdicts** use general thresholds (for example trims beyond ±10%, idle spread over 150 rpm). "Worth checking" means *look closer*, not *replace a part*.
- **What this doesn't do** (yet), compared with commercial apps: maker-specific codes and readings (Mitsubishi MUT), actuator or bidirectional tests (deliberately not done), mode 06 test results, and ABS/airbag/gearbox modules. These need maker-specific data that we won't guess.
