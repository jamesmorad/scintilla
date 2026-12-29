"""Circuit simulation studies. `uv run python simulation/run.py [study ...]` -> simulation/out/*.png + simulation/out/results.json.
Studies: calib, evb, interconnect, gamma, bias, fault, fault_cable, led. Default: all."""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import model as m

OUT = Path(__file__).parent / "out"
OUT.mkdir(exist_ok=True)
RES_FILE = OUT / "results.json"
RES = json.loads(RES_FILE.read_text()) if RES_FILE.exists() else {}
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]   # categorical slots 1-5, fixed order
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
# The datasheet's 160 pF is validated by `evb` (onsemi's SMA board circuit reproduces the 3.0 ns FWHM). 72 pF was an
# earlier fit made before that was understood; kept only as a low-capacitance sensitivity case.
C_FAST_ALT = 72e-12
CALS = {"datasheet C_fast 160 pF": m.C_FAST, "sensitivity: C_fast 72 pF": C_FAST_ALT}


def style(ax, xlabel, ylabel, title=None):
    ax.set_xlabel(xlabel, color=INK2); ax.set_ylabel(ylabel, color=INK2)
    if title:
        ax.set_title(title, color=INK, fontsize=11, loc="left")
    ax.grid(True, color=GRID, lw=0.8); ax.set_axisbelow(True)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    for sp in ("left", "bottom"):
        ax.spines[sp].set_color("#bbbbbb")
    ax.tick_params(colors=INK2)


def save(fig, name):
    fig.tight_layout(); fig.savefig(OUT / name, dpi=140, facecolor="white"); plt.close(fig)


def bias_src(ov):
    return f"VB BIAS 0 DC {m.VBR + ov}\n"


def baseline(t, y, t0=9e-9):
    return y - y[t < t0].mean()


def pulse_metrics(t, y):
    i = int(np.argmax(y)); pk = y[i]
    after = y[i:]
    return {"peak_uV": pk * 1e6, "fwhm_ns": m.fwhm(t, y) * 1e9, "rise_ps": m.rise_10_90(t, y) * 1e12,
            "undershoot_pct": -after.min() / pk * 100}


# ------------------------------------------------------------------------------------------------ calib
def calib():
    """Ideal readout (cathode hard-grounded, outputs straight into 50 ohm), 1 p.e., OV 2.5 V."""
    r = {}
    for name, cf in CALS.items():
        net = bias_src(2.5) + m.sipm_netlist(fired=1, c_fast=cf) + m.module_and_breakout(ideal=True, scope_bw=False)
        d = m.run(net, "tran 2p 1500n 0 5p", ["v(FAST_SCOPE)", "v(STD_SCOPE)"], "calib")
        t = d["time"]
        f = baseline(t, d["v(FAST_SCOPE)"]); s = baseline(t, d["v(STD_SCOPE)"])
        q = np.trapezoid(s, t) / 50
        r[name] = {"fast": pulse_metrics(t, f), "std_peak_uV": s.max() * 1e6, "std_fwhm_ns": m.fwhm(t, s) * 1e9,
                   "std_charge_fC": q * 1e15, "expected_charge_fC": m.C_CELL * (2.5 + m.OV_OFS) * 1e15}
    RES["calib"] = r
    print(json.dumps(r, indent=1))


# ------------------------------------------------------------------------------------------------ evb
def evb():
    """Reproduce the datasheet's FAST FWHM measurement: onsemi MicroFJ-SMA-60035 board (AND9808 Fig. 2): Sout across
    R1 = 10 ohm; Fout through L1 RFXF9503 (1:1, 3 MHz-3 GHz) wired as a 1:4 autotransformer (winding F->GND, second
    winding in series F->SMA), so the SiPM fast output sees 50/4 = 12.5 ohm and the SMA gets 2x the voltage."""
    Lm = 50 / (2 * np.pi * 3e6)
    r = {}
    for k in (0.95, 0.98, 0.99, 0.995):
        net = (f"VB BIAS 0 DC {m.VBR + 2.5}\nRB BIAS K 1\nCK K 0 10u\n" + m.sipm_netlist(fired=1) +
               f"RA A 0 10\nLP FO 0 {Lm}\nLS FOUT FO {Lm}\nKX LP LS {k}\nRSC FOUT 0 50\n")
        d = m.run(net, "tran 1p 200n 0 2p", ["v(FOUT)"], "evb"); t = d["time"]; y = baseline(t, d["v(FOUT)"])
        r[f"coupling {k}"] = {"fwhm_ns": m.fwhm(t, y) * 1e9, "peak_uV": y.max() * 1e6}
    RES["evb"] = r
    print(json.dumps(r, indent=1))


