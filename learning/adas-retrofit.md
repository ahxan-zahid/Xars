# Adding ADAS and other features to a car that didn't come with them

Written 2026-11-20. General knowledge. Example: Toyota Safety Sense (TSS) on a Prius. Confidence is marked where it matters.

## Short answer

- **Same generation, higher trim had it** (e.g. a 4th-gen Prius grade without TSS, when other grades of that same generation had it): sometimes possible with factory parts. It costs a lot, needs dealer-level software and calibration, and partial success is common.
- **Older generation that never had it**: not realistic. The car's brakes, steering and network weren't built to take commands from a driver-assist computer.
- **What actually works on any car**: an aftermarket **warning-only** system (forward-collision and lane-departure *warnings*). It beeps; it never brakes or steers.

## Why it isn't like fitting a new stereo

ADAS isn't one box. It's a loop of three parts, and **all three** have to exist and understand each other:

| Part | On a TSS Prius | What it does |
|---|---|---|
| **Sensors** | Camera on the windscreen behind the mirror; millimetre-wave radar behind the front badge | See cars, people, lane lines |
| **Brain** | Camera/radar ECUs (on TSS-P cars, also a "driving support" ECU) | Decide "brake now" or "steer left a little" |
| **Actuators** | Brake actuator (ABS/VSC unit), electric power steering (EPS), engine/hybrid ECU, instrument cluster | Actually brake, steer, slow down, and show warnings |

The sensors and brain can be bolted in. The actuators are the problem:

- **Automatic braking (AEB / "Pre-Collision")** needs a brake actuator that can build pressure **by itself** when the network tells it to. A basic ABS unit can only *release* pressure to stop a wheel locking. It can't brake on its own.
- **Lane keeping / lane centring** needs electric power steering that accepts a "turn this much" command over CAN. Older EPS (or hydraulic steering) can't.
- **Radar cruise control** needs drive-by-wire throttle plus that brake actuator, so the car can slow down and speed up.
- **The network** (CAN bus) must carry these messages, and every ECU's software must expect them. A car without TSS often has different part numbers for the brake actuator, EPS and gateway, even when they look the same.

So "installing TSS" in a non-TSS car often means swapping the brake actuator, EPS, sensors, brackets, wiring, cluster, and sometimes the windscreen. Then each ECU has to be configured.

## The three cases, honestly

### 1. Same generation, the option existed on another grade

This is the only factory-retrofit route that sometimes works.

What it usually takes:

1. Find the exact part numbers a factory-TSS car of **your model code and year** uses, from Toyota's parts catalogue (EPC) by chassis number. Compare them with yours: camera, radar, ECUs, brake actuator, EPS, cluster, wiring harnesses, brackets, radar-transparent badge, windscreen with camera mount.
2. Fit the parts and wiring. If the brake actuator or EPS is swapped, that's **safety-critical work**: brake hydraulics must be bled properly, and steering parts need correct torque and alignment.
3. Configure the ECUs with Toyota's dealer software (Techstream) so they know the car now has the system.
4. **Calibrate the camera and radar** with targets at measured distances on level ground. Being off by a degree can make it brake for nothing (phantom braking) or miss a real car.
5. Test-drive and confirm no warning lights or stored codes.

Realistic outcome: some owners get parts of it working (e.g. warnings, but not lane steering). Used ECUs are often locked to their original car and may need recoding. Cost can easily approach what the car itself is worth. **Confidence: medium.** It depends heavily on the exact model and market, so check owner forums for that chassis code before spending anything.

### 2. Older generation, never offered

For example, a 3rd-gen Prius (XW30) to full TSS. Its brakes, steering and network were designed before TSS existed. Even where some top grades had radar cruise and a pre-collision system (**medium confidence**: varied by market), that was a different, older system, not TSS. In practice this is a full redesign. Treat it as not possible.

### 3. Aftermarket

- **Warning-only systems** (e.g. Mobileye-type units, or dashcams with forward-collision and lane-departure warnings). These fit any car, including the eK Wagon, and don't touch the brakes or steering. They're the realistic, safe option. Quality varies a lot; a cheap dashcam's "FCW" is much weaker than a proper unit.
- **openpilot** (comma.ai): open-source driver-assist software. It doesn't add capability the car lacks. It needs a car that already has factory radar cruise and lane-keep hardware (for Toyota, roughly TSS-P or later), and it reuses those actuators. It's not a way to add ADAS to a car without it.
- **Don't** fit anything that injects fake CAN messages to force brakes or steering on a car not designed for it. A bug there can brake hard on a highway or turn the wheel by itself.

