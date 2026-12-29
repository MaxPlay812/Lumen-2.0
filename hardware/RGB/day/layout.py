"""Generate LUMEN RGB24 v5 (4HDI-32) board: 4L 1+2+1 Type-II HDI, Ø32.0 × 0.80 mm, 3/3 mil rules.

All coordinates are in mm relative to board center (100, 100).
"""
import math
import sys
import uuid
from pathlib import Path

import models
from allocate import allocate
from host import host, net_name

root = Path(__file__).resolve().parent
name = "RGB24"
BOARD_R = 16.0  # Ø32.0 mm inside Ø34.0 mm shell cavity

nets = {}
pads = []
parts = []
components = {}
bodies = {}
thermal_vias = []  # (x, y, size, drill, layer_a, layer_b, net_name)


def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "lumen-rgb/v5/" + key))


def at(x, y):
    return f"{x + 100:.5f} {y + 100:.5f}"


moves = {}
fitted = set()
DNP_REFS = {"C22", "RT1"}


def part(ref, value, kind, x, y, side, lands, body):
    if ref == "U3":
        x, y = 0.0, 0.0
    if ref in moves:
        x, y = moves[ref]
    face = "F" if side == 0 else "B"
    if side == 3 and lands[0][0] == 0 and lands[0][1] != 0:
        kind += "_V"
    elif side == 3 and lands[0][0] > 0:
        kind += "_180"
    components[ref] = (value, kind, lands)
    bodies[ref] = (x, y, body[0], body[1], side)
    lib = [
        f'(footprint "{kind}" (version 20240108)(generator "lumen_rgb")(layer "F.Cu")',
        '(property "Reference" "REF**" (at 0 0)(layer "F.Fab")(hide yes)(effects(font(size 0.18 0.18)(thickness 0.03))))',
        f'(property "Value" "{value}" (at 0 0)(layer "F.Fab")(hide yes)(effects(font(size 0.18 0.18)(thickness 0.03))))',
        "(attr smd)",
        f'(fp_rect(start {-body[0]/2} {-body[1]/2})(end {body[0]/2} {body[1]/2})(stroke(width 0.025)(type solid))(fill none)(layer "F.Fab"))',
    ]
    lines = [
        f'(footprint "RGB:{kind}" (layer "{face}.Cu")(at {at(x,y)})(uuid "{uid(ref)}")(path "/{uid("sym"+ref)}")',
        f'(property "Reference" "{ref}" (at 0 0)(layer "{face}.Fab")(hide yes)(effects(font(size 0.18 0.18)(thickness 0.03))))',
        f'(property "Value" "{value}" (at 0 0)(layer "{face}.Fab")(hide yes)(effects(font(size 0.18 0.18)(thickness 0.03))))',
        "(attr smd dnp)" if ref in DNP_REFS else "(attr smd)",
        f'(fp_rect(start {-body[0]/2} {-body[1]/2})(end {body[0]/2} {body[1]/2})(stroke(width 0.025)(type solid))(fill none)(layer "{face}.Fab"))',
    ]
    cw = max(body[0] / 2, max(abs(a) + c / 2 for a, b, c, d, _ in lands)) + 0.075
    ch = max(body[1] / 2, max(abs(b) + d / 2 for a, b, c, d, _ in lands)) + 0.075
    for target, layer in [(lib, "F"), (lines, face)]:
        target.append(
            f'(fp_rect(start {-cw:.5f} {-ch:.5f})(end {cw:.5f} {ch:.5f})(stroke(width 0.025)(type solid))(fill none)(layer "{layer}.CrtYd"))'
        )
    windows = {"U1": (4, 4), "U2": (4, 4), "U8": (4, 4), "U3": (3, 3), "U5": (1, 2), "U10": (1, 2)}
    for pin, (dx, dy, w, h, net) in enumerate(lands, 1):
        key = nets.setdefault(net, len(nets) + 1)
        px, py = round(x + dx, 5), round(y + dy, 5)
        pads.append((key, px, py, w, h, side, ref, pin, net))
        ly = -dy if side == 3 else dy
        paste = "" if kind in ("Probe", "Wire") else f'"{face}.Paste"'
        if pin == len(lands) and ref in windows:
            paste = ""
            nx, ny = windows[ref]
            for i in range(nx):
                for j in range(ny):
                    a = (i - nx / 2 + 0.11) * w / nx
                    b = (j - ny / 2 + 0.11) * h / ny
                    for target, layer in [(lib, "F"), (lines, face)]:
                        target.append(
                            f'(fp_rect(start {a:.5f} {b:.5f})(end {a+.78*w/nx:.5f} {b+.78*h/ny:.5f})(stroke(width 0)(type solid))(fill solid)(layer "{layer}.Paste"))'
                        )
        margin = "(solder_paste_margin_ratio -0.053)" if kind == "MH0606" else ""
        lpaste = paste.replace("B.Paste", "F.Paste")
        lib.append(f'(pad "{pin}" smd rect(at {dx:.5f} {ly:.5f})(size {w} {h})(layers "F.Cu" "F.Mask" {lpaste}){margin})')
        lines.append(
            f'(pad "{pin}" smd rect(at {dx:.5f} {dy:.5f})(size {w} {h})(layers "{face}.Cu" "{face}.Mask" {paste}){margin}(net {key} "{net_name(net)}")(uuid "{uid(ref+"/"+str(pin))}"))'
        )
    if __name__ == "__main__" and len(sys.argv) > 1 and ref in fitted:
        lib.append(models.model(kind))
        lines.append(lib[-1])
        (root / "RGB.pretty").mkdir(exist_ok=True)
        (root / "RGB.pretty" / (kind + ".kicad_mod")).write_text("\n".join(lib) + ")\n")
    parts.append("\n".join(lines) + ")")


