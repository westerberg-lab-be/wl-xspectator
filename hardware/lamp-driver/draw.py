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
TLV1704 = {"units": [("2", "4", "5"), ("1", "6", "7"), ("14", "8", "9"), ("13", "10", "11")], "names": ["1", "2", "3", "4"], "out": "open_collector", "plus": "3", "minus": "12"}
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
        two("DS_H", "D", "Schottky diode, lying: 2 is the anode, 1 the cathode (the ring)", False, [line((-0.6, 0), (0.6, 0)), *tip(0, 0), line((0.45, -0.45), (0.65, -0.45), (0.65, -0.25)), line((0.45, 0.45), (0.25, 0.45), (0.25, 0.25))], (-0.6, -0.5, 0.65, 0.5), "2", "1", True),
        two("TVS_V", "D", "Clamp, both ways", True, [line((0, -1), (0, 1)), shape((-0.45, -0.85), (0.45, -0.85), (0, 0), (-0.45, -0.85)), shape((-0.45, 0.85), (0.45, 0.85), (0, 0), (-0.45, 0.85)), line((-0.6, 0.15), (-0.45, 0), (0.45, 0), (0.6, -0.15))], (-0.6, -1, 0.6, 1)),
        Symbol("LM317_TO220", "U", {1: ([box(-2.5, -1.5, 2.5, 1.5)], [Pin("3", "IN", -4, 0, "l", "power_in"), Pin("2", "OUT", 4, 0, "r", "power_out"), Pin("1", "ADJ", 0, 3, "b", "input")], (-2.5, -1.5, 2.5, 1.5))}, "Adjustable regulator, TO-220; the metal tab is OUT", names=True),
        Symbol("LM4040_SOT23", "U", {1: ([line((0, -1), (0, 1)), shape((-0.5, 0.45), (0.5, 0.45), (0, -0.35), (-0.5, 0.45)), line((-0.7, -0.15), (-0.5, -0.35), (0.5, -0.35), (0.7, -0.55))],
                                         [Pin("1", "K", 0, -2, "t"), Pin("2", "A", 0, 2, "b"), Pin("3", "NC", -2, 0, "l")], (-0.7, -1, 0.7, 1))}, "Shunt reference; pin 3 floats or goes to the anode"),
        amplifier("TLV9302_U2", "Two amplifiers, SO-8; drawn with the minus input of unit A above", TLV9302, (True, False)),
        amplifier("TLV9302_U202", "Two amplifiers, SO-8; drawn with the minus input of unit B above", TLV9302, (False, True)),
        amplifier("TLV1704", "Four comparators with open collectors, TSSOP-14", TLV1704, (False,) * 4),
        Symbol("TPS3808_WSON6", "U", {1: ([box(-4, -4, 4, 4)], [Pin("1", "VDD", 0, -6, "t", "power_in"), Pin("2", "SENSE", -6, -2, "l", "input"), Pin("3", "CT", -6, 2, "l", "input"), Pin("4", "~{MR}", 6, 2, "r", "input"),
                                                                Pin("6", "~{RESET}", 6, -2, "r", "open_collector"), Pin("5", "GND", -1, 6, "b", "power_in"), Pin("7", "PAD", 1, 6, "b", "passive")], (-4, -4, 4, 4))}, "Supervisor with a delay, 2 x 2 mm WSON-6; not the SOT-23's pins", names=True),
        nmos("NMOS_TO220", "1", "2", "3", "N-channel transistor, TO-220; the metal tab is the drain"),
        nmos("NMOS_SOT23", "1", "3", "2", "N-channel transistor, SOT-23"),
        plug("M8_PLUG", "J", M8, [("1", "1", -3), ("2", "2", -1), ("3", "3", 1), ("4", "4", 3)], (-3, -4, 1, 4)),
        Symbol("M8_UNIT", "J", {1: ([box(-3, -2, 3, 2), *[shape((-0.6 + dx, -0.6), (0.6 + dx, -0.6), (dx, 0.5), (-0.6 + dx, -0.6)) for dx in (-1.6,)], line((-2.2, 0.5), (-1, 0.5)), line((-1.6, -0.6), (-1.6, -1.3), (0, -1.3), (0, -2)), line((-1.6, 0.5), (-1.6, 1.3), (0, 1.3), (0, 2))],
                                        [Pin("1", "1", 0, -3, "t"), Pin("2", "2", 0, 3, "b"), Pin("3", "3", 4.5, 1, "r"), Pin("4", "4", 4.5, -1, "r")], (-3, -2, 3, 2))}, M8 + "; a unit's LED stands between 1 and 2, its memory chip on 3 and 4"),
        plug("WIRES_2", "J", "Board plug for 2 wires", [("1", "1", -1), ("2", "2", 1)], (-1.5, -2, 1, 2)),
        plug("WIRES_3", "J", "Board plug for 3 wires", [("1", "1", -2), ("2", "2", 0), ("3", "3", 2)], (-1.5, -3, 1, 3)),
        plug("WIRES_4", "J", "Board plug for 4 wires", [("1", "1", -3), ("2", "2", -1), ("3", "3", 1), ("4", "4", 3)], (-1.5, -4, 1, 4)),
        plug("LINK_3", "JP", "Pin row, 3 poles: the shunt joins 1-2 or 2-3", [("1", "1", -2), ("2", "2", 0), ("3", "3", 2)], (-1, -3, 1.5, 3), "l"),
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
    p.wire((72, 52), (120, 52))
    p.text("U11 and R21 are the circuit document's U1A and R1A, U12 and R22 its U1B and R1B.\nEach half: 1.25 V over 3.3 ohm, 0.38 A. Both: 0.76 A.\nTo test one half alone: measure over its resistor, TP2 or TP3 against TP4.\nTheir metal tabs are LIVE and are two different nets, N3A and N3B.", 10, 73.5)

    p.block("Store and 5 V", 85, 30, 158, 82)
    p.wire((89, 52), (89, 50))
    p.rail("VC", 89, 50)
    p.wire((93, 52), (93, 50))
    p.flag(93, 50)
    p.wire((98, 52), (98, 51))
    p.put("TP4", "PAD", 98, 51)
    p.wire((102, 52), (102, 54))
    p.put("C2", "CP_V", 102, 56)
    p.rail("LG", 102, 58)
    p.wire((111, 52), (111, 54))
    p.put("R5", "R_V", 111, 56)
    p.rail("LG", 111, 58)
    p.put("R4", "R_H", 122, 52)
    p.wire((124, 52), (149, 52))
    p.wire((127, 52), (127, 50))
    p.rail("V5", 127, 50)
    p.wire((132, 52), (132, 54))
    p.put("U3", "LM4040_SOT23", 132, 56)
    p.wire((130, 56), (129, 56), (129, 59), (132, 59), (132, 58))
    p.rail("LG", 132, 59)
    p.wire((141, 52), (141, 51))
    p.put("TP5", "PAD", 141, 51)
    p.wire((145, 52), (145, 54))
    p.put("C3", "C_V", 145, 56)
    p.rail("LG", 145, 58)
    p.wire((149, 52), (149, 50))
    p.flag(149, 50)
    p.text("No ceramic capacitor stands straight across 24 V or VC, on purpose (the circuit's section 5):\na cracked one would heat. C3 sits behind R4.\nC2 stays charged for some seconds after the supply is off: measure TP4 before touching.", 87, 73)

    p.block("Ground", 7, 85, 66, 98)
    p.wire((14, 92), (32, 92))
    for x, t in ((14, "TP6"), (22, "TP7")):
        p.put(t, "PAD", x, 92)
    p.flag(28, 92)
    p.rail("LG", 32, 92)
    p.text("LG is the lamp's ground. It is not joined to the housing:\nkeep it off the housing and off the M8 shells.", 36, 89.5, 1.3)


