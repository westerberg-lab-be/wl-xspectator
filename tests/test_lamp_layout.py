"""The behavior lamp's board (hardware/lamp-driver/lamp-driver.kicad_pcb) against its layout list, by machine. WELFARE.

The list is the README's "For the layout" (the circuit's section 10a). Nets, pins and limits here are written by hand, and the distances are
measured by the few lines of geometry below, not by KiCad or by the script that laid the board. KiCad's own rule check runs as well, where
it is installed. What this cannot show: that a board built from the file works, or what lies off the board (wires, clips, the wall)."""

from __future__ import annotations

import csv
import heapq
import importlib.util
import json
import math
import re
import shutil
import subprocess
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from test_lamp_schematic import BOARD, HOLES, KICAD, LOOPS, NETS, OPEN, every, one, same_either_way, sexpr

needs_kicad = pytest.mark.skipif(KICAD is None, reason="kicad-cli is not installed: its rule check of the lamp's board does not run here")
PCB = BOARD / "lamp-driver.kicad_pcb"

# ---- by hand -----------------------------------------------------------------------------------------------------

FEED = {"P1", "N1", "ND", "NL", "N2"}  # the 24 V ahead of limit 2; NL is L1's far end
LEDS = {"VC", "LA1", "LA2", "LB11", "LB12", "LB21", "LB22", "LD1", "LD2"}
LAMP_PLUGS = {"J9", "J209", "J11", "J12", "J13", "J14", "J15", "J16"}
CLIPS = ["TP2", "TP3", "TP4", "TP5"]
SHUNTS = {"R21": "3.3 OHM", "R22": "3.3 OHM", "R3": "0.33 OHM", "R203": "0.33 OHM"}
BYPASS = [("C12", "U2", "8"), ("C212", "U202", "8"), ("C13", "U4", "1"), ("C14", "U7", "8"), ("C15", "U8", "8"), ("C214", "U207", "8"), ("C215", "U208", "8")]
# what senses at a resistor's own pad: resistor and pad, then where the line goes
SENSE = [("R21", "1", "TP2", "1"), ("R22", "1", "TP3", "1"), ("R22", "2", "TP4", "1"), ("R21", "2", "U11", "1"), ("R22", "2", "U12", "1"), ("R3", "1", "R13", ""), ("R203", "1", "R213", "")]
# the ampere's way, pad to pad, over wide copper alone
AMPERE = {
    "P1": "J8.1 F1.1", "N1": "F1.2 D2.1 D5.1 D1.2", "ND": "D1.1 L1.1", "NL": "L1.2 R19.1", "N2": "R19.2 U11.3 U12.3 C1.1", "N3A": "U11.2 R21.1", "N3B": "U12.2 R22.1", "VC": "R21.2 R22.2 C2.1 J9.1 J209.1",
    "LA1": "J9.2 J11.1", "LB11": "J11.2 J12.1", "LB12": "J12.2 J13.1", "LD1": "J13.2 Q1.2", "SRC1": "Q1.3 R3.1", "LA2": "J209.2 J14.1", "LB21": "J14.2 J15.1", "LB22": "J15.2 J16.1", "LD2": "J16.2 Q201.2", "SRC2": "Q201.3 R203.1"}
WIDE = 1.6  # mm
TEXTS = ["HOUSING TO LG, THIS SCREW ONLY", "R90: NO MARKS ONLY. MARKS: TAKE OUT", "R290: NO MARKS ONLY. MARKS: TAKE OUT", "1-2 ROW 2 ON 2-3 ROW 2 OFF", "BODY 5 mm OR MORE ABOVE THE BOARD"]
ON_WALL = ("Q201", "Q1", "U12", "U11")
SIZE = (130.0, 80.0)  # mm, the board
HOLE = {"C1": 1.2, "C2": 1.2, "R19": 1.2, "J8": 1.2, "J9": 1.0, "J209": 1.0, "JP2": 1.0, "H1": 3.2} | {f"J1{n}": 0.95 for n in range(1, 7)} | {r: 1.0 for r in LOOPS} | {r: 1.25 for r in ("Q201", "Q1", "U12", "U11")}  # mm, every plated hole of a part
WALL_HOLE, WALL_PAD, WALL_GAP = 1.25, (1.65, 2.4), 0.88  # the largest leg is 1.18 mm across its corners


# ---- the file ----------------------------------------------------------------------------------------------------

@dataclass
class Copper:
    net: str
    layers: frozenset
    pts: list  # one point, a line, or a polygon; r all round it
    r: float
    kind: str  # pad, track, via, area
    ref: str = ""
    pad: str = ""
    at: tuple = (0.0, 0.0)
    wide: float = 0.0
    drill: float = 0.0
    smd: bool = False
    size: tuple = (0.0, 0.0)
    mask: frozenset = frozenset()
    paste: bool = False

    @property
    def name(self) -> str:
        return f"{self.ref}.{self.pad}" if self.ref else f"a {self.kind} at {self.at[0]:.1f}, {self.at[1]:.1f}"

    def box(self) -> tuple:
        xs, ys = [p[0] for p in self.pts], [p[1] for p in self.pts]
        return min(xs) - self.r, min(ys) - self.r, max(xs) + self.r, max(ys) + self.r


@dataclass
class Board:
    copper: list
    parts: dict  # ref: (library name, x, y, turn, front)
    marks: dict  # ref: what the footprint prints, [(kind, points)]
    yards: dict  # ref: its courtyard's box
    holes: list  # (x, y, diameter, whose)
    texts: list  # (text, x, y, height, line, layer, ref)
    size: tuple = (0.0, 0.0)
    bare: list = field(default_factory=list)
    bodies: dict = field(default_factory=dict)  # ref: the courtyard's outline, or its middle and radius if round

    def pad(self, ref: str, number: str) -> Copper:
        found = [c for c in self.copper if c.ref == ref and c.pad == number]
        assert found, f"{ref}.{number} is not on the board"
        return found[0]


CU = ["F.Cu", "In1.Cu", "In2.Cu", "B.Cu"]
num = lambda item, key: [float(v) for v in every(item, key)[0][1:] if re.fullmatch(r"-?[\d.]+", str(v))]  # noqa: E731


def short(net: str) -> str:
    return "NL" if net == "Net-(L1-Pad2)" else net.rsplit("/", 1)[-1]


def read(text: str) -> Board:
    tree = sexpr(text)
    edge, *more = [r for r in tree if isinstance(r, list) and str(r[0]).startswith("gr_") and one(r, "layer") == "Edge.Cuts"]
    assert edge[0] == "gr_rect" and not more, "the outline is not one rectangle"
    (x0, y0), (x1, y1) = num(edge, "start"), num(edge, "end")
    out = Board([], {}, {}, {}, [], [], (x1 - x0, y1 - y0))
    move = lambda p: (p[0] - x0, p[1] - y0)  # noqa: E731
    for t in every(tree, "segment"):
        a, b = move(num(t, "start")), move(num(t, "end"))
        w = num(t, "width")[0]
        out.copper.append(Copper(short(one(t, "net")), frozenset([one(t, "layer")]), [a, b], w / 2, "track", at=a, wide=w))
    for v in every(tree, "via"):
        p = move(num(v, "at"))
        d = num(v, "drill")[0]
        out.copper.append(Copper(short(one(v, "net")), frozenset(CU), [p], num(v, "size")[0] / 2, "via", at=p, drill=d))
        out.holes.append((*p, d, "via"))
    for z in every(tree, "zone"):
        for f in every(z, "filled_polygon"):
            pts = [move([float(q[1]), float(q[2])]) for q in every(every(f, "pts")[0], "xy")]
            out.copper.append(Copper(short(one(z, "net")), frozenset([one(f, "layer")]), pts, 0.0, "area", at=pts[0]))
    for t in every(tree, "gr_text"):
        out.texts.append((t[1].replace("\\n", " "), *move(num(t, "at")[:2]), *font(t), one(t, "layer"), ""))
    for fp in every(tree, "footprint"):
        fx, fy, *turn = num(fp, "at")
        turn = turn[0] if turn else 0.0
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        place = lambda p: move((fx + p[0] * c + p[1] * s, fy - p[0] * s + p[1] * c))  # noqa: E731,B023
        ref = next(p[2] for p in every(fp, "property") if p[1] == "Reference")
        out.parts[ref] = (fp[1], *move((fx, fy)), turn, one(fp, "layer") == "F.Cu")
        for p in every(fp, "property"):
            if p[1] == "Reference" and one(p, "hide") != "yes":
                out.texts.append((ref, *place(num(p, "at")[:2]), *font(p), one(p, "layer"), ref))
        for t in every(fp, "fp_text"):
            out.texts.append((t[2], *place(num(t, "at")[:2]), *font(t), one(t, "layer"), ""))
        prints, yard = [], []
        for g in [x for x in fp if isinstance(x, list) and x[0] in ("fp_line", "fp_poly", "fp_circle", "fp_rect", "fp_arc")]:
            pts = [[float(q[1]), float(q[2])] for q in every(every(g, "pts")[0], "xy")] if every(g, "pts") else [num(g, k) for k in ("start", "center", "mid", "end") if every(g, k)]
            if one(g, "layer") == "F.SilkS":
                prints.append((g[0], [place(q) for q in pts]))
            if one(g, "layer") == "F.CrtYd":
                if g[0] == "fp_circle":
                    (cx, cy), (ex, ey) = pts
                    rr = math.hypot(ex - cx, ey - cy)
                    out.bodies[ref] = [place((cx, cy))], rr
                    pts = [(cx - rr, cy), (cx + rr, cy), (cx, cy - rr), (cx, cy + rr)]
                yard += [place(q) for q in pts]
        out.marks[ref] = prints
        if yard:
            out.bodies.setdefault(ref, (hull(yard), 0.0))
            out.yards[ref] = (min(p[0] for p in yard), min(p[1] for p in yard), max(p[0] for p in yard), max(p[1] for p in yard))
        for p in every(fp, "pad"):
            at = num(p, "at")
            mid, a = place(at[:2]), math.radians(at[2] if len(at) > 2 else 0.0)
            w, h = num(p, "size")
            drill = num(p, "drill")[0] if every(p, "drill") else 0.0
            if drill:
                out.holes.append((*mid, drill, ref))
            if p[2] == "np_thru_hole":
                out.bare.append((ref, *mid, drill))
                continue
            r = {"circle": w / 2, "oval": min(w, h) / 2, "rect": 0.0, "roundrect": min(w, h) * (num(p, "roundrect_rratio")[0] if every(p, "roundrect_rratio") else 0)}[p[3]]
            u, v = w / 2 - r, h / 2 - r
            pts = [(mid[0] + x * math.cos(a) + y * math.sin(a), mid[1] - x * math.sin(a) + y * math.cos(a)) for x, y in ((-u, -v), (u, -v), (u, v), (-u, v))]
            on = one(p, "layers"), *every(p, "layers")[0][1:]
            layers = frozenset(CU if "*.Cu" in on else [n for n in CU if n in on])
            if layers:
                out.copper.append(Copper(short(one(p, "net")), layers, pts, r, "pad", ref, p[1], mid, min(w, h), drill, p[2] == "smd", (w, h), frozenset({"F.Mask", "B.Mask"} if "*.Mask" in on else {n for n in on if n.endswith(".Mask")}), "F.Paste" in on))
    return out


