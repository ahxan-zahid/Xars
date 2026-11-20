"""Live readings explained: what each one is, what's normal, and what it tells you.

    explain("SHORT_FUEL_TRIM_1", profile) -> {name, title, unit, meaning, tells_you, general_range,
                                             car_range, source, terms, lesson, pid}

Names are python-OBD's (the column names in our CSV logs). `general_range` is a general guideline
for petrol cars, never this car's spec. `car_range` is filled only from the car's car.json
(e.g. idle_rpm_spec), with `source` saying where that value came from; otherwise it's None.
"""

from __future__ import annotations

GENERAL = "general guideline for petrol cars, not this car's spec"

R = {}


def _r(name, title, unit, meaning, tells_you, general_range, pid=None, terms=(), lesson=None):
    R[name] = dict(title=title, unit=unit, meaning=meaning, tells_you=tells_you,
                   general_range=general_range, pid=pid, terms=list(terms), lesson=lesson)


_r("RPM", "Engine speed", "rpm",
   "How many times a minute the crankshaft turns.",
   "Idle quality (steady or hunting), stalls, and with speed, which gear an automatic is in.",
   "Warm idle on small petrol engines is often 650–900 rpm; cold idle is higher (fast idle).",
   pid="010C", terms=["Fast idle", "Stall"], lesson="idle")
_r("SPEED", "Vehicle speed", "km/h",
   "Road speed as the ECU sees it, from the speed sensor.",
   "With RPM, the gear; with time, distance. Should match the speedometer roughly.",
   "Matches the speedometer within a few km/h (speedometers often read a little high).",
   pid="010D")
_r("THROTTLE_POS", "Throttle position", "%",
   "How far the throttle flap is open. Not always 0% at rest: many cars read 10–20% closed.",
   "Whether the ECU sees the throttle as closed (needed for idle control and fuel cut), and how hard you drive.",
   "At rest: low and steady. Should rise smoothly with the pedal, with no jumps or dead spots.",
   pid="0111", terms=["Throttle position sensor (TPS)", "Deceleration fuel cut (DFCO)"], lesson="idle")
_r("INTAKE_PRESSURE", "Intake manifold pressure (MAP)", "kPa",
   "Absolute pressure in the intake. Low (strong vacuum) at idle and when coasting; near outside air pressure at full throttle.",
   "Engine load. On cars without a MAF sensor the ECU works out the airflow from this.",
   "Warm idle about 25–40 kPa; coasting lower; full throttle near barometric (~100 kPa at sea level). "
   "High at idle can mean a vacuum leak or a weak engine.",
   pid="010B", terms=["MAF / MAP sensor", "Speed-density", "Vacuum leak"], lesson="fuel")
_r("MAF", "Mass air flow", "g/s",
   "Grams of air per second entering the engine, measured directly.",
   "Load and, divided by about 14.7, fuel use. Many older or small cars don't have one.",
   "Warm idle on a ~1 L engine is roughly 1.5–3 g/s; scales with engine size and load.",
   pid="0110", terms=["MAF / MAP sensor"], lesson="fuel")
_r("FUEL_RATE", "Fuel rate", "L/h",
   "Fuel the ECU is injecting, per hour. Only newer cars report it.",
   "Direct fuel economy.", "Idle on a small engine is well under 1 L/h.", pid="015E")
_r("COOLANT_TEMP", "Coolant temperature", "°C",
   "How hot the engine's coolant is.",
   "Warm-up speed (thermostat), overheating, and whether the ECU thinks it's cold (more fuel, higher idle).",
   "Warm and settled about 80–105 °C. Over ~110 °C: stop and let it cool. Slow to warm: possible stuck-open thermostat.",
   pid="0105", terms=["Coolant temperature sensor (ECT)", "Thermostat"], lesson="warmup")
_r("INTAKE_TEMP", "Intake air temperature", "°C",
   "Temperature of the air going into the engine.",
   "Air density for the fuel calculation. After a long cold soak it should match coolant within a few °C.",
   "Near outside temperature when moving; higher at idle or in traffic (engine-bay heat).",
   pid="010F", terms=[], lesson="warmup")
