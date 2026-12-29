"""Component and feedthrough models for the website's 3D scene, built here from the manufacturers' dimension drawings.

Every function returns a list of (trimesh.Trimesh, material name) in a local frame (millimetres):
  u, v   in the mounting plane (u is the part's main axis, chosen by the caller from the pads)
  w      away from the mounting surface
Dimensions are nominal values from the drawings cited in each function; small details (threads, knurls) are
drawn to look right rather than to tolerance.
"""
import numpy as np
import trimesh

SEC = 48


# ------------------------------------------------------------------ primitives
def box(u0, u1, v0, v1, w0, w1):
    b = trimesh.creation.box(extents=[abs(u1 - u0), abs(v1 - v0), abs(w1 - w0)])
    b.apply_translation([(u0 + u1) / 2, (v0 + v1) / 2, (w0 + w1) / 2])
    return b


def lathe(profile, sections=SEC):
    """Solid of revolution about +w from [(w, r), ...]; closed at the axis at both ends."""
    pts = [(0.0, profile[0][0])] + [(r, w) for w, r in profile] + [(0.0, profile[-1][0])]
    m = trimesh.creation.revolve(np.array(pts), sections=sections)
    if m.volume < 0:                                 # profile drawn towards -w: flip the winding
        m.invert()
    return m


def thread(w0, w1, d, pitch):
    """Outer silhouette of a thread from w0 to w1 as (w, r) points."""
    r, depth = d / 2, 0.32 * pitch
    n = max(int(abs(w1 - w0) / pitch), 1)
    s = np.sign(w1 - w0)
    pts = []
    for i in range(n):
        a = w0 + s * i * abs(w1 - w0) / n
        pts += [(a, r - depth), (a + s * 0.5 * abs(w1 - w0) / n, r)]
    return pts + [(w1, r - depth)]


def hexagon(w0, w1, across_flats):
    m = trimesh.creation.cylinder(radius=across_flats / np.sqrt(3), height=abs(w1 - w0), sections=6)
    m.apply_translation([0, 0, (w0 + w1) / 2])
    return m


def knurl(w0, w1, d, teeth=60, depth=0.25):
    m = trimesh.creation.cylinder(radius=d / 2, height=abs(w1 - w0), sections=teeth * 2)
    v = m.vertices
    r = np.hypot(v[:, 0], v[:, 1])
    ring = r > 1e-6
    k = np.round(np.arctan2(v[:, 1], v[:, 0]) / (np.pi / teeth)).astype(int)
    f = np.where(k % 2 == 0, 1.0, 1 - 2 * depth / d)
    v[ring, 0] *= f[ring]
    v[ring, 1] *= f[ring]
    m.vertices = v
    m.apply_translation([0, 0, (w0 + w1) / 2])
    return m


def cyl(w0, w1, d, u=0.0, v=0.0, sections=SEC):
    m = trimesh.creation.cylinder(radius=d / 2, height=abs(w1 - w0), sections=sections)
    m.apply_translation([u, v, (w0 + w1) / 2])
    return m


def along_u(parts):
    """Turn parts built along w so their axis lies along +u."""
    R = trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0])
    return [(m.copy().apply_transform(R), mat) for m, mat in parts]


# ------------------------------------------------------------------ SMD passives and packages
CHIP = {  # EIA size: (length, width, terminal length), from the Yageo/TDK general-purpose datasheets
    "0603": (1.6, 0.8, 0.3),
    "0805": (2.0, 1.25, 0.4),
    "1206": (3.2, 1.6, 0.5),
}


def chip(size, height, kind):
    """Chip resistor or capacitor; u along the pads."""
    L, W, t = CHIP[size]
    body = "ceramic" if kind == "C" else "resistor"
    parts = [(box(-L / 2 + t, L / 2 - t, -W / 2 * 0.98, W / 2 * 0.98, 0, height), body)]
    for s in (-1, 1):
        parts.append((box(s * (L / 2 - t), s * L / 2, -W / 2, W / 2, 0, height * 1.01), "tin"))
    if kind == "R":
        parts.append((box(-L / 2 + t, L / 2 - t, -W / 2 * 0.9, W / 2 * 0.9, height, height + 0.02), "overcoat"))
    return parts


SOD = {  # body length, width, height; overall length over leads; lead width (JEDEC SOD-123, SOD-323)
    "SOD-123": (2.7, 1.6, 1.15, 3.7, 0.55),
    "SOD-323": (1.7, 1.25, 0.95, 2.5, 0.3),
}


