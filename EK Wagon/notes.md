# Notes

## Known issues

### 1. Fuel economy feels low (reported 2026-11-20)

- About **12 km/L** with 1–2 people and AC used briefly. About **8 km/L** with 5 people and AC on (owner's estimate).
- Measured roughly: litres bought vs km driven, without full fills. Treat these numbers as ±15% until we measure properly (see `obd-project.md`, "Measuring economy without full fills").
- Mechanic work already done (dates unknown): spark plugs, throttle body ("carburetor") cleaned, catalytic converter cleaned, fuel pump cleaned, general cleaning.
- **Task (added 2026-11-20):** find the speed with the best km/L, with AC off and on, and with 1 vs 5 people. Plan and results table: `obd-project.md`, "Task: best-economy speed".
- **First assessment (medium confidence):** 12 km/L is within the expected real-world range for this car (12–15 km/L, see `obd-project.md`). 8 km/L with 5 people and AC is heavy but plausible for a 50 PS engine with a 3-speed automatic. There may not be a big fault here, but problem 2 (and the raised idle used to work around it) can cost some fuel.
- **Fuel quality, Japan vs Pakistan (considered 2026-11-20):** probably a small factor (a few %), not the main reason real economy is below the official 18–19 km/L. On paper, Pakistani RON 92 is higher octane than Japanese regular (RON 89+), and petrol's energy per litre barely varies between grades. What could matter: bad or adulterated fuel from one station (knocking, ECU pulls timing; stick to busy branded stations) and higher-sulfur fuel slowly wearing the cat and O2 sensors (Pakistan's sulfur levels UNVERIFIED). The bigger gaps are the optimistic 10・15 mode test, heat, AC, traffic, and the car's age.
- [ ] Read the fuel lid / owner's manual for the required grade (expected: regular, レギュラー, **UNVERIFIED**). If it says regular, premium/high-octane petrol adds cost but no economy.
- **CVT swap considered (2026-11-20): not recommended.** The engine ECU, the gearbox's own computer, the mounts, the drive shafts and the shifter all have to match, and I'm not aware of a factory CVT for this engine (UNVERIFIED). Likely cost is more than the car is worth, a used CVT has unknown health, and the gain is maybe 10–20% (medium confidence). If economy matters that much, selling and buying a CVT kei car is the realistic route.

### 2. Stalls at stops after warm-up, in winter (for about 3 years)

- Pattern: winter only. Start the car, drive 10–15 min, come to a stop, and the engine dies. It shakes badly as it dies. **Worse in reverse.**
- Workarounds: hold the accelerator while shifting gear to keep RPM up, or raise the idle with the throttle screw (which makes economy worse).
- Idle now: **950 rpm** with the screw at its "0" position. Spec on the car's label: **850 rpm**. *Need to note the conditions: warm engine? AC off? in N/P?*
- **Leading suspects** (see "Diagnosis plan" in `obd-project.md`):
  1. Idle speed control (ISC) motor dirty or sticking, or the ECU's learned idle is off after the throttle body was cleaned and the screw adjusted. The ECU can't add enough air when the gearbox loads the engine.
  2. Vacuum leak: a cracked hose that opens up in the cold.
  3. Coolant temperature sensor or thermostat giving the ECU the wrong temperature. This would also explain poor economy and the winter-only pattern.
  4. Weak battery or charging: winter adds load (lights, heater blower, demister).
  5. Worn engine mounts: these don't cause stalling, but would explain why it shakes so hard, and worst in reverse.

### Owner's answers (2026-11-20)

- Petrol only, no CNG/LPG.
- Check-engine light: never seen on. *Confirm the bulb lights for a second at key-on, otherwise "no light" tells us nothing.*
- Stalls much less in P or N than in D or R → the problem is **catching load at idle**.
- Dash has only a cold (blue) / hot (red) light, no gauge. The cold light goes off after 5–10 min of driving. The stalling starts at about 10–15 min, around the time the ECU drops from cold "fast idle" to normal idle. Thermostat stuck open now looks less likely, but not ruled out (the cold light goes off at a fairly low temperature).
- The 950 rpm was measured **just after starting** (cold), in P, AC off. Not a warm idle reading yet.
- **The owner turned the throttle-body screw.** Its factory position is unknown.
- O2 sensor: original (about 19 years old). It was **ultrasonically cleaned** along with the fuel injectors. Cleaning can't restore a worn sensor's ceramic element and can even harm it, so its health is unknown: test with OBD (`log.py --only RPM,O2_B1S1`, warm engine held at ~2,500 rpm in P).
- Injectors removed for cleaning → if old O-rings were refitted, they can leak air (a vacuum leak, which fits the stalling) or fuel. *Ask the mechanic; smell for petrol.*
- Battery: replaced; the stalling continued with the new battery → battery ruled out. Alternator not yet checked.

