# Licensing

Copyright © 2026 James Morad. Source: https://github.com/jamesmorad/scintilla

Scintilla is open hardware. Each part of the repository is under the licence that fits it:

| What | Where | Licence |
|---|---|---|
| Hardware designs: schematics, PCB layouts, footprints, symbols, 3D models, fabrication outputs, printed-part geometry | `hardware/`, `mechanical/` | [CERN-OHL-S-2.0](LICENSES/CERN-OHL-S-2.0.txt) |
| Software: build scripts, tools, simulation, website code | `tools/`, `simulation/`, `site/`, `Makefile`, and every `*.py` file | [MIT](LICENSES/MIT.txt) |
| Documentation, figures and renders | `docs/`, `README.md` files, images | [CC-BY-4.0](LICENSES/CC-BY-4.0.txt) |

CERN-OHL-S is strongly reciprocal: if you distribute products or modified designs based on this
hardware, you must make the corresponding source available under the same licence. Keep this
notice and the source location above with any copy or derivative.

Footprints and symbols taken from the KiCad libraries remain under the KiCad libraries' licence,
which explicitly permits their use in designs under any licence.

## Disclaimer

This is an experimental design, shared for education and research. It is provided "as is", without
warranty of any kind, express or implied, including fitness for a particular purpose. To the maximum
extent permitted by law, the authors and contributors accept no liability for any damage, injury,
loss or legal consequence arising from building, modifying or using it. The warranty and liability
sections of each licence above apply in full.

In particular:

- **Not a safety instrument.** Scintilla is not calibrated or certified for dosimetry, radiation
  protection, contamination monitoring or any other safety decision. Do not rely on it for one.
- **Radioactive sources.** Possession and handling of radioactive material is regulated. Use only
  sources you may legally hold, such as exempt-quantity check sources, and follow their handling
  instructions and your local rules.
- **Building it.** Assembly involves soldering, reflow at high temperature, lead-containing alloys,
  solvents and bench power supplies. You are responsible for working safely and for checking every
  design value before you rely on it.
