"""What does this log say? Analyses one whole drive (a session CSV), not a guided test step.

    analyse(csv_path, profile) -> {file, overview, safety, findings, stalls, idle_by_lever, trims, series}

Each finding: {id, title, verdict, value, detail, alternatives, next_check, basis, terms, evidence}.
Verdicts match guided.py: ok | info | unknown | check | fail.

Covers what step-by-step guided tests can't see: patterns across a real drive.
- fuel trims by condition (warm idle vs steady cruise): the classic vacuum-leak signature
- idle speed and near-stalls, split by lever position (from the notes typed during the log)
- every stall: what led up to it (temperature, minutes since start, lever, RPM trend)
- safety: overheating, charging voltage
- warm-up across the drive, driving style, fuel used (only if the car reports MAF or fuel rate)
For focused tests (O2 switching, idle load response, warm-up, fan...) see tools/obd/guided.py.

Reads only the CSV and its .info.txt / .session.json. Never reads <car>/private/.
Limits are general guidelines for petrol cars unless the car's car.json gives a value.
"""

from __future__ import annotations

import csv
import json
import re
import statistics
from pathlib import Path

GENERAL = "general guideline for petrol cars, not this car's spec"
REPO = Path(__file__).resolve().parents[3]
WARM_C = 75          # coolant at or above this counts as warm enough for closed-loop fuel trims
HOT_CHECK_C = 105    # worth checking
HOT_STOP_C = 110     # matches guided.COOLANT_STOP_C: stop and let it cool
LEVER_WORDS = {"P", "R", "N", "D", "2", "L", "1", "3", "4", "5", "S", "B"}


def _num(v):
    try:
        f = float(v)
        return f if f == f else None
    except (TypeError, ValueError):
        return None


def _med(xs):
    return statistics.median(xs) if xs else None


def _pct(xs, p):
    if not xs:
        return None
    s = sorted(xs)
    k = max(0, min(len(s) - 1, int(round(p / 100 * (len(s) - 1)))))
    return s[k]


def _f(x, nd=0):
    return "—" if x is None else f"{x:.{nd}f}"


def finding(id, title, verdict, value="", detail="", alternatives=None, next_check=None, basis=GENERAL,
            terms=None, evidence=None):
    return {"id": id, "title": title, "verdict": verdict, "value": value, "detail": detail,
            "alternatives": alternatives or [], "next_check": next_check, "basis": basis,
            "terms": terms or [], "evidence": evidence or {}}


def read_log(path):
    path = Path(path)
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    cols = [c for c in (rows[0].keys() if rows else []) if c not in ("time", "elapsed_s", "note")]
    recs = []
    for r in rows:
        t = _num(r.get("elapsed_s"))
        if t is None:
            continue
        rec = {"t": t, "note": (r.get("note") or "").strip(), "raw": {}}
        for c in cols:
            v = r.get(c)
            n = _num(v)
            if n is not None:
                rec[c] = n
            elif v not in (None, ""):
                rec["raw"][c] = v
        recs.append(rec)
    return recs, cols


def read_info(path):
    """Start/end snapshot from <log>.info.txt: check-engine status, codes, distance since clear."""
    p = Path(path).with_suffix(".info.txt")
    info = {"status": [], "freeze_dtc": [], "dist_clear": [], "protocol": None}
    if not p.exists():
        return info
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("Protocol:"):
            info["protocol"] = line.split(":", 1)[1].strip()
        m = re.match(r"^(STATUS|FREEZE_DTC|DISTANCE_SINCE_DTC_CLEAR)\s+(.*)$", line)
        if m:
            key = {"STATUS": "status", "FREEZE_DTC": "freeze_dtc", "DISTANCE_SINCE_DTC_CLEAR": "dist_clear"}[m.group(1)]
            info[key].append(m.group(2).strip())
    return info


def _closed_loop(rec):
    fs = rec["raw"].get("FUEL_STATUS")
    if fs is None:
        return None
    return str(fs).strip().lower().startswith("closed")


def _lever_track(recs, lever):
    """Lever position at each record, from notes like 'D', 'R', 'AC on; D'. None until the first one."""
    allowed = {x.upper() for x in (lever or [])} or LEVER_WORDS
    cur, out = None, []
    for r in recs:
        for part in (x.strip().upper() for x in r["note"].split(";")):
            if part in allowed:
                cur = part
        out.append(cur)
    return out


