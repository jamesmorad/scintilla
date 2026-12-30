# Ordering

What to buy for the bench set-up, in the order it makes sense to buy it. Prices are from December 2026, before tax and
shipping.

## 1. Boards

`make oshpark` rebuilds and checks all three boards and writes `fab-zips/module.zip`, `breakout.zip` and
`led_board.zip`. Upload each to OSH Park's two-layer service (1.6 mm, three copies of each). The parts list builds two modules, so one
module board is spare; it covers all three breakouts and LED boards. In the preview, check that the outline, the holes and every layer appear, and that the text on the top side is not
mirrored.

| Board | Size | Three copies |
|---|---|---|
| Module | 26 × 26 mm | about $5 |
| Breakout | 41 × 36 mm | about $11.50 |
| LED pulser | 16.5 × 17 mm | about $2 |

**Paste stencil** for the module only: 4 mil (0.10 mm) stainless, from `hardware/module/fab/module-F_Paste.gtp` with
`module-Edge_Cuts.gm1`. The other two boards are soldered by hand.

## 2. Components

[`digikey_order.csv`](digikey_order.csv) uploads directly to a DigiKey list. It covers two modules, three breakouts, three LED boards, spares,
the box, its connectors and cables, solder paste, and the bench-side BNC tees, terminators and bias
adapter. Run
`make order-check` first for live stock and prices.

**The quantities already include spares** for hand assembly, so there is no need to add more. The boards' resistors and
capacitors come in tens or more, the small fine-pitch parts and the UV LED have two extra, and each module socket has one
extra. The SiPM, SMA jacks and board headers are exact counts. The rules are in
[`tools/bom.py`](../tools/bom.py).

## 3. From other suppliers

| Item | Notes |
|---|---|
| CsI(Tl) crystal, 10 mm cube, polished | The board accepts up to 12 × 12 mm; the printed collar is cut for 10 mm. Measure it before printing the collar |
| Optical silicone grease | Thin film between crystal and SiPM |
| PTFE tape | Several layers round the five other faces |
| Neutral-density film, assorted | For single-photon work, in the pinhole slider's slot |
| Black card or foil | Pinhole |
| KCl salt substitute, about 325 g | Pure potassium chloride, not a "lite" mix |
| Cs-137 disc, 1 µCi, 1 in | Optional; the salt gives a line without it. Rules on small sealed sources differ by country and by school: check before buying |
| Black PETG or ASA filament | About one spool; a second colour for the feedthrough plate is optional |
| Screws and heat-set inserts | [Hardware table](dark-box.md#hardware) |
| Drills and taps | 3 mm and 3.3 mm drills, a 4–20 mm step drill, M4 taper and bottoming taps: see [Machining the box](dark-box.md#machining-the-box) |

## 4. Equipment

| Item | Needed for | Used here |
|---|---|---|
| Oscilloscope, 200 MHz or more | Everything | Rigol DHO924S. 1 MΩ inputs, so STD and FAST are terminated at the scope with a BNC tee and a 50 Ω plug |
| Low-noise bench supply, 0 to 32 V | Bias | Rigol DP932A. Its current setting is accurate only to about 5 mA, so it does not protect the module |
| Pulse generator, 10 ns pulses, 5 V into 50 Ω | LED single-photon calibration only | Rigol DG822 Pro, or DG852 Pro, which has the same pulse specification |
| Reflow hotplate | Module | Any small plate that holds a profile to about 250 °C, with a thermocouple to check it |
| Soldering iron, multimeter, magnification | Assembly | |
| BNC cables, 50 Ω, male to male | Bias, STD, FAST, LED and generator sync | Five |
| 3.3 V supply | **Required whenever bias is applied** | The bench supply's third channel, or the I²C host |
| 3.3 V I²C host with a Qwiic connector | Current monitor, temperature, EEPROM | An ESP32 board; any 3.3 V microcontroller board works. The current monitor is used from the first bias on |
| 10× oscilloscope probe | [Checks before first power](../hardware/breakout/README.md#bench-procedure) | |

**Not yet:** an amplifier for single photons. Whether one is needed depends on the measured noise. It would go in line
on FAST, together with a limiter chosen for its input rating (see the
[protection notes](module-interface.md#6-protection-notes)).
