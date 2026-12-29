"""LUMEN 2.0 (v5 · 4HDI-32) parametric mechanical stackup verifier & vector view generator.

Runs with pure Python stdlib (no CadQuery/Shapely required) and matches the exact
editable FreeCAD model mechanical/RGB24/lumen_2_0.FCStd and lumen_2_0.step.
"""
import csv
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Parametric stackup table (mm) — single source of truth matching lumen_2_0.FCStd
PARAMS = dict(
    shell_od=38.40,
    cavity_id=34.00,
    base_thick=1.00,
    liner_h=0.20,
    cell_od=30.00,       # LPR653027 nominal
    cell_h=6.50,
    sleeve_od=31.10,     # reserve envelope
    sleeve_h=7.30,
    cap_h=0.20,
    thermal_pad_h=0.45,
    pcb_z=11.20,         # FR4 bottom face
    pcb_od=32.00,        # Expanded v5 PCB inside Ø34.0 cavity!
    pcb_t=0.80,
    tallest_bot_ic=1.40, # U6 TPS7A0228DBVR (SOT-23-5)
    led_max_h=0.63,      # MHPA0606RGBDT max 0.58 + 0.05 solder
    air_gap_nom=0.65,    # >= 0.55 mm worst-case!
    diffuser_od=28.40,
    diffuser_h=0.40,
    glass_od=28.60,
    glass_h=0.80,
    aperture_id=27.60,   # >= 0.39 mm radial margin to max LED corner (13.408 mm)
    spacer_wall=1.00,    # 4x thicker than v4's 0.25 mm!
    centering_wall=0.90,
    bezel_h=0.72,
    screw_head_h=0.45,
    screw_size="M1.4 + brass insert",
)


def verify():
    p = PARAMS
    z_liner = p["base_thick"]
    z_cell = z_liner + p["liner_h"]
    z_cap = z_cell + p["sleeve_h"]
    z_pad = z_cap + p["cap_h"]
    z_pad_top = z_pad + p["thermal_pad_h"]
    z_bot_ic_min = p["pcb_z"] - p["tallest_bot_ic"]
    z_pcb_top = p["pcb_z"] + p["pcb_t"]
    z_led_top = z_pcb_top + p["led_max_h"]
    z_diff = z_led_top + p["air_gap_nom"]
    z_glass = z_diff + p["diffuser_h"]
    z_bezel = z_glass + p["glass_h"]
    z_top = z_bezel + p["bezel_h"]

    # Worst-case stackup checks
    bot_gap = z_bot_ic_min - z_pad_top
    led_max_corner_r = math.hypot(12.5 + 0.395, 2.5 + 0.395)  # row y=±12.5, x=±2.5 -> 13.218; check row y=±8.75, x=±8.75:
    bom = ROOT.parent.parent / "hardware/RGB/day/bom.csv"
    if bom.exists():
        with bom.open() as f:
            led_max_corner_r = max(
                math.hypot(abs(float(r["x_mm"])) + 0.395, abs(float(r["y_mm"])) + 0.395)
                for r in csv.DictReader(f)
                if r["side"] == "F"
            )
    rad_margin = p["aperture_id"] / 2.0 - led_max_corner_r
    pcb_cav_clearance = (p["cavity_id"] - p["pcb_od"]) / 2.0
    air_gap_wc = p["air_gap_nom"] - 0.10  # FR4 ±0.08 + solder ±0.02

    print("=== LUMEN 2.0 Mechanical Stackup Verification ===")
    print(f"  Outer shell:       Ø{p['shell_od']:.1f} x {z_top:.2f} mm ({z_top + p['screw_head_h']:.2f} mm w/ M1.4 heads)")
    print(f"  Inner cavity:      Ø{p['cavity_id']:.1f} mm | PCB: Ø{p['pcb_od']:.1f} x {p['pcb_t']:.2f} mm (clearance {pcb_cav_clearance:.2f} mm/side)")
    print(f"  Bottom IC gap:     {bot_gap:.2f} mm above thermal pad (tallest B.Cu={p['tallest_bot_ic']:.2f} mm)")
    print(f"  LED Z air gap:     {p['air_gap_nom']:.2f} mm nominal ({air_gap_wc:.2f} mm worst-case)")
    print(f"  Aperture Ø{p['aperture_id']:.1f} mm: max LED corner R={led_max_corner_r:.3f} mm -> margin={rad_margin:.3f} mm/side")
    print(f"  Spacer wall:       {p['spacer_wall']:.2f} mm | Centering ring wall: {p['centering_wall']:.2f} mm")

    assert bot_gap >= 0.40, f"Bottom IC clearance too tight: {bot_gap}"
    assert air_gap_wc >= 0.50, f"LED Z gap too tight: {air_gap_wc}"
    assert rad_margin >= 0.35, f"Aperture radial margin too tight: {rad_margin}"
    assert p["spacer_wall"] >= 0.80
    assert p["centering_wall"] >= 0.80
    print("  ALL MECHANICAL CHECKS PASSED!")
    return dict(
        z_liner=z_liner, z_cell=z_cell, z_cap=z_cap, z_pad=z_pad,
        z_pad_top=z_pad_top, z_bot_ic_min=z_bot_ic_min, z_pcb_top=z_pcb_top,
        z_led_top=z_led_top, z_diff=z_diff, z_glass=z_glass, z_bezel=z_bezel,
        z_top=z_top, rad_margin=rad_margin, air_gap_wc=air_gap_wc, bot_gap=bot_gap,
        led_max_corner_r=led_max_corner_r,
    )


