"""Printed parts for the dark box (Hammond 1550Z124).

    uv run python mechanical/dark_box/make_parts.py

Writes print/<part>.stl (print files: on the bed, print face down), stl/<part>.stl (the same parts placed in the
box, for the viewer and renders), step/assembly.step (parts + boards placed in the box), and
fit-check results to stdout. Render with render.py.

Frame (mm): x along the box from the inside face of the feedthrough wall, y across (0..138.5),
z up from the inside floor. Optical axis: y = Y_AX, z = Z_AX (the SiPM centre).

Two set-ups:
  gamma        crystal in its collar on the SiPM; check source on its rail carriage, facing the crystal
  calibration  collar and crystal removed; LED carriage on the rail, cardstock pinhole slider between LED and bare SiPM
"""
import json
import math
import sys
from pathlib import Path
import cadquery as cq

HERE = Path(__file__).parent
ROOT = HERE.parent.parent
(HERE / "stl").mkdir(exist_ok=True)
(HERE / "step").mkdir(exist_ok=True)

from layout import *  # noqa: F401,F403  (positions shared with tools/build_scene.py)


def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def cyl_x(x0, x1, y, z, d):
    return cq.Workplane("YZ").circle(d / 2).extrude(x1 - x0).translate((x0, y, z))


def cyl_y(y0, y1, x, z, d):
    return cq.Workplane("XZ").circle(d / 2).extrude(-(y1 - y0)).translate((x, y0, z))


def cyl_z(z0, z1, x, y, d):
    return cq.Workplane("XY").circle(d / 2).extrude(z1 - z0).translate((x, y, z0))


# ---------------- Hammond 1550Z124 model (vendor/1550Z124.stp, from hammfg.com) ----------------
# STEP frame: X along, Y up (lid seat at 0, floor top at -47), Z across. Into ours:
#   x = X + 107.265, y = 69.265 - Z, z = Y + 47
VENDOR = ROOT / "reference" / "vendor-cad" / "hammond-1550Z124.stp"
HAM = {}
PARTIAL = "--partial" in sys.argv        # accept missing vendor models; the result is then not a complete fit check
PARTIAL_HELP = "The fit cannot be checked completely. To build anyway: make mechanical PARTIAL=1"
if VENDOR.exists():
    import OCP
    from OCP.gp import gp_Trsf
    t = gp_Trsf()
    t.SetValues(1, 0, 0, 107.265, 0, 0, -1, 69.265, 0, 1, 0, 47.0)
    sol = cq.importers.importStep(str(VENDOR)).solids().vals()
    big = sorted(sol, key=lambda v: -v.Volume())
    for name, v in (("box_body", big[0]), ("box_lid", big[1])):
        HAM[name] = cq.Shape(OCP.BRepBuilderAPI.BRepBuilderAPI_Transform(v.wrapped, t, True).Shape())

# ground-screw bosses (#6 self-tapping, 3.0 mm pilot): merged into the corner posts and columns
BOSSES = [(15.265, 5.265), (15.265, 133.265), (199.265, 5.265), (199.265, 133.265)]
BOSS_R = 4.6


def boss_top(bx, by):
    """Highest z with material in an annulus around the boss's pilot hole (bisection on the vendor model)."""
    if "box_body" not in HAM:
        return 10.0
    ring_ = cq.Solid.makeCylinder(3.8, 60, cq.Vector(bx, by, 0)).cut(cq.Solid.makeCylinder(2.0, 60, cq.Vector(bx, by, 0)))
    lo, hi = 0.5, 40.0
    for _ in range(20):
        mid = (lo + hi) / 2
        sl = ring_.intersect(cq.Solid.makeBox(20, 20, 0.05, cq.Vector(bx - 10, by - 10, mid)))
        if HAM["box_body"].intersect(sl).Volume() > 1e-4:
            lo = mid
        else:
            hi = mid
    return lo


# ---------------- base plate + rail ----------------
# The plate fills the box floor: its outline is the inside of the box at floor level less 0.5 mm all round, so the
# walls, corner posts and bosses locate it. Without the vendor model, the inside rectangle with the corners cut away.
PLATE_CLR = 0.8                                   # to the cast walls, webs and bosses: castings vary
base = box(PLATE_CLR, IN_L - PLATE_CLR, PLATE_CLR, IN_W - PLATE_CLR, 0, PLATE_T)
if "box_body" in HAM:
    # the walls are drafted and filleted into the floor, so they come in furthest at the floor: section there and
    # cut that outline straight up, so the plate's edges are vertical (no overhang when printed)
    sec = cq.Workplane("XY").add(cq.Shape.cast(HAM["box_body"].wrapped)).section(0.05).faces().vals()
    floor = cq.Workplane()
    for f in sec:
        floor = floor.add(cq.Solid.extrudeLinear(f.translate(cq.Vector(0, 0, -1.0)), cq.Vector(0, 0, PLATE_T + 2)))
    for dx, dy in ((PLATE_CLR, 0), (-PLATE_CLR, 0), (0, PLATE_CLR), (0, -PLATE_CLR), (0, 0)):
        for sol in floor.vals():
            base = base.cut(cq.Workplane().add(sol.translate(cq.Vector(dx, dy, 0))))
else:
    for (bx, by) in BOSSES:
        base = base.cut(box(bx - 16, bx + 16, by - 16, by + 16, 0, PLATE_T))
base = cq.Workplane().add(max(base.solids().vals(), key=lambda v: v.Volume()))   # drop slivers left in corners
base = base.union(box(*RAIL_X, Y_AX - RAIL_W / 2, Y_AX + RAIL_W / 2, PLATE_T, PLATE_T + RAIL_H))
BOSS_H = {(bx, by): boss_top(bx, by) for (bx, by) in BOSSES}
# Hold-down: at each floor boss a post rises from the plate's edge round the boss, and a 3 mm cap on top sits on the
# boss. An M4 screw goes through the cap into the boss, whose Ø3.0 hole is drilled 3.3 and tapped M4. The caps'
# undersides are the only part of the plate that needs support when printing.
CAP_T, CAP_R, POST_IN = 3.0, 7.6, 4.9
plate_foot = cq.Solid.extrudeLinear(base.faces("<Z").val(), cq.Vector(0, 0, 40))
for (bx, by) in BOSSES:
    h = BOSS_H[(bx, by)]
    post = cq.Solid.makeCylinder(CAP_R, h - PLATE_T, cq.Vector(bx, by, PLATE_T)).cut(
        cq.Solid.makeCylinder(POST_IN, h - PLATE_T, cq.Vector(bx, by, PLATE_T))).intersect(plate_foot)
    cap = cq.Solid.makeCylinder(CAP_R, CAP_T, cq.Vector(bx, by, h))
    ped = cq.Workplane().add(post).union(cq.Workplane().add(cap))
    if "box_body" in HAM:
        for dx, dy in ((PLATE_CLR, 0), (-PLATE_CLR, 0), (0, PLATE_CLR), (0, -PLATE_CLR), (0, 0)):
            ped = ped.cut(cq.Workplane().add(HAM["box_body"].translate(cq.Vector(dx, dy, 0))))
    base = base.union(ped).cut(cyl_z(h, h + CAP_T, bx, by, 5.0))       # M4, 0.5 mm float for boss position
