# Simulation: breath with juice on the probe, the tables (2026-12-27)

Written by `tools/measure_body.py --juice`, in the working tree of the commit that adds this file (on `7f5bce661990`), on a laptop (Apple M3 Max). **Simulated signals: no probe has been wetted yet.** What the numbers mean and what they cannot show: [the record](2026-12-27-juice.md).

**Each cell: false breaths of those sent; time measured, %; breaths found, %.**

- **Each cell** is 4 sessions of 4 minutes, seeds 120 to 123, counted from 60 s on: the standard session's breath and movement, and a drop at every reward. *Unevenly*: each interval by up to 25 % more or less. C++'s `Rewards` and `Body`, blocks of 10 ms, the settings of `tests/test_body.py`.
- **False:** a breath in or out that was sent and has no true one of its kind within 300 ms, one for one, as in `tests/test_body.py`. **Found:** of ALL true breaths in and out.
- **The link:** no message lost; the begin arrives 50 ms before the drop (ASSUMED), the end at the drop unless it says how late; one dose a reward. `dry_ms` *right* is what the simulated probe is given to dry, 3.33 times the drop's time constant, after which 4 % of it is left.

## 1. A drop dries with 0.75 s (`dry_ms` right: 2500), the drops begin after 60 s of quiet

| A drop every | no link | right | half | twice |
|---|---:|---:|---:|---:|
| 3 s | 222 of 417; 83.0; 19.3 | 0 of 10; 1.2; 1.0 | 0 of 10; 1.2; 1.0 | 0 of 10; 1.2; 1.0 |
| 4 s | 2 of 307; 25.3; 30.1 | 0 of 15; 1.6; 1.5 | 1 of 147; 9.1; 14.4 | 0 of 15; 1.6; 1.5 |
| 4 s, unevenly | 0 of 130; 11.3; 12.8 | 0 of 19; 1.7; 1.9 | 2 of 123; 8.9; 12.0 | 0 of 15; 1.6; 1.5 |
| 5 s | 0 of 197; 18.3; 19.5 | 1 of 133; 7.2; 13.0 | 1 of 226; 18.9; 22.2 | 0 of 19; 2.1; 1.9 |
| 8 s | 3 of 731; 68.6; 71.9 | 0 of 384; 33.9; 37.9 | 0 of 363; 33.7; 35.9 | 0 of 170; 11.9; 16.8 |
| 12 s | 3 of 814; 77.9; 80.1 | 4 of 580; 54.7; 56.9 | 3 of 755; 71.8; 74.3 | 3 of 459; 42.2; 45.1 |
| 20 s | 3 of 877; 85.6; 86.4 | 3 of 799; 77.2; 78.7 | 3 of 853; 82.5; 84.0 | 2 of 684; 65.5; 67.4 |

## 2. A drop dries with 1.5 s (`dry_ms` right: 5000), the drops begin after 60 s of quiet

| A drop every | no link | right | half | twice |
|---|---:|---:|---:|---:|
| 3 s | 215 of 370; 75.8; 15.3 | 0 of 10; 1.2; 1.0 | 0 of 10; 1.2; 1.0 | 0 of 10; 1.2; 1.0 |
| 4 s | 0 of 33; 3.0; 3.3 | 0 of 15; 1.6; 1.5 | 0 of 15; 1.6; 1.5 | 0 of 15; 1.6; 1.5 |
| 4 s, unevenly | 0 of 35; 3.3; 3.5 | 0 of 15; 1.6; 1.5 | 0 of 16; 1.7; 1.6 | 0 of 15; 1.6; 1.5 |
| 5 s | 2 of 161; 14.1; 15.7 | 0 of 19; 2.1; 1.9 | 0 of 95; 5.5; 9.4 | 0 of 19; 2.1; 1.9 |
| 8 s | 1 of 518; 48.5; 51.1 | 0 of 170; 11.9; 16.8 | 0 of 323; 28.7; 31.9 | 0 of 31; 3.3; 3.1 |
| 12 s | 4 of 606; 58.5; 59.5 | 3 of 458; 42.2; 45.0 | 4 of 580; 54.7; 56.9 | 0 of 47; 4.9; 4.6 |
| 20 s | 4 of 862; 84.2; 84.8 | 2 of 684; 65.5; 67.4 | 3 of 797; 77.1; 78.5 | 1 of 454; 43.0; 44.8 |

## 3. A drop dries with 3 s (`dry_ms` right: 10000), the drops begin after 60 s of quiet

