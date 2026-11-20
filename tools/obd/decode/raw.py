"""Decode what the adapter actually sends back: raw hex bytes → values, showing the maths.

    decode_raw("41 0C 1A F8") -> {mode, pid, name, value, unit, steps[...], bytes, ...}

An OBD request is two hex bytes: mode + PID, e.g. "01 0C" = "mode 01 (live data), PID 0C (RPM)".
The reply starts with mode + 0x40 (so 41 for mode 01), then the PID, then data bytes called
A, B, C, D. Each PID has a fixed formula (SAE J1979), e.g. RPM = (256·A + B) / 4.

Accepts replies with or without headers: CAN ("7E8 04 41 0C 1A F8") and K-line / ISO 9141
("48 6B 10 41 0C 1A F8 9C", header + checksum) are both found by locating the reply's mode byte.
Also: mode 02 (freeze frame), modes 03/07/0A (stored / pending / permanent codes), PID 01
(check-engine light + self-test status), and the "PIDs supported" bitmaps (PID 00, 20, 40...).
"""

from __future__ import annotations

import re

from .dtc import from_bytes

# PID → (name, bytes, unit, formula text, function(A, B, C, D) -> value)
PIDS = {
    0x04: ("ENGINE_LOAD", 1, "%", "A × 100 / 255", lambda A, *_: A * 100 / 255),
    0x05: ("COOLANT_TEMP", 1, "°C", "A − 40", lambda A, *_: A - 40),
    0x06: ("SHORT_FUEL_TRIM_1", 1, "%", "(A − 128) × 100 / 128", lambda A, *_: (A - 128) * 100 / 128),
    0x07: ("LONG_FUEL_TRIM_1", 1, "%", "(A − 128) × 100 / 128", lambda A, *_: (A - 128) * 100 / 128),
    0x08: ("SHORT_FUEL_TRIM_2", 1, "%", "(A − 128) × 100 / 128", lambda A, *_: (A - 128) * 100 / 128),
    0x09: ("LONG_FUEL_TRIM_2", 1, "%", "(A − 128) × 100 / 128", lambda A, *_: (A - 128) * 100 / 128),
    0x0A: ("FUEL_PRESSURE", 1, "kPa", "A × 3", lambda A, *_: A * 3),
    0x0B: ("INTAKE_PRESSURE", 1, "kPa", "A", lambda A, *_: A),
    0x0C: ("RPM", 2, "rpm", "(256 × A + B) / 4", lambda A, B, *_: (256 * A + B) / 4),
    0x0D: ("SPEED", 1, "km/h", "A", lambda A, *_: A),
    0x0E: ("TIMING_ADVANCE", 1, "° before TDC", "A / 2 − 64", lambda A, *_: A / 2 - 64),
    0x0F: ("INTAKE_TEMP", 1, "°C", "A − 40", lambda A, *_: A - 40),
    0x10: ("MAF", 2, "g/s", "(256 × A + B) / 100", lambda A, B, *_: (256 * A + B) / 100),
    0x11: ("THROTTLE_POS", 1, "%", "A × 100 / 255", lambda A, *_: A * 100 / 255),
    0x1F: ("RUN_TIME", 2, "s", "256 × A + B", lambda A, B, *_: 256 * A + B),
    0x21: ("DISTANCE_W_MIL", 2, "km", "256 × A + B", lambda A, B, *_: 256 * A + B),
    0x2E: ("EVAPORATIVE_PURGE", 1, "%", "A × 100 / 255", lambda A, *_: A * 100 / 255),
    0x2F: ("FUEL_LEVEL", 1, "%", "A × 100 / 255", lambda A, *_: A * 100 / 255),
    0x30: ("WARMUPS_SINCE_DTC_CLEAR", 1, "count", "A", lambda A, *_: A),
    0x31: ("DISTANCE_SINCE_DTC_CLEAR", 2, "km", "256 × A + B", lambda A, B, *_: 256 * A + B),
    0x33: ("BAROMETRIC_PRESSURE", 1, "kPa", "A", lambda A, *_: A),
    0x42: ("CONTROL_MODULE_VOLTAGE", 2, "V", "(256 × A + B) / 1000", lambda A, B, *_: (256 * A + B) / 1000),
    0x43: ("ABSOLUTE_LOAD", 2, "%", "(256 × A + B) × 100 / 255", lambda A, B, *_: (256 * A + B) * 100 / 255),
    0x44: ("COMMANDED_EQUIV_RATIO", 2, "ratio", "(256 × A + B) × 2 / 65536", lambda A, B, *_: (256 * A + B) * 2 / 65536),
    0x45: ("RELATIVE_THROTTLE_POS", 1, "%", "A × 100 / 255", lambda A, *_: A * 100 / 255),
    0x46: ("AMBIANT_AIR_TEMP", 1, "°C", "A − 40", lambda A, *_: A - 40),
    0x47: ("THROTTLE_POS_B", 1, "%", "A × 100 / 255", lambda A, *_: A * 100 / 255),
    0x49: ("ACCELERATOR_POS_D", 1, "%", "A × 100 / 255", lambda A, *_: A * 100 / 255),
    0x4C: ("THROTTLE_ACTUATOR", 1, "%", "A × 100 / 255", lambda A, *_: A * 100 / 255),
    0x5C: ("OIL_TEMP", 1, "°C", "A − 40", lambda A, *_: A - 40),
    0x5E: ("FUEL_RATE", 2, "L/h", "(256 × A + B) / 20", lambda A, B, *_: (256 * A + B) / 20),
}
for i in range(8):  # PIDs 14–1B: narrowband O2 sensors. A = voltage, B = short-term trim (FF = not used)
    bank, sensor = (1, i + 1) if i < 4 else (2, i - 3)
    PIDS[0x14 + i] = (f"O2_B{bank}S{sensor}", 2, "V", "A / 200  (B = sensor's fuel trim: (B − 128) × 100 / 128)",
                      lambda A, *_: A / 200)

