"""Learning: short lessons tied to the tools, the glossary from learning/glossary.md, and quizzes.

Lessons relate each idea to the owner's car using only what its car.json says (never guessed).
The glossary is read live from learning/glossary.md, so new terms appear without code changes.
"""

from __future__ import annotations

import random
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
GLOSSARY = REPO / "learning" / "glossary.md"
PROGRESS = REPO / "learning" / "progress.md"


def glossary():
    """[{term, short, definition}] from lines like '**Term (abbr)**: definition'."""
    if not GLOSSARY.exists():
        return []
    out = []
    for line in GLOSSARY.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\*\*(.+?)\*\*:\s*(.+)$", line.strip())
        if m:
            term = m.group(1).strip()
            out.append({"term": term, "short": re.split(r"\s*[(/]", term)[0].strip(), "definition": m.group(2).strip()})
    return out


def progress_md():
    return PROGRESS.read_text(encoding="utf-8") if PROGRESS.exists() else ""


def _car(profile):
    p = profile or {}
    name = p.get("name") or "your car"
    unv = set(p.get("unverified") or [])

    def field(k):
        v = p.get(k)
        if v in (None, "", []):
            return None
        return f"{v} (unverified)" if k in unv else str(v)
    return name, field


def _on_car(lesson_id, profile):
    """A paragraph linking the lesson to the owner's car, from car.json only."""
    if not profile:
        return None
    name, f = _car(profile)
    trans, engine, year = f("transmission"), f("engine"), f("year")
    idle = f("idle_rpm_spec")
    t = {
        "obd": (f"{name}{f' ({year})' if year else ''}: has a 16-pin port, but that alone doesn't prove it speaks standard "
                "OBD-II. Japanese cars of the 2000s often use JOBD over K-line, or the maker's own protocol. The first scan's "
                "'Protocol' line tells you which: ISO 9141 / KWP2000 = K-line; ISO 15765 = CAN."),
        "codes": (f"On {name}, generic P0 codes mean the same as on any car. P1 codes are Mitsubishi-specific (or whichever "
                  "maker built it): look them up for the exact model code, never from a generic list."),
        "fuel": (f"{name}'s engine{f' ({engine})' if engine else ''}: if the scan doesn't list MAF, the ECU works out airflow "
                 "from intake pressure, RPM and air temperature (speed-density). Then INTAKE_PRESSURE is your key load reading."),
        "trims": (f"On {name}, compare total trim (short + long) at warm idle vs steady 60 km/h. The Analyse tab does this for "
                  "any saved drive. Lean at idle only would fit the vacuum-leak suspect; normal trims point elsewhere."),
        "o2": (f"{name} most likely has a narrowband front sensor (O2_B1S1 in the scan) if it reports one at all. The guided "
               "O2 test measures its switching."),
        "idle": (f"{name}: idle spec in car.json is {idle} rpm." if idle else f"{name}: no idle spec recorded in car.json yet; "
                 "it's usually on a label under the bonnet or in the manual.") +
                (f" With a {trans}, selecting D or R loads the engine through the torque converter, so the ECU must add air "
                 "to hold idle. If it can't, the idle sags and can stall." if trans and "auto" in trans.lower() else ""),
        "warmup": f"Log {name} from a cold start (car parked overnight) to see its warm-up curve and when the fan starts.",
        "monitors": (f"Run the guided 'monitors' test on {name}. Many self-tests incomplete + few km since codes cleared = "
                     "someone cleared the codes recently."),
        "raw": f"When {name} is connected, the adapter's replies look like the examples here. K-line replies have no CAN id.",
    }
    return t.get(lesson_id)


