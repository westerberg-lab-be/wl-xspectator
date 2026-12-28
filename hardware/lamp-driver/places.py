"""Where each part of the lamp's board stands, in mm from the board's upper left corner, y down; the turn in degrees, as KiCad counts it.

Seen from above: the four parts on the housing's wall at the top edge, the 24 V side on the right, the lamp's plugs on the left.
The reasons are in the README, "How the board is laid out"."""

W, H = 130.0, 80.0
REV, DATE = "A", "2026-12-28"  # printed on the board, and in the gerbers' job file
FIDUCIALS = {"FID1": (3.0, 68.2), "FID2": (126.2, 66.5), "FID3": (28.5, 3.0)}

# The legs of the four parts on the wall: where pin 2 stands, 3 mm behind the edge. Pins 1, 2, 3 from left to right.
LEGS_Y = 3.0
WALL = {"Q201": 40.8, "Q1": 60.8, "U12": 80.8, "U11": 100.0}

HOLES = {"H1": (125, 6), "H2": (5, 6), "H3": (5, 74), "H4": (125, 74)}
BARE = 4.0  # no copper this far round the middle of H2 to H4

PLACE = {
    # ---- the 24 V side: in at J8, down through F1, past the clamps, D1, L1, and up through R19 to the regulators
    "J8": (121.5, 24, 90), "F1": (121.5, 31.1, 270), "D2": (118.1, 40.4, 180), "D5": (118.1, 47.4, 180), "D1": (119.35, 53.4, 0),
    "L1": (106.5, 48.5, 90), "R19": (114, 35.36, 90), "C1": (92.8, 9.9, 180), "TP1": (113.3, 8.9, 0),
    # limit 2 and the store
    "R21": (100.2, 12, 270), "R22": (80.8, 12, 270), "C2": (90, 22.6, 270), "R5": (79.6, 26.2, 270),
    "TP2": (100.2, 22.4, 0), "TP3": (74.8, 22, 0), "TP4": (84.5, 39.5, 0), "TP6": (91.5, 39.5, 0),
    # 5 V
    "R4": (106.5, 14.5, 270), "R24": (106.5, 23, 270), "U3": (100.6, 27.9, 180), "U9": (100.6, 32, 180), "C3": (100.6, 36.0, 180), "TP5": (61.5, 39.5, 0), "TP7": (54, 39.5, 0),
    # the trigger as it comes
    "TP8": (126.5, 32.2, 0), "D3": (106.6, 31.2, 270), "D4": (103.4, 38.4, 180),
    # the hold-off
    "U4": (107.6, 64, 180), "C13": (111.0, 66.2, 0), "R20": (111.0, 61.4, 180), "C6": (114.8, 64, 0), "R18": (114.8, 65.8, 0), "R17": (114.8, 60.4, 180),
    # trigger and row 1's driver
    "U2": (60, 20.6, 0), "C12": (65.4, 17.6, 0), "C5": (65.2, 20.6, 270), "R13": (68.3, 21.4, 180), "R14": (68.3, 23.1, 180), "C7": (65.6, 25.0, 0), "R12": (65.6, 26.7, 0), "R11": (65.6, 28.4, 180),
    "R10": (54.3, 17.4, 0), "R8": (54.3, 19.1, 0), "R9": (54.3, 20.8, 180), "C4": (54.3, 22.5, 180), "R7": (54.3, 24.2, 180), "R6": (54.3, 25.9, 0), "TP9": (59, 26.4, 0),
    "R15": (55.0, 5.2, 0), "R16": (55.0, 7.2, 0), "R3": (65.6, 10, 270), "TP11": (70.2, 7.2, 0), "TP10": (71.5, 27.9, 0),
    # row 2's driver
    "U202": (43, 22.6, 0), "C212": (48.35, 19.6, 0), "C205": (37.9, 21.2, 270), "R213": (34.8, 21.9, 0), "R214": (34.8, 23.6, 0), "C207": (37.4, 27.0, 180), "R212": (37.4, 28.7, 180), "R211": (37.4, 30.4, 0), "TP33": (32.3, 29.4, 0),
    "R215": (35.0, 5.2, 0), "R216": (35.0, 7.2, 0), "R203": (45.6, 10, 270), "TP12": (50.2, 7.2, 0),
    "JP2": (46.5, 31, 0), "U210": (40.5, 33.8, 180), "R220": (40.5, 37.0, 180),
    "TP34": (32.4, 12.4, 0), "TP35": (17, 7.2, 0),
}

