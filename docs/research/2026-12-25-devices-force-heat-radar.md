# Force, heat and radar: devices for a macaque in a primate chair

**How to read this.** Everything was read on 2026-12-25 unless a line says otherwise. Prices are for one piece from digikey.nl through its product interface, in euros. I assume that is without VAT (UNVERIFIED). "None" means DigiKey showed no stock. **UNVERIFIED** means I did not read the fact at its source. **Own estimate** and **own inference** mark my reasoning. Sources are numbered at the end. Nothing was ordered and nobody was contacted.

| | Recommended | Price | Biggest risk |
|---|---|---|---|
| Lever force | TE FX293X-100A-0025-L, 111 N, amplified | €23.73 | No published peak pull for a large male |
| Chair force | 4 × Seeed 114990100, 50 kg, with TI ADS1235 | 4 × €9.14 + €16.48 per converter | Weight and restlessness will work; heartbeat may not |
| Heat camera | Optris Xi 410 LT, 18° or 29° lens, Ethernet | €2,450 net | Shutter pauses; breath at 0.4–1 m is unproven in macaques |
| Radar | Test RFbeam K-LC5 first (24 GHz, analog) | €35.59 | Effect on the neural recording is unknown |

## 1. Lever force

**How strong is a macaque?**

- Two females (5.9–6.9 kg) pulled a handle with the right hand against <5 N up to **65 N**, for 50 trials in a row [1]. This is the best number found. It is a trained load, not a maximum.
- Three rhesus (6, 8 and 15 kg) squeezed grips in a chair. Their strongest squeeze reached **151 % of the calibration force** [2]. No newtons are given, so leave at least 1.5 × headroom.
- Six males pulling with arms and legs were about twice as strong as humans per body weight [3]. The absolute values are in a supplement I did not read.

A 111 N range covers 1.7 times the 65 N load. A 15 kg animal that jerks may exceed it, so the lever needs a hard mechanical stop. **Record a few sessions before fixing the range.** The 222 N part has the same body and output.

| Level | Part | What comes out | Supply | Price, stock | Limits |
|---|---|---|---|---|---|
| Cheap | Interlink FSR 402, 30-81794 [4] | Resistance | Any, with a divider | €6.54, 1998 | Repeats to ±2 %, parts differ ±6 %, +10 % hysteresis. Fails "a few percent"; shows only light or hard |
| **Middle** | **TE FX293X-100A-0025-L** (25 lbf, 111 N) [5] | **0.5–4.5 V**, 1 kHz | 5 V ±0.25 V, 3 mA | **€23.73, 48** | Push only. Linearity ±1 %, hysteresis ±0.8 %, repeatability ±0.8 % of span. Survives 2.5 × range |
| | TE FX293X-100A-0050-L (222 N) | Same | Same | €23.01, 192 | Same percentages, so twice the error in newtons |
| | TE FX292X-100A-0025-L (111 N) | Raw bridge, 20 mV/V | 1–6 V, about 3 kΩ | €22.80, 335 | Needs an amplifier. Radio immunity is listed (3 V/m) |
| **Best** | Omega LC103B-25 (25 lb, 111 N) [6] | Raw bridge, 2 mV/V | 5–12 V, 430 Ω (12 mA at 5 V) | €321.21, 80 | Push **and** pull, ±0.02 %. Safe to 150 %, breaks at 300 %. 51 × 61 × 15 mm |
| | Omega LCM703-25 (miniature, push and pull) [7] | Raw bridge, 2 mV/V | 10 V, 360 Ω | €652.07, none | ±0.15 %, 41 × 17 × 19 mm |

- **Avoid** bar cells such as SparkFun 13329 (TAL220, 10 kg, €13.88, 347 in stock): they are safe only to 120 % and break at 150 % [8].
- **Amplifier for a raw bridge:** TI INA826AIDR, €6.11, 268 in stock. It takes 3–36 V and 0.2 mA, with 0.52 µV peak-to-peak noise from 0.1 to 10 Hz [9]. Mount it within a few centimeters of the cell.
- **Mounting:** the FX29 only feels a push. Preload it with a spring so that a pull unloads it, or place it where a pull presses on it. Rest and zero must stay readable: the output sits at 0.3–0.7 V with no load.
- **Weak point:** the data sheet lists radio immunity for the raw version only, not for the amplified one [5]. Test it beside the radar. If it picks up interference, use the FX292X with the INA826; the body is the same.
- **Not known:** any use of these parts with monkeys. TE's own page called FX292X-100A-0025-L "not currently available" although DigiKey shows stock.

