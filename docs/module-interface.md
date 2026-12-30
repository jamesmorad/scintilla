# Detector module ↔ carrier board interface

Version 0.3, draft. This is the contract both sides design to.
A *module* carries one scintillator + SiPM readout; a *carrier* (bench breakout,
spectrometer main board, future boards) supplies power and receives signals.
Change this document first, then the boards.

## 1. Principles

- **The module is self-contained and self-describing.** Everything specific to the
  individual SiPM lives on the module, including its calibration (EEPROM). Any
  carrier can drive any module.
- **The module does its own final bias filtering.** Carriers supply "reasonably
  clean" bias; the module's RC network sets the noise floor identically everywhere.
- **No analog voltage measurements cross the connector.** Current sense and
  temperature are digitized on the module and read over I²C.
- **Analog and digital are physically separated** onto two headers on opposite
  edges of the module, which also act as the stack's mechanical legs.
- **Terminations live on the carrier.** The module drives 50 Ω lines; the carrier
  provides the 50 Ω loads (the module has no termination parts).

## 2. Mechanical

- **Stacked**, module directly above carrier. No cable.
- Module outline: **26 × 26 mm**, 2-layer 1.6 mm (v1 layout, `hardware/module/`). SiPM centred on the top side;
  crystal sits directly on it. Coordinates below: mm from the module's top-left corner, top view.
- **Two through-hole headers on opposite edges, on the module's bottom side**,
  hand-soldered after reflow. All SMD parts stay on the module's top side so it
  can be reflowed single-sided on a hotplate.
- Header pitch: **1.27 mm** (short pins, low inductance). 2.54 mm is the fallback
  if 1.27 mm mating parts prove fiddly; the pinout below is pitch-independent.
- **Keying:** the analog header is 2×4 and the digital header is 2×3, so the
  module cannot be inserted rotated 180°.
- **Parts:** Samtec **SFMC-104/103-01-x-D** sockets on the module's bottom (x is the gold thickness, L or S;
  they are otherwise the same part), Samtec **TFM-104/103-01-L-D**
  shrouded headers on the carrier. The TFM shroud (2.22 mm beyond the pins on every side, 5.59 mm tall) would not fit
  on the 25 mm module, so the genders are swapped from the original plan. The shroud also guides the module in.
  Footprints and models are generated from Samtec's STEP files by `tools/make_samtec.py`.
