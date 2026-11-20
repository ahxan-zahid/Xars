# Why cars with the same engine size use different amounts of fuel

Written 2026-11-20. General knowledge; numbers are typical ranges, not specs for any one car.

## The chain

Fuel energy → **engine** (how much of it becomes turning force) → **gearbox** (does it keep the engine in its efficient zone?) → **the car** (how much force it needs to move).

**Displacement (cc)** only tells you the total size of the cylinders. It says nothing about how well each link in that chain works. Two 660 cc engines can differ a lot in efficiency.

## 1. Engine: getting more work from each drop

| Feature | What it does | Typical gain |
|---|---|---|
| Higher **compression ratio** (about 10:1 → 12–14:1) | More work out of the same fuel | Several % |
| **Atkinson cycle** | Expands the burning gas further than it compresses it | Several %, costs some power |
| **Variable valve timing** | Valves adjust to rpm and load instead of one fixed compromise | A few % |
| **Direct injection** | More precise fuel, allows higher compression | A few % |
| Less friction (low-tension rings, roller cams, thin 0W-16/0W-20 oil) | Less energy wasted inside the engine | A few % |
| Fewer cylinders (3 vs 4 at the same cc) | Less friction and heat loss | A few % |
| Small turbo instead of a bigger engine | Small engine most of the time, extra power only when needed | Varies; real-world gains often smaller than the test figures |

**Thermal efficiency** peaks at about 30–35% for older petrol engines and about 40% for the best modern ones (confidence: medium-high). The rest of the energy is lost as heat.

## 2. Gearbox: often the biggest single difference in small cars

An engine is most efficient at fairly low rpm with the throttle well open (see **BSFC** in the glossary). More gear ratios, or a CVT, keep it near that zone.

- An old **3-speed automatic** (like the eK Wagon's) has big jumps between gears, revs high at highway speed, and its torque converter slips. That costs a lot.
- A modern **CVT**, a 5-speed manual or an AGS keeps rpm low and loses less.
- On the same 660 cc engine, the gearbox alone can make a double-digit % difference (confidence: medium; it depends a lot on driving).

## 3. The car: how much force it needs

- **Weight**: matters most in stop-start traffic, where every start has to accelerate the whole car.
- **Aerodynamic drag**: matters most above about 60 km/h. Tall kei boxes are poor here.
- **Tyres**: rolling resistance, size, pressure.
- **Accessories**: an electric power-steering pump draws power only when you steer, a hydraulic one all the time; a smart alternator charges mostly when you lift off; idle-stop; how efficient the AC compressor is.
- **Mild hybrid**: recovers braking energy and makes idle-stop practical.

## 4. Paper differences: test cycles

Japanese figures come from **10・15 mode**, **JC08** or **WLTC**, and each test is harder than the one before. A 2007 car's 10・15 figure and a 2020 car's WLTC figure can't be compared directly. A good share of the "same cc, very different km/L" gap you see in adverts and online comparisons comes from this alone.

## Does cold air make an engine more efficient? (2026-11-20)

**Mostly it makes more power, not much better economy.** Confidence: high for the principles, medium for the size of the effects.

- **Cold air is denser,** so each intake stroke holds more oxygen. A petrol ECU keeps the air-fuel ratio fixed, so more air means more fuel and more power. That's the main effect.
- **At a steady cruise you need the same power anyway,** so with denser air the engine just opens the throttle less. Fuel used per km barely changes.
- **The real efficiency gain is knock margin.** Cooler intake air is less likely to knock, so the ECU can fire the spark at the best moment instead of delaying it (retarding the timing). This matters most for turbo and high-compression engines, and in hot weather: in a Pakistani summer, intake air in traffic can be far above outside temperature (heat soak). Typical gain: a few percent at most, mainly at higher load.
- **Cold weather overall makes economy worse,** not better: the engine spends longer warming up (it runs rich on a cold start), the oil and gearbox fluid are thicker, tyre pressures drop, and denser air adds a little aerodynamic drag. Short winter trips are the worst case.

**Aftermarket "cold air intakes":** on a normal non-turbo car, expect roughly 0–2% economy, often within measurement error. Many are an open cone filter sitting in the hot engine bay, which breathes hotter air than the stock airbox snorkel and can be worse. The stock intake is usually already designed to pull cool air from outside. A clogged air filter on a fuel-injected car mostly costs acceleration, not much economy, because the ECU meters fuel to the air that gets through (still worth replacing per the service schedule).

**For the eK Wagon:** keep the stock airbox and snorkel intact and the filter clean. To see if heat soak matters, compare `INTAKE_TEMP` with the outside temperature in the OBD logs: on the move it should be within a few °C. Watch `TIMING_ADVANCE` too: if it drops when IAT is high, the ECU is protecting against knock. Whether the 3G83 has a knock sensor is **UNVERIFIED**.

## What an owner can actually change

You can't bolt a new design onto an old engine. What you can control is condition and use:

1. Tyre pressures at the door placard value; wheel alignment; no brakes dragging.
2. Fix faults: idle and sensor problems, a weak O2 sensor or thermostat, vacuum leaks (OBD fuel trims show these).
3. Basic service: air filter, spark plugs, oil of the grade the manual specifies.
4. Low-rolling-resistance tyres **in the correct size** when the tyres are due for replacement anyway.
5. Driving: smooth starts, anticipate stops, sensible AC use, no extra weight in the boot.

## Worn parts that cost fuel (replace only after a test shows they're bad)

New parts don't beat a healthy original; they only win back what a worn part lost.

| Part | What goes wrong | Cheap check first |
|---|---|---|
| Front O2 sensor | Gets slow with age, so the ECU's mixture control drifts | OBD: does the voltage switch quickly (several times in 10 s at 2,500 rpm)? Fuel trims |
| Thermostat | Stuck open, so the engine runs cold and the ECU adds fuel | OBD coolant temp: does it reach and hold its normal temperature? |
| Coolant temp sensor | Reads too cold, so the ECU adds fuel | OBD reading on a cold engine vs the air temperature; reading when warm |
| Vacuum / PCV hoses | Crack with age and let in unmeasured air | Look and listen; fuel trims high at idle that drop at 2,500 rpm |
| Ignition coils / leads | Weak spark, misfires | Misfire codes, rough running, shaking |
| Injectors | Dirty or dripping | Fuel trims; a cleaning and flow test before replacing |
| Brakes / wheel bearings | Dragging | Does the car roll freely? One wheel much hotter than the others after a drive (don't touch: use the back of a hand near it or an IR thermometer) |
| Tyres | Old and hard, or underinflated | Pressure at the placard value; age code on the sidewall |
| Automatic gearbox fluid (ATF) | Worn fluid lets the gearbox slip more | Colour and smell on the dipstick. Exact fluid grade from the manual only |
| Air filter | On fuel-injected cars a dirty filter mostly costs **power**, not much economy | Look at it; it's cheap anyway |

**Don't buy:** fuel-saver magnets, "HHO" kits, plug-in "eco chips", fuel additives sold as economy boosters, or throttle-body swaps sold as miracle fixes. None has shown a real gain in independent tests (confidence: high).
