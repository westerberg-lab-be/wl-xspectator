# What the Basler cameras change in the design

Status: **DRAFT, 2026-12-24.** The PI decided its two open points that day (§8); the rest is unreviewed. It changes §3.1 to §3.3, §3.5 and §12 of
`2026-12-16-wl-xcamacq-design.md`; everything else there stands. **Nothing is ordered.** The camera is the PI's
**tentative** choice of 2026-12-23. No number here is a measurement of our system.

Marks: **MAKER**, read in Basler's product documentation on 2026-12-23. **COMPUTED**, our arithmetic. **ASSUMED** and
**UNVERIFIED** as in the design.

## 1. The camera (replaces §3.1's table)
Four **Basler a2A2464-115g5mBAS** a rig: mono, 2448 x 2048 pixels of 3.45 µm, global shutter, on 5G Ethernet.
- **Why:** its sensor catches about 35 % of the light at 940 nm (COMPUTED from two maker figures; no single measured
  figure was found). The Blackfly S sensors first considered catch about 7 %, by another maker's measured curves.
- **The rule "same maker as the eye cameras" still holds:** the eye cameras are tentatively Basler's too.
- **Each needs its own 12 to 24 V**, about 5.2 W; it takes no power over the network cable (MAKER). Four draw about
  21 W, more than the 18 W the eye box design counted.

## 2. Picture size, and a setting for the body cameras
| Picture, 8 bits, 100/s | On the wire (COMPUTED) | Through a 2.5G port |
|---|---|---|
| 1920 x 1200 | 1.9 Gb/s | fits |
| 1200 x 1920, upright | 1.9 Gb/s | fits |
| 2448 x 2048, the whole sensor | 4.0 Gb/s | does not: about 60/s at most |
| 2448 x 2048 at 50/s | 2.0 Gb/s | fits, about a fifth to spare |

- **Face views: 1920 x 1200 at 100/s.**
- **Body views: a setting with two values (the PI, 2026-12-24).**

  | Setting | Picture | Rate | View at 80 cm, 8.5 mm lens (COMPUTED; the distance is ASSUMED) |
  |---|---|---|---|
  | **upright** | 1200 x 1920 | 100/s | 39 cm wide, 62 cm high: down to the feet, as §3.1 asks |
  | **full frame** | 2448 x 2048 | 50/s | 79 cm wide, 66 cm high: outstretched arms too |

- The camera does not have to be turned for the upright picture: the sensor has the rows.
- **Why 50 and not 60:** triggers are divided from the eye box's 1000 pulses a second, which 60 does not divide. At 50 the body
  cameras take exactly every second trigger of the face cameras.
- **What the setting changes:** the eye box gives the body cameras every 20th pulse in place of every 10th (at 500/s, every 10th
  in place of every 5th). In every other set the body frames are then **not due**, which is neither lost nor late: grouping,
  pose, the signals message and the files must each say so. Body signals come half as often.
- It is set before a session and written in its files, never changed during one **[call]**.
- Pose shrinks the picture anyway: on the one card timed, four cameras at 100/s fit only at 640 x 400
  (`docs/measurements/linux-nvidia/2026-12-24-pose-summary.md`). The recorded video keeps the full size.

## 3. The link (replaces the card in §3.5's slot 2)
Four cameras, one fanless switch in the booth, one 10G fiber, one network card in the camera PC.
- **The cameras run at 2.5G, not 5G.** All four send at once. At 2.5G each the fiber empties the switch as fast as it
  fills, and about 45 KB waits (COMPUTED, by a small simulation). At 5G it would be 4.7 MB, and pictures would be lost.
- **The switch's memory is below the maker's advice.** Basler advises more than 512 KB a port; the switch in view has 1.5 MB
  for ten ports, about 150 KB each. The arithmetic says this is enough at 2.5G. Only the bench can show it, so
  **the bench test is four cameras for four hours with no picture lost**, before a second rig's switches are bought.
- **Settings, from the maker:** packets of about 9000 bytes; larger receive and send queues on the card; lost packets asked
  for again. Packets asked for again are counted and shown.
- **The cameras' leads to the eye box** (supply, trigger, barcode): M8 with 6 pins at both ends (wl-xgaze, 2026-12-27), shield joined at the box and open at the camera. No ready lead with a male plug at each end was found; an open-ended one is joined to
  a second plug. **An eye camera has the same socket, so each lead is labeled at both ends:** a behavior lead in an eye camera would give it 24 V and tie its ground to the box.
- **Not in series production yet:** the maker's page of the a2A2464-115g5mBAS says so, "All information is subject to change" (MAKER, read 2026-12-27). When it can be delivered is asked before an order.
- **Unproven:** the switch's electrical noise beside neural recording. Its power brick stays outside the booth if the lead
  reaches.
- **Copper in the booth (the PI, 2026-12-27):** the lab's rule is fiber there. The camera has only a copper port (MAKER, read 2026-12-27), so short copper cables
  to the switch in the booth are an exception; only fiber passes the wall. **Before any animal:** a recording in the empty booth with the cameras, the switch and their
  supplies off and on. **Open:** shielded cables, which the maker recommends, or unshielded, the lab's standard, which joins no grounds: the maker is asked, and the test compares both.