def render_svg(m):
    p = PARAMS
    w, h = 1280, 760
    s = 17.5  # px/mm for cross-section
    cx, zy = 350, 595

    def sx(mm):
        return cx + mm * s

    def sz(mm):
        return zy - mm * s

    def rect(x1, z1, x2, z2, fill, stroke="none", op=1.0):
        rx = sx(min(x1, x2))
        rz = sz(max(z1, z2))
        rw = abs(x2 - x1) * s
        rh = abs(z2 - z1) * s
        return f'<rect x="{rx:.1f}" y="{rz:.1f}" width="{rw:.1f}" height="{rh:.1f}" fill="{fill}" stroke="{stroke}" stroke-opacity="0.7" fill-opacity="{op}"/>'

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
        '<rect width="100%" height="100%" fill="#0d1724"/>',
        '<g font-family="Helvetica,Arial,sans-serif" fill="#e6f0f8">',
        '<text x="36" y="46" font-size="26" font-weight="bold">LUMEN 2.0 · 4HDI-32 · Механический разрез и габариты</text>',
        '<text x="36" y="74" font-size="14" fill="#8fb3c8">Корпус Ø38,4 мм · Плата Ø32,0 × 0,80 мм · Проём Ø27,6 мм · 3× M1.4 с латунными втулками · O-ring</text>',
    ]
    # Shell walls & floor
    svg.append(rect(-19.2, 0, 19.2, 1.0, "#33475b", "#6f8fa8"))
    svg.append(rect(-19.2, 1.0, -17.0, m["z_bezel"], "#33475b", "#6f8fa8"))
    svg.append(rect(17.0, 1.0, 19.2, m["z_bezel"], "#33475b", "#6f8fa8"))
    # Liner + Battery + Sleeve + Cap + Thermal Pad
    svg.append(rect(-15.7, m["z_liner"], 15.7, m["z_cell"], "#3b8fb8"))
    svg.append(rect(-15.0, m["z_cell"], 15.0, m["z_cell"] + p["cell_h"], "#7e90a4"))
    svg.append(rect(-15.55, m["z_cell"], -15.05, m["z_cap"], "#3b8fb8"))
    svg.append(rect(15.05, m["z_cell"], 15.55, m["z_cap"], "#3b8fb8"))
    svg.append(rect(-15.55, m["z_cap"], 15.55, m["z_pad"], "#4a9ec7"))
    svg.append(rect(-3.5, m["z_pad"], 3.5, m["z_pad_top"], "#cc7244"))
    # PCB Seat + Centering ring + FR4 Ø32.0
    svg.append(rect(-16.95, p["pcb_z"] - 0.6, -15.65, p["pcb_z"], "#263648"))
    svg.append(rect(15.65, p["pcb_z"] - 0.6, 16.95, p["pcb_z"], "#263648"))
    svg.append(rect(-16.95, p["pcb_z"], -16.05, m["z_pcb_top"], "#455d75"))
    svg.append(rect(16.05, p["pcb_z"], 16.95, m["z_pcb_top"], "#455d75"))
    svg.append(rect(-16.0, p["pcb_z"], 16.0, m["z_pcb_top"], "#137a5e", "#40c49a"))
    # Bottom component envelopes
    svg.append(rect(-12.2, p["pcb_z"] - 0.90, -5.2, p["pcb_z"], "#253142"))
    svg.append(rect(-2.5, p["pcb_z"] - 0.65, 2.5, p["pcb_z"], "#253142"))
    svg.append(rect(5.2, p["pcb_z"] - 0.90, 12.2, p["pcb_z"], "#253142"))
    svg.append(rect(10.3, p["pcb_z"] - 1.40, 13.3, p["pcb_z"], "#e06d42"))
    # LEDs (row of 21)
    for i in range(-10, 11):
        svg.append(rect(i * 1.25 - 0.345, m["z_pcb_top"], i * 1.25 + 0.345, m["z_led_top"], "#1f242b", "#778899"))
    # Spacer (1.0 mm wall!) & Optic ring
    svg.append(rect(-14.8, m["z_pcb_top"], -13.8, m["z_diff"], "#223142", "#6b88a8"))
    svg.append(rect(13.8, m["z_pcb_top"], 14.8, m["z_diff"], "#223142", "#6b88a8"))
    svg.append(rect(-16.9, m["z_pcb_top"], -14.85, m["z_bezel"], "#2a3c50"))
    svg.append(rect(14.85, m["z_pcb_top"], 16.9, m["z_bezel"], "#2a3c50"))
    # Diffuser & Glass & Bezel & O-ring
    svg.append(rect(-14.2, m["z_diff"], 14.2, m["z_glass"], "#d8e7ec", "#ffffff", 0.85))
    svg.append(rect(-14.3, m["z_glass"], 14.3, m["z_bezel"], "#8cd0e8", "#c2ebfa", 0.55))
    svg.append(rect(-19.2, m["z_bezel"], -13.8, m["z_top"], "#d19b43", "#f0cb82"))
    svg.append(rect(13.8, m["z_bezel"], 19.2, m["z_top"], "#d19b43", "#f0cb82"))
    # O-rings
    for ox in (-16.2, 16.2):
        svg.append(f'<circle cx="{sx(ox):.1f}" cy="{sz(m["z_bezel"]):.1f}" r="{0.35 * s:.1f}" fill="#1a1d22" stroke="#68d6c8" stroke-width="1"/>')
    # Brass inserts + M1.4 screws
    for bx in (-18.0, 18.0):
        svg.append(rect(bx - 0.92, m["z_bezel"] - 3.0, bx + 0.92, m["z_bezel"] - 0.2, "#c8a33a"))
        svg.append(rect(bx - 0.68, m["z_bezel"] - 2.6, bx + 0.68, m["z_top"], "#bfc8d0"))
        svg.append(rect(bx - 1.25, m["z_top"], bx + 1.25, m["z_top"] + 0.45, "#d8dfe6"))

    # Callouts panel (right side)
    notes = [
        ("Высота до обода", f"{m['z_top']:.2f} мм ({m['z_top'] + p['screw_head_h']:.2f} мм с винтами)"),
        ("Корпус / Полость", "Ø38,4 мм / Ø34,0 мм"),
        ("Плата PCB (4HDI)", "Ø32,0 × 0,80 мм (+34% площади vs v4)"),
        ("Зазор PCB–стенка", "1,00 мм / сторона (кольцо 0,90 мм)"),
        ("Аккумулятор", "LPR653027 Ø30 × 6,5 мм (резерв Ø31,1 × 7,3)"),
        ("Термопрокладка NTC", f"Z = {m['z_pad']:.2f}..{m['z_pad_top']:.2f} мм (прижим к банке)"),
        ("Зазор под U6 (1,4 мм)", f"{m['bot_gap']:.2f} мм (с запасом)"),
        ("Воздух над LED", f"{p['air_gap_nom']:.2f} мм ном. / {m['air_gap_wc']:.2f} мм min (vs 0,12 в v4!)"),
        ("Световой проём", f"Ø{p['aperture_id']:.1f} мм (запас {m['rad_margin']:.3f} мм/ст.)"),
        ("Стенка проставки", "1,00 мм (vs 0,25 мм в v4!)"),
        ("Крепёж и защита", "3× M1.4 + латунные втулки + O-ring"),
        ("Редактируемый CAD", "lumen_2_0.FCStd (FreeCAD) + lumen_2_0.step"),
    ]
    svg.append('<rect x="745" y="118" width="500" height="530" rx="12" fill="#132234" stroke="#2f4f6b"/>')
    svg.append('<text x="772" y="158" font-size="18" font-weight="bold" fill="#7ce5d6">Ключевые параметры LUMEN 2.0</text>')
    for i, (k, v) in enumerate(notes):
        y = 198 + i * 36
        svg.append(f'<text x="772" y="{y}" font-size="13" fill="#92b0c4">{k}</text>')
        svg.append(f'<text x="965" y="{y}" font-size="13" font-weight="bold" fill="#f0f6fb">{v}</text>')
        svg.append(f'<line x1="772" y1="{y + 11}" x2="1220" y2="{y + 11}" stroke="#1f354b" stroke-width="1"/>')

    # Dimension arrows below cross-section
    svg.append(f'<line x1="{sx(-19.2):.1f}" y1="635" x2="{sx(19.2):.1f}" y2="635" stroke="#7ce5d6" stroke-width="1.5"/>')
    svg.append(f'<text x="{sx(0):.1f}" y="657" text-anchor="middle" font-size="14" fill="#7ce5d6">Ø38,4 мм внешний габарит корпуса</text>')
    svg.append(f'<line x1="{sx(-16.0):.1f}" y1="678" x2="{sx(16.0):.1f}" y2="678" stroke="#40c49a" stroke-width="1.5"/>')
    svg.append(f'<text x="{sx(0):.1f}" y="700" text-anchor="middle" font-size="14" fill="#40c49a">Ø32,0 мм плата 4HDI-32 (матрица 341 RGB)</text>')
    svg.append(f'<text x="{sx(0):.1f}" y="732" text-anchor="middle" font-size="12" fill="#829eb2">Z = 0,00 мм (дно корпуса) → Z = {m["z_top"]:.2f} мм (лицевой обод)</text>')
    svg.append("</g></svg>")
    out = ROOT / "views.svg"
    out.write_text("\n".join(svg))
    print(f"Wrote {out}")


if __name__ == "__main__":
    metrics = verify()
    render_svg(metrics)