def _flag_track(recs, on_re, off_re):
    """On/off state at each record from notes (None until first mentioned)."""
    cur, out = None, []
    for r in recs:
        n = r["note"].lower()
        if re.search(on_re, n):
            cur = True
        elif re.search(off_re, n):
            cur = False
        out.append(cur)
    return out


def _ac_track(recs):
    return _flag_track(recs, r"\bac on\b|\ba/c on\b", r"\bac off\b|\ba/c off\b")


def _elec_track(recs):
    """Electrical load from the dashboard's 'Lights + fan on/off' marks: loads the alternator, so the idle too."""
    return _flag_track(recs, r"lights \+ fan on|lights on", r"lights \+ fan off|lights off")


def _last_before(recs, i, key, max_age=30):
    t = recs[i]["t"]
    for j in range(i, -1, -1):
        if t - recs[j]["t"] > max_age:
            break
        if key in recs[j]:
            return recs[j][key]
    return None


def _overview(recs, cols):
    dur = recs[-1]["t"] - recs[0]["t"] if len(recs) > 1 else 0
    dist, idle_s, moving_s = 0.0, 0.0, 0.0
    for a, b in zip(recs, recs[1:]):
        dt = b["t"] - a["t"]
        if not 0 < dt < 10:
            continue
        va, vb = a.get("SPEED"), b.get("SPEED")
        if va is not None and vb is not None:
            dist += (va + vb) / 2 * dt / 3600
            if va == 0 and (a.get("RPM") or 0) > 300:
                idle_s += dt
            elif va > 0:
                moving_s += dt
    gaps = [b["t"] - a["t"] for a, b in zip(recs, recs[1:]) if b["t"] > a["t"]]
    present = [c for c in cols if any(c in r for r in recs) or any(c in r["raw"] for r in recs)]
    speeds = [r["SPEED"] for r in recs if "SPEED" in r]
    return {"duration_min": round(dur / 60, 1), "distance_km": round(dist, 2), "rows": len(recs),
            "cycle_s": round(_med(gaps), 2) if gaps else None, "idle_min": round(idle_s / 60, 1),
            "moving_min": round(moving_s / 60, 1), "max_speed": max(speeds) if speeds else None,
            "readings": present}


def _safety(recs, out):
    cool = [r["COOLANT_TEMP"] for r in recs if "COOLANT_TEMP" in r]
    if cool:
        mx = max(cool)
        if mx >= HOT_STOP_C:
            out.append(finding("overheat", "Coolant got very hot", "fail", f"max {mx:.0f} °C",
                               "STOP DRIVING if this happens again: pull over, engine off, let it cool, and don't open the "
                               "radiator cap while hot. Check coolant level (cold), fan, and for leaks before driving on.",
                               ["Real overheating (low coolant, fan not running, thermostat stuck shut, water pump)",
                                "Faulty coolant sensor (compare with the dashboard gauge)"],
                               "Coolant level with the engine cold; does the radiator fan run when hot? (guided test: fan)",
                               terms=["Thermostat", "Coolant temperature sensor (ECT)"]))
        elif mx >= HOT_CHECK_C:
            out.append(finding("hot", "Coolant ran hot", "check", f"max {mx:.0f} °C",
                               "Above the usual 80–105 °C. Can be normal briefly in traffic just before the fan kicks in.",
                               next_check="Guided test 'fan': see at what temperature the fan starts and whether it pulls the temperature down."))
    run_v = [r[k] for r in recs if (r.get("RPM") or 0) > 500 for k in ("CONTROL_MODULE_VOLTAGE", "ELM_VOLTAGE") if k in r]
    if run_v:
        v = _med(run_v)
        lo = _pct(run_v, 5)
        if v < 13.0 or lo < 12.2:
            out.append(finding("charging", "Battery not charging well while driving", "check",
                               f"median {v:.2f} V, low {lo:.2f} V",
                               "With the engine running most cars hold about 13.5–14.7 V. Lower suggests the alternator "
                               "isn't charging fully, or heavy electrical load at idle.",
                               ["Alternator or its belt", "Loose battery terminal or earth strap", "Cheap adapter reading low (compare with a multimeter)"],
                               "Guided test 'charging', or a multimeter across the battery at idle with lights and fan on."))
        elif v > 15.0:
            out.append(finding("overcharge", "Charging voltage high", "check", f"median {v:.2f} V",
                               "Above about 15 V can damage the battery and electronics over time.",
                               ["Voltage regulator fault", "Adapter reading high (compare with a multimeter)"]))


