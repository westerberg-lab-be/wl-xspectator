# The behavior lamp's two limits, simulated: tables

**NOT COMPLETE, 2026-12-28: housing, strands, common causes and all other sections are still running.** Written by `tools/simulate_lamp.py`, only its section of single faults: two rows as of ec55c24, one row as of f888f82. **A simulation with simplified models, not a measurement.**

Set values: limit 1 0.92 A, R1A and R1B 3.3 ohm each (limit 2 0.758 A), R2 and R202 8.2 ohm, R3 and R203 0.33 ohm, R11 14.3 kohm, C2 1000 uF; Thorlabs M940L3, 3 in series. L1 10 uH, R19 2 ohm, C1 330 uF, R4 and R24 1.5 kohm; the marks' edges by 13.3 and 9.76 kohm.

**No single fault passes 90 W/m2 in this simulation, with two rows (155 faults) or one (49). The worst: the eye lamp at its own fault, this lamp in order, 85.8 W/m2.**

## 2. One fault at a time

Two rows, the corner that gives the most light: 25.2 V, both limits at their highest, units of the lowest forward voltage. Light at 60 cm, read in the LEDs themselves. "Flash": 1 ms of 10. "Steady": the trigger held on. The larger of the two averages (the last 40 ms, and the first second after the fault) is counted. The heat of R4 and R24 is counted 15 % too high in this run.

