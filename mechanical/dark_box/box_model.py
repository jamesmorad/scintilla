"""Our own model of the Hammond 1550Z124 with this project's modifications, drawn from the published dimensions
(not Hammond's CAD): 222.5 x 146.5 x 55 overall, 3 mm walls and floor, six lid screws, four floor bosses, two
mounting columns, a 5 mm lid. No draft and simplified bosses, so use it to see what is cut where; the machining
drawing (drawing.py) gives the dimensions to work to.

Modifications:
  feedthrough end wall: 4 x Ø14.0 round holes (BNC bulkheads) and 1 x Ø10.0 round hole (M8), oversized so
  hand-drilling errors don't matter; the printed feedthrough plate outside locates and keys the connectors
  floor bosses: 4 x existing Ø3.0 holes drilled Ø3.3, 9 mm deep, and tapped M4

Run directly to write box/dark_box_modified.step and .stl.
"""
from pathlib import Path

import cadquery as cq

from layout import FEED_Y, FEED_Z, IN_L, IN_W, WALL

HERE = Path(__file__).parent
LID_SCREWS = [(x + 107.265, 69.265 - z) for x in (-105, 0, 105) for z in (-67, 67)]
COLUMNS = [(2.265, 127.265), (212.265, 11.265)]          # box-mounting columns (Ø4.5 through-hole in the floor)
BOSSES = [(15.265, 5.265), (15.265, 133.265), (199.265, 5.265), (199.265, 133.265)]
BOSS_TOP = 10.0
FLOOR = 3.0

# modifications
BNC_HOLE = 14.0                                    # round, oversized: the feedthrough plate locates and keys the bulkheads
M8_HOLE = 10.0                                     # round, oversized: the feedthrough plate locates and keys the receptacle
TAP_DRILL, TAP_DEPTH = 3.3, 9.0                    # M4 x 0.7 in the floor bosses


def body(modified=True):
    W = WALL
    outer = (cq.Workplane("XY").box(IN_L + 2 * W, IN_W + 2 * W, 47 + FLOOR, centered=False)
             .translate((-W, -W, -FLOOR)).edges("|Z").fillet(6))
    b = outer.cut(cq.Workplane("XY").box(IN_L, IN_W, 48, centered=False).edges("|Z").fillet(3))
    for (x, y) in LID_SCREWS:
        b = b.union(cq.Workplane("XY").circle(5.0).extrude(47).translate((x, y, 0)))
        b = b.cut(cq.Workplane("XY").circle(1.7).extrude(47).translate((x, y, 0)))
    for (x, y) in BOSSES:
        b = b.union(cq.Workplane("XY").circle(4.6).extrude(BOSS_TOP).translate((x, y, 0)))
        if modified:
            b = b.cut(cq.Workplane("XY").circle(TAP_DRILL / 2).extrude(TAP_DEPTH).translate((x, y, BOSS_TOP - TAP_DEPTH)))
        else:
            b = b.cut(cq.Workplane("XY").circle(1.5).extrude(BOSS_TOP).translate((x, y, 0)))
    for (x, y) in COLUMNS:
        b = b.union(cq.Workplane("XY").circle(6.0).extrude(47).translate((x, y, 0)))
        b = b.cut(cq.Workplane("XY").circle(2.25).extrude(50).translate((x, y, -FLOOR)))
    b = b.intersect(outer)
    if modified:
        for i, y in enumerate(FEED_Y):
            d = M8_HOLE if i == 1 else BNC_HOLE
            b = b.cut(cq.Workplane("YZ").circle(d / 2).extrude(W + 2).translate((-W - 1, y, FEED_Z)))
    return b


def lid():
    W = WALL
    l = (cq.Workplane("XY").box(IN_L + 2 * W, IN_W + 2 * W, 5, centered=False)
         .translate((-W, -W, 47)).edges("|Z").fillet(6).edges(">Z").chamfer(0.6))
    for (x, y) in LID_SCREWS:
        l = l.cut(cq.Workplane("XY").circle(4.0).extrude(5).translate((x, y, 47)))
    return l


if __name__ == "__main__":
    out = HERE / "box"
    out.mkdir(exist_ok=True)
    b = body()
    cq.exporters.export(b, str(out / "dark_box_modified.step"))
    cq.exporters.export(b, str(out / "dark_box_modified.stl"), tolerance=0.05, angularTolerance=0.2)
    print("wrote", out / "dark_box_modified.step")
