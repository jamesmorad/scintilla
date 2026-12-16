"""Minimal KiCad schematic writer: place library symbols, connect pins with net labels.

Symbols are copied verbatim from KiCad's installed libraries; connectivity is expressed
with local net labels placed exactly on pin endpoints (no wires), which keeps generated
schematics correct by construction. Review readability with `kicad-cli sch export pdf`.
"""
from __future__ import annotations

import re
import random
import uuid
import zlib
from dataclasses import dataclass, field
from pathlib import Path

KICAD = Path("/Applications/KiCad/KiCad.app/Contents")
SYMLIB = KICAD / "SharedSupport/symbols"
LOCAL = Path(__file__).resolve().parent.parent / "hardware" / "lib"   # project libraries
CUSTOM_SYM = {"sipm": LOCAL / "sipm.kicad_sym"}
CUSTOM_FP = {d.stem: d for d in LOCAL.glob("*.pretty")}
STUB = 5.08  # wire stub length from pin to net label (mm)


# ---------------- tiny s-expression reader ----------------
def _tokens(text):
    for m in re.finditer(r'\(|\)|"(?:\\.|[^"\\])*"|[^\s()]+', text):
        yield m.group(0)


def parse(text):
    stack, cur = [], []
    for t in _tokens(text):
        if t == "(":
            stack.append(cur)
            cur = []
        elif t == ")":
            done, cur = cur, stack.pop()
            cur.append(done)
        else:
            cur.append(t[1:-1] if t.startswith('"') else t)
    return cur[0]


def _raw_block(text, start):
    depth, i = 0, start
    while i < len(text):
        c = text[i]
        if c == '"':  # skip quoted strings (may contain parentheses)
            i += 1
            while text[i] != '"':
                i += 2 if text[i] == "\\" else 1
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
        i += 1
    raise ValueError("unbalanced")


_libcache: dict[str, str] = {}


def lib_symbol(lib: str, name: str) -> tuple[str, list]:
    """Return (raw text renamed to lib:name, parsed tree) for a top-level library symbol."""
    if lib not in _libcache:
        _libcache[lib] = CUSTOM_SYM.get(lib, SYMLIB / f"{lib}.kicad_sym").read_text()
    text = _libcache[lib]
    m = re.search(r'\n\t\(symbol "%s"\n' % re.escape(name), text)
    if not m:
        raise KeyError(f"{lib}:{name}")
    raw = _raw_block(text, m.start() + 2)
    tree = parse(raw)
    if any(isinstance(x, list) and x and x[0] == "extends" for x in tree):
        raise NotImplementedError(f"{lib}:{name} extends another symbol")
    raw = raw.replace(f'(symbol "{name}"', f'(symbol "{lib}:{name}"', 1)
    return raw, tree


def symbol_pins(tree) -> dict[str, tuple[float, float]]:
    """Pin number -> (x, y) of the pin's connection point, in symbol coordinates (y up)."""
    pins = {}

    def walk(node):
        if not isinstance(node, list):
            return
        if node and node[0] == "pin":
            at = next(x for x in node if isinstance(x, list) and x[0] == "at")
            num = next(x for x in node if isinstance(x, list) and x[0] == "number")
            pins[num[1]] = (float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0.0)
        for x in node:
            walk(x)

    walk(tree)
    return pins


def symbol_bbox(tree):
    """Bounding box (xmin, ymin, xmax, ymax) of a symbol's body graphics + pin ends, symbol coords (y up)."""
    xs, ys = [], []

    def walk(node):
        if not isinstance(node, list) or not node:
            return
        if node[0] in ("start", "end", "xy", "center") and len(node) >= 3:
            try:
                xs.append(float(node[1])); ys.append(float(node[2]))
            except ValueError:
                pass
        if node[0] == "pin":
            at = next(x for x in node if isinstance(x, list) and x[0] == "at")
            xs.append(float(at[1])); ys.append(float(at[2]))
            return
        if node[0] == "property":
            return
        for x in node:
            walk(x)

    walk(tree)
    return (min(xs), min(ys), max(xs), max(ys)) if xs else (-2.54, -2.54, 2.54, 2.54)


# UUIDs come from a generator seeded with the project name (Schematic.__init__), so the same script always writes
# the same file and rebuilds diff cleanly.
_rng = random.Random(0)


def _u():
    return str(uuid.UUID(int=_rng.getrandbits(128), version=4))


@dataclass
class Part:
    ref: str
    lib: str
    name: str
    value: str
    footprint: str
    at: tuple[float, float]
    rot: int = 0
    nets: dict[str, str] = field(default_factory=dict)  # pin number -> net name
    dnp: bool = False
    in_bom: bool = True
    nc: tuple = ()  # pin numbers marked no-connect
    fields: dict = field(default_factory=dict)  # extra hidden properties, e.g. Manufacturer / MPN (tools/parts.py)
    uuid: str = field(default_factory=_u)


