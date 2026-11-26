# OBD fuel-economy project

Goal: log engine data, learn where fuel is wasted, and see how my driving affects when the **automatic gearbox** shifts. Read-only: no ECU remapping.

Started 2026-11-20 from a ChatGPT discussion, reviewed with Claude.

## Why no remap

- The factory map on a 657 cc NA engine is already tuned for economy; a remap might gain only a few percent.
- A bad map can cause knock (detonation), which damages pistons. That risk isn't worth it.
- No known public tooling reflashes this ECU.
- Changing the automatic's shift points is also a remap, with the same risks: on cars of this era the shift logic may sit in the engine ECU or in a separate transmission controller.
- On an automatic, **how hard you press the accelerator** decides when it upshifts. Gentle throttle means earlier upshifts and lower RPM, so driving behaviour is still the biggest lever.

## Setup

| Part | Choice | Approx. cost |
|------|--------|--------------|
| Computer | MacBook (macOS) | — |
| Adapter | **Bluetooth ELM327 (bought)**. Originally planned: USB ELM327 (FTDI or CH340 chip) | PKR 2,000–4,000 |
| Fallback adapter | USB K-line ("KKL") cable, if the car only speaks Mitsubishi's protocol | PKR 2,000–4,000 |
| Software | Python 3, `obd` (python-OBD), pandas, scikit-learn, Streamlit | Free |

macOS notes: USB adapters show up as `/dev/cu.usbserial-…`. Wi-Fi ELM327 adapters usually sit at `192.168.0.10:35000`. **Avoid BLE (Bluetooth Low Energy) adapters**: python-OBD can't use them on macOS.

Docker note (added 2026-11-20): the software will run in Docker containers where possible. Docker Desktop on Mac **can't pass USB devices into containers**, so:
- **Wi-Fi ELM327**: everything (logging, analysis, Streamlit dashboard) can run in Docker, because the container reaches the adapter over TCP at `192.168.0.10:35000`. The trade-off: while connected to the adapter's Wi-Fi, the laptop usually has no internet.
- **USB ELM327**: the logger has to run on the Mac in a project `.venv/`. Analysis and the dashboard can still run in Docker, reading the saved CSV logs.
- **Bluetooth ELM327 (what we have)**: Docker Desktop on Mac can't reach Bluetooth either, so **the logger runs on the Mac** (`.venv/`, already set up). Routing it through a host-side Bluetooth-to-TCP bridge into a container was considered and rejected: it still needs a host process and adds one more thing that can drop the connection mid-drive.
- **Dashboard (decided 2026-11-20): runs on the Mac too, not in Docker, and not Streamlit.** It has to read the Bluetooth adapter live, and it uses only Python's standard library plus python-OBD (already in `.venv/`), so nothing new is installed. Heavier offline analysis (pandas, scikit-learn) can still go in Docker later, reading the CSVs.

## Laptop setup (added 2026-11-20)

Bought: a standard **Bluetooth** ELM327 (confirmed by the owner 2026-11-20). It works with several Android OBD apps, so it is **probably Bluetooth Classic** (medium confidence: cheap Android-compatible ELM327s are almost always Classic). Confirm when pairing with the Mac: Classic asks for a PIN and creates a `/dev/cu.…` port; BLE does neither.

Evidence that Classic ports work on this Mac: macOS 15.8 already creates `/dev/cu.RONINEMINENCE` for a paired Bluetooth Classic headset, so this macOS version still makes serial ports for Classic devices.

Python environment: `.venv/` in the repo root (not committed), with `obd` 0.7.3 and pandas. Recreate with `python3 -m venv .venv && .venv/bin/pip install obd pandas`.

The tools are **shared by all cars** and live in `tools/obd/` at the repo root (moved there 2026-11-20). This car's settings for them (idle spec 850 rpm, lever `P R N D 2 L`, automatic, has AC) are in `car.json` in this folder. Logs and test reports are saved in `obd/logs/` in this folder. The tools are read-only: they never clear codes or write to the car. Only the dashboard reads the VIN, and only if the car supports it (many older Japanese cars don't), to check you picked the right car. It's shown masked and saved only if you click Save, in `private/car.json`, which git ignores.

