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
import math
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
    light_per_amp: float  # W/m2 at the eyes for each ampere of average current, BOTH lamps, at worst
    k_junction: float  # K/W from the junction to the solder point, at most
    k_board: float     # K/W from the solder point to the housing
    t_max: float       # C, the junction's highest temperature allowed here

    def volts(self, amps: float) -> float:
        return self.c + self.a * math.log(amps) + self.r * amps


# Sheet 1.0 of 2026-04-02. The curve is fitted to its graph I(V) and table: 2.32 V at 0.02 A, 2.42 at 0.1, 2.67 at 1, 2.75 at
# 1.5, 3.25 at 5. Lowest 2.55 and highest 3.35 V at 1.5 A; +0.17 V at -40 C and -0.15 V at 125 C (its graph at 1 A).
# Light: the design's section 3. The board's 10 K/W is ASSUMED; the junction may reach 165 C, held here to 125.
SFH4728CS = Led("ams OSRAM SFH 4728CS", "LED under review", 4, a=0.0584, c=2.542, r=0.123, dv_low=-0.20, dv_high=0.60,
                dv_cold=0.17, dv_hot=-0.15, steady_max=1.5, peak_max=5.0, light_per_amp=43.3, k_junction=5.3, k_board=10.0,
                t_max=125.0)
LED = SFH4728CS  # the lamp's LED: the one line to change


def light(amps: float, eye: float = EYE_LAMP, led: Led = LED) -> float:
    """Light at the eyes, W/m2, when BOTH behavior lamps carry this average current."""
    return eye + led.light_per_amp * amps


@dataclass(frozen=True)
class Lamp:
    """One lamp, its lead and the box in front of it. Defaults: everything nominal."""

    supply: float = 24.0
    # limit 1, in the eye box: a model, not a part
    limit1: float = 0.38
    # hold: an ideal limiter; loop: one with a loop of limit1_hz; trip: it switches off; none: a bench supply
    limit1_kind: str = "hold"
    limit1_hz: float = 50e3
    trip_after: float = 5e-3   # ASSUMED: s of limiting before the tripping kind switches off
    trip_retry: float = 0.1    # ASSUMED: s until it tries again
    cable_m: float = 3.0
    # limit 2: U1 (LM317B) and R1, which is R1A beside R1B, twice this value each
    r1: float = 3.4
    vref: float = 1.25         # 1.20 to 1.30 V, onsemi LM317 sheet
    # the store and the driver
    c2: float = 1000e-6
    c2_esr: float = 0.03
    r2: float = 2.4  # R2A and R2B, half each
    r3: float = 0.2
    c1_esr: float = 0.65
    # the LEDs, and the shift of each one's forward voltage from typical, V
    led: Led = LED
    led_dv: float = 0.0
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
    step: float = 10e-6
    maker_models: str | None = None  # a folder with TI's LM317_TRANS.LIB and tlv9302.lib
    maker_parts: str = "U1 U2"


R1_TOL = 0.01


def limit2_max(lamp: Lamp) -> Lamp:
    """Limit 2 at the high end of its parts' tolerance."""
    return replace(lamp, vref=1.30, r1=lamp.r1 * (1 - R1_TOL))


def limit2_min(lamp: Lamp) -> Lamp:
    return replace(lamp, vref=1.20, r1=lamp.r1 * (1 + R1_TOL))


# The corner every fault is run in: both limits at their highest, the highest supply in tolerance,
# LEDs of the lowest forward voltage (2.55 V at 1.5 A), so that average and peak are both the largest.
def fault_corner(base: Lamp) -> Lamp:
    return limit2_max(replace(base, supply=25.2, limit1=base.limit1 * 1.1, led_dv=base.led.dv_low))


MODELS = """
.model DSCH D(IS=1e-7 N=1.05 RS=0.08 BV=100 CJO=200p)
.model DSIG D(IS=2.5e-9 N=1.9 RS=0.6 BV=100 CJO=2p)
.model DTVS D(IS=1e-12 N=1.0 RS=0.3 BV=42.1 IBV=1m CJO=600p)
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
.subckt OPA p n vcc vee out
Bz 0 z I=3m*tanh(V(p,n)*2.0944) - 0.1*max(V(z)-V(vcc)-1,0) - 0.1*min(V(z)-V(vee)+1,0)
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
.subckt REF5 k a
Bz k a I=max(0,(V(k,a)-5.0)/0.5)
D1 a k DESD
.ends
.subckt TVS a b
D1 m a DTVS
D2 m b DTVS
.ends
"""


def chain_nodes(led: Led) -> list[str]:
    """The nodes between the LEDs, from the top."""
    return [f"LB{k}" for k in range(1, led.in_series)]