FUEL_STATUS = {1: "Open loop: engine not warm enough yet", 2: "Closed loop: using the O2 sensor",
               4: "Open loop: high load or coasting (fuel cut)", 8: "Open loop: system fault",
               16: "Closed loop, but a feedback fault (e.g. one O2 sensor)"}
OBD_STANDARDS = {1: "OBD-II (California ARB)", 2: "OBD (US EPA)", 3: "OBD and OBD-II", 4: "OBD-I",
                 5: "Not OBD compliant", 6: "EOBD (Europe)", 7: "EOBD and OBD-II", 8: "EOBD and OBD",
                 9: "EOBD, OBD and OBD-II", 10: "JOBD (Japan)", 11: "JOBD and OBD-II", 12: "JOBD and EOBD",
                 13: "JOBD, EOBD and OBD-II"}
SPARK_MONITORS = ["Catalyst", "Heated catalyst", "Evaporative system (EVAP)", "Secondary air system",
                  "A/C refrigerant (obsolete)", "Oxygen sensor", "Oxygen sensor heater", "EGR system"]
COMPRESSION_MONITORS = ["NMHC catalyst", "NOx/SCR aftertreatment", "Reserved", "Boost pressure",
                        "Reserved", "Exhaust gas sensor", "PM filter", "EGR and/or VVT system"]
CONTINUOUS = ["Misfire", "Fuel system", "Components"]
SPECIAL = {0x01: "STATUS", 0x02: "FREEZE_DTC", 0x03: "FUEL_STATUS", 0x13: "O2_SENSORS", 0x1C: "OBD_COMPLIANCE"}
REPLY_MODES = {0x41: 1, 0x42: 2, 0x43: 3, 0x47: 7, 0x4A: 0x0A, 0x49: 9}


class RawError(ValueError):
    pass


def _bytes(text):
    """Hex text → list of byte strings. Accepts '41 0C 1A F8', '410C1AF8', with or without a 3-char CAN id."""
    s = re.sub(r"(?i)\b(searching\.\.\.|no data|stopped|>)", " ", str(text or ""))
    toks = re.findall(r"[0-9A-Fa-f]+", s)
    if not toks:
        raise RawError("No hex found. Paste a reply like: 41 0C 1A F8")
    out, header = [], None
    if len(toks) > 1 and len(toks[0]) == 3:        # 11-bit CAN id, e.g. 7E8
        header = toks.pop(0).upper()
    for t in toks:
        if len(t) % 2:
            raise RawError(f"'{t}' isn't whole bytes: each byte is two hex digits")
        out += [t[i:i + 2].upper() for i in range(0, len(t), 2)]
    return out, header


def _bits(byte):
    return format(byte, "08b")


def _status(A, B, C, D):
    """Mode 01 PID 01: check-engine light, code count, readiness monitors (SAE J1979)."""
    mil = bool(A & 0x80)
    count = A & 0x7F
    compression = bool(B & 0x08)
    names = COMPRESSION_MONITORS if compression else SPARK_MONITORS
    monitors = []
    for i, n in enumerate(CONTINUOUS):
        if B & (1 << i):
            monitors.append({"name": n, "type": "continuous", "complete": not (B & (1 << (i + 4)))})
    for i, n in enumerate(names):
        if C & (1 << i):
            monitors.append({"name": n, "type": "once per drive", "complete": not (D & (1 << i))})
    steps = [
        f"A = {A:02X} = {_bits(A)}: top bit = check-engine light {'ON' if mil else 'off'}; other 7 bits = {count} stored code(s)",
        f"B = {B:02X} = {_bits(B)}: bit 3 = {'compression (diesel)' if compression else 'spark (petrol)'} engine; "
        "bits 0–2 = continuous tests supported, bits 4–6 = those not yet complete",
        f"C = {C:02X} = {_bits(C)}: which once-per-drive tests this car has (bit 0 = {names[0]} … bit 7 = {names[7]})",
        f"D = {D:02X} = {_bits(D)}: a 1 bit means that test is NOT yet complete",
    ]
    incomplete = [m["name"] for m in monitors if not m["complete"]]
    return {"mil": mil, "dtc_count": count, "engine": "compression" if compression else "spark",
            "monitors": monitors, "incomplete": incomplete}, steps


