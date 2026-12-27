# Thorlabs' 940 nm LEDs for the behavior lamps, and how much light a picture needs

Read on 2026-12-27 from the maker's pages, unless marked. Nothing is ordered or measured.

## The parts

| | M940L3, complete unit | M940D2, LED on a metal-core board |
|---|---|---|
| Price, status | €249.57 before tax, "Available: Today" | €67.01, the same |
| Form | heat sink of 30.5 mm across with SM1 thread inside, cable with a male 4-pin M8 plug | disc of 22 mm, 1.6 mm thick, two screws, four pads (two not connected) |
| Highest steady current | 1000 mA | 1000 mA |
| Highest pulsed current | not stated, so 1 A is the limit here too | not stated |
| Light | 800 mW at least, 1000 typical, at 1 A | the same |
| On the beam's axis | 19.1 µW/mm² typical (a search listing; not opened) | 19.1 µW/mm² typical at 200 mm, 1 A |
| Beam | 90° full angle | 90° full angle |
| Forward voltage | 2.75 V typical (a search listing) | 2.75 V typical; highest not stated |
| Safety class | not read | exempt group of IEC 62471, for human eyes and one LED |

Sources: [M940L3](https://www.thorlabs.com/item/M940L3), [M940D2](https://www.thorlabs.com/item/M940D2), [the family](https://www.thorlabs.com/mounted-leds?pn=M940L3); the M940D2's figures from its spec sheet 25182-S01 Rev D of 2020, read in a [seller's copy](https://www.laser-opto.com/uploadfile/202509/3ae4e4f0a5e845.pdf).

- **One LED gives 0.76 W/sr at 1 A** (19.1 W/m² at 0.2 m, COMPUTED), so **2.1 W/m² at 60 cm.** That is half of the OSRAM LED's 1.5 W/sr, in a wider beam. No figure for the brightest one is given.
- **The plug is a trap.** The unit's cable ends in the same 4-pin M8 as our lamp's 24 V lead. Joined directly, 24 V would go onto a 2.75 V LED.
- **Thorlabs' driver** [LEDD1B](https://www.thorlabs.com/t-cube-tm-led-driver?tabName=Overview): €345.46, one LED, limit 0.2 to 1.2 A by a screw, trigger up to 1 kHz. One is needed for each LED, and what it does at a fault is not stated.
- **SOLIS-940C:** 3.7 W typical, collimated, in a housing of 128 x 128 x 162 mm. Not studied further: large, and a narrow beam puts much light on one place.

## How much light a picture needs (ESTIMATE)

The camera (a2A2464-115g5mBAS): pixels of 3.45 µm, 86 % quantum efficiency at 525 nm and 13.3 e⁻ noise (its shop page, from a search listing). Its [relative curve](https://docs.baslerweb.com/a2a2464-115g5mbas) reads about 0.41 at 940 nm: **about 36 %**, not the 11 to 15 % the design feared.
ASSUMED: 1 ms, lens and filter pass 60 %, half the light on the axis reaches the part looked at, fur returns 40 %, dark parts 10 %. Light over noise in one pixel:

| Units a lamp, at 1 A | f/2.8: fur, dark | f/4: fur, dark | f/5.6: fur, dark |
|---|---|---|---|
| 1 | 15, 5 | 9, 3 | 5, 1 |
| **3** | **29, 12** | **19, 7** | 12, 4 |
| 6 | 43, 19 | 29, 12 | 19, 7 |
| OSRAM, 4 at 1.5 A | 59, 28 | 41, 18 | 28, 11 |

- **The mark is ours:** about 20 is a clean picture, about 10 is grainy but shows its shapes. How much the pose engine needs is not measured.
- So three a lamp is enough for fur up to f/4, and at the edge for dark parts at f/4. Every assumption can be off by a factor of two; the first camera with the first units shows it.