SUPPORTED = {"base_plate": [(bx, by, CAP_R + 0.5) for (bx, by) in BOSSES]}   # support allowed here, nowhere else

# ---------------- breakout frame ----------------
# A picture frame on the breakout's front face, where there are no jacks: the back of the board is left entirely open
# for the SMA plugs. Four M3 screws go in from the jack side, through the board's corner holes, into heat-set inserts
# in the frame's corner gussets. A foot on the front sits on the base plate and takes two M3 screws into inserts in
# the plate. Prints flat on its back face.
FR_T = 5.0                                       # frame thickness (module back face is 5.97 in front of the board)
FR_W = 4.0                                       # bars outside the board outline
GUSSET = 11.0                                    # corner gusset legs, along the board edges
FOOT_L = 16.0
INSERT_D, INSERT_L = 4.0, 4.0                    # M3 heat-set insert: hole diameter and length
yb1, yb0 = BRK_Y0, BRK_Y0 - BRK_W
z0, z1 = BOARD_Z0, BOARD_Z0 + BRK_H
xf0, xf1 = XB + T_PCB, XB + T_PCB + FR_T
frame = box(xf0, xf1, yb0 - FR_W, yb1 + FR_W, PLATE_T, z1 + FR_W).cut(box(xf0, xf1, yb0, yb1, z0, z1))
for (cy_, cz_, sy, sz) in ((yb0, z0, 1, 1), (yb1, z0, -1, 1), (yb0, z1, 1, -1), (yb1, z1, -1, -1)):
    tri = (cq.Workplane("YZ").polyline([(cy_, cz_), (cy_ + sy * GUSSET, cz_), (cy_, cz_ + sz * GUSSET)]).close()
           .extrude(FR_T).translate((xf0, 0, 0)))
    frame = frame.union(tri)
frame = frame.union(box(xf0, xf0 + FOOT_L, yb0 - FR_W, yb1 + FR_W, PLATE_T, z0))
FOOT_HOLES = [(xf1 + (FOOT_L - FR_T) / 2, yb0 + 6.0), (xf1 + (FOOT_L - FR_T) / 2, yb1 - 6.0)]
for (hx, hy) in BRK_HOLES:
    y, z = brk(hx, hy)
    frame = frame.cut(cyl_x(xf0, xf1, y, z, INSERT_D))
for (x, y) in FOOT_HOLES:
    frame = frame.cut(cyl_z(PLATE_T, z0, x, y, 3.4))
    base = base.cut(cyl_z(0, PLATE_T, x, y, INSERT_D))

# ---------------- crystal collar ----------------
WRAP = 0.3                                      # PTFE wrap allowance per side
GAP_TOP = 0.58                                  # cube top to roof (PTFE + thin foam)
ROOF = 1.2
COL_H = SIPM_TOP + CUBE + GAP_TOP + ROOF        # collar top above the module face (12.5)
WALL_Z0 = 2.6                                   # pocket walls start ~1 mm above the tallest parts under them (U4, C1)
inner = CUBE + 2 * WRAP
outer = inner + 2 * 1.2
xc0, xc1 = X_MODF, X_MODF + COL_H
cy, cz = mod(*SIPM_M)
collar = box(X_MODF + WALL_Z0, xc1, cy - outer / 2, cy + outer / 2, cz - outer / 2, cz + outer / 2)
feet = [mod(*h) for h in MOD_H]
for (y, z) in feet:
    collar = collar.union(cyl_x(xc0, xc1, y, z, 4.2))                # 0.9 mm wall round the M2; clears C1 and U3
(ya, za), (yb_, zb) = feet
import math
L = math.hypot(yb_ - ya, zb - za)
ang = math.degrees(math.atan2(zb - za, yb_ - ya))
arm = (cq.Workplane("YZ").rect(L, 5.0).extrude(2.5)
       .rotate((0, 0, 0), (1, 0, 0), ang).translate((xc1 - 2.5, (ya + yb_) / 2, (za + zb) / 2)))
collar = collar.union(arm)
collar = collar.cut(box(X_MODF, xc1 - ROOF, cy - inner / 2, cy + inner / 2, cz - inner / 2, cz + inner / 2))
for (y, z) in feet:
    collar = collar.cut(cyl_x(xc0, xc1, y, z, 2.4))                  # M2 clearance into the standoffs

# ---------------- rail foot (shared by the LED carriage and the pinhole slider) ----------------
CLAMP_Z = PLATE_T + RAIL_H / 2 + 0.5               # clamp screw axis (its head clears the base plate)


def rail_foot(xc, length=18.0):
    f = box(xc - length / 2, xc + length / 2, Y_AX - 12, Y_AX + 12, PLATE_T, PLATE_T + 9)
    f = f.cut(box(xc - length / 2, xc + length / 2, Y_AX - RAIL_W / 2 - 0.2, Y_AX + RAIL_W / 2 + 0.2,
                  PLATE_T, PLATE_T + RAIL_H + 0.3))
    return f.cut(cyl_y(Y_AX + RAIL_W / 2, Y_AX + 12, xc, CLAMP_Z, INSERT_D))   # M3 insert; screw bears on the rail


TOP_FOOT = PLATE_T + 9

# ---------------- LED carriage ----------------
carriage = rail_foot(XLB + 3.0)
carriage = carriage.union(box(XLB + 2.5, XLB + 6.5, Y_AX - 14.5, Y_AX + 5.5, TOP_FOOT, 38.5))
for (hx, hy) in LED_HOLES:
    y, z = led(hx, hy)
    carriage = carriage.union(cyl_x(XLB, XLB + 2.5, y, z, 5.0))
    carriage = carriage.cut(cyl_x(XLB, XLB + 6.5, y, z, 1.7))       # M2 self-tapping pilots

# ---------------- pinhole slider (calibration only: card pinhole in front of the bare SiPM) ----------------
slider = rail_foot(PIN_X + 3.0)
slider = slider.union(box(PIN_X, PIN_X + 6, Y_AX - 15, Y_AX + 15, TOP_FOOT, 41.0))
slider = slider.cut(cyl_x(PIN_X, PIN_X + 6, Y_AX, Z_AX, 12.0))
slider = slider.cut(box(PIN_X + 2.55, PIN_X + 3.45, Y_AX - 12.75, Y_AX + 12.75, Z_AX - 12, 41.0))  # 25 mm card slot