**Decision 2026-11-20: the dashboard stays read-only. Clearing fault codes (mode 04) is not enabled.** The car has never shown a check-engine light, and clearing erases the freeze frame and resets the self-tests, so the evidence is lost. Revisit once a scan finds codes and they've been written down. The command-line clear in `tools/obd/decode/` exists but needs the owner's explicit OK each time.

| Script | What it does |
|--------|--------------|
| `tools/obd/scan.py` | One-off: protocol, voltage, check-engine status, stored codes, list of supported readings. Saves `obd/logs/scan_*.txt` |
| `tools/obd/log.py` | Logs **every live reading the car supports** to `obd/logs/*.csv` until Ctrl+C (see "What gets logged" below). Type a note + Enter to mark moments ("D", "R", "AC on"). Flags stalls automatically. `--basic` logs only the core readings; `--only RPM,O2_B1S1` logs just those, as fast as possible |
| `tools/obd/tests.py` | **Guided tests** (fan, idle control, charging, warm-up, O2, throttle sensor, fuel cut, gearbox, self-tests and codes). See "Guided tests" below. Saves `obd/logs/tests/` |
| `tools/obd/dashboard/` | Browser app for all cars: garage (add cars, registration kept private), live cluster with mark buttons, and session history with charts and replay. Live sessions save the same full log as `log.py`. Start: `.venv/bin/python tools/obd/dashboard/server.py` → http://127.0.0.1:8050 |

All of them take `--car "EK Wagon"`, which can be left out while this is the only car with a `car.json`.

### What gets logged (added 2026-11-20)

An old car answers only a few requests per second, so asking for everything every time would make RPM and speed update too slowly. The logger works in tiers:

| Tier | Readings | How often |
|------|----------|-----------|
| Every cycle | RPM, speed, throttle, intake pressure (MAP); airflow (MAF) and fuel rate if the car has them | every cycle, about once a second or faster |
| Taking turns | coolant temp, fuel trims, O2 sensor, timing, engine load, intake air temp, voltage, fuel status (open/closed loop) | one per cycle, each every ~10 s |
| Everything else the car supports | e.g. rear O2 sensor, barometric pressure, fuel level, run time: whatever the scan lists | one every 2nd cycle |
| Start and end only | check-engine status, distance and warm-ups since codes were cleared, OBD standard, O2 sensor layout | written to `<log>.info.txt` |

The `.info.txt` file next to each CSV also records the protocol and how often each reading was actually updated on that drive. Which readings exist depends on the car; nothing beyond the list from `scan.py` can appear. Not logged: the VIN (private) and anything that writes to the car.

What the extra readings could tell us, if the car supports them:
- **Rear O2 sensor** (`O2_B1S2`): a steady reading means the catalytic converter is working; one that switches like the front sensor means the catalyst is worn.
- **Barometric pressure**: lets us correct the fuel estimate for weather and altitude.
- **Distance since codes cleared** (start vs end): the car's own count of km driven, to check against the odometer.
- **Fuel status**: marks where the engine is in open loop or fuel cut, so those rows can be left out of the economy estimate.

Run from the repo root, e.g. `.venv/bin/python tools/obd/scan.py --car "EK Wagon" --port /dev/cu.OBDII-SPPDev`.

Connecting the adapter to the Mac:
- **Bluetooth Classic:** pair it in System Settings → Bluetooth (PIN usually `1234` or `0000`). A port like `/dev/cu.OBDII-SPPDev` should appear. Not guaranteed on recent macOS; if no port appears, try another route.
- **Wi-Fi:** join the adapter's Wi-Fi network, then use `--port socket://192.168.0.10:35000`. The Mac loses internet while joined.
- **BLE (Bluetooth Low Energy):** won't work with python-OBD on macOS. A USB ELM327 cable is the fallback.

