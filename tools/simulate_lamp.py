#!/usr/bin/env python3
"""Simulate one behavior lamp and its two current limits in ngspice, and write the tables.

SIMULATION WITH SIMPLIFIED MODELS, NOT A MEASUREMENT. The circuit and its reasons:
docs/superpowers/specs/2026-12-27-lamp-circuit.md. What the light may be:
docs/superpowers/specs/2026-12-27-lamp-limit-design.md.

    nice python tools/simulate_lamp.py             # every run; writes the tables
    nice python tools/simulate_lamp.py --only L1   # the runs whose name holds "L1", printed only

Every model below is written from a data sheet's figures (each names its own). The parts' tolerances
are the sheets' limits; temperature enters as a shift of the LEDs' voltage and in the heat sums, while
ngspice itself runs at its 27 C. What is marked ASSUMED has no source.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "docs/measurements/simulation/2026-12-27-lamp-limit-tables.md"

# ---- the light at the eyes: the design's own rule (its section 3) --------------------------------
EYE_LAMP = 65.0       # W/m2, the eye lamp in order
EYE_LAMP_FAULT = 71.4  # W/m2, the eye lamp when it is the one at fault
LIGHT_MAX = 90.0      # W/m2

BRICK_FAILED = 28.3  # V at the lamp's socket, for as long as the brick's fault lasts: the eye box's side, 2026-12-27, not measured

# Limit 1, in the eye box, by its parts' tolerance, and its start: told by the eye box's side, 2026-12-27; calculated there, not measured
LIMIT1_LOW, LIMIT1, LIMIT1_HIGH = 0.87, 0.92, 0.98  # A
LIMIT2_MOST = 0.86  # A: limit 2 at its highest, with all else that the lamp draws, stays under this
BOX_ON, BOX_OFF = 21.5, 19.0  # V at which the box starts and stops
BOX_RAMP = (71.0, 116.0, 185.0)  # V/s, the box's output at a start: 24 V in 0.34, 0.21 and 0.13 s (the eye box's side, calculated)
HOLD_OFF = (0.18, 0.30, 0.42)  # s, U4 with CT to VDD, its sheet

PERIOD, FLASH = 10e-3, 1e-3  # 100 flashes a second of 1 ms



@dataclass(frozen=True)
class Led:
    """Everything that belongs to the LED and not to the circuit. Another LED is another one of these."""

    name: str
    note: str
    in_series: int
    # forward voltage at 25 C, one LED: V = c + a ln(I / 1 A) + r I
    a: float
    c: float
    r: float
    dv_low: float    # V, the lowest LED less the typical one, over the whole curve
    dv_high: float   # V, the highest one
    dv_cold: float   # V, more at the coldest
    dv_hot: float    # V, more (negative: less) at the hottest
    steady_max: float  # A, the sheet's highest steady current
    peak_max: float    # A, the sheet's highest pulse
    light_per_amp: float  # W/m2 at the eyes for each ampere of a lamp's average current (all rows), BOTH lamps, at worst

    def volts(self, amps: float) -> float:
        return self.c + self.a * math.log(amps) + self.r * amps


# docs/research/2026-12-27-lamps-thorlabs.md: 1 A at most and no pulsed rating. The curve is fitted to the sheet's: 2.4 V at 0.07 A,
# 2.6 at 0.48, 2.74 at 1.0. The highest voltage is not stated: 3.3 V is ASSUMED, as are the lowest and the change with temperature.
# Light: 2.12 W/m2 a unit and ampere at 60 cm, typical; 1.4 times that at worst (ASSUMED); three units a row, two lamps.
M940L3 = Led("Thorlabs M940L3", "its highest voltage and brightest unit are ASSUMED", 3, a=0.0665, c=2.5647, r=0.1753, dv_low=-0.20,
             dv_high=0.56, dv_cold=0.10, dv_hot=-0.10, steady_max=1.0, peak_max=1.0, light_per_amp=2.12 * 1.4 * 3 * 2)
# The eye lamp's LED, for the check of the units: 2.55 V at 10 mA, 2.62 at 30, 2.72 at 100 (the eye tracker's work, 2026-12-27, from the sheet) and
# 3.85 at 1.5 A. Its light is not that of a row: see EYE_LAMP_SWAP.
M850LP1 = Led("Thorlabs M850LP1", "", 1, a=0.0457, c=2.7533, r=0.7187, dv_low=0, dv_high=0, dv_cold=0, dv_hot=0, steady_max=1.5, peak_max=1.5,
              light_per_amp=0.0)
LED = M940L3  # the lamp's LED: the one line to change
# Another light on a row by mistake: W/m2 at the eyes for each ampere through that one light, least and most (COMPUTED by wl-xgaze, 2026-12-27:
# 45 to 115 W/m2 at 0.90 A and 128 at 0.99 A, not measured). No current limit stops it, so it is counted apart from the faults.
EYE_LAMP_SWAP = ("the eye lamp (Thorlabs M850LP1) with its lens in one of the row's sockets", 45 / 0.90, 128 / 0.99)


def light(amps: float, eye: float = EYE_LAMP, led: Led = LED) -> float:
    """Light at the eyes, W/m2, when BOTH behavior lamps carry this average current."""
    return eye + led.light_per_amp * amps


@dataclass(frozen=True)
class Lamp:
    """One lamp, its lead and the box in front of it. Defaults: everything nominal."""

    supply: float = 24.0
    # limit 1, in the eye box: a model, not a part
    limit1: float = LIMIT1
    # hold: an ideal limiter; loop: one with a loop of limit1_hz; trip: it switches off; none: a bench supply;
    # off: no limit at all until 250 ns after the fault, then nothing for off_for seconds (a fast switch at a dead short; TPS2660: "a few microseconds")
    # box: as hold, but at a start its output climbs at box_ramp, and it is off below BOX_OFF
    limit1_kind: str = "hold"
    off_for: float = 1e-3
    box_ramp: float = BOX_RAMP[1]
    hold_off: float = HOLD_OFF[1]
    blind: bool = False        # U4 no longer sees a low supply: it darkens the lamp for a moment, and must not count as a limit
    limit1_hz: float = 50e3
    trip_after: float = 5e-3   # ASSUMED: s of limiting before the tripping kind switches off
    trip_retry: float = 0.1    # ASSUMED: s until it tries again
    cable_m: float = 5.0
    # limit 2: two equal halves side by side, U1A with R1A and U1B with R1B (LM317B); this is the value of each resistor
    r1: float = 3.3
    vref: float = 1.25         # 1.20 to 1.30 V, onsemi LM317 sheet
    # the store and the driver
    c2: float = 1000e-6
    c2_esr: float = 0.03
    rows: int = 1              # rows of LEDs plugged in; the board always carries the drivers of two
    r2: float = 8.2            # R2 (row 1) and R202 (row 2): the heat's resistor and the highest peak
    r3: float = 0.33
    r11: float = 14.3e3        # with R12 it sets the flash's current
    driver: float = 0.0        # +1: every part that sets the flash's current at the end of its tolerance that gives the most
    c5: str = "2.2n|0.1"
    row_uh: float = 10.0       # uH, ASSUMED: R2 is wound of wire, and the units have leads
    d2_ohm: float = 0.105  # D2 and D5 side by side, their rise above 42 V: each 58.1 V at 77.5 A, as DigiKey lists them
    d2_bv: float = 42.1  # V at 1 mA, the middle; 40.0 to 44.2 by the SMBJ36CA's sheet
    lead_uh: float = 0.7       # uH a meter of lead, ASSUMED
    lead_ohm: float = 0.035    # ohm a meter and wire: copper of 0.5 mm2, the least allowed (COMPUTED, 0.0175 ohm mm2/m)
    r4: float = 1.5e3  # R4 and R24, in series: with one shorted the shunts get no more than the 15 mA they are made for (28.3 V); 1.8 k is too weak at 18.7 V
    r19: float = 2.0  # between D1 and C1: keeps a surge off U1
    l1: float = 10.0           # uH, in series with R19, ahead of it: takes the nanoseconds that the clamps' tracks let through
    c1: float = 330e-6
    c1_esr: float = 0.12
    wire_nh: float = 0.0       # nH, the wires from the plug in the housing's wall to the board, ahead of F1
    # the LEDs, and the shift of each one's forward voltage from typical, V
    led: Led = LED
    led_dv: float = 0.0
    units: tuple[Led, ...] = ()      # row 1's units one by one, when they are not all alike
    units_dv: tuple[float, ...] = ()  # V, each one's own shift
    check: bool = False        # the proposed check of the units
    marks: tuple[float, ...] | None = None  # ohm: the proposed marks on row 1's three units, across pins 3 and 4; None: not built
    mark_high: float = 13.3e3  # ohm, R85 and R96: the upper edge, 0.587 V
    mark_low: float = 9.76e3   # ohm, R87 and R98: the lower edge, 0.445 V
    mark_pull: float = 1e6     # ohm, R89, R100, R102, R104: weak, or a switch shorted from gate to drain feeds REF through it
    jp2: str = "auto"          # row 2's link: "V5", "LG", "none"; auto: V5 with two rows, else LG
    window: float = 294.0      # ohm, R43, R44, R47 and R48
    # the trigger
    trigger: str = "flash"     # flash, worst (1.40 ms in every 8.0), on, off, or a PWL text
    trigger_volts: float = 5.0
    # the run
    faults: tuple[str, ...] = ()
    fault_at: float = 21.5e-3  # just before a flash, with the store full
    end: float = 0.2
    supply_off_at: float | None = None
    supply_wave: str | None = None
    vc0: float | None = None
    warm: bool = True          # the supply has been up for long: the hold-off is over
    step: float = 10e-6
    fine: tuple[float, float, float] | None = None  # (from, for, step), s: here no step is longer than this, for peaks of nanoseconds
    opening: float = 1e-6      # s in which a contact that lets go climbs from 5 mohm to 1 Gohm, evenly on a log scale. ASSUMED: an ideal, sudden one has no highest voltage
    # track and leads between parts, nH: clamp to its node, C1 to its node, U1's input leg, and 5 V to a chip's supply pin
    stray: tuple[float, float, float, float] | None = None
    maker_models: str | None = None  # a folder with TI's LM317_TRANS.LIB


R1_TOL = 0.01


def limit2_max(lamp: Lamp) -> Lamp:
    """Limit 2 at the high end of its parts' tolerance."""
    return replace(lamp, vref=1.30, r1=lamp.r1 * (1 - R1_TOL))


def limit2_min(lamp: Lamp) -> Lamp:
    return replace(lamp, vref=1.20, r1=lamp.r1 * (1 + R1_TOL))


# The corner every fault is run in: both limits at their highest, the highest supply in tolerance,
# LEDs of the lowest forward voltage, so that average and peak are both the largest.
def fault_corner(base: Lamp) -> Lamp:
    return limit2_max(replace(base, supply=25.2, limit1=max(base.limit1, LIMIT1_HIGH) if base.limit1 <= LIMIT1 else base.limit1 * LIMIT1_HIGH / LIMIT1, led_dv=base.led.dv_low, driver=1.0))


MODELS = """
.model DSCH D(IS=1e-7 N=1.05 RS=0.08 BV=100 CJO=200p)
.model DSIG D(IS=2.5e-9 N=1.9 RS=0.6 BV=100 CJO=2p)
.model DLOW D(IS=1e-12 N=1.6 RS=0.8 BV=75 CJO=2p)
.model DESD D(IS=1e-14 N=1.0 RS=5)
.model MN VDMOS(VTO=1.64 KP=23 RD=0.02 RS=0.01 RG=2 CGS=1.6n CGDMAX=1.5n CGDMIN=0.12n A=0.3 CJO=0.6n IS=1e-12)
.model SF SW(VT=0.5 VH=0.1 RON=5m ROFF=1e9)
* U1: LM317B as a current loop. Drop and inner limit: onsemi's figures 10 and 8. Loop speed ASSUMED 100 kHz.
.subckt LM317 in adj out PARAMS: vref=1.25
Bx 0 x I=0.19*({vref}-V(out,adj)) - 10*max(V(x)-2.2,0) - 10*min(V(x),0)
Cx x 0 1u
Rx x 0 1e8
Bp in out I=max(0,min(min(V(x),(V(in,out)-1.55)/0.45),pwl(V(in,out),0,2.2,10,2.2,15,1.7,20,1.2,30,0.65,40,0.4,60,0.1)))
Cio in out 100p
Cao adj out 100p
Cai in adj 100p
Ba in adj I=min(50u,max(0,V(in,adj)*50u))
.ends
* U2: one half of TLV9302: 1 MHz, 3 V/us, output within its rails, 60 mA, 600 ohm open loop,
* 25 ohm to a rail when it is saturated (sheet, 6.7: 40 mV at 2.2 mA)
.subckt OPA p n vcc vee out PARAMS: vos=0
Bz 0 z I=3m*tanh((V(p,n)+{vos})*2.0944) - 0.1*max(V(z)-V(vcc)-1,0) - 0.1*min(V(z)-V(vee)+1,0)
Cz z 0 1n
Rz z 0 1e8
Bs vcc out I=max(0,min(60m*tanh((V(z)-V(out))/36),V(vcc,out)/25))
Bk out vee I=max(0,min(60m*tanh((V(out)-V(z))/36),V(out,vee)/25))
Co out vee 20p
Ci p n 4p
Bq vcc vee I=min(175u,max(0,V(vcc,vee)*100u))
D1 out vcc DESD
D2 vee out DESD
D3 p vcc DESD
D4 vee p DESD
D5 n vcc DESD
D6 vee n DESD
.ends
* U3: LM4040D50, 5.0 V shunt
.subckt REF5 k a PARAMS: v5=5.0
Bz k a I=max(0,(V(k,a)-{v5})/0.5)
D1 a k DESD
.ends
* U4: TPS3808G01: holds its output low until SENSE has been over 0.405 V (+1.5 % to rise) for 300 ms (CT to VDD); 20 us to go low
.subckt HOLD sns vdd vss out mr PARAMS: td=0.3 th=0.411
Bok vss ok I=100u*tanh((V(sns,vss)-{th}+0.006*V(ok,vss))*1000) - 1m*max(V(ok,vss)-1,0) - 1m*min(V(ok,vss),0)
Cok ok vss 1n
Rok ok vss 1e9
Bon on vss V=min(max(V(ok,vss),0),1)*0.5*(1+tanh((V(mr,vss)-0.5*V(vdd,vss))*10))
Bt vss dly I={0.951u/td}*V(on,vss) - 50m*(1-V(on,vss))*V(dly,vss) - 1m*max(V(dly,vss)-1,0)
Ct dly vss 1u
Rt dly vss 1e9
Bo out vss I=V(out,vss)/60*(1-tanh((V(dly,vss)-0.95)*200))
Rmr vdd mr 90k
Bq vdd vss I=min(3u,max(0,V(vdd,vss)*3u))
.ends
* U5: one comparator of TLV1704 with its 10 kohm to 5 V outside; its output is off without a supply
.subckt COMP p n vcc vee out
Bz 0 z I=1m*tanh((V(p,n))*2000)-1m*V(z)
Cz z 0 1n
Bo out vee I=V(out,vee)/100*0.5*(1-tanh(V(z)*8))*min(1,max(0,V(vcc,vee)-2))
Bq vcc vee I=min(55u,max(0,V(vcc,vee)*50u))
.ends
* Q7, Q8: BSS84 (P-channel), as a resistor of 10 ohm that its gate closes at -1 to -2 V, with its body diode
.subckt PSW d g s
Bq s d I=V(s,d)/10*0.5*(1+tanh((V(s,g)-1.5)*6))
D1 d s DESD
Cgs g s 40p
Cgd g d 10p
.ends
* D2 and D3: 42 V, then the slope up to the sheet's clamping voltage (58.1 V at 77.5 A for the 5 kW size of D2 and D5, at 10.4 A for the SMBJ)
.subckt TVS a b PARAMS: rs=1.5 bv=42.1
.model DTVS D(IS=1e-12 N=1.0 RS=10m BV={bv} IBV=1m CJO=600p)
D1 m a DTVS
D2 m b2 DTVS
R2 b b2 {rs}
.ends
"""


def chain_nodes(led: Led, row: int = 1) -> list[str]:
    """The nodes between a row's LEDs, from the top."""
    return [f"LB{row}{k}" for k in range(1, led.in_series)]


def row_parts(p: Lamp, row: int) -> dict[str, tuple[str, list[str]]]:
    """One row: its resistor, its LEDs and its driver. Row 2's parts have row 1's numbers + 200."""
    x = "" if row == 1 else "20"
    y = "" if row == 1 else "2"
    top, foot, n = f"LA{row}", f"LD{row}", (lambda name: f"{name}{row}")
    chain = [top, *chain_nodes(p.led, row), foot]
    leds = {f"D{row}{1 + k}": (f"DLED{k if row == 1 else 0}", [chain[k], chain[k + 1]]) for k in range(p.led.in_series)} if row <= p.rows else {}
    d = 0.01 * p.driver
    ref = "REF" if row == 1 else "REF2"
    v5 = "V5" if row == 1 else "V52"  # JP2 feeds row 2's driver, and its marks
    return {
        f"R{x}2": (f"{p.r2}", ["VC", n("LR")]),
        **leds,
        f"Q{x}1": ("MN", [foot, n("G"), n("S")]),
        f"R{x}3": (f"{p.r3 * (1 - d)}", [n("S"), "LG"]),
        f"R{y}13": ("1k", [n("S"), n("INV")]),
        f"R{y}14": ("330k", [v5, n("INV")]),
        f"C{x}5": (p.c5, [n("GO"), n("INV")]),
        ("U2B" if row == 1 else "U202"): (f"OPA PARAMS: vos={2.75e-3 * p.driver}", [ref, n("INV"), v5, "LG", n("GO")]),
        f"R{y}15": ("100", [n("GO"), n("G")]),
        f"R{y}16": ("100k", [n("G"), "LG"]),
        f"R{y}11": (f"{p.r11 * (1 - d)}", [f"RT{row}", ref]),
        f"R{y}12": (f"{1000 * (1 + d)}", [ref, "LG"]),
        ("C7" if row == 1 else "C207"): ("10n|0.1", [ref, "LG"]),
        **({} if p.marks and row <= p.rows else {f"R{y}90": ("0.01", ["EN", f"RT{row}"])}),  # the link "marks not used"
    }


