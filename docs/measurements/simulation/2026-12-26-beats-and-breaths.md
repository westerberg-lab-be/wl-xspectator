# Simulation: how well heartbeats and breaths are found (2026-12-26)

**This is a simulation: invented waves, invented movement, random noise. No pulse clip, no breath probe, no acquisition card and no animal was
involved.** It says whether the finder does what its contract says and whether its stated errors are honest, if the simulation is right. It does not say
how well beats and breaths will be found on a real animal.

- **Made by** `tools/measure_body.py --found` at commit `67511441e6ca`, on a laptop (Apple M3 Max). All numbers are in
  [the tables](2026-12-26-beats-and-breaths-tables.md), whose sections (§) are named below.
- **What was run:** the C++ finder, `Body`, the one that will run live; not the Python reference. 20 sessions of ten minutes of each sort, a card of 2000
  samples a second, blocks of 10 ms. What the finder is and what the simulation holds: [the contract](../../contracts/beats-and-breaths.md).
- **The limits were set before any result,** in the plan, for the *standard* session. Nothing in the simulation or the settings was changed after this
  measurement but what "After a short break" says. The tests' seeds (0 to 19) are those on which the settings had been chosen; the new ones (40 to 59) were new for the first
  measurement. What is sent after a break was chosen on seeds 40 to 79; the *unused* ones (80 to 99) were first drawn after that.
- **Measured three times on this day.** First at `d6dfa51e2b75`, when a sample's time was its block's arrival ("Uneven arrival"); then at `a60ba7f0f3d4`, placed by the card's own count; now
  with what was usual kept over a short break, and breath allowed from 15 a minute instead of 10. *Before* in the tables is the second of these, on the same sessions.
- **How long the finder works** is another record: [2026-12-26-body-time.md](2026-12-26-body-time.md).

## The sorts of animals

| Sort | What it does (all ASSUMED but the ranges of the rates) |
|---|---|
| standard | the heart wanders between 110 and 180 beats a minute, with one jump to 200, the breath between 28 and 50; large movement about once a minute; a drop of juice every 150 s |
| steady | one heart rate and one breath rate a session, from the same ranges; no large movement, no juice |
| rising | the heart goes evenly from 110 to 200 and the breath from 28 to 50; no large movement, no juice |
| restless | the standard session with large movement about every 12 s |

## Against the limits

**In the standard session every limit is held**, on the new seeds and on the unused ones, and whether the card's blocks arrive evenly or 0 to 5 ms late. Beat / breath in / breath out, blocks even (§1):

| | Limit | Before, new seeds | Now, new seeds | Now, unused seeds |
|---|---|---:|---:|---:|
| found, of those owed, % | at least 95 | 96.7 / 98.4 / 98.4 | 97.7 / 99.2 / 99.2 | 97.5 / 99.4 / 99.4 |
| false, of those sent, % | at most 2 | 0.37 / 0.34 / 0.39 | 0.38 / 0.35 / 0.36 | 0.33 / 0.27 / 0.27 |
| within 25 ms (beat), 100 ms (breath), % | at least 95 | 99.8 / 99.6 / 99.8 | 99.8 / 99.6 / 99.7 | 99.8 / 99.6 / 99.8 |
| within twice the stated error, % | 90 to 99 | 94.6 / 94.8 / 91.3 | 94.6 / 94.8 / 91.4 | 94.7 / 95.0 / 91.4 |

The tests' own seeds give nearly the same (§1), and what the Python reference gives on them. **Breaths out are the closest to a limit.**

**The restless animal is outside four of these,** which were not set for it: beats found 87.8 % (84.8 before), false 2.24 % of beats and of breaths in (2.24 and 2.15 before), and 89.5 % of breaths out
within twice the stated error (89.7 before). **An animal that moves every 12 s loses about one beat in eight.** Most of that is said, not hidden: the pulse is then not measured 11.5 % of the
time (14.6 before).