def _trims(recs, out):
    pts = {"idle": [], "cruise": []}
    lt_samples = 0
    for i, r in enumerate(recs):
        if "SHORT_FUEL_TRIM_1" not in r:
            continue
        cool = _last_before(recs, i, "COOLANT_TEMP", 120)
        if cool is None or cool < WARM_C or _closed_loop(r) is False:
            continue
        lt = _last_before(recs, i, "LONG_FUEL_TRIM_1", 40)
        if lt is None:
            continue
        lt_samples += 1
        total = r["SHORT_FUEL_TRIM_1"] + lt
        spd, rpm = r.get("SPEED"), r.get("RPM")
        load = _last_before(recs, i, "ENGINE_LOAD", 15)
        if spd == 0 and rpm and 300 < rpm < 1300:
            pts["idle"].append(total)
        elif spd is not None and spd >= 30 and rpm and 1400 <= rpm <= 3800 and (load is None or load < 70):
            pts["cruise"].append(total)
    res = {k: {"n": len(v), "median": round(_med(v), 1) if v else None} for k, v in pts.items()}
    if not any(c in r for r in recs for c in ("SHORT_FUEL_TRIM_1",)):
        return res
    idle, cruise = res["idle"]["median"], res["cruise"]["median"]
    ok_n = res["idle"]["n"] >= 5, res["cruise"]["n"] >= 5
    val = f"warm idle {_f(idle, 1)}% (n={res['idle']['n']}), cruise {_f(cruise, 1)}% (n={res['cruise']['n']})"
    terms = ["Fuel trim (short-term / long-term)", "Vacuum leak"]
    if not any(ok_n):
        out.append(finding("trims", "Fuel trims (short + long)", "unknown", val,
                           "Not enough warm, closed-loop readings. Trims need a warm engine, and samples both at a stop and "
                           "at a steady 40–80 km/h.", next_check="Log a drive that includes warm idling and steady cruising.",
                           terms=terms, evidence=res))
        return res
    alts, nxt = [], None
    if ok_n[0] and ok_n[1] and idle > 10 and cruise < idle - 6:
        v, title = "check", "Lean at idle, better at speed"
        d = ("The ECU adds much more fuel at idle than when cruising. That's the classic sign of unmetered air: a leak "
             "matters most at idle, when the engine's own airflow is small.")
        alts = ["Vacuum leak (most likely with this pattern): hoses, intake gasket, PCV, brake-servo hose",
                "MAP sensor reading low at high vacuum, or its hose cracked",
                "Exhaust leak before the front O2 sensor (also worst at idle)"]
        nxt = "Listen/look for leaks at warm idle; smoke test at a garage. Compare with the guided 'idle-load' test."
    elif ok_n[0] and ok_n[1] and idle > 10 and cruise > 10:
        v, title = "check", "Lean everywhere"
        d = "The ECU is adding over 10% fuel both at idle and cruising."
        alts = ["Weak fuel delivery (filter, pump, regulator)", "Air or pressure sensor reading low",
                "Exhaust leak before the O2 sensor", "Large vacuum leak"]
        nxt = "Check for a code P0171; fuel pressure test at a garage."
    elif ok_n[0] and ok_n[1] and idle < -10 and cruise < -10:
        v, title = "check", "Rich everywhere"
        d = "The ECU is removing over 10% fuel at idle and cruising."
        alts = ["Leaking injector or high fuel pressure", "Sensor bias (coolant reading cold, MAP reading high)",
                "EVAP purge valve stuck open"]
        nxt = "Check coolant reads 80–100 °C warm; smell for fuel (if strong, stop and get it checked)."
    elif ok_n[0] and idle < -10 and (cruise is None or cruise > -6):
        v, title = "check", "Rich at idle only"
        d = "Extra fuel is getting in mainly at idle."
        alts = ["EVAP purge valve leaking", "Leaking injector", "High fuel pressure at idle"]
        nxt = "See whether it's worse just after refuelling (points to EVAP purge)."
    else:
        worst = max((abs(x) for x in (idle, cruise) if x is not None), default=0)
        v = "ok" if worst <= 10 else "check"
        title = "Fuel trims normal" if v == "ok" else "Fuel trims high"
        d = ("Total correction within ±10% where measured: the ECU isn't fighting a big mixture problem." if v == "ok"
             else "Total correction beyond ±10% in one condition; not enough data in the other to see a pattern.")
        if not all(ok_n):
            d += " Only one condition had enough readings, so this is partial."
    out.append(finding("trims", title, v, val, d, alts, nxt, terms=terms, evidence=res))
    return res


