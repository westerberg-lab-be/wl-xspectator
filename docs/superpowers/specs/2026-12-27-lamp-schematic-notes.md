# The lamp's schematic: what the drawing found in the circuit

**Status: 2026-12-28, for whoever keeps [the lamp's circuit](2026-12-27-lamp-circuit.md) (as at 3bb7598). WELFARE.** The board is `hardware/lamp-driver/`. Nothing here was repaired in the circuit's document.
Where the drawing could not go on without an answer it has one, marked "drawn". Voltages here are calculated with ideal parts, not simulated and not measured.

## Open

**1. R4 and R24 are 1.5 kΩ in the drawing, 1.3 kΩ in the document** (§2, §10; "2.6 kΩ" in §5 and §13). Changed on the word of the circuit's keeper after the review (its minor point 3); the number is CRCW25121K50FKEG, DigiKey 541-1.50KAFCT-ND, 13,381 in stock on 2026-12-28.
The 5 V rail with it is the keeper's simulation, not repeated here.

**2. C4 and R5 were "not for new designs" at DigiKey.** Same values, size and ratings, current types: C4 is Murata GCM1885C1H101JA16D (490-4767-1-ND), R5 is Vishay CRCW120610K0FKEA (541-10.0KFCT-ND). The document names neither number, so nothing in it changes.

**3. The housing and LG: H1 is drawn, and the document does not have it yet.** On the word of the circuit's keeper, PROPOSED until the lab owner has seen it: LG meets the housing at H1 only, by one M3 screw; H2 to H4 are bare; the lamp is mounted insulated from the rig.
Not said there, and needed: how many other holes (three are drawn, a guess); what the insulation test measures with and what passes; and whether the 24 V lead's metal shell or shield, which sits on J7 and so on the housing, joins it to the eye box as a second way.

**4. The fault table** is not of this circuit yet; §3, §4 and §5 still have "being simulated".

## The third set, on the circuit as at 75fb0c3

| Point | Now |
|---|---|
| 1. The test at fitting does not find R90 left in | answered: REF is read in steps 1 to 3, as drawn |
| 2. R290 when only row 1 has marks | answered: out, as drawn |
| 3. Two lost resistors light a wrong mark | answered: §4, with the reading that finds each |
| 4. 20 mm from a plug in the wall | answered: counted from J8; the page "Input" and the README say so |
| 5. to 7. §2's diagram, JP2's pins, the meter | answered |
| 8. L1's voltage | answered: not stated by its maker |
| 9. The fault table | open: point 4 above |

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
| 11. Tables | partly open: point 4 above |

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
