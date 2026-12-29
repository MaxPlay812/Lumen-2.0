"""Pure-Python KiCad S-expression parser and lightweight 2D geometry helpers.

Replaces external sexpdata/shapely/scipy dependencies with stdlib + numpy only.
"""
from __future__ import annotations

import math
from typing import Any, Iterable, Sequence


def loads(text: str) -> Any:
    """Iterative S-expression parser matching KiCad 8-10 .kicad_pcb/.kicad_sch files."""
    tokens: list[tuple[str, Any]] = []
    n = len(text)
    i = 0
    while i < n:
        ch = text[i]
        if ch in " \t\r\n":
            i += 1
            continue
        if ch == "(":
            tokens.append(("(", "("))
            i += 1
            continue
        if ch == ")":
            tokens.append((")", ")"))
            i += 1
            continue
        if ch == '"':
            i += 1
            start = i
            buf: list[str] = []
            while i < n:
                c = text[i]
                if c == "\\":
                    buf.append(text[start:i])
                    i += 1
                    if i < n:
                        esc = text[i]
                        if esc == "n":
                            buf.append("\n")
                        elif esc == "r":
                            buf.append("\r")
                        elif esc == "t":
                            buf.append("\t")
                        else:
                            buf.append(esc)
                        i += 1
                        start = i
                elif c == '"':
                    buf.append(text[start:i])
                    i += 1
                    break
                else:
                    i += 1
            tokens.append(("STR", "".join(buf)))
            continue
        start = i
        while i < n and text[i] not in " \t\r\n()\"":
            i += 1
        atom = text[start:i]
        if atom[0] in "-+0123456789.":
            try:
                if any(c in atom for c in ".eE"):
                    tokens.append(("NUM", float(atom)))
                else:
                    tokens.append(("NUM", int(atom)))
                continue
            except ValueError:
                pass
        tokens.append(("SYM", atom))

    stack: list[list[Any]] = [[]]
    for kind, val in tokens:
        if kind == "(":
            node: list[Any] = []
            stack[-1].append(node)
            stack.append(node)
        elif kind == ")":
            stack.pop()
        else:
            stack[-1].append(val)
    if len(stack) != 1:
        raise ValueError("Unbalanced parentheses in S-expression")
    return stack[0][0] if len(stack[0]) == 1 else stack[0]


def fields(obj: Any, key: str) -> list[list[Any]]:
    """Return all direct child lists whose head symbol equals key."""
    if not isinstance(obj, list):
        return []
    return [x for x in obj if isinstance(x, list) and x and x[0] == key]


children = fields


def get(obj: Any, key: str) -> list[Any]:
    """Return the tail elements of the first child list matching key."""
    found = fields(obj, key)
    if not found:
        raise KeyError(f"Missing S-expression field: {key}")
    return found[0][1:]


def get_opt(obj: Any, key: str, default: Any = None) -> Any:
    found = fields(obj, key)
    return found[0][1:] if found else default


def net_map(board: list[Any]) -> dict[Any, str]:
    """Build net-id/name -> stripped net name mapping compatible with KiCad 8-10."""
    nets: dict[Any, str] = {}
    for n in fields(board, "net"):
        if len(n) >= 3:
            nets[n[1]] = str(n[2]).lstrip("/")
    for fp in fields(board, "footprint"):
        for pad in fields(fp, "pad"):
            for n in fields(pad, "net"):
                if len(n) == 2:
                    nets[n[1]] = str(n[1]).lstrip("/")
                elif len(n) >= 3:
                    nets[n[1]] = str(n[2]).lstrip("/")
    return nets


def pad_net_name(pad: list[Any], nets: dict[Any, str] | None = None) -> str:
    found = fields(pad, "net")
    if not found:
        return ""
    entry = found[0]
    if len(entry) >= 3:
        return str(entry[2]).lstrip("/")
    raw = entry[1]
    if nets and raw in nets:
        return nets[raw]
    return str(raw).lstrip("/")


def prop_value(obj: list[Any], name: str, default: str = "") -> str:
    for p in fields(obj, "property"):
        if len(p) >= 3 and p[1] == name:
            return str(p[2])
    return default


# --- Lightweight 2D geometry helpers (stdlib + numpy) ---

def point_to_segment_dist(
    px: float, py: float, x1: float, y1: float, x2: float, y2: float
) -> float:
    vx, vy = x2 - x1, y2 - y1
    denom = vx * vx + vy * vy
    if denom <= 1e-18:
        return math.hypot(px - x1, py - y1)
    t = ((px - x1) * vx + (py - y1) * vy) / denom
    if t < 0.0:
        t = 0.0
    elif t > 1.0:
        t = 1.0
    return math.hypot(px - (x1 + t * vx), py - (y1 + t * vy))


def point_to_box_dist(
    px: float, py: float, bx1: float, by1: float, bx2: float, by2: float
) -> float:
    dx = max(bx1 - px, 0.0, px - bx2)
    dy = max(by1 - py, 0.0, py - by2)
    return math.hypot(dx, dy)


def _orient(ax: float, ay: float, bx: float, by: float, cx: float, cy: float) -> float:
    return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)