def _idle(recs, lever, profile, out):
    spec = (profile or {}).get("idle_rpm_spec")
    track = _lever_track(recs, lever)
    ac = _ac_track(recs)
    elec = _elec_track(recs)
    thr = [r["THROTTLE_POS"] for r in recs if "THROTTLE_POS" in r]
    thr_rest = _pct(thr, 5) if thr else None
    groups, warm_all, cold_all = {}, [], []
    for i, r in enumerate(recs):
        rpm, spd = r.get("RPM"), r.get("SPEED")
        if rpm is None or rpm <= 300 or spd != 0:
            continue
        t = r.get("THROTTLE_POS")
        if t is not None and thr_rest is not None and t > thr_rest + 3:
            continue  # foot on the pedal
        cool = _last_before(recs, i, "COOLANT_TEMP", 120)
        key = (track[i] or "unknown") + (" + AC" if ac[i] else "") + (" + lights/fan" if elec[i] else "")
        if cool is not None and cool >= WARM_C:
            warm_all.append(rpm)
            groups.setdefault(key, []).append(rpm)
        elif cool is not None:
            cold_all.append(rpm)
    by_lever = {k: {"n": len(v), "median": round(_med(v)), "low": round(_pct(v, 5))} for k, v in groups.items() if len(v) >= 3}
    if len(warm_all) < 5:
        if warm_all or cold_all:
            out.append(finding("idle", "Warm idle", "unknown", f"{len(warm_all)} warm idle readings",
                               "Not enough idling with a warm engine to judge the idle."))
        return by_lever
    # The spec is for P/N with everything off; in gear the idle legitimately drops a little, so judge
    # each lever position separately. "Hunting" = spread *within* one position, not between them.
    free = [g for k, g in groups.items() if k in ("P", "N")] or [groups.get("unknown", [])]
    free = [x for g in free for x in g]
    base = _med(free) if len(free) >= 5 else None
    med, lo = _med(warm_all), _pct(warm_all, 5)
    ref = spec or base or med
    basis = f"car.json idle_rpm_spec = {spec} rpm" if spec else GENERAL
    v = "ok"
    d = (f"Warm idle in P/N: {base:.0f} rpm." if base else f"Warm idle median {med:.0f} rpm (lever position not noted).")
    alts, nxt = [], None
    if spec and base and abs(base - spec) > 150:
        v = "check"
        d += f" That's {base - spec:+.0f} rpm from the {spec} rpm spec."
    spreads = {k: _pct(g, 90) - _pct(g, 10) for k, g in groups.items() if len(g) >= 10}
    hunting = {k: s for k, s in spreads.items() if s > 150}
    if hunting:
        v = "check"
        d += " The idle hunts (goes up and down by " + ", ".join(f"{s:.0f} rpm in {k}" for k, s in hunting.items()) + \
             ") more than a healthy engine usually does."
        alts += ["Dirty throttle body / idle air valve", "Vacuum leak", "Idle screw moved, so the ECU's idle control is fighting it"]
    for k, g in by_lever.items():
        if not k.startswith(("D", "R", "2", "L")):
            continue
        drop = (base - g["median"]) if base else None
        if drop is not None:
            d += f" In {k}: {g['median']} rpm ({-drop:+.0f} vs P/N)."
        if g["low"] < 0.75 * ref or (drop is not None and drop > 150):
            v = "check"
            d += f" In {k} the idle sags to {g['low']} rpm at its lowest, a sign the idle control isn't fully making up for the gearbox load."
            alts.append("Idle control not adding enough air under gearbox load (ISC/IAC valve dirty or sticking)")
            nxt = "Guided test 'idle-load': measures how the idle recovers when you select D, R and AC."
    if base is not None and not any(k.startswith(("D", "R")) for k in by_lever):
        d += " No idling in D or R was noted, so the in-gear idle wasn't checked."
    out.append(finding("idle", "Warm idle", v, f"{(base or med):.0f} rpm in P/N (lowest {lo:.0f} overall)", d, list(dict.fromkeys(alts)), nxt, basis=basis,
                       terms=["ISC / IAC (Idle Speed Control / Idle Air Control)", "Idle screw (speed adjusting screw)"],
                       evidence={"by_lever": by_lever, "throttle_rest": thr_rest}))
    if not by_lever or set(by_lever) <= {"unknown"}:
        out.append(finding("lever-notes", "Idle by lever position", "info", "",
                           "Type the lever position as a note when you change it (D, R, N...) and this report splits idle by it."))
    return by_lever