# ---------------- source carriage (standard disc source set-up: check source on the rail, facing the crystal) ----------------
# A cradle on a rail foot holds the disc on edge, on the optical axis: the lower half of the disc sits in a round
# pocket between two walls, so it centres itself; the upper half stands clear to lift it out. Windows in both walls
# leave the beam path open and let you push the disc out. Slide the carriage to set the distance; the scale engraved
# beside the rail reads the gap from the crystal face to the source face at the carriage's front edge.
SRC_WALL, SRC_CLR = 1.2, 0.3                      # cradle walls; clearance on the pocket
sx0 = SRC_X - SRC_WALL - SRC_CLR                  # carriage front edge (front face of the cradle and of its foot)
SRC_FOOT = 18.0
src_car = rail_foot(sx0 + SRC_FOOT / 2, SRC_FOOT)
sx1 = SRC_X + SRC_T + SRC_CLR + SRC_WALL
src_car = src_car.union(box(sx0, sx1, Y_AX - 16, Y_AX + 16, TOP_FOOT, Z_AX + 8.0))
src_car = src_car.cut(cyl_x(SRC_X - SRC_CLR, SRC_X + SRC_T + SRC_CLR, Y_AX, Z_AX, SRC_D + 2 * SRC_CLR))
src_car = src_car.cut(box(SRC_X - SRC_CLR, SRC_X + SRC_T + SRC_CLR, Y_AX - SRC_D / 2 - SRC_CLR,
                          Y_AX + SRC_D / 2 + SRC_CLR, Z_AX, Z_AX + 9.0))                # open above the axis
src_car = src_car.cut(cyl_x(sx0, sx1, Y_AX, Z_AX, 16.0))                              # windows
SRC_RANGE = (RAIL_X[0] - X_SIPM - CUBE + SRC_WALL + SRC_CLR, RAIL_X[1] - SRC_FOOT - X_SIPM - CUBE + SRC_WALL + SRC_CLR)
# distance scale on the base plate beside the rail, read at the carriage's front edge: ticks every 5 mm, numbers
# every 10 (gap from the crystal face to the source face)
SCALE_Y = Y_AX - 12.5                             # just outside the rail feet
for d in range(10, int(SRC_RANGE[1]) + 1, 5):
    xt = X_SIPM + CUBE + d - SRC_WALL - SRC_CLR
    if not RAIL_X[0] <= xt <= RAIL_X[1] - SRC_FOOT:
        continue
    long_ = d % 10 == 0
    base = base.cut(box(xt - 0.3, xt + 0.3, SCALE_Y - (3.5 if long_ else 2.0), SCALE_Y, PLATE_T - 0.6, PLATE_T + 0.1))
    if long_:
        base = base.cut(cq.Workplane(cq.Plane(origin=(xt, SCALE_Y - 6.0, PLATE_T), xDir=(1, 0, 0), normal=(0, 0, 1)))
                        .text(str(d), 2.8, -0.6, kind="bold", halign="center", valign="center"))

# ---------------- salt tub (KCl salt source set-up, in place of the disc carriage) ----------------
# Grocery-store KCl (potassium chloride salt substitute) is ~16 Bq/g of K-40. The tub fills the free space in front of
# the crystal, from the collar to the far wall, so as much salt as possible sits close to the crystal. It straddles the
# rail (a channel underneath), is notched round the two far base-plate bosses and the box's corner column, and is
# pushed up against the heads of the two collar screws, which locate it. The lid has a locating lip and four M3 screws into heat-set inserts; a strip of thin
# foam tape on the rim (or electrical tape round the seam) keeps salt dust in. Print both in PETG.
TUB_X0, TUB_X1, TUB_Y0, TUB_Y1 = 124.0, 207.0, 5.0, 133.5
TUB_TOP, TUB_WALL, LID_T = 39.5, 2.0, 2.0
NOTCH_X = 190.5                                    # clears the boss caps at x 199.3, y 5.3 / 133.3
NOTCH_LO, NOTCH_HI = 20.5, 124.5                   # the -y notch also clears the box's corner column at (212.3, 11.3)
TUB_PTS = [(TUB_X0, TUB_Y0), (NOTCH_X, TUB_Y0), (NOTCH_X, NOTCH_LO), (TUB_X1, NOTCH_LO), (TUB_X1, NOTCH_HI),
           (NOTCH_X, NOTCH_HI), (NOTCH_X, TUB_Y1), (TUB_X0, TUB_Y1)]
TUB_POSTS = [(TUB_X0 + 5, TUB_Y0 + 5), (TUB_X0 + 5, TUB_Y1 - 5), (TUB_X1 - 5, NOTCH_LO + 5), (TUB_X1 - 5, NOTCH_HI - 5)]
CH_W = RAIL_W / 2 + 0.3                             # half-width of the channel over the rail


def tub_outline(z0, z1, inset=0.0):
    """The tub's footprint, inset by inset (sharp corners), extruded from z0 to z1."""
    w = cq.Workplane("XY", origin=(0, 0, z0)).polyline(TUB_PTS).close()
    if inset:
        w = w.offset2D(-inset, "intersection")
    return w.extrude(z1 - z0)


tub = tub_outline(PLATE_T, TUB_TOP).cut(tub_outline(PLATE_T + TUB_WALL, TUB_TOP + 1, TUB_WALL))
tub = tub.union(box(TUB_X0, TUB_X1, Y_AX - CH_W - TUB_WALL, Y_AX + CH_W + TUB_WALL, PLATE_T, PLATE_T + RAIL_H + 0.4 + TUB_WALL))
for (px, py) in TUB_POSTS:
    tub = tub.union(cyl_z(PLATE_T, TUB_TOP, px, py, 8.0)).cut(cyl_z(TUB_TOP - INSERT_L - 1, TUB_TOP + 0.1, px, py, INSERT_D))
    tub = tub.cut(cyl_z(TUB_TOP - 8.0, TUB_TOP, px, py, 3.0))        # room for the screw tip below the insert
tub = tub.cut(box(TUB_X0 - 1, TUB_X1 + 1, Y_AX - CH_W, Y_AX + CH_W, PLATE_T - 0.1, PLATE_T + RAIL_H + 0.4))
lid = tub_outline(TUB_TOP, TUB_TOP + LID_T)
lip = tub_outline(TUB_TOP - 2.0, TUB_TOP, TUB_WALL + 0.3).cut(tub_outline(TUB_TOP - 2.0, TUB_TOP, TUB_WALL + 1.5))
for (px, py) in TUB_POSTS:
    lip = lip.cut(cyl_z(TUB_TOP - 2.1, TUB_TOP, px, py, 9.0))
    lid = lid.cut(cyl_z(TUB_TOP - 0.1, TUB_TOP + LID_T + 0.1, px, py, 3.4))
lid = lid.union(lip)
_salt_cav = tub_outline(PLATE_T + TUB_WALL, TUB_TOP - 2.0, TUB_WALL).val().Volume()
SALT_CM3 = (_salt_cav - (TUB_X1 - TUB_X0) * 2 * (CH_W + TUB_WALL) * (RAIL_H + 0.4) - 4 * math.pi * 16 * 33) / 1000

