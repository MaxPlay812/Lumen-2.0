"""LUMEN RGB24 v5 (4HDI-32) power subsystem on B.Cu.

Includes:
- U5: BQ25185DLHR (exact DLH0010A 2.2x2.0 mm body, 200 mA charge, 4.20 V, CE_N pulled LOW)
- U9: TPS63802DLAR buck-boost -> regulated 3.90 V VLED (enabled by MCU PA5 VLED_EN)
- U6: TPS7A0228DBVR 2.80 V nanopower LDO powered from always-on VSYS
- U7: BQ29737DSER + Q1 CSD85302L protection placed directly beside J3-J6
- D342: PMEG3010ER 30 V 1 A low-Vf Schottky + D343: ESD5Z5.0T1G 5 V TVS on J1/J2
"""
labels = {
    "U5": "SYS BAT STAT2 CE_N GND TS_MR ILIM_VSET ISET STAT1 IN EP",
    "U6": "IN GND EN NC OUT",
    "U7": "NC COUT DOUT VSS BAT VM",
    "U9": "EN MODE AGND FB PG VOUT L2 GND L1 VIN",
    "Q1": "G1 S2 G2 S1",
    "D342": "K A",
    "D343": "K A",
    "L1": "1 2",
    "Y1": "1 2",
}