def parts(p: Lamp) -> dict[str, tuple[str, list[str]]]:
    """Every part on the lamp's board: (netlist text after the nodes, its nodes). LG = the lamp's ground."""
    chain = ["LA0", *chain_nodes(p.led), "LD"]
    leds = {f"D{11 + k}": ("DLED", [chain[k], chain[k + 1]]) for k in range(p.led.in_series)}
    return {
        "F1": ("0.153", ["P1", "N1"]),
        "D2": ("TVS", ["N1", "LG"]),
        "D1": ("DSCH", ["N1", "N2"]),
        "C1": (f"47u|{p.c1_esr}", ["N2", "LG"]),
        "U1": (f"LM317 PARAMS: vref={p.vref}", ["N2", "VC", "N3"]),
        "R1A": (f"{2 * p.r1}", ["N3", "VC"]),
        "R1B": (f"{2 * p.r1}", ["N3", "VC"]),
        "C2": (f"{p.c2}|{p.c2_esr}", ["VC", "LG"]),
        "R5": ("10k", ["VC", "LG"]),
        "R2A": (f"{p.r2 / 2}", ["VC", "LR"]),
        "R2B": (f"{p.r2 / 2}", ["LR", "LA"]),
        **leds,
        "Q1": ("MN", ["LD", "G", "S"]),
        "R3": (f"{p.r3}", ["S", "LG"]),
        "R4": ("2.2k", ["VC", "V5"]),
        "U3": ("REF5", ["V5", "LG"]),
        "C3": ("100n|0.05", ["V5", "LG"]),
        "D3": ("TVS", ["P3", "LG"]),
        "D4": ("DSIG", ["P3", "T1"]),
        "R6": ("10k", ["T1", "T2"]),
        "R7": ("1.5k", ["T2", "LG"]),
        "C4": ("1n|0.1", ["T2", "LG"]),
        "R8": ("100k", ["V5", "TH"]),
        "R9": ("4.3k", ["TH", "LG"]),
        "R10": ("150k", ["EN", "T2"]),
        "U2A": ("OPA", ["T2", "TH", "V5", "LG", "EN"]),
        "R11": ("15k", ["EN", "REF"]),
        "R12": ("1k", ["REF", "LG"]),
        "R13": ("1k", ["S", "INV"]),
        "R14": ("330k", ["V5", "INV"]),
        "C5": ("1n|0.1", ["GO", "INV"]),
        "U2B": ("OPA", ["REF", "INV", "V5", "LG", "GO"]),
        "R15": ("100", ["GO", "G"]),
        "R16": ("100k", ["G", "LG"]),
    }


PINS = {"U1": ["in", "adj", "out"], "Q1": ["d", "g", "s"],
        "U2A": ["p", "n", "vcc", "vee", "out"], "U2B": ["p", "n", "vcc", "vee", "out"]}


def _emit(name: str, text: str, nodes: list[str]) -> str:
    ns = " ".join(nodes)
    k = name[0]
    if k == "C":
        c, esr = text.split("|")
        return f"{name} {nodes[0]} {name}_e {c}\nR{name}e {name}_e {nodes[1]} {esr}"
    if text == "TVS" or k == "U":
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
    `trigger:VOLTS` (the line held there), `cut` (the trigger line open) or `limit1` (limit 1 shorted).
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
        elif kind == "stuck":
            extra += [f"Vk{k} K{k} LG {rest[1]}", f"Rk{k} K{k} K{k}a 20", f"Sf{k} K{k}a {rest[0]} flt 0 SF"]
        elif kind == "trigger":
            extra += [f"Vk{k} K{k} 0 {rest[0]}", f"Sf{k} K{k} TL flt 0 SF"]
        elif kind not in ("ground", "cut", "limit1"):
            raise ValueError(f)
    lib = []
    if p.maker_models:  # TI's own models in place of ours (LM317 is TI's part, not onsemi's); fetched by hand, never committed
        if "U1" in p.maker_parts:
            ps["U1"] = ("LM317_TRANS", [ps["U1"][1][0], ps["U1"][1][1], ps["U1"][1][2], ps["U1"][1][2]])
        if "U2" in p.maker_parts:
            ps["U2A"], ps["U2B"] = (("TLV9302", ps[u][1]) for u in ("U2A", "U2B"))
        lib = [f'.include "{Path(p.maker_models) / f}"' for f in ("LM317_TRANS.LIB", "tlv9302.lib")]
    is_led = p.led.a / 0.0258649
    i_s = math.exp(-(p.led.c + p.led_dv) / p.led.a)
    out = ["* one behavior lamp, by tools/simulate_lamp.py", MODELS, *lib,
           f".model DLED D(IS={i_s:.6e} N={is_led:.5f} RS={p.led.r} BV=1000 CJO=300p)"]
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
    elif p.limit1_kind == "loop":  # a pass element whose current loop has this bandwidth; saturates like a switch
        kk = 2 * math.pi * p.limit1_hz * 1e-6
        out += [f"B1x 0 L1X I={kk}*({i1}-I(V1)) - 10*max(V(L1X)-2,0) - 10*min(V(L1X),0)", "C1x L1X 0 1u", "R1x L1X 0 1e8",
                "B1 SUP BX I=max(0,min(V(L1X),V(SUP,BX)/0.15))"]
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
    # the lead: 22 AWG, 0.053 ohm a meter and wire; its inductance ASSUMED 0.7 uH a meter for the pair
    r = 0.053 * p.cable_m
    out += [f"Rc1 BOX CA {r}", f"Lc CA P1 {0.7e-6 * p.cable_m}", "Rdl CA P1 200", "Cp1 P1 0 1n"]
    if "ground" in p.faults:
        out += [f"Rg LG LGs {r}", "Sg LGs 0 nflt 0 SF"]
    else:
        out.append(f"Rg LG 0 {r}")
    out += [f"Vt TS 0 {trigger_wave(p)}", "Rt TS TL 100"]
    out.append("Scut TL P3 nflt 0 SF" if "cut" in p.faults else f"Rtl TL P3 {r}")
    out.append("Rp3 P3 LG 1e9")
    out.append("Vled LA LA0 0")
    for name, (text, nodes) in ps.items():
        out.append(_emit(name, text, nodes))
    out += extra
    vc0 = p.vc0 if p.vc0 is not None else min(p.supply - 2.2, 34.0)
    ic = [f"V(VC)={vc0}"]
    if p.supply_wave is None:
        ic.append(f"V(N2)={p.supply - 0.5}")
    else:
        ic.append("V(N2)=0")
    if p.limit1_kind == "trip":
        ic += ["V(TT)=0", "V(TR)=0", "V(T_ON)=1"]
    out.append(".ic " + " ".join(ic))
    out.append(OPTIONS)
    out.append(f".tran {p.step} {p.end} 0 {p.step}")
    return "\n".join(out)


