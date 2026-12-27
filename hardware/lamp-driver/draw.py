#!/usr/bin/env python3
"""Draw the behavior lamp's driver board as a KiCad 10 schematic.

    python hardware/lamp-driver/draw.py            # writes the project beside this file
    python hardware/lamp-driver/draw.py OTHER_DIR  # writes it there

The circuit: docs/superpowers/specs/2026-12-27-lamp-circuit.md. What is drawn beyond it, and why:
docs/superpowers/specs/2026-12-27-lamp-schematic-notes.md. Every value and every part's number is in parts.csv and
only there. tests/test_lamp_schematic.py compares the result with a list of the connections that was written by hand
before the drawing. Places are in grid units of 2.54 mm, x to the right and y down.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from kicad_sheet import Page, Pin, Symbol, box, circle, library, line, shape, uid, word  # noqa: E402

PROJECT = "lamp-driver"
HEAD = {"title": "Behavior lamp driver", "date": "2026-12-27", "rev": "A", "company": "Westerberg Lab",
        "comments": ["WELFARE: limits infrared light at an animal's eyes. No layout, not built.",
                     "Circuit: docs/superpowers/specs/2026-12-27-lamp-circuit.md", "Drawn by draw.py from parts.csv; change those, not this file"]}


# ---- the symbols -----------------------------------------------------------------------------------------------

def two(name, prefix, what, upright, graphics, body, one="1", other="2", numbers=False):
    """A part with two pins, 4 grid units apart: standing (pin `one` above) or lying (pin `one` on the left)."""
    pins = ([Pin(one, one, 0, -2, "t"), Pin(other, other, 0, 2, "b")] if upright else [Pin(one, one, -2, 0, "l"), Pin(other, other, 2, 0, "r")])
    return Symbol(name, prefix, {1: (graphics, pins, body)}, what, numbers=numbers)


def tip(x, y, d=0.45):
    """A diode's triangle that points to the right, its bar at x + d."""
    return [shape((x - d, y - d), (x - d, y + d), (x + d, y), (x - d, y - d)), line((x + d, y - d), (x + d, y + d))]


def amplifier(name, what, chip, minus_on_top, letters=True):
    """chip: units as (number of the output, of the minus input, of the plus input)."""
    units = {}
    for k, ((out, minus, plus), flip) in enumerate(zip(chip["units"], minus_on_top), 1):
        top, low = (minus, plus) if flip else (plus, minus)
        g = [line((-2, -1.8), (2, 0), (-2, 1.8), (-2, -1.8), w=0.25), word("-" if flip else "+", -1.5, -1), word("+" if flip else "-", -1.5, 1)]
        if chip["out"] == "open_collector":
            g += [line((0.2, -0.3), (0.8, -0.3)), line((0.5, -0.3), (0.5, 0.1), (0.2, 0.3))]
        n = chip["names"][k - 1]
        units[k] = (g, [Pin(top, f"IN{n}{'-' if flip else '+'}", -3, -1, "l", "input"), Pin(low, f"IN{n}{'+' if flip else '-'}", -3, 1, "l", "input"), Pin(out, f"OUT{n}", 3, 0, "r", chip["out"])],
                    (-2, -1.8, 2, 1.8))
    units[len(units) + 1] = ([box(-1.6, -1.2, 1.6, 1.2), word("supply", 0, 0)], [Pin(chip["plus"], "V+", 0, -2.5, "t", "power_in"), Pin(chip["minus"], "V-", 0, 2.5, "b", "power_in")], (-1.6, -1.2, 1.6, 1.2))
    return Symbol(name, "U", units, what)


def plug(name, prefix, what, rows, body, side="r", title=""):
    """A plug's box; rows: (number, name, y)."""
    x = body[2] + 1.5 if side == "r" else body[0] - 1.5
    return Symbol(name, prefix, {1: ([box(*body)] + ([word(title, (body[0] + body[2]) / 2, body[1] + 0.6)] if title else []),
                                     [Pin(n, t, x, y, side) for n, t, y in rows], body)}, what, names=True)


def nmos(name, gate, drain, source, what):
    g = [line((-1, -0.8), (-1, 0.8), w=0.3), line((-0.7, -0.9), (-0.7, -0.4), w=0.3), line((-0.7, -0.25), (-0.7, 0.25), w=0.3), line((-0.7, 0.4), (-0.7, 0.9), w=0.3),
         line((-0.7, -0.65), (0, -0.65), (0, -1)), line((-0.7, 0.65), (0, 0.65), (0, 1)), line((-0.7, 0), (0, 0), (0, 0.65)), shape((-0.65, 0), (-0.3, -0.18), (-0.3, 0.18), (-0.65, 0))]
    return Symbol(name, "Q", {1: (g, [Pin(gate, "G", -3, 0, "l", "input"), Pin(drain, "D", 0, -2, "t"), Pin(source, "S", 0, 2, "b")], (-1, -1, 0.3, 1))}, what)


def rail(name, up=True):
    g = [line((0, 0), (0, -0.5)), shape((-0.35, -0.5), (0.35, -0.5), (0, -0.95), (-0.35, -0.5))] if up else [line((0, 0), (0, 0.4)), line((-0.6, 0.4), (0.6, 0.4), w=0.3), line((-0.4, 0.62), (0.4, 0.62)), line((-0.2, 0.84), (0.2, 0.84))]
    b = (-0.35, -0.95, 0.35, 0) if up else (-0.6, 0, 0.6, 0.9)
    return Symbol(name, "#PWR", {1: (g, [Pin("1", name, 0, 0, "b" if up else "t", "power_in")], b)}, f"The net {name}", numbers=False, power=True)


TLV9302 = {"units": [("1", "2", "3"), ("7", "6", "5")], "names": ["A", "B"], "out": "output", "plus": "8", "minus": "4"}
TLV7042 = {**TLV9302, "out": "open_collector"}
M8 = "M8, A-coded, 4 pins; the numbers are the maker's"