def sod(pkg):
    """Diode; u from cathode (pad 1, at -u) to anode."""
    L, W, H, LL, lw = SOD[pkg]
    parts = [(box(-L / 2, L / 2, -W / 2, W / 2, 0.05, H), "ic")]
    for s in (-1, 1):
        parts.append((box(s * L / 2 * 0.9, s * LL / 2, -lw / 2, lw / 2, 0, 0.12), "tin"))
    parts.append((box(-L / 2 + 0.2, -L / 2 + 0.5, -W / 2 * 0.95, W / 2 * 0.95, H, H + 0.02), "marking"))
    return parts


GULL = {  # body length (along the pin rows), body width, height, standoff, lead width, lead thickness
    "SOT-23-5": (2.9, 1.6, 1.1, 0.05, 0.4, 0.15),          # JEDEC MO-178
    "TSSOP-10_3x3mm_P0.5mm": (3.0, 3.0, 0.95, 0.1, 0.23, 0.15),   # TI DGS (VSSOP-10)
}


def gullwing(pkg, pads, pin1):
    """Gull-wing package; u across the rows (the direction the leads leave), pads in local (u, v)."""
    BL, BW, H, so, lw, lt = GULL[pkg]
    parts = [(box(-BW / 2, BW / 2, -BL / 2, BL / 2, so, H), "ic")]
    shoulder = so + (H - so) * 0.45
    for pu, pv in pads:
        s = np.sign(pu)
        e = s * BW / 2
        knee = e + s * 0.25
        tip = pu + s * 0.35
        parts += [(box(e - s * 0.05, knee, pv - lw / 2, pv + lw / 2, shoulder, shoulder + lt), "tin"),
                  (box(knee - s * lt, knee, pv - lw / 2, pv + lw / 2, 0, shoulder + lt), "tin"),
                  (box(knee - s * lt, tip, pv - lw / 2, pv + lw / 2, 0, lt), "tin")]
    pu, pv = pin1
    du, dv = np.sign(pu) * (BW / 2 - 0.45), np.sign(pv) * (BL / 2 - 0.45) if abs(pv) > 0.1 else 0
    parts.append((cyl(H, H + 0.02, 0.35, du, dv, 24), "marking"))
    return parts


# ------------------------------------------------------------------ connectors on the boards
def sma_vertical(t_pcb, legs):
    """GCT RFPC-SMA28-F PCB jack (GCT drawing rev 1.0). u, v in the plane, w out of the mounting face. 13.50 overall:
    four 1.0 mm square legs on a 5.08 mm square and a Ø1.27 centre pin, 3.90 long; a 7.0 mm square flange, 1.80 thick;
    then 7.80 to the mating face, 9.60 above the board. Ø6.50 collar, 1/4-36 UNS-2A thread, Ø5.35 at the front;
    the lengths of those three are scaled from the drawing."""
    flange, face, tail = 1.8, 9.6, 3.9
    parts = [(box(-3.5, 3.5, -3.5, 3.5, 0, flange), "gold")]
    prof = [(flange, 3.25), (3.8, 3.25), (3.8, 2.675), (4.6, 2.675)] + thread(4.7, 8.7, 6.35, 0.706) \
        + [(8.8, 2.675), (face, 2.675)]
    parts.append((lathe(prof), "gold"))
    parts.append((cyl(face - 0.05, face + 0.01, 4.1), "ptfe"))
    parts.append((cyl(face - 0.04, face + 0.02, 1.0), "gold"))
    for lu, lv in legs:
        parts.append((box(lu - 0.5, lu + 0.5, lv - 0.5, lv + 0.5, -tail, 0), "gold"))
    parts.append((cyl(-tail, 0, 1.27), "gold"))
    return parts


def sma_edge(t_pcb, axis_w):
    """Samtec SMA-J-P-H-ST-EM1 edge-mount jack (Samtec drawing SMA-J-P-X-ST-EM1 rev G).

    u points away from the board; u = 0 at the board edge. Overall 13.33 mm: legs 3.81 on the board, square
    flange 6.35, Ø6.33 body with a 1/4-36 thread, PTFE insulator and centre socket at the mating face."""
    flange = 1.47
    run = 9.52
    prof = [(0, 3.0), (flange + 0.6, 3.165)] + thread(flange + 2.2, run, 6.33, 0.706) + [(run, 3.0)]
    body = [(lathe(prof), "gold"),
            (cyl(run - 0.05, run + 0.01, 4.63), "ptfe"),
            (cyl(run - 0.04, run + 0.02, 1.27), "gold")]
    parts = [(m.apply_translation([0, 0, axis_w]), mat) for m, mat in along_u(body)]
    parts.append((box(0, flange, -3.175, 3.175, axis_w - 3.175, axis_w + 3.175), "gold"))
    for s in (-1, 1):                                   # two legs above the board, two below
        vv = s * (3.175 - 0.55)
        parts.append((box(-3.81, 0, vv - 0.53, vv + 0.53, t_pcb, t_pcb + 0.81), "gold"))
        parts.append((box(-3.81, 0, vv - 0.53, vv + 0.53, -0.81, 0), "gold"))
    parts.append((box(-3.81, 0, -0.4, 0.4, t_pcb, t_pcb + 0.25), "gold"))   # centre contact on the top pad
    return parts