| Fault | Light, W/m2 | 90 is reached at, cm | of it eye lamp + behavior lamps | with the eye lamp at its own fault too (71.4; TWO faults) | at the current's peak (90 is for the average) | Flash: average, A | peak in a row, A | above the level for, ms | Steady: average, A | peak in a row, A | above the level for, ms | Limit 1, W | Housing, C | Parts stand it |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| the eye lamp at its own fault, this lamp in order | 85.8 | 53 | 71.4 + 14.4 | - | 107 | 0.196 | 0.99 | never above | 0.795 | 0.99 | 31 | 0.1 | 51 | yes |
| ND onto LA2 | 82.5 | 50 | 65.0 + 17.5 | 88.9 | 190 | 0.196 | 0.99 | never above | 0.978 | 6.65 | 34 | 14.8 | 35 | unit gets 6.6 A of 1 |
| ND onto LA1 | 82.5 | 50 | 65.0 + 17.5 | 88.9 | 191 | 0.196 | 0.99 | never above | 0.978 | 6.66 | 34 | 14.8 | 35 | unit gets 6.7 A of 1 |
| N2 onto LA2 | 82.5 | 50 | 65.0 + 17.5 | 88.9 | 334 | 0.196 | 0.99 | never above | 0.978 | 14.68 | 34 | 12.9 | 36 | unit gets 14.7 A of 1 |
| N2 onto LA1 | 82.5 | 50 | 65.0 + 17.5 | 88.9 | 334 | 0.196 | 0.99 | never above | 0.978 | 14.68 | 34 | 12.9 | 36 | unit gets 14.7 A of 1 |
| N1 onto LA1 | 82.5 | 50 | 65.0 + 17.5 | 88.9 | 174 | 0.196 | 1.00 | never above | 0.978 | 5.72 | 34 | 15.2 | 35 | unit gets 1.0 A of 1, unit gets 5.7 A of 1 |
| N1 onto LA2 | 82.5 | 50 | 65.0 + 17.5 | 88.9 | 174 | 0.196 | 1.00 | never above | 0.978 | 5.72 | 34 | 15.2 | 35 | unit gets 1.0 A of 1, unit gets 5.7 A of 1 |
| P1 onto LA2 | 82.5 | 50 | 65.0 + 17.5 | 88.9 | 175 | 0.196 | 1.00 | never above | 0.978 | 5.77 | 34 | 15.2 | 35 | unit gets 1.0 A of 1, unit gets 5.8 A of 1 |
| P1 onto LA1 | 82.5 | 50 | 65.0 + 17.5 | 88.9 | 175 | 0.196 | 1.00 | never above | 0.978 | 5.77 | 34 | 15.2 | 35 | unit gets 1.0 A of 1, unit gets 5.8 A of 1 |
| P1 onto VC | 82.5 | 50 | 65.0 + 17.5 | 88.9 | 100 | 0.196 | 0.99 | never above | 0.979 | 0.63 | 26 | 13.2 | 35 | yes |
| N1 onto VC | 82.5 | 50 | 65.0 + 17.5 | 88.9 | 100 | 0.196 | 0.99 | never above | 0.979 | 0.63 | 26 | 13.1 | 35 | yes |
| ND onto VC | 82.4 | 50 | 65.0 + 17.4 | 88.8 | 100 | 0.196 | 0.99 | never above | 0.977 | 0.67 | 25 | 12.6 | 37 | yes |
| limit 2 bypassed as a whole (24 V behind D1 to the store) | 82.4 | 50 | 65.0 + 17.4 | 88.8 | 100 | 0.196 | 0.99 | never above | 0.977 | 0.71 | 24 | 10.7 | 40 | yes |
| U1A in to adj | 82.4 | 50 | 65.0 + 17.4 | 88.8 | 100 | 0.196 | 0.99 | never above | 0.977 | 0.71 | 24 | 10.7 | 40 | yes |
| U1A adj to out | 82.4 | 50 | 65.0 + 17.4 | 88.8 | 100 | 0.196 | 0.99 | never above | 0.976 | 0.64 | 24 | 8.8 | 40 | yes |
| R1A short | 82.4 | 50 | 65.0 + 17.4 | 88.8 | 100 | 0.196 | 0.99 | never above | 0.976 | 0.64 | 24 | 8.8 | 43 | yes |
| U1A in to out | 82.4 | 50 | 65.0 + 17.4 | 88.8 | 100 | 0.196 | 0.99 | never above | 0.976 | 0.61 | 23 | 8.4 | 43 | yes |
| U1A adj open | 82.4 | 50 | 65.0 + 17.4 | 88.8 | 100 | 0.196 | 0.99 | never above | 0.975 | 0.58 | 23 | 7.1 | 45 | yes |
| trigger line shorted to 24 V (25.2) | 79.4 | 45 | 65.0 + 14.4 | 85.8 | 100 | 0.795 | 0.99 | 31 | 0.795 | 0.40 | never above | 0.1 | 51 | yes |
| trigger line stuck high, 5 V | 79.4 | 45 | 65.0 + 14.4 | 85.8 | 100 | 0.795 | 0.99 | 31 | 0.795 | 0.40 | never above | 0.1 | 51 | yes |
| U2A output stuck high | 79.4 | 45 | 65.0 + 14.4 | 85.8 | 100 | 0.795 | 0.99 | 32 | 0.795 | 0.40 | never above | 0.1 | 51 | yes |
| R9 short | 79.4 | 45 | 65.0 + 14.4 | 85.8 | 100 | 0.795 | 0.99 | 32 | 0.795 | 0.40 | never above | 0.1 | 51 | yes |
| R8 open | 79.4 | 45 | 65.0 + 14.4 | 85.8 | 100 | 0.795 | 0.99 | 32 | 0.795 | 0.40 | never above | 0.1 | 51 | yes |
| R7 open | 79.4 | 45 | 65.0 + 14.4 | 85.8 | 100 | 0.795 | 0.99 | 32 | 0.795 | 0.40 | never above | 0.1 | 51 | yes |
| tab of Q201 on the housing (ground) | 79.3 | 45 | 65.0 + 14.3 | 85.7 | 113 | 0.795 | 1.79 | 40 | 0.795 | 0.41 | never above | 0.1 | 51 | unit gets 1.8 A of 1 |
| row 1: lower lead to ground (driver always on) | 79.3 | 45 | 65.0 + 14.3 | 85.7 | 113 | 0.795 | 1.79 | 40 | 0.795 | 0.41 | never above | 0.1 | 51 | unit gets 1.8 A of 1 |
| Q1 d to s | 79.3 | 45 | 65.0 + 14.3 | 85.7 | 112 | 0.795 | 1.73 | 41 | 0.795 | 0.40 | never above | 0.1 | 51 | unit gets 1.7 A of 1 |
| U2B output stuck high | 79.3 | 45 | 65.0 + 14.3 | 85.7 | 112 | 0.795 | 1.72 | 41 | 0.795 | 0.40 | never above | 0.1 | 51 | unit gets 1.7 A of 1 |
| U2 pins 5-6 (inputs B) | 79.3 | 45 | 65.0 + 14.3 | 85.7 | 112 | 0.795 | 1.71 | 41 | 0.795 | 0.40 | never above | 0.1 | 51 | unit gets 1.7 A of 1 |
| U2 pins 7-8 (output B, 5 V) | 79.3 | 45 | 65.0 + 14.3 | 85.7 | 103 | 0.795 | 1.72 | 42 | 0.795 | 0.40 | never above | 0.1 | 51 | unit gets 1.7 A of 1 |
| Q1 d to g | 79.3 | 45 | 65.0 + 14.3 | 85.7 | 108 | 0.794 | 1.51 | 40 | 0.795 | 0.49 | never above | 0.1 | 51 | unit gets 1.5 A of 1 |
| row 1 plugged in live | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 100 | 0.196 | 0.99 | never above | 0.795 | 0.80 | 24 | 0.1 | 51 | yes |
| R2 short | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 121 | 0.196 | 1.04 | never above | 0.795 | 2.76 | 16 | 0.1 | 51 | unit gets 1.0 A of 1, unit gets 2.8 A of 1 |
| R5 open | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 100 | 0.196 | 0.99 | never above | 0.796 | 0.40 | never above | 0.1 | 51 | yes |
| R3 short | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 114 | 0.322 | 1.78 | never above | 0.795 | 0.41 | never above | 0.1 | 51 | unit gets 1.8 A of 1 |
| R16 open | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 100 | 0.196 | 0.99 | never above | 0.795 | 0.40 | never above | 0.1 | 51 | yes |
| R15 short | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 111 | 0.196 | 1.59 | never above | 0.795 | 0.40 | never above | 0.1 | 51 | unit gets 1.6 A of 1 |
| R4 short | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 100 | 0.196 | 0.99 | never above | 0.795 | 0.40 | never above | 0.1 | 51 | yes |
| R24 short | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 100 | 0.196 | 0.99 | never above | 0.795 | 0.40 | never above | 0.1 | 51 | yes |
| R14 open | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 101 | 0.210 | 1.04 | never above | 0.795 | 0.40 | never above | 0.1 | 51 | unit gets 1.0 A of 1 |
| U3 open | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 100 | 0.196 | 0.99 | never above | 0.795 | 0.40 | never above | 0.1 | 51 | yes |
| U9 open | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 100 | 0.196 | 0.99 | never above | 0.795 | 0.40 | never above | 0.1 | 51 | yes |
| D1 short | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 100 | 0.196 | 0.99 | never above | 0.795 | 0.40 | never above | 0.1 | 51 | yes |
| limit 1 shorted (nothing limits in the box) | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 100 | 0.196 | 0.99 | never above | 0.795 | 0.40 | never above | 0.0 | 51 | yes |
| F1 short | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 100 | 0.196 | 0.99 | never above | 0.795 | 0.40 | never above | 0.1 | 51 | yes |
| U4 output open | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 100 | 0.196 | 0.99 | never above | 0.795 | 0.40 | never above | 0.1 | 51 | yes |
| C4 open | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 100 | 0.196 | 0.99 | never above | 0.795 | 0.40 | never above | 0.1 | 51 | yes |
| R10 open | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 100 | 0.196 | 0.99 | never above | 0.795 | 0.40 | never above | 0.1 | 51 | yes |
| R6 short | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 100 | 0.197 | 0.99 | never above | 0.795 | 0.40 | never above | 0.1 | 51 | yes |
| C5 open | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 113 | 0.196 | 1.73 | never above | 0.795 | 0.40 | never above | 0.1 | 51 | unit gets 1.7 A of 1 |
| C7 open | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 100 | 0.196 | 1.00 | never above | 0.795 | 0.40 | never above | 0.1 | 51 | yes |
| D4 short | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 100 | 0.196 | 0.99 | never above | 0.795 | 0.40 | never above | 0.1 | 51 | yes |
| D3 open | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 100 | 0.196 | 0.99 | never above | 0.795 | 0.40 | never above | 0.1 | 51 | yes |
| D2 open | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 100 | 0.196 | 0.99 | never above | 0.795 | 0.40 | never above | 0.1 | 51 | yes |
| L1 short | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 100 | 0.196 | 0.99 | never above | 0.795 | 0.40 | never above | 0.1 | 51 | yes |
| R90 short | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 100 | 0.196 | 0.99 | never above | 0.795 | 0.40 | never above | 0.1 | 51 | yes |
| C3 open | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 100 | 0.196 | 0.99 | never above | 0.795 | 0.40 | never above | 0.1 | 51 | yes |
| C6 open | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 100 | 0.196 | 0.99 | never above | 0.795 | 0.40 | never above | 0.1 | 51 | yes |
| R18 open | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 100 | 0.196 | 0.99 | never above | 0.795 | 0.40 | never above | 0.1 | 51 | yes |
| C1 open | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 100 | 0.196 | 0.99 | never above | 0.795 | 0.40 | never above | 0.1 | 51 | yes |
| R17 short | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 100 | 0.196 | 0.99 | never above | 0.795 | 0.40 | never above | 0.1 | 51 | yes |
| R10 short | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 100 | -0.000 | 0.00 | never above | 0.795 | 0.40 | never above | 0.1 | 51 | yes |
| R19 short | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 100 | 0.196 | 0.99 | never above | 0.795 | 0.40 | never above | 0.1 | 51 | yes |
| R12 open | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 113 | 0.324 | 1.72 | never above | 0.795 | 0.40 | never above | 0.1 | 51 | unit gets 1.7 A of 1 |
| R13 short | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 113 | 0.208 | 1.72 | never above | 0.795 | 0.40 | never above | 0.1 | 51 | unit gets 1.7 A of 1 |
| C2 open | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 103 | 0.085 | 1.08 | never above | 0.795 | 0.40 | never above | 0.1 | 51 | unit gets 1.1 A of 1 |
| R11 short | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 108 | 0.235 | 1.72 | never above | 0.795 | 0.40 | never above | 0.1 | 51 | unit gets 1.7 A of 1 |
| Q1 g open | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 100 | 0.098 | 0.99 | never above | 0.795 | 0.40 | never above | 0.1 | 51 | yes |
| row 1: a 24 V light wired across the row by hand (as 24 ohm, ASSUMED) | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 95 | 0.168 | 0.99 | never above | 0.795 | 0.45 | never above | 0.1 | 51 | yes |
| R3 open | 79.1 | 45 | 65.0 + 14.1 | 85.5 | 100 | 0.098 | 0.99 | never above | 0.795 | 0.79 | never above | 0.1 | 556 | Q1 1182 C, Q1 745 C, Q201 380 C, Q201 559 C, R3 77.2 W, R3 77.3 W, U1A 395 C, U1A 557 C, U1B 395 C, U1B 557 C |
| U2 pins 6-7 (input B-, output B) | 79.1 | 45 | 65.0 + 14.1 | 85.5 | 100 | 0.098 | 0.99 | never above | 0.795 | 0.79 | never above | 0.1 | 51 | yes |
| C5 short | 79.1 | 45 | 65.0 + 14.1 | 85.5 | 100 | 0.098 | 0.99 | never above | 0.795 | 0.79 | never above | 0.1 | 51 | yes |
| Q1 s open | 79.1 | 45 | 65.0 + 14.1 | 85.5 | 100 | 0.098 | 0.99 | never above | 0.795 | 0.79 | never above | 0.1 | 51 | yes |
| R12 short | 79.1 | 45 | 65.0 + 14.1 | 85.5 | 100 | 0.098 | 0.99 | never above | 0.795 | 0.79 | never above | 0.1 | 51 | yes |
| C7 short | 79.1 | 45 | 65.0 + 14.1 | 85.5 | 100 | 0.098 | 0.99 | never above | 0.795 | 0.79 | never above | 0.1 | 51 | yes |
| R90 open | 79.1 | 45 | 65.0 + 14.1 | 85.5 | 100 | 0.098 | 0.99 | never above | 0.795 | 0.79 | never above | 0.1 | 51 | yes |
| R11 open | 79.1 | 45 | 65.0 + 14.1 | 85.5 | 100 | 0.098 | 0.99 | never above | 0.795 | 0.79 | never above | 0.1 | 51 | yes |
| R2 open | 79.1 | 45 | 65.0 + 14.1 | 85.5 | 100 | 0.098 | 0.99 | never above | 0.795 | 0.79 | never above | 0.1 | 51 | yes |
| Q1 d open | 79.1 | 45 | 65.0 + 14.1 | 85.5 | 100 | 0.098 | 0.99 | never above | 0.795 | 0.79 | never above | 0.1 | 51 | yes |
| R15 open | 79.1 | 45 | 65.0 + 14.1 | 85.5 | 100 | 0.098 | 0.99 | never above | 0.795 | 0.79 | never above | 0.1 | 51 | yes |
| R13 open | 79.1 | 45 | 65.0 + 14.1 | 85.5 | 100 | 0.098 | 0.99 | never above | 0.795 | 0.79 | never above | 0.1 | 51 | yes |
| R14 short | 79.1 | 45 | 65.0 + 14.1 | 85.5 | 100 | 0.094 | 0.96 | never above | 0.795 | 0.79 | never above | 0.1 | 51 | yes |
| row 1 unplugged | 79.1 | 45 | 65.0 + 14.1 | 85.5 | 100 | 0.098 | 0.99 | never above | 0.795 | 0.79 | never above | 0.1 | 51 | yes |
| row 1: a Basler light plugged in (its pin 2 is empty) | 79.1 | 45 | 65.0 + 14.1 | 85.5 | 100 | 0.098 | 0.99 | never above | 0.795 | 0.79 | never above | 0.1 | 51 | yes |
| N1 onto LB11 | 77.4 | 42 | 65.0 + 12.4 | 83.8 | 153 | 0.164 | 1.01 | never above | 0.689 | 6.80 | 14 | 14.5 | 38 | unit gets 1.0 A of 1, unit gets 6.8 A of 1 |
| P1 onto LB11 | 77.4 | 42 | 65.0 + 12.4 | 83.8 | 154 | 0.164 | 1.00 | never above | 0.689 | 6.87 | 14 | 14.5 | 38 | unit gets 1.0 A of 1, unit gets 6.9 A of 1 |
| P1 onto LB21 | 77.4 | 42 | 65.0 + 12.4 | 83.8 | 154 | 0.164 | 1.03 | never above | 0.689 | 6.87 | 14 | 14.5 | 38 | unit gets 1.0 A of 1, unit gets 6.9 A of 1 |
| N1 onto LB21 | 77.4 | 42 | 65.0 + 12.4 | 83.8 | 153 | 0.164 | 1.01 | never above | 0.689 | 6.80 | 14 | 14.5 | 38 | unit gets 1.0 A of 1, unit gets 6.8 A of 1 |
| ND onto LB11 | 77.4 | 42 | 65.0 + 12.4 | 83.8 | 169 | 0.164 | 1.00 | never above | 0.689 | 8.15 | 14 | 14.3 | 37 | unit gets 8.1 A of 1 |
| ND onto LB21 | 77.4 | 42 | 65.0 + 12.4 | 83.8 | 169 | 0.164 | 1.00 | never above | 0.689 | 8.15 | 14 | 14.3 | 37 | unit gets 8.1 A of 1 |
| N2 onto LB11 | 77.4 | 42 | 65.0 + 12.4 | 83.8 | 318 | 0.164 | 0.99 | never above | 0.689 | 20.62 | 14 | 12.6 | 40 | unit gets 20.6 A of 1 |
| N2 onto LB21 | 77.4 | 42 | 65.0 + 12.4 | 83.8 | 318 | 0.164 | 0.99 | never above | 0.689 | 20.62 | 14 | 12.6 | 40 | unit gets 20.6 A of 1 |
| U2 pins 1-2 (output A, input A-) | 76.4 | 41 | 65.0 + 11.4 | 82.8 | 100 | 0.063 | 0.34 | never above | 0.641 | 0.40 | never above | 0.1 | 47 | yes |
| row 1: one unit shorted | 76.1 | 40 | 65.0 + 11.1 | 82.5 | 100 | 0.164 | 0.99 | never above | 0.621 | 0.66 | never above | 0.1 | 53 | yes |
| Q1 g to s | 75.1 | 38 | 65.0 + 10.1 | 81.5 | 100 | 0.063 | 0.88 | never above | 0.568 | 0.57 | never above | 0.1 | 45 | yes |
| R16 short | 75.1 | 38 | 65.0 + 10.1 | 81.5 | 100 | 0.063 | 0.88 | never above | 0.567 | 0.57 | never above | 0.1 | 45 | yes |
| U2 pins 2-3 (inputs A) | 74.4 | 37 | 65.0 + 9.4 | 80.8 | 100 | -0.000 | 0.00 | never above | 0.494 | 0.40 | never above | 0.1 | 46 | yes |
| U2B output stuck low | 74.1 | 36 | 65.0 + 9.1 | 80.5 | 100 | 0.056 | 0.84 | never above | 0.509 | 0.51 | never above | 0.0 | 44 | yes |
| N1 onto LB12 | 72.3 | 32 | 65.0 + 7.3 | 78.7 | 120 | 0.131 | 1.00 | never above | 0.401 | 7.92 | never above | 14.5 | 41 | unit gets 1.0 A of 1, unit gets 7.9 A of 1 |
| N1 onto LB22 | 72.3 | 32 | 65.0 + 7.3 | 78.7 | 120 | 0.131 | 1.00 | never above | 0.401 | 7.92 | never above | 14.5 | 41 | unit gets 1.0 A of 1, unit gets 7.9 A of 1 |
| P1 onto LB12 | 72.3 | 32 | 65.0 + 7.3 | 78.7 | 120 | 0.131 | 1.01 | never above | 0.401 | 7.99 | never above | 14.5 | 41 | unit gets 1.0 A of 1, unit gets 8.0 A of 1 |
| P1 onto LB22 | 72.3 | 32 | 65.0 + 7.3 | 78.7 | 120 | 0.131 | 1.01 | never above | 0.401 | 7.99 | never above | 14.5 | 41 | unit gets 1.0 A of 1, unit gets 8.0 A of 1 |
| ND onto LB22 | 72.2 | 32 | 65.0 + 7.2 | 78.6 | 128 | 0.131 | 2.06 | never above | 0.401 | 9.50 | never above | 14.3 | 40 | unit gets 2.1 A of 1, unit gets 9.5 A of 1 |
| ND onto LB12 | 72.2 | 32 | 65.0 + 7.2 | 78.6 | 128 | 0.131 | 2.06 | never above | 0.401 | 9.50 | never above | 14.3 | 40 | unit gets 2.1 A of 1, unit gets 9.5 A of 1 |
| N2 onto LB12 | 72.2 | 32 | 65.0 + 7.2 | 78.6 | 249 | 0.131 | 0.99 | never above | 0.401 | 29.66 | never above | 12.6 | 43 | unit gets 29.7 A of 1 |
| N2 onto LB22 | 72.2 | 32 | 65.0 + 7.2 | 78.6 | 249 | 0.131 | 0.99 | never above | 0.401 | 29.66 | never above | 12.6 | 43 | unit gets 29.7 A of 1 |
| U1A out open | 72.1 | 32 | 65.0 + 7.1 | 78.5 | 100 | 0.196 | 0.99 | never above | 0.397 | 0.40 | 25 | 0.0 | 41 | yes |
| R1A open | 72.1 | 32 | 65.0 + 7.1 | 78.5 | 100 | 0.196 | 0.99 | never above | 0.397 | 0.40 | 25 | 0.0 | 41 | yes |
| U1A in open | 72.1 | 32 | 65.0 + 7.1 | 78.5 | 100 | 0.196 | 0.99 | never above | 0.397 | 0.40 | 25 | 0.0 | 41 | yes |
| row 1: two units shorted | 71.5 | 31 | 65.0 + 6.5 | 77.9 | 100 | 0.131 | 0.99 | never above | 0.362 | 0.94 | never above | 0.1 | 56 | yes |
| row 1: ground after the first unit | 71.3 | 30 | 65.0 + 6.3 | 77.7 | 100 | 0.281 | 2.43 | never above | 0.353 | 1.15 | never above | 0.1 | 57 | unit gets 1.1 A of 1, unit gets 2.4 A of 1 |
| P1 onto LD1 | 68.8 | 23 | 65.0 + 3.8 | 75.2 | 100 | 0.098 | 1.00 | never above | 0.210 | 0.52 | never above | 13.1 | 49 | unit gets 1.0 A of 1 |
| P1 onto LD2 | 68.8 | 23 | 65.0 + 3.8 | 75.2 | 100 | 0.098 | 1.00 | never above | 0.210 | 0.52 | never above | 13.1 | 49 | unit gets 1.0 A of 1 |
| N1 onto LD2 | 68.8 | 23 | 65.0 + 3.8 | 75.2 | 100 | 0.098 | 1.00 | never above | 0.210 | 0.52 | never above | 13.1 | 49 | unit gets 1.0 A of 1 |
| N1 onto LD1 | 68.8 | 23 | 65.0 + 3.8 | 75.2 | 100 | 0.098 | 1.00 | never above | 0.210 | 0.52 | never above | 13.1 | 49 | unit gets 1.0 A of 1 |
| ND onto LD2 | 68.7 | 23 | 65.0 + 3.7 | 75.1 | 100 | 0.098 | 1.00 | never above | 0.205 | 0.52 | never above | 13.1 | 48 | unit gets 1.0 A of 1 |
| ND onto LD1 | 68.7 | 23 | 65.0 + 3.7 | 75.1 | 100 | 0.098 | 1.00 | never above | 0.205 | 0.52 | never above | 13.1 | 48 | unit gets 1.0 A of 1 |
| N2 onto LD1 | 67.1 | 17 | 65.0 + 2.1 | 73.5 | 100 | 0.098 | 0.99 | never above | 0.113 | 0.51 | never above | 12.6 | 46 | yes |
| N2 onto LD2 | 67.1 | 17 | 65.0 + 2.1 | 73.5 | 100 | 0.098 | 0.99 | never above | 0.113 | 0.51 | never above | 12.6 | 46 | yes |
| row 1: output shorted, lead to lead | 66.8 | 16 | 65.0 + 1.8 | 73.2 | 100 | 0.098 | 0.99 | never above | 0.026 | 0.40 | never above | 0.1 | 59 | yes |
| R19 open | 65.7 | 10 | 65.0 + 0.7 | 72.1 | 102 | 0.023 | 1.04 | never above | 0.002 | 0.40 | never above | 0.0 | 269 | Q1 223 C, Q1 270 C, Q201 223 C, Q201 270 C, R19 127.5 W, R19 159.1 W, U1A 221 C, U1A 269 C, U1B 221 C, U1B 269 C, unit gets 1.0 A of 1 |
| L1 open | 65.7 | 10 | 65.0 + 0.7 | 72.1 | 102 | 0.023 | 1.04 | never above | 0.002 | 0.40 | never above | 0.0 | 269 | Q1 223 C, Q1 270 C, Q201 223 C, Q201 270 C, R19 127.5 W, R19 159.1 W, U1A 221 C, U1A 269 C, U1B 221 C, U1B 269 C, unit gets 1.0 A of 1 |
| D2 short | 65.7 | 10 | 65.0 + 0.7 | 72.1 | 102 | 0.023 | 1.04 | never above | 0.002 | 0.40 | never above | 24.3 | 19 | unit gets 1.0 A of 1 |
| F1 open | 65.7 | 10 | 65.0 + 0.7 | 72.1 | 102 | 0.023 | 1.04 | never above | 0.002 | 0.40 | never above | 0.0 | 30 | unit gets 1.0 A of 1 |
| D1 open | 65.7 | 10 | 65.0 + 0.7 | 72.1 | 102 | 0.023 | 1.04 | never above | 0.002 | 0.40 | never above | 0.0 | 30 | unit gets 1.0 A of 1 |
| row 1: upper lead to ground | 65.3 | 7 | 65.0 + 0.3 | 71.7 | 100 | 0.003 | 0.99 | never above | 0.015 | 0.40 | never above | 0.1 | 60 | yes |
| tab of R202, its lower end on the housing (ground) | 65.3 | 7 | 65.0 + 0.3 | 71.7 | 100 | 0.003 | 0.99 | never above | 0.015 | 0.40 | never above | 0.1 | 52 | yes |
| tab of R2, its lower end on the housing (ground) | 65.3 | 7 | 65.0 + 0.3 | 71.7 | 100 | 0.003 | 0.99 | never above | 0.015 | 0.40 | never above | 0.1 | 52 | yes |
| U2 without supply | 65.3 | 6 | 65.0 + 0.3 | 71.7 | 100 | 0.000 | 0.01 | never above | 0.015 | 0.40 | never above | 0.0 | 31 | yes |
| U2A output stuck low | 65.3 | 6 | 65.0 + 0.3 | 71.7 | 100 | 0.000 | 0.00 | never above | 0.014 | 0.40 | never above | 0.0 | 31 | yes |
| U4 without supply | 65.0 | 2 | 65.0 + 0.0 | 71.4 | 100 | -0.000 | 0.99 | never above | -0.000 | 0.40 | never above | 0.0 | 30 | yes |
| tab of U1A on the housing (ground) | 65.0 | 2 | 65.0 + 0.0 | 71.4 | 100 | 0.000 | 0.99 | never above | 0.000 | 0.40 | never above | 20.0 | 34 | yes |
| tab of U1B on the housing (ground) | 65.0 | 2 | 65.0 + 0.0 | 71.4 | 100 | 0.000 | 0.99 | never above | 0.000 | 0.40 | never above | 20.0 | 34 | yes |
| R4 open | 65.0 | 1 | 65.0 + 0.0 | 71.4 | 100 | -0.000 | 0.00 | never above | -0.000 | 0.40 | never above | 0.0 | 31 | yes |
| R24 open | 65.0 | 1 | 65.0 + 0.0 | 71.4 | 100 | -0.000 | 0.00 | never above | -0.000 | 0.40 | never above | 0.0 | 31 | yes |
| R17 open | 65.0 | 1 | 65.0 + 0.0 | 71.4 | 100 | -0.000 | 0.00 | never above | -0.000 | 0.40 | never above | 0.0 | 30 | yes |
| C1 short | 65.0 | 1 | 65.0 + 0.0 | 71.4 | 100 | -0.000 | 0.00 | never above | -0.000 | 0.40 | never above | 21.9 | 34 | yes |
| D4 open | 65.0 | 1 | 65.0 + 0.0 | 71.4 | 100 | -0.000 | 0.00 | never above | -0.000 | 0.40 | never above | 0.0 | 30 | yes |
| R6 open | 65.0 | 1 | 65.0 + 0.0 | 71.4 | 100 | -0.000 | 0.00 | never above | -0.000 | 0.40 | never above | 0.0 | 30 | yes |
| trigger line cut | 65.0 | 0 | 65.0 + 0.0 | 71.4 | 100 | -0.000 | 0.00 | never above | -0.000 | 0.40 | never above | 0.0 | 30 | yes |
| R18 short | 65.0 | 0 | 65.0 + 0.0 | 71.4 | 100 | -0.000 | 0.00 | never above | -0.000 | 0.40 | never above | 0.0 | 30 | yes |
| C6 short | 65.0 | 0 | 65.0 + 0.0 | 71.4 | 100 | -0.000 | 0.00 | never above | -0.000 | 0.40 | never above | 0.0 | 30 | yes |
| D3 short | 65.0 | 0 | 65.0 + 0.0 | 71.4 | 100 | -0.000 | 0.00 | never above | -0.000 | 0.40 | never above | 0.0 | 30 | yes |
| ground wire cut | 65.0 | 0 | 65.0 + 0.0 | 71.4 | 100 | -0.000 | 0.00 | never above | -0.000 | 0.40 | never above | 0.0 | 30 | yes |
| U2 pins 3-4 (input A+, ground) | 65.0 | 0 | 65.0 + 0.0 | 71.4 | 100 | -0.000 | 0.00 | never above | -0.000 | 0.40 | never above | 0.0 | 30 | yes |
| U4 output stuck low | 65.0 | 0 | 65.0 + 0.0 | 71.4 | 100 | -0.000 | 0.00 | never above | -0.000 | 0.40 | never above | 0.0 | 30 | yes |
| R7 short | 65.0 | 0 | 65.0 + 0.0 | 71.4 | 100 | -0.000 | 0.00 | never above | -0.000 | 0.40 | never above | 0.0 | 30 | yes |
| C4 short | 65.0 | 0 | 65.0 + 0.0 | 71.4 | 100 | -0.000 | 0.00 | never above | -0.000 | 0.40 | never above | 0.0 | 30 | yes |
| R9 open | 65.0 | 0 | 65.0 + 0.0 | 71.4 | 100 | -0.000 | 0.00 | never above | -0.000 | 0.40 | never above | 0.0 | 30 | yes |
| R8 short | 65.0 | 0 | 65.0 + 0.0 | 71.4 | 100 | -0.000 | 0.00 | never above | -0.000 | 0.40 | never above | 0.0 | 30 | yes |
| U3 short | 65.0 | 0 | 65.0 + 0.0 | 71.4 | 100 | -0.000 | 0.00 | never above | -0.000 | 0.40 | never above | 0.0 | 30 | yes |
| U9 short | 65.0 | 0 | 65.0 + 0.0 | 71.4 | 100 | -0.000 | 0.00 | never above | -0.000 | 0.40 | never above | 0.0 | 30 | yes |
| C3 short | 65.0 | 0 | 65.0 + 0.0 | 71.4 | 100 | -0.000 | 0.00 | never above | -0.000 | 0.40 | never above | 0.0 | 30 | yes |
| C2 short | 65.0 | 0 | 65.0 + 0.0 | 71.4 | 100 | -0.000 | 0.00 | never above | 0.000 | 0.40 | never above | 0.1 | 60 | yes |
| R5 short | 65.0 | 0 | 65.0 + 0.0 | 71.4 | 100 | -0.000 | 0.00 | never above | 0.000 | 0.40 | never above | 0.1 | 60 | yes |