def symbols() -> dict[str, Symbol]:
    s = [
        two("R_V", "R", "Resistor, standing", True, [box(-0.4, -1, 0.4, 1)], (-0.4, -1, 0.4, 1)),
        two("R_H", "R", "Resistor, lying", False, [box(-1, -0.4, 1, 0.4)], (-1, -0.4, 1, 0.4)),
        two("C_V", "C", "Capacitor, standing", True, [line((-0.8, -0.25), (0.8, -0.25), w=0.4), line((-0.8, 0.25), (0.8, 0.25), w=0.4)], (-0.8, -0.25, 0.8, 0.25)),
        two("C_H", "C", "Capacitor, lying", False, [line((-0.25, -0.8), (-0.25, 0.8), w=0.4), line((0.25, -0.8), (0.25, 0.8), w=0.4)], (-0.25, -0.8, 0.25, 0.8)),
        two("CP_V", "C", "Capacitor with a plus side, pin 1, above", True, [box(-0.8, -0.4, 0.8, -0.15), line((-0.8, 0.25), (0.8, 0.25), w=0.4), line((-1.2, -0.9), (-0.7, -0.9)), line((-0.95, -1.15), (-0.95, -0.65))], (-0.8, -0.4, 0.8, 0.25)),
        two("F_H", "F", "Fuse, lying", False, [box(-1, -0.4, 1, 0.4), line((-1, 0), (1, 0))], (-1, -0.4, 1, 0.4)),
        two("D_H", "D", "Diode, lying: 2 is the anode, 1 the cathode (the ring)", False, [line((-0.6, 0), (0.6, 0)), *tip(0, 0)], (-0.6, -0.5, 0.6, 0.5), "2", "1", True),
        two("D_V", "D", "Diode, standing: 1, the cathode (the ring), above", True, [line((0, -0.6), (0, 0.6)), shape((-0.45, 0.45), (0.45, 0.45), (0, -0.45), (-0.45, 0.45)), line((-0.45, -0.45), (0.45, -0.45))], (-0.5, -0.6, 0.5, 0.6), "1", "2", True),
        two("DS_H", "D", "Schottky diode, lying: 2 is the anode, 1 the cathode (the ring)", False, [line((-0.6, 0), (0.6, 0)), *tip(0, 0), line((0.45, -0.45), (0.65, -0.45), (0.65, -0.25)), line((0.45, 0.45), (0.25, 0.45), (0.25, 0.25))], (-0.6, -0.5, 0.65, 0.5), "2", "1", True),
        two("TVS_V", "D", "Clamp, both ways", True, [line((0, -1), (0, 1)), shape((-0.45, -0.85), (0.45, -0.85), (0, 0), (-0.45, -0.85)), shape((-0.45, 0.85), (0.45, 0.85), (0, 0), (-0.45, 0.85)), line((-0.6, 0.15), (-0.45, 0), (0.45, 0), (0.6, -0.15))], (-0.6, -1, 0.6, 1)),
        Symbol("LM317_TO220", "U", {1: ([box(-2.5, -1.5, 2.5, 1.5)], [Pin("3", "IN", -4, 0, "l", "power_in"), Pin("2", "OUT", 4, 0, "r", "power_out"), Pin("1", "ADJ", 0, 3, "b", "input")], (-2.5, -1.5, 2.5, 1.5))}, "Adjustable regulator, TO-220; the metal tab is OUT", names=True),
        Symbol("LM4040_SOT23", "U", {1: ([line((0, -1), (0, 1)), shape((-0.5, 0.45), (0.5, 0.45), (0, -0.35), (-0.5, 0.45)), line((-0.7, -0.15), (-0.5, -0.35), (0.5, -0.35), (0.7, -0.55))],
                                         [Pin("1", "K", 0, -2, "t"), Pin("2", "A", 0, 2, "b"), Pin("3", "NC", -2, 0, "l")], (-0.7, -1, 0.7, 1))}, "Shunt reference; pin 3 floats or goes to the anode"),
        amplifier("TLV9302_U2", "Two amplifiers, SO-8; drawn with the minus input of unit A above", TLV9302, (True, False)),
        amplifier("TLV9302_U202", "Two amplifiers, SO-8; drawn with the minus input of unit B above", TLV9302, (False, True)),
        amplifier("TLV7042", "Two comparators with open drains, VSSOP-8; drawn with the minus input of unit A above", TLV7042, (True, False)),
        # MR is "passive": its sheet lets it stand open, held high by a resistor inside, and the rule check would call an input undriven.
        Symbol("TPS3808_WSON6", "U", {1: ([box(-4, -4, 4, 4)], [Pin("1", "VDD", 0, -6, "t", "power_in"), Pin("2", "SENSE", -6, -2, "l", "input"), Pin("3", "CT", -6, 2, "l", "input"), Pin("4", "~{MR}", 6, 2, "r", "passive"),
                                                                Pin("6", "~{RESET}", 6, -2, "r", "open_collector"), Pin("5", "GND", -1, 6, "b", "power_in"), Pin("7", "PAD", 1, 6, "b", "passive")], (-4, -4, 4, 4))}, "Supervisor with a delay, 2 x 2 mm WSON-6; not the SOT-23's pins", names=True),
        nmos("NMOS_TO220", "1", "2", "3", "N-channel transistor, TO-220; the metal tab is the drain"),
        plug("M8_PLUG", "J", M8, [("1", "1", -3), ("2", "2", -1), ("3", "3", 1), ("4", "4", 3)], (-3, -4, 1, 4)),
        Symbol("M8_UNIT", "J", {1: ([box(-3, -2, 3, 2), *[shape((-0.6 + dx, -0.6), (0.6 + dx, -0.6), (dx, 0.5), (-0.6 + dx, -0.6)) for dx in (-1.6,)], line((-2.2, 0.5), (-1, 0.5)), line((-1.6, -0.6), (-1.6, -1.3), (0, -1.3), (0, -2)), line((-1.6, 0.5), (-1.6, 1.3), (0, 1.3), (0, 2))],
                                        [Pin("1", "1", 0, -3, "t"), Pin("2", "2", 0, 3, "b"), Pin("3", "3", 4.5, 1, "r"), Pin("4", "4", 4.5, -1, "r")], (-3, -2, 3, 2))}, M8 + "; a unit's LED stands between 1 and 2, its memory chip on 3 and 4"),
        plug("WIRES_2", "J", "Board plug for 2 wires", [("1", "1", -1), ("2", "2", 1)], (-1.5, -2, 1, 2)),
        plug("WIRES_3", "J", "Board plug for 3 wires", [("1", "1", -2), ("2", "2", 0), ("3", "3", 2)], (-1.5, -3, 1, 3)),
        plug("WIRES_4", "J", "Board plug for 4 wires", [("1", "1", -3), ("2", "2", -1), ("3", "3", 1), ("4", "4", 3)], (-1.5, -4, 1, 4)),
        plug("LINK_2", "JP", "Pin row, 2 poles: the shunt joins 1-2", [("1", "1", -1), ("2", "2", 1)], (-1, -2, 1.5, 2), "l"),
        Symbol("PAD", "TP", {1: ([circle(0, -1, 0.35)], [Pin("1", "1", 0, 0, "b")], (-0.35, -1.35, 0.35, -0.65))}, "Test pad", numbers=False),
        Symbol("PAD_H", "TP", {1: ([circle(1, 0, 0.35)], [Pin("1", "1", 0, 0, "l")], (0.65, -0.35, 1.35, 0.35))}, "Test pad", numbers=False),
        rail("VC"), rail("V5"), rail("LG", up=False),
        Symbol("PWR_FLAG", "#FLG", {1: ([line((0, 0), (0, -0.4)), line((0, -0.4), (-0.4, -0.65), (0, -0.9), (0.4, -0.65), (0, -0.4))], [Pin("1", "pwr", 0, 0, "b", "power_out")], (-0.4, -0.9, 0.4, 0))}, "Tells the rule check that this net is fed", numbers=False, power=True),
    ]
    return {x.name: x for x in s}


