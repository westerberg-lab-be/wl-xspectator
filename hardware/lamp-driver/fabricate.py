"""What a board house needs, and a 3D model and pictures, from lamp-driver.kicad_pcb. WELFARE: the board is NOT FINAL; nothing here is an order.

    python3 hardware/lamp-driver/fabricate.py

writes hardware/lamp-driver/fabrication/, which git ignores: gerbers and drill files (and a zip of them), and for each variant its parts and
their positions; the model as GLB and STEP; pictures from above, from below and at an angle. It stops if KiCad's rule check finds an error or
an open connection. It prints the parts for which KiCad's library has no 3D model."""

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


def run(*what: str) -> str:
    done = subprocess.run([str(CLI), "pcb", *what], capture_output=True, text=True)
    if done.returncode:
        sys.exit(done.stdout + done.stderr)
    return done.stdout + done.stderr


def main() -> None:
    if CLI is None:
        sys.exit("kicad-cli is not installed")
    shutil.rmtree(OUT, ignore_errors=True)
    gerbers = OUT / "gerbers"
    gerbers.mkdir(parents=True)

    run("drc", "--schematic-parity", "--severity-all", "--format", "json", "-o", str(OUT / "drc.json"), str(PCB))
    found = json.loads((OUT / "drc.json").read_text())
    bad = [v["description"] for k in ("violations", "schematic_parity") for v in found[k] if v["severity"] == "error"] + [v["description"] for v in found["unconnected_items"]]
    if bad:
        sys.exit("KiCad's check finds: " + "; ".join(bad))

    run("export", "gerbers", "--layers", LAYERS, "--subtract-soldermask", "--use-drill-file-origin", "-o", str(gerbers), str(PCB))
    run("export", "drill", "--format", "excellon", "--drill-origin", "plot", "--excellon-separate-th", "--generate-map", "--map-format", "pdf", "-o", f"{gerbers}/", str(PCB))
    with zipfile.ZipFile(OUT / f"lamp-driver-{STATE}-gerbers.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(gerbers.iterdir()):
            z.write(f, f.name)

    run("export", "pos", "--format", "csv", "--units", "mm", "--side", "both", "--use-drill-file-origin", "-o", str(OUT / "all.csv"), str(PCB))
    with (OUT / "all.csv").open(newline="") as f:
        places = {row["Ref"]: row for row in csv.DictReader(f)}
    (OUT / "all.csv").unlink()
    with (HERE / "parts.csv").open(newline="") as f:
        parts = list(csv.DictReader(f))
    for variant in ("default", "marks", "row2", "both"):
        here = [p for p in parts if p[variant] == "yes" and p["mpn"]]
        groups: dict[tuple, list[str]] = {}
        for p in here:
            groups.setdefault((p["maker"], p["mpn"], p["digikey"], p["value"], p["footprint"] or "on the housing's wall, wired"), []).append(p["ref"])
        with (OUT / f"{variant}-{STATE}-parts.csv").open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["count", "refs", "maker", "mpn", "digikey", "value", "footprint"])
            w.writerows([len(refs), " ".join(refs), *key] for key, refs in groups.items())
        with (OUT / f"{variant}-{STATE}-positions.csv").open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["ref", "value", "package", "x mm", "y mm", "turn", "side"])
            w.writerows([places[p["ref"]][k] for k in ("Ref", "Val", "Package", "PosX", "PosY", "Rot", "Side")] for p in here if p["ref"] in places)

    missing = set()
    for kind in ("glb", "step"):
        more = ["--include-tracks", "--include-pads", "--include-zones", "--include-silkscreen", "--include-soldermask"] if kind == "glb" else []
        said = run("export", kind, "--subst-models", "--force", *more, "-o", str(OUT / f"lamp-driver-{STATE}.{kind}"), str(PCB))
        missing |= set(re.findall(r"Could not add 3D model for (\w+)", said))
        (OUT / f"{kind}.log").write_text(said)
    for name, how in (("above", ["--side", "top"]), ("below", ["--side", "bottom"]), ("angle", ["--side", "top", "--perspective", "--rotate", "'-50,0,25'"])):
        run("render", *how, "-w", "2400", "-h", "1550", "--quality", "high", "--background", "opaque", "-o", str(OUT / f"{name}-{STATE}.png"), str(PCB))
    text = PCB.read_text()
    bare = [m for m in re.split(r"\n\t\(footprint ", text)[1:] if "(model" not in m.split("\n\t)")[0]]
    print("no 3D model named:", " ".join(sorted(re.search(r'"Reference" "([^"]+)"', m)[1] for m in bare)))
    print("a 3D model named that KiCad's library has not:", " ".join(sorted(missing)))
    print("written to", OUT.relative_to(HERE.parents[1]))


if __name__ == "__main__":
    main()