def page_trigger(p: Page) -> None:
    p.block("Trigger: over 2.8 V on, under 1.4 V off, open is off", 7, 8, 98, 42)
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
    p.name("T2", 33, 24)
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
    p.name("T2", 57, 57)
    p.wire((51, 61), (90, 61), (90, 71), (109.5, 71))
    p.name("MR", 52, 61)
    p.wire((57, 61), (57, 63))
    p.put("R73", "R_V", 57, 65)
    p.rail("LG", 57, 67)
    p.text("ND is ahead of R19. RESET holds T2, the trigger, low. R20 is not in the circuit's document: CT needs 40 to 200 kohm to 5 V for the 300 ms.\nU4 has the pins of the 2 x 2 mm package, which are not those of the SOT-23.", 10, 76.5)

    p.block("Links JP1, JP3: which checks of the units are used?", 101, 45, 158, 82)
    for ref, y, one in (("JP1", 57, None), ("JP3", 71, "OKM")):
        p.put(ref, "LINK_3", 112, y, ref_at=(-1, -4.4), value_at=(-1, -3.5), just="left")
        if one:
            p.port(one, 109.5, y - 2, "l")
        else:
            p.wire((109.5, y - 2), (107, y - 2), (107, y - 3))
            p.rail("V5", 107, y - 3)
        p.port("CHKM" if ref == "JP1" else "CHKC", 109.5, y + 2, "l")
    p.port("OKM", 109.5, 57, "l")
    p.table(120, 50, [6, 6, 24.5], [
        ["JP1", "JP3", "What the lamp does"],
        ["1 - 2", "1 - 2", "DEFAULT. Works with no check,\nalso when their parts are fitted"],
        ["2 - 3", "1 - 2", "Marks used: dark if one is missing"],
        ["1 - 2", "2 - 3", "Comparison used"],
        ["2 - 3", "2 - 3", "Both used: both have to pass"],
        ["none", "any", "Dark (R73)"],
        ["any", "none", "Dark (R73)"]], 1.2)
    p.text("A check on 2-3 whose parts are not\nfitted, or are dead: dark.\nOne shunt cannot be in both places.\nNot decided by the lab owner.", 121, 71.5, 1.25)
    p.block("Supplies of the amplifiers", 101, 8, 158, 42)
    for ref, sym, x in (("U2", "TLV9302_U2", 115), ("U202", "TLV9302_U202", 135)):
        p.put(ref, sym, x, 22, unit=3)
        p.wire((x, 19.5), (x, 18))
        p.rail("V5", x, 18)
        p.wire((x, 24.5), (x, 26))
        p.rail("LG", x, 26)
    p.text("U202A drives row 2. U202B is the marks' answer (U6 of the circuit's\nsection 8), so U202 is always fitted. Its inputs have R70, R71\nand R74 also when the marks' parts are not fitted.\nU8 is on the page of the comparison of row 1.", 104, 32)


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
    p.rail("V5", 12, 62)
    p.put(f"R{r(14)}", "R_V", 12, 64)
    p.wire((12, 66), (12, 67), (19, 67))
    p.port("REF" if row == 1 else "REF2", 19, 55, "l")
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
    p.text("R2 takes 4.6 W and bounds the peak by itself when the driver fails.\nQ1 stands on the housing's wall. Its metal tab is LIVE: LD1.", 10, 79.5)
    p.text("Sockets' labels: BARE LED 940 nm, BEHAVIOR LAMP, 1 A MAX", 72, 60, 1.6, bold=True)