LESSONS = [
    dict(id="obd", title="What OBD can and can't tell you", minutes=4, sections=[
        ("The port is a doorway, not a guarantee",
         "The 16-pin socket under the dashboard is the diagnostic port. A scan tool plugs in and asks the engine computer "
         "(ECU) questions. OBD-II is the standard set of questions every compliant petrol car answers the same way: "
         "live readings, trouble codes, self-tests."),
        ("Standards and protocols",
         "There are several standards (OBD-II in the US, EOBD in Europe, JOBD in Japan) and several 'wire languages' "
         "(protocols): K-line (ISO 9141, KWP2000) on older cars, CAN on most cars from about 2008. An ELM327 adapter "
         "speaks all the standard ones and picks automatically."),
        ("What generic OBD can't do",
         "It mostly talks to the engine computer. ABS, airbags, and sometimes the gearbox have their own computers that "
         "need the maker's commands. 'Bidirectional' tests (switching the fan on, etc.) are maker-specific too: our tools "
         "only read, never command."),
    ], tryit=[("raw", "7E8 06 41 00 BE 3E B8 11")], quiz=[
        ("Your car has a 16-pin port. Does that prove it speaks standard OBD-II?",
         ["Yes, always", "No, test it with a scan", "Only if it's petrol"], 1,
         "Many 1990s–2000s Japanese cars have the socket but use the maker's protocol. Only a scan tells you."),
        ("Which computer does generic OBD-II mainly talk to?",
         ["The airbag computer", "The engine computer (ECU)", "The radio"], 1,
         "Generic OBD is about emissions, so it's centred on the engine ECU."),
    ]),
    dict(id="codes", title="Reading a trouble code", minutes=4, sections=[
        ("Five characters, each with a job",
         "P0171: P = powertrain (engine/gearbox). 0 = generic (same meaning on every car). 1 = the area (fuel and air "
         "metering). 71 = the exact fault (system too lean, bank 1)."),
        ("Stored, pending, permanent",
         "A pending code means a self-test failed once; if it fails again on another drive it becomes stored and the "
         "check-engine light comes on. Permanent codes (newer cars) can't be cleared by a scan tool: they clear only "
         "when the self-test passes."),
        ("Freeze frame",
         "When a code is stored, the ECU saves a snapshot: RPM, speed, coolant temperature, trims at that moment. "
         "That tells you when the fault happens. Always write it down before clearing codes."),
        ("A code names a symptom, not a part",
         "P0171 'too lean' doesn't mean 'replace the O2 sensor'. It means the ECU ran out of correction. The cause is "
         "usually somewhere else: a leak, fuel pressure, a sensor. Check cheapest first."),
    ], tryit=[("code", "P0171"), ("code", "P0302"), ("raw", "43 01 71 03 01 00 00")], quiz=[
        ("In P0301, what does the 0 after the P mean?",
         ["Cylinder 0", "Generic code, same meaning on every car", "No fault"], 1,
         "The second character: 0 (or 2) = SAE generic, 1 = maker-specific."),
        ("P0171 is set. What should you replace first?",
         ["The O2 sensor", "Nothing yet: check for leaks and read trims", "The ECU"], 1,
         "A code is a symptom. Look and measure before buying parts."),
        ("Why not clear codes straight away?",
         ["It's illegal", "It erases the freeze frame and resets the self-tests", "It drains the battery"], 1,
         "Clearing destroys the evidence and resets readiness monitors."),
    ]),
    dict(id="fuel", title="How the ECU decides how much fuel", minutes=5, sections=[
        ("Measure the air, match the fuel",
         "Petrol burns cleanly at about 14.7 parts air to 1 part fuel (by weight). So the ECU's main job is: measure how "
         "much air is going in, and inject 1/14.7 of that in fuel."),
        ("Two ways to measure air",
         "A MAF sensor measures airflow directly. Without one, the ECU uses speed-density: intake pressure (MAP), RPM and "
         "air temperature, plus a table of how well the engine breathes (volumetric efficiency)."),
        ("Load",
         "Engine load is how much of the engine's breathing capacity is being used. Low intake pressure (strong vacuum) "
         "= light load; pressure near outside air = full throttle."),
    ], tryit=[("raw", "41 0B 23"), ("reading", "INTAKE_PRESSURE")], quiz=[
        ("Ideal petrol mixture by weight is about:", ["1 : 1", "14.7 : 1", "100 : 1"], 1,
         "Stoichiometric ratio for petrol is about 14.7:1."),
        ("Intake pressure close to outside air pressure means:", ["Idle", "Coasting", "Full throttle"], 2,
         "Throttle wide open lets the manifold fill to near atmospheric pressure."),
    ]),
    dict(id="trims", title="Fuel trims: the ECU's corrections", minutes=5, sections=[
        ("What a trim is",
         "The ECU's fuel calculation is never perfect, so it watches the O2 sensor and corrects. Short-term trim is the "
         "instant correction; long-term trim is what it has learned and keeps. Add them for the total."),
        ("Signs",
         "+ means adding fuel because it sees lean (extra air or too little fuel). − means removing fuel (rich). Within "
         "±5% is great, ±10% acceptable; beyond that something is pushing the mixture."),
        ("The pattern is the clue",
         "Compare idle with a steady cruise. A vacuum leak adds a fixed amount of air, which is a big share at idle and "
         "tiny at speed: lean at idle, near normal at speed. Lean everywhere points to fuel delivery or a sensor."),
        ("Only in closed loop",
         "Trims mean something only when the engine is warm and in closed loop. Cold, full throttle, or coasting = open "
         "loop: the ECU ignores the O2 sensor."),
    ], tryit=[("raw", "41 06 8A"), ("raw", "41 07 94")], quiz=[
        ("Short-term trim +3%, long-term +14% at warm idle; +2% total at 60 km/h. Most likely?",
         ["Rich running", "Vacuum leak", "Healthy engine"], 1, "Lean at idle that goes away at speed is the vacuum-leak pattern."),
        ("Raw byte A = 0x80 (128) for a trim. The trim is:", ["+100%", "0%", "−50%"], 1, "(128 − 128) × 100 / 128 = 0."),
    ]),
    dict(id="o2", title="The O2 sensor", minutes=4, sections=[
        ("A rich/lean switch",
         "A narrowband O2 sensor in the exhaust makes about 0.9 V when the mixture is rich and about 0.1 V when lean. "
         "It can't say how rich, only which side, so the ECU keeps nudging the mixture back and forth across 0.45 V."),
        ("Lively vs lazy",
         "A healthy warm sensor switches about once a second or faster at 2,500 rpm. An old one gets slow, and the ECU's "
         "control gets sloppy: more fuel used."),
        ("Front and rear",
         "Sensor 1 (before the catalytic converter) controls the mixture. Sensor 2 (after) checks the converter: a good "
         "converter smooths the exhaust, so the rear reading is fairly steady."),
    ], tryit=[("raw", "41 14 52 80"), ("reading", "O2_B1S1")], quiz=[
        ("O2 reading stuck at 0.1 V on a warm engine suggests:", ["Rich", "Lean (or a dead sensor)", "Perfect mixture"], 1,
         "Low voltage = lean, or a sensor that's not producing a signal."),
        ("The rear O2 sensor switches just like the front one. This suggests:",
         ["A worn catalytic converter", "A healthy converter", "A vacuum leak"], 0, "A working converter evens out the rear reading."),
    ]),
    dict(id="idle", title="Idle control and why engines stall at a stop", minutes=5, sections=[
        ("Holding idle is active work",
         "At idle the throttle flap is closed. The ECU keeps the engine turning by letting a little air past it through an "
         "idle air valve (ISC/IAC), opening it more when load arrives: selecting D, the AC compressor, headlights."),
        ("When it stalls",
         "If the valve is dirty or sticking, or a vacuum leak or a moved idle screw confuses things, the ECU can't add "
         "enough air fast enough. The idle sags when load arrives, and the engine stalls."),
        ("The throttle sensor's role",
         "The ECU only takes over idle when the throttle sensor says 'fully closed'. If the idle screw was turned, the "
         "sensor may read slightly open, and the ECU stops controlling idle."),
    ], tryit=[("raw", "41 0C 0D 48"), ("reading", "RPM"), ("code", "P0506")], quiz=[
        ("Why does selecting D load the engine at a stop?",
         ["The brakes", "The torque converter is trying to turn the gearbox", "The fuel pump"], 1,
         "The converter transmits some torque even at a standstill, which the engine must overcome."),
        ("What lets air past a closed throttle at idle?", ["The ISC/IAC valve", "The O2 sensor", "The catalytic converter"], 0,
         "Idle speed control valve."),
    ]),
    dict(id="warmup", title="Warm-up, thermostat and temperature sensors", minutes=3, sections=[
        ("Warm-up",
         "A cold engine needs extra fuel and runs a faster idle. The thermostat stays shut until the coolant is warm, so "
         "the engine warms quickly; then it opens to hold about 80–100 °C."),
        ("Stuck open",
         "If the thermostat sticks open, the engine warms slowly or never fully: weak heater, worse economy, and the ECU "
         "may stay in its cold-engine settings."),
        ("Cross-check the sensors",
         "After a night parked, coolant and intake-air temperatures should agree within a few °C. If they don't, one sensor lies."),
    ], tryit=[("raw", "41 05 7B"), ("reading", "COOLANT_TEMP")], quiz=[
        ("Raw byte A = 0x7B (123) for coolant. Temperature?", ["123 °C", "83 °C", "163 °C"], 1, "A − 40 = 83 °C."),
    ]),
    dict(id="monitors", title="Self-tests (readiness monitors)", minutes=4, sections=[
        ("The ECU tests itself",
         "While you drive, the ECU runs self-tests: misfire, fuel system and components all the time; catalyst, O2 "
         "sensor, heater and EVAP once per drive when conditions are right."),
        ("Complete / incomplete",
         "After codes are cleared or the battery is disconnected, all tests reset to 'incomplete' and need some normal "
         "driving to run again. Many incomplete tests + few km since clearing = recently cleared: worth knowing when "
         "buying a used car."),
        ("Where it lives",
         "Mode 01 PID 01 packs it all into four bytes: check-engine light, number of codes, and one bit per test."),
    ], tryit=[("raw", "41 01 81 07 65 04")], quiz=[
        ("Many self-tests incomplete and 'distance since codes cleared' is 12 km. Likely?",
         ["The ECU is broken", "Codes were cleared recently", "Nothing"], 1, "Clearing resets the monitors."),
    ]),
    dict(id="raw", title="What the adapter really says (hex)", minutes=6, sections=[
        ("Hex in two minutes",
         "Computers count in hex (base 16): digits 0–9 then A–F. One byte is two hex digits, 00 to FF (0 to 255). "
         "1A = 1×16 + 10 = 26. F8 = 15×16 + 8 = 248."),
        ("Request and reply",
         "To ask for RPM the tool sends '01 0C': mode 01 (live data), PID 0C (RPM). The car replies '41 0C 1A F8': "
         "41 = 'reply to mode 01', 0C = which PID, then data bytes A = 1A, B = F8."),
        ("Formulas",
         "Each PID has a fixed formula. RPM = (256 × A + B) / 4 = (256 × 26 + 248) / 4 = 1726 rpm. Temperatures are "
         "A − 40, so they can go below zero with only positive bytes."),
        ("Headers",
         "With headers on, CAN replies start with the sender's id (7E8 = engine) and a length byte. K-line replies start "
         "with 3 header bytes and end with a checksum."),
    ], tryit=[("raw", "41 0C 1A F8"), ("raw", "48 6B 10 41 0B 23 C6")], quiz=[
        ("What is hex 1A in decimal?", ["16", "26", "110"], 1, "1×16 + 10 = 26."),
        ("A reply starts with 41. What was asked?", ["Mode 01 live data", "Mode 04 clear codes", "Mode 41"], 0,
         "Replies add 0x40 to the mode: 01 + 40 = 41."),
    ]),
]


def lessons(profile=None):
    out = []
    for L in LESSONS:
        out.append({
            "id": L["id"], "title": L["title"], "minutes": L["minutes"],
            "sections": [{"heading": h, "text": t} for h, t in L["sections"]],
            "on_your_car": _on_car(L["id"], profile),
            "try": [{"kind": k, "value": v} for k, v in L["tryit"]],
            "quiz": [{"q": q, "options": o, "answer": a, "why": w} for q, o, a, w in L["quiz"]],
        })
    return out


def glossary_quiz(n=5, seed=None):
    """Pick n definitions; for each, 4 terms to choose from."""
    g = glossary()
    if len(g) < 4:
        return []
    rnd = random.Random(seed)
    qs = []
    for item in rnd.sample(g, min(n, len(g))):
        wrong = rnd.sample([x for x in g if x["term"] != item["term"]], 3)
        opts = [item] + wrong
        rnd.shuffle(opts)
        # Hide the term itself if the definition happens to repeat it.
        d = re.sub(re.escape(item["short"]), "____", item["definition"], flags=re.I)
        qs.append({"q": d, "options": [o["term"] for o in opts], "answer": opts.index(item), "why": item["term"]})
    return qs
