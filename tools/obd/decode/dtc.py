"""Trouble codes (DTCs): what a code means, how serious it is, and what to check first.

    describe("P0171") -> {code, valid, title, structure, meaning, causes, checks, severity,
                          stop_driving, diy, watch, terms, source, confidence}

Three layers, each saying where it came from:
1. Structure: every code's letters and digits mean something fixed (SAE J2012). Always decoded.
2. Title: the official one-line description of generic codes. Read at run time from python-OBD's
   table (if installed) so it isn't copied here; a small built-in set covers the common ones.
3. Guidance: plain-language meaning, likely causes ranked most-common first, and checks
   cheapest first, for the codes most often seen on small petrol cars. These are *general*:
   causes vary by car, and nothing here replaces a test of the actual part.

Maker-specific codes (P1xxx, most P3xxx, B1/C1/U1...) mean different things on different cars.
For those we decode the structure only and say so: never guess.
"""

from __future__ import annotations

import re

CODE_RE = re.compile(r"^[PCBU][0-3][0-9A-F]{3}$")

SYSTEMS = {
    "P": ("Powertrain", "engine, gearbox and emissions"),
    "C": ("Chassis", "brakes (ABS), steering, suspension"),
    "B": ("Body", "airbags, seat belts, lights, locks, climate"),
    "U": ("Network", "communication between the car's computers"),
}

# Third character for generic powertrain codes (P0xxx, P2xxx, P34xx–P39xx). SAE J2012.
P_AREAS = {
    "0": "fuel and air metering, auxiliary emission controls",
    "1": "fuel and air metering",
    "2": "fuel and air metering (injector circuits)",
    "3": "ignition system or misfire",
    "4": "auxiliary emission controls (EGR, EVAP, catalyst, secondary air)",
    "5": "vehicle speed, idle control and auxiliary inputs",
    "6": "computer and output circuits",
    "7": "transmission",
    "8": "transmission",
    "9": "transmission",
    "A": "hybrid propulsion",
    "B": "hybrid propulsion",
    "C": "hybrid propulsion",
}

# Small built-in title set, used only when python-OBD's table isn't available.
# Titles of generic codes are standardised (SAE J2012); wording varies slightly between sources.
BUILTIN_TITLES = {
    "P0100": "Mass or Volume Air Flow Circuit Malfunction",
    "P0101": "Mass or Volume Air Flow Circuit Range/Performance Problem",
    "P0102": "Mass or Volume Air Flow Circuit Low Input",
    "P0103": "Mass or Volume Air Flow Circuit High Input",
    "P0105": "Manifold Absolute Pressure/Barometric Pressure Circuit Malfunction",
    "P0106": "Manifold Absolute Pressure/Barometric Pressure Circuit Range/Performance Problem",
    "P0107": "Manifold Absolute Pressure/Barometric Pressure Circuit Low Input",
    "P0108": "Manifold Absolute Pressure/Barometric Pressure Circuit High Input",
    "P0110": "Intake Air Temperature Circuit Malfunction",
    "P0112": "Intake Air Temperature Circuit Low Input",
    "P0113": "Intake Air Temperature Circuit High Input",
    "P0115": "Engine Coolant Temperature Circuit Malfunction",
    "P0116": "Engine Coolant Temperature Circuit Range/Performance Problem",
    "P0117": "Engine Coolant Temperature Circuit Low Input",
    "P0118": "Engine Coolant Temperature Circuit High Input",
    "P0120": "Throttle Position Sensor/Switch A Circuit Malfunction",
    "P0121": "Throttle Position Sensor/Switch A Circuit Range/Performance Problem",
    "P0122": "Throttle Position Sensor/Switch A Circuit Low Input",
    "P0123": "Throttle Position Sensor/Switch A Circuit High Input",
    "P0125": "Insufficient Coolant Temperature for Closed Loop Fuel Control",
    "P0128": "Coolant Thermostat (Coolant Temperature Below Thermostat Regulating Temperature)",
    "P0130": "O2 Sensor Circuit Malfunction (Bank 1 Sensor 1)",
    "P0133": "O2 Sensor Circuit Slow Response (Bank 1 Sensor 1)",
    "P0134": "O2 Sensor Circuit No Activity Detected (Bank 1 Sensor 1)",
    "P0135": "O2 Sensor Heater Circuit Malfunction (Bank 1 Sensor 1)",
    "P0141": "O2 Sensor Heater Circuit Malfunction (Bank 1 Sensor 2)",
    "P0171": "System Too Lean (Bank 1)",
    "P0172": "System Too Rich (Bank 1)",
    "P0174": "System Too Lean (Bank 2)",
    "P0175": "System Too Rich (Bank 2)",
    "P0300": "Random/Multiple Cylinder Misfire Detected",
    "P0301": "Cylinder 1 Misfire Detected",
    "P0302": "Cylinder 2 Misfire Detected",
    "P0303": "Cylinder 3 Misfire Detected",
    "P0325": "Knock Sensor 1 Circuit Malfunction (Bank 1 or Single Sensor)",
    "P0335": "Crankshaft Position Sensor A Circuit Malfunction",
    "P0340": "Camshaft Position Sensor Circuit Malfunction",
    "P0420": "Catalyst System Efficiency Below Threshold (Bank 1)",
    "P0440": "Evaporative Emission Control System Malfunction",
    "P0442": "Evaporative Emission Control System Leak Detected (small leak)",
    "P0455": "Evaporative Emission Control System Leak Detected (gross leak)",
    "P0500": "Vehicle Speed Sensor Malfunction",
    "P0505": "Idle Control System Malfunction",
    "P0506": "Idle Control System RPM Lower Than Expected",
    "P0507": "Idle Control System RPM Higher Than Expected",
    "P0560": "System Voltage Malfunction",
    "P0562": "System Voltage Low",
    "P0563": "System Voltage High",
    "P0700": "Transmission Control System Malfunction",
    "P0705": "Transmission Range Sensor Circuit Malfunction (PRNDL Input)",
    "P0715": "Input/Turbine Speed Sensor Circuit Malfunction",
    "P0720": "Output Speed Sensor Circuit Malfunction",
    "P0730": "Incorrect Gear Ratio",
    "P0740": "Torque Converter Clutch Circuit Malfunction",
    "P0750": "Shift Solenoid A Malfunction",
    "U0100": "Lost Communication With ECM/PCM",
}

