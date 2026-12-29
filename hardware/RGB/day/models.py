"""Detailed parametric VRML 2.0 package models for KiCad 3D Viewer & renders (mm)."""
from pathlib import Path


def _box(w, h, z, height, color, x=0.0, y=0.0, spec="0.15 0.15 0.15", shin="0.2"):
    points = ", ".join(
        f"{(x + i * w / 2) / 2.54:.6f} {(y + j * h / 2) / 2.54:.6f} {k / 2.54:.6f}"
        for k in (z, z + height)
        for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    )
    return (
        "Shape {\n"
        f" appearance Appearance {{ material Material {{ diffuseColor {color} specularColor {spec} shininess {shin} }} }}\n"
        " geometry IndexedFaceSet {\n"
        f" coord Coordinate {{ point [ {points} ] }}\n"
        " coordIndex [ 3 2 1 0 -1, 4 5 6 7 -1, 0 1 5 4 -1, 1 2 6 5 -1, 2 3 7 6 -1, 3 0 4 7 -1 ]\n"
        " }\n"
        "}\n"
    )


def _lead_strip(count, pitch, edge_x, lead_w, lead_l, z=0.01, h=0.06, horizontal=True):
    s = ""
    for i in range(count):
        d = (i - (count - 1) / 2.0) * pitch
        if horizontal:
            s += _box(lead_l, lead_w, z, h, "0.78 0.79 0.80", edge_x, d, "0.6 0.6 0.6", "0.7")
        else:
            s += _box(lead_w, lead_l, z, h, "0.78 0.79 0.80", d, edge_x, "0.6 0.6 0.6", "0.7")
    return s