**The worst single session** (unused seeds, standard): 95.5 % of beats found and 96.7 % of breaths; at most 1.6 % false. On the tests' seeds one of the 20 lies just under 95 % for each kind (94.5 the lowest).

**The stated error holds over many sessions, not within one.** A sensor's delay is wrong by one amount for the whole session. In the worst new one 34 % of beats, 57 % of breaths in and
10 % of breaths out lay within twice the stated error; 12 to 14 of the 20 lay outside 90 to 99 %, most of them above it.

**What is not counted as owed** (§2): the first nine events of a session, those of its last two seconds, and for breaths all from a drop of juice to the ninth after the probe is dry. The last were
not sent when the limits were set, and mostly are now; the rule stays so that the numbers can be compared. Movement excuses nothing. **Of all true events, owed or not, 97.1 % of beats, 94.7 % of
breaths in and 95.3 % of breaths out were found** (before: 96.1, 84.9 and 85.1).

## After a short break

A movement or a drop of juice ends the measuring. Before, eight new events of each kind were then waited for. Now what was usual is kept for 30 s (ASSUMED), and the first one sent is the
**fourth beat** in line with it, or the **second breath** of its kind. The lab chose the fourth beat from these numbers. All are of ALL true events; the choices were run on the same sessions (§9).

**A restless animal,** 40 sessions, seeds 40 to 79:

| First sent | Beats: found, %; false, % | Pulse measured, % | Breaths in: found; false | Breaths out: found; false | Breath measured, % |
|---|---:|---:|---:|---:|---:|
| the eighth, as before | 84.8; 2.11 | 85.8 | 81.3; 2.07 | 81.8; 1.56 | 81.8 |
| the fourth | **87.9; 2.14** | **89.1** | 89.1; 2.11 | 90.1; 1.54 | 90.2 |
| the third | 88.9; 2.21 | 90.2 | 90.4; 2.09 | 91.5; 1.54 | 91.5 |
| the second | 90.6; 2.43 | 92.2 | **92.0; 2.11** | **93.2; 1.55** | **93.4** |

**Bold: chosen.** Right after a movement more of the beats sent are false; for breaths no difference can be told from chance. The first plan limited false events here to what they were before
(2.24, 2.15 and 1.77 % on seeds 40 to 59); no choice held that on every kind, and the lab chose from the numbers instead.

**Juice on the probe,** 20 standard sessions with a drop every so often, breaths in / out:

| A drop every | Found, %: before | Now | False, %: before | Now | Breath measured, %: before | Now |
|---|---:|---:|---:|---:|---:|---:|
| 40 s | 55 / 56 | 88 / 90 | 0.35 / 0.32 | 0.38 / 0.33 | 54 | 88 |
| 20 s | 14 / 15 | 78 / 82 | 0.45 / 0.33 | 0.41 / 0.42 | 12 | 78 |
| 10 s | 2 / 2 | 31 / 34 | 0.64 / 0.62 | 0.53 / 0.48 | 2 | 31 |
| 5 s | 12 / 12 | 4 / 5 | **53 / 54** | 0.9 / 0.9 | **81** | 4 |

- **Before, with a drop every 5 s, the drops themselves were told as breaths,** and half of what was sent was false. A slowest rate of 15 a minute ends that at 5 s; a drop every 4 s
  would pass again (not run; run on 2026-12-27 it hardly did, one every 3 s does: [the juice record](2026-12-27-juice.md)). It costs a little at 10 s, where 35 and 39 % were found with 10 a minute. What cures it is to know when juice was given (XA-041).
- **With a drop every 5 or 10 s most breaths stay unmeasured, and mostly because the simulated probe dries slowly** (1.5 s, ASSUMED). Tried once in a copy with a probe that dries in 0.3 s, breath from 10 a minute:
  50 / 65 % found at 5 s and 61 / 68 % at 10 s. That is a matter of the spout and the probe, not of the finder.