def font(item) -> tuple[float, float]:
    f = every(every(item, "effects")[0], "font")[0]
    return num(f, "size")[0], num(f, "thickness")[0]


# ---- the geometry ------------------------------------------------------------------------------------------------

def to_line(p, a, b) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = dx * dx + dy * dy
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n)) if n else 0.0
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def cross(a, b, c, d) -> bool:
    s = lambda o, p, q: (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0])  # noqa: E731
    return s(a, b, c) * s(a, b, d) < 0 and s(c, d, a) * s(c, d, b) < 0


def inside(p, pts) -> bool:
    hit = False
    for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
        if (y1 > p[1]) != (y2 > p[1]) and p[0] < (x2 - x1) * (p[1] - y1) / (y2 - y1) + x1:
            hit = not hit
    return hit


def edges(pts) -> list:
    return [(pts[0], pts[0])] if len(pts) == 1 else [(pts[0], pts[1])] if len(pts) == 2 else list(zip(pts, pts[1:] + pts[:1]))


def apart(a: Copper, b: Copper) -> float:
    """The gap between two pieces, seen from above; 0 where they touch."""
    if len(a.pts) > 2 and inside(b.pts[0], a.pts) or len(b.pts) > 2 and inside(a.pts[0], b.pts):
        return 0.0
    least = 1e9
    for p, q in edges(a.pts):
        for u, v in edges(b.pts):
            if cross(p, q, u, v):
                return 0.0
            least = min(least, to_line(p, u, v), to_line(q, u, v), to_line(u, p, q), to_line(v, p, q))
    return max(0.0, least - a.r - b.r)


def far_apart(a: Copper, b: Copper, least: float) -> bool:
    p, q = a.box(), b.box()
    return max(q[0] - p[2], p[0] - q[2], q[1] - p[3], p[1] - q[3]) > least


def joined(a: Copper, b: Copper) -> bool:
    return bool(a.layers & b.layers) and not far_apart(a, b, 0.0) and apart(a, b) <= 0.0


def groups(items: list) -> list[set[int]]:
    """Which of these pieces touch, directly or through each other."""
    todo, out = set(range(len(items))), []
    while todo:
        group, edge = set(), [todo.pop()]
        while edge:
            k = edge.pop()
            group.add(k)
            near = {j for j in todo if joined(items[k], items[j])}
            todo -= near
            edge += near
        out.append(group)
    return out


def way(board: Board, a: Copper, b: Copper) -> float:
    """The length of track between two pads of a net, from pad to pad, in mm; endless if no track joins them."""
    tracks = [c for c in board.copper if c.net == a.net and c.kind in ("track", "via")]
    ends = [(p, c.layers) for c in tracks for p in c.pts]
    near = {k: {} for k in range(len(ends) + 2)}

    def link(i, j, d):
        near[i][j] = min(d, near[i].get(j, 1e9))
        near[j][i] = near[i][j]
    for i, (p, on) in enumerate(ends):
        for j in range(i):
            if ends[j][1] & on and math.dist(p, ends[j][0]) < 0.02:
                link(i, j, 0.0)
        for c in tracks:  # an end anywhere on another track
            if c.kind == "track" and c.layers & on and to_line(p, *c.pts) <= c.r:
                for q in c.pts:
                    link(i, next(k for k, e in enumerate(ends) if e == (q, c.layers)), math.dist(p, q))
        for k, pad in ((len(ends), a), (len(ends) + 1, b)):
            if pad.layers & on and apart(Copper("", on, [p], 0.0, "point"), pad) == 0:
                link(i, k, 0.0)
    for c in tracks:
        if c.kind == "track":  # a track that runs through the pad without an end in it
            i, j = (next(k for k, e in enumerate(ends) if e == (q, c.layers)) for q in c.pts)
            link(i, j, math.dist(*c.pts))
    best, heap = {}, [(0.0, len(ends))]
    while heap:
        d, k = heapq.heappop(heap)
        if k in best:
            continue
        best[k] = d
        for j, step in near[k].items():
            heapq.heappush(heap, (d + step, j))
    return best.get(len(ends) + 1, math.inf)


def hull(points) -> list:
    """The points round the outside, in order."""
    out: list = []
    for line in (sorted(set(points)), sorted(set(points), reverse=True)):
        half: list = []
        for p in line:
            while len(half) > 1 and (half[-1][0] - half[-2][0]) * (p[1] - half[-2][1]) <= (half[-1][1] - half[-2][1]) * (p[0] - half[-2][0]):
                half.pop()
            half.append(p)
        out += half[:-1]
    return out


def area(pts) -> float:
    return abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]))) / 2


# ---- the layout list, one function an item: each returns what is wrong, by name ----------------------------------

def nets_wrong(b: Board) -> list[str]:
    """Each pad is on the net of the hand's list, no pad is missing, and what stays open is on nothing."""
    pads = {f"{c.ref}.{c.pad}": c.net for c in b.copper if c.kind == "pad"}
    off = lambda p: re.match(r"(J[1-7]|R2|R202)\.", p)  # noqa: E731  in the wall, on wires
    said = {p: n for n, pins in NETS.items() for p in pins if not off(p)}
    nets: dict[str, set[str]] = {}
    for p, n in pads.items():
        nets.setdefault(n, set()).add(p)
    nets = same_either_way({n: s for n, s in nets.items() if n and not n.startswith("unconnected")}, said)
    drawn = {p: n for n, s in nets.items() for p in s}
    out = [f"{p}: not on the board" for p in sorted(set(said) - set(drawn))] + [f"{p}: on a net, not in the list" for p in sorted(set(drawn) - set(said))]
    for n, pins in sorted(nets.items()):
        for other in sorted({said[p] for p in pins if p in said}):
            whole = {p for p in NETS[other] if not off(p)}
            out += [f"{p}: on {n}, belongs to {other}" for p in sorted(pins & whole) if len(pins & whole) * 2 < len(pins)]
            out += [f"{p}: cut from {other}" for p in sorted(whole - pins) if len(pins & whole) * 2 >= len(whole)]
    return out + [f"{p}: joined to {drawn[p]}, stays open" for p in sorted(OPEN) if p in drawn]


def open_wrong(b: Board) -> list[str]:
    """The copper of a net is one piece."""
    out = []
    for net in sorted({c.net for c in b.copper if c.net and not c.net.startswith("unconnected")}):
        items = [c for c in b.copper if c.net == net]
        pieces = sorted(groups(items), key=len, reverse=True)
        out += [f"{net}: cut off is {', '.join(sorted(items[k].name for k in g)[:3])}" for g in pieces[1:]]
    return out


