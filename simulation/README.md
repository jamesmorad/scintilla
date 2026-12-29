# Circuit simulation

An ngspice model of the SiPM, the detector module, the bench breakout and the LED pulser, built to answer design
questions before any board was ordered: does the interconnect matter, how linear are crystal pulses, how well does
the bias filter work, and how should the LED be driven.

```bash
uv run python simulation/run.py                 # all studies -> simulation/out/*.png, simulation/out/results.json
uv run python simulation/run.py interconnect    # or: calib, evb, interconnect, gamma, bias, fault, fault_cable, led
```
Requires ngspice 46 or later on the path; it runs in batch mode. `simulation/model.py` holds the SiPM model, board netlists and every assumption.

## Model
**SiPM (MicroFJ-60035-TSV).** onsemi does not appear to publish a SPICE model, so this one is built
from the datasheet's microcell schematic (Fig. 9/10). Each cell is a diode Cd from the cathode to an internal node,
a quench resistor Rq ∥ Cq from the node to the anode, and Cf from the node to the fast output. A grid capacitance Cg
connects anode and cathode. Fired cells discharge to breakdown through Rd via a switch.

| Quantity | Value | Source |
|---|---|---|
| cells | 22,292 | datasheet |
| Ccell = Cd+Cq+Cf | 155.6 fF | gain slope, 2.9e6 at 2.5 V → 6.3e6 at 6 V. Q = Ccell·(OV+0.486 V) reproduces both datasheet gains |
| Rq | 321 kΩ | τ_rec 50 ns / Ccell |
| Cf × N | 160 pF | datasheet fast-output capacitance; validated against onsemi's eval board (note below) |
| Cg | anode C 4140 pF − N(Cd+Cf) | datasheet anode capacitance |
| Cq/Cd, Rd | 0.1, 1 kΩ | **assumed** (typical literature values) |

**Calibration: the datasheet's 160 pF is consistent with onsemi's own test board.** Straight into 50 Ω, the model gives a 5.6 ns FAST FWHM against
the datasheet's 3.0 ns. The datasheet number is measured on onsemi's own MicroFJ-SMA-60035 board (application note AND9808,
Fig. 2). That board doesn't load the fast output with 50 Ω. The fast output drives an RFXF9503
1:1 RF transformer (3 MHz–3 GHz) wired as a 1:4 autotransformer: one winding from F to ground, the other in series to
the SMA. So the SiPM sees 50/4 = 12.5 Ω and the SMA gets 2× the voltage. The anode output is across 10 Ω.
Simulating that circuit (`run.py evb`) with the datasheet's 160 pF gives 3.15 ns at transformer coupling k = 0.99:
2.4 / 3.2 / 4.2 ns at k = 0.995 / 0.99 / 0.98 (the coupling isn't published; a 3 GHz part implies high k). The
datasheet's footnote 6 also says rise time was measured "over a 1 Ω series output resistor"; the model gives 214 ps
there vs the datasheet's 180 ps. **So the measurement conditions can explain the difference**, given a high but unpublished transformer coupling; a
measurement on our boards will settle it. An earlier 72 pF
"fit" compensated for that and is kept only as a low-C sensitivity case. Every board conclusion holds for both.
**Bench check:** average single-p.e. FAST pulses through module + breakout on the DHO924S at OV 2.5 V. Expect
**~6.9 ns FWHM / ~117 µV**.

**Boards.** Routing is measured from the KiCad boards: lengths, widths and layers per net, 2-layer 1.6 mm FR4 εr 4.4,
Hammerstad microstrip, 5-section L-C ladders. The traces are 95–131 Ω, not 50 Ω, but short. The bias filter, sense
path and capacitor ESLs are as built. **Assumed:** the Samtec mated pin is a 3 nH signal-plus-return loop (swept
1–6 nH), plus 0.3 pF.

**Scope.** 1 MΩ input with an external 50 Ω termination. The DHO924S is modelled as a 250 MHz 2-pole Bessel.

**CsI pulses.** A mean-field avalanche current Q = Ccell·(V_diode − Vbr) across the whole array. It captures both
cell recovery (saturation) and the bias droop / anode rise. The light uses CsI(Tl) τ 0.68 µs (64%) / 3.34 µs and a
20 ns rise. **p.e./keV = 5 is an estimate** (54 ph/keV × ~0.35 collection × ~0.25 PDE); a Geant4 light-collection model or bench data will
replace it.

**LED.** Generic InGaN: n = 3, Rs = 5 Ω, fitted to the UV3TZ's Vf = 3.2 V at 20 mA, with 5 nH of leads. Neither LED
datasheet gives a capacitance, and Bivar doesn't spec its Zener, so Cj (10–100 pF) and the Zener's capacitance are
swept. The light is the junction current convolved with an **assumed 5 ns** radiative lifetime.

## Fitted versus tested
**Fitted (inputs; matching them proves nothing):** gain at OV 2.5 / 6 V (2 points → slope + 0.486 V offset, zero
slack), τ_rec 50 ns, anode C 4140 pF (assumes onsemi measured with FO grounded; ±160 pF / ~4% otherwise), fast C
160 pF. Rule: only fit to device properties, or to measurements whose circuit the model reproduces. The earlier
72 pF "fit" broke this rule: it absorbed onsemi's transformer board.
**Tested (independent predictions):** FAST FWHM on onsemi's eval-board circuit, 3.15 ns vs 3.0 ns (depends on the
unpublished transformer coupling); anode rise over 1 Ω, 214 vs 180 ps. **Bench, still to do:** 1 p.e. FAST through our
boards (~6.9 ns / ~117 µV at OV 2.5), and charge per p.e. vs bias (tests the 0.486 V offset).