# 341 MEIHUA MHPA0606RGBDT LEDs on exact 1.25 mm square grid (max corner R = 13.408 mm)
xy = [(i, j) for j in range(-10, 11) for i in range(-10, 11) if math.hypot(abs(i) * 1.25 + 0.325, abs(j) * 1.25 + 0.325) <= 13.4]
assert len(xy) == 341
groups = [[], [], []]
for index, (i, j) in enumerate(xy):
    groups[2 if j <= -3 else int(i >= 0)].append(index)

DRIVER_ORIGINS = [(-8.75, 0.0), (8.75, 0.0), (0.0, -8.75)]
assignment = allocate(xy, groups, DRIVER_ORIGINS)
for index, (gx, gy) in enumerate(xy):
    x, y = gx * 1.25, gy * 1.25
    side, sw, col = assignment[index]
    bank = "ABC"[side]
    row = dict(id=str(index + 1), sw=str(sw + 1), r=str(col * 3 + 1), g=str(col * 3 + 2), b=str(col * 3 + 3))
    lands = [(dx, dy, 0.30, 0.30, bank + ("SW" if k == "sw" else "CS") + row[k]) for dx, dy, k in [(-0.275, -0.275, "sw"), (0.275, -0.275, "r"), (0.275, 0.275, "g"), (-0.275, 0.275, "b")]]
    part("D" + row["id"], "MHPA0606RGBDT", "MH0606", x, y, 0, lands, (0.69, 0.69))