def gap_wrong(b: Board, some: set[str], others: set[str], least: float, but=frozenset()) -> list[str]:
    """but: parts whose own pads may stand nearer to each other."""
    out = {}
    left, right = [c for c in b.copper if c.net in some], [c for c in b.copper if c.net in others]
    for p in left:
        for q in right:
            if p.layers & q.layers and (p.ref, q.ref) not in but and not far_apart(p, q, least):
                d = apart(p, q)
                key = p.net, q.net
                if d < least - 1e-3 and d < out.get(key, (9e9,))[0]:
                    out[key] = d, f"{p.net} to {q.net}: {d:.2f} mm, {p.name} and {q.name}"
    return [text for _, text in out.values()]


def plugs_wrong(b: Board) -> list[str]:
    near = {r: min(math.dist(p.at, q.at) for p in b.copper if p.ref == "J8" for q in b.copper if q.ref == r) for r in LAMP_PLUGS}
    return [f"J8 is {d:.0f} mm from {r}" for r, d in sorted(near.items()) if d < 60]


def points_wrong(b: Board) -> list[str]:
    p = lambda r: b.pad(r, "1")  # noqa: E731
    out = [f"TP1 is {d:.0f} mm from TP4" for d in [apart(p("TP1"), p("TP4"))] if d < 30]
    out += [f"{r} is {d:.1f} mm from {s}" for k, r in enumerate(CLIPS) for s in CLIPS[k + 1:] for d in [apart(p(r), p(s))] if d < 18]
    bare = [c for c in b.copper if c.kind == "pad" and c.net in FEED]
    out += [f"{r}, a loop, is {d:.1f} mm from {c.name}" for r in sorted(LOOPS) for c in bare for d in [apart(p(r), c)] if d < 10]
    out += [f"{r} is {apart(p(r), p(s)):.0f} mm from {s}, its ground" for r, s in (("TP4", "TP6"), ("TP5", "TP7")) if apart(p(r), p(s)) > 10]
    for r in ("TP34", "TP35"):  # on the LEDs' side; a screw's head is 6 mm wide
        out += [f"{r} is {d:.1f} mm from the screw at {h}" for h in sorted(HOLES) for d in [math.dist(p(r).at, b.parts[h][1:3]) - 3 - p(r).r] if d < 3]
        out += [f"{r} is {d:.1f} mm from the edge" for d in [min(p(r).at[0], p(r).at[1], b.size[0] - p(r).at[0], b.size[1] - p(r).at[1]) - p(r).r] if d < 3]
        out += [f"{r} is {d:.0f} mm from {c.name}" for c in bare for d in [apart(p(r), c)] if d < 30]
    return out


def legs_wrong(b: Board) -> list[str]:
    """The four parts on the wall: gaps between their pads, their order and pitch, and room at the edge."""
    out = [f"{r}: {d:.2f} mm between pads {i} and {i + 1}" for r in ON_WALL for i in (1, 2) for d in [apart(b.pad(r, str(i)), b.pad(r, str(i + 1)))] if d < WALL_GAP - 1e-3]
    # tab down, legs toward the board, seen from above: pin 1 is the left one. Mirrored, IN and ADJ change places
    out += [f"{r}: its pins do not run 1, 2, 3 from left to right" for r in ON_WALL if not b.pad(r, "1").at[0] < b.pad(r, "2").at[0] < b.pad(r, "3").at[0]]
    xs = [b.pad(r, "2").at[0] for r in ("Q201", "Q1", "U12", "U11")] + [b.pad("J8", "1").at[0]]
    if xs != sorted(xs):
        out.append("the row is not Q201, Q1, U12, U11, J8")
    out += [f"{x2 - x1:.1f} mm from tab to tab" for x1, x2 in zip(xs, xs[1:4]) if x2 - x1 < 19.1 - 1e-6]  # the pads under them are 19.05 mm wide
    for c in b.copper:
        if c.ref in ON_WALL and c.kind == "pad":
            out += [f"{c.name}: a hole of {c.drill} mm"] * (abs(c.drill - WALL_HOLE) > 1e-6) + [f"{c.name}: a pad of {c.size[0]} x {c.size[1]} mm"] * (c.size != WALL_PAD)
            out += [f"{c.name}: covered by {side}" for side in ("F.Mask", "B.Mask") if side not in c.mask]
    return out + [f"{r}: its legs are {y:.1f} mm from the edge" for r in ON_WALL for y in [b.pad(r, "2").at[1]] if y > 3.5]


def sense_wrong(b: Board) -> list[str]:
    """A sensing line leaves from the resistor's own pad and touches no copper that carries the ampere."""
    out = []
    ends = {(to, m or k) for _, _, to, m in SENSE for k in "12"}
    for r, n, to, m in SENSE:
        pad = b.pad(r, n)
        end = b.pad(to, m) if m else next(c for c in b.copper if c.ref == to and c.net == pad.net)
        if end.net != pad.net:
            out.append(f"{end.name} is not on {pad.net}")
            continue
        own = [c for c in b.copper if c.net == pad.net]
        heavy = [c for c in own if c.kind == "area" or c.wide >= 1.0 and c.kind == "track" or c.kind == "pad" and c is not pad and (c.ref, c.pad) not in ends and not c.ref.startswith("TP")]
        line = [c for c in own if c not in heavy]
        for group in groups(line):
            names = {line[k].name for k in group}
            if end.name in names:
                if pad.name not in names:
                    out.append(f"{end.name} is not led to {pad.name}")
                for k in group:
                    c = line[k]
                    if c is not pad and any(joined(c, h) for h in heavy if c.kind != "pad") and not joined(c, pad):
                        out.append(f"{end.name}: its line touches the ampere's copper at {c.at[0]:.1f}, {c.at[1]:.1f}")
    return out


def lengths_wrong(b: Board) -> list[str]:
    out = [f"{c} is {d:.1f} mm of track from {u}.{n}" for c, u, n in BYPASS for d in [way(b, next(p for p in b.copper if p.ref == c and p.net == b.pad(u, n).net), b.pad(u, n))] if d > 5]
    planes = lambda p: min((apart(p, v) for v in b.copper if v.kind == "via" and v.net == "LG"), default=99)  # noqa: E731
    out += [f"{p.name}: {planes(p):.1f} mm to a via to the ground" for c, u, _ in BYPASS for p in b.copper if p.ref in (c, u) and p.net == "LG" and planes(p) > 1.5]
    f = apart(b.pad("J8", "1"), b.pad("F1", "1"))
    out += [f"F1 is {f:.1f} mm from J8"] * (f > 5)
    for d in ("D2", "D5"):  # its middle is what lies between the trunk and the ground
        a, g = (next(c for c in b.copper if c.ref == d and c.net == n) for n in ("N1", "LG"))
        long = math.dist(a.at, g.at) + min(math.dist(g.at, v.at) for v in b.copper if v.kind == "via" and v.net == "LG")
        out += [f"{d}: {long:.1f} mm from the 24 V to the ground"] * (long > 20)
        far = b.pad("F1", "2") if b.pad("F1", "2").net == "N1" else b.pad("F1", "1")
        out += [f"{d} is {apart(a, far):.0f} mm from F1"] * (apart(a, far) > 20)
    for u in ("U11", "U12"):
        c, leg = b.pad("C1", "1"), b.pad(u, "3")
        out += [f"C1 is {math.dist(c.at, leg.at):.1f} mm from {u}'s leg"] * (math.dist(c.at, leg.at) > 12)
        out += [f"C1 to {u}: {way(b, c, leg):.1f} mm of track"] * (way(b, c, leg) > 18)  # with a leg of 11.9 mm: 30
        (mid,), can = b.bodies["C1"][0], 6.25 + 0.25  # 12.5 mm wide, at most 0.5 mm more
        room = min(math.dist(mid, q.at) for q in b.copper if q.ref == u and q.kind == "pad") - can - 1.2  # half a pad's length
        out += [f"C1's can is {room:.1f} mm from {u}'s pads"] * (room < 2)
    return out


def ampere_wrong(b: Board) -> list[str]:
    """1 A for good: over areas, vias in numbers, and tracks of 1.6 mm or more alone, the net's power pads are still one."""
    out = []
    for net, pads in AMPERE.items():
        names = pads.split()
        flat = [r for r in b.copper if r.net == net and r.kind != "track" or r.net == net and r.wide >= WIDE - 1e-6]
        flat = [c for c in flat if c.kind != "pad" or c.ref in {n.split(".")[0] for n in names}]
        sets = [{flat[k].ref for k in g if flat[k].ref} for g in groups(flat)]
        want = {n.split(".")[0] for n in names}
        if not any(want <= s for s in sets):
            out.append(f"{net}: no wide copper joins {' '.join(sorted(want))}")
    for c in b.copper:  # an area narrows nowhere below a track: its middle line is not followed, its size is
        if c.kind == "area" and c.net in set(AMPERE) and area(c.pts) < 8:
            out.append(f"{c.net}: an area of {area(c.pts):.0f} mm²")
    count = sum(c.kind == "via" and any(joined(c, a) for a in b.copper if a.kind == "area" and a.net == "VC") for c in b.copper if c.net == "VC")
    return out + [f"VC goes to the back through {count} vias"] * (count < 6)


