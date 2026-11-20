# Glossary

Plain-language definitions, alphabetical. Add terms as they come up.

**ABS (Anti-lock Braking System)**: Stops the wheels locking under hard braking, so you can still steer. Sensors at each wheel watch the wheel speed, and a hydraulic unit quickly releases and reapplies brake pressure on any wheel that's about to lock. A basic ABS unit can only release pressure; it can't brake by itself. Traction and stability control are built on top of it.

**ACC (Adaptive Cruise Control; Toyota: DRCC, "radar cruise")**: Cruise control that keeps a set gap to the car ahead, using radar and/or a camera. It speeds up and slows down by itself, so the car needs drive-by-wire throttle and a brake actuator that can brake on command.

**Actuator test (active test, bidirectional control)**: A scan-tool function that tells the ECU to switch something on so you can check it works: run the radiator fan, step the idle valve, click the fuel pump, pulse one injector. It needs the car maker's own commands, so only the maker's tool or a scan tool that covers your exact model can do it. Standard OBD-II has only Mode 08 for this, which petrol cars rarely support. Our guided tests (`tools/obd/tests.py`) are the passive version: you create the load, and the test measures the response.

**ADAS (Advanced Driver-Assistance Systems)**: The umbrella name for features that help the driver: automatic emergency braking, adaptive cruise, lane keeping, blind-spot warning. Each one is a loop of sensors (camera, radar), a computer that decides, and actuators (brakes, steering, throttle) that act. You can't add one to a car that lacks the actuators. See `learning/adas-retrofit.md`.

**ADAS calibration (camera / radar aiming)**: Aligning a driver-assist camera or radar to the car's exact centre line, using targets placed at measured distances on level ground, then confirming with the maker's software. It's needed after fitting, after a windscreen replacement, or after front-end crash repair. A badly aimed sensor can brake for nothing or miss a real car.

**AEB (Autonomous Emergency Braking; Toyota: PCS, Pre-Collision System)**: The car brakes by itself if it sees a crash coming and the driver doesn't react. It needs a brake actuator that can build brake pressure on its own, which a basic ABS unit can't do.

**Aerodynamic drag**: The air pushing back against the car. It grows with the square of speed, so going from 60 to 80 km/h adds about 1.8× the drag. At highway speeds it's the biggest thing the engine works against, especially for a tall, boxy car like the eK Wagon.

**AGS / AMT (Auto Gear Shift / Automated Manual Transmission)**: A normal manual gearbox where electric motors (actuators) work the clutch and change gear for you. It has fixed gears and a brief power cut during each shift, which is why it can feel jerky. Suzuki calls it AGS. Not the same as a CVT.

**Air-cooled vs liquid-cooled engine**: An air-cooled engine (most small motorbikes, e.g. the Yamaha YBR 125) sheds heat through fins on the cylinder into the passing air. A liquid-cooled engine (almost all cars, including the eK Wagon) pumps coolant through passages to a radiator. Liquid cooling controls temperature much more steadily, so it copes far better with extra power, traffic and hot weather.

**Air density**: How much air (and so how much oxygen) fits in a given space. Cold air is denser than hot air: air at 10 °C holds about 10% more oxygen per litre than air at 40 °C. High altitude makes air thinner. Denser air lets an engine burn more fuel per stroke, so it makes more power.

**Alternator**: The belt-driven generator that powers the car's electrics and recharges the battery while the engine runs. A healthy one holds about 13.8–14.5 V. If it's weak, the voltage sags at idle with the lights, blower and demister on, which is the winter-night situation.

**ATF (Automatic Transmission Fluid)**: The oil inside an automatic gearbox. It lubricates, cools, and transmits power through the torque converter. It wears out over time, and each gearbox needs a specific type: the wrong ATF can cause slipping or damage.

**Atkinson cycle**: An engine design that keeps the intake valve open a little longer, so the piston pushes some air back out and the engine expands the burning gas further than it compresses it. It loses some power but squeezes more work out of each drop of fuel. Most hybrids and many modern economy engines use it.

