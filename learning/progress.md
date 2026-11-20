# Learning progress

Newest first.

## 2026-11-21: Why people get an ECU cloned

- Covered: what ECU cloning is; the main reason (a used replacement ECU won't start the car because it's paired to the donor car's keys); other reasons (cheaper than a new ECU plus dealer coding, keeping a tune, backups); the risks (wrong part number, bricking, theft and mileage-fraud misuse); why to prove the ECU is really dead first
- Also covered: remote locking vs immobiliser (separate systems), transponder keys, smart keys; how an immobiliser works (key chip, antenna ring, control unit, ECU handshake), fixed-code vs challenge-response, how thieves get around them (key cloning, relay attacks, CAN injection)
- Next: find out if our eK Wagon has an immobiliser and where it lives (key chip? warning light on the dash at key-on?); note the ECU part number from its label if it's ever accessed

## 2026-11-20: Reading the OBD port pins

- Covered: the standard 16-pin OBD layout (pin 1 top-left, face-on); what each pin is for (16 power, 4/5 ground, 7 K-line, 6/14 CAN); terminals vs empty cavities; why a fitted terminal hints at a wire but doesn't prove it
- Found: owner saw terminals at 1, 6, 7, 8, 10, 12, 13, 14, 16. Both K-line and CAN are possible. Grounds 4/5 were reported empty, which can't be right, so recheck. Details in `EK Wagon/notes.md`
- Next: recheck pins 4 and 5; pair the Bluetooth ELM327 with the Mac and run `scan.py` for the protocol line, which settles the question

## 2026-11-20: Retrofitting ADAS (Toyota Safety Sense) to an older car

- Covered: ADAS as a loop of sensors → computer → actuators; why the actuators (a brake unit that can brake by itself, EPS that takes steering commands, drive-by-wire, CAN messages) are the real barrier; three cases (same-generation trim upgrade = sometimes, expensive; older generation = not realistic; aftermarket warning-only = works on any car); calibration and phantom braking; openpilot needs factory ADAS hardware; insurance and liability. Notes: `learning/adas-retrofit.md`
- Also covered: retrofitting other features, ranked by "informs vs controls" and "stand-alone vs needs the car's computers": cameras, sensors and TPMS are easy; conventional cruise is moderate (drive-by-wire vs cable throttle; brake cancel must work); traction and stability control are hard (built on the ABS unit); ABS from scratch isn't practical; push-start kits that bypass the immobiliser and airbag work should be avoided
- Also covered: 360° surround-view cameras: factory vs aftermarket, fitting steps (mirror drilling, door cable routing, switched power, reverse/indicator signals, calibration mat), CVBS vs AHD screen compatibility, airbag-safe cable routing, stitching distortion
- Next: check whether the eK Wagon has electric or hydraulic power steering, ABS/traction control (warning lights at key-on), and a throttle cable or drive-by-wire (look at the throttle body)

## 2026-11-20: What makes a sport version different (Yaris vs GR Yaris, eK Wagon vs eK Sport)

- Covered: the spectrum from styling package to homologation special; what changes mechanically (engine/turbo/intercooler, cooling, gearbox, LSD, AWD, suspension design, brakes, body); GR Yaris as the extreme example; eK Sport as a mild one. Notes: `learning/sport-versions.md`
- Also covered: whether stock hardware survives tuning (safety margin, weakest link, turbo vs NA tuning, what fails first, brakes/tyres before power)
- Also covered: supporting mods for a remap (health checks first; clutch/gearbox, intercooler, fuel, breathing, cooling, internals; brakes and tyres first), and why the eK Wagon's gain would be tiny
- Also covered: cold air → denser air → more power; small economy effect via knock margin and timing; cold weather overall worse for economy; "cold air intake" kits. Notes in `learning/fuel-efficiency.md`
- Also covered (2026-11-21): friend's car turbo on a Yamaha YBR 125: turbo sizing and lag, oil feed, lean running, air-cooled heat limits, fire risk
- Next: read the grade off the ID plate to confirm whether ours is an M or MS (and confirm it isn't an eK Sport)

## 2026-11-20: Fuel efficiency (Picanto throttle-body claim, fuel quality, same cc / different economy)

- Covered: why a throttle body can't change fuelling (the ECU meters fuel; drive-by-wire); part-number supersession; octane is knock resistance, not energy (Pakistani RON 92 vs Japanese regular RON 89+); sulfur and cat/O2 sensor wear; the efficiency chain (engine thermal efficiency → gearbox → the car's needs); compression ratio, Atkinson, VVT, direct injection, idle-stop, mild hybrid; test cycles (10・15 / JC08 / WLTC) can't be compared directly. Notes: `learning/fuel-efficiency.md`
- Found: the eK Wagon's biggest built-in efficiency handicap is probably its 3-speed automatic (medium confidence), and that's design, not a fault. Fuel quality is a small factor
- Next: read the fuel-lid grade label; run the best-economy speed test (`EK Wagon/obd-project.md`); check fuel trims once the OBD adapter is connected

## 2026-11-20: Built the decoder and learning tools

- Covered: how a trouble code is put together (P/C/B/U, generic vs maker-specific, the area digit); stored, pending and permanent codes; freeze frames; the check-engine light and self-tests packed into four bytes; hex and how the adapter's bytes become readings (RPM = (256·A + B) / 4); CAN vs K-line headers; reading fuel trims by condition (the vacuum-leak pattern)
- Built: `tools/obd/decode/`, with a web page (Codes, Readings, Raw decoder, Analyse a drive, Learn, Glossary) and 9 lessons with quizzes. Added **Clear codes** (mode 04): what clearing erases (codes, freeze frame, self-test results, sometimes learned values), why it fixes nothing, and when it makes sense (after a repair, to see if the fault returns) New glossary terms: freeze frame, MIL, PID, hex, JOBD, pending/stored/permanent codes, bank/sensor numbering, narrowband vs wideband, EVAP, PCV, smoke test
- Next: once the adapter is connected, decode the first scan's protocol line (lesson "What OBD can and can't tell you"), then log a drive **with notes** (D, R, AC on) and run it through "Analyse a drive", especially a drive that includes the winter stall

## 2026-11-20: Does OBD data stream, or only answer when asked?

- Covered: OBD-II live data is **polling** (request/response): the ECU answers one question at a time and sends nothing on its own; the update rate is shared between all logged readings, which is why `tools/obd/log.py` reads a few "fast" readings every cycle and lets the rest take turns; the car's internal CAN broadcast is separate (needs a DBC, and only exists if the car's port carries CAN)
- Next: when `scan.py` runs on the car, note the protocol and how long one cycle takes, so we know the real update rate

