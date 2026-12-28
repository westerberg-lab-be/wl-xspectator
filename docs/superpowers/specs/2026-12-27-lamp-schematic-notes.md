# The lamp's schematic: what the drawing found in the circuit

**Status: 2026-12-28, for whoever keeps [the lamp's circuit](2026-12-27-lamp-circuit.md) (as at ec55c24). WELFARE.** The board is `hardware/lamp-driver/`. Nothing here was repaired in the circuit's document.
Where the drawing could not go on without an answer it has one, marked "drawn". Voltages here are calculated with ideal parts, not simulated and not measured.

## Open

**1. §10a and §5a do not agree about J7's wires.** §10a counts them in the 20 mm; §5a, the later word, says that they are ahead of the clamps' way, not in it, and counts from J8. Drawn and written here: §5a.

**2. Steps without a test point.** Wire loops are drawn where §6, §6a and §8b clip something (the README lists them point by point). TP1 stays flat although the yearly ripple test uses it: it is ahead of limit 2. No point exists for U2B's and U202A's (-) input at rest, for the gates of Q1 and Q201, or for 24 V on LA1. None was added.

**3. The insulation test at pin 2 of row 2's third socket (§6a):** J6 is not fitted in `default` and `marks`, while Q201 and its tab are. Answered in the drawing: flat pads TP34 (LD1) and TP35 (LD2). §6a can name them; for row 2 the housing is opened.

**4. §6a gives U2 with the chips of 5.5 to 7 V.** The TLV9302 stands 40 V. The rule (never over 50 V) stays right; U4 and the marks' chips are reason enough.

**5. What goes with the board** is in `hardware/lamp-driver/fittings.csv` now; §10 does not count it, nor the wire loops, in its cost. For §6a, §7 and §10a, all PROPOSED (the README, "On the housing's wall", has the distances and where they come from):

- **Clips instead of insulated screws:** Fujicon F9052H-3.2, on the plastic. Over Q1's and Q201's tabs 3.3 mm of air are left, 2.5 mm with all sizes at their worst, so §6a's 3 mm holds beside the tab but not surely above it.
- **The pad:** Wakefield CD-02-05-247-N, no hole, 3 mm beyond the tab's end, 4.2 mm at the sides, 4.6 mm on the legs' side, about 0.7 K/W. It has to be warmed once to 65 to 70 °C.
- **Correction: the Sil-Pad K-10 named here before is not 0.8 K/W.** That came from 0.2 °C in²/W, a figure whose pressure its sheet does not give. The maker's older sheet has 0.41 at 50 psi, and 2.01 K/W with a TO-220: twice what §7 and §11 count on.
- **The legs** stand 2.1 mm above the wall where they leave the body, less than 3 mm, over the pad.
- **The height:** §7 has a housing of about 45 mm. C2 (up to 37.5 mm), the board, standoffs of 8 mm and 2 mm of air need 49.1 mm **inside**: 50 or more.
- **Standoffs of 8 mm, not 10:** the shortest leg of the LM317BTG and the IRL540NPBF is 12.7 mm, and it may be bent only 4.1 mm from the body.

**6. The fault table** of this circuit is not in yet.

## The points on 3bb7598

| Point | Now |
|---|---|
| R4 and R24 at 1.5 kΩ | answered: §2 and §10 |
| C4 and R5 of current types | answered: §10 |
| H1 | answered: §6a and §10a, PROPOSED. How many bare holes: the layout settles it; three are drawn |
| The insulation test's voltage and limit; the lead's shield | answered: §6a |

## The third set, on the circuit as at 75fb0c3

| Point | Now |
|---|---|
| 1. The test at fitting does not find R90 left in | answered: REF is read in steps 1 to 3, as drawn |
| 2. R290 when only row 1 has marks | answered: out, as drawn |
| 3. Two lost resistors light a wrong mark | answered: §4, with the reading that finds each |
| 4. 20 mm from a plug in the wall | answered: counted from J8; the page "Input" and the README say so |
| 5. to 7. §2's diagram, JP2's pins, the meter | answered |
| 8. L1's voltage | answered: not stated by its maker |
| 9. The fault table | open: point 6 above |

## The second set, on the circuit as at f6a660b

| Point | Now |
|---|---|
| 1. V52 floats with JP2 open | answered: three pins, U210 and R220 |
| 2. A half-fitted set lights unchecked | answered: missing parts are dark now. **What is left is R90 beside the marks:** told on the page at R90, in the silkscreen's text, in the README and in the test at fitting; no variant fits both (tested). The third set, 1 to 3 |
| 3. The diodes' type | answered: BAS116LT1G |
| 4. The yearly test | answered by the test at fitting, and corrected since: the third set, 1 |
| 5. R81, R82 in a pinch | answered: 1206 |
| 6. "Lost or shorted" | corrected |
| 7. Names of the 100 nF | answered |
| 8. Names of the test points | answered: the gates |
| 9. What the ways share | corrected |
| 10. Left from the old circuit | corrected |
| 11. Tables | partly open: point 6 above |

## The first set, on the circuit as at 314503d

| Point | Now |
|---|---|
| 1. 5 V too weak for the checks | answered: fed from N2 by R4 and R24. The document's simulation says so; not repeated here |
| 2. Parts that do not stand 36 V | answered: U9 and R24, and §10. The words are corrected |
| 3. CT of U4 | answered: R20 |
| 4. Two checks, two answers | answered: the comparison is off the board |
| 5. U202B floating | answered: a follower with its input at ground |
| 6. One link for row 2 | answered; JP2 has three pins now |
| 7. The marks of two rows | answered: a window for each way of each row |
| 8. Values only in the simulation | answered |
| 9. A lost part silences a check | answered: the check has to say "good", and the test at fitting reads each way by itself |
| 10. Supply capacitors | answered |
| 11. No clamp at the units' sockets | answered: accepted, §5a |
| 12. R41 and R241 | gone |
| 13. Names | answered. U1A, U1B, R1A, R1B are U11, U12, R21, R22 in the drawing: KiCad wants a number at a name's end |