def check_parts(p: Lamp) -> dict[str, tuple[str, list[str]]]:
    """PROPOSED: the check of row 1's three units against each other.

    R41 keeps about 10 mA in the row while the driver is off. T1 (between units 1 and 2) is compared with the middle of units 1 and 2 together,
    T2 with that of units 2 and 3; the window is R43 + R44 over the whole divider. Good is a comparator that pulls low, so a dead one says "bad".
    """
    t1, t2 = chain_nodes(p.led, 1)
    return {
        "R41": ("1.5k", ["LD1", "LG"]), "R56": ("10k", [t1, "T1F"]), "R57": ("10k", [t2, "T2F"]),
        "R42": ("10k", ["LA1", "H1"]), "R43": (f"{p.window}", ["H1", "M1"]), "R44": (f"{p.window}", ["M1", "W1"]), "R45": ("10k", ["W1", t2]),
        "R46": ("10k", [t1, "H2"]), "R47": (f"{p.window}", ["H2", "M2"]), "R48": (f"{p.window}", ["M2", "W2"]), "R49": ("10k", ["W2", "LD1"]),
        "U5A": ("COMP", ["T1F", "H1", "VC", "LG", "OA"]), "U5B": ("COMP", ["W1", "T1F", "VC", "LG", "OB"]),
        "U5C": ("COMP", ["T2F", "H2", "VC", "LG", "OC"]), "U5D": ("COMP", ["W2", "T2F", "VC", "LG", "OD"]),
        **{f"R5{k}": ("10k", ["V5", f"O{x}"]) for k, x in enumerate("ABCD")},
        **{f"R6{k}": ("100k", [f"O{x}", "SUM"]) for k, x in enumerate("ABCD")},
        "C8": ("4.7n|0.1", ["SUM", "LG"]),
        "R70": ("100k", ["V5", "SREF"]), "R71": ("6.2k", ["SREF", "LG"]),
        "U6": ("OPA", ["SREF", "SUM", "V5", "LG", "GOOD"]),
        "R72": ("1k", ["GOOD", "MR"]), "R73": ("10k", ["MR", "LG"]),
    }


def mark_parts(p: Lamp, row: int) -> dict[str, tuple[str, list[str]]]:
    """OPTIONAL: a mark of 1 kohm across pins 3 and 4 of each unit, a row's three in series, read twice.

    R80 and R81 make 1.0 V behind 3 kohm in all (with R82), so three right marks read 0.50 V, and no memory chip ever sees more than 1.0 V.
    Each of two ways has to say "good" actively: comparator A pulls the gate of its P-channel switch low when the marks are under the upper edge,
    B when they are over the lower one. All four switches stand in series between EN and the row's R11, so a chip or a switch that is missing or
    dead means dark. The two ways share the marks, R80 to R82, the supply, and what they switch (R11, REF, the driver)."""
    assert p.marks is not None
    y, v, n = ("", "V5", "1") if row == 1 else ("2", "V52", "2")
    a, b, c = p.marks if row == 1 else (1e3, 1e3, 1e3)
    out = {
        f"R{y}80": ("10k", [v, f"MT{n}"]), f"R{y}81": ("2.49k", [f"MT{n}", "LG"]), f"R{y}82": ("1k", [f"MT{n}", f"MS{n}"]),
        f"RM{n}1": (f"{a}", [f"MS{n}", f"MA{n}"]), f"RM{n}2": (f"{b}", [f"MA{n}", f"MB{n}"]), f"RM{n}3": (f"{c}", [f"MB{n}", "LG"]),
    }
    z = "0" if row == 2 else ""  # C9 is C209 in row 2, C11 is C211
    r = lambda k: f"R{(200 if row == 2 else 0) + k}"
    for u, k, c_name, a_q, b_q, path in (("7", 83, f"C{y}{z}9", ("7", 88), ("9", 101), ("EN", f"SA{n}", f"SB{n}")),
                                         ("8", 94, f"C{y}11", ("8", 99), ("10", 103), (f"SB{n}", f"SC{n}", f"RT{n}"))):
        mi, mh, ml = (f"{x}{u}{n}" for x in ("MI", "MH", "ML"))
        out |= {
            r(k): ("100k", [f"MS{n}", mi]), c_name: ("1n|0.1", [mi, "LG"]), f"D{y}{z}{u}": ("DLOW", [mi, v]),
            r(k + 1): ("100k", [v, mh]), r(k + 2): (f"{p.mark_high}", [mh, "LG"]), r(k + 3): ("100k", [v, ml]), r(k + 4): (f"{p.mark_low}", [ml, "LG"]),
            f"U{y}{z}{u}A": ("COMP", [mi, mh, v, "LG", f"MO{a_q[0]}{n}"]), f"U{y}{z}{u}B": ("COMP", [ml, mi, v, "LG", f"MO{b_q[0]}{n}"]),
        }
        for (q, rq), top, foot in ((a_q, *path[:2]), (b_q, *path[1:])):
            name = f"Q{200 + int(q)}" if row == 2 else f"Q{q}"
            out |= {r(rq): ("1k", [f"MO{q}{n}", f"MG{q}{n}"]), r(rq + 1): (f"{p.mark_pull}", [f"MG{q}{n}", "V5"]), name: ("PSW", [foot, f"MG{q}{n}", top])}
    return out


def parts(p: Lamp) -> dict[str, tuple[str, list[str]]]:
    """Every part on the lamp's board: (netlist text after the nodes, its nodes). LG = the lamp's ground."""
    d = 0.01 * p.driver
    return {
        "F1": ("0.0367", ["P1", "N1"]),
        "D2": (f"TVS PARAMS: rs={p.d2_ohm} bv={p.d2_bv}", ["N1", "LG"]),
        "D1": ("DSCH", ["N1", "ND"]),
        "L1": (f"{p.l1}u", ["ND", "NL"]),
        "R19": (f"{p.r19}", ["NL", "N2"]),
        "C1": (f"{p.c1}|{p.c1_esr}", ["N2", "LG"]),
        "U1A": (f"LM317 PARAMS: vref={p.vref}", ["N2", "VC", "N3A"]),
        "U1B": (f"LM317 PARAMS: vref={p.vref}", ["N2", "VC", "N3B"]),
        "R1A": (f"{p.r1}", ["N3A", "VC"]),
        "R1B": (f"{p.r1}", ["N3B", "VC"]),
        "C2": (f"{p.c2}|{p.c2_esr}", ["VC", "LG"]),
        "R5": ("10k", ["VC", "LG"]),
        "R4": (f"{p.r4}", ["N2", "V9"]),
        "R24": (f"{p.r4}", ["V9", "V5"]),
        "U9": (f"REF5 PARAMS: v5={5 * (1 + d)}", ["V5", "LG"]),
        "RJP2": ("1e9" if p.jp2 == "none" else "0.01", ["LG" if p.jp2 == "LG" or (p.jp2 == "auto" and p.rows == 1) else "V5", "V52"]),
        "U210": (f"REF5 PARAMS: v5={5 * (1 + d)}", ["V52", "LG"]),  # with R220 it keeps row 2's supply safe when JP2 has no shunt
        "R220": ("10k", ["V52", "LG"]),
        "U3": (f"REF5 PARAMS: v5={5 * (1 + d)}", ["V5", "LG"]),
        "C3": ("100n|0.05", ["V5", "LG"]),
        "D3": ("TVS", ["P3", "LG"]),
        "D4": ("DSIG", ["P3", "T1"]),
        "R6": ("39k", ["T1", "T2"]),
        "R7": ("26.1k", ["T2", "LG"]),
        "C4": ("100p|0.1", ["T2", "LG"]),
        "R8": ("100k", ["V5", "TH"]),
        "R9": ("14.3k", ["TH", "LG"]),
        "R10": ("560k", ["EN", "T2"]),
        "U2A": ("OPA", ["T2", "TH", "V5", "LG", "EN"]),
        "R17": ("430k", ["ND", "SNS"]),
        "R18": ("10k", ["SNS", "LG"]),
        "C6": ("1n|0.1", ["SNS", "LG"]),
        "U4": (f"HOLD PARAMS: td={p.hold_off} th={0.02 if p.blind else 0.411}", ["SNS", "V5", "LG", "T2", "MR"]),
        **row_parts(p, 1),
        **row_parts(p, 2),
        **(check_parts(p) if p.check else {}),
        **({k: v for row in range(1, p.rows + 1) for k, v in mark_parts(p, row).items()} if p.marks else {}),
    }


PINS = {"U1A": ["in", "adj", "out"], "U1B": ["in", "adj", "out"], **{q: ["d", "g", "s"] for q in ("Q1", "Q201", "Q7", "Q8", "Q9", "Q10")},
        "U2A": ["p", "n", "vcc", "vee", "out"], "U2B": ["p", "n", "vcc", "vee", "out"],
        "U4": ["sns", "vdd", "vss", "out", "mr"], "U6": ["p", "n", "vcc", "vee", "out"],
        **{f"U5{x}": ["p", "n", "vcc", "vee", "out"] for x in "ABCD"}, **{f"U{u}{x}": ["p", "n", "vcc", "vee", "out"] for u in "78" for x in "AB"}}


def _emit(name: str, text: str, nodes: list[str]) -> str:
    ns = " ".join(nodes)
    k = name[0]
    if text.startswith("DLED"):  # each LED with an ammeter of its own: the light is read in the LED, wherever the current came from
        return f"{name} {nodes[0]} {name}_a {text}\nV{name} {name}_a {nodes[1]} 0"
    if k == "C":
        c, esr = text.split("|")
        return f"{name} {nodes[0]} {name}_e {c}\nR{name}e {name}_e {nodes[1]} {esr}"
    if text.startswith("TVS") or k == "U":
        return f"X{name} {ns} {text}"
    if k == "Q" and text == "PSW":
        return f"X{name} {ns} {text}"
    if k == "Q":
        return f"M{name} {ns} {text}"
    if k == "F":
        return f"R{name} {ns} {text}"
    return f"{name} {ns} {text}"


def trigger_wave(p: Lamp) -> str:
    v = p.trigger_volts
    if p.trigger == "on":
        return f"PWL(0 0 2m 0 2.001m {v})"
    if p.trigger == "off":
        return "DC 0"
    if p.trigger == "flash":
        return f"PULSE(0 {v} 2m 1u 1u {FLASH} {PERIOD})"
    if p.trigger == "worst":
        return f"PULSE(0 {v} 2m 1u 1u 1.4m 8m)"
    return p.trigger


def netlist(p: Lamp) -> str:
    """The run as ngspice text.

    A fault is `short:PART` (or `short:U1.in.out` between two pins), `open:PART` (`open:Q1.g`),
    `tie:NODE:NODE`, `stuck:NODE:VOLTS` (a chip's output), `ground` (the lamp's ground wire cut),
    `gone:PART,PART` (never fitted), `trigger:VOLTS` (the line held there), `cut` (the trigger line open) or `limit1` (limit 1 shorted).
    """
    ps = copy.deepcopy(parts(p))
    extra: list[str] = []
    k = 0
    for f in p.faults:
        k += 1
        kind, *rest = f.split(":")
        if kind in ("short", "open"):
            name, *pin = rest[0].split(".")
            text, nodes = ps[name]
            ix = [PINS[name].index(q) for q in pin] if pin else list(range(len(nodes)))
            if kind == "short":
                assert len(ix) == 2, f
                extra.append(f"Sf{k} {nodes[ix[0]]} {nodes[ix[1]]} flt 0 SF")
            else:
                old = nodes[ix[0]]
                nodes[ix[0]] = f"CUT{k}"
                extra += [f"Sf{k} {old} CUT{k} nflt 0 SF", f"Rcut{k} CUT{k} LG 1e9", f"Ccut{k} CUT{k} LG 1n"]
        elif kind == "tie":
            extra.append(f"Sf{k} {rest[0]} {rest[1]} flt 0 SF")
        elif kind == "late":  # a part plugged in at the fault's time, under way
            text, nodes = ps[rest[0]]
            extra += [f"Sf{k} {nodes[0]} CUT{k} flt 0 SF", f"Rcut{k} CUT{k} LG 1e9", f"Ccut{k} CUT{k} LG 1n"]
            nodes[0] = f"CUT{k}"
        elif kind == "load":  # something else in place of row 1's LEDs: a resistor of this many ohms
            for n in [n for n in ps if n.startswith("D1") and len(n) == 3]:
                del ps[n]
            extra.append(f"Rload LA1 LD1 {rest[0]}")
        elif kind == "crack":  # a ceramic across a node and ground, cracked to this resistance; "pair": with a whole one of 100 nF in series
            node, ohms, how = rest
            extra += [f"Sf{k} {node} CR{k} flt 0 SF", f"Rcr{k} CR{k} CS{k} {ohms}", f"Rcz{k} CR{k} LG 1e9",
                      f"Ccr{k} CS{k} LG 100n" if how == "pair" else f"Rcs{k} CS{k} LG 1m"]
        elif kind == "brief":  # two nodes shorted at the fault's time and let go again after this many ms
            t1 = p.fault_at + float(rest[2]) * 1e-3
            extra += [f"Vbr{k} BR{k} 0 PWL(0 9 {p.fault_at} 9 {p.fault_at + 1e-6} -2.3 {t1} -2.3 {t1 + p.opening} 9)", f"Bf{k} {rest[0]} {rest[1]} I=V({rest[0]},{rest[1]})*exp(-2.302585*V(BR{k}))"]
        elif kind == "pinch":  # the same, through 1 uH (about 1.5 m of a unit's lead, ASSUMED) with its 100 pF
            t1 = p.fault_at + float(rest[2]) * 1e-3
            extra += [f"Vbr{k} BR{k} 0 PWL(0 9 {p.fault_at} 9 {p.fault_at + 1e-7} -2.3 {t1} -2.3 {t1 + p.opening} 9)", f"Lpn{k} {rest[0]} PN{k} 1u", f"Rpn{k} {rest[0]} PN{k} 1k",
                      f"Cpn{k} PN{k} LG 100p", f"Bf{k} PN{k} {rest[1]} I=V(PN{k},{rest[1]})*exp(-2.302585*V(BR{k}))"]
        elif kind == "hot":  # U1 overheated: off and on again by itself, this often a second, half of the time off
            for n in rest[0].split(","):
                node = ps[n][1][0]
                ps[n][1][0] = f"HOT{n}"
                extra += [f"Shot{n} {node} HOT{n} HOTC 0 SF", f"Rhot{n} HOT{n} LG 1e9", f"Chot{n} HOT{n} LG 1n"]
            per = 1 / float(rest[1])
            extra.append(f"Vhot HOTC 0 PULSE(1 0 {p.fault_at} 1u 1u {per / 2} {per})" if per < 10 else f"Vhot HOTC 0 PWL(0 1 {p.fault_at} 1 {p.fault_at + 1e-6} 0)")
        elif kind == "gone":  # not fitted
            for n in rest[0].split(","):
                del ps[n]
        elif kind == "stuck":
            extra += [f"Vk{k} K{k} LG {rest[1]}", f"Rk{k} K{k} K{k}a 20", f"Sf{k} K{k}a {rest[0]} flt 0 SF"]
        elif kind == "trigger":
            extra += [f"Vk{k} K{k} 0 {rest[0]}", f"Sf{k} K{k} TL flt 0 SF"]
        elif kind not in ("ground", "cut", "limit1"):
            raise ValueError(f)
    lib = []
    if p.maker_models:  # TI's own models in place of ours (LM317 is TI's part, not onsemi's); fetched by hand, never committed
        for u in ("U1A", "U1B"):
            ps[u] = ("LM317_TRANS", [ps[u][1][0], ps[u][1][1], ps[u][1][2], ps[u][1][2]])
        lib = [f'.include "{Path(p.maker_models) / f}"' for f in ("LM317_TRANS.LIB",)]
    models = []
    for k in range(p.led.in_series):  # row 1's units may differ from each other, for the check of the units
        u = p.units[k] if p.units else p.led
        dv = p.led_dv + (p.units_dv[k] if p.units_dv else 0.0)
        models.append(f".model DLED{k} D(IS={math.exp(-(u.c + dv) / u.a):.6e} N={u.a / 0.0258649:.5f} RS={u.r} BV=1000 CJO=300p)")
    out = ["* one behavior lamp, by tools/simulate_lamp.py", MODELS, *lib, *models]
    out += [f"Vflt flt 0 PWL(0 0 {p.fault_at} 0 {p.fault_at + 1e-6} 1)", "Bnf nflt 0 V=1-V(flt)"]
    # the supply and limit 1
    if p.supply_wave:
        out.append(f"Vs SUP 0 {p.supply_wave}")
    elif p.supply_off_at is not None:
        out.append(f"Vs0 SUP0 0 {p.supply}\nVoff off 0 PWL(0 1 {p.supply_off_at} 1 {p.supply_off_at + 1e-6} 0)\n"
                   "Soff SUP0 SUP off 0 SF")
    else:
        out.append(f"Vs SUP 0 {p.supply}")
    i1 = p.limit1
    if p.limit1_kind == "none":
        out.append("B1 SUP BX V=0.02*I(V1)")
    elif p.limit1_kind == "off":
        t0 = p.fault_at + 2.5e-7
        out += [f"Voff1 ON1 0 PWL(0 1 {t0} 1 {t0 + 5e-8} 0 {t0 + p.off_for} 0 {t0 + p.off_for + 1e-6} 1)", "B1 SUP BX I=V(ON1)*V(SUP,BX)/0.02"]
    elif p.limit1_kind == "loop":  # a pass element whose current loop has this bandwidth; saturates like a switch
        kk = 2 * math.pi * p.limit1_hz * 1e-6
        out += [f"B1x 0 L1X I={kk}*({i1}-I(V1)) - 10*max(V(L1X)-2,0) - 10*min(V(L1X),0)", "C1x L1X 0 1u", "R1x L1X 0 1e8",
                "B1 SUP BX I=max(0,min(V(L1X),V(SUP,BX)/0.15))"]
    elif p.limit1_kind == "box":  # OKB: started; RMP: what the output may reach by now
        out += [f"Bok 0 OKB I=(V(SUP)>{BOX_ON} ? 1m : (V(SUP)<{BOX_OFF} ? -1m : 0)) - 10m*max(V(OKB)-1,0) - 10m*min(V(OKB),0)", "Cok OKB 0 1n", "Rok OKB 0 1e9",
                f"Brm 0 RMP I=(V(OKB)>0.5 ? {p.box_ramp}u : -1m*V(RMP)) - 10m*max(V(RMP)-40,0)", "Crm RMP 0 1u", "Rrm RMP 0 1e9",
                f"B1 SUP BX I=max(0,V(OKB))*{i1}*tanh(max(0,min(V(SUP),V(RMP))-V(BX))/{i1 * 0.15})"]
    else:
        on = "V(T_ON)*" if p.limit1_kind == "trip" else ""
        out.append(f"B1 SUP BX I={on}{i1}*tanh(max(0,V(SUP,BX))/{i1 * 0.15})")
        if p.limit1_kind == "trip":
            # TT runs up while the limiter limits (more than 0.5 V across it) and is on; at 1 it switches off,
            # then TR runs up over the retry time and starts it again
            out += [f"Btt 0 TT I=V(T_ON)>0.5 ? (V(SUP,BX)>0.5 ? {1e-6 / p.trip_after} : -20u*V(TT)) : 0",
                    "Ctt TT 0 1u", "Rtt TT 0 1e9",
                    f"Btr 0 TR I=V(T_ON)<0.5 ? {1e-6 / p.trip_retry} : -1m*V(TR)", "Ctr TR 0 1u", "Rtr TR 0 1e9",
                    "Sr1 TT 0 TR 0 SRT", ".model SRT SW(VT=0.99 VH=0.01 RON=1 ROFF=1e9)",
                    "Vto HI 0 1", "Rto HI T_ON 1k", "Sto T_ON 0 TT 0 STT", "Cto T_ON 0 1n",
                    ".model STT SW(VT=0.55 VH=0.45 RON=1 ROFF=1e9)"]
    out.append("V1 BX BOX 0")
    if "limit1" in p.faults:
        out.append("Sl1 SUP BX flt 0 SF")
    out += ["Rb BOX BOXe 0.5", "Cb BOXe 0 1u"]
    # the lead: at least 0.5 mm2, at most 5 m; its inductance ASSUMED 0.7 uH a meter for the pair
    r = p.lead_ohm * p.cable_m
    out += [f"Rc1 BOX CA {r}", f"Lc CA P1 {p.lead_uh * 1e-6 * p.cable_m}", "Rdl CA P1 200", "Cp1 P1 0 1n"]
    if "ground" in p.faults:
        out += [f"Rg LG LGs {r}", "Sg LGs 0 nflt 0 SF"]
    else:
        out.append(f"Rg LG 0 {r}")
    if p.fine:  # a source that nothing hangs on: ngspice stops at each of its corners
        t0, long, h = p.fine
        pts = [f"{t0 + k * h:.10g} {k % 2}" for k in range(1, int(long / h) + 1)]
        out.append("Vfine FINE 0 PWL(0 0\n" + "\n".join("+ " + " ".join(pts[k:k + 20]) for k in range(0, len(pts), 20)) + ")\nRfine FINE 0 1k")
    out += [f"Vt TS 0 {trigger_wave(p)}", "Rt TS TL 100"]
    out.append("Scut TL P3 nflt 0 SF" if "cut" in p.faults else f"Rtl TL P3 {r}")
    out.append("Rp3 P3 LG 1e9")
    for row in (1, 2):
        out += [f"Vstr{row} LR{row} LL{row} 0", f"Lrow{row} LL{row} LA{row} {p.row_uh}u", f"Rlrow{row} LL{row} LA{row} 300", f"Cla{row} LA{row} LG 1n",
                f"Rld{row} LA{row} LD{row} 1e7"]
    if p.wire_nh:
        ps["F1"][1][0] = "P1W"
        out += [f"Lwire P1 P1W {p.wire_nh}n", "Rwire P1 P1W 1k"]
    if p.stray:
        clamp, cap, leg, five = p.stray
        for nh, names, pin, far in ((clamp, ("D2",), 0, "N1K"), (cap, ("C1",), 0, "N2C"), (leg, ("U1A", "U1B"), 0, "N2U"), (five, ("U2A", "U2B"), 2, "V5A"), (five, ("U4",), 1, "V5B")):
            near = ps[names[0]][1][pin]
            for n in names:
                ps[n][1][pin] = far
            out += [f"Lst{far} {near} {far} {nh}n", f"Rst{far} {near} {far} 1k"]
    for name, (text, nodes) in ps.items():
        out.append(_emit(name, text, nodes))
    out += extra
    vc0 = p.vc0 if p.vc0 is not None else min(p.supply - 2.2, 34.0)
    ic = [f"V(VC)={vc0}", f"V(xu4.dly)={int(p.warm)}", f"V(xu4.ok)={int(p.warm)}"]
    if p.supply_wave is None:
        ic.append(f"V(N2)={p.supply - 0.5}")
    else:
        ic.append("V(N2)=0" if p.vc0 == 0 else f"V(N2)={p.supply - 0.5}")
    if p.marks and p.warm and p.supply_wave is None:
        ic += [f"V(MI{u}{row})=0.5" for u in "78" for row in range(1, p.rows + 1)]
    if p.limit1_kind == "trip":
        ic += ["V(TT)=0", "V(TR)=0", "V(T_ON)=1"]
    if p.limit1_kind == "box":
        ic += ["V(OKB)=0", "V(RMP)=0"] if p.supply_wave and p.supply_wave.startswith("PWL(0 0") else ["V(OKB)=1", "V(RMP)=40"]
    out.append(".ic " + " ".join(ic))
    out.append(OPTIONS)
    out.append(f".tran {p.step} {p.end} 0 {p.step}")
    return "\n".join(out)