def led_3mm(top, t_pcb, leads, flat_u):
    """Bivar UV3TZ T-1 (3 mm) LED: Ø3.9 flange with a cathode flat, Ø3.0 body, dome; 5.4 mm from flange to tip."""
    base = top - 5.4
    flange = cyl(base, base + 1.0, 3.9, sections=64)
    v = flange.vertices                                 # cathode flat, 1.7 mm from the axis on the pad-1 side
    v[:, 0] = np.maximum(v[:, 0], -1.7) if flat_u < 0 else np.minimum(v[:, 0], 1.7)
    flange.vertices = v
    r = 1.5
    lens = lathe([(base + 1.0, r)] + [(top - r + r * np.sin(a), r * np.cos(a)) for a in np.linspace(0, np.pi / 2, 10)][1:])
    parts = [(flange, "lens"), (lens, "lens"), (box(-0.25, 0.25, -0.25, 0.25, base + 0.9, base + 1.3), "die")]
    for lu, lv in leads:
        parts.append((box(lu - 0.25, lu + 0.25, lv - 0.25, lv + 0.25, -(t_pcb + 1.5), base), "tin"))
    return parts


def header_shroud(u0, u1, v0, v1, height, pins, lo):
    """Samtec TFM shrouded header: open-topped black shroud, gold square posts, tails through the board."""
    t, floor = 0.45, 0.9
    parts = [(box(u0, u1, v0, v1, 0, floor), "connector")]
    for a, b in ((u0, u0 + t), (u1 - t, u1)):
        parts.append((box(a, b, v0, v1, floor, height), "connector"))
    for a, b in ((v0, v0 + t), (v1 - t, v1)):
        parts.append((box(u0 + t, u1 - t, a, b, floor, height), "connector"))
    for pu, pv in pins:
        parts.append((box(pu - 0.2, pu + 0.2, pv - 0.2, pv + 0.2, lo, height - 0.6), "gold"))
    return parts


def socket_block(u0, u1, v0, v1, height, pins, lo):
    """Samtec SFMC socket strip: black body with a lead-in hole over each contact, tails through the board."""
    parts = [(box(u0, u1, v0, v1, 0, height), "connector")]
    for pu, pv in pins:
        parts.append((box(pu - 0.32, pu + 0.32, pv - 0.32, pv + 0.32, height, height + 0.01), "hole"))
        parts.append((box(pu - 0.2, pu + 0.2, pv - 0.2, pv + 0.2, lo, 0), "gold"))
    return parts


def jst_sh_vertical(pins, tabs, side):
    """JST SH top-entry SMT header BM04B-SRSS-TB (JST SR/SZ catalogue, header SMT type): natural PA housing
    B = 6.0 wide (A = 3.0 across the contacts), 2.9 deep, 4.25 high, opening on top; contact tails run 0.7 beyond the
    housing on the contact side (side = +1 or -1 in v); tin-plated reinforcement tabs at the ends."""
    H, D = 4.25, 2.9
    pin_v = float(np.mean([p[1] for p in pins]))
    edge = pin_v - side * 0.55                       # housing face on the contact side
    v0, v1 = sorted((edge, edge - side * D))
    u0, u1 = -2.6, 2.6
    t, floor = 0.4, 1.2
    parts = [(box(u0, u1, v0, v1, 0, floor), "jst")]
    for a, b in ((u0, u0 + t), (u1 - t, u1)):
        parts.append((box(a, b, v0, v1, floor, H), "jst"))
    for a, b in ((v0, v0 + t), (v1 - t, v1)):
        parts.append((box(u0 + t, u1 - t, a, b, floor, H), "jst"))
    vc = (v0 + v1) / 2
    for pu, pv in pins:
        parts.append((box(pu - 0.15, pu + 0.15, vc - 0.12, vc + 0.12, floor, H - 0.9), "gold"))
        parts.append((box(pu - 0.15, pu + 0.15, min(pv, edge), max(pv, edge), 0, 0.15), "tin"))
    for tu, tv, tw, th in tabs:
        su = np.sign(tu)
        parts.append((box(su * 2.6, su * 3.0, v0 + 0.3, v1 - 0.3, 0.0, H * 0.7), "tin"))
        parts.append((box(tu - tw / 2, tu + tw / 2, tv - th / 2, tv + th / 2, 0, 0.15), "tin"))
    return parts


