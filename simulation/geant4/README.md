# Gamma simulation

A Geant4 model of gamma transport from the two sources the dark box takes to the energy deposited in the 10 mm
CsI(Tl) cube. It answers two questions before anything is built: what spectrum each source should give, and how
long a run needs to be.

![Simulated spectra: the standard Cs-137 disc source (left) and the KCl salt tub (right)](out/spectra.png)

## Running it

```bash
make geant4                       # or:
uv run python simulation/geant4/sim.py salt 20000000
uv run python simulation/geant4/sim.py disc 4000000
uv run python simulation/geant4/analyze.py
```
`sim.py` writes the energy deposited in the crystal for each gamma to `out/<setup>.npz` (git-ignored). `analyze.py`
applies the resolution, normalises to the source activity and writes `out/spectra.png` and `out/results.json`.
The salt run takes about 3 minutes, the disc run about 20 seconds.

Needs the `sim` dependency group (`uv sync --all-groups`) and four Geant4 data sets in `~/.geant4_pybind`
(G4EMLOW 9.0, G4ENSDFSTATE 3.0, PhotonEvaporation 6.1.2, G4PARTICLEXS 4.2, about 380 MB, from
https://cern.ch/geant4-data/datasets/). They are not in the repository.

## Model
- Geometry in the box frame of `mechanical/dark_box`, from `layout.py` and `make_parts.py`: the cast aluminium box as
  a 4 mm shell, PETG base plate and rail, the collar's 1.2 mm front wall, the CsI cube, and for the salt set-up the
  PETG tub (2 mm walls, lid, rail channel) filled with KCl.
- Sources: 1460.8 keV gammas from points uniform in the salt; 661.7 keV gammas from the centre of a disc on the source
  carriage, 20 mm from the crystal face. Isotropic.
- Physics: `G4EmStandardPhysics_option4`. Gammas only: K-40's beta and its bremsstrahlung, light transport in the
  crystal and room background are not simulated.
- Resolution applied afterwards: 7 % FWHM at 662 keV, ∝ 1/√E. This is an assumption; replace it with the measured
  value once the detector runs.

## Results

Numbers from `out/results.json`.

| | Standard disc source: Cs-137, 1 µCi at 20 mm | KCl salt tub, 320 g |
|---|---|---|
| Gammas emitted | 31 500 /s | 565 /s |
| Full-energy fraction per gamma | 8.1 × 10⁻⁴ | 5.0 × 10⁻⁵ |
| Photopeak rate (±2σ window) | 24.6 /s | 0.027 /s (≈ 99 /h) |
| All events in the crystal | 110 /s | 0.53 /s |

The 1461 keV peak from the salt is about 100 counts an hour. Seeing it against room background needs a background
run of the same length with the tub out. The time to a 5σ peak, with B the background rate in the peak window, is
25 (S + 2B) / S², with S the peak rate: about 0.3 h with no background, 0.8 h at B = 0.03 /s and 2 h at B = 0.1 /s.
B for an unshielded 1 cm³ crystal is not known here; measure it.

Assumptions to check: bulk density of the salt (1.1 g/cm³: weigh a known volume), and that the salt substitute is
pure KCl (a "lite" salt is about half NaCl, halving the rate).
