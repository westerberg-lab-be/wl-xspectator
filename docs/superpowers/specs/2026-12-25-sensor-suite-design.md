# The sensor suite: what is measured, with what, and by which route

**Status: APPROVED by the PI as a design, 2026-12-25**, with three answers worked in: when the clip can go, where the breath sensor sits, and no
medication note ([decisions.md](../../decisions.md)). **Nothing is ordered or measured, and nothing goes on an animal before the PI approves §5 as
built.** Parts and prices were read on 2026-12-25 at sellers' and makers' pages; single pieces, before tax. **[call]** marks this document's own choice,
**UNVERIFIED** what was not read at its source.

![Wiring](2026-12-25-sensor-suite-wiring.svg)

## 1. What is new

| Signal | For | Live | Sensor |
|---|---|---|---|
| Each heartbeat | stimuli timed to a part of the beat; a covariate for neurons | yes | pulse clip on the ear |
| Each breath | the same | yes | thin temperature probe in front of the nostril, on the juice tube |
| Lever force | effort and vigor | no | load cell in the lever |
| Weight, restlessness | motivation, state | restlessness | load cells under the chair |
| Chair motion | restlessness; does movement explain a result | restlessness | wl-xtilt's box, one signal; no sensor of our own (the PI, 2026-12-27) |
| Nose temperature | arousal over 10 to 30 s; perhaps breath | no | heat camera |
| Heart and breath rate without contact | to replace the clip one day | when proven | radar, face cameras |
| Face, ears, hands, grooming, movement in every image | state and covariates | drowsy, restless | the five cameras |
| Booth climate and door | conditions | no | the multitap's small board |
| Handler (a code, `^H[1-9][0-9]{0,2}$`, such as H3; anything else is refused where it is typed and where it is read), time in the chair, days since the last session, lights on | covariates | no | the session form |

Already saved by others: the eye tracker's unsmoothed 1000/s (wl-xgaze) and the trial events (wl-xcon).

## 2. Devices, at three price levels