# ------------------------------------------------------------------------------------------------ interconnect
def one_pe(ideal, cf, ov=2.5, L_conn=None, fired=1, bw=True, tstop="400n"):
    net = bias_src(ov) + m.sipm_netlist(fired=fired, c_fast=cf) + m.module_and_breakout(ideal=ideal, L_conn=L_conn)
    tag = "_BW" if bw else "_SCOPE"
    d = m.run(net, f"tran 2p {tstop} 0 5p", [f"v(FAST{tag})", f"v(STD{tag})"], "1pe")
    t = d["time"]
    return t, baseline(t, d[f"v(FAST{tag})"]), baseline(t, d[f"v(STD{tag})"])


def interconnect():
    r = {}
    fig, axs = plt.subplots(1, 2, figsize=(11, 4))
    for (name, cf), ls in zip(CALS.items(), ("-", "--")):
        rr = {}
        for k, (ideal, lc) in enumerate(((True, None), (False, 0.0), (False, 1e-9), (False, 3e-9), (False, 6e-9))):
            label = "ideal (SiPM straight into 50 ohm)" if ideal else f"module+Samtec+breakout, L_conn {lc*1e9:.0f} nH"
            for bw in (False, True):
                t, f, s = one_pe(ideal, cf, L_conn=lc, bw=bw)
                key = label + (" | scope 250 MHz" if bw else " | at 50 ohm")
                rr[key] = {"fast": pulse_metrics(t, f), "std": pulse_metrics(t, s)}
                if bw and k in (0, 3, 4):
                    c = SERIES[(0, None, None, 1, 2)[k]]
                    axs[0].plot((t - 10e-9) * 1e9, f * 1e6, ls, color=c, lw=1.6,
                                label=f"{label.split(',')[0] if ideal else 'boards, L_conn ' + f'{lc*1e9:.0f} nH'} ({name.split(' (')[0]})")
                    axs[1].plot((t - 10e-9) * 1e9, s * 1e6, ls, color=c, lw=1.6)
        r[name] = rr
    style(axs[0], "time after avalanche (ns)", "FAST at scope (uV, 250 MHz)", "FAST, 1 p.e., OV 2.5 V")
    axs[0].set_xlim(-2, 25)
    style(axs[1], "time after avalanche (ns)", "STD at scope (uV, 250 MHz)", "STD, 1 p.e., OV 2.5 V")
    axs[1].set_xlim(-20, 380)
    axs[0].legend(fontsize=7, frameon=False)
    save(fig, "interconnect_1pe.png")
    # high-bandwidth view: what the interconnect does to the edge, no scope filter
    fig, ax = plt.subplots(figsize=(6.5, 4))
    for k, (ideal, lc) in enumerate(((True, None), (False, 1e-9), (False, 3e-9), (False, 6e-9))):
        t, f, s = one_pe(ideal, m.C_FAST, L_conn=lc, bw=False, tstop="40n")
        ax.plot((t - 10e-9) * 1e9, f * 1e6, color=SERIES[k], lw=1.6,
                label="ideal" if ideal else f"boards, L_conn {lc*1e9:.0f} nH")
    style(ax, "time after avalanche (ns)", "FAST at 50 ohm (uV), no scope filter", "FAST edge detail (datasheet 160 pF)")
    ax.set_xlim(-0.5, 6); ax.legend(fontsize=8, frameon=False)
    save(fig, "interconnect_fast_edge.png")
    RES["interconnect"] = r
    for name, rr in r.items():
        print(name)
        for k, v in rr.items():
            print(f"  {k:72s} FAST pk {v['fast']['peak_uV']:6.1f} uV fwhm {v['fast']['fwhm_ns']:5.2f} rise {v['fast']['rise_ps']:5.0f}ps "
                  f"under {v['fast']['undershoot_pct']:4.1f}% | STD pk {v['std']['peak_uV']:5.1f} fwhm {v['std']['fwhm_ns']:6.1f}")


