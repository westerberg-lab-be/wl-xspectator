# The behavior lamp's driver and its two current limits — the circuit

**Status: PROPOSED, 2026-12-27. WELFARE.** For XA-009. Nothing is built, ordered or measured. Every current, light and heat here is COMPUTED or comes from
a **simulation with simplified models, which is not a measurement**: [the tables](../../measurements/simulation/2026-12-27-lamp-limit-tables.md), written by
`tools/simulate_lamp.py`. It works out §2 of [the limit's design](2026-12-27-lamp-limit-design.md) for the unit chosen there in §0. The limits' values and the
measured light stay the PI's, before any animal.

## 1. The answer first

- **No single electrical fault passes 90 W/m² in the simulation**, with one row or two. Two rows: 155 faults; one row: the 49 that touch it. The worst is the eye lamp at its own fault, 71.4 + 14.4 = 85.8 W/m²; of this lamp's own faults, 24 V onto its LEDs past limit 2, 82.5 with two rows and 82.6 with one.
- **One wrong plug passes 90 W/m² on the default board, and nothing in hardware stops it.** The eye lamp (M850LP1) with its lens, in the place of one of our three units: about 45 to 110 W/m² from that one lamp, and 65 more if another eye lamp
  is in its own place (COMPUTED from wl-xgaze's figures). It is one human slip, with labels alone against it; no current limit can see it. **The PI decides before any animal:** either the marks of §8b are fitted, which keep the row dark, or the default board is
  accepted knowing this. We and the independent review recommend the marks.
- **The check before each session (§6, PROPOSED) finds every lost limit 2 with two rows, and has one known gap:** with one row, on a low supply and with units of high voltage, a lost limit 2 can pass it. The light is then 80 W/m² at the most, later 82.4 at the highest supply, at 60 cm; the monthly test by hand at 24 V or more finds it (§6).
- **Every figure of light here holds at 60 cm from our units, and nearer it is more.** 90 W/m² is reached at **52 cm** with the eye lamp at its own fault, at **50 cm** with limit 2 gone, and at **58 cm** with both at once (§4a). So the distance is held mechanically,
  and the lamp is accepted on **measured** light at the nearest place the eyes can reach.
- **Limit 2, in the lamp, is always the lower one:** 0.72 to 0.80 A over its tolerance, 0.76 A nominal. Limit 1, in the box (0.87 to 0.98 A, the eye box's
  side), is only the backup. They do not meet unless one has failed.
- **Steady light is therefore 16 % lower than the 0.9 A first planned:** 14 W/m² at worst from both lamps, about 10 with typical units.

## 2. The circuit

```
 M8 plug, male, 4 pins: 1 = +24 V, 2 = open, 3 = trigger, 4 = ground (LG)

 pin 1 --F1--+--D1-->|--ND--L1--R19--N2--+-- U1A in   out -- R1A --+
             |                       |   |      adj ---------------+
          D2, D5                    C1   |                         |
             |                       |   +-- U1B in   out -- R1B --+
            LG                      LG          adj ---------------+
                                                                   |
                                                           +-------+
                                                           |
   limit 2 = U1A + R1A beside U1B + R1B                    +-- VC, the store: C2, R5 (bleed)
                                                           |
                                +--------------------------+---------------------+
                                |                                                |
                          R2 (8.2 ohm)                                    R202 (8.2 ohm)
                                |                                                |
                     sockets 1, 2, 3 in series                        sockets 4, 5, 6 in series
                      (three M940L3, row 1)                            (row 2, may stay empty)
                                |                                                |
                          Q1 drain                                         Q201 drain
                 U2B --R15-- gate                               U202A --R215-- gate
                          Q1 source                                        Q201 source
                                |                                                |
                          R3 (0.33 ohm)                                   R203 (0.33 ohm)
                                |                                                |
                                LG                                               LG

 5 V rail:   N2 --R4--R24-- V5, held by U3 beside U9 (two shunts, 5.0 V), C3
 row 2:      JP2: 1 = V5, 2 = V52, 3 = LG. 1-2: row 2 in use, 2-3: not. U210 (5.0 V shunt) and R220 from V52 to LG, always fitted
 trigger:    pin 3 --+-- D4 -->|-- R6 --+-- T2 --> U2A (+)      U2A (-) = V5 divided by R8, R9 = 0.626 V
                     |                  |                       R10: hysteresis from EN to T2
                    D3 (to LG)         R7, C4 (to LG)           U2A out = EN
 hold-off:   ND (behind D1) --R17--+-- SENSE of U4               U4 RESET, open drain --> T2: holds the trigger low
                                 R18, C6 (to LG)                until ND was over 18 V for 300 ms; R20 from CT to V5
                                                             MR of U4 to V5
 level:      EN --R90--R11--+-- REF --> U2B (+)               R12, C7 to LG: REF = 0.327 V when EN is high
             EN --R290--R211--+-- REF2 --> U202A (+)          R212, C207 to LG, the same for row 2
             (R90 and R290, 0 ohm: "marks not used". With the marks of §8b four switches take the place of each)
 each row:   source --R13-- (-) input, C5 from output to it; R14 from V5 (row 2: V52) pulls the input up by 14 mV, so that EN low is surely off
 U202B:      not used: a follower with its input at LG
```

R4 and R24 1.5 kΩ, R5 10 k, R6 39 k, R7 26.1 k, R8 100 k, R9 14.3 k, R10 560 k, R11 14.3 k, R12 1 k, R13 1 k, R14 330 k, R15 100 Ω, R16 100 k (gate to ground), R17 430 k, R18 10 k, R19 2 Ω, R20 100 k, R90 0 Ω, R220 10 k; L1 10 µH;
C1 330 µF, C2 1000 µF, C3 100 nF, and 100 nF at each chip's supply pin: C12 at U2, C13 at U4, and from V52 C212 at U202; with the marks also C14 at U7, C15 at U8, and from V52 C214 at U207, C215 at U208; C4 100 pF, C5 2.2 nF, C6 1 nF, C7 10 nF. Row 2 has the same parts, numbered + 200. A socket's pins are Thorlabs' own: 1 = LED plus, 2 = LED minus, 3 and 4 = the unit's memory
chip, **left open unless the marks of §8b are fitted.**

| Part | What it does |
|---|---|
| F1 | opens at a short in the lamp if both limits let it through; the last resort, not a limit |
| D2, D5 | clamp surges, side by side; symmetrical, so a reversed supply does not drive them |
| D1 | blocks a reversed supply, and keeps the store from feeding back into the lead |
| L1, R19, C1 | keep a surge that gets past the clamps off U1 (§5a); C1 also keeps the regulators stable. **Aluminum, not ceramic** (§5) |
| U1A, U1B, R1A, R1B | **limit 2.** Two linear regulators, each a current source of 1.25 V / R1. An electronic fuse, as in the box, switches by its own logic; these are an analog loop and one resistor each, so the two limits do not fail for the same reason. Two share the heat |
| C2, R5 | the store for the flash; R5 empties it when the supply is off, with a time constant of 10 s |
| R4, R24, U3, U9 | the 5 V rail, fed ahead of limit 2, where the voltage does not sink with the LEDs'. It passes 12 mA at most at 36 V, 15 at 28.3 V with one of them shorted, and no LED hangs on it. Two resistors in series and two shunts side by side: no single one lost lets the rail climb |
| JP2, U210, R220 | on V5: row 2 in use. On ground, or without a shunt: row 2's driver has no supply and stays dark. U210 and R220 hold V52 between 0 and 5 V when no shunt is there (§8b) |
| R2, R202 | take a large part of the steady heat, in a resistor made for heat, and bound the peak by themselves when a driver fails |
| Q1, R3, U2B | one row's linear current driver: 0.95 A nominal, 0.90 to 0.993 A over its tolerance, so never more than the units' 1 A |
| U2A, D3, D4, R6 to R9 | make a clean "on" of the trigger, on at 2.1 V and off at 1.8 (simulated); the level is high enough for the lowest "low" U4 is sure to give, 0.4 V; D4 keeps lamp current from going home through the line when the ground is cut; D3 is symmetrical, since a one-way clamp would open that path again |
| U4 | the hold-off: dark until the supply has been up for 300 ms (180 to 420), also when the trigger is already high |

**Linear all the way:** what flows in is all that can light the LEDs, whatever they are. That is why limiting the input limits the light.

## 3. What the box sees, and the times

At the lamp's 24 V input, simulated. The spread is over all tolerances and 22.8 to 25.2 V; the last column is the supply's own fault, 28.3 V.

| The lamp | Lowest | Nominal | Highest |
|---|---|---|---|
(being simulated)

**The refill after a flash,** 100 flashes of 1 ms a second, nominal, current into the lamp:

| | 0.2 ms from the trigger | 0.5 | 1.0 (the peak) | 2 | 4 | 9.9 |
|---|---|---|---|---|---|---|
| one row | 73 mA | 166 | **303** | 214 | 107 | 25 |
| two rows | 144 mA | 335 | **607** | 425 | 203 | 35 |

- **It is not the expected 0.8 A for 1.3 ms.** A flash takes 0.95 mC from 1000 µF, and the store sinks by less than 1 V. That is too little to bring limit 2 to its current: it stays nearly closed as a resistor of about 2 Ω. So the refill climbs through the flash, peaks as it ends, and
  fades by half in about 2 ms. With one row it is over 100 mA from 0.3 to about 4 ms. **No filter was put in, and none is needed.** The whole table with its corners is in §10 of the tables.
- **A good moment to read is the flash's end,** 1.0 ms after the edge: about 300 mA a row, against 10 to 26 mA when nothing lights. At rest and when refused the current is under what the box can read (50 mA), so "no_current" is "under 100 mA at the flash's end", not a value.
- **Steady: 0.72 A at the least.**
- **At the input:** C1, 330 µF aluminum, 0.12 Ω of its own. Ahead of it: the lead, **at least 0.5 mm² and at most 5 m** (0.38 Ω both ways when warm, 0.076 Ω/m, the eye box's side; the simulation has 0.35 Ω, copper at room temperature), F1 0.04 Ω, D1 and R19, 2 Ω.
- **From the trigger's edge to 10, 50 and 90 % of the LED current:** (being simulated). No overshoot.
- **At a start** the box's output climbs as a ramp, 116 V/s, 71 to 185 over its tolerances, and it takes up to 2,200 µF (its side, calculated). C1 and C2 are 1,330 µF, so the lamp draws 0.15 A for 0.2 s (simulated), and 0.10 A for 0.33 s at the slowest. A second row needs **no more capacitance**.
- **The units' test, if it is built (§8), delays no flash.** The marks are read all the time. The only wait is the hold-off of 300 ms (180 to 420) after power.
  A row that was refused may light again 0.1 ms after its marks are right.

**Start and dips** (simulated, two rows, trigger already high; the box also holds the trigger low for its first 0.5 s, which is not counted on here):

| Case | What the light does |
|---|---|
| 24 V comes on, ramp and hold-off typical | dark while the store fills (0.20 s), on once at 0.46 s, stays |
| slowest ramp, shortest hold-off (180 ms) | full at 0.33 s, on once at 0.44 s: **0.11 s to spare** |
| fastest ramp | full at 0.13 s, on once at 0.28 to 0.53 s |
| dip to 20 V | nothing: the light stays |
| dip to 15 V for 5 ms, or to 0 V for 2 to 100 ms | dark, and on again once, 0.44 to 0.47 s after the supply is back |
| the first start **without** U4 | lit from 0.09 s, while the store still fills; the box has to give 0.79 A at once |

U4 counts from 18 V on, not from 24, and at the slowest ramp the rest of the climb takes about 0.1 s of its 180 ms or more. A dip that a person would not notice costs half a second of pictures. It does not repeat.

**The least supply.** Behind the box's 1 Ω and its Schottkys, with 5 m of warm lead, the plug has 20.6 V at the least at 0.8 A with everything else on, and 20.1 V for a moment while motors start (its side, calculated). Simulated, steady current in A with limit 2 nominal and at its highest:

| At the plug | R2, R202 | One row, units of 2.7 V | One row, 3.2 V (ASSUMED the worst) | Two rows, up to 3.2 V |
|---|---|---|---|---|
| 20.6 V | **8.2 Ω** | 0.756 / 0.794 | **0.709 / 0.710** | 0.756 / 0.795 |
| 20.6 V | 5.6 Ω | 0.756 / 0.795 | 0.756 / 0.794 | 0.757 / 0.795 |
| 20.1 V, for a moment | 8.2 Ω | 0.756 / 0.794 | 0.672 / 0.673 | 0.756 / 0.795 |

**R2 stays at 8.2 Ω.** Only one row of the worst units dims, by 6 %, and that is the safe direction; typical units and two rows lose nothing, and flashes lose nothing (§2c of the tables). 5.6 Ω would win those 6 %, and pay with more current through the units when Q1 shorts (2.9 A in place of 2.1 at 28.3 V)
and 1.1 W more in U1. The average light at a fault is the same with both, since the limits set it. Light limits come before brightness.

## 4. Faults

Two rows, the worst corner, both lamps counted as having the fault. All of them, and one row alone, are in the tables.

| Fault | Light at 60 cm, W/m² | 90 is reached at |
|---|---|---|
| **the eye lamp at its own fault,** this lamp in order | **85.8** (71.4 + 14.4) | 53 cm |
| 24 V onto the LEDs or the store, past limit 2: P1, N1, ND or N2 onto LA1 or LA2, P1 or N1 onto VC | 82.5 | 50 cm |
| limit 2 bypassed, U1A or R1A shorted, U1A's ADJ open or shorted | 82.4 | 50 cm |
| trigger high for good, at 5 or 24 V, or the same through U2A, R7, R8, R9 | 79.4 | 45 cm |
| a driver full on: Q1 shorted, its pad or its lower lead on ground, U2B stuck | 79.3, a unit gets up to 1.8 A for some milliseconds | 45 cm |
| no fault, steady | 79.2 | 45 cm |
| 24 V between units 1 and 2 / between 2 and 3 / behind unit 3 | 77.4 / 72.3 / 68.8 at the most | 42 / 32 / 23 cm |
| the pad of U1A, U1B, R2 or R202 on ground | 65.0 to 65.3, this lamp dark | |

**155 single faults, none over 90.** With the eye lamp at its own fault as well, which makes two, 88.9 at the most. With one row: 49 faults, none over 90 and none without a result: 82.6 at the most from this lamp's own faults (24 V onto LA1), 85.7 with the eye lamp's own fault alone, 89.0 with both. Eight of them, 24 V onto LB11, LB12 or LD1, did not finish with ngspice's first setting; a later one gave the figure, and the table names them.

- **What the peaks mean:** "a unit gets 1.9 A of 1" is a risk for the LED, for some milliseconds or for each flash, not for the average light. Its light against the retina's limit is in §9.
- **Two lost resistors of the marks' check,** one in each way, the LEDs in place (tables, §7):

| Lost, open | A missing mark | A shorted mark | What the test at fitting reads when only one of them is lost |
|---|---|---|---|
| **R85 and R96** (upper edges) | **lit** | dark | R85: Q7's gate stays low in step 2. R96: Q8's does |
| **R86 and R97** (lower edges) | dark | **lit** | R86: Q9's gate stays low in step 3. R97: Q10's does |
| R85 or R86 with the other way's other one | dark | dark | as above |
| R83 or R94 with any of them | dark in the simulation, **not proven:** an input left open drifts, and may stop where it reads good | the same | R83: Q7's or Q9's gate does not follow the marks in steps 1 to 3. R94: Q8's or Q10's |

  Lit means at most what limit 2 allows, 0.80 A, on a light that is not ours (§8). The test finds each of the six by itself, so that the second does not meet a first.
- **Two faults:** (being simulated) So each limit is tested alone, when built and at set times after (§6).

**Two common causes, two rows, the worst corner** (tables, §2d). On the 5 V hang the drivers' amplifiers and their level, the trigger's comparator, the hold-off and both ways of the marks. **Limit 2 and limit 1 use neither the 5 V nor the trigger,** so they are what is left:

| Cause | Light at the eyes | What still limits |
|---|---|---|
| 5 V gone | 65.0 W/m²: the eye lamp alone, this lamp dark | |
| 5 V at 5.5 or 7 V (forced; no single part does it) | 79.2 W/m², 0.80 A, peaks of 1.1 and 1.4 A in a row | limit 2 |
| all three shunts open, 18 V on the rail: three faults | 79.2 W/m² with chips that still work; they do not have to at 18 V, so: | limit 2 |
| **everything on the 5 V dead in the worst way:** both drivers full on for good, trigger, hold-off and marks without effect | **79.4 W/m²**, 0.80 A, peaks of 1.8 A in a row | **limit 2; limit 1 behind it** |
| 24 V on the trigger for good (a loose strand); also with U4 and the marks dead too | **79.4 W/m²**, 0.80 A, steady instead of flashing | limit 2 |

**With 24 V on the trigger wire the trigger can no longer be taken away.** The way off that remains is the box switching the 24 V: under 1 mA 2 ms later, with one row or two, though the trigger still stands at 25 V (simulated).

**Loose strands.** By the usual order of M8's four contacts (1-2-3-4 round a square, to be checked on the sockets' drawing), neighbors are 1-2, 2-3, 3-4 and 4-1.

| Where | Pins | What follows |
|---|---|---|
| lead's plug | 1-2, 2-3 | nothing, pin 2 is open |
| | 1-4 | 24 V shorted: limit 1 in the box, no light |
| | 3-4 | trigger at ground: dark |
| | 1-3, across the middle | 24 V on the trigger, above. D3 stands 36 V, D4 100 V; R6 lets 0.6 mA through; U2A's input and U4's output see at most 5.7 V of 7, held by U2's own diode to the 5 V rail |
| a unit's socket | 1-2 | that unit shorted: in the fault table |
| | 3-4, 4-1, 2-3 | with the marks fitted: tables, §9a. 1-4 and 2-3 mean dark, up to 65.4 W/m² with the store's last charge, the marks' chips see at most 5.8 V of 7; 3-4 means dark, as a shorted mark. **One of them is lit: 2-3 at the third unit** puts its LED minus on ground, past the driver: the row is on for good, 79.3 W/m², peaks of 1.8 A; that is "lower lead to ground" in the fault table. A mark can take 0.35 W, so it is a 0.6 W resistor. Without them pins 3 and 4 lead nowhere on the board |

**A regulator that fails toward its input.** U1A or U1B, in to out: "limit 2 gone", the second line of the table, 82.4 W/m². U3 or U9 has no input but R4 and R24: one of these shorted, the rail stays at 5.05 V and no chip sees more (tables, §2f); both shorted, or both shunts open, are two faults, and the lines above show what then remains.

**U1 too hot** goes off by itself at about 180 °C (onsemi's sheet, typical, not tested in production) and comes back; when, the sheet does not say. The average only falls: from 0.80 A to about 0.40 with both going off and on half of the time, 72 W/m² in place of 79, at 2, 20 or 200 times a second. No row ever gets
more than its driver lets through. **But it flickers,** down to fully dark at 2 a second, so pictures are lost, not eyes. The box's own limiter stays off after overheating until a person switches the lamp on again (its side, 2026-12-28), so it does not flicker.

**Reversed 24 V:** D1 blocks (28 of its 100 V), D2, D5 and D3 are symmetrical and do not conduct, D4 blocks at the trigger. No chip sees the plug more directly; simulated at −28.3 V, every chip's pin stays at 0 V.

**The wrong thing in a socket or on the lead:**

| Mix-up | What follows |
|---|---|
| our 24 V lead on a loose unit | dark: 24 V is on the LED's plus, and pin 2 of the lead is open. But the lead's trigger and ground meet the memory chip: 5 V backward through it may destroy it (its type is not published, UNVERIFIED) |
| a Basler light in a socket of a row | dark: the row's return is pin 2, which the maker leaves open. Wired across the row by hand: the same limited current, its light not known |
| an M850LP1 without a lens in a row | less light than one of ours, but at 850 nm (wl-xgaze) |
| **the eye lamp with its lens in a row** | **about 45 to 110 W/m²; not stopped** (§1, §8) |
| one of ours behind the eye lamp's lens | wl-xgaze's identity check is to keep it dark; not this board |

**No lens on our units** (the design's §0): a flat cover only.

## 4a. How near the eyes may come

Our lamps' share grows with the square of the nearness (COMPUTED, a small source; the row's own length makes it a little less). The eye lamp's own share is held as it is, since it is another lamp at another place; if the head comes nearer to that one too, it is worse.

| Case | Light at 60 cm, eye lamp + ours | 90 W/m² is reached at |
|---|---|---|
| all in order, steady, worst units | 65 + 14.2 = 79.2 W/m² | 45 cm |
| the eye lamp at its own fault | 71.4 + 14.3 = 85.7 W/m² | **52.5 cm** |
| limit 2 gone, or 24 V onto the LEDs | 65 + 17.6 = 82.6 W/m² | **50 cm** |
| both at once: two faults | 71.4 + 17.6 = 89.0 W/m² | **58 cm** |

- **The least distance is a part of the lamp:** a stop or the chair's geometry holds it, not a rule on paper. The value is the PI's; 60 cm is what this circuit is counted for.
- **Against brighter units there is room:** at 60 cm, 90 is reached with units 1.8 times as bright as typical (eye lamp at fault) and 2.0 times (limit 2 gone); 1.4 is assumed.
- **Light for each ampere is taken as constant,** from the sheet's figure at 1 A. At 0.4 A an LED usually gives some percent more (ASSUMED), about 1 W/m² here.
- **So the lamp is accepted on measured light, not on these sums:** both lamps steady, at the nearest place the eyes can reach, scaled up to 0.98 A, the eye lamp's own fault added. That sum has to stay under 90.

## 5. Ceramic capacitors

A cracked ceramic straight across 24 V turns into a resistor, and what limit 1 lets through can heat it: at 28.3 V and 0.98 A **27 W in a grain of a few millimeters** at the worst resistance, about 29 Ω, and
limit 1 does not even act. With two in series, one cracked, the other blocks. (being simulated)

**This board needs none there.** C1 and C2 are aluminum parts. Its ceramics sit behind 3 kΩ (C3), 430 kΩ (C6) or in signals; a cracked one makes little heat, and what it does to the light is in
the fault table (C3 to C7 short). If the layout shows that one is needed across 24 V after all, it is a pair in series at right angles, soft-ended.

## 5a. Surges at the input, and a change they forced

U1 may have 40 V between its input and its output, and with the store empty that is the whole input. **The first version of this circuit failed here:** one SMBJ36CA, which itself lets 58 V through at 10 A, and 47 µF put up to about 80 V across U1 in
simulation when a shorted lead was let go. Then two 5 kW clamps, 2 Ω (R19) and 330 µF of low resistance came in.
**A second look changed it once more: L1, 10 µH, ahead of R19.** With steps of nanoseconds and the inductance of the tracks in the simulation, a contact that lets go within 0.2 µs put 92 V across U1 for some nanoseconds, over its 40; the coarse steps had not shown it. With L1 it is 21.6 V, however fast the contact opens and however long the tracks are.

**The lab's rule: stay 15 % under the absolute maximum, and give the figure at twice the assumed current and inductance beside it.** Simulated with the clamps at their highest voltage and C1 new, cold (5 times its resistance) and aged (also half its value; both ASSUMED):

Longest step 10 ns for 20 µs round each edge; half and a quarter of it move no figure across U1 by 0.01 V (tables, §6a). Tracks as below.

| Across U1, 40 V allowed | As assumed | Twice |
|---|---|---|
| from the box: at most 27.6 V at our plug (its side's simulation of its output with our input) | **22.5 V**, 44 % left | 26.1 V, 35 % left (twice as far over 24 V) |
| from a bench supply without limit or resistance, 28.3 V, plugged in live | 23.1 V, 42 % left | |
| the same, and the lead shorted at the lamp and let go while the store is still empty, 1 m | 24.8 V, 38 % left | **28.7 V, 28 % left** |

So the rule holds with the bench supply too. The highest are with C1 aged; new or cold it is 21 to 24 V.

| Other part | Highest | Its rating | Where |
|---|---|---|---|
| C1, and U1's input | 31.0 V | 63 V | bench, short let go |
| D1, backward | 66.7 V | 100 V | a dead short at the box's end, 5 m of lead |
| the plug, at D2, D5 and F1 | 115 V for less than a microsecond (twice: 154) | F1 125 V; D1 only forward | bench, 300 A in 1 m of lead, let go within 1 µs. It grows with the speed of the contact and the track to the clamps. **From the box: 27.5 V** |
| U4's SENSE, behind R17 and R18 | 0.9 V (twice: 1.1) | 7 V | the same |
| the supply pins of U2 and U4 | 5.05 V | 6 and 7 V | |
| Q1's drain | 61 V | 100 V | a unit's lead pinched to ground and let go |
| C2 | 26.3 V | 63 V | |

**L1 saturates, and our model does not have that.** Its sheet: 25 % less at 5.5 A, typical; the bench case drives far more through it. The review simulated it, 300 A let go, C1 aged and cold: 29.6 V across U1, 30.1 with L1 20 % low, where our table says 24.8; and **34.3 V from a stiffer source (566 A), just over the 34 V of the lab's rule,** under U1's 40.
From the box the current stays small and L1 is whole.

**A bench supply for the lamp therefore has a current limit and no large capacitor behind it,** or the box is used: the spike at the plug is the one figure that a contact opening fast can still drive over a rating.

**The clamps' two figures belong to two test pulses:**

| | Standoff | Breakdown at 1 mA | Slow pulse, 10/1000 µs | Short pulse, 8/20 µs | Source |
|---|---|---|---|---|---|
| 5.0SMDJ36CA, the replacement | 36 V | 40.0 to 44.2 V | 58.1 V at 86.1 A | 75.1 V at 645.8 A | Littelfuse, "5.0SMDJ Series", revised 08/26/20, electrical table; a distributor's copy, read 2026-12-28 |
| **5.0SMDJ36CAS, chosen** | 36 V | 40.0 to 44.2 V | 58.1 V at 77.5 A | 75.1 V at 430.5 A | the maker's sheet could not be opened: a search extract of it, and DigiKey's listing (58.1 V). **UNVERIFIED** |

- The simulation carries the slow pulse's slope straight on: 115 V at 395 A in each. So it is on the safe side of both.
- At twice the current each clamp gets 612 A for microseconds, more than the S type's 430: whether it stands that is not known. The CA is the stronger one there.
- If 75.1 V belonged to 77.5 A (the worst reading), U1 would see 25.5 V instead of 24.8, and 31.6 instead of 28.7 at twice the current (C1 aged), still 15 % under its 40. The plug would see 127 V.
- **F1's 125 V would not be passed even then:** it counts only for what F1 breaks when it opens, and whole it has 32 V at 791 A in 0.04 Ω across itself. It can blow only in the case of twice the current: 0.91 A²s by simulation against 0.53 to melt (distributors' listings; 0.16 at the assumed current). Then the lamp goes dark, which is the safe way. What stands across F1 while it opens in that microsecond is not simulated; afterward it has the supply's 28.3 V.

**Track lengths, for the layout** (0.8 nH a millimeter, ASSUMED): 100 nF within **5 mm** of its chip's supply pin; C1 within 10 mm of where U1A's and U1B's legs meet the board, and those legs with their tracks at most **30 mm**. L1 stands between the clamps and C1, so these last two do not decide any more: with four times the lengths U1 sees the same.
The plug J7 sits in the housing's wall and is wired to J8 on the board: **F1, D2 and D5 at J8, D2's and D5's own way from J8's track to ground at most 20 mm, and the wires from J7 as short as they can be,** twisted. These wires are not in the clamps' way to ground but ahead of it, like more lead.

| Bench, 300 A let go within 1 µs, wires J7 to J8 | At the clamps and on the board | At J7's pins | Across U1 |
|---|---|---|---|
| none | 115 V | 121 V | 21.6 V |
| 50 mm | 109 V | 259 V | 21.6 V |
| 100 mm | 104 V | 373 V | 21.6 V |
| 200 mm | 98 V | 557 V | 21.6 V |

(1 nH a millimeter, ASSUMED; for less than a microsecond.) **The wires take from the board and add at the plug,** where the contact that opens draws an arc instead: an ideal contact has none, so the last figures are not to be believed as volts, only as a direction. F1's 125 V is what it can break when it blows; whole, it has only what 300 A make in its 0.04 Ω, 11 V, across itself, and with wires its
own place on the board sees 109 V or less. If the current is twice as high it is 151 V there, and faster contacts give more: hence the rule for bench supplies above. L1 has up to 90 V across it for that moment; its sheet states no voltage that it stands (UNVERIFIED).

**Below ground at the plug.** Their side saw −3.8 V at a dead short before its cure. With −3.8 and −7.6 V for 0.1 ms on the 24 V, on the trigger, or on both: D2, D5 and D3 are symmetrical and do not conduct, D1 and D4 block. ND, U4's SENSE, U2A's input, U1 and the 5 V rail stay above ground (simulated; the most negative is 0.00 V). Over all surges the only chip pin that goes below is U2B's (-) input behind R13: −0.7 V for 2 µs, less than 1 mA of the 10 its sheet allows.

**A dead short of the 24 V,** at the lamp or at the box's end of the lead, both rows lit, 1 and 5 m. TPS2660's sheet (9.3.5.2): off within 250 ns at 1.87 times its limit, "for only a few microseconds", then on slowly to its limit. Simulated with a source that never stops feeding and with one that is off for 1 ms:
the plug goes down to −14 V at most (5 m, when the short lets go of a source that feeds; −12 V with the short at the box's end, whichever the source). D1 then stands 67 of its 100 V backward. Behind it, in our table, ND stays at 5.4 V or more, U4's SENSE at 0.63 V, the 5 V rail at 5.00, U2's inputs and U4's output at −0.04 V or above. **The review found worse:** −0.4 V at ND in a run of our model, and −7.7 V for a moment in its own, since L1's current goes on flowing and pulls through D1. That is harmless too: R17 and R18 make at most −0.2 V of it at SENSE, inside its −0.3 V.

**Pinched leads of the units,** 28.3 V in, for 0.2 ms while lit, through 1 µH (ASSUMED):

| | Lowest and highest | What hangs on it |
|---|---|---|
| the store and U1's input | 25.2 to 26.2 V; 27.4 to 27.8 V | everything shared: **not disturbed**. R2 and the store stand between |
| the 5 V rail | 5.05 V throughout | |
| LED plus of unit 1, and between the units | −16 to +68 V, for less than a microsecond | only R2 and the LEDs. The LEDs' own backward limit is not stated by their maker (UNVERIFIED) |
| LED minus of unit 3 | −0.9 to +61 V | Q1's drain, 39 % left |
| U2B's input, behind R13 | −0.7 V | less than 1 mA of the 10 mA its sheet allows |
| pin 4 of a socket pinched to the LED's plus | up to 27 V | the unit's memory chip sees it and may die. U7 and U8 sit behind 100 kΩ and a diode to 5 V: 5.8 V of 7, and the lamp goes dark. For as long as it lasts R81 takes up to 0.15 W and R82 0.07 (COMPUTED), so both are 1206, 0.25 W |

**A damper of 1.5 Ω and 4.7 µF film, as in the eye box, is not needed:** R19 and C1 are one already. R19 takes 1.1 to 1.3 W in steady out of U1's share, so the housing gets no warmer. **It gets hot itself: 145 to 150 °C with 55 °C round it, by the layout's review from Vishay's chart (28730, page 8), not read here. So its body stands 5 mm or more above the board.** U4 senses ahead of R19: behind it, a supply of 19 to 20 V would have made the lamp blink.
Still open: the inductances are ASSUMED (0.7 µH/m of lead, 10 µH a row). The sockets have no clamp against static electricity: behind them are R2, Q1's drain and 100 kΩ, so none is put in.

## 6. Testing each limit alone, without opening the lamp

**A lost limit shows itself to nobody in normal use.** In flash a row draws about 0.1 A, so limit 2 may be gone, or 24 V may lie on the LEDs, and the pictures look the same; limit 1 lost shows never. With both lost, two rows in ordinary steady use give 94 to 100 W/m² (the review's simulation and ours). So the tests are what keeps two limits two.
**All of this is PROPOSED. The first line turns lamps on and is a welfare question for the PI.** No animal in the light in any of them.

| When | Test | Passes | Fails |
|---|---|---|---|
| **before each session** (PROPOSED) | the box holds the trigger on for 1 s, no other lamp and no motor on, and reads the lamp's current from 0.1 s to the end, in pieces of 10 to 50 ms | the table under "The rule" | the same |
| **once a month to begin with** (PROPOSED) | **limit 1:** the lamp unplugged, a test plug of 15 Ω, 50 W, wire-wound, between pins 1 and 4 of the lead; read for 0.1 s, then off; 10 s between tests (the eye box's side, calculated) | 0.85 to 1.01 A as read | 1.2 A and more. Anything else is no result, and the lamp stays dark |
| at each of these too | **limit 2 by hand** on a bench supply **of 24.0 V or more at the lamp's plug,** below | 0.72 to 0.81 A | 0.85 A and more |
| **after any short, surge or repair** | both limits; after 24 V on a row's string also that row's units replaced, since a spike runs through them (§9), and the light measured again | as above | |
| once a year, and after any work on the lamp | the list below | | |


**The rule for the check before a session,** for any lamp, at any voltage, nothing stored (PROPOSED; as read, so the box's error is in it):

| A piece reads | A box calibrated at 0.8 A within a year (1.8 % off at the most) | A box not calibrated (2.5 %) |
|---|---|---|
| under 0.62 A | fails | fails |
| 0.62 to 0.72 A | passes with a note: low supply, or units of high voltage | the same |
| 0.72 to 0.82 A | passes | passes |
| 0.82 to 0.83 A | the whole check is repeated once; there again: fails | passes |
| 0.83 to 0.85 A | fails | repeated once; there again: fails |
| 0.85 A and more | fails | fails |

- **A value exactly on a line belongs to the stricter side.** "Calibrated" means within the last year; otherwise the right column counts. The eye box's document has the same rule.
- **With two rows it finds every way of losing limit 2 at every supply** down to 20.1 V at the plug (simulated, tables §2c): a sound lamp draws 0.80 A at the most, a lost limit 2 asks for 0.94 A at the least, and limit 1 lets 0.87 through at the least. Two rows are the only lamp that can pass 90 W/m² when limit 1 fails as well (94 to 100).
- **With one row it can miss it on a low supply.** The lamp then has no voltage left to draw more, sound or not, so no line over the voltage and no stored reading can tell the two apart: with units of the highest voltage, cold, 21.1 V at the plug, a sound lamp draws 0.71 A and one with U1A's ADJ open 0.71 as well.

| One row, limit 2 lost by | Found from, at the lamp's plug: typical units | units of the highest voltage (3.3 V, ASSUMED), warm / cold |
|---|---|---|
| 24 V onto the store | any | any |
| U1A shorted | any | 22 / 22 V |
| R1A shorted | any | 22 / 22 V |
| U1A's ADJ open | 21.1 V | 23 / 24 V |

- **What that gap weighs, in light at 60 cm:** in the very state that is missed at most 0.84 A, 80 W/m². Later at the highest supply 82.4, held by limit 1. **And with limit 1 lost as well 82.6, held by the row's own driver** (0.99 A at the most). So with one row three things have to fail before 90 is passed: limit 2, limit 1 and the row's driver, full on. Testing a one-row lamp by hand more often than monthly would shorten the time in which the first can lie unseen; the review would do so. PROPOSED: monthly, the interval is the PI's. That is why the gap is accepted here, and why the test by hand is done at 24.0 V or more: there every way shows with any units (0.895 A at the least).
- **Not taken: a line over the voltage, and the lamp's own first reading.** Neither closes the gap, the second is wrong when a lamp has been exchanged, and both need more to go right.
- **Why from 0.1 s, and in pieces** (simulated): the current is within 1 % of its end 15 ms after the trigger, 22 with limit 2 lost. But two rows without limit 2 pull their own supply down at 24 V: 0.81 to 0.87 A for 20 ms, then dark at 0.01 A, about three times a second. One late reading would miss that.
- **What a sound lamp draws:** 0.73 to 0.80 A. One row of units with the highest voltage runs out of voltage: 0.71 A warm and 0.69 cold at 20.6 V at the plug, 0.68 and 0.64 at 20.1, with R2 5 % high.
- **The box's reading is good to 8 % today** (its side, 2026-12-28); until it has the figures above, the check cannot be done by the box.

- **Limit 2 on the bench:** 24.0 V or more at the lamp's plug, from a supply set to 1.5 A, not from the box, the trigger at 5 V. It must draw 0.72 to 0.81 A (5 to 10 mA of it are the 5 V rail's). If limit 2 has failed, one row draws 0.90 to 0.99 A (its driver stops there), two rows up to the supply's limit. A meter good to 2 %.
- **Hold-off:** trigger high first, then the 24 V: dark for at least 0.2 s, then on once.
- **The 5 V rail:** 4.95 to 5.05 V at its test point, and the same with U3 and with U9 lifted when the board is built. A lost one shows nowhere else, and does no harm while the other works.
- **In use** a failed limit 2 shows only in steady: over 0.81 A. **Without limit 2 one row may light at 0.97 A, and two rows blink about three times a second** (§2b of the tables): the lamp pulls its supply low and the hold-off darkens it for 0.3 s.

**Once a year, faults that hide** (none raises the light by itself; each would weaken what stands against a second one):

| Test | What it finds |
|---|---|
| supply reversed, its limit at 50 mA: it must draw nothing | D1 shorted. Then a shorted lead empties C2 backward through U1A and U1B and may short them: limit 2 lost, unseen |
| D2 and D5, each measured for its own voltage at 1 mA with the other lifted, or both replaced | either one open: half of the surge protection |
| TP1's ripple in flash against the value written down when new | C1 aged or open, L1 shorted |
| TP4 after the supply is taken off: falls to a third in about 10 s | R5 open, or C2 aged |
| at rest, trigger low: U2B's (-) input at 14 mV over ground (row 2: U202A's) | R14 open |
| without supply: 100 kΩ from each gate of Q1 and Q201 to ground | R16 open |
| each pad, 6a | insulation |
| the marks, if fitted | §8b |

**On the bench, once, before any animal** (the review's list):

- Each half of limit 2 by itself: 1.19 to 1.31 V at TP2 and at TP3 against TP4, at 20.1, 24 and 28.3 V, cold and at the housing's highest temperature.
- 24 V put on LA1 on purpose: the box must hold it with limit 1 and its reading must show it.
- A photodiode at power-up and power-down with the trigger already high: no glint.
- U1A and U1B on a scope: no oscillation, with 5 m of lead, C1 new and at half its value.
- An hour in steady at 28.3 V: temperatures of the housing, U1A, U1B, R2 and Q1.
- Insulation of each tab and of the resistors (6a), and the light at the nearest place the eyes can reach (§4a).

### 6a. What the housing is joined to

**PROPOSED: to the lamp's ground, LG, at one point inside the lamp, by one named screw ("H1, housing to LG"); the lamp itself mounted insulated from the rig's metal.** Not decided until the eye box's ground is measured.

What sits on the housing: the tabs of U1A, U1B, Q1 and Q201 (N3A, N3B, LD1, LD2) and R2 and R202, all through insulation, and the shells of the M8 parts.

**One pad fails,** two rows, the worst corner (simulated, tables §2g):

| The pad under | Light at 60 cm | LEDs at rest, trigger low | The box sees at rest, 5 mA when all is in order |
|---|---|---|---|
| U1A or U1B | 65.0 W/m², this lamp dark | dark | 0.98 A |
| **Q1 or Q201** | **79.3 W/m², its row lit for good** (90 is reached at 45 cm) | **0.80 A** | 0.80 A |
| R2's upper end | 65.0 W/m², dark | dark | 0.80 A |
| R2's or R202's lower end | 65.3 W/m² | dark | 0.80 A |

With Q1's pad gone the driver is passed by, and limit 2 bounds the average; a unit gets 1.8 A of its 1 for some milliseconds, held by R2. The trigger cannot take that light away, only the 24 V can.

| The housing on | What a failed pad does |
|---|---|
| **the lamp's ground (proposed)** | it is a short to LG **that shows,** at rest already. No lamp current runs through the rig, and the metal never has a voltage |
| the rig's earth | the same light and the same current, but up to 0.98 A goes home through the rig, near the recordings; and if the box's 0 V is not joined to earth, nothing shows |
| nothing | nothing shows, and the metal beside the animal has up to about 26 V. It takes a second pad to change the light, 82.5 W/m² at the most (U1A's tab with R2's lower end), and in flash nobody sees that either |

What the proposal costs: if the mount's insulation is lost, the lamp's ground meets the rig and part of its current goes that way. So the mount is measured too.
**The check at rest, by the box (PROPOSED, waiting for the PI's yes; its side has planned it):**

| When | What counts | Why there (simulated) |
|---|---|---|
| trigger low for **50 ms** or more | two pieces in a row over 0.1 A: the box switches that lamp's 24 V off until a person has looked | after steady light a sound lamp still fills its store: over 0.1 A for up to 35 ms (two rows, 28.3 V, C2 20 % high; the review has the same), then 5 to 10 mA. One with a failed pad draws 0.7 A or more |
| after power, before the first trigger, from 0.40 s (0.42 is cleaner) to 0.5 s | the same | the store is full 0.34 s after power at 24 V on the slowest ramp, 0.36 at 25.2 V and 0.40 at 28.3; about 15 ms later the lamp draws under 0.02 A |
| in a series of flashes | the mean over 0.5 A | a sound lamp at the most its guard lets through, 1.40 ms in every 8.0: 0.18 A with one row, 0.35 with two. A failed pad of Q1: 0.73 A at 24 V, 0.67 at the lowest supply with the worst units |

The eye box's side (2026-12-28): its supply is a floating one of class II; its 0 V and its case are joined at one point; its 0 V may still meet earth elsewhere (a camera's network cable, the rack), so it is taken as earthed until measured; the lead's shield is joined at the box's end only. **Measured, box to earth: ______ (to be filled in).**

**No second joint through the leads.** The metal shells of J7 and of the units' sockets sit on the housing, so it is on LG through them as well as through H1. The eye box joins the lead's shield at its own end, where its case is on its 0 V. If the nut at J7 is joined to that shield too, part of the lamp's current goes home through shield and housing, and
a break in the lead's ground wire no longer shows. So:

- **The 24 V lead:** its shield is cut back and insulated at the lamp's end and touches neither the nut nor pin 4; or the lead has none. Many ready-made leads join shield and nut. Whether the one we will use does is UNVERIFIED: no lead is chosen, and the maker's sheet for Basler's M8 lead could not be read (2026-12-28). It is measured on the lead itself: nut to nut, and nut to every wire, open.
- **The units' leads:** no metal of theirs, nut included, may touch the rig.
- **The test:** H1's screw out, the lead plugged in at both ends, the box without power: **housing to LG open.** Again with each unit plugged in.

**The units' own metal.** Thorlabs' pages that could be read say nothing on whether the M940L3's heat sink is joined to one of its contacts: **UNVERIFIED, and the first measurement on the first unit** (heat sink to each of the four pins, over 1 MΩ). It counts: three units in series on one piece of metal would short each other if it were so, and the third one's LED minus on LG lights the row for good, 79.3 W/m²
(§4). Until it is measured, each unit is mounted insulated from the bar and from our housing.

**The insulation test** (PROPOSED), at build, after any repair, and with the monthly test of the limits. The lamp unplugged, the units unplugged, the store empty (TP4 under 0.5 V), H1's screw out:

| Between | Voltage | Passes | Why |
|---|---|---|---|
| housing and LG | 50 V for 10 s, the meter limiting to 1 mA | over 1 MΩ | a sound pad has far more than 100 MΩ; 1 MΩ passes at most 28 µA at 28.3 V, which neither lights nor heats anything, and it stands out from dirt or a whisker. 50 V is nearly twice the 28.3 V that can ever stand there |
| housing and pin 2 of each row's third socket | the same | over 1 MΩ | that pin is LD1 or LD2. A bad pad under Q1 or Q201 would not show against LG, since the transistor itself holds off 100 V. On the board LD1 is TP34 and LD2 is TP35, flat pads. **Row 2 without its sockets** (J6 not fitted, but Q201 is): at TP35, the housing open, at build and after a repair. The monthly test needs it only when J6 is fitted: without units nothing leads from the store to LD2, so a failed pad there makes no light and draws no current. The pads of R202 show against LG in any case |
| housing and the rig, the lamp mounted | the same | over 1 MΩ | no way home through the rig |
| H1's screw in again: housing and LG | a meter's ohm range | under 0.1 Ω | the joint is there |

- **The plus pole always on the housing.** The other live tabs hang on LG through the circuit, so a failed pad under U1A, U1B, R2 or R202 shows against LG as R5, 10 kΩ, far under 1 MΩ. No tab needs a probe of its own, and the housing stays closed.
- **What it can do to the parts:** as long as the pads are sound, the 50 V stand across them and not across the circuit. If one is bad, the meter's current comes onto the circuit: that is why it must be limited to 1 mA. R5 then holds the store at 10 V at most, under every part's limit, and the plus pole on the housing keeps C1 and C2 from being charged backward.
  The units are unplugged because their LEDs' backward limit is not stated.
- **Never between LG and a tab, and never 250 or 500 V.** U1 and U2 stand 40 V, U4 and the marks' chips 5.5 to 7 V. A higher voltage, to test the pads by themselves, only before the board is soldered to the parts.
- **Held by clips (PROPOSED):** U1A, U1B, Q1 and Q201 are pressed on by spring clips on their plastic bodies; no screw goes through a tab, so no bushing is needed. The insulating pads stand out 3 mm or more round each tab: **2 mm at the worst through air from every live metal to the housing, the clip included** (2.5 above Q1 and Q201, 2.1 under the legs, by the drawing's sums), at 28.3 V at the most. Our choice, PROPOSED; no standard was read for it. The clips and pads are in the drawing's README, "On the housing's wall". How many plain mounting holes there are, the layout settles.

## 7. Heat, and one housing

One row in steady at 24 V, nominal: 18 W go in, 6 W into the units, whose heat sinks stand in free air (2 W each, their light included), and **11.8 W stay in the driver box:** 4.6 in R2, 4.4 in U1A and
U1B together, 1.1 in R19, 1 in R1A and R1B, 0.4 in D1. Two rows: 12.0 W. At 28.3 V with all tolerances high: **16.5 W**. In flash 2 to 7 W.

| Way | Heat in the driver box, one row steady at 24 V | What bounds the LEDs' current at a fault |
|---|---|---|
| linear, all of it in the regulators | about 12 W, 10 of it in U1A and U1B | the input limit, directly |
| **linear with R2 in each row (proposed)** | the same 12 W, but 4.6 of it in a wire resistor that stands 200 °C | the input limit, directly; R2 for the peak |
| a lower rail from the box, 18 V | about 7 W | the input limit, directly. But it is no longer Basler's 24 V input |
| a buck driver | about 2 W | **nothing direct.** It takes power: 0.80 A at 24 V can become about 2.3 A in a row (90 % efficient, COMPUTED), 65 + 41 W/m². Its own control would be the only guard |

**The tabs' pads** are counted with 1.0 K/W. At 28.3 V, one row, all tolerances high, housing at 55 °C: U1A and U1B 4.4 W each through 5 K/W of their own and the pad's 1, so 81 °C of 125. Q1 has 10 W at the worst, limit 2 gone (the review), through 1.1 and 1.0 K/W: 21 K over a housing of about 45 °C, of 150 °C.
**If the pads' one warming to 65 to 70 °C is forgotten,** the compound does not wet and the pad is worse; by how much its sheet does not say. The bound from our side: U1 stays under 125 °C with a pad of up to 10 K/W, Q1 under 150 °C at its worst fault with up to 9. A dry pad of 2 or 3 K/W, as the old kind had, is far from that. U1 beyond it switches itself off: dark or flickering, never more light. The bench's hour at 28.3 V shows it.

**Recommended: linear with R2.** 12 W is the price of a limit that cannot be fooled.

**One housing on the back of the bar is possible, but heat sets its size.** It has to stay within **1.5 K/W** to the air: 18 K warmer at 24 V, 25 K at 28.3 V (48 and 55 °C in air of 30 °C, ASSUMED). By natural air and radiation, taken as 10 W/m²K (ASSUMED), that is
**0.067 m² of free metal surface.** The housing has to be about **200 × 120 mm with at least 50 mm of height inside,** since C2 is up to 37.5 mm tall and stands on the board on 8 mm of standoff, with 2 mm of air (49.1 mm, the drawing's sum from the makers' sheets). Counted with 50 mm, its walls left out, that is 0.080 m²: 1.25 K/W, so 16 % of the surface may be covered. So: a metal box, 10 mm off the bar so that air passes behind it; U1A, U1B, Q1 and Q201 on its wall through
insulating pads, held by clips (§6a); R2 and R202 bolted to it apart from them; and **not under the units**, since its warm air would heat them unequally, which the check of §8 cannot stand. A plastic box is out. At 55 °C it stays out of the animal's reach (the PI's gate).

## 8. Can the driver tell its own units? An option, not decided

**The case that counts:** the eye lamp in place of one of our three, in series with two of ours. The row's whole voltage does not show it: our three need 7.5 to 9.9 V (ASSUMED ends), and two of ours with one M850LP1 about 8.6 V.

| Way | Catches | Misses | Needs | New faults |
|---|---|---|---|---|
| Window on the row's voltage | one single LED of any kind, a short, an open row | **the case that counts** | 2 comparators | its own stuck output |
| Loop through the sockets | a missing unit | every wrong unit. The row is such a loop already | a wire | none |
| Each socket's voltage against a fixed value | an M850LP1, on paper: 2.55 against 2.27 V at 10 mA | overlaps by about 10 mV once spread and warmth are both at their worst (the eye tracker's sum) | 3 comparators | drift |
| Units compared with each other (§8a, considered, **not taken**) | one or two M850LP1 in a row, a missing or shorted unit | three wrong ones; a lens on one of ours | 4 comparators and picked units | lost pull-ups silence it |
| Reading each unit's memory chip | possibly every wrong type | its type is not published | a program in the way, which the design excludes | many |
| **A mark on each of our units (§8b, on the board as an option)** | every light without our mark: any number of eye lamps, a spare, a missing unit, a broken mark | a mark that stayed behind on the socket; a wrong unit that was given one; a lens | a short M8 piece on each unit and 4 comparators a row, no program | none that a single lost part causes |
| Looking for the eye lamp's **own** coding resistor | exactly the dangerous lamp, if that resistor is on pins 3 and 4 of its M8 | an eye lamp whose resistor is open | 1 comparator a socket; agreed with wl-xgaze | a stuck output |

### 8a. Considered and not taken: the units compared with each other

A test current of 10 mA through the row, and comparators that ask whether each tap lies in the middle of its two neighbors. **It is not on the board,** because:

- **It needs picked units.** With a spread of ±75 mV (ASSUMED) two of ours may differ by 150 mV at the test current, and a wrong pair by only 110: they overlap at the worst. Our three would have to lie within 40 mV, measured one by one.
- **It misses the eye lamp in all three places,** and warmth fools it: a cold unit of ours beside two warm ones means dark without need, a hot eye lamp looks more like ours, and about 35 minutes of waiting follow a change (ASSUMED).
- **It makes light** when the lamp should be dark: 0.2 W/m² from ours, up to 1.3 from an eye lamp with its lens.
- **It loads the 5 V rail and doubles the logic,** and some of its parts, once lost, silence it without a sign. A simpler safety board is a safer one.

What the simulation found stays in §9 of the tables: dark with the eye lamp in one or two places, lit with three. The one thing it would add to the marks is a mark left behind on a socket.

### 8b. A mark on each of our own units

A short M8 piece, socket to plug, straight through on all four pins, with **1 kΩ, 1 %, 0.6 W, across pins 3 and 4**, glued onto the unit's own plug so that it travels with it. The three marks are read in series:

```
 V5 --R80 10k--+--R82 1k--(MS)-- pin 4 | mark 1 | pin 3 -- pin 4 | mark 2 | pin 3 -- pin 4 | mark 3 | pin 3 -- LG
               |            |
              R81 2.49k     +--R83 100k--+-- way 1, U7      C9 1 nF to LG, D7 to V5
               |            +--R94 100k--+-- way 2, U8      C11 1 nF to LG, D8 to V5
               LG

 way 1:   U7A: under 0.587 V (R84 100k, R85 13.3k)?   out --R88 1k---- gate of Q7,  R89 1M from there to V5
          U7B: over 0.445 V  (R86 100k, R87 9.76k)?   out --R101 1k--- gate of Q9,  R102 1M to V5
 way 2:   U8A: under 0.587 V (R95 100k, R96 13.3k)?   out --R99 1k---- gate of Q8,  R100 1M to V5
          U8B: over 0.445 V  (R97 100k, R98 9.76k)?   out --R103 1k--- gate of Q10, R104 1M to V5

 EN --Q7--Q9--Q8--Q10--R11--+-- REF        four P-channel switches in series, sources toward EN, in place of R90 (0 ohm)
```

**The check has to say "good".** Each of the four comparators pulls the gate of its own switch low when its question is answered yes; all four must, or the row has no level to follow and stays dark. A comparator, a chip or a switch that is missing, dead or without supply says nothing, and that is dark.
**Two ways that share** the marks, R80 to R82, R91 to R93, the 5 V, and what they switch: R11, REF and the driver. They no longer act on T2 and on MR. That costs no independence that counted: the old ways met again at U4's output, U2A and REF, and behind all of it stand the limits, which have nothing to do with the marks.

**Each row has its own**, numbered + 200, and its own R211, R212, C207 and REF2. A wrong unit darkens its row and not the other. Row 2's divider, U207 and U208 hang on V52, their gates' pull-ups on V5.

**"Marks not used" is one part a row: R90 (R290), 0 Ω, soldered.** The board without marks has it and none of the others; with marks it is taken out. Both missing is dark. **Left in beside the marks it bridges them,** and nothing in the circuit can see that. The light does not show it either while a unit is pulled, since the row is in series and dark anyway; REF does, in steps 2 to 4 of the test.
**With marks on row 1 only, R290 is left out as well:** row 2 then has no level and stays dark, whatever JP2 says.

**JP2 has three pins:** 1 = 5 V, 2 = V52, 3 = ground, so that no shunt can join 5 V to ground. Without a shunt, U210 and R220 hold V52: at rest at 0 V, and in a lasting pinch of 26 V onto pin 4 at 5.0 V, with row 2 dark throughout (simulated, tables §9a; with U210 lost as well it is 5.8 V, and the chips' inputs 6.6 of 7).

- **Three right marks read 0.499 V.** The window lets through 2.4 to 4.3 kΩ in all, so one mark may be 0.4 to 2.3 kΩ beside two right ones. All tolerances, with the comparators' 8 mV of offset and 25 of hysteresis, take 38 mV of the 54 down to the lower edge and of the 88 up to the upper (COMPUTED). Open, missing or 47 kΩ reads 0.94 V or more; one shorted 0.40 V, 45 mV under the lower edge. With everything at its worst that is 0.408 V against 0.437, and after offset and hysteresis about 8 mV are left (the review): enough, and a shorted mark is the less dangerous case.
  D7 and D8 are BAS116LT1G: at most 5 nA at 75 V, 80 nA at 150 °C (sheet), so at most 8 mV through 100 kΩ, and only upward, where 88 are free. MMSD4148T1G lets up to 25 nA through at 20 V and room temperature and far more when warm; its sheet gives no figure for our case.
- **The memory chip across the same pins:** in order, each sees 0.17 V, plus on pin 4 (its data line) and minus on pin 3 (its ground). Under about 0.3 V no silicon junction conducts in either direction, so the chip should be neither woken nor harmed, whichever way round.
  **With a mark missing it sees at most 1.0 V,** in its own polarity, behind 3 kΩ. Its type is not published, so this rests on silicon in general (UNVERIFIED until one unit is measured: the current at 0.17 V and at 1.0 V, both ways).
- **If the chip loads it:** 50 kΩ across each mark moves the sum by 5 mV, and the lamp stays lit (simulated). To make it dark, each chip would have to load its mark with less than about 6 kΩ, and dark is the safe side. A chip alone passes for a mark only if it draws about 0.17 mA at 0.17 V: the same measurement tells.
- **Our marks and the eye lamp's can be told apart:** 1 kΩ against its 47 to 100 kΩ. The eye lamp with its own mark on our row: 0.94 V, dark. One of ours on the eye lamp's side: its 2.2 kΩ to 3.3 V reads 1.0 V instead of 3.15 V or more, so its box can refuse ours as well, if its window ends below 3 V (wl-xgaze's to confirm).
- **When:** all the time, by a current of its own that does not touch the LEDs. No flash waits, no light is made, and warmth does not matter. A mark that opens while the lamp is lit: dark 0.1 ms later (simulated).
- **What it misses:** a mark whose glue let go and that stayed on the socket, with the eye lamp plugged into it: **the eye lamp in our row, lit.** A wrong unit that somebody gave a mark. A lens on one of ours. One mark shorted and another of 2 kΩ, which are two faults. A resistor of 2.2 kΩ in one place passes too; the eye box's reading resistor has that value, but it sits in the box and not on a lamp.
- **Its own parts, each missing, shorted and opened alone** (§9a of the tables): **no single one lets a wrong mark light the row.** Most mean dark with the right marks too, so they show themselves. The first try did have such a fault: with 100 kΩ from the gates to V5, Q8 or Q10 shorted from gate to drain fed REF through that resistor, and a row with a missing mark glowed at 0.08 A. With 1 MΩ it is dark (simulated).
- **The test at fitting,** after any work on the lamp, and once a year. It finds every missing or dead part of each way by itself, because it looks at the four gates (TP25 to TP28; row 2: TP29 to TP32) and at REF, not at the light alone:
  Voltages against the lamp's ground, the trigger held on, with a meter of **10 MΩ or more**: the gates hang on 1 MΩ, and one of 1 MΩ would show 2.5 V in place of 5.
  1. three right marks: all four gates under 0.5 V, REF (TP10; row 2: REF2, TP33) at 0.33 V, lamp lit;
  2. one unit pulled, in each place, and again with a plug of 47 kΩ between pins 3 and 4: the gates of Q7 **and** Q8 over 4 V, and **REF at 0 V.** 0.33 V there means that R90 is still in. That the lamp is dark says nothing here: the row is open;
  3. a plug with a short between pins 3 and 4, in each place: the gates of Q9 **and** Q10 over 4 V, REF at 0 V;
  4. right marks again, and each gate touched to 5 V by itself: the lamp dark, four times. That shows each switch, and R90 once more.
  **What it does not find** (simulated, part by part): R83, R94, R88, R99, R101 or R103 shorted, C9, C11, D7 or D8 open. None of these weakens the refusal of a wrong mark; without D7 or D8 a pinch onto pin 4 could destroy that way's chip, and the other way remains.
- **Cost:** about 8 dollars a row on the board (two TLV7042DGKR, four BSS84LT1G, two BAS116LT1G and small parts), and one short M8 piece a unit, whose price was not found. A piece with a resistor inside is not known here, so it is made or altered by hand.
- **It needs** a glue that cannot be undone without breaking the piece, a pull test of it, and the unit's number on it.

**Recommended: the marks, with the labels and the written check.** They are dark for everything unknown, need no measured spread, and do not care about warmth. They do not change the rule that the light is measured after any unit is added or moved, and they do not count as a limit of the light.

**How a person tells that the right units are in, before any light is measured:** (1) two people read the part number on each unit against the written list; (2) no lens, a flat cover only; (3) the row's voltage in steady is 7.5 to 9 V, which shows a missing or
shorted unit but **not** a wrong one; (4) a spectrometer, or a camera through a filter that passes 850 nm and stops 940: ours stay dark in it.

## 9. The retina

90 W/m² is the light at the eye. The retina has a limit of its own, on how bright the source looks. **It is a rule for people. For an animal it is a comparison and no permission;** no source for a macaque's limit was read.

- **The limit:** 6000/α W/m²/sr for infrared, for long exposures, the light weighted by 0.33 at 940 nm; α is the source's size in radians, 0.011 at least. So 545,000 for a chip of 1 mm. Read in Lumileds' application brief AB191-4 of 2020-06-30 (Tables 2 and 5), which
  explains IEC 62471. The standard itself was not read. ICNIRP's guidelines of 2013 (eqn 9, read) have 6300/α for 100 s and more.
- **One bare unit at 1 A,** 0.76 W/sr typical, 1.06 if it is 40 % brighter (ASSUMED), averaged over 0.011 rad (COMPUTED):

| Distance | Weighted radiance, typical to bright, W/m²/sr | Share of the limit |
|---|---|---|
| 60 cm | 7,400 to 10,300 | 1.3 to 1.9 % |
| 30 cm | 29,000 to 41,000 | 5 to 8 % |
| 20 cm | 66,000 to 93,000 | 12 to 17 % |
| 10 cm or nearer | 250,000 to 350,000, the chip's own | 46 to 65 % |

- The units stand 30 mm apart or more and make separate images, so each counts alone. Their dome makes the chip look larger and less bright, which is not counted: the figures are rather too high.
- **Flashes of 1 A** have the same peak and a tenth of the average, so steady is the worse case. A driver fault gives about twice the peak for some milliseconds: at 60 cm still about 4 %.
- **24 V onto a row's string sends a spike through the units** (simulated: P1, N1, ND or N2 onto LA or LB; C1's charge behind it). Limits for short exposures, read in ICNIRP's guidelines of 2013 (Health Physics 105(1):74-96, Table 4, eqns 6 and 20): retina 20,000/(α · t^0.25) W/m²/sr, α 0.005 at the most for so short a time, the light averaged over 0.005 rad;
  cornea 18,000/t^0.75 W/m² under 1000 s. The light is taken as growing straight with the current, which is too much; a bright unit (1.4 times typical); each unit makes an image of its own, so the retina counts the worst one, the cornea all of them (COMPUTED). Shares of the limit:

| Case | Retina, 60 cm | 50 cm (§4a) | 10 cm | Cornea, all units and the eye lamp, 60 cm |
|---|---|---|---|---|
| 30 A in the third unit (N2 onto LB12), taken as 10 µs long; it is over 2 A for 5 µs | 2.1 % | 3.0 % | 15 % | under 0.001 % |
| 15 A in all three units of a row (N2 onto LA1), the same | 1.0 % | 1.5 % | 7 % | under 0.001 % |
| up to 1.23 A a unit, both rows lit, taken as 15 ms | 0.5 % | 0.8 % | 4 % | 0.03 % |

  So at the distances of §4a the spike stays more than 30 times under the limits for people; for an animal it is again a comparison and no permission. **The unit is another matter:** Thorlabs gives 1 A at most and no pulse rating, so whether it survives 15 or 30 times that for microseconds is UNVERIFIED, and so is whether it then fails open (the row dark) or shorted (in the fault table: no more light).
  It may also live on with other light than before. Hence §6: such a row's units are replaced and the light is measured again.
- **At 20 cm the light at the eye is nine times that at 60 cm** and passes 90 W/m² long before the retina's limit: 14 × 9 = 126 W/m² from our lamps alone in steady. A **lens** turns this around, and none may be fitted. How near a free head can come is still the PI's gate.

## 10. Parts for one lamp

DigiKey, read 2026-12-27, one piece, US dollars, before tax and shipping. **Not final: nothing is to be ordered from it.** "Misses" names which of the lab's three wishes a part fails: active and in stock (S), data sheet read (D), maker's simulation model used (M).

| Ref | Part | DigiKey number | In stock | Each | Misses |
|---|---|---|---|---|---|
| units | 3 × Thorlabs M940L3 | not at DigiKey | "available" | €249.57 | D (figures from the lab's own notes), M |
| U1A, U1B | onsemi LM317BTG | LM317BTGOS-ND | 17,550 | 1.21 | M. TI's model of its own LM317 gave the same currents within 0.1 % in the first version of this circuit |
| R1A, R1B | Panasonic ERJ-1TRQF3R3U, 3.3 Ω 1 % 1 W | PT3.3YCT-ND | 8,365 | 1.22 | D |
| R2, R202 | Ohmite HS25 8R2 J, 8.2 Ω 5 % 25 W | HS258R2J-ND | 157 | 6.73 | none |
| R3, R203 | Bourns CRM2512-FX-R330ELF, 0.33 Ω 1 % 2 W | 118-CRM2512-FX-R330ELFCT-ND | 7,839 | 0.62 | none |
| Q1, Q201 | Infineon IRL540NPBF | IRL540NPBF-ND | 63,630 | 2.47 | M |
| U2, U202 | TI TLV9302IDR | 296-53513-1-ND | 6,177 | 1.21 | M. TI's model does not converge in the whole circuit; it agreed in a bench of the driver alone, first version |
| U3, U9, U210 | TI LM4040D50IDBZR | 296-20905-1-ND | 2,619 | 1.28 | M (TI's is encrypted) |
| U4 | TI TPS3808G01QDRVRQ1 | 296-27676-1-ND | 2,219 | 2.74 | D (the plain TPS3808's was read; that one has no stock until January 2027), M |
| D1 | Diodes B2100-13-F | B2100-FDICT-ND | 88,512 | 0.76 | M |
| D2, D5 | Littelfuse 5.0SMDJ36CAS, 5 kW. **Replacement for the same place: 5.0SMDJ36CA** ($2.52, 1 in stock on 2026-12-28) | 5.0SMDJ36CASCT-ND | 123 | 2.38 | D (figures as DigiKey lists them), M |
| R19 | Vishay AC05000002008JAC00, 2 Ω 5 % 5 W wirewound | 749-AC05000002008JAC00CT-ND | 1,042 | 1.41 | D |
| L1 | Bourns SRR1260-100M, 10 µH, 5.5 A, 20 mΩ | SRR1260-100MCT-ND | 10,343 | 1.05 | D (figures as DigiKey lists them), no voltage stated |
| D3 | Littelfuse SMBJ36CA | SMBJ36CALFCT-ND | 125,694 | 0.61 | D (Bourns' sheet of the same type was read), M |
| D4 | onsemi MMSD4148T1G | MMSD4148T1GOSCT-ND | 89,691 | 0.15 | M |
| F1 | Littelfuse 0451002.MRL, 2 A, 125 V | F2581CT-ND | 10,411 | 2.47 | D |
| C2 | Nichicon UHE1J102MHD, 1000 µF 63 V | 493-1654-ND | 6,052 | 2.74 | M |
| C1 | Nichicon UHE1J331MHD, 330 µF 63 V, 0.12 Ω | 493-1644-ND | 634 | 1.62 | M |
| R4, R24 | Vishay CRCW25121K50FKEG, 1.5 kΩ 1 % 1 W | 541-1.50KAFCT-ND | 13,381 | 0.28 | none |
| R5 | Vishay CRCW120610K0FKEA, 10 kΩ | 541-10.0KFCT-ND | "active", read for the drawing | not read here | D |
| C4 | Murata GCM1885C1H101JA16D, 100 pF | 490-4767-1-ND | "active", read for the drawing | not read here | D |
| plug in | ATTEND 219A-04MAF, M8, 4 pins, male | 4827-219A-04MAF-ND | 102 | 10.09 | D |
| sockets | 3 × ATTEND 219A-04FAR, M8, 4 pins, female | 4827-219A-04FAR-ND | 87 | 9.96 | D |
| small parts | about 30 resistors and ceramics, 0603, 1 % | not looked up | not looked up | 0.10 ASSUMED | S, D |

**About 93 dollars for the driver** with both rows' drivers and one row's sockets, without board, housing, pads and lead; 30 more for the second row's sockets. Not counted either: the wire loops, and the pads, clips and screws listed in `hardware/lamp-driver/fittings.csv`. **The units: €748.71 a row.** The marks of §8b add about 8 dollars a row on the board, and a short M8 piece for each unit:

| Ref | Part | DigiKey number | In stock | Each |
|---|---|---|---|---|
| U7, U8, U207, U208 | TI TLV7042DGKR (its push-pull sister TLV7032DGKR has no stock until June 2027 and is not needed) | 296-TLV7042DGKRCT-ND | 485 | 2.07 |
| Q7 to Q10, Q207 to Q210 | onsemi BSS84LT1G, P-channel, 10 Ω at 5 V, SOT-23 | BSS84LT1GOSCT-ND | 84,997 | 0.32 |
| D7, D8, D207, D208 | onsemi BAS116LT1G, low leakage, SOT-23 | BAS116LT1GOSCT-ND | 102,064 | 0.16 |
| R81, R281; R82, R282 | Vishay CRCW12062K49FKEA; 1 kΩ of the same series, 1206, 0.25 W | not looked up | not looked up | 0.11 |

**Every part on the 24 V side stands 36 V steady.** The tightest is U1's 40 V between in and out (its input can be at 36 V while the store is empty). Not on that side, and kept off it: U4 (7 V), U7 and U8 (7 V) hang on the 5 V rail; the gates of Q1 and Q201 (16 V) are driven from it;
R19 stands 3 V steady by its 5 W.

**Before an order:**

- Open the maker's sheet of the S type (Littelfuse, 5.0SMDJxxS) in a browser and compare the row of 5.0SMDJ36CAS with §5a: 36 V standoff, 58.1 V at 77.5 A (10/1000 µs), 75.1 V at 430.5 A (8/20 µs). If it differs, take the 5.0SMDJ36CA.

## 10a. For the layout

From the independent review of 2026-12-27/28, taken over.

- **The 24 V side apart from the LEDs' side:** P1, N1, ND, N2 and J7's wires on one side of the board, VC, LA, LB and LD on the other; the wires tied down, J8 not beside J9 or J11 to J16. A strand from one to the other goes past limit 2, and in flash nobody sees it (§4).
- **TP1 (N2) well away from TP4 (VC):** a probe that slips across them takes limit 2 out.
- **U1A and U1B have IN and OUT on neighboring legs:** pads pulled apart, solder mask between them.
- D2 and D5 within the 20 mm of §5a, counted from J8. J7's wires are ahead of the clamps, like more lead: short and twisted.
- R1A, R1B and R3 are all 2512: the value is printed beside each. R1A and R1B lie away from hot parts, sensed at their pads.
- Copper for D1 (15 K/W to its pads), R3 and R19.
- **Test points that a step of §6, §6a or §8b clips to are wire loops** (TP1 to TP4, TP10, TP33, the 5 V rail's, LG's, and TP25 to TP32 where the marks are fitted); the rest stay flat pads. The loops of TP1 and TP4 are the pair that must not meet.
- **H1, on LG:** its copper goes straight to J8's ground contact and stands 1 A, since a failed pad's current runs there. It is the one joint of housing and circuit, a named screw that can be taken out for the test (§6a); no other mounting hole has copper on a net. Clearance round the tabs, and room for a screwdriver at H1.

## 11. ASSUMED or UNVERIFIED

- **The units:** highest voltage 3.3 V, 40 % more light than typical, change with temperature, their warming. The maker states none of these.
- **Pins of the units' plug:** from the eye tracker's session, and the same in a Thorlabs catalog page as a search quoted it; the drawing was not opened here.
- **Models:** all written from data sheets. The speed of U1 (100 kHz), the inductance of lead and rows, the box's loop and its start are ASSUMED or told by the box's side. Temperature enters the heat sums and the LEDs' voltage, not the chips.
- **No diode from the store back to U1's input,** on purpose: shorted, it would bypass limit 2. If C1 shorts, the store empties backward through R1 and U1 and may break them; limit 1 then remains.
- **L1's saturation** is not in our model (§5a); the review's figures stand in for it.
- **What the eye box's 0 V is joined to:** taken as earth until measured (§6a).
- **The marks' chips without supply:** their outputs are taken as open, so that the pull-ups keep the switches off; the sheet says it for power-up only. To be seen on the bench.
- **A contact that lets go:** taken to open within 1 µs, evenly on a log scale; 0.2 and 0.05 µs are shown too. U1 does not depend on it with L1; the spike at the plug does (tables, §6a).
- **U1's return after overheating:** three rates ASSUMED.
- **Below 4.5 V on its rail U2 is outside its sheet.** A glint at power-up is not excluded until it is seen on the bench.
- **Air of 30 °C, the housing's 1.5 K/W, pads of 1 K/W.** The pad chosen (Wakefield CD-02-05-247-N) has 0.7 K/W by its sheet at 100 psi and no figure at the clip's 12 to 39; a similar pad has 0.90 to 0.95 there.
- **Radio noise** from the lead at the flashes' edges, near the recordings, is not looked at.

## 12. Questions for the PI

1. **Is 0.76 A in steady enough,** 16 % below the 0.9 A first planned? More needs a higher limit 1 as well.
2. **The eye lamp in our row can give over 90 W/m² (§1). Marks, or accept it?** A mark on each of our own units (§8b) keeps the row dark without it; recommended. It means a short piece glued to each unit's plug, which cannot come off again. The other choice is the default board with labels alone, accepted knowing this. Before any animal.
3. **One metal housing** of about 200 × 120 mm with at least 50 mm of height inside on the back of the bar, up to 55 °C, out of the animal's reach, joined to the lamp's ground by one screw and insulated from the rig (§6a)?
4. **Both rows' drivers fitted from the start** (about 12 dollars more), so that a second row is only three units and three sockets?
5. **WELFARE: may the box turn the lamp on for about 1 s before each session, no animal in the light,** to see that limit 2 is there (§6)? Its known gap: with one row, on a low supply and with units of high voltage, a lost limit 2 can pass it. The light is then 80 W/m² at the most, later 82.4 at the highest supply, at 60 cm; the monthly test by hand at 24 V or more finds it. And limit 1 with the test plug once a month to begin with?
6. **WELFARE: how near can the eyes come,** and what holds that distance (§4a)?
7. **ngspice as a tool of this repository:** parts of it are under copyleft licenses. It is only run, never linked or shipped; the rule asks for the PI's yes.

## 13. Answers to the schematic's notes

To `2026-12-27-lamp-schematic-notes.md`, point by point.

| Point | Answer |
|---|---|
| 1. The 5 V rail too weak | **Right, and changed.** R4 and R24, 3.0 kΩ together (first 2.6), feed it from N2 in place of the store. With both rows, the marks of both and all chips at their most: 4.93 V at the least (simulated; 5.0 V less the shunt's 1 %, a little less for a moment in flash), at 20.6 V in, at 18.7 V just over the hold-off's level, and with units shorted. It gets 3.9 mA at the least; all it feeds takes about 2.2 (COMPUTED) |
| 2. U3 open | **Right, and changed.** The rail would have climbed over U4's 7 V and taken the hold-off away. U9 stands beside U3 now, and R24 in series with R4: with U3 or U9 open, or R4 or R24 shorted, the rail stays at 4.95 to 5.05 V; with U3 or U9 shorted, or R4 or R24 open, there is no 5 V and the lamp is dark. With both shunts gone, two faults, it goes to 16 V. "Every part stands 36 V" is corrected in §10 |
| 3. CT of U4 | Accepted: R20, 100 kΩ. Open, the hold-off is 20 ms: §8 of the tables shows what the start is then |
| 4. Two checks, two answers | Gone: the comparison is off the board, and the marks need no answer to be added up. U8, JP1, JP3, R70 to R78, C8 and C10 fall away. **The names U7 and U8 now mean the two TLV7042** |
| 5. U202B floating | Changed: U202B is not used, a follower with its input at ground. The board works without U202 when row 2 is not built |
| 6. One link for row 2 | Kept and made simpler, and since then changed again (below): JP2 passes V5 to V52, which feeds U202 itself, R214, and row 2's marks. Q202 and R301 to R303 fall away. Without supply U202 cannot lift the gate, and R216 holds it at ground |
| 7. The marks of two rows | Each row has its own window resistors, twice. R91 to R93 and R291 to R293 accepted, fitted with the marks only |
| 8. Values only in the simulation | All values are in §2 and §8b now |
| 9. Lost parts that silence a check | **Changed twice (below): two ways for each row (§8b).** What a lost part does is in §9a of the tables, and how a dead way is found in §8b |
| 10. Supply capacitors | Accepted: 100 nF from 5 V to ground at each of U2, U202, U4, U7, U8, U207, U208. All sit behind R4 and R24, none across 24 V; a shorted one means dark |
| 11. No clamp at the units' sockets | Accepted as it is, with the reason in §5a |
| 12. R41 and R241 | Gone with the comparison |
| 13. Names | Accepted. §8a's taps are no longer on the board |

**Also changed, not in the notes:** R6 39 kΩ, R7 26.1 k, R9 14.3 k, R10 560 k, C4 100 pF. U4 is sure to pull T2 only to 0.4 V, and the level it had to stay under was 0.206 V; it is 0.626 V now. C1 is 330 µF (§5a).


### The second set, on f6a660b

| Point | Answer |
|---|---|
| 1. V52 floats with JP2 open | **Right, and changed.** JP2 is a link of three pins, V52 to 5 V or to ground. U210 (LM4040D50, as U3) and R220 (10 kΩ) from V52 to ground make "no shunt" safe too |
| 2. Marks fitted by half | **Right, and changed: the check has to say "good".** Each comparator turns on its own switch, four in series ahead of R11. R90 (row 2: R290), 0 Ω, is the one link for "marks not used". The first version of this change had a hole of its own: in a pinch the clamped input stood above the 5 V rail and read as good; that is why each comparator has a switch of its own |
| 3. D7, D8, D207, D208 | BAS116LT1G, SOT-23. Its leakage is in §8b's margin |
| 4. The yearly test | **Right, and replaced** by the test at fitting in §8b, which reads the four gates |
| 5. R81, R281 | 1206, 0.25 W; R82, R282 too |
| 6. "Lost or shorted the rail stays" | Corrected above: R4 or R24 shorted, or U3 or U9 open, the rail stays; R4 or R24 open, or U3 or U9 shorted, there is no 5 V and the lamp is dark |
| 7. Names of the 100 nF | The drawing's are taken, C12 to C15, C212, C214, C215; row 2's from V52 |
| 8. Names of the test points | The drawing's, TP25 to TP32, and TP33 on REF2, **but the first eight are now the gates** of Q7, Q9, Q8, Q10 and of Q207, Q209, Q208, Q210, in this order. Only fitted boards have something on them |
| 9. What the two ways share | §8b says it now |
| 10. Left from the old circuit | Corrected; R4 and R24 have changed since (§13, the review) |
| 11. Tables | in, but see their date |

**Also changed, not in the notes: L1, 10 µH, between ND and R19** (§5a). U4's MR goes to V5 and has no other part on it; T2 has only U4 on it again.

### The third set, on 75fb0c3

| Point | Answer |
|---|---|
| 1. The test does not find R90 left in | **Right, and corrected.** The row is in series, so a pulled unit is dark either way. The drawing's cure is taken: REF is read in steps 1 to 3 |
| 2. R290 with marks on row 1 only | Left out too, as drawn |
| 3. Two lost resistors | In §4, simulated, with the reading that finds each |
| 4. 20 mm from a plug in the wall | Counted from J8 now; the wires' share is in §5a |
| 5. to 7. Diagram, JP2's pins, meter | Taken |
| 8. L1's voltage | Not in its sheet; §5a and §10 say so |
| 9. The table | runs |

### The independent review, on 68b27ec

| Point | Answer |
|---|---|
| C1, the wrong plug | §1 says it plainly; the PI decides (§12) |
| I1, 24 V onto the LEDs | **Right: nobody had looked at it, and our table would have shown it as dark.** The light was read ahead of the place where such a wire comes in: 24 V on LA1 read "65.0 W/m²" and is 82.5. It is now read in each LED by itself, and P1, N1, ND and N2 onto the store and onto every point of both rows are in the list (§4). The whole table was run again |
| I3, no table for this circuit | there now |
| I4, a lost limit is not seen | §6: before each session, monthly, after any short |
| I5, the housing | §6a |
| I6, only at 60 cm | §4a; the distance stands beside each light in the tables. Our sums give the same three distances |
| Minor 1, 2 | corrected, §5a |
| Minor 3, R4 or R24 shorted | **Right, and changed: 1.5 kΩ each,** CRCW25121K30FKEG falls away. Not the 1.8 kΩ proposed: with both rows and all marks the rail then falls to 4.57 V at 18.7 V in, where U2 is made for 4.5 V and more. With 1.5 it stays at 4.93 V, and with one shorted at 28.3 V 15.3 mA at most flow in, less than 15 of them through a shunt |
| Minor 4, hidden faults | the yearly test, §6 |
| Minor 6, 7 | §8b; C4 and R5 have new part numbers, §10 |
| For the layout, on the bench | §10a, §6 |