def _stalls(recs, lever, out):
    track = _lever_track(recs, lever)
    ac = _ac_track(recs)
    elec = _elec_track(recs)
    t0 = recs[0]["t"]
    events = []
    last_rpm = None
    for i, r in enumerate(recs):
        rpm = r.get("RPM")
        flagged = "STALL?" in r["note"] or "stalled" in r["note"].lower()  # auto flag, or the passenger's button
        dropped = rpm is not None and rpm < 100 and last_rpm is not None and last_rpm > 300
        if (flagged or dropped) and not (events and r["t"] - events[-1]["t"] < 20):
            before = [x for x in recs[max(0, i - 60):i] if r["t"] - x["t"] <= 15 and x.get("RPM")]
            rp = [x["RPM"] for x in before]
            moving = [x.get("SPEED") for x in before if x.get("SPEED") is not None]
            events.append({
                "t": round(r["t"], 1), "minutes_since_start": round((r["t"] - t0) / 60, 1),
                "coolant": _last_before(recs, i, "COOLANT_TEMP", 120),
                "lever": track[i], "ac": ac[i], "lights_fan": elec[i],
                "rpm_before_min": round(min(rp)) if rp else None,
                "rpm_before_med": round(_med(rp)) if rp else None,
                "was_moving": bool(moving and max(moving) > 3),
                "throttle": _last_before(recs, i, "THROTTLE_POS", 10),
                "notes_near": [x["note"] for x in recs[max(0, i - 30):i + 3] if x["note"] and abs(x["t"] - r["t"]) <= 30],
            })
        if rpm is not None:
            last_rpm = rpm
    if events:
        warm = [e for e in events if e["coolant"] is not None and e["coolant"] >= WARM_C]
        in_gear = [e for e in events if e["lever"] in ("D", "R", "2", "L")]
        pat = []
        if len(warm) == len(events):
            pat.append("all with a warm engine")
        mins = [e["minutes_since_start"] for e in events]
        pat.append("after " + ", ".join(f"{m:.0f}" for m in mins) + " min")
        if in_gear:
            pat.append(f"{len(in_gear)} of {len(events)} in " + "/".join(sorted({e['lever'] for e in in_gear})))
        if any(e["was_moving"] for e in events):
            pat.append("some while coming to a stop")
        out.append(finding("stalls", f"{len(events)} stall(s) in this drive", "fail" if len(events) > 1 else "check",
                           "; ".join(pat),
                           "A stall at a stop is dangerous in traffic: power steering and brake assist fade with the engine off. "
                           "The details below show what led up to each one.",
                           ["Idle control can't cope with gearbox/AC load once warm (ISC/IAC dirty or sticking; idle screw moved)",
                            "Vacuum leak (lean idle)", "Throttle sensor not reading 'closed', so the ECU doesn't control idle",
                            "Sensor cutting out when hot (crank/cam sensor): would usually stall while driving too"],
                           "Guided test 'idle-load' warm, then 'tps'. Compare the RPM just before each stall with normal warm idle.",
                           terms=["Stall", "ISC / IAC (Idle Speed Control / Idle Air Control)"], evidence={"events": events}))
    return events


