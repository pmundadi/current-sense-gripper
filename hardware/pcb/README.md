# Gripper carrier PCB (P1.6), rev C

**Do not order this board until the breadboard build (P1.1–P1.4) works.** The PCB copies the breadboard exactly, so any wiring mistake found on the breadboard has to be fixed here first. The breadboard is now proven; this board matches its final wiring.

**Rev C (2026-12-19):** matches the final breadboard. C1 (1000 µF) removed from the board. R1 and R2 are both 11 kΩ and fitted: an 11k/11k feedback divider, `FEEDBACK_DIVIDER = 2.0` in firmware. PCB-only extras removed so the board has exactly the breadboard circuit: servo-power LED D1 + R4, status LED D2 + R5 on GP13, and the empty C2 ADC-filter footprint. What's left beyond the breadboard is only mechanical: sockets for the Pico and INA219, J1 screw terminal (replaces the supply wires), J2 header (the servo plug), 4 × M3 mounting holes.

**Rev B (2026-12-08):** the INA219 is the Adafruit STEMMA QT version. Its header reads VIN+ VIN- SDA SCL GND VCC, the reverse of the old #904 order. It plugs in rotated 180°, so its body hangs down over the marked area. The socket moved to the top edge so the body lands in a clear ~22 × 21 mm area. The socket's net order is unchanged.

2-layer, 94 × 60 mm, all through-hole, 4 × M3 holes. ERC: 0 errors, 0 warnings. DRC: 0 violations, schematic parity clean (`docs/erc.rpt`, `docs/drc.rpt`).

## Files
| Path | What |
|---|---|
| `kicad/` | KiCad 9 project: open `gripper_pcb.kicad_pro` |
| `fab/gripper_pcb_gerbers.zip` | Gerbers + Excellon drill files, ready for JLCPCB/PCBWay/OSH Park |
| `fab/gripper_pcb_bom.csv` | BOM |
| `docs/` | Schematic PDF/PNG, top/bottom layout PNGs, 3D board render, ERC/DRC reports |
| `src/` | Python that generates the schematic and the board. `sh src/kc.sh 'sh /w/src/build.sh && sh /w/src/export.sh'` rebuilds everything (needs Docker) |

## Pin map (same as `hardware/wiring/WIRING.md` and firmware `config.py`)
| Pico | Net | Goes to |
|---|---|---|
| GP15 (pin 20) | SERVO_PWM | J2 pin 3 (orange) |
| GP26/ADC0 (pin 31) | FB_ADC | R1 11 kΩ → J2 pin 4 (white), R2 11 kΩ to GND |
| GP16 (pin 21) / GP17 (pin 22) | I2C SDA / SCL | INA219 breakout, 0x40 |
| 3V3(OUT) (pin 36) | +3V3 | INA219 VCC |
| GP14 (pin 19) | ABORT_N | SW1 to GND (internal pull-up). Optional, same as S1 on the breadboard |
| all GND + AGND | GND | GND pour, both layers |

VSYS and VBUS are not connected. The Pico runs from USB only, so the servo supply can't back-feed the Mac.

## Power path and why
J1 (+) → INA219 VIN+ → 0.1 Ω shunt → VIN− → J2 pin 2 (servo red). GND returns through J2 pin 1 → J1 (−). No bulk capacitor, same as the breadboard.
- Servo power traces are 2.0 mm on 1 oz copper (about 4 A for a 20 °C rise), plus a 2.0 mm bottom-layer GND return and GND pours on both layers. These pads connect solidly to the pour, with no thermal spokes.
- The current limit is the connectors, not the copper. 2.54 mm headers and sockets are rated about 3 A per pin, and the INA219 range is ±3.2 A. If stall current measures above ~2.5 A, use the breakout's own screw terminal for VIN+/VIN− and leave socket pins 5–6 empty.

## Design choice: INA219 breakout in a socket, not a bare chip
It's the same STEMMA QT board and the same calibration as the breadboard, so firmware and data carry over unchanged. It's hand-solderable (the bare INA219 is SOT-23/SOIC), and the breakout can move back to the breadboard. Cost: two extra connector contacts in the current path, and dependence on the breakout's pin order.

## Check before soldering
1. **Breakout orientation.** Solder its header with the pins pointing down out of the bottom (components up). The silkscreen labels over the socket read VCC GND SCL SDA V− V+ from left to right. Hold the breakout over the socket so its printed pin names line up with those labels, and check that its body sits inside the "breakout body over this area" box. If the names only line up with the body pointing up off the board, don't plug it in. Tell me, because then the order needs remapping.
2. **Servo plug orientation.** J2 reads FB, SIG, V+, GND from left to right (pin 1, GND, is the square pad on the right). Brown goes on GND.
3. **R1/R2.** Both 11 kΩ (brown-brown-orange), both fitted. `FEEDBACK_DIVIDER = 2.0` in firmware.
4. **No reverse-polarity protection.** A reversed supply on J1 will damage the servo and the INA219. The `+` is marked on the silkscreen.

## Parts beyond the breadboard kit
2× 1×20 female headers (2.54 mm), 1× 1×6 female header, 1× 1×4 male header, Phoenix MKDS 1,5/2-5.08 (or a compatible 5.08 mm 2-pin screw terminal), 6 mm tactile switch (optional), 2× 11 kΩ resistors.
