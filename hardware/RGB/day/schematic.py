"""Generate the LUMEN RGB24 v5 (4HDI-32) KiCad 10 schematic and symbol library."""
from host import labels_by_ref
from layout import DNP_REFS, components, name, root, uid, xy

pitch = 1.27


def point(x, y):
    return f"{x * pitch:.3f} {y * pitch:.3f}"


def field(key, value, x, y, hidden=False):
    return f'(property "{key}" "{value}" (at {point(x, y)} 0)(effects(font(size 1 1)){"(hide yes)" if hidden else ""}))'


def symbol(type_id, ref, width, height, pins):
    s = f'(symbol "RGB:{type_id}" (pin_names(offset 0.35))(in_bom yes)(on_board yes)'
    s += field("Reference", ref, 0, height + 2) + field("Value", type_id, 0, -height - 2)
    s += f'(symbol "{type_id}_0_1"(rectangle(start {point(-width, height)})(end {point(width, -height)})(stroke(width 0.20)(type default))(fill(type background))))'
    s += f'(symbol "{type_id}_1_1"'
    loc = {}
    for i, (label, kind, side, y) in enumerate(pins, 1):
        x = side * (width + 2)
        angle = 0 if side == -1 else 180
        loc[i] = (x, y, angle)
        s += f'(pin {kind} line(at {point(x, y)} {angle})(length 2.54)(name "{label}"(effects(font(size .8 .8))))(number "{i}"(effects(font(size .7 .7)))))\n'
    lib[type_id] = s + "))"
    locations[type_id] = loc


lib = {}
locations = {}
symbol("LED", "D", 3, 3, [("A", "passive", -1, 0), ("R", "passive", 1, 2), ("G", "passive", 1, 0), ("B", "passive", 1, -2)])
for k in ("C", "R"):
    symbol(k, k, 2, 1, [("~", "passive", -1, 0), ("~", "passive", 1, 0)])
symbol("L", "L", 3, 1, [("1", "passive", -1, 0), ("2", "passive", 1, 0)])
symbol("XTAL", "Y", 3, 1, [("1", "passive", -1, 0), ("2", "passive", 1, 0)])
for k, kind in [("Rail", "passive"), ("Host", "output"), ("Read", "input")]:
    symbol(k, "TP", 2, 1, [("~", kind, 1, 0)])

names = ["CS31", "CS32", "CS33", "MOSI", "SCK", "CS_N", "MISO", "VIO", "SDB", "ISET", "GND", "SEL", "AVCC", "SYNC", "CS1", "CS2", "PGND"]
names += [f"CS{i}" for i in range(3, 17)] + [f"SW{i}" for i in range(1, 7)] + ["PVCC", "PVCC"]
names += [f"SW{i}" for i in range(7, 13)] + [f"CS{i}" for i in range(17, 31)] + ["PGND", "EP"]
pins = []
for i, label in enumerate(names):
    typ = "tri_state" if label == "MISO" else "output" if label.startswith(("CS", "SW")) and label != "CS_N" else "input"
    if label in ("GND", "PVCC", "VIO", "PGND", "AVCC", "EP"):
        typ = "power_in"
    if label == "SYNC":
        typ = "bidirectional"
    if label == "ISET":
        typ = "passive"
    pins.append((label, typ, -1 if i < 31 else 1, 30 - 2 * (i % 31)))
assert len(pins) == 61
symbol("IS31FL3761", "U", 9, 32, pins)

