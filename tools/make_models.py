"""Simple STEP models for parts KiCad ships no 3D model for. Run in the uv env: uv run python tools/make_models.py

Outputs go to hardware/lib/3d/ and are referenced from the local footprints as ${KIPRJMOD}/../lib/3d/<name>.step.
Origin = footprint origin, z = 0 at the board's top copper, mm. These are envelope models for fit and renders,
not vendor geometry.

MicroFJ-60035-TSV  onsemi case outline 570CP side view: 0.37 + 0.09 mm body (0.46 total, matches the 0.46 mm
                   distributor height) on 0.18 mm bumps (Ø0.26, 1.0 mm pitch, 6 x 6). Bumps are drawn at their
                   pre-reflow height, so the model is a little taller than the soldered part (conservative).
                   Glass on top (0.37), chip below (0.09), "+" fiducial on the bump side beside F6, no top mark.
SHT40 (DFN-4)      1.5 x 1.5 mm. Distributor listings give 0.50 or 0.55 mm for SHT40-AD1B; 0.55 used (conservative).
                   Sensor opening drawn as a shallow dimple on top.
GCT RFPC-SMA28-F   vertical SMA jack, GCT drawing rev 1.0: legs and pin 3.90 below the board, 7.0 mm square flange
                   1.80 thick, mating face 9.60 above the board, 1/4-36 thread drawn as rings, not a helix.
"""
from pathlib import Path
import cadquery as cq

OUT = Path("hardware/lib/3d")
OUT.mkdir(parents=True, exist_ok=True)


def sipm():
    # Datasheet side view (MICROJ-SERIES/D p.9): 0.37 mm glass on top of a 0.09 mm silicon chip on 0.18 mm bumps.
    # The glass top carries NO pin-1 mark. The orientation fiducial ("+") is on the bump side, next to ball F6
    # (AND9793). A1 is top-left in the top view = (-x, +y) here, so F6 is at (+x, -y).
    glass_t, chip_t, bump_h, size, pitch, d = 0.37, 0.09, 0.18, 6.13, 1.0, 0.26
    chip = cq.Workplane("XY").workplane(offset=bump_h).rect(size, size).extrude(chip_t)
    glass = (cq.Workplane("XY").workplane(offset=bump_h + chip_t).rect(size, size).extrude(glass_t)
             .edges("|Z").fillet(0.05))
    pts = [((c - 2.5) * pitch, (r - 2.5) * pitch) for r in range(6) for c in range(6)]
    bumps = cq.Workplane("XY").pushPoints(pts).circle(d / 2).extrude(bump_h)
    fx, fy, arm, w = 2.82, -2.82, 0.12, 0.04   # "+" fiducial printed on the underside, outboard of F6
    plus = (cq.Workplane("XY").workplane(offset=bump_h - 0.01).center(fx, fy).rect(2 * arm, w).extrude(0.01)
            .union(cq.Workplane("XY").workplane(offset=bump_h - 0.01).center(fx, fy).rect(w, 2 * arm).extrude(0.01)))
    a = cq.Assembly(name="MicroFJ-60035-TSV")
    a.add(chip, name="chip", color=cq.Color(0.25, 0.25, 0.30))
    a.add(glass, name="glass", color=cq.Color(0.15, 0.25, 0.45))
    a.add(bumps, name="bumps", color=cq.Color(0.80, 0.80, 0.82))
    a.add(plus, name="fiducial_F6", color=cq.Color(0.95, 0.95, 0.95))
    a.save(str(OUT / "MicroFJ-60035-TSV.step"), "STEP")


def sht40():
    s, h = 1.5, 0.55
    body = cq.Workplane("XY").rect(s, s).extrude(h).faces(">Z").workplane().circle(0.3).cutBlind(-0.05)
    a = cq.Assembly(name="SHT40")
    a.add(body, name="body", color=cq.Color(0.85, 0.85, 0.80))
    a.save(str(OUT / "SHT40_DFN-4_1.5x1.5.step"), "STEP")


def gct_sma():
    flange, face, tail = 1.8, 9.6, 3.9
    body = (cq.Workplane("XY").rect(7.0, 7.0).extrude(flange).edges("|Z").fillet(0.2)
            .faces(">Z").workplane().circle(6.5 / 2).extrude(2.0)
            .faces(">Z").workplane().circle(5.35 / 2).extrude(0.8)
            .faces(">Z").workplane().circle(5.35 / 2).extrude(5.0)
            .faces(">Z").workplane().hole(4.1, 2.0))
    z0, turns, pitch = 4.6, 6, 0.70                    # thread zone 4.6 to 8.8 mm above the board
    pts = [(2.3, z0)] + [p for i in range(turns) for p in ((2.95, z0 + i * pitch), (6.35 / 2, z0 + (i + 0.4) * pitch),
                                                           (6.35 / 2, z0 + (i + 0.6) * pitch))]
    pts += [(2.95, z0 + turns * pitch), (2.3, z0 + turns * pitch)]
    body = body.union(cq.Workplane("XZ").polyline(pts).close().revolve(360, (0, 0, 0), (0, 1, 0)))
    ptfe = cq.Workplane("XY").workplane(offset=face - 2.0).circle(4.1 / 2).circle(0.6).extrude(1.95)
    legs = (cq.Workplane("XY").workplane(offset=-tail)
            .pushPoints([(sx * 2.54, sy * 2.54) for sx in (-1, 1) for sy in (-1, 1)]).rect(1.0, 1.0).extrude(tail))
    pin = cq.Workplane("XY").workplane(offset=-tail).circle(1.27 / 2).extrude(tail + face - 0.05)
    a = cq.Assembly(name="RFPC-SMA28-F")
    a.add(body.union(legs), name="body", color=cq.Color(0.85, 0.70, 0.35))
    a.add(ptfe, name="insulator", color=cq.Color(0.95, 0.95, 0.92))
    a.add(pin, name="pin", color=cq.Color(0.85, 0.70, 0.35))
    a.save(str(OUT / "SMA_GCT_RFPC-SMA28-F.step"), "STEP")


sipm()
sht40()
gct_sma()
for p in sorted(OUT.glob("*.step")):
    print(p, p.stat().st_size, "bytes")
