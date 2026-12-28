# Pulse and breath sensors for an awake, head-fixed macaque

All sources read 2026-12-25. Prices are single-unit, before tax and shipping. Nothing was ordered and nobody was contacted.
**[F]** full text or data sheet read. **[A]** abstract only. **[S]** seen only in a search result's text. **[C]** my calculation. **UNVERIFIED** = not read at a source.

## Answer

| | Recommended | Why | Price |
|---|---|---|---|
| Heartbeat | **PulseSensor, SparkFun/DigiKey 11574**, on the ear, with the board correcting its delay | Steady (not switching) green light, nearly blind to infrared, analog, and the only waveform sensor I found used on awake macaque ears | $31.88 |
| Breath | **Physitemp IT-18** fine thermocouple (sold as ADInstruments MLT1401) | Used in awake, head-fixed macaques, touching nothing | $137.00 |
| Breath, second input | **Sensirion SDP816-125PA** with a small tube | No electronics or metal at the face, faster. Not proven in monkeys | $30.85 |

**The main catch.** The PulseSensor's own circuit does not have a constant delay. From its published 2012 schematic, the basic wave is shifted about 15 ms early at 120 beats/min and about 35 ms late at 180 [C]. That 50 ms swing is as large as the error allowed. It can be undone in software because the circuit is fixed and linear, or avoided by a flat amplifier of our own using the same light and detector. Measure it with a flashing test light first. The current version may differ from that schematic.

## 1. Heartbeat

### Candidates

| | Cheap: PulseSensor 11574 | Middle: ADInstruments MLT1060EC, ear clip | Best on paper: front-end chip plus clip (ADPD4101 or AFE4490) |
|---|---|---|---|
| Out | Analog waveform, centered on half the supply, 0.3 V to supply [1] | Analog waveform; volts and bandwidth not on the page [6] | Digital waveform. AFE4490: 22 bit, SPI, 62.5 to 5000 samples/s [8]. ADPD4101: I2C (its twin ADPD4100 is SPI), up to 9 kHz [9, S] |
| Light | Green, reflected, **steady** through a 470 ohm resistor [2]; exact color UNVERIFIED | Infrared; wavelength UNVERIFIED | Your choice of LEDs, **pulsed** |
| Delay | Varies with heart rate, see above | UNVERIFIED | Small and fixed by its settings |
| Supply | 3 to 5.5 V, 3 to 4 mA [1] | 5 V [7, S]; current UNVERIFIED | AFE4490: 2.0 to 3.6 V receive, 3.0 to 5.25 V LED side, about 1 mA plus LED current [8]. ADPD4101: 1.8 V [9, S] |
| Lead, weight | 61 cm, 3 wires [1]; weight UNVERIFIED | 1.3 m [6]; weight UNVERIFIED | Depends on the clip |
| Price, stock | $31.88, 285 in stock, DigiKey [3] | $380.00, maker's site; stock not shown [6] | ADPD4101BCBZR7 $20.08, 705 in stock; test board EVAL-ADPD4100Z-PPG $137.07, 18 in stock; AFE4490RHAT $25.28, 252 in stock [S]; all DigiKey [10] |
| Awake macaques | **Yes**, two papers, below | None found | None found |

**Also looked at**
- *BIOPAC TSD200C ear clip*: 860 nm (+/-60), 20 mV peak to peak, 6 V at 5 mA, 4.5 g, 3 m shielded lead [11, sheet of 2012]. A good electrical model, but its band covers the 850 nm lamps. Price not found.
- *Shimmer optical pulse ear clip*: $49 on the maker's page, amplifier on board; electrical details not published there [12].
- *Generic infrared ear clip, 3.5 mm plug* (Probots data sheet): bare LED (10 to 20 mA) and phototransistor, 40 to 150 mV pulse [13]. It can run on steady light, but it sees infrared and has no safety data.
- *Nonin Xpod 3012LP with 8000Q2 ear clip*: digital waveform output, under 35 mW at 3.3 V [14], rated type BF [14b]. Rejected as first choice: sample rate and delay are not on the pages I could read, and the 8000Q2 is for subjects over 40 kg [S]. The clip alone costs about $338 [S].
- *Veterinary tongue clip on the ear* (Nonin LifeSense monitor): accepted by awake, head-restrained macaques in a chair, but logged only 4 times a second [15, F]. A useful source of a **clip shape**; exact part number not given.