## Legal, insurance, liability

- A modified braking or steering system may need disclosure to your insurer. An undisclosed change can void cover after a crash.
- Roadworthiness or inspection rules differ by country. Ask a local inspection centre before you start.
- If a retrofitted system brakes or steers wrongly and causes a crash, the liability is yours, not Toyota's.

## What it means for our cars

- **eK Wagon (2007, H82W)**: no factory ADAS on this generation as far as we know (**medium confidence**). Whether it has electric power steering, stability control, or drive-by-wire is **UNVERIFIED** for our car. Either way, the brakes and steering weren't designed to take commands. Only a warning-only aftermarket unit makes sense. Whether it has ABS, and whether any grade offered cruise control, is also **UNVERIFIED**. Easy wins: reversing camera or parking sensors, a TPMS kit, a dashcam. A 360° kit is possible too; first check the head unit's camera input and whether the small mirrors have room for the side cameras. Whether it has curtain airbags is **UNVERIFIED** (look for "SRS AIRBAG" labels on the pillars or roof trim).
- **A future car**: if ADAS matters, **buy a car that had it from the factory**. It's far cheaper and safer than any retrofit. Check the exact grade, since in many generations only some grades had it.

## Other features: how retrofittable?

Two questions decide almost every case:

1. **Does it only inform the driver, or does it control the car?** A camera, beeper or screen can't crash the car. Anything that controls the **brakes, steering, throttle or airbags** can, if it goes wrong.
2. **Does it need the car's own computers to cooperate?** A stand-alone gadget only needs power. A feature built into the car's network needs matching parts and software configuration.

| Feature | What it needs | Retrofit verdict |
|---|---|---|
| Reversing camera, parking sensors, dashcam, Bluetooth / Android Auto head unit | Power, a screen or beeper, wiring | **Easy, low risk.** Aftermarket kits are made for this. |
| 360° surround-view camera | Four cameras, control box, wiring through doors, calibration, compatible screen | **Moderate effort, low risk.** Details below. |
| Tyre-pressure monitoring (TPMS) | Sensors in the valves or as valve caps, plus a display | **Easy.** Aftermarket kits work on any car. |
| Blind-spot / forward-collision *warning* | Aftermarket radar or camera kit | **Doable, warning only.** Quality varies a lot. |
| Remote central locking, alarm | Usually needs existing electric door locks | **Doable.** Get a reputable installer; poor alarm wiring causes battery drain and faults. |
| Auto headlights, rain-sensing wipers | Light / rain sensor and a control module | **Possible**, but often more wiring trouble than it's worth. |
| LED or HID bulbs in halogen headlights | Only fit if the headlight is made for them | **Often not road-legal.** A halogen reflector scatters LED/HID light and dazzles oncoming drivers. Change the whole headlight unit, not just the bulb. |
| **Conventional cruise control** (holds a set speed, no radar) | Throttle control + brake-pedal cancel switch | **Moderate.** Details below. |
| **Traction control / stability control (TCS / ESC)** | ABS unit with pump and valves, wheel-speed, yaw and steering-angle sensors, engine-ECU cooperation | **Hard.** Same generation sometimes; older car no. Details below. |
| **ABS on a car without it** | Wheel-speed sensors and toothed rings at all four wheels, ABS unit, new brake lines, ECU, wiring | **Not practical.** |
| Keyless start / push-button start kits | Bypasses the immobiliser | **Avoid.** Weakens anti-theft protection, and a fault can stop the engine. |
| Airbags | Factory SRS parts and the SRS computer | **Never DIY, never second-hand.** Airbags are explosive devices and can injure the person fitting them. |
| Radar cruise, emergency braking, lane keeping | See the ADAS sections above | **Same generation sometimes; older car no.** |

### Conventional cruise control

This is the most realistic "control" feature to add.

- **Drive-by-wire cars** (no throttle cable): the engine ECU often already has the cruise software built in, and the factory stalk was just left off on lower grades. Fitting the maker's stalk and wiring, and sometimes switching cruise on in the ECU with dealer software, can be enough. Whether a given car's ECU supports it depends on the exact part number. **Medium confidence**; check owner forums for that model code first.
- **Cable-throttle cars:** cruise needs an actuator that pulls the throttle cable (a vacuum or electric unit, often with its own small computer). That's either the factory system from a higher grade or a universal aftermarket kit.
- **Non-negotiable:** pressing the brake (and the clutch, on a manual) must cancel cruise every time. That depends on correct wiring to the brake-light switch. Have a professional fit it, and test that it cancels before you rely on it.