# cable tie anchors: low blocks on the base plate with a tunnel for a 2.5 mm mini zip tie. One in front of each
# feedthrough, where its cable comes down to the floor, and one more along the LED cable's run to the carriage. Coil
# any slack loosely on the floor beside the anchor and tie the cable down over the block.
TIE_ANCHORS = [(62.0, y) for y in FEED_Y] + [(115.0, FEED_Y[0])]
ANCHOR_H, TIE_W, TIE_H = 3.0, 3.4, 1.8
for tx, ty in TIE_ANCHORS:
    blk = box(tx - 4.5, tx + 4.5, ty - 4.0, ty + 4.0, PLATE_T - 0.01, PLATE_T + ANCHOR_H).edges("|Z").fillet(1.5)
    base = base.union(blk.cut(box(tx - TIE_W / 2, tx + TIE_W / 2, ty - 5, ty + 5, PLATE_T - 0.1, PLATE_T + TIE_H)))

# ---------------- feedthrough plate (outside, on the end wall) ----------------
# Hand-drilled holes are never exactly where they are drawn, so the wall holes are oversized and do not locate the
# connectors: the plate does. The wall holes (BNC Ø14, M8 Ø10, both steps of a common 4-20 mm step drill) leave each
# thread 0.65 / 0.5 mm of float, and the inside flanges (Ø15.5 / Ø13.4) still cover the hole all round. The plate goes
# outside under the nuts; its D holes fit the connectors' thread flats (BNC Ø12.9 / 12.1, M8 Ø9.0 / 8.6, per their
# panel cut-outs), so it sets the spacing and none of them can turn. It is 0.8 mm, the thickness of the M8's brass
# washer, which it replaces: NorComp's drawing allows 3.5 mm of panel with the washer (6.8 mm of M9 thread, 2.5 mm
# nut). Channel names are raised, for a second colour.
# If a hole ends up further off than the float, measure it and put the offset in holes_measured.json: the plate is
# regenerated to match the box as drilled.
FP_T, FP_CLR = 0.8, 0.25                          # thickness; printed-hole allowance on the D sizes
X_OUT = -3.33                                     # outside face of the end wall at the hole height (Hammond model)
DRAFT = math.atan2(3.80 - 3.33, 40.0 - FEED_Z)    # the wall leans out ~1.5 degrees going up
NAMES = ["LED", "I²C", "BIAS", "STD", "FAST"]
WALL_HOLE = [14.0, 10.0, 14.0, 14.0, 14.0]        # drilled sizes; threads 12.7 (1/2-28) and 9.0 (M9)
FLANGE = [15.5, 13.4, 15.5, 15.5, 15.5]           # inside flange diameters, which cover the hole
MEASURED = HERE / "holes_measured.json"           # {"LED": [right, up], ...} mm off the drawing, seen from outside
off = json.loads(MEASURED.read_text()) if MEASURED.exists() else {}
HOLES = [(y - off.get(n, (0, 0))[0], FEED_Z + off.get(n, (0, 0))[1]) for n, y in zip(NAMES, FEED_Y)]
if off:
    print("feedthrough plate: using measured hole offsets", off)
fp_y0, fp_y1 = min(y for y, _ in HOLES) - 11.0, max(y for y, _ in HOLES) + 11.0
fp_z0, fp_z1 = min(z for _, z in HOLES) - 10.0, max(z for _, z in HOLES) + 16.5
LABEL_H, LABEL_UP, LABEL_Z = 3.5, 0.4, 12.5        # raised 0.4 mm (two layers) for a colour change; centre above the hole
fplate = box(X_OUT - FP_T, X_OUT, fp_y0, fp_y1, fp_z0, fp_z1).edges("|X").fillet(3.0)
fp_labels = None
for i, (y, z) in enumerate(HOLES):
    d, flat = (9.0, 8.6) if i == 1 else (12.9, 12.1)
    d, flat = d + FP_CLR, flat + FP_CLR
    hole = (cq.Workplane("YZ").circle(d / 2).extrude(FP_T + 2)
            .intersect(cq.Workplane("YZ").center(0, flat / 2 - d / 2).rect(d + 2, flat).extrude(FP_T + 2)))
    fplate = fplate.cut(hole.translate((X_OUT - FP_T - 1, y, z)))
    label = (cq.Workplane(cq.Plane(origin=(X_OUT - FP_T + 0.01, y, z + LABEL_Z), xDir=(0, -1, 0), normal=(-1, 0, 0)))
             .text(NAMES[i], LABEL_H, LABEL_UP + 0.01, kind="bold", halign="center", valign="center"))
    fp_labels = label if fp_labels is None else fp_labels.union(label)
fplate = fplate.union(fp_labels)
# the letters must stay clear of the nut and lock washer on each connector (worst case: a Ø19 lock washer on the BNCs,
# the M8's 11 mm hex nut, Ø12.7 across corners)
NUT_R = [9.5, 6.4, 9.5, 9.5, 9.5]
nuts = None
for (y, z), r in zip(HOLES, NUT_R):
    c = cq.Workplane("YZ").circle(r).extrude(4).translate((X_OUT - FP_T - 4, y, z))
    nuts = c if nuts is None else nuts.union(c)
LABEL_NUT_OVERLAP = fp_labels.intersect(nuts).val().Volume() if fp_labels.intersect(nuts).vals() else 0.0
PRINT_AS = {"feedthrough_plate": fplate}          # printed flat, before it's tilted onto the wall


def on_wall(part):
    """Tilt a part made square to the box onto the drafted outside face of the end wall."""
    return part.rotate((X_OUT, 0, FEED_Z), (X_OUT, 1, FEED_Z), -math.degrees(DRAFT)).translate((-0.02, 0, 0))


fplate = on_wall(fplate)

# ---------------- drilling template (outside, on the end wall; not part of the assembly) ----------------
# Stands on the bench against the end wall, so its bottom edge is the box's outside base and the hole height comes for
# free. Centre its notch on a pencil mark at the middle of the wall, tape it down, and drill the 3 mm pilots through
# its guide holes: the spacing between holes, which is what the plate needs, is then set by the print, not by marking
# out. The absolute position along the wall only has to be within a couple of millimetres (the fit checks allow 1.5).
TPL_T, TPL_GUIDE, Y_MID = 3.0, 3.3, IN_W / 2
BASE_Z = -3.0                                     # the outside base, in box coordinates
tpl = box(X_OUT - TPL_T, X_OUT, FEED_Y[0] - 12.0, FEED_Y[-1] + 12.0, BASE_Z, FEED_Z + 12.0).edges("|X").fillet(3.0)
tpl = tpl.cut(cq.Workplane("YZ").polyline([(Y_MID - 2.5, FEED_Z + 12.01), (Y_MID + 2.5, FEED_Z + 12.01),
                                           (Y_MID, FEED_Z + 8.0)]).close().extrude(TPL_T + 2)
              .translate((X_OUT - TPL_T - 1, 0, 0)))                              # centre notch