def heat_wrong(b: Board) -> list[str]:
    """Copper that takes heat from D1, R19, R3 and R203: at least this many mm² on the pads, or vias into the planes."""
    out = []
    for ref, net, least in (("D1", "ND", 50), ("D1", "N1", 70), ("R19", "N2", 90), ("R19", "NL", 40)):
        pad = next(c for c in b.copper if c.ref == ref and c.net == net)
        got = max((area(a.pts) for a in b.copper if a.kind == "area" and a.net == net and joined(a, pad)), default=0)
        out += [f"{ref}: {got:.0f} mm² of {net}"] * (got < least)
    for ref in ("R3", "R203"):
        pad = next(c for c in b.copper if c.ref == ref and c.net == "LG")
        got = [a for a in b.copper if a.kind == "area" and a.net == "LG" and a.layers == {"F.Cu"} and joined(a, pad)]
        vias = sum(v.kind == "via" and any(joined(v, a) for a in got) for v in b.copper if v.net == "LG")
        out += [f"{ref}: {vias} vias to the planes"] * (vias < 4)
    for r in ("R21", "R22"):  # away from what gets hot
        out += [f"{r} is {d:.1f} mm from {h}" for h in ("R19", "D1", "R3", "R203") for d in [math.dist(b.parts[r][1:3], b.parts[h][1:3])] if d < 12]
    return out


def housing_wrong(b: Board) -> list[str]:
    h1, gnd = b.pad("H1", "1"), b.pad("J8", "3")
    out = [f"{p.name} is on {p.net}, not on LG" for p in (h1, gnd) if p.net != "LG"]
    for layer in ("F.Cu", "B.Cu"):
        straight = [c for c in b.copper if c.kind == "track" and c.layers == {layer} and c.wide >= 3 - 1e-6 and joined(c, h1) and joined(c, gnd)]
        out += [f"no track of 3 mm from H1 to J8's ground on {layer}"] * (not straight)
    for c in b.copper:
        if c.net == "LG" and c not in (h1, gnd) and not (c.kind == "track" and c.wide >= 3 - 1e-6) and not far_apart(c, h1, 0.5) and apart(c, h1) < 0.5:
            out.append(f"H1 is joined to {c.name} as well")
    out += [f"holes without copper: {sorted(r for r, *_ in b.bare)}"] * ({r for r, *_ in b.bare} != HOLES - {"H1"})
    for ref, x, y, _ in b.bare:
        spot = Copper("", frozenset(CU), [(x, y)], 0.0, "hole")
        out += [f"{ref}: {c.name} of {c.net} is {apart(c, spot):.1f} mm from its middle" for c in b.copper if not far_apart(c, spot, 4) and apart(c, spot) < 3.9]
    return out


def turned_wrong(b: Board) -> list[str]:
    """What is printed says pad 1 where pad 1 is: the closed end at a diode's cathode, the triangle at a chip's pin 1, the cross at a capacitor's plus."""
    out = []
    for ref, (_, x, y, _, front) in sorted(b.parts.items()):
        pads = {c.pad: c for c in b.copper if c.ref == ref}
        out += [f"{ref}: on the back"] * (not front)
        if re.fullmatch(r"D[12345]", ref):
            one_, two = pads["1"].at, pads["2"].at
            half = math.dist(one_, two) / 2
            u = (one_[0] - two[0]) / 2 / half, (one_[1] - two[1]) / 2 / half
            along = [[(p[0] - x) * u[0] + (p[1] - y) * u[1] for p in pts] for kind, pts in b.marks[ref] if kind == "fp_line"]
            closed = [sum(v) / len(v) for v in along if max(v) - min(v) < 0.05]
            out += [f"{ref}: the printed end is not at pad 1"] * (not closed or min(closed) < 0.5 * half)
        elif re.fullmatch(r"(U\d+|Q\d{1,3}|D\d+)", ref) and ref not in ON_WALL:
            tips = [pts for kind, pts in b.marks[ref] if kind == "fp_poly"]
            mid = [tuple(sum(p[k] for p in t) / len(t) for k in (0, 1)) for t in tips]
            near = [min(pads.values(), key=lambda c: apart(c, Copper("", c.layers, [m], 0, ""))).pad for m in mid]  # noqa: B023
            out += [f"{ref}: the printed triangle is at pad {' '.join(near) or 'none'}"] * (near != ["1"])
        elif ref in ("C1", "C2"):
            short_ = [pts for kind, pts in b.marks[ref] if kind == "fp_line" and 1 < math.dist(*pts) < 2]
            plus = [(p, q) for i, p in enumerate(short_) for q in short_[:i] if cross(*p, *q)]
            out += [f"{ref}: the printed cross is not at pad 1"] * (len(plus) != 1 or math.dist(plus[0][0][0], pads["1"].at) > math.dist(plus[0][0][0], pads["2"].at))
    return out


def print_wrong(b: Board) -> list[str]:
    """The texts of the list are there, large enough for the board house, and stand at what they speak of."""
    texts = [t for t in b.texts if t[5] == "F.SilkS"]
    said = [t[0] for t in texts]
    out = [f"not printed: {t}" for t in TEXTS if t not in said] + [f"{ref}: its name is not printed" for ref in sorted(b.parts) if not ref.startswith("FID") and ref not in [t[6] for t in texts]]
    out += [f"{t[0]}: {t[3]} mm high, lines of {t[4]} mm" for t in texts if t[3] < 0.8 - 1e-6 or t[4] < 0.15 - 1e-6]
    near = lambda text, ref: min([to_box(t[1:3], b.yards[ref]) for t in texts if t[0] == text], default=99)  # noqa: E731
    for ref, value in SHUNTS.items():
        other = {"3.3 OHM": "0.33 OHM", "0.33 OHM": "3.3 OHM"}[value]
        out += [f"{ref}: {value!r} is {near(value, ref):.1f} mm away"] * (near(value, ref) > 2)
        out += [f"{ref}: {other!r} stands beside it"] * (near(other, ref) < 8)
    out += [f"{ref}: its text is {near(t, ref):.1f} mm away" for ref, t in (("R19", TEXTS[4]), ("H1", TEXTS[0]), ("R90", TEXTS[1]), ("R290", TEXTS[2]), ("JP2", TEXTS[3])) if near(t, ref) > 8]
    out += [f"{ref}: 'TAB LIVE' is not beside it" for ref in ON_WALL if near("TAB LIVE", ref) > 6]
    out += [f"{ref}: {t!r} is not at it" for ref in ON_WALL for t in ("1", "TAB DOWN, TO WALL") if near(t, ref) > 1]
    for n in range(1, 7):
        out += [f"J1{n}: 'UNIT {n}' is not beside it"] * (near(f"UNIT {n}", f"J1{n}") > 3)
    for ref in [r for r in b.parts if r.startswith("TP")]:
        net = b.pad(ref, "1").net
        first = min((r for r in b.parts if r.startswith("TP")), key=lambda r: min(math.dist(t[1:3], b.parts[r][1:3]) if t[0] == net else 99 for t in texts) + 99 * (r != ref and b.pad(r, "1").net != net))
        out += [f"{ref}: {net} is not printed at it"] * (near(net, ref) > 2.5 or b.pad(first, "1").net != net)
    return out


def to_box(p, box) -> float:
    return math.hypot(max(box[0] - p[0], p[0] - box[2], 0), max(box[1] - p[1], p[1] - box[3], 0))


def overlap_wrong(b: Board) -> list[str]:
    """No two parts' courtyards meet."""
    refs = sorted(b.yards)

    def body(r) -> Copper:
        pts, rr = b.bodies[r]
        return Copper("", frozenset(CU), pts, rr - 0.01, "part")
    return [f"{r} and {s} overlap" for k, r in enumerate(refs) for s in refs[k + 1:] for p, q in [(b.yards[r], b.yards[s])] if p[0] < q[2] - 0.01 and q[0] < p[2] - 0.01 and p[1] < q[3] - 0.01 and q[1] < p[3] - 0.01 and apart(body(r), body(s)) <= 0]


def outline_wrong(b: Board) -> list[str]:
    return [f"the board is {b.size[0]:g} x {b.size[1]:g} mm"] * (b.size != SIZE)


def pads_wrong(b: Board) -> list[str]:
    """Each hole has the hand's size, each pad its openings: a hole on both sides, a flat pad on the front, with paste if a part is soldered to it."""
    out = []
    for c in b.copper:
        if c.kind != "pad":
            continue
        if not c.smd:
            out += [f"{c.name}: a hole of {c.drill} mm"] * (c.drill != HOLE.get(c.ref)) + [f"{c.name}: covered by {m}" for m in ("F.Mask", "B.Mask") if m not in c.mask]
        else:
            bare = c.ref.startswith(("TP", "FID"))
            out += [f"{c.name}: covered by F.Mask"] * ("F.Mask" not in c.mask) + [f"{c.name}: {'paste' if bare else 'no paste'} on it"] * (c.paste == bare and (c.ref, c.pad) != ("U4", "7"))  # U4's middle has its paste in two pieces of their own
    return out


