"""P2.5 sim logger: run the gripper sim many times per label and save one CSV per run.

Run from the project root:
    python sim/src/sim_logger.py

Firmware in the loop (Dec 11): each run is driven by the REAL firmware state machine
(hardware/firmware/gripper_logic.py + config.py, the same code the Pico runs), with the
MuJoCo gripper as the plant instead of the servo. Every 5 ms the firmware gets a pot count
and a current reading and decides the next pulse, exactly as on the Pico:
open 500 ms -> close command -> contact (current high AND pot stopped) -> hold at the
contact angle -> release. So sim and real runs go through the same logic and timing.

What the plant adds on top of gripper_sim.py:
  - INA219 current from the servo torque (gripper_sim.servo_current_ma)
  - the pot error: motor current lifts the servo's ground, so the pot reads
    POT_COUNTS_PER_MA counts high per mA (measured Dec 10, config.py)
  - the pot count comes from the angle through the same calibration table the real logger
    uses (hardware/calibration/pot_cal.json), and meas_deg is computed exactly like the real
    logger: calibrate.fix_pot() then calibrate.raw_to_deg().

CSV columns (shared with the real logger, data/SCHEMA.md):
    t_ms, cmd_deg, meas_deg, meas_raw, effort, effort_unit, label, run_id, source
Since Dec 11 sim runs fill meas_raw (simulated pot count) and log effort in mA, like real runs.
The servo torque (N*m) goes in the per-run JSON and summary.csv instead.

Each run varies: block width (+/-0.3 mm), jaw friction, rail friction, servo strength,
spacer width. Grasp runs cycle through the 9 / 15 / 21 mm blocks.
"""
import csv
import json
import os
import sys

import mujoco
import numpy as np

import gripper_sim as g   # model builder, finger give, current model

ROOT = os.getcwd()        # run from the project root
sys.path.insert(0, os.path.join(ROOT, "hardware", "firmware"))
sys.path.insert(0, os.path.join(ROOT, "analysis"))
import config as C                                   # noqa: E402  same numbers as the Pico
from gripper_logic import Gripper                    # noqa: E402  same state machine
import calibrate                                     # noqa: E402  same pot conversion

RUNS_PER_LABEL = 30
SEED = 0
OUT_DIR = "data/sim"
CAL_FILE = os.path.join(ROOT, "hardware", "calibration", "pot_cal.json")
COLUMNS = ["t_ms", "cmd_deg", "meas_deg", "meas_raw", "effort", "effort_unit",
           "label", "run_id", "source"]
MAX_RUN_MS = 8000         # safety: give up if the firmware never ends the run

# How much each run varies from the nominal values in gripper_sim.py
BLOCK_PRINT_ERROR = 0.0003   # m; printed blocks are off by 0.1-0.3 mm (spec P1.5)
FRICTION_SPREAD = 0.2        # +/-20% jaw face friction
RAIL_FRICTION_SPREAD = 0.5   # +/-50%: printed racks bind more on some runs than others
TORQUE_SPREAD = 0.1          # +/-10%: servos differ, supply voltage sags
JAM_GAP_SPREAD = 0.0003      # m; spacer width tolerance

rng = np.random.default_rng(SEED)
NOMINAL = dict(friction=g.FRICTION, rail=g.RAIL_FRICTION, torque=g.STALL_TORQUE, jam_gap=g.JAM_GAP)
with open(CAL_FILE) as f:
    CAL = json.load(f)
K_POT = C.POT_COUNTS_PER_MA


def vary(nominal, spread):
    return nominal * rng.uniform(1 - spread, 1 + spread)


def deg_to_pot(deg):
    """Inverse of calibrate.raw_to_deg: true angle -> pot count with no current flowing."""
    pts = sorted(CAL["table"], key=lambda p: p["deg"])
    xs = np.array([p["deg"] for p in pts])
    ys = np.array([p["pot_raw"] for p in pts])
    if xs[0] <= deg <= xs[-1]:
        return float(np.interp(deg, xs, ys))
    fit = CAL["fit"]
    return (deg - fit["deg_at_zero"]) / fit["deg_per_count"]