PROBES = ["i(Vled)", "i(V1)", "v(SUP)", "v(BX)", "v(P1)", "v(N1)", "v(N2)", "v(N3)", "v(VC)", "v(LR)", "v(LA)", "v(LA0)",
          "v(LD)", "v(S)", "v(V5)", "v(LG)", "v(P3)", "v(EN)", "v(G)", "v(GO)", "v(T1)"]


def probes(p: Lamp) -> list[str]:
    return PROBES + [f"v({n})" for n in chain_nodes(p.led)]


class SimError(RuntimeError):
    pass


def ngspice() -> str | None:
    return shutil.which("ngspice") or next((x for x in ("/opt/homebrew/bin/ngspice",) if Path(x).exists()), None)


@dataclass
class Run:
    lamp: Lamp
    d: dict[str, np.ndarray] = field(repr=False)

    def __getitem__(self, k: str) -> np.ndarray:
        return self.d[k]

    def mean(self, y: np.ndarray, a: float, b: float) -> float:
        t = self.d["t"]
        q = np.concatenate([[0.0], np.cumsum(np.diff(t) * (y[1:] + y[:-1]) / 2)])
        return float((np.interp(b, t, q) - np.interp(a, t, q)) / (b - a))

    def powers(self) -> dict[str, np.ndarray]:
        """What each part turns into heat, W, over time. An LED's includes the light it sends out."""
        d, r = self.d, self.lamp
        i = d["i(vled)"]
        cut_r1 = [x for x in ("R1A", "R1B") if f"open:{x}" in r.faults]
        shorted_r1 = any(f"short:{x}" in r.faults for x in ("R1A", "R1B"))
        one = (d["v(n3)"] - d["v(vc)"]) / (2 * r.r1)  # through each half of R1
        u1 = one * (2 - len(cut_r1))
        chain = [d["v(la0)"], *(d[f"v({n.lower()})"] for n in chain_nodes(r.led)), d["v(ld)"]]
        fin = d["i(v1)"]
        return {
            "limit 1": (d["v(sup)"] - d["v(bx)"]) * fin,
            "D1": (d["v(n1)"] - d["v(n2)"]) * fin,
            "U1": (d["v(n2)"] - d["v(n3)"]) * (fin if shorted_r1 else u1),
            "R1": (d["v(n3)"] - d["v(vc)"]) * (0 * one if shorted_r1 else one),  # each half
            "R2A": (d["v(vc)"] - d["v(lr)"]) * i,
            "R2B": (d["v(lr)"] - d["v(la)"]) * i,
            "LED": np.max([x - y for x, y in zip(chain, chain[1:])], axis=0) * i,  # the hottest one
            "Q1": np.maximum(0, (d["v(ld)"] - d["v(s)"]) * i),
            "R3": (d["v(s)"] - d["v(lg)"]) * i,
            "R4": (d["v(vc)"] - d["v(v5)"]) ** 2 / 2200,
        }


OPTIONS = ".options method=gear reltol=2e-3 abstol=1e-9 vntol=1e-5 itl4=200 rshunt=1e12 gmin=1e-12"
# Tried in turn when ngspice cannot step on at a fault's edge: (options, factor on the longest step).
# They change how the equations are solved, not the circuit.
SOLVERS = ((OPTIONS, 1.0),
           (".options method=gear reltol=5e-3 abstol=1e-7 vntol=1e-4 itl4=400 rshunt=1e10 gmin=1e-10 chgtol=1e-12", 0.5),
           (".options method=trap reltol=3e-3 abstol=1e-7 vntol=1e-4 itl4=400 rshunt=1e10 gmin=1e-10 chgtol=1e-12", 0.3),
           (".options method=gear reltol=1e-2 abstol=1e-6 vntol=1e-3 itl4=1000 rshunt=1e9 gmin=1e-9 chgtol=1e-11", 0.2))


def simulate(p: Lamp, timeout: float = 600) -> Run:
    last: SimError | None = None
    for options, factor in SOLVERS:
        try:
            return _simulate(replace(p, step=p.step * factor), options, timeout)
        except SimError as e:
            last = e
    assert last is not None
    raise last