## 2. Force under the chair

**It has been done with macaques.** One startle study put a primate chair platform on a single 50 kg load cell (Sentran YG6-B) [10]. That shows whole-body movement, not heartbeat. No macaque heartbeat or breath from a chair was found.

**What can be expected**

- **Weight and restlessness: yes.** Published animals weigh 3.5–15 kg [1, 2, 19]. I found no chair weight from a maker, so **weigh the chair**.
- **Breath: likely, when the animal sits still.** In children of 9–16 kg asleep on four **6 kg** cells, breath was within 2.7 % and heart rate within 2.6 %, on calm stretches only [11].
- **Heartbeat: doubtful.** The same study tried 100 kg cells under the bed legs and got **no useful signal** [11]. A sitting human's heartbeat force is on the order of a newton [12]. A 10 kg macaque would give perhaps 0.05–0.3 N (own estimate). Seeing it needs noise under about 10–20 mN from 0.5 to 20 Hz (own estimate).

**The electronics are not the limit.** A 50 kg, 2 mV/V cell on 5 V gives 20 µV per newton. The ADS1235 converter has 0.04 µV rms noise at 100 samples/s and gain 64–128 [13], so about 2 mN per cell. Movement, a soft floor and a flexing chair matter far more (own inference).

| Level | Part | What comes out | Supply | Price, stock | Limits |
|---|---|---|---|---|---|
| Cheap | 4 × TE FX292X-100A-0100-L (50 kgf) [5] | Raw bridge, 20 mV/V | 1–6 V, about 3 kΩ | €22.95 each, 32 | Small buttons, easy to fit under feet. ±1 %; sideways load must be kept off |
| **Middle** | **4 × Seeed 114990100** (50 kg single point) [14] | Raw bridge, 2 mV/V | 10–15 V advised, 402 Ω. 5 V should work with half the signal (own inference) | **€9.14 each, 65** | ±0.03 %, creep 0.03 % in 30 min. Safe to 150 %, breaks at 200 %. Cable 0.35 m |
| **Best** | 4 × Omega LC103B-100 (100 lb, 45 kg) [6] | Raw bridge, 3 mV/V | 5–12 V, 430 Ω | €321.21 each, 5 | ±0.02 %, sealed, 6 m shielded cable; needs hanging or threaded mounts |

- The middle choice costs less than the cheap one. It needs a stiff plate above and below, which has to be made.
- **Converter:** TI ADS1235IRHBT, €16.48, 948 in stock. 24 bits, up to 7200 samples/s, SPI, 5 V [13]. It has three bridge inputs, so four cells need two. Its range covers weight and heartbeat at once.
- **Analog alternative:** one INA826 per cell, split into a slow weight output and a second output filtered to 0.1–20 Hz with a total gain near 3000, as in the children's bed [11].
- **Keep the cells separate.** Four signals also show which way the animal leans.
- **Best chance for heartbeat:** a small plate with low-range cells under the seat only, not under the whole chair. This touches the animal's seat, so it is a welfare question.

## 3. Heat camera for the nose

**Evidence in macaques**

- Nose temperature fell significantly within 10–30 s in 4 rhesus (abstract read) [15], and fell to threat videos (abstract read) [16].
- A 384 × 288 camera with 0.08 K sensitivity, one picture a second at about 1 m, was enough for facial temperature in 5 rhesus [17]. Arousal is therefore an easy target.
- **Breath by heat camera in macaques: nothing found.** A small contact-free thermometer at the nostril (Physitemp IT-18, 0.1 s) followed breath in 3 head-fixed macaques, 0–0.1 s apart from a chest band [18]. It is the proven way to get each breath, and the check for the camera.

