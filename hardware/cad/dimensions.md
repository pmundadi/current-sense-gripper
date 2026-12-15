# Gripper dimensions (two-finger rack-and-pinion, #1450 servo)

Updated 2026-12-05 (test blocks revised the same day). Replaces the hinged-jaw sheet (kept as `dimensions_hinged_old.md`).
**Every number marked (CAD) or (plan) is unverified until measured on the printed parts.**
`sim/src/gripper_sim.py` uses the same numbers; change both together.

## How it works
One #1450 servo turns a 24-tooth spur gear. The gear drives two racks, one per finger, in opposite directions, so both fingers close by the same amount and the object stays centered.

- Gap = 2 x pitch radius x servo angle (radians). 0 deg = fingers touching.
- Always command "fully closed" and let the object stop the fingers.

## Mechanism
| Item | Value | Source |
|---|---|---|
| Gear | 24 teeth, module ~0.7, OD 18.2 mm, 4 mm thick | CAD |
| Pitch radius | 8.4 mm | CAD |
| Gripper angle used | ~10 to 100 deg (3 to 29.3 mm) | extrapolated from Dec 9 block contacts |
| Servo travel | ~160 deg over 500-2500 us (0.082 deg/us); the gripper uses ~90 deg of it | from the Dec 9 slope |
| Max gap | 29.3 mm at 100 deg (~1597 us) | 2 x 8.4 mm x 1.745 rad; pulse extrapolated, check with calipers |
| Finger stroke | ~14.7 mm each | 8.4 mm x 1.745 rad |
| CAD finger open range | 46 mm (would need 156 deg, the servo can't reach it) | CAD |
| Jaw plate | 33.5 mm wide, 8 mm thick, ~36.5 mm tall above rail top | CAD |
| Rail base top | 60 x 40 mm | CAD |
| Stall force | ~10.7 N per finger before rack friction (0.18 N*m / 8.4 mm / 2) | datasheet |
| Rack friction | 0.3 N per rack (guess; measure by pushing a finger with the servo unpowered) | sim |

## Angle to gap
Pulse = 375 + 12.2 x angle: a straight line through the Dec 9 block contacts (9/15/21 mm at 750/1000/1250 us, +/-15 us, assuming the blocks are exactly their CAD widths). Only those three rows are measured; the rest are extrapolated. A hand-set 30 mm gap read ~1796 us, not the ~1625 us the line predicts, so the open end is unconfirmed until checked with calipers.

| Gap (mm) | Servo angle (deg) | Pulse (us) |
|---|---|---|
| 0 | 0 | ~375 (below the 500 us limit, never reached) |
| 3 | 10 (closest the fingers get) | 500, extrapolated |
| 5.3 | 18 (grasp window bottom) | ~595 |
| 9 | 31 (block A) | 750, measured |
| 15 | 51 (block B) | 1000, measured |
| 21 | 72 (block C) | 1250, measured |
| 24.0 | 82 (grasp window top) | ~1375 |
| 27 | 92 (jam post) | ~1500 |
| 29.3 | 100 (fully open) | ~1597, extrapolated |

## Test objects (plan)
Rectangular PLA blocks, 100% infill. Grip width is the first number; the 30 x 30 mm face sits flat against the 33.5 x 36 mm jaw, centered.

| Object | Width x depth x height | Mass (approx.) | Expected stop | Label |
|---|---|---|---|---|
| Block A | 9 x 30 x 30 mm | ~10 g | ~31 deg | grasp (train) |
| Block B | 15 x 30 x 30 mm | ~17 g | ~51 deg | grasp (held out) |
| Block C | 21 x 30 x 30 mm | ~23 g | ~72 deg | grasp (train) |
| Jam post | Fixed post that stops one finger at a 27 mm gap (13.5 mm from center) | | ~92 deg | jam |
| Nothing | | | ~10 deg (3 mm, the 500 us limit) | empty |

Margins: block A stops ~13 deg above the window bottom (18 deg), block C ~10 deg below the top (82 deg), and the jam post ~10 deg above the top.
Sim stops land about 1 deg short of these because the jaws sink slightly into the block.
B only tests interpolation between known sizes. Off-center, soft or odd-shaped objects are a later test.

## Test setup
- The gripper is held or clamped with the fingers pointing down over a flat table. The blocks rest on the table, not on the gripper.
- Fingertips sit ~3 mm above the table so they never drag on it. Dragging adds friction that shows up as current.
- A 30 mm tall block leaves only ~6.5 mm between its top and the rail base. Set the height so the block can't touch the rail base when the fingers close.
- Center each block between the fingers, with its 30 x 30 mm face against the jaws.
- (The sim draws the gripper upright with the block resting on the rail. The finger contact is the same; only the support differs.)

## Measure first (when the parts arrive)
1. Gear: count teeth, measure OD with calipers. Pitch radius = module x teeth / 2.
2. Command 0, 25, 50, 75, 100 deg. Measure the gap at each with calipers. Save an angle -> gap table (and the pot ADC reading at each, P1.4).
3. Weigh and measure each printed block; record the measured width, not the CAD width.
4. Check the jam post stops the fingers at the same angle every time.
5. Put the measured values into `gripper_sim.py`, rerun it, and update this sheet.
