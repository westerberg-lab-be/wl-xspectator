# The lamp's schematic: what the drawing found in the circuit

**Status: 2026-12-28, for whoever keeps [the lamp's circuit](2026-12-27-lamp-circuit.md) (as at 75fb0c3). WELFARE.** The board is `hardware/lamp-driver/`. Nothing here was repaired in the circuit's document.
Where the drawing could not go on without an answer it has one, marked "drawn". Voltages here are calculated with ideal parts, not simulated and not measured.

## Open: faults

**1. The test at fitting does not find R90 left in at the step that is said to find it.** §8b: "the first step of the test does (pull a unit: the lamp stays lit)". The three units stand in series, so with one pulled no current flows and the row is dark
with R90 in or out. The same holds for "the lamp dark" in steps 2 and 3, unless the test plug also joins pins 1 and 2 through an LED. The gates over 4 V are right there with R90 in as well. **So steps 1 to 3 pass with the marks bridged;** only step 4 fails.
Drawn: in steps 2 and 3 REF is read with the trigger on, at TP10, and for row 2 at a new pad, TP33 on REF2: 0 V is right, 0.33 V means the link is in. The pages "Marks" and the README say so.

**2. What R290 is when only row 1 has marks is not said.** By §8b's words ("the board without marks has it") it would be fitted; then moving JP2 to 5 V lights row 2 unchecked beside a checked row 1. Drawn: in the variant `marks` both R90 and R290 are out, so row 2 is dark whatever JP2 says.

**3. Two lost resistors can still light a wrong mark,** one in each way: R83, R85 or R86 with R94, R96 or R97 (an open input taken to say "good"). It takes two faults, and steps 2 and 3 find each alone, so this is for the fault table, not a wish for more parts.

## Open: gaps in the text

**4. "D2 and D5 within 20 mm of the plug" (§5a) does not fit a plug in the wall.** J7 is on the housing's wall and wired to J8 on the board. Those wires count as track: either J7 sits at the board's edge, or the 20 mm are measured from J8 and the spike at the plug (115 V, F1 stands 125) is worked out with the wires in it.

**5. §2's diagram still has R19 straight on ND;** L1 is only in the lists, §5a and §13. Drawn between ND and R19, R17 ahead of it.

**6. JP2's pins have no numbers.** Drawn: 1 = 5 V, 2 = V52, 3 = ground, so that no shunt can join 5 V to ground. U210 and R220 are "always" there by §2: drawn so, in all four variants.

**7. The gates are read through 1 MΩ.** A meter of 10 MΩ shows 4.5 V of 5, one of 1 MΩ 2.5 V, and step 2 would fail a good board. The pages ask for 10 MΩ.

**8. L1's sheet states no voltage** that it stands (Bourns SRR1260, rev. 03/26); in the parts table the field is empty.

**9. The fault table is of the circuit at f6a660b,** before L1 and the new marks (§1 says so), and §3, §4 and §5 still have "being simulated".

## The second set, on the circuit as at f6a660b

| Point | Now |
|---|---|
| 1. V52 floats with JP2 open | answered: three pins, U210 and R220 |
| 2. A half-fitted set lights unchecked | answered: missing parts are dark now. **What is left is R90 beside the marks:** told on the page at R90, in the silkscreen's text, in the README and in the test at fitting; no variant fits both (tested). Points 1 to 3 above |
| 3. The diodes' type | answered: BAS116LT1G |
| 4. The yearly test | answered by the test at fitting, **but for point 1 above** |
| 5. R81, R82 in a pinch | answered: 1206 |
| 6. "Lost or shorted" | corrected |
| 7. Names of the 100 nF | answered |
| 8. Names of the test points | answered: the gates |
| 9. What the ways share | corrected |
| 10. Left from the old circuit | corrected |
| 11. Tables | partly open: point 9 above |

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
