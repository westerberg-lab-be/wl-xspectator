# The behavior lamp's driver board

**NOT FINAL (2026-12-28): do not lay out, order or build from it.** The 5 V rail is too weak once a check of the units is fitted, the circuit is being changed, and the
fault table and an independent review are still to come.

**WELFARE. A schematic only: no layout, nothing ordered, built or measured.** The board limits infrared light at an animal's eyes. The circuit is
[the lamp's circuit](../../docs/superpowers/specs/2026-12-27-lamp-circuit.md); what was found wrong or missing in it, and what is drawn beyond it, is in
[the schematic's notes](../../docs/superpowers/specs/2026-12-27-lamp-schematic-notes.md). Read those first.

Open `lamp-driver.kicad_pro` in KiCad 10. The files are written by a script, so change the source and draw again:

| File | What it is |
|---|---|
| `parts.csv` | every part: value, maker, numbers, footprint, volts it stands, fitted or not. The only place for a value |
| `draw.py`, `kicad_sheet.py` | the drawing, and the writer it uses. `python hardware/lamp-driver/draw.py` writes all KiCad files here |
| `../../tests/lamp_driver/connections.txt`, `pins.txt` | the circuit's connections and pin numbers, written by hand from the circuit and the makers' sheets |
| `../../tests/test_lamp_schematic.py` | compares the two through KiCad, runs its rule check, and shows that it names a cut wire, a wrong joint, swapped pins and a wrong value |

A change of the circuit goes into `connections.txt` **by hand first**, then into the drawing.

## States of the board

**Default: no check fitted, JP1 on 1-2, JP3 on 1-2, JP2 parked.** The lab owner decides about the checks and about row 2; nothing here does.

| State | Parts of the marks (8b) | Parts of the comparison (8a) | JP1 | JP3 | The lamp |
|---|---|---|---|---|---|
| no check (default) | either | either | 1-2 | 1-2 | works; nothing checks the units |
| marks | fitted | either | 2-3 | 1-2 | lit only with three right marks; a dead check: dark |
| comparison | either | fitted | 1-2 | 2-3 | lit only if the units are alike; a dead check: dark |
| both | fitted | fitted | 2-3 | 2-3 | both have to pass |
| **not allowed** | not fitted | | 2-3 | | dark |
| **not allowed** | | not fitted | | 2-3 | dark |
| **not allowed** | | | none | any | dark |
| **not allowed** | | | any | none | dark |
| **not allowed** | some fitted | or some fitted | | | not judged: a missing pull-up or sum resistor is silent (the notes, 9) |

"Parts of" is the column `check` in `parts.csv`; a check is fitted whole, for both rows, or not at all. R70, R71, R73, R74 and U202 are always fitted.
**JP2** switches row 2: parked, row 2 is dark and its checks say nothing, so row 1 works alone; on, row 2 lights, and a check that is used asks both rows.
**5 V does not carry every one of these states: the notes, 1.**

## Pins, from the makers' sheets (read 2026-12-27)

| Part | Pins | Sheet, page |
|---|---|---|
| U11, U12: LM317BTG | 1 ADJ, 2 OUT, 3 IN; tab = OUT | onsemi LM317/D Rev. 18, p. 1; 40 V p. 2 |
| Q1, Q201: IRL540NPBF | 1 G, 2 D, 3 S; tab = D | Infineon Rev. 2.1, p. 1 |
| U2, U202, U8: TLV9302IDR | 1 OUTA, 2 INA−, 3 INA+, 4 V−, 5 INB+, 6 INB−, 7 OUTB, 8 V+ | TI, p. 3, table 5-2 |
| U3: LM4040D50IDBZR | 1 K, 2 A, 3 open or to A | TI, p. 4, DBZ |
| U4: TPS3808G01QDRVRQ1 | 1 VDD, 2 SENSE, 3 CT, 4 MR, 5 GND, 6 RESET, pad to GND. **Not the SOT-23's order** | TI TPS3808-Q1, p. 3; 7 V p. 4 |
| U5, U205, U7: TLV1704AIPWR | 1 OUT2, 2 OUT1, 3 V+, 4 IN1−, 5 IN1+, 6 IN2−, 7 IN2+, 8 IN3−, 9 IN3+, 10 IN4−, 11 IN4+, 12 V−, 13 OUT4, 14 OUT3 | TI, p. 5 |
| Q202: 2N7002 | 1 G, 2 S, 3 D | onsemi NDS7002A/D, p. 1 |
| D1: B2100-13-F, D4: MMSD4148T1G | 1 = cathode, the ring | Diodes ds30022, p. 1; onsemi, p. 1 and 5 |
| C1, C2 | 1 = plus | KiCad's footprint has the plus on pad 1 |
| J1 to J6 | 1 LED +, 2 LED −, 3 memory's ground, 4 memory's data | **UNVERIFIED:** quoted from the catalog page of another unit of the maker, not from this unit's drawing |
| J7 | 1 +24 V, 2 open, 3 trigger, 4 ground | the circuit's section 2. The plug's numbers seen from the front: UNVERIFIED, no drawing was found |

## On the housing's wall

U11, U12, Q1 and Q201 are soldered by their legs at the board's edge and screwed to the wall. **All four metal tabs are live, each on another net** (N3A, N3B, LD1, LD2): a pad
and an insulated screw for each. R2 and R202 are bolted to the wall on two wires each, to J9 and J209; their cases are not joined to the wire. J1 to J7 are in the wall, wired to J11 to J16 and
J8, pin to pin. These nine (J1 to J7, R2, R202) have no footprint on purpose, so KiCad's "Update PCB" names them.

## Not verified

- **DigiKey numbers written by DigiKey's pattern and not looked up** (its interface refused, over the day's limit): column `digikey_read`, "no". For R43, R44, R47, R48 and their row 2
  (ERA-3AEB2940V, 294 Ω 0.1 %) and R41, R241 (CRCW25121K50FKEG) a search did not find the part itself. The others are common values. No part's stock was checked here.
- R19's size (7.5 × 18 mm) is the seller's, not read in the maker's sheet, nor was the pulse it stands. The M8 parts' voltage is the seller's.
- That it works. This compares a drawing with a list; it does not judge the circuit.
