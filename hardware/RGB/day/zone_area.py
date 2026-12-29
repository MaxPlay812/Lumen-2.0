"""Measure KiCad filled zone polygons in a saved board (pure Python)."""
from collections import defaultdict
from math import pi
from pathlib import Path
import sys

import sexp as sex
from sexp import fields, polygon_area


def area(poly):
    points = [(p[1], p[2]) for p in fields(fields(poly, "pts")[0], "xy")]
    return polygon_area(points)


def report(path, board_r=16.0):
    board = sex.loads(Path(path).read_text())
    areas = defaultdict(list)
    for zone in fields(board, "zone"):
        for poly in fields(zone, "filled_polygon"):
            layer = fields(poly, "layer")[0][1]
            areas[layer].append(area(poly))
    if not areas:
        raise ValueError("Refill zones and save a temporary board first")
    disc_area = pi * board_r * board_r
    for layer, parts in sorted(areas.items()):
        total = sum(parts)
        print(f"{layer:8s} polys={len(parts):3d} area={total:6.2f} mm2 ({total / disc_area * 100:4.1f}%) largest={max(parts):6.2f} mm2")


if __name__ == "__main__":
    report(sys.argv[1])
