# Glossary

Plain-language definitions, alphabetical. Add terms as they come up.

**10・15 mode**: Japan's official fuel-economy test until about 2011, run in a lab to a fixed low-speed city-style pattern. Its figures are optimistic; real-world economy is usually well below. It was replaced by JC08 and later WLTC, which are more realistic.

**Actuator test (active test, bidirectional control)**: A scan-tool function that tells the ECU to switch something on so you can check it works: run the radiator fan, step the idle valve, click the fuel pump, pulse one injector. It needs the car maker's own commands, so only the maker's tool or a scan tool that covers your exact model can do it. Standard OBD-II has only Mode 08 for this, which petrol cars rarely support. Our guided tests (`tools/obd/tests.py`) are the passive version: you create the load, and the test measures the response.

**Aerodynamic drag**: The air pushing back against the car. It grows with the square of speed, so going from 60 to 80 km/h adds about 1.8× the drag. At highway speeds it's the biggest thing the engine works against, especially for a tall, boxy car like the eK Wagon.

**AGS / AMT (Auto Gear Shift / Automated Manual Transmission)**: A normal manual gearbox where electric motors (actuators) work the clutch and change gear for you. It has fixed gears and a brief power cut during each shift, which is why it can feel jerky. Suzuki calls it AGS. Not the same as a CVT.

**Alternator**: The belt-driven generator that powers the car's electrics and recharges the battery while the engine runs. A healthy one holds about 13.8–14.5 V. If it's weak, the voltage sags at idle with the lights, blower and demister on, which is the winter-night situation.

**ATF (Automatic Transmission Fluid)**: The oil inside an automatic gearbox. It lubricates, cools, and transmits power through the torque converter. It wears out over time, and each gearbox needs a specific type: the wrong ATF can cause slipping or damage.

**Bank and sensor numbering (B1S1, B1S2)**: How OBD names O2 sensor positions. **Bank 1** is the side of the engine with cylinder 1; bank 2 exists only on V-shaped or boxer engines (two rows of cylinders). **Sensor 1** is before the catalytic converter (it controls the fuel mixture), **sensor 2** after it (it checks the converter). An inline 3-cylinder like the eK Wagon's has bank 1 only.

**Bluetooth Classic vs BLE (Bluetooth Low Energy)**: Two different kinds of Bluetooth. Cheap ELM327 adapters usually use Classic, which acts like a wireless serial cable. BLE adapters (common for iPhone) work differently and need special software. The python-OBD library on a Mac can't use BLE.

**BSFC (Brake-Specific Fuel Consumption)**: How much fuel an engine burns for each unit of work it produces. Every engine has a "sweet spot" of RPM and load where BSFC is lowest, usually fairly low RPM with the throttle well open.

**CAN bus (Controller Area Network)**: A two-wire network that lets the car's computers (engine, gearbox, ABS, dashboard) talk to each other. Each computer broadcasts short numbered messages, many times a second, and the others listen. Most cars from about 2008 on use it, and it's often also on pins 6 and 14 of the OBD port. Older or simpler cars may have little or no CAN.

**Carburetor vs fuel injection**: Two ways of mixing fuel with air. A carburetor (older cars) sucks fuel in mechanically. Fuel injection (almost all cars since the 1990s, including our eK Wagon) sprays it in through injectors controlled by the ECU. When a mechanic says they cleaned the "carburetor" on a modern car, they usually mean the **throttle body**.

**Catalytic converter (cat)**: A box in the exhaust with a coated honeycomb inside that turns the worst exhaust gases into less harmful ones. A second O2 sensor after it (the "rear" or "downstream" sensor) checks it's working: a healthy cat gives a fairly steady reading there.

**Chassis / model code**: A manufacturer code that identifies the exact generation and variant of a car (e.g. `B11W` for one eK Wagon generation). It's more precise than the model name, so it's what you search for when buying parts.

**Coolant temperature sensor (ECT)**: Tells the ECU how warm the engine is. A cold engine needs extra fuel and a higher idle, so if this sensor lies, the ECU gets fuel and idle wrong.

**Cranking voltage**: The battery voltage while the starter motor turns the engine. It dips briefly; a common guideline is that it shouldn't fall below about 9.6 V. Lower points to a weak battery, poor cable connections, or a starter drawing too much.

**CVT (Continuously Variable Transmission)**: A gearbox with no fixed gears. It uses a belt or chain between two variable-width pulleys, so the ratio can change smoothly. Common in small cars because it keeps the engine at its most efficient RPM.

