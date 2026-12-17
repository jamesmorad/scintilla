"""Bench breakout carrier v1 layout (run with KiCad's bundled Python from the project root).

mm from the board's top-left corner, TOP view (back-side parts are given in the same top-view coordinates).

Layout rule: the TOP face carries only the two module sockets and four 0805 passives under the module, so it is flat
for a light-tight cover. Every connector and test loop is VERTICAL on the BACK: cables and probes leave from behind,
so nothing needs clearance around the perimeter and the board can be the end of a narrow box.

  top      J_A / J_D sockets, placed from the module's pin coordinates and checked pin by pin.
           R3/R4 I2C pull-ups and C2/C3 3V3 bypass, inside the module outline (all <= 1.3 mm tall) and
           clear of the TFM shrouds (5.59 mm tall, the module SFMC sockets plug into them; mated height 5.97 mm).
  back     J2 FAST and J1 STD vertical SMA (GCT RFPC-SMA28-F), ~19 mm apart so each 8 mm coupling nut can be turned
           by hand or wrench. DNP 49.9R loads R1/R2 at the jacks.
           J3 BIAS vertical SMA (same GCT RFPC-SMA28-F) in a 5 mm strip added on the right (board 36 -> 41 mm wide:
           nowhere on 36 x 36 kept 15 mm from both signal jacks clear of the standoffs and module holes).
           D1 reverse clamp above it, C1 bypass below it, both on the centre pin.
           J4 Qwiic, vertical BM04B: the plug goes straight in from behind.
           No test loops: the module only runs sealed in the dark box (2026-12-15 decision).
  holes    4 x M3 corners outside the module outline; 2 x 3 mm clearance holes under the module's M2 holes.
"""
import json
import math
import sys; sys.path.insert(0, "tools")
import pcbnew
from pcb import Board, mm

W, H = 41.0, 36.0
OX, OY = 5.0, 5.0                       # module top-left corner on the carrier
MOD_JA = {1: (1.30, 14.905), 2: (2.57, 14.905), 3: (1.30, 13.635), 4: (2.57, 13.635),
          5: (1.30, 12.365), 6: (2.57, 12.365), 7: (1.30, 11.095), 8: (2.57, 11.095)}
MOD_JD = {1: (23.43, 14.27), 2: (24.70, 14.27), 3: (23.43, 13.00), 4: (24.70, 13.00), 5: (23.43, 11.73), 6: (24.70, 11.73)}
MOD_HOLES = [(23.5, 2.5), (2.6, 23.4)]
SMA_MIN_SPACING = 15.0                  # plug nut is ~9.2 mm across corners; leave room for a wrench

b = Board("hardware/breakout/breakout.net")
b.outline(W, H)
F, B = pcbnew.F_Cu, pcbnew.B_Cu
SIG, RF, PWR = 0.25, 0.8, 0.4
P = b.pad
DIRS = {"R": (1, 0), "L": (-1, 0), "U": (0, -1), "D": (0, 1)}


def place2(ref, x, y, d, back=False):
    """2-pad part with pad 1 toward direction d."""
    dx, dy = DIRS[d]
    for r in (0, 90, 180, 270):
        b.place(ref, x, y, rot=r, back=back)
        (x1, y1), (x2, y2) = P(ref, 1), P(ref, 2)
        if (x1 - x2) * dx > 0.1 or (y1 - y2) * dy > 0.1:
            return
    raise RuntimeError(ref)


def place_where(ref, x, y, ok, back=False):
    for r in (0, 90, 180, 270):
        b.place(ref, x, y, rot=r, back=back)
        if ok():
            return r
    raise RuntimeError(f"{ref}: no rotation satisfies the constraint")


def place_matching(ref, pins):
    """Place a socket so every pad n lands on module pin n (carrier coordinates)."""
    x1, y1 = OX + pins[1][0], OY + pins[1][1]
    return place_where(ref, x1, y1, lambda: all(
        abs(P(ref, n)[0] - (OX + px)) < 0.01 and abs(P(ref, n)[1] - (OY + py)) < 0.01 for n, (px, py) in pins.items()))


def T(net, *pts, w=SIG, layer=F):
    b.track(net, list(pts), width=w, layer=layer)


