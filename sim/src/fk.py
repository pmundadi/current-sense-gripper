import os
import mujoco
import numpy as np
import matplotlib
matplotlib.use("Agg")  # save to a file instead of opening a window
import matplotlib.pyplot as plt

MODEL_PATH = "sim/models/arm/arm.xml"   # not in the repo, see README "Arm model"
SWEEP_JOINT = "Revolute_2"   # the joint to sweep; try others later
STEPS = 50

model = mujoco.MjModel.from_xml_path(MODEL_PATH)
data = mujoco.MjData(model)

def name(obj, i):
    return mujoco.mj_id2name(model, obj, i)

# 1. Which joint does each actuator really drive?
print("Actuator -> joint:")
for i in range(model.nu):
    if model.actuator_trntype[i] == mujoco.mjtTrn.mjTRN_JOINT:
        target = name(mujoco.mjtObj.mjOBJ_JOINT, model.actuator_trnid[i, 0])
    else:
        target = f"(not a joint, transmission type {model.actuator_trntype[i]})"
    print(f"  {name(mujoco.mjtObj.mjOBJ_ACTUATOR, i)} -> {target}")

# 2. The "hand" is the body the jaw joints hang off
jaw_joints = [j for j in range(model.njnt) if "jaw" in (name(mujoco.mjtObj.mjOBJ_JOINT, j) or "")]
hand = model.body_parentid[model.jnt_bodyid[jaw_joints[0]]]
print("Hand body:", name(mujoco.mjtObj.mjOBJ_BODY, hand))
print("Sites in model:", [name(mujoco.mjtObj.mjOBJ_SITE, s) for s in range(model.nsite)] or "none")

# 3. Sweep one joint, everything else at zero, record the hand position
jid = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, SWEEP_JOINT)
adr = model.jnt_qposadr[jid]          # where this joint lives inside qpos
lo, hi = model.jnt_range[jid]
angles = np.linspace(lo, hi, STEPS)

positions, radii = [], []
for q in angles:
    mujoco.mj_resetData(model, data)
    data.qpos[adr] = q
    mujoco.mj_forward(model, data)     # compute positions, no physics step
    positions.append(data.xpos[hand].copy())
    radii.append(np.linalg.norm(data.xpos[hand] - data.xanchor[jid]))
positions = np.array(positions)

print(f"\nSweeping {SWEEP_JOINT} from {lo:.2f} to {hi:.2f} rad")
for k in (0, STEPS // 2, STEPS - 1):
    x, y, z = positions[k]
    print(f"  angle {angles[k]:+.2f} -> hand at x={x:+.3f} y={y:+.3f} z={z:+.3f} m")

# Self-check: turning one joint moves the hand on a circle around it,
# so the hand-to-joint distance should never change.
print(f"Distance hand-to-joint: min {min(radii):.6f} m, max {max(radii):.6f} m (should match)")

os.makedirs("sim/out", exist_ok=True)
for axis, col in zip("xyz", range(3)):
    plt.plot(angles, positions[:, col], label=axis)
plt.xlabel(f"{SWEEP_JOINT} angle (rad)")
plt.ylabel("hand position (m)")
plt.title(f"Forward kinematics: sweeping {SWEEP_JOINT}")
plt.legend()
plt.savefig("sim/out/fk_sweep.png", dpi=150)
print("Saved plot to sim/out/fk_sweep.png")
