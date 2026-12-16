"""SiPM detector module v1 layout (run with KiCad's bundled Python from the project root).

Coordinates in mm from the board's top-left corner, top view. 26 x 26 mm, 2 layers (OSH Park 6/6 mil, 10 mil drill).

Floor plan
  centre       D1 SiPM (A1 top-left). 12 x 12 mm crystal keep-out (7..19): nothing but the SiPM, traces only.
  left edge    J_A analog header (bottom side, TH). Anode network beside it: C4 (DC block -> STD), R3 (DC return),
               R7/C5 (current sense -> ADC). The anode leaves the SiPM's left edge straight toward J_A.
  bottom-left  Bias filter R1 -> C1 -> R2 -> C2/C3, cathode fed to D1's F6 corner; A1 joined to F6 inside the
               bump array (both are cathode).
  top band     U2 ADS1115, U4 EEPROM, U3 SHT40 (beside the crystal) + decoupling. I2C bus runs on the bottom layer.
  right edge   J_D digital header (bottom side, TH).
  FAST         leaves D1's right edge, drops to the bottom layer and runs to J_A.7.
  holes        H1 top-right, H2 bottom-left (diagonal) for the crystal holder.
"""
import json
import sys; sys.path.insert(0, "tools")
import pcbnew
from pcb import Board, mm

W = H = 26.0
CX = CY = 13.0
KO = 6.0  # crystal keep-out half-width (crystal 10 mm + wrap + margin)
b = Board("hardware/module/module.net")
b.outline(W, H)
B = pcbnew.B_Cu
SIG, THIN, PWR = 0.2, 0.152, 0.3

DIRS = {"R": (1, 0), "L": (-1, 0), "U": (0, -1), "D": (0, 1)}


def place2(ref, x, y, d):
    """Place a 2-pin part with pad 1 on side d (R/L/U/D) of its centre."""
    dx, dy = DIRS[d]
    for r in (0, 90, 180, 270):
        b.place(ref, x, y, rot=r)
        (x1, y1), (x2, y2) = b.pad(ref, 1), b.pad(ref, 2)
        if (x1 - x2) * dx > 0.1 or (y1 - y2) * dy > 0.1:
            return
    raise RuntimeError(ref)


def T(net, *pts, w=SIG, layer=pcbnew.F_Cu):
    b.track(net, list(pts), width=w, layer=layer)


P = b.pad

# ---------------------------------------------------------------- placement
b.place("D1", CX, CY, rot=0)
b.place("JA", 1.3, 14.905, rot=0, back=True)    # odd pins outer column; pin 1 (BIAS) bottom, pin 7 (FAST) top
b.place("JD", 23.43, 14.27, rot=0, back=True)   # odd pins inner column; pin 1 (3V3) bottom, pin 5 (SCL) top
b.place("H1", 23.5, 2.5)
b.place("H2", 2.6, 23.4)
b.place("U2", 4.3, 3.6, rot=0)                  # ADS1115: SCL/SDA/VDD/AIN3/AIN2 down its right side
b.place("U4", 14.2, 5.4, rot=0)                 # EEPROM
b.place("U3", 20.2, 5.0, rot=0)                 # SHT40, just outside the crystal corner
place2("C6", 10.2, 4.6, "U")
place2("C8", 17.3, 4.9, "U")
place2("C7", 22.3, 7.2, "U")
place2("C5", 6.2, 7.6, "D")
place2("R7", 6.2, 10.8, "D")
place2("C4", 5.0, 13.635, "R")
place2("R3", 5.95, 16.4, "U")
place2("R1", 1.3, 17.3, "U")
place2("C1", 4.7, 19.6, "L")
place2("R2", 10.0, 21.2, "L")
place2("C2", 12.8, 21.6, "U")
place2("C3", 15.2, 21.0, "U")

# ---------------------------------------------------------------- SiPM fan-out (inside the bump array, 0.15 mm)
def bump(rc):
    r, c = "ABCDEF".index(rc[0]), int(rc[1]) - 1
    return (CX - 2.5 + c, CY - 2.5 + r)


