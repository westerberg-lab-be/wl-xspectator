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
F1 2 A | D1 B2100 | D2 D5 5.0SMDJ36CAS | D3 SMBJ36CA | D4 MMSD4148 | C1 220 µF | C2 1000 µF | U1A U1B LM317B | R1A R1B 3.3 Ω
R2 R202 8.2 Ω | R3 R203 0.33 Ω | R4 2.2 kΩ | R5 10 kΩ | R6 10 kΩ | R7 1.5 kΩ | R8 100 kΩ | R9 4.3 kΩ | R10 150 kΩ | R11 14.3 kΩ | R12 1 kΩ
R13 R213 1 kΩ | R14 R214 330 kΩ | R15 R215 100 Ω | R16 R216 100 kΩ | R17 430 kΩ | R18 10 kΩ | R19 2 Ω
C3 100 nF | C4 C6 1 nF | C5 C205 2.2 nF | C7 10 nF | U2 U202 TLV9302 | U3 LM4040, 5.0 V | U4 TPS3808G01 | Q1 Q201 IRL540N
R41 R241 1.5 kΩ | R42 R45 R46 R49 R242 R245 R246 R249 10 kΩ | R43 R44 R47 R48 R243 R244 R247 R248 294 Ω | U5 U205 TLV1704
R80 R280 10 kΩ | R81 R281 2.49 kΩ | R82 R282 1 kΩ | R83 R283 100 kΩ | R84 20 kΩ | R85 360 Ω | R86 2.05 kΩ | C9 C209 1 nF | U7 TLV1704
"""
# The document gives no value for these; from tools/simulate_lamp.py (check_parts), or not in the circuit at all (the notes say why).
VALUES_ELSEWHERE = """
R50 R51 R52 R53 R250 R251 R252 R253 10 kΩ | R60 R61 R62 R63 R260 R261 R262 R263 100 kΩ | C8 4.7 nF | R70 100 kΩ | R71 6.2 kΩ | R72 1 kΩ | R73 10 kΩ
R87 R88 R287 R288 10 kΩ | R89 R90 R289 R290 100 kΩ | R91 R92 R93 R291 R292 R293 0 Ω
R75 100 kΩ | R76 6.2 kΩ | R78 1 kΩ | C10 4.7 nF | U8 TLV9302
R20 100 kΩ | R74 4.7 MΩ | R301 R302 100 kΩ | R303 330 kΩ | Q202 2N7002
"""
BOUGHT = {"U1A": "LM317BTG", "R1A": "ERJ-1TRQF3R3U", "R2": "HS258R2J", "R3": "CRM2512-FX-R330ELF", "Q1": "IRL540NPBF", "U2": "TLV9302IDR", "U3": "LM4040D50IDBZR", "U4": "TPS3808G01QDRVRQ1",
          "D1": "B2100-13-F", "D2": "5.0SMDJ36CAS", "D5": "5.0SMDJ36CAS", "R19": "AC05000002008JAC00", "D3": "SMBJ36CA", "D4": "MMSD4148T1G", "F1": "0451002.MRL", "C2": "UHE1J102MHD", "C1": "UHE1J221MPD", "R4": "CRCW25122K20FKEG",
          "J7": "219A-04MAF", "J1": "219A-04FAR", "U5": "TLV1704AIPWR", "U7": "TLV1704AIPWR"}
UNDER_36_V = {"U3": "it makes the 5 V rail itself, behind R4 (2.2 kohm)", "U4": "7 V at most: its supply is that rail, its SENSE is behind R17 (430 kohm)",
              "R19": "2 ohm in series: 0.9 A put 1.8 V over it; only a surge of under a millisecond puts more"}
ON_THE_WALL = {"J1", "J2", "J3", "J4", "J5", "J6", "J7", "R2", "R202"}
COMPARISON = {"U5", "U205", "U8", "R75", "R76", "R78", "C10", *(f"R{n + k}" for k in (0, 200) for n in (*range(41, 54), *range(60, 64)))}
MARKS = {"U7", "R72", "C8", "C9", "C209", "R84", "R85", "R86", *(f"R{n + k}" for k in (0, 200) for n in (*range(80, 84), *range(87, 94)))}
WAIVED: dict[str, str] = {}  # the rule check's kinds that are let through, with the reason; none is


def by_ref(text: str) -> dict[str, str]:
    out = {}
    for item in re.split(r"[|\n]", text):
        refs, rest = [], item.split()
        while rest and re.fullmatch(r"[A-Z]+\d+[AB]?", rest[0]) and len(rest) > 1:
            refs.append(rest.pop(0))
        out |= {r: " ".join(rest) for r in refs}
    return out


def read_hand() -> tuple[dict[str, set[str]], set[str], dict[str, str], dict[str, str]]:
    """The hand's nets as {name: {"part.number"}}, the pins joined to nothing, the drawing's names, and each named pin's function."""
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
    for text in (HAND / "connections.txt").read_text().splitlines():
        text = text.split("#")[0].strip()
        if text:
            net, pins = text.split(":")
            nets.setdefault(net, set()).update(pin(p) for p in pins.split())
    return nets, nets.pop("open"), names, functions