| | Cheap | **Middle** | Best |
|---|---|---|---|
| Part | FLIR Lepton 3.5, 500-0771-01, on GroupGets PURETHERMAL-3 [20] | **Optris Xi 410 LT**, OPTXI41LTF20T090 (18°) or OPTXI41LTF13T090 (29°) [21] | FLIR A700 24° Science Kit, Standard 85902-0202 [22] |
| Price, seller | €158.05 (12293 in stock) + €110.26 (744), DigiKey | **€2,450 net**, Optris price list, February 2026 | Standard kit: not found in euros. Professional kit 85903-0102: €14,650 net, 1 in stock, dataTec |
| Pixels, field | 160 × 120, 57° | 384 × 240 | 640 × 480 |
| Sensitivity | <50 mK | 60 mK | <40 mK |
| Pictures per second | 8.7 | 25 on Ethernet, 4 on USB | 30 |
| Raw temperature on Linux | Yes. USB video, open firmware | Yes. Maker's free library for Ubuntu (C++, C#, Python) | GigE Vision and GenICam; Linux library not checked |
| Closest focus | Fixed; near limit not checked | 0.35 m (18°), 0.25 m (29°), motorized | 0.15 m |
| Shutter | Every 3 min or 1.5 °C drift, under 1 s; can be run by command | Yes; interval and trigger set in software | "Correct now" and "do not correct" inputs |
| Power | 3.4–5.5 V; 0.3 W, 1 W during shutter | 5–30 V DC or PoE, 2.5 W at most | 18–56 V DC or PoE, 7.5 W |
| Cable | USB | Ethernet, 100 Mbit/s | Ethernet |

- **Why the Xi 410.** At 0.5 m the 18° lens sees about 16 × 10 cm at 0.4 mm per pixel (own calculation), enough for each nostril. It runs from a battery and needs no USB in the booth. Take the 29° lens if the head can move.
- **Absolute error is ±2 °C** for the Xi 410 and ±5 °C for the Lepton. Use changes against another part of the face, never the absolute value.
- **The shutter clicks and the picture stops.** Neither loudness nor pause is published for the Xi 410. Trigger it between trials, mark those pictures, and measure the sound in the booth.
- **USB over fiber:** I did not check any USB extender. Known fault: Linux 6.11 to 6.12.22 breaks Optris USB cameras. This does not affect the Xi 410 [21].
- **Ethernet over fiber:** StarTech MCM1110SFP converter, €91.06, 32 in stock, runs on 5 V DC [23]. One is needed at each end, with an SFP module (about €25 each, ATGBICS). The one in the booth can run from a battery (own inference). Its 5 V must be measured for noise.
- **Export:** the 8.7 Hz Lepton is sold as exportable. The A700 falls under US export rules. For the EU dual-use rules on faster cameras I could not open the text, so whether a license applies is UNVERIFIED.
- **Rental or loan:** no offer found for these cameras. dataTec's site says "Try before you buy"; terms not read.
- **Not chosen:** Melexis MLX90640 (€37.58) has only 32 × 24 pixels. The Optris PI 450i (€4,850, 40 mK) and Xi 400 (€1,950, 80 Hz) use USB.
- **Not known:** monkey use of any of the three; license terms of the Optris library.

## 4. Radar for heart rate and breath

**The macaque paper** [19] used an Infineon **BGT60TR13C** chip: 60 GHz, 5 dBm, 20 bursts a second. Of 13 macaques, 8 were awake in a chair with arms and legs strapped. Heart rate was off by 0.88 beats/min and breath by 1.75 breaths/min. Three limits matter here:

- It used 8 s windows. It gives a **rate, not the moment within a beat**, so it cannot yet drive stimuli tied to part of the cycle.
- It worked best at 0.6 m, facing the chest, and failed with movement.
- There was no neural recording beside it.

| Level | Part | What comes out | Supply | Price, stock | Notes |
|---|---|---|---|---|---|
| **Cheap** | **RFbeam K-LC5-RFB-00C** (3.3 V) or -00D (5 V) [24] | **Two analog signals (I, Q)** | 3.3 or 5 V, 75 mA | **€35.59, 49** (-00D: 10) | 24 GHz, steady tone, 16 mW EIRP, 25 × 25 × 6 mm. No clock, no bus |
| Cheap | Infineon DEMOBGT60LTR11AIPTOBO1 [25] | Analog I, Q | 1.5–5 V, 3.5 mA | €144.37, 60 | 60 GHz, but **pulsed** every 0.5 ms (2 kHz, inside the neural band) |
| Middle | Infineon DEMOBGT60TR13CTOBO1 [26] | Raw samples, USB or SPI | USB 5 V; current not verified | €144.14, **none** | The macaque chip. Chip alone is on "last time buy" |
| | Infineon DEMOBGT60UTR11AIPTOBO1 [27] | Raw samples | Same type of board | €144.14, 78 | Newer 60 GHz chip, one receiver. Not tried on macaques |
| **Best** | TI IWR6843ISK-ODS + DCA1000EVM [28] | Raw samples, Ethernet | 5 V, 2.5 A supply each | €222.88 (18) + €884.47 (10) | 60 GHz, 27 mW EIRP. Loudest option electrically |

