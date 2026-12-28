"""The lamp's board from the schematic. WELFARE: what may stand beside what is in lamp-driver.kicad_dru and the README.

    python3 hardware/lamp-driver/layout.py [--placed]

writes lamp-driver.kicad_pcb: parts from places.py, wide copper from here, thin tracks by route.cpp, planes filled by KiCad. --placed stops
before the tracks. It runs itself under KiCad's own Python, needs kicad-cli and a C++ compiler, and gives the same file each time."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = "lamp-driver"
try:
    import pcbnew
except ImportError:
    cli = Path(shutil.which("kicad-cli") or sys.exit("kicad-cli is not installed")).resolve()
    own = [p for p in (cli.parents[1] / "Frameworks/Python.framework/Versions/Current/bin/python3", Path("/usr/bin/python3")) if p.exists()]
    raise SystemExit(subprocess.call([str(own[0]), "-s", __file__, *sys.argv[1:]]))

sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
from places import BARE, DATE, FIDUCIALS, H, HOLES, PLACE, REV, W, WALL  # noqa: E402
import silk  # noqa: E402
from gaps import CHAIN, FEED, LEDS, REGULATED, SOURCES, need  # noqa: E402

CLI = shutil.which("kicad-cli")
X0, Y0 = 60.0, 60.0  # the board's upper left corner on the sheet
F, B, IN1, IN2 = pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu
mm = pcbnew.FromMM


def at(x: float, y: float) -> pcbnew.VECTOR2I:
    return pcbnew.VECTOR2I(mm(round(X0 + x, 4)), mm(round(Y0 + y, 4)))


def back(p) -> tuple[float, float]:
    return pcbnew.ToMM(p.x) - X0, pcbnew.ToMM(p.y) - Y0


# nets without a name in the drawing, as KiCad calls them: L1's far end, and what lies between the marks' switches
AUTO = {"Net-(L1-Pad2)": "NL", "Net-(Q7-D)": "QA1", "Net-(Q8-S)": "QB1", "Net-(Q10-S)": "QC1", "Net-(Q207-D)": "QA2", "Net-(Q208-S)": "QB2", "Net-(Q208-D)": "QC2"}


def short(net: str) -> str:
    return AUTO.get(net, net.rsplit("/", 1)[-1])


class Layout:
    def __init__(self, tmp: Path):
        self.tmp = tmp
        self.origin = X0, Y0
        subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadxml", "-o", str(tmp / "net.xml"), str(HERE / f"{NAME}.kicad_sch")], check=True, capture_output=True)
        self.tree = ET.parse(tmp / "net.xml").getroot()
        pcbnew.KIID.SeedGenerator(20261228)
        self.b = pcbnew.CreateEmptyBoard()
        self.b.SetCopperLayerCount(4)
        ds = self.b.GetDesignSettings()
        ds.SetBoardThickness(mm(1.6))
        ds.m_SolderMaskExpansion = 0
        ds.m_SolderMaskMinWidth = mm(0.1)
        ds.SetAuxOrigin(at(0, H))
        block = self.b.GetTitleBlock()
        block.SetTitle("Behavior lamp driver, NOT FINAL"), block.SetRevision(REV), block.SetDate(DATE)
        self.nets, self.parts, self.wide, self.zones = {}, {}, [], []
        self.pad_net = {}
        for n in self.tree.iter("net"):
            item = pcbnew.NETINFO_ITEM(self.b, n.get("name"))
            self.b.Add(item)
            self.nets[short(n.get("name"))] = item
            for node in n.iter("node"):
                self.pad_net[node.get("ref"), node.get("pin")] = item
        named = FEED | LEDS | REGULATED | SOURCES | set(CHAIN[0]) | set(CHAIN[1])
        assert named <= set(self.nets), f"gaps.py speaks of nets that are not there: {sorted(named - set(self.nets))}"

    # ---- parts
    def place(self) -> None:
        lib = Path(os.environ.get("KICAD10_FOOTPRINT_DIR") or Path(CLI).resolve().parents[1] / "SharedSupport/footprints")
        comps = {c.get("ref"): c for c in self.tree.iter("comp") if c.findtext("footprint")}
        assert set(comps) == set(PLACE), f"not placed, or not in the schematic: {sorted(set(comps) ^ set(PLACE))}"
        for ref in sorted(comps, key=lambda r: (r.rstrip("0123456789"), int(re.sub(r"\D", "", r)))):
            c = comps[ref]
            folder, name = c.findtext("footprint").split(":")
            fp = pcbnew.FootprintLoad(str(lib / f"{folder}.pretty"), name)
            fp.SetFPID(pcbnew.LIB_ID(folder, name))
            x, y, turn = PLACE[ref]
            fp.SetReference(ref)
            fp.SetValue(c.findtext("value"))
            fp.SetPath(pcbnew.KIID_PATH(c.find("sheetpath").get("tstamps") + c.findtext("tstamps").split()[0]))
            props = {p.get("name"): p.get("value") for p in c.iter("property")}
            fp.SetSheetname(c.find("sheetpath").get("names"))
            fp.SetSheetfile(props.get("Sheetfile", ""))
            for f in c.find("fields"):
                if f.get("name") not in ("Footprint", "Datasheet", "Description"):
                    fp.SetField(f.get("name"), f.text or "")
                    fp.GetField(f.get("name")).SetVisible(False)
            for field, text in (("Datasheet", c.findtext("datasheet") or ""), ("Description", c.findtext("description") or "")):
                fp.SetField(field, "" if text == "~" else text)
                fp.GetField(field).SetVisible(False)
            fp.SetDNP("dnp" in props)
            fp.SetExcludedFromBOM("exclude_from_bom" in props)
            for p in fp.Pads():
                if (ref, p.GetNumber()) in self.pad_net:
                    p.SetNet(self.pad_net[ref, p.GetNumber()])
            if ref in WALL:
                self.lying(fp)
            self.b.Add(fp)
            fp.SetPosition(at(x, y))
            fp.SetOrientationDegrees(turn)
            self.parts[ref] = fp

    def lying(self, fp) -> None:
        """The part lies on the housing's wall beyond the edge and under the board's plane; only its legs come up through the board.
        So KiCad's outline of a standing body goes, and the pads are drawn narrower: 0.94 mm between them, not 0.63."""
        for g in list(fp.GraphicalItems()):
            if g.GetLayer() in (pcbnew.F_SilkS, pcbnew.F_CrtYd, pcbnew.F_Fab):
                fp.Remove(g)
        for p in fp.Pads():
            p.SetSize(pcbnew.VECTOR2I(mm(1.6), mm(2.4)))
            p.SetShape(pcbnew.PAD_SHAPE_OVAL)
        round_pads = [(-1.05, -0.45), (-0.05, -1.45), (5.13, -1.45), (6.13, -0.45), (6.13, 0.45), (5.13, 1.45), (-0.05, 1.45), (-1.05, 0.45)]
        for layer, w in ((pcbnew.F_CrtYd, 0.05), (pcbnew.F_Fab, 0.1)):
            for a, b in zip(round_pads, round_pads[1:] + round_pads[:1]):
                s = pcbnew.PCB_SHAPE(fp, pcbnew.SHAPE_T_SEGMENT)
                s.SetStart(pcbnew.VECTOR2I(mm(a[0]), mm(a[1])))
                s.SetEnd(pcbnew.VECTOR2I(mm(b[0]), mm(b[1])))
                s.SetLayer(layer)
                s.SetWidth(mm(w))
                fp.Add(s)
        m = fp.Models()[0]
        m.m_Filename = m.m_Filename.replace("TO-220-3_Vertical", "TO-220-3_Horizontal_TabUp")
        m.m_Rotation.x, m.m_Offset.z = 180.0, -1.6

    def fiducials(self) -> None:
        """Three points for the machine that places the parts: on the board alone, not in the schematic."""
        lib = Path(os.environ.get("KICAD10_FOOTPRINT_DIR") or Path(CLI).resolve().parents[1] / "SharedSupport/footprints")
        for ref, (x, y) in FIDUCIALS.items():
            fp = pcbnew.FootprintLoad(str(lib / "Fiducial.pretty"), "Fiducial_1mm_Mask2mm")
            fp.SetFPID(pcbnew.LIB_ID("Fiducial", "Fiducial_1mm_Mask2mm"))
            fp.SetReference(ref), fp.SetBoardOnly(True), fp.SetExcludedFromBOM(True)
            fp.Reference().SetVisible(False), fp.Value().SetVisible(False)
            self.b.Add(fp)
            fp.SetPosition(at(x, y))

    def pad(self, ref: str, number: str) -> tuple[float, float]:
        return back(self.parts[ref].FindPadByNumber(number).GetPosition())

    # ---- copper by hand
    def track(self, net: str, layer: int, w: float, *pts, record=True) -> None:
        for a, b in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(self.b)
            t.SetStart(at(*a)), t.SetEnd(at(*b)), t.SetWidth(mm(w)), t.SetLayer(layer), t.SetNet(self.nets[net])
            self.b.Add(t)
            if record:
                self.wide.append((net, layer, w, a, b))

    def via(self, net: str, *pts, record=True) -> None:
        for p in pts:
            v = pcbnew.PCB_VIA(self.b)
            v.SetPosition(at(*p)), v.SetWidth(mm(0.6)), v.SetDrill(mm(0.3)), v.SetNet(self.nets[net])
            self.b.Add(v)
            if record:
                self.wide.append((net, None, 0.6, p, p))

    def zone(self, net: str | None, layers, *pts, full=True, keep=False, tracks=True, name="") -> None:
        z = pcbnew.ZONE(self.b)
        s = pcbnew.LSET()
        for layer in layers:
            s.AddLayer(layer)
        z.SetLayerSet(s)
        o = pcbnew.SHAPE_POLY_SET()
        o.NewOutline()
        for p in pts:
            o.Append(at(*p))
        z.SetOutline(o)
        o.thisown = False  # the zone keeps it
        if name:
            z.SetZoneName(name)
        if keep:
            z.SetIsRuleArea(True)
            z.SetDoNotAllowZoneFills(True), z.SetDoNotAllowTracks(tracks), z.SetDoNotAllowVias(tracks), z.SetDoNotAllowPads(False), z.SetDoNotAllowFootprints(False)
        else:
            z.SetNet(self.nets[net])
            z.SetLocalClearance(mm(0.25))
            z.SetMinThickness(mm(0.25))
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if full else pcbnew.ZONE_CONNECTION_THERMAL)
            z.SetThermalReliefGap(mm(0.4)), z.SetThermalReliefSpokeWidth(mm(0.8))
            z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
            z.SetAssignedPriority(0 if net == "LG" and IN1 in layers else 5)
        self.b.Add(z)
        if not keep and layers[0] in (F, B):
            self.zones.append((net, layers[0], pts))

    def frame(self) -> None:
        r = 2.0
        s = pcbnew.PCB_SHAPE(self.b, pcbnew.SHAPE_T_RECT)
        s.SetStart(at(0, 0)), s.SetEnd(at(W, H)), s.SetLayer(pcbnew.Edge_Cuts), s.SetWidth(mm(0.1)), s.SetCornerRadius(mm(r))
        self.b.Add(s)

        def circle(c, r):
            return [(c[0] + r * x, c[1] + r * y) for x, y in CIRCLE]
        for h in ("H2", "H3", "H4"):
            self.zone(None, (F, IN1, IN2, B), *circle(HOLES[h], BARE), keep=True, name=f"{h}: bare")
        self.zone(None, (IN1, IN2), *circle(HOLES["H1"], 4.4), keep=True, tracks=False, name="H1: joined to J8 pin 3 alone")
        for layer in (IN1, IN2):
            self.zone("LG", (layer,), (1, 1), (W - 1, 1), (W - 1, H - 1), (1, H - 1), full=False, name=f"LG {'In1' if layer == IN1 else 'In2'}")

    def copper(self) -> None:
        p = self.pad
        # the feed
        self.zone("P1", (F,), (119.8, 23.2), (123.2, 23.2), (123.2, 30.1), (119.8, 30.1))
        self.zone("N1", (F,), (119.7, 32.3), (123.3, 32.3), (123.3, 54.9), (119.7, 54.9))
        self.zone("ND", (F,), (103.6, 52.0), (118.6, 52.0), (118.6, 56.4), (103.6, 56.4))
        self.zone("NL", (F,), (103.8, 42.2), (108.4, 42.2), (110.4, 40.2), (110.9, 35.4), (112.3, 33.9), (115.5, 33.9), (115.5, 37.0), (112.4, 37.6), (112.2, 41.8), (109.0, 45.1), (103.8, 45.1))
        self.zone("N2", (F,), (101.9, 1.7), (113.4, 1.7), (115.6, 10.6), (115.6, 14.0), (112.4, 14.0), (108.6, 12.4), (105.3, 12.4), (105.3, 8.0), (102.9, 4.3), (101.9, 4.3))
        self.track("N2", B, 2.0, p("C1", "1"), (94.2, 8.5), (101.3, 8.5), (102.7, 7.1))
        self.track("N2", B, 1.6, (102.7, 7.1), p("U11", "3"))
        self.track("N2", B, 1.6, p("C1", "1"), (85.9, 3.0), p("U12", "3"))
        # the clamps' own way to the planes
        self.zone("LG", (F,), (113.0, 39.1), (116.4, 39.1), (116.4, 48.7), (113.0, 48.7), name="LG at the clamps")
        self.via("LG", *[(x, y) for x in (113.7, 114.9, 116.0) for y in (42.6, 43.9, 45.2)])
        # H1 straight to J8's ground contact, front and back
        for layer in (F, B):
            self.track("LG", layer, 3.0, p("H1", "1"), p("J8", "3"))
        # limit 2 and the store
        self.zone("N3A", (F,), (99.3, 2.2), (100.7, 2.2), (101.9, 7.4), (101.9, 8.9), (98.6, 8.9), (98.6, 7.4))
        self.zone("N3B", (F,), (80.1, 2.2), (81.5, 2.2), (82.4, 7.4), (82.4, 8.9), (79.2, 8.9), (79.2, 7.4))
        self.track("VC", F, 0.4, p("U11", "1"), (97.3, 4.6), (97.3, 13.0), (98.9, 14.6))
        self.track("VC", F, 0.4, p("U12", "1"), (77.9, 4.6), (77.9, 13.0), (79.5, 14.6))
        self.zone("VC", (F,), (74.5, 15.0), (101.8, 15.0), (101.8, 18.4), (94.5, 18.4), (92.0, 23.8), (88.0, 23.8), (85.5, 19.4), (74.5, 19.4))
        self.via("VC", *[(x, y) for x in (75.4, 76.7, 78.0) for y in (15.7, 17.0, 18.3)])
        self.track("VC", B, 2.5, (78.0, 17.0), (27.5, 17.0), (27.5, 43.5), (24.6, 46.4), (24.6, 56.4))
        self.track("VC", B, 2.0, (24.6, 56.4), p("J9", "1"), p("J209", "1"))
        self.track("VC", F, 1.0, (79.6, 19.0), p("R5", "1"))
        # the lamp's rows
        w = 1.6
        for row, (a, b, c, r, q, west) in {"1": ("J11", "J12", "J13", "J9", "Q1", 17.6), "2": ("J14", "J15", "J16", "J209", "Q201", 2.6)}.items():
            self.track(f"LA{row}", F, w, p(r, "2"), p(a, "1"))
            for lo, hi, net in ((a, b, f"LB{row}1"), (b, c, f"LB{row}2")):
                (x, y0), (_, y1) = p(lo, "2"), p(hi, "1")
                self.track(net, F, w, (x, y0), (west + 0.4, y0), (west, y0 - 0.4), (west, y1 + 0.4), (west + 0.4, y1), (x, y1))
        self.track("LD1", B, w, p("Q1", "2"), (60.8, 8.6), (24.8, 8.6), (24.8, 15.4), (22.2, 18.0), p("J13", "2"))
        self.track("LD2", B, w, p("Q201", "2"), (40.8, 5.8), (11.4, 5.8), (10.0, 7.2), (10.0, 17.4), (9.4, 18.0), p("J16", "2"))
        for s, q, r in (("SRC1", "Q1", "R3"), ("SRC2", "Q201", "R203")):
            (x, y), (u, v) = p(q, "3"), p(r, "1")
            self.zone(s, (F,), (x - 0.7, y - 0.9), (x + 0.7, y - 0.9), (u + 1.7, v - 0.8), (u + 1.7, v - 0.05), (u - 1.7, v - 0.05), (x - 0.7, y + 1.4))  # the pad's inner side stays free: the sense line leaves there
            u, v = p(r, "2")
            self.zone("LG", (F,), (u - 1.8, v - 0.1), (u + 1.8, v - 0.1), (u + 1.8, v + 1.7), (u - 1.8, v + 1.7), name=f"LG at {r}")
            self.via("LG", *[(u + dx, v + 1.25) for dx in (-1.35, -0.45, 0.45, 1.35)])

    # ---- thin tracks
    SENSE = [("R21", "1", "TP2", "1", 0.4), ("R22", "1", "TP3", "1", 0.4), ("R22", "2", "TP4", "1", 0.4), ("R3", "1", "R13", "SRC1", 0.4), ("R203", "1", "R213", "SRC2", 0.4)]  # a pad by its number, or by its net
    THIN = {"V5": 0.4, "V52": 0.4, "LG": 0.4, "N24": 0.4, "P3": 0.4, "SRC1": 0.4, "SRC2": 0.4}

    def route(self) -> int:
        number = {n: k for k, n in enumerate(sorted(self.nets))}
        o = [f"size {W} {H} 0.1"]
        o += [f"gap {j} {k} {need(m, n)}" for m, j in number.items() for n, k in number.items() if j < k and need(m, n) > 0.2]
        index, down = {}, []
        for ref, fp in self.parts.items():
            for p in fp.Pads():
                if p.GetDrillSize().x:
                    x, y = back(p.GetPosition())
                    o.append(f"hole {x:.4f} {y:.4f} {pcbnew.ToMM(p.GetDrillSize().x):.3f}")
                if not p.IsOnCopperLayer() or p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH or not p.GetNumber():
                    continue
                poly = pcbnew.SHAPE_POLY_SET()
                p.TransformShapeToPolygon(poly, F, 0, mm(0.005), pcbnew.ERROR_INSIDE)
                line = poly.Outline(0)
                pts = [back(line.CPoint(k)) for k in range(line.PointCount())]
                smd = p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD
                net = short(p.GetNetname())
                key = (ref, p.GetNumber())
                index[key] = len(index)
                o.append(f"poly {number.get(net, 100000 + len(index))} {1 if smd else 3} {'smd' if smd else 'pad'} {len(pts)} " + " ".join(f"{x:.4f} {y:.4f}" for x, y in pts))
                if net == "LG" and smd and ref not in ("D2", "D5", "R3", "R203") and key != ("U4", "7"):
                    down.append(key)
        for net, layer, w, a, b in self.wide:
            o.append(f"line {number[net]} {3 if layer is None else 1 if layer == F else 2} {w} {a[0]} {a[1]} {b[0]} {b[1]}")
            if layer is None:
                o.append(f"hole {a[0]} {a[1]} 0.3")
        for net, layer, pts in self.zones:
            o.append(f"poly {number[net]} {1 if layer == F else 2} zone {len(pts)} " + " ".join(f"{x} {y}" for x, y in pts))
        for h in ("H2", "H3", "H4"):
            o.append(f"poly -1 3 pad {len(CIRCLE)} " + " ".join(f"{HOLES[h][0] + BARE * 1.02 * x:.4f} {HOLES[h][1] + BARE * 1.02 * y:.4f}" for x, y in CIRCLE))
            index["bare", h] = len(index)
        for ref, (cx, cy) in FIDUCIALS.items():  # nothing on the front in the opening of its mask
            o.append(f"poly -1 1 pad {len(CIRCLE)} " + " ".join(f"{cx + 1.25 * x:.4f} {cy + 1.25 * y:.4f}" for x, y in CIRCLE))
            index["fiducial", ref] = len(index)
        jobs = []
        for a, i, b, j, w in self.SENSE:
            net = short(self.parts[a].FindPadByNumber(i).GetNetname())
            j = next((p.GetNumber() for p in self.parts[b].Pads() if short(p.GetNetname()) == j), j)
            assert short(self.parts[b].FindPadByNumber(j).GetNetname()) == net, f"{a}.{i} and {b}.{j} are not on one net"
            jobs.append((net, f"job {number[net]} {w} {index[a, i]} {index[b, j]}"))
        # a chip's 100 nF first, then the ways to the planes, then net by net, the short ones first
        for c, u, pin in (("C12", "U2", "8"), ("C13", "U4", "1"), ("C212", "U202", "8"), ("C14", "U7", "8"), ("C15", "U8", "8"), ("C214", "U207", "8"), ("C215", "U208", "8"), ("C6", "U4", "2")):
            net = short(self.parts[c].FindPadByNumber("1").GetNetname())
            assert short(self.parts[u].FindPadByNumber(pin).GetNetname()) == net, f"{c}.1 and {u}.{pin} are not on one net"
            jobs.append((net, f"job {number[net]} 0.4 {index[c, '1']} {index[u, pin]}" if u != "U4" else f"job {number[net]} 0.3 {index[c, '1']} {index[u, pin]}"))
        small = {("U4", "5"), ("U4", "7")} | {(f"U{n}", str(k)) for n in (7, 8, 207, 208) for k in range(1, 9)}
        jobs += [("LG", f"job {number['LG']} {0.3 if k in small else 0.4} {index[k]} -2") for k in down if k[0] != "U4"]
        jobs += [("LG", f"job {number['LG']} 0.3 {index['U4', '5']} {index['U4', '7']}"), ("LG", f"job {number['LG']} 0.3 {index['U4', '5']} -2")]

        def spread(n):
            xy = [back(p.GetPosition()) for fp in self.parts.values() for p in fp.Pads() if short(p.GetNetname()) == n]
            return max(x for x, _ in xy) - min(x for x, _ in xy) + max(y for _, y in xy) - min(y for _, y in xy)
        done = {"LG"}
        rest = [n for n in self.nets if n not in done and sum(1 for k in self.pad_net.values() if short(k.GetNetname()) == n) > 1]
        for n in sorted(rest, key=lambda n: (n in ("V5", "V52"), spread(n), n)):
            fine = any((r, i) in small for (r, i), k in self.pad_net.items() if short(k.GetNetname()) == n)
            jobs.append((n, f"job {number[n]} {0.4 if n in FEED | LEDS | REGULATED else 0.3 if fine and n in self.THIN else self.THIN.get(n, 0.25)} -1 -1"))
        (self.tmp / "in.txt").write_text("\n".join(o + [j for _, j in jobs]) + "\n")
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++20", "-O2", "-o", str(self.tmp / "route"), str(HERE / "route.cpp")], check=True)
        r = subprocess.run([str(self.tmp / "route")], stdin=open(self.tmp / "in.txt"), capture_output=True, text=True)
        print(r.stderr.strip())
        name = {k: n for n, k in number.items()}
        for line in r.stdout.splitlines():
            kind, *v = line.split()
            if kind == "seg":
                self.track(name[int(v[0])], (F, B)[int(v[2])], float(v[1]), (float(v[3]), float(v[4])), (float(v[5]), float(v[6])), record=False)
            elif kind == "via":
                self.via(name[int(v[0])], (float(v[1]), float(v[2])), record=False)
            else:
                print("OPEN:", jobs[int(v[0])])
        return r.returncode