- **The next one is foretold at once after a short break,** since what the last ten foretellings missed is kept too. With juice every 20 s 76 / 80 % of all breaths carry one (2 / 2 before), every 10 s 30 / 34 % (1 / 1 before).
  Of these, 92.9 to 96.0 % lie within twice their stated error (the Python reference, the same sessions).

## The rest, for each animal

New seeds. *Known* is from the true foot to the last sample that was needed; up to a block's length (10 ms here), the card's delay and the work come on top.

| | | Standard | Steady | Rising | Restless |
|---|---|---:|---:|---:|---:|
| Beat | found, % | 97.7 | 99.3 | 99.8 | 87.8 |
| | false, % | 0.38 | 0 | 0 | 2.24 |
| | 95 % of times lie within, ms | 10.4 | 10.4 | 10.2 | 11.4 |
| | known after, half and 95 %, ms | 145; 155 | 146; 156 | 144; 155 | 145; 156 |
| | the next beat foretold: 95 % lie within, ms | 38 | 36 | 32 | 52 |
| | not measured, % of the session | 2.7 | 1.3 | 1.1 | 11.5 |
| Breath in | found, % | 99.2 | 99.8 | 99.8 | 96.5 |
| | false, % | 0.35 | 0.01 | 0 | 2.24 |
| | 95 % of times lie within, ms | 51 | 48 | 50 | 55 |
| | known after, half and 95 %, ms | 310; 356 | 312; 353 | 310; 355 | 309; 356 |
| | the next one foretold: 95 % lie within, ms | 401 | 348 | 352 | 437 |
| Breath out | found, % | 99.2 | 99.8 | 99.8 | 97.0 |
| | false, % | 0.36 | 0 | 0 | 1.77 |
| | 95 % of times lie within, ms | 58 | 58 | 57 | 64 |
| | known after, half and 95 %, ms | 382; 446 | 384; 443 | 382; 447 | 381; 447 |
| | the next one foretold: 95 % lie within, ms | 308 | 249 | 253 | 335 |
| Breath | not measured, % of the session | 5.2 | 2.3 | 3.1 | 7.1 |

- **The predictions say honestly how far off they are:** 92.2 to 94.1 % lie within twice their stated error, over all sorts and kinds (§6). No limit was set for them. How far off
  they are comes mostly from the chance in the simulated heart (2 % a beat) and breath (10 % a breath), both ASSUMED. A real animal's may differ.
- **A breath out is told 13 to 15 ms late** in the middle, since the probe warms slowly (§3). The sensor's file can take that off once it is measured (`delay_out_ms`).
- **The furthest a time was off** is 99 ms for a beat and 298 for a breath: a wrong one so near a true one that it counts as found (§3).

## What the stated error stands on

**On two numbers that nobody has measured:** `delay_error_ms`, 5 ms for the clip and 25 ms for the probe, both ASSUMED. The simulated sensors are wrong by just as much as their files say, so
that the stated error holds here shows that the arithmetic is right, **not that the 5 and 25 ms are.** From the same events (§7, ARITHMETIC), within twice the stated error:

| | Beat | Breath in | Breath out |
|---|---:|---:|---:|
| as simulated | 94.6 | 94.8 | 91.4 |
| were the real sensors wrong by 1.5 times what their files say | 81.0 | 80.1 | 78.2 |
| by twice | 68.4 | 67.4 | 65.8 |
| were the delays exact, and only the noise's part stated | 70.4 | 63.4 | 28.9 |

The last line says that the noise the finder sees in the signal is not enough by itself: `delay_error_ms` has to hold the whole scatter against a trusted sensor.

## Uneven arrival

*This section's numbers are the second measurement's, of the finder that waited for eight. The third gives the same but for the events there are now more of: at most 0.41 ms, and
94.70 / 94.87 / 91.38 % within twice the stated error with uneven blocks (§8).*