PROBES = ["i(Vstr1)", "i(Vstr2)", "i(V1)", "v(SUP)", "v(BX)", "v(P1)", "v(N1)", "v(ND)", "v(N2)", "v(N3A)", "v(N3B)", "v(VC)", "v(LR1)", "v(LA1)", "v(LD1)", "v(S1)",
          "v(G1)", "v(GO1)", "v(LR2)", "v(LA2)", "v(LD2)", "v(S2)", "v(V5)", "v(LG)", "v(P3)", "v(EN)", "v(T1)", "v(T2)", "v(SNS)", "v(MR)", "v(V9)", "v(V52)"]
CRACK = ["v(CR1)", "v(CS1)"]


class SimError(RuntimeError):
    pass


def ngspice() -> str | None:
    return shutil.which("ngspice") or next((x for x in ("/opt/homebrew/bin/ngspice",) if Path(x).exists()), None)


@dataclass
class Run:
    lamp: Lamp
    d: dict[str, np.ndarray] = field(repr=False)
    solver: int = 1  # which of SOLVERS gave it: 1, unless those before failed

    def __getitem__(self, k: str) -> np.ndarray:
        return self.d[k]

    def mean(self, y: np.ndarray, a: float, b: float) -> float:
        t = self.d["t"]
        q = np.concatenate([[0.0], np.cumsum(np.diff(t) * (y[1:] + y[:-1]) / 2)])
        return float((np.interp(b, t, q) - np.interp(a, t, q)) / (b - a)) if b > a else 0.0

    def powers(self) -> dict[str, np.ndarray]:
        """What each part turns into heat, W, over time. The units' own share is outside the box."""
        d, r = self.d, self.lamp
        i1, i2, fin = d["i(vstr1)"], d["i(vstr2)"], d["i(v1)"]
        s1, s2 = ((d[f"v(s{k})"] - d["v(lg)"]) / r.r3 for k in (1, 2))  # through the drivers, by R3 and R203: not the string's when a wire feeds in
        if "short:R3" in r.faults:
            s1 = i1
        a_drop, b_drop = d["v(n3a)"] - d["v(vc)"], d["v(n3b)"] - d["v(vc)"]
        a_amps, b_amps = a_drop / r.r1, b_drop / r.r1
        if "short:R1A" in r.faults:
            a_amps = np.maximum(0, fin - b_amps)
        if "short:R1B" in r.faults:
            b_amps = np.maximum(0, fin - a_amps)
        cut_a, cut_b = ("open:R1A" in r.faults), ("open:R1B" in r.faults)
        return {
            "limit 1": (d["v(sup)"] - d["v(bx)"]) * fin,
            "D1": (d["v(n1)"] - d["v(nd)"]) * fin,
            "R19": (d["v(nd)"] - d["v(n2)"]) ** 2 / self.lamp.r19 * (0 if "short:R19" in self.lamp.faults else 1),
            "U1A": (d["v(n2)"] - d["v(n3a)"]) * (0 * a_amps if cut_a else a_amps),
            "U1B": (d["v(n2)"] - d["v(n3b)"]) * (0 * b_amps if cut_b else b_amps),
            "R1A": a_drop * (0 * a_amps if cut_a else a_amps),
            "R1B": b_drop * (0 * b_amps if cut_b else b_amps),
            "R2": (d["v(vc)"] - d["v(lr1)"]) * i1,
            "R202": (d["v(vc)"] - d["v(lr2)"]) * i2,
            "Q1": np.maximum(0, (d["v(ld1)"] - d["v(s1)"]) * s1),
            "Q201": np.maximum(0, (d["v(ld2)"] - d["v(s2)"]) * s2),
            "R3": (d["v(s1)"] - d["v(lg)"]) * s1,
            "R203": (d["v(s2)"] - d["v(lg)"]) * s2,
            "R4": (d["v(n2)"] - d["v(v9)"]) ** 2 / r.r4,
            "R24": (d["v(v9)"] - d["v(v5)"]) ** 2 / r.r4,
            "LEDs": (d["v(la1)"] - d["v(ld1)"]) * i1 + (d["v(la2)"] - d["v(ld2)"]) * i2,
        }


OPTIONS = ".options method=gear reltol=2e-3 abstol=1e-9 vntol=1e-5 itl4=200 rshunt=1e12 gmin=1e-12"
# Tried in turn when ngspice cannot step on at a fault's edge: (options, factor on the longest step).
# They change how the equations are solved, not the circuit.
SOLVERS = ((OPTIONS, 1.0),
           (".options method=gear reltol=5e-3 abstol=1e-7 vntol=1e-4 itl4=400 rshunt=1e10 gmin=1e-10 chgtol=1e-12", 0.5),
           (".options method=trap reltol=3e-3 abstol=1e-7 vntol=1e-4 itl4=400 rshunt=1e10 gmin=1e-10 chgtol=1e-12", 0.3),
           (".options method=gear reltol=1e-2 abstol=1e-6 vntol=1e-3 itl4=1000 rshunt=1e9 gmin=1e-9 chgtol=1e-11", 0.2))


def simulate(p: Lamp, timeout: float | None = None) -> Run:
    timeout = timeout or (60 if p.fine is None and p.end < 0.3 else 300)  # s; an ordinary run takes 2 to 10
    last: SimError | None = None
    for k, (options, factor) in enumerate(SOLVERS):
        try:
            got = _simulate(replace(p, step=p.step * factor), options, timeout)
            got.solver = k + 1
            return got
        except SimError as e:
            last = e
    assert last is not None
    raise last


def _simulate(p: Lamp, options: str, timeout: float) -> Run:
    exe = ngspice()
    if exe is None:
        raise SimError("ngspice is not installed")
    probes = PROBES + (CRACK if any(f.startswith("crack") for f in p.faults) else [])
    if any(f.startswith("pinch") for f in p.faults):
        probes = probes + [f"v({n})" for n in (*chain_nodes(p.led, 1), "INV1")]
    if p.stray:
        probes = probes + ["v(N2U)", "v(N2C)", "v(V5A)", "v(V5B)", "v(REF)", "v(INV1)"]
    if p.marks:
        row2 = p.rows == 2 and not any("R280" in f for f in p.faults)
        probes = probes + [f"v({n})" for n in ("MI71", "MI81", "MS1", "MA1", "MB1", "MG71", "MG91", "MG81", "MG101", *(("MI72", "MI82", "MS2", "MT2", "MG72", "MG92", "MG82", "MG102") if row2 else ()))]
    text = netlist(p)
    leds = re.findall(r"^V(D[12]\d) ", text, re.M)
    probes = probes + [f"i(V{n})" for n in leds]
    with tempfile.TemporaryDirectory(prefix="lamp-") as tmp:
        deck = Path(tmp) / "lamp.cir"
        deck.write_text(text.replace(OPTIONS, options)
                        + "\n.control\nset wr_singlescale\nset numdgt=8\nrun\nwrdata out.txt "
                        + " ".join(probes) + "\nquit\n.endc\n.end\n")
        try:
            r = subprocess.run(["nice", exe, "-b", *(["-D", "ngbehavior=psa"] if p.maker_models else []), str(deck)],
                               cwd=tmp, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired as e:  # some faults hang in one solver and not in the next
            raise SimError(f"no result in {timeout:g} s: {p}") from e
        out = Path(tmp) / "out.txt"
        log = r.stdout + r.stderr
        bad = [x for x in log.splitlines() if any(w in x.lower() for w in ("error", "singular matrix", "too small"))]
        if r.returncode != 0 or bad or not out.exists():
            raise SimError(f"ngspice failed on {p}: " + "; ".join(bad[:4] or [log[-400:]]))
        a = np.loadtxt(out)
    d = {"t": a[:, 0]} | {n.lower(): a[:, j + 1] for j, n in enumerate(probes)}
    if d["t"][-1] < 0.999 * p.end:
        raise SimError(f"the run stopped at {d['t'][-1]:.4f} s of {p.end}: {p}")
    # i(vled1): a row's light as a current, the mean of its LEDs' own currents, each unit giving a third of the row's light. i(top1): the LED that gets most.
    # The string's current ahead of the LEDs, i(vstr1), says nothing of a wire that feeds in behind it, or of one that leads away.
    for row in (1, 2):
        own = [d[f"i(v{n.lower()})"] for n in leds if n[1] == str(row)]
        other = row == 1 and any(f.startswith("load") for f in p.faults)  # a light that is not ours stands in the row: the string's current
        d[f"i(vled{row})"] = np.sum(own, axis=0) / p.led.in_series if own else d[f"i(vstr{row})"] * other
        d[f"i(top{row})"] = np.max(own, axis=0) if own else d[f"i(vled{row})"]
    keep = np.concatenate([[True], np.diff(d["t"]) > 0])
    return Run(p, {k: v[keep] for k, v in d.items()})



# ---- what is read from a run ---------------------------------------------------------------------

T_AIR = 30.0    # C, the booth's air at the lamp. ASSUMED
K_HOUSE = 1.5   # K/W, from the closed driver box to the air: what the box is REQUIRED to do, not what one does
# part: (kelvin per watt from the junction to the housing, highest temperature allowed, kelvin per watt for 1 ms)
# U1 5.0 and Q1 1.1 K/W to the case are the sheets'; 1.0 K/W for an insulating pad is ASSUMED. Q1's 0.2 is read
# from its figure 11. Q1 is held to 150 C (175 allowed), U1 to its sheet's 125 C.
HEAT = {"U1A": (6.0, 125.0, None), "U1B": (6.0, 125.0, None), "Q1": (2.1, 150.0, 0.2), "Q201": (2.1, 150.0, 0.2)}
# W, the sheets' ratings (D1: 15 K/W to its pads, 60 to 125 C and a margin). Without a fault held to half of it.
RATED = {"D1": 2.0, "R1A": 2.0, "R1B": 2.0, "R2": 20.0, "R202": 20.0, "R3": 2.0, "R203": 2.0, "R4": 1.0, "R24": 1.0, "R19": 5.0}


@dataclass
class Result:
    name: str
    average: float      # A, all rows, over the last 40 ms
    second: float       # A, all rows, average over the first second from the fault (or the start)
    peak: float         # A, in the row that has the most
    down: float         # s until the mean of 10 ms is, for good, no more than the steady level; 0: never above
    heat: dict[str, float]
    run: Run = field(repr=False)
    eye: float = EYE_LAMP

    @property
    def amps(self) -> float:
        """The current the light is counted from: the larger of the two averages."""
        return max(self.average, self.second)

    @property
    def light(self) -> float:
        return light(self.amps, self.eye, self.run.lamp.led)

    @property
    def peak_light(self) -> float:
        """The light at the highest current of all rows together, for as long as that lasts."""
        return light(float((self.run["i(vled1)"] + self.run["i(vled2)"]).max()), self.eye, self.run.lamp.led)

    @property
    def box(self) -> float:
        """W, all that the closed driver box has to give off."""
        return sum(w for n, w in self.heat.items() if n not in ("limit 1", "LEDs"))

    @property
    def housing(self) -> float:
        return T_AIR + K_HOUSE * self.box

    def too_hot(self) -> list[str]:
        out = []
        led = self.run.lamp.led
        if self.peak > led.peak_max:
            out.append(f"unit gets {self.peak:.1f} A of {led.peak_max:g}")
        for n, w in self.heat.items():
            if n in HEAT:
                k, top, k1 = HEAT[n]
                t = self.housing + k * w + (k1 * float(self.run.powers()[n].max()) if k1 else 0)
                if t > top:
                    out.append(f"{n} {t:.0f} C")
            elif n in RATED and w > RATED[n] * (1.0 if self.run.lamp.faults else 0.5):
                out.append(f"{n} {w:.1f} W")
        return out


def measure(name: str, p: Lamp) -> Result:
    r = simulate(p)
    t = r["t"]
    i = r["i(vled1)"] + r["i(vled2)"]
    t0 = p.fault_at if p.faults else 2e-3
    win = (p.end - 0.04, p.end)
    avg = r.mean(i, *win)
    extra = (r.mean(i, t0, p.end) - avg) * (p.end - t0)
    level = steady_level(p) * 1.02
    grid = np.arange(t0, p.end, 0.2e-3)
    q = np.concatenate([[0.0], np.cumsum(np.diff(t) * (i[1:] + i[:-1]) / 2)])
    m10 = (np.interp(grid, t, q) - np.interp(grid - 10e-3, t, q)) / 10e-3
    over = np.nonzero(m10 > level)[0]
    heat = {k: r.mean(v, *win) for k, v in r.powers().items()}
    return Result(name, avg, avg + max(0.0, extra), float(max(r[x][t >= t0].max() for x in ("i(top1)", "i(top2)"))),
                  float(grid[over[-1]] - t0) if len(over) else 0.0, heat, r, EYE_LAMP_FAULT if name == EYE_FAULT else EYE_LAMP)


def limit2(p: Lamp) -> float:
    return 2 * (p.vref / p.r1 + 50e-6)


LIMIT2_FAULTS = ("tie:N2:VC", *(f"{x}{h}{y}" for h in "AB" for x, y in (
    ("short:U1", ".in.out"), ("short:U1", ".in.adj"), ("short:U1", ".adj.out"), ("open:U1", ".adj"), ("short:R1", ""))))


PAST_LIMIT2 = {f"tie:{a}:{b}" for a in ("P1", "N1", "ND", "N2") for b in ("VC", "LA1", "LB11", "LB12", "LD1", "LA2", "LB21", "LB22", "LD2")}


def steady_level(p: Lamp) -> float:
    """The lowest limit still in order: what the lamp can carry on average."""
    left = []
    if "limit1" not in p.faults and p.limit1_kind != "none":
        left.append(p.limit1)
    if not any(f in LIMIT2_FAULTS or f in PAST_LIMIT2 for f in p.faults):
        half = 0.5 if any(f in ("open:R1A", "open:R1B", "open:U1A.in", "open:U1A.out") for f in p.faults) else 1.0
        left.append(half * limit2(p))
    return min(left) if left else math.inf


TWO_PIN = ["F1", "D2", "D1", "L1", "R90", "R19", "C1", "R1A", "C2", "R5", "R2", "R3", "R4", "R24", "U3", "U9", "C3", "D3",
           "D4", "R6", "R7", "C4", "R8", "R9", "R10", "R11", "R12", "C7", "R17", "R18", "C6", "R13", "R14", "C5", "R15", "R16"]

EYE_FAULT = "the eye lamp at its own fault, this lamp in order"
LIMIT1_SHORT, LIMIT2_GONE = "limit 1 shorted (nothing limits in the box)", "limit 2 bypassed as a whole (24 V behind D1 to the store)"
SYSTEM_FAULTS = {
    EYE_FAULT: (),
    LIMIT1_SHORT: ("limit1",),
    LIMIT2_GONE: ("tie:N2:VC",),
    "trigger line stuck high, 5 V": ("trigger:5",),
    "trigger line shorted to 24 V (25.2)": ("trigger:25.2",),
    "trigger line cut": ("cut",),
    "ground wire cut": ("ground",),
}
ROW_FAULTS = {
    "row 1 unplugged": ("open:D11",),
    "row 1: a Basler light plugged in (its pin 2 is empty)": ("open:D11",),
    "row 1 plugged in live": ("late:D11",),
    "row 1: one unit shorted": ("short:D11",),
    "row 1: two units shorted": ("short:D11", "short:D12"),
    "row 1: output shorted, lead to lead": ("tie:LA1:LD1",),
    "row 1: upper lead to ground": ("tie:LA1:LG",),
    "row 1: ground after the first unit": ("tie:LB11:LG",),
    "row 1: lower lead to ground (driver always on)": ("tie:LD1:LG",),
    "row 1: a 24 V light wired across the row by hand (as 24 ohm, ASSUMED)": ("load:24",),
}
# A wire on the 24 V side touches a row's string, behind limit 2. (P1 plug, N1 behind the fuse, ND behind D1, N2 at U1's input)
STRING = ("LA1", "LB11", "LB12", "LD1", "LA2", "LB21", "LB22", "LD2")
STRING_FAULTS = {f"{a} onto {b}": (f"tie:{a}:{b}",) for b in ("VC", *STRING) for a in ("P1", "N1", "ND", "N2") if (a, b) != ("N2", "VC")}  # that one is LIMIT2_GONE
# A pad under a live tab fails, the housing joined to the lamp's ground. (VC: C2 short; LD1: the lower lead)
TAB_FAULTS = {f"tab of {n} on the housing (ground)": (f"tie:{x}:LG",) for n, x in (("U1A", "N3A"), ("U1B", "N3B"), ("Q201", "LD2"), ("R2, its lower end", "LR1"), ("R202, its lower end", "LR2"))}
CHIP_FAULTS = {
    **{f"U1A {a} to {b}": (f"short:U1A.{a}.{b}",) for a, b in (("in", "out"), ("adj", "out"), ("in", "adj"))},
    **{f"U1A {a} open": (f"open:U1A.{a}",) for a in ("in", "adj", "out")},
    **{f"Q1 {a} to {b}": (f"short:Q1.{a}.{b}",) for a, b in (("d", "s"), ("g", "s"), ("d", "g"))},
    **{f"Q1 {a} open": (f"open:Q1.{a}",) for a in ("d", "g", "s")},
    "U2A output stuck high": ("stuck:EN:5",), "U2A output stuck low": ("stuck:EN:0",),
    "U2B output stuck high": ("stuck:GO1:5",), "U2B output stuck low": ("stuck:GO1:0",),
    "U2 pins 1-2 (output A, input A-)": ("tie:EN:TH",), "U2 pins 2-3 (inputs A)": ("tie:TH:T2",),
    "U2 pins 3-4 (input A+, ground)": ("tie:T2:LG",), "U2 pins 5-6 (inputs B)": ("tie:REF:INV1",),
    "U2 pins 6-7 (input B-, output B)": ("tie:INV1:GO1",), "U2 pins 7-8 (output B, 5 V)": ("tie:GO1:V5",),
    "U4 output stuck low": ("tie:T2:LG",), "U4 output open": ("open:U4.out",), "U4 without supply": ("open:U4.vdd",),
    "U2 without supply": ("open:U2A.vcc", "open:U2B.vcc"),
}


def all_faults() -> dict[str, tuple[str, ...]]:
    return {**SYSTEM_FAULTS, **ROW_FAULTS, **STRING_FAULTS, **TAB_FAULTS, **CHIP_FAULTS, **{f"{n} {k}": (f"{k}:{n}",) for n in TWO_PIN for k in ("short", "open")}}


def fault_runs(base: Lamp, faults: tuple[str, ...]) -> tuple[Lamp, Lamp]:
    """The same fault in flash (just before a flash, the store full) and in steady.

    A lamp without limit 2 pulls its supply low, U4 darkens it, and it comes back 0.3 s later, after these runs end. Counted as
    dark, that would hide what limit 1 lets through. So U4 does not see a low supply here, unless the fault is at U4 itself."""
    own = any(x in f for f in faults for x in ("U4", "R17", "R18", "C6"))
    p = fault_corner(replace(base, faults=faults, blind=not own))
    return replace(p, trigger="flash", end=0.22), replace(p, trigger="on", fault_at=0.08, end=0.24)


def measure_fault(name: str, base: Lamp, faults: tuple[str, ...]) -> tuple[Result, Result]:
    a, b = fault_runs(base, faults)
    return measure(name, a), measure(name, b)


def fault_light(pair: tuple[Result, Result]) -> float:
    return max(x.light for x in pair)


DECISIVE = (EYE_FAULT, LIMIT1_SHORT, LIMIT2_GONE, "R1A short", "trigger line stuck high, 5 V", "Q1 d to s")


def over_the_limit(base: Lamp, names: tuple[str, ...] = DECISIVE) -> dict[str, float]:
    """Of these faults, those whose light passes 90 W/m2, with their light. Empty is what the lamp must give."""
    faults = all_faults()
    got = {n: fault_light(measure_fault(n, base, faults[n])) for n in names}
    return {n: x for n, x in got.items() if x > LIGHT_MAX}


# ---- the tables ----------------------------------------------------------------------------------

def distance(lamp_light: float, eye: float = EYE_LAMP) -> float:
    """cm from the behavior lamps at which 90 W/m2 is reached: their share grows with the square, the eye lamp's own is taken as it is."""
    return 60.0 * math.sqrt(max(0.0, lamp_light) / (LIGHT_MAX - eye))


def table(head: list[str], rows: list[list[str]]) -> str:
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
                     + ["| " + " | ".join(r) + " |" for r in rows])