def _supported(base, data):
    pids = []
    for i, byte in enumerate(data[:4]):
        for bit in range(8):
            if byte & (0x80 >> bit):
                pids.append(base + i * 8 + bit + 1)
    steps = [f"Each of the 32 bits stands for one PID, starting at {base + 1:02X}. A 1 means 'supported'.",
             " ".join(_bits(b) for b in data[:4])]
    names = [{"pid": f"{p:02X}", "name": PIDS[p][0] if p in PIDS else SPECIAL.get(p) or (
        "next bitmap (more PIDs)" if p % 32 == 0 else None)} for p in pids]
    return {"supported": names, "more_follow": bool(pids and pids[-1] == base + 32)}, steps


def _decode_pid(mode, pid, data):
    """One mode 01 / 02 value."""
    if pid in (0x00, 0x20, 0x40, 0x60, 0x80, 0xA0, 0xC0):
        val, steps = _supported(pid, data)
        return dict(name=f"PIDS_SUPPORTED_{pid + 1:02X}_{pid + 32:02X}", value=val, unit="", formula="bitmap", steps=steps), 4
    if pid == 0x01:
        if len(data) < 4:
            raise RawError("PID 01 needs 4 data bytes (A B C D)")
        val, steps = _status(*data[:4])
        return dict(name="STATUS", value=val, unit="", formula="bit fields", steps=steps), 4
    if pid == 0x02 and mode == 2:
        code = from_bytes(data[0], data[1]) if len(data) >= 2 else None
        return dict(name="FREEZE_DTC", value=code if code != "P0000" else None, unit="",
                    formula="2 bytes → code", steps=[f"{data[0]:02X} {data[1]:02X} → {code}"]), 2
    if pid == 0x03:
        st = FUEL_STATUS.get(data[0], f"unknown ({data[0]})")
        return dict(name="FUEL_STATUS", value=st, unit="", formula="A = one bit set",
                    steps=[f"A = {data[0]:02X} = {_bits(data[0])} → {st}"]), 2
    if pid == 0x1C:
        st = OBD_STANDARDS.get(data[0], f"other ({data[0]})")
        return dict(name="OBD_COMPLIANCE", value=st, unit="", formula="A = standard number",
                    steps=[f"A = {data[0]:02X} = {data[0]} → {st}"]), 1
    if pid == 0x13:
        present = [f"B{1 + (i >= 4)}S{(i % 4) + 1}" for i in range(8) if data[0] & (1 << i)]
        return dict(name="O2_SENSORS", value=present, unit="", formula="bits 0–3 bank 1, 4–7 bank 2",
                    steps=[f"A = {_bits(data[0])} → sensors at {', '.join(present) or 'none'}"]), 1
    if pid not in PIDS:
        raise RawError(f"PID {pid:02X} isn't in our formula list yet")
    name, n, unit, formula, fn = PIDS[pid]
    if len(data) < n:
        raise RawError(f"PID {pid:02X} ({name}) needs {n} data byte(s), got {len(data)}")
    args = list(data[:n]) + [0] * (4 - n)
    value = round(fn(*args), 3)
    letters = "ABCD"[:n]
    main_formula = formula.split("  (")[0]
    sub = main_formula
    for L, v in zip(letters, data[:n]):
        sub = re.sub(rf"\b{L}\b", str(v), sub)
    steps = [", ".join(f"{L} = {b:02X} hex = {b}" for L, b in zip(letters, data[:n])),
             f"{name} = {formula}", f"= {sub}", f"= {value} {unit}"]
    out = dict(name=name, value=value, unit=unit, formula=formula, steps=steps)
    if 0x14 <= pid <= 0x1B and n == 2:
        out["sensor_trim"] = None if data[1] == 0xFF else round((data[1] - 128) * 100 / 128, 1)
    return out, n


