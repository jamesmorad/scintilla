"""Samtec TFM / SFMC footprints and 3D models from Samtec's own STEP files. Run in the uv env:
    uv run python tools/make_samtec.py

Inputs: reference/vendor-cad/<mpn>/<mpn>.stp (Samtec/TraceParts downloads, 2026-12-15).
Outputs: hardware/lib/conn.pretty/Samtec_<MPN>.kicad_mod, and reference/3d/Samtec_<MPN>.step (vendor-derived,
kept out of the repository).

What the STEP files show (measured by slicing them, see docs/parts.md):
- TFM-10x-01 is a SHROUDED header: an 8.26 x 5.72 (4-pos) or 6.99 x 5.72 (3-pos) shroud, 5.59 mm tall. Its cavity
  (5.72 x 3.43) takes the SFMC body, and the cavity floor is 1.40 mm above the board. Tail 0.36 x 0.25, 1.98 long.
- SFMC-10x-01 socket body: 5.46 x 3.05 (4-pos) or 4.19 x 3.05 (3-pos), 4.57 mm tall. Tail 0.51 x 0.13, 3.05 long.
- Mated board-to-board height = 1.40 + 4.57 = 5.97 mm, which agrees with Samtec's TFM catalog table.
- Both parts are symmetric about their pin array. The shroud's keyway is for other mates, so the SFMC is unpolarized
  and the module's two screws set the orientation.

Which board gets which: the shroud is 2.22 mm wider than the pin array on every side and would overhang the 25 mm
module, so the SFMC goes on the module (back side) and the TFM goes on the breakout. Each footprint keeps the pad
pattern its board already uses: the module keeps KiCad's PinHeader pattern (column 2 at +1.27), the breakout keeps
PinSocket (column 2 at -1.27). Pad positions match across the stack exactly as before; the Samtec parts are
symmetric, so which "pin 1" Samtec prints does not matter electrically.
Holes: the KiCad generic drills (0.65 mm header pattern, 0.70 mm socket pattern) clear the blade tails
(0.52 / 0.44 mm diagonal) by >= 0.13 mm.
"""
import re
from pathlib import Path

import cadquery as cq
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.gp import gp_Trsf

ROOT = Path(__file__).resolve().parent.parent
VENDOR = ROOT / "reference/vendor-cad"
LIB = ROOT / "hardware/lib"
KFP = Path("/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints")
PITCH = 1.27

# mpn: (generic footprint the pad pattern comes from, column sign, which board, body colour)
PARTS = {
    "SFMC-104-01-L-D": ("Connector_PinHeader_1.27mm/PinHeader_2x04_P1.27mm_Vertical", +1, "module"),
    "SFMC-103-01-L-D": ("Connector_PinHeader_1.27mm/PinHeader_2x03_P1.27mm_Vertical", +1, "module"),
    "TFM-104-01-L-D": ("Connector_PinSocket_1.27mm/PinSocket_2x04_P1.27mm_Vertical", -1, "breakout"),
    "TFM-103-01-L-D": ("Connector_PinSocket_1.27mm/PinSocket_2x03_P1.27mm_Vertical", -1, "breakout"),
}


def tail_centres(shape):
    """Pin centres (STEP x, z) from a slice through the tails, 1 mm under the board (STEP y is up)."""
    sec = shape.intersect(cq.Solid.makeBox(60, 0.002, 60, pnt=cq.Vector(-30, -1.001, -30)))
    pts = {(round(f.Center().x, 3), round(f.Center().z, 3)) for f in sec.Faces() if f.normalAt().y > 0.9}
    return sorted(pts)