def flaw_wrong(b: Board) -> list[str]:
    """What one flaw must not join (the circuit's section 8b): 1 mm where it takes a row's marks away, 0.9 mm where it lights a row past its driver or shorts half of limit 2.

    EN --Q7--Q9--Q8--Q10-- ON1 --R11-- REF: Q7 and Q8 refuse a missing mark, Q9 and Q10 a shorted one. A short that skips both of a kind counts."""
    net = lambda pin: b.pad(*pin.split(".")).net  # noqa: E731
    chains = [[net(p) for p in pins.split()] + [ref] for pins, ref in (("Q7.2 Q7.3 Q8.2 Q8.3 Q10.3", "REF"), ("Q207.2 Q207.3 Q208.2 Q208.3 Q210.3", "REF2"))]
    drives = FEED | {"EN", "V5", "V52", "T1", "T2", "P3", "N24"}
    ends = {n for c in chains for n in c[3:]}  # QC, ON and REF of both rows; the marks' line and its dividers carry volts, onto either row's end
    out = gap_wrong(b, {f"S{n}_4" for n in range(1, 7)} | {m + row for m in ("MT", "MIT", "MIR", "MHT", "MLT", "MHR", "MLR") for row in "12"}, ends, 1.0)
    for (en, qa, _, qc, on, ref), other in (chains, chains[::-1]):
        out += [f"{en}, {on}: not the ends of the marks' switches"] * ((en, on) not in (("EN", "ON1"), ("EN", "ON2")))
        out += gap_wrong(b, drives | set(other[1:]), {qc, on, ref}, 1.0, but={("R90", "R90"), ("R290", "R290")}) + gap_wrong(b, {qa}, {on, ref}, 1.0)
    pads = {(r, r) for r in ON_WALL}
    out += gap_wrong(b, {"LB11", "LB12", "LB21", "LB22", "LD1", "LD2"}, {"LG", "SRC1", "SRC2"}, 0.9, but=pads) + gap_wrong(b, {"VC"}, {"N3A", "N3B"}, 0.9, but=pads)
    return out + gap_wrong(b, drives, {"G1", "G2", "GO1", "GO2"}, 0.6)


def fiducials_wrong(b: Board) -> list[str]:
    """Three on the front, not in a line, each alone in the opening of its mask."""
    at = {r: p[1:3] for r, p in b.parts.items() if r.startswith("FID")}
    out = [f"{len(at)} fiducials"] * (len(at) != 3)
    if len(at) == 3:
        out += ["the fiducials stand in a line"] * (area(list(at.values())) < 1000)
    for r, p in at.items():
        spot = Copper("", frozenset({"F.Cu"}), [p], 1.0, "opening")
        out += [f"{r}: {c.name} is in its opening" for c in b.copper if c.ref != r and c.layers & spot.layers and not far_apart(c, spot, 0.2) and apart(c, spot) < 0.2]
    return out


CHECKS = [outline_wrong, pads_wrong, flaw_wrong, fiducials_wrong, nets_wrong, open_wrong, plugs_wrong, points_wrong, legs_wrong, sense_wrong, lengths_wrong, ampere_wrong, heat_wrong, housing_wrong, turned_wrong, print_wrong, overlap_wrong]


def separation_wrong(b: Board) -> list[str]:
    """3 mm between what comes before limit 2 and what comes behind it, on each layer; 0.88 mm between IN and OUT."""
    return gap_wrong(b, FEED, LEDS, 3.0) + gap_wrong(b, {"N2"}, {"N3A", "N3B"}, WALL_GAP)


CHECKS.append(separation_wrong)


# ---- the tests ---------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def text() -> str:
    return PCB.read_text()


@pytest.fixture(scope="module")
def board(text) -> Board:
    return read(text)


@pytest.mark.parametrize("check", CHECKS, ids=lambda f: f.__name__.removesuffix("_wrong"))
def test_the_layout_list(board, check):
    assert check(board) == []


def test_the_layers_are_as_the_readme_has_them(text, board):
    assert re.findall(r'\(layer "([^"]+\.Cu)" \(?\s*\(?type "copper"\)\s*\(thickness 0\.035\)', " ".join(text.split()).replace('" (type', '" (type')) == CU
    planes = [c for c in board.copper if c.kind == "area" and c.layers <= {"In1.Cu", "In2.Cu"}]
    assert {c.net for c in planes} == {"LG"} and all(sum(area(c.pts) for c in planes if c.layers == {n}) > 0.85 * 130 * 80 for n in ("In1.Cu", "In2.Cu"))
    assert not [c.name for c in board.copper if c.kind == "track" and c.layers & {"In1.Cu", "In2.Cu"}]


def test_the_file_names_no_computer_and_carries_no_makers_model(text):
    """Public repository: no path of a computer, and 3D models only by KiCad's own name for its library."""
    models = re.findall(r'\(model "([^"]+)"', text)
    assert models and all(m.startswith("${KICAD10_3DMODEL_DIR}/") for m in models)
    assert not re.search(r"/(Users|home)/", text)


# ---- the proof that each check can fail --------------------------------------------------------------------------

def moved(text: str, ref: str, dx: float, dy: float) -> str:
    """The board with one part pushed aside, its tracks left where they were."""
    start = text.index("\t(footprint", text.rindex("\n\t)", 0, text.index(f'(property "Reference" "{ref}"')))
    m = re.compile(r"\n\t\t\(at ([\d.-]+) ([\d.-]+)").search(text, start)
    return text[:m.start()] + f"\n\t\t(at {float(m[1]) + dx} {float(m[2]) + dy}" + text[m.end():]


def turned(b: Board, ref: str) -> Board:
    """The part's pads 1 and 2 change places, as when it is set the wrong way round; the print stays."""
    swap = {"1": "2", "2": "1"}
    return Board([Copper(**{**c.__dict__, "pad": swap.get(c.pad, c.pad)}) if c.ref == ref else c for c in b.copper], b.parts, b.marks, b.yards, b.holes, b.texts, b.size, b.bare, b.bodies)


def plus(b: Board, *more, less=lambda c: False) -> Board:
    return Board([c for c in b.copper if not less(c)] + list(more), b.parts, b.marks, b.yards, b.holes, b.texts, b.size, b.bare, b.bodies)


def track(net, layer, w, a, b_) -> Copper:
    return Copper(net, frozenset([layer]), [a, b_], w / 2, "track", at=a, wide=w)


PUSHED = [
    ("TP4", 0, -16, points_wrong, "TP4 is"), ("TP1", -22, 24, points_wrong, "TP1 is"), ("TP10", 40, 0, points_wrong, "TP10, a loop, is"), ("TP35", -10, 0, points_wrong, "TP35 is"),
    ("J8", -70, 0, plugs_wrong, "J8 is"), ("C12", 9, 0, lengths_wrong, "C12 is"), ("C1", -9, 0, lengths_wrong, "C1 is"), ("C1", 0, -4, lengths_wrong, "C1's can is"), ("FID2", -11.4, -2.5, fiducials_wrong, "FID2:"), ("F1", 0, 9, lengths_wrong, "F1 is"), ("U11", -3, 0, legs_wrong, "16.2 mm"),
    ("R13", 0, 12, open_wrong, "SRC1: cut off is"), ("U4", 5, 0, overlap_wrong, "overlap"), ("R90", -20, 0, print_wrong, "R90: its text"), ("R3", 12, 0, print_wrong, "R3: '0.33 OHM'"), ("TP2", 0, 9, print_wrong, "TP2: N3A"),
    ("R21", 0, 6, sense_wrong, "TP2.1 is not led to R21.1"), ("D1", -5, 6, ampere_wrong, "ND: no wide copper joins"), ("R19", 0, 20, heat_wrong, "R19: 0 mm² of N2")]


@pytest.mark.parametrize("ref, dx, dy, check, says", PUSHED, ids=[f"{p[0]}-{p[3].__name__}-{k}" for k, p in enumerate(PUSHED)])
def test_a_part_that_is_moved_is_named(text, ref, dx, dy, check, says):
    wrong = check(read(moved(text, ref, dx, dy)))
    assert [w for w in wrong if says in w], wrong


