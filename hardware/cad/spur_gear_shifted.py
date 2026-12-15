"""Replacement pinion for the web two-finger gripper, adapted to the #1450.

Why this exists: in the original design the racks' pitch lines sit ~0.48 mm
further from the gear axis than the gear's pitch circle (built-in slack for
printing). Teeth only overlap ~0.9 mm out of a 1.4 mm working depth, so a small
servo-shaft offset or an undersized print and the teeth skip.

Fix: same module, same tooth count (so finger travel and force are unchanged),
but a POSITIVE PROFILE SHIFT. The teeth are cut further out on the same pitch
circle, so they reach deeper into the racks. Simply scaling the gear would
change the module and the teeth would not mesh with the racks.

Run: python spur_gear_shifted.py -> spur_gear_shifted.stl + .step
"""
import math
import numpy as np
import shapely.geometry as sg
import shapely.ops as so
import trimesh

MODULE = 0.7          # mm, measured from the rack: tooth pitch 2.20 mm = pi * m
TEETH = 24            # same as original -> pitch radius 8.4 mm
PRESSURE_DEG = 20.0
SHIFT_X = 0.5         # profile shift coefficient; moves teeth out by x*m = 0.35 mm
BACKLASH = 0.10       # mm, thinned off each tooth for printed-gear clearance
THICK = 4.0           # mm, same as original gear (matches rack width)
# Hub: same as the original until the horn-stub pocket is added (see below)
BORE_D = 5.0          # mm, original 5 mm counterbore for the servo spline
BORE_DEPTH = 3.0      # mm, from the servo side
SCREW_D = 2.0         # mm, center screw through-hole
# Horn stub pocket (fill in from calipers, then set USE_HORN_POCKET = True)
USE_HORN_POCKET = False
STUB_RADIUS = 5.5     # mm, center to the cut end of each horn arm
STUB_ARM_W = 4.0      # mm, arm width
STUB_HUB_D = 7.0      # mm, horn hub diameter
STUB_DEPTH = 1.6      # mm, horn thickness
FIT = 0.2             # mm, clearance per side on the pocket
MIN_WALL = 1.5        # mm, plastic between pocket and tooth roots


def involute_tooth_outline():
    m, z, a = MODULE, TEETH, math.radians(PRESSURE_DEG)
    r = m * z / 2
    rb = r * math.cos(a)
    ra = r + m * (1 + SHIFT_X)          # tip radius
    rf = r - m * (1.25 - SHIFT_X)       # root radius
    inv = lambda t: math.tan(t) - t
    # Half tooth thickness angle at the pitch circle, with shift and backlash
    half = (math.pi / 2 + 2 * SHIFT_X * math.tan(a) - BACKLASH / m) / z
    pts = []
    for k in range(z):
        c = 2 * math.pi * k / z
        flank = []
        for rr in np.linspace(max(rb, rf), ra, 12):
            t = math.acos(rb / rr)
            phi = half + inv(a) - inv(t)    # angle of the flank point from tooth center
            flank.append((rr, phi))
        right = [(rr * math.cos(c - p), rr * math.sin(c - p)) for rr, p in flank]
        left = [(rr * math.cos(c + p), rr * math.sin(c + p)) for rr, p in reversed(flank)]
        root_r = (rf * math.cos(c - flank[0][1]), rf * math.sin(c - flank[0][1]))
        root_l = (rf * math.cos(c + flank[0][1]), rf * math.sin(c + flank[0][1]))
        pts += [root_r] + right + left + [root_l]
    return sg.Polygon(pts), r, ra, rf


def horn_pocket():
    hub = sg.Point(0, 0).buffer(STUB_HUB_D / 2 + FIT, 64)
    arms = [sg.box(-STUB_RADIUS - FIT, -STUB_ARM_W / 2 - FIT,
                   STUB_RADIUS + FIT, STUB_ARM_W / 2 + FIT)]
    arms.append(trimesh.transformations and sg.box(-STUB_ARM_W / 2 - FIT, -STUB_RADIUS - FIT,
                                                    STUB_ARM_W / 2 + FIT, STUB_RADIUS + FIT))
    return so.unary_union([hub] + arms)


gear2d, r, ra, rf = involute_tooth_outline()
assert gear2d.is_valid, "tooth outline self-intersects"
gear = trimesh.creation.extrude_polygon(gear2d, THICK)
cut = [trimesh.creation.cylinder(radius=SCREW_D / 2, height=THICK + 2, sections=48)]
if USE_HORN_POCKET:
    assert STUB_RADIUS + FIT + MIN_WALL <= rf, "horn stub too long for this gear"
    p = trimesh.creation.extrude_polygon(horn_pocket(), STUB_DEPTH + 1)
    p.apply_translation([0, 0, -1])
    cut.append(p)
else:
    b = trimesh.creation.cylinder(radius=BORE_D / 2, height=BORE_DEPTH + 1, sections=64)
    b.apply_translation([0, 0, (BORE_DEPTH - 1) / 2])
    cut.append(b)
part = trimesh.boolean.difference([gear] + cut, engine="manifold")
assert part.is_watertight
part.export("spur_gear_shifted.stl")
print(f"pitch r {r:.2f}  tip r {ra:.2f}  root r {rf:.2f}  (original: 8.40 / 9.10 / 7.52)")