**Windows laptop (added 2026-11-26).** The tools find the adapter's port on Windows too (`COM3`, `COM4`…), not only on the Mac.
- Pair: Settings → Bluetooth & devices → Add device → Bluetooth, ignition ON, PIN `1234` or `0000`.
- Windows makes **two** COM ports for a Bluetooth Classic adapter: *outgoing* (the one that reaches the adapter) and *incoming*. The tools skip the incoming one by themselves. To check by hand: Control Panel → Devices and Printers → the adapter → Properties → Hardware (or More Bluetooth settings → COM Ports), and use the **Outgoing** port.
- If pairing works but **no COM port appears**, the adapter is probably BLE. python-OBD can't use BLE adapters on Windows either.
- Setup and scan, from the repo folder in PowerShell:
  ```
  py -m venv .venv
  .venv\Scripts\pip install obd pandas
  .venv\Scripts\python tools\obd\scan.py --car "EK Wagon"
  ```
  Add `--port COM4` (your outgoing port) if it can't pick one. Everywhere these notes say `.venv/bin/python`, use `.venv\Scripts\python` on Windows.
- Close any phone OBD app first: the adapter talks to one device at a time.

**Safety:** never run the engine in a closed garage (carbon monoxide). The driver doesn't touch the laptop while moving: start the log parked, and let a passenger add notes.

## Steps


1. **Protocol test.** *Update 2026-11-20: an OBD phone app already reads RPM, so the car gives at least some standard live data. Still to note: the protocol and the full PID list.* Plug in the ELM327, ignition ON, run a connection test. If it connects, note the protocol and which PIDs (data items) are supported. If it doesn't, try the K-line route (harder: needs reverse-engineering Mitsubishi's protocol).
2. **Logging.** RPM, speed, throttle, coolant temp, engine load, MAP, short- and long-term fuel trims, timing.
3. **Baseline fuel economy.** Three full tank-to-tank fills: km ÷ litres. This is the ground truth; OBD fuel estimates are only approximate (this engine likely measures intake pressure with a MAP sensor rather than airflow with a MAF sensor).
4. **Gear detection.** RPM ÷ speed is roughly fixed per gear, so cluster the readings (k-means, 3 clusters for our 3AT) to find the current gear. On an automatic the torque converter slips, so the clusters will be blurrier than on a manual.
5. **Shift-behaviour analysis.** Find the speed and RPM at which each upshift happens, and how that changes with throttle. That shows the throttle habit that gets the car into top gear soonest. Also flag long idles (an automatic in D at a light still burns fuel).
6. **Compare.** Change one driving habit at a time and re-measure tank-to-tank.

## What a 3-speed automatic means for fuel economy

- With only 3 gears, top gear has to cover everything from about 50 km/h to top speed, so the engine revs high on the highway. Expect the best economy at a steady 60–80 km/h; above that, fuel use rises quickly. The logs will show where the sweet spot really is.
- Gentle throttle gets the car into 3rd sooner. Pressing hard makes it hold lower gears longer, or kick down (drop a gear).

## Official vs real-world fuel economy

Japan's official 10・15 mode figures for our car (DBA-H82W, 2WD, 3AT, sold 2006.09–2008.08), from [Cars Japan](https://cars-japan.net/fuel/yea00400122007.html):

| Grade | 10・15 mode |
|-------|-------------|
| M | 19.4 km/L |
| MS | 18.4 km/L |
| *For comparison:* G / GS 4AT | 19.0 km/L |
| *For comparison:* M 5MT | 21.5 km/L |

10・15 mode is a gentle, low-speed lab test with no AC, so real driving usually comes in well below it. A common rule of thumb is about 70–80% of the 10・15 figure; this is an estimate, not a measured value. For an older car in hot weather with AC and city traffic, expect roughly **12–15 km/L**. Our own tank-to-tank baseline is the real number to beat.

## Diagnosis plan (added 2026-11-20)

The project now has a second goal: find the cause of the winter stalling and check whether the economy is really low. See `notes.md`, "Known issues".

### Measuring economy without full fills

Full fills aren't needed if **every** litre is recorded:

1. Each time you buy fuel, write down the date, odometer, and litres (from the receipt or pump).
2. After 5–10 fill-ups: total km driven ÷ total litres bought.

