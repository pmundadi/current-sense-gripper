"""P1.7 threshold classifier: one grip cycle -> grasp / empty / jam.

Pure Python, no ROS, so it can be unit-tested on its own.

Input is what the firmware already reports about a grip cycle:
  - the `contact` event's angle (where the fingers stopped), or None if there was no contact
  - the `run_end` result: contact | no_contact | stall_cutoff | hard_max | abort

Rule (same label table as the sim, PROJECT.md):
  contact inside the grasp window     -> grasp  (stopped where a test block would stop them)
  contact outside the window          -> jam    (stopped somewhere no block should be)
  no contact, but a safety trip       -> jam    (something stalled it before contact was confirmed)
  no contact, no trip                 -> empty  (fingers closed all the way)
Where the fingers stopped decides the label. A stall trip AFTER contact (squeezing too
hard while holding) is a force problem, not a different object, so it doesn't change it.

The test blocks are 9, 15 and 21 mm wide (x 30 x 30 mm, hardware/cad/dimensions.md).
Gap = 2 x 8.4 mm x angle (rad), so they stop at ~31, ~51 and ~72 deg, each at least
~10 deg inside the 18-82 deg window. Re-check against measured stop angles once the
real blocks are printed (P1.4).
"""

GRASP_MIN_DEG = 18.0
GRASP_MAX_DEG = 82.0

# The real gripper's contact angles read 6-10 deg lower than the block geometry, because the
# fingers flex at full push. Set from the 2026-12-11 runs without the 15 mm block
# (analysis/classify_real.py): 9 mm stops at ~22, 21 mm at ~62, the 27 mm jam at ~84 deg.
# The 18-82 window above still fits sim and mock, which barely flex.
REAL_GRASP_MIN_DEG = 16.0
REAL_GRASP_MAX_DEG = 73.0


def classify(result, contact_deg, lo=GRASP_MIN_DEG, hi=GRASP_MAX_DEG):
    if result == "abort":
        return "aborted"
    if contact_deg is None:
        return "jam" if result in ("stall_cutoff", "hard_max") else "empty"
    return "grasp" if lo <= contact_deg <= hi else "jam"