## Results
**1. The interconnect doesn't matter on the bench scope.** For 1 p.e. at OV 2.5 V through the 250 MHz scope, going
from ideal to module + Samtec + breakout changes FAST from 119 µV / 6.4 ns FWHM to 117 µV / 6.9 ns (160 pF; 72 pF
case: 3.87 → 3.99 ns). STD is unchanged. Connector inductance from 1 to 6 nH changes the FWHM by about 0.1 ns. At
full bandwidth the boards slow the FAST 10–90% edge from 280 ps to 875 ps. Most of that is the 32 mm of
high-impedance FAST trace; the cathode→C3 return and the connector add less. **Action: none for the bench boards.** A timing-grade
main board should route FAST as 50 Ω coplanar waveguide, and could copy onsemi's 1:4 transformer trick: about 1.5×
the amplitude (180 vs 119–132 µV) and half the width.
`out/interconnect_1pe.png`, `out/interconnect_fast_edge.png`

**2. Single p.e. is small.** FAST is about 0.1 mV per p.e. at OV 2.5 V (about 2.2× that at 6 V). STD peaks at
0.08 mV with a ~200 ns FWHM, because 50 Ω × 4.1 nF ≈ 200 ns. Clean finger plots will need the planned amplifier
(ZFL-500LN class), or high OV plus averaging/area. This is a scope-noise question for the bench, not a board change.

**3. CsI pulse linearity.** The deviation from linear is −0.9% at 3,000 p.e. (≈662 keV est.), −1.9% at 6,000 and
−3.2% at 10,000. It's the same at OV 2.5 and 6 V, because both causes scale with OV. About two-thirds comes from the
anode rising across the 50 Ω load (about 43 mV at 2.5 V, 94 mV at 6 V for 662 keV). The rest is cell recovery. This is smooth and calibratable with two or more lines (K-40 1461, Cs-137 662), but
energy calibration must not assume linearity. A low-input-impedance front end on the later shaper board would remove
most of it. `out/gamma_linearity.png`, `out/gamma_662_waveforms.png`

**4. Bias filter.** Feedthrough from supply ripple to the STD output is down by ≥ 76 dB everywhere: −104 dB at 100 kHz, −130 dB
at 1 MHz, ESL-limited −100 dB near 80 MHz. This is direct feedthrough only. Below about 100 Hz the cathode
follows the supply, and the gain changes by ΔV / (OV + 0.486 V): 10 mV of slow drift at OV 2.5 V is 0.33%. After a 662 keV pulse, C2 = 100 nF leaves the cathode about 11 mV (OV 2.5)
or 24 mV (OV 6) low for tens of µs (R2·C2 = 47 µs). A pulse 20 µs later saw 0.33% less gain.
**C2 is therefore 1 µF** (Yageo CC0805KKX7R9BB105, 50 V, 0805): 0.05% (0.14% even if DC-bias
derating leaves 300 nF). The cost is that bias settling after a 1 V step (to 1 mV) goes from 8 to 16 ms, still
dominated by R1·C1 = 1 ms. Irrelevant, since bias trims for temperature happen over seconds. Leakage in C2 is supplied
through R1/R2 and never passes R3, so current sensing is unaffected. The benefit is small (rare pile-up only), but
the change costs nothing. Results above are now with C2 = 1 µF. `out/bias_ripple.png`

**5. LED pulser.** With a 10 ns drive pulse, the junction current follows the drive (10–11 ns FWHM) and the light is
about 11–12 ns FWHM, with no tail after the pulse. That's far shorter than the 50 ns cell recharge, so it's fine for
finger plots. **CPK isn't needed** for pulses ≥ 10 ns: it only adds a turn-on spike (44 mA vs 30 mA at 100 pF).
Keep it DNP and the spares for shorter pulses. A 30 pF Zener removes about 10% of the charge but doesn't change the
shape. Only Cj ≈ 100 pF would eat the leading edge (−37% charge). Current is 15 / 30 / 46 / 76 mA at 4 / 5 / 6 / 8 V
into 50 Ω. A 10 Vpp generator such as the DG822 Pro reaches 5 V; the 6 and 8 V cases only show the margin to the
UV3TZ's 100 mA pulse rating, reached near 9 V. The
generator's 50 Ω source absorbs any reflection, so the coax is just delay. `out/led_pulser.png`

**6. A shorted SiPM.** If the SiPM shorts at 30 V, C2 discharges through C4 into the output loads. With ideal 50 Ω loads STD peaks at
24 to 30 V for a 10 to 0.1 Ω short, with about 180 to 220 µJ delivered; FAST peaks at 2 to 4.4 V with 5 to 11 nJ. With 1 m of coax and
the scope's 15 pF the STD peak rises to 35 V, or 62 V if the 50 Ω is moved from the scope to the breakout (`run.py fault_cable`). STD must
therefore never drive an RF amplifier directly. See the [protection notes](../docs/module-interface.md#6-protection-notes).

## Not modelled
Dark counts, crosstalk and afterpulsing; noise (scope, amplifier, SiPM); temperature; per-cell Poisson statistics (the
CsI model is the mean pulse); coax loss.