NETS, OPEN, NAMES, FUNCTIONS = read_hand()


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
    for ref in {p.split(".")[0] for p in said if re.match(r"(R|C|F1|D2|D3|D5)", p)} - {"C1", "C2"}:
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
    want = {NAMES.get(r, r): v for r, v in (by_ref(VALUES) | by_ref(VALUES_ELSEWHERE)).items()}
    assert {r: (v, drawn.get(r)) for r, v in want.items() if drawn.get(r) != v} == {}
    assert {r for r in drawn if r not in want and not re.match(r"(J|JP|TP)\d", r)} == set(), "parts whose value nobody wrote down by hand"
    assert {r: drawing[1][NAMES.get(r, r)]["Manufacturer Part Number"] for r in BOUGHT} == BOUGHT


@needs_kicad
def test_every_part_can_be_bought_placed_and_stands_36_volts(drawing):
    parts, wrong = drawing[1], []
    for ref, p in parts.items():
        if ref.startswith("TP"):  # a pad of copper: nothing to buy, nothing to break down
            continue
        wrong += [f"{ref}: no {k}" for k in ("Manufacturer", "Manufacturer Part Number", "DigiKey Part Number", "Stands V") if not p.get(k)]
        if p.get("DigiKey Number Read There") not in ("yes", "no"):  # "no": written by DigiKey's pattern; the README lists them
            wrong.append(f"{ref}: nobody says whether its DigiKey number was read")
        if bool(p["footprint"]) == (ref in ON_THE_WALL):
            wrong.append(f"{ref}: its footprint is {p['footprint']!r}")
        if float(p["Stands V"] or 0) < 36 and ref not in UNDER_36_V:
            wrong.append(f"{ref} stands {p['Stands V']} V")
    assert wrong == []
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
            pads = set(re.findall(r'\(pad "([^"]+)"', (library / f"{lib}.pretty/{name}.kicad_mod").read_text()))
            if pads != pins[ref]:
                wrong[ref] = (p["footprint"], pads ^ pins[ref])
    assert wrong == {}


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


@needs_kicad
def test_the_board_is_whole_with_each_check_and_without(drawing):
    nets, parts, _ = drawing
    left_out = {r for r, p in parts.items() if "dnp" in p["flags"]}
    assert left_out == MARKS | COMPARISON | {"J4", "J5", "J6"}, "what is not fitted by default"
    assert {r for r, row in table().items() if row["check"] == "marks"} == MARKS and {r for r, row in table().items() if row["check"] == "comparison"} == COMPARISON
    for one, two in ((False, False), (True, False), (False, True), (True, True)):
        out = {"J4", "J5", "J6"} | (set() if one else MARKS) | (set() if two else COMPARISON)
        for jp1 in ("1-2", "2-3", "2-2"):  # 2-2: no shunt
            for jp3 in ("1-2", "2-3", "2-2"):
                assert left_floating(drawing, out, {"JP1": jp1, "JP3": jp3}) == [], (one, two, jp1, jp3)
    assert left_floating(drawing, out | {"R73"}, {"JP3": "2-2"}) == ["U4.4"], "this test sees a loose input"
    net = {p: pins for pins in nets.values() for p in pins}
    # the links: 5 V or the marks' word, then that or the comparison's word, then MR with the resistor that says dark
    assert "R4.2" in net["JP1.1"] and net["JP1.2"] == {"JP1.2", "JP3.1", "R75.1"} and net["JP3.2"] == {"JP3.2", "U4.4", "R73.1"}
    assert net["JP1.3"] == {"JP1.3", "R72.2"} and net["JP3.3"] == {"JP3.3", "R78.2"} and "R73.2" in net["U4.5"]
    # row 2's link feeds its reference's switch and what its two checks need to say "bad", and nothing else
    assert net["JP2.2"] == {"JP2.2", "R301.1", "R302.1", *(f"R{n}.1" for n in (250, 251, 252, 253, 280, 287, 288))}