def parse_event(line):
    _, t, name, value = line.strip().split(",", 3)
    return [float(t), name, value]


def simulate(label, width):
    if width:
        g.GRASP_BLOCK = width + rng.uniform(-BLOCK_PRINT_ERROR, BLOCK_PRINT_ERROR)
    g.FRICTION = vary(NOMINAL["friction"], FRICTION_SPREAD)
    g.RAIL_FRICTION = vary(NOMINAL["rail"], RAIL_FRICTION_SPREAD)
    g.STALL_TORQUE = vary(NOMINAL["torque"], TORQUE_SPREAD)
    g.JAM_GAP = NOMINAL["jam_gap"] + rng.uniform(-JAM_GAP_SPREAD, JAM_GAP_SPREAD)
    params = dict(width_mm=round(g.GRASP_BLOCK * 1000, 3) if label == "grasp" else
                  round(g.JAM_GAP * 1000, 3) if label == "jam" else None,
                  friction=g.FRICTION, rail_friction=g.RAIL_FRICTION, stall_torque=g.STALL_TORQUE)

    model = mujoco.MjModel.from_xml_string(g.build_xml(label))
    data = mujoco.MjData(model)                       # loads fully open
    pin = model.joint("pinion")
    qadr, dadr = pin.qposadr[0], pin.dofadr[0]
    kp = model.actuator_gainprm[0, 0]
    substeps = round(1 / (C.LOOP_HZ * model.opt.timestep))   # physics steps per 5 ms loop

    fw = Gripper(sensor_ok=True)
    events = [parse_event(e) for e in fw.handle_command("run") if e.startswith("E,")]
    rows, torques, now = [], [], 0.0
    data.ctrl[0] = g.OPEN_ANGLE
    while now < MAX_RUN_MS:
        # ---- plant: 5 ms of physics with the pulse the firmware is sending ----
        pulse = fw.pulse_us()
        limp = pulse == 0
        model.actuator_gainprm[0, 0] = 0.0 if limp else kp
        model.actuator_biasprm[0, 1] = 0.0 if limp else -kp
        if not limp:   # the real servo's angle for this pulse (Dec 9 calibration)
            data.ctrl[0] = np.radians((pulse - g.PULSE_AT_0_DEG) / g.US_PER_DEG)
        ma_steps = []
        for _ in range(substeps):
            g.step(model, data)
            ma_steps.append(g.servo_current_ma(data.actuator_force[0], data.qvel[dadr]))
        now += 1000.0 / C.LOOP_HZ
        # ---- sensors: INA219 averages over the loop; the pot reads high by K_POT per mA ----
        ma = float(np.mean(ma_steps)) + rng.normal(0, g.CURRENT_NOISE_MA)
        true_deg = np.degrees(data.qpos[qadr])
        pot = int(round(deg_to_pot(true_deg) + K_POT * ma_steps[-1] + rng.normal(0, g.POT_NOISE_COUNTS)))
        # ---- firmware: same update() the Pico runs ----
        events += [parse_event(e) for e in fw.update(now, pot, ma)]
        _, t_ms, cmd_deg, raw, ma_logged, _state = fw.data_line().strip().split(",")
        rows.append([float(t_ms), float(cmd_deg), int(raw), float(ma_logged)])
        torques.append(abs(float(data.actuator_force[0])))
        if any(e[1] == "run_end" for e in events):
            break

    raw = np.array([r[2] for r in rows], dtype=float)
    ma = np.array([r[3] for r in rows])
    meas = calibrate.raw_to_deg(CAL, calibrate.fix_pot(raw, ma, K_POT))   # same as logger.py
    return rows, meas, events, params, torques


def contact_deg(events):
    for t, name, value in events:
        if name == "contact":
            return float(value)
    return None


