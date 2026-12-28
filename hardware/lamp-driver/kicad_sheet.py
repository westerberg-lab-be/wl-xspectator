"""Write KiCad 10 schematic files from a drawing in grid units, and say where two things on a page overlap.

Everything is placed on a grid of 2.54 mm. No symbol is ever turned or mirrored: a part that lies has a symbol of its
own (R_H beside R_V), so what a pin's place is needs one line of arithmetic and no guess about KiCad's rotations.
Every identifier is made from the thing's own name, so the same input gives the same bytes.

One trap of the format, which wl-sync's hardware/gen/kicad_sch.py wrote down: the symbols inside a schematic are keyed
by library and name ("lamp-driver:R_V"), their units by the bare name ("R_V_1_1"). Any other way KiCad reads the file
without a word and joins the wrong pins.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field

G = 2.54  # mm, the grid
SIZE = 1.27  # mm, the ordinary text
CHAR = 0.93  # a letter's width over its height, on the wide side for KiCad's own font
# the parts table's columns that go into each symbol as hidden fields
FIELDS = {"Manufacturer": "maker", "Manufacturer Part Number": "mpn", "DigiKey Part Number": "digikey", "DigiKey Number Read There": "digikey_read", "Rating": "rating", "Stands V": "stands_V", "Fitted In": "fitted_in", "Fitted By": "fitted_by", "Assembly Note": "assembly"}


def uid(*names) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "wl-xspectator/lamp-driver/" + "/".join(map(str, names))))


def mm(v: float) -> str:
    return f"{round(v * G, 4):g}"


def esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def font(size: float = SIZE, just: str = "", bold: bool = False, hide: bool = False, color: str = "") -> str:
    j = f" (justify {just})" if just not in ("", "middle") else ""
    c = f" (color {color} 1)" if color else ""
    return f"(effects (font (size {size:g} {size:g}){' (bold yes)' if bold else ''}{c}){j}{' (hide yes)' if hide else ''})"


# ---- symbols ---------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Pin:
    number: str
    name: str
    x: float   # grid, y counts down as on the page
    y: float
    side: str  # which side of the body it stands on: l, r, t, b
    kind: str = "passive"


@dataclass(frozen=True)
class Symbol:
    """units: {unit number: (graphics, pins, body box)}; graphics in grid units, y down."""

    name: str
    prefix: str
    units: dict
    what: str
    names: bool = False     # show the pins' names
    numbers: bool = True
    power: bool = False


def line(*pts, w: float = 0.2) -> str:
    return "(polyline (pts " + " ".join(f"(xy {mm(x)} {mm(-y)})" for x, y in pts) + f") (stroke (width {w}) (type default)) (fill (type none)))"


def shape(*pts, w: float = 0.2) -> str:
    return "(polyline (pts " + " ".join(f"(xy {mm(x)} {mm(-y)})" for x, y in pts) + f") (stroke (width {w}) (type default)) (fill (type outline)))"


def box(x0, y0, x1, y1, w: float = 0.25) -> str:
    return f"(rectangle (start {mm(x0)} {mm(-y0)}) (end {mm(x1)} {mm(-y1)}) (stroke (width {w}) (type default)) (fill (type none)))"


def circle(x, y, r, w: float = 0.2) -> str:
    return f"(circle (center {mm(x)} {mm(-y)}) (radius {mm(r)}) (stroke (width {w}) (type default)) (fill (type none)))"


def word(s, x, y, size: float = 1.0) -> str:
    return f'(text "{esc(s)}" (at {mm(x)} {mm(-y)} 0) {font(size)})'


def symbol_text(s: Symbol, lib: str = "") -> str:
    """The symbol's definition; with a library's name it is the copy that a schematic carries."""
    ang = {"l": 0, "r": 180, "t": 270, "b": 90}
    out = [f'(symbol "{lib + ":" if lib else ""}{s.name}"' + (" (power global)" if s.power else ""),
           f"(pin_numbers (hide {'no' if s.numbers else 'yes'}))", f"(pin_names (offset 0.6){'' if s.names else ' (hide yes)'})",
           "(exclude_from_sim no) (in_bom yes) (on_board yes)",
           f'(property "Reference" "{s.prefix}" (at 0 0 0) {font()})', f'(property "Value" "{esc(s.name)}" (at 0 0 0) {font()})',
           f'(property "Footprint" "" (at 0 0 0) {font(hide=True)})', f'(property "Datasheet" "" (at 0 0 0) {font(hide=True)})',
           f'(property "Description" "{esc(s.what)}" (at 0 0 0) {font(hide=True)})']
    for unit, (graphics, pins, _) in s.units.items():
        out.append(f'(symbol "{s.name}_{unit}_1"')
        out += graphics
        for p in pins:
            # the pin's own length is the distance from its end to the body
            b = s.units[unit][2]
            length = {"l": b[0] - p.x, "r": p.x - b[2], "t": b[1] - p.y, "b": p.y - b[3]}[p.side]
            out.append(f'(pin {p.kind} line (at {mm(p.x)} {mm(-p.y)} {ang[p.side]}) (length {mm(max(length, 0))}) (name "{esc(p.name)}" {font(1.0)}) (number "{p.number}" {font(0.9)}))')
        out.append(")")
    out.append("(embedded_fonts no) )")
    return "\n".join(out)


def library(symbols: dict[str, Symbol]) -> str:
    return '(kicad_symbol_lib (version 20251024) (generator "draw_py") (generator_version "10.0")\n' + "\n".join(symbol_text(s) for s in symbols.values()) + "\n)\n"


# ---- a page ----------------------------------------------------------------------------------------------------

@dataclass
class Box:
    what: str
    x0: float
    y0: float
    x1: float
    y1: float

    def hits(self, o: "Box", gap: float = 0.0) -> bool:
        return self.x0 < o.x1 - gap and o.x0 < self.x1 - gap and self.y0 < o.y1 - gap and o.y0 < self.y1 - gap


def text_box(what, s, x, y, size, just) -> Box:
    rows = s.split("\n")
    w, h = max(map(len, rows)) * size * CHAR / G, (len(rows) * 1.62 - 0.4) * size / G
    x0 = x if "left" in just else x - w if "right" in just else x - w / 2
    y0 = y if "top" in just else y - h if "bottom" in just else y - h / 2
    return Box(what, x0, y0, x0 + w, y0 + h)


@dataclass
class Page:
    file: str
    title: str
    number: int
    symbols: dict[str, Symbol]
    parts: dict[str, dict[str, str]]
    project: str
    root: str
    lib: str
    paper: tuple[float, float] = (165.0, 117.0)
    body: list[str] = field(default_factory=list)
    used: dict[str, None] = field(default_factory=dict)
    wires: list[tuple] = field(default_factory=list)
    pins: list[tuple[float, float]] = field(default_factory=list)
    texts: list[Box] = field(default_factory=list)
    bodies: list[Box] = field(default_factory=list)
    rules: list[Box] = field(default_factory=list)
    named: list[tuple] = field(default_factory=list)
    leads: list[Box] = field(default_factory=list)
    refs: list[str] = field(default_factory=list)
    count: int = 0

    @property
    def path(self) -> str:
        return f"/{self.root}" if self.number == 1 else f"/{self.root}/{uid('sheet', self.file)}"

    def _id(self, kind: str) -> str:
        self.count += 1
        return uid(self.file, kind, self.count)

    def put(self, ref: str, symbol: str, x: float, y: float, unit: int = 1, ref_at=None, value_at=None, just: str = "", value: str | None = None) -> None:
        """Place one symbol. ref_at and value_at are offsets from its middle; a part's fields come from the parts table."""
        s = self.symbols[symbol]
        _, pins, b = s.units[unit]
        self.used[symbol] = None
        row = self.parts.get(ref, {})
        val = value if value is not None else row.get("value", s.name)
        dnp = "yes" if row.get("fitted") == "no" else "no"
        off = "no" if s.power else "yes"  # KiCad leaves a part that is "not on the board" out of the netlist, and then nothing checks it
        lying = pins and all(p.side in "lr" for p in pins) and (b[3] - b[1]) <= 2 and len(pins) == 2
        ref_at = ref_at or ((0, b[1] - 0.55) if lying else (b[2] + 0.5, -0.45))
        value_at = value_at or ((0, b[3] + 0.6) if lying else (b[2] + 0.5, 0.5))
        just = just or ("" if lying else "left")
        me = uid(self.file, ref, unit)
        o = [f'(symbol (lib_id "{self.lib}:{symbol}") (at {mm(x)} {mm(y)} 0) (unit {unit}) (body_style 1) (exclude_from_sim no) (in_bom {"no" if s.power or row.get("maker") == "" else "yes"}) (on_board {off}) (in_pos_files {"no" if row.get("fitted_by") == "lab" else "yes"}) (dnp {dnp})',
             f'(uuid "{me}")']
        hide_ref = s.power
        o.append(f'(property "Reference" "{ref}" (at {mm(x + ref_at[0])} {mm(y + ref_at[1])} 0) {font(just=just, hide=hide_ref)})')
        o.append(f'(property "Value" "{esc(val)}" (at {mm(x + value_at[0])} {mm(y + value_at[1])} 0) {font(just=just, hide=(ref.startswith("#FLG") or val == ""))})')
        if not hide_ref:
            self.texts.append(text_box(f"{ref}'s reference", ref + ("A" if len(s.units) > 1 else ""), x + ref_at[0], y + ref_at[1], SIZE, just))
        if val and not ref.startswith("#FLG"):
            self.texts.append(text_box(f"{ref}'s value ({val})" + (f" at {x:g},{y:g}" if s.power else ""), val, x + value_at[0], y + value_at[1], SIZE, just))
        o.append(f'(property "Footprint" "{row.get("footprint", "")}" (at {mm(x)} {mm(y)} 0) {font(hide=True)})')
        o.append(f'(property "Datasheet" "" (at {mm(x)} {mm(y)} 0) {font(hide=True)})')
        o.append(f'(property "Description" "{esc(row.get("note", ""))}" (at {mm(x)} {mm(y)} 0) {font(hide=True)})')
        for name, key in FIELDS.items():
            if row.get(key):
                o.append(f'(property "{name}" "{esc(row[key])}" (at {mm(x)} {mm(y)} 0) {font(hide=True)})')
        for p in pins:
            o.append(f'(pin "{p.number}" (uuid "{uid(self.file, ref, unit, p.number)}"))')
            self.pins.append((x + p.x, y + p.y))
            foot = (min(max(p.x, b[0]), b[2]), min(max(p.y, b[1]), b[3]))
            self.leads.append(Box(f"pin {p.number} of {ref}", x + min(p.x, foot[0]) - 0.04, y + min(p.y, foot[1]) - 0.04, x + max(p.x, foot[0]) + 0.04, y + max(p.y, foot[1]) + 0.04))
        o.append(f'(instances (project "{self.project}" (path "{self.path}" (reference "{ref}") (unit {unit})))))')
        self.body.append("\n".join(o))
        self.bodies.append(Box(f"{ref} unit {unit}" if not s.power else f"{val} at {x:g},{y:g}", x + b[0], y + b[1], x + b[2], y + b[3]))
        self.refs.append(ref)

    def wire(self, *pts) -> None:
        for a, b in zip(pts, pts[1:]):
            assert a[0] == b[0] or a[1] == b[1], f"{self.file}: a slanted wire {a} {b}"
            if a != b:
                self.wires.append((a, b))

    def rail(self, name: str, x: float, y: float) -> None:
        """A supply's or the ground's sign; its pin is at (x, y)."""
        n = sum(r.startswith("#PWR") for r in self.refs) + 1
        down = name == "LG"
        self.put(f"#PWR{self.number}{n:02d}", name, x, y, value=name, ref_at=(0, 0), value_at=(0, 1.75 if down else -1.35), just="middle")

    def flag(self, x: float, y: float) -> None:
        n = sum(r.startswith("#FLG") for r in self.refs) + 1
        self.put(f"#FLG{self.number}{n:02d}", "PWR_FLAG", x, y, value="PWR_FLAG", ref_at=(0, 0), value_at=(0, -1.4), just="middle")

    def port(self, net: str, x: float, y: float, to: str = "r") -> None:
        """A net's name that holds on every page; the flag points away from the wire's end."""
        ang, just = {"r": (0, "left"), "l": (180, "right"), "u": (90, "left"), "d": (270, "right")}[to]
        self.body.append(f'(global_label "{net}" (shape passive) (at {mm(x)} {mm(y)} {ang}) {font(just=just)} (uuid "{self._id("port")}")'
                         f' (property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at {mm(x)} {mm(y)} 0) {font(hide=True)}))')
        w, h = (len(net) * SIZE * CHAR + 2.2) / G, 0.42
        b = {"r": (x, y - h, x + w, y + h), "l": (x - w, y - h, x, y + h), "u": (x - h, y - w, x + h, y), "d": (x - h, y, x + h, y + w)}[to]
        self.texts.append(Box(f"the port {net} at {x:g},{y:g}", *b))
        self.pins.append((x, y))

    def name(self, net: str, x: float, y: float) -> None:
        """A net's name on a wire of this page, written above it (beside it, if the wire stands)."""
        self.named.append((net, x, y))
        self.body.append(f'(label "{net}" (at {mm(x)} {mm(y)} 0) {font(just="left bottom")} (uuid "{self._id("name")}"))')
        self.texts.append(text_box(f"the name {net} at {x:g},{y:g}", net, x + 0.1, y - 0.1, SIZE, "left bottom"))

    def open(self, x: float, y: float) -> None:
        self.body.append(f'(no_connect (at {mm(x)} {mm(y)}) (uuid "{self._id("open")}"))')

    def text(self, s: str, x: float, y: float, size: float = 1.4, bold: bool = False, color: str = "") -> None:
        self.body.append(f'(text "{esc(s)}" (exclude_from_sim no) (at {mm(x)} {mm(y)} 0) {font(size, "left top", bold, color=color)} (uuid "{self._id("text")}"))')
        self.texts.append(text_box(f"the text {s[:30]!r}", s, x, y, size * (1.06 if bold else 1), "left top"))

    def table(self, x: float, y: float, widths: list[float], rows: list[list[str]], size: float = 1.4) -> float:
        """Rows of text in columns with rules between them; the first row is the head. Returns the y below it."""
        top = y
        total = sum(widths)
        for k, row in enumerate(rows):
            high = max(c.count("\n") + 1 for c in row) * size * 1.62 / G + 0.6
            cx = x
            for w, c in zip(widths, row):
                if c:
                    self.text(c, cx + 0.5, y + 0.4, size, bold=k == 0)
                    assert self.texts[-1].x1 <= cx + w, f"{self.file}: {c!r} is wider than its column ({self.texts[-1].x1 - cx - w:.1f})"
                cx += w
            y += high
            self.rule(x, y, x + total, y)
        self.rule(x, top, x + total, top)
        cx = x
        for w in [0, *widths]:
            cx += w
            self.rule(cx, top, cx, y)
        return y

    def rule(self, x0, y0, x1, y1, w: float = 0.15) -> None:
        self.rules.append(Box(f"a rule at {x0:g},{y0:g}", x0 - 0.03, y0 - 0.03, x1 + 0.03, y1 + 0.03))
        self.body.append(f'(polyline (pts (xy {mm(x0)} {mm(y0)}) (xy {mm(x1)} {mm(y1)})) (stroke (width {w}) (type solid) (color 136 148 166 1)) (fill (type none)) (uuid "{self._id("rule")}"))')

    def block(self, title: str, x0: float, y0: float, x1: float, y1: float) -> None:
        self.body.append(f'(rectangle (start {mm(x0)} {mm(y0)}) (end {mm(x1)} {mm(y1)}) (stroke (width 0.2) (type dash) (color 136 148 166 1)) (fill (type none)) (uuid "{self._id("block")}"))')
        for a in ((x0, y0, x1, y0), (x0, y1, x1, y1), (x0, y0, x0, y1), (x1, y0, x1, y1)):
            self.rules.append(Box(f"the frame of {title!r}", a[0] - 0.03, a[1] - 0.03, a[2] + 0.03, a[3] + 0.03))
        self.text(title, x0 + 0.8, y0 + 0.8, 2.0, bold=True, color="10 110 107")

    def sheet(self, page: "Page", x: float, y: float, w: float, h: float) -> None:
        self.body.append(
            f'(sheet (at {mm(x)} {mm(y)}) (size {mm(w)} {mm(h)}) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (stroke (width 0.2) (type solid)) (fill (color 0 0 0 0)) (uuid "{uid("sheet", page.file)}")'
            f' (property "Sheetname" "{esc(page.title)}" (at {mm(x)} {mm(y - 0.3)} 0) {font(1.6, "left bottom", True)})'
            f' (property "Sheetfile" "{page.file}" (at {mm(x)} {mm(y + h + 0.3)} 0) {font(1.2, "left top")})'
            f' (instances (project "{self.project}" (path "/{self.root}" (page "{page.number}")))))')
        self.texts.append(text_box(f"the sheet {page.title}", page.title, x, y - 0.3, 1.7, "left bottom"))
        self.texts.append(text_box(f"the file {page.file}", page.file, x, y + h + 0.3, 1.2, "left top"))

    # -- what the page must keep to ------------------------------------------------------------------------------

    def ends(self) -> list[tuple[float, float]]:
        return [p for w in self.wires for p in w]

    def junctions(self) -> list[tuple[float, float]]:
        ends, out = self.ends(), []
        for p in dict.fromkeys(ends + self.pins):
            through = sum(1 for a, b in self.wires if p not in (a, b) and min(a[0], b[0]) <= p[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= p[1] <= max(a[1], b[1]))
            if ends.count(p) + 2 * through + self.pins.count(p) >= 3:
                out.append(p)
        return out

    def overlaps(self) -> list[str]:
        """Pairs of things that lie on each other: texts, bodies, wires, and the page's own edge and title block."""
        bad = []
        lines = [Box(f"a wire {a} {b}", min(a[0], b[0]) - 0.04, min(a[1], b[1]) - 0.04, max(a[0], b[0]) + 0.04, max(a[1], b[1]) + 0.04) for a, b in self.wires]
        for i, t in enumerate(self.texts):
            bad += [f"{t.what} / {o.what}" for o in self.texts[i + 1:] if t.hits(o, 0.02)]
            bad += [f"{t.what} / the body of {o.what}" for o in self.bodies if t.hits(o, 0.05)]
            bad += [f"{t.what} / {o.what}" for o in lines + self.leads + self.rules if t.hits(o, 0.05)]
        for i, t in enumerate(self.bodies):
            bad += [f"the body of {t.what} / the body of {o.what}" for o in self.bodies[i + 1:] if t.hits(o, 0.05)]
            bad += [f"the body of {t.what} / {o.what}" for o in lines if t.hits(o, 0.05)]
        for net, x, y in self.named:
            if not any(min(a[0], b[0]) <= x <= max(a[0], b[0]) and min(a[1], b[1]) <= y <= max(a[1], b[1]) for a, b in self.wires):
                bad.append(f"the name {net} at {x:g},{y:g} / no wire")
        w, h = self.paper
        edge = Box("the title block", w - 47, h - 17, w, h)
        for t in self.texts + self.bodies:
            if t.x0 < 5 or t.y0 < 5 or t.x1 > w - 5 or t.y1 > h - 5:
                bad.append(f"{t.what} / the page's edge")
            if t.hits(edge):
                bad.append(f"{t.what} / the title block")
        return [f"{self.file}: {b}" for b in bad]

    def render(self, head: dict[str, str], pages: list["Page"] = ()) -> str:
        o = ['(kicad_sch (version 20260306) (generator "draw_py") (generator_version "10.0")', f'(uuid "{self.root if self.number == 1 else uid("page", self.file)}")', '(paper "A3")',
             f'(title_block (title "{esc(head["title"])}: {esc(self.title)}") (date "{head["date"]}") (rev "{esc(head["rev"])}") (company "{esc(head["company"])}")'
             + "".join(f' (comment {k} "{esc(c)}")' for k, c in enumerate(head["comments"], 1)) + ")",
             "(lib_symbols"]
        o += [symbol_text(self.symbols[n], self.lib) for n in self.used]
        o.append(")")
        o += [f'(junction (at {mm(x)} {mm(y)}) (diameter 0) (color 0 0 0 0) (uuid "{self._id("junction")}"))' for x, y in self.junctions()]
        o += [f'(wire (pts (xy {mm(a[0])} {mm(a[1])}) (xy {mm(b[0])} {mm(b[1])})) (stroke (width 0) (type default)) (uuid "{self._id("wire")}"))' for a, b in self.wires]
        o += self.body
        if self.number == 1:
            o.append('(sheet_instances (path "/" (page "1")))')
        o.append("(embedded_fonts no)\n)")
        return "\n".join(o) + "\n"