## 4. What each picture carries (settles §3.3's "needed of each camera")
The camera attaches these to each picture (MAKER; UNVERIFIED on a real one):
- its frame number, set to the long form: the short one starts over every 11 minutes at 100/s;
- the time, set to the start of the exposure, on the camera's own clock;
- **a count of the trigger edges it was given**, so a trigger it ignored shows as a jump;
- **the state of its input lines when it was triggered**, which gives the barcode;
- the exposure and gain it used.

**Wiring:** the trigger on the isolated input, which needs more than 5 mA; the barcode on one of the two other lines, which
take 0 to 24 V and read high above 2.0 V (MAKER). The eye box drives both.

**A finer time, if the eye box can log it** (wl-sync's idea, 2026-12-24): each behavior trigger falls on a known eye pulse, and
the sync box stamps each left-eye exposure. If the eye box logs which pulse each behavior trigger was, a picture's time
comes from that, and the barcode checks it. It holds only while the left eye camera runs. Asked of the eye tracker.

## 5. Lenses, filters, lamps (paper only; a cardboard mock-up comes first)
- **The lamp itself is on hold (the PI, 2026-12-24)** until Basler says whether it can supply a bar light at 940 nm; its manual lists
  infrared bars at 850 nm only, the eye lamp's own band. The PI's idea for the place: one bar on the left and one on the right edge
  of the monitor. The light figures below are for LED modules at 60 cm and must be worked out again for any other lamp or place.
- **Lenses:** 8.5 mm for the body at 80 cm, 16 mm for the face at 40 cm; both distances are ASSUMED. A 940 nm filter on each.
- **Exposure: 1 ms, not 2.** Reaching macaques move the wrist at about 0.9 to 1.2 m/s (doi 10.3389/fpsyg.2013.00114): 3 to 4
  pixels of blur in the body view at 1 ms, twice that at 2 ms (COMPUTED).
- **Two lamps, one a side**, each four LEDs at 940 nm, with a setting of two values (the PI, 2026-12-24):
  **flash, the default**: 1.5 A for the 1 ms of each exposure, 100 times a second; or **steady**, at a lower current.
- With the body cameras at 50/s the lamps still flash at 100/s, for the face cameras.
- **Why the electronics must hold both modes:** worst case at the animal's eyes, with the eye lamp's planned 70 W/m²
  (COMPUTED; the limit is about 90, from §3.2):

  | Behavior lamps | They add | Sum with the eye lamp |
  |---|---|---|
  | flash, as planned | 4 W/m² | 74 |
  | flash, stuck on, held to 15 % by the electronics | 6 W/m² | 76 |
  | steady, at its limit | 16 W/m² | 86 |
  | steady at the flash current, no limit | 40 W/m² | **110, over** |

- **So the limits are part of the lamp, with no program in the way.** At the flash current, the on-time is held to 15 %, whatever
  the input does. In steady, the current is held to what gives 16 W/m² in all, about 0.6 A a lamp (COMPUTED, taking light as
  proportional to current).
- **The setting itself must not be able to do harm:** no single fault, a wrong or broken mode signal included, may give steady
  light at the flash current. With no mode signal the lamp is in flash, or dark.
- In steady, a picture gets about two fifths of the flash light at the same exposure (COMPUTED). At 86 of 90, steady leaves little
  room: the measurement at the animal's eyes is made in both modes.
- The mode is set before a session, never changed during one, and written in its files **[call]**.
- **WELFARE.** This changes §3.2's "on while a session runs" and the eye box design, which leaves flashing out.
  The PI decided the two modes and steady's level **as a design** on 2026-12-24. The lamps are
  the eye tracker's welfare item 2: the PI sees them as built, and approves the measured light before any animal.

## 6. The program
The maker's library is closed, and the PI decided on 2026-12-23 to keep the code that calls it private. This repository keeps
only the way in; without the private part it builds and tests on simulated cameras. The plan for that goes to the PI
separately.

## 7. What replaces §12's camera risks
| Risk | Settled by |
|---|---|
| Pictures lost in the switch | the four-hour bench test, §3 |
| Too little light on dark fur: signal to noise about 13 on the face, 15 on the body (COMPUTED) | one lamp and one camera; the driver is built for 3 A and set to 1.5 |
| One lamp a side does not cover both face and feet | the mock-up, then one lamp |
| The face lens keeps only about 17 mm sharp at f/4 (COMPUTED) | the mock-up, and the first pictures |
| No report was found of this camera working or failing | one camera first |

## 8. What the PI decided, 2026-12-24
1. The lamps: "switch between flash triggered and steady", flash by default. Steady: "Brighter steady light", up to 16 W/m² at the
   eyes, 86 with the eye lamp.
2. The body views: "switch option between 100 fps upright and 60 fps full frame"; then, for the full frame, "50 a second".
