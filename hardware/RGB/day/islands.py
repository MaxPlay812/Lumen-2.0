"""Plan 0.15/0.30 mm GND stitches on a diagnostic KiCad 10 fill (pure Python + numpy)."""
import math
import sys
from pathlib import Path

import numpy as np
import sexp as sex
from sexp import fields, get, point_to_box_dist, point_to_polygon_boundary_dist, point_to_segment_dist, points_in_polygon_np, polygon_area, polygon_bbox


def _bbox_overlap(a, b):
    return not (a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1])


def plan(board, board_r=16.0):
    nets = sex.net_map(board)
    obs_boxes = []
    obs_vias = []
    obs_segs = []
    for f in fields(board, "footprint"):
        fx, fy = get(f, "at")[:2]
        for p in fields(f, "pad"):
            px, py = get(p, "at")[:2]
            pw, ph = get(p, "size")[:2]
            cx, cy = fx + px, fy + py
            obs_boxes.append((cx - pw / 2.0, cy - ph / 2.0, cx + pw / 2.0, cy + ph / 2.0, 0.25))
    for v in fields(board, "via"):
        vx, vy = get(v, "at")[:2]
        dr = get(v, "drill")[0]
        sz = get(v, "size")[0]
        obs_vias.append((vx, vy, max(sz / 2.0, dr / 2.0 + 0.06) + 0.24))
    for s in fields(board, "segment"):
        if sex.pad_net_name(s, nets) == "GND":
            continue
        x1, y1 = get(s, "start")[:2]
        x2, y2 = get(s, "end")[:2]
        hw = get(s, "width")[0] / 2.0
        obs_segs.append((x1, y1, x2, y2, hw + 0.24))

    def point_clear(px, py):
        if math.hypot(px - 100.0, py - 100.0) > board_r - 0.55:
            return False
        for x1, y1, x2, y2, r in obs_boxes:
            if point_to_box_dist(px, py, x1, y1, x2, y2) < r:
                return False
        for vx, vy, r in obs_vias:
            if math.hypot(px - vx, py - vy) < r:
                return False
        for x1, y1, x2, y2, r in obs_segs:
            if point_to_segment_dist(px, py, x1, y1, x2, y2) < r:
                return False
        return True

    regions = []
    live = set()
    for zone in fields(board, "zone"):
        if str(get(zone, "net_name")[0] if fields(zone, "net_name") else get(zone, "net")[0]).lstrip("/") != "GND":
            continue
        for poly in fields(zone, "filled_polygon"):
            pts = [(p[1], p[2]) for p in fields(get(poly, "pts"), "xy")]
            area = polygon_area(pts)
            if area < 0.15:
                continue
            if not fields(poly, "island"):
                live.add(len(regions))
            regions.append((pts, polygon_bbox(pts), area, get(poly, "layer")[0]))

    if len(live) >= len(regions):
        return []

    placed = []
    used_pairs = set()
    while True:
        candidates = []
        for i, (pi, bi, ai, li) in enumerate(regions):
            for j in range(i):
                if (i, j) in used_pairs:
                    continue
                pj, bj, aj, lj = regions[j]
                if li == lj or (i in live) == (j in live):
                    continue
                if not _bbox_overlap(bi, bj):
                    continue
                new = j if i in live else i
                candidates.append((regions[new][2], i, j, new))
        if not candidates:
            break
        placed_any = False
        for _, i, j, new in sorted(candidates, reverse=True):
            used_pairs.add((i, j))
            pi, bi, _, _ = regions[i]
            pj, bj, _, _ = regions[j]
            ix1, iy1 = max(bi[0], bj[0]), max(bi[1], bj[1])
            ix2, iy2 = min(bi[2], bj[2]), min(bi[3], bj[3])
            if ix2 - ix1 < 0.1 or iy2 - iy1 < 0.1:
                continue
            xs = np.arange(ix1 + 0.05, ix2, 0.10)
            ys = np.arange(iy1 + 0.05, iy2, 0.10)
            if len(xs) == 0 or len(ys) == 0:
                continue
            xx, yy = np.meshgrid(xs, ys)
            inside = points_in_polygon_np(xx, yy, pi) & points_in_polygon_np(xx, yy, pj)
            cand_pts = np.column_stack([xx[inside], yy[inside]])
            if len(cand_pts) == 0:
                continue
            best_pt = None
            best_score = -1.0
            for px, py in cand_pts:
                fx, fy = round(float(px), 3), round(float(py), 3)
                if not point_clear(fx, fy):
                    continue
                if any(math.hypot(fx - ox, fy - oy) < 0.50 for ox, oy in placed):
                    continue
                sc = min(point_to_polygon_boundary_dist(fx, fy, pi), point_to_polygon_boundary_dist(fx, fy, pj))
                if sc > best_score:
                    best_score = sc
                    best_pt = (fx, fy)
            if best_pt is not None:
                placed.append(best_pt)
                live.add(new)
                placed_any = True
                break
        if not placed_any:
            break
    return placed


if __name__ == "__main__":
    for x, y in plan(sex.loads(Path(sys.argv[1]).read_text())):
        print(f"{x:.3f} {y:.3f}")
