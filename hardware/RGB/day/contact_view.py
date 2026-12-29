"""Generate clean vector contact inspection SVG for J3-J6 / U7 / Q1 on v5 Ø32.0 mm PCB."""
from pathlib import Path

import sexp as sex
from sexp import fields, get, polygon_bbox


def main():
    board = sex.loads(Path("RGB24.kicad_pcb").read_text())
    nets = sex.net_map(board)
    wx1, wy1, wx2, wy2 = 95.0, 109.5, 105.0, 116.0
    scale = 90.0
    w_svg = int((wx2 - wx1) * scale)
    h_svg = int((wy2 - wy1) * scale)
    colors = {"CELL_N": "#fa935e", "BAT": "#65d7df", "GND": "#405e82", "VLED": "#506480", "PACK_N": "#a882e0", "TS": "#61c987"}
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w_svg * 2 + 40}" height="{h_svg + 100}" viewBox="0 0 {w_svg * 2 + 40} {h_svg + 100}">',
        '<rect width="100%" height="100%" fill="#0c121c"/>',
    ]

    def pt(x, y):
        return f"{(x - wx1) * scale:.1f},{(y - wy1) * scale:.1f}"

    for idx, layer in enumerate(("B.Cu", "In2.Cu")):
        gx = 12 + idx * (w_svg + 16)
        out.append(f'<g transform="translate({gx} 46)">')
        out.append(
            f'<text x="0" y="-16" font-family="Helvetica,Arial,sans-serif" font-size="16" fill="#ecf1ff">'
            f'{["B.Cu · Батарейные контакты J3–J6, Q1, R17", "In2.Cu · Плоскость VLED и переходы"][idx]}</text>'
        )
        out.append(f'<clipPath id="c{idx}"><rect width="{w_svg}" height="{h_svg}"/></clipPath>')
        out.append(f'<g clip-path="url(#c{idx})">')
        out.append(f'<rect width="{w_svg}" height="{h_svg}" fill="#142033"/>')
        out.append(f'<circle cx="{(100 - wx1) * scale:.1f}" cy="{(100 - wy1) * scale:.1f}" r="{16.0 * scale:.1f}" fill="#1c2f47" stroke="#52789a" stroke-width="1.5"/>')
        for zone in fields(board, "zone"):
            if get(zone, "layer")[0] != layer:
                continue
            zn = sex.pad_net_name(zone, nets)
            col = colors.get(zn, "#3a4d66")
            for poly in fields(zone, "filled_polygon"):
                pts = [(p[1], p[2]) for p in fields(get(poly, "pts"), "xy")]
                bb = polygon_bbox(pts)
                if bb[2] < wx1 or bb[0] > wx2 or bb[3] < wy1 or bb[1] > wy2:
                    continue
                d = "M" + " ".join(pt(x, y) for x, y in pts) + "Z"
                out.append(f'<path fill="{col}" fill-opacity="0.55" d="{d}"/>')
        for s in fields(board, "segment"):
            if get(s, "layer")[0] != layer:
                continue
            x1, y1 = get(s, "start")[:2]
            x2, y2 = get(s, "end")[:2]
            if max(x1, x2) < wx1 or min(x1, x2) > wx2 or max(y1, y2) < wy1 or min(y1, y2) > wy2:
                continue
            col = colors.get(sex.pad_net_name(s, nets), "#b0bed0")
            sw = get(s, "width")[0] * scale
            out.append(f'<line x1="{(x1 - wx1) * scale:.1f}" y1="{(y1 - wy1) * scale:.1f}" x2="{(x2 - wx1) * scale:.1f}" y2="{(y2 - wy1) * scale:.1f}" stroke="{col}" stroke-width="{sw:.1f}" stroke-linecap="round"/>')
        if idx == 0:
            for f in fields(board, "footprint"):
                if get(f, "layer")[0] != "B.Cu":
                    continue
                fx, fy = get(f, "at")[:2]
                ref = sex.prop_value(f, "Reference")
                for p in fields(f, "pad"):
                    px, py = get(p, "at")[:2]
                    pw, ph = get(p, "size")[:2]
                    cx, cy = fx + px, fy + py
                    if cx + pw < wx1 or cx - pw > wx2 or cy + ph < wy1 or cy - ph > wy2:
                        continue
                    pn = sex.pad_net_name(p, nets)
                    col = colors.get(pn, "#c8d0dc")
                    out.append(f'<rect x="{(cx - pw / 2 - wx1) * scale:.1f}" y="{(cy - ph / 2 - wy1) * scale:.1f}" width="{pw * scale:.1f}" height="{ph * scale:.1f}" fill="{col}" stroke="#0b1018" stroke-width="1"/>')
                    if ref in ("J3", "J4", "J5", "J6"):
                        out.append(f'<text x="{(cx - wx1) * scale:.1f}" y="{(cy - wy1) * scale + 5:.1f}" text-anchor="middle" font-family="Helvetica,Arial,sans-serif" font-size="13" font-weight="bold" fill="#0b1018">{ref} {pn}</text>')
        for v in fields(board, "via"):
            lays = get(v, "layers")
            if layer not in lays and lays != ["F.Cu", "B.Cu"]:
                continue
            vx, vy = get(v, "at")[:2]
            if not (wx1 - 0.5 <= vx <= wx2 + 0.5 and wy1 - 0.5 <= vy <= wy2 + 0.5):
                continue
            sz, dr = get(v, "size")[0] * scale / 2, get(v, "drill")[0] * scale / 2
            col = colors.get(sex.pad_net_name(v, nets), "#b0bed0")
            out.append(f'<circle cx="{(vx - wx1) * scale:.1f}" cy="{(vy - wy1) * scale:.1f}" r="{sz:.1f}" fill="{col}"/>')
            out.append(f'<circle cx="{(vx - wx1) * scale:.1f}" cy="{(vy - wy1) * scale:.1f}" r="{dr:.1f}" fill="#070d17"/>')
        out.append("</g>")
        out.append(
            f'<text x="0" y="{h_svg + 28}" font-family="Helvetica,Arial,sans-serif" font-size="13" fill="#9fb2c7">'
            f'Оранжевый — CELL_N · Бирюзовый — BAT · Зелёный — TS · Фиолетовый — PACK_N</text>'
        )
        out.append("</g>")
    out.append("</svg>")
    Path("contacts.svg").write_text("\n".join(out))


if __name__ == "__main__":
    main()