def driver(bank, sign, n, cx, cy):
    # Shared SPI1 MISO (pin 7), SEL tied to VIO (pin 12, 2.8 V logic domain!)
    pins = {
        4: "MOSI",
        5: "SCK",
        6: "NCS_" + bank,
        7: "MISO",
        8: "VIO",
        9: "EN",
        10: "ISET_" + bank,
        11: "GND",
        12: "VIO",
        13: "VLED",
        14: "SYNC",
        17: "GND",
        38: "VLED",
        39: "VLED",
        60: "GND",
    }
    for cs, pin in enumerate([15, 16, *range(18, 32), *range(46, 60), 1, 2, 3], 1):
        pins[pin] = bank + "CS" + str(cs)
    for sw, pin in enumerate([*range(32, 38), *range(40, 46)], 1):
        pins[pin] = bank + "SW" + str(sw)
    lands = []
    for i in range(60):
        edge = i // 15
        d = (i % 15 - 7) * 0.4
        a = 3.395
        dx, dy = [(-a, d), (d, a), (a, -d), (-d, -a)][edge]
        w, h = (0.74, 0.22) if edge % 2 == 0 else (0.22, 0.74)
        lands.append((-sign * dx, sign * dy, w, h, pins[i + 1]))
    lands.append((0.0, 0.0, 5.4, 5.4, "GND"))
    part("U" + str(n), "IS31FL3761", "QFN60", cx, cy, 3, lands, (7.0, 7.0))

    # Driver decoupling: 2x 4u7 0603 bulk + 2x 100n 0402 on VLED, 1x 100n on VIO
    # R_ISET = 15k 1% (in-spec 20 mA max peak, software-scaled via GCC/SL)
    def p_cap_h(ref, value, px, py, net, other="GND", large=False):
        dx, w, h = (0.8, 0.85, 0.9) if large else (0.475, 0.5, 0.55)
        part(ref, value, "Metric1608" if large else "Metric1005", px, py, 3, [(-dx * sign, 0, w, h, net), (dx * sign, 0, w, h, other)], (1.6, 0.8) if large else (1.0, 0.5))

    def p_cap_v(ref, value, px, py, net, other="GND", large=False):
        dy, w, h = (0.8, 0.9, 0.85) if large else (0.475, 0.55, 0.5)
        part(ref, value, "Metric1608" if large else "Metric1005", px, py, 3, [(0, -dy, w, h, net), (0, dy, w, h, other)], (0.8, 1.6) if large else (0.5, 1.0))

    if n == 1:  # Left driver (-8.75, 0) - clean >= 0.65mm fanout ring on outer/top sides!
        p_cap_h("C1", "100n", -14.10, -0.45, "VLED")
        p_cap_v("C2", "4u7", -14.10, 1.35, "VLED", large=True)
        p_cap_v("C3", "100n", -8.25, -5.65, "VLED")
        p_cap_h("C4", "4u7", -10.15, -5.65, "VLED", large=True)
        p_cap_h("C5", "100n", -6.45, -5.65, "VIO")
        p_cap_h("R1", "15k 1%", -13.95, -1.55, "ISET_A")
        p_cap_h("R3", "47k", -13.95, -2.55, "NCS_A", "VIO")
    elif n == 2:  # Right driver (+8.75, 0) - clean >= 0.65mm fanout ring on outer/top sides!
        p_cap_h("C6", "100n", 14.10, -0.45, "VLED")
        p_cap_v("C7", "4u7", 14.10, 1.35, "VLED", large=True)
        p_cap_v("C8", "100n", 8.25, -5.65, "VLED")
        p_cap_h("C9", "4u7", 10.15, -5.65, "VLED", large=True)
        p_cap_h("C10", "100n", 6.45, -5.65, "VIO")
        p_cap_h("R2", "15k 1%", 13.95, -1.55, "ISET_B")
        p_cap_h("R4", "47k", 13.95, -2.55, "NCS_B", "VIO")
    else:  # Top driver U8 (0, -8.75) - clean >= 0.65mm fanout ring
        p_cap_v("C29", "100n", 5.05, -9.0, "VLED")
        p_cap_v("C30", "4u7", 6.15, -9.0, "VLED", large=True)
        p_cap_v("C31", "100n", -5.05, -9.0, "VLED")
        p_cap_v("C32", "4u7", -6.15, -9.0, "VLED", large=True)
        p_cap_h("C33", "100n", 5.25, -7.25, "VIO")
        p_cap_h("R24", "15k 1%", 5.25, -6.25, "ISET_C")
        p_cap_h("R25", "47k", 5.25, -5.25, "NCS_C", "VIO")


driver("A", 1, 1, -8.75, 0.0)
driver("B", -1, 2, 8.75, 0.0)
driver("C", 1, 8, 0.0, -8.75)

# Global driver EN & SYNC pull-downs
part("R5", "100k", "Metric1005", -2.35, 4.65, 3, [(-0.475, 0, 0.5, 0.55, "EN"), (0.475, 0, 0.5, 0.55, "GND")], (1.0, 0.5))
part("R31", "100k", "Metric1005", 3.65, 3.75, 3, [(-0.475, 0, 0.5, 0.55, "SYNC"), (0.475, 0, 0.5, 0.55, "GND")], (1.0, 0.5))

host(part)


# Resolve any minor passive overlaps while preserving tight proximity to each target IC
def bounds(ref):
    _, _, lands = components[ref]
    x, y, w, h, _ = bodies[ref]
    return (
        max(w / 2, max(abs(a) + c / 2 for a, b, c, d, _ in lands)),
        max(h / 2, max(abs(b) + d / 2 for a, b, c, d, _ in lands)),
    )


# Keep U3 inner-corridor passives anchored; give QFN60 pin fronts >= 0.55 mm clear fanout!
LOCKED_RC = {"C11", "C12", "C13", "C14", "C15", "C16", "C41", "C42", "R7", "R33", "R5", "R31"}
occupied = []
for ref in sorted(bodies, key=lambda k: k[0] in "RC" and k not in LOCKED_RC):
    x, y, _, _, side = bodies[ref]
    if not side:
        continue
    w, h = bounds(ref)
    if ref[0] in "RC" and ref not in LOCKED_RC:
        def fits(a, b):
            if math.hypot(abs(a) + w, abs(b) + h) >= BOARD_R - 0.35:
                return False
            for rname, u, v, r, t in occupied:
                pad_m = 0.45 if rname in ("U1", "U2", "U8") else 0.16
                if abs(a - u) < w + r + pad_m and abs(b - v) < h + t + pad_m:
                    return False
            return True

        if not fits(x, y):
            best = min(
                ((a - x) ** 2 + (b - y) ** 2, a, b)
                for i in range(-62, 63)
                for j in range(-62, 63)
                for a, b in [(i / 4, j / 4)]
                if fits(a, b)
            )
            _, x, y = best
        moves[ref] = (x, y)
    occupied.append((ref, x, y, w, h))