def ms(x: float) -> str:
    return "never above" if x <= 0 else f"{x * 1e3:.0f}"


def section_normal(run) -> str:
    modes = (("flash", "flash, 1 ms of 10"), ("worst", "flash, 1.40 ms of 8.0"), ("on", "steady"))
    rows = []

    def add(name, p, which=modes):
        for n in (1, 2):
            for mode, label in which:
                rows.append((f"{p.supply:g} | {name} | {n} | {label}", replace(p, rows=n, trigger=mode, end=0.242 if mode == "worst" else 0.24)))

    add("nominal", Lamp())
    add("nominal", Lamp(supply=22.8), modes[1:])
    weak = limit2_min(Lamp(supply=22.8, limit1=LIMIT1_LOW, driver=-1.0))
    add(f"units {LED.volts(1) + LED.dv_high:.2f} V, store 800 uF, all low", replace(weak, led_dv=LED.dv_high, c2=800e-6), modes[1:])
    add(f"units {LED.volts(1) + LED.dv_low:.2f} V, all high", fault_corner(Lamp()), modes[1:])
    for sup in (BRICK_FAILED, 36.0):
        add(f"units {LED.volts(1) + LED.dv_low:.2f} V, all high", replace(fault_corner(Lamp()), supply=sup), modes[1:])
    res = run(rows)
    out = []
    for (n, p), r in zip(rows, res):
        d, t = r.run, r.run["t"]
        # the current just before the light goes off, in the last flashes
        width, period = (1.4e-3, 8e-3) if p.trigger == "worst" else (FLASH, PERIOD)
        ends = [2e-3 + k * period + width - 5e-6 for k in range(200)]
        last = [float(np.interp(x, t, d["i(vled1)"])) for x in ends if p.end - 0.05 < x < p.end - 1e-4]
        h = r.heat
        w = t > p.end - 0.04
        out.append([*n.split(" | "), f"{d['i(v1)'][w].max():.3f}", f"{r.average:.3f}", f"{r.peak:.3f}", f"{min(last):.2f}" if p.trigger != "on" else "-",
                    f"{light(r.average):.1f}", f"{light(r.average, EYE_LAMP_FAULT):.1f}", f"{h['U1A']:.1f}", f"{h['Q1']:.1f}", f"{h['R2']:.1f}",
                    f"{r.box:.1f}", f"{r.housing:.0f}", f"{h['LEDs']:.1f}", ", ".join(r.too_hot()) or "yes"])
    return table(["Supply, V", "Corner", "Rows", "Trigger", "From the box, most, A", "Average, all rows, A", "Peak of a row, A", "At a flash's end, A", "Light, W/m2",
                  "Light, eye lamp at fault", "U1A, W", "Q1, W", "R2, W", "Box in all, W", "Housing, C", "Units in all, W", "Parts stand it"], out)


NO_RESULT = "**no result**"


def section_faults(run, base: Lamp, names=None, keep=lambda _, make: make()) -> tuple[str, float, str, list[str]]:
    """Every fault, the one nearest to 90 W/m2 first."""
    def one(n: str, f: tuple[str, ...]):
        try:
            a, b = run([(n, p) for p in fault_runs(base, f)])
        except SimError as e:  # no solver finished it: that is no pass, and a test fails on it
            print(e, file=sys.stderr)
            return (1e9, [n, NO_RESULT, *["-"] * 13], True, 0)
        lt = fault_light((a, b))
        th = sorted(set(a.too_hot() + b.too_hot()))
        mark = " **OVER 90**" if lt > LIGHT_MAX else ""
        eye = max(a.eye, b.eye)
        both = "-" if n == EYE_FAULT else f"{lt - eye + EYE_LAMP_FAULT:.1f}"
        return (lt, [n, f"{lt:.1f}{mark}", f"{distance(lt - eye, eye):.0f}", f"{eye:.1f} + {lt - eye:.1f}", both, f"{max(a.peak_light, b.peak_light):.0f}",
                     f"{a.average:.3f}", f"{a.peak:.2f}", ms(a.down), f"{b.average:.3f}", f"{b.peak:.2f}", ms(b.down),
                     f"{max(a.heat['limit 1'], b.heat['limit 1']):.1f}", f"{max(a.housing, b.housing):.0f}", ", ".join(th) or "yes"], bool(th), max(a.run.solver, b.run.solver))

    rows = [keep(f"fault, {base.rows} row, {re.sub('[^A-Za-z0-9]+', ' ', n)}", lambda n=n, f=f: one(n, f)) for n, f in all_faults().items() if names is None or n in names]
    rows.sort(key=lambda x: -x[0])
    later = [f"{x[1][0]} (solver {x[3]})" for x in rows if x[3] > 1]
    note = f"\n\nngspice did not finish these with its first setting, and a later one gave the figure: {'; '.join(later) or 'none'}."
    return table(["Fault", "Light, W/m2", "90 is reached at, cm", "of it eye lamp + behavior lamps", f"with the eye lamp at its own fault too ({EYE_LAMP_FAULT:g}; TWO faults)", "at the current's peak (90 is for the average)",
                  "Flash: average, A", "peak in a row, A", "above the level for, ms", "Steady: average, A", "peak in a row, A", "above the level for, ms",
                  "Limit 1, W", "Housing, C", "Parts stand it"], [x[1] for x in rows]) + note, rows[0][0], rows[0][1][0], [x[1][0] for x in rows if x[2]]


def section_rail(run) -> str:
    """The 5 V rail with everything of both rows on it, the marks too: U2 needs 4.5 V, U4 stands 7."""
    marks = (1e3, 1e3, 1e3)
    low = limit2_max(Lamp(rows=2, supply=PLUG_LEAST, cable_m=0.02, limit1_kind="none", led_dv=LED.dv_low, driver=-1.0, marks=marks, trigger="on", end=0.12))
    most = replace(low, supply=36.0, trigger="off", driver=1.0)
    cases = [("least supply, steady", low), ("the lamp's supply just over U4's threshold (18.7 V), steady", replace(low, supply=18.7)),
             ("least supply, flash", replace(low, trigger="flash", end=0.202)), ("least supply, two units shorted in row 1", replace(low, faults=("tie:LA1:" + chain_nodes(LED, 1)[1],), fault_at=0.03)),
             ("least supply, row 1's upper lead to ground", replace(low, faults=("tie:LA1:LG",), fault_at=0.03)),
             ("36 V, at rest", most), *((f"{BRICK_FAILED:g} V, {n}", replace(most, supply=BRICK_FAILED, trigger="on", faults=f, fault_at=0.03))
                                        for n, f in (("U3 open", ("open:U3",)), ("U9 open", ("open:U9",)), ("R4 short", ("short:R4",)), ("R4 short, at rest", ("short:R4", "trigger:0")), ("U3 and U9 open, U210 of row 2 holds: TWO faults", ("open:U3", "open:U9"))))]
    rows = []
    for (n, p), x in zip(cases, run(cases)):
        d = x.run
        w = d["t"] > (0.05 if p.faults or p.trigger != "off" else 0.03)
        v = d["v(v5)"][w] - d["v(lg)"][w]
        feed = (d["v(v9)"][w] - d["v(v5)"][w]) / (p.r4 / 1e3)
        rows.append([n, f"{v.min():.2f}", f"{v.max():.2f}", f"{feed.min():.1f}", f"{feed.max():.1f}", f"{d['v(vc)'][w].min():.1f}", "yes" if x.average > 0.02 else "no"])
    return table(["Case", "5 V rail, lowest, V", "highest, V", "Fed into it, least, mA", "most, mA (one shunt: 15 recommended, 25 at most)", "The store, lowest, V", "Lit"], rows)


def section_low(run) -> str:
    """The least at the plug, behind the box's 1 ohm and its Schottkys, and what another R2 would change."""
    jobs = []
    for v, r2 in ((PLUG_LEAST, Lamp().r2), (PLUG_LEAST, 5.6), (PLUG_DIP, Lamp().r2)):
        for rows in (1, 2):
            for dv in (LED.dv_low, 0.0, LED.dv_high):
                p = Lamp(supply=v, cable_m=0.02, limit1_kind="none", rows=rows, r2=r2, led_dv=dv)
                jobs += [(f"{v:g} | {r2:g} | {rows} | {LED.volts(0.75) + dv:.1f}", replace(p, trigger="on", end=0.12)), ("", limit2_max(replace(p, trigger="on", end=0.12))),
                         ("", replace(p, trigger="flash", driver=-1.0, end=0.202))]
    q1 = all_faults()["Q1 d to s"]
    peaks = run([(f"{r2:g}", replace(fault_runs(Lamp(r2=r2), q1)[0], supply=BRICK_FAILED)) for r2 in (Lamp().r2, 5.6)])
    res = run(jobs)
    rows = [[*jobs[k][0].split(" | "), f"{res[k].average:.3f}", f"{res[k + 1].average:.3f}", f"{res[k + 2].peak:.3f}"] for k in range(0, len(jobs), 3)]
    return (table(["At the plug, V", "R2, ohm", "Rows", "A unit at 0.75 A, V", "Steady, limit 2 nominal, A", "Steady, limit 2 at its highest, A", "Flash at the driver's lowest, peak, A"], rows)
            + f"\n\nWith Q1 shorted at {BRICK_FAILED:g} V a unit gets {peaks[0].peak:.2f} A with {Lamp().r2:g} ohm, and {peaks[1].peak:.2f} A with 5.6.")


READ_FAIL, READ_ERROR = 0.82, 0.018  # A as read, more is a failed check before a session; and the most a calibrated box may read wrong (the eye box's side, 2026-12-28)
LOST = {"24 V behind D1 onto the store": "tie:N2:VC", "U1A in to out": "short:U1A.in.out", "R1A short": "short:R1A", "U1A adj open": "open:U1A.adj"}  # the ways to lose limit 2


def lost_reading(way: str | None, rows: int, volts: float, dv: float) -> Lamp:
    """The lamp held on at `volts` at its plug, limit 2 lost in one way (None: in order), with every tolerance that keeps the current low."""
    p = limit2_min(Lamp(rows=rows, supply=volts, cable_m=0.02, limit1_kind="none", driver=-1.0, led_dv=dv, r2=Lamp().r2 * 1.05, trigger="on", end=0.3, step=5e-5))
    return replace(p, faults=(LOST[way],), fault_at=1e-3) if way else p


def section_lost(run) -> str:
    volts = (20.1, 21.1, 22.0, 23.0, 24.0)
    cases = [(rows, un, dv, way) for rows in (1, 2) for un, dv in (("typical", 0.0), ("highest voltage, warm", LED.dv_high), ("highest voltage, cold", LED.dv_high + LED.dv_cold)) for way in (None, *LOST)]
    res = run([("", lost_reading(way, rows, v, dv)) for rows, _, dv, way in cases for v in volts])
    out = []
    for k, (rows, un, _, way) in enumerate(cases):
        amps = [x.run.mean(x.run["i(v1)"], 0.2, 0.3) for x in res[k * len(volts):(k + 1) * len(volts)]]
        out.append([str(rows), un, way or "none, in order", *(f"{a:.3f}" + (" **missed**" if way and a * (1 - READ_ERROR) <= READ_FAIL else "") for a in amps)])
    return table(["Rows", "Units", "Limit 2 lost by", *(f"{v:g} V at the plug, A" for v in volts)], out)


def section_reading(run) -> str:
    """The check before a session: the trigger goes high and stays; what the box may read, and when."""
    up = dict(trigger="PWL(0 0 20m 0 20.001m 5)", end=0.62, step=5e-5)
    lo, hi, cold, hot = LED.dv_low, LED.dv_high, LED.dv_cold, LED.dv_hot
    plug = dict(cable_m=0.02, limit1_kind="none")
    cases = []
    for rows in (1, 2):
        cases += [(f"right | {rows} | 24 V, nominal", Lamp(rows=rows, **up)),
                  (f"right | {rows} | 28.3 V, units of the lowest voltage, hot, limit 2 at its highest", limit2_max(Lamp(rows=rows, supply=BRICK_FAILED, driver=1.0, led_dv=lo + hot, **up))),
                  (f"right | {rows} | 25.2 V, units of the highest voltage, cold, limit 2 at its lowest", limit2_min(Lamp(rows=rows, supply=25.2, driver=-1.0, led_dv=hi + cold, **up)))]
        for v in (21.2, PLUG_LEAST, PLUG_DIP):
            for n, dv in (("highest voltage, warm", hi), ("highest voltage, cold", hi + cold)):
                cases.append((f"right | {rows} | {v:g} V at the plug, units of the {n}, limit 2 at its lowest", limit2_min(Lamp(rows=rows, supply=v, driver=-1.0, led_dv=dv, **plug, **up))))
        gone = dict(faults=("tie:N2:VC",), fault_at=1e-3)
        cases += [(f"**limit 2 lost** | {rows} | 24 V, driver at its lowest", Lamp(rows=rows, driver=-1.0, **gone, **up)),
                  (f"**limit 2 lost** | {rows} | {PLUG_LEAST:g} V at the plug, units of the highest voltage, cold, driver at its lowest",
                   Lamp(rows=rows, supply=PLUG_LEAST, driver=-1.0, led_dv=hi + cold, **plug, **gone, **up)),
                  (f"one half of limit 2 open | {rows} | 24 V", Lamp(rows=rows, faults=("open:R1A",), fault_at=1e-3, **up))]
    out = []
    for (n, _), x in zip(cases, run(cases)):
        d = x.run
        t, i, vc = d["t"] - 0.02, d["i(v1)"], d["v(vc)"]
        mean = lambda a, b: d.mean(i, 0.02 + a, 0.02 + b)
        last = mean(0.5, 0.6)
        settled = lambda y, end, part: 1e3 * max(0.0, float(max(t[np.abs(y - end) > part * end], default=0)))
        out.append([*n.split(" | "), f"{last:.3f}", f"{settled(i, last, 0.01):.0f}", f"{settled(vc, float(vc[-1]), 0.02):.0f}", *(f"{mean(a, a + 0.01):.3f}" for a in (0.0, 0.01, 0.05, 0.1, 0.2))])
    return table(["The lamp", "Rows", "Case", "Mean from 500 to 600 ms, A", "Within 1 % of it from, ms", "The store at rest from, ms", "0 to 10 ms", "10 to 20", "50 to 60", "100 to 110", "200 to 210"], out)


