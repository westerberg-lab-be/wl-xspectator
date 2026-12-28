# Bench tests for the new sensors, and what to order for them

**Status: DRAFT, 2026-12-25.** This is steps 1 and 2 of §4 in [the approved sensor plan](2026-12-25-sensor-suite-design.md). **No test here puts anything on an animal.** Limits are set
before any result is seen; those marked **[call]** are this document's. Each test gets a record under `docs/measurements/`, naming the parts and the script used.

## 1. To order (the PI orders; prices read 2026-12-25, single pieces before tax)

| Part | Number | For | Price |
|---|---|---|---|
| Pulse sensor, one spare | 2 x SparkFun 11574 (DigiKey) | tests A, B, C, D | $63.76 |
| Breath probe | ADInstruments MLT1401 (Physitemp IT-18) | B, C, E | $137.00 |
| Its bench amplifier | Adafruit 1778 (AD8495) | B, C, E | $11.95 |
| Breath sensor for a tube | Sensirion SDP816-125PA (DigiKey) | B, E | $30.85 |
| Lever load cell | TE FX293X-100A-0025-L (DigiKey) | B, F | €23.73 |
| Four chair load cells | Seeed 114990100 (DigiKey) | B, F | €36.56 |
| Four amplifiers for them | TI INA826AIDR (DigiKey) | F | €24.44 |
| Radar for the empty booth | RFbeam K-LC5-RFB-00C (DigiKey) | H | €35.59 |
| **Without the heat camera** | | | **$243.56 and €120.32** |
| Heat camera, with two converters and their fiber modules | Optris Xi 410 LT; StarTech MCM1110SFP | B, E | about €2,682 |

- The bench amplifier is made for a type K probe, and ours is type T. Near body temperature the two are close, so it serves to see breath; the scale comes from a
  water bath at two known temperatures. The probe's plug is UNVERIFIED; the wires can be screwed on.
- **Needed and perhaps already here:** something that records eight voltages at 1000/s or more; a signal generator and an oscilloscope; a green and an 850 nm light-emitting diode; a neural headstage and its
  recording system with saline; known weights to 20 kg; a battery supply of 5 V and 3.3 V.

## 2. The tests

| | Test | Passes when |
|---|---|---|
| **A** | **The pulse sensor's delay.** A green diode flickers at 0.5 to 25 Hz, driven by the generator; its light and the sensor's output are recorded together. Then a made-up pulse wave at 60, 120, 180 and 240 a minute. All of it at 5 V and at 3.1 to 3.3 V, which is what the add-on board will feed it | after the software undoes the circuit, the foot of each wave is found within 10 ms at every rate **[call]** |
| **B** | **Noise in the neural recording.** A headstage in saline, 10 min for each sensor, off and on, in shuffled order, all other devices running | no new line in the spectrum from 0.1 Hz to 10 kHz and under 5 % more noise in the spike band **[call]** |
| **C** | **Our lamps on the pulse sensor and the breath probe.** Sensor covered on a person's ear, then 850 nm steady light and 940 nm flashes, at what the plan allows for the eyes | the same beats are found with the lamps on and off; the probe's reading shifts by less than a tenth of a breath's swing **[call]** |
| **D** | **The clip on a person, for an hour.** Skin looked at before and after, temperature under the clip, force of the clip. The leakage and insulation test is done by a qualified person first | under 1 °C warmer than the other ear **[call]**; no mark after ten minutes |
| **E** | **Breath on a person.** Probe above a juice tube at 0, 5 and 10 mm in front of the nostril; the air tube; the heat camera. A chest band is the reference. With and without drinking | 95 % of breaths found, 2 % false at most **[call]**; the delay and its spread are written down |
| **F** | **Force.** Known weights on the lever cell and on the four chair cells, up and down, then an hour of rest | lever within 3 % of full range; chair within 0.1 kg after an hour **[call]** |
| **H** | **Radar in the empty booth.** As B, with the radar off, on but silent, sending into an absorber, and sending at the chest's place, at 0.3, 0.6 and 1 m, on a battery of its own. Its tuning pin holds it above 24.15 GHz, as the EU rules need | as B |
| **I** | **Broken wires**, asked for by wl-xmultitap's add-on board design (its §10). Clip: supply current and outputs with each wire cut, each pair shorted, ground cut and unplugged; also worn, idle, dark, knocked, and after power goes. Load cells: zero and full scale of each, the chair's four at 2.5 V too, and what the empty chair puts on each. **Lever cell, breath pressure sensor and the chair's cells: the supply current and the output of each, healthy and with each wire cut in turn,** at 5 V (the chair's cells at 2.5 V): that current is how the board tells a wrong plug from a real reading. For the pressure sensor also: does its output follow its supply, and how much does its current vary (the board's smallest step there is 18 mV). Probe: its plug, resistance, slowest drift, **the capacitance across the supply of the lever cell and of the pressure sensor, unpowered; the insulation of the chair cells, the lever cell and their mountings, dry and wet (the design's §5);** **and its insulation: the resistance from both wires to saline around the tip, new and again after cleaning and bending; and the hum on its signal with the lead beside mains cables,** since its wires hang on about 12 MΩ and its lead may have no shield. On the board: the 200 kΩ in each of the probe's wires and in its shield's contact, before first use and at set times after, since a shorted resistor there shows nowhere else. Chair cells: each one's own zero (the board counts on 0.3 mV/V or less). Air tube: blocked and wet. Radar: output range and tuning voltage | no limit: the numbers decide which faults the board can recognize |

**B is also done with the network parts in the empty booth** (the PI, 2026-12-27, the condition for copper network cables there): the five cameras, their switch and supplies, and the heat camera with its
converter: all off, then each group on, sending pictures, with shielded and with unshielded cables. It passes as B does.

**B is repeated once the sensors hang on the multitap's add-on board,** at its full load: the added current could change the noise at the electrodes.

**There is no test G any more** (motion of the empty chair): the PI dropped the accelerometer on 2026-12-27, since wl-xtilt already reports the chair's motion and breath does not reach a braced chair.

## 3. Order
A, F and I need no recording system and come first (the parts of I that need the clip worn wait for D's electrical check). Then B and H together, since both need the headstage. Then C, D and E. The heat camera is needed for its part of B and E only.