# ---- the pages -------------------------------------------------------------------------------------------------

def page_input(p: Page) -> None:
    p.block("24 V in", 7, 8, 66, 27)
    p.put("J7", "M8_PLUG", 14, 18, ref_at=(-3, -5.4), value_at=(-3, -4.5), just="left")
    for y, net in ((15, "P1"), (19, "P3")):
        p.port(net, 16.5, y)
    p.open(16.5, 17)
    p.wire((16.5, 21), (18.5, 21))
    p.rail("LG", 18.5, 21)
    p.put("J8", "WIRES_3", 32, 18, ref_at=(-1.5, -4.4), value_at=(-1.5, -3.5), just="left")
    p.port("P1", 34.5, 16)
    p.port("P3", 34.5, 18)
    p.wire((34.5, 20), (37, 20))
    p.rail("LG", 37, 20)
    p.text("J7 is on the housing's wall, three wires go to J8.\nPin 2 of J7 stays without a wire, for good.\n1 = +24 V, 2 = open, 3 = trigger, 4 = ground.", 40, 13)

    p.block("Limit 2: two current sources side by side", 7, 30, 82, 82)
    p.port("P1", 11, 50, "l")
    p.wire((11, 50), (13, 50))
    p.put("F1", "F_H", 15, 50)
    p.wire((17, 50), (26, 50))
    p.name("N1", 17.5, 50)
    for ref, x, side in (("D2", 22, "right"), ("D5", 24, "left")):
        p.wire((x, 50), (x, 53))
        p.put(ref, "TVS_V", x, 55, ref_at=(-1 if side == "right" else 1, -0.45), value_at=(-1 if side == "right" else 1, 0.5), just=side)
        p.rail("LG", x, 57)
    p.put("D1", "DS_H", 28, 50)
    p.wire((30, 50), (32, 50))
    p.port("ND", 31, 50, "u")
    p.put("R19", "R_H", 34, 50)
    p.wire((36, 50), (41, 50))
    p.wire((37, 50), (37, 53))
    p.put("C1", "CP_V", 37, 55, ref_at=(-1.3, -0.45), value_at=(-1.3, 0.5), just="right")
    p.rail("LG", 37, 57)
    p.put("TP1", "PAD", 37, 50, ref_at=(-0.6, -2.8), value_at=(-0.6, -1.9), just="right")
    p.wire((39, 50), (39, 47))
    p.flag(39, 47)
    p.wire((41, 38), (41, 60))
    p.port("N2", 41, 38, "u")
    for half, y in (("A", 40), ("B", 60)):
        p.wire((41, y), (46, y))
        p.put("U11" if half == "A" else "U12", "LM317_TO220", 50, y, ref_at=(-2.5, -3), value_at=(-2.5, -2.1), just="left")
        p.wire((54, y), (62, y))
        p.name(f"N3{half}", 54.6, y)
        p.wire((59, y), (59, y - 1))
        p.put("TP2" if half == "A" else "TP3", "PAD", 59, y - 1)
        p.put("R21" if half == "A" else "R22", "R_H", 64, y)
        p.wire((66, y), (72, y))
        p.wire((50, y + 3), (50, y + 5), (72, y + 5))
    p.wire((72, 40), (72, 65))
    p.wire((72, 52), (104, 52))
    p.text("U11 and R21 are the circuit document's U1A and R1A, U12 and R22 its U1B and R1B.\nEach half: 1.25 V over 3.3 ohm, 0.38 A. Both: 0.76 A.\nTo test one half alone: measure over its resistor, TP2 or TP3 against TP4.\nTheir metal tabs are LIVE and are two different nets, N3A and N3B.", 10, 73.5)

    p.block("Store; 5 V, fed ahead of limit 2", 85, 30, 158, 82)
    p.wire((88, 52), (88, 50))
    p.rail("VC", 88, 50)
    p.wire((91, 52), (91, 50))
    p.flag(91, 50)
    p.wire((94, 52), (94, 51))
    p.put("TP4", "PAD", 94, 51)
    p.wire((98, 52), (98, 54))
    p.put("C2", "CP_V", 98, 56)
    p.rail("LG", 98, 58)
    p.wire((104, 52), (104, 54))
    p.put("R5", "R_V", 104, 56)
    p.rail("LG", 104, 58)
    p.port("N2", 113, 52, "l")
    p.put("R4", "R_H", 115, 52)
    p.wire((117, 52), (121, 52))
    p.name("N24", 117.4, 52)
    p.put("R24", "R_H", 123, 52)
    p.wire((125, 52), (154.5, 52))
    p.wire((126.5, 52), (126.5, 50))
    p.rail("V5", 126.5, 50)
    p.wire((129, 52), (129, 51))
    p.put("TP5", "PAD", 129, 51)
    for ref, x in (("U3", 132), ("U9", 143)):
        p.wire((x, 52), (x, 54))
        p.put(ref, "LM4040_SOT23", x, 56)
        p.wire((x - 2, 56), (x - 3, 56), (x - 3, 59), (x, 59), (x, 58))
        p.rail("LG", x, 59)
    p.wire((151.5, 52), (151.5, 54))
    p.put("C3", "C_V", 151.5, 56)
    p.rail("LG", 151.5, 58)
    p.wire((154.5, 52), (154.5, 50))
    p.flag(154.5, 50)
    p.text("R4 or R24 shorted, or U3 or U9 open: 5 V stays. R4 or R24 open, or U3 or U9 shorted: no 5 V, dark.\nNo ceramic capacitor stands straight across 24 V or VC, on purpose (the circuit's section 5).\nC2 stays charged for some seconds after the supply is off: measure TP4 before touching.", 87, 73)

    p.block("Ground", 7, 85, 66, 98)
    p.wire((14, 92), (32, 92))
    for x, t in ((14, "TP6"), (22, "TP7")):
        p.put(t, "PAD", x, 92)
    p.flag(28, 92)
    p.rail("LG", 32, 92)
    p.text("LG is the lamp's ground. It is not joined to the housing:\nkeep it off the housing and off the M8 shells.", 36, 89.5, 1.3)


