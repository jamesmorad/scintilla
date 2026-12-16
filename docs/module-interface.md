# Detector module ↔ carrier board interface

Version 0.2, draft. This is the contract both sides design to.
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
- **Parts:** Samtec **SFMC-104/103-01-L-D** sockets on the module's bottom, Samtec **TFM-104/103-01-L-D**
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
| BIAS | carrier → module | 0 to +35 V DC on SiPM cathode via module RC filter. Normal current < 100 µA. Ripple ≤ ~10 mV acceptable at carrier. Fault-limited by module series R (~2.5 kΩ total). |
| STD | module → carrier | Positive pulses, AC-coupled (1 µF) on module. Carrier terminates in 50 Ω to GND. ~100 mV peak at 662 keV for a 6 mm J-series + CsI(Tl) (estimate, to be measured). |
| FAST | module → carrier | Positive, ~ns rise, 50 Ω. Optional: carrier may leave unconnected or terminate. |
| 3V3 | carrier → module | 3.3 V ±5 %, < 5 mA. |
| SDA / SCL | bidirectional | I²C, 100 kHz standard mode. Pull-ups (4.7 kΩ) on the carrier. **Bus idle during acquisition windows.** |
| GND | — | Single ground; continuous plane on both boards. Analog returns flow through J_A grounds, digital through J_D grounds. |

## 5. I²C devices on the module

| Address | Device | Purpose |
|---|---|---|
| 0x44 | SHT40 | Temperature (bias compensation) + RH (enclosure dryness) |
| 0x48 | ADS1115 (ADDR→GND) | SiPM current: V_SENSE = I × 1.00 kΩ on AIN3, single-ended (AIN0–2 grounded, ALERT/RDY NC) |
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

- SiPM short at full bias: ~13 mA through the module's series resistors; V_SENSE
  could reach ~13 V. **R7 (10 kΩ) limits ADS1115 input-clamp current to ~1 mA**.
  R7 is a protection part; do not reduce it.
- Carrier should power 3V3 before or with BIAS, and BIAS should ramp up rather than step on.

## 7. Open items

- [x] Choose specific 1.27 mm header/socket pair and stack height (Samtec SFMC + TFM, 5.97 mm)
- [x] Module outline and mounting holes (26 × 26 mm); crystal collar designed for the dark box
- [x] SiPM TSV footprint/pinout confirmed from onsemi case 570CP (ODCSP36, 1.0 mm pitch, Cu Ø0.27 NSMD, mask Ø0.47)
- [x] EEPROM: 24AA02E48T-I/OT, 0x50
- [ ] Bias voltage is measured on the carrier, not the module; firmware subtracts (R1+R2) × I_SiPM (~15 mV at 10 µA)
- [x] Circuit simulation of the module and breakout ([simulation](../simulation/README.md))
- [x] Gamma-transport simulation (Geant4) of the crystal and enclosure ([gamma simulation](../simulation/geant4/README.md))

## 8. Carriers

- **Bench breakout v1** (`hardware/breakout/`, 41 × 36 mm): top face carries only the sockets (plus four 0805 passives
  under the module); every connector is vertical on the back: STD/FAST vertical SMA with DNP 49.9 Ω loads (terminate
  at the scope), BIAS on a third vertical SMA with a reverse clamp, Qwiic + 4.7 k pull-ups, no test loops. The board is the dark
  box's end wall, so every cable plugs in from outside. Module offset on the
  carrier (5, 5) mm. The sockets are placed from the coordinates in §2 and checked pin by pin.