def convert(mpn, col_sign):
    shape = cq.importers.importStep(str(VENDOR / mpn / f"{mpn}.stp")).val()
    pins = tail_centres(shape)
    xs = sorted({p[0] for p in pins}); zs = sorted({p[1] for p in pins})
    assert len(zs) == 2 and abs(zs[1] - zs[0] - PITCH) < 0.01, (mpn, zs)
    assert all(abs(b - a - PITCH) < 0.01 for a, b in zip(xs, xs[1:])), (mpn, xs)
    x0, zc = xs[0], (zs[0] + zs[1]) / 2
    # STEP (x along the row, y up, z across rows) -> KiCad model frame (X right, Y = -footprint y, Z up):
    #   X = col_sign*(PITCH/2) - (z - zc),  Y = -(x - x0),  Z = y.   Proper rotation (det +1).
    t = gp_Trsf()
    t.SetValues(0, 0, -1, col_sign * PITCH / 2 + zc,
                -1, 0, 0, x0,
                0, 1, 0, 0)
    out = cq.Shape.cast(BRepBuilderAPI_Transform(shape.wrapped, t, True).Shape())
    bb = out.BoundingBox()
    a = cq.Assembly(name=mpn)
    a.add(out, name="body", color=cq.Color(0.12, 0.12, 0.12))
    a.save(str(ROOT / "reference" / "3d" / f"Samtec_{mpn}.step"), "STEP")
    n = len(xs)
    # body footprint in footprint coords (y down): Y_model -> -y
    return dict(n=n, x0=bb.xmin, x1=bb.xmax, y0=-bb.ymax, y1=-bb.ymin, top=bb.zmax, bottom=bb.zmin)


def rect(layer, x0, y0, x1, y1, w):
    return (f'\t(fp_rect (start {x0:.3f} {y0:.3f}) (end {x1:.3f} {y1:.3f}) (stroke (width {w}) (type solid)) '
            f'(fill no) (layer "{layer}"))\n')


def footprint(mpn, generic, col_sign, board, g):
    src = (KFP / (generic.replace("/", ".pretty/") + ".kicad_mod")).read_text()
    pads = re.findall(r"\n\t\(pad .*?\n\t\)", src, re.S)
    assert len(pads) == 2 * g["n"], (mpn, len(pads))
    name = f"Samtec_{mpn}"
    cx = col_sign * PITCH / 2
    body = (g["x0"], g["y0"], g["x1"], g["y1"])
    crt = (body[0] - 0.25, body[1] - 0.25, body[2] + 0.25, body[3] + 0.25)   # body covers the pads (>= 0.83 margin)
    sk = (body[0] - 0.11, body[1] - 0.11, body[2] + 0.11, body[3] + 0.11)
    pin1 = (f'\t(fp_circle (center 0 {sk[1] - 0.35:.3f}) (end 0.1 {sk[1] - 0.35:.3f}) (stroke (width 0.1) (type solid))'
            f' (fill yes) (layer "F.SilkS"))\n')   # dot past the pad-1 end of the row (the side is near a board edge)
    role = ("socket on the module back; mates with TFM shroud on the breakout" if board == "module"
            else "shrouded header on the breakout; SFMC on the module plugs into it, mated height 5.97 mm")
    txt = (f'(footprint "{name}"\n\t(version 20240108)\n\t(generator "make_samtec.py")\n\t(layer "F.Cu")\n'
           f'\t(descr "Samtec {mpn}, {role}. Body and model from Samtec STEP; pads = KiCad {generic.split("/")[1]}")\n'
           f'\t(tags "Samtec TFM SFMC 1.27mm Tiger Eye")\n'
           f'\t(property "Reference" "REF**" (at {cx:.3f} {body[1] - 1.0:.3f} 0) (layer "F.SilkS") (effects (font (size 0.8 0.8) (thickness 0.12))))\n'
           f'\t(property "Value" "{mpn}" (at {cx:.3f} {body[3] + 1.0:.3f} 0) (layer "F.Fab") (effects (font (size 0.6 0.6) (thickness 0.1))))\n'
           f'\t(attr through_hole)\n'
           + rect("F.Fab", *body, 0.1) + rect("F.CrtYd", *crt, 0.05) + rect("F.SilkS", *sk, 0.12) + pin1
           + "".join(p.lstrip("\n") + "\n" for p in pads)
           + f'\t(model "${{KIPRJMOD}}/../../reference/3d/{name}.step"\n\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0))\n\t)\n)\n')
    (LIB / "conn.pretty").mkdir(exist_ok=True)
    (LIB / "conn.pretty" / f"{name}.kicad_mod").write_text(txt)
    print(f"{name:26s} body {body[2]-body[0]:.2f} x {body[3]-body[1]:.2f}  height {g['top']:.2f}  tail {-g['bottom']:.2f}")


for mpn, (generic, col_sign, board) in PARTS.items():
    footprint(mpn, generic, col_sign, board, convert(mpn, col_sign))