def beside(b: Board, net: str, gap: float, of: str) -> Copper:
    """A short track of one net beside a track or a pad of another, where nothing else is near."""
    clear = lambda new: not any(c.layers & new.layers and not far_apart(c, new, 1) and apart(c, new) < (gap - 1e-3 if c.net == of else 0.25) for c in b.copper)  # noqa: E731
    for t in sorted((c for c in b.copper if c.net == of and c.kind == "track"), key=lambda c: -math.dist(*c.pts)):
        (x1, y1), (x2, y2) = t.pts
        n = math.dist(*t.pts)
        u, away = ((x2 - x1) / n, (y2 - y1) / n), t.r + 0.125 + gap
        for side in (1, -1):
            for k in range(1, int(n) - 1):
                p = x1 + u[0] * k - u[1] * away * side, y1 + u[1] * k + u[0] * away * side
                new = track(net, next(iter(t.layers)), 0.25, p, (p[0] + u[0] * 0.5, p[1] + u[1] * 0.5))
                if clear(new):
                    return new
    for c in (c for c in b.copper if c.net == of and c.kind == "pad"):  # a net of short tracks: beside one of its pads
        for k in range(48):
            u = math.cos(k * math.pi / 24), math.sin(k * math.pi / 24)
            at = lambda d: track(net, min(c.layers & {"F.Cu", "B.Cu"}), 0.25, (c.at[0] + u[0] * d - u[1] * 0.05, c.at[1] + u[1] * d + u[0] * 0.05), (c.at[0] + u[0] * d + u[1] * 0.05, c.at[1] + u[1] * d - u[0] * 0.05))  # noqa: E731,B023
            low, high = 0.0, 5.0
            for _ in range(30):
                mid = (low + high) / 2
                low, high = (mid, high) if apart(c, at(mid)) < gap else (low, mid)
            new = at(high)
            if clear(new):
                return new
    raise AssertionError(f"no room beside {of}")


# net, how near, to which net, and the rule of lamp-driver.kicad_dru that has to say so
FLAWS = [
    ("ON1", 0.8, "EN", "a level's sources apart from row 1's end"), ("ON2", 0.8, "EN", "a level's sources apart from row 2's end"), ("REF", 0.8, "V5", "a level's sources apart from row 1's end"),
    ("T1", 0.8, "ON1", "a level's sources apart from row 1's end"), ("Net-(Q10-S)", 0.8, "EN", "a level's sources apart from row 1's end"), ("Net-(Q208-D)", 0.8, "V5", "a level's sources apart from row 2's end"),
    ("Net-(Q7-D)", 0.8, "ON1", "row 1's first switch apart from its end"), ("Net-(Q207-D)", 0.8, "ON2", "row 2's first switch apart from its end"),
    ("Net-(Q8-S)", 0.8, "ON2", "row 1 apart from row 2's end"), ("Net-(Q208-S)", 0.8, "ON1", "row 2 apart from row 1's end"),
    ("G1", 0.4, "EN", "a level's sources apart from the gates"), ("SRC1", 0.7, "LD2", "the LEDs' lower ends apart from ground"), ("N3B", 0.7, "VC", "the store apart from the regulators' outputs"),
    *[(net, 0.8, of, "the marks' line apart from both rows' ends") for net, of in (*[(f"S{n}_4", ref) for n in range(1, 7) for ref in ("REF", "REF2")], ("S3_4", "ON2"), ("S4_4", "ON1"), ("S1_4", "Net-(Q10-S)"), ("MT1", "REF2"), ("MIR2", "ON1"), ("MHT1", "ON1"), ("MLR2", "Net-(Q208-D)"))]]


@pytest.mark.parametrize("net, gap, of, rule", FLAWS, ids=[f"{f[0]}-{f[2]}" for f in FLAWS])
def test_a_track_where_a_flaw_would_bypass_the_marks_is_named(board, net, gap, of, rule):
    wrong = flaw_wrong(plus(board, beside(board, net, gap, of)))
    assert [w for w in wrong if net in w and of in w and f"{gap:.2f} mm" in w], wrong


@needs_kicad
def test_kicads_rules_name_each_of_these_flaws(copy, text, board):
    """All of them in one copy of the board: KiCad has to name each pair by the rule that was written for it."""
    full = {short(n): n for n in re.findall(r'\(net "([^"]+)"\)', text)}
    edge = next(r for r in every(sexpr(text), "gr_rect") if one(r, "layer") == "Edge.Cuts")
    x0, y0 = num(edge, "start")
    lines, now = "", board
    for net, gap, of, _ in FLAWS:
        t = beside(now, net, gap, of)
        now = plus(now, t)  # the next one stands clear of it
        (a, b), (c, d) = t.pts
        lines += f'\t(segment\n\t\t(start {a + x0:.4f} {b + y0:.4f})\n\t\t(end {c + x0:.4f} {d + y0:.4f})\n\t\t(width 0.25)\n\t\t(layer "{next(iter(t.layers))}")\n\t\t(net "{full[net]}")\n\t)\n'
    k = text.index("\t(segment")
    (copy / PCB.name).write_text(text[:k] + lines + text[k:])
    drc(copy)
    found = [(v["description"], " ".join(i["description"] for i in v["items"])) for v in json.loads((copy / "drc.json").read_text())["violations"]]
    silent = [(net, of) for net, _, of, rule in FLAWS if not any(f"'{rule}'" in said and full[net] in ends and full[of] in ends for said, ends in found)]
    assert silent == []


def test_the_marks_line_straight_past_tp33_is_named(board):
    """Where it ran until the layout's second review: 0.28 mm from REF2's loop."""
    wrong = flaw_wrong(plus(board, track("S3_4", "B.Cu", 0.25, (33.7, 25.8), (33.7, 33.0))))
    assert wrong == ["S3_4 to REF2: 0.28 mm, a track at 33.7, 25.8 and TP33.1"]


def test_every_name_the_rules_speak_of_is_on_the_board(text):
    """A net that was renamed in the drawing would silence its rule without a word."""
    names = set(re.findall(r'\(net "([^"]+)"\)', text))
    rules = (BOARD / "lamp-driver.kicad_dru").read_text()
    gone = lambda said: sorted(n for n in set(re.findall(r"NetName == '([^']+)'", said)) if not any(m == n or n.startswith("*/") and m.endswith(n[1:]) for m in names))  # noqa: E731
    assert rules.count("NetName == ") > 60 and gone(rules) == []
    assert gone(rules.replace("Net-(Q10-S)", "Net-(Q10-X)")) == ["Net-(Q10-X)"]
    refs = set(re.findall(r"(?:memberOfFootprint\(|Reference == )'([^']+)'", rules))
    assert refs and refs <= set(re.findall(r'"Reference" "([^"]+)"', text))


@pytest.mark.parametrize("old, new, says", [("(drill 1.25)", "(drill 0.6)", "a hole of 0.6 mm"), ("(size 1.65 2.4)", "(size 1.65 1.4)", "a pad of 1.65 x 1.4 mm"), ('"*.Mask"', "", "covered by F.Mask")])
def test_a_changed_hole_pad_or_mask_on_the_wall_is_named(text, old, new, says):
    a = text.rindex("\t(footprint", 0, text.index('(property "Reference" "U11"'))
    b = text.index("\n\t)", a)
    part = text[a:b]
    assert part.count(old) == 3
    assert [w[:5] for w in legs_wrong(read(text[:a] + part.replace(old, new) + text[b:])) if says in w] == ["U11.1", "U11.2", "U11.3"]


def part_of(text: str, ref: str) -> tuple[int, int]:
    a = text.rindex("\t(footprint", 0, text.index(f'(property "Reference" "{ref}"'))
    return a, text.index("\n\t)", a)


# part, what stands in the file, what a fault makes of it, and what the layout list says
SPOILED = [("C1", "(drill 1.2)", "(drill 0.7)", "C1.1: a hole of 0.7 mm"), ("R21", '"F.Mask" ', "", "R21.1: covered by F.Mask"), ("R21", ' "F.Paste"', "", "R21.1: no paste on it"), ("J11", '"*.Mask"', "", "J11.1: covered by F.Mask"), ("R21", "(size ", "(size 1", "")]


@pytest.mark.parametrize("ref, old, new, says", SPOILED, ids=[f"{s[0]}-{k}" for k, s in enumerate(SPOILED)])
def test_a_spoiled_hole_or_opening_is_named(text, ref, old, new, says):
    a, z = part_of(text, ref)
    assert old in text[a:z]
    other = text[:a] + text[a:z].replace(old, new) + text[z:]
    if says:
        assert says in pads_wrong(read(other))
    if KICAD:
        assert {w.split(":")[0] for w in library_wrong(other)} == {ref}


def library_wrong(text: str) -> list[str]:
    """Each footprint on the board against its library's: place, turn, shape, size, hole and layers of every pad, and any margin of mask or paste."""
    root = Path(KICAD).resolve().parents[1] / "SharedSupport/footprints"
    root = root if root.is_dir() else Path("/usr/share/kicad/footprints")
    if not root.is_dir():
        pytest.skip("KiCad's footprints are not installed")
    margins = ("solder_mask_margin", "solder_paste_margin", "solder_paste_margin_ratio", "solder_paste_ratio")

    def pads(fp, turn: float) -> list:
        out = [repr((k, num(fp, k))) for k in margins if every(fp, k)]
        for p in every(fp, "pad"):
            x, y, *own = num(p, "at")
            out.append(repr((p[1:4], round(x, 4), round(y, 4), round(((own or [0.0])[0] - turn) % 360, 3) % 360, [num(p, k) for k in ("size", "drill", "roundrect_rratio", *margins) if every(p, k)], sorted(every(p, "layers")[0][1:]))))
        return sorted(out)
    out = []
    for fp in every(sexpr(text), "footprint"):
        lib, name = fp[1].split(":")
        ref = next(p[2] for p in every(fp, "property") if p[1] == "Reference")
        said = pads(sexpr(((BOARD if lib == "lamp-driver" else root) / f"{lib}.pretty/{name}.kicad_mod").read_text()), 0.0)
        here = pads(fp, (num(fp, "at") + [0.0])[2])
        out += [f"{ref}: on the board {a}, in the library {b}" for a, b in zip(here, said) if a != b] + [f"{ref}: {len(here)} pads, in the library {len(said)}"] * (len(here) != len(said))
    return out


