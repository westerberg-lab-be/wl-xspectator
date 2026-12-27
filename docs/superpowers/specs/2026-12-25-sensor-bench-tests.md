# Bench tests for the new sensors, and what to order for them

**Status: DRAFT, 2026-12-25.** This is steps 1 to 3 of §4 in [the approved sensor plan](2026-12-25-sensor-suite-design.md). **No test here puts anything on an animal.** Limits are set
before any result is seen; those marked **[call]** are this document's. Each test gets a record under `docs/measurements/`, naming the parts and the script used.

## 1. To order (the PI orders; prices read 2026-12-25, single pieces before tax)

| Part | Number | For | Price |
|---|---|---|---|
| Pulse sensor, one spare | 2 x SparkFun 11574 (DigiKey) | tests A, B, C, D | $63.76 |
| Breath probe | ADInstruments MLT1401 (Physitemp IT-18) | B, C, E | $137.00 |
| Its bench amplifier | Adafruit 1778 (AD8495) | B, C, E | $11.95 |
| Breath sensor for a tube | Sensirion SDP816-125PA (DigiKey) | B, E | $30.85 |
| Accelerometer's evaluation board | EVAL-ADXL354CZ (DigiKey) | B, G | €39.87 |
| Lever load cell | TE FX293X-100A-0025-L (DigiKey) | B, F | €23.73 |
| Four chair load cells | Seeed 114990100 (DigiKey) | B, F | €36.56 |
| Four amplifiers for them | TI INA826AIDR (DigiKey) | F | €24.44 |
| Radar for the empty booth | RFbeam K-LC5-RFB-00C (DigiKey) | H | €35.59 |
| **Without the heat camera** | | | **$243.56 and €160.19** |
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
| **G** | **Motion of the empty chair**, below | see below |
| **H** | **Radar in the empty booth.** As B, with the radar off, on but silent, sending into an absorber, and sending at the chest's place, at 0.3, 0.6 and 1 m, on a battery of its own. Its tuning pin holds it above 24.15 GHz, as the EU rules need | as B |
| **I** | **Broken wires**, asked for by wl-xmultitap's add-on board design (its §10). Clip and accelerometer: supply current and outputs with each wire cut, each pair shorted, ground cut and unplugged; the clip also worn, idle, dark, knocked, and after power goes. Load cells: zero and full scale of each, the chair's four at 2.5 V too, and what the empty chair puts on each. Probe: its plug, resistance, slowest drift. Air tube: blocked and wet. Radar: output range and tuning voltage | no limit: the numbers decide which faults the board can recognize |

**B is also done with the network parts in the empty booth** (the PI, 2026-12-27, the condition for copper network cables there): the five cameras, their switch and supplies, and the heat camera with its
converter: all off, then each group on, sending pictures, with shielded and with unshielded cables. It passes as B does.

**B is repeated once the sensors hang on the multitap's add-on board,** at its full load: the added current could change the noise at the electrodes.

**G, by wl-xtilt's advice.** The evaluation board is mounted where the chair sensor will sit, at the same bolt: metal to metal on a small thick plate with short metal standoffs, one of them close to the sensor, insulated
from the plate, the cable fixed close by. The upward axis reads 1 g at rest. Then:
1. Tap the chair: no ringing below 500 Hz.
2. Take it off, bolt it back: the same tap reads the same.
3. Record on a heavy, still surface, then on the empty chair with fans, pumps and the juicer running. The difference is what the room adds.
4. Compare with what a breath would give. If the empty chair alone is louder than that at 0.5 to 0.8 Hz, the raw motion board is not worth making for breath.

An animal in its normal session comes after that, and only with the PI's yes to how the board is fixed out of its reach.

## 3. Order
A, F, G and I need no recording system and come first (the parts of I that need the clip worn wait for D's electrical check). Then B and H together, since both need the headstage. Then C, D and E. The heat camera is needed for its part of B and E only.
