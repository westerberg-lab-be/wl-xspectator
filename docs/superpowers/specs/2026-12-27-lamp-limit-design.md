# The behavior lamps' limit — design on paper

**Status: DRAFT, 2026-12-27. WELFARE.** For XA-009. Nothing is chosen, built or measured, and no value here is approved: **the limit's value is the PI's.** It adds to §5 of
[the Basler changes](2026-12-24-basler-changes.md), whose light figures it uses (COMPUTED there, for lamps of four LEDs at 60 cm). They are worked out again for the lamp chosen.

## 1. What it must do
- No single fault may give steady light at the flash current: a line stuck, cut or shorted, a program that hangs, a failed part.
- It must suit a bought lamp or one of our own, set by the value of a part, never by a program.

## 2. The idea: limit the current that goes into the lamp
**What counts for the eyes here is the average light, and the average light follows the average current.** So the lamp is fed through a current limit that never passes more than steady light may use. The high current of a
flash comes from a capacitor behind that limit. If the lamp is stuck on, the capacitor empties within milliseconds and only the limited current is left.

    24 V -> limit 1, in the eye box -> cable -> limit 2, at the lamp -> capacitor -> LEDs -> current driver (flash or steady level)

- **Two limits in a row, of different kinds,** so that one of them may fail. Each alone holds the average.
- **The mode line then no longer guards the eyes.** In any mode and with any fault of the lines or the driver, the lamp gives at most the steady level.
- **The two lines enter through optocouplers,** so the lines' return touches nothing of the lamp's supply, and lamp current cannot find a way home through it. Each has a diode against reverse voltage.
- **In our own lamp the driver is linear:** what flows in flows through the LEDs, so amperes in are amperes of light. A bought lamp may have a switching driver, which can turn a
  lower voltage into more current. Its limit is then set from its measured light against its supply current, at the lowest and highest supply.

## 3. Does it work? (COMPUTED; LEDs of 16 V in all ASSUMED)
Two lamps, one either side; light at the eyes 26.7 W/m² for each ampere of average current in both (from 40 W/m² at 1.5 A).

| Each lamp | Average current | They add | Sum with the eye lamp's 70 |
|---|---|---|---|
| flash, 1.5 A for 1 ms, 100 a second | 0.15 A | 4 W/m² | 74 |
| flash, 3 A | 0.30 A | 8 W/m² | 78 |
| steady, or **any single fault,** limit at 0.60 A | 0.60 A | 16 W/m² | 86 |
| the same, limit 10 % too high | 0.66 A | 17.6 W/m² | 87.6 |
| the most that keeps the sum at 90 | 0.75 A | 20 W/m² | 90 |

- **The capacitor:** a flash of 1.5 A for 1 ms takes 1.5 mC. From 1,000 µF that is a dip of 1.5 V at most, and 0.6 A fills it again in 2.5 ms, of the 9 ms there are. At 3 A: 3 V, and 5 ms.
- **Stuck on at 1.5 A:** from 24 V down to 18 V, the least the LEDs and driver need, the capacitor holds 6 mC. With 0.6 A coming in it lasts about 7 ms. Then 0.6 A is all there is.
- **Heat:** steady at 0.6 A leaves about 5 W in the driver of each lamp, beside the LEDs' own. The lamp's body has to carry that away.

## 4. Faults

| Fault | What follows |
|---|---|
| Flash line stuck high, or a driver that conducts always | the limited current: at most the steady level |
| Flash line cut, or the box unpowered | dark |
| Mode line cut, shorted to ground, or the box unpowered | flash, not steady |
| Flash and mode lines shorted together | flash or steady; at most the steady level |
| Supply return cut | dark: the lines' return is no way home (optocouplers) |
| Lines' return cut, supply return whole | dark, not steady: neither optocoupler can carry current |
| Flash line on for 1.40 ms in every 8.0, the worst the eye box lets through | 1.5 A for 17.5 % is 0.26 A: 7 W/m², 77 in all. The limit does not shorten the flash; it holds the average, whatever the on-time |
| 24 V back after the hand switch, both lines low | dark until a line rises, with the capacitor empty or full |
| 24 V off while a line stays high | the capacitor gives light for a few ms more: 4 ms at 1.5 A or 10 ms at 0.6 A down to 18 V, then a fading rest of about as much charge again (ASSUMED: no light below 12 V). A resistor empties it when both lines are low |
| Flash line shorted to 24 V in the cable | the lamp is lit, at most at the steady level. The optocoupler's input has to stand 24 V, and so does the box's line driver. Whether the lamp should go dark instead is open |
| One limit shorted | the other holds |
| Some LEDs shorted | the same average current through fewer LEDs: less light |
| Both limits failed | **not held.** So each is tested on its own, when built and at set times after |

## 5. What this changes, for the PI
The design of 2026-12-24 holds a stuck flash to 15 % on-time by a circuit of its own: 76 W/m² in all. This one has no such circuit, and a stuck flash goes to the steady level: 86. It is simpler, and the same limits hold in every mode.
**The PI chooses:** this, or both together, or a lower steady level. The light is measured at the eyes' place, in both modes and with the flash line held on, before any animal.

## 6. Still open
- The lamp, and with it the value of the limits (one resistor each) and the capacitor.
- **A fuse that switches off is not a limit that holds.** Either is safe, but one that trips at a harmless peak makes the pictures dark. Which it is, and how it comes back, is settled with wl-xgaze.
- A reading of the lamp's real current, so that a failed limit is noticed (wl-xgaze's XY-046).
- A simulation of the faults in §4 (ngspice) once the parts are named; then the board, drawn beside the eye box's.
- The nearest place the eyes can reach, and the light there.
- **The eye box's guards stay in front of these** (wl-xgaze, 2026-12-27): it ends each flash after 1.15 to 1.40 ms, and can cut the supply. The PI sees both sets as one item, and any change of the lamp, its place or its supply closes the release again.