for n, y in zip(NAMES, FEED_Y):
    tpl = tpl.cut(cq.Workplane("YZ").circle(TPL_GUIDE / 2).extrude(TPL_T + 2).translate((X_OUT - TPL_T - 1, y, FEED_Z)))
    tpl = tpl.cut(cq.Workplane(cq.Plane(origin=(X_OUT - TPL_T, y, FEED_Z + 6.5), xDir=(0, -1, 0), normal=(-1, 0, 0)))
                  .text(n, 3.0, -0.6, kind="bold", halign="center", valign="center"))
tpl = tpl.cut(cq.Workplane(cq.Plane(origin=(X_OUT - TPL_T, Y_MID, BASE_Z + 4.0), xDir=(0, -1, 0), normal=(-1, 0, 0)))
              .text("OUTSIDE  ·  BASE ON BENCH  ·  CENTRE ON WALL MARK", 2.6, -0.6, kind="bold",
                    halign="center", valign="center"))
PRINT_AS["drill_template"] = tpl
tpl = on_wall(tpl)

PARTS = {"base_plate": base, "breakout_frame": frame, "crystal_collar": collar,
         "led_carriage": carriage, "pinhole_slider": slider, "source_carriage": src_car,
         "salt_tub": tub, "salt_lid": lid, "feedthrough_plate": fplate, "drill_template": tpl}

# The two set-ups share the base plate, frame and boards; these parts are in only one of them, so they are never
# checked against each other.
GAMMA_ONLY = {"crystal_collar", "source_carriage", "crystal", "collar_screws", "source_clamp_insert", "source_clamp_screw"}
CALIB_ONLY = {"led_carriage", "pinhole_slider", "led_board", "led_screws", "clamp_inserts", "clamp_screws"}
OUTSIDE = {"feedthrough_plate", "drill_template"}
# the salt tub replaces the disc carriage (KCl salt source set-up)
DISC_ONLY = {"source_carriage", "source_clamp_insert", "source_clamp_screw"}
SALT_ONLY = {"salt_tub", "salt_lid", "salt_inserts", "salt_screws"}
GAMMA_ONLY |= SALT_ONLY


def together(a, b):
    pair = {a, b}
    return not (pair & GAMMA_ONLY and pair & CALIB_ONLY) and not (pair & SALT_ONLY and pair & DISC_ONLY)


# ---------------- boards from the KiCad STEP exports ----------------
def place_board(step, rot_rows, offset):
    """rot_rows maps STEP (X-100, Y, Z) axes into the box frame; offset added after."""
    s = cq.importers.importStep(str(step)).val().translate((-100, 0, 0))
    import OCP
    from OCP.gp import gp_Trsf, gp_Mat, gp_XYZ
    t = gp_Trsf()
    (a, b, c), (d, e, f), (g, h, i) = rot_rows
    t.SetValues(a, b, c, offset[0], d, e, f, offset[1], g, h, i, offset[2])
    return cq.Shape(OCP.BRepBuilderAPI.BRepBuilderAPI_Transform(s.wrapped, t, True).Shape())


# breakout: x = XB + Z, y = BRK_Y0 - (X-100), z = BOARD_Z0 - 100 - Y   (STEP Y = -(100 + by))
breakout = place_board(ROOT / "hardware/breakout/breakout.step", *BOARD_TF["breakout"])
module = place_board(ROOT / "hardware/module/module.step", *BOARD_TF["module"])
# LED board faces -x: x = XLB - Z, y = Y_AX + (X-100) - 13.375, z = Z_AX - 100 - Y - 6.05
ledb = place_board(ROOT / "hardware/led_board/led_board.step", *BOARD_TF["led_board"])
crystal = box(X_SIPM, X_SIPM + CUBE, cy - 5, cy + 5, cz - 5, cz + 5)
BOARDS = {"breakout": breakout, "module": module, "led_board": ledb}
for _b in BOARDS:
    _d = ROOT / "hardware" / _b
    if (_d / f"{_b}.step").stat().st_mtime < (_d / f"{_b}.kicad_pcb").stat().st_mtime:
        raise SystemExit(f"{_b}.step is older than its layout: run `make {_b}` first")
    if (_d / f"{_b}.step.missing").exists() and not PARTIAL:
        raise SystemExit(f"{_b}.step lacks component models:\n" + (_d / f"{_b}.step.missing").read_text() + PARTIAL_HELP)
if not HAM and not PARTIAL:
    raise SystemExit("reference/vendor-cad/hammond-1550Z124.stp is missing.\n" + PARTIAL_HELP)

# ---------------- hardware ----------------
# Every screw, insert and standoff, placed where it goes, so the fit checks see them. Threads are drawn at their
# minor diameter where they cut into plastic or a heat-set insert, so a screw in its hole does not count as an overlap.
def rod(p, d, length, dia):
    return cq.Solid.makeCylinder(dia / 2, length, cq.Vector(*p), cq.Vector(*d))


def screw(p, d, length, head_d, head_h, shank_d):
    """Pan or socket head screw: p is the underside of the head, d points into the work."""
    back = [p[i] - d[i] * head_h for i in range(3)]
    return rod(back, d, head_h, head_d).fuse(rod(p, d, length, shank_d)).clean().Solids()[0]


def insert(p, d):
    """M3 heat-set insert, 4 mm long, pressed into a 4.0 mm hole from p along d."""
    return rod(p, d, INSERT_L, INSERT_D - 0.05).cut(rod(p, d, INSERT_L, 3.0)).Solids()[0]


def standoff_x(x0, y, z, length):
    """Wurth 970060244: M2 female-female, 4.0 mm across flats, 6.0 mm (drawn 5.97, the mated connector height)."""
    h = cq.Workplane("YZ").polygon(6, 4.0 / math.cos(math.pi / 6)).extrude(length).translate((x0, y, z))
    return h.cut(cyl_x(x0, x0 + length, y, z, 2.0)).val()


HEAD = {("socket", "M3"): (5.5, 3.0), ("socket", "M2"): (3.8, 2.0), ("socket", "M4"): (7.0, 4.0)}   # ISO 4762
MINOR = {"M3": 2.9, "M2": 1.7, "M4": 2.95}      # M4: the box model's boss holes are the untapped Ø3.0
X, Z = (1, 0, 0), (0, 0, -1)
HW, SPECS = {}, {}                               # name -> (label, detail, material, [solids]);  name -> placements


def fasteners(name, label, detail, material, kind, size, length, places, minor=None):
    """places: [(p, d)], p = head underside (or insert face), d = into the work."""
    sols = []
    for p, d in places:
        if kind == "insert":
            sols.append(insert(p, d))
        elif kind == "standoff":
            sols.append(standoff_x(p[0], p[1], p[2], length))
        else:
            dk, k = HEAD[(kind, size)]
            sols.append(screw(p, d, length, dk, k, minor or MINOR[size]))
    HW[name] = (label, detail, material, sols)
    SPECS[name] = {"kind": kind, "size": size, "length": length,
                   "places": [{"p": [round(float(c), 4) for c in p], "d": list(d)} for p, d in places]}