**AWD (all-wheel drive) / 4WD**: The engine drives all four wheels instead of two. It gives more grip pulling away and in the wet or snow, at the cost of extra weight, friction and fuel. Sports AWD (like the GR Yaris's GR-Four) can shift how much drive goes front vs rear; many kei-car 4WDs are simpler systems meant for snow. The eK Wagon here is FWD (front wheels only).

**Bank and sensor numbering (B1S1, B1S2)**: How OBD names O2 sensor positions. **Bank 1** is the side of the engine with cylinder 1; bank 2 exists only on V-shaped or boxer engines (two rows of cylinders). **Sensor 1** is before the catalytic converter (it controls the fuel mixture), **sensor 2** after it (it checks the converter). An inline 3-cylinder like the eK Wagon's has bank 1 only.

**Bluetooth Classic vs BLE (Bluetooth Low Energy)**: Two different kinds of Bluetooth. Cheap ELM327 adapters usually use Classic, which acts like a wireless serial cable. BLE adapters (common for iPhone) work differently and need special software. The python-OBD library on a Mac can't use BLE.

**Boost (boost pressure)**: How hard a turbo or supercharger squeezes air into the engine, measured above normal air pressure (in bar or psi). More boost means more air, so more fuel can be burned and more power is made, but cylinder pressure and heat go up too. Raising boost is the main way turbo cars are tuned.

**Brake fade**: Brakes getting weaker as they overheat, for example after repeated hard stops or a long downhill. The pedal may go soft or need much more force. A tuned car that is faster but keeps stock brakes reaches fade sooner. On the eK Wagon, using 2 or L on long downhills helps avoid it.

**BSFC (Brake-Specific Fuel Consumption)**: How much fuel an engine burns for each unit of work it produces. Every engine has a "sweet spot" of RPM and load where BSFC is lowest, usually fairly low RPM with the throttle well open.

**Camshaft (cam)**: A rotating shaft with bumps (lobes) that open and close the engine's valves. Its shape sets how long and how far the valves open, which decides where in the rev range the engine makes its power. "Sport cams" keep the valves open longer for more top-end power, usually at the cost of a rougher idle and less low-down pull.

**CAN bus (Controller Area Network)**: A two-wire network that lets the car's computers (engine, gearbox, ABS, dashboard) talk to each other. Each computer broadcasts short numbered messages, many times a second, and the others listen. Most cars from about 2008 on use it, and it's often also on pins 6 and 14 of the OBD port. Older or simpler cars may have little or no CAN.

**Carburetor vs fuel injection**: Two ways of mixing fuel with air. A carburetor (older cars) sucks fuel in mechanically. Fuel injection (almost all cars since the 1990s, including our eK Wagon) sprays it in through injectors controlled by the ECU. When a mechanic says they cleaned the "carburetor" on a modern car, they usually mean the **throttle body**.

**Catalytic converter (cat)**: A box in the exhaust with a coated honeycomb inside that turns the worst exhaust gases into less harmful ones. A second O2 sensor after it (the "rear" or "downstream" sensor) checks it's working: a healthy cat gives a fairly steady reading there.

**Challenge-response (key authentication)**: How modern immobilisers check a key without ever sending its secret. The car sends a random number (the "challenge"), the key's chip scrambles it with a secret stored inside, and the car checks the answer (the "response"). Because the challenge changes every time, recording one exchange doesn't let someone copy the key. Older systems just read a fixed code, which is easy to copy.

**Chassis / model code**: A manufacturer code that identifies the exact generation and variant of a car (e.g. `B11W` for one eK Wagon generation). It's more precise than the model name, so it's what you search for when buying parts.

**Compression ratio**: How much the piston squeezes the air-fuel mix, e.g. 10:1 means to one-tenth of its volume. Higher compression gets more work out of the same fuel but needs better knock control (and enough octane). Older engines were about 9–10:1; modern economy engines about 12–14:1.

**Compression test**: Measuring how much pressure each cylinder builds when the engine is cranked, with a gauge screwed into the spark-plug hole. The cylinders should be similar to each other and near the manual's figure. A low or uneven reading points to worn rings, valves or a head gasket. It's the standard health check before tuning or buying a used car.

**Coolant temperature sensor (ECT)**: Tells the ECU how warm the engine is. A cold engine needs extra fuel and a higher idle, so if this sensor lies, the ECU gets fuel and idle wrong.

**Cranking voltage**: The battery voltage while the starter motor turns the engine. It dips briefly; a common guideline is that it shouldn't fall below about 9.6 V. Lower points to a weak battery, poor cable connections, or a starter drawing too much.

**Cruise control (conventional)**: Holds a speed you set, with no radar. It doesn't slow down for traffic; you have to brake, which cancels it. On a drive-by-wire car the engine ECU works the throttle; on a cable-throttle car a separate actuator pulls the cable. Not the same as adaptive cruise (ACC).

**CVBS / AHD (camera video formats)**: Two ways analogue car cameras send video down a cable. CVBS is the old standard-definition format (the yellow RCA plug). AHD (Analogue High Definition) carries 720p or 1080p over a similar cable. The screen must accept the camera's format, or you get no picture or a rolling, black-and-white one.

**CVT (Continuously Variable Transmission)**: A gearbox with no fixed gears. It uses a belt or chain between two variable-width pulleys, so the ratio can change smoothly. Common in small cars because it keeps the engine at its most efficient RPM.

**DBC file**: A text file that works as a dictionary for one car's CAN messages. For each message number it says which bits hold which value (e.g. "message 0x1D0, bytes 2–3 = wheel speed, × 0.01 = km/h"). With it, raw CAN traffic becomes readable data. Makers keep their own private, so public DBCs are mostly reverse-engineered by hobbyists, and each one fits only certain models.

**Deceleration fuel cut (DFCO)**: When you lift off the accelerator while moving in gear, the ECU stops injecting fuel completely, because the wheels keep the engine turning. It saves fuel on every slow-down and downhill. It only works if the throttle position sensor reports the throttle fully closed.

**Differential (diff) and LSD (limited-slip differential)**: The diff is the gear set that lets the left and right wheels turn at different speeds in a corner. A plain ("open") diff sends power to whichever wheel spins most easily, so one wheel on a wet patch or lifted in a hard corner just spins. An LSD limits that difference so both wheels keep pulling. Common on performance cars; ordinary cars like the eK Wagon have an open diff.

**Direct injection (DI)**: Fuel is sprayed straight into the cylinder instead of into the intake port before the valve (**port injection**, what most older cars like the eK Wagon use). It cools the charge, allows higher compression and more precise fuelling. Downside: intake valves can collect carbon because no fuel washes over them.

**Displacement**: The total volume swept by all the pistons in an engine, usually given in cc or litres. 660 cc = 0.66 L.

**Double wishbone vs torsion beam (rear suspension)**: Two ways to hold the rear wheels. A **torsion beam** is one twisting bar joining both rear wheels: cheap, compact, light on space, but a bump on one side partly affects the other. A **double wishbone** (or other multi-link setup) gives each wheel its own arms, so it can be tuned for better grip and comfort, but it costs more and takes more space. Most small cars use a torsion beam at the back; the GR Yaris uses double wishbones.

**Drive-by-wire (electronic throttle control, ETC)**: There is no cable from the accelerator pedal to the throttle. The pedal is a sensor, and the ECU opens the throttle flap with a small motor. The ECU decides how far to open it, so how the car feels on the pedal is partly ECU software, not just the throttle body hardware. Most cars from roughly the late 2000s on, including the Kia Picanto, work this way.

**DTC (Diagnostic Trouble Code)**: A fault code the ECU stores when a self-test fails, e.g. P0171 (too lean). **Stored** (confirmed) codes usually turn on the check-engine light. **Pending** codes were seen once and are waiting to be confirmed on a later drive, so they can show up before the light does. The first letter gives the area: P powertrain, B body, C chassis, U network.

**Dyno (dynamometer)**: A rolling road or test rig that measures a car's power and torque while it's held in place. Tuners use it to check each change and log air-fuel ratio, knock and temperatures safely, instead of guessing on the road.

**ECU (Engine Control Unit)**: The engine's computer. It reads sensors and decides how much fuel to inject and when to fire the spark plugs. Its settings are called the "map".

**ECU cloning (ECU copy)**: Copying everything stored in one ECU (its program, the map, and its identity data: the immobiliser key pairing, often the VIN, sometimes mileage and learned settings) onto another ECU of the same part number, so the replacement behaves exactly like the original. Usually done when the original ECU has failed and a used one is fitted: without cloning, the used ECU still "belongs" to its donor car and won't accept your keys. The same technique is misused for theft and mileage fraud, so only use reputable shops.

**EEPROM**: A small memory chip that keeps its contents with the power off. ECUs and immobiliser boxes often store key codes, the VIN and learned values on one; cloning usually means reading it (and the main flash memory) and writing the copy to the replacement.

**ELM327**: The chip inside most cheap OBD adapters. It translates the car's diagnostic signals into simple text commands a computer can send. Many cheap adapters are clones that don't fully work.

**Engine braking**: Slowing the car by lifting off the accelerator in a low gear, so the engine's resistance holds the car back. On an automatic, selecting **2** or **L** does this. It saves the brakes on long downhills.

**Engine mount**: A rubber block that holds the engine in the car and soaks up its vibration. Worn mounts make the car shake a lot at idle, especially in gear and in reverse.

**EPS (Electric Power Steering)**: Steering assist from an electric motor instead of a hydraulic pump. On newer cars the EPS can also accept steering commands from other computers over CAN, which is what makes lane keeping possible. Older EPS only assists the driver.

**ESC / VSC (Electronic Stability Control; Toyota: VSC, Vehicle Stability Control)**: A system that brakes single wheels to stop a skid. Its hydraulic unit has a pump that can create brake pressure without the driver pressing the pedal. That same ability is what automatic emergency braking and radar cruise use. Plain ABS can only release pressure, not create it.

**EVAP system (evaporative emission control)**: Pipes, valves and a charcoal canister that catch petrol vapour from the tank and later let the engine burn it, instead of venting it to the air. Its faults are about emissions, not engine health; a loose fuel cap is the most common cause of an EVAP code.

**Fast idle**: The higher idle (often 1,000–1,500 rpm) the ECU uses while the engine is cold, to warm it up and keep it running smoothly. It drops to normal idle as the engine warms.

**Flare (shift flare)**: A brief jump in RPM during a gear change, as if the engine lost its connection to the wheels for a moment. A sign that the automatic's clutches are slipping.

**Freeze frame**: A snapshot of readings (RPM, speed, coolant temperature, fuel trims...) that the ECU saves at the moment it stores a trouble code. It tells you the conditions when the fault happened: cold or warm, idling or driving. Clearing codes erases it, so write it down first.

**Fuel trim (short-term / long-term)**: The ECU's running correction to the fuel amount, in %. Positive means it's adding fuel (engine running lean); negative means removing fuel (running rich). Long-term trims beyond about ±10% usually point to a fault such as a vacuum leak or a worn sensor.

**Grade (trim)**: The version of a model within one generation, e.g. eK Wagon M vs MS, or eK Sport X vs R. Grades can differ only in equipment (alloys, electric mirrors), or mechanically (engine, gearbox, 4WD). In Japan the grade is part of the full model code on the ID plate, which is the reliable way to tell, because badges can be swapped.

**Ground (earth)**: The return path for electricity back to the battery's negative (−) terminal, usually through the car's metal body. Every electrical device needs power **and** ground; without ground nothing works. On the OBD port, pins 4 (chassis ground) and 5 (signal ground) are the grounds.

**H-pattern**: The shift layout of a normal manual gearbox. The gear positions form an "H" shape (or several Hs side by side).

**Heat soak**: Parts and air around the engine getting hot when the car sits still or crawls in traffic, because there's no airflow to carry the heat away. The intake air warms up too, so the engine has more knock risk and a little less power until the car moves again.

**Hex (hexadecimal)**: Counting in base 16, with digits 0–9 then A–F. Computers use it because one byte is exactly two hex digits, 00 to FF (0 to 255). Example: 1A = 1×16 + 10 = 26. OBD adapters send everything in hex.

**Homologation special**: A road car built mainly so a maker can enter a racing series. Rally and racing rules often require a minimum number of road cars sold with the same basic body and engine, so the road car gets race-ready parts from the factory. The GR Yaris (for the World Rally Championship) is a modern example; it's why it differs so much from a normal Yaris.

**IAT (intake air temperature)**: The temperature of the air going into the engine, measured by a sensor in the intake. The ECU uses it to work out air density and adjust fuel and timing. Readable over OBD (`INTAKE_TEMP` in our logs). On the road it's normally a few °C above outside temperature; much higher means the engine is breathing engine-bay heat.

**Idle relearn**: The ECU slowly learns how much air the engine needs at idle. After a throttle body cleaning or a battery disconnect, it has to relearn this, usually by idling the warm engine with everything switched off. The exact procedure varies by car; check the service manual.

**Idle screw (speed adjusting screw)**: A screw on the throttle body that sets how far the throttle flap stays open at rest. On many fuel-injected cars it's set at the factory and shouldn't be used to change idle speed, because the ECU controls idle with the ISC valve. Turning it can also make the throttle position sensor misread.

**Idle stop (start-stop)**: The engine switches off when the car stops (e.g. at a red light) and restarts when you lift off the brake. Saves the fuel that idling would burn, which matters a lot in heavy city traffic.

**Ignition timing (spark advance)**: When the spark plug fires, measured in degrees of crankshaft rotation before the piston reaches the top. Firing a bit early gives the burning gas time to build pressure at the best moment, which gives the most power and efficiency. Too early causes knock, so the ECU retards (delays) the spark when it detects knock or hot intake air, losing a little power and efficiency. Readable over OBD as `TIMING_ADVANCE`.

**Immobiliser**: An anti-theft system: a chip in the key must be recognised before the ECU will let the engine run. Some aftermarket push-start and remote-start kits work by bypassing it, which makes the car easier to steal.

**Intercooler**: A small radiator that cools the air after a turbo has squeezed it. Squeezing air heats it, and hot air is thinner and more prone to knock, so cooling it lets the engine make more power safely. "IC turbo" in Japanese spec sheets means turbo with intercooler.

**ISC / IAC (Idle Speed Control / Idle Air Control)**: A small motor-driven valve that lets extra air past the closed throttle, so the ECU can hold the idle steady when you add load (shifting into gear, AC, headlights). If it's dirty or sticking, the engine can stall when it's loaded at a stop.

**J2534 (pass-thru interface)**: A standard for wired diagnostic interfaces that can reprogram ("flash") a car's computers, not just read them. Dealer and professional software uses it for ECU updates and module coding. For anything that writes to the car, a wired J2534 device is used instead of a cheap Bluetooth adapter, because a dropped connection halfway through can leave a module unable to start.

**JC08 / WLTC / 10・15 mode (fuel-economy test cycles)**: Standard lab drives used to rate fuel economy. Japan used 10・15 mode (until ~2011), then JC08, then WLTC (from ~2018), each one harder and closer to real driving. Figures from different tests can't be compared directly: the same car scores highest on 10・15 and lowest on WLTC.

**JDM (Japanese Domestic Market)**: Cars built for sale in Japan. Many are exported second-hand to other countries.

**JOBD (Japanese OBD)**: Japan's version of on-board diagnostics, used on Japanese-market cars from about 2000. It overlaps with OBD-II but cars often report fewer readings and self-tests, and older ones may use K-line or the maker's own protocol. A JDM import like the eK Wagon may report "JOBD" in the OBD standard reading.

**K-line**: An older, single-wire diagnostic connection on pin 7 of the OBD port. Many Japanese cars from the 2000s use it, sometimes with the maker's own protocol instead of standard OBD-II.

**Kei car (軽自動車, "light automobile")**: A Japanese vehicle class with strict size and engine limits (max 660 cc, 3.4 m long, 1.48 m wide, 2.0 m tall). In return, owners in Japan pay lower taxes and insurance.

**Kick-down**: When an automatic drops a gear because you pressed the accelerator hard, to give more power for overtaking.

**Knock (detonation)**: Fuel igniting too early or unevenly in the cylinder, heard as a metallic pinging. It can damage pistons, which is one reason careless remapping is risky.

**Limp mode**: A safe mode where the car's computer limits the engine or holds the automatic in one gear after detecting a fault, so you can still drive slowly to a garage.

**LKA / LTA (Lane Keeping Assist / Lane Tracing Assist)**: Camera-based lane features. Lane Departure *Warning* only beeps. Lane Keeping *Assist* nudges the steering back. Lane Tracing (centring) steers continuously to keep the car in the middle. The steering versions need EPS that accepts commands.

**Lock-up clutch (torque converter lock-up)**: A clutch inside the torque converter that locks the engine to the gearbox at steady cruising speeds. It stops the converter slipping, which saves fuel. Not every automatic has one, especially older 3-speeds.

**LPG / LPGI (Liquefied Petroleum Gas / LPG Injection)**: Gas fuel (propane/butane) used instead of petrol in some markets (e.g. Korea, Russia, Turkey). A factory LPG engine has its own injectors, fuel system and ECU calibration. Not the same as CNG, which is compressed methane.

**MAF / MAP sensor**: Two ways an ECU measures the air going in. MAF (Mass Air Flow) measures airflow directly. MAP (Manifold Absolute Pressure) measures intake pressure, and the ECU calculates airflow from it.

**MIL (Malfunction Indicator Lamp)**: The official name for the check-engine light. Steady means a fault is stored. **Flashing** means a severe misfire that can damage the catalytic converter: ease off and stop driving as soon as it's safe.

**Mild hybrid**: A small electric motor-generator (often replacing the alternator) that recovers energy when braking, helps the engine when pulling away and makes idle-stop restarts smooth. It can't drive the car on its own like a full hybrid. Many recent kei cars have one.

**Millimetre-wave radar**: A radar sensor (usually behind the front badge or bumper) that measures the distance and speed of things ahead, even in rain or the dark. Used for adaptive cruise and emergency braking. The badge in front of it must be a special radar-transparent part.

**10・15 mode**: Japan's official fuel-economy test until about 2011, run in a lab to a fixed low-speed city-style pattern. Its figures are optimistic; real-world economy is usually well below. It was replaced by JC08 and later WLTC, which are more realistic.

**Mode (OBD service)**: The first byte of an OBD request, saying what kind of question it is. 01 = live data, 02 = freeze frame, 03 = stored codes, 04 = **clear codes** (the only common one that changes anything in the car), 07 = pending codes, 09 = vehicle info such as the VIN. The reply starts with the mode + 40 (41, 42, 43...).

**NA (Naturally Aspirated)**: An engine without a turbocharger or supercharger. It breathes air at normal atmospheric pressure.

**Narrowband vs wideband O2 sensor**: Two kinds of oxygen sensor. A **narrowband** sensor (older and cheaper cars) only says rich or lean, switching between about 0.1 and 0.9 V. A **wideband** (air-fuel ratio) sensor measures exactly how rich or lean. They are read differently, so a wideband car won't show the 0.1–0.9 V swing.

**O/D (Overdrive)**: A top gear that turns the wheels faster than the engine, for lower RPM when cruising. On many automatics an **O/D OFF** button stops the gearbox from using it.

**O2 sensor (oxygen sensor / lambda sensor)**: Sits in the exhaust and tells the ECU whether the engine is burning rich (too much fuel) or lean (too little). Old sensors get slow, which wastes fuel. Usually replaced, not cleaned.

**OBD-II (On-Board Diagnostics)**: A standard way for a car to report fault codes and live data through a 16-pin connector under the dashboard. Each data item has a code called a **PID** (e.g. RPM, coolant temperature). Having the 16-pin connector doesn't guarantee the car speaks the standard; older Japanese cars often use the maker's own protocol.

**Octane rating (RON)**: How well petrol resists knocking (igniting too early). Higher is not "stronger": energy per litre is almost the same across grades. An engine only needs the octane it was designed for; extra octane gives no more power or economy, unless the engine is made to take advantage of it (high compression, turbo). Too low an octane makes the ECU retard the spark to stop knocking, which costs some power and economy. RON and the US (R+M)/2 number are different scales; Japan and Pakistan both quote RON.

**Open loop / closed loop**: Two ways the ECU runs the fuel. In closed loop (warm engine, steady driving) it uses the O2 sensor's feedback to fine-tune the mixture. In open loop (cold engine, full throttle, fuel cut) it ignores the O2 sensor and uses fixed tables.

**opendbc**: comma.ai's public GitHub collection of DBC files, built for their openpilot driver-assist system. It mostly covers newer Toyota, Honda, Hyundai, VW, GM, Ford and similar cars. As of 2026-11-20 it has no Mitsubishi files.

**openpilot**: comma.ai's open-source driver-assist software. It runs on a small device on the windscreen and drives the car's own factory steering, brake and throttle actuators. It only works on supported cars that already have factory adaptive cruise and lane-keep hardware, so it can't add ADAS to a car that never had it.

**Part number supersession**: When a manufacturer updates a part, it often gives it a new number (e.g. a changed last digit or two) and the new one "supersedes" (replaces) the old. Parts catalogs show which number replaced which. So different numbers don't always mean different parts for different engines; they can be a newer version of the same part.

**PCV valve (Positive Crankcase Ventilation)**: A small valve and hose that let gases leaking past the pistons into the crankcase be sucked back into the intake and burnt. A cracked PCV hose is a common vacuum leak.

**Pending / stored / permanent code**: Stages of a trouble code. **Pending**: a self-test failed once; no light yet. **Stored** (confirmed): it failed again on another drive, and the check-engine light comes on. **Permanent** (newer cars): can't be cleared with a scan tool; it clears itself only after the self-test passes.

**Phantom braking**: A driver-assist system braking hard for something that isn't there (a shadow, a bridge, a sign). It's more likely when a camera or radar is badly calibrated, which is one reason retrofits are risky.

**PID (Parameter ID)**: The number of one OBD reading. To ask for engine speed, a scan tool sends mode 01 + PID 0C; the car replies with two bytes that a fixed formula turns into rpm. Each PID has its own formula (standard SAE J1979).

**Polling (request/response)**: How standard OBD-II live data works. The ECU stays quiet until the scan tool asks for one reading (one PID), then sends that single answer back. To get a stream of data, the tool has to keep asking, one reading after another. So the more readings you log, the less often each one updates. The car's own CAN traffic is the opposite: modules broadcast all the time without being asked (see **CAN bus**).

**PRND2L**: The positions on many automatic gear levers: **P**ark (locks the gearbox), **R**everse, **N**eutral, **D**rive (uses all gears), **2** (holds 1st–2nd), **L**ow (holds 1st).

**Pump fuel sulfur (ppm)**: Sulfur left in petrol, in parts per million. Low-sulfur fuel (≤10 ppm, Euro 5) is what modern catalytic converters and O2 sensors are built for. Higher sulfur doesn't change economy much day to day, but it slowly poisons the cat and sensors.

**Pumping loss**: Energy a petrol engine wastes sucking air past a mostly closed throttle, like breathing through a straw. It's biggest at light load (idle, gentle cruising), and it's one reason small engines working harder can be more efficient than big engines loafing.

**Radiator fan (electric cooling fan)**: The fan behind the radiator. At speed, air rushes through the radiator by itself; when standing still it doesn't, so the fan switches on when the coolant gets hot (often around 90–105 °C, varies by car) and off a few degrees lower. If it never starts, the engine overheats in traffic. On many cars it also runs whenever the AC is on.

**Readiness monitors**: The self-tests the ECU runs while you drive (misfire, fuel system, catalyst, O2 sensor and its heater, EVAP...). Each shows as complete or incomplete. They all reset to incomplete when the battery is disconnected or codes are cleared, and need some normal driving to finish again. One that never finishes means its conditions are never met, or it keeps failing.

**Remote keyless entry (RKE, key fob remote)**: The buttons that lock and unlock the doors from a distance, using a small radio transmitter powered by the fob's battery. It is **separate from the immobiliser**: a car can have remote locking with no immobiliser (common with aftermarket alarm kits), or an immobiliser with no remote. Remote locking alone doesn't stop the engine being started.

**Relay attack**: A theft method against smart keys. Two devices pass the radio signal between the car and the key (for example, a key lying inside the house), so the car thinks the key is right beside it. Fixes: a key that sleeps when it isn't moving, a signal-blocking pouch, or a steering lock.

**Remap**: Changing the settings (the "map") stored in the ECU, e.g. fuel amounts or ignition timing. Done badly, it can damage the engine.

**Rolling resistance**: The energy lost as tyres flex where they touch the road. It stays roughly the same at any speed, and grows with the car's weight and with under-inflated tyres.

**Safety margin (headroom)**: How much more than normal use a part can take before it fails. Makers build in a margin for heat, poor fuel, towing and abuse. Tuning spends that margin: a 20% power gain may be fine on one engine and push another past its weakest part.

**Slip (transmission)**: When the engine turns faster than it should for the car's speed, because power is being lost in the gearbox. A torque converter always slips a little (normal). Clutches slipping inside the gearbox is a fault.

**Smoke test**: A garage test for leaks: harmless smoke is pumped into the intake (or the EVAP system) and you look for where it escapes. The quickest way to find a small vacuum leak.

**Speed-density**: A way to work out how much air (and so fuel) an engine uses from intake pressure (MAP), RPM and air temperature, instead of measuring airflow directly with a MAF sensor. Cars without a MAF sensor, probably including our eK Wagon, work this way, and we can use the same maths to estimate fuel use from OBD data.

**Smart key (keyless go, push-button start)**: A key that stays in your pocket. The car finds it by short-range radio before it will unlock or start. These cars always have an immobiliser built into the system. Most have a backup spot where a fob with a dead battery can still be read.

**SRS (Supplemental Restraint System)**: The airbag system: airbags, seatbelt pretensioners, crash sensors and the SRS computer. Airbags use a small explosive charge, so the system must only be worked on by a trained technician, with the battery disconnected and a waiting time observed.

**Stage 1 / 2 / 3 (tuning stages)**: Informal labels tuners use. Roughly: **stage 1** = ECU remap only; **stage 2** = remap plus parts that help the engine breathe (intake, exhaust, intercooler); **stage 3** = bigger turbo or engine internals. The labels aren't standard, so one shop's stage 2 can differ from another's.

**Stall**: When the engine stops running unintentionally, e.g. at idle or when the gearbox loads it.

**Supporting mods**: Parts upgraded so that the engine and drivetrain can survive or use a remap: fuel pump, injectors, intercooler, clutch, cooling, and so on. A remap without the supporting mods it needs is a common way to break a car.

**Surround-view camera (360° camera, bird's-eye view)**: Four wide-angle cameras around the car whose images a computer stitches into one top-down view, for parking and tight spaces. Toyota calls it Panoramic View Monitor, Nissan calls it Around View Monitor. Tall objects can look stretched or disappear at the seams, so it's an aid, not a replacement for mirrors.

**Switched power (ACC / accessory feed)**: A 12 V supply that's only live when the key is at ACC or ON. Add-ons like cameras and dashcams should use it, so they switch off with the car and don't drain the battery. Permanent power (live all the time) is for things like alarms. Usually taken from the fuse box with a fuse tap.

**TCU (Transmission Control Unit)**: The computer that controls an automatic, AGS or CVT gearbox. On some older small cars, the engine ECU also runs the automatic gearbox, so there's no separate TCU.

**Techstream**: Toyota's dealer diagnostic software. Besides reading codes, it can configure ECUs (tell them which options are fitted) and run sensor calibrations. A Toyota retrofit usually needs it, or an equivalent tool.

**Thermal efficiency**: The share of the fuel's energy that the engine turns into turning force; the rest leaves as heat in the exhaust and coolant. Best-case peaks are about 30–35% for older petrol engines and about 40% for the best modern ones. In real driving, at part throttle, the average is much lower.

**Terminal (contact)**: The small metal part inside a connector cavity that carries the electrical signal. In a socket like the OBD port, a terminal is either fitted in each of the 16 positions or not. (A "header" is the similar row of pins on a circuit board.)

**Thermostat**: A valve in the cooling system that stays closed until the engine is warm, so it warms up quickly. If it sticks open, the engine runs too cool, especially in winter: the heater is weak and fuel economy drops.

**Transponder key (chip key)**: A key with a tiny chip in its head that needs no battery. A coil around the ignition barrel powers the chip and reads its code, and the immobiliser lets the engine run only if the code matches. That's why a chip key still starts the car when the remote's battery is dead, and why a cheap metal-only copy can turn the lock but won't start the engine.

**Throttle body**: The housing with the flap (throttle) that opens when you press the accelerator, letting air into the engine. On many cars it also carries the throttle position sensor and the ISC valve. It collects carbon and gets cleaned.

**Throttle position sensor (TPS)**: Tells the ECU how far the throttle is open. The ECU only switches into idle-control mode when the TPS says the throttle is fully closed.

**Torque converter**: A fluid coupling between the engine and a traditional automatic gearbox. It lets the car sit still in gear without stalling.

**Toyota Safety Sense (TSS)**: Toyota's bundle of ADAS features: pre-collision braking, lane assist, auto high beams, and on most versions radar cruise. Generations: TSS-C (camera + laser, small cars), TSS-P (camera + radar, from about 2015), TSS 2.0 (from about 2018), and TSS 3.0 (from about 2022). Which one a car has depends on model, year, market and grade.

**TPMS (Tyre Pressure Monitoring System)**: Warns when a tyre is low on air. Direct TPMS has a sensor in each wheel; indirect TPMS uses the ABS wheel-speed sensors (a soft tyre spins slightly faster). Aftermarket kits with valve-cap or in-wheel sensors fit almost any car.

**Traction control (TCS; Toyota: TRC)**: Stops the driven wheels spinning when pulling away or accelerating on a slippery road. It cuts engine power and/or brakes the spinning wheel. It needs ABS wheel-speed sensors, an ABS unit that can brake by itself, and an engine ECU that accepts "reduce power" requests. Stability control (ESC/VSC) adds skid control in corners.

**Turbocharger**: A turbine spun by exhaust gas that pushes extra air into the engine, so it can burn more fuel and make more power from the same displacement.

**Turbo lag and turbo sizing**: A turbo only makes boost once the exhaust flow spins it fast enough. **Lag** is the delay between pressing the accelerator and the boost arriving. Turbos are sized to the engine's airflow: too big for the engine and it barely spins (lots of lag, little or no boost); too small and it runs out of breath at high revs.

**UART (serial port, "TTL serial")**: The simple two-wire link (TX = transmit, RX = receive, plus ground) that chips use to send text to each other. Inside an ELM327 adapter, the ELM chip talks to the Bluetooth module over UART. A USB-to-serial adapter (FTDI, CP2102 or CH340 chip) turns the same signals into a USB port. The voltage level matters: 3.3 V and 5 V parts don't always mix.

**Vacuum leak**: Air getting into the engine through a cracked hose or gasket, past the sensors. The engine runs lean and the idle becomes unsteady. Rubber shrinks in the cold, so leaks can be worse in winter.

**Variable valve timing (VVT)**: The engine can shift when its valves open and close while running, instead of using one fixed compromise. It improves both low-speed economy and high-rpm power. Makers have their own names: Toyota VVT-i, Honda VTEC/i-VTEC, Mitsubishi MIVEC.

**Volumetric efficiency (VE)**: How well an engine fills its cylinders with air compared with their full size, as a percentage. It changes with RPM and throttle. The speed-density method needs it; if we don't know it exactly, our fuel estimates are right in ranking but off in absolute value.

**Wastegate**: A valve that lets some exhaust gas bypass the turbo's turbine, to cap boost at a set level. Without a working wastegate, boost can keep rising until something breaks.

**Weakest link (tuning)**: When power goes up, the first part that can't cope fails first: often the clutch or automatic gearbox, then pistons, rods or the turbo. Upgrading one part just moves the weak point to the next one.