ic_refs = ("U3", "U4", "U5", "U6", "U7", "U9", "U10", "U11", "Q1", "D342", "D343")
for ref in ic_refs:
    lbls = labels_by_ref[ref]
    value, _, lands = components[ref]
    pins = []
    half = (len(lands) + 1) // 2
    for i, label in enumerate(lbls.split()):
        net = lands[i][-1]
        typ = "power_in" if net in ("GND", "VIO") else "bidirectional"
        if net.startswith("NC_"):
            typ = "no_connect"
        elif ref == "U3":
            if net in ("MOSI", "SCK", "EN", "NCS_A", "NCS_B", "NCS_C", "ACC_CS", "VLED_EN", "CE_N", "I2C_SCL"):
                typ = "output"
            elif net in ("INT1", "HALL_WKUP", "FG_ALRT", "STAT1", "STAT2", "MISO"):
                typ = "input"
            elif net in ("OSC32_IN", "OSC32_OUT", "NRST", "BOOT"):
                typ = "input"
        elif ref == "U4":
            typ = "output" if net == "INT1" else "tri_state" if net == "MISO" else "power_in" if net in ("VIO", "GND") else "input"
        elif ref == "U5":
            typ = ["power_out", "passive", "open_collector", "input", "power_in", "passive", "passive", "passive", "open_collector", "passive", "power_in"][i]
        elif ref == "U6":
            typ = ["power_in", "power_in", "input", "no_connect", "power_out"][i]
        elif ref == "U7":
            typ = ["no_connect", "output", "output", "passive", "passive", "passive"][i]
        elif ref == "U9":
            typ = ["input", "input", "power_in", "input", "no_connect", "power_out", "passive", "power_in", "passive", "power_in"][i]
        elif ref == "U10":
            typ = ["power_in", "passive", "power_in", "power_in", "open_collector", "input", "input", "bidirectional", "power_in"][i]
        elif ref == "U11":
            typ = ["power_in", "output", "power_in"][i]
        elif ref == "Q1":
            typ = "input" if i in (0, 2) else "passive"
        else:
            typ = "passive"
        pins.append((label, typ, -1 if i < half else 1, half - 1 - 2 * (i % half)))
    symbol(value, "D" if ref.startswith("D") else "Q" if ref == "Q1" else "U", 9, half + 1, pins)

symbol("Return", "J", 2, 1, [("~", "power_out", 1, 0)])
symbol("Wire", "J", 2, 1, [("~", "passive", 1, 0)])
sheet = uid("sheet")


def text(x, y, value, size=2):
    return f'(text "{value}" (exclude_from_sim no)(at {point(x, y)} 0)(effects(font(size {size} {size}))(justify left bottom))(uuid "{uid(value)}"))'


items = [
    text(22, 21, "LUMEN RGB24 v5 (4HDI-32)    /    341 MHPA0606RGBDT    /    SPI1 SHARED + BUCK-BOOST 3.9V", 3),
    text(22, 29, "4 слоя 1+2+1 Type-II HDI, Ø32.0x0.8 мм, нормы 75/75 мкм, микропереходы 0.10/0.22, скрытые/сквозные 0.15/0.30. Заказ только после стенда."),
    text(458, 27, "ДРАЙВЕРЫ   /   IS31FL3761 (R_ISET=15k, SEL=VIO)", 2.4),
    text(458, 122, "РАЗВЯЗКА И ОБВЯЗКА"),
    text(458, 215, "КОНТРОЛЛЕР STM32L432, ADXL362, MAX17048, DRV5032, LSE 32.768 кГц"),
    text(458, 317, "Общая шина SPI1: PB3=SCK, PB4=MISO (общий), PB5=MOSI. I2C1: PB6/PB7 -> MAX17048."),
    text(458, 325, "U9 TPS63802 -> VLED 3.90V (отключается PA5). U6 TPS7A0228 -> VIO 2.80V (от VSYS)."),
    text(30, 322, "ПИТАНИЕ   /   BQ25185 (200 мА, 4.20 В, CE_N подтянут к GND) + TPS63802 + BQ29737", 2.4),
    text(30, 334, "J1 RIM_P (+TVS D343 + PMEG3010ER D342), J2 GND, J3 BAT, J4 CELL_N, J5 TS, J6 GND"),
    text(30, 410, "CELL_N связан с GND через Q1 и R17 (0R22). Не замыкать через корпус или щуп осциллографа."),
    text(30, 420, "C22 и RT1 помечены DNP. Тепловые переходы 0.15/0.30 внутри EP U1, U2, U3, U5, U8, U10."),
]