def _simulate(p: Lamp, options: str, timeout: float) -> Run:
    exe = ngspice()
    if exe is None:
        raise SimError("ngspice is not installed")
    with tempfile.TemporaryDirectory(prefix="lamp-") as tmp:
        deck = Path(tmp) / "lamp.cir"
        deck.write_text(netlist(p).replace(OPTIONS, options)
                        + "\n.control\nset wr_singlescale\nset numdgt=8\nrun\nwrdata out.txt "
                        + " ".join(probes(p)) + "\nquit\n.endc\n.end\n")
        r = subprocess.run(["nice", exe, "-b", *(["-D", "ngbehavior=psa"] if p.maker_models else []), str(deck)],
                           cwd=tmp, capture_output=True, text=True, timeout=timeout)
        out = Path(tmp) / "out.txt"
        log = r.stdout + r.stderr
        bad = [x for x in log.splitlines() if any(w in x.lower() for w in ("error", "singular matrix", "too small"))]
        if r.returncode != 0 or bad or not out.exists():
            raise SimError(f"ngspice failed on {p}: " + "; ".join(bad[:4] or [log[-400:]]))
        a = np.loadtxt(out)
    d = {"t": a[:, 0]} | {n.lower(): a[:, j + 1] for j, n in enumerate(probes(p))}
    if d["t"][-1] < 0.999 * p.end:
        raise SimError(f"the run stopped at {d['t'][-1]:.4f} s of {p.end}: {p}")
    keep = np.concatenate([[True], np.diff(d["t"]) > 0])
    return Run(p, {k: v[keep] for k, v in d.items()})



# ---- what is read from a run ---------------------------------------------------------------------

T_HOUSE = 60.0  # C, the housing where the parts are bolted or soldered, at its hottest. ASSUMED
# part: (kelvin per watt from the junction to the housing, highest temperature allowed, kelvin per watt for 1 ms)
# U1 5.0 and Q1 1.1 K/W to the case are the sheets'; 1.0 K/W for an insulating pad is ASSUMED. Q1's 0.2 is read
# from its figure 11. Q1 is held to 150 C (175 allowed), U1 to its sheet's 125 C.
HEAT = {"U1": (6.0, 125.0, None), "Q1": (2.1, 150.0, 0.2)}
# W, the sheets' ratings (D1: 15 K/W to its pads, 60 to 125 C and a margin). Without a fault held to half of it.
RATED = {"D1": 2.0, "R1": 1.0, "R2A": 2.0, "R2B": 2.0, "R3": 2.0, "R4": 1.0}


@dataclass
class Result:
    name: str
    average: float      # A, LEDs, over the last 40 ms
    second: float       # A, LEDs, average over the first second from the fault (or the start)
    peak: float         # A
    down: float         # s until the mean of 10 ms is, for good, no more than the steady level; 0: never above
    heat: dict[str, float]
    run: Run = field(repr=False)

    @property
    def amps(self) -> float:
        """The current the light is counted from: the larger of the two averages."""
        return max(self.average, self.second)

    @property
    def light(self) -> float:
        return light(self.amps, led=self.run.lamp.led)

    def too_hot(self) -> list[str]:
        out = []
        led = self.run.lamp.led
        heat = HEAT | {"LED": (led.k_junction + led.k_board, led.t_max, None)}
        if self.peak > led.peak_max:
            out.append(f"LED {self.peak:.1f} A of {led.peak_max:g}")
        if self.average > led.steady_max:
            out.append(f"LED {self.average:.2f} A on average")
        for n, w in self.heat.items():
            if n in heat:
                k, top, k1 = heat[n]
                t = T_HOUSE + k * w + (k1 * float(self.run.powers()[n].max()) if k1 else 0)
                if t > top:
                    out.append(f"{n} {t:.0f} C")
            elif n in RATED and w > RATED[n] * (1.0 if self.run.lamp.faults else 0.5):
                out.append(f"{n} {w:.1f} W")
        return out


def measure(name: str, p: Lamp) -> Result:
    r = simulate(p)
    i, t = r["i(vled)"], r["t"]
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
    return Result(name, avg, avg + max(0.0, extra), float(i[t >= t0].max()),
                  float(grid[over[-1]] - t0) if len(over) else 0.0, heat, r)


def limit2(p: Lamp) -> float:
    return p.vref / p.r1 + 50e-6


LIMIT2_FAULTS = ("short:U1.in.out", "short:U1.in.adj", "short:U1.adj.out", "open:U1.adj", "short:R1A", "short:R1B", "tie:N2:VC")


def steady_level(p: Lamp) -> float:
    """The lowest limit still in order: what the lamp can carry on average."""
    left = []
    if "limit1" not in p.faults and p.limit1_kind != "none":
        left.append(p.limit1)
    if not any(f in LIMIT2_FAULTS for f in p.faults):
        half = 0.5 if any(f in ("open:R1A", "open:R1B") for f in p.faults) else 1.0
        left.append(half * limit2(p))
    return min(left) if left else math.inf


TWO_PIN = ["F1", "D2", "D1", "C1", "R1A", "R1B", "C2", "R5", "R2A", "R2B", "R3", "R4", "U3", "C3", "D3",
           "D4", "R6", "R7", "C4", "R8", "R9", "R10", "R11", "R12", "R13", "R14", "C5", "R15", "R16"]

