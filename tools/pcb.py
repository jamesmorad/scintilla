"""Headless KiCad board builder. Run with KiCad's bundled Python (it provides `pcbnew`):

  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 <script>

Builds a board from a kicad-cli netlist: loads footprints, links them to the schematic
symbols (so DRC schematic-parity works), assigns nets, then lets the caller place parts,
draw tracks/vias/zones by explicit coordinates (mm), fill zones and save.
"""
import json
import re
from pathlib import Path
import zlib

import pcbnew

FPLIB = Path("/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints")
mm = pcbnew.FromMM


def V(x, y):
    return pcbnew.VECTOR2I(mm(x), mm(y))


def _find(node, key):
    return [x for x in node if isinstance(x, list) and x and x[0] == key]


def parse_netlist(path):
    from sch import parse  # shared s-expression reader
    tree = parse(Path(path).read_text())
    comps = {}
    for c in _find(_find(tree, "components")[0], "comp"):
        g = lambda k: _find(c, k)[0][1]
        props = {x[1][1] for x in _find(c, "property") if isinstance(x[1], list)}
        extra = {}
        for fl in _find(c, "fields")[:1]:
            for f in _find(fl, "field"):
                name = _find(f, "name")[0][1]
                if name not in ("Footprint", "Datasheet") and len(f) > 2 and isinstance(f[2], str):
                    extra[name] = f[2]
        if _find(c, "description") and "Description" not in extra:
            extra["Description"] = _find(c, "description")[0][1]
        comps[g("ref")] = dict(fp=g("footprint"), uuid=g("tstamps"), value=g("value"), fields=extra,
                               dnp="dnp" in props, no_bom="exclude_from_bom" in props)
    nets = {}
    for n in _find(_find(tree, "nets")[0], "net"):
        name = _find(n, "name")[0][1]
        nets[name] = [(_find(x, "ref")[0][1], _find(x, "pin")[0][1]) for x in _find(n, "node")]
    return comps, nets


# OSH Park two-layer service (docs.oshpark.com/services/two-layer): 6 mil track and space, 10 mil drill, 5 mil annular
# ring, 15 mil copper to edge. The remaining limits are ours. Every board's layout script writes these to its project
# file, so DRC checks all of them against the same numbers.
FAB_RULES = {
    "min_clearance": 0.1524, "min_track_width": 0.1524, "min_via_diameter": 0.5, "min_through_hole_diameter": 0.254,
    "min_via_annular_width": 0.127, "min_copper_edge_clearance": 0.381, "min_hole_clearance": 0.25,
    "min_hole_to_hole": 0.25, "min_silk_clearance": 0.0, "min_text_height": 0.7, "min_text_thickness": 0.1}


def write_rules(pro):
    d = json.load(open(pro))
    d.setdefault("board", {}).setdefault("design_settings", {})["rules"] = FAB_RULES
    json.dump(d, open(pro, "w"), indent=2)


