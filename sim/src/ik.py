import csv
import os
import mujoco
import numpy as np

MODEL_PATH = "sim/models/arm/arm.xml"   # not in the repo, see README "Arm model"
ARM_JOINTS = [f"Revolute_{i}" for i in range(1, 7)]
N_TARGETS = 50
DAMPING = 0.05      # bigger = smoother but slower near awkward poses
TOL = 1e-3          # 1 mm goal
ITERS_PER_TRY = 200
MAX_TRIES = 10      # random restarts when the solver gets stuck
SEED = 0
MIN_Z = 0.01       # targets must be at least 1 cm above the floor

model = mujoco.MjModel.from_xml_path(MODEL_PATH)
data = mujoco.MjData(model)
rng = np.random.default_rng(SEED)

def jid(name):
    return mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, name)

def sid(name):
    return mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_SITE, name)

joints = [jid(n) for n in ARM_JOINTS]
qadr = np.array([model.jnt_qposadr[j] for j in joints])   # slots in qpos
dadr = np.array([model.jnt_dofadr[j] for j in joints])    # columns in the Jacobian
lo = model.jnt_range[joints, 0]
hi = model.jnt_range[joints, 1]
tips = [sid("left_jaw_tip"), sid("right_jaw_tip")]

def grip_point():
    # Midpoint between the two jaw tips: where an object would sit
    return (data.site_xpos[tips[0]] + data.site_xpos[tips[1]]) / 2

def grip_jacobian():
    # Each row is x/y/z; each column says how far the point moves per radian of one joint
    J = np.zeros((3, model.nv))
    for s in tips:
        jacp = np.zeros((3, model.nv))
        mujoco.mj_jacSite(model, data, jacp, None, s)
        J += jacp / 2
    return J[:, dadr]   # keep only the 6 arm joints, not the jaws

def set_arm(q):
    data.qpos[qadr] = q
    mujoco.mj_forward(model, data)

# Reachable targets: run FK on random joint angles and keep the positions,
# skipping any that end up below the floor (the real arm would hit the table)
targets, rejected = [], 0
while len(targets) < N_TARGETS:
    mujoco.mj_resetData(model, data)
    set_arm(rng.uniform(lo, hi))
    p = grip_point().copy()
    if p[2] < MIN_Z:
        rejected += 1
        continue
    targets.append(p)
print(f"Generated {N_TARGETS} targets above z={MIN_Z} m (skipped {rejected} below it)")

def solve(target, q):
    set_arm(q)
    for it in range(ITERS_PER_TRY):
        err = target - grip_point()
        if np.linalg.norm(err) < TOL:
            break
        J = grip_jacobian()
        # Damped least squares: dq = J^T (J J^T + lambda^2 I)^-1 err
        dq = J.T @ np.linalg.solve(J @ J.T + DAMPING**2 * np.eye(3), err)
        q = np.clip(q + dq, lo, hi)   # never leave the joint limits
        set_arm(q)
    return q, np.linalg.norm(target - grip_point()), it + 1

rows = []
for t_idx, target in enumerate(targets):
    mujoco.mj_resetData(model, data)
    q0 = np.zeros(len(joints))
    total = 0
    for attempt in range(1, MAX_TRIES + 1):
        q, final, iters = solve(target, q0)
        total += iters
        if final < TOL:
            break
        q0 = rng.uniform(lo, hi)   # stuck: restart from a random pose
    ok = final < TOL
    at_limit = [ARM_JOINTS[i] for i in range(len(q)) if np.isclose(q[i], lo[i]) or np.isclose(q[i], hi[i])]
    print(f"target {t_idx}: {np.round(target, 3)} -> error {final*1000:.3f} mm, "
          f"{attempt} tries, {total} iters {'OK' if ok else 'FAILED'}"
          + (f"  joints at limit: {at_limit}" if at_limit else ""))
    rows.append([t_idx, *np.round(target, 4), round(final * 1000, 4), attempt, total, ok, *np.round(q, 4)])

os.makedirs("sim/out", exist_ok=True)
with open("sim/out/ik_results.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["target", "x", "y", "z", "error_mm", "tries", "iters", "converged", *ARM_JOINTS])
    w.writerows(rows)
print("Saved sim/out/ik_results.csv")