def page_row2(p: Page) -> None:
    p.block("Row 2: as row 1, its parts numbered + 200", 7, 8, 67, 76)
    chain(p, 2)
    p.text("J4 to J6 are fitted with the units of row 2.\nQ201 stands on the housing's wall. Its metal tab is LIVE: LD2.", 10, 79.5)
    p.block("Link JP2: row 2 and its checks, on or off together", 70, 59, 158, 97)
    p.put("JP2", "LINK_2", 82, 70, ref_at=(-1, -3.4), value_at=(-1, -2.5), just="left")
    p.wire((79.5, 69), (77, 69), (77, 68))
    p.rail("V5", 77, 68)
    p.wire((79.5, 71), (77, 71), (77, 77), (95, 77))
    p.port("V5_2", 95, 77)
    p.wire((83, 77), (83, 79))
    p.put("R301", "R_V", 83, 81)
    p.rail("LG", 83, 83)
    p.wire((91, 77), (91, 83), (94, 83))
    p.put("R302", "R_H", 96, 83)
    p.wire((98, 83), (104, 83))
    p.name("GQ", 100, 83)
    p.put("Q202", "NMOS_SOT23", 107, 83)
    p.wire((107, 81), (107, 80))
    p.port("REF", 107, 80, "u")
    p.wire((107, 85), (107, 87), (113, 87))
    p.port("REF2", 113, 87)
    p.wire((110, 87), (110, 88))
    p.put("R303", "R_V", 110, 90)
    p.rail("LG", 110, 92)
    p.table(118, 65, [10, 28], [
        ["Shunt", "What row 2 does"],
        ["parked", "DEFAULT. Row 2 dark whatever is in it;\nits check says nothing, row 1 is not disturbed"],
        ["on", "Row 2 lights with row 1. With a check used,\nboth rows have to pass it"]], 1.25)
    p.text("With JP2 open both checks of row 2 have no pull-up,\nso they cannot say \"bad\", and Q202 keeps REF from row 2.\nQ202, R301, R302 and R303 are not in the circuit's document.", 118, 78, 1.25)