The fuel left in the tank at the start and at the end is the only error. Over 1,000+ km it becomes small. Keep "light load" and "5 people + AC" weeks separate if you can.

### Stalling: what to log

Log a **cold start** on a winter morning: idle 2 min, drive 15 min, then do stops in D, in R, and in N, with AC off and then on.

| Reading | What it tells us | What we'd expect if healthy |
|---------|------------------|------------------------------|
| RPM | How far the idle drops before the stall | Dips about 50–100 rpm when shifting into gear, then recovers |
| Coolant temp | Thermostat and temperature sensor | Rises smoothly to ~80–95 °C and stays there |
| Short/long-term fuel trims | Vacuum leak (lean) or rich running | Within about ±10% |
| MAP (intake pressure) | Engine load and vacuum leaks | Steady at idle; jumps when the gearbox engages |
| Throttle position | Whether the ECU sees the throttle as fully closed | Same low value every time you lift off |
| Ignition timing | ECU propping up the idle with spark | Some movement at idle is normal |
| Battery voltage (`ATRV` command) | Charging under winter load | ~13.8–14.5 V with the engine running |
| O2 sensor voltage | Sensor health (affects economy) | Switching quickly between ~0.1 and ~0.9 V when warm |

The ISC motor position is **not** a standard OBD reading. If the car only speaks Mitsubishi's protocol, we may not see it at all.

### Idle test, no scanner needed

Needs a rev counter, or a phone app that reads RPM from engine sound. Winter morning, AC off, lights and blower off unless noted. Foot **firmly** on the brake whenever in gear, handbrake on.

| When | Condition | RPM |
|------|-----------|-----|
| Just after cold start | P | |
| When the blue cold light goes off | P | |
| After 15 min (warm) | P | |
| Warm | D, foot on brake | |
| Warm | R, foot on brake | |
| Warm | P, AC on | |
| Warm | P, headlights + blower + rear demister on | |

Healthy (approximate): warm idle near the 850 rpm spec. A drop of about 50–150 rpm when shifting into D or R, recovering within a second or two. If the RPM drops a lot and keeps sagging, the ECU can't add enough idle air, which points at the ISC valve or the base idle setting.

### Checks that need no scanner

- Temperature gauge and heater in winter: a thermostat stuck open shows as a cold-reading gauge and a weak heater.
- Listen around the intake for hissing with a cold engine at idle.
- Battery voltage with a cheap multimeter: engine off ~12.6 V, running ~14 V.
- Engine mounts: with a helper holding the brake firmly, shift between D and R and watch the engine. Big rocking means worn mounts. **Safety: someone must be in the driver's seat with the brake on, and nobody stands in front of or behind the car.**

## Guided tests (added 2026-11-20)

`tools/obd/tests.py` walks you through a test one step at a time, watches the readings, and gives a verdict at the end. The report (`.md`) and raw readings (`.csv`) go in `obd/logs/tests/`. The tests work for any petrol car; this car's numbers come from `car.json`.

```sh
.venv/bin/python tools/obd/tests.py --list            # what's available
.venv/bin/python tools/obd/tests.py fan --demo        # try one with a pretend car first
.venv/bin/python tools/obd/tests.py idle-load --port /dev/cu.OBDII-SPPDev
```

**These are not "actuator tests".** A scan tool's actuator test tells the ECU to switch something on: run the fan, step the idle valve, pulse an injector. Those are **maker-specific commands**. Standard OBD-II has only Mode 08 for this, which petrol cars almost never support (the `monitors` test checks). Sending guessed commands could do something unexpected, so our tools send none. Instead, **you** create the condition (shift into D, switch the AC on, let the engine warm until the fan starts) and the test measures how the engine responds. For a fault in the idle valve or the fan, this passive version catches most of what an actuator test would.