def page_trigger(p: Page) -> None:
    p.block("Trigger: over 2.1 V on, under 1.8 V off, open is off", 7, 8, 98, 42)
    p.port("P3", 11, 24, "l")
    p.wire((11, 24), (20, 24))
    p.wire((13, 24), (13, 23))
    p.put("TP8", "PAD", 13, 23)
    p.wire((16, 24), (16, 26))
    p.put("D3", "TVS_V", 16, 28)
    p.rail("LG", 16, 30)
    p.put("D4", "D_H", 22, 24)
    p.wire((24, 24), (28, 24))
    p.name("T1", 25, 24)
    p.put("R6", "R_H", 30, 24)
    p.wire((32, 24), (59, 24))
    p.wire((40, 24), (40, 22))
    p.port("T2", 40, 22, "u")
    p.wire((36, 24), (36, 26))
    p.put("R7", "R_V", 36, 28)
    p.rail("LG", 36, 30)
    p.wire((44, 24), (44, 26))
    p.put("C4", "C_V", 44, 28)
    p.rail("LG", 44, 30)
    p.rail("V5", 52, 11)
    p.put("R8", "R_V", 52, 13, ref_at=(-0.9, -0.45), value_at=(-0.9, 0.5), just="right")
    p.wire((52, 15), (52, 17))
    p.put("R9", "R_V", 52, 19, ref_at=(-0.9, -0.45), value_at=(-0.9, 0.5), just="right")
    p.rail("LG", 52, 21)
    p.wire((52, 16), (57, 16), (57, 22), (59, 22))
    p.name("TH", 53, 16)
    p.put("U2", "TLV9302_U2", 62, 23, ref_at=(-1, -3.4), value_at=(-1, -2.5), just="left")
    p.wire((65, 23), (75, 23))
    p.name("EN", 66, 23)
    p.wire((70, 23), (70, 22))
    p.put("TP9", "PAD", 70, 22)
    p.wire((55, 24), (55, 32), (60, 32))
    p.put("R10", "R_H", 62, 32)
    p.wire((64, 32), (68, 32), (68, 23))
    p.put("R11", "R_H", 77, 23)
    p.wire((79, 23), (92, 23))
    p.port("REF", 92, 23)
    p.wire((82, 23), (82, 25))
    p.put("R12", "R_V", 82, 27)
    p.rail("LG", 82, 29)
    p.wire((90, 23), (90, 25))
    p.put("C7", "C_V", 90, 27, ref_at=(1.1, -0.45), value_at=(1.1, 0.5))
    p.rail("LG", 90, 29)
    p.wire((87, 23), (87, 22))
    p.put("TP10", "PAD", 87, 22)
    p.text("REF is 0.327 V with EN high: each row's current is REF over 0.33 ohm, 0.95 A nominal.\nR10 gives the hysteresis. D4 keeps lamp current from going home through the trigger line.", 10, 36.5)

    p.block("Hold-off: dark until 24 V was there for 300 ms, 180 to 420", 7, 45, 98, 82)
    p.port("ND", 11, 57, "l")
    p.wire((11, 57), (13, 57))
    p.put("R17", "R_H", 15, 57)
    p.wire((17, 57), (39, 57))
    p.name("SNS", 18, 57)
    p.wire((22, 57), (22, 59))
    p.put("R18", "R_V", 22, 61)
    p.rail("LG", 22, 63)
    p.wire((30, 57), (30, 59))
    p.put("C6", "C_V", 30, 61)
    p.rail("LG", 30, 63)
    p.put("U4", "TPS3808_WSON6", 45, 59, ref_at=(1, -5.6), value_at=(1, -4.7), just="left")
    p.wire((45, 53), (45, 52))
    p.rail("V5", 45, 52)
    p.wire((44, 65), (44, 66), (46, 66), (46, 65))
    p.wire((45, 66), (45, 67))
    p.rail("LG", 45, 67)
    p.wire((39, 61), (38, 61), (38, 70), (36, 70))
    p.name("CT", 36.3, 70)
    p.put("R20", "R_H", 34, 70)
    p.wire((32, 70), (29, 70), (29, 69))
    p.rail("V5", 29, 69)
    p.wire((51, 57), (57, 57))
    p.port("T2", 57, 57)
    p.wire((51, 61), (57, 61))
    p.port("MR", 57, 61)
    p.text("ND is ahead of R19. RESET holds T2, the trigger, low. CT needs R20 for the 300 ms. MR rests high by a resistor inside U4.\nU4 has the pins of the 2 x 2 mm package, which are not those of the SOT-23.", 10, 76.5)

    p.block("What pulls the lamp dark", 101, 45, 158, 82)
    p.table(103, 51, [10, 21, 21], [
        ["Net", "By", "Then"],
        ["T2", "U4: supply not yet up", "the trigger is held off"],
        ["T2", "U7, U207: marks, if fitted", "dark at once"],
        ["MR", "U8, U208: marks, if fitted", "dark, and 300 ms more, by U4"]], 1.25)
    p.text("Without the marks T2 and MR are only U4's, and the lamp works fully.\nWhether the marks are fitted is the lab owner's to decide.", 103, 60, 1.3)
    p.block("Supplies of the amplifiers", 101, 8, 158, 42)
    p.put("U2", "TLV9302_U2", 107, 20, unit=3)
    p.rail("V5", 107, 17.5)
    p.rail("LG", 107, 22.5)
    for ref, x in (("C12", 115), ("C13", 122)):
        p.put(ref, "C_V", x, 20)
        p.rail("V5", x, 18)
        p.rail("LG", x, 22)
    p.put("U202", "TLV9302_U202", 134, 20, unit=3)
    p.port("V52", 134, 17.5, "u")
    p.rail("LG", 134, 22.5)
    p.put("C212", "C_V", 143, 20)
    p.port("V52", 143, 18, "u")
    p.rail("LG", 143, 22)
    p.put("U202", "TLV9302_U202", 144, 32, unit=2, ref_at=(-1, -3.4), value_at=(-1, -2.5), just="left")
    p.wire((141, 33), (140, 33))
    p.rail("LG", 140, 33)
    p.wire((147, 32), (149, 32), (149, 36.5), (137, 36.5), (137, 31), (141, 31))
    p.name("SPARE", 143, 36.5)
    p.text("C12 stands at U2, C13 at U4, C212 at U202.\nU202 drives row 2 and hangs on V52, behind JP2.\nIts second half is not used.", 103, 31, 1.3)