**DBC file**: A text file that works as a dictionary for one car's CAN messages. For each message number it says which bits hold which value (e.g. "message 0x1D0, bytes 2–3 = wheel speed, × 0.01 = km/h"). With it, raw CAN traffic becomes readable data. Makers keep their own private, so public DBCs are mostly reverse-engineered by hobbyists, and each one fits only certain models.

**Deceleration fuel cut (DFCO)**: When you lift off the accelerator while moving in gear, the ECU stops injecting fuel completely, because the wheels keep the engine turning. It saves fuel on every slow-down and downhill. It only works if the throttle position sensor reports the throttle fully closed.

**Displacement**: The total volume swept by all the pistons in an engine, usually given in cc or litres. 660 cc = 0.66 L.

**DTC (Diagnostic Trouble Code)**: A fault code the ECU stores when a self-test fails, e.g. P0171 (too lean). **Stored** (confirmed) codes usually turn on the check-engine light. **Pending** codes were seen once and are waiting to be confirmed on a later drive, so they can show up before the light does. The first letter gives the area: P powertrain, B body, C chassis, U network.

**ECU (Engine Control Unit)**: The engine's computer. It reads sensors and decides how much fuel to inject and when to fire the spark plugs. Its settings are called the "map".

**ELM327**: The chip inside most cheap OBD adapters. It translates the car's diagnostic signals into simple text commands a computer can send. Many cheap adapters are clones that don't fully work.

**Engine braking**: Slowing the car by lifting off the accelerator in a low gear, so the engine's resistance holds the car back. On an automatic, selecting **2** or **L** does this. It saves the brakes on long downhills.

**Engine mount**: A rubber block that holds the engine in the car and soaks up its vibration. Worn mounts make the car shake a lot at idle, especially in gear and in reverse.

**EVAP system (evaporative emission control)**: Pipes, valves and a charcoal canister that catch petrol vapour from the tank and later let the engine burn it, instead of venting it to the air. Its faults are about emissions, not engine health; a loose fuel cap is the most common cause of an EVAP code.

**Fast idle**: The higher idle (often 1,000–1,500 rpm) the ECU uses while the engine is cold, to warm it up and keep it running smoothly. It drops to normal idle as the engine warms.

**Flare (shift flare)**: A brief jump in RPM during a gear change, as if the engine lost its connection to the wheels for a moment. A sign that the automatic's clutches are slipping.

**Freeze frame**: A snapshot of readings (RPM, speed, coolant temperature, fuel trims...) that the ECU saves at the moment it stores a trouble code. It tells you the conditions when the fault happened: cold or warm, idling or driving. Clearing codes erases it, so write it down first.

**Fuel trim (short-term / long-term)**: The ECU's running correction to the fuel amount, in %. Positive means it's adding fuel (engine running lean); negative means removing fuel (running rich). Long-term trims beyond about ±10% usually point to a fault such as a vacuum leak or a worn sensor.

**Hex (hexadecimal)**: Counting in base 16, with digits 0–9 then A–F. Computers use it because one byte is exactly two hex digits, 00 to FF (0 to 255). Example: 1A = 1×16 + 10 = 26. OBD adapters send everything in hex.

**H-pattern**: The shift layout of a normal manual gearbox. The gear positions form an "H" shape (or several Hs side by side).

**Idle relearn**: The ECU slowly learns how much air the engine needs at idle. After a throttle body cleaning or a battery disconnect, it has to relearn this, usually by idling the warm engine with everything switched off. The exact procedure varies by car; check the service manual.

**Idle screw (speed adjusting screw)**: A screw on the throttle body that sets how far the throttle flap stays open at rest. On many fuel-injected cars it's set at the factory and shouldn't be used to change idle speed, because the ECU controls idle with the ISC valve. Turning it can also make the throttle position sensor misread.

**ISC / IAC (Idle Speed Control / Idle Air Control)**: A small motor-driven valve that lets extra air past the closed throttle, so the ECU can hold the idle steady when you add load (shifting into gear, AC, headlights). If it's dirty or sticking, the engine can stall when it's loaded at a stop.

**J2534 (pass-thru interface)**: A standard for wired diagnostic interfaces that can reprogram ("flash") a car's computers, not just read them. Dealer and professional software uses it for ECU updates and module coding. For anything that writes to the car, a wired J2534 device is used instead of a cheap Bluetooth adapter, because a dropped connection halfway through can leave a module unable to start.

