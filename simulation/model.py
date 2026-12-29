"""SPICE model of the SiPM module + bench breakout + LED pulser, as built in kicad/.

Runs ngspice (Homebrew, batch mode). Every number is either from a datasheet, measured from the KiCad boards,
or listed in ASSUMPTIONS below with the range we sweep. See simulation/README.md for results.
"""
import math
import subprocess
import tempfile
from pathlib import Path

import numpy as np

# ---------------------------------------------------------------- SiPM: onsemi MicroFJ-60035-TSV datasheet (Rev. 7)
N_CELLS = 22292          # "No. of Microcells", 60035
TAU_REC = 50e-9          # "Microcell Recharge Time Constant" = Rq * Ccell
C_ANODE = 4140e-12       # "Capacitance (anode output)", complete TSV package
C_FAST = 160e-12         # "Capacitance (fast output)"
GAIN = {2.5: 2.9e6, 6.0: 6.3e6}   # "Gain (anode-cathode)" at the two datasheet overvoltages
VBR = 24.5               # breakdown, datasheet 24.2-24.7 V
E = 1.602176634e-19

# Microcell capacitance from the gain slope: Ccell = e * dG/dV. The datasheet gains do not extrapolate through 0 at
# OV = 0, so Q = Ccell * (OV + OV_OFS). Both datasheet gains are reproduced exactly.
C_CELL = E * (GAIN[6.0] - GAIN[2.5]) / (6.0 - 2.5)          # 155.6 fF
OV_OFS = GAIN[2.5] * E / C_CELL - 2.5                        # 0.486 V
C_F = C_FAST / N_CELLS                                       # fast-output coupling per cell, 7.18 fF

ASSUMPTIONS = {
    # how C_CELL splits between diode (Cd) and quench-resistor (Cq) capacitance: not published, Cq/Cd ~ 0.1 typical
    "Cq_over_Cd": 0.10,
    # avalanche discharge resistance per cell (sets the ~100-200 ps avalanche edge); literature 0.5-2 kohm
    "Rd_cell": 1e3,
    # Samtec TFM/SFMC mated pin, signal + adjacent ground return loop, 6 mm tall at 1.27 mm pitch: ~3 nH estimate
    # from two-wire loop inductance (not a Samtec figure); swept 1-6 nH
    "L_conn": 3e-9,
    "C_conn": 0.3e-12,
    # chip capacitor ESL (+ via to plane) and the bias filter's ground vias
    "ESL_0603": 0.6e-9, "ESL_0805": 0.8e-9, "ESL_1206": 1.0e-9, "L_via": 0.4e-9,
    # PCB: FR4 eps_r, 2-layer 1.6 mm, signal traces referenced to the other layer's plane
    "eps_r": 4.4, "h_mm": 1.6,
    # scope: DHO924S 250 MHz, modelled as a 2-pole Bessel-like low-pass at the 50 ohm feed-through
    "scope_bw": 250e6,
}
A = ASSUMPTIONS
C_DQ = C_CELL - C_F                      # Cd + Cq
C_D = C_DQ / (1 + A["Cq_over_Cd"])
C_Q = C_DQ - C_D
R_Q = TAU_REC / C_CELL                   # 321 kohm
# grid capacitance anode-cathode so the low-frequency anode capacitance equals the datasheet 4140 pF
C_G = C_ANODE - N_CELLS * (C_D + C_F)

# ---------------------------------------------------------------- CsI(Tl) light (literature, room temperature)
CSI = {"tau1": 0.68e-6, "f1": 0.64, "tau2": 3.34e-6, "rise": 20e-9}
# photoelectrons per keV: 54 ph/keV x ~0.35 light collection (6 mm SiPM on 10 mm face, white wrap) x ~0.2-0.3 PDE.
# ESTIMATE only (a Geant4 light-collection model or bench data will replace it). Linearity results scale with it, so we sweep it.
PE_PER_KEV = 5.0