# ---------------------------------------------------------------------------- guidance
# severity: "stop"   = stop driving / don't drive until checked
#           "soon"   = drive gently, get it checked soon; can cause damage if ignored
#           "monitor"= not urgent; fix when convenient, watch for changes
# causes: most common first (general, for small petrol cars). checks: cheapest / least invasive first.
# watch: live readings (python-OBD names) that help confirm or rule out the causes.

G = {}

G["lean"] = dict(
    meaning="The ECU is adding a lot of extra fuel and has hit its limit: more air is getting in "
            "than the sensors measured, or less fuel is arriving than it asked for.",
    causes=["Vacuum leak: cracked or loose hose, intake gasket, PCV hose (worse when cold, rubber shrinks)",
            "Air-flow or intake-pressure sensor reading low (dirty MAF; MAP hose cracked or blocked)",
            "Weak fuel delivery: clogged filter, weak pump, faulty pressure regulator",
            "Exhaust leak before the front O2 sensor (sucks in air, sensor sees 'lean')",
            "Dirty or clogged injectors"],
    checks=["Read short + long fuel trims at warm idle and at a steady 2,500 rpm. Lean at idle that "
            "improves at 2,500 rpm points to a vacuum leak; lean everywhere points to fuel delivery or a sensor",
            "Listen for a hiss around the intake with the engine idling; look for cracked hoses",
            "Check the MAP sensor hose (if fitted) for cracks and a good fit",
            "Spray-test for leaks or do a smoke test (a garage can do a smoke test cheaply)",
            "Fuel pressure test (needs a gauge; fuel system: see DIY note)"],
    severity="soon",
    diy="Looking and listening is safe. Fuel-pressure testing opens the fuel system: fire risk, best left to a garage.",
    watch=["SHORT_FUEL_TRIM_1", "LONG_FUEL_TRIM_1", "O2_B1S1", "INTAKE_PRESSURE", "MAF", "RPM"],
    terms=["Fuel trim (short-term / long-term)", "Vacuum leak", "MAF / MAP sensor", "O2 sensor (oxygen sensor / lambda sensor)"],
)
G["rich"] = dict(
    meaning="The ECU is taking away a lot of fuel and has hit its limit: too much fuel is getting in, "
            "or a sensor is making the ECU think so.",
    causes=["Leaking or sticking injector",
            "Fuel pressure too high (pressure regulator fault)",
            "Air-flow / MAP sensor reading high, or coolant sensor reading cold when the engine is warm",
            "EVAP purge valve stuck open (fuel vapour from the tank goes straight in)",
            "Front O2 sensor biased (old or contaminated)"],
    checks=["Check the coolant temperature reading on a warm engine: should be about 80–100 °C",
            "Read fuel trims at idle and at 2,500 rpm; note if worse right after refuelling (purge valve)",
            "Look at the spark plugs: black and sooty means rich running",
            "Smell for raw fuel. If strong: stop, see the safety note",
            "Fuel pressure test (garage)"],
    severity="soon",
    diy="A strong fuel smell is a fire risk: don't drive, get it checked.",
    watch=["SHORT_FUEL_TRIM_1", "LONG_FUEL_TRIM_1", "COOLANT_TEMP", "O2_B1S1", "INTAKE_PRESSURE"],
    terms=["Fuel trim (short-term / long-term)", "Coolant temperature sensor (ECT)"],
)
G["misfire"] = dict(
    meaning="A cylinder isn't burning its fuel properly some of the time. The unburnt fuel goes into the "
            "exhaust and can overheat and destroy the catalytic converter.",
    causes=["Worn spark plug", "Faulty ignition coil or plug lead", "Vacuum leak or lean mixture (often several cylinders)",
            "Clogged or faulty injector", "Low compression (valves, rings, head gasket): less common, more serious"],
    checks=["Note when it happens: cold, warm, idle, under load, in rain",
            "If one cylinder: swap its coil with a neighbour's; if the misfire moves, it's the coil",
            "Check the spark plugs (condition, gap, age) and leads",
            "Read fuel trims: lean trims point to air/fuel, not ignition",
            "Compression test (garage) if plugs, coils and fuel are fine"],
    severity="stop",
    stop_driving="If the check-engine light is FLASHING, misfire is severe: ease off and stop driving as soon as "
                 "it's safe. Continuing can overheat the catalytic converter (fire risk) and damage it. "
                 "If the light is steady, drive gently and get it checked soon.",
    diy="Plugs and coils are beginner-friendly with the engine cold and ignition off. Note the plug type from the manual.",
    watch=["RPM", "SHORT_FUEL_TRIM_1", "LONG_FUEL_TRIM_1", "ENGINE_LOAD", "COOLANT_TEMP"],
    terms=["Catalytic converter (cat)"],
)
G["cat"] = dict(
    meaning="The rear O2 sensor (after the catalytic converter) is switching almost as much as the front one, "
            "so the converter isn't storing and cleaning the exhaust as well as it should.",
    causes=["Catalytic converter worn out (age, or damaged by past misfires or oil burning)",
            "Exhaust leak near the sensors",
            "Rear or front O2 sensor faulty or slow",
            "Engine problem making the cat look bad (misfire, rich running)"],
    checks=["Fix any misfire or fuel-trim codes first: they can cause this one",
            "Compare front and rear O2 readings at a steady 2,500 rpm: rear should be fairly steady",
            "Check for exhaust leaks (ticking or puffing near the manifold)",
            "Only then consider the converter (expensive: get a second opinion)"],
    severity="monitor",
    watch=["O2_B1S1", "O2_B1S2", "SHORT_FUEL_TRIM_1", "LONG_FUEL_TRIM_1"],
    terms=["Catalytic converter (cat)", "O2 sensor (oxygen sensor / lambda sensor)"],
)
G["thermostat"] = dict(
    meaning="The engine takes too long to warm up, or never gets fully warm. Usually a thermostat stuck open.",
    causes=["Thermostat stuck open or opening too early", "Coolant temperature sensor reading low",
            "Very cold weather with lots of idling (can set it on a healthy car occasionally)"],
    checks=["Log coolant temperature from a cold start: most engines reach about 80 °C within 10–15 min of driving",
            "Is the heater weak? That backs up a stuck-open thermostat",
            "Compare coolant and intake-air readings after a night parked: they should be within a few °C"],
    severity="monitor",
    diy="Never open the radiator or coolant cap on a hot engine: hot coolant can spray out and scald.",
    watch=["COOLANT_TEMP", "INTAKE_TEMP"],
    terms=["Thermostat", "Coolant temperature sensor (ECT)"],
)
G["ect"] = dict(
    meaning="The coolant temperature signal is missing, out of range, or doesn't make sense. The ECU uses it "
            "for fuel, idle speed and the radiator fan, so a bad signal can affect all three.",
    causes=["Sensor connector loose or corroded", "Wiring fault", "Sensor faulty", "Low coolant (sensor in air)"],
    checks=["Check the coolant level (engine COLD)", "Compare the reading with intake-air temperature on a cold engine",
            "Inspect the sensor's plug and wiring"],
    severity="soon",
    stop_driving="If the temperature gauge reads high, steam appears, or the fan doesn't seem to run: stop and let it cool.",
    watch=["COOLANT_TEMP", "INTAKE_TEMP"],
    terms=["Coolant temperature sensor (ECT)"],
)
G["sensor_circuit"] = dict(
    meaning="A sensor's signal is missing, stuck, or outside the range it can physically have. Often a wiring or "
            "connector problem rather than the sensor itself.",
    causes=["Connector loose, corroded or damaged", "Broken or chafed wire", "Sensor faulty", "ECU fault (rare)"],
    checks=["Look at the sensor's plug and wiring for damage", "Watch the live reading: does it make sense, or is it stuck?",
            "Wiggle the connector gently while watching the reading (engine off or idling, hands clear of belts and fan)"],
    severity="soon",
    diy="Don't cut or splice wires to test them without a wiring diagram.",
    watch=[],
    terms=[],
)
G["tps"] = dict(
    meaning="The throttle position signal is missing or doesn't make sense. The ECU uses it to know when to "
            "control idle, cut fuel when coasting, and (on many automatics) when to shift.",
    causes=["Throttle sensor connector or wiring", "Sensor worn (dead spot)", "Throttle stop / idle screw moved, so the "
            "sensor no longer reads 'closed' at rest"],
    checks=["Watch the throttle reading, key ON engine OFF, while pressing the pedal slowly: it should rise smoothly with no jumps",
            "Check the reading at rest is low and steady",
            "Has anyone turned the idle screw? (Factory-set: don't adjust it to 'fix' the reading)"],
    severity="soon",
    watch=["THROTTLE_POS"],
    terms=["Throttle position sensor (TPS)", "Idle screw (speed adjusting screw)"],
)
G["o2_heater"] = dict(
    meaning="The heater inside an O2 sensor isn't working. The sensor only works hot, so without its heater "
            "the ECU stays longer in open loop after a start (more fuel, worse economy).",
    causes=["Heater element burnt out (sensor needs replacing)", "Fuse or relay for the heater", "Connector or wiring"],
    checks=["Check the fuse (owner's manual: fuse box diagram)", "Inspect the sensor connector",
            "A garage can measure the heater's resistance"],
    severity="monitor",
    watch=["O2_B1S1", "FUEL_STATUS"],
    terms=["O2 sensor (oxygen sensor / lambda sensor)", "Open loop / closed loop"],
)
G["o2_signal"] = dict(
    meaning="An O2 sensor's signal is stuck, slow, or out of range. The front sensor controls the fuel mixture, "
            "so a lazy one wastes fuel; the rear one only checks the catalytic converter.",
    causes=["Sensor old or contaminated (oil, coolant, fuel additives)", "Exhaust leak near the sensor",
            "Wiring or connector", "Real mixture problem the sensor is correctly reporting"],
    checks=["Warm engine, 2,500 rpm: a healthy front narrowband sensor swings about 0.1–0.9 V, about once a second or faster",
            "Check fuel trims: if they're also extreme, the mixture problem may be real",
            "Inspect wiring and look for exhaust leaks"],
    severity="monitor",
    watch=["O2_B1S1", "O2_B1S2", "SHORT_FUEL_TRIM_1", "FUEL_STATUS"],
    terms=["O2 sensor (oxygen sensor / lambda sensor)"],
)
G["idle"] = dict(
    meaning="The ECU couldn't hold the idle speed where it wanted. It may be too low (risk of stalling) or too high.",
    causes=["Dirty throttle body or idle air valve (ISC/IAC)", "Vacuum leak (idle too high or unsteady)",
            "Idle screw or throttle stop moved", "Throttle sensor not reading closed",
            "Idle not relearned after cleaning or battery disconnect"],
    checks=["Log RPM at warm idle in P/N, then D and R with the foot on the brake, then with AC on",
            "Check the throttle reading at rest", "Look for vacuum leaks",
            "Throttle-body cleaning, then the idle relearn from the service manual"],
    severity="soon",
    stop_driving="If the engine stalls when you stop or shift into gear, be careful in traffic: you lose power steering "
                 "assist and brake servo help after a few presses.",
    watch=["RPM", "THROTTLE_POS", "SHORT_FUEL_TRIM_1", "COOLANT_TEMP"],
    terms=["ISC / IAC (Idle Speed Control / Idle Air Control)", "Idle relearn", "Throttle body", "Stall"],
)
G["voltage"] = dict(
    meaning="The electrical system voltage seen by the ECU was too low or too high.",
    causes=["Weak battery or loose/corroded battery terminals", "Alternator not charging (worn, belt slipping)",
            "Voltage regulator fault (voltage too high)", "Bad earth (ground) strap"],
    checks=["Battery voltage engine off (healthy ~12.4–12.7 V) and running (most cars ~13.5–14.7 V): general guidelines",
            "Check the terminals are tight and clean", "Check the alternator belt"],
    severity="soon",
    diy="Battery terminals are safe to check. Disconnecting the battery resets some settings (idle learn, radio).",
    watch=["CONTROL_MODULE_VOLTAGE", "ELM_VOLTAGE"],
    terms=[],
)
G["evap"] = dict(
    meaning="The system that stores fuel-tank vapour has a leak or a valve problem. It's about emissions, not engine health.",
    causes=["Fuel cap loose or seal worn (the most common cause)", "Cracked EVAP hose", "Purge or vent valve fault"],
    checks=["Check the fuel cap clicks shut and its seal isn't cracked", "Look at hoses near the tank and charcoal canister",
            "A garage smoke test finds small leaks"],
    severity="monitor",
    stop_driving="If you smell fuel strongly, don't drive: get it checked.",
    watch=["EVAPORATIVE_PURGE", "SHORT_FUEL_TRIM_1"],
    terms=[],
)
G["crank_cam"] = dict(
    meaning="The ECU lost or got a bad signal from a sensor that tells it where the engine is in its rotation. "
            "Without it the engine can cut out or not start.",
    causes=["Sensor connector or wiring", "Sensor faulty (often heat-related: fails when hot)", "Timing belt/chain issue (less common)"],
    checks=["Note whether stalling or no-start happens when hot", "Inspect the sensor connector and wiring"],
    severity="soon",
    stop_driving="If the engine cuts out while driving, avoid busy roads until it's fixed.",
    watch=["RPM"],
    terms=[],
)
G["knock"] = dict(
    meaning="The knock sensor circuit has a fault. The ECU uses it to hear knock and retard the timing; without it, "
            "it usually retards timing for safety, costing some power and economy.",
    causes=["Connector or wiring", "Sensor faulty or wrongly tightened"],
    checks=["Inspect the wiring", "Watch timing advance: unusually low timing everywhere suggests the ECU is protecting the engine"],
    severity="soon",
    diy="Avoid hard acceleration and use the fuel grade from the manual until fixed.",
    watch=["TIMING_ADVANCE"],
    terms=["Knock (detonation)"],
)
G["speed"] = dict(
    meaning="The vehicle speed signal is missing or wrong. On automatics it affects shifting; it can also affect "
            "the speedometer and idle control.",
    causes=["Speed sensor connector or wiring", "Sensor faulty", "Drive gear (on older mechanical types)"],
    checks=["Watch the SPEED reading while driving: does it match the speedometer?", "Inspect the sensor connector"],
    severity="soon",
    watch=["SPEED", "RPM"],
    terms=[],
)
G["trans"] = dict(
    meaning="The gearbox computer has found a fault. Automatics often go into a 'limp mode' (stuck in one gear) to protect themselves.",
    causes=["Low or old ATF", "Sensor or solenoid circuit fault (wiring, connector)", "Internal wear (clutches, valve body)"],
    checks=["Check the ATF level and condition per the manual (many cars: warm engine, running, in P, on level ground)",
            "Read the gearbox's own codes: many cars store details in a separate TCU that generic OBD may not reach",
            "Note shift symptoms: flare, harsh or late shifts, stuck in one gear"],
    severity="soon",
    stop_driving="If the gearbox slips badly, won't engage, or the car stays in one gear: drive gently to a garage, or tow.",
    diy="Use only the ATF type named in the manual or on the dipstick: the wrong fluid can damage the gearbox.",
    watch=["RPM", "SPEED", "THROTTLE_POS"],
    terms=["Limp mode", "ATF (Automatic Transmission Fluid)", "TCU (Transmission Control Unit)", "Slip (transmission)"],
)
G["ecu"] = dict(
    meaning="The engine computer reports a fault in itself or its memory.",
    causes=["Power or earth (ground) supply to the ECU", "Low battery voltage during a start", "ECU internal fault (less common)"],
    checks=["Check battery and terminals first", "Clear once (with a garage's advice) and see if it returns"],
    severity="soon",
    watch=["CONTROL_MODULE_VOLTAGE"],
    terms=["ECU (Engine Control Unit)"],
)
G["network"] = dict(
    meaning="One computer in the car stopped hearing another. Can be a wiring problem, a flat battery, or a module that's off.",
    causes=["Low battery voltage", "Connector at a module", "Network wiring", "Module failed"],
    checks=["Check the battery", "Note which warning lights are on", "Garage with the maker's tool"],
    severity="soon",
    watch=[],
    terms=["CAN bus (Controller Area Network)"],
)

