# Phase 3: sim vs real (2026-12-11)

Run `python analysis/compare.py`. Data: 34 real runs (real_grasp_015 left out, see below) and 90 sim runs.
Both log current in mA and run the same firmware logic, so traces are compared raw, with no scaling.
Figures: `analysis/figures/p3_traces.png` (P3.1), `analysis/figures/p3_features.png` (P3.2).
Sim runs before the P3.3 tune are in `data/sim_old_dec11/`, before the finger-give fit in `data/sim_old_dec10/`.

**Provisional:** every angle uses the Dec 9 pot calibration, which treated the printed blocks as exactly their
CAD widths. Absolute angles and widths are unconfirmed until the blocks and gaps are measured with calipers.

**Not a validation:** every fitted sim parameter (finger slack + spring, KP, and the three P3.3 parameters
below) was fitted to these same real runs, 15 mm included. Small errors here mean the fit worked, not
that the sim predicts new cases. A real check needs new runs the fit never saw.

## P3.3 tuning
| Step | Changed | Fixed |
|---|---|---|
| Dec 11 finger-give fit | 0.63 mm slack + 22 kN/m spring per finger, KP 1.0 | Stop angles: +6 to +10 deg off -> within 1.7 deg |
| Dec 11 P3.3 tune | GEAR_DAMPING 0 -> 0.0045 N*m*s/rad, ARMATURE 1e-3 -> 5e-4, NO_LOAD_SPEED 10 -> 15 rad/s | Contact timing, current while closing, closing speed |

Why each: the sim had no gearbox friction, so it drew ~185 mA while closing freely vs ~245 real. The motor
inertia (a guess) made the fingers bounce on the finger give, so the firmware confirmed contact 70-140 ms late.
Raising NO_LOAD_SPEED offsets the speed lost to the new friction (top speed now ~620 deg/s, real ~615).
Constant (Coulomb) friction also fit, but left the sim stuck off target after an empty close, drawing ~40 mA
for a second (real 6 mA), so speed-proportional friction was used.

Sim minus real, before -> after the tune:
| | contact time (ms) | closing speed (deg/s) | current closing (mA) | peak current (mA) | hold current (mA) | stop angle (deg) |
|---|---|---|---|---|---|---|
| empty | +115 -> -42 | -54 -> -5 | -59 -> +12 | +214 -> +33 | +1 -> 0 | -0.7 -> -0.6 |
| 9 mm | +138 -> +29 | -74 -> -13 | -63 -> +11 | +135 -> +133 | +64 -> +74 | -0.8 -> -1.4 |
| 15 mm | +117 -> +36 | -109 -> -29 | -70 -> +8 | -7 -> -8 | -15 -> -9 | +1.7 -> +1.2 |
| 21 mm | +81 -> +33 | -71 -> +13 | -57 -> +15 | -16 -> -16 | -29 -> -16 | +1.5 -> +0.6 |
| jam | +69 -> +22 | +38 -> +107 | n/a | -23 -> -23 | -119 -> -103 | -0.3 -> -0.7 |

All 90 sim runs are still classified right by the real 16-73 deg window.

## Still doesn't match
1. **Hold current trend is backwards.** Real 164 / 208 / 206 / 281 mA (9 / 15 / 21 mm / jam), sim
   237 / 199 / 190 / 178. For the jam, most of the gap is spring-back: the real fingers sit 5.2 deg from the
   hold command vs 3.1 in sim, so the servo pushes harder. The taped spacer is probably softer than the sim's
   rigid one (not measured). For 9 mm the spring-back matches but the real servo draws less; no explanation yet.
2. **Jam closing speed** is now too fast in sim (+107 deg/s). The jam stops after 16 deg, so this is the
   start of the stroke, where the sim now accelerates faster than real (lower inertia).
3. **Peak current on 9 mm** is ~610 mA in sim vs 476 real. The sim always peaks at its stall cap when it hits
   something; real stalls range 476-633 mA.
4. **20 ms current pulses.** While holding, the real servo switches between ~0 and ~600 mA once per 20 ms PWM
   frame. The sim gives a smooth average. Means are comparable; single samples are not. The firmware averages
   8 samples (40 ms, two frames), so its thresholds see the mean.
5. **No deadband.** The real servo stops driving when it's close enough to the target; the sim is a pure
   proportional controller.

## Suspect run
real_grasp_015 (15 mm): contact at 50.3 deg vs 40.3-41.0 for the other four, and almost no hold current.
Kept in the data, left out of the statistics. Cause unknown.