def _warmup(recs, out):
    cool = [(r["t"], r["COOLANT_TEMP"]) for r in recs if "COOLANT_TEMP" in r]
    if len(cool) < 3:
        return
    t0, c0 = cool[0]
    dur = (cool[-1][0] - t0) / 60
    mx = max(c for _, c in cool)
    if c0 < 45:
        t70 = next((t for t, c in cool if c >= 70), None)
        val = f"{c0:.0f} → {mx:.0f} °C; 70 °C after {'—' if t70 is None else f'{(t70 - t0) / 60:.1f} min'}"
        if t70 is None and dur > 15 and mx < 70:
            out.append(finding("warmup", "Engine stayed cool", "check", val,
                               "More than 15 minutes without reaching 70 °C. A thermostat stuck open is the usual reason; very "
                               "cold weather with gentle driving can also do it.",
                               ["Thermostat stuck open", "Coolant sensor reading low", "Very cold weather + mostly idling"],
                               "Guided test 'warmup' from a cold start; is the heater weak?", terms=["Thermostat"]))
        else:
            out.append(finding("warmup", "Warm-up", "info", val, "Cold start in this log. Guided test 'warmup' judges it in detail."))
    elif dur > 15 and mx < 75:
        out.append(finding("warmup", "Engine ran cool", "check", f"max {mx:.0f} °C",
                           "Started warm but never reached 75 °C.", ["Thermostat stuck open", "Coolant sensor reading low"],
                           "Guided test 'warmup'.", terms=["Thermostat"]))


def _o2_quick(recs, out):
    vals = [r["O2_B1S1"] for i, r in enumerate(recs) if "O2_B1S1" in r
            and (_last_before(recs, i, "COOLANT_TEMP", 120) or 0) >= WARM_C and (r.get("RPM") or 0) > 1200]
    if len(vals) < 10:
        return
    lo, hi = _pct(vals, 5), _pct(vals, 95)
    if hi - lo < 0.3:
        out.append(finding("o2", "Front O2 sensor barely moves", "check", f"{lo:.2f}–{hi:.2f} V while warm and driving",
                           "A working narrowband sensor swings across 0.45 V. Stuck high = rich, stuck low = lean or a dead sensor. "
                           "Logs sample slowly, so run the guided O2 test before deciding.",
                           ["Sensor worn/dead", "Real rich or lean condition", "Wideband sensor reported differently"],
                           "Guided test 'o2'.", terms=["O2 sensor (oxygen sensor / lambda sensor)"]))


def _driving(recs, out, ov):
    thr = [r["THROTTLE_POS"] for r in recs if "THROTTLE_POS" in r]
    if thr:
        rest = _pct(thr, 5)
        hard, inside = 0, False
        for x in thr:
            if x - rest >= 50 and not inside:
                hard += 1
            inside = x - rest >= 50
        out.append(finding("style", "Driving style", "info",
                           f"{hard} hard-throttle moment(s); idling {ov['idle_min']} of {ov['duration_min']} min",
                           "Hard throttle (more than half-way past rest) makes an automatic hold low gears longer and kick down. "
                           "Idling uses fuel for zero distance.", basis="our own definition, for comparing drives",
                           terms=["Kick-down"]))
    fuel_l, ok = 0.0, False
    for a, b in zip(recs, recs[1:]):
        dt = b["t"] - a["t"]
        if not 0 < dt < 10:
            continue
        if "FUEL_RATE" in a:
            fuel_l += a["FUEL_RATE"] * dt / 3600
            ok = True
        elif "MAF" in a:
            fuel_l += a["MAF"] / 14.7 / 740 * dt  # g/s air → g/s fuel → L (petrol ~740 g/L)
            ok = True
    if ok and fuel_l > 0:
        kmpl = ov["distance_km"] / fuel_l if ov["distance_km"] > 0.5 else None
        out.append(finding("fuel", "Fuel used (estimate)", "info",
                           f"{fuel_l:.2f} L" + (f", {kmpl:.1f} km/L" if kmpl else ""),
                           "From the car's air flow (MAF ÷ 14.7) or fuel rate. Assumes the ideal mixture, so it reads a little "
                           "low under hard acceleration. Compare drives with each other rather than with the brochure.",
                           basis="estimate: stoichiometric 14.7:1, petrol 0.74 kg/L"))