SYSTEM_FAULTS = {
    "limit 1 shorted (nothing limits in the box)": ("limit1",),
    "limit 2 bypassed as a whole (24 V behind D1 to the store)": ("tie:N2:VC",),
    "trigger line stuck high, 5 V": ("trigger:5",),
    "trigger line shorted to 24 V (25.2)": ("trigger:25.2",),
    "trigger line cut": ("cut",),
    "ground wire cut": ("ground",),
    "driver always on (Q1 drain to ground)": ("tie:LD:LG",),
}
CHIP_FAULTS = {
    **{f"U1 {a} to {b}": (f"short:U1.{a}.{b}",) for a, b in (("in", "out"), ("adj", "out"), ("in", "adj"))},
    **{f"U1 {a} open": (f"open:U1.{a}",) for a in ("in", "adj", "out")},
    **{f"Q1 {a} to {b}": (f"short:Q1.{a}.{b}",) for a, b in (("d", "s"), ("g", "s"), ("d", "g"))},
    **{f"Q1 {a} open": (f"open:Q1.{a}",) for a in ("d", "g", "s")},
    "U2A output stuck high": ("stuck:EN:5",), "U2A output stuck low": ("stuck:EN:0",),
    "U2B output stuck high": ("stuck:GO:5",), "U2B output stuck low": ("stuck:GO:0",),
    "U2 pins 1-2 (output A, input A-)": ("tie:EN:TH",), "U2 pins 2-3 (inputs A)": ("tie:TH:T2",),
    "U2 pins 3-4 (input A+, ground)": ("tie:T2:LG",), "U2 pins 5-6 (inputs B)": ("tie:REF:INV",),
    "U2 pins 6-7 (input B-, output B)": ("tie:INV:GO",), "U2 pins 7-8 (output B, 5 V)": ("tie:GO:V5",),
    "U2 without supply": ("open:U2A.vcc", "open:U2B.vcc"),
}


def all_faults(led: Led = LED) -> dict[str, tuple[str, ...]]:
    leds = [f"D{11 + k}" for k in range(led.in_series)]
    return {**SYSTEM_FAULTS, **{f"LED chain to ground after LED {k}": (f"tie:{n}:LG",) for k, n in enumerate(chain_nodes(led), 1)},
            **CHIP_FAULTS, **{f"{n} {k}": (f"{k}:{n}",) for n in TWO_PIN + leds for k in ("short", "open")}}


def fault_runs(base: Lamp, faults: tuple[str, ...]) -> tuple[Lamp, Lamp]:
    """The same fault in flash (just before a flash, the store full) and in steady."""
    p = fault_corner(replace(base, faults=faults))
    return replace(p, trigger="flash", end=0.25), replace(p, trigger="on", fault_at=0.1, end=0.3)


def measure_fault(name: str, base: Lamp, faults: tuple[str, ...]) -> tuple[Result, Result]:
    a, b = fault_runs(base, faults)
    return measure(name, a), measure(name, b)


def fault_light(pair: tuple[Result, Result]) -> float:
    return max(x.light for x in pair)


DECISIVE = ("limit 1 shorted (nothing limits in the box)", "limit 2 bypassed as a whole (24 V behind D1 to the store)", "R1A short",
            "trigger line stuck high, 5 V", "Q1 d to s")


def over_the_limit(base: Lamp, names: tuple[str, ...] = DECISIVE) -> dict[str, float]:
    """Of these faults, those whose light passes 90 W/m2, with their light. Empty is what the lamp must give."""
    faults = all_faults(base.led)
    got = {n: fault_light(measure_fault(n, base, faults[n])) for n in names}
    return {n: x for n, x in got.items() if x > LIGHT_MAX}


# ---- the tables ----------------------------------------------------------------------------------

def table(head: list[str], rows: list[list[str]]) -> str:
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
                     + ["| " + " | ".join(r) + " |" for r in rows])


def ms(x: float) -> str:
    return "never above" if x <= 0 else f"{x * 1e3:.0f}"


