# Bench breakout

<img src="render_iso.png" alt="Bench breakout, rendered" width="520">

The carrier for bench work. The detector module plugs into its top face; bias goes in and the two analog outputs and
I²C come out on connectors on the back. It is the first carrier built to
[docs/module-interface.md](../../docs/module-interface.md).

| | |
|---|---|
| Size | 41 × 36 mm, 2 layers, 1.6 mm FR-4 |
| Assembly | Hand-solderable: 0805 parts, SOD-123, through-hole and vertical connectors |
| Checks | ERC 0, DRC 0, unconnected 0, schematic parity 0 |
| Build | `make breakout` from the repository root ([make_sch.py](make_sch.py), [make_pcb.py](make_pcb.py)) |

## Layout: module on the top, everything else on the back

- **Top face:** only the two Samtec TFM shrouded headers the module plugs into, plus four 0805 parts inside the
  module's outline (I²C pull-ups, 3V3 decoupling and load). The face is otherwise flat, so a light-tight cover can seal
  against it.
- **Back face:** every connector, all vertical. Cables leave from behind, so nothing needs clearance around the
  board's edge. Allow 30 to 40 mm behind the board for an SMA plug and its cable bend.
- **Fit to the module:** `make_pcb.py` places each header from the pin coordinates in the interface document and
  refuses to build unless every pin lands on the matching module pin.

## Connections

| Ref | Part | Signal | Notes |
|---|---|---|---|
| J1 | SMA, vertical (GCT RFPC-SMA28-F) | STD | R1, 49.9 Ω to ground, is not fitted: terminate at the oscilloscope with 50 Ω. |
| J2 | SMA, vertical | FAST | R2 not fitted, as for J1. The output jacks are 20 mm apart; the script requires at least 15 mm for wrench room. |
| J3 | SMA, vertical | BIAS in | In a strip on the right, 25 mm or more from the other jacks. D1 (1N4148W) clamps a reversed supply; C1 is 100 nF, 100 V. |
| J4 | JST SH, vertical (Qwiic) | I²C and 3V3 | R3 and R4 are 4.7 kΩ pull-ups on the top side; remove them if the host already has pull-ups. C2 decouples 3V3. **R5 is a permanent 1 kΩ load on 3V3: do not leave it out** (see the interface document's protection notes). It sits on a capacitor footprint with the same pads. |
| JA, JD | Samtec TFM-104 and TFM-103 | Module | The module's SFMC sockets plug in, 5.97 mm board to board. |

## Bench procedure

The detector has not been powered yet.

**1. Before plugging in the module.** With a meter, check the polarity and voltage of the bias cable: wrong polarity or too much voltage is what
damages a SiPM. Check that 3V3 reads 3.3 V (3.135 to 3.465 V), and that it reads about 1 kΩ to ground with the power off (R5). Switch the bias on
and off at 26.5 V and check on the oscilloscope that it does not overshoot. Set the supply's overvoltage protection to 30 V.

**2. First bias.** Bias off: plug in the module, connect STD and FAST with a 50 Ω terminator each at the oscilloscope, and close the box. Turn on 3V3
and check that the ADS1115 and SHT40 answer. Ramp the bias from 0 V to **26.5 V**, watching the current. Expect microamps; turn the bias off if it
passes 100 µA. 26.5 V is about 2 V over breakdown (24.2 to 24.7 V at onsemi's reference temperature, 21.5 mV lower for each °C colder).

**3. Until breakdown is measured, stay at or below 29.5 V**, at room temperature. Afterwards the limit is the measured breakdown voltage plus 6 V.

Always: 3V3 on before the bias and off after it, and bias off before connecting or disconnecting anything. R1 and R2 stay unfitted. If the SiPM
ever shorts, check the STD terminator with a meter before using it again: the discharge may have damaged it.

Do not connect STD to an RF amplifier, nor one to FAST without a suitable limiter: see the
[protection notes](../../docs/module-interface.md#6-protection-notes).

FAST and STD run 12 and 14 mm from the header to the jack, with a 5 to 6 mm branch on to the unfitted termination. They are
not impedance controlled, which simulation shows is irrelevant at this length.

## Mechanics and light

- Four M3 holes in the corners, outside the module's outline.
- Two 3 mm holes under the module's M2 holes take the screws and standoffs that hold the crystal collar.
- The jacks' legs stand about 2.3 mm out of the top side, under a module 5.97 mm above it. They need no trimming.
- Vias are tented on both sides and both faces are solid ground pour, which blocks light through the FR-4. Holes are
  still light paths: in the dark box the board is fully enclosed, so this only matters for other uses.

## Files

| File | Contents |
|---|---|
| `breakout.kicad_sch`, `breakout.kicad_pcb` | Generated KiCad project |
| `breakout_sch.pdf`, `breakout.svg` | Schematic |
| `bom.csv` | Bill of materials with manufacturer part numbers |
| `fab/` | Gerbers and drill files |
| `render_top.png`, `render_bottom.png`, `render_iso.png` | Renders (the isometric view shows the top) |
