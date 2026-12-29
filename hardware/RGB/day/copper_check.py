"""Estimate trace-only losses and sample SPI ground-plane projections on filled KiCad 10 zones."""
import heapq
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import sexp as sex
from sexp import fields, get, point_in_polygon


def main(path):
    board = sex.loads(Path(path).read_text())
    nets = sex.net_map(board)
    layers = ["F.Cu", "In1.Cu", "In2.Cu", "B.Cu"]
    zones = defaultdict(list)
    for zone in fields(board, "zone"):
        znet = sex.pad_net_name(zone, nets)
        for poly in fields(zone, "filled_polygon"):
            pts = np.array([(p[1], p[2]) for p in fields(get(poly, "pts"), "xy")], dtype=float)
            bbox = (pts[:, 0].min(), pts[:, 1].min(), pts[:, 0].max(), pts[:, 1].max())
            zones[get(poly, "layer")[0]].append((znet, pts, bbox))
    assert set(zones) == {"In1.Cu", "In2.Cu", "B.Cu"}, f"Missing filled zones: {set(zones)}"

    for name in ("SCK", "MOSI", "MISO", "BAT", "VIN", "RIM_P", "VSYS", "VLED", "CELL_N", "PACK_N", "GND"):
        segs = [s for s in fields(board, "segment") if sex.pad_net_name(s, nets) == name]
        vias = [v for v in fields(board, "via") if sex.pad_net_name(v, nets) == name]
        graph = defaultdict(list)
        length = Counter()
        cover = Counter()

        def link(a, b, d, w):
            graph[a].append((b, d, w))
            graph[b].append((a, d, w))

        for s in segs:
            z = get(s, "layer")[0]
            a, b = tuple(get(s, "start")[:2]), tuple(get(s, "end")[:2])
            d = math.dist(a, b)
            w = get(s, "width")[0]
            link((*a, z), (*b, z), d, w)
            length[z] += d
            if name in ("SCK", "MOSI", "MISO"):
                n = max(1, math.ceil(d / 0.10))
                for i in range(n):
                    x, y = (a[0] + (b[0] - a[0]) * (i + 0.5) / n, a[1] + (b[1] - a[1]) * (i + 0.5) / n)
                    matched = set()
                    for layer, polys in zones.items():
                        if abs(layers.index(layer) - layers.index(z)) != 1:
                            continue
                        for znet, poly, bb in polys:
                            if bb[0] <= x <= bb[2] and bb[1] <= y <= bb[3] and point_in_polygon(x, y, poly):
                                matched.add(znet)
                                break
                    for znet in matched:
                        cover[znet] += d / n

        for via in vias:
            va, vb = map(layers.index, get(via, "layers"))
            vp = tuple(get(via, "at")[:2])
            for z in range(va, vb):
                link((*vp, layers[z]), (*vp, layers[z + 1]), 0.0, 1.0)

        if name in ("SCK", "MOSI", "MISO"):
            tot = sum(length.values())
            gnd_cov = cover.get("GND", 0.0)
            pct = (100.0 * gnd_cov / tot) if tot else 0.0
            print(f"SPI {name:4s}: len={tot:5.2f} mm, vias={len(vias):2d}, GND_ref={gnd_cov:5.2f} mm ({pct:4.1f}%)")
            continue

        if name in ("VLED", "VSYS"):
            tot = sum(length.values())
            w_min = min((get(s, "width")[0] for s in segs), default=0.0)
            print(f"PWR {name:6s}: len={tot:6.2f} mm, min_w={w_min:.3f} mm, vias={len(vias):3d}")
            continue

        pins = {}
        for f in fields(board, "footprint"):
            ref = sex.prop_value(f, "Reference")
            fx, fy = get(f, "at")[:2]
            for p in fields(f, "pad"):
                if sex.pad_net_name(p, nets) != name:
                    continue
                px, py = get(p, "at")[:2]
                xy = (fx + px, fy + py)
                u = min((u for u in graph if u[2] == "B.Cu"), key=lambda u: math.dist(u[:2], xy))
                pins[f"{ref}.{p[1]}"] = u

        endpoints = {
            "BAT": ("U5.2", "J3.1", 200),
            "VIN": ("D342.1", "U5.10", 220),
            "RIM_P": ("J1.1", "D342.2", 220),
            "CELL_N": ("Q1.4", "J4.1", 200),
            "PACK_N": ("Q1.2", "R17.1", 200),
            "GND": ("R17.2", "J2.1", 200),
        }
        start, end, ma = endpoints[name]
        queue = [(0.0, pins[start], 0.0, 0.0)]
        seen = set()
        while queue:
            r, u, d, narrow = heapq.heappop(queue)
            if u in seen:
                continue
            seen.add(u)
            if u == pins[end]:
                # 1 oz Cu sheet resistance ~ 0.5 mOhm/sq (1 mOhm/sq conservative for 0.5 oz inner/plating)
                r_ohm = r * 0.001
                mv = r_ohm * ma
                mw = r_ohm * (ma / 1000.0) ** 2 * 1000.0
                print(f"PWR {name:6s} {start:6s}->{end:5s}: d={d:5.2f} mm, narrow(0.075)={narrow:4.2f} mm, R~{r_ohm*1000:5.1f} mOhm @ {ma}mA -> {mv:5.2f} mV, {mw:4.2f} mW")
                break
            for v, l, w in graph[u]:
                heapq.heappush(queue, (r + l / w, v, d + l, narrow + (l if w <= 0.076 else 0.0)))


if __name__ == "__main__":
    main(sys.argv[1])