def level(sources: list[tuple[float, float]]) -> float:
    """The voltage of a node that hangs on these (volts, ohms)."""
    return sum(v / r for v, r in sources) / sum(1 / r for _, r in sources)


@pytest.mark.parametrize("jp1, jp3, marks, comparison, lit", [
    ("1-2", "1-2", None, None, True), ("1-2", "1-2", "bad", "bad", True), ("2-3", "1-2", "good", None, True), ("2-3", "1-2", "bad", None, False), ("2-3", "1-2", None, None, False),
    ("1-2", "2-3", None, "good", True), ("1-2", "2-3", None, "bad", False), ("1-2", "2-3", None, None, False), ("2-3", "2-3", "good", "good", True), ("2-3", "2-3", "bad", "good", False),
    ("2-3", "2-3", "good", "bad", False), ("2-3", "2-3", None, "good", False), ("", "1-2", "good", "good", False), ("", "2-3", "good", "good", False), ("1-2", "", "good", "good", False), ("2-3", "", "good", "good", False)])
def test_the_links_do_what_their_table_says(jp1, jp3, marks, comparison, lit):
    """By sums, with the hand's values: 5 V, ideal amplifiers, "good" = every comparator at 0.1 V (ASSUMED), "bad" = one of the eight let go, None = not fitted."""
    def answer(state: str | None, feed: float, comparators: int) -> float | None:
        if state is None:
            return None
        n = comparators - (state == "bad")
        total = level([(0.1, 100e3)] * n + [(5, 110e3)] * (state == "bad"))
        return 5.0 if feed * 6.2 / 106.2 > total else 0.0

    load = [(0, 106.2e3)] if comparison else []
    first = {"1-2": 5.0, "2-3": answer(marks, 5, 4), "": None}[jp1]
    at_mr = [(0, 10e3)] if jp3 == "1-2" else []
    okm = 5.0 if jp1 == "1-2" else level([(first, 1e3), *load, *at_mr]) if first is not None else 0.0
    second = answer(comparison, okm, 8)
    mr = {"1-2": okm, "2-3": 0.0 if second is None else level([(second, 1e3), (0, 10e3)]), "": 0.0}[jp3]
    assert (mr > 0.7 * 5) == lit and (lit or mr < 0.3 * 5)  # MR's levels: 0.3 and 0.7 of its supply (its sheet)


# ---- and it can fail: three faults put into the drawing ------------------------------------------------------------

def broken(tmp_path: Path, page: str, old: str, new: str) -> Path:
    folder = tmp_path / "board"
    shutil.copytree(BOARD, folder, ignore=shutil.ignore_patterns("*.py", "__pycache__"))
    text = (folder / page).read_text()
    assert text.count(old) == 1, f"{old!r} stands {text.count(old)} times in {page}"
    (folder / page).write_text(text.replace(old, new))
    return folder


def wire(a: tuple[float, float], b: tuple[float, float]) -> str:
    return "(wire (pts " + " ".join(f"(xy {round(x * 2.54, 4):g} {round(y * 2.54, 4):g})" for x, y in (a, b)) + ")"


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


def test_the_hands_list_counts_each_pin_once():
    twice = [p for p, n in Counter(p for pins in [*NETS.values(), OPEN] for p in pins).items() if n > 1]
    assert twice == []
