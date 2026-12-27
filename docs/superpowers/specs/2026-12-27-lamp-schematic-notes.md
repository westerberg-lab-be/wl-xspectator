# The lamp's schematic: what the drawing found in the circuit

**Status: 2026-12-28, for whoever keeps [the lamp's circuit](2026-12-27-lamp-circuit.md) (as at f6a660b). WELFARE.** The board is `hardware/lamp-driver/`. Nothing here was repaired in the circuit's document.
Where the drawing could not go on without an answer it has one, marked "drawn". Voltages here are calculated with ideal parts, not simulated and not measured.

## Open: faults

**1. With JP2 open, V52 floats, and a pinched lead can feed it through row 2's marks.** §5a's own case, an LED lead of row 2 (up to about 26 V) touching pin 4 of a socket: R282 lifts the node of R280 and R281 to about
18.5 V, and R280 feeds V52 from there. U3 and U9 are on the other side of JP2, and D207 and D208 lead to V52 itself, so nothing holds it: about 12 V, over the 7 V that U207 and U208 stand. U202 has a supply then,
with REF still at its input. As long as U207 and U208 live they see the pinch and pull the whole lamp dark, but beyond their limit that cannot be counted on, and once they are dead **the row that is "off" can light, unchecked.**
§13, 6 ("without supply U202 cannot lift the gate") does not hold there. Limit 2 still bounds the average light. It takes row 2's marks fitted, its units plugged in and JP2 parked.
Ways out, for the circuit to choose: a link of three pins that ties V52 to ground when row 2 is off, or a clamp on V52. Not drawn.

**2. A half-fitted set of marks can light unchecked, and nothing shows it.** U7 and U8 both missing with all else fitted; or JP2 on with the marks of one row only. A single missing part is safe, but U7, R83 or R85 silences the first way
and U8, R94 or R96 the second without a sign. In the README's table; drawn: a box to tick on the silkscreen. A cure in the circuit would be a line that has to be pulled by fitted marks.

**3. D7, D8, D207 and D208 have no type** in §8b and §10. Drawn: MMSD4148T1G, as D4. Its leakage flows through 100 kΩ into the marks' reading (200 nA would be 20 mV, of 38 mV used from 48) and is not in §8b's sum.

**4. The yearly test of §8b does not find every dead way.** With R85 (or R96) open, the upper test point sits at 5 V and the lower at 0 V, and the touches still make the lamp dark, so the test passes with that way dead. Written on the pages "Marks":
measure the four points first (0.58 and 0.45 V). An open R83 or R94 leaves the comparators' input free; the touches pass there too. The diode's leakage should then pull that input up, which is dark, but nobody has shown it.

**5. In a pinch R81 and R281 take about 0.13 to 0.15 W for as long as it lasts,** over the 0.1 W of an 0603; R82 and R282 about 0.07 W. §5a counts 0.2 ms only. 1206 would do. Drawn as 0603.

**6. "With any one of the four lost or shorted the rail stays" (§13, 2) is true of half the cases:** R4 or R24 shorted, U3 or U9 open. With R4 or R24 open, or U3 or U9 shorted, there is no 5 V and the lamp is dark, which is the safe side, but not what is written.

## Open: gaps in the text

**7. The 100 nF at the chips have no names, and "from 5 V" is not right for row 2's:** U202, U207 and U208 hang on V52. Drawn: C12 at U2, C13 at U4, C14 at U7, C15 at U8; C212 at U202, C214 at U207, C215 at U208, from V52. Those at the marks' chips are fitted with the marks.

**8. The test points of §8b have no names:** drawn as TP25 to TP28 (row 1) and TP29 to TP32 (row 2), always there.

**9. The two ways share more than "the marks and the 5 V" (§8b):** also R80, R81, R82 and R91 to R93. Any of them open makes the lamp dark, so this is a matter of words.

**10. Left from the old circuit:** §5 "behind 2.2 kΩ (C3)", now 2.6 kΩ; §3 "The comparison's current flows whenever"; §1 "two checks in hardware". §10 has `@R4PN@` and `@R4ST@`: DigiKey's number for R4 and R24 is 541-1.30KAFCT-ND, read on its page.

**11. The fault table and the times are still "being simulated"** (§3, §4, §5, §8b), those of the marks' own parts too.

## The notes of 2026-12-27, on the circuit as at 314503d

| Point | Now |
|---|---|
| 1. 5 V too weak for the checks | answered: fed from N2 by R4 and R24. The document's simulation says so; not repeated here |
| 2. Parts that do not stand 36 V | answered: U9 and R24, and §10. The words: point 6 above |
| 3. CT of U4 | answered: R20 |
| 4. Two checks, two answers | answered: the comparison is off the board |
| 5. U202B floating | answered: a follower with its input at ground |
| 6. One link for row 2 | answered; **a new fault with JP2 open: point 1 above** |
| 7. The marks of two rows | answered: a window for each way of each row |
| 8. Values only in the simulation | answered; the diodes are new: point 3 above |
| 9. A lost part silences a check | **partly open:** two ways now, and one lost part no longer lights a wrong mark. A dead way beside a working one still does not show: points 2 and 4 above |
| 10. Supply capacitors | answered; names and rail: point 7 above |
| 11. No clamp at the units' sockets | answered: accepted, §5a |
| 12. R41 and R241 | gone |
| 13. Names | answered. U1A, U1B, R1A, R1B are U11, U12, R21, R22 in the drawing: KiCad wants a number at a name's end |