xL, xR, yT, yB = CX - 2.5, CX + 2.5, CY - 2.5, CY + 2.5
# cathode: A1 -> between rows A/B -> between cols 5/6 -> F6
T("K", bump("A1"), (xL + 0.5, yT + 0.5), (xR - 0.5, yT + 0.5), (xR - 0.5, yB - 0.5), bump("F6"), w=THIN)
# NC bumps -> GND. Every bump gets at most 2 trace entries so the exposed copper in each 0.47 mm mask
# opening stays nearly equal (AND9793: equal pads). Inside the L: one serpentine B1..B5 > C5..C2 > D2..D5 > E5..E1,
# grounded at both ends (B1, E1 escape left). Row F: F1..F5, escapes down at F1 and F5.
T("GND", bump("B1"), bump("B5"), bump("C5"), bump("C2"), bump("D2"), bump("D5"), bump("E5"), bump("E1"), w=THIN)
T("GND", bump("F1"), bump("F5"), w=THIN)
# outside the L: A2..A6 -> B6 (escapes up at A2, right at B6); E6 escapes right
T("GND", bump("A2"), bump("A6"), bump("B6"), w=THIN)
# anode pair, fast-output pair
T("A", bump("C1"), bump("D1"), w=THIN)
T("FAST", bump("C6"), bump("D6"), w=THIN)
# escapes (thin inside the package, then normal width)
PE = 3.065  # package half-size
T("GND", bump("B1"), (CX - PE - 0.9, bump("B1")[1]), w=THIN)
T("GND", bump("E1"), (CX - PE - 0.9, bump("E1")[1]), w=THIN)
for c in (1, 5):
    T("GND", bump(f"F{c}"), (bump(f"F{c}")[0], CY + PE + 0.9), w=THIN)
T("GND", bump("A2"), (bump("A2")[0], CY - PE - 0.9), w=THIN)
T("GND", bump("B6"), (CX + PE + 0.9, bump("B6")[1]), w=THIN)
T("GND", bump("E6"), (CX + PE + 0.9, bump("E6")[1]), w=THIN)
aM = (xL, CY)                                 # anode midpoint
T("A", aM, (CX - PE - 0.3, CY), w=THIN)
fM = (xR, CY)
T("FAST", fM, (CX + PE + 0.3, CY), w=THIN)
f6 = bump("F6")
T("K", f6, (f6[0] + 0.8, f6[1] + 0.8), w=THIN)

# ---------------------------------------------------------------- analog: anode network + STD
jn = (6.6, CY)
T("A", (CX - PE - 0.3, CY), jn, w=PWR)
T("A", jn, P("C4", 1), w=PWR)
T("A", P("C4", 1), P("R3", 1), w=PWR)
T("A", P("R7", 1), (6.6, P("R7", 1)[1] + 0.4), jn, w=SIG)
T("STD", P("C4", 2), P("JA", 4), w=PWR)
T("GND", P("R3", 2), (P("R3", 2)[0], 18.0), w=PWR)
# VSENSE: R7 -> C5 -> up to U2 AIN3 (pin 7)
T("VSENSE", P("R7", 2), P("C5", 1), (7.5, P("C5", 1)[1]), (7.5, P("U2", 7)[1]), P("U2", 7))
# FAST: via at the SiPM's right edge, bottom layer to J_A.7 (approached from above)
fv = (16.9, CY)
T("FAST", (CX + PE + 0.3, CY), fv, w=PWR)
b.via("FAST", *fv)
T("FAST", fv, (13.7, 9.8), (1.3, 9.8), P("JA", 7), w=PWR, layer=B)

