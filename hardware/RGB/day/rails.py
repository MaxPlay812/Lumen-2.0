"""Conservatively widen power & high-current segments under 3/3 mil (0.075 mm) rules."""
import math
import re
from collections import defaultdict


def widen(routes, pads, nets, board_r=16.0):
    rail_names = ("VLED", "VSYS", "GND", "VIO", "BAT", "CELL_N", "PACK_N", "VIN", "RIM_P", "SW1", "SW2")
    rails = {nets[k] for k in rail_names if k in nets}
    obstacles = defaultdict(list)

    def register(z, net, x, y, w, h, r):
        for i in range(math.floor(x - w - 0.6), math.floor(x + w + 0.6) + 1):
            for j in range(math.floor(y - h - 0.6), math.floor(y + h + 0.6) + 1):
                obstacles[z, i, j].append((net, x, y, w, h, r))

    for net, x, y, w, h, z, *_ in pads:
        register(3 if z else 0, net, x + 100.0, y + 100.0, w / 2.0, h / 2.0, 0.0)

    segments = {}
    lines = routes.splitlines()
    for i, line in enumerate(lines):
        nums = list(map(float, re.findall(r"(?<= )-?\d+(?:\.\d+)?", line)))
        if line.startswith("(via"):
            x, y, d, drill, net = nums
            if '"F.Cu"' in line and '"In1.Cu"' in line:
                zs = range(0, 2)
            elif '"In1.Cu"' in line and '"In2.Cu"' in line:
                zs = range(1, 3)
            elif '"In2.Cu"' in line and '"B.Cu"' in line:
                zs = range(2, 4)
            else:
                zs = range(4)
            for z in zs:
                register(z, int(net), x, y, 0.0, 0.0, max(d / 2.0, drill / 2.0 + 0.06))
        elif line.startswith("(segment"):
            x, y, u, v, width, net = nums
            z = ["F.Cu", "In1.Cu", "In2.Cu", "B.Cu"].index(line.split('"')[1])
            dist = math.hypot(u - x, v - y)
            count = max(1, math.ceil(dist / 0.05))
            points = [(x + (u - x) * j / count, y + (v - y) * j / count) for j in range(count + 1)]
            for a, b in points:
                register(z, int(net), a, b, 0.0, 0.0, width / 2.0)
            if int(net) in rails:
                segments[i] = (z, int(net), points)

    widths_cand = (0.45, 0.35, 0.25, 0.20, 0.15, 0.125, 0.10, 0.075)
    for i, (z, net, points) in segments.items():
        limits = []
        for a, b in points:
            margin = min(0.225, (board_r - 0.28) - math.hypot(a - 100.0, b - 100.0))
            for other, x, y, w, h, r in obstacles[z, math.floor(a), math.floor(b)]:
                if net == other:
                    continue
                gap = math.hypot(max(0.0, abs(a - x) - w), max(0.0, abs(b - y) - h)) - r
                margin = min(margin, gap - 0.085)
            limits.append(next(w for w in widths_cand if w == 0.075 or w <= margin * 2.0))

        runs = []

        def split(start, end):
            width = min(limits[start : end + 1])
            if end - start >= 10 and width < 0.20:
                for target in (0.35, 0.25, 0.20, 0.15, 0.125, 0.10):
                    if target <= width:
                        break
                    left = start
                    for j in range(start, end + 2):
                        if j > end or limits[j] < target:
                            if j - left >= 6:
                                if left > start:
                                    split(start, left)
                                runs.append((left, j - 1, min(limits[left:j])))
                                if j - 1 < end:
                                    split(j - 1, end)
                                return
                            left = j + 1
            runs.append((start, end, width))

        split(0, len(points) - 1)
        tail = lines[i].split("(layer", 1)[1]
        result = []
        for start, end, width in runs:
            sx, sy = points[start]
            ex, ey = points[end]
            result.append(f"(segment(start {sx:.6f} {sy:.6f})(end {ex:.6f} {ey:.6f})(width {width})(layer" + tail)
            if width > 0.075:
                for a, b in points[start : end + 1]:
                    register(z, net, a, b, 0.0, 0.0, width / 2.0)
        lines[i] = "\n".join(result)
    return "\n".join(lines) + "\n"