@needs_kicad
def test_every_footprint_is_its_librarys(text):
    assert library_wrong(text) == []


def test_a_board_of_another_size_is_named(board):
    assert outline_wrong(Board(**{**board.__dict__, "size": (120.0, 80.0)})) == ["the board is 120 x 80 mm"]


def test_another_outline_is_refused(text):
    assert outline_wrong(read(re.sub(r"(\(gr_rect\s+\(start [\d.]+ [\d.]+\)\s+\(end )190 ", r"\g<1>180 ", text)))
    with pytest.raises(AssertionError, match="outline"):
        read(text.replace("\t(gr_rect", '\t(gr_line\n\t\t(start 60 130)\n\t\t(end 190 130)\n\t\t(layer "Edge.Cuts")\n\t)\n\t(gr_rect', 1))


def test_a_track_too_near_is_named(board):
    vc = next(c for c in board.copper if c.net == "VC" and c.kind == "area")
    x, y = max(vc.pts)
    wrong = separation_wrong(plus(board, track("N2", "F.Cu", 0.4, (x + 1.5, y), (x + 1.5, y + 2))))
    assert len(wrong) == 1 and wrong[0].startswith("N2 to VC: 1.")
    assert separation_wrong(plus(board, track("N2", "In1.Cu", 0.4, (x + 1.5, y), (x + 1.5, y + 2)))) == []  # another layer: nothing of VC is there


def test_a_line_that_senses_elsewhere_is_named(board):
    """TP2 joined to the regulator's area as well: it would read the copper's drop too."""
    (x, y), (u, v) = board.pad("TP2", "1").at, board.pad("U11", "2").at
    round_ = [(x, y), (96, y), (96, v + 3), (u, v + 3)]
    assert any("TP2.1: its line touches" in w for w in sense_wrong(plus(board, *[track("N3A", "F.Cu", 0.4, a, b) for a, b in zip(round_, round_[1:])])))


def test_what_carries_the_ampere_is_named_when_thin(board):
    thin = [Copper(**{**c.__dict__, "wide": 0.8, "r": 0.4}) if c.kind == "track" and c.net == "LA1" else c for c in board.copper]
    assert ampere_wrong(Board(thin, board.parts, board.marks, board.yards, board.holes, board.texts, board.size, board.bare, board.bodies)) == ["LA1: no wide copper joins J11 J9"]


def test_the_housings_joint_is_named(board):
    h1, h3 = board.pad("H1", "1").at, board.parts["H3"][1:3]
    assert any("H1 is joined to" in w for w in housing_wrong(plus(board, track("LG", "F.Cu", 0.4, h1, (h1[0], h1[1] + 8)))))
    assert any(w.startswith("H3:") for w in housing_wrong(plus(board, track("V5", "B.Cu", 0.3, (h3[0] + 3, h3[1]), (h3[0] + 9, h3[1])))))
    assert housing_wrong(plus(board, less=lambda c: c.kind == "track" and c.net == "LG" and c.wide > 2 and "B.Cu" in c.layers)) == ["no track of 3 mm from H1 to J8's ground on B.Cu"]


@pytest.mark.parametrize("ref", ["D1", "D2", "D4", "C1", "C2", "U2", "U4", "U210", "Q7", "D208"])
def test_a_part_the_wrong_way_round_is_named(board, ref):
    assert [w for w in turned_wrong(turned(board, ref)) if w.startswith(ref + ":")]


def test_a_mirrored_regulator_is_named(board):
    swap = {"1": "3", "3": "1"}
    wrong = legs_wrong(plus(board, *[Copper(**{**c.__dict__, "pad": swap[c.pad]}) for c in board.copper if c.ref == "U11" and c.pad in swap], less=lambda c: c.ref == "U11" and c.pad in swap))
    assert wrong == ["U11: its pins do not run 1, 2, 3 from left to right"]


def test_swapped_nets_a_lost_text_and_a_cut_track_are_named(text, board):
    assert any("U12.3" in w for w in nets_wrong(plus(board, Copper(**{**board.pad("U12", "3").__dict__, "net": "VC"}), less=lambda c: c.name == "U12.3")))
    assert "not printed: HOUSING TO LG, THIS SCREW ONLY" in print_wrong(read(text.replace("THIS SCREW ONLY", "ANY SCREW")))
    assert any("R21: '3.3 OHM'" in w for w in print_wrong(read(text.replace('"3.3 OHM"', '"0.33 OHM"'))))
    gone = next(c for c in board.copper if c.kind == "track" and c.net == "TRIG" or c.kind == "track" and c.net == "REF")
    assert open_wrong(plus(board, less=lambda c: c is gone))


# ---- KiCad's own check, and the print's ink ----------------------------------------------------------------------

EXPECTED = [*[("lib_footprint_issues", r) for r in ("FID1", "FID2", "FID3")],  # not in the drawing, so its table of libraries has not theirs
            *[("missing_footprint", r) for r in ("J1", "J2", "J3", "J4", "J5", "J6", "J7", "R2", "R202")]]  # in the housing's wall, on wires


def drc(folder: Path) -> list[tuple[str, str]]:
    out = folder / "drc.json"
    done = subprocess.run([KICAD, "pcb", "drc", "--schematic-parity", "--severity-all", "--all-track-errors", "--format", "json", "-o", str(out), str(folder / PCB.name)], capture_output=True, text=True, timeout=300)
    assert done.returncode == 0, done.stdout + done.stderr
    found = json.loads(out.read_text())
    return sorted((v["type"], " ".join(re.findall(r"(?:Footprint|footprint) ([A-Z]+\d+)", " ".join([v["description"], *[i["description"] for i in v["items"]]])))) for k in ("violations", "unconnected_items", "schematic_parity") for v in found[k])


@pytest.fixture
def copy(tmp_path) -> Path:
    for f in BOARD.iterdir():
        if f.suffix.startswith(".kicad_") or f.name.endswith("lib-table") or f.is_dir() and f.suffix == ".pretty":
            (shutil.copytree if f.is_dir() else shutil.copy)(f, tmp_path / f.name)
    return tmp_path


@needs_kicad
def test_kicads_rule_check_finds_only_what_is_explained(copy):
    assert drc(copy) == sorted(EXPECTED)


@needs_kicad
def test_kicads_rules_name_a_moved_part(copy, text):
    """The rules in lamp-driver.kicad_dru are read and bite: TP1 (N2) pushed toward TP4 and the store's copper."""
    (copy / PCB.name).write_text(moved(text, "TP1", -22, 24))
    kinds = {k for k, _ in drc(copy)} - {k for k, _ in EXPECTED}
    assert "clearance" in kinds
    rules = json.loads((copy / "drc.json").read_text())["violations"]
    said = " ".join(v["description"] for v in rules)
    assert "FEED apart from LEDS" in said or "TP1 far from TP4" in said, said


@needs_kicad
def test_the_print_covers_no_pad_and_no_other_text(tmp_path, board):
    """The ink itself, from KiCad's plot: each text's strokes against the pads, the other texts and the edge."""
    out = tmp_path / "print.svg"
    subprocess.run([KICAD, "pcb", "export", "svg", "--mode-single", "--page-size-mode", "2", "--exclude-drawing-sheet", "--layers", "F.SilkS", "-o", str(out), str(PCB)], check=True, capture_output=True, timeout=120)
    inks = []
    for name, body in re.findall(r'<g class="stroked-text"><desc>(.*?)</desc>(.*?)</g>', out.read_text(), re.S):
        lines = [[tuple(map(float, p)) for p in re.findall(r"[ML]?([\d.-]+) ([\d.-]+)", d)] for d in re.findall(r'<path d="([^"]+)"', body)]
        inks.append((name, [Copper("", frozenset(CU), [a, b], 0.075, "track") for pts in lines for a, b in zip(pts, pts[1:])]))
    assert len(inks) > 200
    wrong = ink_wrong(inks, board)
    assert wrong == []
    pad = board.pad("U2", "1").at
    assert ink_wrong([("X", [Copper("", frozenset(CU), [pad, (pad[0] + 1, pad[1])], 0.075, "track")])], board) == ["X covers U2.1"]


