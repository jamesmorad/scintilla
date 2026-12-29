"""Orderable parts for every board: one place, written into each schematic symbol as Manufacturer / MPN / Description
fields (make_sch.py calls apply()), and exported to the DigiKey-ready lists by tools/bom.py.

Selection rules: DigiKey-stocked manufacturers; passives in one family per type (Samsung CL caps, Yageo RC
resistors) so they are easy to re-order; voltage ratings with margin; DNP parts still get a real part so they can be
fitted later without a new search.

Choices that needed research (2026-12-15, notes in docs/parts.md):
- Module/carrier stacking pair: Samtec SFMC (socket, module back) + TFM (shrouded header, breakout), lead style -01 through-hole,
  -L gold. Samtec lists SFMC as TFM's board mate; through-hole -01/-01 mated height 5.97 mm (TFM catalog page).
- LEDs: Bivar UV3TZ-405-15 (405 nm, InGaN, water clear, 15 deg) and Kingbright WP710A10ZGC (InGaN green, 525 nm
  dominant, clear). Both 3 mm T-1 radial.
- SiPM: onsemi MICROFJ-60035-TSV-TR, DigiKey 5556-MICROFJ-60035-TSV-TRCT-ND (cut tape = MSL 4: reflow within 72 h).
"""

Y = "YAGEO"
SS = "Samsung Electro-Mechanics"
TDK = "TDK Corporation"
# Caps chosen from DigiKey substitutes the user pulled 2026-12-15 (in stock, specs kept); see docs/parts.md