if __name__ == "__main__":
    os.makedirs(OUT_DIR, exist_ok=True)
    summary = []
    widths = {"grasp": g.BLOCK_WIDTHS, "empty": [None], "jam": [None]}
    for label in g.SCENES:
        for i in range(RUNS_PER_LABEL):
            run_id = f"sim_{label}_{i:03d}"
            w = widths[label][i % len(widths[label])]
            rows, meas, events, params, torques = simulate(label, w)
            with open(f"{OUT_DIR}/{run_id}.csv", "w", newline="") as f:
                wr = csv.writer(f)
                wr.writerow(COLUMNS)
                for (t, cmd, raw, ma), m in zip(rows, meas):
                    wr.writerow([t, cmd, round(float(m), 3), raw, round(ma, 1), "mA", label, run_id, "sim"])
            result = next((e[2] for e in events if e[1] == "run_end"), "")
            c = contact_deg(events)
            # Hold: the last 100 ms before the release command
            t_rel = next((e[0] for e in events if e[1] == "release_cmd"), rows[-1][0])
            hold = [k for k, r in enumerate(rows) if t_rel - 100 <= r[0] < t_rel]
            hold_deg = float(np.mean(meas[hold])) if hold else None
            hold_ma = float(np.mean([rows[k][3] for k in hold])) if hold else None
            hold_tq = float(np.mean([torques[k] for k in hold])) if hold else None
            with open(f"{OUT_DIR}/{run_id}.json", "w") as f:
                json.dump(dict(run_id=run_id, label=label, source="sim", result=result,
                               events=events, contact_deg=c, hold_deg=hold_deg, hold_ma=hold_ma,
                               hold_torque_nm=hold_tq, block_nominal_mm=w and w * 1000, **params),
                          f, indent=1)
            summary.append([run_id, label, w and round(w * 1000), result, c and round(c, 2),
                            hold_deg and round(hold_deg, 2), hold_ma and round(hold_ma, 1),
                            hold_tq and round(hold_tq, 4), params["width_mm"],
                            round(params["friction"], 3), round(params["rail_friction"], 3),
                            round(params["stall_torque"], 4)])

    with open(f"{OUT_DIR}/summary.csv", "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["run_id", "label", "block_mm", "result", "contact_deg", "hold_deg", "hold_ma",
                     "hold_torque_nm", "width_mm", "friction", "rail_friction", "stall_torque"])
        wr.writerows(summary)

    # Per group: contact angle the firmware reported, hold angle and current, and the
    # classifier's call with the real window (contact inside = grasp, outside = jam, none = empty).
    lo, hi = np.degrees(g.GRASP_WINDOW)
    groups = [("empty", None), ("grasp", 9), ("grasp", 15), ("grasp", 21), ("jam", None)]
    print(f"Grasp window {lo:.0f}-{hi:.0f} deg (real classifier)")
    for label, b in groups:
        s = [r for r in summary if r[1] == label and (b is None or r[2] == b)]
        cs = [r[4] for r in s if r[4] is not None]
        called = ["empty" if r[4] is None else "grasp" if lo <= r[4] <= hi else "jam" for r in s]
        ok = sum(c == label for c in called)
        name = f"{label} {b} mm" if b else label
        cstr = (f"contact {np.mean(cs):5.1f} [{min(cs):5.1f}-{max(cs):5.1f}] deg" if cs
                else "no contact".ljust(34))
        print(f"{name:12s} n={len(s):2d}  {cstr}  hold {np.mean([r[5] for r in s]):5.1f} deg "
              f"{np.mean([r[6] for r in s]):5.0f} mA  results {sorted(set(r[3] for r in s))}  "
              f"classified right {ok}/{len(s)}")
    print(f"Saved {len(summary)} runs (CSV + JSON) and summary.csv to {OUT_DIR}/")

# Column definitions: data/SCHEMA.md