- **Stack height: 5.97 mm board to board** (SFMC 4.57 seated on the TFM cavity floor 1.40 above the carrier; matches
  Samtec's TFM mated-height table). Carrier parts inside the shroud outlines: none. Elsewhere under the module:
  anything under ~5.5 mm. The module uses 6 mm M2 standoffs. SFMC tails stick 1.45 mm out of the module top at the
  two edges, outside the crystal footprint: trim them if they get in the way of a cover.
- **Header positions (module top view, pin centres):** J_A on the left edge, pin 1 at (1.30, 14.905);
  odd pins in the outer column x = 1.30, even pins x = 2.57, pins 1→7 run *upward* (pin 7 at y = 11.095).
  J_D on the right edge, pin 1 at (23.43, 14.27); odd pins in the inner column x = 23.43, even pins x = 24.70,
  pins 1→5 run upward (pin 5 at y = 11.73). The carrier's sockets must land on these exact points.
- **Mounting holes:** 2 × M2 (Ø2.2 NPTH) at (23.5, 2.5) and (2.6, 23.4) for the crystal holder.
- Top-side keep-out: **12 × 12 mm square centred on the SiPM (7…19 mm) holds nothing but the SiPM**
  (traces only). Silkscreen corner marks show the 10 mm crystal. Ring parts are ≤ 1.3 mm tall (0603/0805/1206,
  TSSOP, SOT-23, DFN); the crystal holder bridges them
  (the printed crystal collar in the [dark box](dark-box.md#printed-parts)).

## 3. Pinout

### J_A — analog header (2×4)

| Pin | Signal | Pin | Signal |
|---|---|---|---|
| 1 | BIAS | 2 | GND |
| 3 | GND | 4 | STD |
| 5 | GND | 6 | GND |
| 7 | FAST | 8 | GND |

Every signal pin has ground neighbours; BIAS, STD and FAST are not adjacent to each other.

### J_D — digital header (2×3), opposite edge

| Pin | Signal | Pin | Signal |
|---|---|---|---|
| 1 | 3V3 | 2 | GND |
| 3 | SDA | 4 | GND |
| 5 | SCL | 6 | GND |

## 4. Electrical

| Line | Direction | Spec |
|---|---|---|
| BIAS | carrier → module | Positive DC to the SiPM cathode through the module's RC filter. **Operating: V_bd + 1 V to V_bd + 6 V**, with V_bd measured at the working temperature (onsemi: 24.2 to 24.7 V, +21.5 mV/°C). **Until V_bd is measured, 29.5 V at most, at room temperature.** The capacitors on the bias and signal path are rated for at least 50 V; the resistors are limited by dissipation (§6). Normal current < 100 µA. Ripple ≤ ~10 mV at the carrier. DC path resistance 2.47 kΩ (R1 + R2 + R3). |
| STD | module → carrier | Positive pulses, AC-coupled (1 µF) on module. Carrier terminates in 50 Ω to GND. ~100 mV peak at 662 keV for a 6 mm J-series + CsI(Tl) (estimate, to be measured). |
| FAST | module → carrier | Positive, ~ns rise, 50 Ω. Optional: carrier may leave unconnected or terminate. |
| 3V3 | carrier → module | 3.3 V ±5 %, < 5 mA for the module. **The carrier must hold a permanent load of at least 3 mA on this rail**, still connected when the source is not (see §6). Mandatory whenever BIAS is applied. |
| SDA / SCL | bidirectional | I²C, 100 kHz standard mode. Pull-ups (4.7 kΩ) on the carrier. **Bus idle during acquisition windows.** |
| GND | — | Single ground; continuous plane on both boards. Analog returns flow through J_A grounds, digital through J_D grounds. |

## 5. I²C devices on the module

| Address | Device | Purpose |
|---|---|---|
| 0x44 | SHT40 | Temperature (bias compensation) + RH (enclosure dryness) |
| 0x48 | ADS1115 (ADDR→GND) | SiPM current: V_SENSE = I × 1.00 kΩ on AIN3, single-ended (AIN0–2 grounded, ALERT/RDY NC). The 11 kΩ source loads the ADC input: reads about 0.2 % low on the ±2.048 V range and 1.5 % low on ±0.512 V and ±0.256 V. Calibrate each range used against a known current |
| 0x50 | 24AA02E48T-I/OT (SOT-23-5) | Unique 48-bit ID + calibration record |

### EEPROM calibration record (draft)

Written on the bench after characterization; read by every carrier at startup.

- format version, module serial / unique ID, SiPM part + lot, crystal ID
- V_bd at reference temperature, reference temperature
- dV_bd/dT
- gain vs overvoltage (slope/intercept)
- recommended operating overvoltage
- crosstalk and DCR at the recommended overvoltage
- R_SENSE measured value
- characterization date, CRC

## 6. Protection notes

- **SiPM short, steady state:** 14 mA at 35 V through R1 + R2 + R3. By calculation, R1 and R3 then dissipate 0.20 W
  each and R2 0.09 W, in parts rated 0.5, 0.25 and 0.5 W. This is not a qualified fault rating: switch the bias off as
  soon as the current rises. Do not count on a bench supply's current limit, which on a 3 A supply is only accurate to
  about 5 mA. The anode sits at up to ~14 V. **R7 (10 kΩ) limits the ADS1115's input-clamp current to about 1.0 to 1.3 mA**.
  R7 is a protection part; do not reduce it.
- **The 3V3 rail during a short:** that clamp current flows into 3V3. It exceeds what the module draws, and a regulator
  cannot sink it, so an unloaded rail would rise and stress U2, U3, U4 and the host. The carrier's permanent load
  absorbs it: 1 kΩ takes 3.1 mA or more. With the 3V3 source off, the rail can still sit near 1.3 V during a short, enough to
  half-power the ICs. If 3V3 is lost, take the bias to zero.
- **SiPM short, transient:** C2 discharges through the short and C4 into the STD load. At 30 V, with 1 m of coax and a
  50 Ω load at the scope, simulation gives a 35 V peak on STD, decaying with a time constant near 25 µs (about 220 µJ into the load),
  and a 4.4 V peak on FAST (about 11 nJ). No supply limit prevents this. An ordinary 50 Ω terminator may not survive it: check it with a meter after any
  short.
  Terminate STD and FAST once each, at the scope. Terminating at the carrier instead leaves the far end of the cable open: the same fault
  then reaches 62 V at the scope. **Never connect STD
  straight to an RF amplifier.** An amplifier on FAST needs a clamp or limiter chosen for its input rating.
- Power 3V3 before BIAS, and ramp BIAS up from 0 V. Shut down in the reverse order.

## 7. Open items

- [x] Choose specific 1.27 mm header/socket pair and stack height (Samtec SFMC + TFM, 5.97 mm)
- [x] Module outline and mounting holes (26 × 26 mm); crystal collar designed for the dark box
- [x] SiPM TSV footprint/pinout confirmed from onsemi case 570CP (ODCSP36, 1.0 mm pitch, Cu Ø0.27 NSMD, mask Ø0.47)
- [x] EEPROM: 24AA02E48T-I/OT, 0x50
- [ ] Bias voltage is measured on the carrier, not the module; firmware subtracts (R1 + R2 + R3) × I_SiPM, since the anode sits at I × R3 (25 mV at 10 µA)
- [x] Circuit simulation of the module and breakout ([simulation](../simulation/README.md))
- [x] Gamma-transport simulation (Geant4) of the crystal and enclosure ([gamma simulation](../simulation/geant4/README.md))

## 8. Carriers

- **Bench breakout v1** (`hardware/breakout/`, 41 × 36 mm): top face carries only the sockets (plus four 0805 passives
  under the module); every connector is vertical on the back: STD/FAST vertical SMA with DNP 49.9 Ω loads (terminate
  at the scope), BIAS on a third vertical SMA with a reverse clamp, Qwiic + 4.7 k pull-ups, no test loops. The board sits
  inside the dark box and reaches the wall connectors through short cables. Module offset on the
  carrier (5, 5) mm. The sockets are placed from the coordinates in §2 and checked pin by pin.