| Test | What it answers for this car | Links to |
|------|------------------------------|----------|
| `monitors` | Does the check-engine bulb work? Any stored or **pending** codes? Self-tests finished? Does the ECU offer Mode 08? | "Check-engine light: never seen on" |
| `tps` | Closed-throttle value with the engine off, a smooth sweep, and a return to the same value | **Do before any work on the idle screw**: record the closed value |
| `charging` | Battery at rest, cranking dip, alternator output at idle with winter loads | Suspect 5 (alternator) |
| `warmup` | Cold coolant vs intake-air temperature, cold fast idle, warm-up curve, where it settles | Suspect 3 (coolant sensor / thermostat). Do on a **winter morning** after a night parked; the stall often comes at 10–15 min, so this test may catch one |
| `idle-load` | How far the idle dips, and how fast it recovers, in D, R, with AC, with lights + blower + demister | **Suspect 1 (idle control)**: the main test for the stalling |
| `fan` | Temperature at which the radiator fan switches on, and whether it pulls the temperature back | Cooling health. Also: does a fan switching on at idle tip a weak idle into a stall? (Low-medium likelihood, cheap to rule out) |
| `o2` | Does the 19-year-old front O2 sensor still swing rich/lean? | Economy |
| `fuelcut` | Does the ECU cut fuel when coasting? | "Possible link: deceleration fuel cut" in `notes.md` |
| `gearbox` | RPM steady at steady 40/60/80 km/h? RPM ÷ speed per gear | "Could the transmission be causing the poor economy?" |

**Suggested order:** `monitors` → `tps` → `charging` (all short, parked) → `warmup` (next cold morning) → `idle-load` (straight after warm-up) → `fan` → `o2`. Then `fuelcut` and `gearbox` on a quiet road with a passenger.

Limits to keep in mind:
- An ELM327 on an older car gives only a few readings a second, so a brief RPM dip of half a second can be missed. The tests show the reading rate and say when it was too slow to judge.
- Most limits are **general guidelines** for petrol cars, not this car's spec, and each result says which. "Worth checking" means look closer, not replace a part.
- **Real actuator tests for this car** would need Mitsubishi's own diagnostic tool (MUT-III), or a scan tool that lists this exact model for "active" or "bidirectional" tests. Coverage of a 2007 JDM kei car is **UNVERIFIED**. Ask a Mitsubishi specialist before buying anything.

## Task: best-economy speed, with and without AC, by number of people (added 2026-11-20)

**Goal:** find the steady speed that gives the best km/L, and how that changes with **AC off vs on** and with **1, 3 or 5 people** in the car. Not started yet.

*Assumption:* "different persons" means how many people are in the car (the load). If it means different **drivers**, that's a separate test (see the end of this section), because at a steady speed the driver barely matters.

### What to expect (theory, to check against our data)

Medium-low confidence until we have logs. Physics says:

- **Two forces to push against.** **Rolling resistance** (tyres flexing) is roughly the same at any speed and grows with weight. **Aerodynamic drag** grows with the *square* of speed: 80 km/h has about 1.8× the drag of 60 km/h. A tall, boxy kei car has a lot of drag for its size.
- **The engine's own losses.** Friction and pumping losses per km are higher in a lower gear, because the engine turns more times for each km. So the best speed is usually **the lowest speed at which the car sits in top gear (3rd)**, before drag takes over. For our 3AT, a guess is **about 50–70 km/h**. Where exactly depends on when 3rd engages and whether the torque converter locks up (UNVERIFIED for this gearbox).
- **AC.** The compressor takes a roughly fixed amount of power whatever the speed. The slower you drive, the longer each km takes, so **the AC costs the most per km at low speed**. Expect the AC to hurt most in town, and the best speed to move slightly *higher* with AC on. AC load also depends on outside temperature, so a winter AC test will understate the summer penalty.
- **People.** At a **steady** speed on the flat, extra weight only adds rolling resistance, so the effect should be **small** (likely a few percent). Weight costs much more when **accelerating and climbing**, and it makes the automatic hold lower gears and kick down more often. So most of the drop from ~12 to ~8 km/L with 5 people + AC is probably from stop-start driving and the AC, not from cruising. The steady-speed test may show only a small gap; if so, that's a real finding, not a failed test. An acceleration test (below) covers the rest.

### How we measure fuel at each speed

Fill-ups can't separate one speed from another, so this needs OBD.