### Current ranking of causes (2026-11-20)

1. **Idle control:** ISC valve or its air passage dirty or sticking (often missed in a throttle-body clean), plus the base idle thrown off by the screw. *Most likely.*
2. **Vacuum leak:** check with fuel trims.
3. **Coolant temperature sensor** (the ECU's own sensor, not the dash light) reading wrong: check with OBD.
4. **Engine mounts:** explain the hard shaking, not the stalling.
5. **Alternator:** cheap voltage check.

Separate from the stalling: the **original O2 sensor** is a likely contributor to the economy problem.

### Are the two issues linked? (2026-11-20)

Probably **partly**. Medium confidence until we have logs.

- **Certain link: the workaround.** A raised idle screw and holding the accelerator at stops burn extra fuel all the time.
- **Possible link: deceleration fuel cut.** The ECU stops injecting fuel while coasting in gear, but only if the throttle position sensor says "fully closed". If the turned screw stops the sensor reading closed, the car burns fuel on every slow-down and downhill. *Test:* coast from ~50 km/h in gear with your foot off; O2 voltage should fall to near 0 V and fuel status should show fuel cut.
- **Possible shared causes:** a coolant temperature sensor reading too cold (extra fuel plus wrong idle); a vacuum leak (unsteady idle plus wrong fuelling).
- **Probably separate:** the old O2 sensor (mostly economy); a dirty ISC valve (mostly stalling).
- **Not a fault:** much of the drop to ~8 km/L with 5 people and AC is just physics for a 50 PS engine with 3 gears.
- *Question:* was economy better before the stalling started ~3 years ago, or before the screw was turned?

### Could the transmission be causing the poor economy? (2026-11-20)

Yes, it's possible, but a **faulty** gearbox is not the leading suspect. Medium-low confidence until we have RPM-vs-speed logs.

- **By design (not a fault, biggest effect):** with only 3 gears the engine revs high above ~60 km/h. A torque converter also slips, so some engine work turns into heat in the fluid. Whether this 3AT has a **lock-up clutch** (which removes the slip at cruise) is **UNVERIFIED**; many older kei 3ATs don't have one.
- **Possible faults, ranked:**
  1. **TPS misreading because the idle screw was turned.** Automatics use throttle position to decide when to shift. If the sensor reads "more throttle" than real, the car may shift later and rev higher, and lose deceleration fuel cut. This links to problem 2.
  2. **Worn or old fluid (ATF), or clutches slipping.** No record of an ATF change in ~19 years. Signs: RPM flares up during shifts, RPM rises without the car speeding up, slow engagement into D/R, burnt smell.
  3. **Not reaching 3rd, or stuck in limp mode.** Would be obvious: very high RPM at 60–80 km/h.
  4. **Lock-up not engaging** (only if it has lock-up): RPM higher than it should be at a steady cruise.
- **Against a gearbox fault:** the owner hasn't reported flares, harsh or late shifts, or slipping (*ask*). A slipping automatic almost always shows these before it hurts economy much. And 12 km/L already sits inside the expected 12–15 km/L.
- **Other drivetrain drag to rule out:** dragging brakes (a hot wheel after a drive) and low tyre pressures waste fuel the same way and are quicker to check.
- **Lock-up and the stalling:** a lock-up clutch stuck engaged can stall an automatic at a stop. But it is unlikely here, because the stall is **worst in reverse**, and lock-up isn't used in reverse. Ranked low.

**Checks, cheapest first:**
- [ ] Ask: any RPM flares during shifts, slipping, delay when selecting D or R, or harsh shifts?
- [ ] OBD app: on a flat road with light throttle, note the speed of the 1→2 and 2→3 shifts. Then hold a steady 40, 60 and 80 km/h and note the RPM. In top gear, RPM ÷ speed should stay constant. If RPM drifts up and down at a steady speed, the gearbox is slipping.
- [ ] Watch the RPM during each shift: it should drop cleanly, not jump up first.
- [ ] ATF level and condition on the dipstick (if it has one), using the procedure in the owner's manual. Note the colour (red/pink is good; dark brown or black is worn) and smell (burnt is bad). **Don't top up until the fluid grade is verified**; the wrong ATF can damage the gearbox.
- [ ] After a drive, feel each wheel hub carefully for one much hotter than the others (dragging brake). Check tyre pressures against the door-pillar label.

### Still to answer

- [x] Heater: rarely used, so no clue from it (2026-11-20). OBD coolant temperature will answer the thermostat question instead.
- [x] The 950 rpm was read with an **OBD phone app** (2026-11-20), so the port gives live data.
- [ ] Which app and adapter? Which protocol does the app report, and which readings (PIDs) does it list?
- [ ] Warm idle test (see `obd-project.md`, "Idle test, no scanner needed")
- [ ] Photo of the throttle body, the screw, and where the accelerator cable attaches. Mark the screw's current position with a paint pen.

**Decision (2026-11-20): don't adjust the idle screw yet.** Factory position unknown; the throttle sensor may be set relative to it; turning it down in winter could make the stalling worse. First collect: warm idle RPM in P/N/D/R (AC off/on), the throttle sensor reading at rest from the OBD app, coolant temperature, the coast fuel-cut test, and accelerator cable slack. Then reset it with the service-manual procedure for the 3G83 (**UNVERIFIED** which one, find it first), or have a Mitsubishi-experienced mechanic do it.

## Questions to figure out

- [ ] Read the model code off the vehicle ID plate (engine bay / door pillar). Expecting H82W → 2nd gen, 3G83 engine.
- [x] Lever positions: `P R N D 2 L` (2026-11-20), so likely 3-speed.
- [x] O/D OFF button: none (2026-11-20). **3AT confirmed.**
- [ ] M or MS grade? (MS is the better-equipped grade; official economy 18.4 vs 19.4 km/L.) Check the badge or auction sheet.
- [ ] Note the RPM at a steady 80 and 100 km/h (a 3AT revs high on the highway).
- [~] Does the 16-pin diagnostic port speak **standard OBD-II**? **Partly answered 2026-11-20:** an OBD phone app reads RPM. Still need the protocol name and the list of supported readings.
- [~] **Look at the OBD port pins (reminder added 2026-11-20).** *Mostly answered, see "Owner's check" below; pins 4 and 5 need a second look.* Ignition OFF, torch, photo straight onto the socket face. Only note which pin positions have a metal contact; don't probe or bridge pins. Standard layout (SAE J1962): 7 = K-line, 15 = L-line, 6 + 14 = CAN, 2 (+10) = J1850 (US cars, unlikely here), 4 + 5 = ground, 16 = battery +12 V. A missing pin rules that wire out; a present pin doesn't prove it's used (some sockets are fully populated), so confirm with the protocol line from `scan.py`. Result decides whether CAN/DBC is worth pursuing (CAN only) or K-line tools are the route. Save the photo in `photos/` and record the answer under "Things learned".
  - **Attempt 1 (2026-11-20, `photos/2026-11-20_obd-port_attempt1.jpg`): inconclusive.** The camera focused on the dash trim, so the socket is blurred. At 100% zoom, the cavities show beige shapes but no clear metal shine, so I can't tell terminals from dust or plastic. Weak hint only: top-row positions 6–8 look brighter than 1–5. Don't draw conclusions from it. Retake: tap to focus on the socket, shoot from ~15–20 cm, torch held at an angle (not head-on, to avoid glare), and take one shot per row. Brushing off dust first with a dry soft brush (ignition OFF) will help.
  - **Owner's check by eye (2026-11-20).** Face-on view, pin 1 top-left. ● = metal terminal seen, ○ = empty:

    | Row | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
    |-----|---|---|---|---|---|---|---|---|
    | Top (pins 1–8) | ● | ○ | ○ | ○ | ○ | ● | ● | ● |

    | Row | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 |
    |-----|---|----|----|----|----|----|----|----|
    | Bottom (pins 9–16) | ○ | ● | ○ | ● | ● | ● | ○ | ● |

    What it means (taking the report at face value):
    - **16 (battery +12 V): present.** As expected; it's what powers the adapter.
    - **7 (K-line): present.** K-line diagnostics are possible.
    - **6 + 14 (CAN high + low): both present.** CAN is possible too. A fitted terminal doesn't prove it's wired, but finding both halves of the pair is a stronger hint than one.
    - **15 (L-line): empty.** Fine; L-line is optional for K-line protocols.
    - **2 (J1850): empty.** As expected for a Japanese car.
    - **1, 8, 10, 12, 13: manufacturer-defined.** The standard leaves these to the maker. Mitsubishi may use them for its own tools or other modules (ABS, airbag, immobilizer). **UNVERIFIED**: needs a wiring diagram for this model code.
    - **⚠ 4 + 5 (grounds) reported empty. This doesn't add up.** Every OBD-II port needs a ground, and the adapter can't power up without one, yet it works with Android apps. Most likely the terminals at 4/5 are there but were missed (they sit in the middle of the top row, the hardest spot to light). **Recheck positions 4 and 5.**
      - **Recheck (2026-11-20): owner confirms 4 and 5 have no terminals.** The contradiction is still **unresolved**. A standard ELM327 takes ground only from pin 4 and/or 5, so if the adapter really powers up in *this* car, there must be a ground connection there that we can't see (e.g. a terminal sitting deep in the cavity). Possible explanations, not ranked until tested:
        1. Terminals at 4/5 are present but recessed or hidden by dust.
        2. The adapter has never actually powered up in this car (e.g. the RPM reading came from a different car).
        3. Non-standard Mitsubishi pinout, with ground on another pin and the adapter grounded some other way. Least likely: a standard ELM327 has no other ground path.
      - **Orientation check (2026-11-20, owner asked "which side is up?").** The pin map above assumed the owner's "top row" was the **wide** row. The socket shape is standard (SAE J1962): the wide row is always pins 1–8 and the narrow row (slanted corners) is 9–16; face-on with the wide row up, pin 1 is top-left. In the photo the wide row is on top, but the owner's by-eye check may have been from another angle. **If the owner was looking with the wide row at the bottom (rotated 180°)**, the same description maps to terminals at **1, 3, 4, 5, 7, 9, 10, 11, 16**: power, **both grounds**, K-line, and **no CAN**. That would explain the "missing grounds" with no other assumptions, so it is now a strong candidate. Not confirmed: ask which row was on top when looking. (A mirror-image view isn't physically possible, since you can only see the socket from the front.)
      - **Test (no tools, nothing poked in):** ignition OFF, plug the adapter in and see whether its power LED lights. Then run `scan.py`; its battery-voltage reading (`ATRV`) only works if the adapter has both power and ground. LED on + voltage reads → ground exists, so explanation 1. LED off → explanation 2 or 3, and the adapter can't work in this car as it is.
    - **What changed:** before this check I guessed "probably K-line" (low–medium confidence). With 6 and 14 also present, I can't favour either; both K-line and CAN are possible. The protocol line from `scan.py` decides.

## Things learned about this car

- 2026-11-20: It's an **automatic**: it drives in D and shifts by itself. It's a traditional torque-converter automatic, so not AGS (automated manual) and not CVT. Naturally aspirated, 2WD.
- 2026-11-20: Correction: we first wrote it down as a manual "H-pattern". The dash-mounted zigzag shift gate on cars like this can look like an H. Quick test: 2 pedals = automatic, 3 pedals = manual.
- 2026-11-20: A 16-pin OBD connector is present under the dash. Having the connector doesn't guarantee standard OBD-II data; Japanese kei cars from before ~2008–2010 often speak only the maker's own protocol.
- 2026-11-20: Photo confirms the port is the standard SAE J1962 shape: two rows of 8, wider row on top, mounted under the dash facing down. Seen face-on as in the photo, pin 1 is top-left, 8 top-right, 9 bottom-left, 16 bottom-right. The socket is dusty.
- 2026-11-20: Using the lever on a 3AT: **D** = gears 1–3, **2** = holds 1st–2nd, **L** = holds 1st. Use 2 or L on long downhills for engine braking, so the brakes don't overheat.
