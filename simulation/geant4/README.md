# Gamma simulation

A Geant4 model of gamma transport from the two sources the dark box takes to the energy deposited in the 10 mm
CsI(Tl) cube. It answers two questions before anything is built: what spectrum each source should give, and how
long a run needs to be.

![Simulated spectra: the standard Cs-137 disc source (left) and the KCl salt tub (right)](out/spectra.png)

## Running it

```bash
make geant4                       # or:
uv run python simulation/geant4/sim.py check            # geometry only, a second
uv run python simulation/geant4/sim.py salt 80000000
uv run python simulation/geant4/sim.py disc 8000000
uv run python simulation/geant4/analyze.py
```
`sim.py` writes the energy deposited in the crystal for each gamma to `out/<setup>.npz` (git-ignored). `analyze.py`
applies the resolution, normalises to the source activity and writes `out/spectra.png` and `out/results.json`.
A run is split over 8 processes (seeds 1 to 8); the salt run takes about 3 minutes and the disc run 10 seconds.

Every run first checks all volumes for overlaps and looks up the material at 8 (disc) or 26 (salt) known points, in the
salt, both parts of the tub, the channel, the rail and the box. Either check failing stops the run.

Needs the `sim` dependency group (`uv sync --all-groups`) and four Geant4 data sets in `~/.geant4_pybind`
(G4EMLOW 9.0, G4ENSDFSTATE 3.0, PhotonEvaporation 6.1.2, G4PARTICLEXS 4.2, about 380 MB, from
https://cern.ch/geant4-data/datasets/). They are not in the repository.

## Model
- Geometry in the box frame of `mechanical/dark_box`, from `layout.py` and `make_parts.py`: the cast aluminium box as
  a 4 mm shell, PETG base plate and rail, the collar's 1.2 mm front wall, the CsI cube, and for the salt set-up the
  PETG tub (2 mm walls, lid, corner posts, rail channel with the rail inside it) filled with KCl.
- Sources: 1460.8 keV gammas from points uniform in the salt; 661.7 keV gammas from the centre of a disc on the source
  carriage. The disc's face is 20 mm from the crystal face and its centre 21.6 mm; the disc itself is not modelled. Isotropic.
- Physics: `G4EmStandardPhysics_option4`. Gammas only: K-40's beta and its bremsstrahlung, light transport in the
  crystal and room background are not simulated.
- Resolution applied afterwards: 7 % FWHM at 662 keV, ∝ 1/√E. This is an assumption; replace it with the measured
  value once the detector runs.

## Results

Numbers from `out/results.json`. Uncertainties are statistical only.

| | Standard disc source: Cs-137, 1 µCi at 20 mm | KCl salt tub, 314 g |
|---|---|---|
| Gammas emitted | 31 500 /s | 555 /s |
| Full-energy fraction per gamma | (8.3 ± 0.1) × 10⁻⁴ | (4.92 ± 0.08) × 10⁻⁵ |
| Photopeak rate (±2σ window) | 24.9 ± 0.3 /s | 0.0262 ± 0.0004 /s (94 ± 2 /h) |
| All events in the crystal | 115 ± 1 /s | 0.535 ± 0.002 /s |

The 1461 keV peak from the salt is about 94 counts an hour. Seeing it against room background needs a background
run of the same length with the tub out. The time per run to a 5σ peak, with B the background rate in the peak window, is
25 (S + 2B) / S², with S the peak rate: about 0.3 h with no background, 0.9 h at B = 0.03 /s and 2.3 h at B = 0.1 /s. The pair of runs takes
twice that.
B for an unshielded 1 cm³ crystal is not known here; measure it.

Assumptions to check: bulk density of the salt (1.1 g/cm³: weigh a known volume), and that the salt substitute is
pure KCl (a "lite" salt is about half NaCl, halving the rate).
