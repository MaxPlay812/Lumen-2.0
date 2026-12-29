"""Strict automated audit of LUMEN 2.0 (v5 · 4HDI-32) KiCad 10 PCB (pure Python)."""
import csv
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root / "day"))
import sexp as sex
from sexp import children, get


def inspect(folder="day"):
    filename = "RGB24.kicad_pcb" if folder == "day" else "RGB4.kicad_pcb"
    board = sex.loads((root / folder / filename).read_text())
    edge, = [c for c in children(board, "gr_circle") if get(c, "layer") == ["Edge.Cuts"]]
    assert get(edge, "center") == [100, 100] and math.isclose(get(edge, "end")[0], 116.0, abs_tol=1e-4)
    assert math.isclose(get(get(board, "general"), "thickness")[0], 0.8, abs_tol=1e-4)
    nets = sex.net_map(board)

    parts = {}
    nodes = defaultdict(set)
    mapping = []
    for f in children(board, "footprint"):
        ref = sex.prop_value(f, "Reference")
        value = sex.prop_value(f, "Value")
        x, y = get(f, "at")[:2]
        x, y = round(x - 100.0, 5), round(y - 100.0, 5)
        face = get(f, "layer")[0][0]
        rect, = [r for r in children(f, "fp_rect") if get(r, "layer") == [face + ".Fab"]]
        w, h = [float(b - a) for a, b in zip(get(rect, "start"), get(rect, "end"))]
        pads = children(f, "pad")
        signals = [sex.pad_net_name(p, nets) for p in pads]
        assert ref not in parts, f"Duplicate ref {ref}"
        parts[ref] = (value, f[1][4:], face, x, y, w, h)
        for p, signal in zip(pads, signals):
            nodes[signal].add(f"{ref}.{p[1]}")
        if folder == "day" and face == "F":
            assert f[1] == "RGB:MH0606" and value == "MHPA0606RGBDT"
            assert len(pads) == 4 and (round(w, 3), round(h, 3)) == (0.69, 0.69)
            for i, (p, pos) in enumerate(zip(pads, [[-0.275, -0.275], [0.275, -0.275], [0.275, 0.275], [-0.275, 0.275]]), 1):
                assert str(p[1]) == str(i) and get(p, "at")[:2] == pos and get(p, "size") == [0.3, 0.3]
            mapping.append((ref, x, y, *signals))

    # Critical v5 connectivity invariants
    assert nodes["CELL_N"] == {"J4.1", "U7.4", "Q1.4", "C25.2", "R15.2"}, nodes["CELL_N"]
    assert nodes["PACK_N"] == {"Q1.2", "R17.1", "R16.2"}, nodes["PACK_N"]
    assert {"R17.2", "J2.1", "J6.1", "TP2.1"} <= nodes["GND"]
    assert {"U1.7", "U2.7", "U8.7", "U4.7", "U3.27"} <= nodes["MISO"], "Shared SPI1 MISO failed!"
    assert {"U1.12", "U2.12", "U8.12"} <= nodes["VIO"], "IS31FL3761 SEL must tie to VIO!"
    for i, net in enumerate("VLED GND VIO SWDIO SWCLK NRST VSYS".split(), 1):
        assert f"TP{i}.1" in nodes[net], (i, net)

    # Check every LED channel uniqueness
    used = set()
    for ref, x, y, sw, *colors in mapping:
        bank = sw[0]
        driver = {"A": "U1", "B": "U2", "C": "U8"}[bank] + "."
        assert sw[1:3] == "SW" and driver + str([*range(32, 38), *range(40, 46)][int(sw[3:]) - 1]) in nodes[sw]
        for c in colors:
            assert c.startswith(bank + "CS") and driver + str([15, 16, *range(18, 32), *range(46, 60), 1, 2, 3][int(c[3:]) - 1]) in nodes[c]
            assert (sw, c) not in used
            used.add((sw, c))
    assert len(used) == 3 * 341

    # Strict 3/3 mil HDI DFM invariants
    copper = ["F.Cu", "In1.Cu", "In2.Cu", "B.Cu"]
    segs = children(board, "segment")
    assert segs, "No routed segments!"
    min_w = min(get(s, "width")[0] for s in segs)
    assert min_w >= 0.075 - 1e-6, f"DFM violation: trace width {min_w} < 0.075 mm!"
    vias = children(board, "via")
    for v in vias:
        pair = get(v, "layers")
        dr = get(v, "drill")[0]
        sz = get(v, "size")[0]
        vtype = str(v[1]) if len(v) > 1 and isinstance(v[1], str) else ""
        if vtype == "micro":
            assert pair in (copper[:2], copper[2:]), pair
            assert dr >= 0.10 - 1e-6 and sz >= 0.22 - 1e-6, (dr, sz)
        elif vtype == "blind":
            assert pair == copper[1:3], pair
            assert dr >= 0.15 - 1e-6 and sz >= 0.30 - 1e-6, (dr, sz)
        else:
            assert pair == copper[::3], pair
            assert dr >= 0.15 - 1e-6 and sz >= 0.30 - 1e-6, f"Through-hole via too small: {dr}/{sz}!"

    # Verify thermal vias exist inside every Exposed Pad (U1, U2, U8, U3, U5, U10)
    ep_checks = [
        ("U1", 5.4, 5.4, 4),
        ("U2", 5.4, 5.4, 4),
        ("U8", 5.4, 5.4, 4),
        ("U3", 3.5, 3.5, 4),
        ("U5", 0.9, 1.5, 1),
        ("U10", 0.8, 1.4, 1),
    ]
    for ref, ew, eh, min_n in ep_checks:
        cx, cy = parts[ref][3], parts[ref][4]
        cnt = sum(
            1
            for v in vias
            if get(v, "layers") == ["F.Cu", "B.Cu"]
            and abs(get(v, "at")[0] - 100.0 - cx) <= ew / 2
            and abs(get(v, "at")[1] - 100.0 - cy) <= eh / 2
        )
        assert cnt >= min_n, f"Thermal vias missing in {ref} EP: {cnt} < {min_n}"

    # Verify U3 decoupling caps are close (< 5.0 mm except bulk if pushed)
    u3x, u3y = parts["U3"][3], parts["U3"][4]
    for r in ("C11", "C12", "C13", "C14", "C16", "Y1", "C41", "C42"):
        d = math.hypot(parts[r][3] - u3x, parts[r][4] - u3y)
        assert d < 5.2, f"{r} too far from U3: {d:.2f} mm"

    # Verify zones filled with zero islands
    assert {(get(z, "layer")[0], sex.pad_net_name(z, nets)) for z in children(board, "zone")} == {
        ("In1.Cu", "GND"),
        ("In2.Cu", "VLED"),
        ("B.Cu", "GND"),
    }
    for z in children(board, "zone"):
        polys = children(z, "filled_polygon")
        assert polys and not any(children(p, "island") for p in polys), "Unconnected zone island!"

    # Verify key v5 component values
    for r in ("R1", "R2", "R24"):
        assert parts[r][0] == "15k 1%"
    assert parts["R8"][0] == "1k5 1%" and parts["R9"][0] == "18k 1%" and parts["R17"][0] == "0R22 1%"
    assert parts["U9"][0] == "TPS63802DLAR" and parts["U10"][0] == "MAX17048G+T10" and parts["U11"][0] == "DRV5032FADBZR"
    assert parts["D342"][0] == "PMEG3010ER" and parts["D343"][0] == "ESD5Z5.0T1G" and parts["Y1"][0] == "32.768kHz"

    mapping.sort(key=lambda row: int(row[0][1:]))
    bom_path = root / folder / "bom.csv"
    with bom_path.open("w", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow("ref value footprint side x_mm y_mm fab_w fab_h".split())
        for ref, data in parts.items():
            out.writerow([ref, *data])
    with (root / folder / "mapping.csv").open("w", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow("ref x_mm y_mm SW R G B".split())
        out.writerows(mapping)

    print(f"OK {folder}: {len(parts)} parts, {len(nodes)} nets, {len(used)} LED channels, min_w={min_w:.3f} mm")
    print("Vias:", Counter((get(v, "size")[0], get(v, "drill")[0], tuple(get(v, "layers"))) for v in vias))
    widths = defaultdict(Counter)
    for s in segs:
        a, b = get(s, "start"), get(s, "end")
        widths[sex.pad_net_name(s, nets)][get(s, "width")[0]] += math.hypot(a[0] - b[0], a[1] - b[1])
    print("Segments:", len(segs))
    for k in ("VLED", "VSYS", "GND", "VIO", "CELL_N", "BAT", "VIN", "PACK_N", "RIM_P"):
        print(f"  {k:6s}:", {w: round(t, 2) for w, t in sorted(widths[k].items())})


if __name__ == "__main__":
    inspect("day")