# ------------------------------------------------------------------ dark-box feedthroughs (axis along +w = into the box)
def bnc_bulkhead(wall):
    """Amphenol RF 31-220N-RFX BNC jack-jack bulkhead (drawing B7471B1-50): Ø15.5 flange on the inside face,
    1/2-28 UNEF thread through the wall, lock washer and nut outside; 32.5 overall, 20.0 from flange to the outer end."""
    out_end = -18.4
    inside = [(0, 7.75), (1.6, 7.75), (1.6, 5.75), (4.5, 5.75), (4.5, 4.8), (12.2, 4.8), (12.5, 4.5)]
    outside = [(out_end, 4.5), (out_end + 0.3, 4.8), (-11.0, 4.8), (-11.0, 5.75), (-9.0, 5.75)] \
        + thread(-9.0, 0.0, 12.7, 0.907)
    parts = [(lathe(outside + inside), "nickel"),
             (hexagon(-wall - 3.2, -wall - 0.6, 14.3), "nickel"),
             (cyl(-wall - 0.6, -wall, 14.6), "nickel")]
    for end, s in ((12.5, 1), (out_end, -1)):
        parts.append((cyl(end - s * 2.0, end + s * 0.01, 6.6), "delrin"))
        parts.append((cyl(end - s * 1.9, end + s * 0.02, 1.4), "gold"))
        for side in (-1, 1):                                       # bayonet studs
            st = trimesh.creation.cylinder(radius=0.75, height=1.2, sections=16)
            st.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
            st.apply_translation([0, side * (4.8 + 0.5), end - s * 3.2])
            parts.append((st, "nickel"))
    return parts


def bnc_sma_adapter(w0):
    """RF Solutions ADP-SMAF-BNCM, BNC plug to SMA jack: 29.5 overall; BNC coupling Ø14/Ø15 knurl over 18.5,
    Ø12 × 4, 8 mm hex × 3, 1/4-36 SMA jack. w0 is the BNC face."""
    a = w0
    prof = [(a, 7.0), (a + 7.0, 7.0), (a + 7.0, 7.0), (a + 11.0, 7.0), (a + 14.5, 7.0), (a + 14.5, 6.0), (a + 18.5, 6.0)]
    parts = [(lathe(prof), "nickel"),
             (knurl(a + 7.0, a + 11.0, 15.0), "nickel"),
             (hexagon(a + 18.5, a + 21.5, 8.0), "gold"),
             (lathe([(a + 21.5, 3.0), (a + 24.0, 3.0)] + thread(a + 24.0, a + 29.5, 6.35, 0.706) + [(a + 29.5, 3.0)]), "gold"),
             (cyl(a + 29.45, a + 29.51, 4.2), "ptfe"),
             (cyl(a + 29.46, a + 29.52, 1.0), "gold")]
    return parts


def m8_receptacle(wall, washer=True):
    """NorComp 855-004-103R00Y M8 4-pin rear-mount receptacle: Ø13.4 × 1.5 flange inside, M9 × 1 thread through the
    wall with washer and nut outside, M8 × 1 coupling thread, 14.0 from the flange to the face, solder cups to 6.8."""
    prof = [(-14.0, 3.6), (-13.7, 4.0)] + thread(-13.7, -8.5, 8.0, 1.0) + [(-8.5, 4.5)] + thread(-8.5, 0.0, 9.0, 1.0) \
        + [(0.0, 6.7), (1.5, 6.7), (1.5, 4.3), (2.5, 4.3)]
    parts = [(lathe(prof), "nickel"),
             (hexagon(-wall - 3.3, -wall - 0.8, 11.0), "nickel"),
             (cyl(-14.02, -13.0, 5.8), "connector"),
             (cyl(2.5, 4.0, 6.0), "connector")]
    if washer:
        parts.append((cyl(-wall - 0.8, -wall, 13.0), "nickel"))
    for k in range(4):
        ang = np.pi / 4 + k * np.pi / 2
        u, v = 1.25 * np.cos(ang), 1.25 * np.sin(ang)
        parts.append((cyl(-14.6, -13.5, 0.8, u, v, 12), "gold"))
        parts.append((cyl(4.0, 6.8, 1.0, u, v, 12), "gold"))
    return parts


