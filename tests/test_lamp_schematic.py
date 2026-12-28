"""The behavior lamp's schematic (hardware/lamp-driver) against its circuit, by machine. WELFARE: the board limits light at an animal's eyes.

The other side of each comparison was written by hand from docs/superpowers/specs/2026-12-27-lamp-circuit.md: every connection in
tests/lamp_driver/connections.txt, the pins from the makers' sheets in pins.txt, the values here below. What this cannot show: that the
circuit itself is right, or that a board built from it works."""

from __future__ import annotations

import csv
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BOARD, HAND = ROOT / "hardware/lamp-driver", ROOT / "tests/lamp_driver"
TOP = "lamp-driver.kicad_sch"
KICAD = shutil.which("kicad-cli")
needs_kicad = pytest.mark.skipif(KICAD is None, reason="kicad-cli is not installed: the lamp's schematic is not checked here")

# ---- by hand, from the circuit's document -----------------------------------------------------------------------

VALUES = """
F1 2 A | D1 B2100 | D2 D5 5.0SMDJ36CAS | D3 SMBJ36CA | D4 MMSD4148 | C1 330 µF | C2 1000 µF | U1A U1B LM317B | R1A R1B 3.3 Ω
R2 R202 8.2 Ω | R3 R203 0.33 Ω | R4 R24 1.5 kΩ | R5 10 kΩ | R6 39 kΩ | R7 26.1 kΩ | R8 100 kΩ | R9 14.3 kΩ | R10 560 kΩ | R11 R211 14.3 kΩ | R12 R212 1 kΩ
R13 R213 1 kΩ | R14 R214 330 kΩ | R15 R215 100 Ω | R16 R216 100 kΩ | R17 430 kΩ | R18 10 kΩ | R19 2 Ω | R20 100 kΩ | R90 R290 0 Ω | R220 10 kΩ | L1 10 µH
C3 C12 C13 C212 100 nF | C4 100 pF | C6 1 nF | C5 C205 2.2 nF | C7 C207 10 nF | U2 U202 TLV9302 | U3 U9 U210 LM4040, 5.0 V | U4 TPS3808G01 | Q1 Q201 IRL540N
R80 R280 10 kΩ | R81 R281 2.49 kΩ | R82 R282 1 kΩ | R83 R94 R283 R294 100 kΩ | R84 R86 R95 R97 R284 R286 R295 R297 100 kΩ | R85 R96 R285 R296 13.3 kΩ | R87 R98 R287 R298 9.76 kΩ
R88 R99 R101 R103 R288 R299 R301 R303 1 kΩ | R89 R100 R102 R104 R289 R300 R302 R304 1 MΩ | Q7 Q8 Q9 Q10 Q207 Q208 Q209 Q210 BSS84 | D7 D8 D207 D208 BAS116
R91 R92 R93 R291 R292 R293 0 Ω | C9 C11 C209 C211 1 nF | C14 C15 C214 C215 100 nF | U7 U8 U207 U208 TLV7042
"""
# What is bought: every part that any variant fits, both halves, both rows. By hand; the values above say what each number has to be.
LIVE_TABS = {"U11", "U12", "Q1", "Q201"}  # pressed on the housing's wall, each metal tab on another net
BOUGHT_LIST = """
0451002.MRL F1 | B2100-13-F D1 | 5.0SMDJ36CAS D2 D5 | SMBJ36CA D3 | MMSD4148T1G D4 | SRR1260-100M L1 | UHE1J331MHD C1 | UHE1J102MHD C2 | AC05000002008JAC00 R19
LM317BTG U1A U1B | ERJ-1TRQF3R3U R1A R1B | HS258R2J R2 R202 | CRM2512-FX-R330ELF R3 R203 | IRL540NPBF Q1 Q201 | TLV9302IDR U2 U202
CRCW25121K50FKEG R4 R24 | LM4040D50IDBZR U3 U9 U210 | TPS3808G01QDRVRQ1 U4 | CRCW120610K0FKEA R5 | CRCW12062K49FKEA R81 R281 | CRCW12061K00FKEA R82 R282
ERJ-3EKF3902V R6 | ERJ-3EKF2612V R7 | ERJ-3EKF1432V R9 R11 R211 | ERJ-3EKF5603V R10 | ERJ-3EKF3303V R14 R214 | ERJ-3EKF1000V R15 R215 | ERJ-3EKF4303V R17
ERJ-3EKF1001V R12 R212 R13 R213 R88 R99 R101 R103 R288 R299 R301 R303 | ERJ-3EKF1002V R18 R220 R80 R280 | ERJ-3EKF1332V R85 R96 R285 R296 | ERJ-3EKF9761V R87 R98 R287 R298
ERJ-3EKF1003V R8 R16 R216 R20 R83 R84 R86 R94 R95 R97 R283 R284 R286 R294 R295 R297 | ERJ-3EKF1004V R89 R100 R102 R104 R289 R300 R302 R304
ERJ-3GEY0R00V R90 R290 R91 R92 R93 R291 R292 R293
C0603X104K5RACTU C3 C12 C13 C212 C14 C15 C214 C215 | GCM1885C1H101JA16D C4 | GRM1885C1H102JA01D C6 C9 C11 C209 C211 | GRM1885C1H222JA01D C5 C205 | GRM1885C1H103JA01D C7 C207
TLV7042DGKR U7 U8 U207 U208 | BSS84LT1G Q7 Q8 Q9 Q10 Q207 Q208 Q209 Q210 | BAS116LT1G D7 D8 D207 D208
5000 TP4 | 5001 TP6 TP7 | 5002 TP2 TP3 | 5003 TP5 | 5004 TP10 TP25 TP26 TP27 TP28 TP33 TP29 TP30 TP31 TP32
219A-04MAF J7 | 219A-04FAR J1 J2 J3 J4 J5 J6 | 1803280 J8 | B2B-XH-A J9 J209 | B4B-XH-A J11 J12 J13 J14 J15 J16 | PREC003SAAN-RC JP2
"""
# The number at the seller, DigiKey, of each part and fitting. Whoever fills a cart by it buys by it, so it is by hand too: each was asked for there on 2026-12-28 and named this part.
SOLD_LIST = """
F2581CT-ND 0451002.MRL | B2100-FDICT-ND B2100-13-F | 5.0SMDJ36CASCT-ND 5.0SMDJ36CAS | SMBJ36CALFCT-ND SMBJ36CA | MMSD4148T1GOSCT-ND MMSD4148T1G | SRR1260-100MCT-ND SRR1260-100M
493-1644-ND UHE1J331MHD | 493-1654-ND UHE1J102MHD | 749-AC05000002008JAC00CT-ND AC05000002008JAC00 | LM317BTGOS-ND LM317BTG | PT3.3YCT-ND ERJ-1TRQF3R3U | HS258R2J-ND HS258R2J
118-CRM2512-FX-R330ELFCT-ND CRM2512-FX-R330ELF | IRL540NPBF-ND IRL540NPBF | 296-53513-1-ND TLV9302IDR | 541-1.50KAFCT-ND CRCW25121K50FKEG | 296-20905-1-ND LM4040D50IDBZR
296-27676-1-ND TPS3808G01QDRVRQ1 | 541-10.0KFCT-ND CRCW120610K0FKEA | 541-2.49KFCT-ND CRCW12062K49FKEA | 541-1.00KFCT-ND CRCW12061K00FKEA
P39.0KHCT-ND ERJ-3EKF3902V | P26.1KHCT-ND ERJ-3EKF2612V | P14.3KHCT-ND ERJ-3EKF1432V | P560KHCT-ND ERJ-3EKF5603V | P330KHCT-ND ERJ-3EKF3303V | P100HCT-ND ERJ-3EKF1000V | P430KHCT-ND ERJ-3EKF4303V
P1.00KHCT-ND ERJ-3EKF1001V | P10.0KHCT-ND ERJ-3EKF1002V | P13.3KHCT-ND ERJ-3EKF1332V | P9.76KHCT-ND ERJ-3EKF9761V | P100KHCT-ND ERJ-3EKF1003V | P1.00MHCT-ND ERJ-3EKF1004V | P0.0GCT-ND ERJ-3GEY0R00V
399-7969-1-ND C0603X104K5RACTU | 490-4767-1-ND GCM1885C1H101JA16D | 490-1451-1-ND GRM1885C1H102JA01D | 490-1459-1-ND GRM1885C1H222JA01D | 490-9666-1-ND GRM1885C1H103JA01D
296-TLV7042DGKRCT-ND TLV7042DGKR | BSS84LT1GOSCT-ND BSS84LT1G | BAS116LT1GOSCT-ND BAS116LT1G | 36-5000-ND 5000 | 36-5001-ND 5001 | 36-5002-ND 5002 | 36-5003-ND 5003 | 36-5004-ND 5004
4827-219A-04MAF-ND 219A-04MAF | 4827-219A-04FAR-ND 219A-04FAR | 277-1207-ND 1803280 | 455-B2B-XH-A-ND B2B-XH-A | 455-B4B-XH-A-ND B4B-XH-A | 35-PREC003SAAN-RC-ND PREC003SAAN-RC
277-1162-ND 1803581 | 455-2266-ND XHP-2 | 455-2267-ND XHP-4 | 455-1135-500-ND SXH-001T-P0.6 | S9001-ND SPC02SYAN | 345-1688-ND CD-02-05-247-N | 5945-F9052H-3.2-ND F9052H-3.2 | 36-24432-ND 24432 | 36-25509-ND 25509
36-29311-ND 29311 | 345-1006-ND 120-SA | 1175-1569-22-1-0500-001-1-TS-DS-ND 1569-22-1-0500-001-1-TS
"""
SOLD_PAIRS = [item.split() for item in re.split(r"[|\n]", SOLD_LIST) if item.strip()]
SOLD = {number: seller for seller, number in SOLD_PAIRS}
# Test points: a wire loop where a step of the circuit's sections 6, 6a or 8b clips something, else a flat pad. By hand; the README says which step.
FLAT = {"TP1", "TP8", "TP9", "TP11", "TP12", *(f"TP{n}" for n in range(13, 25)), "TP34", "TP35"}
LOOPS_ROW1, LOOPS_ROW2 = {"TP10", "TP25", "TP26", "TP27", "TP28"}, {"TP33", "TP29", "TP30", "TP31", "TP32"}  # only where that row's marks are fitted
LOOPS = {"TP2", "TP3", "TP4", "TP5", "TP6", "TP7"} | LOOPS_ROW1 | LOOPS_ROW2
SUPPLY_SIDE = {"P1", "N1", "ND", "N2"}  # ahead of limit 2: a clip that slips from here to VC or the LEDs takes limit 2 away
BOUGHT = {ref: number for item in re.split(r"[|\n]", BOUGHT_LIST) if item.strip() for number, *refs in [item.split()] for ref in refs}
# The place on the board that each part number needs, by hand: the size or the case is in the number. None: on the housing's wall.
PLACES = {
    r"ERJ-3(EKF\d{4}|GEY0R00)V": "R_0603_1608Metric", r"CRCW1206.*": "R_1206_3216Metric", r"(ERJ-1T|CRCW2512|CRM2512-).*": "R_2512_6332Metric",
    r"AC05000.*": "R_Axial_DIN0918_L18.0mm_D9.0mm_P22.86mm_Horizontal", r"G[RC]M188.*|C0603X.*": "C_0603_1608Metric", r"UHE1J331MHD": "CP_Radial_D12.5mm_P5.00mm",
    r"UHE1J102MHD": "CP_Radial_D16.0mm_P7.50mm", r"SRR1260-.*": "L_Bourns_SRR1260", r"0451.*": "Fuse_Littelfuse-NANO2-451_453", r"B2100-13-F|SMBJ.*": "D_SMB", r"5\.0SMDJ.*": "D_SMC",
    r"MMSD4148T1G": "D_SOD-123", r"LM317BTG|IRL540NPBF": "TO-220-3_Lying_TabDown", r"LM4040.*DBZR|BSS84LT1G|BAS116LT1G": "SOT-23", r"TLV9302IDR": "SOIC-8_3.9x4.9mm_P1.27mm",
    r"TPS3808G01QDRVRQ1": "WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm", r"TLV7042DGKR": "VSSOP-8_3x3mm_P0.65mm", r"1803280": "PhoenixContact_MC_1,5_3-G-3.81_1x03_P3.81mm_Horizontal",
    r"500[0-4]": "TestPoint_Keystone_5000-5004_Miniature", r"B2B-XH-A": "JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical", r"B4B-XH-A": "JST_XH_B4B-XH-A_1x04_P2.50mm_Vertical", r"PREC003SAAN-RC": "PinHeader_1x03_P2.54mm_Vertical", r"219A-04(MAF|FAR)|HS25.*": None}