### Evidence on macaques
- **Maeda et al. 2018** [16, F]: PulseSensor at the ear in three rhesus (9 to 13 kg), in a chair, in an electrically shielded room, during amygdala neuron recording. It gave heart rate from beat intervals.
- **Anand et al. 2024** [17, F]: the same maker's sensor on the earlobe, in six task-free sessions, alongside brain recordings.
- **Unakafov et al. 2018** [18, F]: ear probe with a Medlab monitor on awake rhesus. It showed only a 5 s average.
- None of these passages says how the animals took the clip, how long it was worn, or whether it added noise. **Hours of daily wear is untested in what I found.**
- For a finger, I found no awake recording. One paper says finger clips are unsuitable for awake primates [19, F]. **Use the ear.**

### Living with the lamps and cameras
- **PulseSensor.** The detector (APDS-9008) answers mainly from about 500 to 650 nm, and its graph shows only about 1% response at 850 to 940 nm [4]. That is the strongest reason to choose it. A bright lamp at 1% can still matter, so shade the clip with an opaque cover. Its green light should not reach a camera behind an infrared-pass filter; unfiltered cameras will see it.
- **Infrared clips** (ADInstruments, BIOPAC, generic). Steady 850 nm adds an offset that changes when the head moves. The 100-per-second 940 nm flashes can be filtered out only if the detector never saturates. Their own light may glow in the face cameras.
- **Front-end chips.** They measure and subtract the background between pulses. ADPD4101 claims 60 dB rejection up to 1 kHz [9, S]. The AFE4490's correction is limited to 10 uA of background current [8]. If one is used, pulse at a rate locked to the lamps and cameras.
- **Neural noise.** Steady light carries no switching edges. Pulsed LEDs switch tens of mA at rates inside the spike band. This is reasoning, not a measurement: test with a probe in saline.

**Filter for the board** [C]: a 4th-order Bessel low-pass at 20 Hz gives a constant 17 ms delay and cuts 100 Hz by 42 dB.

## 2. Breath

| | Cheap: Omega 5TC-TT-T-40-36 | Middle: Physitemp IT-18 (ADI MLT1401) | Best: Sensirion SDP816-125PA |
|---|---|---|---|
| Kind | Bare fine thermocouple, type T, 40 gauge | Thermocouple sealed in Teflon, 0.65 mm | Thermal flow sensor reading pressure through a tube |
| Out | Microvolts | Microvolts | Analog, 10 to 90% of supply, 0.5 mV noise [24] |
| Speed | UNVERIFIED | Time constant 0.1 s [21] | Under 5 ms [24], plus the tube |
| Supply | None; needs an amplifier | None; needs an amplifier | 2.7 to 5.5 V, 3.8 mA (5.5 max) [24] |
| Size | 91 cm lead | 1.0 m lead [21] | 29 x 18 x 27 mm [S], 6 g [24], **away from the head** |
| Price, stock | $149.02, sold as a five-pack [S], 5 in stock. Type K twin: $159.35, 129 in stock [20] | $137.00, maker's site; stock not shown [21] | $30.85, 1,000 in stock, DigiKey [25] |
| Monkeys | None found | **Yes** | None for a pressure waveform |