1. **Best case:** the car reports **fuel rate** (`FUEL_RATE`) or **airflow** (`MAF`). The logger asks for both every cycle and skips them if unsupported. Unlikely on a 2007 kei car (UNVERIFIED); check the `scan.py` output.
2. **Likely case: estimate fuel from intake pressure (the "speed-density" method).** From RPM, MAP, intake air temperature and fuel trims, work out how much air the engine pulls in, then divide by the air-to-fuel ratio (14.7 : 1 when warm and cruising). The engine's "breathing efficiency" (volumetric efficiency, VE) isn't known, so the **absolute** km/L will be off. The **ranking** of speeds should still hold, since VE changes fairly little across cruising RPM. Then scale the numbers with one factor taken from the fill-up log (see "Measuring economy without full fills").
3. Ignore rows where the engine is in open loop (cold, or heavy throttle) or in deceleration fuel cut; the simple estimate is wrong there.

### Test protocol

**Before each session**
- Engine fully warm: cold light off, then at least 10 more minutes of driving.
- Tyre pressures set cold to the door-pillar label. Windows closed for every run.
- Write down: date, outside temperature, fuel level, how many people (and rough total weight), AC settings.
- AC: always the same setting (e.g. coldest, same fan speed, recirculation on). Write down what you use.

**The road:** flat, straight, and quiet, where every test speed is legal and safe. Run each speed **in both directions** and average, which cancels out slope and wind. Avoid roads where driving 30–40 km/h would hold up fast traffic.

**Each run**
- Speeds: 30, 40, 50, 60, 70, 80 km/h (90 only if legal and safe).
- Hold each speed steadily for at least 60 s once settled, with a light, steady foot.
- The passenger types notes into `log.py`: `60 start`, `60 end`, `AC on`, `AC off`.
- Start the log with a label per condition, e.g. `--label econ-1p-acoff`.

**Sessions** (all combinations is too many for one day; do each pair of AC off/on on the same day, so the temperature matches):

| Session | People | AC | Status |
|---------|--------|----|--------|
| A | 1 (driver only) | off, then on | not done |
| B | 5 | off, then on | not done |
| C (optional) | 3 | off, then on | not done |
| D (acceleration) | 1 and 5 | off and on | not done: from a stop to 60 km/h gently, same spot, 3 times each |

**Safety**
- The driver only drives. A passenger handles the laptop, or log parked.
- Keep to speed limits and normal traffic flow; abandon a run rather than hold a slow speed with traffic building up behind.
- With 5 people the car brakes and steers more heavily: leave bigger gaps. Never carry more people than there are seats.
- **The car stalls at stops when warm (winter).** A stalled engine loses brake servo assist after a press or two, and steering assist if it has power steering, so the pedal and wheel get much heavier. Choose a route with few junctions, and be ready to hold the brake firmly and restart in P or N.
- Stop the test if the red (hot) light comes on, or if you smell fuel or see smoke.

### Analysis (to build)

A script, `obd/economy.py`, run in Docker like the other analysis. It will:
- split each log at the notes, and keep only steady stretches (speed within about ±2 km/h);
- estimate fuel use per hour, then km/L = speed ÷ litres per hour;
- check the gear from RPM ÷ speed, so we can see where 3rd engages;
- plot km/L against speed, one line per AC × people combination.

### Results

Fill in after the test. km/L numbers are OBD estimates scaled by the fill-up log.

| Speed (km/h) | RPM | 1 person, AC off | 1 person, AC on | 5 people, AC off | 5 people, AC on |
|--------------|-----|------------------|-----------------|------------------|-----------------|
| 30 | | | | | |
| 40 | | | | | |
| 50 | | | | | |
| 60 | | | | | |
| 70 | | | | | |
| 80 | | | | | |

**Caveat:** the current faults (the turned idle screw, a possibly worn O2 sensor) may shift the whole curve. Repeat the test after any fix.

### If "different persons" means different drivers

At a steady speed, the driver barely matters. Drivers differ in how they **accelerate, brake and anticipate traffic**. To compare them: each driver drives the **same route** at the same time of day with the same load and AC setting, with OBD logging. Compare total estimated fuel, and the number of hard accelerations (throttle above ~60%) and kick-downs.