### One row in the lamp

The faults that touch row 1 or both; the same corner. The worst: the eye lamp at its own fault, this lamp in order, 85.7 W/m2.

| Fault | Light, W/m2 | 90 is reached at, cm | of it eye lamp + behavior lamps | with the eye lamp at its own fault too (71.4; TWO faults) | at the current's peak (90 is for the average) | Flash: average, A | peak in a row, A | above the level for, ms | Steady: average, A | peak in a row, A | above the level for, ms | Limit 1, W | Housing, C | Parts stand it |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| the eye lamp at its own fault, this lamp in order | 85.7 | 53 | 71.4 + 14.3 | - | 89 | 0.098 | 0.99 | never above | 0.795 | 0.99 | 54 | 0.1 | 51 | yes |
| N1 onto LA1 | 82.6 | 50 | 65.0 + 17.6 | 89.0 | 172 | 0.098 | 1.00 | never above | 0.991 | 6.01 | never above | 10.4 | 37 | unit gets 1.0 A of 1, unit gets 6.0 A of 1 |
| P1 onto LA1 | 82.6 | 50 | 65.0 + 17.6 | 89.0 | 173 | 0.098 | 1.01 | never above | 0.991 | 6.06 | never above | 10.5 | 37 | unit gets 1.0 A of 1, unit gets 6.1 A of 1 |
| N2 onto LA1 | 82.6 | 50 | 65.0 + 17.6 | 89.0 | 327 | 0.098 | 1.00 | never above | 0.991 | 14.71 | never above | 7.6 | 44 | unit gets 14.7 A of 1 |
| ND onto LA1 | 82.6 | 50 | 65.0 + 17.6 | 89.0 | 188 | 0.098 | 0.99 | never above | 0.991 | 6.89 | never above | 9.5 | 41 | unit gets 6.9 A of 1 |
| P1 onto VC | 82.4 | 50 | 65.0 + 17.4 | 88.8 | 83 | 0.098 | 0.99 | never above | 0.978 | 0.99 | never above | 8.7 | 42 | yes |
| N1 onto VC | 82.4 | 50 | 65.0 + 17.4 | 88.8 | 83 | 0.098 | 0.99 | never above | 0.978 | 0.99 | never above | 8.6 | 42 | yes |
| ND onto VC | 82.4 | 50 | 65.0 + 17.4 | 88.8 | 83 | 0.098 | 0.99 | never above | 0.975 | 1.01 | never above | 8.2 | 43 | unit gets 1.0 A of 1 |
| limit 2 bypassed as a whole (24 V behind D1 to the store) | 82.4 | 50 | 65.0 + 17.4 | 88.8 | 83 | 0.098 | 0.99 | never above | 0.975 | 1.02 | never above | 6.3 | 46 | unit gets 1.0 A of 1 |
| R1A short | 82.3 | 50 | 65.0 + 17.3 | 88.7 | 83 | 0.098 | 0.99 | never above | 0.974 | 0.97 | never above | 4.4 | 49 | yes |
| U1A in to out | 82.3 | 50 | 65.0 + 17.3 | 88.7 | 83 | 0.098 | 0.99 | never above | 0.974 | 0.97 | never above | 3.9 | 49 | yes |
| row 1: lower lead to ground (driver always on) | 79.3 | 45 | 65.0 + 14.3 | 85.7 | 97 | 0.795 | 1.81 | 41 | 0.795 | 0.83 | 11 | 0.1 | 51 | unit gets 1.8 A of 1 |
| Q1 d to s | 79.3 | 45 | 65.0 + 14.3 | 85.7 | 96 | 0.795 | 1.75 | 42 | 0.795 | 0.80 | never above | 0.1 | 51 | unit gets 1.7 A of 1 |
| U2B output stuck high | 79.3 | 45 | 65.0 + 14.3 | 85.7 | 96 | 0.795 | 1.74 | 42 | 0.795 | 0.80 | never above | 0.1 | 51 | unit gets 1.7 A of 1 |
| R2 short | 79.3 | 45 | 65.0 + 14.3 | 85.7 | 141 | 0.094 | 2.57 | never above | 0.795 | 4.27 | 46 | 0.1 | 51 | unit gets 2.6 A of 1, unit gets 4.3 A of 1 |
| row 1 plugged in live | 79.3 | 45 | 65.0 + 14.3 | 85.7 | 96 | 0.098 | 0.99 | never above | 0.795 | 1.76 | 54 | 0.1 | 51 | unit gets 1.8 A of 1 |
| trigger line shorted to 24 V (25.2) | 79.3 | 45 | 65.0 + 14.3 | 85.7 | 83 | 0.795 | 0.99 | 54 | 0.795 | 0.80 | never above | 0.1 | 51 | yes |
| trigger line stuck high, 5 V | 79.3 | 45 | 65.0 + 14.3 | 85.7 | 83 | 0.795 | 0.99 | 54 | 0.795 | 0.80 | never above | 0.1 | 51 | yes |
| U2A output stuck high | 79.3 | 45 | 65.0 + 14.3 | 85.7 | 83 | 0.795 | 0.99 | 61 | 0.795 | 0.80 | never above | 0.1 | 51 | yes |
| Q1 d to g | 79.3 | 45 | 65.0 + 14.3 | 85.7 | 92 | 0.794 | 1.53 | 39 | 0.794 | 0.80 | never above | 0.1 | 51 | unit gets 1.5 A of 1 |
| R3 short | 79.2 | 45 | 65.0 + 14.2 | 85.6 | 97 | 0.232 | 1.80 | never above | 0.795 | 0.82 | 10 | 0.1 | 51 | unit gets 1.8 A of 1 |
| R12 open | 79.1 | 45 | 65.0 + 14.1 | 85.5 | 96 | 0.234 | 1.74 | never above | 0.795 | 0.80 | never above | 0.1 | 51 | unit gets 1.7 A of 1 |
| limit 1 shorted (nothing limits in the box) | 79.1 | 45 | 65.0 + 14.1 | 85.5 | 83 | 0.098 | 0.99 | never above | 0.795 | 0.80 | never above | 0.0 | 51 | yes |
| R11 short | 79.1 | 45 | 65.0 + 14.1 | 85.5 | 96 | 0.168 | 1.74 | never above | 0.795 | 0.80 | never above | 0.1 | 51 | unit gets 1.7 A of 1 |
| C2 open | 79.1 | 45 | 65.0 + 14.1 | 85.5 | 83 | 0.082 | 0.99 | never above | 0.795 | 0.80 | never above | 0.1 | 51 | yes |
| N1 onto LB11 | 76.8 | 41 | 65.0 + 11.8 | 83.2 | 151 | 0.066 | 1.01 | never above | 0.664 | 7.05 | never above | 12.5 | 35 | unit gets 1.0 A of 1, unit gets 7.1 A of 1 |
| P1 onto LB11 | 76.8 | 41 | 65.0 + 11.8 | 83.2 | 152 | 0.066 | 1.01 | never above | 0.664 | 7.11 | never above | 12.5 | 35 | unit gets 1.0 A of 1, unit gets 7.1 A of 1 |
| ND onto LB11 | 76.8 | 41 | 65.0 + 11.8 | 83.2 | 164 | 0.065 | 1.08 | never above | 0.664 | 8.20 | never above | 11.0 | 43 | unit gets 1.1 A of 1, unit gets 8.2 A of 1 |
| N2 onto LB11 | 76.8 | 41 | 65.0 + 11.8 | 83.2 | 314 | 0.065 | 0.99 | never above | 0.664 | 20.65 | never above | 9.1 | 45 | unit gets 20.6 A of 1 |
| row 1: a 24 V light wired across the row by hand (as 24 ohm, ASSUMED) | 76.1 | 40 | 65.0 + 11.1 | 82.5 | 78 | 0.072 | 0.71 | never above | 0.626 | 0.63 | never above | 0.1 | 39 | yes |
| row 1: one unit shorted | 74.5 | 37 | 65.0 + 9.5 | 80.9 | 83 | 0.065 | 0.99 | never above | 0.530 | 1.07 | never above | 0.1 | 54 | unit gets 1.1 A of 1 |
| R1A open | 72.1 | 32 | 65.0 + 7.1 | 78.5 | 83 | 0.098 | 0.99 | never above | 0.397 | 0.79 | 41 | 0.0 | 41 | yes |
| N1 onto LB12 | 71.0 | 29 | 65.0 + 6.0 | 77.4 | 119 | 0.033 | 1.98 | never above | 0.337 | 8.17 | never above | 14.5 | 33 | unit gets 2.0 A of 1, unit gets 8.2 A of 1 |
| P1 onto LB12 | 71.0 | 29 | 65.0 + 6.0 | 77.4 | 119 | 0.033 | 1.96 | never above | 0.337 | 8.23 | never above | 14.5 | 33 | unit gets 2.0 A of 1, unit gets 8.2 A of 1 |
| ND onto LB12 | 70.9 | 29 | 65.0 + 5.9 | 77.3 | 124 | 0.033 | 2.12 | never above | 0.333 | 9.44 | never above | 12.2 | 44 | unit gets 2.1 A of 1, unit gets 9.4 A of 1 |
| N2 onto LB12 | 70.9 | 29 | 65.0 + 5.9 | 77.3 | 248 | 0.033 | 0.99 | never above | 0.332 | 29.67 | never above | 10.3 | 47 | unit gets 29.7 A of 1 |
| row 1: ground after the first unit | 69.8 | 26 | 65.0 + 4.8 | 76.2 | 83 | 0.265 | 2.46 | never above | 0.265 | 1.42 | never above | 0.1 | 57 | unit gets 1.4 A of 1, unit gets 2.5 A of 1 |
| row 1: two units shorted | 69.7 | 26 | 65.0 + 4.7 | 76.1 | 83 | 0.033 | 0.99 | never above | 0.265 | 1.36 | never above | 0.1 | 57 | unit gets 1.4 A of 1 |
| N1 onto LD1 | 65.2 | 5 | 65.0 + 0.2 | 71.6 | 83 | 0.000 | 0.01 | never above | 0.011 | 0.80 | never above | 16.5 | 32 | yes |
| P1 onto LD1 | 65.2 | 5 | 65.0 + 0.2 | 71.6 | 83 | 0.000 | 0.01 | never above | 0.011 | 0.80 | never above | 16.5 | 32 | yes |
| trigger line cut | 65.0 | 0 | 65.0 + 0.0 | 71.4 | 83 | -0.000 | 0.00 | never above | -0.000 | 0.80 | never above | 0.0 | 30 | yes |
| ground wire cut | 65.0 | 0 | 65.0 + 0.0 | 71.4 | 83 | -0.000 | 0.00 | never above | -0.000 | 0.80 | never above | 0.0 | 30 | yes |
| ND onto LD1 | 65.0 | 0 | 65.0 + 0.0 | 71.4 | 83 | 0.000 | 0.00 | never above | 0.000 | 0.80 | never above | 12.3 | 48 | yes |
| N2 onto LD1 | 65.0 | 0 | 65.0 + 0.0 | 71.4 | 83 | -0.000 | 0.00 | never above | 0.000 | 0.80 | never above | 10.4 | 51 | yes |
| C2 short | 65.0 | 0 | 65.0 + 0.0 | 71.4 | 83 | -0.000 | 0.00 | never above | 0.000 | 0.80 | never above | 0.1 | 60 | yes |
| row 1 unplugged | 65.0 | 0 | 65.0 + 0.0 | 71.4 | 83 | 0.000 | 0.01 | never above | 0.000 | 0.80 | never above | 0.0 | 30 | yes |
| row 1: a Basler light plugged in (its pin 2 is empty) | 65.0 | 0 | 65.0 + 0.0 | 71.4 | 83 | 0.000 | 0.01 | never above | 0.000 | 0.80 | never above | 0.0 | 30 | yes |
| row 1: output shorted, lead to lead | 65.0 | 0 | 65.0 + 0.0 | 71.4 | 83 | -0.000 | 0.00 | never above | 0.000 | 0.80 | never above | 0.1 | 60 | yes |
| row 1: upper lead to ground | 65.0 | 0 | 65.0 + 0.0 | 71.4 | 83 | -0.000 | 0.01 | never above | 0.000 | 0.80 | never above | 0.1 | 60 | yes |

ngspice did not finish these with its first setting, and a later one gave the figure: N1 onto LB11 (solver 2); P1 onto LB11 (solver 2); N1 onto LB12 (solver 2); P1 onto LB12 (solver 2); ND onto LB12 (solver 2); N1 onto LD1 (solver 4); P1 onto LD1 (solver 4); ND onto LD1 (solver 2).