# ------------------------------------------------------------------------------------------------ gamma
def csi_norm():
    """Integral of the pulse shape with its rise factor, so that npe is the number of photoelectrons in the pulse."""
    c = m.CSI
    return c["f1"] * c["tau1"] / (c["tau1"] + c["rise"]) + (1 - c["f1"]) * c["tau2"] / (c["tau2"] + c["rise"])


def csi_rate(npe, t0=1e-6):
    c = m.CSI
    a1, a2 = c["f1"] / c["tau1"], (1 - c["f1"]) / c["tau2"]
    return (f"{npe / csi_norm()}*({a1}*exp(-(time-{t0})/{c['tau1']})+{a2}*exp(-(time-{t0})/{c['tau2']}))"
            f"*(1-exp(-(time-{t0})/{c['rise']}))*u(time-{t0})")


def csi_rate_np(t, npe, t0=1e-6):
    c = m.CSI; x = np.clip(t - t0, 0, None)
    return npe / csi_norm() * (c["f1"] / c["tau1"] * np.exp(-x / c["tau1"]) + (1 - c["f1"]) / c["tau2"] * np.exp(-x / c["tau2"])) \
        * (1 - np.exp(-x / c["rise"])) * (t > t0)


def gamma_run(npe, ov, C2=100e-9):
    net = bias_src(ov) + m.sipm_netlist(fired=0, aggregate_rate=csi_rate(npe)) + \
        m.module_and_breakout(lumped=True, C2=C2, scope_bw=False)
    d = m.run(net, "tran 2n 30u 0 5n", ["v(STD_SCOPE)", "v(K)", "v(A)", "v(VSENSE)"], f"gamma {npe}")
    t = d["time"]
    tt = np.linspace(0, 30e-6, 300001)
    q_ideal = np.trapezoid(csi_rate_np(tt, npe), tt) * m.C_CELL * (ov + m.OV_OFS)
    q_out = np.trapezoid(d["v(STD_SCOPE)"], t) / 50
    return t, d, q_out, q_ideal


def gamma():
    r = {}
    npes = [100, 1000, 3000, 6000, 10000, 20000]
    fig, ax = plt.subplots(figsize=(6.5, 4.2))
    k = 0
    for ov in (2.5, 6.0):
        for C2 in (100e-9, 1e-6):
            rows = []
            for npe in npes:
                t, d, qo, qi = gamma_run(npe, ov, C2)
                v0K = d["v(K)"][t < 0.9e-6].mean()
                rows.append({"npe": npe, "q_out_pC": qo * 1e12, "q_ideal_pC": qi * 1e12, "ratio": qo / qi,
                             "anode_peak_mV": (d["v(A)"].max() - d["v(A)"][t < 0.9e-6].mean()) * 1e3,
                             "cathode_droop_mV": (v0K - d["v(K)"].min()) * 1e3,
                             "std_peak_mV": d["v(STD_SCOPE)"].max() * 1e3})
            r0 = rows[0]["ratio"]
            for row in rows:
                row["linearity_pct"] = (row["ratio"] / r0 - 1) * 100
            key = f"OV {ov} V, C2 {C2*1e9:.0f} nF"
            r[key] = rows
            # OV 2.5 and 6 V coincide (both effects scale with OV), so draw OV 6 dashed over OV 2.5 solid
            ax.plot([x["npe"] for x in rows], [x["linearity_pct"] for x in rows], "-" if ov == 2.5 else "--",
                    marker="o" if ov == 2.5 else None, color=SERIES[0 if C2 < 5e-7 else 1], lw=1.8, ms=5,
                    label=key + (" (on top of 2.5 V)" if ov == 6.0 else ""))
            k += 1
            print(key)
            for row in rows:
                print("   " + "  ".join(f"{a} {b:.4g}" for a, b in row.items()))
    for kev in (662, 1461):
        x = kev * m.PE_PER_KEV
        ax.axvline(x, color="#bbbbbb", lw=1, ls=":")
        ax.text(x * 1.04, -6.9, f"{kev} keV\n~{x:.0f} p.e.\n(estimate)", color=INK2, fontsize=7)
    ax.set_xscale("log")
    style(ax, "photoelectrons per CsI(Tl) pulse", "charge deviation from linear (%)",
          "STD charge linearity vs pulse size (mean-field model)")
    ax.legend(fontsize=8, frameon=False)
    save(fig, "gamma_linearity.png")
    # waveform at 662 keV estimate
    fig, axs = plt.subplots(1, 2, figsize=(11, 4))
    npe = int(662 * m.PE_PER_KEV)
    for k, ov in enumerate((2.5, 6.0)):
        t, d, qo, qi = gamma_run(npe, ov)
        axs[0].plot((t - 1e-6) * 1e6, d["v(STD_SCOPE)"] * 1e3, color=SERIES[k], lw=1.6, label=f"OV {ov} V")
        axs[1].plot((t - 1e-6) * 1e6, (d["v(K)"] - d["v(K)"][0]) * 1e3, color=SERIES[k], lw=1.6, label=f"cathode, OV {ov} V")
        axs[1].plot((t - 1e-6) * 1e6, (d["v(A)"] - d["v(A)"][0]) * 1e3, "--", color=SERIES[k], lw=1.6, label=f"anode, OV {ov} V")
    style(axs[0], "time (us)", "STD at scope 50 ohm (mV)", f"662 keV in CsI(Tl), ~{npe} p.e. (estimate)")
    style(axs[1], "time (us)", "change from rest (mV)", "what the SiPM sees: cathode droop, anode rise")
    for a in axs:
        a.set_xlim(-0.5, 15); a.legend(fontsize=8, frameon=False)
    save(fig, "gamma_662_waveforms.png")
    RES["gamma"] = r