original = components.copy()
fitted.update(original)
parts.clear()
pads.clear()
for ref, (value, kind, lands) in original.items():
    x, y, w, h, side = bodies[ref]
    part(ref, value, kind.removesuffix("_180").removesuffix("_V"), x, y, side, lands, (w, h))

# Pre-placed REAL 0.15/0.30 mm F-B GND thermal vias inside Exposed Pads!
# Every site is an exact 4-LED intersection ((i+0.5)*1.25, (j+0.5)*1.25) with
# 0.133 mm copper clearance and 0.208 mm hole clearance to all 4 LED pads!
def _add_ep_vias(cx, cy, half_w, half_h, net="GND"):
    for i in range(-10, 11):
        for j in range(-10, 11):
            vx = (i + 0.5) * 1.25
            vy = (j + 0.5) * 1.25
            if abs(vx - cx) <= half_w - 0.25 and abs(vy - cy) <= half_h - 0.25:
                thermal_vias.append((vx, vy, 0.30, 0.15, "F.Cu", "B.Cu", net))


_add_ep_vias(-8.75, 0.0, 1.0, 1.0)       # U1: 4 central F-B thermal vias (0.15/0.30)
_add_ep_vias(8.75, 0.0, 1.0, 1.0)        # U2: 4 central F-B thermal vias (0.15/0.30)
_add_ep_vias(0.0, -8.75, 1.0, 1.0)       # U8: 4 central F-B thermal vias (0.15/0.30)
_add_ep_vias(0.0, 0.0, 1.0, 1.0)         # U3: 4 central F-B thermal vias (0.15/0.30)
_add_ep_vias(-6.875, 6.875, 0.45, 0.75)  # U5: 1 dead-center F-B thermal via
_add_ep_vias(0.625, 10.625, 0.40, 0.70)  # U10: 1 dead-center F-B thermal via

header = f"""(kicad_pcb (version 20240108)(generator "lumen_rgb")(general(thickness 0.8))(paper "A4")
(layers(0 "F.Cu" signal)(1 "In1.Cu" signal)(2 "In2.Cu" signal)(31 "B.Cu" signal)
(34 "B.Paste" user "b.paste")(35 "F.Paste" user "f.paste")(36 "B.SilkS" user "b.silkscreen")(37 "F.SilkS" user "f.silkscreen")
(38 "B.Mask" user "b.mask")(39 "F.Mask" user "f.mask")(44 "Edge.Cuts" user)(48 "B.Fab" user)(46 "B.CrtYd" user)(47 "F.CrtYd" user)(49 "F.Fab" user))
(setup (pad_to_mask_clearance 0))
(gr_circle(center 100 100)(end {100 + BOARD_R:.3f} 100)(stroke(width 0.05)(type default))(fill none)(layer "Edge.Cuts"))
"""