# Exact codes → guidance key. (Ranges below fill in the families.)
EXACT = {
    "P0171": "lean", "P0174": "lean", "P0172": "rich", "P0175": "rich",
    "P0420": "cat", "P0430": "cat", "P0421": "cat", "P0431": "cat",
    "P0125": "thermostat", "P0128": "thermostat",
    "P0115": "ect", "P0116": "ect", "P0117": "ect", "P0118": "ect", "P0119": "ect",
    "P0120": "tps", "P0121": "tps", "P0122": "tps", "P0123": "tps", "P0124": "tps",
    "P0505": "idle", "P0506": "idle", "P0507": "idle",
    "P0560": "voltage", "P0561": "voltage", "P0562": "voltage", "P0563": "voltage",
    "P0325": "knock", "P0326": "knock", "P0327": "knock", "P0328": "knock",
    "P0335": "crank_cam", "P0336": "crank_cam", "P0340": "crank_cam", "P0341": "crank_cam",
    "P0500": "speed", "P0501": "speed",
    "P0600": "ecu", "P0601": "ecu", "P0603": "ecu", "P0605": "ecu", "P0606": "ecu",
}
SENSOR_CIRCUITS = {  # P01xx air-measurement sensors: circuit faults
    **{f"P0{n}": "sensor_circuit" for n in range(100, 115)},
}
for n in range(300, 313):
    EXACT[f"P0{n}"] = "misfire"