# ------------------------------------------------------------------ fasteners (ISO standard dimensions)
# Local frame: w = 0 at the underside of the head (or the face a part is pressed in from), +w into the work.
SCREW = {   # thread d, pitch; ISO 7045 pan head dk, k, recess slot length / width; ISO 4762 socket dk, k, s, t
    "M2": dict(d=2.0, pitch=0.4, pan_dk=4.0, pan_k=1.6, rec_l=2.0, rec_w=0.45, sock_dk=3.8, sock_k=2.0, s=1.5, t=1.0),
    "M4": dict(d=4.0, pitch=0.7, sock_dk=7.0, sock_k=4.0, s=3.0, t=2.0),
    "M3": dict(d=3.0, pitch=0.5, pan_dk=5.6, pan_k=2.4, rec_l=3.0, rec_w=0.6, sock_dk=5.5, sock_k=3.0, s=2.5, t=1.3),
}


def _shank(d, pitch, length):
    """Threaded shank from the head to a chamfered tip (rings, not a helix: indistinguishable at this scale)."""
    tip = 0.6 * pitch
    prof = [(0.0, d / 2 - 0.32 * pitch)] + thread(0.0, length - tip, d, pitch) + [(length, d / 2 - 0.32 * pitch - tip)]
    return lathe(prof, 32)


def pan_head_screw(size, length):
    """ISO 7045 pan head with a cross recess."""
    s = SCREW[size]
    dk, k = s["pan_dk"], s["pan_k"]
    r = dk / 2
    head = lathe([(0.0, r), (-0.45 * k, r), (-0.72 * k, 0.95 * r), (-0.9 * k, 0.8 * r), (-k, 0.45 * r), (-k, 0.0)], 48)
    for a in (0, 90):
        slot = box(-s["rec_l"] / 2, s["rec_l"] / 2, -s["rec_w"] / 2, s["rec_w"] / 2, -k - 0.1, -0.45 * k)
        slot.apply_transform(trimesh.transformations.rotation_matrix(np.radians(a), [0, 0, 1]))
        head = head.difference(slot)
    cone = trimesh.creation.cone(radius=s["rec_l"] * 0.32, height=0.5 * k, sections=4)
    cone.apply_transform(trimesh.transformations.rotation_matrix(np.pi, [1, 0, 0]))
    cone.apply_translation([0, 0, -k - 0.01])
    head = head.difference(cone)
    return [(head, "steel"), (_shank(s["d"], s["pitch"], length), "steel")]


def socket_head_screw(size, length):
    """ISO 4762 socket head cap screw: knurled head, chamfered top, hex socket."""
    s = SCREW[size]
    dk, k = s["sock_dk"], s["sock_k"]
    c = 0.08 * dk                                  # top chamfer
    head = knurl(-k + c, 0.0, dk, teeth=int(round(7 * dk)), depth=0.025 * dk)
    head = head.union(lathe([(-k + c + 0.01, dk / 2 - 0.025 * dk), (-k, dk / 2 - c), (-k, 0.0)], 48))
    head = head.difference(hexagon(-k - 0.2, -k + s["t"], s["s"]))
    return [(head, "black_steel"), (_shank(s["d"], s["pitch"], length), "black_steel")]


def heat_set_insert(length=4.0, od=4.0, bore=2.6):
    """Brass heat-set insert: two knurled bands either side of a groove, threaded bore."""
    body = knurl(0.0, 0.42 * length, od, teeth=24, depth=0.18)
    body = body.union(cyl(0.42 * length - 0.01, 0.58 * length + 0.01, od - 0.6))
    body = body.union(knurl(0.58 * length, length, od, teeth=24, depth=0.18))
    body = body.difference(cyl(-0.1, length + 0.1, bore))
    return [(body, "gold")]


def hex_standoff(length, af=4.0, bore=1.6):
    """Female-female hex standoff."""
    body = hexagon(0.0, length, af)
    body = body.difference(cyl(-0.1, length + 0.1, bore))
    return [(body, "gold")]


def fastener(kind, size, length):
    return {"pan": lambda: pan_head_screw(size, length), "socket": lambda: socket_head_screw(size, length),
            "insert": lambda: heat_set_insert(length), "standoff": lambda: hex_standoff(length)}[kind]()