CAT = {
    "module": {
        "C1": (TDK, "C3216X7R2A105K160AA", "CAP CER 1UF 100V X7R 1206"),
        "C2": (Y, "CC0805KKX7R9BB105", "CAP CER 1UF 50V X7R 0805"),
        "C3": (TDK, "C1608C0G2A102J080AA", "CAP CER 1000PF 100V C0G 0603"),
        "C4": (Y, "CC0805KKX7R9BB105", "CAP CER 1UF 50V X7R 0805"),
        "C5": (Y, "CC0603KRX7R9BB104", "CAP CER 0.1UF 50V X7R 0603"),
        "C6": (Y, "CC0603KRX7R9BB104", "CAP CER 0.1UF 50V X7R 0603"),
        "C7": (Y, "CC0603KRX7R9BB104", "CAP CER 0.1UF 50V X7R 0603"),
        "C8": (Y, "CC0603KRX7R9BB104", "CAP CER 0.1UF 50V X7R 0603"),
        "D1": ("onsemi", "MICROFJ-60035-TSV-TR", "SiPM 6MM 35UM J-SERIES TSV BGA36"),
        "JA": ("Samtec Inc.", "SFMC-104-01-L-D", "CONN RCPT 8POS 1.27MM 2ROW TH GOLD"),
        "JD": ("Samtec Inc.", "SFMC-103-01-S-D", "CONN RCPT 6POS 1.27MM 2ROW TH GOLD"),
        "R1": ("Panasonic Electronic Components", "ERJ-P06F1001V", "RES 1K 1% 1/2W 0805"),
        "R2": ("Panasonic Electronic Components", "ERJ-P06F4700V", "RES 470 1% 1/2W 0805"),
        "R3": ("Panasonic Electronic Components", "ERJ-PB6B1001V", "RES 1K 0.1% 1/4W 0805"),
        "R7": (Y, "RC0603FR-0710KL", "RES 10K 1% 1/10W 0603"),
        "U2": ("Texas Instruments", "ADS1115IDGSR", "IC ADC 16BIT SIGMA-DELTA 10VSSOP"),
        "U3": ("Sensirion AG", "SHT40-AD1B-R2", "SENSOR HUMIDITY/TEMP I2C 0x44 DFN-4"),
        "U4": ("Microchip Technology", "24AA02E48T-I/OT", "IC EEPROM 2KBIT I2C EUI-48 SOT23-5"),
    },
    "breakout": {
        "C1": (TDK, "C2012X7R2A104K125AA", "CAP CER 0.1UF 100V X7R 0805"),
        "C2": ("Murata Electronics", "GRM21BR61E106KA73L", "CAP CER 10UF 25V X5R 0805"),
        "R5": ("Panasonic Electronic Components", "ERJ-P06F1001V", "RES 1K 1% 1/2W 0805"),
        "D1": ("Vishay General Semiconductor - Diodes Division", "1N4148W-E3-08", "DIODE 100V 150MA SOD123"),
        "J1": ("GCT", "RFPC-SMA28-F", "CONN SMA JACK STR 50OHM PCB TH"),
        "J2": ("GCT", "RFPC-SMA28-F", "CONN SMA JACK STR 50OHM PCB TH"),
        "J3": ("GCT", "RFPC-SMA28-F", "CONN SMA JACK STR 50OHM PCB TH"),
        "J4": ("JST Sales America Inc.", "BM04B-SRSS-TB", "CONN HEADER 4POS 1MM VERT SMD (QWIIC)"),
        "JA": ("Samtec Inc.", "TFM-104-01-L-D", "CONN HEADER SHROUDED 8POS 1.27MM 2ROW TH GOLD"),
        "JD": ("Samtec Inc.", "TFM-103-01-L-D", "CONN HEADER SHROUDED 6POS 1.27MM 2ROW TH GOLD"),
        "R1": (Y, "RC0805FR-0749R9L", "RES 49.9 1% 1/8W 0805 (DNP)"),
        "R2": (Y, "RC0805FR-0749R9L", "RES 49.9 1% 1/8W 0805 (DNP)"),
        "R3": (Y, "RC0805FR-074K7L", "RES 4.7K 1% 1/8W 0805"),
        "R4": (Y, "RC0805FR-074K7L", "RES 4.7K 1% 1/8W 0805"),
    },
    "led_board": {
        "CPK": (Y, "CC0805JRNPO9BN470", "CAP CER 47PF 50V C0G 0805 (DNP, value to tune)"),
        "D1": ("Bivar Inc.", "UV3TZ-405-15", "LED 405NM 3MM WATER CLEAR 15DEG (alt: WP710A10ZGC green)"),
        "D2": ("onsemi", "BAT54HT1G", "DIODE SCHOTTKY 30V 200MA SOD323 (DNP)"),
        "J1": ("Samtec Inc.", "SMA-J-P-H-ST-EM1", "CONN SMA JACK STR 50OHM EDGE MOUNT"),
        "RS": (Y, "RC0805FR-0733RL", "RES 33 1% 1/8W 0805"),
        "RT1": ("Vishay Dale", "CRCW0805100RFKEA", "RES 100 1% 1/4W 0805"),
        "RT2": ("Vishay Dale", "CRCW0805100RFKEA", "RES 100 1% 1/4W 0805"),
    },
}

