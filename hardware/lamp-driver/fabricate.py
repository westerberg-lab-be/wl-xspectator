"""What a board house needs, what the lab fits by hand, a 3D model and pictures, from lamp-driver.kicad_pcb. WELFARE: the board is NOT FINAL; nothing here is an order.

    python3 hardware/lamp-driver/fabricate.py

writes hardware/lamp-driver/fabrication/, which git ignores: gerbers and drill files (and a zip of them); for each variant the parts the
house fits and their positions, the parts the lab fits, and a note for the assembly; the model as GLB and STEP; pictures from above, from
below and at an angle. It stops if KiCad's rule check finds an error or an open connection. It prints the parts for which KiCad's library
has no 3D model."""

from __future__ import annotations

import csv
import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PCB, OUT = HERE / "lamp-driver.kicad_pcb", HERE / "fabrication"
STATE = "NOT-FINAL"
CLI = shutil.which("kicad-cli")
LAYERS = "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Mask,B.Mask,F.Paste,B.Paste,F.SilkS,B.SilkS,Edge.Cuts"
VARIANTS = ("default", "marks", "row2", "both")


def run(*what: str) -> str:
    done = subprocess.run([str(CLI), "pcb", *what], capture_output=True, text=True)
    if done.returncode:
        sys.exit(done.stdout + done.stderr)
    return done.stdout + done.stderr


def check(out: Path) -> None:
    run("drc", "--schematic-parity", "--severity-all", "--format", "json", "-o", str(out / "drc.json"), str(PCB))
    found = json.loads((out / "drc.json").read_text())
    bad = [v["description"] for k in ("violations", "schematic_parity") for v in found[k] if v["severity"] == "error"] + [v["description"] for v in found["unconnected_items"]]
    if bad:
        sys.exit("KiCad's check finds: " + "; ".join(bad))


def bare_board(out: Path) -> None:
    gerbers = out / "gerbers"
    gerbers.mkdir(parents=True)
    run("export", "gerbers", "--layers", LAYERS, "--subtract-soldermask", "--use-drill-file-origin", "-o", str(gerbers), str(PCB))
    run("export", "drill", "--format", "excellon", "--drill-origin", "plot", "--excellon-separate-th", "--generate-map", "--map-format", "pdf", "-o", f"{gerbers}/", str(PCB))
    with zipfile.ZipFile(out / f"lamp-driver-{STATE}-gerbers.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(gerbers.iterdir()):
            z.write(f, f.name)


def by_number(ref: str) -> tuple:
    return re.sub(r"\d", "", ref), int(re.sub(r"\D", "", ref))


def listed(path: Path, parts: list[dict]) -> None:
    groups: dict[tuple, list[str]] = {}
    for p in parts:
        groups.setdefault((p["maker"], p["mpn"], p["digikey"], p["value"], p["footprint"] or "on the housing's wall, wired", p["assembly"]), []).append(p["ref"])
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["count", "refs", "maker", "mpn", "digikey", "value", "footprint", "note"])
        w.writerows([len(refs), " ".join(refs), *key] for key, refs in groups.items())


NOTE = """Behavior lamp driver, variant "{variant}": assembly. NOT FINAL: this is no order.

FOR THE ASSEMBLY HOUSE
1. Fit what is in {variant}-{state}-house-parts.csv, at {variant}-{state}-house-positions.csv, and nothing else. All parts are on the front.
2. DO NOT FIT, the lab does it: {lab}.
   Leave their holes free of solder.
3. Not in this variant, its pads stay empty: {empty}.
4. R19: BODY 5 mm OR MORE ABOVE THE BOARD. It gets hot. Bend its legs so that it stays there.
5. Keep the solder mask between the pads of U7, U8, U207 and U208 (a web of 0.15 mm), and between the three pads of U11, U12, Q1 and Q201.
6. Three fiducials are on the front (1 mm of copper in a 2 mm opening).

FOR THE LAB, in this order ({variant}-{state}-lab-parts.csv)
1. Sleeves on the IN legs of U11 and U12 (leg 3).
2. U11, U12, Q1, Q201: TAB DOWN, TO THE WALL, printing up, leg 1 in the square pad. The tabs are LIVE: each on its insulating pad.
   Clip them in place, the board on its standoffs, and tack the legs from above.
3. Take board and parts out together. Solder, and inspect the joints from below.
4. C1 LAST: it stands near the legs of U11 and U12. Its plus is the square pad. Glue C2's can to the board.
5. BEFORE THE FIRST POWER, with a meter: N2 (TP1) to N3A (TP2) and to N3B (TP3): OPEN. N3A to VC (TP4) and N3B to VC: 3.3 ohm each, less the leads.
   Else a bridge of solder between two legs has taken limit 2, or half of it, away.
6. No wire may touch R19, those of J7 least of all.
"""


