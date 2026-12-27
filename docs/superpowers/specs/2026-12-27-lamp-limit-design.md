# The behavior lamps' limit — design on paper

**Status: DRAFT, 2026-12-27. WELFARE.** For XA-009. Nothing is chosen, built or measured, and no value here is approved: **the limit's value is the PI's.** It adds to §5 of
[the Basler changes](2026-12-24-basler-changes.md), whose light figures it uses (COMPUTED there, for lamps of four LEDs at 60 cm). They are worked out again for the lamp chosen.

## 1. What it must do
- No single fault may give steady light at the flash current: a line stuck, cut or shorted, a program that hangs, a failed part.
- It must suit a bought lamp or one of our own, set by the value of a part, never by a program.

## 2. The idea: limit the current that goes into the lamp
**What counts for the eyes over a session is the average light, and that is bounded once the average current is bounded** (§3 says by how much). So the lamp is fed through a current limit that never passes more than steady light may use. The high current of a
flash comes from a capacitor behind that limit. If the lamp is stuck on, the capacitor empties within milliseconds and only the limited current is left.

    24 V -> limit 1, in the eye box -> cable -> limit 2, at the lamp -> capacitor -> LEDs -> current driver (flash or steady level)

- **Two limits in a row, of different kinds,** so that one of them may fail. Each alone holds the average.
- **The mode line then no longer guards the eyes.** In any mode and with any fault of the lines or the driver, the lamp gives at most the steady level.
- **The two lines enter through optocouplers,** so the lines' return touches nothing of the lamp's supply, and lamp current cannot find a way home through it. Each has a diode against reverse voltage.
- **In our own lamp the driver is linear:** what flows in flows through the LEDs, so what is limited is the LEDs' own current.
- **A bought lamp with a switching driver takes power, not current.** 0.6 A at 24 V into 16 V of LEDs can be about 0.8 A in them (90 % efficient, COMPUTED), more than the 0.75 A of §3. Such a lamp gets another, lower
  value, set from its measured light at the highest supply, and a shorted LED does not lower its light.

## 3. Does it work? (COMPUTED; LEDs of 16 V in all ASSUMED)
**Every sum has both lamps at their limit,** one either side, with the eyes at 60 cm. A free head may come nearer, where the light is stronger; that stays the PI's gate.

The flash figure gives 26.7 W/m² for each ampere of average current in both lamps (40 W/m² at 1.5 A). **At a low current, and cold, an LED gives more light for each ampere,** so steady light must not be scaled from the flash.
How much more is read from the LED's own curve once it is chosen, cold and at its brightest grade; the last column takes 20 % more (ASSUMED).

| Each lamp | Average current | Sum with the eye lamp's 70, scaled | The same, steady 20 % brighter |
|---|---|---|---|
| flash, 1.5 A for 1 ms, 100 a second | 0.15 A | 74 | |
| flash, 3 A | 0.30 A | 78 | |
| steady, or any single fault, limit 0.50 A | 0.50 A | 83 | 86 |
| the same, limit 10 % too high | 0.55 A | 85 | 88 |
| limit 0.60 A | 0.60 A | 86 | 89 |
| the same, limit 10 % too high | 0.66 A | 88 | **91, over 90** |

- **So 0.60 A, steady's level in the design of 2026-12-24, may be too high.** 0.50 A is the working figure here. The value is set in the end from the measured steady light, never by scaling, and it is the PI's.
- **The peak of a flash** is another matter than the average. The limits for short exposures are not worked out here; that is done for the lamp chosen, at the highest flash current a failed driver can give, before the PI sees this as built.
- **The capacitor:** a flash of 1.5 A for 1 ms takes 1.5 mC. From 1,000 µF that is a dip of 1.5 V at most, and 0.5 A fills it again in 3 ms, of the 9 ms there are. At 3 A: 3 V, and 6 ms.
- **Stuck on at 1.5 A:** from 24 V down to 18 V, the least the LEDs and driver need, the capacitor holds 6 mC. With 0.5 A coming in it lasts about 6 ms. Then 0.5 A is all there is.
- **Heat:** steady at 0.5 A leaves about 4 W in the driver of each lamp, beside the LEDs' own. The lamp's body has to carry that away.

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
| 24 V off while a line stays high | the capacitor gives light for a few ms more: 4 ms at 1.5 A or 12 ms at 0.5 A down to 18 V, then a fading rest of about as much charge again (ASSUMED: no light below 12 V). A resistor empties it when both lines are low |
| Flash or mode line shorted to 24 V in the cable | the lamp is lit, at most at the steady level. The optocoupler's input has to stand 24 V for good, and so does the box's line driver. The box reads each line back and cuts that lamp's supply when a line it holds low is high (planned by wl-xgaze) |
| Supply off, a line still high | dark once the capacitor is empty: a line feeds only its optocoupler's own diode, never the lamp. The box holds both lines low when the supply is off (wl-xgaze) |
| Capacitor shorted | dark, both limits at work |
| Capacitor open | the flash gets only the limited current: dim, and the pictures say so |
| Supply too high (a failed brick) | both limits and the capacitor must stand the highest voltage it can give, to be stated by wl-xgaze for its input (until then no part at the lamp that stands less than 36 V steady: a margin, not a worked-out figure); the limits hold the same current there, with more heat in the driver |
| The driver's flash level too high | the average holds; the peak is the point in §3 |
| One limit shorted | the other holds |
| Some LEDs shorted | in our own lamp the same average current through fewer LEDs: less light |
| Both limits failed | **not held.** So each is tested on its own, when built and at set times after |

## 5. What this changes, for the PI
The design of 2026-12-24 holds a stuck flash to 15 % on-time at the lamp: 76 W/m² in all. In this one it goes to the steady level, about 83 to 86, and the same limits hold in every mode. In front of it the eye box still ends each flash by a circuit without a program
(at most 17.5 % on-time), so the steady level comes only if that circuit or the cable fails first. wl-xgaze recommends the two together, without a further 15 % circuit at the lamp. **The PI chooses.** The light is measured at the eyes' place,
in both modes and with the flash line held on, before any animal.

## 6. Still open
- The lamp, and with it the value of the limits (one resistor each) and the capacitor.
- **A fuse that switches off is not a limit that holds.** Either is safe, but one that trips at a harmless peak makes the pictures dark. Which it is, and how it comes back, is settled with wl-xgaze.
- A reading of the lamp's real current, so that a failed limit is noticed (wl-xgaze's XY-046).
- **Two limits in a row, at the same value,** may swing against each other or run hot when both limit at once. That pair is simulated first; the one at the lamp may be set a little higher than the box's.
- **Each limit can be tested alone without opening the lamp:** how, is part of the circuit. The box reads each lamp's current, which shows a failed limit only while the lamp asks for more.
- A simulation of the faults in §4 (ngspice) once the parts are named; then the board, drawn beside the eye box's.
- **The lead:** M12, 5 pins, B-coded (the PI, 2026-12-27), female at the box, all five wires connected, about 3 m (ASSUMED). Its shield joins the box's case and is open at the lamp.
- The nearest place the eyes can reach, and the light there.
- **The eye box's guards stay in front of these** (wl-xgaze, 2026-12-27): it ends each flash after 1.15 to 1.40 ms, and can cut the supply. The PI sees both sets as one item, and any change of the lamp, its place or its supply closes the release again.
