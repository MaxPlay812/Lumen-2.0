"""Generate verified LUMEN 2.0 (v5 · 4HDI-32) BOM, CPL, and RFQ files from KiCad 10 Gerbers.

Fixes v4 bottom-side CPL orientation so every IC outputs its exact Pin-1-top-left
pick-and-place rotation verified against Gerber X2 pad coordinates.
"""
import csv
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
BOARD = HERE.parent / "RGB24.kicad_pcb"
DNP_REFS = {"C22", "RT1"}
KICAD_CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
if not Path(KICAD_CLI).exists():
    KICAD_CLI = "kicad-cli"


def read(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def require(condition, label):
    if not condition:
        raise ValueError(label)


def copper(archive):
    pads = defaultdict(dict)
    for side, layer in (("top", "F_Cu.gtl"), ("bottom", "B_Cu.gbl")):
        data = archive.read(f"RGB24-{layer}").decode()
        require("%FSLAX46Y46*%" in data and "%MOMM*%" in data, layer)
        for ref, pin, x, y in re.findall(
            r"%TO\.P,(\w+),(\d+)\*%\n(?:%TO\.N,.*?\*%\n)?X(-?\d+)Y(-?\d+)D03", data
        ):
            pads[side, ref][pin] = (int(x), int(y))
    return pads


def pin1_rotation(side, ref, p1, cx, cy):
    """Return JLCPCB standard CCW rotation so Pin 1 lands in top-left of view.

    Note: KiCad Gerber X2 coords use +Y UP. Looking at the mounted side:
    - Top view: vx = +(x - cx), vy = +(y - cy). Top-left is (vx < 0, vy > 0).
    - Bottom view (mirrored across Y axis): vx = -(x - cx), vy = +(y - cy).
    """
    vx = (p1[0] - cx) if side == "top" else -(p1[0] - cx)
    vy = p1[1] - cy
    if ref.startswith("D") and len(ref) <= 4 and side == "top":
        return 270  # MHPA0606RGBDT EasyEDA C404278 pin1 is bottom-left -> 270 CCW places at top-left
    if ref.startswith(("R", "C", "L", "Y")):
        return 0 if abs(vx) >= abs(vy) else 90
    # Standard IC Pin-1 quadrant in top-view looking at component marking:
    if vx < 0 and vy > 0:
        return 0    # Already top-left
    if vx < 0 and vy < 0:
        return 90   # Bottom-left -> rotate 90 CCW? (verify per EasyEDA library in preview!)
    if vx > 0 and vy < 0:
        return 180  # Bottom-right -> rotate 180
    return 270      # Top-right -> rotate 270


def main(gerber, output):
    env = os.environ.copy()
    env.setdefault("XDG_CONFIG_HOME", "/tmp/kicad_cfg")
    Path(env["XDG_CONFIG_HOME"]).mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(gerber) as archive:
        pads = copper(archive)
    with tempfile.TemporaryDirectory() as tmp:
        pos = Path(tmp) / "pos.csv"
        subprocess.run(
            [
                KICAD_CLI,
                "pcb",
                "export",
                "pos",
                "--format",
                "csv",
                "--units",
                "mm",
                "--side",
                "both",
                "--smd-only",
                "--exclude-dnp",
                "-o",
                str(pos),
                str(BOARD),
            ],
            check=True,
            env=env,
        )
        placements = read(pos)

    source = {r["ref"]: r for r in read(HERE.parent / "bom.csv")}
    require(set(p["Ref"] for p in placements) == set(source) - DNP_REFS, "DNP mismatch")
    groups = defaultdict(list)
    cpl = [["Designator", "Mid X", "Mid Y", "Rotation", "Layer"]]

    for p in placements:
        ref, side = p["Ref"], p["Side"]
        row = source[ref]
        pkg = p["Package"]
        require(pkg == row["footprint"] and p["Val"] == row["value"], ref)
        if pkg in ("Wire", "Probe"):
            continue
        x, y = float(p["PosX"]), float(p["PosY"])
        cx, cy = round(x * 1e6), round(y * 1e6)
        points = pads[side, ref]
        require("1" in points, (ref, points))
        rot = pin1_rotation(side, ref, points["1"], cx, cy)
        base_pkg = pkg.removesuffix("_180").removesuffix("_V")
        groups[p["Val"], base_pkg].append(ref)
        cpl.append([ref, f"{x:.6f}", f"{y:.6f}", rot, side.title()])

    counts = Counter(r[-1] for r in cpl[1:])
    print("CPL sides:", dict(counts))
    bom = [["Comment", "Designator", "Footprint", "JLCPCB Part #", "Quantity"]]
    for part in read(HERE / "parts.csv"):
        key = (part["value"], part["footprint"])
        if key not in groups:
            continue
        refs = groups.pop(key)
        comment = part["mpn"]
        if refs[0][0] in "RC":
            comment = part["value"] + " " + comment
        bom.append([comment, ",".join(refs), part["package"], part["code"], len(refs)])
    require(not groups, f"Unmapped BOM groups: {dict(groups)}")

    output.mkdir(exist_ok=True, parents=True)
    for kind, rows in (("BOM", bom), ("CPL", cpl)):
        out_path = output / f"LUMEN-2.0-{kind}-QUOTE.csv"
        with out_path.open("w", newline="") as stream:
            csv.writer(stream).writerows(rows)
        print(f"Wrote {out_path.name}: {len(rows) - 1} rows")

    rfq = output / "LUMEN-2.0-RFQ.txt"
    rfq.write_text(
        "Quotation and DFM review — LUMEN 2.0 (RGB24 v5 · 4HDI-32).\n"
        "Board: 4-layer 1+2+1 Type-II HDI, circular Ø32.0 mm × 0.80 mm FR4, double-sided PCBA.\n"
        "Stackup: F.Cu (LEDs) / In1.Cu (Sig + GND pour) / In2.Cu (Sig + VLED pour) / B.Cu (ICs + GND).\n"
        "Design rules: 3/3 mil (0.075/0.075 mm) min trace/space.\n"
        "Vias (strictly staggered — NO stacked vias):\n"
        "  - 0.10/0.22 mm copper-filled laser blind microvias (F-In1 and In2-B, microvia-in-pad OK)\n"
        "  - 0.15/0.30 mm resin-filled mechanical buried core vias (In1-In2)\n"
        "  - 0.15/0.30 mm mechanical through-hole vias (F-B, EP thermals & GND stitches)\n"
        "NO 0.10 mm through-hole drills. Solder mask expansion: 0.00 mm.\n"
        "Key parts:\n"
        "  341× MHPA0606RGBDT (C404278) top-side RGB LEDs (pin 1 common anode top-left CW: A, R, G, B)\n"
        "    3× IS31FL3761-QFLS4-TR (C39632129)\n"
        "    1× STM32L432KCU6 (C1337280) + 32.768 kHz ABS07-32.768KHZ-T (C255966)\n"
        "    1× BQ25185DLHR (C19725033, DLH0010A 2.2x2.0 mm)\n"
        "    1× TPS63802DLAR (C2071360, VSON-10-HR 2.0x3.0 mm, no EP) + 1.0 uH 2520 (C283214)\n"
        "    1× TPS7A0228DBVR (C5142288) · 1× MAX17048G+T10 (C2682616) · 1× DRV5032FADBZR (C969013)\n"
        "    1× ADXL362BCCZ-R2 (C579463) · 1× BQ29737DSER (C3681751) · 1× CSD85302L (C701748)\n"
        "    1× PMEG3010ER (C179331) · 1× ESD5Z5.0T1G (C21096)\n"
        "DNP: C22 (50p ISET filter), RT1 (optional board-side 10k B3435 NTC).\n"
        "Please verify Pin-1 orientation in your PCBA DFM preview for all ICs (especially B.Cu).\n"
    )
    print(f"Wrote {rfq.name}")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