hold = [brk(hx, hy) for hx, hy in BRK_HOLES]
mholes = [mod(*h) for h in MOD_H]
lholes = [led(*h) for h in LED_HOLES]
clamps = [XLB + 3.0, PIN_X + 3.0]
fasteners("frame_inserts", "M3 heat-set inserts", "4 in the frame corners, pressed in from the board side", "brass",
          "insert", "M3", INSERT_L, [((xf0, y, z), X) for y, z in hold])
fasteners("breakout_screws", "Breakout screws", "4 × M3 × 6 socket head, black, from the jack side through the board into the frame",
          "steel", "socket", "M3", 6.0, [((XB, y, z), X) for y, z in hold])
fasteners("plate_screws", "Base plate screws", "4 × M4 × 10 socket head, black, through the plate's caps into the box's floor bosses (tapped M4)",
          "steel", "socket", "M4", 10.0, [((bx, by, BOSS_H[(bx, by)] + CAP_T), Z) for bx, by in BOSSES])
fasteners("plate_inserts", "M3 heat-set inserts", "2 in the base plate, under the frame foot", "brass",
          "insert", "M3", INSERT_L, [((x, y, PLATE_T), Z) for x, y in FOOT_HOLES])
fasteners("foot_screws", "Frame foot screws", "2 × M3 × 6 socket head, black, down through the foot into the base plate", "steel",
          "socket", "M3", 6.0, [((x, y, z0), Z) for x, y in FOOT_HOLES])
fasteners("standoffs", "Module standoffs", "2 × Würth 970060244, M2 female-female, 6 mm, between breakout and module",
          "brass", "standoff", "M2", MATED, [((XB + T_PCB, y, z), X) for y, z in mholes])
fasteners("module_screws", "Module screws", "2 × M2 × 4 socket head, black, from the jack side into the standoffs", "steel",
          "socket", "M2", 4.0, [((XB, y, z), X) for y, z in mholes])
fasteners("collar_screws", "Collar screws", "2 × M2 × 16 socket head, black, through the collar and module into the standoffs",
          "steel", "socket", "M2", 16.0, [((xc1, y, z), (-1, 0, 0)) for y, z in mholes])
fasteners("led_screws", "LED board screws", "2 × M2 × 6 socket head, black, self-tapping into the carriage", "steel",
          "socket", "M2", 6.0, [((XLB - T_PCB, y, z), X) for y, z in lholes], minor=1.6)
fasteners("clamp_inserts", "M3 heat-set inserts", "1 in each rail foot, for the clamp screw", "brass",
          "insert", "M3", INSERT_L, [((xc, Y_AX + 12, CLAMP_Z), (0, -1, 0)) for xc in clamps])
fasteners("clamp_screws", "Rail clamp screws", "M3 × 8 socket head, black, one per rail foot, tip bears on the rail", "steel",
          "socket", "M3", 6.9, [((xc, Y_AX + 12, CLAMP_Z), (0, -1, 0)) for xc in clamps])
sclamp = sx0 + SRC_FOOT / 2
fasteners("source_clamp_insert", "M3 heat-set insert", "1 in the source carriage foot, for the clamp screw", "brass",
          "insert", "M3", INSERT_L, [((sclamp, Y_AX + 12, CLAMP_Z), (0, -1, 0))])
fasteners("source_clamp_screw", "Rail clamp screw", "M3 × 8 socket head, black, tip bears on the rail", "steel",
          "socket", "M3", 6.9, [((sclamp, Y_AX + 12, CLAMP_Z), (0, -1, 0))])
fasteners("salt_inserts", "M3 heat-set inserts", "4 in the salt tub's corner posts, for the lid", "brass",
          "insert", "M3", INSERT_L, [((px, py, TUB_TOP), (0, 0, -1)) for px, py in TUB_POSTS])
fasteners("salt_screws", "Salt tub lid screws", "M3 × 8 socket head, black", "steel",
          "socket", "M3", 8.0, [((px, py, TUB_TOP + LID_T), (0, 0, -1)) for px, py in TUB_POSTS])
HARDWARE = {n: v[3] for n, v in HW.items()}


# ---------------- fit checks ----------------
NAMED = {}              # stand-ins made only for the checks


def name_of(shape):
    for group in (PARTS, BOARDS, HARDWARE, HAM, NAMED):
        for n, s in group.items():
            if (s.val() if isinstance(s, cq.Workplane) else s) is shape:
                return n
    return "an unnamed shape"


def vol(a, b):
    """Overlap volume, mm^3. Stops the build if the geometry kernel fails: no answer is not the same as no overlap."""
    a = a.val() if isinstance(a, cq.Workplane) else a
    b = b.val() if isinstance(b, cq.Workplane) else b
    try:
        v = a.intersect(b).Volume()
    except Exception as e:
        raise SystemExit(f"fit check failed: could not intersect {name_of(a)} with {name_of(b)} ({e}); nothing exported")
    if not math.isfinite(v):
        raise SystemExit(f"fit check failed: {name_of(a)} x {name_of(b)} gave {v}; nothing exported")
    return v


print(f"optical axis y={Y_AX:.2f} z={Z_AX:.2f}; module face x={X_MODF:.2f}, bare SiPM x={X_SIPM:.2f}, "
      f"crystal {X_SIPM:.2f}..{X_SIPM + CUBE:.2f}; LED tip x={LED_TIP_X} (carriage slides "
      f"{RAIL_X[0] + 9 - 3 - LED_TIP:.0f}..{RAIL_X[1] - 9 - 3 - LED_TIP:.0f})")
bad = 0
checks = [(p, b) for p in PARTS if p not in OUTSIDE for b in BOARDS if together(p, b)]
checks += [("crystal_collar", "crystal")]
others = dict(BOARDS, crystal=crystal)
for p, b in checks:
    v = vol(PARTS[p], others[b])
    flag = "OK " if v < 0.01 else "HIT"
    bad += v >= 0.01
    print(f"  {flag} {p:18s} x {b:10s} {v:8.3f} mm^3")
names = [n for n in PARTS if n != "drill_template"]   # the template is off before anything is fitted
for i, a in enumerate(names):
    for b in names[i + 1:]:
        if not together(a, b):
            continue
        v = vol(PARTS[a], PARTS[b])
        if v >= 0.01:
            bad += 1
            print(f"  HIT {a} x {b} {v:.3f} mm^3")
# printability: each part in its print orientation (the face given goes on the bed); report the downward-facing
# area above the bed that would need support (over 45 degrees from vertical), ignoring holes under 6 mm across
PRINT_FACE = {"base_plate": "-z", "breakout_frame": "-x", "crystal_collar": "+x", "led_carriage": "-z",
              "pinhole_slider": "-z", "source_carriage": "-z", "feedthrough_plate": "+x",
              "drill_template": "+x", "salt_tub": "-z", "salt_lid": "+z"}