# ---- the lamp's plugs at the left: the row's order from the top, so that LD has the shortest way to its transistor. Pin 1 is the lowest.
for x, refs in ((20.0, ("J13", "J12", "J11", "J9")), (5.0, ("J16", "J15", "J14", "J209"))):
    for ref, y in zip(refs, (20.5, 34.1, 47.7, 56.4)):
        PLACE[ref] = (x, y, 90)
for x, first, top in ((25.6, 13, 20.5), (10.5, 19, 20.5)):  # test pads beside pins 3 and 4
    for k in range(3):  # J11 (J14) lowest
        y1 = 47.7 - 13.6 * k
        PLACE[f"TP{first + 2 * k}"], PLACE[f"TP{first + 2 * k + 1}"] = (x, y1 - 4.6, 0), (x, y1 - 7.9, 0)

# ---- the marks: one block for each row, the same twice
WAY = [  # of U7 and of U8: from the chip's middle
    ("C14", "C15", 5.6, -2.8, 0), ("R84", "R95", -5.6, -2.7, 0), ("R85", "R96", -5.6, -1.0, 180), ("C9", "C11", -5.6, 0.7, 180), ("R83", "R94", -5.6, 2.4, 0),
    ("D7", "D8", -12.9, 0.2, 180), ("R86", "R97", 5.6, 2.6, 180), ("R87", "R98", 5.6, 0.9, 0),
    ("R88", "R99", 12.4, -2.0, 0), ("R89", "R100", 17.0, -2.0, 0), ("R101", "R103", 12.4, 1.8, 0), ("R102", "R104", 17.0, 1.8, 0),
    ("TP25", "TP27", 22.4, -0.6, 0), ("TP26", "TP28", 28.6, -0.6, 0), ("Q7", "Q8", 34.8, 0, 0), ("Q9", "Q10", 40.8, 0, 0)]
INPUT = [("R82", 3.2, 2.2, 180), ("R81", 3.2, 4.8, 0), ("R80", 3.2, 7.2, 0), ("R91", 3.2, 9.6, 0), ("R92", 3.2, 11.6, 0), ("R93", 3.2, 13.6, 0)]


def second(ref: str) -> str:
    """The same part of row 2."""
    kind, n = ref.rstrip("0123456789"), int(ref[len(ref.rstrip("0123456789")):])
    return f"{kind}{n + (4 if kind == 'TP' else 200)}"


BLOCKS = {1: (26.2, 45.2), 2: (26.2, 62.6)}
for row, (x0, y0) in BLOCKS.items():
    name = (lambda r: r) if row == 1 else second
    for ref, x, y, turn in INPUT:
        PLACE[name(ref)] = (x0 + x, y0 + y, turn)
    for way, y in ((0, 4.0), (1, 12.4)):
        PLACE[name(("U7", "U8")[way])] = (x0 + 20.8, y0 + y, 0)
        for *refs, dx, dy, turn in WAY:
            PLACE[name(refs[way])] = (x0 + 20.8 + dx, y0 + y + dy, turn)
    PLACE["R90" if row == 1 else "R290"] = (x0 + 72.0, y0 + 11.0, 0)

for ref, x in WALL.items():
    PLACE[ref] = (x - 2.54, LEGS_Y, 0)
for ref, at in HOLES.items():
    PLACE[ref] = (*at, 0)