| A drop every | no link | right | half | twice |
|---|---:|---:|---:|---:|
| 3 s | 194 of 339; 68.6; 14.3 | 0 of 10; 1.2; 1.0 | 0 of 10; 1.2; 1.0 | 0 of 10; 1.2; 1.0 |
| 4 s | 0 of 17; 1.8; 1.7 | 0 of 15; 1.6; 1.5 | 0 of 15; 1.6; 1.5 | 0 of 15; 1.6; 1.5 |
| 4 s, unevenly | 0 of 17; 1.9; 1.7 | 0 of 15; 1.6; 1.5 | 0 of 15; 1.6; 1.5 | 0 of 15; 1.6; 1.5 |
| 5 s | 0 of 24; 2.5; 2.4 | 0 of 19; 2.1; 1.9 | 0 of 19; 2.1; 1.9 | 0 of 19; 2.1; 1.9 |
| 8 s | 1 of 105; 10.2; 10.3 | 0 of 31; 3.3; 3.1 | 0 of 170; 12.0; 16.8 | 0 of 31; 3.3; 3.1 |
| 12 s | 0 of 136; 13.6; 13.4 | 0 of 47; 4.9; 4.6 | 3 of 359; 33.4; 35.2 | 0 of 47; 4.9; 4.6 |
| 20 s | 4 of 766; 74.9; 75.3 | 1 of 454; 43.0; 44.8 | 2 of 681; 65.2; 67.1 | 0 of 81; 8.3; 8.0 |

## 4. A drop dries with 1.5 s (`dry_ms` right: 5000), the drops begin at once

| A drop every | no link | right | half | twice |
|---|---:|---:|---:|---:|
| 3 s | 254 of 424; 89.3; 16.8 | 0 of 0; 0.0; 0.0 | 0 of 0; 0.0; 0.0 | 0 of 0; 0.0; 0.0 |
| 4 s | 0 of 0; 0.0; 0.0 | 0 of 0; 0.0; 0.0 | 0 of 0; 0.0; 0.0 | 0 of 0; 0.0; 0.0 |
| 4 s, unevenly | 2 of 7; 1.5; 0.5 | 0 of 0; 0.0; 0.0 | 0 of 0; 0.0; 0.0 | 0 of 0; 0.0; 0.0 |
| 5 s | 0 of 0; 0.0; 0.0 | 0 of 0; 0.0; 0.0 | 0 of 0; 0.0; 0.0 | 0 of 0; 0.0; 0.0 |
| 8 s | 0 of 0; 0.0; 0.0 | 0 of 0; 0.0; 0.0 | 0 of 0; 0.0; 0.0 | 0 of 0; 0.0; 0.0 |
| 12 s | 1 of 29; 3.0; 2.8 | 1 of 114; 10.3; 11.2 | 1 of 89; 8.1; 8.7 | 0 of 0; 0.0; 0.0 |
| 20 s | 4 of 860; 83.7; 84.6 | 2 of 668; 63.6; 65.8 | 3 of 791; 76.1; 77.9 | 1 of 313; 29.2; 30.8 |

## 5. The end comes late: a drop dries with 1.5 s, `dry_ms` right, the drops begin after 60 s of quiet

So long after the last dose, whose time it gives. *No lab time*: this program does not know lab time, and counts from the end's arrival.

| A drop every | right | 1 s late | 10 s late | 1 s late, no lab time | 10 s late, no lab time |
|---|---:|---:|---:|---:|---:|
| 3 s | 0 of 10; 1.2; 1.0 | 0 of 10; 1.2; 1.0 | 0 of 10; 1.2; 1.0 | 0 of 10; 1.2; 1.0 | 0 of 10; 1.2; 1.0 |
| 4 s | 0 of 15; 1.6; 1.5 | 0 of 15; 1.6; 1.5 | 0 of 15; 1.6; 1.5 | 0 of 15; 1.6; 1.5 | 0 of 15; 1.6; 1.5 |
| 4 s, unevenly | 0 of 15; 1.6; 1.5 | 0 of 15; 1.6; 1.5 | 0 of 15; 1.6; 1.5 | 0 of 15; 1.6; 1.5 | 0 of 15; 1.6; 1.5 |
| 5 s | 0 of 19; 2.1; 1.9 | 0 of 19; 2.1; 1.9 | 0 of 19; 2.1; 1.9 | 0 of 19; 2.1; 1.9 | 0 of 19; 2.1; 1.9 |
| 8 s | 0 of 170; 11.9; 16.8 | 0 of 170; 11.9; 16.8 | 0 of 31; 3.3; 3.1 | 0 of 40; 3.4; 4.0 | 0 of 31; 3.3; 3.1 |
| 12 s | 3 of 458; 42.2; 45.0 | 3 of 458; 42.2; 45.0 | 0 of 47; 4.9; 4.6 | 2 of 376; 34.3; 37.0 | 0 of 47; 4.9; 4.6 |
| 20 s | 2 of 684; 65.5; 67.4 | 2 of 684; 65.5; 67.4 | 1 of 454; 43.0; 44.8 | 2 of 636; 60.8; 62.6 | 0 of 226; 20.7; 22.3 |
