"""SiPM detector module v1 schematic. Contract: docs/module-interface.md.

Bias:    J_A.1 BIAS -> R1/C1 -> R2/C2 -> C3 at the SiPM cathode (K).
Signal:  anode (A) -> C4 (DC block) -> J_A.4 STD;  fast output (FO) -> J_A.7 FAST.
Sense:   anode DC return through R3 (1.00k 0.1%) -> R7/C5 -> U2 AIN3 (single-ended; unused AINx, ADDR, ALERT/RDY no-connect).
         Bias voltage is measured on the carrier; R1+R2+R3 drop (2.47k x I_sipm) corrected in firmware from AIN3.
Monitor: U3 SHT40 (T/RH) beside the SiPM, U4 24AA02E48 EEPROM (unique ID + calibration), all on I2C (J_D).
"""
import sys; sys.path.insert(0, "tools")
from pathlib import Path
from sch import Schematic, write_project

D = Path("hardware/module")
write_project(D, "module",
              ["Device", "Connector_Generic", "Mechanical", "power", "Analog_ADC", "Sensor_Humidity", "Memory_EEPROM", "sipm"],
              ["Resistor_SMD", "Capacitor_SMD", "Connector_PinHeader_1.27mm", "Package_SO", "Package_TO_SOT_SMD",
               "Sensor_Humidity", "MountingHole", "sipm", "sensors", "conn"])
s = Schematic("module", "SiPM detector module v1")
R0805, R0603 = "Resistor_SMD:R_0805_2012Metric", "Resistor_SMD:R_0603_1608Metric"
C0805, C0603, C1206 = "Capacitor_SMD:C_0805_2012Metric", "Capacitor_SMD:C_0603_1608Metric", "Capacitor_SMD:C_1206_3216Metric"

# ---- bias filter (row 1) ----
y = 50.8
s.add("R1", "Device", "R", "1k", R0805, (63.5, y), rot=90, nets={"1": "BIAS", "2": "N1"})
s.add("C1", "Device", "C", "1u 100V X7R", C1206, (78.74, y + 7.62), nets={"1": "N1", "2": "GND"})
s.add("R2", "Device", "R", "470", R0805, (96.52, y), rot=90, nets={"1": "N1", "2": "K"})
s.add("C2", "Device", "C", "1u 50V X7R", C0805, (111.76, y + 7.62), nets={"1": "K", "2": "GND"})
s.add("C3", "Device", "C", "1n 100V C0G", C0603, (137.16, y + 7.62), nets={"1": "K", "2": "GND"})

# ---- SiPM + outputs (row 2) ----
y = 101.6
s.add("D1", "sipm", "MicroFJ-60035-TSV", "MicroFJ-60035-TSV", "sipm:MicroFJ-60035-TSV", (88.9, y),
      nets={"K": "K", "A": "A", "FO": "FAST", "NC": "GND"})
s.add("C4", "Device", "C", "1u 50V X7R", C0805, (134.62, y - 2.54), rot=90, nets={"1": "A", "2": "STD"})
s.add("R3", "Device", "R", "1.00k 0.1%", R0805, (119.38, y + 20.32), nets={"1": "A", "2": "GND"})
s.add("R7", "Device", "R", "10k", R0603, (144.78, y + 12.7), rot=90, nets={"1": "A", "2": "VSENSE"})
s.add("C5", "Device", "C", "100n", C0603, (162.56, y + 20.32), nets={"1": "VSENSE", "2": "GND"})

# ---- monitors (row 3) ----
y = 152.4
s.add("U2", "Analog_ADC", "ADS1015IDGS", "ADS1115IDGS", "Package_SO:TSSOP-10_3x3mm_P0.5mm", (76.2, y),
      nets={"1": "GND", "3": "GND", "4": "GND", "5": "GND", "6": "GND", "7": "VSENSE", "8": "3V3", "9": "SDA", "10": "SCL"}, nc=("2",))
s.add("C6", "Device", "C", "100n", C0603, (101.6, y), nets={"1": "3V3", "2": "GND"})
s.add("U3", "Sensor_Humidity", "SHT4x", "SHT40-AD1B", "sensors:Sensirion_DFN-4_1.5x1.5mm_P0.8mm_SHT4x_NoCentralPad",
      (139.7, y), nets={"1": "SDA", "2": "SCL", "3": "3V3", "4": "GND"})
s.add("C7", "Device", "C", "100n", C0603, (160.02, y), nets={"1": "3V3", "2": "GND"})
s.add("U4", "Memory_EEPROM", "24AA02E-OT", "24AA02E48T-I/OT", "Package_TO_SOT_SMD:SOT-23-5", (198.12, y),
      nets={"1": "SCL", "2": "GND", "3": "SDA", "4": "3V3"})
s.add("C8", "Device", "C", "100n", C0603, (220.98, y), nets={"1": "3V3", "2": "GND"})

# ---- connectors to the carrier (module underside) + crystal-holder holes ----
s.add("JA", "Connector_Generic", "Conn_02x04_Odd_Even", "J_A analog", "conn:Samtec_SFMC-104-01-L-D",
      (231.14, 63.5), nets={"1": "BIAS", "2": "GND", "3": "GND", "4": "STD", "5": "GND", "6": "GND", "7": "FAST", "8": "GND"})
s.add("JD", "Connector_Generic", "Conn_02x03_Odd_Even", "J_D digital", "conn:Samtec_SFMC-103-01-L-D",
      (231.14, 101.6), nets={"1": "3V3", "2": "GND", "3": "SDA", "4": "GND", "5": "SCL", "6": "GND"})
s.add("H1", "Mechanical", "MountingHole", "M2 holder", "MountingHole:MountingHole_2.2mm_M2", (259.08, 63.5), in_bom=False)
s.add("H2", "Mechanical", "MountingHole", "M2 holder", "MountingHole:MountingHole_2.2mm_M2", (271.78, 63.5), in_bom=False)

s.add("#FLG01", "power", "PWR_FLAG", "PWR_FLAG", "", (256.54, 101.6), nets={"1": "3V3"}, in_bom=False)
s.add("#FLG02", "power", "PWR_FLAG", "PWR_FLAG", "", (266.7, 101.6), nets={"1": "GND"}, in_bom=False)
s.add("#FLG03", "power", "PWR_FLAG", "PWR_FLAG", "", (276.86, 101.6), nets={"1": "BIAS"}, in_bom=False)
s.note("Interface: docs/module-interface.md. 50 ohm loads and I2C pull-ups live on the carrier.", 50.8, 25.4)
s.note("D1 NC bumps (30) -> GND per onsemi AND9793. U2: VSENSE on AIN3; ADDR=GND -> 0x48; ALERT/RDY unused (NC).", 50.8, 30.48)
s.note("Bias is measured on the carrier; firmware corrects the R1+R2+R3 drop (2.47k) using I_sipm from AIN3. I2C idle during acquisition.", 50.8, 35.56)
import parts
parts.apply(s, "module")
s.write(D / "module.kicad_sch")
print("ok")