def compare(p: Page, row: int) -> None:
    """Section 8a: the row's three units compared with each other."""
    r = (lambda n: n) if row == 1 else (lambda n: n + 200)
    q = "" if row == 1 else "2"
    la, lb1, lb2, ld = f"LA{row}", f"LB{row}1", f"LB{row}2", f"LD{row}"
    chip = f"U{r(5)}"
    p.block(f"Row {row}: units compared with each other (8a). NOT FITTED", 7, 8, 84, 100)
    for k, (top, low, tap, h, w, r0) in enumerate(((la, lb2, lb1, f"H{q}1", f"W{q}1", 42), (lb1, ld, lb2, f"H{q}2", f"W{q}2", 46))):
        y = 17 + 43 * k
        p.port(top, 16, y, "l")
        p.wire((16, y), (20, y))
        p.put(f"R{r(r0)}", "R_V", 20, y + 2)
        p.wire((20, y + 4), (20, y + 7))
        p.put(f"R{r(r0 + 1)}", "R_V", 20, y + 9)
        p.wire((20, y + 11), (20, y + 14))
        p.put(f"R{r(r0 + 2)}", "R_V", 20, y + 16)
        p.wire((20, y + 18), (20, y + 21))
        p.put(f"R{r(r0 + 3)}", "R_V", 20, y + 23)
        p.wire((20, y + 25), (16, y + 25))
        p.port(low, 16, y + 25, "l")
        # upper comparator: the tap under H; lower one: the tap over W
        for j, (yy, node) in enumerate(((y + 5, h), (y + 19, w))):
            unit = 1 + 2 * k + j
            letter = "ABCD"[unit - 1]
            c = yy - 1 if j == 0 else yy + 1  # H goes to the minus input below, W to the plus input above
            p.wire((20, yy), (39, yy))
            p.name(node, 28, yy)
            other = c - 1 if j == 0 else c + 1
            p.port(tap, 36, other, "l")
            p.wire((36, other), (39, other))
            p.put(chip, "TLV1704", 42, c, unit=unit, ref_at=(-1, -3.4), value_at=(-1, -2.5), just="left")
            p.wire((45, c), (62, c))
            p.name(f"O{letter}{q}", 46, c)
            p.wire((53, c), (53, c - 1))
            p.put(f"R{r(49 + unit)}", "R_V", 53, c - 3)
            if row == 1:
                p.rail("V5", 53, c - 5)
            else:
                p.wire((53, c - 5), (57, c - 5))
                p.port("V5_2", 57, c - 5)
            p.put(f"R{r(59 + unit)}", "R_H", 64, c)
            p.wire((66, c), (73, c))
    p.wire((73, 21), (73, 80))
    p.wire((73, 50), (77, 50))
    p.port("SUMC", 77, 50)
    # the test current and the supply
    p.port(ld, 24, 92, "l")
    p.wire((24, 92), (26, 92))
    p.put(f"R{r(41)}", "R_H", 28, 92)
    p.wire((30, 92), (33, 92))
    p.rail("LG", 33, 92)
    p.text("Test current,\nabout 10 mA", 37, 91)
    p.put(chip, "TLV1704", 58, 92, unit=5)
    p.rail("VC", 58, 89.5)
    p.rail("LG", 58, 94.5)