CIRCLE = [(__import__("math").cos(k * 3.14159265358979 / 24), __import__("math").sin(k * 3.14159265358979 / 24)) for k in range(48)]
COPPER = '(layer "{0}" (type "copper") (thickness 0.035))'
STACKUP = "(stackup " + " ".join([
    '(layer "F.SilkS" (type "Top Silk Screen") (color "White"))', '(layer "F.Paste" (type "Top Solder Paste"))', '(layer "F.Mask" (type "Top Solder Mask") (color "Green") (thickness 0.015))',
    COPPER.format("F.Cu"), '(layer "dielectric 1" (type "prepreg") (thickness 0.2) (material "FR4, Tg 150") (epsilon_r 4.4) (loss_tangent 0.02))',
    COPPER.format("In1.Cu"), '(layer "dielectric 2" (type "core") (thickness 1.03) (material "FR4, Tg 150") (epsilon_r 4.4) (loss_tangent 0.02))',
    COPPER.format("In2.Cu"), '(layer "dielectric 3" (type "prepreg") (thickness 0.2) (material "FR4, Tg 150") (epsilon_r 4.4) (loss_tangent 0.02))',
    COPPER.format("B.Cu"), '(layer "B.Mask" (type "Bottom Solder Mask") (color "Green") (thickness 0.015))', '(layer "B.Paste" (type "Bottom Solder Paste"))', '(layer "B.SilkS" (type "Bottom Silk Screen") (color "White"))',
    '(copper_finish "ENIG")', '(dielectric_constraints no)']) + ")"


def main() -> int:
    placed = "--placed" in sys.argv
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        lay = Layout(tmp)
        lay.place()
        lay.fiducials()
        lay.frame()
        lay.copper()
        bad = 0 if placed else lay.route()
        bad += silk.write(lay)
        out = tmp / f"{NAME}.kicad_pcb"
        pcbnew.SaveBoard(str(out), lay.b, True)
        text = out.read_text()
        assert text.count("(setup") == 1
        text = text.replace("(setup", "(setup\n\t\t" + STACKUP, 1)
        out.write_text(text)
        # KiCad fills the planes itself, by the rules beside the board, and keeps what it filled
        for f in HERE.glob(f"{NAME}.kicad_*"):
            if f.suffix in (".kicad_dru", ".kicad_pro"):
                shutil.copy(f, tmp)
        shutil.copy(HERE / "fp-lib-table", tmp)
        subprocess.run([CLI, "pcb", "drc", "--refill-zones", "--save-board", "-o", str(tmp / "drc.rpt"), str(out)], check=True, capture_output=True)
        shutil.copy(out, HERE / out.name)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