for n in range(440, 458):
    EXACT[f"P0{n}"] = "evap"
for n in range(700, 800):
    EXACT.setdefault(f"P0{n}", "trans")
# O2 sensor family (J2012 groups of six: circuit, low, high, slow, no activity, heater).
for base in (130, 136, 142, 150, 156, 162):
    for k in range(6):
        EXACT[f"P0{base + k}"] = "o2_heater" if k == 5 else "o2_signal"
for c, k in SENSOR_CIRCUITS.items():
    EXACT.setdefault(c, k)

SENSOR_WATCH = {"P010": ["MAF"], "P0105": ["INTAKE_PRESSURE", "BAROMETRIC_PRESSURE"], "P011": ["INTAKE_TEMP"]}

SEVERITY_TEXT = {
    "stop": "Serious: may need you to stop driving (see note)",
    "soon": "Get it checked soon; drive gently meanwhile",
    "monitor": "Not urgent; fix when convenient and watch for changes",
    None: "Unknown: no general guidance for this code",
}


def _titles():
    """Generic titles from python-OBD's table if it's installed (GPL: read at run time, not copied)."""
    try:
        from obd.codes import DTC  # type: ignore
        return DTC, "python-OBD code table (SAE J2012 generic titles)"
    except Exception:
        return {}, None