**Also looked at**
- *IT-23*: 0.005 s, 0.28 mm tip, $143.20 on sale, "rather fragile" [22, S]. The best upgrade if IT-18 is too slow.
- *Amphenol B05 glass bead thermistor*: 0.13 mm, 0.12 s in still air, 0.045 mW per degree [23]. Bigger signal, but fragile glass near a face. No stocked part number found.
- *Honeywell AWM2100V flow sensor*: 3 ms, but needs 10 V and 30 mW, and is not stocked at DigiKey (50-piece price $232.22 each) [26].
- *Hot wires*: I did not pursue them. A heated wire near a nostril adds a burn hazard with no benefit here.

### Evidence on macaques
**Kunimatsu et al. 2022** [27, F] used the IT-18 with a BAT-12R thermometer. Heads were fixed and nothing touched the animal. Licking for reward did not disturb the signal, and no monkey removed the probe. All five pulled off a chest band. Three limits matter:
- **In awake sessions the tip sat 5 mm inside the nostril**, not in front of it. In front, the delay was longer.
- Breath onset showed about 100 ms late, and the delay grew with body weight. It must be measured for each animal.
- At awake breathing rates (30 to 50 a minute) a 0.1 s sensor lags by 92 to 97 ms and keeps 89 to 95% of the signal [C]. That is about 5 to 8% of a breath, which is fine for timing to part of the cycle.

For the tube, awake chaired macaques accepted a plastic tube in front of one nostril for carbon dioxide sampling [15, F]. That supports the placement, not the pressure signal.

### Lamps and other risks
- **Thermocouples** are electrically quiet, but lamps warm them. Steady light gives an offset, and 100 Hz flashing is smoothed away by the IT-18. Shade the tip. A bare bead can become an electrical path if it gets wet, so prefer the sealed IT-18.
- **SDP816** cannot see the lamps. In its two-way setting, 1 Pa gives about 173 mV at 5 V, but the response is a square-root curve that software must undo [C, from 24]. It is rated for **non-condensing** gas, so breath moisture is the main worry. The maker says 1 m of 3/16 inch tube costs under 1% error [28, S]; thinner tube costs more. The pressure a macaque makes just outside the nostril is **unknown** and may be too small. Try it on a person first.

## 3. What the literature says

**(a) Pulse delay.** I found no macaque numbers. In people, from the heart's electrical beat to the foot of the pulse: ear 133 ms, thumb 199 ms, beat-to-beat variation 2.8% and 2.2%, so about 4 ms at rest [29, A via S]. The delay also includes the heart's own preparation time, which grew by 30 ms during straining [30, F]. So expect a steady few ms at rest and shifts of tens of ms with arousal, which is exactly when tasks may differ. **Time to the foot of the wave, not its peak**: clip pressure moves the finger's peak timing twice as much as the foot [31, F]. The one-time check against a trusted sensor should measure this delay per animal.

**Rates to expect.** Heart: 120 to 180 beats/min awake [32, F, citing others], about 140 average [18], about 130 resting [33, F]; allow 90 to 300 [18]. Breath: 30 to 50 a minute [32].

**(b) Skin.** In 18 patients, probes up to 43 C for 8 hours were judged safe on **well-perfused** skin, though one patient had a mild mark at 43 C; US rules then capped probes at 41 C [34, A]. A clip that presses hard reduces blood flow, so that margin does not carry over. Nonin says to check the skin every 6 to 8 hours [35], for people. The PulseSensor uses at most about 20 mW in total [C], so heating should be small; measure it. For an animal that cannot complain, I suggest inspecting the ear before and after every session, changing ears daily, and setting a wear limit with the veterinarian. That is judgment, not a published rule.