def section_normal(run) -> str:
    rows = []
    for sup in (22.8, 24.0, 25.2, BRICK_FAILED, 36.0):
        for mode, label in (("flash", "flash, 1 ms of 10"), ("worst", "flash, 1.40 ms of 8.0"), ("on", "steady")):
            p = Lamp(supply=sup, trigger=mode, end=0.242 if mode == "worst" else 0.24)
            rows.append((f"{sup:g} | {label}", replace(p, c2=1000e-6)))
    high, low_v = (LED.volts(1.5) + x for x in (LED.dv_high, LED.dv_low))
    for name, kw in ((f"LEDs {high:.2f} V, store 800 uF, limits low", dict(led_dv=LED.dv_high, c2=800e-6, limit1=0.342)),
                     (f"LEDs {high:.2f} V and coldest, store 800 uF, limits low", dict(led_dv=LED.dv_high + LED.dv_cold, c2=800e-6, limit1=0.342)),
                     (f"LEDs {low_v:.2f} V, limits high", dict(led_dv=LED.dv_low, limit1=0.418)),
                     (f"LEDs {low_v:.2f} V and hottest, limits high", dict(led_dv=LED.dv_low + LED.dv_hot, limit1=0.418))):
        for mode, label in (("worst", "flash, 1.40 ms of 8.0"), ("on", "steady")):
            low = kw["limit1"] < 0.38
            p = Lamp(supply=22.8 if low else 25.2, trigger=mode, end=0.242 if mode == "worst" else 0.24, **kw)
            rows.append((f"{p.supply:g}, {name} | {label}", (limit2_min if low else limit2_max)(p)))
    for sup in (BRICK_FAILED, 36.0):
        for mode, label in (("worst", "flash, 1.40 ms of 8.0"), ("on", "steady")):
            hot = fault_corner(Lamp(trigger=mode, end=0.242 if mode == "worst" else 0.24))
            rows.append((f"{sup:g}, LEDs {low_v:.2f} V, limits high | {label}", replace(hot, supply=sup)))
    res = run([(n, p) for n, p in rows])
    out = []
    for (n, p), r in zip(rows, res):
        d, t = r.run, r.run["t"]
        i = d["i(vled)"]
        # the current just before the light goes off, in the last flashes
        width, period = (1.4e-3, 8e-3) if p.trigger == "worst" else (FLASH, PERIOD)
        ends = [2e-3 + k * period + width - 5e-6 for k in range(200)]
        last = [float(np.interp(x, t, i)) for x in ends if p.end - 0.05 < x < p.end - 1e-4]
        end_i = f"{min(last):.2f}" if p.trigger != "on" else "-"
        h = r.heat
        out.append([*n.split(" | "), f"{r.average:.3f}", f"{r.peak:.2f}", end_i, f"{light(r.average):.1f}",
                    f"{light(r.average, EYE_LAMP_FAULT):.1f}",
                    f"{h['U1']:.1f}", f"{h['Q1']:.1f}", f"{h['R1']:.2f}", f"{h['R2A']:.2f}", f"{LED.in_series * h['LED']:.1f}",
                    ", ".join(r.too_hot()) or "yes"])
    return table(["Supply, V, and corner", "Trigger", "Average, A", "Peak, A", "At a flash's end, A", "Light, W/m2",
                  "Light, eye lamp at fault", "U1, W", "Q1, W", "R1A, W", "R2A, W", "All LEDs, W", "Parts stand it"], out)


def section_faults(run, base: Lamp) -> tuple[str, float, str, list[str]]:
    fs = all_faults(base.led)
    jobs = [(n, p) for n, f in fs.items() for p in fault_runs(base, f)]
    res = run(jobs)
    rows, worst, worst_name, hot = [], 0.0, "", []
    for k, n in enumerate(fs):
        a, b = res[2 * k], res[2 * k + 1]
        lt = fault_light((a, b))
        if lt > worst + 1e-6:
            worst, worst_name = lt, n
        th = sorted(set(a.too_hot() + b.too_hot()))
        if th:
            hot.append(n)
        h = {x: max(a.heat[x], b.heat[x]) for x in a.heat}
        mark = " **OVER 90**" if lt > LIGHT_MAX else ""
        rows.append([n, f"{a.average:.3f}", f"{a.peak:.2f}", ms(a.down), f"{b.average:.3f}", f"{b.peak:.2f}", ms(b.down),
                     f"{lt:.1f}{mark}", f"{h['limit 1']:.1f}", f"{h['U1']:.1f}", f"{h['Q1']:.1f}", f"{h['R2A']:.2f}",
                     ", ".join(th) or "yes"])
    return table(["Fault", "Flash: average, A", "peak, A", "above the level for, ms", "Steady: average, A", "peak, A",
                  "above the level for, ms", "Light, W/m2", "Limit 1, W", "U1, W", "Q1, W", "R2A, W",
                  "Parts stand it"], rows), worst, worst_name, hot


def section_pair(run) -> str:
    speeds = (5e3, 50e3, 500e3)
    sets = [(3.4, x) for x in (0.342, 0.355, 0.3677, 0.38, 0.418)] + [(3.94, x) for x in (0.342, 0.418)]
    jobs = [(f"{r1} | {l1}", Lamp(r1=r1, limit1=l1, limit1_kind="loop", limit1_hz=hz, trigger="on", end=0.15, step=5e-6))
            for r1, l1 in sets for hz in speeds]
    # the same two limits at the brick's worst voltage: where the heat goes then
    sets += [(3.4, 0.342, BRICK_FAILED), (3.4, 0.418, BRICK_FAILED)]
    jobs += [("hot", replace(jobs[0][1], limit1=l1, limit1_hz=hz, supply=v)) for _, l1, v in sets[-2:] for hz in speeds]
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
                     f"{max(plug):.1f}", f"{max(r.heat['limit 1'] for r in three):.1f}", f"{max(r.heat['U1'] for r in three):.1f}"])
    return table(["Supply, V", "R1, ohm", "Limit 1, A", "Limit 2, A", "LEDs, A", "Ripple of the input current, most, mA",
                  "Ripple at the plug, most, mV", "Heat in limit 1, W", "Heat in U1, W"], rows)