def power(part, chip):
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

    # U5: BQ25185DLHR aligned to 4-LED intersection (-6.875, +6.875) for EP thermal via!
    # Exact TI DLH0010A body: 2.2 mm x 2.0 mm.
    chip(
        "U5",
        "BQ25185DLHR",
        "WSON10",
        -6.875,
        6.875,
        (2.2, 2.0),
        [(-1.05, 0.4 * i, 0.5, 0.2) for i in range(-2, 3)]
        + [(1.05, -0.4 * i, 0.5, 0.2) for i in range(-2, 3)]
        + [(0.0, 0.0, 0.9, 1.5)],
        ["VSYS", "BAT", "STAT2", "CE_N", "GND", "TS", "VSET", "ICHG", "STAT1", "VIN", "GND"],
    )

    # U6: TPS7A0228DBVR 2.8 V LDO powered from VSYS (always-on rail)
    chip(
        "U6",
        "TPS7A0228DBVR",
        "DBV5",
        11.75,
        6.0,
        (3.0, 3.0),
        [(-1.3, 0.95 * i, 1.1, 0.6) for i in (-1, 0, 1)] + [(1.3, 0.95, 1.1, 0.6), (1.3, -0.95, 1.1, 0.6)],
        ["VSYS", "GND", "VSYS", None, "VIO"],
    )

    # U9: TPS63802DLAR synchronous buck-boost (VSON-10-HR 2.0x3.0 mm, NO exposed pad!)
    # FB = 0.50 V; R27=680k / R28=100k -> VLED = 0.50 * (1 + 680/100) = 3.90 V
    chip(
        "U9",
        "TPS63802DLAR",
        "VSON10_HR",
        5.0,
        6.1,
        (2.0, 3.0),
        [(-0.95, 0.5 * i, 0.65, 0.25) for i in range(-2, 3)]
        + [(0.95, -0.5 * i, 0.65, 0.25) for i in range(-2, 3)],
        ["VLED_EN", "GND", "GND", "FB", None, "VLED", "SW2", "GND", "SW1", "VSYS"],
    )
    # L1: 1.0 uH shielded inductor (2520) cleanly between U9 (edge 6.275) and U6 (edge 10.05)
    part(
        "L1",
        "1u0",
        "IND2520",
        8.15,
        6.1,
        3,
        [(-1.05, 0.0, 0.8, 1.8, "SW1"), (1.05, 0.0, 0.8, 1.8, "SW2")],
        (2.5, 2.0),
    )
    rc("C36", "10u", 6.2, 4.85, "VSYS", large=True)      # U9 input cap (0603)
    rc("C37", "10u", 8.2, 4.85, "VLED", large=True)      # U9 output cap 1 (0603)
    rc("C38", "10u", 8.15, 8.2, "VLED", large=True)     # U9 output cap 2 (0603)
    rc("R27", "680k 1%", 5.4, 8.3, "VLED", "FB")        # FB top resistor
    rc("R28", "100k 1%", 3.9, 8.1, "FB", "GND")         # FB bottom resistor
    rc("C35", "10p", 5.4, 9.1, "VLED", "FB")            # Feed-forward stability cap
    rc("R32", "100k", 3.6, 5.1, "VLED_EN", "GND")       # Keeps VLED OFF during reset/sleep

    # U7: BQ29737DSER + Q1: CSD85302L protection placed right above J3-J6
    chip(
        "U7",
        "BQ29737DSER",
        "DSE6",
        -6.0,
        10.6,
        (1.5, 1.5),
        [(-0.55, -0.5, 0.8, 0.25), (-0.6, 0.0, 0.7, 0.25), (-0.6, 0.5, 0.7, 0.25)]
        + [(0.6, y, 0.7, 0.25) for y in (0.5, 0.0, -0.5)],
        [None, "COUT", "DOUT", "CELL_N", "PROT_BAT", "VM"],
    )
    chip(
        "Q1",
        "CSD85302L",
        "FET4",
        -3.2,
        11.2,
        (1.35, 1.35),
        [(-0.41, -0.41, 0.35, 0.35), (-0.25, 0.33, 0.67, 0.51), (0.41, 0.41, 0.35, 0.35), (0.25, -0.33, 0.67, 0.51)],
        ["DOUT", "PACK_N", "COUT", "CELL_N"],
    )

    # Input protection right beside J1 (RIM_P) and J2 (GND)
    chip(
        "D342",
        "PMEG3010ER",
        "SOD123W",
        -10.6,
        6.0,
        (2.6, 1.6),
        [(1.25, 0.0, 1.0, 1.1), (-1.25, 0.0, 1.0, 1.1)],
        ["VIN", "RIM_P"],
    )
    chip(
        "D343",
        "ESD5Z5.0T1G",
        "SOD523",
        -10.3,
        8.6,
        (1.2, 0.8),
        [(-0.675, 0.0, 0.45, 0.55), (0.675, 0.0, 0.45, 0.55)],
        ["RIM_P", "GND"],
    )

    # U5 power capacitors upgraded to 10u 0603 (>= 3.5 uF effective under DC bias!)
    rc("C19", "10u", -9.5, 7.6, "VIN", large=True)
    rc("C20", "10u", -7.2, 9.0, "BAT", large=True)
    rc("C21", "10u", -10.5, 4.85, "VSYS", large=True)
    rc("C22", "DNP 50p", -4.4, 6.2, "ICHG")
    # U6 LDO caps upgraded to 2u2 0603
    rc("C23", "2u2", 11.75, 4.85, "VSYS", large=True)
    rc("C24", "2u2", 13.7, 5.2, "VIO", large=True)
    # Protection IC passives
    rc("C25", "100n", -5.8, 12.1, "PROT_BAT", "CELL_N")
    rc("R13", "330R", -5.0, 9.0, "BAT", "PROT_BAT")
    rc("R14", "2k2", -3.4, 12.8, "VM")
    rc("R15", "5M1", -8.0, 10.6, "DOUT", "CELL_N")
    rc("R16", "5M1", -3.3, 9.4, "COUT", "PACK_N")
    rc("R17", "0R22 1%", -1.2, 12.6, "PACK_N", "GND", large=True)

    # U5 configuration resistors:
    # R8 = 1k5 1% -> I_CHG = 300 / 1500 = 200 mA
    # R9 = 18k 1% -> V_BATREG = 4.20 V, I_LIM = 500 mA
    # R10 = 10k pulled DOWN to GND -> autonomous charging even if MCU is unpowered/dead!
    rc("R8", "1k5 1%", -4.4, 7.0, "ICHG")
    rc("R9", "18k 1%", -4.4, 7.8, "VSET")
    rc("R10", "10k", -4.8, 5.1, "CE_N", "GND")
    rc("R11", "15k", -6.8, 4.95, "STAT1", "VIO")
    rc("R12", "15k", -5.0, 4.95, "STAT2", "VIO")
    # TS EMI filter cap + optional board-side 10k B3435 NTC footprint (DNP)
    rc("C34", "100n", -8.2, 5.3, "TS", "GND")
    rc("RT1", "DNP 10k", -10.5, 9.4, "TS", "GND")

    # External contact pads: J1/J2 charging on left edge, J3-J6 battery on bottom edge
    for i, (net, x, y) in enumerate(
        [
            ("RIM_P", -13.35, 5.5),
            ("GND", -12.6, 7.6),
            ("BAT", -2.0, 14.15),
            ("CELL_N", 0.0, 14.25),
            ("TS", 2.0, 14.15),
            ("GND", 3.9, 13.75),
        ],
        1,
    ):
        part("J" + str(i), net, "Wire", x, y, 3, [(0, 0, 1.25, 1.15, net)], (1.25, 1.15))