# Extra line items that are not on any schematic (ordered with the boards).
EXTRAS = [
    ("Kingbright", "WP710A10ZGC", "LED GREEN 525NM 3MM CLEAR (second LED for the LED board)", 1),
    (Y, "CC0805JRNPO9BN220", "CAP CER 22PF 50V C0G 0805 (LED board CPK tuning spare)", 5),
    (Y, "CC0805JRNPO9BN470", "CAP CER 47PF 50V C0G 0805 (LED board CPK, not fitted by default)", 5),
    (Y, "CC0805JRNPO9BN101", "CAP CER 100PF 50V C0G 0805 (LED board CPK tuning spare)", 5),
    ("Chip Quik Inc.", "MINISQUEEGE-1", "STENCIL SQUEEGEE (module paste stencil)", 1),
    # bench side of the coax channels: the oscilloscope has 1 Mohm inputs, so STD and FAST are terminated at a tee
    ("Amphenol RF", "31-208-RFX", "ADAPT BNC TEE JACK-PLUG-JACK 50 OHM (STD, FAST at the oscilloscope; BIAS meter tap at the box)", 3),
    ("Cinch Connectivity Solutions AIM-Cambridge", "27-9008", "BNC PLUG TERMINATOR 50 OHM (one for FAST; one spare and test sample, not cleared for STD)", 2),
    ("Mueller Electric Co", "BU-00260", "ADAPT BNC JACK TO DOUBLE BANANA PLUG (bias supply, BIAS meter)", 2),
    # checks before first power (hardware/breakout/README.md, bench procedure)
    ("Samtec Inc.", "SFMC-104-01-L-D", "bench: two dummy-load plugs", 2),
    ("KEMET", "R82EC3470DQ70K", "CAP FILM 0.47UF 100V RADIAL (bench: termination pulse test)", 2),
    ("TE Connectivity Passive Product", "ROX1SJ2K7", "RES 2.7K 5% 1W AXIAL (bench: bias dummy load)", 2),
    ("TE Connectivity Passive Product", "ROX1SJ10K", "RES 10K 5% 1W AXIAL (bench: 3V3 injection)", 2),
    ("Vishay Beyschlag/Draloric/BC Components", "SFR25H0001004JA500", "RES 1M 5% 1/2W AXIAL (bench: bias dummy load)", 2),
    ("Chip Quik Inc.", "TS391SNL10", "SOLDER PASTE SAC305 T4 NO-CLEAN 10CC (module reflow)", 1),
    # dark box I2C feedthrough (docs/parts.md): M8 A-coded 4-pin, rear panel mount, walls up to ~3.5 mm
    ("NorComp Inc.", "855-004-103R004", "CONN M8 4POS MALE PANEL REAR MOUNT SOLDER CUP (dark box I2C feedthrough)", 1),
    ("Amphenol LTW", "8-04AFFM-SL7A01", "CBL M8 4POS FEMALE TO WIRE 1M (dark box I2C, outside run)", 1),
    ("Adafruit Industries LLC", "5384", "STEMMA QT/QWIIC CABLE 300MM (cut in half: Qwiic pigtails for the M8 feedthrough)", 2),
    # dark box (docs/dark-box.md): Hammond 1550Z124, all feedthroughs on one short wall
    ("Hammond Manufacturing", "1550Z124", "BOX AL 222.5X146.5X55MM GASKETED (dark box)", 1),
    ("Amphenol RF", "31-220N-RFX", "ADAPT BNC JACK-JACK BULKHEAD 50 OHM (LED, BIAS, STD, FAST feedthroughs)", 4),
    ("RF Solutions", "ADP-SMAF-BNCM", "ADAPT BNC PLUG TO SMA JACK (inside face of each bulkhead)", 4),
    ("TE Connectivity Linx", "CSE-SGAM-152-SGAM", "COAX CBL SMA PLUG-PLUG RG316 6IN (wall adapter to breakout: BIAS, STD, FAST)", 3),
    ("Amphenol RF", "135103-01-M0.25", "COAX CBL SMA PLUG TO R/A PLUG RG316 250MM (wall adapter to LED board)", 1),
    ("Würth Elektronik", "970060244", "STANDOFF HEX M2 F-F BRASS 6MM (module to breakout through H5/H6; crystal collar screws in)", 4),
]

MECHANICAL = {"H1", "H2", "H3", "H4", "H5", "H6"}   # holes: no part


def apply(sch, board):
    """Copy Manufacturer / MPN / Description onto every symbol; fail loudly if a part has no entry."""
    cat = CAT[board]
    missing = [p.ref for p in sch.parts if p.ref not in cat and p.ref not in MECHANICAL and p.lib != "power"]
    if missing:
        raise SystemExit(f"{board}: no orderable part for {missing} in tools/parts.py")
    for p in sch.parts:
        if p.ref in cat:
            mfr, mpn, desc = cat[p.ref]
            p.fields.update({"Manufacturer": mfr, "MPN": mpn, "Description": desc})