_r("SHORT_FUEL_TRIM_1", "Short-term fuel trim (bank 1)", "%",
   "The ECU's instant correction to fuel, from the O2 sensor. + means adding fuel (it saw lean), − means removing.",
   "Live mixture control. It should flick around zero in closed loop.",
   "Swinging roughly within ±10% around 0. Stuck far from 0 means a problem, or open loop.",
   pid="0106", terms=["Fuel trim (short-term / long-term)", "Open loop / closed loop"], lesson="trims")
_r("LONG_FUEL_TRIM_1", "Long-term fuel trim (bank 1)", "%",
   "The correction the ECU has learned over time and keeps. Add it to short-term trim for the total correction.",
   "Lasting faults: vacuum leaks, weak fuel delivery, sensor drift. Compare at idle vs at 2,500 rpm.",
   "Within about ±5% is good, ±10% is acceptable; beyond ±10% usually means a fault.",
   pid="0107", terms=["Fuel trim (short-term / long-term)", "Vacuum leak"], lesson="trims")
_r("O2_B1S1", "Front O2 sensor voltage (bank 1, sensor 1)", "V",
   "A narrowband oxygen sensor before the catalytic converter: about 0.1 V means lean, about 0.9 V means rich.",
   "Whether the ECU's mixture control works, and whether the sensor is lively or lazy.",
   "Warm and in closed loop: switching across 0.45 V, about once a second or faster at 2,500 rpm, roughly 0.1–0.9 V.",
   pid="0114", terms=["O2 sensor (oxygen sensor / lambda sensor)", "Open loop / closed loop"], lesson="o2")
_r("O2_B1S2", "Rear O2 sensor voltage (bank 1, sensor 2)", "V",
   "The oxygen sensor after the catalytic converter.",
   "How well the converter works: a healthy cat makes this reading fairly steady.",
   "Fairly steady (often 0.5–0.8 V) on a warm engine. Switching like the front sensor suggests a worn cat.",
   pid="0115", terms=["Catalytic converter (cat)"], lesson="o2")
_r("TIMING_ADVANCE", "Ignition timing advance", "° before TDC",
   "How early the spark fires, in crankshaft degrees before the piston reaches the top.",
   "The ECU pulls timing back when it hears knock or protects the engine.",
   "Idle often about 5–15°; more when cruising. Varies a lot by engine.",
   pid="010E", terms=["Knock (detonation)"])
_r("ENGINE_LOAD", "Calculated engine load", "%",
   "How much of the engine's possible airflow is being used right now, as the ECU calculates it.",
   "How hard the engine is working; useful for comparing driving styles.",
   "Warm idle often about 20–35%; full throttle near 100%.",
   pid="0104", terms=[], lesson="fuel")
_r("CONTROL_MODULE_VOLTAGE", "ECU supply voltage", "V",
   "The voltage the engine computer receives: roughly the battery voltage.",
   "Charging system health.",
   "Engine running: about 13.5–14.7 V. Engine off: about 12.4–12.7 V for a healthy, rested battery.",
   pid="0142", terms=[])
_r("ELM_VOLTAGE", "Battery voltage (adapter)", "V",
   "The adapter's own measurement at the OBD port (pin 16). Works on every car, even without OBD data.",
   "Battery and charging. Cheap adapters can be off by a few tenths.",
   "Running about 13.5–14.7 V; engine off about 12.4–12.7 V.",
   pid="ATRV")
_r("FUEL_STATUS", "Fuel system status", "",
   "Whether the ECU is in closed loop (fine-tuning fuel with the O2 sensor) or open loop (fixed tables).",
   "When fuel-trim and O2 readings are meaningful: only in closed loop.",
   "Cold engine: open loop. Warm, steady driving: closed loop. Full throttle or coasting: open loop is normal.",
   pid="0103", terms=["Open loop / closed loop"], lesson="trims")