UNDER_36_V = {"U3": "it makes the 5 V rail itself, behind R4 and R24 (3.0 kohm)", "U9": "as U3, beside it", "U210": "as U3, on row 2's 5 V", "U4": "7 V at most: its supply is that rail, its SENSE is behind R17 (430 kohm)",
              **{u: "7 V at most: its supply is the 5 V rail, its input is behind 100 kohm with a diode to its supply" for u in ("U7", "U8", "U207", "U208")},
              "R19": "2 ohm in series: 0.9 A put 1.8 V over it; only a surge of under a millisecond puts more"}
NO_VOLTS = {"L1"} | LOOPS  # their sheets state none; the README says so
ON_THE_WALL = {"J1", "J2", "J3", "J4", "J5", "J6", "J7", "R2", "R202"}
BY_THE_LAB = ON_THE_WALL | LIVE_TABS | {"C1"}  # by hand: nobody else can fit what hangs on the housing, and C1 comes last, to leave room for the iron at the legs of U11 and U12
MARKS1 = {"U7", "U8", "Q7", "Q8", "Q9", "Q10", "C9", "C11", "C14", "C15", "D7", "D8", *(f"R{n}" for n in range(80, 105) if n != 90)}
MARKS2 = {f"{r[0]}{int(r[1:]) + 200}" for r in MARKS1}
MARKS, ROW2_UNITS = MARKS1 | MARKS2, {"J4", "J5", "J6"}
LINKS = {"R90": {"Q7", "Q8", "Q9", "Q10"}, "R290": {"Q207", "Q208", "Q209", "Q210"}}  # each link bridges these switches
LEFT_OUT = {"default": MARKS | ROW2_UNITS | LOOPS_ROW1 | LOOPS_ROW2, "marks": MARKS2 | ROW2_UNITS | {"R90", "R290"} | LOOPS_ROW2, "row2": MARKS | LOOPS_ROW1 | LOOPS_ROW2, "both": {"R90", "R290"}}  # by hand: what each variant does not fit
WAIVED: dict[str, str] = {}  # the rule check's kinds that are let through, with the reason; none is


def by_ref(text: str) -> dict[str, str]:
    out = {}
    for item in re.split(r"[|\n]", text):
        refs, rest = [], item.split()
        while rest and re.fullmatch(r"[A-Z]+\d+[AB]?", rest[0]) and len(rest) > 1:
            refs.append(rest.pop(0))
        out |= {r: " ".join(rest) for r in refs}
    return out


def read_hand() -> tuple[dict[str, set[str]], set[str], dict[str, str], dict[str, str], set[str]]:
    """The hand's nets as {name: {"part.number"}}, the pins joined to nothing, the drawing's names, each named pin's function, and the board's holes."""
    names, numbers = {}, {}
    for text in (HAND / "pins.txt").read_text().splitlines():
        if text and not text.startswith("#"):
            who, what = text.split(": ")
            pairs = dict(p.rsplit("=", 1) for p in what.split())
            if who == "names":
                names = pairs
            else:
                numbers |= {part: pairs for part in who.split()}
    functions = {}

    def pin(p: str) -> str:
        part, _, f = p.partition(".")
        n = numbers.get(part, {}).get(f, f)
        assert n.isdigit(), f"{p}: no pin number by hand"
        drawn = f"{names.get(part, part)}.{n}"
        if not f.isdigit():
            functions[drawn] = f
        return drawn

    nets: dict[str, set[str]] = {}
    holes: set[str] = set()
    for text in (HAND / "connections.txt").read_text().splitlines():
        text = text.split("#")[0].strip()
        if text:
            net, pins = text.split(":")
            if net == "holes":
                holes |= set(pins.split())
                continue
            nets.setdefault(net, set()).update(pin(p) for p in pins.split())
    return nets, nets.pop("open"), names, functions, holes


