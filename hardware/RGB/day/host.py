"""LUMEN RGB24 v5 (4HDI-32) host, sensors, LSE crystal and test pads on B.Cu.

Coordinates are viewed through the LED face; chip() negates local Y for B.Cu so
physical top-view pin ordering on the back side is exact CCW.
"""
from power import labels as power_labels, power


def host(part):
    def chip(ref, value, kind, x, y, body, lands, signals):
        assert len(lands) == len(signals), (ref, len(lands), len(signals))
        part(
            ref,
            value,
            kind,
            x,
            y,
            3,
            [(dx, -dy, w, h, net or f"NC_{ref}_{i+1}") for i, ((dx, dy, w, h), net) in enumerate(zip(lands, signals))],
            body,
        )

    def rc_v(ref, value, x, y, a, b="GND", large=False):
        dy, w, h = (0.8, 0.9, 0.85) if large else (0.475, 0.55, 0.5)
        part(
            ref,
            value,
            "Metric1608" if large else "Metric1005",
            x,
            y,
            3,
            [(0, -dy, w, h, a), (0, dy, w, h, b)],
            (0.8, 1.6) if large else (0.5, 1.0),
        )

    def rc(ref, value, x, y, a, b="GND", large=False):
        dx, w, h = (0.8, 0.85, 0.9) if large else (0.475, 0.5, 0.55)
        part(
            ref,
            value,
            "Metric1608" if large else "Metric1005",
            x,
            y,
            3,
            [(-dx, 0, w, h, a), (dx, 0, w, h, b)],
            (1.6, 0.8) if large else (1.0, 0.5),
        )

    # U3: STM32L432KCU6 (UFQFPN-32) centered at (0.0, 0.0)
    # Shared SPI1: PB3=SCK (26), PB4=MISO (27), PB5=MOSI (28)
    # I2C1 (AF4): PB6=SCL (29), PB7=SDA (30) -> MAX17048 fuel gauge
    # LSE 32.768 kHz: PC14 (2), PC15 (3)
    # PA0=HALL_WKUP (6), PA1=FG_ALRT (7), PA2=STAT1 (8), PA3=STAT2 (9),
    # PA4=CE_N (10), PA5=VLED_EN (11), PA6=NCS_C (12), PA7=NCS_A (13),
    # PB0=EN (14), PB1=INT1 (15), PA8=NCS_B (18), PA15=ACC_CS (25)
    u = [i * 0.5 - 1.75 for i in range(8)]
    chip(
        "U3",
        "STM32L432KCU6",
        "QFN32",
        0.0,
        0.0,
        (5.0, 5.0),
        [(-2.4375, y, 0.875, 0.25) for y in u]
        + [(x, 2.4375, 0.25, 0.875) for x in u]
        + [(2.4375, -y, 0.875, 0.25) for y in u]
        + [(-x, -2.4375, 0.25, 0.875) for x in u]
        + [(0.0, 0.0, 3.5, 3.5)],
        [
            "VIO",
            "OSC32_IN",
            "OSC32_OUT",
            "NRST",
            "VIO",
            "HALL_WKUP",
            "FG_ALRT",
            "STAT1",
            "STAT2",
            "CE_N",
            "VLED_EN",
            "NCS_C",
            "NCS_A",
            "EN",
            "INT1",
            "GND",
            "VIO",
            "NCS_B",
            None,
            None,
            None,
            None,
            "SWDIO",
            "SWCLK",
            "ACC_CS",
            "SCK",
            "MISO",
            "MOSI",
            "I2C_SCL",
            "I2C_SDA",
            "BOOT",
            "GND",
            "GND",
        ],
    )

    # U3 decoupling & LSE crystal placed tightly (<= 4.2 mm) inside U3's inner ring!
    # Left corridor: x ~ -3.95 (between U1 right edge -5.0 and U3 left edge -2.9)
    part(
        "Y1",
        "32.768kHz",
        "XTAL3215",
        -3.95,
        0.55,
        3,
        [(0.0, -1.25, 1.4, 0.9, "OSC32_IN"), (0.0, 1.25, 1.4, 0.9, "OSC32_OUT")],
        (1.5, 3.2),
    )
    rc("C41", "18p", -3.95, -1.85, "OSC32_IN")
    rc("C42", "18p", -3.95, -2.75, "OSC32_OUT")
    rc("C11", "100n", -3.95, 2.85, "VIO")       # near pin 1 (VDD)
    rc("C16", "100n", -2.55, -3.55, "NRST")     # near pin 4 (NRST)
    # Right corridor: x ~ +3.95 (between U3 right edge +2.9 and U2 left edge +5.0)
    rc("C12", "100n", 3.95, -1.65, "VIO")       # near pin 17 (VDDIO2)
    rc("R7", "10k", 3.95, -2.65, "BOOT")        # near pin 31 (BOOT0)
    rc("R33", "100k", 3.95, -0.65, "FG_ALRT", "VIO")  # Pull-up for MAX17048 open-drain ALRT
    # Bottom of U3 (y = +3.75, directly south of pins 9..16, >= 0.20 mm courtyard clearance!)
    rc("C13", "10n", -2.75, 3.75, "VIO")         # VDDA HF bypass (pin 5)
    rc("C14", "1u", -0.95, 3.75, "VIO")          # VDDA bulk (pin 5)
    rc("C15", "4u7", 1.35, 3.75, "VIO", large=True)  # VDD bulk 0603

    # U4: ADXL362BCCZ-R2 (LGA-16) sharing SPI1 MISO/MOSI/SCK
    chip(
        "U4",
        "ADXL362BCCZ-R2",
        "LGA16",
        0.0,
        7.0,
        (3.0, 3.25),
        [(-1.2125, i * 0.5, 0.925, 0.30) for i in range(-2, 3)]
        + [(i * 0.5, 1.275, 0.30, 0.8) for i in range(-1, 2)]
        + [(1.2125, -i * 0.5, 0.925, 0.30) for i in range(-2, 3)]
        + [(-i * 0.5, -1.275, 0.30, 0.8) for i in range(-1, 2)],
        ["VIO", None, None, "SCK", None, "MOSI", "MISO", "ACC_CS", None, None, "INT1", "GND", "GND", "VIO", None, "GND"],
    )
    rc("C17", "100n", -2.65, 7.6, "VIO")
    rc("C18", "100n", 2.65, 7.6, "VIO")
    rc("R6", "47k", -2.65, 5.7, "ACC_CS", "VIO")

    # U10: MAX17048G+T10 Fuel Gauge (TDFN-8, 2.0x2.0 mm, EP) centered on 4-LED intersection
    chip(
        "U10",
        "MAX17048G+T10",
        "TDFN8",
        0.625,
        10.625,
        (2.0, 2.0),
        [(-0.95, 0.5 * i - 0.75, 0.55, 0.25) for i in range(4)]
        + [(0.95, -0.5 * i + 0.75, 0.55, 0.25) for i in range(4)]
        + [(0.0, 0.0, 0.8, 1.4)],
        ["GND", "BAT", "BAT", "GND", "FG_ALRT", "GND", "I2C_SCL", "I2C_SDA", "GND"],
    )
    rc("C39", "100n", 2.55, 10.0, "BAT")
    rc("R29", "4k7", 2.55, 10.9, "I2C_SCL", "VIO")
    rc("R30", "4k7", 2.55, 11.75, "I2C_SDA", "VIO")

    # U11: DRV5032FADBZR Hall-effect magnetic wake/mode switch (SOT-23-3 DBZ)
    chip(
        "U11",
        "DRV5032FADBZR",
        "SOT23_3",
        4.8,
        11.2,
        (2.9, 1.3),
        [(0.95, -1.1, 0.6, 0.9), (-0.95, -1.1, 0.6, 0.9), (0.0, 1.1, 0.6, 0.9)],
        ["VIO", "HALL_WKUP", "GND"],
    )
    rc("C40", "100n", 4.8, 9.2, "VIO")

    # Power subsystem (U5 charger, U9 buck-boost 3.9V, U6 2.8V LDO, U7+Q1 protection, J1-J6)
    power(part, chip)

    # Test pads (all strictly within r <= 15.0 mm, >= 1.6 mm pitch, zero overlaps)
    for i, (net, x, y) in enumerate(
        [
            ("VLED", 7.3, 10.4),
            ("GND", 9.0, 10.4),
            ("VIO", 10.7, 10.4),
            ("SWDIO", 7.3, 11.9),
            ("SWCLK", 9.0, 11.9),
            ("NRST", 10.4, 8.7),
            ("VSYS", 12.1, 8.7),
        ],
        1,
    ):
        part("TP" + str(i), net, "Probe", x, y, 3, [(0, 0, 0.85, 0.85, net)], (0.85, 0.85))


labels_by_ref = {
    "U3": "VDD PC14 PC15 NRST VDDA PA0 PA1 PA2 PA3 PA4 PA5 PA6 PA7 PB0 PB1 VSS VDD PA8 PA9 PA10 PA11 PA12 PA13 PA14 PA15 PB3 PB4 PB5 PB6 PB7 BOOT0 VSS EP",
    "U4": "VDDIO NC RES SCLK RES MOSI MISO CS INT2 RES INT1 GND GND VS NC GND",
    "U10": "CTG CELL VDD GND ALRT QSTRT SCL SDA EP",
    "U11": "VCC OUT GND",
}
labels_by_ref.update(power_labels)


def net_name(net):
    if not net.startswith("NC_"):
        return "/" + net
    _, ref, pin = net.split("_")
    return f"unconnected-({ref}-{labels_by_ref[ref].split()[int(pin)-1]}-Pad{pin})"
