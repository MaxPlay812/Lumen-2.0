"""Refill twice with KiCad 10. Only commit the connected, DRC-clean fill (0.15/0.30 mm stitches)."""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from islands import plan, sex

KICAD_CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
if not Path(KICAD_CLI).exists():
    KICAD_CLI = "kicad-cli"


def refill(raw):
    env = os.environ.copy()
    env.setdefault("KICAD_DOCUMENTS_HOME", "/tmp/kicad_cfg/docs")
    env.setdefault("KICAD_CONFIG_HOME", "/tmp/kicad_cfg/cfg")
    env.setdefault("XDG_CONFIG_HOME", "/tmp/kicad_cfg/cfg")
    env.setdefault("KICAD10_3RD_PARTY_DIR", "/tmp/kicad_cfg/3rd")
    for k in ("KICAD_DOCUMENTS_HOME", "KICAD_CONFIG_HOME", "XDG_CONFIG_HOME", "KICAD10_3RD_PARTY_DIR"):
        Path(env[k]).mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        board = folder / "RGB24.kicad_pcb"
        for name in ("RGB24.kicad_pro", "RGB24.kicad_sch", "fp-lib-table"):
            shutil.copyfile(name, folder / name)
        (folder / "RGB.pretty").symlink_to(Path("RGB.pretty").resolve())

        def run(check):
            opts = ["--exit-code-violations", "--all-track-errors", "--schematic-parity"] if check else []
            report = folder / "drc.rpt"
            try:
                subprocess.run(
                    [KICAD_CLI, "pcb", "drc", "--refill-zones", "--save-board", *opts, "-o", str(report), str(board)],
                    check=True,
                    env=env,
                )
            except subprocess.CalledProcessError:
                if report.exists():
                    print(report.read_text()[:4000])
                raise
            return board.read_text()

        assert "(island_removal_mode 0)" in raw
        board.write_text(raw.replace("island_removal_mode 0", "island_removal_mode 1"))
        preview = sex.loads(run(False))
        locations = plan(preview)
        ground = next(n[1] for n in sex.loads(raw) if isinstance(n, list) and n and n[0] == "net" and str(n[2]).lstrip("/") == "GND")
        vias = "".join(
            f'(via(at {x:.3f} {y:.3f})(size 0.30)(drill 0.15)(layers "F.Cu" "B.Cu")(net {ground}))\n'
            for x, y in locations
        )
        board.write_text(raw.replace("(zone", vias + "(zone", 1))
        print("Additional GND stitches (0.15/0.30 mm):", len(locations))
        return run(True)


if __name__ == "__main__":
    source = Path("RGB24.kicad_pcb")
    source.write_text(refill(source.read_text()))