# ------------------------------------------------------------------------------------------------ bias
def bias():
    r = {}
    fig, ax = plt.subplots(figsize=(6.5, 4.2))
    for k, C2 in enumerate((100e-9, 1e-6)):
        net = "VB BIAS 0 DC 27 AC 1\n" + m.sipm_netlist(fired=0) + m.module_and_breakout(C2=C2, scope_bw=False)
        d = m.run(net, "ac dec 40 10 1e9", ["vdb(STD_SCOPE)", "vdb(K)"], "bias ac")
        f = d["frequency"]
        ax.semilogx(f, d["vdb(STD_SCOPE)"], color=SERIES[k], lw=1.6, label=f"bias -> STD at scope, C2 {C2*1e9:.0f} nF")
        ax.semilogx(f, d["vdb(K)"], "--", color=SERIES[k], lw=1.6, label=f"bias -> cathode, C2 {C2*1e9:.0f} nF")
        pts = {}
        for fx in (100, 1e3, 1e4, 1e5, 1e6, 1e7, 1e8):
            pts[f"{fx:.0e} Hz"] = {"to_STD_dB": float(np.interp(np.log10(fx), np.log10(f), d["vdb(STD_SCOPE)"])),
                                   "to_K_dB": float(np.interp(np.log10(fx), np.log10(f), d["vdb(K)"]))}
        r[f"C2 {C2*1e9:.0f} nF"] = pts
    style(ax, "frequency (Hz)", "gain (dB)", "bias-supply ripple rejection")
    ax.legend(fontsize=8, frameon=False)
    save(fig, "bias_ripple.png")
    RES["bias"] = r
    print(json.dumps(r, indent=1))


# ------------------------------------------------------------------------------------------------ fault
def fault():
    """The SiPM shorts at 30 V. C2 dumps through the anode and C4 into the 50 ohm loads; no supply limit stops this."""
    r = {}
    for rs in (0.1, 1, 10):
        net = ("VB BIAS 0 DC 30\n" + m.sipm_netlist(fired=0) + m.module_and_breakout(lumped=True, scope_bw=False) +
               f"VT trg 0 PULSE(0 1 1u 10n 10n 1 2)\nBSH K A I = V(K,A)*V(trg)/{rs}\n")
        d = m.run(net, "tran 1n 200u 0 0.5n", ["v(STD_SCOPE)", "v(FAST_SCOPE)", "v(VSENSE)"], f"fault {rs}")
        t, s = d["time"], d["v(STD_SCOPE)"]
        f = baseline(t, d["v(FAST_SCOPE)"], 0.9e-6)
        r[f"short {rs} ohm"] = {"std_peak_V": float(np.abs(s).max()), "std_energy_uJ": float(np.trapezoid(s**2, t) / 50 * 1e6),
                                "fast_peak_V": float(np.abs(f).max()), "fast_energy_nJ": float(np.trapezoid(f**2, t) / 50 * 1e9)}
    RES["fault"] = r
    print(json.dumps(r, indent=1))