**JDM (Japanese Domestic Market)**: Cars built for sale in Japan. Many are exported second-hand to other countries.

**JOBD (Japanese OBD)**: Japan's version of on-board diagnostics, used on Japanese-market cars from about 2000. It overlaps with OBD-II but cars often report fewer readings and self-tests, and older ones may use K-line or the maker's own protocol. A JDM import like the eK Wagon may report "JOBD" in the OBD standard reading.

**Kei car (軽自動車, "light automobile")**: A Japanese vehicle class with strict size and engine limits (max 660 cc, 3.4 m long, 1.48 m wide, 2.0 m tall). In return, owners in Japan pay lower taxes and insurance.

**Kick-down**: When an automatic drops a gear because you pressed the accelerator hard, to give more power for overtaking.

**K-line**: An older, single-wire diagnostic connection on pin 7 of the OBD port. Many Japanese cars from the 2000s use it, sometimes with the maker's own protocol instead of standard OBD-II.

**Knock (detonation)**: Fuel igniting too early or unevenly in the cylinder, heard as a metallic pinging. It can damage pistons, which is one reason careless remapping is risky.

**Limp mode**: A safe mode where the car's computer limits the engine or holds the automatic in one gear after detecting a fault, so you can still drive slowly to a garage.

**Lock-up clutch (torque converter lock-up)**: A clutch inside the torque converter that locks the engine to the gearbox at steady cruising speeds. It stops the converter slipping, which saves fuel. Not every automatic has one, especially older 3-speeds.

**MAF / MAP sensor**: Two ways an ECU measures the air going in. MAF (Mass Air Flow) measures airflow directly. MAP (Manifold Absolute Pressure) measures intake pressure, and the ECU calculates airflow from it.

**MIL (Malfunction Indicator Lamp)**: The official name for the check-engine light. Steady means a fault is stored. **Flashing** means a severe misfire that can damage the catalytic converter: ease off and stop driving as soon as it's safe.

**Mode (OBD service)**: The first byte of an OBD request, saying what kind of question it is. 01 = live data, 02 = freeze frame, 03 = stored codes, 04 = **clear codes** (the only common one that changes anything in the car), 07 = pending codes, 09 = vehicle info such as the VIN. The reply starts with the mode + 40 (41, 42, 43...).

**NA (Naturally Aspirated)**: An engine without a turbocharger or supercharger. It breathes air at normal atmospheric pressure.

**Narrowband vs wideband O2 sensor**: Two kinds of oxygen sensor. A **narrowband** sensor (older and cheaper cars) only says rich or lean, switching between about 0.1 and 0.9 V. A **wideband** (air-fuel ratio) sensor measures exactly how rich or lean. They are read differently, so a wideband car won't show the 0.1–0.9 V swing.

**O2 sensor (oxygen sensor / lambda sensor)**: Sits in the exhaust and tells the ECU whether the engine is burning rich (too much fuel) or lean (too little). Old sensors get slow, which wastes fuel. Usually replaced, not cleaned.

**OBD-II (On-Board Diagnostics)**: A standard way for a car to report fault codes and live data through a 16-pin connector under the dashboard. Each data item has a code called a **PID** (e.g. RPM, coolant temperature). Having the 16-pin connector doesn't guarantee the car speaks the standard; older Japanese cars often use the maker's own protocol.

**O/D (Overdrive)**: A top gear that turns the wheels faster than the engine, for lower RPM when cruising. On many automatics an **O/D OFF** button stops the gearbox from using it.

**opendbc**: comma.ai's public GitHub collection of DBC files, built for their openpilot driver-assist system. It mostly covers newer Toyota, Honda, Hyundai, VW, GM, Ford and similar cars. As of 2026-11-20 it has no Mitsubishi files.

**Open loop / closed loop**: Two ways the ECU runs the fuel. In closed loop (warm engine, steady driving) it uses the O2 sensor's feedback to fine-tune the mixture. In open loop (cold engine, full throttle, fuel cut) it ignores the O2 sensor and uses fixed tables.

**PCV valve (Positive Crankcase Ventilation)**: A small valve and hose that let gases leaking past the pistons into the crankcase be sucked back into the intake and burnt. A cracked PCV hose is a common vacuum leak.

**Pending / stored / permanent code**: Stages of a trouble code. **Pending**: a self-test failed once; no light yet. **Stored** (confirmed): it failed again on another drive, and the check-engine light comes on. **Permanent** (newer cars): can't be cleared with a scan tool; it clears itself only after the self-test passes.