def microstrip(w_mm, h_mm=None, er=None):
    """Hammerstad-Jensen microstrip Z0 (ohm) and delay per mm (s)."""
    h, er = h_mm or A["h_mm"], er or A["eps_r"]
    u = w_mm / h
    if u <= 1:
        ee = (er + 1) / 2 + (er - 1) / 2 * ((1 + 12 / u) ** -0.5 + 0.04 * (1 - u) ** 2)
        z0 = 60 / math.sqrt(ee) * math.log(8 / u + u / 4)
    else:
        ee = (er + 1) / 2 + (er - 1) / 2 * (1 + 12 / u) ** -0.5
        z0 = 120 * math.pi / math.sqrt(ee) / (u + 1.393 + 0.667 * math.log(u + 1.444))
    return z0, math.sqrt(ee) / 299792458e3


def tline(name, a, b, w_mm, len_mm, lumped=False):
    """Trace from node a to b, ground-referenced: an n-section L-C ladder with the microstrip's Z0 and delay
    (5 sections: valid to ~n/(pi*TD) > 10 GHz for these <=20 mm traces; ngspice's lossless T element went singular
    here). lumped=True: one pi section (enough for microsecond-scale gamma pulses, much faster to run)."""
    z0, tpd = microstrip(w_mm)
    td = tpd * len_mm
    n = 1 if lumped else 5
    L, C = z0 * td / n, td / z0 / n
    nodes = [a] + [f"{name}_{i}" for i in range(1, n)] + [b]
    s = f"C{name}_0 {a} 0 {C/2:.4g}\n"
    for i in range(n):
        s += f"L{name}_{i} {nodes[i]} {nodes[i+1]} {L:.4g}\n"
        s += f"C{name}_{i+1} {nodes[i+1]} 0 {(C/2 if i == n - 1 else C):.4g}\n"
    return s


# Routing measured from the KiCad boards (simulation/README.md lists how): length mm, width mm
ROUTE = {
    # module (26x26 mm, 2-layer 1.6 mm)
    "fast_mod_top": (2.4, 0.3), "fast_mod_bot": (18.2, 0.3),
    "anode_to_C4": (4.9, 0.3), "std_mod": (1.5, 0.3),
    "K_to_C3": (5.5, 0.3), "C3_to_C2": (2.4, 0.3), "C2_to_R2": (1.9, 0.3),
    # breakout (41x36 mm): header to jack, and the branch from the jack to the unfitted termination (an open stub)
    "fast_brk": (11.8, 0.8), "std_brk": (14.0, 0.8), "fast_stub": (5.1, 0.8), "std_stub": (5.6, 0.8),
    # LED board
    "led_sig": (11.0, 0.6), "led_a": (7.7, 0.4),
}


def sipm_netlist(fired=1, ov=2.5, aggregate_rate=None, t_fire=10e-9, c_fast=C_FAST):
    """SiPM between nodes K (cathode), A (anode), FO (fast output).
    fired: cells fired together at t_fire by a switched discharge (single photoelectrons / LED flashes).
    aggregate_rate: ngspice expression for photoelectron rate (1/s) vs time; adds a mean-field avalanche current
    source across the whole array (for CsI pulses with thousands of p.e.). Charge per p.e. = Ccell*(V_diode-Vbr_eff),
    so it falls automatically if the bias droops or the anode rises."""
    vbr_eff = VBR - OV_OFS
    nf, npas = fired, N_CELLS - fired
    C_F = c_fast / N_CELLS       # per-cell fast coupling; the rest of C_CELL is Cd+Cq, so the gain is unchanged
    C_D = (C_CELL - C_F) / (1 + A["Cq_over_Cd"]); C_Q = C_CELL - C_F - C_D
    C_G = C_ANODE - N_CELLS * (C_D + C_F)
    s = f"* SiPM MicroFJ-60035-TSV: {N_CELLS} cells, Ccell={C_CELL*1e15:.1f}f Rq={R_Q/1e3:.0f}k\n"
    s += f"CG K A {C_G:.4g}\n"
    for tag, n in (("p", npas), ("f", nf)):
        if n <= 0:
            continue
        s += (f"CD{tag} K n{tag} {C_D*n:.5g}\nRQ{tag} n{tag} A {R_Q/n:.5g}\nCQ{tag} n{tag} A {C_Q*n:.5g}\n"
              f"CF{tag} n{tag} FO {C_F*n:.5g}\n")
    if nf > 0:
        # avalanche: K -[Vbr_eff]- x -[Rd]- y -[switch]- nf ; discharges the fired cells' diode to Vbr_eff
        s += (f"VBRf K xav DC {vbr_eff}\nRDf xav yav {A['Rd_cell']/nf:.5g}\nSAV yav nf ctl 0 swav\n"
              f"VCTL ctl 0 PULSE(0 1 {t_fire} 10p 10p 2n 1)\n.model swav SW(Ron=1m Roff=1e13 Vt=0.5 Vh=0.1)\n")
    if aggregate_rate:
        s += f"BAV K np I = ({aggregate_rate}) * {C_CELL:.5g} * max(V(K,np) - {vbr_eff}, 0)\n"
    return s


