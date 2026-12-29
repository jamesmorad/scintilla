"""Spectra and count rates from the Geant4 runs (sim.py).

    uv run python simulation/geant4/analyze.py

Writes simulation/geant4/out/spectra.png and results.json, and prints the rates.

Normalisation
  KCl:    potassium is 0.0117 % K-40, giving 31.6 Bq per gram of natural K (half-life 1.248e9 y); KCl is 52.4 % K by
          mass, so 16.6 Bq/g of pure KCl. 10.66 % of decays emit the 1460.8 keV gamma. Salt substitutes sold as KCl
          are close to pure; "lite" salts are about half NaCl, and halve these rates.
  Cs-137: 85.1 % of decays emit 661.7 keV. Rates are per microcurie (37 kBq); check sources are typically 1-10 uCi.
Resolution (assumption until measured): 7 % FWHM at 662 keV, scaling as 1/sqrt(E).
"""
import json
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).parent
OUT = HERE / "out"
BQ_PER_G_KCL = 31.6 * 0.524
K40_GAMMA, CS137_GAMMA = 0.1066, 0.851
UCI = 37000.0
FWHM_662 = 0.07


def sigma(e):
    return FWHM_662 * 662.0 * np.sqrt(e / 662.0) / 2.355


def smear(e, rng):
    return e + rng.normal(size=e.size) * sigma(e)


def load(setup):
    d = np.load(OUT / f"{setup}.npz")
    return d["edep"], {k: d[k].tolist() for k in d.files if k != "edep"}


def main():
    rng = np.random.default_rng(2)
    res = {}
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    ink, grid, col = "#2b2d31", "#e4e4e7", "#3b6ea8"

    for ax, setup in zip(axes, ("disc", "salt")):
        e, m = load(setup)
        E = m["gamma_kev"]
        es = smear(e, rng)
        if setup == "salt":
            grams = m["salt_cm3"] * m["kcl_density"]
            gammas_s = grams * BQ_PER_G_KCL * K40_GAMMA
            scale, unit, binw = gammas_s / m["n"] * 3600, "counts per hour per 20 keV", 20
            label = f"KCl salt source: {grams:.0f} g ({m['salt_cm3']:.0f} cm³ at {m['kcl_density']} g/cm³)"
        else:
            gammas_s = UCI * CS137_GAMMA
            scale, unit, binw = gammas_s / m["n"], "counts per second per 10 keV (1 µCi)", 10
            label = "Standard disc source: Cs-137, 1 µCi, centre 21.6 mm from the crystal"
        win = abs(es - E) < 2 * sigma(E)
        peak = win.sum() * gammas_s / m["n"]
        full = (e > E - 1).sum() * gammas_s / m["n"]
        total = e.size * gammas_s / m["n"]
        res[setup] = dict(gammas_per_s=gammas_s, primaries=m["n"], events_in_crystal=int(e.size),
                          full_energy_per_gamma=float((e > E - 1).sum() / m["n"]),
                          peak_window_kev=[E - 2 * sigma(E), E + 2 * sigma(E)],
                          peak_rate_per_s=peak, peak_rate_stat_error=peak / np.sqrt(win.sum()), full_energy_rate_per_s=full, total_rate_per_s=total)
        if setup == "salt":
            res[setup]["salt_grams"] = grams
        bins = np.arange(0, E * 1.15 + binw, binw)
        h, _ = np.histogram(es, bins)
        ax.stairs(h * scale, bins, color=col, lw=1.6, fill=False)
        ax.stairs(h * scale, bins, color=col, alpha=0.12, fill=True)
        ax.set_title(label, fontsize=10, color=ink, loc="left")
        ax.set_xlabel("energy deposited in the crystal (keV)", color=ink)
        ax.set_ylabel(unit, color=ink)
        ax.set_xlim(0, bins[-1])
        ax.grid(True, color=grid, lw=0.6)
        ax.set_axisbelow(True)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.annotate(f"{E:.0f} keV peak: {peak * (3600 if setup == 'salt' else 1):.3g} "
                    f"{'counts/h' if setup == 'salt' else 'counts/s'}",
                    xy=(E, (h * scale)[np.searchsorted(bins, E) - 1]), xytext=(0.35, 0.8),
                    textcoords="axes fraction", fontsize=9, color=ink,
                    arrowprops=dict(arrowstyle="-", color="#8a8d93", lw=0.8))
    fig.text(0.01, 0.01, "Geant4 (geant4_pybind, EM option 4), gammas only; resolution 7 % FWHM at 662 keV assumed, "
             "∝ 1/√E. No room background.", fontsize=8, color="#6b6e74")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(OUT / "spectra.png", dpi=150)

    # how long to see the K-40 peak: salt run and an equal-length background run, peak window counts compared.
    # Background in the window is not simulated: B is given over a range and has to be measured.
    S = res["salt"]["peak_rate_per_s"]
    res["salt"]["hours_to_5_sigma"] = {f"B={B:g}/s": 25 * (S + 2 * B) / S ** 2 / 3600 for B in (0.0, 0.01, 0.03, 0.1)}
    (OUT / "results.json").write_text(json.dumps(res, indent=1))
    for k, v in res.items():
        print(k, json.dumps({a: (round(b, 6) if isinstance(b, float) else b) for a, b in v.items()}))


if __name__ == "__main__":
    main()
