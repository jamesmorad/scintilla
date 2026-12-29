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

**The detector has not been powered yet.** Steps 1 and 2 come before the first module is plugged in, and first power waits until they
pass.

Rules for every state:
- Change nothing while the bias is on. Between states, take the bias to 0 V, turn the output off, and wait until a meter
  reads under 1 V on BIAS. Then turn 3V3 off.
- Read BIAS with a meter on a BNC tee at the box's outside BIAS connector, and 3V3 where the M8 cable joins the host's Qwiic lead,
  also outside. Both stay connected, so the box never has to be opened and nothing is moved to take a reading.
- One 3V3 source only: the host or the bench supply's third channel, never both joined.
- 3V3 goes on before the bias and off after it. It must be a real 3.3 V source: the sensors do not run from the bias. If 3V3 is
  lost, take the bias to zero at once.
- STD and FAST are each terminated in 50 Ω at the oscilloscope, once. R1 and R2 stay unfitted.
- Set the supply's overvoltage protection to 30 V. It is a backstop, not the limit. The current limit (10 mA) is accurate only to about
  5 mA on a 3 A supply; it protects D1, nothing else.

**1. No module.** Check the polarity and voltage of the bias cable with a meter before connecting it. Check that 3V3 to ground reads about
1 kΩ (R5). Switch the bias output on and off at 26.5 V and watch BIAS on the oscilloscope for overshoot, through a 10× probe. Find where the
overvoltage protection really trips. With the box open and the bias off, compare 3V3 at the board with 3V3 at the outside tap
and note the difference. That is the cable drop at R5's 3.3 mA. The module can add up to 5 mA, so allow three times that difference in step 3.

**2. Dummy loads, still no module.** Never clip or probe the 1.27 mm header pins. Make two dummy plugs instead: solder each bias load
across the tails of pins 1 (BIAS) and 2 (GND) of a spare SFMC-104 socket, with heat-shrink on both leads, and mark pin 1. With everything off, plug one
into JA and check with a meter at the BIAS connector that the resistance is right before turning on. Feed the 3V3 test in at the outside
tap, not at the header.
- 1 MΩ from BIAS to ground: smooth ramp up and down.
- 2.7 kΩ, 1 W, from BIAS to ground at 26.5 V: about 10 mA, the scale of a shorted SiPM. Record voltage, current and whether the
  supply is in constant-voltage or constant-current mode: near its 10 mA setting it may be in either.
- 1.3 mA fed into 3V3 through 10 kΩ from a second supply. First measure R5 with everything off. Then set the second supply for a measured
  1.3 mA in each state: about 16.3 V with the 3V3 source on, 14.3 V with it off or unplugged. **Source on:** 3V3 stays within 3.135 to
  3.465 V at the board, meter error included. **Source off, then unplugged:** 3V3 settles at 1.3 mA times the measured R5, about 1.3 V and
  no more than 1.4 V, with SDA and SCL no more than 0.3 V above it. This tests R5, not the module's ICs.
- **The STD termination is an open item, and first power waits for it.** It has to survive the simulated short: 34.7 V and 24 W at the
  peak, 221 µJ, decaying over about 25 µs. Use a part whose maker rates it for that pulse. The 27-9008 on the parts list has no published
  pulse rating and is for FAST only. A home-made capacitor test does not count until its source, switch, waveform and
  delivered energy have been checked separately. After any real short, measure the termination again before reuse.

**3. Module, first bias.** Everything off and discharged: plug in the module, connect and terminate STD and FAST, close the box.
Turn on 3V3 and read it at the outside tap: 3.135 to 3.465 V after allowing for the cable drop from step 1 and the
meter's error. Look at it on the oscilloscope too, with the I²C bus running: dips and spikes count against the same limits. **Do not start the ramp unless** the SHT40 reads
between 15 and 30 °C and the ADS1115 returns fresh readings near zero. Ramp the bias from 0 V to **26.5 V** in steps, watching the
current: expect microamps. **Turn the bias off** if the current passes 100 µA, a reading fails, is more than 2 s old or sits at full scale, 3V3
leaves its limits, the temperature leaves its window, or the supply leaves constant-voltage mode. Someone watching a screen is not a
protection circuit, so stay with it. 26.5 V is 1.8 to 2.3 V over the 24.2 to 24.7 V breakdown range at onsemi's reference temperature; breakdown falls by
21.5 mV for each °C colder.

**4. Until breakdown is measured, stay at or below 29.5 V and between 15 and 30 °C**, counting the supply's error and overshoot. At 15 °C the
lowest listed breakdown is about 24.07 V, extrapolated with onsemi's typical coefficient (not a guaranteed one), so 29.5 V is about 5.4 V
over it. Afterwards the limit is the measured
breakdown voltage at that temperature plus 6 V, less those errors.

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