def answer(p: Page, title: str, which: str) -> None:
    """The sum of a check's comparators against a level, and its word to the link. M: the marks; C: the comparison."""
    marks = which == "M"
    top, low, out, cap = ("R70", "R71", "R72", "C8") if marks else ("R75", "R76", "R78", "C10")
    p.block(title, 87, 8, 158, 56)
    p.port(f"SUM{which}", 94, 28, "l")
    p.wire((94, 28), (117, 28))
    if marks:
        p.wire((97, 28), (97, 26))
        p.put("R74", "R_V", 97, 24)
        p.rail("V5", 97, 22)
    p.wire((99, 28), (99, 30))
    p.put(cap, "C_V", 99, 32)
    p.rail("LG", 99, 34)
    if marks:
        p.rail("V5", 109, 32)
    else:
        p.port("OKM", 109, 32, "u")
    p.put(top, "R_V", 109, 34)
    p.wire((109, 36), (109, 39))
    p.put(low, "R_V", 109, 41)
    p.rail("LG", 109, 43)
    p.wire((109, 37), (115, 37), (115, 30), (117, 30))
    p.name(f"SREF{which}", 110, 37)
    p.put("U202" if marks else "U8", "TLV9302_U202" if marks else "TLV9302_U2", 120, 29, unit=2 if marks else 1, ref_at=(-1, -3.4), value_at=(-1, -2.5), just="left")
    p.wire((123, 29), (131, 29))
    p.name(f"GOOD{which}", 125, 29)
    p.put(out, "R_H", 133, 29)
    p.wire((135, 29), (139, 29))
    p.port(f"CHK{which}", 139, 29)


def page_marks(p: Page) -> None:
    """Section 8b: the three marks of a row read in series, each row by two comparators of U7."""
    for row, y in ((1, 15), (2, 52)):
        n, sock = (0, 1) if row == 1 else (200, 4)
        p.block(f"Row {row}: its three marks in series (8b). NOT FITTED", 7, y - 7, 84, y + 26)
        if row == 1:
            p.rail("V5", 14, y)
        else:
            p.wire((14, y), (12, y))
            p.port("V5_2", 12, y, "l")
        p.put(f"R{80 + n}", "R_V", 14, y + 2)
        p.wire((14, y + 4), (14, y + 6))
        p.put(f"R{81 + n}", "R_V", 14, y + 8)
        p.rail("LG", 14, y + 10)
        p.wire((14, y + 5), (20, y + 5))
        p.name(f"MT{row}", 15, y + 5)
        p.put(f"R{82 + n}", "R_H", 22, y + 5)
        p.wire((24, y + 5), (31, y + 5))
        p.port(f"S{sock}_4", 27, y + 5, "u")
        p.put(f"R{83 + n}", "R_H", 33, y + 5)
        p.wire((35, y + 5), (49, y + 5))
        p.name(f"MI{row}", 38.5, y + 5)
        p.wire((37, y + 5), (37, y + 7))
        p.put(f"C{9 + n}", "C_V", 37, y + 9, ref_at=(-1.1, -0.45), value_at=(-1.1, 0.5), just="right")
        p.rail("LG", 37, y + 11)
        p.wire((42, y + 5), (42, y + 19), (49, y + 19))
        for j, (yy, level) in enumerate(((y + 6, "MH"), (y + 18, "ML"))):
            unit = 2 * row - 1 + j
            p.port(level, 48, yy + 1 - 2 * j, "l")
            p.wire((48, yy + 1 - 2 * j), (49, yy + 1 - 2 * j))
            p.put("U7", "TLV1704", 52, yy, unit=unit, ref_at=(-1, -3.4), value_at=(-1, -2.5), just="left")
            p.wire((55, yy), (67, yy))
            p.name(f"O{'EF'[j]}{row}", 56, yy)
            p.wire((62, yy), (62, yy - 1))
            p.put(f"R{87 + j + n}", "R_V", 62, yy - 3)
            if row == 1:
                p.rail("V5", 62, yy - 5)
            else:
                p.wire((62, yy - 5), (66, yy - 5))
                p.port("V5_2", 66, yy - 5)
            p.put(f"R{89 + j + n}", "R_H", 69, yy)
            p.wire((71, yy), (76, yy))
        p.wire((76, y + 6), (76, y + 18))
        p.wire((76, y + 12), (77.5, y + 12))
        p.port("SUMM", 77.5, y + 12)
    p.block("The window for both rows: 0.457 to 0.538 V", 7, 82, 84, 98)
    p.rail("V5", 12, 90)
    p.wire((12, 90), (14, 90))
    p.put("R84", "R_H", 16, 90)
    p.wire((18, 90), (24, 90))
    p.port("MH", 21, 90, "u")
    p.put("R85", "R_H", 26, 90)
    p.wire((28, 90), (34, 90))
    p.port("ML", 31, 90, "u")
    p.put("R86", "R_H", 36, 90)
    p.wire((38, 90), (40, 90))
    p.rail("LG", 40, 90)
    p.put("U7", "TLV1704", 60, 90, unit=5)
    p.rail("VC", 60, 87.5)
    p.rail("LG", 60, 92.5)
    answer(p, "Its answer for both rows: any \"bad\" means dark", "M")
    p.text("U202B is the circuit's U6: high only when all four outputs say \"good\" (low).\nR70, R71 and R74 are always fitted. R74 is not in the circuit's document: it holds SUMM\nhigh, so that U202B is quiet and says \"bad\" when the marks' parts are not fitted.", 89, 48.5, 1.25)
    p.block("What the marks say", 87, 59, 158, 97)
    p.table(90, 65, [27, 12, 24], [
        ["On the sockets of a row", "MI", "Lamp, with JP1 on 2-3"],
        ["three marks of 1 kohm", "0.50 V", "lit"],
        ["a mark missing, open, or 47 kohm", "0.94 V or more", "dark"],
        ["a mark shorted", "0.40 V", "dark"],
        ["row 2 off (JP2 open)", "0 V", "row 1 alone is asked"]], 1.25)
    p.text("Voltages: the circuit's document, 8b. A mark is 1 kohm, 1 %, across pins 3 and 4 in a short\nM8 piece that is glued to the unit's own plug. It goes from S1_4 through mark 1, R91, mark 2,\nR92, mark 3 and R93 to LG; R91 to R93 are on the pages \"Row 1\" and \"Row 2\".\nFit all parts of this check for both rows, or none.", 90, 82, 1.25)