class Schematic:
    def __init__(self, project: str, title: str = ""):
        self.project, self.title = project, title
        _rng.seed(zlib.crc32(project.encode()))
        self.root = _u()
        self.parts: list[Part] = []
        self.notes: list[tuple[str, float, float]] = []

    def add(self, *a, **k) -> Part:
        p = Part(*a, **k)
        self.parts.append(p)
        return p

    def note(self, text, x, y):
        self.notes.append((text, x, y))

    @staticmethod
    def _xf(px, py, rot):
        # symbol coords (y up) -> schematic offset (y down), rotated CCW by rot
        import math
        r = math.radians(rot)
        x = px * math.cos(r) - py * math.sin(r)
        y = px * math.sin(r) + py * math.cos(r)
        return round(x, 4), round(-y, 4)

    def write(self, path: Path):
        libs, body = {}, []
        for p in self.parts:
            raw, tree = lib_symbol(p.lib, p.name)
            libs[f"{p.lib}:{p.name}"] = raw
            pins = symbol_pins(tree)
            X, Y = p.at
            x0, y0, x1, y1 = symbol_bbox(tree)
            corners = [self._xf(cx, cy, p.rot) for cx in (x0, x1) for cy in (y0, y1)]
            bx0, bx1 = min(c[0] for c in corners), max(c[0] for c in corners)
            by0, by1 = min(c[1] for c in corners), max(c[1] for c in corners)
            if (by1 - by0) > 1.5 * (bx1 - bx0):  # tall, narrow part (vertical R/C): fields to the right
                fpos = [(X + 2.2, Y - 0.6), (X + 2.2, Y + 1.9)]
                fjust = "left"
            else:  # wide part or IC: reference above the body, value below
                fpos = [(X + (bx0 + bx1) / 2, Y + by0 - 1.6), (X + (bx0 + bx1) / 2, Y + by1 + 2.4)]
                fjust = "center"
            props = [
                ("Reference", p.ref, fpos[0]),
                ("Value", p.value, fpos[1]),
                ("Footprint", p.footprint, (X, Y)),
                ("Datasheet", "", (X, Y)),
            ] + [(k, v, (X, Y)) for k, v in p.fields.items()]
            fa = p.rot % 180  # keep field text horizontal on rotated symbols
            ps = "\n".join(
                f'    (property "{k}" "{v}" (at {x:.2f} {y:.2f} {fa})'
                f' (effects (font (size 1.27 1.27)){" (hide yes)" if k not in ("Reference", "Value") else ""}{" (justify left)" if fjust == "left" else ""}))'
                for k, v, (x, y) in props)
            pinlines = "\n".join(f'    (pin "{n}" (uuid "{_u()}"))' for n in pins)
            body.append(f'''  (symbol (lib_id "{p.lib}:{p.name}") (at {X} {Y} {p.rot}) (unit 1)
    (in_bom {"yes" if p.in_bom else "no"}) (on_board yes) (dnp {"yes" if p.dnp else "no"}) (uuid "{p.uuid}")
{ps}
{pinlines}
    (instances (project "{self.project}" (path "/{self.root}" (reference "{p.ref}") (unit 1))))
  )''')
            for num in p.nc:
                dx, dy = self._xf(*pins[num][:2], p.rot)
                body.append(f'  (no_connect (at {X + dx:.4f} {Y + dy:.4f}) (uuid "{_u()}"))')
            for num, net in p.nets.items():
                px, py, pang = pins[num]
                dx, dy = self._xf(px, py, p.rot)
                x0, y0 = X + dx, Y + dy
                # pin angle points from the connection point into the body; go the other way
                out = (pang + p.rot + 180) % 360
                ux, uy = {0: (1, 0), 90: (0, -1), 180: (-1, 0), 270: (0, 1)}[int(round(out)) % 360]
                x1, y1 = x0 + ux * STUB, y0 + uy * STUB
                body.append(f'  (wire (pts (xy {x0:.4f} {y0:.4f}) (xy {x1:.4f} {y1:.4f}))'
                            f' (stroke (width 0) (type default)) (uuid "{_u()}"))')
                lrot, just = {(1, 0): (0, "left"), (-1, 0): (0, "right"),
                              (0, -1): (90, "left"), (0, 1): (90, "right")}[(ux, uy)]
                body.append(f'  (label "{net}" (at {x1:.4f} {y1:.4f} {lrot})'
                            f' (effects (font (size 1.27 1.27)) (justify {just} bottom)) (uuid "{_u()}"))')
        for text, x, y in self.notes:
            body.append(f'  (text "{text}" (exclude_from_sim no) (at {x} {y} 0)'
                        f' (effects (font (size 1.5 1.5)) (justify left)) (uuid "{_u()}"))')
        libtxt = "\n".join(libs.values())
        out = f'''(kicad_sch (version 20250114) (generator "sipm_tools") (generator_version "10.0")
  (uuid "{self.root}")
  (paper "A4")
  (title_block (title "{self.title}"))
  (lib_symbols
{libtxt}
  )
{chr(10).join(body)}
  (sheet_instances (path "/" (page "1")))
)
'''
        path.write_text(out)


def write_project(d: Path, name: str, symlibs, fplibs):
    """Minimal .kicad_pro plus project lib tables pointing at KiCad's bundled libraries."""
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{name}.kicad_pro").write_text('{"meta": {"filename": "%s.kicad_pro", "version": 3}}\n' % name)
    def rel(path):          # the repo's own libraries by project-relative path, so no machine path is written
        return str(path).replace(str(LOCAL), "${KIPRJMOD}/../lib")
    sym = "".join(f'  (lib (name "{n}")(type "KiCad")(uri "{rel(CUSTOM_SYM.get(n, SYMLIB / (n + ".kicad_sym")))}")(options "")(descr ""))\n' for n in symlibs)
    (d / "sym-lib-table").write_text(f"(sym_lib_table\n  (version 7)\n{sym})\n")
    fpdir = KICAD / "SharedSupport/footprints"
    fp = "".join(f'  (lib (name "{n}")(type "KiCad")(uri "{rel(CUSTOM_FP.get(n, fpdir / (n + ".pretty")))}")(options "")(descr ""))\n' for n in fplibs)
    (d / "fp-lib-table").write_text(f"(fp_lib_table\n  (version 7)\n{fp})\n")