# ---------------------------------------------------------------- bias: J_A.1 -> R1 -> C1 -> R2 -> C2/C3 -> F6
T("BIAS", P("JA", 1), P("R1", 1), w=PWR)
T("N1", P("R1", 2), (1.3, 19.0), (P("C1", 1)[0], 19.0), P("C1", 1), w=PWR)
T("N1", P("C1", 1), (P("C1", 1)[0], 21.2), P("R2", 1), w=PWR)
yk = 19.6
T("K", P("R2", 2), (P("R2", 2)[0], yk), (16.3, yk), (f6[0] + 0.8, f6[1] + 0.8), w=PWR)
T("K", P("C2", 1), (P("C2", 1)[0], yk), w=PWR)
T("K", P("C3", 1), (P("C3", 1)[0], yk), w=PWR)

# ---------------------------------------------------------------- I2C + 3V3: bus on the bottom layer
ySCL, ySDA, yVDD = 1.6, 2.4, 3.2
xSCL, xSDA, xVDD = 21.0, 20.2, 19.4
vSCL, vSDA, vVDD = (8.6, ySCL), (9.4, ySDA), (P("C6", 1)[0], yVDD)
for net, v in (("SCL", vSCL), ("SDA", vSDA), ("3V3", vVDD)):
    b.via(net, *v)
T("SCL", vSCL, (xSCL, ySCL), (xSCL, P("JD", 5)[1]), P("JD", 5), layer=B)
T("SDA", vSDA, (xSDA, ySDA), (xSDA, P("JD", 3)[1]), P("JD", 3), layer=B)
T("3V3", vVDD, (xVDD, yVDD), (xVDD, P("JD", 1)[1]), P("JD", 1), w=PWR, layer=B)
# ADC end (top)
u = P("U2", 10); T("SCL", u, (7.6, u[1]), vSCL)
u = P("U2", 9); T("SDA", u, (8.7, u[1]), vSDA)
u = P("U2", 8); T("3V3", u, (vVDD[0] - 0.4, u[1]), vVDD)
T("3V3", vVDD, P("C6", 1))
# EEPROM (pins: 1 SCL, 2 VSS, 3 SDA left; 4 VCC right)
s1, s2, s3, s4 = P("U4", 1), P("U4", 2), P("U4", 3), P("U4", 4)
T("SCL", s1, (12.0, s1[1]), (12.0, ySCL)); b.via("SCL", 12.0, ySCL)
T("SDA", s3, (11.3, s3[1]), (11.3, ySDA)); b.via("SDA", 11.3, ySDA)
gv = (s2[0] - 0.85, s2[1]); T("GND", s2, gv); b.via("GND", *gv)
T("3V3", s4, (16.3, s4[1]), (16.3, yVDD)); b.via("3V3", 16.3, yVDD)
T("3V3", P("C8", 1), (16.3, P("C8", 1)[1]))
# SHT40 (1 SDA, 2 SCL, 3 VDD, 4 VSS)
t1, t2, t3, t4 = P("U3", 1), P("U3", 2), P("U3", 3), P("U3", 4)
# body is a track keep-out: every pin escapes sideways first
T("SDA", t1, (18.9, t1[1]), (18.9, ySDA)); b.via("SDA", 18.9, ySDA)
T("SCL", t2, (18.3, t2[1]), (18.3, ySCL)); b.via("SCL", 18.3, ySCL)
vv = (xVDD, 6.4)
T("3V3", t3, (21.4, t3[1]), (21.4, vv[1]), vv); b.via("3V3", *vv)
T("3V3", P("C7", 1), (21.4, vv[1]))
gs = (21.6, 4.0); T("GND", t4, (21.3, t4[1]), gs); b.via("GND", *gs)

# ---------------------------------------------------------------- ADC grounds (left side 1,3,4,5; right side 6)
T("GND", P("U2", 3), P("U2", 5))
T("GND", P("U2", 1), (P("U2", 1)[0], 1.35)); b.via("GND", P("U2", 1)[0], 1.35)
T("GND", P("U2", 5), (P("U2", 5)[0], 6.0)); b.via("GND", P("U2", 5)[0], 6.0)
g6 = (6.75, 5.5); T("GND", P("U2", 6), (g6[0], P("U2", 6)[1] + 0.3), g6); b.via("GND", *g6)
# J_D outer-row grounds and J_A boxed grounds tied to neighbours
T("GND", P("JD", 6), P("JD", 2), w=PWR)
T("GND", P("JA", 3), P("JA", 5), w=PWR)
T("GND", P("JA", 5), P("JA", 6), w=PWR)