def segments_intersect(
    a: tuple[float, float],
    b: tuple[float, float],
    c: tuple[float, float],
    d: tuple[float, float],
) -> bool:
    o1 = _orient(a[0], a[1], b[0], b[1], c[0], c[1])
    o2 = _orient(a[0], a[1], b[0], b[1], d[0], d[1])
    o3 = _orient(c[0], c[1], d[0], d[1], a[0], a[1])
    o4 = _orient(c[0], c[1], d[0], d[1], b[0], b[1])
    if ((o1 > 0 and o2 < 0) or (o1 < 0 and o2 > 0)) and (
        (o3 > 0 and o4 < 0) or (o3 < 0 and o4 > 0)
    ):
        return True
    eps = 1e-12
    def on_seg(p, q, r):
        return (
            min(p[0], r[0]) - eps <= q[0] <= max(p[0], r[0]) + eps
            and min(p[1], r[1]) - eps <= q[1] <= max(p[1], r[1]) + eps
        )
    if abs(o1) <= eps and on_seg(a, c, b):
        return True
    if abs(o2) <= eps and on_seg(a, d, b):
        return True
    if abs(o3) <= eps and on_seg(c, a, d):
        return True
    if abs(o4) <= eps and on_seg(c, b, d):
        return True
    return False


def segment_to_segment_dist(
    a: tuple[float, float],
    b: tuple[float, float],
    c: tuple[float, float],
    d: tuple[float, float],
) -> float:
    if segments_intersect(a, b, c, d):
        return 0.0
    return min(
        point_to_segment_dist(a[0], a[1], c[0], c[1], d[0], d[1]),
        point_to_segment_dist(b[0], b[1], c[0], c[1], d[0], d[1]),
        point_to_segment_dist(c[0], c[1], a[0], a[1], b[0], b[1]),
        point_to_segment_dist(d[0], d[1], a[0], a[1], b[0], b[1]),
    )


def segment_to_box_dist(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    bx1: float,
    by1: float,
    bx2: float,
    by2: float,
) -> float:
    if bx1 <= x1 <= bx2 and by1 <= y1 <= by2:
        return 0.0
    if bx1 <= x2 <= bx2 and by1 <= y2 <= by2:
        return 0.0
    a, b = (x1, y1), (x2, y2)
    corners = [(bx1, by1), (bx2, by1), (bx2, by2), (bx1, by2)]
    return min(
        segment_to_segment_dist(a, b, corners[i], corners[(i + 1) % 4])
        for i in range(4)
    )


def boxes_overlap(
    a: tuple[float, float, float, float],
    b: tuple[float, float, float, float],
    margin: float = 0.0,
) -> bool:
    return not (
        a[2] + margin <= b[0]
        or b[2] + margin <= a[0]
        or a[3] + margin <= b[1]
        or b[3] + margin <= a[1]
    )


def polygon_area(pts: Sequence[Sequence[float]]) -> float:
    if len(pts) < 3:
        return 0.0
    s = 0.0
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i][0], pts[i][1]
        x2, y2 = pts[(i + 1) % n][0], pts[(i + 1) % n][1]
        s += x1 * y2 - x2 * y1
    return abs(s) * 0.5


def point_in_polygon(px: float, py: float, pts: Sequence[Sequence[float]]) -> bool:
    inside = False
    n = len(pts)
    j = n - 1
    for i in range(n):
        xi, yi = pts[i][0], pts[i][1]
        xj, yj = pts[j][0], pts[j][1]
        if (yi > py) != (yj > py):
            denom = yj - yi
            if px < xi + (py - yi) * (xj - xi) / denom:
                inside = not inside
        j = i
    return inside


def points_in_polygon_np(xx, yy, pts) -> Any:
    """Vectorized ray-casting point-in-polygon using numpy arrays."""
    import numpy as np

    poly = np.asarray(pts, dtype=float)
    a, b = poly[:, 0], poly[:, 1]
    a_prev, b_prev = np.roll(a, 1), np.roll(b, 1)
    inside = np.zeros(xx.shape, dtype=bool)
    for i in range(len(a)):
        yi, yj = b[i], b_prev[i]
        xi, xj = a[i], a_prev[i]
        cond = (yi > yy) != (yj > yy)
        if np.any(cond):
            x_int = xi + (yy - yi) * (xj - xi) / (yj - yi)
            inside ^= cond & (xx < x_int)
    return inside


def point_to_polygon_boundary_dist(
    px: float, py: float, pts: Sequence[Sequence[float]]
) -> float:
    n = len(pts)
    return min(
        point_to_segment_dist(px, py, pts[i][0], pts[i][1], pts[(i + 1) % n][0], pts[(i + 1) % n][1])
        for i in range(n)
    )


def polygon_bbox(pts: Sequence[Sequence[float]]) -> tuple[float, float, float, float]:
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))


def rotate_point(x: float, y: float, deg: float) -> tuple[float, float]:
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return (x * c - y * s, x * s + y * c)


def flatten_iter(items: Iterable[Any]) -> list[Any]:
    return list(items)