**(c) Electrical safety.** IEC 60601-1 is written for people, so this is by analogy, and I did not read the standard itself. For parts that may reach the heart (type CF), leakage is limited to 10 uA normally and 50 uA with one fault [36, S]. A brain electrode also bypasses the skin, so use that strictest class. **Added 2026-12-28, read in the third edition of 2005, Table 3: for direct current the 10 and 50 uA hold for every class, skin contacts included; only the limits for alternating current are higher there.** Later amendments were not read. A TI application report says patient monitors need isolation up to 5 kV to break ground loops and stop leakage through the body [37, S]. In practice:
- battery only; never charge, or plug in anything mains powered, while the animal is connected;
- **one** ground path to the animal, through the neural system; every sensor insulated from skin;
- insulate the PulseSensor's bare circuit. Its maker requires this and warns against mains-powered computers [5];
- a series resistor in every line toward the animal (5 V through 510 kilohm is under 10 uA [C]) where the signal allows it. Supply lines cannot have one, so they rely on insulation and isolation;
- optical fiber or an isolator between the hub and anything outside the booth.

**(d) Chair motion.** A bed study used the ADXL355, the digital twin of the ADXL354 [38, F]: 23 people, 62 samples/s, heartbeat band 3 to 15 Hz, breath band 0.15 to 0.4 Hz. Average error was 2.24 beats/min and 1.52 breaths/min. A mattress sensor also gave heartbeat [39, F]. **I found nothing on a monkey in a chair**, and a macaque is far lighter.
- *Bandwidth to record:* 0.1 to 50 Hz, at 250 samples/s or more. Macaque breath sits at 0.5 to 0.8 Hz, and heartbeat at 2 to 3 Hz with overtones [C].
- *Noise:* the ADXL354's 20 ug/rtHz [40] gives about 69 ug rms over 3 to 15 Hz and 19 ug over 0.1 to 0.9 Hz [C]. Whether a macaque's heartbeat exceeds that in a heavy chair is unknown. Breath is the likelier success. Expect licking and lever use to swamp both.
- ADXL354BEZ: $70.28, 318 in stock, DigiKey [S].

## 4. Not known, and how to settle it
1. PulseSensor's true delay in the current version: test light and scope.
2. Noise added to neural recordings by each sensor: probe in saline, sensor on and off.
3. Leakage from the real lamps into the clip: clip on a person under the lamps.
4. Whether the breath sensors work **outside** the nostril: a person first, then one session per animal after approval.
5. Whether animals accept hours of ear-clip wear, and what clip force is safe.
6. A suitable thermocouple amplifier in stock: AD8497ARMZ has none until August 2027 ($9.53) [41]; INA333AIDGKR showed none until February 2027 ($6.02) [S].

## 5. What the board must provide

| Device | Signals | Range | Bandwidth | Supply | Connector | Isolation |
|---|---|---|---|---|---|---|
| **PulseSensor 11574** | 1 analog | 0.3 V to supply, centered at half | Record 0 to 50 Hz, 500+ samples/s; no extra high-pass | 5 V, 4 mA, own low-noise regulator (the LED runs straight from it) | 3-wire header at the sensor; use a locking 3-pin on the board | Insulated from skin; battery side only |
| **Own flat pulse front end** (same light and detector) | 1 analog | 0 to 5 V, offset kept | 0 to 20 Hz, Bessel, 17 ms fixed | 5 V, about 5 mA | Same 3-pin | Same |
| **Pulse chip option** (AFE4490) | SPI (4 lines) + ready + sync | Digital | Up to 5000 samples/s, locked to the lamps | 3 V quiet, about 1 mA; 5 V for LEDs | Shielded 4-wire to clip; chip on the board, **no bus near the head** | Same; leave unfitted at first |
| **IT-18 thermocouple** | 1 differential, microvolts | About +/-0.5 mV in; gain about 1000 to 0 to 5 V | 0 to 20 Hz, 100+ samples/s | Amplifier only, under 1 mA | Type T miniature socket (plug type UNVERIFIED) | Sealed tip; series resistors in both lines |
| **SDP816-125PA** | 1 analog | 0.5 to 4.5 V at 5 V supply | 0 to 100 Hz, 250+ samples/s | 5 V, 5.5 mA max; read its supply too (output scales with it) | 4-pin on the board; tube port at the panel | None through the tube if kept dry |
| **ADXL354BEZ** (chair) | 3 analog | 0.9 V +/-0.8 V at +/-2 g (1.8 V reference) | 0.1 to 50 Hz, 250+ samples/s; 32 kilohm output, so buffer it | 2.25 to 3.6 V, 0.15 mA | Locking 5-pin or more, shielded | Fixed to the chair, not the animal; avoid a second ground |