A sample's place is its number in the card's own count, and the least late blocks say where that count lies on the program's clock ([the contract](../../contracts/beats-and-breaths.md), "The card's clock").
Before, it was the arrival of its block. Tried on the new standard sessions (§8): each block late by an even chance of 0 to 5 ms (ASSUMED; no card was measured), one block about every
20 s late by 50 ms with those behind it (560 in all), and a card whose clock runs 100 ppm fast or slow, its blocks uneven too. The limits were set before the change.

| | Limit | Before, by arrival: beat / in / out | Now, by the card's count: beat / in / out |
|---|---|---:|---:|
| blocks 0 to 5 ms late: within twice the stated error, % | 90 to 99 | 93.30 / 94.59 / **89.92, missed** | 94.70 / 94.86 / 91.32 |
| the same: events moved, on average, ms | – | 2.58 / 2.59 / 2.59 | 0.09 / 0.09 / 0.09 |
| the same: the most, ms | – | 5.0 / 5.0 / 5.0 | 0.29 / 0.29 / 0.28 |
| the same: 95 % of times lie within, ms | – | 10.9 / 51.2 / 60.9 | 10.3 / 50.5 / 58.5 |
| one block 50 ms late: the most an event moved, ms | 1 | 50.0 / 50.0 / 47.1 | 0.01 / 0.01 / 0.01 |
| the same: events moved by over 25 ms | – | 58 / 8 / 11 | 0 / 0 / 0 |
| card's clock 100 ppm slow: the most an event is off, ms | 2 | not measured | 0.05 / 0.09 / 0.11 |
| card's clock 100 ppm fast: the same | 2 | not measured | 0.41 / 0.36 / 0.37 |

- With even blocks 94.62 / 94.83 / 91.35 % lie within twice the stated error, before and now. No event was lost or added in any of these, and no stated error changed.
- **The stated error holds nothing of the card's clock.** What is left, up to 0.41 ms, is small beside the 5 ms ASSUMED for the clip.
- **Not mended, since it cannot be seen here:** a delay that every block shares stays in every time until the card's file states it (`delay_ms`).
- **A sudden step** between the card's count and the program's clock (samples lost and not counted, say) is noticed after about a second, by the tests; events told before then keep their wrong times.
- **Sound is still placed by arrival** (XA-040).

## What is ASSUMED

- **The sensors' delay errors,** 5 and 25 ms (above), on which every stated error rests.
- The waves' shapes, the drift, how movement looks and how strong it is, the noise, the mains' hum, how juice cools the probe and dries.
- How often each animal moves, and that a moving animal's heart and breath go on as before.
- The finder's settings (`rise_least`, `jump`, the waits, the 30 s for which what was usual is kept), how late a card's blocks are, and that its clock and the program's run apart by 100 ppm at most.
- The sensors' circuits: the clip's is COMPUTED from its maker's schematic of 2012, the probe's from its stated time constant.

The heart's and the breath's rates are from [the research note](../../research/2026-12-25-devices-pulse-breath.md).

## What the first real recordings must check

1. **Each sensor's delay and its whole scatter, against a trusted sensor on the same animal,** for breaths in and out apart. This sets `delay_ms`, `delay_error_ms`, `delay_out_ms` and `delay_out_error_ms`. Until then no
   stated error may be believed.
2. **The clip's and the probe's circuits,** the clip's with a flashing test light, and what happens at their end stops.
3. **The shape of a real wave,** its second wave above all: whether one beat is ever told as two.
4. **What movement, chewing, licking and juice really do** to both signals, and whether they are then "not measured" and never false beats.
5. **How often it is not measured in a real session,** and whether the fourth beat and the second breath after a disturbance are the right ones to begin with (`after_break`).
6. **How evenly a real card's blocks arrive,** on the rig's computer under full load, how far its clock and the computer's run apart, whether it ever loses samples without counting them, and the card's own delay.
7. **How far a real heart and breath can be foretold.**