_r("BAROMETRIC_PRESSURE", "Barometric pressure", "kPa",
   "Outside air pressure.", "Altitude and weather; the top limit of what intake pressure can reach (non-turbo).",
   "About 101 kPa at sea level, falling roughly 1 kPa per 100 m of altitude.", pid="0133")
_r("FUEL_LEVEL", "Fuel level", "%", "Fuel tank level.", "Fuel use over a trip (coarse).", "0–100%.", pid="012F")
_r("RUN_TIME", "Time since engine start", "s", "Seconds since the engine started.",
   "Context: how long the engine has been running when something happened.", "—", pid="011F")
_r("ABSOLUTE_LOAD", "Absolute load", "%", "Air per intake stroke compared with the engine's size.",
   "Load, comparable between engines.", "Idle often 15–30%.", pid="0143")
_r("RELATIVE_THROTTLE_POS", "Relative throttle position", "%",
   "Throttle position with the learned 'closed' point subtracted, so rest reads near 0.", "Same as throttle, cleaner.",
   "Near 0 at rest.", pid="0145")
_r("THROTTLE_POS_B", "Throttle position B", "%",
   "A second throttle sensor track. Electronic throttles have two so the ECU can cross-check them.",
   "Throttle sensor faults: the two tracks should move together.", "Moves with throttle position.", pid="0147",
   terms=["Throttle position sensor (TPS)"])
_r("ACCELERATOR_POS_D", "Accelerator pedal position D", "%",
   "Where your foot has put the pedal (drive-by-wire cars only). The ECU then decides how far to open the throttle.",
   "Driver demand, separate from what the throttle actually does.", "Low at rest, rises with the pedal.", pid="0149")
_r("THROTTLE_ACTUATOR", "Commanded throttle", "%",
   "How far the ECU is telling an electronic throttle to open (drive-by-wire only).",
   "With pedal position: whether the ECU is limiting power (limp mode).", "Follows the pedal in normal driving.",
   pid="014C", terms=["Limp mode"])
_r("AMBIANT_AIR_TEMP", "Outside air temperature", "°C", "Outside temperature.", "Context for cold-start problems.",
   "Matches the weather.", pid="0146")
_r("OIL_TEMP", "Engine oil temperature", "°C", "Oil temperature (few cars report it).",
   "Real engine warm-up: oil warms more slowly than coolant.", "Often 90–110 °C when fully warm.", pid="015C")
_r("FUEL_PRESSURE", "Fuel pressure (gauge)", "kPa", "Fuel pressure, where reported.", "Fuel delivery.",
   "Varies a lot by system: check the manual.", pid="010A")
_r("COMMANDED_EQUIV_RATIO", "Commanded air-fuel ratio (lambda)", "ratio",
   "The mixture the ECU is aiming for: 1.0 = chemically ideal (about 14.7 : 1 for petrol).",
   "Open-loop enrichment (cold, full throttle).", "Near 1.0 when cruising warm.", pid="0144")
_r("EVAPORATIVE_PURGE", "EVAP purge", "%", "How much the ECU opens the valve that burns fuel-tank vapour.",
   "Purge-valve problems (rich after refuelling).", "Varies; 0% at times is normal.", pid="012E")
_r("DISTANCE_SINCE_DTC_CLEAR", "Distance since codes cleared", "km",
   "Distance driven since trouble codes were last cleared (or the battery disconnected, on some cars).",
   "Whether someone recently cleared codes, e.g. before selling the car. With start/end readings, trip distance.",
   "—", pid="0131", lesson="monitors")
_r("WARMUPS_SINCE_DTC_CLEAR", "Warm-ups since codes cleared", "count",
   "Number of engine warm-ups since codes were cleared.", "Recent clearing; how much time the self-tests have had.",
   "—", pid="0130", lesson="monitors")
_r("DISTANCE_W_MIL", "Distance with check-engine light on", "km", "How far the car has driven with the light on.",
   "How long a fault has been ignored.", "0 is what you want.", pid="0121", lesson="monitors")