def page_check1(p: Page) -> None:
    compare(p, 1)
    answer(p, "Its answer for both rows: any \"bad\" means dark", "C")
    p.put("U8", "TLV9302_U2", 126, 43, unit=3)
    p.rail("V5", 126, 40.5)
    p.rail("LG", 126, 45.5)
    p.put("U8", "TLV9302_U2", 143, 43, unit=2, ref_at=(-1, -3.4), value_at=(-1, -2.5), just="left")
    p.wire((140, 42), (136, 42))
    p.rail("LG", 136, 42)
    p.wire((146, 43), (148, 43), (148, 47), (139, 47), (139, 44), (140, 44))
    p.name("SPARE", 141, 47)
    p.text("R75 gets its 5 V from the marks' link (OKM): if the marks say \"bad\", this says \"bad\" too.\nU8, R75, R76, R78 and C10 are not in the circuit's document, which has one answer for one check.", 89, 50, 1.25)
    p.block("What \"good\" is", 87, 59, 158, 97)
    p.table(90, 65, [9, 26, 28], [
        ["Output", "Low, \"good\", when", "Catches"],
        ["OA", "LB11 is under H1", "unit 1 too small or unit 2 too large"],
        ["OB", "LB11 is over W1", "unit 1 too large or unit 2 too small"],
        ["OC", "LB12 is under H2", "unit 2 too small or unit 3 too large"],
        ["OD", "LB12 is over W2", "unit 2 too large or unit 3 too small"]], 1.25)
    p.text("Too small, too large: a unit's voltage against its neighbor's, by more than about 130 mV.\nThe circuit's document calls LB11 and LB12 \"T1\" and \"T2\". Here T1 and T2 are the trigger's nodes only.\nThree wrong units in a row pass this check.", 90, 84, 1.25)