def module_and_breakout(ideal=False, L_conn=None, lumped=False, C2=1e-6, scope_bw=True, C3=1e-9):
    """Bias filter, sense, outputs, connector, breakout, 50 ohm scope inputs. Nodes: BIAS (supply), K, A, FO,
    STD_SCOPE, FAST_SCOPE (at the 50 ohm feed-through), STD_BW, FAST_BW (after the scope's bandwidth)."""
    Lc = A["L_conn"] if L_conn is None else L_conn
    s = ""
    if ideal:
        # datasheet-style reference: cathode hard AC-grounded, both outputs straight into 50 ohm
        s += "RBIAS BIAS K 10\nCK K 0 10u\nRA A 0 1k\nC4 A STD_SCOPE 1u\nRSTD STD_SCOPE 0 50\nRFST FO FAST_SCOPE 1m\nRFAST FAST_SCOPE 0 50\n"
    else:
        tl = lambda n, a, b, r: tline(n, a, b, ROUTE[r][1], ROUTE[r][0], lumped)
        s += ("* bias filter on module\nR1 BIAS N1 1k\nC1 N1 c1x 1u\nLC1 c1x 0 {l1}\n"
              "R2 N1 KR2 470\n").format(l1=A["ESL_1206"] + A["L_via"])
        s += tl("kr2", "KR2", "KC2", "C2_to_R2")
        s += f"C2 KC2 c2x {C2}\nLC2 c2x 0 {A['ESL_0805'] + A['L_via']}\n"
        s += tl("kc2", "KC2", "KC3", "C3_to_C2")
        s += f"C3 KC3 c3x {C3}\nRC3 c3x c3y 0.05\nLC3 c3y 0 {A['ESL_0603'] + A['L_via']}\n"
        s += tl("kc3", "KC3", "K", "K_to_C3")
        s += "* anode: DC return R3 (sense), filter to ADS1115, AC coupling C4\n"
        s += tl("an", "A", "AC4", "anode_to_C4")
        s += "R3 AC4 0 1k\nR7 AC4 VSENSE 10k\nC5 VSENSE 0 100n\n"
        s += f"C4 AC4 c4x 1u\nLC4 c4x STDM {A['ESL_0805']}\n"
        s += tl("sm", "STDM", "STDJ", "std_mod")
        s += tl("fm1", "FO", "FV", "fast_mod_top") + f"LVIA FV FV2 {A['L_via']}\n" + tl("fm2", "FV2", "FASTJ", "fast_mod_bot")
        for sig in ("STD", "FAST"):
            s += (f"* Samtec SFMC/TFM mated pin ({sig})\nCJ{sig}a {sig}J 0 {A['C_conn']/2}\nLJ{sig} {sig}J {sig}B {Lc}\n"
                  f"CJ{sig}b {sig}B 0 {A['C_conn']/2}\n")
        s += tl("sb", "STDB", "STD_SMA", "std_brk") + tl("fb", "FASTB", "FAST_SMA", "fast_brk")
        s += tl("ss", "STD_SMA", "STD_OPEN", "std_stub") + tl("fs", "FAST_SMA", "FAST_OPEN", "fast_stub")
        s += ("CSMA1 STD_SMA 0 0.3p\nCSMA2 FAST_SMA 0 0.3p\n"
              "* coax to scope: matched, so modelled as a direct 50 ohm feed-through termination\n"
              "RSL STD_SMA STD_SCOPE 1m\nRSTD STD_SCOPE 0 50\nRFL FAST_SMA FAST_SCOPE 1m\nRFAST FAST_SCOPE 0 50\n")
    if scope_bw:
        # 2nd-order Bessel low-pass, f-3dB = scope_bw: H = 1/(s^2/(3w0^2) + s/w0 + 1), buffered series RLC
        w0 = 2 * math.pi * A["scope_bw"] / 1.3617
        R = 50.0; C = 1 / (w0 * R); L = 1 / (3 * w0 ** 2 * C)
        for sig in ("STD", "FAST"):
            s += (f"E{sig}bw {sig}_e 0 {sig}_SCOPE 0 1\nR{sig}bw {sig}_e {sig}_m {R}\nL{sig}bw {sig}_m {sig}_BW {L:.4g}\n"
                  f"C{sig}bw {sig}_BW 0 {C:.4g}\n")
    return s