Total: **6 analog inputs** (pulse, breath temperature, breath pressure, three chair axes), 16 bit, sampled on one clock, about 15 mA at 5 V before the pulse chip.

## Sources
1 cdn-shop.adafruit.com/product-files/1093/Pulse+Sensor+Data+Sheet-2018.pdf · 2 cdn.sparkfun.com/datasheets/Sensors/Biometric/PulseSensorAmpd%20-%20Schematic.pdf · 3 digikey.com/en/products/detail/sparkfun-electronics/11574/5762397 · 4 docs.broadcom.com/doc/AV02-1169EN (Fig. 2) · 5 cdn.sparkfun.com/datasheets/Sensors/Biometric/PulseSensorAmpedGettingStartedGuide.pdf · 6 adinstruments.com/products/ir-plethysmographs · 7 adinstruments.com/support/knowledge-base/what-pin-assignment-ir-plethysmograph · 8 ti.com/lit/ds/symlink/afe4490.pdf · 9 analog.com, adpd4100-4101.pdf · 10 digikey.com items 13146530, 13146542, 3907577 · 11 seas.upenn.edu/~belab/equipment/Biopac_sensors/SS4LA_Pulse.pdf · 12 shimmersensing.com/product/optical-pulse-ear-clip · 13 probots.co.in/technical_data (Heart Rate Sensor Ear Clip) · 14 nonin.com/wp-content/uploads/M-20-128-02_Xpod-Feature-Sheet_vf.pdf · 14b nonin.com/support/xpod · 15 Suminski 2023, doi 10.1186/s42234-023-00111-8 · 16 doi 10.1371/journal.pbio.2005339 · 17 doi 10.1093/cercor/bhae473 · 18 doi 10.1371/journal.pone.0202581 · 19 Tiplady 2025, doi 10.1177/00236772251318910 · 20 digikey.com items 25635365, 25629642 · 21 adinstruments.com/product-add-to/176 · 22 thermoworks.com/products/it-23 · 23 amphenol-sensors.com, Type B · 24 SDP8xx analog data sheet v1 (2018), copy at cdn.components.ru/media/PDF/8041074.pdf · 25 digikey.com item 6605490 · 26 farnell.com/datasheets/2012925.pdf; digikey.com item 1249023 · 27 doi 10.1523/ENEURO.0352-22.2022 · 28 forum.digikey.com/t/5207 · 29 Allen & Murray 2000, doi 10.1049/ip-smt:20000846 (listings differ on 20 or 30 subjects) · 30 He 2015, doi 10.1109/tbme.2015.2459061 · 31 Block 2020, doi 10.1038/s41598-020-73143-8 · 32 Zhang 2024, doi 10.1038/s41598-024-63994-w · 33 PMC5346348 · 34 Greenhalgh 2004, doi 10.1097/01.bcr.0000138295.63830.90 · 35 Nonin 8000Q2 quick guide 9477-101-01 (life-assist.com copy) · 36 psu.deltaww.com, leakage current note · 37 ti.com/lit/an/sloa285a · 38 Boiko 2023, doi 10.3390/s23115351 · 39 doi 10.3390/s20185438 · 40 ADXL354 data sheet, early copy at zeuthen.desy.de (current sheet says 22.5 [S]) · 41 digikey.com item 2404367. Papers were found through PubMed and Europe PMC; "F" for papers means the relevant passages of the full text were searched and read, not every page.
