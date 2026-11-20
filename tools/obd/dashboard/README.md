# OBD dashboard

A browser app for every car in this repo: a garage, a live instrument cluster, and the history of every saved session.

```sh
.venv/bin/python tools/obd/dashboard/server.py      # opens http://127.0.0.1:8050
.venv/bin/python tools/obd/dashboard/server.py --demo "EK Wagon"   # start with simulated data
```

Everything else is done from the page.

| Screen | What it does |
|--------|--------------|
| **Garage** | Your cars. **Add car** copies `_template/` into a new folder and writes its `car.json` |
| **Car** | Details (unverified specs are flagged; hover a spec to see its source), totals, and the session history table |
| **Session** | One saved log: key numbers, stacked charts of any reading with marks, the `.info.txt` details, **Replay** (1×/4×/16×), **Download CSV** |
| **Live** | Rev dial, speed, coolant, battery, fuel trims, O2, trend chart, alerts, and every other reading the car reports. A passenger taps marks (lever position, AC, lights, "Stalled", or a note); they go into the log |

Live sessions use the same reading plan as `tools/obd/log.py` (`common.ReadingPlan`) and save to `<Car>/obd/logs/`: the CSV, an `.info.txt`, and a `.session.json` (label, odometer, protocol).

## Where data lives

| File | Contents | Committed? |
|------|----------|-----------|
| `<Car>/car.json` | Public profile: make, model, idle spec, lever, `unverified`, `sources` | Yes |
| `<Car>/private/car.json` | Registration number, VIN | **No** (`private/` is gitignored) |
| `<Car>/obd/logs/` | Session logs | Yes |

On connect, the dashboard asks the car for its fuel type, its OBD standard and, if supported, its VIN. The VIN is used to warn when you've picked the wrong car. The page only ever shows it masked, and it's saved only if you click **Save VIN**.

## Design notes

- Runs on the Mac, not in Docker: the adapter is Bluetooth, which Docker Desktop on macOS can't reach. Standard library only, plus python-OBD from `.venv/`.
- Listens on `127.0.0.1` only. It rejects requests whose `Host` isn't localhost (DNS-rebinding guard) and writes that aren't JSON (cross-site guard).
- Read-only towards the car. One session at a time (one adapter).
- Styling: dark instrument-cluster look, hairlines, thin tabular numerals, one ice-blue accent. Status colours appear only when something needs attention. No web fonts or CDNs, so it works offline in the car.
