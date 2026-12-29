# Detector module

<img src="render_iso.png" alt="Detector module, rendered" width="520">

The module carries the SiPM and everything specific to it: the final bias filter, a current monitor, a temperature
and humidity sensor next to the crystal, and an EEPROM holding the module's calibration. It plugs into any carrier
through the interface in [docs/module-interface.md](../../docs/module-interface.md).

| | |
|---|---|
| Size | 26 × 26 mm, 2 layers, 1.6 mm FR-4 |
| Rules | OSH Park two-layer: 6 mil track and space, 10 mil drill (narrowest track 0.16 mm) |
| Assembly | All SMD parts on the top side, one hotplate reflow; two through-hole sockets on the bottom, hand-soldered |
| Checks | ERC 0, DRC 0, unconnected 0, schematic parity 0 |
| Build | `make module` from the repository root ([make_sch.py](make_sch.py), [make_pcb.py](make_pcb.py)) |

## Circuit

- **SiPM** D1, onsemi MicroFJ-60035-TSV. The cathode takes the bias; the anode is the standard output; the
  capacitively coupled fast output is brought out separately.
- **Bias filter** R1, C1, R2, C2, C3: two RC stages from the carrier's bias to the cathode. Feedthrough of
  carrier ripple to the standard output is down by at least 76 dB from 10 Hz to 1 GHz in
  simulation. Slow bias changes
  pass to the cathode and change the gain, so the supply must be stable.
- **Current monitor.** The anode returns to ground through R3, a 1.00 kΩ 0.1 % resistor. R1, R2 and R3 are
  high-power 0805 parts, for margin if the SiPM shorts. C4 AC-couples the pulses to
  the standard output, so only SiPM current flows in R3. R7 and C5 filter the sense voltage into U2, an ADS1115
  16-bit ADC. R7 also limits the ADC's input clamp current if the SiPM shorts at full bias; do not reduce it.
- **U3** SHT40 temperature and humidity, beside the crystal corner, for bias compensation and to watch the enclosure's
  dryness.
- **U4** 24AA02E48 EEPROM with a factory-programmed 48-bit unique ID. It stores the calibration record defined in the
  interface document.

## Floor plan (top view)

| Area | Contents |
|---|---|
| Centre | D1. A 12 × 12 mm keep-out around it holds only traces; silkscreen corners mark the 10 mm crystal. |
| Left edge | J_A analog socket (bottom side), C4, R3, R7 and C5. |
| Bottom left | Bias filter; the cathode is fed at bump F6. |
| Top band | U2, U4, U3 and their decoupling. |
| Right edge | J_D digital socket (bottom side). |
| Bottom layer | Solid ground, plus the I²C and 3V3 bus and the fast output only. |

## SiPM footprint

`hardware/lib/sipm.pretty/MicroFJ-60035-TSV`, from onsemi case outline 570CP (ODCSP36, 6 × 6 bumps on a 1.0 mm
pitch) and application note AND9793.

- 36 bumps, A1 top left in the top view. Cathode A1 and F6; anode C1 and D1; fast output C6 and D6. The other 30 are
  not connected internally and are soldered to ground.
- Copper pads Ø0.27 mm, non-solder-mask-defined; mask openings Ø0.47 mm; paste 1:1 through a 4 mil stencil.
- No copper pour under the array on the top layer, 0.16 mm traces inside it, and no more than two traces entering
  any bump's mask opening, so every joint wets the same area.
- The glass face has no pin-1 mark. The package's "+" fiducial is on the bump side next to F6, and the footprint has
  a silkscreen "+" at the same corner. Rotating the part 180° swaps the anode and the fast output.

## Assembly

- Reflow all top-side parts in one pass on a hotplate with SAC305 paste (Chip Quik TS391SNL) and onsemi's J-STD-020
  profile, peak 260 °C at most. Then hand-solder J_A and J_D from the bottom.
- onsemi allows at most two reflow passes for the SiPM and advises against manual rework. Practise the profile on a
  scrap board first.
- Moisture sensitivity: MSL 3 on tape and reel (168 h floor life), MSL 4 as cut tape (72 h). Bake as described in
  AND9793 if exceeded.
- **Do not wash the board.** Sensirion forbids board wash and warns against isopropyl alcohol near the humidity sensor
  (U3). The paste is no-clean: leave its residue. Wipe only the SiPM's glass, with a barely damp lint-free swab kept away
  from U3. The glass scratches easily.
- Use a 4 mil (0.10 mm) stencil made from `fab/module-F_Paste.gtp`, with the board held flush in a frame of scrap 1.6 mm FR-4.

## 3D models

KiCad has no model for the SiPM or the SHT40. `tools/make_models.py` generates envelope models for both into
`hardware/lib/3d/`: the SiPM as 6.13 × 6.13 mm, 0.46 mm body on 0.18 mm bumps, and the SHT40 as
1.5 × 1.5 × 0.55 mm.

## Files

| File | Contents |
|---|---|
| `module.kicad_sch`, `module.kicad_pcb` | Generated KiCad project |
| `module_sch.pdf`, `module.svg` | Schematic |
| `bom.csv` | Bill of materials with manufacturer part numbers |
| `fab/` | Gerbers and drill files |
| `render_top.png`, `render_bottom.png`, `render_iso.png` | Renders |