_r("STATUS", "Check-engine light and self-tests", "",
   "Whether the check-engine light (MIL) is on, how many codes are stored, and which self-tests (readiness monitors) are complete.",
   "Whether codes were cleared recently (many tests incomplete) and whether the car would pass an emissions check.",
   "MIL off, 0 codes, all supported monitors complete.", pid="0101", lesson="monitors")
_r("FREEZE_DTC", "Code that saved the freeze frame", "",
   "The trouble code that caused the ECU to save a snapshot of readings (the freeze frame).",
   "Which fault's conditions the freeze-frame readings describe.", "None stored is normal.", pid="0102", lesson="monitors")
_r("OBD_COMPLIANCE", "OBD standard", "", "Which diagnostic standard the ECU says it follows (e.g. OBD-II, EOBD, JOBD).",
   "What to expect: JOBD (Japan) cars often report fewer readings and self-tests.", "—", pid="011C", lesson="obd")
_r("O2_SENSORS", "O2 sensors present", "", "Which O2 sensor positions the car has.",
   "Whether there's a rear (after-cat) sensor to monitor the converter.", "—", pid="0113", lesson="o2")

# Families with the same meaning on another bank / sensor.
for b in (1, 2):
    for s in (1, 2, 3, 4):
        n = f"O2_B{b}S{s}"
        if n not in R:
            base = R["O2_B1S1" if s == 1 else "O2_B1S2"]
            R[n] = dict(base, title=f"O2 sensor voltage (bank {b}, sensor {s})")
for n in ("SHORT_FUEL_TRIM_2", "LONG_FUEL_TRIM_2"):
    base = R[n.replace("_2", "_1")]
    R[n] = dict(base, title=base["title"].replace("bank 1", "bank 2"),
                meaning=base["meaning"] + " Bank 2 exists only on V-shaped or boxer engines (two rows of cylinders).")
for i in range(1, 9):
    R[f"O2_S{i}_WR_VOLTAGE"] = dict(
        title=f"Wideband O2 sensor {i} (voltage form)", unit="V",
        meaning="A wideband (air-fuel ratio) sensor: it measures how rich or lean, not just which side. Reported as an equivalence ratio and voltage.",
        tells_you="Mixture precisely; newer cars use these instead of narrowband sensors.",
        general_range="Equivalence ratio near 1.0 in closed loop. Voltage scale varies by car.",
        pid=None, terms=["O2 sensor (oxygen sensor / lambda sensor)"], lesson="o2")


def _car_range(name, profile):
    """(car_range text, source) from the car's car.json values only. Never invented."""
    if not profile:
        return None, None
    src = (profile.get("sources") or {})
    unverified = set(profile.get("unverified") or [])

    def tag(key, text):
        s = src.get(key) or "car.json (source not recorded)"
        if key in unverified:
            s += ", UNVERIFIED"
        return text, s

    if name == "RPM" and profile.get("idle_rpm_spec"):
        return tag("idle_rpm_spec", f"Warm idle spec: {profile['idle_rpm_spec']} rpm (in P/N, everything off, unless the manual says otherwise)")
    if name == "COOLANT_TEMP" and profile.get("fan_on_c"):
        return tag("fan_on_c", f"Radiator fan switches on at about {profile['fan_on_c']} °C")
    return None, None


def explain(name, profile=None):
    r = R.get(name)
    if not r:
        return {"name": name, "known": False, "title": name.replace("_", " ").title(),
                "meaning": "No explanation written for this reading yet.", "general_range": None,
                "car_range": None, "source": None, "terms": [], "lesson": None}
    car_range, src = _car_range(name, profile)
    out = {"name": name, "known": True, **r, "general_range_basis": GENERAL,
           "car_range": car_range, "source": src or GENERAL}
    if profile and name in ("MAF", "FUEL_RATE"):
        out["car_note"] = "Many older and small cars don't report this; the scan's supported list tells you if yours does."
    return out


def all_readings(profile=None):
    return [explain(n, profile) for n in R]