**EU rules (official text)** [29]

- 57–64 GHz: allowed for general short-range devices up to 100 mW EIRP, with at most 10 dBm into the antenna.
- 24.15–24.25 GHz: allowed up to 100 mW EIRP. The K-LC5 can drift from 24.05 GHz, so its tuning pin must hold it above 24.15 GHz.
- 76–81 GHz: only for vehicles, rotorcraft, fixed infrastructure and security scanners. **Do not buy a 77 GHz board.**
- I found no individual license asked for in these entries. National rules were not read.

**What radar does to the recording: nobody has published it.** Two PubMed and three web searches found nothing for Intan or Neuropixels. The carrier is far above what the amplifiers pass, so the likelier risks are burst and chirp rates, clocks, USB and switching supplies (own inference). There is a second question. In cortical slices, 60 GHz near **1 µW/cm²** cut firing to a third in 4 of 8 neurons (abstract read) [30]. A 10–16 mW EIRP radar at 0.6 m gives about 0.2–0.35 µW/cm² at the skin (own calculation). Skin and bone should absorb nearly all of it (own inference), but aim it at the chest and never at an open chamber.

**Test in the empty booth, before any animal**

1. Put the headstage in saline, and again with shorted inputs. Run all other booth devices.
2. Record 10 min each: radar off; powered but not sending; sending into an absorber; sending at the chest position. Repeat at 0.3, 0.6 and 1 m, in shuffled order.
3. Compare the spectrum from 0.1 Hz to 10 kHz, the noise in the spike band, and averages locked to the radar's bursts.
4. Fix the pass limit first. Suggested: no new line in the spectrum and under 5 % more noise.

**Still open, all four:**

- Peak pull of our animals, and the chair's weight.
- Shutter loudness and pause.
- Effect of the radar on the recording.
- EU export status of the heat camera.
- The hub's free inputs and spare supply current, which I did not check.

## 5. Sources (read 2026-12-25)

Prices and stock: the digikey.nl page of each part number. Papers were read through PubMed or Europe PMC, in full unless marked.

