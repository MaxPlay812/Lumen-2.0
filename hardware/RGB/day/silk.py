"""Apply clean, DRC-safe LUMEN 2.0 (4HDI-32, Ø32.0 mm) silkscreen to RGB24.kicad_pcb."""
import math
import re
import uuid
from pathlib import Path

import sexp as sex
from sexp import fields, get

root = Path(__file__).resolve().parent


def _add_item(items, kind, side, geometry, style=""):
    uid = uuid.uuid5(uuid.NAMESPACE_URL, "lumen/2.0/silk/" + kind + side + geometry + style)
    items.append(f'\t({kind} {geometry} (layer "{side}.SilkS") (uuid "{uid}") {style})\n')


def _xy(x, y, side):
    return f"{100.0 + x * (-1.0 if side == 'B' else 1.0):.4f} {100.0 + y:.4f}"


def apply(board_text):
    board = sex.loads(board_text)
    # Build keepout boxes (all pads + bodies on each side) to place labels with zero overlap!
    pads_by_side = {"F": [], "B": []}
    bodies_by_side = {"F": [], "B": []}
    parts_pos = {}
    for fp in fields(board, "footprint"):
        ref = sex.prop_value(fp, "Reference")
        side = get(fp, "layer")[0][0]
        fx, fy = get(fp, "at")[:2]
        parts_pos[ref] = (side, fx - 100.0, fy - 100.0)
        for p in fields(fp, "pad"):
            px, py = get(p, "at")[:2]
            pw, ph = get(p, "size")[:2]
            cx = (fx + px - 100.0) * (-1.0 if side == "B" else 1.0)
            cy = fy + py - 100.0
            pads_by_side[side].append((cx - pw / 2.0, cy - ph / 2.0, cx + pw / 2.0, cy + ph / 2.0))
        rect = [r for r in fields(fp, "fp_rect") if get(r, "layer") == [side + ".Fab"]][0]
        sx, sy = get(rect, "start")[:2]
        ex, ey = get(rect, "end")[:2]
        bx1 = (fx + sx - 100.0) * (-1.0 if side == "B" else 1.0)
        bx2 = (fx + ex - 100.0) * (-1.0 if side == "B" else 1.0)
        by1, by2 = fy + sy - 100.0, fy + ey - 100.0
        bodies_by_side[side].append((min(bx1, bx2), min(by1, by2), max(bx1, bx2), max(by1, by2)))

    def spot_ok(side, x, y, w, h, pad_m=0.14):
        if math.hypot(abs(x) + w / 2.0, abs(y) + h / 2.0) > 15.65:
            return False
        box = (x - w / 2.0, y - h / 2.0, x + w / 2.0, y + h / 2.0)
        for p in pads_by_side[side]:
            if not (box[2] + pad_m <= p[0] or p[2] + pad_m <= box[0] or box[3] + pad_m <= p[1] or p[3] + pad_m <= box[1]):
                return False
        for b in bodies_by_side[side]:
            if not (box[2] + 0.04 <= b[0] or b[2] + 0.04 <= box[0] or box[3] + 0.04 <= b[1] or b[3] + 0.04 <= box[1]):
                return False
        return True

    items = []
    placed = {"F": [], "B": []}

    def no_silk_overlap(side, x, y, w, h):
        box = (x - w / 2.0, y - h / 2.0, x + w / 2.0, y + h / 2.0)
        for o in placed[side]:
            if not (box[2] + 0.08 <= o[0] or o[2] + 0.08 <= box[0] or box[3] + 0.08 <= o[1] or o[3] + 0.08 <= box[1]):
                return False
        return True

    def place_label(text, side, pref_x, pref_y, h=0.80, w=0.50, angle=0):
        est_w = max(0.75, len(text) * (w * 0.85))
        est_h = h + 0.15
        if angle in (90, -90):
            est_w, est_h = est_h, est_w
        candidates = [(pref_x, pref_y)]
        for r in (0.25, 0.5, 0.8, 1.1, 1.4, 1.8):
            for k in range(16):
                a = 2.0 * math.pi * k / 16.0
                candidates.append((pref_x + r * math.cos(a), pref_y + r * math.sin(a)))
        for cx, cy in candidates:
            if spot_ok(side, cx, cy, est_w, est_h) and no_silk_overlap(side, cx, cy, est_w, est_h):
                placed[side].append((cx - est_w / 2.0, cy - est_h / 2.0, cx + est_w / 2.0, cy + est_h / 2.0))
                mirror = "(justify mirror)" if side == "B" else ""
                _add_item(
                    items,
                    "gr_text",
                    side,
                    f'"{text}" (at {_xy(cx, cy, side)} {angle})',
                    f"(effects (font (size {h} {w}) (thickness 0.10)) {mirror})",
                )
                return True
        return False

    def dot(x, y, side="B", r=0.11):
        if spot_ok(side, x, y, r * 2.1, r * 2.1, pad_m=0.12):
            _add_item(
                items,
                "gr_circle",
                side,
                f"(center {_xy(x, y, side)})(end {_xy(x + r, y, side)})(stroke(width 0.10)(type solid))(fill yes)",
            )
            return True
        return False

    # Title & revision on B.SilkS (open crescents near top-left & top-right)
    place_label("LUMEN 2.0", "B", -9.2, -10.8, 1.0, 0.68, 0)
    place_label("4HDI-32", "B", 9.6, -10.6, 0.85, 0.56, 0)
    place_label("v5", "B", 9.8, -9.2, 0.85, 0.56, 0)

    # Front branding outside LED circle (top & bottom crescents of Ø32.0 mm!)
    place_label("LUMEN 2.0", "F", 0.0, -14.2, 0.95, 0.62, 0)
    place_label("4HDI-32", "F", 0.0, 14.2, 0.85, 0.56, 0)
    place_label("D1", "F", -4.1, -12.8, 0.80, 0.45, 0)

    # Row-start anode dots on F.SilkS (pin 1 = upper-left corner of every row's first LED)
    for row in range(-10, 11):
        row_leds = [(x, y) for r, (s, x, y) in parts_pos.items() if s == "F" and abs(y - row * 1.25) < 0.1]
        if not row_leds:
            continue
        lx, ly = min(row_leds, key=lambda t: t[0])
        dot(lx - 0.55, ly - 0.55, "F", 0.065)

    # Key IC labels on B.SilkS (board coords converted to back-view via vx = -bx)
    ic_labels = [
        ("U1", -8.75, -4.6), ("U2", 8.75, -4.6), ("U8", 0.0, -13.6),
        ("U3", 3.9, 3.0), ("U4", -2.5, 6.9), ("U5", -6.9, 5.2),
        ("U6", 11.8, 4.1), ("U7", -6.0, 12.2), ("U9", 5.0, 4.35),
        ("U10", 0.6, 9.0), ("U11", 4.8, 13.0), ("Q1", -3.2, 9.7),
        ("L1", 8.15, 4.2), ("D343", -10.3, 9.7),
    ]
    for ref, bx, by in ic_labels:
        place_label(ref, "B", -bx, by, 0.80, 0.45, 0)

    # Polarity labels for J1-J6 and TP1-TP7 (back view)
    conn_labels = [
        ("J1", "+", 1.4, -0.3), ("J2", "-", 1.4, 0.3),
        ("J3", "+", 0.0, -1.2), ("J4", "-", 0.0, -1.2),
        ("J5", "T", 0.0, -1.2), ("J6", "G", 0.0, -1.2),
        ("TP1", "L", 0.0, -1.05), ("TP2", "G", 0.0, -1.05), ("TP3", "V", 0.0, -1.05),
        ("TP4", "D", 0.0, 1.05), ("TP5", "C", 0.0, 1.05),
        ("TP6", "R", 0.0, -1.05), ("TP7", "S", 0.0, -1.05),
    ]
    for ref, txt, dx, dy in conn_labels:
        if ref in parts_pos:
            _, bx, by = parts_pos[ref]
            place_label(txt, "B", -bx + dx, by + dy, 0.80, 0.48, 0)

    # Pin-1 dots on back-side ICs (read exact pad 1 pos from board)
    for fp in fields(board, "footprint"):
        ref = sex.prop_value(fp, "Reference")
        if ref not in {"U1", "U2", "U3", "U4", "U5", "U6", "U7", "U8", "U9", "U10", "U11", "Q1"}:
            continue
        fx, fy = get(fp, "at")[:2]
        p1 = next(p for p in fields(fp, "pad") if str(p[1]) == "1")
        px, py = get(p1, "at")[:2]
        vx = -(fx + px - 100.0)
        vy = fy + py - 100.0
        for rr in (0.65, 0.85, 1.05):
            ang = math.atan2(vy - (fy - 100.0), vx - (-(fx - 100.0)))
            if dot(vx + rr * math.cos(ang), vy + rr * math.sin(ang), "B", 0.11):
                break

    # Show all 436 Reference designators on F.Fab / B.Fab (assembly docs, not printed!)
    def fab(match):
        entry = match.group()
        ref = match[1]
        back = '"B.Fab"' in entry
        size = 0.14 if not back else 0.20 if ref.startswith(("R", "C")) else 0.24 if ref.startswith(("TP", "J", "D", "L", "Y")) else 0.34
        entry = entry.replace("(hide yes)", "(hide no)").replace("(size 0.18 0.18)", f"(size {size} {size * 0.76:.4f})")
        if back:
            entry = entry.replace("(effects", "(effects (justify mirror)")
        return entry

    board_text, n = re.subn(r'\(property "Reference" "([^"]+)"[\s\S]*?(?=\n\t\t\(property "Value")', fab, board_text)
    assert n >= 430, f"Unexpected footprint count: {n}"
    print(f"Applied {len(items)} silkscreen primitives across F.SilkS / B.SilkS ({n} Fab refs enabled)")
    return board_text.rstrip()[:-1] + "".join(items) + ")\n"


if __name__ == "__main__":
    target = root / "RGB24.kicad_pcb"
    # Strip any prior silk primitives cleanly before re-applying
    raw = target.read_text()
    raw = re.sub(r'\t\(gr_(?:text|line|circle)\b[^\n]*\(layer "[FB]\.SilkS"\)[^\n]*\n', "", raw)
    target.write_text(apply(raw))
