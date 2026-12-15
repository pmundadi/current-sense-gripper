"""Screwless servo housing for the two-finger rack-and-pinion gripper (#1450 servo).

My own part. It replaces the web design's screwed base_plate.
- 4 pegs drop into the rail base's existing 3.5 mm holes. They locate the
  housing and stop it twisting when the servo stalls.
- 4 snap hooks clip over the rail base's two short (40 mm) edges, so it needs no screws.
- The servo pocket is deliberately loose. Assemble with the gear meshed in
  both racks, then hot-glue the servo so the racks set the exact shaft position.

Frame (same as the original assembly): the rail base is 60 (x) by 40 (z),
its back face is at y = 0, it is 3.0 mm thick (to y = 3.0), and the gear axis
is at x = 30, z = 20. The servo sits at y < 0.
Output STL is rotated for printing: the bottom face is on the bed and the pegs and hooks point up.

Where each number comes from:
  [ADA]  Adafruit #1450 product page: body 11.58 x 22.75, 32.74 across the tabs
  [STEP] measured from gripper_v1.step: rail base geometry, and the SG90 model's
         tab height and shaft offset
  [ASSUMED] not published for the #1450. Taken from the SG90 model (same 9 g form factor)
Run: python servo_housing.py -> servo_housing.stl
"""
import numpy as np
import shapely.geometry as sg
import trimesh

# ---- Tweak these first -------------------------------------------------
GLUE_GAP = 0.40      # mm per side, loose pocket for hot glue
HOLE_COMP = 0.15     # mm per side, holes print ~0.3 mm small on this printer
PEG_D = 3.30         # mm, into 3.5 mm holes [STEP]; sand if tight
HOOK_T = 1.8         # mm, hook arm thickness (thinner = easier snap)
HOOK_LIP = 0.8       # mm, lip overlap onto the rail base front face
TAB_DROP = 1.0       # mm, shelf sits this much lower than the SG90 so you can shim up
# ---- Servo [ADA] / [ASSUMED] --------------------------------------------
BODY_L, BODY_W = 22.75, 11.58          # [ADA]
TAB_SPAN = 32.74                       # [ADA]
SHAFT_FROM_END = 6.1                   # [ASSUMED] SG90 model: 30.0 - 23.9
TAB_UNDERSIDE_Y = -8.05                # [ASSUMED] SG90 model tab underside
# ---- Rail base [STEP] ------------------------------------------------------
RB_X, RB_Z, RB_T, RB_R = 60.0, 40.0, 3.0, 10.0   # plate size, thickness, corner radius
AXIS = (30.0, 20.0)
PEGS = [(30 + sx * 15.5, 20 + sz * 8.0) for sx in (-1, 1) for sz in (-1, 1)]
HOOK_BANDS = [(12.4, 16.6), (23.4, 27.6)]        # z bands [STEP]: clear of the finger racks (z<11.8, z>28.2) and the center rail (z 17-23)
# ---- Housing -----------------------------------------------------------
SLAB_BOTTOM = -15.0
PEG_LEN = 2.5


def prism_xz(poly, y0, y1):
    """Extrude a polygon drawn in (x, z) from y0 to y1."""
    m = trimesh.creation.extrude_polygon(poly, y1 - y0)   # 2D x,y -> extrude +Z
    m.apply_transform([[1, 0, 0, 0], [0, 0, 1, y0], [0, 1, 0, 0], [0, 0, 0, 1]])
    m.fix_normals()   # the axis swap mirrors the mesh; this re-orients the faces
    return m


def box(x0, x1, y0, y1, z0, z1):
    return prism_xz(sg.box(x0, z0, x1, z1), y0, y1)


def rounded_rect(w, h, r):
    return sg.box(r, r, w - r, h - r).buffer(r, 32)


def hook(x_edge, side, z0, z1):
    """Arm runs up the outside of the end face; the lip clips over the rail base front at y = 3."""
    out = -side  # direction away from the part
    xin = x_edge + out * 0.2              # 0.2 mm gap between arm and part
    xout = xin + out * HOOK_T
    arm = box(min(xin, xout), max(xin, xout), SLAB_BOTTOM, RB_T + 1.4, z0, z1)
    foot = box(min(x_edge, xout), max(x_edge, xout), SLAB_BOTTOM, SLAB_BOTTOM + 3, z0, z1)
    # Lip profile in (x, y): flat underside at y = 3.1, ramp on top
    tip = x_edge + side * HOOK_LIP
    prof = sg.Polygon([(xin, RB_T + 0.1), (tip, RB_T + 0.1), (xin, RB_T + 1.4)])
    lip = trimesh.creation.extrude_polygon(prof, z1 - z0)
    lip.apply_translation([0, 0, z0])
    lip.fix_normals()
    return [arm, foot, lip]


slab = prism_xz(rounded_rect(RB_X, RB_Z, RB_R), SLAB_BOTTOM, 0.0)
parts = [slab]
for px, pz in PEGS:
    peg = trimesh.creation.cylinder(radius=PEG_D / 2, height=PEG_LEN, sections=48)
    peg.apply_transform([[1, 0, 0, px], [0, 0, 1, PEG_LEN / 2], [0, 1, 0, pz], [0, 0, 0, 1]])
    parts.append(peg)
for z0, z1 in HOOK_BANDS:
    parts += hook(0.0, +1, z0, z1)
    parts += hook(RB_X, -1, z0, z1)
solid = trimesh.boolean.union(parts, engine="manifold")

c = GLUE_GAP + HOLE_COMP
body_x0 = AXIS[0] - SHAFT_FROM_END
body_cx = body_x0 + BODY_L / 2
shelf_y = TAB_UNDERSIDE_Y - TAB_DROP
cuts = [
    # Body goes all the way through, so the #1450's unknown body length doesn't matter
    box(body_x0 - c, body_x0 + BODY_L + c, SLAB_BOTTOM - 1, 1, AXIS[1] - BODY_W / 2 - c, AXIS[1] + BODY_W / 2 + c),
    # Tab recess: the tabs rest on the shelf at shelf_y
    box(body_cx - TAB_SPAN / 2 - c, body_cx + TAB_SPAN / 2 + c, shelf_y, 1, AXIS[1] - BODY_W / 2 - c, AXIS[1] + BODY_W / 2 + c),
    # Wire channel out the bottom on the near-shaft end
    box(body_x0 - 12, body_x0, SLAB_BOTTOM - 1, SLAB_BOTTOM + 6, AXIS[1] - 3.5, AXIS[1] + 3.5),
]
housing = trimesh.boolean.difference([solid] + cuts, engine="manifold")
assert housing.is_watertight

if __name__ == "__main__":
    housing.export("servo_housing_assembly_frame.stl")
    p = housing.copy()                     # print frame: y up, bottom on the bed
    p.apply_transform([[1, 0, 0, 0], [0, 0, 1, 0], [0, 1, 0, -SLAB_BOTTOM], [0, 0, 0, 1]])
    p.export("servo_housing.stl")
    print("print size", p.extents.round(1), "mm, volume", round(p.volume / 1000, 1), "cm3")
    print("shelf at y", shelf_y, "| pocket", round(BODY_L + 2 * c, 2), "x", round(BODY_W + 2 * c, 2))
