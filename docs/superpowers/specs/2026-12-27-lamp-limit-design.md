# The behavior lamps' limit — design on paper

**Status: DRAFT, 2026-12-27. WELFARE.** For XA-009. Nothing is built or measured. **Decided by the PI on 2026-12-27, as a design:** the lab builds the lamp, with a Basler light's interface, and the current limit of §2 keeps it safe. **The limit's value and the measured light stay the PI's,** before any animal. It adds to §5 of
[the Basler changes](2026-12-24-basler-changes.md), whose light figures it uses (COMPUTED there, for lamps of four LEDs at 60 cm). They are worked out again for the lamp chosen.

## 0. Changed on 2026-12-27: Thorlabs' complete units, three a lamp, more if needed
The PI's choice. **The figures of §3 below are for the OSRAM LED and are worked out again** with the circuit; the principle of §2 stays. [The parts and the light](../../research/2026-12-27-lamps-thorlabs.md).
- **Rows of three units in series,** 1 A at most, 8.3 V. A lamp has one row, and places for a second.
- **The limit counts the average current of all rows together,** about 0.9 A a lamp (placeholder). A second row then brightens the flash and never the average, and no part of the limit is changed when it is added. With six units on for good at 1 A the lamps add 12.7 W/m² typical; at 0.9 A,
  10 % too high and units 40 % brighter than typical (ASSUMED, the maker gives no highest figure), 17.7: 89.1 with the eye lamp at fault.
- **Driver and limits in one box a lamp;** the units plug into it with Thorlabs' own 4-pin M8, and the lamp's 24 V lead keeps Basler's 4-pin M8. **The PI chose labels and a written check** over different plugs (2026-12-27). What the labels then have to prevent (COMPUTED by wl-xgaze, nothing measured):
  - our 24 V lead on a loose LED: dark, since pin 2 is empty, but the LED's memory chip may be damaged;
  - an M850LP1 in our row, no lens: less light than an M940L3, but at 850 nm;
  - **the eye lamp with its lens on our driver, steady: 45 to 115 W/m², up to 128 with the limit 10 % high. No limit stops this,** and the eye lamp's identity check does not either, since our driver does not look for it. Open: whether our driver can tell its own units;
  - an M940L3 behind the eye lamp's lens: up to about 250 W/m². The eye lamp's identity check is to keep this dark.