_TITLES, _TITLES_SRC = _titles()


def normalise(code):
    return re.sub(r"[\s-]", "", str(code or "")).upper()


def is_generic(code):
    """True if SAE defines this code's meaning for all cars (rather than the maker)."""
    s, d = code[0], code[1]
    if s == "P":
        if d in "02":
            return True
        if d == "3":
            return code[2] in "456789"  # P3400–P3999 SAE, P3000–P33FF maker
        return False
    return d in "03"  # B0/C0/U0 SAE, B3/C3/U3 reserved/SAE; 1, 2 = maker


def structure(code):
    sys_name, sys_desc = SYSTEMS[code[0]]
    generic = is_generic(code)
    parts = [
        {"char": code[0], "means": f"{sys_name}: {sys_desc}"},
        {"char": code[1], "means": "Generic (same meaning on every car, set by SAE)" if generic
                                    else "Maker-specific (meaning depends on the car maker)"},
    ]
    if code[0] == "P" and generic:
        parts.append({"char": code[2], "means": "Area: " + P_AREAS.get(code[2], "reserved")})
    else:
        parts.append({"char": code[2], "means": "Area: set by SAE or the maker; not decodable in general"})
    parts.append({"char": code[3:], "means": "The specific fault within that area"})
    return parts


def guidance_key(code):
    if code in EXACT:
        return EXACT[code]
    if code.startswith("U0"):
        return "network"
    return None