r_idx = 0
c_idx = 0
for ref, (value, kind, lands) in components.items():
    k = ref[0]
    if ref in ic_refs:
        k = value
        pos_map = {
            "U1": (485, 72, 35),
            "U2": (553, 72, 35),
            "U8": (621, 72, 35),
            "U3": (485, 240, 21),
            "U4": (563, 240, 12),
            "U10": (620, 240, 8),
            "U11": (675, 240, 6),
            "U5": (58, 356, 10),
            "U6": (122, 356, 8),
            "U7": (190, 356, 8),
            "U9": (258, 356, 8),
            "Q1": (322, 356, 7),
            "D342": (382, 356, 6),
            "D343": (428, 356, 6),
        }
        x, y, dy = pos_map[ref]
    elif ref in ("U1", "U2", "U8"):
        k = value
        x, y, dy = {"U1": (485, 72, 35), "U2": (553, 72, 35), "U8": (621, 72, 35)}[ref]
    elif ref == "L1":
        k = "L"
        x, y, dy = 258, 385, 2.5
    elif ref == "Y1":
        k = "XTAL"
        x, y, dy = 563, 272, 2.5
    elif ref == "RT1":
        k = "R"
        x, y, dy = 58, 392, 2.0
    elif k == "J":
        i = int(ref[1:]) - 1
        k = "Return" if ref in ("J2", "J3") else "Wire"
        x, y, dy = 405, 380 + 9 * i, 2
    elif k == "R":
        x, y, dy = 49 + 52 * (r_idx % 8), 432 + 9 * (r_idx // 8), 2
        r_idx += 1
    elif k == "C":
        x, y, dy = 468 + 46 * (c_idx % 5), 134 + 9 * (c_idx // 5), 2
        c_idx += 1
    elif k == "D":
        i = int(ref[1:]) - 1
        k = "LED"
        gx, gy = xy[i]
        x, y, dy = 21 + 21 * (gx + 10), 43 + 13 * (gy + 10), 4.5
    else:  # TP
        i = int(ref[2:]) - 1
        k = "Rail" if i == 1 else "Read"
        x, y, dy = 475 + 75 * (i // 4), 278 + 9 * (i % 4), 2

    dnp = "yes" if ref in DNP_REFS else "no"
    s = f'(symbol(lib_id "RGB:{k}")(at {point(x, y)} 0)(unit 1)(in_bom yes)(on_board yes)(dnp {dnp})(uuid "{uid("sym"+ref)}")'
    s += field("Reference", ref, x, y - dy) + field("Value", value, x, y + dy, k == "LED") + field("Footprint", "RGB:" + kind, x, y, True)
    for pin, land in enumerate(lands, 1):
        dx, dy_p, angle = locations[k][pin]
        s += f'(pin "{pin}"(uuid "{uid("pin"+ref+"-"+str(pin))}"))'
        if land[-1].startswith("NC_"):
            items.append(f'(no_connect(at {point(x + dx, y - dy_p)})(uuid "{uid("nc"+ref+str(pin))}"))')
            continue
        items.append(
            f'(label "{land[-1]}" (at {point(x + dx, y - dy_p)} {180 - angle})(effects(font(size 0.9 0.9))(justify {"right" if dx < 0 else "left"} bottom))(uuid "{uid("label"+ref+"-"+str(pin))}"))'
        )
    items.append(s + f'(instances(project "{name}"(path "/{sheet}"(reference "{ref}")(unit 1)))))')

symbols = "\n".join(lib.values())
(root / "RGB.kicad_sym").write_text('(kicad_symbol_lib(version 20241209)(generator "lumen_rgb")\n' + symbols.replace('"RGB:', '"') + ")\n")
(root / "sym-lib-table").write_text('(sym_lib_table\n (version 7)\n (lib (name "RGB")(type "KiCad")(uri "${KIPRJMOD}/RGB.kicad_sym")(options "")(descr "")))\n')
(root / "RGB24.kicad_sch").write_text(
    f'(kicad_sch(version 20250114)(generator "lumen_rgb")(uuid "{sheet}")(paper "A1")\n(lib_symbols '
    + symbols
    + ")\n"
    + "\n".join(items)
    + '\n(sheet_instances(path "/"(page "1"))))\n'
)
print(f"Generated v5 schematic with {len(components)} components")
