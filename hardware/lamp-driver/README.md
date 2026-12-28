# The behavior lamp's driver board

**NOT FINAL (2026-12-28): do not order or build from it until the list ["Before an order"](#before-an-order) is done.** Circuit, drawing and layout have each been reviewed independently, the layout twice. The verdict: no critical fault, nets and separations right, and the files may be ordered once that list is done.
The second review of the layout asked for one track to be moved (row 1's line of marks beside REF2); that is done, and the rule that would have found it is in KiCad's check and in the tests. Open is only what the list names. Nothing was measured on a board, for there is none.

**WELFARE. A schematic and a layout: nothing ordered, built or measured.** The board limits infrared light at an animal's eyes. The circuit is
[the lamp's circuit](../../docs/superpowers/specs/2026-12-27-lamp-circuit.md); what was found wrong or missing in it, and what is drawn beyond it, is in
[the schematic's notes](../../docs/superpowers/specs/2026-12-27-lamp-schematic-notes.md). Read those first.

Open `lamp-driver.kicad_pro` in KiCad 10. The files are written by a script, so change the source and draw again:

| File | What it is |
|---|---|
| `parts.csv` | every part: value, maker, numbers, footprint, volts it stands, fitted or not in each variant. The only place for a value |
| `lamp-driver.pretty` | the footprint of U11, U12, Q1 and Q201, drawn by hand: they lie outside the board's edge |
| `fittings.csv` | what has to be bought and has no place in the drawing: mating plugs and contacts, JP2's shunt, pads, clips, screws, standoffs, how many for each variant. "Not looked up" where no number was confirmed |
| `draw.py`, `kicad_sheet.py` | the drawing, and the writer it uses. `python hardware/lamp-driver/draw.py` writes all KiCad files here |
| `../../tests/lamp_driver/connections.txt`, `pins.txt` | the circuit's connections and pin numbers, written by hand from the circuit and the makers' sheets |
| `../../tests/test_lamp_schematic.py` | compares the two through KiCad, runs its rule check, and shows that it names a cut wire, a wrong joint, a bridged part, a part left out, a gate on the wrong comparator, swapped pins, a wrong value, a wrong part number or size, a second hole on the ground, and R90 fitted beside the marks |
| `lamp-driver.kicad_pcb` | the board, written by `python3 hardware/lamp-driver/layout.py` (about a minute). Do not edit it in KiCad: the next run would undo that |
| `lamp-driver.kicad_dru` | the separations and widths that KiCad's rule check holds, written before the layout |
| `places.py`, `silk.py`, `route.cpp` | where each part stands, what is printed, and the program that lays the thin tracks |
| `fabricate.py` | gerbers, drill files, for each variant the house's parts and positions, the lab's parts and a note for the assembly, 3D model and pictures, into `fabrication/`, which git ignores |
| `../../tests/test_lamp_layout.py` | reads the board back and measures the layout list item by item; shows that it names a moved part, a thin or cut track, a second joint with the housing, a part the wrong way round |

A change of the circuit goes into `connections.txt` **by hand first**, then into the drawing. A change of a part goes into the test's `BOUGHT_LIST` by hand as well, and with DigiKey's number into its `SOLD_LIST`:
the board is bought by part number, and R22 with the number of a 0.33 Ω part would remove limit 2. The test compares the maker's and the seller's number with those lists, and the maker's with the value beside it and with its place on the board.

## States of the board

**Never R90 beside Q7 to Q10, never R290 beside Q207 to Q210. It bridges the marks: any unit lights, unchecked, and nothing on the board sees it.**

Four variants, one column each in `parts.csv` (`default`, `marks`, `row2`, `both`). The lab owner decides about the marks (the circuit's section 8b) and about row 2; nothing here does.

| Variant | Marks' parts | R90 | R290 | J4 to J6 | JP2 | The lamp |
|---|---|---|---|---|---|---|
| `default` | none | in | in | no | 2-3 | row 1 works fully, row 2 is dark; nothing checks the units |
| `marks` | row 1 | **OUT** | **OUT** | no | 2-3 | row 1 is lit only with its three right marks; row 2 is dark, whatever JP2 says |
| `row2` | none | in | in | yes | 1-2 | both rows work fully; nothing checks the units |
| `both` | rows 1 and 2 | **OUT** | **OUT** | yes | 1-2 | each row is lit only with its own three right marks |
| **NOT ALLOWED** | a row's, or some of them | **in, for that row** | | | | **R90 left in: that row lights with any unit, unchecked** |

The marks' parts of row 1 are U7, U8, Q7 to Q10, C9, C11, C14, C15, D7, D8, R80 to R89 and R91 to R104, those of row 2 the same + 200; with them go the wire loops TP10 and TP25 to TP28, for row 2 TP33 and TP29 to TP32. A row has all of them, or R90 (R290) alone. U210 and R220 are always fitted. JP2 without a shunt: row 2 is dark.
`draw.py` draws nothing from a table that fits both, and the test names the variant. **Neither sees what was soldered.** R90's place on the board says it too, and the test at fitting finds it.

**A half-fitted set, with R90 out** (computed in the test with ideal parts; an input that nothing holds is taken to say "good"):

- No marks' part at all, a chip or a switch missing: dark.
- One part missing never lights a wrong mark, or the row is dark with right marks too.
- **Two resistors missing, one of R83, R85 or R86 and one of R94, R96 or R97, can light a wrong mark.** Steps 2 and 3 of the test at fitting find each of them alone.

## Who fits what

Column `fitted_by` in `parts.csv` ("Fitted By" in the drawing); column `assembly` holds the notes for the assembly house. A flat test pad and a hole are fitted by nobody.

- **The lab:** U11, U12, Q1, Q201; J1 to J7, R2 and R202 in the wall; **C1, last.** None of them is in the list of positions.
- **The assembly house:** all else, the wire loops too. That it can fit those has not been asked; if not, they are the lab's.
- **R19: its body 5 mm or more above the board.** It gets hot (the layout's review calculates 145 to 150 °C if it lies flat). No wire may touch it, those of J7 least of all.

The lab's order. C1 stands 2 mm beside the pads of U11 and U12, no longer over them; it still comes last, so that there is room for the iron:

1. Sleeves on the IN legs of U11 and U12 (leg 3, on N2).
2. Clip the four parts in place on their pads, the board on its standoffs; the legs come up through the holes. Tack them from above.
3. Take board and parts out together. Solder, and inspect the joints from below.
4. Fit C1. Glue C2's can to the board.
5. **Before the first power, with a meter:** N2 (TP1) to N3A and to N3B (TP2, TP3) is **open**; N3A and N3B to VC (TP4) are **3.3 Ω** each, less the leads. One bridge of solder from IN to OUT, or from OUT to ADJ, takes away half of limit 2.
6. In the circuit's hour at 28.3 V, read the heat of R21, R22 and J8 too.

No thicker board and no higher washer or standoff: the shortest leg has 0.8 mm to spare.

## The test at fitting

After any work on the lamp, and once a year, with the marks fitted; the steps stand on the pages "Marks". Two things matter most:

- **The light alone does not show R90 left in when a unit is pulled:** the units stand in series, so the row is dark anyway. Read REF at TP10 (row 2: TP33) with the trigger on: 0 V is right, **0.33 V means R90 (R290) is in.** In step 4, with right marks, a gate touched to 5 V has to darken the row; with R90 in it stays lit.
- The gates (TP25 to TP32) hang on 1 MΩ, so the meter needs 10 MΩ or more, or it reads too low.

## The test points

**A wire loop where a step of the circuit's sections 6, 6a or 8b clips a meter or a source; all others are flat pads.** Loops are Keystone's miniature series, in colors.

| Point | Net | Used in | |
|---|---|---|---|
| TP1 | N2, ahead of limit 2 | 6, once a year: ripple in flash; 6, on the bench: the regulators on a scope | **flat, on purpose:** a clip that slips to VC takes limit 2 away. Hold a probe on it |
| TP2, TP3 | N3A, N3B | 6, on the bench: each half of limit 2, against TP4; the regulators on a scope | loop, white |
| TP4 | VC, the store | 6, on the bench, with TP2 and TP3; 6, once a year: how it falls; 6a: empty, under 0.5 V | loop, red |
| TP5 | V5 | 6: the 5 V rail; 8b, step 4: the source of 5 V for the gates | loop, orange |
| TP6 | LG, near TP4 | the ground of each reading; 6a | loop, black |
| TP7 | LG, near TP5 and the marks | 6 and 8b: the ground there | loop, black |
| TP10, TP33 | REF, REF2 | 8b, steps 1 to 3 | loop, yellow, only with that row's marks |
| TP25 to TP28, TP29 to TP32 | gates of Q7, Q9, Q8, Q10, and + 200 | 8b, steps 1 to 4 | loop, yellow, only with that row's marks |
| TP8, TP9 | trigger as it comes, EN | no step | flat |
| TP11, TP12 | each row's current | no step | flat |
| TP13 to TP24 | pins 3 and 4 of the sockets | no step | flat |
| TP34, TP35 | LD1, LD2: the tabs of Q1 and Q201 | 6a: the insulation test, lamp unplugged | flat, for a probe |

**Steps that have no test point:** the (-) input of U2B and U202A at rest (6, yearly: at R14's and R214's end), the gates of Q1 and Q201 (6, yearly: at their legs), D2 and D5 with the other one lifted, 24 V on LA1 (6, on the bench: at J9).
A loop on the LEDs' lines would be a place for the very slip that section 4 warns of, so none was added; TP34 and TP35 are flat.

## The insulation test

**PROPOSED. The source is [the circuit's section 6a](../../docs/superpowers/specs/2026-12-27-lamp-circuit.md)** (limits, reasons, what a failed pad does); this is only the short form. At build, after any repair, and with the monthly test of the limits.

**Never 250 or 500 V on the finished board, and the units unplugged.**

1. Unplug the lamp and the units. Wait until the store is empty: TP4 under 0.5 V. Take **H1's screw out.**
2. Meter at **50 V, limited to 1 mA, its plus pole on the housing.** Each of these over **1 MΩ for 10 s:**
   - housing to LG;
   - housing to LD1 and to LD2: pin 2 of J3 with the housing closed, or TP34; **TP35 for row 2,** since J6 is not always fitted;
   - housing to the rig, with the lamp mounted.
3. **H1's screw in again:** housing to LG under **0.1 Ω**, on the ohm range.

No tab is probed by itself: the readings against LG, LD1 and LD2 show each of them.

## The leads and the units

By the same section 6a, PROPOSED:

- **The 24 V lead:** its shield is cut back and insulated at the lamp's end and touches neither the nut nor pin 4, or it has none. Measure the lead itself: nut to nut, and nut to every wire, open.
- **The units' leads:** no metal of theirs, nut included, touches the rig.
- **The units** are mounted insulated from the bar and from the housing **until their heat sink has been measured** against each of the four pins (over 1 MΩ). It is not known whether it is joined to one of them.
- With H1's screw out, the lead plugged in at both ends and the box without power, housing to LG is open; again with each unit plugged in.

## For the layout

The circuit's section 10a, and what the drawing adds to it.

**What could bypass limit 2.** 24 V on the LED string, or N2 on VC, leaves only limit 1, and a flashing lamp does not show it. So:

- P1, N1, ND, N2 and the wires of J7 on one side, **apart from VC and from LA, LB and LD of both rows**; all wires in the housing tied down. **J8 not beside J9, J209 or J11 to J16.**
- **TP1 (N2) well away from TP4 (VC):** one slipped probe joins them.
- **TP34 and TP35 (LD1, LD2) on the LEDs' side,** within a probe's reach, 3 mm or more from the housing and every screw.
- U11 and U12: IN and OUT are neighboring legs. Their footprint keeps 0.89 mm between the pads; solder mask between them.
- R21 and R22 away from hot parts; TP2, TP3, TP4 and the ADJ pins sense at the resistors' own pads.
- **R21, R22 (3.3 Ω) and R3, R203 (0.33 Ω) are all of size 2512:** print "3.3 OHM" and "0.33 OHM" beside them.
- **3 mm or more round each live tab** (U11, U12, Q1, Q201), held by clips: "On the housing's wall" below.
- **Wire loops:** a clip can slip, so all loops stand out of a clip's reach of P1, N1, ND and N2, which have none, and any loop added there later stays away from VC, LA and LB.
- **TP2, TP3, TP4 and TP5 so far apart that two clips cannot touch.** TP2 or TP3 on TP4 bridges R21 or R22, half of limit 2; TP4 on TP5 puts the store on the 5 V chips. TP6 near TP4, TP7 near TP5 and the marks.
- **The lid 8 mm or more above the board** at the loops: they are live and 4.6 mm high (the maker's sheet), and 3 mm stay free as round the tabs. Their legs reach 3 mm down, so 1.4 mm out below a board of 1.6 mm: the wall stays 3 mm from those too, 4.4 mm below the board.

**Lengths** (the circuit's section 5a):

- Each 100 nF within **5 mm** of its chip's supply pin.
- F1, D2 and D5 at J8; from J8's track through D2 or D5 to ground at most **20 mm**. The wires from J7 to J8 as short as they can be, twisted.
- C1 within **12 mm** (10 until the review; a leg uses 11.9 mm at the most) of where the legs of U11 and U12 meet the board; those legs and their tracks at most **30 mm**. L1 between the clamps and C1.

**Heat:** copper for D1 (15 K/W to its pads), R3, R203 and R19, whose body stands 5 mm or more above the board.

**The housing and LG: PROPOSED, until the lab owner has seen it.** LG meets the housing at **H1 only**, a hole with a plated pad and one M3 screw that can be taken out for the insulation test, marked "HOUSING TO LG, THIS SCREW ONLY".
**H1's copper runs straight to J8's ground contact (pin 3), good for 1 A without end,** and not through the ground of the small signals (R3, R12, U2).
H2 to H4 are bare holes on no net; keep all copper away from under their screws' heads and standoffs. The tabs stand on insulating pads, the shells of J1 to J7 are on the housing and on no net.
That there are three bare holes, one for each other corner, is the drawing's guess: the layout may need another number.

On the silkscreen, at R90 and at R290: "NO MARKS ONLY. MARKS: TAKE OUT". The other texts are on the first page.

## How the board is laid out

**130 × 80 mm, four layers, parts on the front only.** All distances here are read from the board file (CALCULATED); nothing was measured on a board.

- **Seen from above:** the 24 V side on the right (J8, F1, D2, D5, D1, L1, R19), limit 2 and the store at the top right, both rows' drivers in the middle, the lamp's plugs at the left, the marks below, one block for each row. The four parts of the wall stand at the top edge.
  So what may never touch is 100 mm apart at the plugs, and one board serves all four variants, which differ only in what is fitted.
- **Layers:** front: parts, wide copper, signals. The two inner layers: LG alone, whole. Back: the wide ways of N2, VC, LD1 and LD2, and signals. Four and not two because the sensing lines and U2 then have an unbroken ground under them, and no signal cuts it.
- **Copper: 35 µm (1 oz) on all layers, 1.6 mm FR4 (Tg 150), ENIG.** 1 A for good runs in tracks of 1.6 mm or more, or in areas; the usual formula (IPC-2221, from memory, UNVERIFIED) asks for about 0.3 mm at 10 K.
  A fault of 15 to 30 A lasts about 0.01 ms (the circuit's figure) and stays in areas of 3 mm width or more, from J8 through F1 to D2 and D5, whose ground goes down through nine vias. Heavier copper would only make the gaps between U4's and U7's pads harder to etch.
- **The ground:** each part goes down to the planes at its own pad. No LG on the outer layers but at D2, D5, R3 and R203. H1 is kept off both planes by 4.4 mm round its middle and joins LG only by a track of 3 mm to J8's pin 3, on the front and on the back.
- **The four parts on the wall** lie beyond the edge with their legs bent up through the board. Their footprint is the board's own (`lamp-driver.pretty`): holes of 1.25 mm, 0.89 mm between the pads, pin 1 square and marked.
- **The board house:** PCBWay's published limits (pcbway.com/capabilities.html, read 2026-12-28) are 0.1 mm for tracks and gaps, 0.15 mm drills, print 0.8 mm high with lines of 0.15 mm. Ours: tracks 0.25 mm, gaps 0.2 mm (0.15 mm between the pads of U7, U8, U207, U208), drills 0.3 mm, copper 1 mm from the edge, print at that limit.

**The 2 mm of air at the clips** (worst case, the clip included) **are the lab's own choice.** No published figure for 28 V was read, so none is claimed. 3 mm stays the aim along the pads and for all copper.

### The layout list, item by item

"Rule" is `lamp-driver.kicad_dru`, held by KiCad's check; "test" is the function in `tests/test_lamp_layout.py`.

| Item | On the board | Checked by |
|---|---|---|
| P1, N1, ND, L1's far end and N2 apart from VC, LA, LB, LD | 3.1 mm or more on every layer; the nearest is C1's plus pad to U11's ADJ line | rule, `separation` |
| **EN, 5 V, the trigger and the 24 V side apart from ON1, ON2, REF, REF2** and the last net before each ON; each row's switches apart from the other row's end | 1 mm or more on every layer; 0.85 mm between the pads of R90 and of R290, which stand between EN and ON on purpose | rule, `flaw` |
| **The marks' line, S1_4 to S6_4, and its dividers** (MT, MIT, MIR, MHT, MLT, MHR, MLR of both rows) apart from REF, REF2, ON1, ON2 and the last net before each ON, across the rows and within them | 1 mm or more on every layer; the nearest is S3_4 to TP33 (REF2), 1.17 mm | rule, `flaw` |
| Each hole, pad and opening of mask and paste as its library has it | all 184 footprints | `pads`, a comparison with the library |
| LB and LD apart from LG and SRC; VC apart from N3A and N3B; EN and its like apart from the gates of Q1 and Q201 | 0.9, 0.9 and 0.6 mm or more; 0.89 mm between the legs' own pads | rule, `flaw` |
| J8 not beside J9, J209, J11 to J16 | 101 mm | rule, `plugs` |
| TP1 far from TP4 | 40 mm | rule, `points` |
| TP2, TP3, TP4, TP5 apart | 18.0 mm or more, pad to pad (our choice for "two clips cannot touch") | rule, `points` |
| Loops out of a clip's reach of the 24 V side | 10.3 mm or more; the nearest is TP2 to R4 | rule, `points` |
| TP34, TP35 on the LEDs' side, 3 mm from housing and screws | 24 and 8 mm from the nearest screw's head | `points` |
| U11, U12: gap between IN and OUT, with mask | 0.89 mm between pads, 0.88 mm or more to the copper | rule, `legs`, `separation` |
| Row Q201, Q1, U12, U11, U11 toward J8; pads side by side | pitch 20, 20 and 19.2 mm; the insulating pads are 19.05 mm | `legs` |
| R21, R22, TP2, TP3, TP4, ADJ, R13, R213 sense at the resistor's pad | each line leaves from the pad's inner side and touches no other copper of its net | `sense` |
| "3.3 OHM", "0.33 OHM" beside R21, R22, R3, R203 | printed, and the other value nowhere near | `print` |
| R21, R22 away from hot parts | 27 mm from R19, 15 mm from R3; **near the warm legs of U11 and U12** | `heat` |
| 100 nF within 5 mm of the supply pin | 1.3 to 2.4 mm of track; each ground pad within 1.5 mm of its via | `lengths` |
| F1, D2, D5 at J8; to ground within 20 mm | F1 at 2.8 mm; through D2 or D5 to the nearest via 9.0 mm | `lengths` |
| C1 within 12 mm of the legs of U11 and U12; legs and tracks within 30 mm | 11.9 and 11.7 mm; 15.2 and 12.3 mm of track, so **27.1 mm with a leg of 11.9 mm**. The can at its largest stays 2.1 mm from their pads | `lengths` |
| 1 A over wide copper from J8 to R3 and R203 | tracks of 1.6 mm or more and areas, pad to pad | `ampere` |
| Copper for D1, R19, R3, R203 | 81 and 66 mm² at D1, 122 and 45 mm² at R19, four vias into both planes at R3 and R203. **How warm they get is not calculated** | `heat` |
| H1 straight to J8's pin 3 | 11 mm, 3 mm wide, front and back; joined to no plane | `housing` |
| H2 to H4 without copper | 4 mm round the middle, all layers | `housing` |
| Pad 1 where the print says it; print whole, on no pad | diodes, chips, C1, C2; every text's own strokes | `turned`, `print`, KiCad's plot |
| Nets are the hand's list, all joined | 0 open | `nets`, `open`, KiCad's check |

**KiCad's check finds no error, nothing open, and 12 warnings, all expected:** three times "does not include the footprint library" (the fiducials, which are not in the drawing) and nine times "missing footprint" (J1 to J7, R2, R202 are in the wall).

### Not met, or not shown by the board

- **Which way the plugs and wires run in the housing** was estimated: about 45 mm are left for the sockets at the left, 25 mm for J8's plug at the right, 7 mm in depth. No housing was drawn.
- **R19 stands 2.5 mm from J8, body to body,** as before the review. Farther away, R4 (24 V side) would come nearer than 3 mm to R21's VC pad. So its height, 5 mm or more, is printed under it and in the note, and J8's heat is read in the hour at 28.3 V.
- **The pads of R3 and R203** (KiCad's 2512) are 1.2 mm long; the review read that the maker wants 2.45 mm below 1 Ω. Another footprint would be a change of the drawing.
- Wires, clips, lid and the 3 mm to the wall are not on the board: the build has to look at them.
- **3D:** KiCad's library has no model for F1 and for the wire loops (TP2 to TP7, TP10, TP25 to TP33 where fitted), so they are missing in model and pictures. The four parts on the wall lie in it as they should, tab down, legs up through the holes, but nearer to the board than with standoffs of 8 mm, and R19 lies flat.

### Files for the board house

`python3 hardware/lamp-driver/fabricate.py` writes them into `hardware/lamp-driver/fabrication/`, each name with NOT-FINAL; it stops if KiCad's check finds an error. The house gets the gerbers' zip, `…-house-parts.csv`, `…-house-positions.csv` and `…-assembly.txt` of the chosen variant; `…-lab-parts.csv` is for the lab ("Who fits what", above). None of the lab's parts is in the house's files.

## Before an order

The one list; the circuit points to it. **Only the lab owner orders.** Nothing on it is done yet.

**The lab owner decides:**

- [ ] **The marks: yes or no** (the circuit's sections 8b and 12, question 2). It chooses the variant, and with it R90, R290 and the parts lists.
- [ ] Row 2: both rows' units from the start, or row 1 alone (section 12, question 4).
- [ ] **The housing: 50 mm or more of height inside, better 52** (C2; "On the housing's wall", below). If less, C2 has to be another part on another footprint.
- [ ] **H1:** the lamp's ground joined to the metal housing by this one screw, the housing insulated from the rig (the circuit's section 6a).
- [ ] The spring clips and pads on the four live tabs ("On the housing's wall", below).

**A person looks up:**

- [ ] **D2, D5:** open the maker's sheet of the **S type** (Littelfuse, 5.0SMDJxxS) in a browser and compare the row of 5.0SMDJ36CAS with the circuit's section 5a: 36 V standoff, 58.1 V at 77.5 A (10/1000 µs), 75.1 V at 430.5 A (8/20 µs). If it differs or cannot be read, take **5.0SMDJ36CA**, same place on the board.
- [ ] Stock and state of every part on the day of the order. The numbers were read on 2026-12-27 and 28.

**Ask PCBWay:**

- [ ] Does it fit R19 with its body 5 mm or more above the board?
- [ ] Does it fit the wire loops (TP2 to TP7; with marks TP10 and TP25 to TP33 as well)? If not, they are the lab's.
- [ ] Does it keep the solder mask of 0.15 mm between the pads of U7, U8, U207 and U208?
- [ ] Are three fiducials on the front, 1 mm in an opening of 2 mm, what it wants?

**Then, in the files:**

- [ ] Revision and date (`places.py`), "NOT FINAL" off the print and the title (`silk.py`, `layout.py`) and out of `fabricate.py`; run `layout.py`, the tests, then `fabricate.py`.
- [ ] Order: 130 × 80 mm, **four layers, 35 µm (1 oz) on all four, 1.6 mm FR4 (Tg 150), ENIG,** with the electrical test of the bare board; five boards, one assembled.
- [ ] What the lab fits and what is not in the drawing: `…-lab-parts.csv` and `fittings.csv`.

An order is not leave to use the lamp near an animal: the test at fitting (above) and the circuit's sections 6, 8b and 12 come first.

## Pins, from the makers' sheets (read 2026-12-27 and 28)

| Part | Pins | Sheet, page |
|---|---|---|
| U11, U12: LM317BTG | 1 ADJ, 2 OUT, 3 IN; tab = OUT | onsemi LM317/D Rev. 18, p. 1; 40 V p. 2 |
| Q1, Q201: IRL540NPBF | 1 G, 2 D, 3 S; tab = D | Infineon Rev. 2.1, p. 1 |
| U2, U202: TLV9302IDR | 1 OUTA, 2 INA−, 3 INA+, 4 V−, 5 INB+, 6 INB−, 7 OUTB, 8 V+ | TI, p. 3, table 5-2 |
| U3, U9, U210: LM4040D50IDBZR | 1 K, 2 A, 3 open or to A | TI, p. 4, DBZ |
| U4: TPS3808G01QDRVRQ1 | 1 VDD, 2 SENSE, 3 CT, 4 MR, 5 GND, 6 RESET, pad to GND. **Not the SOT-23's order** | TI TPS3808-Q1, p. 3; 7 V p. 4 |
| U7, U8, U207, U208: TLV7042DGKR | 1 OUTA, 2 INA−, 3 INA+, 4 VEE, 5 INB+, 6 INB−, 7 OUTB, 8 VCC | TI SLVSE13J, p. 4, table 4-2, DGK; 7 V p. 6 |
| D1: B2100-13-F, D4: MMSD4148T1G | 1 = cathode, the ring | Diodes DS30021 Rev. 13, p. 1 (cathode band); onsemi, p. 1 and 5 |
| Q7 to Q10, Q207 to Q210: BSS84LT1G | 1 G, 2 S, 3 D | onsemi BSS84LT1/D Rev. 14, p. 1; 50 V, gate 20 V p. 1 |
| D7, D8, D207, D208: BAS116LT1G | 1 anode, 2 not joined, 3 cathode | onsemi BAS116LT1/D Rev. 14, p. 1; 75 V p. 1 |
| JP2 | 1 = 5 V, 2 = V52, 3 = ground | chosen here |
| C1, C2 | 1 = plus | KiCad's footprint has the plus on pad 1 |
| J1 to J6 | 1 LED +, 2 LED −, 3 memory's ground, 4 memory's data | **UNVERIFIED:** quoted from the catalog page of another unit of the maker, not from this unit's drawing |
| J7 | 1 +24 V, 2 open, 3 trigger, 4 ground | the circuit's section 2. The plug's numbers seen from the front: UNVERIFIED, no drawing was found |

## On the housing's wall

U11, U12, Q1 and Q201 are soldered by their legs at the board's edge and pressed on the wall. Their footprint has holes of 1.25 mm (the largest leg is 1.18 mm across its corners) and pads of 1.65 x 2.4 mm, a ring of 0.20 mm. **All four metal tabs are live, each on another net** (N3A, N3B, LD1, LD2).

**PROPOSED, until the lab owner has seen it: a pad without a hole and a spring clip on the plastic for each, no screw through a tab.** Distances are calculated from the makers' drawings (Fujicon F9052H; onsemi case 221AB; Infineon PG-TO220-3-U05), not measured.

- **The clip** (F9052H-3.2) is steel and on the housing. Its screw stands **9.5 mm beyond the tab's end**, not the 7 mm or so of the maker's picture: then its foot is 5.5 mm from the tab and its rising part 4.5 mm, its tip rests 10.5 mm from the tab's end, on the plastic, and 3.7 mm short of the legs' side.
  Over the tab it passes with **3.3 mm of air at Q1 and Q201, 4.1 mm at U11 and U12; 2.5 mm if every size is at its worst limit.** Its lug goes into a hole of 2 mm, 4.1 mm behind the screw and 3.25 mm beside it, and keeps it from turning onto the tab.
- **Its force** is 17.3 to 23.5 N on a body of 4.5 mm, about 13 to 26 N over the bodies' limits: 0.08 to 0.27 N/mm² (12 to 39 psi) on the pad.
- **The pad** (CD-02-05-247-N) stands out 4.2 mm at the sides of the largest body and 7.6 mm at its two ends together: **3 mm beyond the tab's end, 4.6 mm on the legs' side.** Its sheet gives 9200 V, and 0.107 °C in²/W at 100 psi: 0.7 K/W for the smallest metal back, 96 mm². At our lower pressure its sheet says nothing;
  a pad of the same kind (Bergquist THF 1600P) hardly changes from 10 to 200 psi, 0.95 to 0.90 K/W with a TO-220.
- **Warm it once under its clip to 65 to 70 °C at the pad, then let it cool.** Its compound wets the metal only from 60 °C on, and in use the housing may never get there. Then tighten nothing, and do the insulation test.
- **The legs:** straight out of the body they are only **2.1 mm above the wall** (2.03 mm in the drawings, and the pad). So bend them up, away from the wall, over the pad's edge; no copper, solder or cut leg within 3 mm of the wall. About 2.2 mm to the bare wall are left at the bend.
- **Where to bend, and why the standoffs are 8 mm** (CALCULATED from the drawings). A leg is **12.70 mm at the shortest** from the body, for both types (up to 14.27 mm for LM317BTG, 14.73 mm for IRL540NPBF). Its wide part ends 3.93 or 4.06 mm from the body at the most.
  Infineon wants the bend **beyond that wide part,** with a radius of 0.5 mm or more and never under the leg's thickness (board assembly recommendations, Rev. 4.0 of 2021, p. 17); onsemi asks for less (AND90332/D, p. 2). So: bend from **4.1 mm** on, inner radius 0.65 mm. The body then ends **5.0 mm** from the middle of its holes, 2 mm beyond the board's edge. With a board of 1.6 mm this is what stands out above it:

  | Standoff | shortest leg, longest wide part, lowest body | middle of the limits |
  |---|---|---|
  | 10 mm | **1.2 mm too short** | 0.6 mm |
  | **8 mm** | **0.8 mm** | 2.6 mm |
  | 6 mm | 2.8 mm | 4.6 mm |

  At 8 mm the loops' legs end 6.6 mm above the wall, where 3 are wanted. From the body to the board's top a leg uses 11.9 mm at the most: with the 30 mm of C1, 18 mm are left for the track.
- **Where:** flat on the wall that lies under the board, beyond its edge. From the holes to the clip's back it takes up to 34.5 mm. The four screws are then reached straight from the open lid; keep tall parts and wires from above them. Upright on a side wall they would be harder to reach.
- **The height inside the housing: 50 mm or more, better 52, and the circuit's section 7 has about 45 mm outside.** C2 decides: 35.5 ± 2 mm (Nichicon UHE, p. 1 and its table), so up to 37.5 mm. With the 8 mm standoff, 1.6 mm of board and 2 mm of air over its vent that is **49.1 mm,** without the board's and the standoff's own tolerance.
  The 2 mm are what Nichicon asks for over the vent of a case of up to 16 mm (its guidelines, read in a search's extract only). C1, 25 ± 2 mm, needs 38.6 mm, the loops with 8 mm of air above the board 17.6 mm.
- **In a row,** seen from above with the legs toward the board: **Q201, Q1, U12, U11,** the end with U11 toward J8. IN (N2) is then each regulator's far leg, over 20 mm from LD1. The other way round N2 would come nearer to it. This fits the separation list.
- **What is tight:** C1 near both regulators' legs, and pads that do not overlap, leave a pitch of **19.1 to 20 mm** between U11 and U12. The row is about 79 mm long. R21 and R22 stand near warm legs there, not on them.

R2 and R202 are bolted to the wall on two wires each, to J9 and J209; their cases are not joined to the wire. J1 to J7 are in the wall, wired to J11 to J16 and
J8, pin to pin. These nine (J1 to J7, R2, R202) have no footprint on purpose, so KiCad's "Update PCB" names them.

## Not verified

- DigiKey: all numbers were read there (column `digikey_read`), and on 2026-12-28 each was asked for again and named the part it stands beside. Every part's status was read again on 2026-12-28: all are active. For ERJ-3EKF1002V, C5 and C7 no stock figure came back.
- L1's sheet and that of the wire loops state no voltage that they stand, so their fields are empty.
- R19's size (7.5 × 18 mm) is the seller's, not read in the maker's sheet, nor was the pulse it stands. The M8 parts' voltage is the seller's.
- `fittings.csv`: only the DigiKey numbers and entries were read, and the sheets of the insulating pad, the clip and the standoffs. No clip was tried on a part. That the plugs mate is by their series' names (MC 1,5/3 at 3.81 mm, XH), not tried.
- That it works. This compares a drawing with a list; it does not judge the circuit.