def section_trip(run) -> str:
    """Limit 2 at the high end of its tolerance, where it leans on limit 1 the most."""
    names = {"flash": "flash", "worst": "1.40 ms of 8.0", "on": "steady"}
    jobs = [(mode, limit2_max(Lamp(r1=r1, limit1=l1, limit1_kind="trip", trigger=mode, end=0.45)))
            for r1 in (3.4, 3.94) for l1 in (0.342, 0.38, 0.418) for mode in names]
    rows = []
    for (mode, p), r in zip(jobs, run(jobs)):
        t, i_in = r.run["t"], r.run["i(v1)"]
        off = float(np.sum(np.diff(t)[(i_in[1:] < 1e-3) & (t[1:] > 0.05)])) / (p.end - 0.05)
        rows.append([f"{p.r1 / (1 - R1_TOL):.3g}", f"{p.limit1:.3f}", f"{limit2(p):.3f}", names[mode],
                     f"{r.run.mean(r.run['i(vled)'], 0.05, 0.45):.3f}", f"{100 * off:.0f} %" if off > 0.005 else "never"])
    return table(["R1, ohm", "Limit 1 trips at, A", "Limit 2, A", "Trigger", "LEDs, average, A", "Time switched off"], rows)


def section_value(run) -> tuple[str, dict[float, float]]:
    """Limit 1 shorted, so that limit 2 is alone: what its resistor's value does to the light."""
    vals = (3.94, 3.4, 3.0, 2.7, 2.4, 2.2, 2.0)
    jobs = [(str(v), fault_runs(Lamp(r1=v), ("limit1",))[1]) for v in vals]
    res = run(jobs)
    got = {v: r.light for v, r in zip(vals, res)}
    return table(["R1, ohm", "Limit 2 at most, A", "Average, A", "Light, W/m2", "Under 90"],
                 [[f"{v:g}", f"{limit2(r.run.lamp):.3f}", f"{r.average:.3f}", f"{r.light:.1f}",
                   "yes" if r.light <= LIGHT_MAX else "**NO**"] for v, r in zip(vals, res)]), got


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
            ("hot plugging, 25.2 V bench supply, C1 0.3 ohm", Lamp(supply_wave="PWL(0 0 100n 25.2)", limit1_kind="none", vc0=0.0, trigger="off", c1_esr=0.3, end=0.3, step=1e-5)),
            ("hot plugging, 25.2 V bench supply, C1 0.65 ohm", Lamp(supply_wave="PWL(0 0 100n 25.2)", limit1_kind="none", vc0=0.0, trigger="off", end=0.3, step=1e-5)),
            ("hot plugging, 25.2 V bench supply, C1 3 ohm", Lamp(supply_wave="PWL(0 0 100n 25.2)", limit1_kind="none", vc0=0.0, trigger="off", c1_esr=3.0, end=0.3, step=1e-5)),
            ("hot plugging, 36 V bench supply, C1 0.65 ohm", Lamp(supply_wave="PWL(0 0 100n 36)", limit1_kind="none", vc0=0.0, trigger="off", end=0.3, step=1e-5)),
            ]
    rows = []
    for (n, p), r in zip(jobs, run(jobs)):
        d, t = r.run, r.run["t"]
        t0 = p.supply_off_at or (p.fault_at if p.faults else 0.0)
        w = t > t0 + 1e-5
        lit = np.nonzero(d["i(vled)"][w] > 1e-3)[0]
        # the trigger line's current: what flows from the lamp back into the line
        ip = (d["v(p3)"] - d["v(t1)"])
        rows.append([n, f"{1e3 * d['i(vled)'][w].max():.1f}", f"{1e3 * d['i(vled)'][w][-1]:.3f}",
                     f"{1e3 * (t[w][lit[-1]] - t0):.0f}" if len(lit) else "never lit",
                     f"{(d['v(n2)'] - d['v(lg)']).max():.1f}", f"{(d['v(n2)'] - d['v(n3)']).max():.1f}",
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
    i, t = r["i(vled)"], r["t"]
    a = (t > 0.0119) & (t < 0.0129)
    e = (t > 0.0130) & (t < 0.0140)
    fin = i[a][-20:].mean()
    st = t[a][np.nonzero(np.abs(i[a] - fin) > 0.05 * fin)[0][-1]] - 0.012
    out.append(f"A flash: half its current {1e6 * (t[a][np.argmax(i[a] > fin / 2)] - 0.012):.0f} us after the trigger, within 5 % "
               f"after {1e6 * st:.0f} us, highest {i[a].max():.2f} A of {fin:.2f} A; below 10 % "
               f"{1e6 * (t[e][np.nonzero(i[e] > 0.1 * fin)[0][-1]] - 0.013):.0f} us after the trigger ends.")
    return "\n\n".join(out)


def section_double(run) -> str:
    """Two faults, for the owner's information: the design counts one at a time."""
    jobs = [("supply 28.3 V and Q1 drain to source", replace(fault_corner(Lamp(faults=("short:Q1.d.s",), end=0.25)), supply=BRICK_FAILED)),
            ("supply 36 V and Q1 drain to source", replace(fault_corner(Lamp(faults=("short:Q1.d.s",), end=0.25)), supply=36.0)),
            ("R2A shorted and Q1 drain to source", fault_corner(Lamp(faults=("short:R2A", "short:Q1.d.s"), end=0.25))),
            ("both limits shorted, trigger held on", fault_corner(Lamp(faults=("limit1", "tie:N2:VC"), trigger="on", fault_at=0.1, end=0.25)))]
    rows = []
    for (n, p), r in zip(jobs, run(jobs)):
        rows.append([n, f"{r.average:.3f}", f"{r.peak:.2f}", f"{light(r.average):.0f}", ", ".join(r.too_hot()) or "yes"])
    return table(["Two faults", "Average, A", "Peak, A", "Light, W/m2", "Parts stand it"], rows)


def runner(workers: int):
    def run(jobs: list[tuple[str, Lamp]]) -> list[Result]:
        with ThreadPoolExecutor(workers) as ex:
            return list(ex.map(lambda j: measure(*j), jobs))
    return run


def write_tables(run) -> str:
    base = Lamp()
    faults, worst, worst_name, hot = section_faults(run, base)
    value, _ = section_value(run)
    hi1, hi2 = fault_corner(base).limit1, limit2(limit2_max(base))
    verdict = (f"**A SINGLE FAULT PASSES {LIGHT_MAX:g} W/m2: {worst_name}, {worst:.1f} W/m2.**" if worst > LIGHT_MAX else
               f"**No single fault passes {LIGHT_MAX:g} W/m2 in this simulation. The worst: {worst_name}, {worst:.1f} W/m2.**")
    return f"""# The behavior lamp's two limits, simulated: tables

Written by `tools/simulate_lamp.py`; do not edit. **A simulation with simplified models, not a measurement.** The circuit, its
parts and what is assumed: [the circuit](../../superpowers/specs/2026-12-27-lamp-circuit.md).

Set values: limit 1 {base.limit1:g} A, R1A beside R1B {base.r1:g} ohm (limit 2 {limit2(base):.3f} A), R2A + R2B {base.r2:g} ohm, R3 {base.r3:g} ohm, C2 {base.c2 * 1e6:g} uF.

{verdict}

**The LED: {LED.name}, {LED.in_series} in series. {LED.note}.** Every number below that is a light, an LED's current limit or a heat in U1, Q1 or
the LEDs changes with it; the limits' own currents do not.

Light at the eyes = the eye lamp + {LED.light_per_amp} W/m2 for each ampere of average current, **both lamps taken to carry it** ({EYE_LAMP:g} W/m2 for the
eye lamp in order, {EYE_LAMP_FAULT:g} at fault), by the design's own rule. "Average" is over the last 40 ms of a run.

## 1. No fault

{section_normal(run)}

"Parts stand it" holds U1 to 125 C and Q1 to 150 C with the housing at {T_HOUSE:g} C (ASSUMED), and a resistor or D1 to half its rating (with a fault: to
its rating). 28.3 V is the most the lamp's socket gets while the 24 V brick has failed upward (told by the eye box's side, calculated and
simulated there, not measured); 36 V is only the least that every part has to stand.

## 2. One fault at a time

Every run in the corner that gives the most light and current: 25.2 V, limit 1 at {hi1:.3f} A (+10 %), limit 2 at {hi2:.3f} A (1.30 V, R1A and R1B -1 %), LEDs of the
lowest forward voltage. "Flash": 1 ms of 10, the fault just before a flash with the store full. "Steady": the trigger held on, the fault at
0.1 s; its peak and its time are counted from the fault. "Above the level": how long the mean of 10 ms stays more than 2 % above the lowest limit still in
order. The light is counted from the larger of two averages: the last 40 ms, and the first second after the fault with the store's charge in it.

{faults}

## 3. The value of limit 2's resistor

Limit 1 shorted, trigger held on, so that limit 2 is alone.

{value}

## 4. Both limits limiting at once

Limit 1 as a pass element with a current loop of its own; the trigger held on; everything else nominal. Each row is three runs, with
that loop at 5, 50 and 500 kHz, and gives the worst of them.

{section_pair(run)}

## 5. A limit 1 that trips

It switches off after 5 ms of limiting and tries again after 100 ms (both ASSUMED). Limit 2 at the high end of its tolerance.

{section_trip(run)}

## 6. Plugging, cutting, switching off, and the flash's shape

{section_other(run)}

## 7. Two faults at once

Not counted by the design; shown so that nobody is surprised.

{section_double(run)}
"""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", help="run only the faults whose name holds this, and print them")
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--out", type=Path, default=TABLES)
    a = ap.parse_args()
    if ngspice() is None:
        print("ngspice is not installed", file=sys.stderr)
        return 2
    if a.only:
        for n, f in all_faults().items():
            if a.only in n:
                for r in measure_fault(n, Lamp(), f):
                    print(f"{n}: average {r.average:.3f} A, peak {r.peak:.2f} A, light {r.light:.1f} W/m2, "
                          f"{r.down * 1e3:.0f} ms, {r.too_hot() or 'stands it'}")
        return 0
    text = write_tables(runner(a.workers))
    a.out.write_text(text)
    print(next(x for x in text.splitlines() if x.startswith("**No single") or x.startswith("**A SINGLE")))
    return 1 if "**A SINGLE FAULT PASSES" in text else 0


if __name__ == "__main__":
    sys.exit(main())