import numpy as np
import trimesh


def overhang_area(part, face, allowed=()):
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "p.stl"
        cq.exporters.export(part, str(f), tolerance=0.02, angularTolerance=0.1)
        m = trimesh.load(f)
    axis = {"x": 0, "y": 1, "z": 2}[face[1]]
    up = np.zeros(3)
    up[axis] = -1.0 if face[0] == "+" else 1.0       # the face named goes down
    h = m.vertices @ up
    n = m.face_normals @ up
    fh = h[m.faces].min(axis=1)
    down = (n < -np.cos(np.radians(45))) & (fh > h.min() + 0.05)
    if not down.any():
        return 0.0, 0.0
    idx = np.where(down)[0]                          # group touching downward faces (union-find on shared edges)
    parent = {int(i): int(i) for i in idx}

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for a, b in m.face_adjacency:
        if a in parent and b in parent:
            parent[root(int(a))] = root(int(b))
    groups = {}
    for i in idx:
        groups.setdefault(root(int(i)), []).append(int(i))
    area, span = 0.0, 0.0
    for g in groups.values():
        pts = m.vertices[m.faces[g]].reshape(-1, 3)
        if any(np.hypot(*(pts[:, :2] - (ax_, ay_)).T).max() <= ar for ax_, ay_, ar in allowed):
            continue                                 # support is planned here (see SUPPORTED)
        e = np.delete(pts.max(0) - pts.min(0), axis)    # extents in the bed plane
        ext = float(e.min())
        if ext > 12.0:                               # holes, ledges and bridges up to 12 mm print without support
            area += float(m.area_faces[g].sum())
            span = max(span, ext)
    return area, span


for p, face in PRINT_FACE.items():
    a, span = overhang_area(PRINT_AS.get(p, PARTS[p]), face, SUPPORTED.get(p, ()))
    bad += a > 0
    print(f"  {'OK ' if a == 0 else 'SUP'} {p:18s} printed {face} face down: unsupported {a:6.1f} mm^2"
          + (f" (support under {len(SUPPORTED[p])} boss caps by design)" if p in SUPPORTED and a == 0 else "")
          + (f" (widest {span:.1f} mm)" if a else ""))

for p, part in PARTS.items():                     # each printed part must be one piece
    n = len(part.solids().vals())
    bad += n != 1
    print(f"  {'OK ' if n == 1 else 'BAD'} {p:18s} {n} solid{'s' if n != 1 else ''}")
# a mated SMA plug on each breakout jack: coupling nut envelope from the jack's base out past its face
plugs = [cyl_x(XB - SMA_BODY - 12.0, XB - 1.6, *brk(bx, by), PLUG_NUT) for bx, by in BRK_SMA]
for name, pl in zip(("J1 STD", "J2 FAST", "J3 BIAS"), plugs):
    NAMED[f"SMA plug on {name}"] = pl
    for p in PARTS:
        v = vol(PARTS[p], pl)
        if v >= 0.01:
            bad += 1
            print(f"  HIT {p} x SMA plug on {name} {v:.3f} mm^3")
print(f"  OK  SMA plug nuts (Ø{PLUG_NUT}) on J1-J3 clear of every printed part" if not any(
    vol(PARTS[p], pl) >= 0.01 for p in PARTS for pl in plugs) else "")

# clearances, not just overlaps: printed parts must stay this far from any component on a board
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_SOLID


def solids(shape):
    e, out = TopExp_Explorer(shape.wrapped, TopAbs_SOLID), []
    while e.More():
        out.append(cq.Shape.cast(e.Current()))
        e.Next()
    return out


def gap(a, b):
    d = BRepExtrema_DistShapeShape(a.wrapped, b.wrapped)
    d.Perform()
    return d.Value()


MIN_GAP = 0.8
for p, b in (("crystal_collar", "module"), ("breakout_frame", "breakout")):
    comps = [s for s in solids(BOARDS[b]) if max(s.BoundingBox().ylen, s.BoundingBox().zlen) < 20]   # skip the PCB itself
    g = min(gap(PARTS[p].val(), s) for s in comps)
    bad += g < MIN_GAP
    print(f"  {'OK ' if g >= MIN_GAP else 'GAP'} {p:18s} nearest {b} component {g:.2f} mm (min {MIN_GAP})")
NAMED["crystal"], NAMED["crystal on its coupling pad"] = crystal, crystal.translate((0.05, 0, 0))
v = vol(NAMED["crystal on its coupling pad"], module)         # the cube on a 0.05 mm coupling pad touches only the SiPM
bad += v >= 0.01
print(f"  {'OK ' if v < 0.01 else 'HIT'} crystal            x module     {v:8.3f} mm^3")
# feedthrough stand-ins inside the box: BNC flange Ø15.5 + body + adapter Ø15 to x = 43.5; M8 Ø13.4 to x = 16
# Each is grown by FEED_TOL all round: a hole drilled up to 1.5 mm from where it is drawn must still clear everything.
FEED_TOL = 1.5
FEEDS = []
for i, y in enumerate(FEED_Y):
    if i == 1:
        FEEDS.append(cyl_x(0.2, 16.0, y, FEED_Z, 13.4 + 2 * FEED_TOL))
    else:
        FEEDS.append(cyl_x(0.2, 1.5, y, FEED_Z, 15.5 + 2 * FEED_TOL).union(cyl_x(1.5, 43.5, y, FEED_Z, 15.0 + 2 * FEED_TOL)))
for n, hole, fl, th in zip(NAMES, WALL_HOLE, FLANGE, [12.7, 9.0, 12.7, 12.7, 12.7]):
    flt, cover = (hole - th) / 2, (fl - hole) / 2
    ok = cover - flt > 0
    bad += not ok
    print(f"  {'OK ' if ok else 'BAD'} wall hole {n:5s} Ø{hole:4.1f}: thread float ±{flt:.2f}, flange covers "
          f"{cover:.2f} nominal, {cover - flt:.2f} at full float")
print(f"  {'OK ' if LABEL_NUT_OVERLAP < 0.01 else 'HIT'} feedthrough_plate  letters x nuts/washers {LABEL_NUT_OVERLAP:8.3f} mm^3")
bad += LABEL_NUT_OVERLAP >= 0.01
feeds = FEEDS[0]
for f in FEEDS[1:]:
    feeds = feeds.union(f)
PARTS_CHECK = dict(PARTS, feedthroughs=feeds)
NAMED["feedthroughs"] = feeds
if HAM:
    print("ground boss tops z:", {k: round(v, 2) for k, v in BOSS_H.items()})
    for n, p in PARTS_CHECK.items():
        for hn, hs in HAM.items():
            v = vol(p, hs)
            # parts sitting on the boss tops, the floor or the lid touch them: only real overlap counts
            flag = "OK " if v < 0.05 else "HIT"
            bad += v >= 0.05
            print(f"  {flag} {n:18s} x {hn:9s} {v:8.3f} mm^3")
    for n, p in PARTS.items():
        v = vol(p, feeds)
        bad += v >= 0.01
        print(f"  {'OK ' if v < 0.01 else 'HIT'} {n:18s} x feedthroughs {v:8.3f} mm^3")
