# Basler lights: electrical and mechanical interface (read 2026-12-27)

Sources: docs.baslerweb.com (read directly), Basler's offline documentation v134 (for lights before revision 05), Basler PDFs.
**www.baslerweb.com shop pages answered HTTP 406 to automated reading; they were not read.** Anything from them is a search-engine summary and marked [SEARCH].
"Not found" = not in the pages read. [INFERENCE] = mine, not Basler's.

Base URL for page names below: https://docs.baslerweb.com/

## Families with bar lights

| Family | Status | Driver | Infrared |
|---|---|---|---|
| **Basler Light, revision 05 and later ("with ILC")** | current docs | inside the light, 24 V | 850 nm; SWIR 1050-1650 nm |
| Basler Light, revision below 05 (formerly "Basler Standard Light") | superseded; same order numbers, dropped from current docs | inside too, for 24 V + trigger ("voltage control mode"); external for current control | 850 nm |
| Basler Camera Light (CSS; made by CCS) | still documented; no discontinuation notice found; sale status not verified | separate controller box on 500 mm light cable | none (red, white, blue) |

"Basler Light portfolio – formerly known as Basler Standard Light portfolio" (PCN 07/2025, April 25, 2025:
https://assets-ctf.baslerweb.com/dg51pdwahxgw/3Tb7P1WzGg7f5I0KhGGfKA/377111f60c16d05a5667a98d21deffe9/07_2025_Basler_Lights_Label_Adaption.pdf)

Revision (basler-lights): "The last two digits following the order number indicate the revision. In the example 2200000841-05, the revision is 05." "Revision 05 or later: The light has ILC and an integrated controller. Revision below 05: The light doesn't have ILC. It requires an external light controller."
Note a contradiction in Basler's documents: the v134 page of the older lights says "Internal LED controller with 2 operating modes", 24 V on pin 1 and a trigger on pin 3. So the older ones also ran from 24 V, without SLP.

Bar models: 10x100/165/200/300/400/500; 17x100/200/300 Power, SWIR, UV; wide 45x100/200/300/400, 45x100/200/300 Power, 45x100/200 SWIR, 45x100 UV; area 90x100/200/300. Camera Light: BCL-100X15, 150X15, 200X15 only (no 300 mm).
940 nm: not found in any family.

## A. Basler Light, revision 05+

### 1. Connector (basler-lights-internal-controller, basler-lights-external-controller, basler-light-bar-10x300x)
- On the housing, no pigtail: "M8 socket, 4-pin male connector". "The current Basler Light uses the M8 4-pin connector model from CONEC (article no. 42-01033)."
- SWIR and UV: "M12 5-pin male", CONEC 43-01013. "Despite the different connector types, both use the same pin-out".
- Coding: the light page does not state it. Basler's mating cable end is "M8, A-coded, 4-pin female, IP67" (M12: "M12, A-coded, 5-pin female, IP67").
- Pin positions, looking at the light's male face (drawing): 3 top left, 1 top right, 4 bottom left, 2 bottom right.

Wire colors: "Cable M8, Axial Order Numbers: 2200000898, 2200000899, 2200000900".

| Pin | Color | Continuous | Strobe, with ILC | ILC mode (SLP) | External controller, with ILC (rev 05+) | External controller, without ILC (before 05) |
|---|---|---|---|---|---|---|
| 1 | Brown | 24 VDC | 24 VDC | 24 VDC | LED (+) | Not connected |
| 2 | White | Not connected | Not connected | Not connected | LED (-) | LED (+) |
| 3 (Signal) | Blue | 24 VDC | Trigger source (2.4–24 VDC) | SLP signal (Line 3) | Not connected | Not connected |
| 4 | Black | Ground / LED (-) | Ground / LED (-) | Ground | Not connected | Ground / LED (-) |
| 5 (M12 only) | - | Not used | Not used | Not used | Not used | Not used |

"NOTICE – Connecting the pins incorrectly may destroy the light."
Before revision 05, strobe: pin 3 "Trigger source (5–24 VDC)", other pins the same.

### 2. Who drives the current
"Integrated LED driver with two light control modes" (Trigger Control Mode; Integrated Light Control Mode). A third, External Control Mode: "an external LED controller directly regulates the current supplied to the light" (pins 1 and 2).

All: "24 VDC ± 5 %". Continuous power and "Max. LED Current for Continuous Light (100 % Brightness)" (LED current, not supply current):

| Bar | White/red/blue | IR 850 nm | Size H x W x D, mm | Weight | IR order no. IP54 / IP67 |
|---|---|---|---|---|---|
| 10x200 | 300 mA; 6.0/4.3/5.9 W* | 450 mA, 4.9 W | 18 x 210 x 20 | 150 g | 2200000874 / 2200002501 |
| **10x300** | 450 mA; 8.9/6.4/8.8 W | **675 mA, 7.5 W** | 18 x 310 x 20 | 230 g | **2200000875 / 2200002505** |
| 10x400 | 600 mA; 11.9/8.5/11.8 W* | 900 mA, 9.8 W | 18 x 410 x 20 | 300 g | 2200000876 / 2200002509 |
| 17x200 Power | 300 mA | 300 mA, 3.3 W | 27 x 210 x 23 | 250 g | 2200002527 / 2200002533 |
| 17x300 Power | 900 mA | 900 mA, 9.8 W | 27 x 310 x 23 | 375 g | 2200002537 / 2200002543 |
| 45x200 | 900 mA | 1350 mA, 14.8 W | 54 x 210 x 23 | 380 g | 2200001119 / 2200002551 |
| 45x300 | 1350 mA | 1350 mA, 22.2 W | 54 x 310 x 23 | 560 g | 2200001123 / 2200002555 |
| 45x300 Power | 2025 mA | 2700 mA, 29.5 W | 54 x 310 x 23 | 650 g | 2200001144 / 2200002585 |
| 45x400 | 1800 mA | 2700 mA, 29.5 W | 54 x 410 x 23 | 830 g | 2200001511 / 2200002559 |
| 90x200 | 1800 mA | 2700 mA, 29.5 W | 99 x 210 x 23 | 760 g | 2200001524 / 2200002567 |
| 90x300 | 2700 mA | 4050 mA, 44.3 W | 99 x 310 x 23 | 1155 g | 2200001528 / 2200002571 |

*W in the order white/red/blue. The 10x300 page heads its columns white, red, blue.
(v134, 10x300 before rev 05: "24 VDC ± 5 %, 8 W"; current control 450 mA, "Infrared: 600 mA".)
Risk class (IEC 62471): 10x300 IR "Exempt"; 17x300 Power IR and 45x300 Power IR "RG1".

### 3. Trigger and dimming (basler-lights-control-modes)
- "Trigger HIGH (> 2.8 V on the signal pin/pin 3): Light ON"; "Trigger LOW (< 1.4 V on the signal pin/pin 3): Light OFF". (The pin table says 2.4–24 VDC; design to 2.8 V.)
- Active high, referenced to pin 4. NPN source: "the line will be held up with an pull-up resistor. If a Basler light with ILC ... is used, the pull-up resistor of the Basler camera's GPIO is sufficient." So NPN on = light off. PNP source: "ensure that the low level falls below 1 VDC by adding a pull-down resistor" (drawing: 2k2 to ground; 10 mA). NPN drawing: 2k2 to 24 V; 10 mA.
- Input current of the light, isolation, and **open-input state: not found.** No isolation is claimed, and the diagrams share ground.
- Latency trigger to light: "about maximum 30 µs"; recommended minimum overdrive flash 100 µs.
- Dimming, rev 05+: not on the trigger pin. "the light intensity is configured separately and remains fixed during operation. The trigger input is therefore used only as an on/off signal".
- Dimming, before 05: "The applied voltage determines the light output intensity."
- Dimming otherwise: only by SLP on pin 3 (BslLightDeviceBrightness, %).

### 4. Overdrive
Integrated controller, both modes. 10x300 page, "reference limit values" (LED current, duty, max pulse):

| | white/red/blue | IR 850 |
|---|---|---|
| Ex. 1 | 675 mA, 60 %, 200 ms | 1013 mA, 40 %, 10 ms |
| Ex. 2 | 900 mA, 40 %, 100 ms | 1350 mA, 20 %, 5 ms |
| Ex. 3 | 1350 mA, 20 %, 50 ms | 2025 mA, 10 %, 1 ms |
| Ex. 4 | 1800 mA, 10 %, 10 ms | 2700 mA, 5 %, 200 µs |

Enforced by the light: "integrated protection mechanisms continuously monitor the operating conditions and prevent LED damage". Error codes include 0x02 supply > 26 V, 0x03 supply < 21.5 V, 0x0A "SLP bus voltage is greater than 6 V (nominal 3.3 V)", 0x0B "duty cycle or pulse length exceeds the limits of the overdrive table", 0x0C current exceeds the table (light-control).
These limits protect the LEDs. They are not eye-safety limits.
"When switching modes, brightness and overdrive settings are preserved and may still affect the light output after returning to trigger control mode."
With an external controller: "User must ensure compliance with the electrical limits of the light."

### 5. Identification
"Automatic light detection: Camera automatically identifies the connected Basler Light and applies appropriate operating and protection settings." It is digital, by SLP on pin 3, after enumeration. IDs 1, 2, 3, 4, 7; "All devices are shipped with the ID set to 7"; up to 4 lights. No ID resistor or ID pin appears in any pin table. The SLP frame format: not found (error codes show a UART with parity). In trigger or external mode nothing identifies the light.

### 6. Wavelengths
Red 625, blue 465, white 5000 K, IR 850 nm; UV 365/395; SWIR 1050, 1200, 1300, 1450, 1550, 1650 nm. 940 nm not found.

### 7. Mechanics near 300 mm (drawings: docs.baslerweb.com/images/...)
- **10x300** (drawing-basler-light-bar-10x300x-mechanical-dimensions.svg): body 310 x 18 x 20 mm, light area 10 x 300. "8 x M2.5, 3.5 deep" on the long sides: 4 shown at 90 mm pitch, first dimensioned 15 mm (from the end-cap line, not the outer end), 9.1 mm from the front/rear edge as drawn. "2 x M4, 5 deep", one in each end, centered on 18 mm, 10 mm from the face. M8 connector on the **back**, 15 mm from one end, sticking out 8 mm (28 overall). No T-slot.
- **17x300 Power**: 310 x 27 x 23. "4 x M2.5, 5 deep, both sides" (20 mm, then 90 pitch); back "4 x M4, 8 deep" at 300 x 17 mm; ends "2 x M4, 8 deep". Connector on back, 21 mm from end, 7.8 mm high.
- **45x300**: 310 x 54 x 23. Sides "4 x M2.5, 5 deep" (20, 90 pitch); back "6 x M4, 7.3 deep" at 150 x 44 mm; ends "2 x M4, 8 deep" 36 mm apart. Connector on back, 20 mm from end, 7.6 mm high.
- Black anodized aluminum, PMMA cover; IP54 or IP67 by order number; steady light max 30 °C ambient, 45 °C with heat sinking.

### 8. Controllers and cables
- **SLP Strobe Controller** (basler-slp-strobe-controller), current; "intended for use with Basler Lights before revision 05 and third-party light devices (0–40 VDC, max. 2 A)". Not needed for 05+. 1 channel, "Current-controlled", also Voltage12V / Voltage24V modes. "Continuous: 0.05 A–2 A; Overdrive mode: 10 A @ 200 µs pulse width"; 1.5–40 VDC; 48 W / 400 W; max 200 Hz; supply 24 VDC ±5 % @ 4 A. Outputs: "Light + and Light - pins of the 6-pin Lighting connector" (terminal block). Trigger by camera SLP.
  Overdrive limits (output current: max strobe, max duty): <2 A: -, 100 %; 2–<3 A: 5 ms, 15 %; 3–<4: 5 ms, 8 %; 4–<5: 5 ms, 6 %; 5–<6: 5 ms, 4 %; 6–<8: 1 ms, 4 %; 8–<9: 1 ms, 3 %; 9–<10: 1 ms, 2 %.
  WARNING: "Every time you're switching from current to voltage control mode or vice versa ... the connected light lights up. This can last for up to 15 s and is normal behavior."
- **Light Controller 2C-1.25A-50W-24V (2200001188) and 4C-1.25A-84W-24V (2200001189): discontinued**, last buy December 31, 2025, final ship March 31, 2026, support to March 31, 2029 (letter June 30, 2025: https://assets-ctf.baslerweb.com/dg51pdwahxgw/7IRrExzuLD244E13ZHvWSY/554df44c6a47efd813e090072f5a93c5/Basler_Discontinuation_letter_USB3_Cards_5GigE_Cards_Light_accessories-2.pdf). Constant current 10 mA–1.25 A per channel, 8–24 VDC, 30 W per channel; trigger 12–24 VDC with high/low select, <50 µs; output 3-pin JST-SMR female: 1 Light +, 2 not connected, 3 Light -.
- Cables: BL cable M8 axial 2200000898/899/900 (light M8 to open; lengths 2, 5, 10 m [SEARCH]); BLC-BL connect cable M8 2/5/8 m 2200001192/193/194 (light to 2C/4C).
- **Light Sync Cable M8-6p-m, M8-4p-f, open**: 2200002946 (3 m), 2200002947 (4 m), 2200002948 (5 m). M12 version 2200002949/950/951.
- SLP Cable M8 6p/TBL-L 2200001007 (camera to SLP controller).

### 9. Camera straight to the light
Yes, with ace 2, boost R, dart M. Camera Line 3 (M8 6-pin female, pin 5) to light pin 3; camera ground (pin 6) to light pin 4; 24 VDC to light pin 1. The Light Sync Cable does this as a Y: P1 to camera (6-pin male), P2 to light (4-pin female), P3 open end for supply: brown 24 VDC, white Line 1, blue opto ground, black Line 2, gray Line 3, pink ground, braid shielding. A pin-to-pin list from P3 to P2 is not printed.
"By default, a Basler Light starts in trigger control mode after power-up. When a compatible camera detects the light (camera enumeration) and the Light Control feature is enabled, the light automatically switches to the integrated light control mode."
Camera a2A2464-115g5mBAS (page a2a2464-115g5mbas): pins 1 12–24 VDC power, 2 Line 1 opto in, 3 opto ground, 4 Line 2 GPIO, 5 Line 3 GPIO, 6 ground. GPIO output: "Internal pull-up resistor: ≈650 Ω, with open collector", max 50 mA, 30 V absolute maximum.
[INFERENCE] An open collector with a pull-up idles HIGH when it is not sinking, so in trigger mode the light may be ON until the camera's output is configured. Measure this before relying on it.

## B. Basler Camera Light (basler-camera-light-bar-200x15x, installation-basler-camera-lights)
- Light on 500 mm cable to its own controller, which has a Würth WR-TBL 6-pin header 691382010006, plug 691381000006. 24 VDC ±10 %, 11 W white / 6.1 W red or blue (200 mm). "Drive Method: Constant voltage"; PWM dimming at 100 kHz.
- Terminal block: 1 "Power output to camera (24 VDC, fused, internally connected to pin 4)"; 2 GND; 3 "GPIO (bi-directional communication pin ...)"; 4 "24 VDC input ±10%"; 5 GND (DC input); 6 "Reserved, do not connect".
- Connector between light and controller, if any: not found.
- SLP only; cable SLP M8 6p/TBL-S 2200001008. "The Basler Sync Cables aren't compatible with a Basler Camera Light."
- Overdrive: 101–200 %: 30 ms, 30 %; 201–300 %: 10 ms, 20 %; 301–500 %: 2 ms, 10 %; 501–1000 %: 1 ms, 5 %. The light shortens the pulse or ignores the trigger.
- Mounting: 200 mm has 5 x M3 at the back, M3 x 5 on each side, 2 x M2 x 6 at the front.

## C. What a home-made lamp must do [INFERENCE from the above]
Compatible in **Trigger Control Mode**, pin for pin:
- M8 4-pin A-coded male on the back; pin 1 +24 V, pin 2 open, pin 3 trigger, pin 4 ground; 24 V ±5 %.
- Own constant-current driver, with the eye-safe limit fixed in hardware. The camera or supply sets no current in this mode, so nothing outside can raise it.
- On above 2.8 V, off below 1.4 V, tolerate 24 V on pin 3. Add a pull-down so an open input is off (Basler's own open state is unknown), sized so the camera's ≈650 Ω pull-up still reaches 2.8 V.
Not compatible:
- ILC/SLP: the camera will not detect the lamp; no brightness, status or overdrive from pylon. SLP is not published in the pages read.
- External current controller (SLP Strobe Controller, 2C/4C): these push their own set current, up to 10 A in overdrive. With revision 05+ wiring that is LED+ on pin 1 and LED- on pin 2: pin 2 must stay unconnected inside the lamp, so no current flows. With pre-05 wiring it is pin 2 (+) and pin 4 (-): again harmless if pin 2 is open. **Never bring the bare LED string to pins 1/2, or the hardware limit is bypassed.** Such controllers can also feed 24 V in voltage mode; the lamp's own limiter must still hold.
- A real Basler bar in the lamp's place would NOT carry the lamp's eye-safe limit: brightness and overdrive are set in the light and are kept across modes.

## D. Amphenol LTW MSBS-05BMMM-SL8B01 (drawing MSBS-XXBMMM-SL8BXX rev. G, rendered and looked at)
- Title: "N SEN, M12 B -SHLD, SCREW CABLE W/O SR, M, M, MOLDING". Male, B-coded, M12*1.0, molded on open-ended cable, 1 m ("01:01Meter").
- All five wired: 1 Brown, 2 White, 3 Blue, 4 Black, 5 Gray. Cable "UL20549, Shield, 22#*5C+AL/MY+B, OD=5.7, PU Jacket".
- Shield: the pin table has a separate row "Shield – Braid". The cable braid joins the plug's metal shield, not any of pins 1-5. The materials list has "Nut: Metal" and "Shield: Metal" separately; the drawing does not say that the shield touches the coupling nut. Check with a meter.