# ---------------------------------------------------------------- placement
print("JA rot", place_matching("JA", MOD_JA), " JD rot", place_matching("JD", MOD_JD))
ja = {n: P("JA", n) for n in range(1, 9)}
jd = {n: P("JD", n) for n in range(1, 7)}
for ref, (x, y) in zip(("H1", "H2", "H3", "H4"), [(2.6, 2.6), (W - 2.6, 2.6), (2.6, H - 2.6), (W - 2.6, H - 2.6)]):
    b.place(ref, x, y)
for ref, (x, y) in zip(("H5", "H6"), MOD_HOLES):
    b.place(ref, OX + x, OY + y)

# back: SMA jacks
SF, SS = (10.5, 8.5), (14.5, 28.0)
b.place("J2", *SF, back=True)
b.place("J1", *SS, back=True)
assert math.dist(SF, SS) >= SMA_MIN_SPACING, math.dist(SF, SS)
place2("R2", SF[0], 14.5, "U", back=True)
place2("R1", SS[0], 21.5, "D", back=True)
# back: bias SMA in the right strip, D1 (pad 1 = cathode = BIAS) above, C1 below, both pointing at the centre pin
SB = (36.2, 18.0)
b.place("J3", *SB, back=True)
for other in (SF, SS):
    assert math.dist(SB, other) >= SMA_MIN_SPACING, (SB, other)
place2("D1", SB[0], 10.5, "D", back=True)
place2("C1", SB[0], 25.5, "U", back=True)
# back: Qwiic, pads 4..1 left to right (SCL, SDA, 3V3, GND)
QX, QY = 27.0, 27.0
# (on the back, SCL-leftmost puts the contact row on the far side; the traces pass between the mounting pads)
place_where("J4", QX, QY, lambda: P("J4", 4)[0] < P("J4", 1)[0] - 2.5 and abs(P("J4", 4)[1] - P("J4", 1)[1]) < 0.01,
            back=True)
# top: I2C pull-ups and 3V3 bypass under the module
place2("R4", 23.8, 15.0, "L")                       # pad 1 3V3, pad 2 SCL
place2("R3", 23.8, 18.0, "L")                       # pad 1 3V3, pad 2 SDA
place2("C2", 24.0, 23.6, "U")
place2("C3", 26.5, 23.6, "U")  # below the JD shroud
q = {n: P("J4", n) for n in (1, 2, 3, 4)}
print("J3", P("J3", 1), " J4", [q[n] for n in (4, 3, 2, 1)])

# ---------------------------------------------------------------- analog outputs (top layer, straight to the jacks)
T("FAST", ja[7], (ja[7][0], 14.6), (SF[0], 14.6), SF, w=RF)
T("STD", ja[4], (9.6, ja[4][1]), (SS[0], ja[4][1] + 3.4), SS, w=RF)
T("FAST", SF, P("R2", 1), w=RF, layer=B)
T("STD", SS, P("R1", 1), w=RF, layer=B)
T("GND", ja[3], ja[5], ja[6], ja[8], w=PWR)

# ---------------------------------------------------------------- bias (back layer)
# up from the jack's centre pin to D1, across above its ground posts and the JD tails, below J2, down and in to J_A pin 1
yb, xb = 13.0, 12.0
T("BIAS", P("C1", 1), P("J3", 1), (SB[0], yb), P("D1", 1), w=PWR, layer=B)
T("BIAS", (SB[0], yb), (xb, yb), (xb, 21.0), (ja[1][0], 21.0), ja[1], w=PWR, layer=B)

# ---------------------------------------------------------------- I2C / 3V3
# back: three verticals dropping straight onto the Qwiic pads
T("SCL", jd[5], (q[4][0], jd[5][1]), q[4], layer=B)
T("SDA", jd[3], (q[3][0], jd[3][1]), q[3], layer=B)
T("3V3", jd[1], (q[2][0], jd[1][1]), q[2], layer=B)
# top: pull-ups and bypass, fed from the socket pins (through-hole, so both layers)
x3 = 22.0
T("SCL", jd[5], (jd[5][0], P("R4", 2)[1]), P("R4", 2))
T("SDA", jd[3], P("R3", 2))
T("3V3", jd[1], (jd[1][0], 21.0), (x3, 21.0), (x3, P("R4", 1)[1]), P("R4", 1), w=PWR)
T("3V3", (x3, P("R3", 1)[1]), P("R3", 1), w=PWR)
for c in ("C2", "C3"):
    T("3V3", P(c, 1), (P(c, 1)[0], 21.0), w=PWR)

