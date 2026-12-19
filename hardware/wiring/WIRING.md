# Gripper wiring (P1.1)

Files: `schematic.png` / `.svg` (circuit), `breadboard.png` / `.svg` (where every wire goes). `src/` holds the Python that draws them.

Pin map is shared with the firmware (`hardware/firmware/`). If you change a pin here, change it there too.

## Pin table

| Pico pin | GPIO / name | Goes to | Wire color | Breadboard spot (Pico in cols 8–27, USB left) |
|---|---|---|---|---|
| 36 | 3V3(OUT) | + rail (top) → INA219 VCC | red | col 12 row a → top + rail |
| 38 | GND | GND rail (top) | black | col 10 row a → top − rail |
| 33 | AGND | GND rail (top) | black | col 15 row a → top − rail |
| 22 | GP17, I2C0 SCL | INA219 SCL | yellow | col 26 row a → col 32 |
| 21 | GP16, I2C0 SDA | INA219 SDA | blue | col 27 row b → col 31 |
| 31 | GP26, ADC0 | feedback divider midpoint (R1 11 kΩ → servo white, R2 11 kΩ → GND) | green | col 17 row a → col 6 (R1 row b cols 2–6, R2 row d cols 6–3, black jumper col 3 → top GND rail, white wire into col 2) |
| 20 | GP15, PWM | servo orange (signal) | orange | col 27 row j |
| 19 | GP14 | optional abort button to GND (internal pull-up) | — | col 26 row i/j → bottom GND rail |
| — | onboard LED (GP25) | status | — | — |
| USB | — | Mac (power + serial) | — | — |

| INA219 pin | Goes to |
|---|---|
| VCC | 3.3 V rail (so its I2C pull-ups go to 3.3 V, safe for the Pico) |
| GND | GND rail |
| SCL / SDA | GP17 / GP16 |
| VIN+ (left screw of the terminal) | servo supply + |
| VIN− (right screw of the terminal) | SERVO V+ rail (bottom +) → servo red |
| VIN+ / VIN− header pins | leave empty: the screw terminal carries servo current better than breadboard contacts |
| address | 0x40 (A0, A1 open). Shunt 0.1 Ω (marked R100) → ±3.2 A range |

Board: Adafruit INA219 STEMMA QT. Header in row e, cols 29–34, left to right with the screw terminal facing you: VIN+ (29), VIN− (30), SDA (31), SCL (32), GND (33), VCC (34). Clones use other orders: always match the printed names.
The header ships loose: solder at least SDA, SCL, GND, VCC. (Or skip soldering and use a STEMMA QT to male-jumper cable: black GND, red VCC, blue SDA, yellow SCL.)

| Servo #1450 wire | Goes to |
|---|---|
| red (V+) | SERVO V+ rail (bottom +), i.e. after the shunt |
| brown (GND) | GND rail (bottom −) |
| orange (signal) | GP15 |
| white (feedback pot) | R1 11 kΩ → GP26, with R2 11 kΩ from GP26 to GND |

Grounds: supply −, servo brown, INA219 GND, Pico GND and AGND are one net (black bridge joins the top and bottom GND rails at col 62).

## Why it's wired this way
- **High-side shunt:** the INA219's 0.1 Ω shunt sits between supply + and servo red, so it sees only servo current, and the servo's ground stays solid.
- **Separate servo supply:** stall current spikes would brown out the Pico if it shared USB 5 V. Shared ground is still required: PWM and ADC voltages are measured against it.
- **11k/11k feedback divider (R1, R2):** halves the pot voltage, so GP26 stays well under 3.3 V even if the pot swings toward the 5 V supply. R1 also limits current into the ADC pin. Firmware multiplies back with `FEEDBACK_DIVIDER = 2.0` in `hardware/firmware/config.py`.
- **No bulk capacitor:** the final build runs without one on the 5 V 4 A supply, and the INA219 sees the servo current unsmoothed. If the Pico resets or SERVO V+ drops below 4.7 V during stalls, add 470–1000 µF, ≥10 V across the bottom rails (stripe to −). A big cap would blur the stall plateau, so don't go past ~1000 µF.