**PID (Parameter ID)**: The number of one OBD reading. To ask for engine speed, a scan tool sends mode 01 + PID 0C; the car replies with two bytes that a fixed formula turns into rpm. Each PID has its own formula (standard SAE J1979).

**Polling (request/response)**: How standard OBD-II live data works. The ECU stays quiet until the scan tool asks for one reading (one PID), then sends that single answer back. To get a stream of data, the tool has to keep asking, one reading after another. So the more readings you log, the less often each one updates. The car's own CAN traffic is the opposite: modules broadcast all the time without being asked (see **CAN bus**).

**PRND2L**: The positions on many automatic gear levers: **P**ark (locks the gearbox), **R**everse, **N**eutral, **D**rive (uses all gears), **2** (holds 1st–2nd), **L**ow (holds 1st).

**Radiator fan (electric cooling fan)**: The fan behind the radiator. At speed, air rushes through the radiator by itself; when standing still it doesn't, so the fan switches on when the coolant gets hot (often around 90–105 °C, varies by car) and off a few degrees lower. If it never starts, the engine overheats in traffic. On many cars it also runs whenever the AC is on.

**Readiness monitors**: The self-tests the ECU runs while you drive (misfire, fuel system, catalyst, O2 sensor and its heater, EVAP...). Each shows as complete or incomplete. They all reset to incomplete when the battery is disconnected or codes are cleared, and need some normal driving to finish again. One that never finishes means its conditions are never met, or it keeps failing.

**Remap**: Changing the settings (the "map") stored in the ECU, e.g. fuel amounts or ignition timing. Done badly, it can damage the engine.

**Rolling resistance**: The energy lost as tyres flex where they touch the road. It stays roughly the same at any speed, and grows with the car's weight and with under-inflated tyres.

**Slip (transmission)**: When the engine turns faster than it should for the car's speed, because power is being lost in the gearbox. A torque converter always slips a little (normal). Clutches slipping inside the gearbox is a fault.

**Smoke test**: A garage test for leaks: harmless smoke is pumped into the intake (or the EVAP system) and you look for where it escapes. The quickest way to find a small vacuum leak.

**Speed-density**: A way to work out how much air (and so fuel) an engine uses from intake pressure (MAP), RPM and air temperature, instead of measuring airflow directly with a MAF sensor. Cars without a MAF sensor, probably including our eK Wagon, work this way, and we can use the same maths to estimate fuel use from OBD data.

**Stall**: When the engine stops running unintentionally, e.g. at idle or when the gearbox loads it.

**TCU (Transmission Control Unit)**: The computer that controls an automatic, AGS or CVT gearbox. On some older small cars, the engine ECU also runs the automatic gearbox, so there's no separate TCU.

**Thermostat**: A valve in the cooling system that stays closed until the engine is warm, so it warms up quickly. If it sticks open, the engine runs too cool, especially in winter: the heater is weak and fuel economy drops.

**Throttle body**: The housing with the flap (throttle) that opens when you press the accelerator, letting air into the engine. On many cars it also carries the throttle position sensor and the ISC valve. It collects carbon and gets cleaned.

**Throttle position sensor (TPS)**: Tells the ECU how far the throttle is open. The ECU only switches into idle-control mode when the TPS says the throttle is fully closed.

**Torque converter**: A fluid coupling between the engine and a traditional automatic gearbox. It lets the car sit still in gear without stalling.

**Turbocharger**: A turbine spun by exhaust gas that pushes extra air into the engine, so it can burn more fuel and make more power from the same displacement.

**UART (serial port, "TTL serial")**: The simple two-wire link (TX = transmit, RX = receive, plus ground) that chips use to send text to each other. Inside an ELM327 adapter, the ELM chip talks to the Bluetooth module over UART. A USB-to-serial adapter (FTDI, CP2102 or CH340 chip) turns the same signals into a USB port. The voltage level matters: 3.3 V and 5 V parts don't always mix.

**Vacuum leak**: Air getting into the engine through a cracked hose or gasket, past the sensors. The engine runs lean and the idle becomes unsteady. Rubber shrinks in the cold, so leaks can be worse in winter.

**Volumetric efficiency (VE)**: How well an engine fills its cylinders with air compared with their full size, as a percentage. It changes with RPM and throttle. The speed-density method needs it; if we don't know it exactly, our fuel estimates are right in ranking but off in absolute value.