# ---------------------------------------------------------------- GND stitching: grid, skipping anything nearby
segs = []
for t in b.b.GetTracks():
    if isinstance(t, pcbnew.PCB_TRACK) and not isinstance(t, pcbnew.PCB_VIA):
        s, e = t.GetStart(), t.GetEnd()
        segs.append(((pcbnew.ToMM(s.x) - 100, pcbnew.ToMM(s.y) - 100), (pcbnew.ToMM(e.x) - 100, pcbnew.ToMM(e.y) - 100),
                     pcbnew.ToMM(t.GetWidth()) / 2))
rects = []
for fp in b.b.GetFootprints():
    for pd in fp.Pads():
        bb = pd.GetBoundingBox()
        rects.append([pcbnew.ToMM(v) - 100 for v in (bb.GetX(), bb.GetY(), bb.GetRight(), bb.GetBottom())])


def seg_dist(p, a, c):
    (px, py), (ax, ay), (cx, cy) = p, a, c
    vx, vy = cx - ax, cy - ay
    L = vx * vx + vy * vy
    u = 0 if L == 0 else max(0, min(1, ((px - ax) * vx + (py - ay) * vy) / L))
    return math.hypot(px - ax - u * vx, py - ay - u * vy)


def rect_dist(p, r):
    return math.hypot(max(r[0] - p[0], 0, p[0] - r[2]), max(r[1] - p[1], 0, p[1] - r[3]))


nv = 0
for i in range(12):
    for j in range(12):
        p = (1.6 + i * 3.0, 1.6 + j * 3.0)
        if all(seg_dist(p, a, c) - hw > 0.65 for a, c, hw in segs) and all(rect_dist(p, r) > 0.8 for r in rects):
            b.via("GND", *p); nv += 1
print("stitching vias", nv)
b.zone("GND", F, solid=True)
b.zone("GND", B, solid=True)

# ---------------------------------------------------------------- silkscreen
def silk_line(x0, y0, x1, y1, layer=pcbnew.F_SilkS, w=0.15):
    s = pcbnew.PCB_SHAPE(b.b); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(b.P(x0, y0)); s.SetEnd(b.P(x1, y1)); s.SetLayer(layer); s.SetWidth(mm(w)); b.b.Add(s)


def silk_text(txt, x, y, size=1.0, back=False, angle=0):
    t = pcbnew.PCB_TEXT(b.b); t.SetText(txt); t.SetPosition(b.P(x, y))
    t.SetLayer(pcbnew.B_SilkS if back else pcbnew.F_SilkS)
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size))); t.SetTextThickness(mm(size * 0.15))
    t.SetTextAngleDegrees(angle); t.SetMirrored(back); b.b.Add(t)


for (x, y, sx, sy) in [(OX, OY, 1, 1), (OX + 26, OY, -1, 1), (OX, OY + 26, 1, -1), (OX + 26, OY + 26, -1, -1)]:
    silk_line(x, y, x + sx * 2.0, y); silk_line(x, y, x, y + sy * 2.0)
silk_text("SiPM module", OX + 15, OY + 1.4, 1.0)
silk_text("connectors on back", OX + 19.5, OY + 24.8, 0.8)
silk_text("FAST", SF[0], 3.3, 0.9, back=True)
silk_text("STD", SS[0], 32.7, 0.9, back=True)
silk_text("BIAS", SB[0], 29.0, 0.9, back=True)
silk_text("Qwiic", QX, 31.0, 0.9, back=True)
silk_text("SiPM breakout v1", 21.0, 2.0, 0.9, back=True)
for ref in b.fp:
    b.label(ref, visible=False)
b.save("hardware/breakout/breakout.kicad_pcb")

pro = "hardware/breakout/breakout.kicad_pro"
d = json.load(open(pro))
d.setdefault("board", {}).setdefault("design_settings", {})["rules"] = {
    "min_clearance": 0.152, "min_track_width": 0.152, "min_via_diameter": 0.5, "min_through_hole_diameter": 0.254,
    "min_via_annular_width": 0.1, "min_copper_edge_clearance": 0.3, "min_hole_clearance": 0.25,
    "min_hole_to_hole": 0.25, "min_silk_clearance": 0.0, "min_text_height": 0.7, "min_text_thickness": 0.1}
json.dump(d, open(pro, "w"), indent=2)
print("saved")