def _split_t_junctions(routes):
    """Split segments at interior T-junctions so KiCad 10 sees exact endpoint connectivity."""
    import re

    layers = ["F.Cu", "In1.Cu", "In2.Cu", "B.Cu"]
    others = []
    segs = []
    pts_by_nl = {}
    for line in routes.splitlines():
        if not line.strip():
            continue
        if line.startswith("(via"):
            nums = list(map(float, re.findall(r"(?<= )-?\d+(?:\.\d+)?", line)))
            x, y, _, _, net = nums
            la, lb = line.split('"')[1], line.split('"')[3]
            for zi in range(layers.index(la), layers.index(lb) + 1):
                pts_by_nl.setdefault((int(net), layers[zi]), set()).add((round(x, 5), round(y, 5)))
            others.append(line)
        elif line.startswith("(segment"):
            nums = list(map(float, re.findall(r"(?<= )-?\d+(?:\.\d+)?", line)))
            x1, y1, x2, y2, w, net = nums
            lay = line.split('"')[1]
            net = int(net)
            segs.append((x1, y1, x2, y2, w, net, lay))
            pts_by_nl.setdefault((net, lay), set()).add((round(x1, 5), round(y1, 5)))
            pts_by_nl.setdefault((net, lay), set()).add((round(x2, 5), round(y2, 5)))
        else:
            others.append(line)

    out_segs = []
    splits = 0
    for x1, y1, x2, y2, w, net, lay in segs:
        vx, vy = x2 - x1, y2 - y1
        d2 = vx * vx + vy * vy
        if d2 <= 1e-12:
            out_segs.append(f'(segment(start {x1:.6f} {y1:.6f})(end {x2:.6f} {y2:.6f})(width {w})(layer "{lay}")(net {net}))')
            continue
        bx1, bx2 = min(x1, x2) - 0.002, max(x1, x2) + 0.002
        by1, by2 = min(y1, y2) - 0.002, max(y1, y2) + 0.002
        cuts = []
        for px, py in pts_by_nl.get((net, lay), ()):
            if not (bx1 <= px <= bx2 and by1 <= py <= by2):
                continue
            t = ((px - x1) * vx + (py - y1) * vy) / d2
            if 1e-4 < t < 1.0 - 1e-4:
                if math.hypot(px - (x1 + t * vx), py - (y1 + t * vy)) <= 0.0015:
                    cuts.append((t, px, py))
        if not cuts:
            out_segs.append(f'(segment(start {x1:.6f} {y1:.6f})(end {x2:.6f} {y2:.6f})(width {w})(layer "{lay}")(net {net}))')
            continue
        cuts.sort()
        chain = [(x1, y1)] + [(px, py) for _, px, py in cuts] + [(x2, y2)]
        splits += len(cuts)
        for (ax, ay), (bx, by) in zip(chain, chain[1:]):
            if math.hypot(bx - ax, by - ay) > 1e-5:
                out_segs.append(f'(segment(start {ax:.6f} {ay:.6f})(end {bx:.6f} {by:.6f})(width {w})(layer "{lay}")(net {net}))')
    if splits:
        print(f"Split {splits} T-junctions cleanly", file=sys.stderr)
    return "\n".join(others + out_segs) + "\n"


def _emit_thermal_vias():
    out = []
    for vx, vy, sz, dr, la, lb, net in thermal_vias:
        kind = " micro" if la != "F.Cu" or lb != "B.Cu" else ""
        out.append(f'(via{kind}(at {100 + vx:.5f} {100 + vy:.5f})(size {sz:.2f})(drill {dr:.2f})(layers "{la}" "{lb}")(net {nets[net]}))')
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    if len(sys.argv) == 1:
        # Dynamic metadata stream for router.cpp (NO hardcoded net IDs!)
        for k, nid in sorted(nets.items(), key=lambda kv: kv[1]):
            print(f"NET {nid} {k}")
        for vx, vy, sz, dr, la, lb, net in thermal_vias:
            print(f"THVIA {vx:.5f} {vy:.5f} {sz:.2f} {dr:.2f} {la} {lb} {nets[net]}")
        for pad in pads:
            print("PAD", *pad[:5], 3 if pad[5] else 0, *pad[6:8])
    else:
        routes = Path(sys.argv[1]).read_text()
        if not routes.strip():
            raise ValueError("Empty route file")
        routes = _emit_thermal_vias() + routes
        routes = _split_t_junctions(routes)
        from stitch import stitch
        routes += stitch(routes, pads, nets["GND"])
        from rails import widen
        routes = widen(routes, pads, nets, board_r=BOARD_R)
        for layer, net in [("In1.Cu", "GND"), ("In2.Cu", "VLED"), ("B.Cu", "GND")]:
            # Recess B.Cu GND pour cleanly around battery contacts J3/J4
            notch = "(xy 101.2 116.5)(xy 101.2 113.2)(xy 96.8 113.2)(xy 96.8 116.5)" if layer == "B.Cu" else ""
            routes += (
                f'(zone(net {nets[net]})(net_name "{net_name(net)}")(layer "{layer}")(hatch edge 0.5)\n'
                f"(connect_pads yes(clearance 0.08))(min_thickness 0.08)(filled_areas_thickness no)\n"
                f"(fill yes(island_removal_mode 0)(thermal_gap 0.25)(thermal_bridge_width 0.25))\n"
                f"(polygon(pts(xy 83.5 83.5)(xy 116.5 83.5)(xy 116.5 116.5){notch}(xy 83.5 116.5))))\n"
            )
        board = header + "".join(f'(net {i} "{net_name(k)}")\n' for k, i in nets.items()) + "\n".join(parts) + "\n" + routes + ")\n"
        (root / (name + ".kicad_pcb")).write_text(board)