else:
    print("  (no vendor/1550Z124.stp: box checked against the drawing's inside dimensions only)")
inside = box(0, IN_L, 0, IN_W, 0, IN_D)
for n, p in PARTS.items():
    if n in OUTSIDE:                                                       # outside the box
        continue
    bb = p.val().BoundingBox()
    if n == "base_plate":
        print(f"      base_plate (fills the floor; checked against the vendor model above)")
        continue
    ok = bb.xmin >= 0 and bb.xmax <= IN_L and bb.ymin >= 0 and bb.ymax <= IN_W and bb.zmin >= 0 and bb.zmax <= IN_D
    bad += not ok
    print(f"  {'OK ' if ok else 'OUT'} {n:18s} x {bb.xmin:6.1f}..{bb.xmax:6.1f} y {bb.ymin:6.1f}..{bb.ymax:6.1f} z {bb.zmin:5.1f}..{bb.zmax:5.1f}")
for n, s in BOARDS.items():
    bb = s.BoundingBox()
    print(f"      {n:18s} x {bb.xmin:6.1f}..{bb.xmax:6.1f} y {bb.ymin:6.1f}..{bb.ymax:6.1f} z {bb.zmin:5.1f}..{bb.zmax:5.1f}")
# hardware: no overlap with any printed part, board, the box or the mated plugs; heads at least 0.3 mm off components
HW_GAP = 0.3


def is_pcb(c):                                    # a board's own substrate: board-thick and wide
    e = sorted((c.BoundingBox().xlen, c.BoundingBox().ylen, c.BoundingBox().zlen))
    return abs(e[0] - T_PCB) < 0.05 and e[1] > 12


COMPONENTS = {bn: [c for c in solids(b) if not is_pcb(c)] for bn, b in BOARDS.items()}
for n, sols in HARDWARE.items():
    worst, hits = 9.9, []
    for i, h in enumerate(sols):
        others_ = dict(PARTS, **BOARDS, crystal=crystal, feedthroughs=feeds, **HAM)
        others_.update({f"plug {k}": pl for k, pl in zip(("J1", "J2", "J3"), plugs)})
        for on, o in others_.items():
            if not together(n, on) or on == "drill_template":
                continue
            v = vol(h, o)
            if v >= 0.01:
                hits.append(f"{on} {v:.2f}")
        hb = h.BoundingBox()
        for c in (c for bn, cs in COMPONENTS.items() if together(n, bn) for c in cs):
            cb = c.BoundingBox()
            if all(lo - 2 < hi2 and lo2 - 2 < hi for lo, hi, lo2, hi2 in ((hb.xmin, hb.xmax, cb.xmin, cb.xmax),
                    (hb.ymin, hb.ymax, cb.ymin, cb.ymax), (hb.zmin, hb.zmax, cb.zmin, cb.zmax))):
                worst = min(worst, gap(h, c))
    bad += bool(hits) + (worst < HW_GAP)
    near = f"{worst:4.2f} mm" if worst < 9 else "> 2 mm"
    print(f"  {'OK ' if not hits and worst >= HW_GAP else 'HIT'} {n:16s} nearest component {near}"
          + (f"  overlaps: {', '.join(hits)}" if hits else ""))
# lid: everything inside must clear the lid's underside by LID_GAP
LID_GAP = 2.0
if "box_lid" in HAM:
    inside = dict({n: p for n, p in PARTS.items() if n not in OUTSIDE}, **BOARDS, crystal=crystal)
    inside.update({f"hw {n}": cq.Compound.makeCompound(s_) for n, s_ in HARDWARE.items()})
    worst_lid = []
    for n, o in inside.items():
        d = min(gap(so, HAM["box_lid"]) for so in solids(o.val() if hasattr(o, "val") else o))
        worst_lid.append((d, n))
    worst_lid.sort()
    ok = worst_lid[0][0] >= LID_GAP
    bad += not ok
    print(f"  {'OK ' if ok else 'HIT'} lid clearance: nearest {worst_lid[0][1]} {worst_lid[0][0]:.2f} mm, then "
          + ", ".join(f"{n} {d:.1f}" for d, n in worst_lid[1:4]))
print("FIT (PARTIAL, vendor models missing):" if PARTIAL else "FIT:", "clean" if not bad else f"{bad} problem(s)")
if not HAM:
    print("  SKIPPED: checks against the box itself (the Hammond model is not in reference/)")
if bad:
    raise SystemExit("fit check failed: nothing exported")

# ---------------- exports ----------------
TO_BED = {"-z": ((1, 0, 0), 0), "+z": ((1, 0, 0), 180), "-x": ((0, 1, 0), -90), "+x": ((0, 1, 0), 90),
          "-y": ((1, 0, 0), 90), "+y": ((1, 0, 0), -90)}   # rotation that turns the print face to -z
(HERE / "print").mkdir(exist_ok=True)
for n, p in PARTS.items():
    cq.exporters.export(p, str(HERE / "stl" / f"{n}.stl"), tolerance=0.02, angularTolerance=0.1)
    axis, deg = TO_BED[PRINT_FACE[n]]
    q = PRINT_AS.get(n, p).rotate((0, 0, 0), axis, deg)
    bb = q.val().BoundingBox()
    q = q.translate((-(bb.xmin + bb.xmax) / 2, -(bb.ymin + bb.ymax) / 2, -bb.zmin))
    cq.exporters.export(q, str(HERE / "print" / f"{n}.stl"), tolerance=0.02, angularTolerance=0.1)
asm = cq.Assembly()
for n, p in PARTS.items():
    asm.add(p, name=n, color=cq.Color(0.15, 0.62, 0.46))
for n, s in BOARDS.items():
    asm.add(s, name=n, color=cq.Color(0.1, 0.35, 0.15))
asm.add(crystal, name="CsI_cube", color=cq.Color(0.85, 0.85, 0.95))
asm.save(str(HERE / "step" / "assembly.step"))
for n, s in dict(BOARDS, crystal=crystal.val(), feedthroughs=feeds.val(), **HAM).items():
    cq.exporters.export(cq.Workplane().add(s), str(HERE / "stl" / f"_ref_{n}.stl"), tolerance=0.05, angularTolerance=0.2)
import json
for f in (HERE / "stl").glob("hw_*.stl"):
    f.unlink()
(HERE / "stl" / "hardware.json").write_text(json.dumps(
    {n: dict(label=v[0], detail=v[1], material=v[2], **SPECS[n]) for n, v in HW.items()}, indent=1) + "\n")
print("wrote", len(PARTS), "parts")