## 2026-11-20: Guided tests (fan, idle control, charging and more), tools shared by all cars

- Covered: what a scan tool's **actuator test** is (the ECU is told to switch the fan, idle valve or injectors on) and why it needs the maker's own commands; Mode 08 as the only standard version; **readiness monitors** and **pending vs stored codes**; how to test the idle valve, fan, alternator, coolant sensor, thermostat, O2 sensor and throttle sensor *passively*, by adding the load yourself and measuring the response
- Built: `tools/obd/tests.py` with 9 guided tests, plus a pretend car (`--demo`) to practise with. The OBD tools now live in `tools/obd/` and work for any car; each car's numbers go in its `car.json`. Which test answers which eK Wagon question: `EK Wagon/obd-project.md`, "Guided tests"
- Next: try `tests.py fan --demo` to get used to it; then with the car: `monitors`, `tps`, `charging`; `warmup` and `idle-load` on the next cold morning

## 2026-11-20: What are DBC files?

- Covered: the CAN bus (the car's internal network); DBC files as the "dictionary" that decodes CAN messages; how listening to CAN differs from asking OBD-II questions; opendbc (comma.ai's collection, checked: no Mitsubishi files); why listening is safe but sending CAN messages isn't
- Found: probably not useful for the eK Wagon (medium confidence). There's no DBC for it, a 2007 kei car may have little or no CAN, and the port may only speak K-line. A cheap Bluetooth ELM327 also struggles to keep up with raw CAN traffic. Standard OBD PIDs already cover what the diagnosis needs
- Next: check the protocol line in `scan.py` output. If it says CAN (ISO 15765), DBC files could become a later side project; if it says ISO 9141 or KWP2000, drop the idea

## 2026-11-20: Planned the best-economy speed test

- Covered: what costs fuel at different speeds (rolling resistance, aerodynamic drag, engine losses in a lower gear); why the AC costs most per km at low speed; why extra people matter much more when accelerating than when cruising; estimating fuel from OBD without a MAF sensor (speed-density)
- Plan: steady-speed runs at 30–80 km/h, AC off vs on, 1 vs 5 people. In `EK Wagon/obd-project.md`, "Task: best-economy speed"
- Next: run `scan.py` to see which readings the car gives (MAF or fuel rate would make this easier); then session A (driver only, AC off and on)

## 2026-11-20: Can the transmission hurt fuel economy?

- Covered: torque converter slip and lock-up clutches; how a 3-speed automatic costs fuel by design; signs of a slipping gearbox (flare, rising RPM, slow engagement); ATF condition; how the throttle position sensor affects when the gearbox shifts
- Found: it's possible, but a faulty gearbox ranks below the idle and sensor suspects. The most plausible gearbox-related cause is the turned idle screw confusing the throttle sensor. Checks are in `EK Wagon/notes.md`
- Next: report any shift symptoms; log RPM at steady 40/60/80 km/h and the shift speeds; check the ATF on the dipstick

## 2026-11-20: Diagnosing the two eK Wagon problems

- Covered: how the ECU holds idle (ISC valve, idle relearn); why a stall can come from load at a stop; vacuum leaks, thermostat and coolant sensor; carburetor vs fuel injection; measuring economy without full fills
- Found: economy (~12 km/L light, ~8 km/L full + AC) is probably near normal for a 3AT kei car. The winter stall after 10–15 min, worse in reverse, points first at idle control. Plan is in `EK Wagon/obd-project.md`, "Diagnosis plan"
- Next: answer the open questions in `EK Wagon/notes.md`; start the fuel log; test the ELM327; log a cold winter start

## 2026-11-20: Transmissions and OBD (reviewed a ChatGPT discussion)

- Covered: AGS (automated manual) vs CVT vs our torque-converter automatic; what ECU, TCU and OBD-II are; why remapping a small NA engine for economy isn't worth the risk; fuel trims; how to detect the current gear from RPM ÷ speed
- Found: our eK Wagon is a torque-converter **automatic**, **3-speed (3AT)**, confirmed by the `P R N D 2 L` lever and no O/D OFF button, NA, 2WD, with a 16-pin OBD port. (First noted as a manual by mistake: the zigzag shift gate looks like an H.) Plan is in `EK Wagon/obd-project.md`
- Next: read the model code off the ID plate; test a cheap USB ELM327 adapter to see if the car speaks standard OBD-II; then step 3 of the learning path (transmissions: how a torque-converter automatic works)

## 2026-11-20: Repo set up

- Covered: what a kei car is, what a chassis code is, eK Wagon generations (see `EK Wagon/README.md`)
- Next: identify which eK Wagon generation we have, then step 1 of the learning path (how a car moves)