def lists(out: Path) -> None:
    run("export", "pos", "--format", "csv", "--units", "mm", "--side", "both", "--use-drill-file-origin", "-o", str(out / "all.csv"), str(PCB))
    with (out / "all.csv").open(newline="") as f:
        places = {row["Ref"]: row for row in csv.DictReader(f)}
    (out / "all.csv").unlink()
    with (HERE / "parts.csv").open(newline="") as f:
        parts = list(csv.DictReader(f))
    for variant in VARIANTS:
        here = [p for p in parts if p[variant] == "yes"]
        house, lab = ([p for p in here if p["fitted_by"] == who] for who in ("house", "lab"))
        lost = [p["ref"] for p in house if p["ref"] not in places] + [p["ref"] for p in here if bool(p["mpn"]) != bool(p["fitted_by"])]
        if lost:
            sys.exit(f"{variant}: without a position, or without a fitter: {' '.join(lost)}")
        listed(out / f"{variant}-{STATE}-house-parts.csv", house)
        listed(out / f"{variant}-{STATE}-lab-parts.csv", lab)
        with (out / f"{variant}-{STATE}-house-positions.csv").open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["ref", "value", "package", "x mm", "y mm", "turn", "side"])
            w.writerows([places[p["ref"]][k] for k in ("Ref", "Val", "Package", "PosX", "PosY", "Rot", "Side")] for p in house)
        empty = sorted((p["ref"] for p in parts if p[variant] != "yes" and p["place"] == "board"), key=by_number)
        (out / f"{variant}-{STATE}-assembly.txt").write_text(NOTE.format(variant=variant, state=STATE, lab=", ".join(sorted((p["ref"] for p in lab), key=by_number)), empty=", ".join(empty) or "none"))


def pictures(out: Path) -> None:
    missing = set()
    for kind in ("glb", "step"):
        more = ["--include-tracks", "--include-pads", "--include-zones", "--include-silkscreen", "--include-soldermask"] if kind == "glb" else []
        said = run("export", kind, "--subst-models", "--force", *more, "-o", str(out / f"lamp-driver-{STATE}.{kind}"), str(PCB))
        missing |= set(re.findall(r"Could not add 3D model for (\w+)", said))
        (out / f"{kind}.log").write_text(said)
    for name, how in (("above", ["--side", "top"]), ("below", ["--side", "bottom"]), ("angle", ["--side", "top", "--perspective", "--rotate", "'-50,0,25'"])):
        run("render", *how, "-w", "2400", "-h", "1550", "--quality", "high", "--background", "opaque", "-o", str(out / f"{name}-{STATE}.png"), str(PCB))
    text = PCB.read_text()
    bare = [m for m in re.split(r"\n\t\(footprint ", text)[1:] if "(model" not in m.split("\n\t)")[0]]
    print("no 3D model named:", " ".join(sorted(re.search(r'"Reference" "([^"]+)"', m)[1] for m in bare)))
    print("a 3D model named that KiCad's library has not:", " ".join(sorted(missing)))


def main() -> None:
    if CLI is None:
        sys.exit("kicad-cli is not installed")
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir()
    check(OUT)
    bare_board(OUT)
    lists(OUT)
    pictures(OUT)
    print("written to", OUT.relative_to(HERE.parents[1]))


if __name__ == "__main__":
    main()
