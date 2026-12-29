# LED pulser

<img src="render_iso.png" alt="LED pulser board, rendered" width="420">

A minimal LED driver for single-photon calibration. A pulse generator drives the LED through a terminated 50 Ω
input; the LED, aimed at the bare SiPM inside the dark box, produces nanosecond flashes of a few photons.

| | |
|---|---|
| Size | 16.5 × 17 mm, 2 layers, 1.6 mm FR-4, ground pour on both sides |
| Assembly | Hand-solderable: 0805, SOD-323 and through-hole parts, no stencil |
| Checks | ERC 0, DRC 0, unconnected 0, schematic parity 0 |
| Build | `make led_board` from the repository root ([make_sch.py](make_sch.py), [make_pcb.py](make_pcb.py)) |

## Circuit

| Ref | Part | Purpose |
|---|---|---|
| J1 | SMA, edge mount (Samtec SMA-J-P-H-ST-EM1) | Drive input from the pulse generator |
| RT1, RT2 | 100 Ω in parallel, at J1 | 50 Ω termination, so the coax sees a matched load |
| RS | 33 Ω | Sets the LED current: about 30 mA for a 5 V pulse from a 50 Ω generator |
| D1 | 3 mm LED, Bivar UV3TZ-405-15 (405 nm) | Light source. A Kingbright WP710A10ZGC (525 nm) fits the same footprint. |
| CPK | Speed-up capacitor, not fitted | Sharpens the turn-on edge. Simulation shows it is not needed for pulses of 10 ns or longer. |
| D2 | Schottky across the LED, not fitted | Reverse clamp. The Bivar LED has its own protection diode. |

**Generator settings.** Load 50 Ω, low level 0 V, high level 5 V at most (the limit of a 10 Vpp generator), width 10 to
100 ns, rate up to 50 kHz. Start at 2.5 V and work up. A steady 5 V would put 0.25 W in each of RT1 and RT2, so never
drive the board with DC or a square wave; at these settings the duty cycle is at most 0.5 %. The LED's own limit is
100 mA pulsed, about 9 V into 50 Ω.
Simulated results for this circuit are in [simulation/README.md](../../simulation/README.md#results).

## Mechanics

- The LED's axis is 13.33 mm from the SMA edge and 6.0 mm from the top edge.
- Two M2 plated holes (ground) mount the board to the LED carriage in the dark box.

## Files

| File | Contents |
|---|---|
| `led_board.kicad_sch`, `led_board.kicad_pcb` | Generated KiCad project |
| `led_board_sch.pdf`, `led_board.svg` | Schematic |
| `bom.csv` | Bill of materials with manufacturer part numbers |
| `fab/` | Gerbers and drill files |
| `render_top.png`, `render_bottom.png`, `render_iso.png` | Renders |
