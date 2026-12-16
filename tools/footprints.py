"""Dump footprint placement and pads for a board as JSON (run with KiCad's Python).

    <kicad python> tools/footprints.py hardware/module/module.kicad_pcb

Coordinates are KiCad board millimetres (x right, y down). Used by build_scene.py to place component models.
"""
import json
import sys

import pcbnew

MM = 1e-6
b = pcbnew.LoadBoard(sys.argv[1])
out = []
for fp in b.GetFootprints():
    p = fp.GetPosition()
    pads = []
    for pad in fp.Pads():
        q, s, d = pad.GetPosition(), pad.GetSize(pcbnew.F_Cu), pad.GetDrillSize()
        pads.append({"num": pad.GetNumber(), "x": q.x * MM, "y": q.y * MM, "w": s.x * MM, "h": s.y * MM,
                     "angle": pad.GetOrientationDegrees(), "drill": d.x * MM})
    out.append({"ref": fp.GetReference(), "fpid": fp.GetFPIDAsString(), "x": p.x * MM, "y": p.y * MM,
                "angle": fp.GetOrientationDegrees(), "bottom": fp.IsFlipped(),
                "models": [m.m_Filename for m in fp.Models()], "pads": pads})
json.dump(out, sys.stdout, indent=1)