def run(netlist, analysis, vectors, title="sim"):
    """Run ngspice in batch, return dict of numpy arrays (first key is the sweep variable). Raises if ngspice reports
    an error or a transient stops before its end time."""
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "out.txt"
        deck = (f"* {title}\n{netlist}\n.options reltol=1e-4 method=gear\n.control\nset wr_singlescale\nset wr_vecnames\n"
                f"{analysis}\nwrdata {out} {' '.join(vectors)}\n.endc\n.end\n")
        (Path(d) / "deck.cir").write_text(deck)
        r = subprocess.run(["ngspice", "-b", str(Path(d) / "deck.cir")], capture_output=True, text=True, timeout=1800)
        if r.returncode or not out.exists():
            raise RuntimeError(f"ngspice failed for {title}:\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}")
        lines = out.read_text().split("\n")
        names = lines[0].split()
        data = np.loadtxt(lines[1:])
        if not np.isfinite(data).all():
            raise RuntimeError(f"{title}: non-finite values in the results")
        a = analysis.split()
        if a[0] == "ac" and data[-1, 0] < 0.999 * float(a[4]):
            raise RuntimeError(f"{title}: AC sweep stopped at {data[-1, 0]:.3g} Hz of {a[4]} Hz")
        if a[0] == "tran":
            unit = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3}
            stop = float(a[2][:-1]) * unit[a[2][-1]] if a[2][-1] in unit else float(a[2])
            if data[-1, 0] < 0.999 * stop:
                raise RuntimeError(f"{title}: transient stopped at {data[-1, 0]:.3g} s of {stop:.3g} s\n{r.stdout[-1500:]}")
        return {n: data[:, i] for i, n in enumerate(names)}


def fwhm(t, y):
    y = np.abs(y)
    i = int(np.argmax(y)); h = y[i] / 2
    l = i
    while l > 0 and y[l] > h:
        l -= 1
    r = i
    while r < len(y) - 1 and y[r] > h:
        r += 1
    tl_ = np.interp(h, [y[l], y[l + 1]], [t[l], t[l + 1]])
    tr_ = np.interp(h, [y[r], y[r - 1]], [t[r], t[r - 1]])
    return tr_ - tl_


def rise_10_90(t, y):
    y = np.abs(y); i = int(np.argmax(y)); p = y[i]
    t10 = np.interp(0.1 * p, y[:i + 1], t[:i + 1]); t90 = np.interp(0.9 * p, y[:i + 1], t[:i + 1])
    return t90 - t10