def page_check2(p: Page) -> None:
    compare(p, 2)
    p.block("Row 2's pull-ups", 87, 8, 158, 30)
    p.text("R250 to R253 are fed from V5_2, behind the link JP2 of the page \"Row 2\".\nWith JP2 open nothing here can pull SUMC up: an empty or dark row 2 does not disturb row 1.\nWith JP2 on, row 2 has to pass as row 1 does.", 90, 15)
    p.text("Fit these parts together with those of row 1. A row 2 that lights without its\ncomparators would not be checked: with JP3 on 2-3 and JP2 on, U205 missing means dark.", 90, 22)


def page_root(p: Page, pages: list[Page]) -> None:
    for k, q in enumerate(pages):
        p.sheet(q, 9 + 21.5 * k, 13, 19, 7)
    p.text("The lamp's 24 V goes through limit 2 into a store. Two drivers let the store's current through up to two rows of three units, for as long as the trigger is on.\nEverything that lights the units has come through limit 2, so limit 2 bounds the average light. No page has a program or a setting from outside.", 10, 24.5, 1.5)
    p.block("What is fitted, and what the three links do", 8, 31, 84, 68)
    p.table(10, 36, [24, 16, 16, 16], [
        ["", "No check\n(DEFAULT)", "Marks\n(8b)", "Comparison\n(8a)"],
        ["R70, R71, R73, R74, U202", "fitted", "fitted", "fitted"],
        ["Parts of the marks", "either", "fitted", "either"],
        ["Parts of the comparison", "either", "either", "fitted"],
        ["JP1 and JP3", "1-2 and 1-2", "2-3 and 1-2", "1-2 and 2-3"],
        ["This check dead, missing", "no change", "dark", "dark"],
        ["JP1 or JP3 without shunt", "dark", "dark", "dark"],
        ["JP2 parked: row 2 off", "row 1 alone", "row 1 alone", "row 1 alone"],
        ["JP2 on: row 2 on", "both light", "both must pass", "both must pass"]], 1.25)
    p.text("Both checks: both fitted, JP1 and JP3 on 2-3, both must pass. No other state is allowed.\nParts of the marks: U7, C8, C9, C209, R72, R80 to R93, R280 to R283, R287 to R293.\nOf the comparison: U5, U205, U8, C10, R41 to R53, R60 to R63, R75, R76, R78, R241 to R253, R260 to R263.\nA check's parts are fitted all or none, for both rows.\nWhich check is built, and whether row 2 is fitted, is the lab owner's to decide.", 10, 54, 1.4)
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
    p.text("At JP1:  1-2 MARKS LEFT OUT    2-3 MARKS USED\nAt JP3:  1-2 COMPARISON LEFT OUT    2-3 COMPARISON USED\nAt JP2:  open ROW 2 OFF    closed ROW 2 ON\nAt U11, U12, Q1, Q201:  TAB LIVE\nAt each test pad:  its net's name", 11, 83.5, 1.5)
    p.block("Test pads", 87, 71, 158, 97)
    p.table(89, 76, [17, 50], [
        ["Pad", "What it shows"],
        ["TP2, TP3 to TP4", "1.25 V over R21, over R22: each half of limit 2 alone"],
        ["TP1, TP4, TP5", "24 V behind D1 and R19, the store VC, 5 V"],
        ["TP6, TP7", "LG, the lamp's ground"],
        ["TP8, TP9, TP10", "trigger as it comes, EN, REF"],
        ["TP11, TP12", "each row's current: 0.33 V at 1 A"],
        ["TP13 to TP24", "pins 3 and 4 of each socket"]], 1.3)


PAGES = [("lamp-driver.kicad_sch", "Overview", None), ("input.kicad_sch", "Input, limit 2, store and 5 V", page_input), ("trigger.kicad_sch", "Trigger and hold-off", page_trigger),
         ("row1.kicad_sch", "Row 1", page_row1), ("row2.kicad_sch", "Row 2", page_row2), ("marks.kicad_sch", "Check: marks", page_marks),
         ("check1.kicad_sch", "Comparison, row 1", page_check1), ("check2.kicad_sch", "Comparison, row 2", page_check2)]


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