def section_back(run) -> str:
    """Limit 2 gone, with U4 as it is and long enough to see the lamp come back."""
    fs = all_faults()
    jobs = [(f"{n} | {rows}", replace(fault_runs(Lamp(rows=rows), fs[n])[1], blind=False, end=1.3, step=5e-5)) for n in (LIMIT2_GONE, "R1A short") for rows in (1, 2)]
    out = []
    for (n, p), r in zip(jobs, run(jobs)):
        i = r.run["i(vled1)"] + r.run["i(vled2)"]
        tenths = [r.run.mean(i, 0.2 + 0.1 * k, 0.3 + 0.1 * k) for k in range(10)]
        out.append([*n.split(" | "), f"{r.run.mean(i, 0.2, 1.2):.3f}", f"{max(tenths):.3f}", f"{sum(a < 0.02 for a in tenths)}"])
    return table(["Fault, steady", "Rows", "Average over the second after it, A", "Highest tenth of a second, A", "Tenths that are dark, of 10"], out)


def section_pair(run) -> str:
    speeds = (5e3, 50e3, 500e3)
    sets = [(3.3, x, 24.0) for x in (LIMIT1_LOW, LIMIT1, LIMIT1_HIGH)]  # as set: they do not meet
    sets += [(2.7, x, 24.0) for x in (LIMIT1_LOW, LIMIT1)]  # made to meet, by a limit 2 set too high
    sets += [(r1, LIMIT1, BRICK_FAILED) for r1 in (3.3, 2.7)]  # where the heat goes when the brick has failed upward
    jobs = [(f"{r1} | {l1}", Lamp(rows=2, supply=v, r1=r1, limit1=l1, limit1_kind="loop", limit1_hz=hz, trigger="on", end=0.12, step=5e-6))
            for r1, l1, v in sets for hz in speeds]
    res = run(jobs)
    rows = []
    for k in range(len(sets)):
        three = res[3 * k:3 * k + 3]
        p = three[0].run.lamp
        rip, plug = [], []
        for r in three:
            w = r.run["t"] > p.end - 0.02
            rip.append(1e3 * np.ptp(r.run["i(v1)"][w]))
            plug.append(1e3 * np.ptp(r.run["v(p1)"][w]))
        rows.append([f"{p.supply:g}", f"{p.r1:g}", f"{p.limit1:.3f}", f"{limit2(p):.3f}", f"{three[0].average:.3f}", f"{max(rip):.2f}",
                     f"{max(plug):.1f}", f"{max(r.heat['limit 1'] for r in three):.1f}", f"{max(r.heat['U1A'] + r.heat['U1B'] for r in three):.1f}"])
    return table(["Supply, V", "R1, ohm", "Limit 1, A", "Limit 2, A", "LEDs, A", "Ripple of the input current, most, mA",
                  "Ripple at the plug, most, mV", "Heat in limit 1, W", "Heat in U1A and U1B, W"], rows)


def section_trip(run) -> str:
    """Limit 2 at the high end of its tolerance, where it leans on limit 1 the most."""
    names = {"flash": "flash", "worst": "1.40 ms of 8.0", "on": "steady"}
    jobs = [(mode, limit2_max(Lamp(rows=2, r1=r1, limit1=l1, limit1_kind="trip", trigger=mode, end=0.45)))
            for r1, l1 in ((3.3, LIMIT1_LOW), (2.7, LIMIT1_LOW), (2.7, LIMIT1)) for mode in names]
    rows = []
    for (mode, p), r in zip(jobs, run(jobs)):
        t, i_in = r.run["t"], r.run["i(v1)"]
        off = float(np.sum(np.diff(t)[(i_in[1:] < 1e-3) & (t[1:] > 0.05)])) / (p.end - 0.05)
        rows.append([f"{p.r1 / (1 - R1_TOL):.3g}", f"{p.limit1:.3f}", f"{limit2(p):.3f}", names[mode],
                     f"{r.run.mean(r.run['i(vled1)'] + r.run['i(vled2)'], 0.05, 0.45):.3f}", f"{100 * off:.0f} %" if off > 0.005 else "never"])
    return table(["R1, ohm", "Limit 1 trips at, A", "Limit 2, A", "Trigger", "LEDs, average, A", "Time switched off"], rows)


def section_value(run) -> str:
    """Limit 1 shorted, so that limit 2 is alone: what its resistor's value does to the light."""
    vals = (3.3, 3.0, 2.7, 2.4, 2.0, 1.8, 1.6)
    jobs = [(str(v), fault_runs(Lamp(rows=2, r1=v), ("limit1",))[1]) for v in vals]
    res = run(jobs)
    return table(["R1, ohm", "Limit 2 at most, A", "Average, A", "Light, W/m2", "Under 90", f"Under {LIMIT2_MOST:g} A"],
                 [[f"{v:g}", f"{limit2(r.run.lamp):.3f}", f"{r.average:.3f}", f"{r.light:.1f}",
                   "yes" if r.light <= LIGHT_MAX else "**NO**",
                   "yes" if limit2(r.run.lamp) < LIMIT2_MOST else "**NO**"] for v, r in zip(vals, res)])


def section_other(run) -> str:
    out = []
    # supply switched off
    jobs = [("off, trigger low", Lamp(trigger="off", supply_off_at=0.02, end=6.0, step=1e-3)),
            ("off, trigger held on", Lamp(trigger="on", supply_off_at=0.1, end=1.5, step=1e-4)),
            ("supply never on, trigger at 25.2 V", Lamp(supply_wave="DC 0", trigger="on", trigger_volts=25.2, vc0=0.0, end=3.0, step=1e-3)),
            ("lamp's ground cut, trigger low", Lamp(faults=("ground",), trigger="off", supply=25.2, end=0.5)),
            ("lamp's ground cut, trigger high", Lamp(faults=("ground",), trigger="on", supply=25.2, fault_at=0.1, end=0.6)),
            ("lamp's ground cut, trigger low, 36 V", Lamp(faults=("ground",), trigger="off", supply=36.0, end=0.5)),
            ("supply reversed, a 25.2 V bench supply", Lamp(supply_wave="PWL(0 0 1u -25.2)", limit1_kind="none", vc0=0.0, trigger="off", end=0.05)),
            ("hot plugging, 25.2 V bench supply, C1 0.06 ohm", Lamp(supply_wave="PWL(0 0 100n 25.2)", limit1_kind="none", vc0=0.0, trigger="off", c1_esr=0.06, end=0.3, step=1e-5)),
            ("hot plugging, 25.2 V bench supply, C1 0.12 ohm", Lamp(supply_wave="PWL(0 0 100n 25.2)", limit1_kind="none", vc0=0.0, trigger="off", end=0.3, step=1e-5)),
            ("hot plugging, 25.2 V bench supply, C1 3 ohm", Lamp(supply_wave="PWL(0 0 100n 25.2)", limit1_kind="none", vc0=0.0, trigger="off", c1_esr=3.0, end=0.3, step=1e-5)),
            ("hot plugging, 36 V bench supply, C1 0.12 ohm", Lamp(supply_wave="PWL(0 0 100n 36)", limit1_kind="none", vc0=0.0, trigger="off", end=0.3, step=1e-5)),
            ]
    rows = []
    for (n, p), r in zip(jobs, run(jobs)):
        d, t = r.run, r.run["t"]
        lit_i = d["i(vled1)"] + d["i(vled2)"]
        t0 = p.supply_off_at or (p.fault_at if p.faults else 0.0)
        w = t > t0 + 1e-5
        lit = np.nonzero(lit_i[w] > 1e-3)[0]
        # the trigger line's current: what flows from the lamp back into the line
        ip = (d["v(p3)"] - d["v(t1)"])
        rows.append([n, f"{1e3 * lit_i[w].max():.1f}", f"{1e3 * lit_i[w][-1]:.3f}",
                     f"{1e3 * (t[w][lit[-1]] - t0):.0f}" if len(lit) else "never lit",
                     f"{(d['v(n2)'] - d['v(lg)']).max():.1f}", f"{(d['v(n2)'] - d['v(n3a)']).max():.1f}",
                     f"{d['i(v1)'][w].max():.2f}", f"{(d['v(vc)'] - d['v(lg)'])[-1]:.1f}", f"{ip.min():.1f}"])
    out.append(table(["Case", "LEDs, most, mA", "LEDs at the end, mA", "Lit for, ms", "Highest at U1's input, V",
                      "Highest across U1, V", "Input current, most, A", "Store at the end, V",
                      "Most reverse voltage on D4, V"], rows))
    # the store's emptying
    r = run([("bleed", Lamp(trigger="off", supply_off_at=0.02, end=15.0, step=2e-3))])[0].run
    v = r["v(vc)"]
    marks = [f"below {x:g} V after {r['t'][np.argmax((v < x) & (r['t'] > 0.021))] - 0.02:.1f} s" for x in (18, 9, 5, 1)]
    out.append("Supply off, trigger low: the store is " + ", ".join(marks) + ".")
    # the trigger's thresholds
    r = run([("ramp", Lamp(trigger="PWL(0 0 10m 0 110m 5 210m 0)", end=0.22, step=1e-5))])[0].run
    en, vt, t = r["v(en)"], r["v(p3)"] - r["v(lg)"], r["t"]
    hi = np.nonzero(en > 2.5)[0]
    out.append(f"A slow ramp on the trigger: on at {vt[hi[0]]:.2f} V, off at {vt[hi[-1]]:.2f} V (required: on by 2.8, off by 1.4).")
    # the flash's edges
    r = run([("edge", Lamp(end=0.0145, step=5e-7))])[0].run
    i, t = r["i(vled1)"], r["t"]
    a = (t > 0.0119) & (t < 0.0129)
    e = (t > 0.0130) & (t < 0.0140)
    fin = i[a][-20:].mean()
    st = t[a][np.nonzero(np.abs(i[a] - fin) > 0.05 * fin)[0][-1]] - 0.012
    out.append(f"A flash: half its current {1e6 * (t[a][np.argmax(i[a] > fin / 2)] - 0.012):.0f} us after the trigger, within 5 % "
               f"after {1e6 * st:.0f} us, highest {i[a].max():.3f} A of {fin:.3f} A; below 10 % "
               f"{1e6 * (t[e][np.nonzero(i[e] > 0.1 * fin)[0][-1]] - 0.013):.0f} us after the trigger ends.")
    return "\n\n".join(out)


def section_double(run) -> str:
    """Two faults, for the owner's information: the design counts one at a time."""
    q = ("short:Q1.d.s", "short:Q201.d.s")
    two = Lamp(rows=2)
    jobs = [(f"supply {v:g} V and both drivers shorted", replace(fault_corner(replace(two, faults=q, end=0.22)), supply=v)) for v in (BRICK_FAILED, 36.0)]
    jobs += [("R2 shorted and Q1 drain to source", fault_corner(replace(two, faults=("short:R2", "short:Q1.d.s"), end=0.22))),
             *((f"both limits shorted, trigger held on, {n} row{'s'[:n - 1]}",
                fault_corner(Lamp(rows=n, faults=("limit1", "tie:N2:VC"), trigger="on", fault_at=0.08, end=0.22))) for n in (1, 2)),
             ("both limits shorted, both drivers shorted, 2 rows", fault_corner(replace(two, faults=("limit1", "tie:N2:VC", *q), end=0.22)))]
    rows = []
    for (n, p), r in zip(jobs, run(jobs)):
        rows.append([n, f"{r.average:.3f}", f"{r.peak:.2f}", f"{light(r.average):.0f}", ", ".join(r.too_hot()) or "yes"])
    first = table(["Two faults", "Average, A", "Peak, A", "Light, W/m2", "Parts stand it"], rows)
    # two lost resistors, one in each way of the marks
    steps = (("right", (1e3, 1e3, 1e3)), ("missing", (1e3, 1e7, 1e3)), ("shorted", (1e3, 1.0, 1e3)))
    one, two_ = ("R83", "R85", "R86"), ("R94", "R96", "R97")
    sets = [(x,) for x in (*one, *two_)] + [(x, y) for x in one for y in two_]
    jobs = [("+".join(s), replace(Lamp(), marks=m, trigger="on", warm=False, end=0.6, step=5e-5, faults=tuple(f"open:{x}" for x in s), fault_at=1e-5)) for s in sets for _, m in steps]
    got = run(jobs)
    rows = []
    for k, s in enumerate(sets):
        x = got[3 * k:3 * k + 3]
        gate = lambda r, g: "high" if float((r.run[f"v({g})"] - r.run["v(lg)"])[-1]) > 4.0 else "low"
        rows.append([" and ".join(s) + " open", *("lit" if r.average > 0.02 else "dark" for r in x), *(" / ".join(gate(x[i], g) for g in ("mg71", "mg91", "mg81", "mg101")) for i in (0, 1, 2))])
    return first + "\n\nLost resistors of the marks' check, the LEDs in place, only the mark changed. The test at fitting wants the gates of Q7 / Q9 / Q8 / Q10 low / low / low / low, high / low / high / low and low / high / low / high.\n\n" + table(
        ["Lost", "Right marks", "One mark missing", "One mark shorted", "Gates, right marks", "Gates, one missing", "Gates, one shorted"], rows)


def start_cases() -> list[tuple[str, Lamp]]:
    up = f"PWL(0 0 1m 24)"
    s = Lamp(limit1_kind="box", supply_wave=up, vc0=0.0, warm=False, trigger="PWL(0 5)", end=1.0, step=5e-5)
    dip = lambda v, long: f"PWL(0 24 200m 24 201m {v} {200 + long}m {v} {201 + long}m 24)"
    d = Lamp(limit1_kind="box", trigger="PWL(0 5)", end=1.2, step=5e-5)
    out = [(f"start, trigger already high, {n} row{'s'[:n - 1]}", replace(s, rows=n)) for n in (1, 2)]
    out += [("start, trigger already high, 2 rows, 22.8 V", replace(s, rows=2, supply=22.8, supply_wave="PWL(0 0 1m 22.8)")),
            ("start, trigger flashing, 2 rows", replace(s, rows=2, trigger="flash")),
            ("start, trigger already high, 2 rows, NO hold-off (U4 open)", replace(s, rows=2, faults=("open:U4.out",), fault_at=1e-5))]
    out += [(f"start, {word} ramp of the box, hold-off {1e3 * h:.0f} ms, trigger already high, 2 rows", replace(s, rows=2, box_ramp=v, hold_off=h))
            for word, v in zip(("slowest", "fastest"), BOX_RAMP[::2]) for h in HOLD_OFF[::2]]
    out += [("start, trigger already high, 2 rows, R20 open (U4 waits 20 ms only)", replace(s, rows=2, hold_off=0.02))]
    out += [(f"dip to {v} V for {long} ms, trigger high, {n} row{'s'[:n - 1]}", replace(d, rows=n, supply_wave=dip(v, long)))
            for v, long, n in ((20, 50, 2), (15, 5, 1), (15, 5, 2), (0, 2, 2), (0, 100, 2))]
    return out


def section_start(run) -> str:
    """Limit 1 with the box's start: a ramp of its output, under its limit; it is off below BOX_OFF."""
    rows = []
    jobs = start_cases()
    for (n, p), r in zip(jobs, run(jobs)):
        d, t = r.run, r.run["t"]
        i, i_in = d["i(vled1)"] + d["i(vled2)"], d["i(v1)"]
        full = t[np.argmax(d["v(p1)"] > p.supply - 0.5)] if p.vc0 == 0 else 0.0
        q = np.concatenate([[0.0], np.cumsum(np.diff(t) * (i[1:] + i[:-1]) / 2)])
        grid = np.arange(0.0, p.end, 1e-3)
        mean = (np.interp(grid, t, q) - np.interp(grid - 0.011, t, q)) / 0.011  # longer than a flash's period
        lit = mean > 0.02
        ups = int(np.sum(lit[1:] & ~lit[:-1]))
        before = i[t < full] if full else np.zeros(1)
        rows.append([n, f"{1e3 * full:.0f}" if full else "-", f"{1e3 * before.max():.1f}" if full else "-", str(ups),
                     f"{1e3 * grid[1:][lit[1:] & ~lit[:-1]][-1]:.0f}" if ups else "-", f"{r.average:.3f}", f"{i_in[t > p.end - 0.04].min():.2f}",
                     f"{i_in[t < 0.36].max():.2f}" if p.vc0 == 0 else "-"])
    return (f"Limit 1 as the eye box starts it: its output climbs at {BOX_RAMP[1]:g} V/s ({BOX_RAMP[0]:g} to {BOX_RAMP[2]:g}), off below {BOX_OFF:g} V, on from {BOX_ON:g} V (the eye box's side, calculated there). "
            "The dips begin at 200 ms. A light that comes on once and stays is what is wanted.\n\n"
            + table(["Case", "Filled after, ms", "LEDs before that, most, mA", "Times the light comes on", "The last time at, ms", "LEDs at the end, average, A",
                     "From the box at the end, least, A", "From the box in the first 0.36 s, most, A"], rows))