def chain(p: Page, row: int) -> None:
    """A row from the store to ground, its driver, its board plugs, its marks' pads."""
    r = (lambda n: n) if row == 1 else (lambda n: n + 200)
    u = 1 if row == 1 else 4  # the row's first socket
    x = 48
    p.rail("VC", x, 14)
    p.put(f"R{r(2)}", "R_V", x, 16)
    p.wire((x, 18), (x, 22))
    p.put(f"J{u}", "M8_UNIT", x, 25, ref_at=(-3.4, -0.9), value_at=(-3.4, 0.1), just="right")
    p.wire((x, 28), (x, 32))
    p.put(f"J{u + 1}", "M8_UNIT", x, 35, ref_at=(-3.4, -0.9), value_at=(-3.4, 0.1), just="right")
    p.wire((x, 38), (x, 42))
    p.put(f"J{u + 2}", "M8_UNIT", x, 45, ref_at=(-3.4, -0.9), value_at=(-3.4, 0.1), just="right")
    p.wire((x, 48), (x, 54))
    for y, net in ((20, f"LA{row}"), (30, f"LB{row}1"), (40, f"LB{row}2"), (51, f"LD{row}")):
        p.wire((x, y), (x - 4, y))
        p.port(net, x - 4, y, "l")
    for k in range(3):
        for pin, dy in ((4, -1), (3, 1)):
            p.port(f"S{u + k}_{pin}", x + 4.5, 25 + 10 * k + dy)
    p.put(f"Q{r(1)}", "NMOS_TO220", x, 56)
    p.wire((x, 58), (x, 62))
    p.name(f"SRC{row}", x + 1, 60)
    p.wire((x, 60), (x + 7, 60))
    p.put(f"TP{10 + row}", "PAD", x + 7, 60)
    p.put(f"R{r(3)}", "R_V", x, 64)
    p.rail("LG", x, 66)
    # the driver
    amp, unit, sym = ("U2", 2, "TLV9302_U2") if row == 1 else ("U202", 1, "TLV9302_U202")
    p.put(amp, sym, 25, 56, unit=unit, ref_at=(-1, -3.4), value_at=(-1, -2.5), just="left")
    p.wire((28, 56), (33, 56))
    p.name(f"GO{row}", 28.4, 56)
    p.put(f"R{r(15)}", "R_H", 35, 56)
    p.wire((37, 56), (45, 56))
    p.name(f"G{row}", 38, 56)
    p.wire((41, 56), (41, 58))
    p.put(f"R{r(16)}", "R_V", 41, 60, ref_at=(-0.9, -0.45), value_at=(-0.9, 0.5), just="right")
    p.rail("LG", 41, 62)
    p.wire((22, 57), (19, 57), (19, 70))
    p.wire((31, 56), (31, 63), (28, 63))
    p.put(f"C{r(5)}", "C_H", 26, 63)
    p.wire((24, 63), (19, 63))
    p.wire((19, 70), (24, 70))
    p.name(f"INV{row}", 20, 70)
    p.put(f"R{r(13)}", "R_H", 26, 70)
    p.wire((28, 70), (45, 70), (45, 60), (x, 60))
    if row == 1:
        p.rail("V5", 12, 62)
    else:
        p.port("V52", 12, 62, "u")
    p.put(f"R{r(14)}", "R_V", 12, 64)
    p.wire((12, 66), (12, 67), (19, 67))
    p.port("REF", 19, 55, "l")
    p.wire((19, 55), (22, 55))
    # plugs on the board
    p.block("Plugs on the board, for the wires to the housing's wall", 70, 8, 158, 34)
    x0 = 76
    p.put(f"J{r(9)}", "WIRES_2", x0, 22, ref_at=(-1.5, -3.4), value_at=(-1.5, -2.5), just="left")
    p.wire((x0 + 2.5, 21), (x0 + 4, 21), (x0 + 4, 20))
    p.rail("VC", x0 + 4, 20)
    p.port(f"LA{row}", x0 + 2.5, 23)
    nets = [f"LA{row}", f"LB{row}1", f"LB{row}2", f"LD{row}"]
    for k in range(3):
        xk = 94 + 21 * k
        p.put(f"J{10 + u + k}", "WIRES_4", xk, 22, ref_at=(-1.5, -5.4), value_at=(-1.5, -4.5), just="left")
        for y, net in zip((19, 21, 23, 25), (nets[k], nets[k + 1], f"S{u + k}_3", f"S{u + k}_4")):
            p.port(net, xk + 2.5, y)
    p.text(f"J{u} to J{u + 2} and R{r(2)} are on the housing's wall: each joins its board plug wire by wire, pin to pin.", 72, 29.5)
    # the marks
    p.block("Pins 3 and 4: memory chip and mark of each unit", 70, 37, 158, 57)
    r9 = 91 if row == 1 else 291
    for k in range(3):
        xk, sock = 80 + 26 * k, u + k
        for pin, yk in ((3, 42), (4, 44.5)):
            p.port(f"S{sock}_{pin}", xk, yk, "l")
            p.wire((xk, yk), (xk + 2, yk))
            p.put(f"TP{12 + 2 * (sock - 1) + pin - 2}", "PAD_H", xk + 2, yk, ref_at=(1.9, 0), value_at=(1.9, 0), just="left", value="")
        p.port(f"S{sock}_3", xk, 49, "l")
        p.put(f"R{r9 + k}", "R_H", xk + 2, 49)
        if k < 2:
            p.port(f"S{sock + 1}_4", xk + 4, 49)
        else:
            p.wire((xk + 4, 49), (xk + 7, 49))
            p.rail("LG", xk + 7, 49)
    p.text(f"R{r9} to R{r9 + 2} put the marks in series. They are fitted with the marks' parts only: without them, pins 3 and 4 end on their pads.", 72, 53.5, 1.3)


