"""LED pulser board layout (run with KiCad's bundled Python). All coordinates in mm from
the board's top-left corner. SMA on the left edge, 50 ohm termination at the connector,
R_S, then the LED near the right edge with the pinhole axis through its centre."""
import sys; sys.path.insert(0, "tools")
import pcbnew
from pcb import Board, write_rules

W, H, YS = 16.5, 17.0, 6.0  # board size, signal-line y
b = Board("hardware/led_board/led_board.net")
b.outline(W, H)


def orient(ref, x, y, want, rots=(0, 90, 180, 270)):
    """Place ref at (x, y), trying rotations until want(pad1_xy, pad2_xy) is true."""
    for r in rots:
        b.place(ref, x, y, rot=r)
        if want(b.pad(ref, 1), b.pad(ref, 2)):
            return r
    raise RuntimeError(f"no orientation for {ref}")


# SMA body hangs off the left edge; footprint's PCB-edge line is 2.1 mm from its origin
b.place("J1", 2.1, YS, rot=180)
orient("RT1", 5.9, 3.9, lambda p1, p2: abs(p1[0] - p2[0]) < 0.01 and p1[1] > p2[1])   # pin1 (SIG) toward signal line
orient("RT2", 5.9, 8.1, lambda p1, p2: abs(p1[0] - p2[0]) < 0.01 and p1[1] < p2[1])
orient("RS", 9.0, YS, lambda p1, p2: abs(p1[1] - p2[1]) < 0.01 and p1[0] < p2[0])     # SIG left, LED_A right
orient("CPK", 9.0, 3.4, lambda p1, p2: abs(p1[1] - p2[1]) < 0.01 and p1[0] < p2[0])
orient("D1", 14.6, YS, lambda p1, p2: abs(p1[1] - p2[1]) < 0.01 and p2[0] < p1[0])   # anode (2) toward RS
orient("D2", 11.92, 10.0, lambda p1, p2: abs(p1[0] - p2[0]) < 0.01 and p1[1] < p2[1])  # cathode (1) up
b.place("H1", 3.0, 14.3)
b.place("H2", 13.5, 14.3)

j = b.pad("J1", 1); rs1, rs2 = b.pad("RS", 1), b.pad("RS", 2)
b.track("SIG", [j, rs1], width=0.6)
b.track("SIG", [b.pad("RT1", 1), (b.pad("RT1", 1)[0], YS)], width=0.6)
b.track("SIG", [b.pad("RT2", 1), (b.pad("RT2", 1)[0], YS)], width=0.6)
c1, c2 = b.pad("CPK", 1), b.pad("CPK", 2)
b.track("SIG", [c1, (c1[0], YS)], width=0.4)
b.track("LED_A", [rs2, b.pad("D1", 2)], width=0.6)
b.track("LED_A", [c2, (c2[0], YS)], width=0.4)
d2k = b.pad("D2", 1)
b.track("LED_A", [d2k, (d2k[0], YS)], width=0.4)

for x, y in [(4.5, 1.0), (4.5, 10.9), (9.0, 1.0), (8.0, 9.0), (8.0, 12.0), (12.0, 1.0), (15.5, 1.0), (15.5, 10.5)]:
    b.via("GND", x, y)
for ref, x, y in [("J1", 2.0, 11.0), ("RT1", 5.9, 1.8), ("RT2", 5.9, 10.4), ("RS", 9.0, 7.7),
                  ("CPK", 9.0, 1.8), ("D1", 13.3, 3.2), ("D2", 13.6, 10.0)]:
    b.label(ref, x, y)
b.label("H1", visible=False)
b.label("H2", visible=False)
b.zone("GND", pcbnew.F_Cu)
b.zone("GND", pcbnew.B_Cu)
b.save("hardware/led_board/led_board.kicad_pcb")
write_rules("hardware/led_board/led_board.kicad_pro")
for r in ("J1", "RT1", "RT2", "RS", "CPK", "D1", "D2"):
    print(r, b.pad(r, 1), b.pad(r, 2))
