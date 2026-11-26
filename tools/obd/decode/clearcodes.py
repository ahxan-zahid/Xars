"""Clear the engine's trouble codes (OBD mode 04), safely. This is the ONLY part of the decoder that writes to the car.

What mode 04 erases on the engine ECU (SAE J1979): stored and pending codes, the freeze frame, the self-test
(readiness monitor) results, mode 06 test results and the "distance since codes cleared" count. Some ECUs also
reset learned values (e.g. long-term fuel trim, idle learning). It does NOT fix anything: if the fault is still
there, the code comes back. It doesn't reach ABS, airbag or (on many cars) gearbox computers.

So the rules here:
1. Read everything first and save it: <car>/obd/logs/<time>_codes-before-clear.json. (No VIN: never read.)
2. Refuse unless the engine is OFF with the key ON (RPM 0) and the car is not moving. Most ECUs require
   this anyway and answer "conditions not correct" otherwise.
3. Refuse if there is nothing to clear (light off, no stored or pending codes): clearing would only wipe the
   self-test results, and the car would then fail an emissions check until they rerun.
4. Require the exact confirmation word (CONFIRM_WORD), typed by the person.
5. Afterwards, read again, compare, and save <time>_codes-after-clear.json. Report what really happened.

    snap = snapshot(conn)                    # read-only
    blockers(snap)                           # [] means clearing is allowed
    result = clear(conn, car_dir, confirm)   # does 1–5; returns a dict, never raises for car-side failures

`conn` is a python-OBD connection. Nothing here opens or closes it.
"""

from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path

from . import dtc

CONFIRM_WORD = "CLEAR"

WHAT_IT_ERASES = [
    "Stored and pending trouble codes",
    "The freeze frame (the readings saved when each code was set)",
    "Self-test (readiness monitor) results: they restart as 'not complete' and need normal driving to run again",
    "Distance and warm-ups since codes were cleared",
    "On some cars: learned values (fuel trims, idle). The engine may idle or run a little differently for a few drives",
]
WHEN_IT_MAKES_SENSE = [
    "After a repair, to check the fault really is fixed (if the code comes back, it isn't)",
    "After you have written down the code and freeze frame, and know what caused it",
]
WHEN_NOT = [
    "Before diagnosing: it destroys the evidence",
    "Before an emissions test or a sale: incomplete self-tests show it, and hiding faults is unsafe",
    "With the check-engine light flashing: that's a severe misfire. Stop driving; clearing won't help",
]

FREEZE_READINGS = ["DTC_FUEL_STATUS", "DTC_ENGINE_LOAD", "DTC_COOLANT_TEMP", "DTC_SHORT_FUEL_TRIM_1",
                   "DTC_LONG_FUEL_TRIM_1", "DTC_INTAKE_PRESSURE", "DTC_RPM", "DTC_SPEED", "DTC_TIMING_ADVANCE",
                   "DTC_INTAKE_TEMP", "DTC_MAF", "DTC_THROTTLE_POS"]


def _obd():
    import obd  # python-OBD, only needed when talking to a car
    return obd


def _val(resp):
    if resp is None or resp.is_null():
        return None
    v = resp.value
    if hasattr(v, "magnitude"):
        return round(float(v.magnitude), 3)
    return v


def _codes(resp):
    """python-OBD DTC list [(code, description)] → [code]."""
    v = _val(resp)
    if not v:
        return []
    out = []
    for item in v:
        code = item[0] if isinstance(item, (tuple, list)) else item
        if code and code != "P0000":
            out.append(str(code))
    return out


def _status(resp):
    s = _val(resp)
    if s is None or not hasattr(s, "MIL"):
        return None
    tests = []
    for name, t in vars(s).items():
        if getattr(t, "available", False):
            tests.append({"name": name.replace("_", " ").title(), "complete": bool(t.complete)})
    return {"mil": bool(s.MIL), "dtc_count": int(s.DTC_count), "monitors": tests,
            "incomplete": [t["name"] for t in tests if not t["complete"]]}


def snapshot(conn):
    """Everything worth keeping before a clear. Read-only. Never reads mode 09 (VIN)."""
    obd = _obd()
    q = conn.query
    c = obd.commands
    snap = {
        "time": datetime.now().isoformat(timespec="seconds"),
        "protocol": conn.protocol_name() if hasattr(conn, "protocol_name") else None,
        "status": _status(q(c.STATUS)),
        "stored": _codes(q(c.GET_DTC)),
        "pending": _codes(q(c.GET_CURRENT_DTC, force=True)),
        "freeze_frame_code": None,
        "freeze_frame": {},
        "rpm": _val(q(c.RPM)),
        "speed": _val(q(c.SPEED)),
        "battery_v": _val(q(c.ELM_VOLTAGE)),
        "distance_since_clear_km": None,
        "warmups_since_clear": None,
        "distance_with_mil_km": None,
    }
    sup = getattr(conn, "supported_commands", set())
    for key, name in (("distance_since_clear_km", "DISTANCE_SINCE_DTC_CLEAR"),
                      ("warmups_since_clear", "WARMUPS_SINCE_DTC_CLEAR"), ("distance_with_mil_km", "DISTANCE_W_MIL")):
        if name in c and c[name] in sup:
            snap[key] = _val(q(c[name]))
    if "FREEZE_DTC" in c and c.FREEZE_DTC in sup:
        ff = _val(q(c.FREEZE_DTC))
        code = ff[0] if isinstance(ff, (tuple, list)) else ff
        snap["freeze_frame_code"] = code if code and code != "P0000" else None
    for name in FREEZE_READINGS:
        if name in c and c[name] in sup:
            v = _val(q(c[name]))
            if v is not None:
                snap["freeze_frame"][name[4:]] = v if isinstance(v, (int, float)) else str(v)
    snap["codes_explained"] = {code: {"title": d.get("title"), "severity": d.get("severity"),
                                      "stop_driving": d.get("stop_driving")}
                               for code in snap["stored"] + snap["pending"] for d in [dtc.describe(code)]}
    return snap