1. Glover & Baker 2020, https://doi.org/10.1523/JNEUROSCI.1923-19.2020 (searched for forces).
2. Borderies 2020, https://doi.org/10.1371/journal.pbio.3000793 (searched).
3. Bozek 2014, https://pmc.ncbi.nlm.nih.gov/articles/PMC4035273 (excerpts).
4. Interlink FSR 400 series sheet, https://cdn2.hubspot.net/hubfs/3899023/Interlinkelectronics%20November2017/Docs/Datasheet_FSR.pdf.
5. https://www.farnell.com/datasheets/3626263.pdf.
6. https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/6664/LC103B-100.pdf.
7. https://assets.omega.com/pdf/test-and-measurement-equipment/load-and-force/load-cells/LC703.pdf.
8. TAL220, https://cdn.sparkfun.com/datasheets/Sensors/ForceFlex/TAL220M4M5Update.pdf.
9. https://www.ti.com/lit/gpn/ina826.
10. https://doi.org/10.3389/fnbeh.2020.610702 (methods).
11. Lee 2016, https://doi.org/10.3390/s16030409.
12. Trefný 2011, https://doi.org/10.33549/physiolres.931993.
13. https://www.ti.com/lit/gpn/ads1235 (table 1).
14. https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/2235/114990100_Web.pdf.
15. Nakayama 2005, https://doi.org/10.1016/j.physbeh.2005.03.009 (abstract).
16. Kuraoka & Nakamura 2011, https://doi.org/10.1016/j.physbeh.2010.11.029 (abstract).
17. Ioannou 2015, https://doi.org/10.3389/fnbeh.2015.00160 (methods).
18. Kunimatsu 2022, https://doi.org/10.1523/ENEURO.0352-22.2022.
19. https://doi.org/10.1038/s41598-024-63994-w.
20. https://cdn.sparkfun.com/assets/f/6/3/4/c/Lepton_Engineering_Datasheet_Rev200.pdf; https://groupgets-files.s3.amazonaws.com/PT3/PT3%20Datasheet%20Rev2%20Oct%202022.pdf.
21. https://optris.com/products/thermal-cameras/compact-line/xi-410-lt/; https://optris.com/wp-content/uploads/2026/02/OPT-PL-E2026-02-A.pdf; https://cdn.automationdirect.com/static/specs/adcoptrisxi410techspecs.pdf; https://optris.github.io/otcsdk_downloads.
22. https://w-technika.cz/cdn/shop/files/a400-a700-sciencekits-datasheet-us.pdf; https://res.cloudinary.com/iwh/image/upload/q_auto,g_center/assets/1/26/FLIR_A700sc_Datasheet.pdf; https://www.datatec.eu/de/en/flir-a700-professional.
23. https://media.startech.com/cms/pdfs/mcm1110sfp_datasheet.pdf.
24. https://rfbeam.ch/wp-content/uploads/dlm_uploads/2022/11/K-LC5_Datasheet.pdf.
25. Infineon guide UG133733, rev. 1.20 (linked on the DigiKey page).
26. https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/6130/Infineon-DS_BGT60TR13C-DataSheet-v02_46-EN.pdf; https://www.infineon.com/assets/row/public/documents/24/45/infineon-xensiv-bgt60tr13c-60ghz-radar-board-offerings-productbrief-en.pdf.
27. Infineon BGT60UTR11AIP sheet 1.00 (linked on the DigiKey page).
28. https://www.ti.com/lit/ug/swru546e/swru546e.pdf; https://www.ti.com/lit/pdf/spruik7.
29. Decision (EU) 2025/105, https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=OJ:L_202500105, bands 70a, 74a, 79a; compared with ERC/REC 70-03 (February 2021).
30. Pikov 2010, https://doi.org/10.1088/1741-2560/7/4/045003 (abstract).

## 6. What the board must provide

| Device | Signals and range | Bandwidth | Supply | Connector | Computer it reaches |
|---|---|---|---|---|---|
| **Lever:** FX293X-100A-0025-L | 1 analog, 0.5–4.5 V, scales with supply; also measure the 5 V | DC–100 Hz used; filter near 200 Hz, sample at 1 kHz | 5.0 V ±0.25 V, 3 mA, linear | 4-wire ribbon, 100 mm; adapt to locking, shielded | The hub's |
| **Lever, fallback:** FX292X or LC103B-25 | 1 bridge, 100 or 10 mV full scale at 5 V | Same | 5 V reference, 2 or 12 mA; pads for INA826 | 4 wires + shield | The hub's |
| **Chair:** 4 × Seeed 114990100 | 4 bridges, 10 mV full scale at 5 V (20 µV/N) | Weight DC–1 Hz, body 0.1–20 Hz, movement to 50 Hz; 100–400 samples/s | 5 V reference, 12.5 mA each, **50 mA in all**; 2 × ADS1235 on SPI | 4 × (4 wires + shield), locking | The hub's |
| **Radar, test only:** K-LC5-RFB-00C | 2 analog (I, Q), 0.2 V offset; remove it, gain 100–1000 (own estimate) | 0.05–10 Hz | 3.3 V ±5 %, 75 mA, quiet, **with off switch**; steady 0–3.3 V for tuning | Pin header | The hub's |
| **Radar, 60 GHz board** | None through the board | – | Own 5 V; current not verified | USB or SPI | Behavior-camera computer; **needs USB over fiber, not yet found** |
| **Heat camera:** Xi 410 LT | None; optional digital line to mark the shutter | 25 pictures/s | **Own battery feed**, 5–30 V, 2.5 W | Maker's cables | Behavior-camera computer (Linux): Ethernet, converter, fiber, converter, own network port with fixed address |
| **Converter** for the camera | None | 100 Mbit/s | Own 5 V; its adapter is rated 2 A | RJ45 and fiber | As above |