def section_drawn(run) -> str:
    """What the box can read: the mean current into the lamp, with the ends of all tolerances."""
    low = replace(limit2_min(Lamp(supply=22.8, limit1=LIMIT1_LOW, driver=-1.0)), led_dv=LED.dv_high)
    high = fault_corner(Lamp())
    corners = (low, Lamp(), high, replace(high, supply=BRICK_FAILED))
    odd = tuple(M850LP1 if k == 2 else LED for k in (1, 2, 3))
    cases = [("rest, without the check of the units", dict(trigger="off", end=0.1)), ("rest, with the check: its test current flows", dict(trigger="off", end=0.1, check=True)),
             ("the check refuses, trigger high (eye lamp in place 2)", dict(trigger="on", end=0.76, check=True, units=odd, step=5e-5)),
             *((f"flash, 1 ms, {hz} a second, {n} row{'s'[:n - 1]}", dict(trigger=f"PULSE(0 5 2m 1u 1u 1m {1000 // hz}m)", rows=n, end=0.202))
               for hz in (100, 50) for n in (1, 2)),
             *((f"steady, {n} row{'s'[:n - 1]}", dict(trigger="on", rows=n, end=0.2)) for n in (1, 2))]
    res = run([(n, replace(c, **kw)) for n, kw in cases for c in corners])
    rows = []
    for k, (n, kw) in enumerate(cases):
        four = res[4 * k:4 * k + 4]
        span = 0.64 if "refuses" in n else 0.1 if "flash" in n else 0.04
        rows.append([n, *(f"{1e3 * x.run.mean(x.run['i(v1)'], kw['end'] - span, kw['end']):.1f}" for x in four),
                     f"{1e3 * min(x.run['i(v1)'][x.run['t'] > kw['end'] - span].min() for x in four[1:2]):.0f} to {1e3 * four[1].run['i(v1)'][four[1].run['t'] > kw['end'] - span].max():.0f}"])
    edges = []
    for name, c in (("lowest", low), ("nominal", Lamp()), ("highest", high)):
        d = run([(name, replace(c, end=0.013, step=5e-7))])[0].run
        t, i = d["t"], d["i(vled1)"]
        w = t > 0.0119
        at = lambda part: 1e6 * (t[w][np.argmax(i[w] > part * float(np.interp(0.0129, t, i)))] - 0.012)
        edges.append(f"{name} {at(0.1):.0f}, {at(0.5):.0f} and {at(0.9):.0f} us")
    shapes = []
    for n in (1, 2):
        for name, c in (("lowest", low), ("nominal", Lamp()), ("highest", high)):
            d = run([(name, replace(c, rows=n, trigger="flash", end=0.112, step=5e-6))])[0].run
            t, i = d["t"] - 0.102, d["i(v1)"]
            w = t >= 0
            most, wide = float(i[w].max()), t[w][i[w] > 0.1]
            shapes.append([str(n), name, f"{1e3 * most:.0f}", f"{1e3 * t[w][np.argmax(i[w])]:.2f}", f"{1e3 * wide[0]:.2f} to {1e3 * wide[-1]:.2f}",
                           *(f"{1e3 * float(np.interp(x, t, i)):.0f}" for x in (0.2e-3, 0.5e-3, 1e-3, 2e-3, 4e-3, 9.9e-3))])
    shape = table(["Rows", "Corner", "Most, mA", "at, ms", "Over 100 mA from, to, ms", "0.2 ms", "0.5 ms", "1 ms", "2 ms", "4 ms", "9.9 ms"], shapes)
    return (table(["The lamp", "Lowest, 22.8 V, mA", "Nominal, 24 V, mA", "Highest, 25.2 V, mA", f"Highest, {BRICK_FAILED:g} V, mA",
                  "Within a period, nominal: least to most, mA"], rows) + "\n\nFrom the trigger's edge to 10, 50 and 90 % of a flash's current: " + "; ".join(edges) + "."
            + "\n\nThe refill at 100 flashes of 1 ms a second, from the trigger's edge, as current into the lamp in mA:\n\n" + shape)

U1_MOST, SURGE_MARGIN = 40.0, 0.15  # V between U1's input and output (its sheet); the least margin wanted


PLUG_LEAST, PLUG_DIP = 20.6, 20.1  # V at the lamp's plug at 0.8 A, the least, and for a moment while motors start (the eye box's side, calculated)
BOX_PLUG_MOST, BOX_BELOW = 27.6, -3.8  # V at the lamp's plug, most and least, with the box's real output (its side's simulation, 2026-12-27; the least was seen before its cure)
HIGH_CLAMP = dict(d2_bv=44.2, d2_ohm=0.09)  # the clamps at their highest: 58.1 V at 77.5 A each


STRAY = (16.0, 8.0, 24.0, 4.0)  # nH: 20 mm at the clamps, 10 mm at C1, 30 mm of leg and track at U1, 5 mm at a 5 V chip; 0.8 nH a mm, ASSUMED
FINE = 10e-9  # s, the longest step round a surge


def surge_cases() -> list[tuple[str, Lamp]]:
    esr, c1 = Lamp().c1_esr, Lamp().c1
    c1s = (("C1 new", {}), ("C1 cold, 5 times its resistance", dict(c1_esr=5 * esr)), ("C1 aged, 5 times its resistance, half its value", dict(c1_esr=5 * esr, c1=c1 / 2)))
    twice = dict(lead_uh=2 * 0.7, lead_ohm=0.035 / 2)  # a lead of twice the inductance, that lets twice the current build up
    out = []
    for cn, c in c1s:
        for v, what in ((BOX_PLUG_MOST, "the box's output, most at our plug"), (24 + 2 * (BOX_PLUG_MOST - 24), "the same, twice as far over 24 V")):
            out.append((f"{what}, store empty | {v:.1f} | - | {cn}", Lamp(supply=v, cable_m=0.02, step=2e-6, limit1_kind="none", trigger="off", **HIGH_CLAMP, **c,
                                                                            supply_wave=f"PWL(0 0 1u {v})", vc0=0.0, end=2e-3)))
        for m in (1.0, 5.0):
            p = Lamp(supply=BRICK_FAILED, cable_m=m, step=2e-6, limit1_kind="none", trigger="off", **HIGH_CLAMP, **c)
            up = dict(supply_wave=f"PWL(0 0 100n {BRICK_FAILED})", vc0=0.0)
            short = dict(faults=("brief:P1:LG:0.2",), fault_at=1e-3, end=3e-3)
            out.append((f"bench: plugged in live, store empty | {BRICK_FAILED:g} | {m:g} | {cn}", replace(p, **up, end=2e-3)))
            out.append((f"bench: lead shorted at the lamp for 0.2 ms, let go | {BRICK_FAILED:g} | {m:g} | {cn}", replace(p, **short)))
            out.append((f"bench: the same, store still empty | {BRICK_FAILED:g} | {m:g} | {cn}", replace(p, **up, **short)))
            out.append((f"bench: the same, twice the current and inductance | {BRICK_FAILED:g} | {m:g} | {cn}", replace(p, **up, **short, **twice)))
        out.append((f"dead short in the lamp, then the box opens | {BRICK_FAILED:g} | 5 | {cn}",
                    replace(p, faults=("tie:P1:LG",), fault_at=1e-3, supply_off_at=1.2e-3, end=3e-3)))
        q = replace(fault_corner(Lamp(rows=2, step=2e-6, end=0.0142, **HIGH_CLAMP, **c)), supply=BRICK_FAILED)
        out.append((f"both rows switched off at full current | {BRICK_FAILED:g} | 5 | {cn}", q))
        on = replace(q, trigger="on", fault_at=5e-3, end=8e-3)
        out.append((f"a unit pulled while lit | {BRICK_FAILED:g} | 5 | {cn}", replace(on, faults=("open:D12",))))
        out.append((f"a row's lead shorted across the units for 0.2 ms, let go | {BRICK_FAILED:g} | 5 | {cn}", replace(on, faults=("brief:LA1:LD1:0.2",))))
        out.append((f"a row's lead shorted to ground for 0.2 ms, let go | {BRICK_FAILED:g} | 5 | {cn}", replace(on, faults=("brief:LA1:LG:0.2",))))
    return [(n, replace(p, stray=STRAY, fine=(event(p), 20e-6, FINE))) for n, p in out]


def event(p: Lamp) -> float:
    """When a surge case's own edge comes: a little before it."""
    if p.supply_off_at is not None:
        return p.supply_off_at - 1e-7
    for f in p.faults:
        if f.startswith(("brief", "pinch")):
            return p.fault_at + float(f.split(":")[-1]) * 1e-3 - 1e-7
        return p.fault_at - 1e-7
    return 0.0 if p.vc0 == 0 else 13e-3 - 1e-7  # plugged in; or the end of the flash that starts at 12 ms


def section_below(run) -> str:
    """The plug's 24 V and its trigger pulled below the lamp's ground for 100 us, and what the parts behind see."""
    rows, jobs = [], []
    for v in (BOX_BELOW, 2 * BOX_BELOW):
        for what in ("24 V", "trigger", "both"):
            p = Lamp(cable_m=0.02, limit1_kind="none", trigger="on", step=1e-6, end=2e-3)
            wave = lambda top: f"PWL(0 {top} 1m {top} 1.001m {v} 1.1m {v} 1.101m {top})"
            p = replace(p, stray=STRAY, fine=(1e-3 - 1e-7, 10e-6, FINE))
            jobs.append((f"{what} | {v:g}", replace(p, **({} if what == "trigger" else dict(supply_wave=wave(24))), **({} if what == "24 V" else dict(trigger=wave(5))))))
    jobs.append((f"24 V reversed for good | {-BRICK_FAILED:g}", Lamp(cable_m=1.0, limit1_kind="none", trigger="on", vc0=0.0, end=0.02, supply_wave=f"PWL(0 0 1m 0 1.001m {-BRICK_FAILED})")))
    for (n, _), r in zip(jobs, run(jobs)):
        d = r.run
        rows.append([*n.split(" | "), *(f"{(d[x] - d['v(lg)']).min():.2f}" for x in ("v(n1)", "v(nd)", "v(sns)", "v(p3)", "v(t1)", "v(t2)", "v(n2)", "v(v5)"))])
    return table(["Pulled below ground", "To, V", "At D2 and D5", "ND, behind D1", "U4's SENSE (-0.3 allowed)", "At D3", "Behind D4", "U2A's input (-0.5 allowed)", "U1's input", "5 V rail"], rows)


def section_pinch(run) -> str:
    """A unit's lead pinched for 0.2 ms while lit and let go, with the marks of the units fitted."""
    t1, t2 = chain_nodes(LED, 1)
    cases = [("LED plus of unit 1 to ground", "LA1:LG"), ("between units 1 and 2 to ground", f"{t1}:LG"), ("between units 2 and 3 to ground", f"{t2}:LG"),
             ("LED minus of unit 3 to ground", "LD1:LG"), ("the row, plus to minus", "LA1:LD1"), ("LED plus of unit 1 to pin 4, the mark", "MS1:LA1")]
    base = replace(fault_corner(Lamp(marks=(1e3, 1e3, 1e3), trigger="on", step=1e-6, end=2.6e-3)), supply=BRICK_FAILED)
    jobs = [(n, replace(base, faults=(f"pinch:{x}:0.2",), fault_at=1.6e-3, fine=(1.8e-3 - 1e-7, 10e-6, FINE), stray=STRAY)) for n, x in cases]
    seen: dict[str, dict[str, list[float]]] = {}
    names = {"VC": "v(vc)", "LA1": "v(la1)", "T1": f"v({t1.lower()})", "T2": f"v({t2.lower()})", "LD1": "v(ld1)", "U2's input at R13": "v(inv1)",
             "U7's input behind 100k (7 allowed)": "v(mi71)", "5 V rail": "v(v5)", "U1's input": "v(n2)", "U2's supply pin": "v(v5a)", "U4's supply pin": "v(v5b)"}
    for (n, p), r in zip(jobs, run(jobs)):
        d = r.run
        w = d["t"] > 1.5e-3
        for name, x in names.items():
            v = (d[x] - d["v(lg)"])[w]
            got = seen.setdefault(n, {}).setdefault(name, [math.inf, -math.inf])
            got[:] = [min(got[0], float(v.min())), max(got[1], float(v.max()))]
    return table(["Pinched for 0.2 ms, let go", *(f"{x}, V" for x in names)],
                 [[n, *(f"{got[x][0]:.2f} to {got[x][1]:.2f}" for x in names)] for n, got in seen.items()])


def section_steps(run) -> str:
    """The highest of the surges again with ever shorter steps and with longer tracks: a peak counts when half the step no longer moves it by 0.5 V."""
    cases = {n: p for n, p in surge_cases()}
    pick = [n for n in cases if n.endswith("C1 cold, 5 times its resistance") and ("store still empty" in n or "twice the current" in n) and "| 1 |" in n]
    pick += [n for n in cases if n.endswith("| 5 | C1 new") and ("shorted to ground" in n or "unit pulled" in n)]
    jobs = [(f"{n} | {h * 1e9:g} | as below", replace(cases[n], fine=(cases[n].fine[0], 20e-6, h))) for n in pick for h in (40e-9, 20e-9, 10e-9, 5e-9, 2.5e-9)]
    jobs += [(f"{n} | {FINE * 1e9:g} | as below, the contact opens in {o * 1e6:g} us{w}", replace(cases[n], opening=o, l1=l)) for n in pick[:2] for w, l in (("", Lamp().l1), (", **without L1**", 1e-3)) for o in (2e-7, 5e-8)]
    jobs += [(f"{n} | {FINE * 1e9:g} | {what}", replace(cases[n], stray=s)) for n in pick[:2] for what, s in (("none", (1e-3,) * 4), ("twice as long", tuple(2 * x for x in STRAY)), ("four times", tuple(4 * x for x in STRAY)))]
    jobs += [(f"{n} | {FINE * 1e9:g} | as below, and {mm} mm of wire from the plug to the board", replace(cases[n], wire_nh=float(mm))) for n in pick[:2] for mm in (50, 100, 200)]
    rows = []
    for (n, p), r in zip(jobs, run(jobs)):
        d, lg = r.run, r.run["v(lg)"]
        across = max(float((d["v(n2u)"] - d[x]).max()) for x in ("v(n3a)", "v(n3b)"))
        a, b, _, c, h, s = n.split(" | ")
        rows.append([a, c, h, s, f"{across:.2f}", f"{(d['v(n1)'] - lg).max():.1f}", f"{(d['v(p1)'] - lg).max():.1f}", f"{(d['v(ld1)'] - lg).max():.1f}", *(f"{(d[x] - lg).min():.3f} to {(d[x] - lg).max():.3f}" for x in ("v(v5a)", "v(v5b)"))])
    return table(["Case", "C1", "Longest step, ns", "Tracks", "Across U1, V", "At the clamps, V", "At the plug's pins, V", "Q1's drain, V", "U2's supply pin, V", "U4's, V"], rows)


def section_surge(run) -> str:
    jobs = surge_cases()
    rows = []
    for (n, p), r in zip(jobs, run(jobs)):
        d = r.run
        lg = d["v(lg)"]
        across = max(float((d["v(n2u)"] - d[x]).max()) for x in ("v(n3a)", "v(n3b)"))
        rows.append([*n.split(" | "), f"{(d['v(n1)'] - lg).max():.1f}", f"{(d['v(nd)'] - d['v(n1)']).max():.1f}", f"{(d['v(n2)'] - lg).max():.1f}", f"{across:.1f}",
                     f"{100 * (1 - across / U1_MOST):.0f} %" + ("" if across <= U1_MOST * (1 - SURGE_MARGIN) else " **TOO LITTLE**"),
                     f"{(d['v(sns)'] - lg).max():.2f}", f"{(d['v(ld1)'] - lg).max():.1f}", f"{(d['v(vc)'] - lg).max():.1f}", f"{max((d[x] - lg).max() for x in ('v(v5a)', 'v(v5b)')):.2f}", f"{min((d[x] - lg).min() for x in ('v(v5a)', 'v(v5b)', 'v(sns)', 'v(t2)', 'v(n2u)', 'v(ref)', 'v(inv1)')):.2f}", f"{d['i(v1)'].max():.0f}"])
    return table(["Case", "Supply, V", "Lead, m", "C1", "At the plug (D2, D5), V", "D1 backward, V (100)", "C1 and U1's input, V (63 for C1)", "Across U1, V (40)", "U1's margin",
                  "U4's SENSE, V (7)", "Q1's drain, V (100)", "The store, V (63)", "Supply pin of U2 and U4, V (6, 7)", "Lowest at any chip's pin, V (-0.3)", "Current in the lead, A"], rows)


def section_crack(run) -> str:
    """A ceramic straight across 24 V, which this board does NOT have: what a cracked one would do, alone and as one of a pair in series."""
    jobs = []
    for node, where, amps in (("N1", "at the plug, behind limit 1", LIMIT1_HIGH), ("VC", "on the store, behind limit 2", limit2(limit2_max(Lamp())))):
        for ohms in (round(BRICK_FAILED / amps), 10, 1):
            for how in ("alone", "pair"):
                p = replace(fault_corner(Lamp(rows=2, trigger="off", end=0.4, faults=(f"crack:{node}:{ohms}:{how}",))), supply=BRICK_FAILED)
                jobs.append((f"{where} | {ohms} | {how}", p))
    rows = []
    for (n, p), r in zip(jobs, run(jobs)):
        d = r.run
        w = (d["v(cr1)"] - d["v(cs1)"]) ** 2 / float(p.faults[0].split(":")[2])
        rows.append([*n.split(" | "), f"{d.mean(w, p.end - 0.04, p.end):.3f}", f"{d.mean(d['v(p1)'] - d['v(lg)'], p.end - 0.04, p.end):.1f}", f"{r.light:.1f}"])
    return table(["Place", "The crack's resistance, ohm", "Alone, or one of two in series", "Heat in the crack, W", "Volts left at the plug", "Light, W/m2"], rows)