def decode_raw(text):
    raw, header = _bytes(text)
    vals = [int(b, 16) for b in raw]
    idx = next((i for i, v in enumerate(vals) if v in REPLY_MODES), None)
    if idx is None:
        if vals and vals[0] == 0x7F:
            raise RawError("7F = negative reply: the ECU refused the request (often 'not supported').")
        raise RawError("Couldn't find a reply byte (41, 42, 43, 47, 4A...). Is this the car's reply, not the request?")
    before = raw[:idx]
    mode = REPLY_MODES[vals[idx]]
    data = vals[idx + 1:]
    res = {"input": " ".join(raw), "mode": f"{mode:02X}", "reply_byte": raw[idx],
           "framing": _framing(header, before),
           "intro": f"{raw[idx]} = mode {mode:02X} + 40 (a reply to a mode {mode:02X} request)."}
    # Each byte and its job, for the page's colour-coded byte strip.
    roles = ([(header, "hdr", "CAN id")] if header else []) + \
            [(b, "hdr", "length" if header and i == len(before) - 1 else "header") for i, b in enumerate(before)] + \
            [(raw[idx], "mode", "mode+40")]
    res["roles"] = roles
    if mode in (1, 2):
        if not data:
            raise RawError("No PID after the mode byte")
        pid = data[0]
        rest = data[2:] if mode == 2 else data[1:]
        if mode == 2:
            res["frame"] = data[1] if len(data) > 1 else None
            res["intro"] += " Mode 02 = freeze frame: the readings saved when a code was set."
        dec, used = _decode_pid(mode, pid, rest)
        res.update(pid=f"{pid:02X}", **dec)
        roles += [(raw[idx + 1], "pid", "PID")]
        k = idx + 2
        if mode == 2:
            roles.append((raw[k], "frame", "frame no."))
            k += 1
        for j in range(used):
            if k + j < len(raw):
                roles.append((raw[k + j], "data", "ABCD"[j] if j < 4 else "data"))
        roles += [(b, "extra", "extra") for b in raw[k + used:]]
        leftover = rest[used:]
        if leftover:
            res["leftover"] = " ".join(f"{b:02X}" for b in leftover)
            res["leftover_note"] = ("Extra bytes after the value: on K-line (with headers on) the last one is a checksum; "
                                    "on CAN it's padding.")
    elif mode in (3, 7, 0x0A):
        kind = {3: "stored", 7: "pending", 0x0A: "permanent"}[mode]
        steps = []
        k = idx + 1
        if header or len(data) % 2:   # CAN: first byte = number of codes
            steps.append(f"First byte {data[0]:02X} = {data[0]} code(s) (CAN replies start with a count)")
            data = data[1:]
            roles.append((raw[k], "pid", "count"))
            k += 1
        roles += [(b, "data", "code") for b in raw[k:]]
        codes = []
        for i in range(0, len(data) - 1, 2):
            a, b = data[i], data[i + 1]
            if a == 0 and b == 0:
                continue
            c = from_bytes(a, b)
            letter_bits = (a >> 6) & 3
            steps.append(f"{a:02X} {b:02X}: first 2 bits {letter_bits:02b} → '{c[0]}', next 2 bits → '{c[1]}', "
                         f"rest of byte → '{c[2]}', second byte → '{c[3:]}' = {c}")
            codes.append(c)
        if not codes:
            steps.append("All zeros: no codes.")
        res.update(name=f"{kind.upper()}_DTCS", value=codes, unit="", formula="2 bytes per code", steps=steps)
        res["intro"] += f" These are {kind} trouble codes."
    else:
        roles += [(b, "extra", "") for b in raw[idx + 1:]]
        res.update(name="VEHICLE_INFO", value=None, steps=["Mode 09 is vehicle information (VIN, calibration IDs). "
                                                           "We don't decode it here: the VIN is private."])
    res["roles"] = [{"hex": h, "role": r, "label": l} for h, r, l in roles]
    return res


def _framing(header, before):
    if header:
        return f"CAN: {header} is the sender's id (7E8 = engine ECU); the byte after it is the length."
    if len(before) == 3:
        return "K-line / ISO 9141 or KWP2000 with headers: 3 header bytes (priority, receiver, sender); the last byte is a checksum."
    if before:
        return f"{len(before)} byte(s) before the reply: header or length byte."
    return "No header (the adapter's default: headers off)."


EXAMPLES = [
    ("41 0C 1A F8", "RPM: two bytes"),
    ("41 05 7B", "Coolant temperature"),
    ("41 06 8A", "Short-term fuel trim"),
    ("41 14 52 80", "Front O2 sensor"),
    ("41 01 81 07 65 04", "Check-engine light and self-tests"),
    ("43 01 71 03 01 00 00", "Stored codes (K-line style)"),
    ("7E8 06 41 00 BE 3E B8 11", "PIDs supported (CAN, with header)"),
    ("48 6B 10 41 0B 23 C6", "Intake pressure (K-line with header and checksum)"),
    ("42 0C 00 0D 48", "Freeze frame: RPM when the code was set"),
]