# ---------------------------------------------------------------- GND stitching
for x, y in [(4.0, 8.4), (8.8, 7.8), (4.4, 11.2), (8.6, 16.6), (8.0, 19.3), (11.3, 23.6), (14.0, 23.6),
             (17.4, 21.6), (18.6, 17.8), (20.2, 16.8), (18.6, 10.8), (17.8, 8.6), (13.0, 8.1), (13.0, 18.0),
             (23.0, 18.6), (23.0, 8.4), (5.0, 24.2), (6.8, 17.4)]:
    b.via("GND", x, y)

# ---------------------------------------------------------------- copper pours (+ no pour under the SiPM)
b.zone("GND", pcbnew.F_Cu, solid=True)
b.zone("GND", B, solid=True)
ra = pcbnew.ZONE(b.b)
ra.SetIsRuleArea(True)
ra.SetLayer(pcbnew.F_Cu)
ra.SetDoNotAllowZoneFills(True)
ra.SetDoNotAllowTracks(False)
ra.SetDoNotAllowVias(True)
ra.SetDoNotAllowPads(False)
ra.SetDoNotAllowFootprints(False)
o = ra.Outline(); o.NewOutline()
for x, y in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
    o.Append(mm(b.ox + CX + x * 3.6), mm(b.oy + CY + y * 3.6))
b.b.Add(ra)

# ---------------------------------------------------------------- silkscreen
def silk_line(x0, y0, x1, y1, layer=pcbnew.F_SilkS, w=0.15):
    s = pcbnew.PCB_SHAPE(b.b); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(b.P(x0, y0)); s.SetEnd(b.P(x1, y1)); s.SetLayer(layer); s.SetWidth(mm(w)); b.b.Add(s)


def silk_text(txt, x, y, size=0.8, layer=pcbnew.F_SilkS, mirror=False):
    t = pcbnew.PCB_TEXT(b.b); t.SetText(txt); t.SetPosition(b.P(x, y)); t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size))); t.SetTextThickness(mm(size * 0.15))
    t.SetMirrored(mirror); b.b.Add(t)


# crystal corner marks (10 mm crystal + 0.2)
c0, c1, L = CX - 5.2, CX + 5.2, 1.2
for (x, y, sx, sy) in [(c0, c0, 1, 1), (c1, c0, -1, 1), (c0, c1, 1, -1), (c1, c1, -1, -1)]:
    silk_line(x, y, x + sx * L, y); silk_line(x, y, x, y + sy * L)
silk_text("SiPM module v1", CX, 24.9, 0.8, pcbnew.B_SilkS, mirror=True)
silk_text("J_A", 2.0, 8.3, 0.8, pcbnew.B_SilkS, mirror=True)
silk_text("J_D", 24.0, 9.6, 0.8, pcbnew.B_SilkS, mirror=True)
for ref in b.fp:
    b.label(ref, visible=False)
b.save("hardware/module/module.kicad_pcb")

# ---------------------------------------------------------------- OSH Park 2-layer rules into the project file
pro = "hardware/module/module.kicad_pro"
d = json.load(open(pro))
d.setdefault("board", {}).setdefault("design_settings", {})["rules"] = {
    "min_clearance": 0.152, "min_track_width": 0.152, "min_via_diameter": 0.5, "min_through_hole_diameter": 0.254,
    "min_via_annular_width": 0.1, "min_copper_edge_clearance": 0.3, "min_hole_clearance": 0.25,
    "min_hole_to_hole": 0.25, "min_silk_clearance": 0.0, "min_text_height": 0.8, "min_text_thickness": 0.12}
json.dump(d, open(pro, "w"), indent=2)
print("saved")
