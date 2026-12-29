"""Find clear stitching sites for 0.15/0.30 mm F-B GND vias (3/3 mil rules)."""
import math
import re


def stitch(routes, pads, ground, board_r=16.0):
    tracks = []
    holes = []
    for line in routes.splitlines():
        coords = list(map(float, re.findall(r"(?<= )-?\d+(?:\.\d+)?", line)))
        if line.startswith("(segment"):
            x, y, a, b, w = coords[:5]
            tracks.append((complex(x - 100, y - 100), complex(a - x, b - y), w / 2.0))
        elif line.startswith("(via"):
            x, y, d = coords[:3]
            holes.append((complex(x - 100, y - 100), d / 2.0))

    def clear(p):
        if abs(p) > board_r - 0.55:
            return False
        # Stay clear of the B.Cu GND pour notch around battery pads J3/J4
        if 96.3 <= 100.0 + p.real <= 101.7 and 100.0 + p.imag >= 112.7:
            return False
        for _, x, y, w, h, *_ in pads:
            if math.hypot(max(0.0, abs(p.real - x) - w / 2.0), max(0.0, abs(p.imag - y) - h / 2.0)) < 0.30:
                return False
        for other, r in holes:
            if abs(other - p) < 0.30 + r:
                return False
        for a, v, r in tracks:
            if abs(v) < 1e-9:
                continue
            delta = p - a
            if abs(delta) > abs(v) + 0.30 + r:
                continue
            t = min(1.0, max(0.0, (delta / v).real))
            if abs(delta - t * v) < 0.30 + r:
                return False
        return True

    result = []
    for r, count in [(15.1, 32), (13.6, 24), (11.2, 16), (8.0, 12), (4.5, 8)]:
        for i in range(count):
            angle = 2.0 * math.pi * i / count
            for j in (0, 1, -1, 2, -2, 3, -3):
                a = angle + j * 0.045
                p = complex(round(r * math.cos(a), 3), round(r * math.sin(a), 3))
                if not clear(p):
                    continue
                result.append(
                    f'(via(at {100 + p.real:.3f} {100 + p.imag:.3f})(size 0.30)(drill 0.15)(layers "F.Cu" "B.Cu")(net {ground}))\n'
                )
                holes.append((p, 0.15))
                break
    return "".join(result)