def blockers(snap):
    """Reasons not to clear now. Empty list = allowed."""
    out = []
    if snap.get("rpm") is None and snap.get("status") is None:
        out.append("The car isn't answering. Check the ignition is ON and the adapter is connected.")
    if (snap.get("rpm") or 0) > 0:
        out.append("The engine is running. Switch it OFF, then turn the key back to ON (dashboard lights on, engine off).")
    if (snap.get("speed") or 0) > 0:
        out.append("The car is moving. Clear codes only when parked.")
    st = snap.get("status") or {}
    if not st.get("mil") and not st.get("dtc_count") and not snap.get("stored") and not snap.get("pending"):
        out.append("There is nothing to clear: the check-engine light is off and there are no stored or pending codes. "
                   "Clearing now would only wipe the self-test results.")
    return out


def _save(car_dir, snap, label):
    d = Path(car_dir) / "obd" / "logs"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{datetime.now():%Y-%m-%d_%H%M%S}_codes-{label}.json"
    p.write_text(json.dumps(snap, indent=2, default=str) + "\n", encoding="utf-8")
    return p


def _reply(resp):
    """Interpret the raw reply to mode 04: 44 = done; 7F 04 xx = refused (with reason)."""
    msgs = getattr(resp, "messages", None) or []
    for m in msgs:
        data = bytes(getattr(m, "data", b"") or b"")
        if data[:1] == b"\x44":
            return "accepted", "The ECU confirmed (reply 44)."
        if data[:2] == b"\x7f\x04":
            nrc = data[2] if len(data) > 2 else None
            why = {0x22: "conditions not correct (usually: engine running, or car moving)",
                   0x11: "service not supported", 0x12: "not supported", 0x31: "request out of range"}.get(nrc, "refused")
            return "refused", f"The ECU refused (7F 04 {nrc:02X}: {why})." if nrc is not None else "The ECU refused."
    return "unknown", "No clear reply from the ECU. Checking the result by reading again."


def clear(conn, car_dir, confirm, wait_s=2.0):
    """Clear codes if every rule passes. Returns {done, outcome, message, before_file, after_file, before, after}."""
    if Path(car_dir).name == "private" or "private" in Path(car_dir).parts:
        raise ValueError("car_dir must be the car folder")
    before = snapshot(conn)  # read again right before clearing: things may have changed since the preview
    result = {"done": False, "before": before, "before_file": None, "after": None, "after_file": None}
    bl = blockers(before)
    if bl:
        result.update(outcome="blocked", message=" ".join(bl), blockers=bl)
        return result
    if (confirm or "").strip() != CONFIRM_WORD:
        result.update(outcome="not_confirmed", message=f"Not cleared: type {CONFIRM_WORD} to confirm.")
        return result
    result["before_file"] = str(_save(car_dir, before, "before-clear"))  # the evidence, saved before anything is erased

    obd = _obd()
    state, msg = _reply(conn.query(obd.commands.CLEAR_DTC))
    time.sleep(wait_s)
    after = snapshot(conn)
    result["after"] = after
    result["after_file"] = str(_save(car_dir, after, "after-clear"))
    st = after.get("status") or {}
    cleared = not after["stored"] and not st.get("mil") and not st.get("dtc_count")
    if state == "refused":
        outcome = "refused"
    elif cleared:
        outcome = "cleared"
        msg += " Codes and the check-engine light are now clear."
        if after["pending"]:
            msg += f" Pending code(s) still reported: {', '.join(after['pending'])}."
    else:
        outcome = "came_back" if state == "accepted" else "not_cleared"
        msg += (" But codes are still reported: " + ", ".join(after["stored"]) + "." if after["stored"]
                else " But the check-engine light is still on.")
        msg += " The fault may still be present (some codes return immediately), or this ECU needs the maker's tool."
    result.update(done=outcome == "cleared", outcome=outcome, message=msg)
    result["next"] = ("Drive normally for a few days and read codes again. If the same code returns, the fault is still "
                      "there. Self-tests will show 'not complete' until they rerun.")
    return result


def guidance():
    return {"confirm_word": CONFIRM_WORD, "erases": WHAT_IT_ERASES, "when": WHEN_IT_MAKES_SENSE, "when_not": WHEN_NOT}