NETS, OPEN, NAMES, FUNCTIONS, HOLES = read_hand()


# ---- the drawing, through KiCad ----------------------------------------------------------------------------------

def sexpr(text: str) -> list:
    stack: list[list] = [[]]
    for quoted, bracket, atom in re.findall(r'"((?:[^"\\]|\\.)*)"|([()])|([^\s()"]+)', text):
        if bracket == "(":
            stack.append([])
        elif bracket == ")":
            done = stack.pop()
            stack[-1].append(done)
        else:
            stack[-1].append(atom or quoted)
    return stack[0][0]


def every(tree: list, key: str) -> list[list]:
    return [x for x in tree if isinstance(x, list) and x and x[0] == key]


def one(tree: list, key: str) -> str:
    found = every(tree, key)
    return found[0][1] if found and len(found[0]) > 1 else ""


def kicad(folder: Path, *what: str) -> None:
    done = subprocess.run([KICAD, *what, str(folder / TOP)], capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "annotation errors" not in done.stdout + done.stderr


def export(folder: Path, out: Path) -> tuple[dict[str, set[str]], dict[str, dict], dict[str, str]]:
    """The nets, the parts and the pins' functions that KiCad reads in the drawing."""
    kicad(folder, "sch", "export", "netlist", "--format", "kicadsexpr", "-o", str(out / "net.net"))
    tree = sexpr((out / "net.net").read_text())
    nets, functions, parts = {}, {}, {}
    for net in every(every(tree, "nets")[0], "net"):
        nodes = {f"{one(n, 'ref')}.{one(n, 'pin')}": one(n, "pinfunction") for n in every(net, "node")}
        nets[one(net, "name")] = set(nodes)
        functions |= nodes
    for c in every(every(tree, "components")[0], "comp"):
        fields = {one(f, "name"): (f[2] if len(f) > 2 else "") for f in every(every(c, "fields")[0], "field")}
        parts[one(c, "ref")] = {"value": one(c, "value"), "footprint": one(c, "footprint"), "flags": {one(p, "name") for p in every(c, "property")}, **fields}
    return nets, parts, functions


def same_either_way(nets: dict[str, set[str]], said: dict[str, str]) -> dict[str, set[str]]:
    """A resistor, a plain capacitor, a fuse and a clamp may stand either way round: give each its ends as the list has them."""
    swap = {}
    for ref in {p.split(".")[0] for p in said if re.match(r"(R|C|L1|F1|D2|D3|D5)", p)} - {"C1", "C2"}:
        a, b = f"{ref}.1", f"{ref}.2"
        near = {p: pins - {a, b} for pins in nets.values() for p in pins & {a, b}}
        if len(near) == 2:
            fits = lambda p, q: sum(said.get(x) == said[q] for x in near[p])  # noqa: E731
            if fits(a, b) + fits(b, a) > fits(a, a) + fits(b, b):
                swap |= {a: b, b: a}
    return {n: {swap.get(p, p) for p in pins} for n, pins in nets.items()}


def differences(nets: dict[str, set[str]]) -> list[str]:
    """Where the drawing and the hand's list do not agree, each by the names of the net and the pins."""
    said = {p: net for net, pins in NETS.items() for p in pins} | {p: f"nothing ({p})" for p in OPEN}
    nets = same_either_way(nets, said)
    drawn = {p: net for net, pins in nets.items() for p in pins}
    out = [f"{p} is in the drawing and not in the list" for p in sorted(set(drawn) - set(said))] + [f"{p} is in the list and not in the drawing" for p in sorted(set(said) - set(drawn))]
    for net, pins in sorted(nets.items()):
        groups: dict[str, list[str]] = {}
        for p in sorted(pins & set(said)):
            groups.setdefault(said[p], []).append(p)
        if len(groups) > 1:
            out.append("joined and should not be: " + " with ".join(f"{n} ({' '.join(ps if len(ps) < 4 else [*ps[:3], '...'])})" for n, ps in groups.items()))
        name = net.rsplit("/", 1)[-1]
        if len(groups) == 1 and name in NETS and name not in groups:
            out.append(f"the net {next(iter(groups))} is called {name}")
    for net, pins in NETS.items():
        pieces = sorted((sorted(q for q in pins if drawn.get(q) == n) for n in {drawn[p] for p in pins if p in drawn}), key=len, reverse=True)
        if len(pieces) > 1:
            out.append(f"{net} is in pieces: cut off are {'; '.join(' '.join(p) for p in pieces[1:])}")
    return out


@pytest.fixture(scope="module")
def drawing(tmp_path_factory):
    return export(BOARD, tmp_path_factory.mktemp("netlist"))


@pytest.fixture(scope="module")
def draw():
    sys.path.insert(0, str(BOARD))
    try:
        spec = importlib.util.spec_from_file_location("lamp_draw", BOARD / "draw.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        yield module
    finally:
        sys.path.remove(str(BOARD))


def table() -> dict[str, dict[str, str]]:
    with (BOARD / "parts.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    assert len({r["ref"] for r in rows}) == len(rows), "a part stands twice in parts.csv"
    return {r["ref"]: r for r in rows}


# ---- the comparison ----------------------------------------------------------------------------------------------

def test_the_committed_files_are_what_the_script_draws_and_nothing_overlaps(draw):
    files, wrong = draw.draw()
    assert wrong == []
    assert [n for n, text in files.items() if (BOARD / n).read_text() != text] == [], "run python hardware/lamp-driver/draw.py"


@needs_kicad
def test_kicads_rule_check_finds_nothing(tmp_path):
    kicad(BOARD, "sch", "erc", "--severity-all", "--format", "json", "-o", str(tmp_path / "erc.json"))
    found = [(v["type"], v["description"], [i["description"] for i in v["items"]]) for s in json.loads((tmp_path / "erc.json").read_text())["sheets"] for v in s["violations"]]
    assert [f for f in found if f[0] not in WAIVED] == []


@needs_kicad
def test_every_connection_is_the_lists(drawing):
    assert differences(drawing[0]) == []


@needs_kicad
def test_pins_have_the_functions_of_their_sheets(drawing):
    """The numbers in pins.txt are the hand's; the names beside those numbers in the drawing must say the same."""
    same = {"24V": "1", "TRIG": "2", "+": "1", "-": "2"}
    wrong = {}
    for pin, f in FUNCTIONS.items():
        ref, number = pin.split(".")
        shown = re.sub(r"_\d+$", "", drawing[2][pin]).replace("~{", "").replace("}", "")
        if ref in ("J8", "C1", "C2", "D1", "D4"):  # numbered pins: what the numbers mean is their symbol's shape, looked at by eye
            assert shown == number and same.get(f, number) == number
        elif shown != f:
            wrong[pin] = (f, shown)
    assert wrong == {}


@needs_kicad
def test_what_stays_open_is_joined_to_nothing(drawing):
    nets = {p: pins for pins in drawing[0].values() for p in pins}
    assert nets["J7.2"] == {"J7.2"}, "pin 2 of the 24 V plug"
    # pins 3 and 4 of the sockets: without the marks' parts, only the board plug and the pad; no two sockets joined
    for k in range(1, 7):
        for pin in (3, 4):
            pad = f"TP{13 + 2 * (k - 1) + pin - 3}.1"
            fitted = {p for p in nets[f"J{k}.{pin}"] if p.split(".")[0] not in MARKS}
            assert fitted == {f"J{k}.{pin}", f"J{10 + k}.{pin}", pad}, f"socket {k}, pin {pin}"


@needs_kicad
def test_every_value_is_the_documents(drawing):
    drawn = {r: p["value"] for r, p in drawing[1].items()}
    want = {NAMES.get(r, r): v for r, v in by_ref(VALUES).items()}
    assert {r: (v, drawn.get(r)) for r, v in want.items() if drawn.get(r) != v} == {}
    assert {r for r in drawn if r not in want and not re.match(r"(J|JP|TP|H)\d", r)} == set(), "parts whose value nobody wrote down by hand"


def power(digits: str) -> float:
    """Digits, the last of them how many zeros follow: 1002 is 10000. A letter instead stands for the point: 3R3, 1K50."""
    if digits.isdigit():
        return int(digits[:-1]) * 10.0 ** int(digits[-1])
    letter = re.fullmatch(r"\d*([RKM])\d*", digits).group(1)
    return float("0" + digits.replace(letter, ".")) * {"R": 1, "K": 1e3, "M": 1e6}[letter]


# How each maker writes ohms, farads or henries into the part number. Read in the makers' sheets 2026-12-28: Vishay CRCW (dcrcwe3) and AC (28730, p. 2: 7, 8, 9 as the
# last digit are 10^-3, 10^-2, 10^-1), Bourns CRM. Panasonic, Ohmite, Murata, KEMET, Nichicon and SRR: from DigiKey's value for each number used here, sheets' tables not read.
SCHEMES = [(r"ERJ-3EKF(\d{4})V", 1), (r"ERJ-3GEY(0R00)V", 1), (r"ERJ-1TRQF(\d*R\d+)U", 1), (r"CRCW(?:1206|2512)(\d+[RKM]\d+)FKE[AG]", 1), (r"CRM2512-FX-(R\d{3}|\d+R\d+|\d{4})ELF", 1),
           (r"HS25(\d+R\d*)J", 1), (r"AC050000(\d{5})JAC00", 1), (r"G[RC]M1885C1H(\d{3})JA\d\dD", 1e-12), (r"C0603X(\d{3})K5RACTU", 1e-12), (r"UHE1J(\d{3})MHD", 1e-6), (r"SRR1260-(\d{3})M", 1e-6)]


def in_the_number(number: str) -> float | None:
    """What the part number says the part has, in ohms, farads or henries; None if no scheme reads it."""
    for scheme, unit in SCHEMES:
        if m := re.fullmatch(scheme, number):
            digits = m.group(1)
            if number.startswith("AC05") and digits[-1] in "789":
                return int(digits[:-1]) * 10.0 ** (int(digits[-1]) - 10)
            return power(digits) * unit
    return None


def in_the_text(value: str) -> float:
    number, unit = value.split()
    return float(number) * {"p": 1e-12, "n": 1e-9, "µ": 1e-6, "k": 1e3, "M": 1e6}.get(unit[0], 1)


def bought_wrong(parts: dict[str, dict]) -> list[str]:
    """WELFARE: who builds the board buys by the part number. Each against the hand's list, against the value written beside it, and against its place on the board."""
    want = {NAMES.get(r, r): n for r, n in BOUGHT.items()}
    out = [f"{r}: in the hand's list of what is bought, not in the drawing" for r in sorted(set(want) - set(parts))]
    for ref, p in sorted(parts.items()):
        if ref in FLAT or ref in HOLES:
            continue
        number = p["Manufacturer Part Number"]
        if ref not in want:
            out.append(f"{ref}: nobody wrote down by hand what is bought")
        elif number != want[ref]:
            out.append(f"{ref}: {number} is bought, the hand's list has {want[ref]}")
        if re.match(r"[RCL]\d", ref):
            has = in_the_number(number)
            if has is None:
                out.append(f"{ref}: no scheme reads the value in {number}")
            elif abs(has - in_the_text(p["value"])) > 1e-6 * has:
                out.append(f"{ref}: {number} is {has:g}, the drawing says {p['value']}")
        places = [place for pattern, place in PLACES.items() if re.fullmatch(pattern, number)]
        if len(places) != 1:
            out.append(f"{ref}: nobody wrote down which place {number} needs")
        elif p["footprint"].rsplit(":", 1)[-1] != (places[0] or ""):
            out.append(f"{ref}: {number} needs {places[0]}, its place is {p['footprint'] or 'none'}")
        if ref in want and p["DigiKey Part Number"] != SOLD.get(want[ref]):
            out.append(f"{ref}: {p['DigiKey Part Number']} at DigiKey, the hand's list has {SOLD.get(want[ref])}")
    return out


def test_each_part_has_one_number_at_the_seller_and_shares_it_with_no_other():
    assert len(SOLD_PAIRS) == len(SOLD) == len(set(SOLD.values()))


@needs_kicad
def test_every_part_bought_is_the_hands_has_its_value_and_fits_its_place(drawing):
    assert bought_wrong(drawing[1]) == []


def test_the_documents_list_of_parts_is_the_tables():
    """Section 10 of the circuit's document against parts.csv: each line's number, the seller's number where it was read, and which parts it is for."""
    text = (ROOT / "docs/superpowers/specs/2026-12-27-lamp-circuit.md").read_text()
    rows, seen, wrong = table(), {}, []
    for text_row in text[text.index("## 10. Parts"):text.index("## 10a.")].splitlines():
        cells = [c.strip() for c in text_row.strip("|").split("|")]
        if not text_row.startswith("|") or cells[0] in ("Ref", "units", "small parts") or cells[0].startswith("---"):
            continue  # the units are not on the board, the small parts have no numbers there
        refs = {"plug in": ["J7"], "sockets": ["J1", "J2", "J3"]}.get(cells[0]) or []
        for item in [] if refs else re.split("[,;] ", cells[0]):
            first, _, last = item.partition(" to ")
            refs += [f"{first[0]}{n}" for n in range(int(first[1:]), int(last[1:]) + 1)] if last else [item]
        for ref in refs:
            row = rows[NAMES.get(ref, ref)]
            seen[NAMES.get(ref, ref)] = row["mpn"]
            if row["mpn"] not in cells[1].replace(" ", "") and ref not in ("R82", "R282"):  # these two: "1 kohm of the same series"
                wrong.append(f"{ref}: the document has {cells[1]}, the table {row['mpn']}")
            if cells[2] not in ("not looked up", row["digikey"]):
                wrong.append(f"{ref}: the document has {cells[2]}, the table {row['digikey']}")
    assert wrong == []
    # nothing more of a part in the table than in the document, but for row 2's sockets, which it counts in its text
    assert {r for r, row in rows.items() if row["mpn"] in seen.values()} - set(seen) == {"J4", "J5", "J6"}
    # and what it does not name is small or a plug on the board
    assert {r for r, row in rows.items() if r not in seen and not r.startswith("TP") and r not in HOLES and "_0603_" not in row["footprint"]} == {"J4", "J5", "J6", "J8", "J9", "J209", "J11", "J12", "J13", "J14", "J15", "J16", "JP2"}


def test_the_part_numbers_are_read_as_their_makers_write_them():
    for number, has in {"ERJ-1TRQF3R3U": 3.3, "CRM2512-FX-R330ELF": 0.33, "CRM2512-FX-8252ELF": 82500, "AC05000002008JAC00": 2, "AC05000001509JAC00": 15, "CRCW25121K50FKEG": 1500,
                        "CRCW120610K0FKEA": 10e3, "ERJ-3EKF1002V": 10e3, "ERJ-3EKF1000V": 100, "ERJ-3GEY0R00V": 0, "HS258R2J": 8.2, "GCM1885C1H101JA16D": 100e-12, "UHE1J331MHD": 330e-6, "SRR1260-100M": 10e-6}.items():
        assert in_the_number(number) == pytest.approx(has), number
    assert in_the_number("ERJ-1TRQF3L3U") is None


@needs_kicad
def test_every_part_can_be_bought_placed_and_stands_36_volts(drawing):
    parts, wrong = drawing[1], []
    for ref, p in parts.items():
        if ref in FLAT or ref in HOLES:  # a pad of copper or a hole: nothing to buy, nothing to break down
            continue
        wrong += [f"{ref}: no {k}" for k in ("Manufacturer", "Manufacturer Part Number", "DigiKey Part Number", "Stands V") if not p.get(k) and not (k == "Stands V" and ref in NO_VOLTS)]
        if p.get("DigiKey Number Read There") not in ("yes", "no"):  # "no": written by DigiKey's pattern; the README lists them
            wrong.append(f"{ref}: nobody says whether its DigiKey number was read")
        if bool(p["footprint"]) == (ref in ON_THE_WALL):
            wrong.append(f"{ref}: its footprint is {p['footprint']!r}")
        if ref not in NO_VOLTS and float(p["Stands V"] or 0) < 36 and ref not in UNDER_36_V:
            wrong.append(f"{ref} stands {p['Stands V']} V")
    assert wrong == []
    assert not any(parts[r].get("Stands V") for r in NO_VOLTS)
    assert all(float(parts[r]["Stands V"]) < 36 for r in UNDER_36_V), "an exception that is none any more"


@needs_kicad
def test_every_pin_has_its_pad(drawing):
    library = Path(KICAD).resolve().parents[1] / "SharedSupport/footprints"
    if not library.is_dir():
        library = Path("/usr/share/kicad/footprints")
    if not library.is_dir():
        pytest.skip("KiCad's footprints are not installed")
    pins: dict[str, set[str]] = {}
    for p in drawing[2]:
        pins.setdefault(p.split(".")[0], set()).add(p.split(".")[1])
    wrong = {}
    for ref, p in drawing[1].items():
        if p["footprint"]:
            lib, name = p["footprint"].split(":")
            pads = set(re.findall(r'\(pad "([^"]+)"', ((BOARD if lib == "lamp-driver" else library) / f"{lib}.pretty/{name}.kicad_mod").read_text()))
            if pads != pins.get(ref, set()):
                wrong[ref] = (p["footprint"], pads ^ pins.get(ref, set()))
    assert wrong == {}


def fitters_wrong(parts: dict[str, dict]) -> list[str]:
    """Who fits what: the lab all that is on the housing's wall, and C1; the assembly house the rest. What is the lab's is not in the house's list of positions."""
    out = []
    for ref, p in parts.items():
        want = "" if ref in FLAT or ref in HOLES else "lab" if ref in BY_THE_LAB else "house"
        if p.get("Fitted By", "") != want:
            out.append(f"{ref}: fitted by {p.get('Fitted By', '')!r}, by hand {want!r}")
        if ("exclude_from_pos_files" in p["flags"]) != (want == "lab"):
            out.append(f"{ref}: its place in the list of positions")
        if (want == "lab") != p.get("Assembly Note", "").startswith("DO NOT FIT"):
            out.append(f"{ref}: its assembly note")
    if not re.search(r"BODY 5 mm OR MORE ABOVE THE BOARD", parts["R19"].get("Assembly Note", "")):
        out.append("R19: no word that it stands off the board")
    return out


@needs_kicad
def test_the_house_fits_nothing_that_is_on_the_wall(drawing, draw, tmp_path):
    assert BY_THE_LAB <= set(drawing[1])
    assert fitters_wrong(drawing[1]) == []
    rows = table()
    rows["Q1"]["fitted_by"] = rows["J3"]["fitted_by"] = rows["C1"]["fitted_by"] = "house"
    rows["R19"]["assembly"] = ""
    for name, text in draw.draw(rows)[0].items():
        (tmp_path / name).write_text(text)
    wrong = fitters_wrong(export(tmp_path, tmp_path)[1])
    assert sorted(wrong) == sorted([f"{r}: {w}" for r in ("Q1", "J3", "C1") for w in ("fitted by 'house', by hand 'lab'", "its place in the list of positions")] + ["R19: no word that it stands off the board"])


LYING = BOARD / "lamp-driver.pretty/TO-220-3_Lying_TabDown.kicad_mod"


def lying_wrong(text: str) -> list[str]:
    """The footprint of U11, U12, Q1 and Q201 against the hand's numbers. The largest leg is 1.01 x 0.61 mm (Infineon PG-TO220-3-U05), 1.18 mm across its corners."""
    tree, out, pads = sexpr(text), [], {}
    numbers = lambda item, name: [float(v) for v in every(item, name)[0][1:3]]  # noqa: E731
    for p in every(tree, "pad"):
        pads[p[1]] = numbers(p, "at"), numbers(p, "size"), float(every(p, "drill")[0][1])
        if set(every(p, "layers")[0][1:]) != {"*.Cu", "*.Mask"}:
            out.append(f"pad {p[1]}: its copper or its opening in the mask")
        if p[2] != "thru_hole":
            out.append(f"pad {p[1]}: no plated hole")
    if {n: at for n, (at, _, _) in pads.items()} != {"1": [0, 0], "2": [2.54, 0], "3": [5.08, 0]}:
        out.append("the pads stand elsewhere")
    for n, (_, (wide, long), hole) in sorted(pads.items()):
        if not 1.22 <= hole <= 1.30:
            out.append(f"pad {n}: hole {hole:g}")
        if min(wide, long) - hole < 0.4 - 1e-9:
            out.append(f"pad {n}: ring {(min(wide, long) - hole) / 2:.2f}")
        if 2.54 - wide < 0.88:
            out.append(f"pad {n}: gap {2.54 - wide:.2f}")
    said = {t[2]: every(t, "layer")[0][1] for t in every(tree, "fp_text")}
    out += [f"not printed: {t}" for t in ("1", "TAB DOWN, TO WALL") if said.get(t) != "F.SilkS"]
    ends = [numbers(g, k)[1] for g in every(tree, "fp_line") if every(g, "layer")[0][1] == "Dwgs.User" for k in ("start", "end")]
    if max((y for y in ends if y < 0), default=0) != -5.0 or min(ends, default=0) != -21.51:
        out.append("the body's outline")
    if any(numbers(g, k)[1] < -2 for g in every(tree, "fp_line") if every(g, "layer")[0][1] == "F.SilkS" for k in ("start", "end")):
        out.append("print beyond the board's edge")
    if set(every(tree, "attr")[0][1:]) != {"through_hole", "exclude_from_pos_files"}:
        out.append("its attributes")
    return out


def test_the_lying_footprint_takes_the_legs_and_keeps_in_apart_from_out():
    text = LYING.read_text()
    assert lying_wrong(text) == []
    for old, new, wrong in (
        ("(drill 1.25)", "(drill 0.6)", ["pad 1: hole 0.6", "pad 2: hole 0.6", "pad 3: hole 0.6"]),
        ("(size 1.65 2.4)", "(size 1.905 2.4)", ["pad 1: gap 0.64", "pad 2: gap 0.64", "pad 3: gap 0.64"]),
        ("(size 1.65 2.4)", "(size 1.5 2.4)", ["pad 1: ring 0.12", "pad 2: ring 0.12", "pad 3: ring 0.12"]),
        ('(layers "*.Cu" "*.Mask")', '(layers "*.Cu")', [f"pad {n}: its copper or its opening in the mask" for n in "123"]),
        ("(at 5.08 0)", "(at 5 0)", ["the pads stand elsewhere"]),
        (" exclude_from_pos_files", "", ["its attributes"]),
        ('"TAB DOWN, TO WALL"', '"TAB UP"', ["not printed: TAB DOWN, TO WALL"]),
    ):
        assert old in text
        assert lying_wrong(text.replace(old, new)) == wrong


def points_wrong(nets: dict[str, set[str]], parts: dict[str, dict]) -> list[str]:
    """The test points: flat or a loop as the hand has it, no loop ahead of limit 2, and the ground's two loops in each variant."""
    net = {p: name.rsplit("/", 1)[-1] for name, pins in nets.items() for p in pins}
    points = {r for r in parts if r.startswith("TP")}
    looped = {r for r in points if parts[r].get("Manufacturer Part Number") or "Keystone" in parts[r]["footprint"]}
    out = [f"{r}: {'a loop' if r in looped else 'flat'}, not as the hand has it" for r in sorted(looped ^ LOOPS)] + [f"{r}: nobody wrote it down" for r in sorted(points - LOOPS - FLAT)]
    out += [f"{r}: a loop on {net[r + '.1']}, ahead of limit 2" for r in sorted(looped) if net[r + ".1"] in SUPPLY_SIDE]
    out += [f"{r}: {parts[r]['footprint']} is no flat pad" for r in sorted(points - looped) if "TestPoint_Pad_" not in parts[r]["footprint"]]
    return out + [f"{v}: fewer than two loops on LG" for v, left_out in LEFT_OUT.items() if sum(net[r + ".1"] == "LG" for r in looped - left_out) < 2]


@needs_kicad
def test_loops_stand_where_a_step_clips_and_none_ahead_of_limit_2(drawing):
    assert not LOOPS & FLAT and len(LOOPS | FLAT) == 35
    assert points_wrong(drawing[0], drawing[1]) == []


@needs_kicad
def test_a_loop_ahead_of_limit_2_is_named(draw, tmp_path):
    """TP1 (N2) gets a loop: a clip that slips from it to TP4 takes limit 2 away."""
    rows = {r: dict(row) for r, row in table().items()}
    rows["TP1"] |= {k: rows["TP4"][k] for k in ("maker", "mpn", "digikey", "footprint")}
    for name, text in draw.draw(rows)[0].items():
        (tmp_path / name).write_text(text)
    nets, parts, _ = export(tmp_path, tmp_path)
    assert points_wrong(nets, parts) == ["TP1: a loop, not as the hand has it", "TP1: a loop on N2, ahead of limit 2"]


def test_what_goes_with_the_board_is_counted_after_its_parts():
    """fittings.csv, what has no place in the drawing: a plug for each plug on the board, a contact for each of its poles, a pad for each live tab, a standoff for each hole."""
    with (BOARD / "fittings.csv").open(newline="") as f:
        fittings = list(csv.DictReader(f))
    count = {row["mpn"]: row for row in fittings if row["mpn"]}
    assert all((row["mpn"] == "") == (row["digikey"] in ("not looked up", "not chosen", "none found")) for row in fittings)
    assert {m: row["digikey"] for m, row in count.items()} == {m: SOLD.get(m) for m in count}
    rows = table()
    for v in LEFT_OUT:
        here = {r for r, row in rows.items() if row[v] == "yes"}
        fours = len(here & {f"J{k}" for k in range(1, 7)})  # a board plug without its socket in the wall gets no wires
        twos = len(here & {"R2", "R202"})
        want = {"1803581": 1, "XHP-2": twos, "XHP-4": fours, "SXH-001T-P0.6": 2 * twos + 4 * fours, "SPC02SYAN": 1, "CD-02-05-247-N": len(here & LIVE_TABS), "F9052H-3.2": len(here & LIVE_TABS), "24432": 1, "25509": len(HOLES) - 1,
                "29311": len(here & LIVE_TABS) + 2 * twos + 2 * len(HOLES), "120-SA": 1}
        assert {m: int(row[v]) for m, row in count.items() if m != "1569-22-1-0500-001-1-TS"} == want, v  # the wire goes by length


def short_pads(rows: list[dict]) -> list[str]:
    """Pads for a live tab that stand out less than 3 mm (the circuit's section 6a), or that have a hole. The largest body, by hand: 16.51 x 10.67 mm (Infineon PG-TO220-3-U05; onsemi 221AB is smaller)."""
    out = []
    for row in rows:
        if m := re.match(r"insulating pad, ([\d.]+) x ([\d.]+) mm(, no hole)?", row["item"]):
            least = min((float(m[1]) - 16.51) / 2, (float(m[2]) - 10.67) / 2)
            out += [f"{row['mpn']}: stands out {least:.1f} mm"] * (least < 3) + [f"{row['mpn']}: has a hole"] * (not m[3])
        elif "pad" in row["item"]:
            out.append(f"{row['mpn']}: no size")
    return out


def test_the_pads_stand_out_3_mm_round_the_tabs():
    with (BOARD / "fittings.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    assert [set(re.findall(r"\w+", row["for"])) for row in rows if "pad" in row["item"]] == [LIVE_TABS]
    assert short_pads(rows) == []
    for row in rows:
        row["item"] = row["item"].replace("24.13 x 19.05 mm, no hole", "19.05 x 12.7 mm")  # the pad named here before
    assert short_pads(rows) == ["CD-02-05-247-N: stands out 1.0 mm", "CD-02-05-247-N: has a hole"]


def housing_wrong(nets: dict[str, set[str]], parts: dict[str, dict]) -> list[str]:
    """LG meets the housing at H1 and nowhere else: what else on the housing or in a hole is on a net, or has copper."""
    net = {p: name.rsplit("/", 1)[-1] for name, pins in nets.items() for p in pins}
    on = lambda ref: {p: n for p, n in net.items() if p.split(".")[0] == ref}  # noqa: E731
    holes = {r for r in parts if re.match(r"H\d", r) or "MountingHole" in parts[r]["footprint"]}
    out = [f"{r}: a hole in the {'drawing' if r in holes else 'list'} only" for r in sorted(holes ^ HOLES)]
    out += [f"H1 is on {n or 'nothing'}, not on LG" for n in [on("H1").get("H1.1")] if n != "LG"]
    out += [f"{p} is on {n}: a second joint with the housing" for r in sorted(holes - {"H1"}) for p, n in on(r).items()]
    for r in sorted(holes):
        place = "MountingHole:MountingHole_3.2mm_M3" + ("_Pad" if r == "H1" else "")  # the bare one has no copper
        if parts[r]["footprint"] != place:
            out.append(f"{r}: its place is {parts[r]['footprint']}, not {place}")
    for k in range(1, 8):  # the shell would be a fifth pin
        out += [f"{p}: the shell of J{k} is drawn on {n}" for p, n in on(f"J{k}").items() if p.split(".")[1] not in "1234"]
    return out


@needs_kicad
def test_the_ground_meets_the_housing_at_h1_only(drawing):
    assert HOLES == {"H1", "H2", "H3", "H4"}
    assert housing_wrong(drawing[0], drawing[1]) == []
    assert "H1" not in {r for out in LEFT_OUT.values() for r in out}


def left_floating(drawing, left_out: set[str], shunts: dict[str, str]) -> list[str]:
    """Inputs of fitted chips that nothing fitted holds. shunts: what each link joins, as "1-2"."""
    nets, _, functions = drawing
    joined = [set(pins) for pins in nets.values()]
    for link, poles in shunts.items():
        a, b = (next(n for n in joined if f"{link}.{k}" in n) for k in poles.split("-"))
        if a is not b:
            joined.remove(a)
            joined.remove(b)
            joined.append(a | b)
    loose = []
    for pins in joined:
        there = {p for p in pins if p.split(".")[0] not in left_out and not p.startswith(("TP", "JP"))}
        loose += [p for p in there if re.match(r"[UQ]", p) and re.match(r"(IN|G$|SENSE|CT|~|ADJ)", functions[p]) and "RESET" not in functions[p] and not {q for q in there if q.split(".")[0] != p.split(".")[0] or "OUT" in functions[q]}]
    return sorted(loose)


def fitted_wrong(rows: dict[str, dict[str, str]]) -> list[str]:
    """WELFARE. R90 beside Q7 to Q10, or R290 beside Q207 to Q210, bridges the marks: any unit lights, unchecked. Also: what the hand's variants say."""
    out = []
    for variant, left_out in LEFT_OUT.items():
        here = {r for r, row in rows.items() if row[variant] == "yes"}
        out += [f"{variant}: {link} beside {q}" for link, qs in LINKS.items() if link in here for q in sorted(qs & here)]
        out += [f"{variant}: {r} is {'fitted' if r in here else 'left out'}" for r in sorted((set(rows) - here) ^ left_out)]
    return out


def test_no_variant_bridges_the_marks():
    rows = table()
    assert all(row[v] in ("yes", "no") for row in rows.values() for v in LEFT_OUT)
    assert fitted_wrong(rows) == []


@needs_kicad
def test_the_board_is_whole_in_each_variant(drawing):
    nets, parts, _ = drawing
    assert {r for r, p in parts.items() if "dnp" in p["flags"]} == LEFT_OUT["default"], "the drawing crosses out what the default leaves out"
    net = {p: pins for pins in nets.values() for p in pins}
    for variant, out in LEFT_OUT.items():
        for jp2 in ("1-2", "2-3", "2-2"):  # 2-2: no shunt
            assert left_floating(drawing, out, {"JP2": jp2}) == [], (variant, jp2)
        # each row's level reaches EN through the link or through all four switches; "marks" leaves row 2 without either: dark, whatever JP2 says
        for (link, switches), marks in zip(LINKS.items(), (MARKS1, MARKS2)):
            ways = (link not in out) + (not switches & out and not marks & out)
            assert ways == (0 if (variant, link) == ("marks", "R290") else 1), (variant, link)
    assert left_floating(drawing, ROW2_UNITS | {"R94", "C11", "D8"}, {"JP2": "1-2"}) == ["U8.3", "U8.6"], "this test sees a loose input"
    # the link puts row 2's supply on 5 V or on ground, and nothing else hangs on it
    assert {"U3.1", "U9.1", "U2.8", "U4.1", "U4.4"} <= net["JP2.1"] and "J7.4" in net["JP2.3"]
    assert {p.split(".")[0] for p in net["JP2.2"]} == {"JP2", "U202", "R214", "C212", "U210", "R220", "R280", "R284", "R286", "R295", "R297", "D207", "D208", "U207", "U208", "C214", "C215"}


def level(sources: list[tuple[float, float]]) -> float:
    """The voltage of a node that hangs on these (volts, ohms)."""
    return sum(v / r for v, r in sources) / sum(1 / r for _, r in sources)


def gates_low(marks: float, lost: frozenset[str] = frozenset()) -> dict[str, bool]:
    """Which of row 1's four switches are on, by sums with the hand's values, ideal comparators, 5.0 V.

    marks: the ohms from pin 4 of the first socket to ground. lost: parts that are not there (open). An input that nothing holds is
    taken to stand where it says "good"."""
    rail, air = 5.0, 1e12
    ohms = lambda r, v: air if r in lost else v  # noqa: E731
    chain = marks + 3 * air * bool(lost & {"R91", "R92", "R93"})
    tap = level([(rail, ohms("R80", 10e3)), (0, ohms("R81", 2.49e3)), (0, ohms("R82", 1e3) + chain)])
    volts = tap * chain / (ohms("R82", 1e3) + chain)
    out = {}
    for chip, feed, high, low in (("U7", "R83", ("R84", "R85", "Q7", "R88"), ("R86", "R87", "Q9", "R101")), ("U8", "R94", ("R95", "R96", "Q8", "R99"), ("R97", "R98", "Q10", "R103"))):
        upper = level([(rail, ohms(high[0], 100e3)), (0, ohms(high[1], 13.3e3))])
        lower = level([(rail, ohms(low[0], 100e3)), (0, ohms(low[1], 9.76e3))])
        for (_, _, q, r_out), good in ((high, volts < upper), (low, volts > lower)):
            out[q] = not lost & {chip, q, r_out} and (feed in lost or good)
    return out


RIGHT, SHORT = 3e3, {"one is shorted": 2e3, "all are shorted": 1.0}
WRONG = {"one is 47 kohm": 49e3, "one is missing": 1e12, **SHORT}


def test_marks_light_when_right_and_are_dark_when_wrong():
    assert all(all(gates_low(v).values()) for v in (RIGHT, RIGHT * 1.01, RIGHT * 0.99))
    for what, ohms in WRONG.items():  # and the test at fitting looks at these gates, both ways
        assert {q for q, on in gates_low(ohms).items() if not on} == ({"Q9", "Q10"} if what in SHORT else {"Q7", "Q8"}), what


def test_no_single_lost_part_lets_a_wrong_mark_light_and_the_readme_names_the_pairs():
    """The half-fitted board, R90 out. One part lost: a wrong mark is dark, or the lamp is dark even with right ones. Two lost, one in each way: these can light, and the README has to say so."""
    row1 = sorted(MARKS1)
    # a loss that is dark with right marks too (R82, say) shows itself and is not counted
    lit = lambda lost: all(gates_low(RIGHT, frozenset(lost)).values()) and any(all(gates_low(v, frozenset(lost)).values()) for v in WRONG.values())  # noqa: E731
    assert [p for p in row1 if lit({p})] == []
    pairs = {(a, b) for a in row1 for b in row1 if a < b and lit({a, b})}
    assert {frozenset(p) for p in pairs} == {frozenset(p) for p in (("R83", "R94"), ("R83", "R96"), ("R83", "R97"), ("R85", "R94"), ("R85", "R96"), ("R86", "R94"), ("R86", "R97"))}
    readme = (BOARD / "README.md").read_text()
    assert "R83, R85 or R86" in readme and "R94, R96 or R97" in readme
    assert not lit({"U7", "U8"}) and not lit(MARKS1), "chips missing, or all: dark"


def test_the_slip_is_told_where_it_is_read():
    """R90 left in beside the marks: at the part, in the silkscreen's text, in the test at fitting, in the README."""
    said = {n: (BOARD / f"{n}.kicad_sch").read_text() for n in ("trigger", "lamp-driver", "marks1", "marks2")}
    for link, page in (("R90", "marks1"), ("R290", "marks2")):
        assert f"{link} ONLY WITHOUT MARKS" in said["trigger"] and f"{link}: NO MARKS ONLY. MARKS: TAKE OUT" in said["lamp-driver"]
        assert f"{link} MUST BE OUT" in said[page] and f"{link} LEFT IN shows here" in said[page]
        assert "ONLY WITHOUT MARKS" in table()[link]["note"]
    readme = (BOARD / "README.md").read_text()
    assert "Never R90 beside Q7 to Q10, never R290 beside Q207 to Q210" in readme and "R90 left in" in readme


# ---- and it can fail: faults put into the drawing and into the parts' table ------------------------------------------------------------

def broken(tmp_path: Path, page: str, old: str, new: str) -> Path:
    folder = tmp_path / "board"
    shutil.copytree(BOARD, folder, ignore=shutil.ignore_patterns("*.py", "__pycache__"))
    text = (folder / page).read_text()
    assert text.count(old) == 1, f"{old!r} stands {text.count(old)} times in {page}"
    (folder / page).write_text(text.replace(old, new))
    return folder


def wire(a: tuple[float, float], b: tuple[float, float]) -> str:
    return "(wire (pts " + " ".join(f"(xy {round(x * 2.54, 4):g} {round(y * 2.54, 4):g})" for x, y in (a, b)) + ")"


def balanced(text: str, start: int) -> str:
    """The whole expression that opens at start."""
    depth = 0
    for m in re.finditer(r'"(?:[^"\\]|\\.)*"|[()]', text[start:]):
        depth += {"(": 1, ")": -1}.get(m.group(), 0)
        if depth == 0:
            return text[start:start + m.end()]
    raise AssertionError("not closed")


@needs_kicad
def test_a_cut_wire_is_named(tmp_path):
    """The wire from the first half of limit 2 to its resistor ends short: the half no longer limits."""
    folder = broken(tmp_path, "input.kicad_sch", wire((54, 40), (62, 40)), wire((54, 40), (61, 40)))
    assert differences(export(folder, tmp_path)[0]) == ["N3A is in pieces: cut off are R21.1"]


@needs_kicad
def test_a_wrong_joint_is_named(tmp_path):
    """The adjust pin's wire of the second half runs on to its output: limit 2 is gone."""
    folder = broken(tmp_path, "input.kicad_sch", wire((50, 63), (50, 65)), wire((50, 63), (54, 63)) + ' (stroke (width 0) (type default))) ' + wire((54, 63), (54, 60)) + ' (stroke (width 0) (type default))) ' + wire((50, 63), (50, 65)))
    assert [d for d in differences(export(folder, tmp_path)[0]) if d.startswith("joined")] == ["joined and should not be: VC (C2.1 J209.1 J9.1 ...) with N3B (R22.1 TP3.1 U12.2)"]


@needs_kicad
def test_swapped_pins_and_a_wrong_value_are_named(tmp_path):
    """The transistor with the gate and drain of another package, and a row's resistor of a tenth."""
    text = (BOARD / "row1.kicad_sch").read_text()
    start = text.index('(symbol "NMOS_TO220_1_1"')
    end = text.index("(embedded_fonts no)", start)
    body = text[start:end]
    swapped = body.replace('(number "1"', '(number "x"').replace('(number "2"', '(number "1"').replace('(number "x"', '(number "2"')
    assert swapped != body
    folder = broken(tmp_path, "row1.kicad_sch", body, swapped)
    page = folder / "row1.kicad_sch"
    assert page.read_text().count('"Value" "0.33 Ω"') == 1
    page.write_text(page.read_text().replace('"Value" "0.33 Ω"', '"Value" "0.033 Ω"'))
    nets, parts, functions = export(folder, tmp_path)
    found = differences(nets)
    assert any("LD1" in d and "Q1.1" in d for d in found) and any("G1" in d and "Q1.2" in d for d in found), found
    assert parts["R3"]["value"] != by_ref(VALUES)["R3"]
    with pytest.raises(AssertionError, match="R3"):
        test_every_value_is_the_documents((nets, parts, functions))


@needs_kicad
def test_r24_bridged_is_named(tmp_path):
    """A wire over R24: the 5 V rail hangs on R4 alone."""
    end = wire((117, 52), (121, 52))
    folder = broken(tmp_path, "input.kicad_sch", end, end + " (stroke (width 0) (type default))) " + wire((121, 52), (125, 52)))
    found = differences(export(folder, tmp_path)[0])
    assert any(d.startswith("joined and should not be: ") and "V5 (" in d and "N24 (" in d for d in found), found


@needs_kicad
def test_u9_left_out_is_named(tmp_path):
    """The second shunt is not drawn: with U3 lost, nothing would hold 5 V."""
    text = (BOARD / "input.kicad_sch").read_text()
    at = text.index('(property "Reference" "U9"')
    start = text.rindex("(symbol (lib_id", 0, at)
    whole = balanced(text, start)
    folder = broken(tmp_path, "input.kicad_sch", whole, "")
    nets, parts, _ = export(folder, tmp_path)
    assert "U9" not in parts
    assert [d for d in differences(nets) if "U9" in d] == [f"U9.{n} is in the list and not in the drawing" for n in (1, 2, 3)]


@needs_kicad
def test_l1_bridged_is_named(tmp_path):
    """A wire over the choke: a contact that lets go fast reaches limit 2."""
    end = wire((36, 50), (37, 50))
    folder = broken(tmp_path, "input.kicad_sch", end, end + " (stroke (width 0) (type default))) " + wire((32, 50), (36, 50)))
    found = differences(export(folder, tmp_path)[0])
    assert any(d.startswith("joined and should not be: ") and "ND (" in d and "NL (" in d for d in found), found


def test_r90_in_the_marks_variant_is_named(draw):
    """The unsafe slip: the test names it, and the script draws nothing from such a table."""
    for link, variant, first in (("R90", "marks", "Q10"), ("R290", "both", "Q207")):
        rows = {r: dict(row) for r, row in table().items()}
        rows[link][variant] = "yes"
        assert f"{variant}: {link} beside {first}" in fitted_wrong(rows)
        with pytest.raises(AssertionError, match=f"variant {variant}: {link} is fitted beside"):
            draw.draw(rows)


@needs_kicad
def test_q8s_gate_on_q10s_comparator_is_named(tmp_path):
    """Q8 listens to the comparator of Q10: way 2 no longer asks whether a mark is missing."""
    text = (BOARD / "marks1.kicad_sch").read_text()
    at = f"(at {round(92 * 2.54, 4):g} {round(88 * 2.54, 4):g} 270)"
    assert text.count('(global_label "GQ8" (shape passive) ' + at) == 1
    folder = broken(tmp_path, "marks1.kicad_sch", '(global_label "GQ8" (shape passive) ' + at, '(global_label "GQ10" (shape passive) ' + at)
    assert differences(export(folder, tmp_path)[0]) == ["joined and should not be: GQ10 (Q10.1 R103.2 R104.1 ...) with GQ8 (Q8.1)", "GQ8 is in pieces: cut off are Q8.1"]


@needs_kicad
def test_a_second_hole_on_the_ground_is_named(draw, tmp_path):
    """H2 gets a plated pad and is joined to LG: two ways into the housing, and lamp current can run through it."""
    text = (BOARD / "input.kicad_sch").read_text()
    whole = balanced(text, text.rindex("(symbol (lib_id", 0, text.index('(property "Reference" "H2"')))
    x, y = re.search(r"\(at ([\d.]+) ([\d.]+) 0\)", whole).groups()
    joined = whole.replace(':HOLE"', ':HOLE_PAD"').replace("MountingHole_3.2mm_M3", "MountingHole_3.2mm_M3_Pad")
    folder = broken(tmp_path, "input.kicad_sch", whole, joined + f' (global_label "LG" (shape passive) (at {x} {y} 0) (effects (font (size 1.27 1.27)) (justify left)) (uuid "00000000-0000-4000-8000-000000000001"))')
    nets, parts, _ = export(folder, tmp_path)
    assert differences(nets) == ["H2.1 is in the drawing and not in the list"]
    assert housing_wrong(nets, parts) == ["H2.1 is on LG: a second joint with the housing", "H2: its place is MountingHole:MountingHole_3.2mm_M3_Pad, not MountingHole:MountingHole_3.2mm_M3"]


@needs_kicad
def test_copper_in_a_bare_hole_is_named(draw, tmp_path):
    """Only H2's footprint is wrong: the drawing's nets do not show it, its screw could still join a plane to the housing."""
    rows = {r: dict(row) for r, row in table().items()}
    rows["H2"]["footprint"] = rows["H1"]["footprint"]
    for name, text in draw.draw(rows)[0].items():
        (tmp_path / name).write_text(text)
    nets, parts, _ = export(tmp_path, tmp_path)
    assert differences(nets) == []
    assert housing_wrong(nets, parts) == ["H2: its place is MountingHole:MountingHole_3.2mm_M3_Pad, not MountingHole:MountingHole_3.2mm_M3"]


WRONG_PARTS = {  # the reviews', which the tests let through before: what is changed in the parts' table, and what has to be said
    "R22 is a part of 0.33 ohm": ("R22", {"mpn": "CRM2512-FX-R330ELF"}, ["R22: CRM2512-FX-R330ELF is bought, the hand's list has ERJ-1TRQF3R3U", "R22: CRM2512-FX-R330ELF is 0.33, the drawing says 3.3 Ω"]),
    "U12 is the small LM317L": ("U12", {"mpn": "LM317LBZ"}, ["U12: LM317LBZ is bought, the hand's list has LM317BTG", "U12: nobody wrote down which place LM317LBZ needs"]),
    "U202 is the 5 V amplifier": ("U202", {"mpn": "TLV9002IDR"}, ["U202: TLV9002IDR is bought, the hand's list has TLV9302IDR", "U202: nobody wrote down which place TLV9002IDR needs"]),
    "R12 is a part of 10 kohm": ("R12", {"mpn": "ERJ-3EKF1002V"}, ["R12: ERJ-3EKF1002V is bought, the hand's list has ERJ-3EKF1001V", "R12: ERJ-3EKF1002V is 10000, the drawing says 1 kΩ"]),
    "R21 has a place of 0603": ("R21", {"footprint": "Resistor_SMD:R_0603_1608Metric"}, ["R21: ERJ-1TRQF3R3U needs R_2512_6332Metric, its place is Resistor_SMD:R_0603_1608Metric"]),
    "R22 has R3's number at the seller": ("R22", {"digikey": "118-CRM2512-FX-R330ELFCT-ND"}, ["R22: 118-CRM2512-FX-R330ELFCT-ND at DigiKey, the hand's list has PT3.3YCT-ND"]),
    # the re-check's two: on both parts that share the number
    "R21 and R22 have a wrong number at the seller": ("R21 R22", {"digikey": "P.33AJCT-ND"}, [f"{r}: P.33AJCT-ND at DigiKey, the hand's list has PT3.3YCT-ND" for r in ("R21", "R22")]),
    "U11 and U12 have the small LM317L's number at the seller": ("U11 U12", {"digikey": "LM317LBZGOS-ND"}, [f"{r}: LM317LBZGOS-ND at DigiKey, the hand's list has LM317BTGOS-ND" for r in ("U11", "U12")]),
}


@needs_kicad
@pytest.mark.parametrize("what", WRONG_PARTS)
def test_a_wrong_part_is_named(what, draw, tmp_path):
    refs, change, said = WRONG_PARTS[what]
    rows = {r: dict(row) for r, row in table().items()}
    for ref in refs.split():
        assert all(rows[ref][k] != v for k, v in change.items())
        rows[ref] |= change
    files, _ = draw.draw(rows)
    for name, text in files.items():
        (tmp_path / name).write_text(text)
    found = bought_wrong(export(tmp_path, tmp_path)[1])
    assert sorted(found) == sorted(said)  # this, and nothing else


def test_the_hands_list_counts_each_pin_once():
    twice = [p for p, n in Counter(p for pins in [*NETS.values(), OPEN] for p in pins).items() if n > 1]
    assert twice == []
