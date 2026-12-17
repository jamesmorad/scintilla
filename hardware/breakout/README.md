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
  module's outline (I²C pull-ups and 3V3 decoupling). The face is otherwise flat, so a light-tight cover can seal
  against it.
- **Back face:** every connector, all vertical. Cables leave from behind, so nothing needs clearance around the
  board's edge. Allow 30 to 40 mm behind the board for an SMA plug and its cable bend.
- **Fit to the module:** `make_pcb.py` places each header from the pin coordinates in the interface document and
  refuses to build unless every pin lands on the matching module pin.

## Connections

| Ref | Part | Signal | Notes |
|---|---|---|---|
| J1 | SMA, vertical (GCT RFPC-SMA28-F) | STD | R1, 49.9 Ω to ground, is not fitted: terminate at the oscilloscope with a 50 Ω feed-through. |
| J2 | SMA, vertical | FAST | R2 not fitted, as for J1. The output jacks are 20 mm apart; the script requires at least 15 mm for wrench room. |
| J3 | SMA, vertical | BIAS in | In a strip on the right, 25 mm or more from the other jacks. D1 (1N4148W) clamps a reversed supply; C1 is 100 nF, 100 V. |
| J4 | JST SH, vertical (Qwiic) | I²C and 3V3 | R3 and R4 are 4.7 kΩ pull-ups on the top side; remove them if the host already has pull-ups. C2 and C3 decouple 3V3. |
| JA, JD | Samtec TFM-104 and TFM-103 | Module | The module's SFMC sockets plug in, 5.97 mm board to board. |

## Bench procedure

1. Set the bias supply's current limit to about 1 mA before connecting BIAS. A reversed lead then only clamps
   through D1.
2. Power 3V3 first, then ramp the bias up rather than stepping it.
3. STD and FAST run 7 to 10 mm on the top layer from the header to the jack. They are not impedance controlled, which
   simulation shows is irrelevant at this length.

## Mechanics and light

- Four M3 holes in the corners, outside the module's outline.
- Two 3 mm holes under the module's M2 holes take the screws and standoffs that hold the crystal collar.
- Trim the through-hole leads of the jacks flush on the top side. Under the module they must stay below the header
  shroud's base.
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