| Sensor | Cheap | Middle | Best | Recommended |
|---|---|---|---|---|
| Pulse | **PulseSensor 11574, $31.88** | ADInstruments MLT1060EC, $380 | chip ADPD4101 ($20.08) or AFE4490 ($25.28) and a clip | **cheap**: steady green light, nearly blind to infrared (1 % at 850 to 940 nm, by the detector's graph), used on awake macaques' ears beside neural recording ([Maeda 2018](https://doi.org/10.1371/journal.pbio.2005339)) |
| Breath | Omega 5TC-TT-T-40-36, $149.02 for five | **Physitemp IT-18, $137** | Sensirion SDP816-125PA and a tube, $30.85 | **middle**, used in awake head-fixed macaques ([Kunimatsu 2022](https://doi.org/10.1523/ENEURO.0352-22.2022)); the third beside it as a trial |
| Lever force | Interlink FSR 402, €6.54 | **TE FX293X-100A-0025-L, €23.73** | Omega LC103B-25, €321.21 | **middle**: 111 N, 0.5 to 4.5 V out, about 1 %; it feels push only |
| Chair force | four TE FX292X-100A-0100-L, €22.95 each | **four Seeed 114990100, €9.14 each** | four Omega LC103B-100, €321.21 each | **middle**, with a stiff plate to be made |
| Heat camera | FLIR Lepton 3.5 and USB board, €268 | **Optris Xi 410 LT, €2,450** | FLIR A700, about €14,650 | **middle**: 384 x 240, 25/s, Ethernet, 2.5 W from a battery |
| Radar | **RFbeam K-LC5, €35.59** | Infineon BGT60TR13C board, €144.14, no stock | TI IWR6843ISK-ODS and DCA1000EVM, €1,107 | **cheap**, for the empty-booth test only |

**Recommended set for rig 1: about $270 and €2,800** (ARITHMETIC): the four recommended or trial sensors priced in dollars, and in euros the force cells and their
amplifiers, the heat camera with two network converters, and the radar. The add-on board, the thermocouple amplifier and the mechanical parts are not in it.

**What the search changed**
- **The clip's delay is not constant.** From its 2012 schematic it moves by about 50 ms between 120 and 180 beats a minute (COMPUTED), all of the error
  allowed. The software undoes it, or our own amplifier replaces it. Its true value is measured first, with a flashing test light.
- **The breath probe worked 5 mm inside the nostril, not in front.** In front, where ours will sit, its signal came later. See §5.
- **Radar gave rates over 8 s, not single beats** ([Zhang 2024](https://doi.org/10.1038/s41598-024-63994-w)). No method without contact is known to time single beats of a
  macaque. So "the clip until something better is proven" may mean the clip for a long time.
- **Load cells under a chair show weight and restlessness, not breath or heartbeat:** a chair that is braced properly does not move with a breath (the PI, 2026-12-27).
- **Do not use 77 GHz radar:** the EU rules that were read do not cover this use.

## 3. Routes
- **One add-on board on the multitap** (wl-xmultitap designs it): lever force, pulse, breath, chair force: **four** of the last seven places of its
  link. Three are free since the chair's X, Y and Z were dropped (the PI, 2026-12-27: wl-xtilt has that job): on rig 1 the second breath sensor or the radar can take
  one for a trial. The chair's four cells are added into one signal. Their 0.35 m leads end in a junction box on the chair, from which **two** M12 plugs go to the board, two cells each (ten wires). The shields are joined to the hub's case at the hub's end only, so the plug's shell and the shield are insulated at each sensor and at the junction box.
- **All of them are saved as numbers** by the sync box's computer, about 500 a second, each with its lab time.
- **Pulse and breath also leave the sync box as voltages** (the PI): to the neural recording card and to the camera computer's input card, which then takes six
  signals. The recording card stays the PXIe-6353 with room for a second.
  From the add-on board's input the delay is constant (CALCULATED by wl-sync, its `breakout-rev-b` at 195654d, 2026-12-26; no board exists): to the camera computer 1.26 ms for the pulse and 1.56 ms for the breath probe (about 0.21 ms less with its circuit of 2026-12-27, by wl-xmultitap), up to
  0.02 ms on top, and a slot of 0 to 10 µs that its firmware must hold constant; to the recording card about 0.03 ms less. The sensors' own delays come on top. The two outputs are insulated BNCs, each with its own filter, and no supply may ever be put on them.
- **The camera computer's input card:** six signals, high impedance, set to ±10 V, since -5.0 V ("not measured", at or below -4.90 V) is the very edge of a ±5 V range. The planned MCC USB-1608GX is no longer made. **Proposed [call]: NI PCIe-6341.** From its maker's sheet and shop page, read
  2026-12-26: 16 inputs, 16 bits, ±10 V, 500 kS/s over all channels together (six at 50 kS/s need 300), more than 10 GΩ, a small slot, 1,418 USD, 12 to 13 weeks. **Linux:** NI's compatibility list, read 2026-12-26, supports the PCIe-6341 on Ubuntu 24.04 from its drivers of 2024 Q4 on, and the 2026 Q4 drivers name 6.17 as the least kernel there;
  the USB-6341 is not supported on Linux.
  **Its slot, as wl-xcon proposes for its computer design (not decided; it goes to the PI):** one network card with two 25G ports instead of a camera card and a fiber card, one port for the cameras alone, the other to the rig's switch. The cameras' side allows it: five cameras send about 8.7 Gb/s over one 10G fiber (COMPUTED).
  To prove in the four-hour bench test (XA-008): no picture lost while the other port is busy. The heat camera takes a port of the board itself.
- **Which signals are sent** is chosen when a session opens, saved with it, and fixed until it ends. If the hub's link falls back to half speed, all of them are "not measured".
- **The heat camera** goes by its own fiber to a network port of the camera computer. It needs a free view of the nose: no mirror, no window, so not with the
  stereoscope. About 17 GB an hour before lossless compression (COMPUTED).
  **Its place, as the PI proposed (2026-12-25): right above the front face camera,** about 60 cm away (ASSUMED), 25 degrees up, aimed at the same point. With the 18 degree lens it sees 19 x 12.6 cm at
  0.49 mm a pixel (COMPUTED), beside the front camera's 20 x 17 cm. The front camera's nose point then says where the nose is in the heat picture. From above the nostrils are seen poorly, so this place is for nose
  temperature; breath stays with the probe. The cardboard mock-up checks the place.
- **Finding beats and breaths** runs on the camera computer, in C++. It sends the time of each, or "not measured" with the reason. To follow a beat closely a task
  needs a prediction of the next one; its error is measured before use.
- **A missing sensor warns and the session goes on.** Its data say "not measured", never a number.
- **Labeled first, by one person in a few days (the PI, 2026-12-26):** the points of the eyes, nose, mouth, ears and hands in the list below. The others follow later. **The whole list:** three points on each ear; inner and outer brow; both lids and corners of each eye; both nostrils and the nose tip; lip corners and middles; jaw
  tip; tongue tip; throat; shoulders, elbows, wrists, fingertips; knees and feet. Lab members mark them in the lab's tool.

## 4. Order of work
1. **On the bench, no animal:** the clip's delay with a test light; each sensor's noise in a headstage in saline, on and off; the lamps' effect on the clip; clip, breath sensors and heat camera on a person.
2. **In the empty booth:** the radar test. It passes with no new line in the spectrum and under 5 % more noise, limits set now **[call]**.
3. **The add-on board**, once 1 and 2 say what it must carry.
4. **The animal**, after §5 is approved as built.
Software for beats and breaths starts at once, on simulated signals.

## 5. WELFARE: on or near the animal
**The clip**
- On the ear, not the finger, since a macaque's hands are free and strong. Insulated: no bare metal or circuit touches the skin.
- The multitap runs on batteries, but a USB cable in it is only warned about, not prevented, and it can be strapped to the booth's ground. So the clip's insulation must be
  enough by itself, it is never worn with a USB cable or charger connected, and **a qualified person judges the electrical safety before use.**
- **For the qualified person: two versions of the clip's circuit, reviewed on paper** (calculated, nothing measured): A fed by the hub, B with its own battery and an isolating coupler. Hand on the whole of
  section 7 of wl-xmultitap's `docs/superpowers/specs/2026-12-25-addon-board-design.md` (its commit 7651bcd), not single figures. The person first reads the coupler's data sheet, on which version B's figures rest (UNVERIFIED).
  **B is judged as a separate small board inside the hub's case** (wl-xmultitap, 2026-12-27; not drawn yet), with its screws, wires and the clip's socket, and with version A's places on the add-on board empty.
  After the judgment the PI chooses. **Neither version covers the current between the clip's own leads when its insulation fails, nor the other sensors**, which stay joined to the hub.
- The ear is looked at before and after each session, and the ears take turns by day. A veterinarian sets the longest wear and the clip's force. **No paper found says how macaques take hours of daily wear.**
- Getting used to it comes first, in short steps. A clip that comes off is put back once; then the session goes on without it.

**When the clip can go (the PI: "Easier test").** Heart rate over a few seconds is enough to leave it off in ordinary sessions; it is then worn only when stimuli follow
single beats. The numbers are this document's **[call]**: for one animal, over 10 sessions in a row, the other method's rate over 10 s is within 5 beats a minute of the clip's in at least
95 % of the windows, and it says "not measured" for less than 20 % of the working time. Until then the clip is worn in every session, unless the veterinarian stops it.

**Breath: in front of the nostril only, on top of the juice tube** (the PI). One shaped piece holds the juice tube and, above it, the probe, so that the animal gets one thing in front of its face and
the probe always sits in the same place. It gives way when pushed and is used only in head-fixed sessions. If the signal there is not good enough, the data go to the PI before anything else is tried; nothing goes
inside the nostril. **The piece is stainless steel** (the PI: monkeys break plastic), and so is a guard around the thin probe, which an animal could bite through **[call]**. It is held by the rig and comes in one size (the PI, 2026-12-26), so in some animals the breath signal may be weak; its place is set at the rig for each animal. **From wl-xreward (2026-12-26), for the drawing:** filling and emptying the line never run with an animal at the spout, so moving it away must be easy, and plain to see, while an animal sits there; away from the animal it needs a place where up to about 20 mL a press runs into a cup; and the drawing states the height of the spout's opening above the floor, since a bottle that stands higher can let juice run by itself through a burst or loose tube. This session
designs all of it, the spout included. Steel at the mouth may join the animal electrically to the juice line and the holder, beside electrodes in the brain: how it is kept apart, or tied to one
ground, is settled before anything is made. To find out on the bench: whether juice, licking or the tube's own warmth reaches the probe, and how much later the signal comes than inside.

**The steel spout, as proposed by wl-xreward for the PI's and the qualified person's judgment** (calculated, nothing measured): 316L, bore at least 2 mm, no weld or crevice in it, a rounded opening;
insulated from its holder by a sleeve that also holds when wet, with no metal screw through it, and tied to nothing. Not wired to the recording's ground, which would add a low-resistance path through the
mouth. Before any animal the noise is measured with a dummy load, insulated and, to compare, tied through about 1 megohm.
**The chair cells' zero** can be up to 0.4 N off in three of the four, 1.2 N in the sum, steady (CALCULATED by wl-xmultitap), and is taken from the empty chair. **Only a person can say that the chair is empty:** after a restart in the middle of a session the animal is in it. So a zero is never taken by itself at power-up. The hub sends the raw cells; **our software** takes the zero when a person confirms it, keeps it with its date, and says "not measured" for the weight until there is one (XA-049).
**The breath probe's tip** is counted as bare. Its maker calls the IT-18 "Totally sheathed in chemical resistant Teflon" and "Isolated", which its catalog of 2026 uses in the electrical sense, but gives no resistance or voltage (physitemp.com, read 2026-12-27; it calls the IT-1E with its exposed bead "Isolated" too). And a sheath can be bitten or worn. If a bare tip touched an animal that is joined to the hub's ground, direct current could flow.
CALCULATED by wl-xmultitap for its circuit of 2026-12-27 (drawn and reviewed twice, the board not yet wired; nothing measured): 0.18 µA in use; at most 0.53 with a failed regulator or resistor; 26 to 53 with a failed amplifier; 105 when a shorted resistor, which nothing shows in use, comes before that; 279 with every fault it names together; and 6 to 26 through the contact for the cable's shield if the hub's analog ground opens (1 to 4.2 mA before that contact got 200 kΩ of its own). The person gets its whole section, not this line. Doubling the two input resistors would halve the figures from 26 on, for about twice the noise; that is weighed after test E. **These go to the qualified person; what is acceptable is theirs to say.** The board tells a touch through up to about 100 MΩ and calls it "not measured" (its firmware is
not written). Not caught there: a weaker touch, and the probe's two wires shorted together. Both give a flat line, which our breath finder calls not measured.
**A point of its own for the qualified person:** in the recording booth the juice joins the mouth to earth at the wall's steel union through roughly 1 megohm, with a plastic spout too. If a fault elsewhere put 230 V on
the animal, about 0.1 to 0.45 mA could flow there.

**WELFARE, open: the insulation of the chair cells, the lever's force cell and the breath pressure sensor.** Until it is settled, **the add-on board is not used with an animal** (wl-xmultitap's rule of 2026-12-28, taken here too).
- **Why:** with one sensor's insulation broken and a second contact of the animal with the hub's ground (the clip's ground lead, a touched shield), about 2 mA could flow from a chair cell and about 5 mA from a 5 V sensor on a healthy
  supply, and about 12 mA from a chair cell with the hub's 5 V converter failed (CALCULATED by wl-xmultitap, 1 kΩ for the animal). A series resistor in the supply cannot cure it.
- **What the sheets say** (read 2026-12-28), of new and dry parts, without saying between which parts: chair cells 5,000 MΩ at 50 V, aluminum body; FX293X 50 MΩ at 250 V, steel body; SDP816 nothing. The pressure sensor's air tube would lead
  from the steel piece in front of the face, so a wet tube counts as a path.
- **What the currents compare with:** the standard for medical devices, IEC 60601-1, third edition of 2005, Table 3 (read 2026-12-28 in a university's copy; later amendments not read), allows **direct current of 10 µA in normal use and 50 µA
  with one fault, for every class of contact, on the skin as near the heart,** both from a contact to ground and between two contacts of one device. The higher 100 and 500 µA for skin contacts are for alternating current only. Its reason for
  direct current is damage to tissue. It is written for people, so for an animal this is a comparison; the qualified person names the limit.
- **PROPOSED, for the PI:** two separate insulations, gauge to body and body to chair or lever, each at least 10 MΩ, each measured by itself before first use, once wet, monthly and after each wet cleaning; cable shields and junction box
  the same; the chair's metal not joined to the hub's ground. **This design had said nothing about the chair's metal.** wl-xtilt does not know of any joint of it to a ground either (2026-12-28), so it is **measured before anything is mounted**: from bare chair metal to the booth, the floor, the mains earth and the recording's ground, once connected as in a session and once with the cables off, with no animal in the chair.
- **Count the chair's metal as joined to the hub's ground,** whatever is measured: one failure does it, such as chair metal on the bare shell of wl-xtilt's BNC plug or a wet film to a screw, and its cable leads to the hub (wl-xtilt,
  2026-12-28). An animal that touches the chair then has the second contact already, so the sensors' own insulations have to hold alone.
- **Test I also measures** the capacitance across each 5 V sensor's supply, unpowered, before two of them share one: with one cable shorted, a capacitor inside one could swing the other below its limit.

**Light and radio.** The heat camera adds no light. The clip's green light is weak and covered. The radar points at the chest, never at an open chamber.

## 6. Still open
- The strongest pull of our animals and the weight of the chair. Both can be measured here.
- The heat camera's shutter clicks and stops the picture; how loud and how long is not published. Whether an EU export rule applies is UNVERIFIED.
- An amplifier for the breath probe that is in stock.
- **Parts and plugs follow the lab's standards of 2026-12-27** (wl-orchestrator, `learnings/device-standards.md` and `registry/parts.yaml`): a sensor's plug is an M12 with 8 pins, or an M8 where that is too big, and
  no part of either is chosen yet. Two exceptions, by the board's design: the clip has a plug that fits no other socket (the PI, 2026-12-27), and the breath probe keeps its own type T plug; amplifiers are preferred that DigiKey has in stock, with a data sheet and a simulation model. Where the shield is joined matters here, since many of these plugs join it to the shell.
- **The contacts of the M12 plugs** stand in one place only, the add-on board's design (wl-xmultitap, its section 3, "Sockets"); they changed on 2026-12-28, and no lead is made to an earlier table. The sockets have no
  capacitor for the force cell and the pressure sensor, so what a sensor needs sits at its own end. **The SDP816 gets none for now.** Its sheet (read 2026-12-28) names none for the supply, and one would do harm: with the
  supply wire shorted to ground, 100 nF at the sensor swings to about −4.9 V for a microsecond (COMPUTED by wl-xmultitap), and the sensor bears −0.3 V. A Schottky diode alone leaves about −0.4 to −0.5 V. If test I shows that it needs the
  capacitor, it comes with 10 Ω ahead of it and a Schottky across it, simulated first. The FX293X's sheet names none either; test I looks at both, supply and noise, with the real lead. The chair's cells get 2.39 V, measured by the hub, so the weight does not depend on it.
- **The recording card has no speed to spare:** 20 inputs at 50 kS/s are exactly its 1.000 MS/s. wl-sync checks whether the card and SpikeGLX allow it, and has to bring a fallback if not.
- Whether the recording computer's chassis has a free slot, and whether the camera computer has room for the heat camera's network port.

**Out, by the PI's choice:** sleep, saliva, ultrasound, carbon dioxide, light color, the other day notes, health and medication among them (asked twice).
