# The lamp's schematic: what the drawing found in the circuit

**Status: 2026-12-27, for whoever keeps [the lamp's circuit](2026-12-27-lamp-circuit.md) (as at 314503d). WELFARE.** The board is `hardware/lamp-driver/`. Nothing here was repaired in the
circuit's document. Where the drawing could not go on without an answer it has one, marked "drawn", and each such part says so in `parts.csv`. Voltages are from a simulation with
simplified models (`tools/simulate_lamp.py`) or calculated, as said; none is measured.

## Faults

**1. The 5 V rail is too weak for the checks. A check must not be fitted before this is solved.** R4 (2.2 kΩ) feeds 5 V from the store. With the lamp lit steadily and two rows in, the store falls to
11.05 V and R4 gives 2.8 mA. Simulated, lamp on, mean over 0.55 to 0.60 s, typical LEDs; the simulation holds the check of row 1 only:

| Rows lit | no check | comparison, row 1 | marks, row 1 | both, row 1 |
|---|---|---|---|---|
| 1 | 5.12 V | 5.12 V | 5.12 V | **4.36 V** |
| 2 | 5.12 V | **4.15 V** | **4.43 V** | **3.20 V** |

U2 and U202 need 4.5 V (TI's sheet), so below that nothing is promised, and with it neither the row's current nor a check's word. The parts for row 2 add to it: calculated, about 3.3 V with
the marks of two rows, about 2.8 V with the comparison of two rows, less with both. One row with one check still holds 5 V, calculated with nearly no margin for the comparison. Without a check the board is sound here.
Ways out, for the circuit to choose: pull-ups of 100 kΩ and sum resistors of 1 MΩ in place of 10 and 100 kΩ (they take 0.5 mA for each output that is low), a smaller R4 with its heat, or a regulator.

**2. "Every part stands 36 V" is not true of four kinds.** U4 stands 7 V and hangs on the 5 V rail; U3 makes that rail; the gates of Q1 and Q201 stand 16 V; R19 stands about 3 V steadily (5 W). If U3 opens,
the rail climbs toward the store's voltage and U4 is over its limit; what the lamp does then belongs in the fault table.

## Gaps, and what was drawn

**3. CT of U4 is not mentioned.** For 300 ms its sheet (p. 3) asks for 40 to 200 kΩ to its supply; open gives 20 ms. Drawn: R20, 100 kΩ.

**4. Two checks need two answers.** The document has one summing amplifier, U6 (it is U202B), for either check. With both drawn, each needs its own, or a link of one would leave a half of the other joined. Drawn: U202B
answers for the marks; U8 with R75, R76, R78 and C10, copies of R70, R71, R72 and C8, answers for the comparison. The two stand one behind the other: JP1 passes 5 V or the marks' answer on, JP3 passes that or the
comparison's answer to MR. The comparison's level hangs on what JP1 passes, so it cannot say "good" when the marks say "bad". That rests on U8 seeing its sum, some 25 to 100 mV with all outputs low (ASSUMED), above
a level of 0 V, against an offset of a few mV. R73 pulls MR down, so a missing shunt means dark.

**5. Without a check, U202B's inputs would float.** Drawn: R70, R71 and R73 always fitted, and R74, 4.7 MΩ from 5 V to the sum, so that it rests at "bad". U202 is therefore needed even without row 2.

**6. How one link switches row 2's driver and its checks is not said.** Drawn: JP2 makes V5_2, which feeds row 2's pull-ups and its marks' source (R280), and opens Q202 (2N7002, with R301 to R303), which passes REF to row 2's
driver. Without it REF2 is at ground, but the amplifier's own error remains: R214 adds 14 mV at its other input, which holds the row off.

**7. The marks of two rows.** "One TLV1704AIPWR serves two rows" does not say whether the window's resistors do. Drawn: R84 to R86 once, all else twice (+ 200). R91 to R93 and R291 to R293, 0 Ω, join the sockets' pins 3
and 4 in series and are fitted with the marks only: otherwise the memory chips would hang on each other with no check there.

**8. Values that stand only in the simulation:** R50 to R53, R60 to R63, R70 to R73, C8, R87 to R90. Taken from there.

## For the circuit to weigh, not drawn

**9. A lost pull-up or sum resistor silences its comparator without a sign,** in both checks. It has to be found by the test at fitting (a wrong unit or mark in each place), or by parts made double.

**10. Supply capacitors.** TI's sheets ask for 100 nF at each chip. The board has only C3 on 5 V, and U5, U205 and U7 hang on the store, where §5 wants no ceramic. One 100 nF on 5 V at each of U2, U202, U4 and U8 costs nothing in safety.

**11. The units' sockets have no clamp** against static electricity.

**12. R41 and R241 take 0.5 W** with 28.3 V and two units shorted (calculated), 0.13 W usually: drawn in 2512, 1 W. R5 and R6 are 1206.

**13. Names.** §8a calls two taps "T1" and "T2", which are the trigger's nodes in §2: here LB11, LB12 (row 2: LB21, LB22). KiCad wants a number at a name's end: U1A, U1B, R1A, R1B are U11, U12, R21, R22.
