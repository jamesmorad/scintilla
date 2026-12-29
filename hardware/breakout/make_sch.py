"""Bench breakout carrier v1 schematic. Contract: docs/module-interface.md (the module plugs in from above).

Layout rule: only the module sockets (and small passives) on top; every connector and test loop is vertical on the
BACK, so the top face is flat for a light-tight cover and cables leave from behind.

STD, FAST:  module J_A -> vertical SMA jacks on the back. 49.9R terminations are DNP: terminate each at the scope, once, in 50R
            (DHO924S inputs are 1 Mohm). Do not fit R1/R2 as well: the line would be loaded twice.
BIAS:       bench supply (DP932A) -> vertical SMA jack J3 on the back -> J_A.1. 100n/100V bypass and a
            reverse-polarity clamp diode. A bench supply's current limit is coarse; it protects D1, not the module.
I2C/3V3:    Qwiic (JST-SH vertical BM04B, on the back) -> J_D. Use a Qwiic-to-Dupont cable for 0.1in hosts. 4.7k pull-ups and 3V3 bypass live here.
            R5 is a permanent 1k load on 3V3: if the SiPM shorts, U2's input clamp feeds about 1.3 mA into the rail, and
            a regulator cannot sink it. R5 sits on a capacitor footprint (same 0805 pads).
"""
import sys; sys.path.insert(0, "tools")
from pathlib import Path
from sch import Schematic, write_project

D = Path("hardware/breakout")
D.mkdir(parents=True, exist_ok=True)
write_project(D, "breakout",
              ["Device", "Connector", "Connector_Generic", "Mechanical", "power"],
              ["Resistor_SMD", "Capacitor_SMD", "Diode_SMD", "Connector_Coaxial", "Connector_JST",
               "conn",
               "MountingHole", "mech", "rf"])
s = Schematic("breakout", "Bench breakout carrier v1")
R0805, C0805 = "Resistor_SMD:R_0805_2012Metric", "Capacitor_SMD:C_0805_2012Metric"
SMA = "rf:SMA_GCT_RFPC-SMA28-F_Vertical"   # through-hole vertical jack, mounted on the back

# ---- module sockets
s.add("JA", "Connector_Generic", "Conn_02x04_Odd_Even", "J_A socket", "conn:Samtec_TFM-104-01-L-D",
      (127.0, 76.2), nets={"1": "BIAS", "2": "GND", "3": "GND", "4": "STD", "5": "GND", "6": "GND", "7": "FAST", "8": "GND"})
s.add("JD", "Connector_Generic", "Conn_02x03_Odd_Even", "J_D socket", "conn:Samtec_TFM-103-01-L-D",
      (127.0, 127.0), nets={"1": "3V3", "2": "GND", "3": "SDA", "4": "GND", "5": "SCL", "6": "GND"})

# ---- analog outputs
s.add("J1", "Connector", "Conn_Coaxial", "STD", SMA, (63.5, 50.8), nets={"1": "STD", "2": "GND"})
s.add("R1", "Device", "R", "49.9", R0805, (78.74, 55.88), nets={"1": "STD", "2": "GND"}, dnp=True)
s.add("J2", "Connector", "Conn_Coaxial", "FAST", SMA, (63.5, 81.28), nets={"1": "FAST", "2": "GND"})
s.add("R2", "Device", "R", "49.9", R0805, (78.74, 86.36), nets={"1": "FAST", "2": "GND"}, dnp=True)

# ---- bias input
s.add("J3", "Connector", "Conn_Coaxial", "BIAS in", SMA, (60.96, 106.68), nets={"1": "BIAS", "2": "GND"})
s.add("D1", "Device", "D", "1N4148W", "Diode_SMD:D_SOD-123", (76.2, 116.84), rot=90, nets={"1": "BIAS", "2": "GND"})
s.add("C1", "Device", "C", "100n 100V X7R", C0805, (93.98, 116.84), nets={"1": "BIAS", "2": "GND"})

# ---- I2C / 3V3
s.add("J4", "Connector_Generic", "Conn_01x04", "Qwiic", "Connector_JST:JST_SH_BM04B-SRSS-TB_1x04-1MP_P1.00mm_Vertical",
      (182.88, 127.0), nets={"1": "GND", "2": "3V3", "3": "SDA", "4": "SCL"})
s.add("R3", "Device", "R", "4.7k", R0805, (154.94, 116.84), nets={"1": "3V3", "2": "SDA"})
s.add("R4", "Device", "R", "4.7k", R0805, (165.1, 116.84), nets={"1": "3V3", "2": "SCL"})
s.add("C2", "Device", "C", "10u 10V", C0805, (154.94, 144.78), nets={"1": "3V3", "2": "GND"})
s.add("R5", "Device", "R", "1k", C0805, (165.1, 144.78), nets={"1": "3V3", "2": "GND"})

# ---- mechanics: 4 x M3 corner holes, 2 clearance holes under the module's M2 crystal-holder holes
for i, x in enumerate((205.74, 223.52, 241.3, 259.08), 1):
    s.add(f"H{i}", "Mechanical", "MountingHole", "M3", "MountingHole:MountingHole_3.2mm_M3", (x, 50.8), in_bom=False)
for i, x in enumerate((205.74, 236.22), 5):
    s.add(f"H{i}", "Mechanical", "MountingHole", "M2 clearance", "mech:NPTH_3.0mm_Clearance", (x, 68.58), in_bom=False)
for i, (net, x) in enumerate((("3V3", 215.9), ("GND", 228.6), ("BIAS", 241.3)), 1):
    s.add(f"#FLG0{i}", "power", "PWR_FLAG", "PWR_FLAG", "", (x, 93.98), nets={"1": net}, in_bom=False)

s.note("Carrier for the SiPM module (docs/module-interface.md). Sockets JA/JD sit exactly under the module's headers.", 50.8, 25.4)
s.note("R1/R2 DNP: terminate STD and FAST once each, at the scope (50R). D1 clamps a reversed bias supply. R5: permanent 3V3 load, do not omit.", 50.8, 30.48)
s.note("Power 3V3 before BIAS; ramp BIAS up, and down before 3V3 goes off. Pull-ups here; remove R3/R4 if the I2C host already has them.", 50.8, 35.56)
import parts
parts.apply(s, "breakout")
s.write(D / "breakout.kicad_sch")
print("ok")