def page_row1(p: Page) -> None:
    p.block("Row 1: store, R2, three units in series, driver, ground", 7, 8, 67, 76)
    chain(p, 1)
    p.text("R2 takes a large part of the heat and bounds the peak by itself when the driver fails.\nQ1 stands on the housing's wall. Its metal tab is LIVE: LD1.", 10, 79.5)
    p.text("Sockets' labels: BARE LED 940 nm, BEHAVIOR LAMP, 1 A MAX", 72, 60, 1.6, bold=True)


def page_row2(p: Page) -> None:
    p.block("Row 2: as row 1, its parts numbered + 200", 7, 8, 67, 76)
    chain(p, 2)
    p.text("J4 to J6 are fitted with the units of row 2.\nQ201 stands on the housing's wall. Its metal tab is LIVE: LD2.", 10, 79.5)
    p.block("Link JP2: row 2 and its marks, on or off together", 70, 59, 158, 97)
    p.put("JP2", "LINK_2", 82, 70, ref_at=(-1, -3.4), value_at=(-1, -2.5), just="left")
    p.wire((79.5, 69), (77, 69), (77, 68))
    p.rail("V5", 77, 68)
    p.wire((79.5, 71), (77, 71), (77, 74), (84, 74))
    p.port("V52", 84, 74)
    p.flag(81, 73)
    p.wire((81, 73), (81, 74))
    p.table(94, 65, [10, 46], [
        ["Shunt", "What row 2 does"],
        ["parked", "DEFAULT. U202 has no supply: row 2 is dark, its marks are not asked,\nrow 1 is not disturbed"],
        ["on", "Row 2 lights with row 1. With the marks fitted, a wrong mark in\neither row makes both dark"]], 1.25)
    p.text("NOT ALLOWED: JP2 on, marks fitted for row 1 only. Row 2 would light without a check.", 94, 78, 1.4, bold=True)