def ink_wrong(inks, b: Board) -> list[str]:
    out, pads = [], [c for c in b.copper if c.kind == "pad" and "F.Cu" in c.layers]
    boxes = [(min(c.box()[0] for c in s), min(c.box()[1] for c in s), max(c.box()[2] for c in s), max(c.box()[3] for c in s)) for _, s in inks]
    for k, (name, strokes) in enumerate(inks):
        x = boxes[k]
        out += [f"{name} is cut by the edge"] * (x[0] < 0.2 or x[1] < 0.2 or x[2] > b.size[0] - 0.2 or x[3] > b.size[1] - 0.2)
        for p in pads:
            q = p.box()
            if x[0] < q[2] and q[0] < x[2] and x[1] < q[3] and q[1] < x[3] and any(apart(s, p) <= 0 for s in strokes):
                out.append(f"{name} covers {p.name}")
        for j in range(k):
            q = boxes[j]
            if x[0] < q[2] and q[0] < x[2] and x[1] < q[3] and q[1] < x[3]:
                out.append(f"{name} and {inks[j][0]} overlap")
    return out


# ---- the files for the board house and for the lab ---------------------------------------------------------------

BY_THE_LAB = {"U11", "U12", "Q1", "Q201", "C1", "J7", "J1", "J2", "J3", "R2", "R202"}
ROW2_LAB = {"J4", "J5", "J6"}
VARIANTS = {"default": (False, set()), "marks": (True, set()), "row2": (False, ROW2_LAB), "both": (True, ROW2_LAB)}  # marks fitted, the lab's more
MARKS = {"U7", "U8", "Q7", "Q8", "Q9", "Q10"}
MARKS2 = {"U207", "U208", "Q207", "Q208", "Q209", "Q210"}
DRILLS = {"PTH": {0.3: None, 0.95: 24, 1.0: None, 1.2: None, 1.25: 12, 3.2: 1}, "NPTH": {3.2: 3}}  # mm, and how many where the hand has counted
GERBERS = {"F_Cu.gtl", "In1_Cu.g1", "In2_Cu.g2", "B_Cu.gbl", "F_Mask.gts", "B_Mask.gbs", "F_Paste.gtp", "B_Paste.gbp", "F_Silkscreen.gto", "B_Silkscreen.gbo", "Edge_Cuts.gm1", "PTH.drl", "NPTH.drl", "job.gbrjob", "PTH-drl_map.pdf", "NPTH-drl_map.pdf"}


def rows(path: Path) -> list[dict]:
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def lists_wrong(out: Path, b: Board) -> list[str]:
    """Per variant: what the house fits has a place and is not the lab's; R90 and R290 never beside marks; and the note says what a list cannot."""
    wrong = []
    for v, (marks, more) in VARIANTS.items():
        file = lambda kind, v=v: out / f"{v}-NOT-FINAL-{kind}"  # noqa: E731
        house, lab = ([r for row in rows(file(f"{who}-parts.csv")) for r in row["refs"].split()] for who in ("house", "lab"))
        places = {r["ref"]: r for r in rows(file("house-positions.csv"))}
        wrong += [f"{v}: {r} is listed twice" for r in sorted({r for r in house + lab if (house + lab).count(r) > 1})]
        wrong += [f"{v}: {r} is the lab's" for r in sorted((set(house) | set(places)) & (BY_THE_LAB | ROW2_LAB))]
        wrong += [f"{v}: the lab's list: {r}" for r in sorted(set(lab) ^ (BY_THE_LAB | more))]
        wrong += [f"{v}: {r}: in the parts or in the positions alone" for r in sorted(set(house) ^ set(places))]
        fitted = set(house)
        wrong += [f"{v}: {r} with marks" for r in ("R90", "R290") if r in fitted and fitted & (MARKS | MARKS2)]
        wrong += [f"{v}: {r} is missing" for r in ("R90", "R290") if r not in fitted and not marks]
        wrong += [f"{v}: {r}: a mark's part" for r in sorted(MARKS if marks and not MARKS <= fitted else fitted & (MARKS | MARKS2) if not marks else [])]
        for r, p in places.items():
            _, x, y, turn, front = b.parts[r]
            if math.dist((float(p["x mm"]), float(p["y mm"])), (x, b.size[1] - y)) > 0.01 or (float(p["turn"]) - turn) % 360 > 0.01 or (p["side"] == "top") != front:
                wrong.append(f"{v}: {r}: another place than on the board")
        note = file("assembly.txt").read_text()
        said = set(re.search(r"DO NOT FIT, the lab does it: (.*)\.", note)[1].split(", "))
        wrong += [f"{v}: the note's DO NOT FIT"] * (said != BY_THE_LAB | more)
        empty = set(re.search(r"stay empty: (.*)\.", note)[1].split(", "))
        off = {r for r in b.parts if not r.startswith("FID")} - fitted - said - {r for r in b.parts if r in HOLES or r.startswith("TP") and not b.pad(r, "1").drill}
        wrong += [f"{v}: the note's empty pads: {r}" for r in sorted(empty ^ off)]
        wrong += [f"{v}: the note lacks {t!r}" for t in ("R19: BODY 5 mm OR MORE ABOVE THE BOARD", "C1 LAST", "TAB DOWN, TO THE WALL", "Sleeves on the IN legs", "BEFORE THE FIRST POWER", "3.3 ohm each", "NOT FINAL") if t not in note]
    return wrong


def drills(path: Path) -> dict[float, int]:
    """Size: how many holes."""
    text, size, out, now = path.read_text(), {}, {}, None
    for line in text.splitlines():
        if m := re.fullmatch(r"(T\d+)C([\d.]+)", line):
            size[m[1]] = float(m[2])
        elif line in size:
            now = size[line]
        elif line.startswith("X"):
            out[now] = out.get(now, 0) + 1
    return out


def bare_board_wrong(out: Path, b: Board) -> list[str]:
    folder = out / "gerbers"
    there = {f.name.removeprefix("lamp-driver-") for f in folder.iterdir()}
    wrong = [f"{n}: missing, or not expected" for n in sorted(there ^ GERBERS)]
    with zipfile.ZipFile(out / "lamp-driver-NOT-FINAL-gerbers.zip") as z:
        wrong += ["the zip holds something else"] * ({n.removeprefix("lamp-driver-") for n in z.namelist()} != there)
    bare = {(round(x, 3), round(y, 3)) for _, x, y, _ in b.bare}
    for kind, want in DRILLS.items():
        if f"{kind}.drl" not in there:
            continue
        got = drills(folder / f"lamp-driver-{kind}.drl")
        mine: dict[float, int] = {}
        for x, y, d, _ in b.holes:
            if ((round(x, 3), round(y, 3)) in bare) == (kind == "NPTH"):
                mine[d] = mine.get(d, 0) + 1
        wrong += [f"{kind}: {n} holes of {d} mm" for d, n in sorted(got.items()) if d not in want or want[d] not in (None, n) or mine.get(d) != n]
        wrong += [f"{kind}: no holes of {d} mm" for d in sorted(set(want) - set(got))]
    for name in GERBERS & there:
        if name.startswith(("F_", "In", "Edge")) and "Silk" not in name or name in ("B_Cu.gbl", "B_Mask.gbs"):
            wrong += [f"{name}: empty"] * (not re.search(r"^X-?\d+Y-?\d+D0[123]\*", (folder / f"lamp-driver-{name}").read_text(), re.M))
    return wrong


@pytest.fixture(scope="module")
def made(tmp_path_factory) -> Path:
    """What fabricate.py writes, without its pictures and 3D models."""
    spec = importlib.util.spec_from_file_location("lamp_fabricate", BOARD / "fabricate.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    out = tmp_path_factory.mktemp("fabrication")
    module.bare_board(out)
    module.lists(out)
    return out


@needs_kicad
def test_the_files_for_the_board_house(made, board):
    assert bare_board_wrong(made, board) == []


@needs_kicad
def test_the_lists_for_the_house_and_for_the_lab(made, board):
    assert lists_wrong(made, board) == []


@needs_kicad
def test_a_wrong_file_is_named(made, board, tmp_path):
    out = tmp_path / "made"
    shutil.copytree(made, out)
    (out / "gerbers/lamp-driver-In2_Cu.g2").unlink()
    f = out / "gerbers/lamp-driver-PTH.drl"
    f.write_text(f.read_text().replace("C1.250", "C0.600"))
    assert bare_board_wrong(out, board) == ["In2_Cu.g2: missing, or not expected", "the zip holds something else", "PTH: 12 holes of 0.6 mm", "PTH: no holes of 1.25 mm"]

    def change(name, old, new):
        f = out / name
        assert old in f.read_text()
        f.write_text(f.read_text().replace(old, new, 1))
    change("marks-NOT-FINAL-house-parts.csv", " Q8 ", " Q8 R90 ")
    change("default-NOT-FINAL-house-positions.csv", "\nR19,", "\nU11,0,0,1,1,0,top\nR19,")
    change("row2-NOT-FINAL-house-positions.csv", ",top", ",bottom")
    change("both-NOT-FINAL-assembly.txt", "R19: BODY 5 mm OR MORE", "R19: BODY")
    wrong = lists_wrong(out, board)
    for want in ("marks: R90 with marks", "marks: R90: in the parts or in the positions alone", "default: U11 is the lab's", "both: the note lacks 'R19: BODY 5 mm OR MORE ABOVE THE BOARD'"):
        assert want in wrong, wrong
    assert any(w.startswith("row2: ") and w.endswith("another place than on the board") for w in wrong)