def describe(code, profile=None):
    """Everything we can honestly say about one trouble code. `profile` is the car's car.json dict (optional)."""
    code = normalise(code)
    if not CODE_RE.match(code):
        return {"code": code, "valid": False,
                "error": "A trouble code is a letter (P, C, B or U) followed by four characters, e.g. P0171."}
    generic = is_generic(code)
    title = _TITLES.get(code) or BUILTIN_TITLES.get(code)
    src = _TITLES_SRC if code in _TITLES else ("built-in list (SAE J2012 generic titles)" if title else None)
    out = {
        "code": code, "valid": True, "generic": generic,
        "system": SYSTEMS[code[0]][0],
        "structure": structure(code),
        "title": title,
        "title_source": src,
    }
    if not generic:
        out["title"] = None
        out["note"] = ("Maker-specific code: its meaning depends on the make and model. Look it up for this exact model "
                       "code (service manual, or a scan tool that knows the make). We don't guess these.")
    elif not title:
        out["note"] = "Generic code, but not in our title list. Check an SAE J2012 code list."

    key = guidance_key(code) if generic else None
    g = G.get(key) if key else None
    if g:
        out.update({
            "guidance": key,
            "meaning": g["meaning"],
            "causes": list(g["causes"]),
            "checks": list(g["checks"]),
            "severity": g["severity"],
            "severity_text": SEVERITY_TEXT[g["severity"]],
            "stop_driving": g.get("stop_driving"),
            "diy": g.get("diy"),
            "watch": list(g["watch"]),
            "terms": list(g["terms"]),
            "confidence": "General guidance for petrol cars. Causes are ranked by how common they are in general, "
                          "not for this car. Confirm with the checks before replacing anything.",
        })
        if key == "misfire" and code != "P0300":
            out["meaning"] += f" Here: cylinder {int(code[3:])}."
        if key == "sensor_circuit":
            for prefix, w in SENSOR_WATCH.items():
                if code.startswith(prefix):
                    out["watch"] = w
        if code[0] == "P" and code[1] == "0" and code[2] == "7" and profile:
            out["checks"].append("This car: generic OBD may only reach the engine ECU. If the gearbox has its own computer, "
                                 "its codes may need the maker's tool.")
    else:
        out.update({"guidance": None, "severity": None, "severity_text": SEVERITY_TEXT[None],
                    "causes": [], "checks": ["Read the code's freeze frame (the conditions when it was set)",
                                             "Look up this code for the exact model code before buying parts"],
                    "watch": [], "terms": [], "stop_driving": None, "diy": None,
                    "confidence": "No general guidance for this code."})
    out["always"] = ("Don't clear codes before writing them down with their freeze frame: clearing also resets the "
                     "self-tests, and the evidence is gone.")
    return out


def search(q, limit=40):
    """Codes whose code or title contain all words of q."""
    words = str(q or "").lower().split()
    pool = dict(BUILTIN_TITLES)
    pool.update(_TITLES)
    hits = []
    for code, title in sorted(pool.items()):
        hay = f"{code} {title}".lower()
        if all(w in hay for w in words):
            hits.append({"code": code, "title": title, "guided": guidance_key(code) is not None})
            if len(hits) >= limit:
                break
    return hits


def from_bytes(a, b):
    """Two raw bytes from a mode 03/07/0A reply → the code, e.g. (0x01, 0x71) → 'P0171'."""
    letter = "PCBU"[(a >> 6) & 0b11]
    return f"{letter}{(a >> 4) & 0b11}{a & 0x0F:X}{b:02X}"