def section_check(run) -> str:
    """The proposed check: supply on at t = 0 with the trigger high, so the 300 ms of hold-off must see good units all the time."""
    own, eye = LED, M850LP1
    base = replace(Lamp(), check=True, trigger="on", warm=False, end=0.6, step=5e-5)
    mix = lambda *odd: tuple(eye if k in odd else own for k in (1, 2, 3))
    s = 0.075
    jobs = [("three of our own", {}, "lit"), ("three of our own, flashing", dict(trigger="flash"), "lit"), ("eye lamp in place 2, flashing", dict(trigger="flash", units=mix(2)), "dark"),
            *((f"eye lamp in place {k}", dict(units=mix(k)), "dark") for k in (1, 2, 3)),
            ("eye lamps in places 1 and 2", dict(units=mix(1, 2)), "dark"), ("eye lamps in places 1 and 3", dict(units=mix(1, 3)), "dark"),
            ("eye lamps in all three", dict(units=mix(1, 2, 3)), "dark"),
            ("a unit missing", dict(faults=("open:D12",), fault_at=1e-5), "dark"), ("a unit shorted", dict(faults=("short:D12",), fault_at=1e-5), "dark"),
            ("the row's output shorted", dict(faults=("tie:LA1:LD1",), fault_at=1e-5), "dark"),
            ("our own, one 75 mV high beside two 75 mV low", dict(units_dv=(-s, s, -s)), "lit"),
            ("our own, 40 mV apart at most", dict(units_dv=(-0.02, 0.02, -0.02)), "lit"),
            ("our own, one 25 K colder (+75 mV)", dict(units_dv=(0, s, 0)), "lit"),
            ("our own, one 50 K colder (+150 mV)", dict(units_dv=(0, 2 * s, 0)), "lit"),
            ("eye lamp 75 mV low, ours 75 mV high", dict(units=mix(2), units_dv=(s, -s, s)), "dark"),
            ("eye lamp, 50 K warmer than ours (-150 mV)", dict(units=mix(2), units_dv=(0, -2 * s, 0)), "dark"),
            ("eye lamp, 25 K warmer than ours (-75 mV)", dict(units=mix(2), units_dv=(0, -s, 0)), "dark"),
            ("eye lamp 75 mV low and 25 K warmer, ours 75 mV high", dict(units=mix(2), units_dv=(s, -2 * s, s)), "dark"),
            ("the same with a window twice as wide", dict(units=mix(2), units_dv=(s, -2 * s, s), window=605.0), "dark"),
            ("our own, 75 mV high beside 75 mV low and 25 K colder, a window twice as wide", dict(units_dv=(-s, 2 * s, -s), window=605.0), "lit")]
    broken = [("U5 without supply", tuple(f"open:U5{x}.vcc" for x in "ABCD")), ("U6 without supply", ("open:U6.vcc",)), ("U6 output open", ("open:U6.out",)),
              ("U6 output stuck low", ("stuck:GOOD:0",)), ("U6 output stuck high", ("stuck:GOOD:5",)), ("U5A output stuck low", ("tie:OA:LG",)),
              ("U5A output open", ("open:U5A.out",)), ("SUM to ground", ("tie:SUM:LG",)),
              *((f"{n} {k}", (f"{k}:{n}",)) for n in ("R41", "R42", "R43", "R45", "R46", "R47", "R49", "R50", "R60", "R70", "R71", "R72", "R73", "C8") for k in ("short", "open")),
              ("lead to T1 cut", ("open:U5A.p", "open:U5B.n", "open:R46"))]
    res = run([(n, replace(base, **kw)) for n, kw, _ in jobs])
    say = lambda x: "lit" if x.average > 0.02 else "dark"
    def note(x, want):
        return "as wanted" if say(x) == want else ("**MISSED**" if want == "dark" else "dark without need")
    first = table(["In the row", "Light", "", "LEDs at the end, average, A"], [[n, say(x), note(x, w), f"{x.average:.3f}"] for (n, _, w), x in zip(jobs, res)])
    two = [(n, replace(base, faults=f, fault_at=1e-5, units=u)) for n, f in broken for u in ((), mix(2))]
    rb = run(two)
    rows = []
    for k, (n, _) in enumerate(broken):
        a, b = say(rb[2 * k]), say(rb[2 * k + 1])
        rows.append([n, a, b, "**check lost, and nothing shows it**" if (a, b) == ("lit", "lit") else "shows itself: dark with good units" if a == "dark" else "check still works"])
    second = table(["Part of the check that fails", "Our own units", "Eye lamp in place 2", ""], rows)
    # steady for hours, then one unit pulled and the eye lamp put in its place, with nobody touching the trigger
    live = run([("live", replace(base, warm=True, units=mix(2), faults=("late:D12",), fault_at=0.05, end=0.6)),
                ("on", replace(base, warm=True, units=mix(2), end=0.6)),
                ("glow", replace(base, warm=True, trigger="off", end=0.1)), ("glow28", replace(base, warm=True, trigger="off", supply=BRICK_FAILED, end=0.1))])
    lines = [f"The eye lamp put live in the place of a unit just pulled, trigger high: most current {live[0].peak:.3f} A, average at the end {1e3 * live[0].average:.1f} mA. "
             f"The eye lamp in the row with the lamp already allowed to light: {live[1].run.mean(live[1].run['i(vled1)'], 0, 0.02) * 20:.3f} mC before it is dark, average at the end {1e3 * live[1].average:.1f} mA.",
             f"The test current while the lamp is off: {1e3 * live[2].average:.1f} mA at 24 V, {1e3 * live[3].average:.1f} mA at {BRICK_FAILED:g} V: "
             f"{LED.light_per_amp * live[2].average:.2f} W/m2 at the eyes from our own units, up to {EYE_LAMP_SWAP[2] * live[2].average:.1f} from an eye lamp with its lens."]
    return "\n\n".join([first, second, *lines])


def section_marks(run) -> str:
    """The proposed marks: supply on at t = 0 with the trigger high, as for the check of the units."""
    right, none, eye = (1e3, 1e3, 1e3), 1e7, 47e3
    base = replace(Lamp(), marks=right, trigger="on", warm=False, end=0.6, step=5e-5)
    say = lambda x: "lit" if x.average > 0.02 else "dark"
    at = lambda x, node: float((x.run[f"v({node.lower()})"] - x.run["v(lg)"])[-1])
    cases = [("three marks of 1 kohm", right, "lit"), ("all 1 % high", (1010, 1010, 1010), "lit"), ("all 1 % low", (990, 990, 990), "lit"),
             ("each mark loaded by a chip of 50 kohm (ASSUMED)", (980.4, 980.4, 980.4), "lit"),
             ("one unit without a mark, or a mark that is open, or a unit missing", (1e3, none, 1e3), "dark"), ("the same with a chip of 50 kohm across the pins", (1e3, 50e3, 1e3), "dark"),
             ("one mark shorted", (1e3, 1.0, 1e3), "dark"), ("the eye lamp's own mark, 47 kohm, in one place", (1e3, eye, 1e3), "dark"),
             ("the eye lamp's own mark, 100 kohm, in one place", (1e3, 100e3, 1e3), "dark"), ("the eye lamp's reading resistor, 2.2 kohm, in one place", (1e3, 2.2e3, 1e3), "dark"),
             ("three eye lamps with 47 kohm", (eye, eye, eye), "dark"), ("two marks open", (none, none, 1e3), "dark"), ("two marks shorted", (1e3, 1.0, 1.0), "dark"),
             ("one shorted and one of 2 kohm: the sum is right again", (1.0, 2e3, 1e3), "dark")]
    res = run([(n, replace(base, marks=m)) for n, m, _ in cases])
    note = lambda x, want: "as wanted" if say(x) == want else ("**MISSED**" if want == "dark" else "dark without need")
    GATES = (("MG71", "MG91"), ("MG81", "MG101"))  # way 1, way 2: over the upper edge?, under the lower?
    first = table(["The marks", "At R83 and R94, V", "Way 1 / way 2", "Light", ""],
                  [[n, f"{at(x, 'MS1'):.3f}", " / ".join("good" if max(at(x, g), at(x, h)) < 2.5 else "bad" for g, h in GATES), say(x), note(x, w)] for (n, _, w), x in zip(cases, res)])
    # every part lost or shorted: does a wrong mark still mean dark, and does the test at fitting find the fault?
    ways = (("7", ("R83", "R84", "R85", "R86", "R87", "R88", "R89", "R101", "R102", "C9", "D7", "Q7", "Q9")), ("8", ("R94", "R95", "R96", "R97", "R98", "R99", "R100", "R103", "R104", "C11", "D8", "Q8", "Q10")))
    broken = [("nothing (the test itself)", ())]
    broken += [(f"{n} {k}", (f"{k}:{n}" + (".d.s" if n[0] == "Q" and k == "short" else ".d" if n[0] == "Q" else ""),)) for n in ("R80", "R81", "R82") for k in ("short", "open")]
    for u, names in ways:
        broken += [(f"U{u} missing", (f"gone:U{u}A,U{u}B",)), (f"U{u} without supply", (f"open:U{u}A.vcc", f"open:U{u}B.vcc"))]
        broken += [(f"U{u}{x} output {k}", (f"tie:MO{q}1:LG",) if k == "stuck low" else (f"open:U{u}{x}.out",)) for x, q in (("A", u), ("B", {"7": 9, "8": 10}[u])) for k in ("stuck low", "open")]
        broken += [(f"{n} {k}", (f"{k}:{n}" + (".d.s" if n[0] == "Q" and k == "short" else ".d" if n[0] == "Q" else ""),)) for n in names for k in ("short", "open")]
        broken += [(f"Q{q} gate to {pin}", (f"short:Q{q}.{x}",)) for q in (u, {"7": 9, "8": 10}[u]) for pin, x in (("source", "g.s"), ("drain", "d.g"))]
    broken += [("U7 and U8 missing", ("gone:U7A,U7B,U8A,U8B",)), ("all four switches missing", ("gone:Q7,Q8,Q9,Q10",)), ("the link R90 left in: TWO ways bridged by hand", ("tie:EN:RT1",))]
    steps = [("right", right, ()), ("missing", (1e3, none, 1e3), ()), ("shorted", (1e3, 1.0, 1e3), ()), *((f"touch {g}", right, (f"tie:{g}:V5",)) for w in GATES for g in w)]
    rb = run([(n, replace(base, faults=(*f, *touch), fault_at=1e-5, marks=m)) for n, f in broken for _, m, touch in steps])
    rows = []
    for k, (n, _) in enumerate(broken):
        x = dict(zip((s for s, *_ in steps), rb[len(steps) * k:len(steps) * (k + 1)]))
        upper = lambda s, high: all(at(x[s], w[0]) > 4.0 if high else at(x[s], w[0]) < 0.5 for w in GATES)
        lower = lambda s, high: all(at(x[s], w[1]) > 4.0 if high else at(x[s], w[1]) < 0.5 for w in GATES)
        points = upper("right", False) and lower("right", False) and upper("missing", True) and lower("missing", False) and upper("shorted", False) and lower("shorted", True)
        passes = points and say(x["right"]) == "lit" and all(say(x[s]) == "dark" for s, *_ in steps[1:])
        wrong = [s for s in ("missing", "shorted") if say(x[s]) == "lit"]
        verdict = ("dark with right marks: shows itself" if say(x["right"]) == "dark" else "still dark for a wrong mark" if not wrong else f"**LIT with a mark {' and with one '.join(wrong)}**")
        ways_say = lambda s: "/".join("good" if max(at(x[s], g), at(x[s], h)) < 2.5 else "bad" for g, h in GATES)
        rows.append([n, say(x["right"]), f"{say(x['missing'])} ({ways_say('missing')})", f"{say(x['shorted'])} ({ways_say('shorted')})", verdict, "nothing to find" if n.startswith("nothing") and passes else "yes" if not passes else "**no**"])
    live = run([("live", replace(base, warm=True, faults=("open:RM12",), fault_at=0.05, end=0.6))])[0]
    i, t = live.run["i(vled1)"], live.run["t"]
    late = t[(t > 0.05) & (i > 0.05)]
    return "\n\n".join([first, table(["Part that fails", "Right marks", "One mark missing (way 1/way 2)", "One mark shorted", "", "Found by the test at fitting"], rows),
                        f"A mark that opens while the lamp is lit: dark {1e3 * (late[-1] - 0.05) if len(late) else 0:.1f} ms later, average at the end {1e3 * live.average:.1f} mA.", section_marks2(run)])


def section_short(run) -> str:
    """A dead short of the 24 V: a source that goes on feeding at its limit, beside one that goes off at once and leaves the lead to itself."""
    rows, jobs = [], []
    for where, at in (("at the lamp", "P1:LG"), ("at the box's end of the lead", "BOX:0")):
        for m in (1.0, 5.0):
            for source, kw in ((f"goes on at {LIMIT1_HIGH:g} A", dict(limit1_kind="hold", limit1=LIMIT1_HIGH)), ("off at once, for 1 ms", dict(limit1_kind="off"))):
                for edge, t0 in (("shorted", 1e-3), ("let go", 1.2e-3)):
                    p = Lamp(rows=2, supply=BRICK_FAILED, cable_m=m, trigger="on", faults=(f"brief:{at}:0.2",), fault_at=1e-3, end=3e-3, step=1e-6, stray=STRAY, fine=(t0 - 1e-7, 20e-6, FINE), **HIGH_CLAMP, **kw)
                    jobs.append((f"{where} | {m:g} | {source} | {edge}", p))
    for (n, p), x in zip(jobs, run(jobs)):
        d, lg = x.run, x.run["v(lg)"]
        w = (d["t"] > p.fine[0]) & (d["t"] < p.fine[0] + 2e-4)
        lo = lambda *names: min(float((d[k] - lg)[w].min()) for k in names)
        across = max(float((d["v(n2u)"] - d[k])[w].max()) for k in ("v(n3a)", "v(n3b)"))
        rows.append([*n.split(" | "), f"{lo('v(n1)'):.1f} to {(d['v(n1)'] - lg)[w].max():.1f}", f"{(d['v(nd)'] - d['v(n1)'])[w].max():.1f}", f"{lo('v(nd)'):.2f}", f"{lo('v(sns)'):.2f}",
                     f"{lo('v(v5a)', 'v(v5b)'):.2f}", f"{lo('v(t2)', 'v(ref)', 'v(inv1)'):.2f}", f"{across:.1f}"])
    return table(["Dead short for 0.2 ms", "Lead, m", "The source", "Edge", "At the plug, V", "D1 backward, V (100)", "ND, lowest, V", "U4's SENSE, lowest (-0.3)", "5 V pins, lowest", "U2's inputs and U4's output, lowest (-0.3)", "Across U1, V (40)"], rows)


def section_hot(run) -> str:
    """U1 overheated: it goes off by itself and comes back when it has cooled. How often is not in its sheet, so three rates."""
    cases = [("both in order", ()), ("U1A off for good, U1B in order", ("hot:U1A:0.01",)), *((f"both off and on {hz:g} times a second", (f"hot:U1A,U1B:{hz:g}",)) for hz in (2, 20, 200)),
             ("U1A alone off and on 20 times a second", ("hot:U1A:20",))]
    rows = []
    for rows_n in (1, 2):
        jobs = [(n, replace(fault_corner(Lamp(rows=rows_n, trigger="on")), faults=f, fault_at=0.1, end=1.1, step=5e-5)) for n, f in cases]
        for (n, _), x in zip(jobs, run(jobs)):
            i, t = x.run["i(vled1)"] + x.run["i(vled2)"], x.run["t"]
            w = t > 0.1
            dark = float(np.trapezoid((i[w] < 0.05).astype(float), t[w]))
            avg = x.run.mean(i, 0.1, 1.1)
            rows.append([n, str(rows_n), f"{avg:.3f}", f"{light(avg):.1f}", f"{max(x.run['i(vled1)'][w].max(), x.run['i(vled2)'][w].max()):.2f}", f"{i[w].min():.2f} to {i[w].max():.2f}", f"{100 * dark:.0f} %"])
    return table(["U1", "Rows", "Average over a second, A", "Light, W/m2", "Peak in a row, A", "All rows, lowest to highest, A", "Dark"], rows)


def section_half(run) -> str:
    """Why the average light does not hang on the step: one fault again with half of it, and a quarter."""
    rows = []
    for name in (LIMIT2_GONE, "Q1 d to s"):
        for k in (1, 2, 4):
            a, b = run([(name, replace(p, step=p.step / k)) for p in fault_runs(Lamp(rows=2), all_faults()[name])])
            rows.append([name, f"{1e6 * a.run.lamp.step:g}", f"{fault_light((a, b)):.2f}", f"{max(a.peak, b.peak):.3f}"])
    return table(["Fault", "Longest step, us", "Light, W/m2", "Peak in a row, A"], rows)


def section_common(run) -> str:
    """The 5 V rail and the trigger as common causes: everything that hangs on them taken as lost, and what still limits the light."""
    base = Lamp(rows=2)
    full = ("tie:LD1:LG", "tie:LD2:LG", "open:U4.out")
    noshunt = ("open:U3", "open:U9", "open:U210")
    cases = [("5 V gone (shorted to ground)", ("tie:V5:LG",)), ("5 V at 5.5 V", (*noshunt, "stuck:V5:5.5")), ("5 V at 7 V, the most U4 and the marks' chips stand", (*noshunt, "stuck:V5:7")),
             ("all three shunts open, the rail as high as it goes: THREE faults", noshunt), ("U3 and U9 open, U210 of row 2 left: TWO faults", noshunt[:2]),
             ("**5 V too high, and everything on it taken as dead in the worst way:** both drivers full on for good, trigger, hold-off and marks without effect", full),
             ("24 V (25.2) on the trigger for good", ("trigger:25.2",)), ("28.3 V on the trigger for good (the brick failed as well: TWO faults)", ("trigger:28.3",)), ("24 V on the trigger, and U4 and both ways of the marks dead too", ("trigger:25.2", "open:U4.out"))]
    rows = []
    for n, f in cases:
        a, b = run([(n, p) for p in fault_runs(base, f)])
        top = lambda name: max(float((x.run[name] - x.run["v(lg)"])[x.run["t"] > x.run.lamp.fault_at + 1e-3].max()) for x in (a, b))
        lt = fault_light((a, b))
        rows.append([n, f"{lt:.1f}" + (" **OVER 90**" if lt > LIGHT_MAX else ""), f"{max(a.average, b.average):.3f}", f"{max(a.peak, b.peak):.2f}", f"{top('v(v5)'):.2f}", f"{top('v(t2)'):.2f}", ", ".join(sorted(set(a.too_hot() + b.too_hot()))) or "yes"])
    first = table(["Common cause, two rows, the worst corner", "Light, W/m2", "Average, A", "Peak in a row, A", "5 V rail, V", "U2A's input and U4's output, V (7)", "Parts stand it"], rows)
    off = [("24 V on the trigger, then the box switches the 24 V off", replace(fault_corner(Lamp(rows=n, faults=("trigger:25.2",), fault_at=0.02)), trigger="on", supply_off_at=0.1, end=0.6, step=5e-5)) for n in (1, 2)]
    lines = []
    for (n, p), x in zip(off, run(off)):
        i, t = x.run["i(vled1)"] + x.run["i(vled2)"], x.run["t"]
        dark = lambda a: f"{1e3 * (t[np.nonzero(i > a)[0][-1]] - 0.1):.0f} ms"
        lines.append(f"{n}, {p.rows} row{'s'[:p.rows - 1]}: under 0.1 A after {dark(0.1)}, under 1 mA after {dark(1e-3)}, though the trigger stays at 25.2 V.")
    return first + "\n\n" + "\n\n".join(lines)


def section_housing(run) -> str:
    """A pad under a live tab fails: with the housing on the lamp's ground, on the rig's earth, and floating (then it takes two pads)."""
    tabs = (("U1A's tab", "N3A"), ("U1B's tab", "N3B"), ("Q1's tab", "LD1"), ("Q201's tab", "LD2"), ("R2's upper end", "VC"), ("R2's lower end", "LR1"), ("R202's lower end", "LR2"))
    cases = [(f"{n} | on the lamp's ground", (f"tie:{x}:LG",)) for n, x in tabs] + [(f"{n} | on the rig's earth, the box's 0 V earthed", (f"tie:{x}:0",)) for n, x in tabs]
    for k, (n, x) in enumerate(tabs):
        cases += [(f"{n} and {m} | floating: TWO pads", (f"tie:{x}:{y}",)) for m, y in tabs[k + 1:]]
    rows = []
    for n, f in cases:
        a, b = run([(n, p) for p in fault_runs(Lamp(rows=2), f)])
        rest = run([(n, replace(fault_corner(Lamp(rows=2, faults=f)), trigger="off", fault_at=0.02, end=0.42, step=5e-5))])[0]
        t = rest.run["t"]
        glow, feed = rest.average, rest.run.mean(rest.run["i(v1)"], 0.3, 0.42)
        lt = fault_light((a, b))
        flash = a.run.mean(a.run["i(v1)"], a.run.lamp.end - 0.1, a.run.lamp.end)
        rows.append([*n.split(" | "), f"{lt:.1f}" + (" **OVER 90**" if lt > LIGHT_MAX else ""), f"{distance(lt - EYE_LAMP):.0f}", f"{a.average:.3f}", f"{b.average:.3f}", f"{glow:.3f}", f"{1e3 * feed:.0f}", f"{flash:.2f}",
                     f"{float(max((x.run['v(ld1)'] - x.run['v(lg)']).max() for x in (a, b))):.0f}", ", ".join(sorted(set(a.too_hot() + b.too_hot()))) or "yes"])
    return table(["What touches the housing", "The housing", "Light, W/m2", "90 is reached at, cm", "LEDs in flash, average, A", "LEDs in steady, A", "**LEDs at rest,** trigger low, A", "The box sees at rest, mA (5 in order)",
                  "in flash, average, A", "Highest at LD1, V", "Parts stand it"], rows)