def _codes(info, out):
    st = " ".join(info["status"])
    m = re.findall(r"MIL on: (True|False), stored codes: (\d+)", st)
    if m:
        mil, n = m[-1][0] == "True", int(m[-1][1])
        v = "fail" if mil else ("check" if n else "ok")
        out.append(finding("codes", "Check-engine light and codes", v,
                           f"light {'ON' if mil else 'off'}, {n} stored code(s)",
                           "Read the codes with scan.py, and look each one up on the Codes tab." if n else "No stored codes at the time of the log."))
    dc = [x for x in (_num(re.sub(r"[^\d.]", "", s)) for s in info["dist_clear"]) if x is not None]
    if dc and dc[0] < 200:
        out.append(finding("cleared", "Codes cleared recently", "info", f"{dc[0]:.0f} km since codes were cleared",
                           "Codes were cleared (or the battery disconnected) recently, so some self-tests may not have run "
                           "yet and older faults won't show. Worth knowing if the car was just bought.",
                           next_check="Guided test 'monitors' shows which self-tests are complete."))


def _series(recs, names, limit=600):
    """Downsampled chart data. Slow readings (asked for every ~10 s) are carried forward up to 30 s,
    so their lines join up; a longer gap stays a gap rather than an invented value."""
    step = max(1, len(recs) // limit)
    out = {"t": [round(r["t"], 1) for r in recs[::step]]}
    for n in names:
        if not any(n in r for r in recs):
            continue
        last, last_t, filled = None, None, []
        for r in recs:
            if n in r:
                last, last_t = r[n], r["t"]
            filled.append(last if last_t is not None and r["t"] - last_t <= 30 else None)
        out[n] = filled[::step]
    marks = [{"t": round(r["t"], 1), "note": r["note"]} for r in recs if r["note"]]
    return out, marks


def _is_private(path):
    """True for anything under a private/ folder inside this repo (VINs, registration live there)."""
    p = Path(path).resolve()
    try:
        rel = p.relative_to(REPO)
    except ValueError:
        return "private" in Path(path).parts and not Path(path).is_absolute()
    return "private" in rel.parts


def analyse(csv_path, profile=None):
    path = Path(csv_path)
    if _is_private(path):
        raise ValueError("Refusing to read from a car's private/ folder")
    recs, cols = read_log(path)
    if len(recs) < 5:
        return {"file": path.name, "error": "Too few readings in this log to analyse."}
    lever = (profile or {}).get("lever")
    ov = _overview(recs, cols)
    safety, findings = [], []
    _safety(recs, safety)
    trims = _trims(recs, findings)
    stalls = _stalls(recs, lever, findings)
    idle = _idle(recs, lever, profile, findings)
    _warmup(recs, findings)
    _o2_quick(recs, findings)
    _codes(read_info(path), findings)
    _driving(recs, findings, ov)
    rank = {"fail": 0, "check": 1, "unknown": 2, "info": 3, "ok": 4}
    findings.sort(key=lambda f: rank.get(f["verdict"], 5))
    series, marks = _series(recs, ["RPM", "SPEED", "COOLANT_TEMP", "THROTTLE_POS", "SHORT_FUEL_TRIM_1",
                                   "LONG_FUEL_TRIM_1", "O2_B1S1", "INTAKE_PRESSURE"])
    meta = {}
    sj = path.with_suffix(".session.json")
    if sj.exists():
        try:
            m = json.loads(sj.read_text(encoding="utf-8"))
            meta = {k: m.get(k) for k in ("label", "started", "odometer_km", "protocol") if k in m}
        except ValueError:
            pass
    return {"file": path.name, "session": meta, "car": (profile or {}).get("name"), "overview": ov,
            "safety": safety, "findings": findings, "stalls": stalls, "idle_by_lever": idle, "trims": trims,
            "series": series, "marks": marks,
            "caveat": "Automatic analysis of one drive. Limits are general guidelines unless marked as this car's spec; "
                      "treat 'check' as 'worth a closer look', not a diagnosis."}