def way(p: Page, y: float, row: int, n: int, first: int, title: str, out: str, letter: str) -> None:
    """Section 8b: one way to dark: the marks' voltage against a window of its own, by the two comparators of one chip."""
    o = 0 if row == 1 else 200
    r_in, cap, diode, chip, own = (83, 9, 7, 7, 14) if first else (94, 11, 8, 8, 15)
    top = 84 if first else 95
    mi, mh, ml = f"MI{letter}{row}", f"MH{letter}{row}", f"ML{letter}{row}"

    def five(x, yy):
        if row == 1:
            p.rail("V5", x, yy)
        else:
            p.port("V52", x, yy, "u")

    p.block(title, 7, y - 11, 106, y + 21)
    p.port(f"S{1 if row == 1 else 4}_4", 13, y, "l")
    p.put(f"R{r_in + o}", "R_H", 15, y)
    p.wire((17, y), (51, y))
    p.name(mi, 18, y)
    p.wire((26, y), (26, y + 2))
    p.put(f"C{cap + o}", "C_V", 26, y + 4)
    p.rail("LG", 26, y + 6)
    p.wire((34, y), (34, y - 1))
    p.put(f"D{diode + o}", "D_V", 34, y - 3)
    five(34, y - 5)
    p.wire((44, y), (44, y + 12), (51, y + 12))
    for unit, dy, net, side in ((1, 1, mh, 1), (2, 13, ml, 1)):
        p.port(net, 50, y + dy + side, "l")
        p.wire((50, y + dy + side), (51, y + dy + side))
        p.put(f"U{chip + o}", "TLV7042", 54, y + dy, unit=unit, ref_at=(-1, -3.4), value_at=(-1, -2.5), just="left")
        p.wire((57, y + dy), (63, y + dy))
    p.wire((63, y + 1), (63, y + 13))
    p.wire((63, y + 7), (65, y + 7))
    p.port(out, 65, y + 7)
    five(80, y - 5)
    p.put(f"R{top + o}", "R_V", 80, y - 3)
    p.wire((80, y - 1), (80, y))
    p.wire((80, y), (80, y + 1))
    p.put(f"R{top + 1 + o}", "R_V", 80, y + 3)
    p.wire((80, y + 5), (80, y + 6))
    p.wire((80, y + 6), (80, y + 7))
    p.put(f"R{top + 2 + o}", "R_V", 80, y + 9)
    p.rail("LG", 80, y + 11)
    for yy, net, k in ((y, mh, 0), (y + 6, ml, 1)):
        p.port(net, 78, yy, "l")
        p.wire((78, yy), (80, yy), (82, yy))
        p.put(f"TP{n + k}", "PAD_H", 82, yy, ref_at=(1.9, 0), value_at=(1.9, 0), just="left", value="")
    p.put(f"U{chip + o}", "TLV7042", 91, y + 1, unit=3)
    five(91, y - 1.5)
    p.rail("LG", 91, y + 3.5)
    p.put(f"C{own + o}", "C_V", 100, y + 1)
    five(100, y - 1)
    p.rail("LG", 100, y + 3)


def page_marks(p: Page, row: int) -> None:
    o, sock, pads = (0, 1, 25) if row == 1 else (200, 4, 29)
    way(p, 19, row, pads, True, f"Row {row}, first way: pulls T2 low, dark at once. NOT FITTED", "T2", "T")
    way(p, 53, row, pads + 2, False, f"Row {row}, second way: pulls MR low, dark and 300 ms more. NOT FITTED", "MR", "R")
    p.block(f"Row {row}: the current through its three marks. NOT FITTED", 7, 76, 106, 98)
    if row == 1:
        p.rail("V5", 14, 84)
    else:
        p.port("V52", 14, 84, "u")
    p.put(f"R{80 + o}", "R_V", 14, 86)
    p.wire((14, 88), (14, 90))
    p.put(f"R{81 + o}", "R_V", 14, 92)
    p.rail("LG", 14, 94)
    p.wire((14, 89), (20, 89))
    p.name(f"MT{row}", 15, 89)
    p.put(f"R{82 + o}", "R_H", 22, 89)
    p.wire((24, 89), (27, 89))
    p.port(f"S{sock}_4", 27, 89)
    p.text(f"From S{sock}_4 through mark 1, R{91 + o}, mark 2, R{92 + o}, mark 3 and R{93 + o} to LG (page \"Row {row}\").\nA mark is 1 kohm, 1 %, across pins 3 and 4, in a short M8 piece glued to the unit's own plug.", 38, 88, 1.3)
    p.block("What the marks say", 109, 8, 158, 40)
    p.table(111, 14, [22, 11, 12], [
        [f"On row {row}'s sockets", "Marks", "Lamp"],
        ["three marks of 1 kohm", "0.50 V", "lit"],
        ["a mark missing, open, 47 kohm", "0.94 V up", "dark"],
        ["a mark shorted", "0.40 V", "dark"]], 1.25)
    p.text(f"The window: 0.451 to 0.583 V, twice, each with its own resistors.\nThe two ways share only the marks, their current and 5 V.\nVoltages: the circuit's document, 8b.", 111, 23, 1.25)
    p.block("A way that is dead does not show", 109, 42, 158, 98)
    p.text(f"One lost part never silences both ways. But the lamp then\nlights as before, checked by one way only. So, when built\nand once a year, right marks in, lamp lit steadily:\n\n1. Measure TP{pads}, TP{pads + 2}: 0.58 V. TP{pads + 1}, TP{pads + 3}: 0.45 V.\n   (This finds an open R{85 + o} or R{96 + o}; step 2 does not.)\n2. Touch TP{pads}, then TP{pads + 2}, to LG: dark each time.\n   Touch TP{pads + 1}, then TP{pads + 3}, to 5 V: dark each time.\n3. A plug with a wrong mark in each place: dark.\n\nFit all parts of this page and R{91 + o} to R{93 + o}, or none.", 111, 49, 1.35)


def page_marks1(p: Page) -> None:
    page_marks(p, 1)


def page_marks2(p: Page) -> None:
    page_marks(p, 2)