def fault_cable():
    """The same short with 1 m of coax to a 1 Mohm, 15 pF scope: STD terminated at the scope or on the breakout (R1)."""
    r = {}
    for where in ("scope", "breakout"):
        nets = m.module_and_breakout(scope_bw=False)
        for line in ("RSL STD_SMA STD_SCOPE 1m\n", "RSTD STD_SCOPE 0 50\n"):
            assert line in nets
            nets = nets.replace(line, "")
        nets += "TCO STD_SMA 0 STD_SCOPE 0 Z0=50 TD=5n\nCIN STD_SCOPE 0 15p\n"
        nets += "RIN STD_SCOPE 0 50\n" if where == "scope" else "RIN STD_SCOPE 0 1meg\nRSTD STD_OPEN 0 49.9\n"
        net = ("VB BIAS 0 DC 30\n" + m.sipm_netlist(fired=0) + nets +
               "VT trg 0 PULSE(0 1 1u 10n 10n 1 2)\nBSH K A I = V(K,A)*V(trg)/0.1\n")
        d = m.run(net, "tran 200p 100u 0.99u 200p", ["v(STD_OPEN)", "v(STD_SCOPE)", "v(FAST_SCOPE)"], f"fault, 50R at {where}")
        t, load, R = d["time"], d["v(STD_SCOPE)" if where == "scope" else "v(STD_OPEN)"], 50 if where == "scope" else 49.9
        f = d["v(FAST_SCOPE)"]
        r[f"50 ohm at the {where}"] = {
            "scope_peak_V": float(np.abs(d["v(STD_SCOPE)"]).max()), "load_peak_W": float((load**2).max() / R),
            "load_energy_uJ": float(np.trapezoid(load**2, t) / R * 1e6), "fast_peak_V": float(np.abs(f).max()),
            "fast_energy_nJ": float(np.trapezoid(f**2, t) / 50 * 1e9)}
    RES["fault_cable"] = r
    print(json.dumps(r, indent=1))


# ------------------------------------------------------------------------------------------------ led
LED = {  # generic InGaN 3 mm LED; fitted to Vf = 3.2 V at 20 mA (Bivar UV3TZ-405-15 typ), n and Rs assumed
    "n": 3.0, "rs": 5.0, "vf": 3.2, "if": 20e-3, "lead_L": 5e-9, "tau_rad": 5e-9}
LED["is"] = LED["if"] / np.exp((LED["vf"] - LED["if"] * LED["rs"]) / (LED["n"] * 0.025852))


def led_net(v_high, width=10e-9, edge=2.5e-9, cpk=0, cj=30e-12, cz=0, v_low=0.0):
    # generator: 50 ohm source; matched coax omitted (only a delay; reflections are absorbed by the 50 ohm source)
    s = (f"VG g0 0 PULSE({2*v_low} {2*v_high} 5n {edge} {edge} {width} 1)\nRG g0 SIG0 50\n"
         f"RT1 SIG0 0 100\nRT2 SIG0 0 100\n")
    s += m.tline("ls", "SIG0", "SIG", 0.6, 11.0)
    s += f"RS SIG LA 33\n"
    if cpk:
        s += f"CPK SIG LA {cpk}\n"
    s += m.tline("la", "LA", "LAP", 0.4, 7.7)
    s += f"LLEAD LAP LJ {LED['lead_L']}\n"
    s += (f"VIM LJ LJ2 0\nDLED LJ2 0 dled\nCJ LJ 0 {cj}\n"
          f".model dled D(IS={LED['is']:.4g} N={LED['n']} RS={LED['rs']})\n")
    if cz:
        s += f"DZ 0 LJ dz\n.model dz D(IS=1e-14 N=1 BV=6 CJO={cz} RS=2)\n"
    return s