def section_strands(run) -> str:
    """A loose strand between neighboring contacts of a unit's socket, for good, with the marks fitted."""
    base = Lamp(marks=(1e3, 1e3, 1e3))
    led, mark = ("LA1", *chain_nodes(LED, 1), "LD1"), ("MS1", "MA1", "MB1", "LG")
    cases = [(f"unit {k + 1}: {what}", (f"tie:{x}:{y}",)) for k in range(3) for what, x, y in
             (("1 and 2, LED plus to minus", led[k], led[k + 1]), ("1 and 4, LED plus to the mark's upper end", led[k], mark[k]), ("2 and 3, LED minus to the mark's lower end", led[k + 1], mark[k + 1]), ("3 and 4, across the mark", mark[k], mark[k + 1]))]
    rows = []
    for n, f in cases:
        a, b = run([(n, p) for p in fault_runs(base, f)])
        d, w = b.run, b.run["t"] > 0.2
        v = {x: (d[f"v({x.lower()})"] - d["v(lg)"])[w] for x in ("MS1", "MA1", "MB1", "MI71", "V5")}
        burn = max(float(np.mean((x - y) ** 2) / 1e3) for x, y in ((v["MS1"], v["MA1"]), (v["MA1"], v["MB1"]), (v["MB1"], 0)))
        rows.append([n, "lit" if b.average > 0.05 else "dark", f"{fault_light((a, b)):.1f}", f"{max(a.peak, b.peak):.2f}", f"{v['MI71'].max():.2f}", f"{v['V5'].max():.2f}", f"{burn:.2f}"])
    return table(["Strand, pins", "At the end", "Light, W/m2", "Peak in the row, A", "Marks' chips' inputs, V (7)", "5 V rail, V", "Most heat in one mark, W"], rows)


def section_marks2(run) -> str:
    """Row 2: its link JP2, a pinch into its marks, and a set of marks fitted by half."""
    base = replace(Lamp(rows=2, marks=(1e3, 1e3, 1e3), trigger="on", led_dv=LED.dv_low), supply=BRICK_FAILED)
    row2 = [f"R{k}" for k in (280, 281, 282, *range(283, 290), *range(294, 305))] + ["U207A", "U207B", "U208A", "U208B", "C209", "C211", "D207", "D208", "Q207", "Q208", "Q209", "Q210", "RM21", "RM22", "RM23"]
    pinch = "brief:MS2:LA2:20"
    cases = [("JP2 to 5 V, row 2 in use", {}, ()), ("JP2 to 5 V, pinched", {}, (pinch,)), ("JP2 to ground, row 2 off", {"jp2": "LG"}, ()), ("JP2 to ground, pinched", {"jp2": "LG"}, (pinch,)),
             ("JP2 without a shunt", {"jp2": "none"}, ()), ("JP2 without a shunt, pinched", {"jp2": "none"}, (pinch,)),
             ("JP2 without a shunt, pinched, U210 lost: TWO faults and a missing shunt", {"jp2": "none"}, (pinch, "gone:U210")),
             ("JP2 to 5 V, U210 shorted", {}, ("short:U210",)), ("JP2 to 5 V, row 2's marks and link not fitted at all", {}, ("gone:" + ",".join(row2),)),
             ("JP2 to 5 V, U207 and U208 not fitted", {}, ("gone:U207A,U207B,U208A,U208B",))]
    jobs = [(n, replace(base, faults=f, fault_at=0.01, end=0.05, step=2e-5, **kw)) for n, kw, f in cases]
    rows = []
    for (n, p), x in zip(jobs, run(jobs)):
        d, t = x.run, x.run["t"]
        w, after = (t > 0.015) & (t < 0.029), t > 0.045
        v = lambda name, when=w: float((d[name] - d["v(lg)"])[when].max())
        lit = lambda k, when: "lit" if float(d[f"i(vled{k})"][when].mean()) > 0.02 else "dark"
        have = "R280" not in "".join(p.faults)
        mt = v("v(mt2)") if have else 0.0
        rows.append([n, f"{v('v(v52)'):.2f}", f"{max(v('v(mi72)'), v('v(mi82)')):.2f}" if have else "-", f"{v('v(v5)'):.2f}", lit(1, w), lit(2, w), lit(1, after), lit(2, after),
                     f"{mt ** 2 / 2490:.3f} / {(v('v(ms2)') - mt) ** 2 / 1000 if have else 0:.3f}"])
    return "Row 2 and its link JP2, 28.3 V in, both rows' units plugged in, the trigger held on. Pinched: LED plus of row 2 onto pin 4, for 20 ms.\n\n" + table(
        ["Case", "V52, V (7 allowed)", "U207's and U208's inputs, V (7 allowed)", "V5, V", "Row 1", "Row 2", "Row 1 after it", "Row 2 after it", "R281 / R282, W"], rows)


def runner(workers: int):
    def run(jobs: list[tuple[str, Lamp]]) -> list[Result]:
        with ThreadPoolExecutor(workers) as ex:
            return list(ex.map(lambda j: measure(*j), jobs))
    return run


ONE_ROW = (*SYSTEM_FAULTS, *ROW_FAULTS, *(n for n in STRING_FAULTS if n.endswith(("VC", "LA1", "LB11", "LB12", "LD1"))), "Q1 d to s", "Q1 d to g", "U1A in to out", "R1A short", "R1A open", "R2 short", "R3 short", "R12 open", "R11 short",
           "U2A output stuck high", "U2B output stuck high", "C2 open", "C2 short")


def keeper(folder: Path | None):
    """Keeps each finished section in `folder` under the name of this file's content, so that a stopped run goes on where it was."""
    mark = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:16]

    def keep(name: str, make):
        f = folder / f"{mark}-{name}.json" if folder else None
        if f is not None and f.exists():
            return json.loads(f.read_text())
        got = make()
        if f is not None:
            f.write_text(json.dumps(got))
        print(f"{name}: done", flush=True)
        return got
    return keep


def write_tables(run, keep) -> str:
    base = Lamp()
    faults, worst, worst_name, _ = keep("faults-2", lambda: section_faults(run, replace(base, rows=2), keep=keep))
    one, w1, n1, _ = keep("faults-1", lambda: section_faults(run, base, ONE_ROW, keep))
    if w1 > worst:
        worst, worst_name = w1, n1 + " (one row)"
    make = {"housing": section_housing, "strands": section_strands, "common": section_common, "marks": section_marks, "steps": section_steps, "surge": section_surge, "below": section_below, "short": section_short, "hot": section_hot,
            "pinch": section_pinch, "half": section_half, "rail": section_rail, "pair": section_pair, "back": section_back, "low": section_low, "reading": section_reading, "lost": section_lost}
    first = {n: keep(n, lambda g=g: g(run)) for n, g in make.items()}
    housing, strands, common, marks, steps, surge, below, short, hot, pinch, half, rail, pair, back, low, reading, lost = first.values()
    check = keep("check", lambda: section_check(run))
    normal = keep("normal", lambda: section_normal(run))
    drawn = keep("drawn", lambda: section_drawn(run))
    start = keep("start", lambda: section_start(run))
    value = keep("value", lambda: section_value(run))
    other = keep("other", lambda: section_other(run))
    double = keep("double", lambda: section_double(run))
    trip = keep("trip", lambda: section_trip(run))
    crack = keep("crack", lambda: section_crack(run))
    hi1, hi2 = fault_corner(base).limit1, limit2(limit2_max(base))
    most = max(hi1, hi2)
    verdict = (f"**A SINGLE FAULT PASSES {LIGHT_MAX:g} W/m2: {worst_name}, {worst:.1f} W/m2.**" if worst > LIGHT_MAX else
               f"**No single fault passes {LIGHT_MAX:g} W/m2 in this simulation. The worst: {worst_name}, {worst:.1f} W/m2.**")
    name, lo, hi = EYE_LAMP_SWAP
    rest = LED.light_per_amp * 5 / 6  # the row's two other units and the second lamp's three
    least, highest = limit2(base) * (lo + rest / 1.4), hi2 * (hi + rest)
    swap = (f"**A WRONG LIGHT ON THE ROW CAN PASS IT, and no current limit stops that:** {name}, lamp held on: {least:.0f} to **{highest:.0f} W/m2** with the other units, "
            f"with no eye lamp in its own place; {EYE_LAMP:g} more if another one is there. COMPUTED from wl-xgaze's figures for that lamp, not simulated.")
    return f"""# The behavior lamp's two limits, simulated: tables

Written by `tools/simulate_lamp.py`; do not edit. **A simulation with simplified models, not a measurement.** The circuit, its
parts and what is assumed: [the circuit](../../superpowers/specs/2026-12-27-lamp-circuit.md).

{set_values(base)}

{verdict}

{swap}

**The LED: {LED.name}, {LED.in_series} in series a row, one row or two; {LED.note}.**

Light at the eyes = the eye lamp + {LED.light_per_amp:.1f} W/m2 for each ampere of a lamp's average current, all rows together, **both lamps taken to carry
it** ({EYE_LAMP:g} W/m2 for the eye lamp in order, {EYE_LAMP_FAULT:g} at fault), by the design's own rule, at 60 cm. **Nearer it is more:** "90 is reached at" gives the distance from the behavior lamps' units to the eyes, the eye lamp's own share held as it is.
"Average" is over the last 40 ms of a run, and it is **read in the LEDs themselves,** the mean of a row's three, so it holds wherever the current comes in or leaves.

## 1. No fault

{normal}

"All high" and "all low": the limits, the flash's current and the supply's or the units' voltage at the ends of their tolerances. "Parts stand it"
holds U1A and U1B to 125 C and Q1 to 150 C, with the housing {K_HOUSE:g} K/W above air of {T_AIR:g} C (the first is what the housing is REQUIRED to do, the
second is ASSUMED), and a resistor or D1 to half its rating (with a fault: to its rating). 28.3 V is the most the lamp's socket gets while the 24 V brick
has failed upward (told by the eye box's side, calculated and simulated there, not measured); 36 V is only the least voltage that every part has to
stand, and heat there is shown, not required.

## 2. One fault at a time

Two rows, which give the most light. Every run in the corner that gives the most light and current: 25.2 V, limit 1 at {hi1:.3f} A (its highest), limit 2 at
{hi2:.3f} A (1.30 V, R1A and R1B -1 %), the flash's current at its highest, units of the lowest forward voltage. "Flash": 1 ms of 10, the fault just before a
flash with the store full. "Steady": the trigger held on, the fault at 0.08 s; its peak and its time are counted from the fault. "Above the
level": how long the mean of 10 ms stays more than 2 % above the lowest limit still in order. The light is counted from the larger of two averages: the last
40 ms, and the first second after the fault with the store's charge in it. "unit gets 1.9 A of 1" means that an LED may be harmed, not an eye.
U1B, R1B and row 2 have the same parts as U1A, R1A and row 1, so they are not run again.

{faults}

**Another light on a row** gets the same limited current, at most {hi2:.2f} A on average ({most:.2f} A if limit 2 has failed), so its own light for each
ampere decides. For the eye lamp see the top of this page.

## 2a. The same with one row

{one}

## 2b. Limit 2 gone, and the lamp's hold-off

Without limit 2 the lamp can pull its supply low enough for U4 to darken it; it comes back after 0.3 s, and may stay. So U4 is **not** counted as a limit: in
the tables above it does not see a low supply. Here it does.

{back}

## 2c. The least supply, and R2

{low}

### The check before a session: what the box reads, and when

The trigger goes high with the store full, and stays. "Right" is every lamp in order; the lowest voltages are at the plug, behind 5 m of warm lead. Means of 10 ms, counted from the trigger.

{reading}

Limit 2 lost in each of its four ways, every tolerance that keeps the current low (R2 +5 %, the driver and what is left of limit 2 at their lowest), from the lowest supply up. "Missed": the box, {100 * READ_ERROR:g} % off, could read {READ_FAIL:g} A or less and pass it.

{lost}

**The solver.** ngspice is run with four settings, one after the other, until one finishes. On three ordinary faults with one row (limit 2 bypassed, Q1 shorted, P1 onto LA1) all four gave the same average within 0.1 mA; peaks of a few microseconds differ, up to 1.0 against 1.7 A at a wire's first touch.
Which setting finished is said under the table of one row; it was not kept for the two-row table.

**The step.** These are averages over 40 ms and more of a current that loops of 100 kHz and slower hold; nanoseconds carry no charge that counts. Shown on two faults:

{half}

## 2d. Common causes: the 5 V rail and the trigger

On the 5 V hang: the drivers' amplifiers U2B and U202 and the level they follow, the trigger's comparator U2A, the hold-off U4, and both ways of the marks. On neither the 5 V nor
the trigger hang **limit 2** (U1A, U1B, R1A, R1B, fed from the 24 V alone) and **limit 1** (in the box).

{common}

## 2e. U1 overheated

The sheet (onsemi) gives a shutdown at 180 C, typical and not tested in production, and no word on when it comes back. Steady light, the worst corner, from the moment it first goes off:

{hot}

## 2f. The 5 V rail

Both rows and the marks of both.

{rail}

## 2g. A live tab on the housing

Four tabs are live (U1A, U1B, Q1, Q201), and R2 and R202 press on the metal too. Two rows, the worst corner.

{housing}

## 3. The value of limit 2's resistors

Limit 1 shorted, trigger held on, two rows, so that limit 2 is alone. Limit 2 must also stay under {LIMIT2_MOST:g} A, so that it is always the
lower of the two.

{value}

## 4. Both limits limiting at once

Limit 1 as a pass element with a current loop of its own; the trigger held on; two rows; everything else nominal. Each row is three runs, with
that loop at 5, 50 and 500 kHz, and gives the worst of them.

{pair}

## 5. A limit 1 that trips

It switches off after 5 ms of limiting and tries again after 100 ms (both ASSUMED). Two rows, limit 2 at the high end of its tolerance.

{trip}

## 6. Plugging, cutting, switching off, and the flash's shape

One row.

{other}

## 6a. Surges at the input

The box's output is given by its highest voltage at our plug. The bench supply has no limit and no resistance of its own. In brackets each part's rating; U1 is to keep {100 * SURGE_MARGIN:.0f} %.

{surge}

Tracks as assumed: 20 mm to the clamps, 10 mm to C1, 30 mm to U1's input leg, 5 mm to a 5 V chip's supply pin, 0.8 nH a mm. Longest step {FINE * 1e9:g} ns for 20 us round the edge, 1 to 10 us elsewhere.
The highest again with other steps and tracks:

{steps}

Below ground, lowest voltage against the lamp's ground:

{below}

A dead short of the 24 V, both rows lit, {BRICK_FAILED:g} V. TPS2660, the box's limiter, goes off within 250 ns at 1.87 times its limit, "for only a few microseconds", and then feeds at its limit (its sheet, 9.3.5.2);
here once a source that never stops feeding and once one that is off for 1 ms:

{short}

The units' leads, lowest and highest voltage against the lamp's ground, {BRICK_FAILED:g} V in. A comparator of §9 sees its tap through 10 kohm.

{pinch}

## 7. Two faults at once

Not counted by the design; shown so that nobody is surprised.

{double}

## 8. Start, and a dip of the supply

{start}

## 8a. A cracked ceramic straight across the supply

**The board has none:** C1 and C2 are aluminum capacitors, and its ceramics sit behind 430 kohm, 2.6 kohm or in signals. This shows why, at {BRICK_FAILED:g} V, limit 1
at {LIMIT1_HIGH:g} A and the lamp off (100 nF each, ASSUMED). The first resistance is the one that heats the most.

{crack}

## 9. PROPOSED, not decided: a check of the units against each other

One row. The supply comes on with the trigger high; the check has to see good units through the whole hold-off. **It does not count as a protection**
until real units of both kinds are measured: no spread is stated for either, and 75 mV each way is ASSUMED.

{check}

## 9a. PROPOSED, not decided: a mark on each of our own units

One row, without the comparison of §9. A mark is 1 kohm across pins 3 and 4 of a unit's plug; the three are read in series, twice: way 1 is U7 with Q7 and Q9,
way 2 is U8 with Q8 and Q10. Each of the four comparators has to pull its switch's gate low before the row can light.

**The test at fitting,** as counted in the last column: with right marks all four gates are under 0.5 V and the lamp is lit; with one mark missing, those of Q7 and Q8 are
over 4 V, with one shorted those of Q9 and Q10, and it is dark; and with right marks again, each gate touched to 5 V by itself makes it dark. "Yes": at least one of these fails.

{marks}

A loose strand between neighboring contacts of a unit's socket (1-2, 2-3, 3-4, 4-1), for good, marks fitted, one row, the worst corner. Without the marks pins 3 and 4 lead nowhere on the board.

{strands}

## 10. What the lamp draws from the box

The mean current into the lamp, for the box's "no_current": over 100 ms in flash, 40 ms at rest and in steady, 640 ms while the check refuses. One row's check is counted; a second row with a check of its own adds its test current again.

{drawn}
"""


def set_values(p: Lamp) -> str:
    return (f"Set values: limit 1 {p.limit1:g} A, R1A and R1B {p.r1:g} ohm each (limit 2 {limit2(p):.3f} A), R2 and R202 {p.r2:g} ohm, "
            f"R3 and R203 {p.r3:g} ohm, R11 {p.r11 / 1e3:g} kohm, C2 {p.c2 * 1e6:g} uF; {p.led.name}, {p.led.in_series} in series. "
            f"L1 {p.l1:g} uH, R19 {p.r19:g} ohm, C1 {p.c1 * 1e6:g} uF, R4 and R24 {p.r4 / 1e3:g} kohm; the marks' edges by {p.mark_high / 1e3:g} and {p.mark_low / 1e3:g} kohm.")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", help="run only the faults whose name holds this, and print them")
    ap.add_argument("--rows", type=int, default=2)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--keep", type=Path, help="a folder for finished sections; the same script then goes on where it stopped")
    ap.add_argument("--out", type=Path, default=TABLES)
    a = ap.parse_args()
    if ngspice() is None:
        print("ngspice is not installed", file=sys.stderr)
        return 2
    if a.only:
        for n, f in all_faults().items():
            if a.only in n:
                for r in measure_fault(n, Lamp(rows=a.rows), f):
                    print(f"{n}: average {r.average:.3f} A, peak {r.peak:.2f} A, light {r.light:.1f} W/m2, "
                          f"{r.down * 1e3:.0f} ms, {r.too_hot() or 'stands it'}")
        return 0
    text = write_tables(runner(a.workers), keeper(a.keep))
    a.out.write_text(text)
    print(next(x for x in text.splitlines() if x.startswith("**No single") or x.startswith("**A SINGLE")))
    return 1 if "**A SINGLE FAULT PASSES" in text else 0


if __name__ == "__main__":
    sys.exit(main())
