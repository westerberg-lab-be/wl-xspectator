"""The text printed on the lamp's board: what the first page of the drawing asks for, each part's name, each test point's net.

A text goes to the first free place of a list: on no pad, no other text, no other part, whole on the board. One that finds none is told."""

import math

import pcbnew

from places import DATE, H, PLACE, REV, W

mm, um = pcbnew.FromMM, pcbnew.ToMM
SMALL, NORMAL, LARGE = (0.8, 0.15), (1.0, 0.15), (1.4, 0.2)

ONLY = "{}: NO MARKS ONLY.\nMARKS: TAKE OUT"
TEXTS = [  # text, middle x, y, size, turn, and the part on whose own place it may stand
    ("HOUSING TO LG,\nTHIS SCREW ONLY", 114.4, 3.2, NORMAL, 0),
    ("TAB LIVE", 40.0, 6.5, NORMAL, 0), ("TAB LIVE", 60.0, 6.5, NORMAL, 0), ("TAB LIVE", 73.2, 2.6, NORMAL, 0), ("TAB LIVE", 106.9, 6.4, NORMAL, 0),
    ("3.3 OHM", 103.35, 12.0, NORMAL, 90), ("3.3 OHM", 77.2, 11.0, NORMAL, 90), ("0.33 OHM", 68.5, 13.2, NORMAL, 90), ("0.33 OHM", 48.5, 13.2, NORMAL, 90),
    ("1-2 ROW 2 ON\n2-3 ROW 2 OFF", 44.6, 40.6, NORMAL, 0), ("1", 49.1, 31.0, NORMAL, 0), ("3", 49.1, 36.1, NORMAL, 0),
    (ONLY.format("R90"), 99.2, 59.4, NORMAL, 0), (ONLY.format("R290"), 99.2, 76.8, NORMAL, 0),
    ("ROW 1 MARKS FITTED [ ]", 79.0, 45.2, NORMAL, 0), ("ROW 2 MARKS FITTED [ ]", 79.0, 62.7, NORMAL, 0),
    ("+24 V", 126.2, 28.5, NORMAL, 0), ("LG", 121.5, 12.1, NORMAL, 0),
    (f"BEHAVIOR LAMP DRIVER\nREV {REV}  {DATE}\nNOT FINAL", 11.8, 64.0, NORMAL, 0), ("WELFARE:\nREAD THE README", 16.0, 72.2, SMALL, 0), ("LIVE: TABS, LOOPS.\nC2 STAYS CHARGED", 16.0, 76.2, SMALL, 0),
    ("BODY 5 mm OR MORE\nABOVE THE BOARD", 114.0, 24.0, NORMAL, 90, "R19"),  # under the part: read before it is fitted
    ("24 V SIDE, AHEAD OF LIMIT 2", 118.6, 57.9, SMALL, 0),
]


PLUGS = {f"J{10 + n}": f"UNIT {n}" for n in range(1, 7)} | {"J9": "TO R2", "J209": "TO R202"}
TIGHT = {f"TP{n}" for n in range(13, 25)}


def box(item, room=0.0):
    b = item.GetEffectiveTextShape().BBox() if hasattr(item, "GetEffectiveTextShape") and item.GetText() else item.GetBoundingBox()  # a text's ink, not its line
    return um(b.GetLeft()) - room, um(b.GetTop()) - room, um(b.GetRight()) + room, um(b.GetBottom()) + room