def page_root(p: Page, pages: list[Page]) -> None:
    for k, q in enumerate(pages):
        p.sheet(q, 10 + 25 * k, 13, 21, 7)
    p.text("The lamp's 24 V goes through limit 2 into a store. Two drivers let the store's current through up to two rows of three units, for as long as the trigger is on.\nEverything that lights the units has come through limit 2, so limit 2 bounds the average light. No page has a program or a setting from outside.", 10, 24.5, 1.5)
    p.block("What is fitted, and what the link does", 8, 31, 84, 68)
    y = p.table(10, 36, [15, 14, 43], [
        ["Marks' parts", "JP2, row 2", "The lamp"],
        ["none (DEFAULT)", "parked (DEFAULT)", "row 1 works; nothing checks the units"],
        ["none", "on", "both rows work; nothing checks the units"],
        ["row 1, all", "parked", "row 1 lights only with its three right marks"],
        ["both rows, all", "parked", "the same; row 2's marks are not asked"],
        ["both rows, all", "on", "lights only with six right marks"],
        ["row 1 only", "on", "NOT ALLOWED: row 2 lights without a check"],
        ["some of a row's", "any", "NOT ALLOWED: U7 and U8 missing lights without a check"]], 1.25)
    p.text("A row's marks: U7, U8, C9, C11, C14, C15, D7, D8, R80 to R86, R91 to R97; row 2: + 200.\nA half-fitted set does not always show by itself: README.md, \"States of the board\".\nWhether the marks are built, and row 2, is the lab owner's to decide.", 10, 50, 1.4)
    p.block("On the housing's wall, not on the board", 87, 31, 158, 68)
    p.table(89, 36.5, [14, 27, 26], [
        ["Part", "How it is joined", "Metal"],
        ["U11 (U1A)", "its own legs, soldered to the board", "tab LIVE: N3A. Insulating pad"],
        ["U12 (U1B)", "its own legs, soldered to the board", "tab LIVE: N3B. Insulating pad"],
        ["Q1", "its own legs, soldered to the board", "tab LIVE: LD1. Insulating pad"],
        ["Q201", "its own legs, soldered to the board", "tab LIVE: LD2. Insulating pad"],
        ["R2, R202", "two wires each to J9, J209", "case not joined to its wire"],
        ["J7, plug", "three wires to J8 (1, 3, 4)", "shell on the housing, not on LG"],
        ["J1 to J6, sockets", "four wires each to J11 to J16", "shells on the housing, not on LG"]], 1.3)
    p.text("Four live tabs, four different nets: each has its own pad and an insulated screw.\nR2 and R202 stand apart from the four others, since they may be hotter.", 89, 60.5, 1.3)
    p.block("Text for the silkscreen", 8, 71, 84, 97)
    p.text("At J8:  24 V, BEHAVIOR LAMP", 11, 76, 1.8, bold=True)
    p.text("At J11 to J16:  BARE LED 940 nm, BEHAVIOR LAMP, 1 A MAX", 11, 79.5, 1.8, bold=True)
    p.text("At JP2:  open ROW 2 OFF    closed ROW 2 ON\nBeside each row's marks:  ROW 1 MARKS FITTED [ ]    ROW 2 MARKS FITTED [ ]\nAt U11, U12, Q1, Q201:  TAB LIVE\nAt each test pad:  its net's name", 11, 83.5, 1.5)
    p.block("Test pads", 87, 71, 158, 97)
    p.table(89, 76, [17, 50], [
        ["Pad", "What it shows"],
        ["TP2, TP3 to TP4", "1.25 V over R21, over R22: each half of limit 2 alone"],
        ["TP1, TP4, TP5", "24 V behind D1 and R19, the store VC, 5 V"],
        ["TP6, TP7", "LG, the lamp's ground"],
        ["TP8, TP9, TP10", "trigger as it comes, EN, REF"],
        ["TP11, TP12", "each row's current: 0.33 V at 1 A"],
        ["TP13 to TP24", "pins 3 and 4 of each socket"],
        ["TP25 to TP32", "the ends of the marks' windows: 0.58 and 0.45 V, if fitted"]], 1.3)


PAGES = [("lamp-driver.kicad_sch", "Overview", None), ("input.kicad_sch", "Input, limit 2, store and 5 V", page_input), ("trigger.kicad_sch", "Trigger and hold-off", page_trigger),
         ("row1.kicad_sch", "Row 1", page_row1), ("row2.kicad_sch", "Row 2", page_row2), ("marks1.kicad_sch", "Marks, row 1", page_marks1),
         ("marks2.kicad_sch", "Marks, row 2", page_marks2)]


def read_parts() -> dict[str, dict[str, str]]:
    with (HERE / "parts.csv").open(newline="") as f:
        return {row["ref"]: row for row in csv.DictReader(f)}


def draw(parts: dict[str, dict[str, str]] | None = None) -> tuple[dict[str, str], list[str]]:
    """The project's files by name, and what overlaps or is missing in the drawing."""
    parts = read_parts() if parts is None else parts
    known, root = symbols(), uid("root")
    pages = [Page(f, t, k, known, parts, PROJECT, root, PROJECT) for k, (f, t, _) in enumerate(PAGES, 1)]
    for page, (_, _, how) in zip(pages[1:], PAGES[1:]):
        how(page)
    page_root(pages[0], pages[1:])
    files = {p.file: p.render(HEAD) for p in pages}
    files[f"{PROJECT}.kicad_sym"] = library(known)
    files["sym-lib-table"] = f'(sym_lib_table\n  (version 7)\n  (lib (name "{PROJECT}") (type "KiCad") (uri "${{KIPRJMOD}}/{PROJECT}.kicad_sym") (options "") (descr "This board\'s own symbols, written by draw.py"))\n)\n'
    libs = sorted({row["footprint"].split(":")[0] for row in parts.values() if row["footprint"]})
    files["fp-lib-table"] = "(fp_lib_table\n  (version 7)\n" + "".join(f'  (lib (name "{n}") (type "KiCad") (uri "${{KICAD10_FOOTPRINT_DIR}}/{n}.pretty") (options "") (descr "KiCad\'s own"))\n' for n in libs) + ")\n"
    files[f"{PROJECT}.kicad_pro"] = json.dumps({"meta": {"filename": f"{PROJECT}.kicad_pro", "version": 3}, "sheets": [[root if k == 0 else uid("sheet", p.file), "Root" if k == 0 else p.title] for k, p in enumerate(pages)]}, indent=2) + "\n"
    assert all(len(c) < 86 for c in HEAD["comments"]), "a comment is wider than the title block"
    drawn = {r for p in pages for r in p.refs if not r.startswith("#")}
    wrong = [w for p in pages for w in p.overlaps()] + [f"{r} is in parts.csv and not drawn" for r in parts if r not in drawn] + [f"{r} is drawn and not in parts.csv" for r in sorted(drawn - set(parts))]
    return files, wrong


def main() -> int:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE
    files, wrong = draw()
    for name, text in files.items():
        (out / name).write_text(text)
    print("\n".join(wrong) or f"{len(files)} files written, nothing overlaps")
    return 1 if wrong else 0


if __name__ == "__main__":
    raise SystemExit(main())
