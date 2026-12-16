"""LED pulser board: 50 ohm terminated SMA input -> R_S (|| C_PK) -> 3 mm THT LED.
Same board for both colours (~405-420 nm and ~520-530 nm, bare InGaN, no phosphor)."""
import sys; sys.path.insert(0, "tools")
from pathlib import Path
from sch import Schematic, write_project

D = Path("hardware/led_board")
write_project(D, "led_board", ["Device", "Connector", "Mechanical"],
              ["Connector_Coaxial", "Resistor_SMD", "Capacitor_SMD", "LED_THT", "Diode_SMD", "MountingHole"])
s = Schematic("led_board", "LED pulser board v1")
X0, Y0 = 60.96, 76.2
s.add("J1", "Connector", "Conn_Coaxial", "SMA edge",
      "Connector_Coaxial:SMA_Samtec_SMA-J-P-H-ST-EM1_EdgeMount", (X0, Y0), nets={"1": "SIG", "2": "GND"})
s.add("RT1", "Device", "R", "100R 0805", "Resistor_SMD:R_0805_2012Metric", (X0 + 20.32, Y0 - 15.24), nets={"1": "SIG", "2": "GND"})
s.add("RT2", "Device", "R", "100R 0805", "Resistor_SMD:R_0805_2012Metric", (X0 + 20.32, Y0 + 15.24), nets={"1": "SIG", "2": "GND"})
s.add("RS", "Device", "R", "33R 0805", "Resistor_SMD:R_0805_2012Metric", (X0 + 48.26, Y0), rot=90, nets={"1": "SIG", "2": "LED_A"})
s.add("CPK", "Device", "C", "10-100p (DNP)", "Capacitor_SMD:C_0805_2012Metric", (X0 + 48.26, Y0 - 15.24), rot=90,
      nets={"1": "SIG", "2": "LED_A"}, dnp=True)
s.add("D1", "Device", "LED", "LED 3mm (see note)", "LED_THT:LED_D3.0mm", (X0 + 78.74, Y0), rot=90,
      nets={"2": "LED_A", "1": "GND"})
s.add("D2", "Device", "D_Schottky", "Schottky (DNP)", "Diode_SMD:D_SOD-323", (X0 + 101.6, Y0), rot=90,
      nets={"1": "LED_A", "2": "GND"}, dnp=True)
s.add("H1", "Mechanical", "MountingHole_Pad", "M2 to can", "MountingHole:MountingHole_2.2mm_M2_Pad_Via", (X0, Y0 + 30.48), nets={"1": "GND"}, in_bom=False)
s.add("H2", "Mechanical", "MountingHole_Pad", "M2 to can", "MountingHole:MountingHole_2.2mm_M2_Pad_Via", (X0 + 15.24, Y0 + 30.48), nets={"1": "GND"}, in_bom=False)
s.note("RT1 || RT2 = 50 ohm termination at the connector. Generator low level 0 to -1 V (LED reverse limit ~5 V).", X0 - 10, Y0 - 50)
s.note("D1: bare InGaN, no phosphor: ~405-420 nm (reference) or ~520-530 nm (near CsI emission). Same board for both.", X0 - 10, Y0 - 40)
s.note("CPK speeds the LED turn-on (fit only if needed). D2 clamps reverse voltage (fit only if needed).", X0 - 10, Y0 - 45)
import parts
parts.apply(s, "led_board")
s.write(D / "led_board.kicad_sch")
print("ok")