def meet(a, b) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def write(lay) -> int:
    taken, discs = [], []  # (box, whose), (middle, radius)
    x0, y0 = lay_origin(lay)
    for ref, fp in lay.parts.items():
        for p in fp.Pads():
            taken.append((box(p, 0.16), None))
        for g in fp.GraphicalItems():
            if ref in ("C1", "C2") and g.GetLayer() in (pcbnew.F_SilkS, pcbnew.F_CrtYd) and g.GetShape() == pcbnew.SHAPE_T_CIRCLE:
                discs.append(((um(g.GetCenter().x), um(g.GetCenter().y)), um(g.GetRadius()) + (0.12 if g.GetLayer() == pcbnew.F_SilkS else -0.15)))
            elif ref == "R19" and g.GetLayer() == pcbnew.F_SilkS and g.GetShape() == pcbnew.SHAPE_T_RECT:  # its four sides; a text stands within
                x1, y1, x2, y2 = box(g, 0.12)
                taken += [((x1, y1, x2, y1 + 0.4), None), ((x1, y2 - 0.4, x2, y2), None), ((x1, y1, x1 + 0.4, y2), None), ((x2 - 0.4, y1, x2, y2), None)]
            elif g.GetLayer() == pcbnew.F_SilkS:  # its lines, and the words of the four on the wall
                taken.append((box(g, 0.12), None))
        c = fp.GetCourtyard(pcbnew.F_CrtYd).BBox()
        k = 0.15
        if ref not in ("C1", "C2"):  # round: their courtyard's corners are free
            taken.append(((um(c.GetLeft()) + k, um(c.GetTop()) + k, um(c.GetRight()) - k, um(c.GetBottom()) - k), ref))
        fp.Value().SetVisible(False)
    lost = []

    def free(t, own=None) -> bool:
        b = box(t, 0.1)
        if b[0] < x0 + 0.4 or b[1] < y0 + 0.4 or b[2] > x0 + W - 0.4 or b[3] > y0 + H - 0.4:
            return False
        if any(math.dist(m, (min(max(m[0], b[0]), b[2]), min(max(m[1], b[1]), b[3]))) < r for m, r in discs):
            return False
        return not any(meet(b, o) for o, whose in taken if whose is None or whose != own)

    def text(s, x, y, size, turn=0):
        t = pcbnew.PCB_TEXT(lay.b)
        t.SetText(s), t.SetLayer(pcbnew.F_SilkS), t.SetTextSize(pcbnew.VECTOR2I(mm(size[0]), mm(size[0]))), t.SetTextThickness(mm(size[1]))
        t.SetTextAngleDegrees(turn)
        t.SetPosition(pcbnew.VECTOR2I(mm(x0 + x), mm(y0 + y)))
        lay.b.Add(t)
        return t

    for s, x, y, size, turn, *own in TEXTS:
        t = text(s, x, y, size, turn)
        if not free(t, *own):
            lost.append(f"{s!r} covers something: " + "; ".join(f"{whose} {[round(v - z, 1) for v, z in zip(o, (x0, y0, x0, y0))]}" for o, whose in taken if meet(box(t, 0.1), o))[:200])
        taken.append((box(t, 0.1), None))

    yards = {}
    for r, fp in lay.parts.items():
        c = fp.GetCourtyard(pcbnew.F_CrtYd).BBox()
        yards[r] = um(c.GetLeft()), um(c.GetTop()), um(c.GetRight()), um(c.GetBottom())

    def away(b, r) -> float:
        c = yards[r]
        return (max(c[0] - b[2], b[0] - c[2], 0) ** 2 + max(c[1] - b[3], b[1] - c[3], 0) ** 2) ** 0.5

    def told_right(t, ref) -> bool:
        """The text stands clearly nearer to its own part than to any other."""
        b, x = box(t), (box(t)[0] + box(t)[2]) / 2
        y = (b[1] + b[3]) / 2
        mine, mid = away(b, ref), away((x, y, x, y), ref)
        return all(away(b, r) > mine + 0.15 and away((x, y, x, y), r) > mid + 0.15 for r in yards if r != ref)

    def around(t, ref, turns=(0,)) -> bool:
        c = lay.parts[ref].GetCourtyard(pcbnew.F_CrtYd).BBox()
        c = [um(c.GetLeft()), um(c.GetTop()), um(c.GetRight()), um(c.GetBottom())]
        mx, my = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2
        small = c[2] - c[0] < 6
        for strict in (True, False):
            for far in (0.1, 0.4, 0.8, 1.3, 2.0):
                for slide in (0, 0.5, -0.5, 1, -1, 1.6, -1.6, 2.4, -2.4, 3.2, -3.2, 4, -4):
                    for turn in turns:
                        t.SetTextAngleDegrees(turn)
                        b = box(t)
                        w, h = (b[2] - b[0]) / 2, (b[3] - b[1]) / 2
                        up, down, left, right = (mx + slide, c[1] - h - far), (mx + slide, c[3] + h + far), (c[0] - w - far, my + slide), (c[2] + w + far, my + slide)
                        for x, y in ((right, left, up, down) if small and ref[0] in "RC" else (up, down, right, left)):
                            t.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
                            b = box(t)  # the anchor is not quite the middle
                            t.Move(pcbnew.VECTOR2I(mm(x - (b[0] + b[2]) / 2), mm(y - (b[1] + b[3]) / 2)))
                            if free(t, ref) and (told_right(t, ref) or not strict):
                                taken.append((box(t, 0.1), None))
                                if not strict:
                                    lost.append(f"{t.GetText()} at {ref} stands nearer to another part")
                                return True
        return False

    # the lamp's plugs: name and use at the left of each, along the board's edge and between the columns
    for ref, use in PLUGS.items():
        x, y, _ = PLACE[ref]
        x = 1.2 if x < 10 else 16.2
        t = lay.parts[ref].Reference()
        for t, dy in ((t, 1.0 if ref in ("J9", "J209") else 0.6), (text(use, x, y - 4, SMALL, 90), -4.6 if ref not in ("J9", "J209") else -3.6)):
            t.SetLayer(pcbnew.F_SilkS), t.SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8))), t.SetTextThickness(mm(0.15)), t.SetTextAngleDegrees(90)
            t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER), t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
            t.SetPosition(pcbnew.VECTOR2I(mm(x0 + x), mm(y0 + y + dy)))
            if not free(t, ref):
                lost.append(f"{t.GetText()} at {ref} covers something " + "; ".join(f"{whose} {[round(v - z, 2) for v, z in zip(o, (x0, y0, x0, y0))]}" for o, whose in taken if whose != ref and meet(box(t, 0.1), o)) + str([round(v - z, 2) for v, z in zip(box(t, 0.1), (x0, y0, x0, y0))]))
            taken.append((box(t, 0.1), None))
    # a test point tells its net
    for ref in (r for r in PLACE if r.startswith("TP")):
        name = short(lay, ref)
        t = text(name, 0, 0, SMALL if ref in TIGHT else NORMAL)
        if not around(t, ref, (0, 90)):
            lost.append(f"no place for {name} at {ref}")
    order = sorted(set(PLACE) - set(PLUGS), key=lambda r: (len(r), r))
    for ref in order:
        t = lay.parts[ref].Reference()
        big = lay.parts[ref].GetCourtyard(pcbnew.F_CrtYd).BBox()
        size = SMALL if um(big.GetWidth()) * um(big.GetHeight()) < 14 else NORMAL
        t.SetLayer(pcbnew.F_SilkS), t.SetVisible(True), t.SetKeepUpright(True)
        t.SetTextSize(pcbnew.VECTOR2I(mm(size[0]), mm(size[0]))), t.SetTextThickness(mm(size[1]))
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER), t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
        if not around(t, ref, (0, 90)):
            lost.append(f"no place for the name {ref}")
            t.SetVisible(False)
    for f in lost:
        print("TEXT:", f)
    return len(lost)


def lay_origin(lay):
    return lay.origin


def short(lay, ref: str) -> str:
    return lay.parts[ref].FindPadByNumber("1").GetNetname().rsplit("/", 1)[-1]