### Traction control and stability control

- **Traction control** cuts engine power and/or brakes a spinning wheel when it loses grip pulling away. **Stability control** goes further: it brakes single wheels to stop a skid in a corner.
- Both are built on the ABS unit. They need a version of that unit with a pump that can brake by itself, extra sensors (yaw rate, steering angle), and an engine ECU that accepts "reduce power" requests.
- **Same generation, a higher grade had it:** possible in principle by swapping the ABS/ESC unit, sensors and wiring, then configuring them. It involves the brake hydraulics, so it's **professional-only**: a bleeding or wiring mistake means brakes that may not work properly. Costly and rarely worth it.
- **Car that never had it on any grade:** not realistic.
- If you want it, choose a car that has it from the factory (ESC has been required on new cars in many markets for years, but not on older or cheaper cars).

### 360° camera (surround view, "bird's-eye view")

Four wide-angle cameras (front grille or badge, rear, and under each door mirror) feed a small computer that joins the images into a top-down view of the car. It only shows you things; it doesn't brake or steer. So it's one of the **safer** retrofits, and aftermarket kits are common. Fitting it is a real job, though, not plug-and-play.

**Two routes:**

- **Factory system from a higher grade** (e.g. Toyota's Panoramic View Monitor), same generation: needs the camera mirrors, bumper or grille parts, the camera computer, a matching head unit, wiring, and dealer configuration and calibration. Usually far more expensive and fiddly than aftermarket.
- **Aftermarket kit** (the realistic route): four cameras + control box + wiring + a calibration mat. It shows on the head unit if that has a suitable camera input, or on its own screen.

**What fitting involves:**

1. **Mounting the cameras.** The side cameras usually go into a hole drilled in the bottom of each mirror housing. That's permanent, and it needs a good seal or water gets in. Small mirrors (as on kei cars) leave little room, so check the kit's camera size first.
2. **Running cables** through the rubber boots between door and body, behind the trim, and to the rear. This means taking off door cards and interior trim panels.
3. **Power and signals.** Feed it from switched (accessory) power, not a permanent 12 V supply, or it can drain the battery. Most kits also want the reverse signal and the indicator signals, so the view switches automatically when you reverse or indicate.
4. **Calibration.** Lay the supplied pattern mats around the car on flat ground and run the kit's calibration. Bad calibration gives misaligned seams and wrong distances.
5. **Screen compatibility.** Camera video comes in different analogue formats (CVBS, AHD 720p/1080p). The head unit must accept the kit's format and resolution. Many Android head units list the 360 kits they support. Check this **before** buying.

**Safety points:**

- **Airbags:** never run cables across or tie them to curtain airbags (along the roof edge and pillars) or side airbags in the seats or doors. A wire in the wrong place can block an airbag or turn into a projectile when it fires. If a pillar trim has an "SRS AIRBAG" label, route the cable behind the airbag, the way the factory wiring goes, or get a professional to do it.
- **The image is stitched together and distorted.** Tall objects (poles, kerbs, a child standing close) can look stretched or vanish at the seams. Use it as an extra aid alongside the mirrors and turning your head, not instead of them.
- Mount the screen where it doesn't block your view of the road, and fuse the power feed properly.

**Quality varies a lot.** Cheap kits have poor night vision, blurry seams and flimsy cameras. Look for real owner reviews and night-time footage, a proper calibration process, and waterproof (IP67-class) cameras.

**DIY or pro?** A confident DIYer can fit one in a day or two. For a beginner, a professional installer is the better choice: the drilling can't be undone, and the airbag routing matters.

## How to check a specific car

1. Look for the sensors: a camera housing behind the rear-view mirror, and a flat plastic panel or special badge in the grille (radar).
2. Look for the buttons: the cruise-control stalk with a distance-setting button, a lane-assist button, a "PCS" setting in the dashboard menu.
3. Decode the grade and options from the chassis number in the maker's parts catalogue (or ask a dealer).
4. **ABS / traction control:** at key-on (engine off), watch the dashboard. An "ABS" light and a skidding-car light (often labelled TCS, TRC, ESC or VSC) that come on briefly and go out mean the car has them. An "OFF" button with the skidding-car symbol also means traction or stability control is fitted.
5. **Throttle cable or drive-by-wire:** look at the throttle body on the intake. A cable running to a pulley on its side means a cable throttle; only an electrical plug means drive-by-wire.