def optical(t, i, tau):
    """Light output = junction (conduction) current convolved with the radiative lifetime."""
    dt = np.diff(t, prepend=t[0])
    out = np.zeros_like(i); acc = 0.0
    for k in range(1, len(t)):
        a = np.exp(-dt[k] / tau)
        acc = acc * a + i[k] * (1 - a)
        out[k] = acc
    return out


def led():
    r = {}
    tg = np.linspace(0, 80e-9, 8001)

    def go(**kw):
        d = m.run(led_net(**kw), "tran 5p 80n 0 20p", ["i(VIM)", "v(SIG0)"], "led")
        t = d["time"]; i = np.interp(tg, t, d["i(VIM)"]); v = np.interp(tg, t, d["v(SIG0)"])
        light = optical(tg, i, LED["tau_rad"])
        return i, v, light

    def metrics(i, light, width):
        q = np.trapezoid(i, tg)
        t_end = 5e-9 + 2.5e-9 + width
        tail = np.trapezoid(i[tg > t_end + 2e-9], tg[tg > t_end + 2e-9]) / q if q > 0 else 0
        return {"peak_mA": i.max() * 1e3, "charge_pC": q * 1e12, "current_fwhm_ns": m.fwhm(tg, i) * 1e9,
                "light_fwhm_ns": m.fwhm(tg, light) * 1e9, "tail_after_pulse_pct": tail * 100}

    fig, axs = plt.subplots(1, 3, figsize=(15, 4))
    rr = {}
    for k, cpk in enumerate((0, 22e-12, 47e-12, 100e-12)):
        i, v, light = go(v_high=5.0, cpk=cpk)
        rr[f"CPK {cpk*1e12:.0f} pF"] = metrics(i, light, 10e-9)
        axs[0].plot(tg * 1e9, i * 1e3, color=SERIES[k], lw=1.6, label=f"CPK {cpk*1e12:.0f} pF")
    r["cpk_sweep (5 V into 50R, 10 ns, Cj 30 pF)"] = rr
    rr = {}
    for k, (cj, cz, lab) in enumerate(((10e-12, 0, "Cj 10 pF"), (30e-12, 0, "Cj 30 pF"), (100e-12, 0, "Cj 100 pF"),
                                       (30e-12, 30e-12, "Cj 30 pF + Zener 30 pF (UV3TZ)"))):
        i, v, light = go(v_high=5.0, cj=cj, cz=cz)
        rr[lab] = metrics(i, light, 10e-9)
        axs[1].plot(tg * 1e9, i * 1e3, color=SERIES[k], lw=1.6, label=lab)
    r["capacitance_sweep (5 V, 10 ns, no CPK)"] = rr
    rr = {}
    for k, vh in enumerate((4.0, 5.0, 6.0, 8.0)):
        i, v, light = go(v_high=vh)
        rr[f"{vh} V"] = metrics(i, light, 10e-9)
        axs[2].plot(tg * 1e9, light / max(light.max(), 1e-12), color=SERIES[k], lw=1.6, label=f"{vh:.0f} V into 50R" + (" (beyond DG822 Pro)" if vh > 5 else ""))
    r["amplitude_sweep (10 ns, Cj 30 pF)"] = rr
    style(axs[0], "time (ns)", "LED junction current (mA)", "peaking cap CPK (5 V, 10 ns pulse)")
    style(axs[1], "time (ns)", "LED junction current (mA)", "unknown LED / Zener capacitance")
    style(axs[2], "time (ns)", "light output (normalised)", f"light, incl. {LED['tau_rad']*1e9:.0f} ns radiative lifetime")
    for a in axs:
        a.set_xlim(0, 45); a.legend(fontsize=8, frameon=False)
    save(fig, "led_pulser.png")
    RES["led"] = r
    print(json.dumps(r, indent=1))


if __name__ == "__main__":
    todo = sys.argv[1:] or ["calib", "evb", "interconnect", "gamma", "bias", "fault", "fault_cable", "led"]
    for st in todo:
        print(f"===== {st}")
        globals()[st]()
        RES_FILE.write_text(json.dumps(RES, indent=1))