class Board:
    def __init__(self, netlist, origin=(100.0, 100.0)):
        pcbnew.KIID.SeedGenerator(zlib.crc32(Path(netlist).stem.encode()))   # reproducible UUIDs
        self.b = pcbnew.BOARD()
        self.ox, self.oy = origin
        self.comps, self.nets = parse_netlist(netlist)
        self.netobj = {}
        for name in self.nets:
            short = name.lstrip("/")
            ni = pcbnew.NETINFO_ITEM(self.b, name)
            self.b.Add(ni)
            self.netobj[short] = ni
        self.fp = {}
        for ref, c in self.comps.items():
            lib, name = c["fp"].split(":")
            libdir = Path(__file__).resolve().parent.parent / "hardware" / "lib" / f"{lib}.pretty"
            f = pcbnew.FootprintLoad(str(libdir if libdir.exists() else FPLIB / f"{lib}.pretty"), name)
            f.SetReference(ref)
            f.SetValue(c["value"])
            f.SetFPID(pcbnew.LIB_ID(lib, name))
            f.SetPath(pcbnew.KIID_PATH("/" + c["uuid"]))
            f.SetDNP(c["dnp"])
            f.SetExcludedFromBOM(c["no_bom"])
            for k, v in c["fields"].items():      # Manufacturer / MPN from tools/parts.py
                f.SetField(k, v)
                f.GetField(k).SetVisible(False)
            self.b.Add(f)
            self.fp[ref] = f
        for name, nodes in self.nets.items():
            for ref, pin in nodes:
                for pad in self.fp[ref].Pads():
                    if pad.GetNumber() == pin:
                        pad.SetNet(self.netobj[name.lstrip("/")])

    def P(self, x, y):
        return V(self.ox + x, self.oy + y)

    def place(self, ref, x, y, rot=0, back=False):
        f = self.fp[ref]
        if f.IsFlipped():  # make place() idempotent: start from the front side every time
            f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        f.SetOrientationDegrees(0)
        f.SetPosition(self.P(x, y))
        if back:
            f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        f.SetOrientationDegrees(rot)

    def label(self, ref, x=None, y=None, size=0.8, visible=True):
        """Move/resize a footprint's silkscreen reference (or hide it)."""
        t = self.fp[ref].Reference()
        t.SetVisible(visible)
        if x is not None:
            t.SetPosition(self.P(x, y))
            t.SetTextAngleDegrees(0)
        t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
        t.SetTextThickness(mm(size * 0.15))

    def pad(self, ref, num):
        for p in self.fp[ref].Pads():
            if p.GetNumber() == str(num):
                v = p.GetPosition()
                return (pcbnew.ToMM(v.x) - self.ox, pcbnew.ToMM(v.y) - self.oy)
        raise KeyError(f"{ref}.{num}")

    def outline(self, w, h, r=0.0):
        pts = [(0, 0), (w, 0), (w, h), (0, h), (0, 0)]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            s = pcbnew.PCB_SHAPE(self.b)
            s.SetShape(pcbnew.SHAPE_T_SEGMENT)
            s.SetStart(self.P(x0, y0))
            s.SetEnd(self.P(x1, y1))
            s.SetLayer(pcbnew.Edge_Cuts)
            s.SetWidth(mm(0.1))
            self.b.Add(s)
        self.w, self.h = w, h

    def track(self, net, pts, width=0.3, layer=pcbnew.F_Cu):
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(self.b)
            t.SetStart(self.P(x0, y0))
            t.SetEnd(self.P(x1, y1))
            t.SetWidth(mm(width))
            t.SetLayer(layer)
            t.SetNet(self.netobj[net])
            self.b.Add(t)

    def via(self, net, x, y, drill=0.3, size=0.6):
        v = pcbnew.PCB_VIA(self.b)
        v.SetPosition(self.P(x, y))
        v.SetDrill(mm(drill))
        v.SetWidth(mm(size))
        v.SetNet(self.netobj[net])
        self.b.Add(v)

    def zone(self, net, layer, inset=0.3, clearance=0.3, solid=False):
        z = pcbnew.ZONE(self.b)
        z.SetLayer(layer)
        z.SetNet(self.netobj[net])
        z.SetLocalClearance(mm(clearance))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if solid else pcbnew.ZONE_CONNECTION_THERMAL)
        o = z.Outline()
        o.NewOutline()
        for x, y in [(inset, inset), (self.w - inset, inset), (self.w - inset, self.h - inset), (inset, self.h - inset)]:
            o.Append(mm(self.ox + x), mm(self.oy + y))
        self.b.Add(z)

    def save(self, path):
        # Connectivity must exist before filling, or a zone can come out empty (seen on the breakout's F.Cu).
        # Save, reload, then fill and save again: the reloaded board fills reliably.
        self.b.BuildConnectivity()
        self.b.Save(str(path))
        b2 = pcbnew.LoadBoard(str(path))
        b2.BuildConnectivity()
        pcbnew.ZONE_FILLER(b2).Fill(b2.Zones())
        for z in b2.Zones():
            if z.GetIsRuleArea():
                continue
            for lay in z.GetLayerSet().Seq():
                if z.GetFilledPolysList(lay).Area() <= 0:
                    raise RuntimeError(f"zone {z.GetNetname()} on {b2.GetLayerName(lay)} filled empty")
        b2.Save(str(path))
