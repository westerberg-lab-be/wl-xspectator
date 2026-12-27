# The behavior lamp's driver board

**NOT FINAL (2026-12-28): do not lay out, order or build from it.** The circuit's fault table and an independent review are still to come.

**WELFARE. A schematic only: no layout, nothing ordered, built or measured.** The board limits infrared light at an animal's eyes. The circuit is
[the lamp's circuit](../../docs/superpowers/specs/2026-12-27-lamp-circuit.md); what was found wrong or missing in it, and what is drawn beyond it, is in
[the schematic's notes](../../docs/superpowers/specs/2026-12-27-lamp-schematic-notes.md). Read those first.

Open `lamp-driver.kicad_pro` in KiCad 10. The files are written by a script, so change the source and draw again:

| File | What it is |
|---|---|
| `parts.csv` | every part: value, maker, numbers, footprint, volts it stands, fitted or not. The only place for a value |
| `draw.py`, `kicad_sheet.py` | the drawing, and the writer it uses. `python hardware/lamp-driver/draw.py` writes all KiCad files here |
| `../../tests/lamp_driver/connections.txt`, `pins.txt` | the circuit's connections and pin numbers, written by hand from the circuit and the makers' sheets |
| `../../tests/test_lamp_schematic.py` | compares the two through KiCad, runs its rule check, and shows that it names a cut wire, a wrong joint, a bridged resistor, a part left out, an output on the wrong net, swapped pins and a wrong value |

A change of the circuit goes into `connections.txt` **by hand first**, then into the drawing.

## States of the board

**Default: no marks fitted, JP2 parked.** The lab owner decides about the marks (the circuit's section 8b) and about row 2; nothing here does.

| Marks' parts, row 1 | Marks' parts, row 2 | JP2 | The lamp |
|---|---|---|---|
| none (default) | none | parked (default) | row 1 works fully, row 2 is dark; nothing checks the units. T2 is pulled by U4 only, and MR is held high by the resistor inside U4 |
| none | none | on | both rows work fully; nothing checks the units |
| all | none | parked | row 1 is lit only with its three right marks |
| all | all | parked | the same; row 2's marks are not asked. **See the notes, 1** |
| all | all | on | both rows are lit only with six right marks |
| all | none | on | **NOT ALLOWED, and nothing shows it: row 2 is lit and not checked** |
| none | all | on | **NOT ALLOWED, and nothing shows it: row 1 is lit and not checked** |
| some | or some | any | **NOT ALLOWED: see below** |

The marks' parts are those with `marks` in the column `check` of `parts.csv`: U7, U8, C9, C11, C14, C15, D7, D8, R80 to R86, R91 to R97, and the same + 200 for row 2. A row's set is fitted whole or not at all.

**A half-fitted set** (row 1's names; computed in `tests/test_lamp_schematic.py`, ideal parts):

- **One part missing never lights a wrong mark.** Either the lamp stays dark with right marks too, or the other way still sees the wrong one.
- **But with U7, R83 or R85 missing the first way is silent, with U8, R94 or R96 the second, and the lamp then lights as if all were well.** One missing from each group, U7 and U8 for instance: **any unit is lit, unchecked, and nothing on the board shows it.**
- So the silkscreen has a box to tick beside each row's marks, and the test at fitting is not optional: pull each unit, dark. For a single silent way: the steps on the pages "Marks", when built and once a year.

## Pins, from the makers' sheets (read 2026-12-27 and 28)

| Part | Pins | Sheet, page |
|---|---|---|
| U11, U12: LM317BTG | 1 ADJ, 2 OUT, 3 IN; tab = OUT | onsemi LM317/D Rev. 18, p. 1; 40 V p. 2 |
| Q1, Q201: IRL540NPBF | 1 G, 2 D, 3 S; tab = D | Infineon Rev. 2.1, p. 1 |
| U2, U202: TLV9302IDR | 1 OUTA, 2 INA−, 3 INA+, 4 V−, 5 INB+, 6 INB−, 7 OUTB, 8 V+ | TI, p. 3, table 5-2 |
| U3, U9: LM4040D50IDBZR | 1 K, 2 A, 3 open or to A | TI, p. 4, DBZ |
| U4: TPS3808G01QDRVRQ1 | 1 VDD, 2 SENSE, 3 CT, 4 MR, 5 GND, 6 RESET, pad to GND. **Not the SOT-23's order** | TI TPS3808-Q1, p. 3; 7 V p. 4 |
| U7, U8, U207, U208: TLV7042DGKR | 1 OUTA, 2 INA−, 3 INA+, 4 VEE, 5 INB+, 6 INB−, 7 OUTB, 8 VCC | TI SLVSE13J, p. 4, table 4-2, DGK; 7 V p. 6 |
| D1: B2100-13-F, D4, D7, D8, D207, D208: MMSD4148T1G | 1 = cathode, the ring | Diodes ds30022, p. 1; onsemi, p. 1 and 5 |
| C1, C2 | 1 = plus | KiCad's footprint has the plus on pad 1 |
| J1 to J6 | 1 LED +, 2 LED −, 3 memory's ground, 4 memory's data | **UNVERIFIED:** quoted from the catalog page of another unit of the maker, not from this unit's drawing |
| J7 | 1 +24 V, 2 open, 3 trigger, 4 ground | the circuit's section 2. The plug's numbers seen from the front: UNVERIFIED, no drawing was found |

## On the housing's wall

U11, U12, Q1 and Q201 are soldered by their legs at the board's edge and screwed to the wall. **All four metal tabs are live, each on another net** (N3A, N3B, LD1, LD2): a pad
and an insulated screw for each. R2 and R202 are bolted to the wall on two wires each, to J9 and J209; their cases are not joined to the wire. J1 to J7 are in the wall, wired to J11 to J16 and
J8, pin to pin. These nine (J1 to J7, R2, R202) have no footprint on purpose, so KiCad's "Update PCB" names them.

## Not verified

- **Two DigiKey numbers are written by DigiKey's pattern and not looked up** (its interface refused, over the day's limit): R7 (ERJ-3EKF2612V) and JP2 (PREC002SAAN-RC), "no" in the column `digikey_read`. The others were read
  on DigiKey's pages or in its interface. C4 and R5 are marked there as not for new designs. No part's stock was checked for this table.
- **The type of D7, D8, D207 and D208:** the circuit names none (the notes, 3).
- R19's size (7.5 × 18 mm) is the seller's, not read in the maker's sheet, nor was the pulse it stands. The M8 parts' voltage is the seller's.
- That it works. This compares a drawing with a list; it does not judge the circuit.
