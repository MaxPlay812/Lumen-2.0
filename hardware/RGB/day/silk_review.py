"""Export KiCad 10 silk/mask SVGs and update interactive silk.html map (pure Python)."""
import csv
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

KICAD_CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
if not Path(KICAD_CLI).exists():
    KICAD_CLI = "kicad-cli"


def export_side(side, path):
    env = os.environ.copy()
    env.setdefault("XDG_CONFIG_HOME", "/tmp/kicad_cfg")
    Path(env["XDG_CONFIG_HOME"]).mkdir(parents=True, exist_ok=True)
    mirror = ["--mirror"] if side == "B" else []
    subprocess.run(
        [
            KICAD_CLI,
            "pcb",
            "export",
            "svg",
            "-l",
            f"{side}.Mask,{side}.Silkscreen,Edge.Cuts",
            "--mode-single",
            *mirror,
            "--exclude-drawing-sheet",
            "--page-size-mode",
            "2",
            "-o",
            str(path),
            "RGB24.kicad_pcb",
        ],
        check=True,
        env=env,
    )
    s = path.read_text()
    center, = re.findall(r'<circle cx="([.\d]+)" cy="([.\d]+)" r="16\.0000"', s)
    cx, cy = map(float, center)
    drawing = s[s.index("<g style=") : s.rindex("</svg>")]
    drawing = re.sub(r"<text .*?</text>", "", drawing, flags=re.S)
    for color in ("#E8B2A7", "#F2EDA1"):
        drawing = drawing.replace(color, "#ffecb3")
    drawing = drawing.replace("#D864FF", "#02FFEE")
    return f'<g transform="translate({-cx} {-cy})">{drawing}</g>'


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        layers = {s: export_side(s, Path(tmp) / f"{s}.svg") for s in "BF"}
    with open("bom.csv") as f:
        parts = list(csv.DictReader(f))
    page = Path("silk_template.html").read_text()
    for side, svg in layers.items():
        page = page.replace("{{" + side + "}}", svg)
    page = page.replace("{{parts}}", json.dumps(parts, ensure_ascii=False))
    Path("silk.html").write_text("\n".join(line.rstrip() for line in page.splitlines()) + "\n")
    print("Updated silk.html with", len(parts), "searchable components")