- **The labels,** the same words on both sides of a joint, at both ends of a lead and on each unit's own cable, which comes without one: "24 V, BEHAVIOR LAMP" and "BARE LED 940 nm, BEHAVIOR LAMP, 1 A MAX". The eye lamp's say "EYE LAMP" (wl-xgaze's to word). The lamp's name is on each because "bare LED" alone fits both lamps, and that is the dangerous swap.
- **The written check** is a step of the setup page, before the 24 V is switched on: each label read against its partner, unit by unit, at every assembly and whenever a lamp was unplugged. The page is written with the lamp (XA-046).
- **No lens on our units.** Their thread takes one, and a lens at a wrong distance can make a small, very bright image of the chip: by wl-xgaze's sums for its own lamp several times the lasting limit for people's retinas, in under a second, with no current limit to stop it. A flat cover does not do that. If the pictures need more light, a second row comes first.
- **Any unit added or moved: the light at the eyes is measured again,** and the PI sees it before an animal. A lens would need a design of its own, with its distance fixed for good.
- **The circuit is worked out, PROPOSED:** [the lamp's driver and its two limits](2026-12-27-lamp-circuit.md), with its simulated tables. What it changes here:
  - **Limit 1, in the box: 0.92 A, by tolerance 0.87 to 0.98 A** (the eye box's side, calculated, not measured). **Limit 2, in the lamp, is always the lower one:** under 0.86 A with all else the lamp draws; 0.76 A nominal, 0.72 to 0.80 A. Limit 2 sets the steady level, and limit 1 is
    the backup. This replaces "0.9 A for both" above and "the one at the lamp may be set a little higher" in §6.
  - **Start:** the box's output climbs to 24 V in 0.13 to 0.34 s, and it takes up to 2,200 µF in the lamp (its side, calculated); this lamp has 1,330. It holds the trigger low for its first 0.5 s, and the lamp by itself stays dark until its supply has been up for
    300 ms, also when the trigger is already high.
  - **The highest voltage at the lamp's socket is 28.3 V,** for as long as the 24 V supply's fault lasts (its side, calculated and simulated). Every part stands 36 V.
  - **Heat:** one row in steady leaves about 12 W in the lamp's driver box at 24 V.
  - **Whether the driver can tell its own units** is worked out there in §8 and is not decided.

## 1. What it must do
- No single fault may give steady light at the flash current: a line stuck, cut or shorted, a program that hangs, a failed part.
- It must suit a bought lamp or one of our own, set by the value of a part, never by a program.

## 1a. The interface: a Basler Light, run by its trigger
From the maker's pages (docs.baslerweb.com, "Basler Light" of revision 05 and later, read 2026-12-27). Its bars have a driver of their own and an M8 plug with 4 pins, male, on the housing:

| Pin | Basler Light | Our lamp |
|---|---|---|
| 1 | 24 V ± 5 % | the same |
| 2 | not connected | not connected; **never LEDs,** since an outside controller could then feed them past our limits |
| 3 | trigger: over 2.8 V on, under 1.4 V off | the same; open or cut = off, by a pull-down |
| 4 | ground | the same |

- **One line does both modes:** short pulses are flashes, held on is steady light. There is no mode line. Steady light is what the current limit lets through, so **the limit is the steady level.**
- **Not taken over:** the maker's own data protocol on pin 3 (SLP), by which a camera finds and dims a light. No setting from outside can change our lamp's light.
- **At the eye box the socket stays the M12 B-coded** (the PI, 2026-12-27), which nothing else in the lab uses; the lead goes from it to an M8 with 4 pins at the lamp. A 4-pin M8 at the box is not used, since a sensor's plug could have fitted and got 24 V. (The lab's list is to keep the 4-pin M8 for lamps alone, from 2026-12-27 on.) Pins at the box: 1 = 24 V, 2 = trigger, 3 = ground, 4 = empty, 5 = ground in the box and open in the lead. The lead is labeled at both ends.
- **A real Basler light in its place** lacks the second limit and was found at 850 nm only, not 940. It is another lamp, and closes the release until the PI has seen it measured.

## 2. The idea: limit the current that goes into the lamp
**What counts for the eyes over a session is the average light, and that is bounded once the average current is bounded** (§3 says by how much). So the lamp is fed through a current limit that never passes more than steady light may use. The high current of a
flash comes from a capacitor behind that limit. If the lamp is stuck on, the capacitor empties within milliseconds and only the limited current is left.

    24 V -> limit 1, in the eye box -> cable -> limit 2, at the lamp -> capacitor -> LEDs -> current driver (flash level)

- **Two limits in a row, of different kinds,** so that one of them may fail. Each alone holds the average.
- **So no mode line has to guard the eyes.** With any fault of the line or the driver, the lamp gives at most the steady level.
- **The trigger enters through a diode and a resistor** that stand 24 V for good, so with the ground cut no lamp current goes home through the trigger line. (Ground is shared, as in the maker's light; there is no return of its own for the line.)
- **In our own lamp the driver is linear:** what flows in flows through the LEDs, so what is limited is the LEDs' own current.
- **A bought lamp with a switching driver takes power, not current.** 0.6 A at 24 V into 16 V of LEDs can be about 0.8 A in them (90 % efficient, COMPUTED), more than the 0.75 A of §3. Such a lamp gets another, lower
  value, set from its measured light at the highest supply, and a shorted LED does not lower its light.

## 3. Does it work? (COMPUTED; the capacitor's figures with LEDs of 16 V in all, ASSUMED)
**Every sum has both lamps at their limit,** one either side, with the eyes at 60 cm. A free head may come nearer, where the light is stronger; that stays the PI's gate.

**The LED:** ams OSRAM SFH 4728CS, four in each lamp (its data sheet of 2026-04-02). On the beam's axis it gives 1.5 W/sr at 1 A, typical, and 1.8 in its brightest grade. At 0.5 A it gives about 5 % more for each ampere than at 1.5 A (read from the graph), and cold about 3 % more. So with all
eight LEDs aimed at the eyes: **33 W/m² for each ampere typical, 43 at worst.** 

**The eye lamp** gives at most 65 W/m², and 71.4 if it is the one at fault (the PI, 2026-12-27, passed on by wl-xgaze; it was 70 before). One fault at a time is counted. The hardest case is then the eye lamp's fault while ours are in steady: 18.6 are left, 0.43 A at worst. A limit that may be 10 % off is therefore set to **0.38 A**.

| Each lamp | Average current | Sum, eye lamp in order (65): typical, worst | Sum, eye lamp at fault (71.4): typical, worst |
|---|---|---|---|
| flash, 1.5 A for 1 ms, 100 a second | 0.15 A | 70, 71 | 76, 78 |
| flash, 1.5 A at the eye box's worst on-time, 17.5 % | 0.26 A | 74, 76 | 80, 83 |
| steady, or one lamp's fault counted for both, limit 0.38 A | 0.38 A | 78, 81 | 84, 88 |
| the same, limit 10 % too high | 0.42 A | 79, 83 | 85, **89.5** |

- **Steady light is thereby weaker than the 0.6 A of 2026-12-24,** by more than a third. The value is set in the end from the measured steady light, never by scaling, and it is the PI's.
- **Voltage:** four of them need 11 V at 1.5 A, 13.4 at most, so more is left for the driver than with the 16 V assumed below.
- **The peak of a flash** is another matter than the average. The limits for short exposures are not worked out here; that is done for the lamp chosen, at the highest flash current a failed driver can give, before the PI sees this as built.
- **The capacitor:** a flash of 1.5 A for 1 ms takes 1.5 mC. From 1,000 µF that is a dip of 1.5 V at most, and 0.38 A fills it again in 4 ms, of the 9 ms there are. At 3 A: 3 V, and 8 ms.
- **Stuck on at 1.5 A:** from 24 V down to 18 V, the least the LEDs and driver need, the capacitor holds 6 mC. With 0.38 A coming in it lasts about 5 ms. Then 0.38 A is all there is.
- **Heat:** steady at 0.38 A leaves about 5 W in the driver and limit of each lamp (24 V less 11 V), beside the LEDs' own. The lamp's body has to carry that away.

## 4. Faults

| Fault | What follows |
|---|---|
| Flash line stuck high, or a driver that conducts always | the limited current: at most the steady level |
| Flash line cut, or the box unpowered | dark |
| Ground cut | dark: a diode in the trigger's input keeps lamp current from going home through the line |
| Flash line on for 1.40 ms in every 8.0, the worst the eye box lets through | 1.5 A for 17.5 % is 0.26 A: 7 W/m², 77 in all. The limit does not shorten the flash; it holds the average, whatever the on-time |
| 24 V back after the hand switch, trigger low | dark until a line rises, with the capacitor empty or full |
| 24 V off while a line stays high | the capacitor gives light for a few ms more: 4 ms at 1.5 A or 16 ms at 0.38 A down to 18 V, then a fading rest of about as much charge again (ASSUMED: no light below 12 V). A resistor empties it while the trigger is low and the supply is off |
| Trigger line shorted to 24 V in the cable | the lamp is lit, at most at the steady level. The lamp's trigger input has to stand 24 V for good, and so does the box's line driver. The box reads each line back and cuts that lamp's supply when a line it holds low is high (planned by wl-xgaze) |
| Supply off, a line still high | dark once the capacitor is empty: the line feeds only the input's resistor, never the lamp. The box holds it low when the supply is off (wl-xgaze) |
| Capacitor shorted | dark, both limits at work |
| Capacitor open | the flash gets only the limited current: dim, and the pictures say so |
| Supply too high (a failed brick) | both limits and the capacitor must stand the highest voltage it can give, to be stated by wl-xgaze for its input (until then no part at the lamp that stands less than 36 V steady: a margin, not a worked-out figure); the limits hold the same current there, with more heat in the driver |
| The driver's flash level too high | the average holds; the peak is the point in §3 |
| One limit shorted | the other holds |
| Some LEDs shorted | in our own lamp the same average current through fewer LEDs: less light |
| Both limits failed | **not held.** So each is tested on its own, when built and at set times after |

## 5. Decided by the PI on 2026-12-27, as a design
**"Limit the current":** two limits in a row, and in front of them the eye box's own circuit that ends each flash. This replaces the 15 % on-time circuit at the lamp of 2026-12-24. The PI was told: at most 90 W/m² in all when a lamp stays on, about 83 with typical LEDs, calculated for the
brightest grade at 60 cm, with the eye lamp at 70. The eye lamp's later levels keep both figures, with the limit at 0.38 A. The light is measured at the eyes' place, in both modes and with the trigger held on, before any animal.

## 6. Still open
- **Steady mode at the eye box, as wl-xgaze plans it:** the trigger comes from the circuit that ends each flash, unless a second, separate signal allows "held on". That signal rests at off, has its own guard and is set only before a session. If it fails on, the limits hold. The box cuts the supply when the trigger is high and should not be.
- **Capacitors straight across 24 V:** ceramic ones with soft ends, away from screws and edges (the lab's rule); how hot a cracked one gets at the current that limit 1 lets through is worked out.
- The value of the limits (one resistor each), after measuring, and the capacitor.
- **A fuse that switches off is not a limit that holds.** Either is safe, but one that trips at a harmless peak makes the pictures dark. Which it is, and how it comes back, is settled with wl-xgaze.
- A reading of the lamp's real current, so that a failed limit is noticed (wl-xgaze's XY-046).
- **Two limits in a row, at the same value,** may swing against each other or run hot when both limit at once. That pair is simulated first; the one at the lamp may be set a little higher than the box's.
- **Each limit can be tested alone without opening the lamp:** how, is part of the circuit. The box reads each lamp's current, which shows a failed limit only while the lamp asks for more.
- A simulation of the faults in §4 (ngspice) once the parts are named; then the board, drawn beside the eye box's.
- **The lead:** M12, 5 pins, B-coded (the PI, 2026-12-27), female at the box, all five wires connected, about 3 m (ASSUMED). Its shield joins the box's case and is open at the lamp.
- The nearest place the eyes can reach, and the light there.
- **The eye box's guards stay in front of these** (wl-xgaze, 2026-12-27): it ends each flash after 1.15 to 1.40 ms, and can cut the supply. The PI sees both sets as one item, and any change of the lamp, its place or its supply closes the release again.