def model(kind):
    if kind in ("Probe", "Wire"):
        return ""
    body = ""
    if kind == "MH0606":
        # Black-faced 0606 RGB LED with subtle frosted top lens dome & 4 corner pads
        body += _box(0.69, 0.69, 0.02, 0.22, "0.10 0.11 0.13", spec="0.1 0.1 0.1", shin="0.1")
        body += _box(0.62, 0.62, 0.24, 0.24, "0.20 0.22 0.26", spec="0.35 0.38 0.42", shin="0.5")
        # Subtle RGB micro-dies beneath diffuser + tiny pin-1 anode dot
        body += _box(0.11, 0.11, 0.48, 0.02, "0.85 0.22 0.20", 0.14, -0.14, "0.5 0.2 0.2", "0.6")
        body += _box(0.11, 0.11, 0.48, 0.02, "0.18 0.80 0.32", 0.14, 0.14, "0.2 0.5 0.2", "0.6")
        body += _box(0.11, 0.11, 0.48, 0.02, "0.22 0.45 0.92", -0.14, 0.14, "0.2 0.3 0.6", "0.6")
        body += _box(0.09, 0.09, 0.48, 0.025, "0.88 0.84 0.68", -0.20, -0.20)
        for sx in (-0.25, 0.25):
            for sy in (-0.25, 0.25):
                body += _box(0.20, 0.20, 0.0, 0.03, "0.80 0.78 0.62", sx, sy, "0.7 0.7 0.5", "0.8")
    elif kind.startswith("QFN60"):
        sign = 1 if kind.endswith("_180") else -1
        body += _box(7.0, 7.0, 0.04, 0.76, "0.11 0.12 0.14", spec="0.22 0.24 0.26", shin="0.3")
        body += _box(6.7, 6.7, 0.80, 0.03, "0.14 0.15 0.18")
        body += _box(0.38, 0.38, 0.83, 0.015, "0.82 0.84 0.86", sign * 2.8, -sign * 2.8)
        for side in (-1, 1):
            body += _lead_strip(15, 0.4, side * 3.44, 0.20, 0.22, 0.01, 0.08, True)
            body += _lead_strip(15, 0.4, side * 3.44, 0.20, 0.22, 0.01, 0.08, False)
    elif kind == "QFN32":
        body += _box(5.0, 5.0, 0.04, 0.52, "0.11 0.13 0.16", spec="0.22 0.24 0.26", shin="0.3")
        body += _box(4.7, 4.7, 0.56, 0.025, "0.14 0.16 0.20")
        body += _box(0.32, 0.32, 0.585, 0.015, "0.82 0.84 0.86", -1.9, 1.9)
        for side in (-1, 1):
            body += _lead_strip(8, 0.5, side * 2.46, 0.23, 0.22, 0.01, 0.08, True)
            body += _lead_strip(8, 0.5, side * 2.46, 0.23, 0.22, 0.01, 0.08, False)
    elif kind == "LGA16":
        body += _box(3.0, 3.25, 0.03, 0.85, "0.20 0.22 0.27", spec="0.25 0.25 0.28", shin="0.35")
        body += _box(2.7, 2.95, 0.88, 0.02, "0.24 0.27 0.32")
        body += _box(0.28, 0.28, 0.90, 0.015, "0.88 0.80 0.52", -1.0, 1.15)
    elif kind == "WSON10":
        body += _box(2.2, 2.0, 0.03, 0.72, "0.13 0.15 0.18")
        body += _box(0.24, 0.24, 0.75, 0.015, "0.85 0.86 0.88", -0.72, 0.65)
        for side in (-1, 1):
            body += _lead_strip(5, 0.4, side * 1.07, 0.18, 0.20, 0.01, 0.07, True)
    elif kind == "VSON10_HR":
        body += _box(2.0, 3.0, 0.03, 0.92, "0.13 0.16 0.20")
        body += _box(0.24, 0.24, 0.95, 0.015, "0.85 0.86 0.88", -0.65, 1.05)
        for side in (-1, 1):
            body += _lead_strip(5, 0.5, side * 0.97, 0.22, 0.20, 0.01, 0.07, True)
    elif kind == "TDFN8":
        body += _box(2.0, 2.0, 0.03, 0.70, "0.12 0.14 0.17")
        body += _box(0.22, 0.22, 0.73, 0.015, "0.85 0.86 0.88", -0.65, 0.65)
        for side in (-1, 1):
            body += _lead_strip(4, 0.5, side * 0.97, 0.22, 0.18, 0.01, 0.07, True)
    elif kind == "DSE6":
        body += _box(1.5, 1.5, 0.03, 0.70, "0.13 0.15 0.19")
        body += _box(0.20, 0.20, 0.73, 0.015, "0.85 0.86 0.88", -0.45, 0.45)
        for side in (-1, 1):
            body += _lead_strip(3, 0.5, side * 0.72, 0.22, 0.16, 0.01, 0.06, True)
    elif kind == "FET4":
        body += _box(1.35, 1.35, 0.03, 0.34, "0.15 0.17 0.21")
        body += _box(0.20, 0.20, 0.37, 0.015, "0.88 0.82 0.55", -0.38, 0.38)
    elif kind == "DBV5":
        body += _box(1.6, 2.9, 0.12, 1.15, "0.12 0.14 0.17")
        body += _box(0.25, 0.25, 1.27, 0.015, "0.85 0.86 0.88", -0.50, 1.05)
        for sy in (-0.95, 0.0, 0.95):
            body += _box(0.60, 0.40, 0.0, 0.20, "0.78 0.79 0.80", -1.12, sy, "0.6 0.6 0.6", "0.7")
        for sy in (-0.95, 0.95):
            body += _box(0.60, 0.40, 0.0, 0.20, "0.78 0.79 0.80", 1.12, sy, "0.6 0.6 0.6", "0.7")
    elif kind.startswith("SOT23_3"):
        sign = -1 if kind.endswith("_180") else 1
        body += _box(2.9, 1.3, 0.10, 0.95, "0.12 0.14 0.17")
        body += _box(0.22, 0.22, 1.05, 0.015, "0.85 0.86 0.88", -0.95 * sign, -0.38 * sign)
        for sx in (-0.95, 0.95):
            body += _box(0.42, 0.55, 0.0, 0.18, "0.78 0.79 0.80", sx * sign, -0.95 * sign, "0.6 0.6 0.6", "0.7")
        body += _box(0.42, 0.55, 0.0, 0.18, "0.78 0.79 0.80", 0.0, 0.95 * sign, "0.6 0.6 0.6", "0.7")
    elif kind.startswith("SOD123W"):
        sign = -1 if kind.endswith("_180") else 1
        body += _box(2.6, 1.6, 0.06, 0.92, "0.12 0.13 0.16")
        body += _box(0.28, 1.56, 0.98, 0.02, "0.86 0.88 0.90", 0.85 * sign, 0.0)
        for sx in (-1.32, 1.32):
            body += _box(0.50, 0.92, 0.0, 0.24, "0.78 0.79 0.80", sx, 0.0, "0.6 0.6 0.6", "0.7")
    elif kind == "SOD523":
        body += _box(1.2, 0.8, 0.04, 0.56, "0.12 0.13 0.16")
        body += _box(0.18, 0.78, 0.60, 0.02, "0.86 0.88 0.90", -0.38, 0.0)
        for sx in (-0.65, 0.65):
            body += _box(0.28, 0.40, 0.0, 0.16, "0.78 0.79 0.80", sx, 0.0, "0.6 0.6 0.6", "0.7")
    elif kind == "IND2520":
        body += _box(2.5, 2.0, 0.04, 0.96, "0.26 0.28 0.32", spec="0.25 0.25 0.28", shin="0.3")
        body += _box(2.1, 1.7, 1.00, 0.02, "0.34 0.36 0.40")
        for sx in (-1.05, 1.05):
            body += _box(0.48, 1.85, 0.0, 0.95, "0.78 0.79 0.81", sx, 0.0, "0.7 0.7 0.7", "0.8")
    elif kind.startswith("XTAL3215"):
        body += _box(1.5, 3.2, 0.06, 0.72, "0.62 0.64 0.67", spec="0.6 0.6 0.65", shin="0.7")
        body += _box(1.3, 2.9, 0.78, 0.04, "0.78 0.80 0.82", spec="0.7 0.7 0.7", shin="0.8")
        for sy in (-1.3, 1.3):
            body += _box(1.42, 0.62, 0.0, 0.18, "0.84 0.76 0.48", 0.0, sy, "0.7 0.65 0.4", "0.8")
    elif kind == "Metric1608_V":
        body += _box(0.80, 1.04, 0.03, 0.72, "0.52 0.37 0.25")
        for sy in (-0.66, 0.66):
            body += _box(0.80, 0.28, 0.02, 0.74, "0.80 0.80 0.79", 0.0, sy, "0.7 0.7 0.7", "0.8")
    elif kind.startswith("Metric1608"):
        body += _box(1.04, 0.80, 0.03, 0.72, "0.52 0.37 0.25")
        for sx in (-0.66, 0.66):
            body += _box(0.28, 0.80, 0.02, 0.74, "0.80 0.80 0.79", sx, 0.0, "0.7 0.7 0.7", "0.8")
    elif kind == "Metric1005_V":
        body += _box(0.50, 0.68, 0.03, 0.42, "0.49 0.36 0.24")
        for sy in (-0.42, 0.42):
            body += _box(0.50, 0.16, 0.02, 0.44, "0.80 0.80 0.79", 0.0, sy, "0.7 0.7 0.7", "0.8")
    else:  # Metric1005
        body += _box(0.68, 0.50, 0.03, 0.42, "0.49 0.36 0.24")
        for sx in (-0.42, 0.42):
            body += _box(0.16, 0.50, 0.02, 0.44, "0.80 0.80 0.79", sx, 0.0, "0.7 0.7 0.7", "0.8")
    folder = Path(__file__).parent / "models"
    folder.mkdir(exist_ok=True)
    (folder / (kind + ".wrl")).write_text("#VRML V2.0 utf8\n" + body)
    return '(model "${KIPRJMOD}/models/' + kind + '.wrl" (offset(xyz 0 0 0))(scale(xyz 1 1 1))(rotate(xyz 0 0 0)))'