## Parts for this step
- Full-size breadboard (830 points), male–male jumpers (22 AWG solid is best for the servo power path)
- 2× 11 kΩ resistors (R1, R2: feedback divider)
- DC jack to screw-terminal adapter (or bench supply leads) for the 5–6 V supply
- Optional: 6 mm tactile button (abort), 100 nF ceramic (C2, ADC filter, normally not fitted)
- Multimeter. Bench supply with current limit for the stall test (makerspace)

## Build checklist

Do the two pre-checks on the bare servo, before it goes into the gripper. The wide pulse sweep can drive past the gripper's travel.

**Power order (every time, not just bring-up)**
- On: Pico USB first, then the servo supply.
- Off: servo supply first, then unplug USB.
- Why: the white feedback wire is powered from the servo supply. If the servo is on while the Pico is off, that voltage reaches GP26 and feeds the unpowered Pico through the ADC pin's protection diode. The 11 kΩ R1 keeps that current small, but don't rely on it.

**A. Build the low-voltage side (USB only, no servo supply)**
1. Place the Pico across the center gap, cols 8–27, USB pointing left. Check pin 1 (GP0) is bottom-left.
2. Check your rails: if the red/blue line has a break in the middle, bridge it.
3. Wire 3V3(OUT) → top +, GND and AGND → top −.
4. Place the INA219 header in row e, cols 29–34, terminal facing you. Wire VCC (col 34), GND (col 33), SCL (col 32 ← GP17), SDA (col 31 ← GP16).
5. Plug in USB. Run the I2C scan. Expect `[64]` (0x40). If empty: swap SDA/SCL, check VCC.

**B. Pre-check 1: feedback voltage (servo connected, white wire NOT in the board)**
6. Unplug USB. Add the servo power path: supply + → terminal left screw (VIN+), terminal right screw (VIN−) → bottom + rail, GND bridge at col 62, supply − → top GND rail.
7. Before powering: multimeter in continuity/ohms. Check bottom + rail to GND is not a short, and 3V3 rail to GND is not a short.
8. Plug servo red/brown into the bottom rails, orange into col 27 row j. Leave the white wire loose.
9. Plug in USB first, then power the supply at 5 V (repeat at 6 V if you'll run at 6 V). Command 1500 µs (center), then step out toward 500 µs and 2500 µs about 100 µs at a time. Stop early if the servo buzzes or hits its internal end stop.
10. At each end, measure the white wire to GND and record both values.
11. Turn the servo supply off. Fit the divider: R1 11 kΩ in row b, cols 2–6; R2 11 kΩ in row d, cols 6–3; black jumper from col 3 to the top GND rail. Plug the white wire into col 2. Check `FEEDBACK_DIVIDER = 2.0` in `hardware/firmware/config.py`. Power the supply back on and check the ADC count moves smoothly end to end.

**C. Pre-check 2: stall current (bench supply, current-limited)**
12. Bench supply at 5 V, current limit 1.5 A. Same wiring, supply into VIN+.
13. Stall the horn with a pair of pliers or a block, not your fingers. Start with stalls of 100–300 ms and let the servo rest between tries. Only lengthen toward 1–2 s once the short stalls look sane. Read the bench current display and the INA219 reading.
14. Record: stall current at 5 V (and 6 V if used), INA219 vs bench meter difference.
    - It must be under 3.2 A (INA219 range). Expected well under.
    - If the supply hits the 1.5 A limit (voltage drops), raise the limit to 2.5 A and repeat once.
    - If stall is above ~1.5 A: run the servo red/brown straight to wires off the terminal instead of through the breadboard rail, and use thicker wire. Breadboard contacts are rated about 1 A.
15. Use this number as a starting point for `STALL_MA` in firmware (the cutoff also needs the current to stay high for ~1 s, which is what separates a stall from a normal grasp spike). Tune it after the first labeled runs, since a firm grasp also draws high current.

**D. Done when**
- I2C scan shows 0x40, current reads low at idle (not zero: a servo holding position still draws some) and rises when the servo moves.
- Feedback ADC count follows the servo both ways, never saturates at 4095.
- Stall current and feedback voltages are written in `hardware/cad/dimensions.md` or the README.
