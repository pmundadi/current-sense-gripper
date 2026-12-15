"""P2.4 gripper sim: one servo turns a pinion gear that drives two racks,
so both fingers slide toward each other by the same amount (parallel gripper).

Run from the project root:
    python sim/src/gripper_sim.py

It writes one model per scene to sim/models/gripper_<scene>.xml, runs each scene
(open, then command closed = 3 mm gap, like the real 500 us limit), prints a summary, and saves a plot.

Top-down view (z up, gravity down, fingers slide along x):

      left finger   ======|          |======  right finger
                          |  object  |
                          |<- gap  ->|
                            (pinion)        <- servo shaft at the origin

Gear math: each finger moves (pitch radius x pinion angle), both in opposite
directions, so gap = 2 * PITCH_R * angle. Angle 0 = fingers touching.

Looks: your STL parts (finger x2, gear, rail base, and the base plate if present)
are loaded from sim/models/meshes/. They're placed where they sit in the CAD
assembly. Collisions use simple boxes over the finger jaw faces and the rail top,
because the contact physics only needs the faces that touch.
"""
import os
import mujoco
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# ---------- Geometry from your CAD (meters, radians) ----------
# Origin = gear axis, on the top surface of the rail base. Fingers slide along x, z is up.
PITCH_R = 0.0084         # gear pitch radius: 24 teeth, 18.2 mm outside diameter, module 0.7
OPEN_ANGLE = np.radians(100)   # rack travel used: gap = 2 * PITCH_R * angle = 29.3 mm
                               # (open gap not yet measured with calipers). The servo itself
                               # turns ~160 deg over 500-2500 us; the gripper only uses ~90 of it.
PAD_THICK = 0.008        # jaw plate thickness (x)
PAD_HALF_WIDTH = 0.01675 # jaw plate is 33.5 mm wide (y)
PAD_BOTTOM = 0.0005      # jaw plate collision starts just above the rail top
PAD_TOP = 0.0365         # jaw plate top, 36.5 mm above the rail top
FINGER_MASS = 0.008      # kg each (PLA print; weigh the real one)
RAIL_HALF = (0.030, 0.020)   # rail base top is 60 x 40 mm
MAX_GAP = 2 * PITCH_R * OPEN_ANGLE
BLOCK_WIDTHS = [0.009, 0.015, 0.021]   # grip width of printed PLA blocks A, B, C
                                       # (A, C train; B held out). See hardware/cad/dimensions.md
GRASP_BLOCK = 0.015      # block used in the grasp scene
BLOCK_DEPTH = 0.030      # block size along y: the 30 x 30 mm face fills most of the jaw
BLOCK_HEIGHT = 0.030
PLA_DENSITY = 1240       # kg/m^3, 100% infill; mass follows the block size
JAM_GAP = 0.027          # jam: a fixed 27 mm spacer between the jaws (real runs: taped
                         # spacer that blocks both fingers; width not yet measured with calipers),
                         # well above the grasp window's top (82 deg)
FRICTION = 1.0           # same tape/rubber on the jaw faces (spec P1.5)
RAIL_FRICTION = 0.3      # N; sliding friction of each printed rack in its rail (guess until tested)
CONTACT_TIMECONST = 0.001  # s; contact stiffness. MuJoCo's default (0.02) is spongy; ~10 N
                           # of squeeze would sink the fingers mm into the block. >= 2 * TIMESTEP.
GEAR_TIMECONST = 0.001   # s; stiffness of the gear coupling (an equality constraint).
                         # Smallest stable value is 2 * TIMESTEP. Leaves ~0.2 mm of slip, like backlash.
GEAR_SOLIMP = "0.99 0.999 0.001"   # how hard the coupling resists slipping; near 1 = rigid teeth

# ---------- Finger give under load (fitted to the Dec 11 real runs) ----------
# Real contact angles sit ~10 deg below the block geometry (21.8/40.7/61.7 deg for 9/15/21 mm,
# geometry 31/51/72), and the fingers spring back ~3 deg when the push eases. That fits
# "play, then a spring": ~4 deg of slack (gear backlash: the printed gear came out undersize)
# plus ~3 deg of elastic bend at full stall (plus ~1 deg of contact/gear softness in MuJoCo). Each jaw sits on a "give" slide on its rack:
#   0 to PAD_PLAY   : slack, only a weak PLAY_SPRING pull
#   past PAD_PLAY   : a stiff PAD_STIFFNESS spring
# Per finger, in meters of finger travel (pinion angle x 8.4 mm). The force is applied each
# step by step() below, because a MuJoCo joint spring can't have a slack zone.
# NOT separately measured: blocks/spacer widths and the open/closed gaps are uncalipered, so
# part of this offset may be calibration error rather than real give. Re-fit after calipers.
PAD_PLAY = 0.00063       # m (~4.3 deg of pinion)
PAD_STIFFNESS = 22000.0  # N/m (~3.3 deg of pinion at full stall)
# Fit (Dec 11, firmware in the loop, sim minus real): contact angle -0.7 / +0.9 / +0.9 / -0.8 deg
# for 9 / 15 / 21 mm / jam. A single offset can't do better: the real per-block offsets differ
# by 1.6 deg, which looks like block-width error. Re-fit once the blocks are calipered.
PAD_DAMPING = 8.0        # N*s/m, keeps the spring from ringing
PLAY_SPRING = 50.0       # N/m, a weak pull that keeps the slack open until something pushes

# ---------- Servo current (INA219) and the pot error it causes ----------
# Motor current ~ motor torque. The joint damping stands in for back-EMF, so it's subtracted:
# at full free speed the current is low, at stall it's I_STALL_MA.
I_IDLE_MA = 6.0          # measured: fingers stopped, nothing held
I_STALL_MA = 610.0       # measured Dec 10: stalled on the 9 mm block
POT_NOISE_COUNTS = 1.0   # real pot jitter is about +/-1 count
CURRENT_NOISE_MA = 1.0


def give_force(q, v):
    """Force pushing a jaw back toward its rack (N), for give q (m) and give speed v (m/s)."""
    f = PLAY_SPRING * q
    if q > PAD_PLAY:
        f += PAD_STIFFNESS * (q - PAD_PLAY)
    return -f - PAD_DAMPING * v


def step(model, data):
    """One physics step, with the finger give force. Use this instead of mujoco.mj_step."""
    for n in ("left_give", "right_give"):
        j = model.joint(n)
        data.qfrc_applied[j.dofadr[0]] = give_force(data.qpos[j.qposadr[0]], data.qvel[j.dofadr[0]])
    mujoco.mj_step(model, data)


def servo_current_ma(torque, speed):
    motor = abs(torque - DAMPING * speed)
    return I_IDLE_MA + (I_STALL_MA - I_IDLE_MA) * min(1.0, motor / STALL_TORQUE)


# ---------- Where each STL sits (found by lining your STLs up with the CAD assembly) ----------
MESH_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "models", "meshes"))
MM = 0.001
# name: (file, pos in mm, quat). Finger pose = closed, jaw face on x = 0.
MESHES = {
    "finger_left":  ("finger.stl",     (-7.998, -17.622, 36.714), "0.707107 -0.707107 0 0"),
    "finger_right": ("finger.stl",     (7.998, 17.622, 36.714),   "0 0 -0.707107 0.707107"),
    "gear":         ("gear.stl",       (0, 0, -3.722),            "0 0 1 0"),
    "rail_base":    ("rail_base.stl",  (-30, 20, -11),            "1 0 0 0"),
    "base_plate":   ("base_plate.stl", (-21.5, -14.5, -43),       "1 0 0 0"),   # optional
}

# ---------- Servo (Adafruit #1450 datasheet values) ----------
STALL_TORQUE = 0.18      # N*m  (1.8 kg*cm at 6 V)
NO_LOAD_SPEED = 15.0     # rad/s; sets the damping below. Datasheet ~10 (0.1 s per 60 deg); raised to 15 in
                         # the Dec 11 P3.3 tune so the sim closes as fast as the real one (~600 deg/s).
KP = 1.0                 # N*m per rad of error: full torque at ~10 deg of error. Fitted Dec 11:
                         # it sets how far the fingers spring back (~3 deg) when the firmware
                         # holds at the contact angle, and the hold current (~200 mA).
DAMPING = STALL_TORQUE / NO_LOAD_SPEED   # stands in for back-EMF. Top speed = STALL_TORQUE / (DAMPING +
                                         # GEAR_DAMPING) = ~11 rad/s = ~620 deg/s (real: ~615)
# P3.3 tune (Dec 11, analysis/compare.py). GEAR_DAMPING, ARMATURE and NO_LOAD_SPEED above were
# FITTED to the same real runs they are compared with, not measured.
GEAR_DAMPING = 0.0045    # N*m*s/rad: friction inside the servo gearbox, modelled as proportional to speed.
                         # It loads the motor while the gear turns, so it shows up as current (unlike
                         # DAMPING, which stands in for back-EMF and is subtracted in servo_current_ma).
                         # Without it the sim drew ~185 mA while closing freely vs ~245 mA real.
                         # A constant (Coulomb) friction fitted the closing current too, but left the sim
                         # stuck a few degrees off target after an empty close, drawing ~40 mA for a
                         # second (real: 6 mA). The real servo has a deadband the sim doesn't model.
ARMATURE = 5e-4          # kg*m^2: motor inertia x gear ratio^2, felt at the output shaft. Was a guess
                         # of 1e-3; at that value the fingers hit the object with too much momentum,
                         # bounced on the finger give, and contact was confirmed 70-140 ms late.

# ---------- Run ----------
TIMESTEP = 0.0005        # s
SETTLE_TIME = 0.2        # s held open before the close command
CLOSE_TIME = 1.0         # s after the close command
# ---------- Real servo calibration (Dec 9, blocks used as gap gauges) ----------
#   measured contacts: 9 / 15 / 21 mm at 750 / 1000 / 1250 us (+/-15 us)
#   extrapolated:      ~3 mm at 500 us, 29.3 mm (open) at ~1597 us
# Straight line: gap = 0.024 mm per us, so with the 8.4 mm pinion the servo turns
# 0.082 deg per us (12.2 us per deg) and 0 deg (fingers touching) would be ~375 us.
# The firmware never sends less than 500 us, so the closest the fingers get is ~3 mm.
US_PER_DEG = 12.2
PULSE_AT_0_DEG = 375     # extrapolated; below the 500 us limit, so never reached
PULSE_MIN_US = 500
CLOSED_GAP = 0.003       # extrapolated gap at 500 us: the "fully closed" command on the real gripper
CLOSED_CMD = CLOSED_GAP / (2 * PITCH_R)   # = 10.2 deg. The sim closes to the same place.
MOVING_TOL = 0.01        # rad/s: below this the pinion counts as stopped
SCENES = ["grasp", "empty", "jam"]
OUT_DIR = "sim/out"
MODEL_DIR = "sim/models"


def gap_to_angle(gap):
    return gap / (2 * PITCH_R)


def angle_to_pulse_us(angle):
    """Sim angle (rad) -> the pulse the real servo needs for it (Dec 9 calibration)."""
    return PULSE_AT_0_DEG + US_PER_DEG * np.degrees(angle)


# Grasp window: the real classifier's (classifier.py REAL_GRASP_MIN/MAX_DEG, fitted on the
# Dec 11 runs). The sim now includes the finger give, so it is judged by the same window.
GRASP_WINDOW = (np.radians(16), np.radians(73))


def mesh_geom(key, color):
    """Visual-only mesh geom (no collisions, no mass). Skipped if the STL isn't there."""
    f, pos, quat = MESHES[key]
    if not os.path.exists(os.path.join(MESH_DIR, f)):
        print(f"  (no {f} in {MESH_DIR}; drawing without it)")
        return ""
    p = " ".join(str(v * MM) for v in pos)
    return (f'<geom type="mesh" mesh="{f[:-4]}" pos="{p}" quat="{quat}" rgba="{color}" '
            f'contype="0" conaffinity="0" mass="0" group="1"/>')


def build_xml(scene):
    slide_open = PITCH_R * OPEN_ANGLE        # how far each finger has moved when open
    assets = "".join(f'<mesh name="{f[:-4]}" file="{f}" scale="{MM} {MM} {MM}"/>'
                     for f in sorted({v[0] for v in MESHES.values()})
                     if os.path.exists(os.path.join(MESH_DIR, f)))
    extras = ""
    if scene == "grasp":
        w = GRASP_BLOCK
        # Block on the rail top, centered between the jaws.
        extras = f"""
    <body name="block" pos="0 0 {BLOCK_HEIGHT/2}">
      <freejoint/>
      <geom type="box" size="{w/2} {BLOCK_DEPTH/2} {BLOCK_HEIGHT/2}" mass="{PLA_DENSITY * w * BLOCK_DEPTH * BLOCK_HEIGHT:.4f}"
            contype="7" conaffinity="7" rgba="0.9 0.6 0.1 1"/>
    </body>"""
    elif scene == "jam":
        # Fixed spacer between the jaws (taped down on the real gripper): stops both fingers.
        extras = f"""
    <geom name="jam_spacer" type="box" pos="0 0 {BLOCK_HEIGHT/2}"
          size="{JAM_GAP/2} {BLOCK_DEPTH/2} {BLOCK_HEIGHT/2}" contype="2" conaffinity="2" rgba="0.8 0.1 0.1 1"/>"""

    # Jaw collision box, in the finger's closed pose (jaw face on x = 0, plate behind it).
    # Hidden in the viewer (group 3); press 3 in the viewer to see it.
    def pad(side):   # side = -1 left finger (plate at x < 0), +1 right finger
        # rack (2 g) -> give slide -> jaw plate (rest of the finger mass). Give > 0 = jaw pushed back.
        n = "left" if side < 0 else "right"
        return f"""<geom type="sphere" size="0.002" mass="0.002" contype="0" conaffinity="0" group="3"/>
      <body name="{n}_jaw">
        <joint name="{n}_give" type="slide" axis="{side} 0 0" range="0 0.005" limited="true"/>
        <geom name="{n}_pad" type="box" pos="{side * PAD_THICK/2} 0 {(PAD_BOTTOM + PAD_TOP)/2}"
              size="{PAD_THICK/2} {PAD_HALF_WIDTH} {(PAD_TOP - PAD_BOTTOM)/2}"
              mass="{FINGER_MASS - 0.002}" contype="2" conaffinity="2" group="3" rgba="0.2 0.5 0.9 0.4"/>
      </body>"""

    # Each finger body is drawn at its OPEN position and ref says "this pose is slide = open",
    # so the model loads open. Slide 0 = jaw faces touching at x = 0.
    # Collision bits: rail top (1), jaws/post (2), block (7) touches everything.
    return f"""<mujoco model="gripper_{scene}">
  <compiler angle="radian" meshdir="{MESH_DIR}"/>  <!-- radians everywhere -->
  <option timestep="{TIMESTEP}"/>
  <visual><headlight ambient="0.35 0.35 0.35" diffuse="0.6 0.6 0.6"/></visual>
  <asset>{assets}</asset>
  <default><geom friction="{FRICTION} 0.005 0.0001" solref="{CONTACT_TIMECONST} 1"/></default>
  <worldbody>
    <light pos="0 -0.1 0.3" dir="0 0.3 -1"/>
    <geom name="rail_top" type="box" pos="0 0 -0.0025" size="{RAIL_HALF[0]} {RAIL_HALF[1]} 0.0025"
          contype="1" conaffinity="1" group="3" rgba="0.5 0.5 0.5 0.3"/>
    {mesh_geom("rail_base", "0.25 0.25 0.28 1")}
    {mesh_geom("base_plate", "0.2 0.2 0.22 1")}
    <body name="pinion" pos="0 0 0">
      <!-- axis points down so the gear spins the right way: opening = positive angle -->
      <joint name="pinion" type="hinge" axis="0 0 -1" range="-0.05 {OPEN_ANGLE + 0.05}"
             ref="{OPEN_ANGLE}" damping="{DAMPING + GEAR_DAMPING}" armature="{ARMATURE}"
             frictionloss="{2 * RAIL_FRICTION * PITCH_R}"/>
      <!-- Rail friction of both racks, felt at the pinion as a torque (force x radius).
           Putting it here instead of on the slides keeps the gear coupling stiff. -->
      <geom type="cylinder" size="0.004 0.002" pos="0 0 -0.006" mass="0.002"
            contype="0" conaffinity="0" group="3"/>
      {mesh_geom("gear", "0.95 0.95 0.95 1")}
    </body>
    <body name="left_finger" pos="{-slide_open} 0 0">
      <joint name="left_slide" type="slide" axis="-1 0 0" range="-0.001 {slide_open + 0.001}"
             ref="{slide_open}"/>
      {pad(-1)}
      {mesh_geom("finger_left", "0.2 0.5 0.9 1")}
    </body>
    <body name="right_finger" pos="{slide_open} 0 0">
      <joint name="right_slide" type="slide" axis="1 0 0" range="-0.001 {slide_open + 0.001}"
             ref="{slide_open}"/>
      {pad(+1)}
      {mesh_geom("finger_right", "0.2 0.5 0.9 1")}
    </body>{extras}
  </worldbody>
  <equality>
    <!-- Rack and pinion: each finger's slide = PITCH_R * pinion angle -->
    <joint joint1="left_slide" joint2="pinion" polycoef="0 {PITCH_R} 0 0 0" solref="{GEAR_TIMECONST} 1" solimp="{GEAR_SOLIMP}"/>
    <joint joint1="right_slide" joint2="pinion" polycoef="0 {PITCH_R} 0 0 0" solref="{GEAR_TIMECONST} 1" solimp="{GEAR_SOLIMP}"/>
  </equality>
  <actuator>
    <position name="servo" joint="pinion" kp="{KP}" ctrlrange="{CLOSED_CMD} {OPEN_ANGLE}"
              forcelimited="true" forcerange="{-STALL_TORQUE} {STALL_TORQUE}"/>
  </actuator>
</mujoco>
"""


def run_scene(scene):
    xml = build_xml(scene)
    os.makedirs(MODEL_DIR, exist_ok=True)
    with open(f"{MODEL_DIR}/gripper_{scene}.xml", "w") as f:
        f.write(xml)

    model = mujoco.MjModel.from_xml_string(xml)
    data = mujoco.MjData(model)               # starts open (see ref above)
    pin = model.joint("pinion")
    qadr, dadr = pin.qposadr[0], pin.dofadr[0]
    lq = model.joint("left_slide").qposadr[0]
    rq = model.joint("right_slide").qposadr[0]
    give = [model.joint(f"{n}_give").qposadr[0] for n in ("left", "right")]

    data.ctrl[0] = OPEN_ANGLE
    log = []          # t, commanded angle, measured angle, torque, speed, gap
    while data.time < SETTLE_TIME + CLOSE_TIME:
        if data.time >= SETTLE_TIME:
            data.ctrl[0] = CLOSED_CMD
        step(model, data)
        # each rack slide = distance of its jaw from center, plus how far the jaw has been pushed back
        gap = data.qpos[lq] + data.qpos[rq] + sum(data.qpos[i] for i in give)
        log.append([data.time, data.ctrl[0], data.qpos[qadr], data.actuator_force[0],
                    data.qvel[dadr], gap])
    return np.array(log)


def describe(scene, log):
    t, cmd, pos, torque, vel, gap = log.T
    tail = t > t[-1] - 0.1                    # last 100 ms = steady state
    stop = pos[tail].mean()
    hold = np.abs(torque[tail]).mean()
    stopped = np.abs(vel[tail]).max() < MOVING_TOL
    in_window = GRASP_WINDOW[0] <= stop <= GRASP_WINDOW[1]
    print(f"{scene:6s} stop {np.degrees(stop):5.1f} deg (~{angle_to_pulse_us(stop):4.0f} us), gap {gap[tail].mean()*1000:5.1f} mm  "
          f"in grasp window: {str(in_window):5s}  hold torque {hold:.3f} N*m "
          f"({100*hold/STALL_TORQUE:3.0f}% of stall)  stopped: {stopped}")
    return stop, hold


if __name__ == "__main__":
    lo, hi = np.degrees(GRASP_WINDOW)
    print(f"Max gap {MAX_GAP*1000:.1f} mm. Blocks {[round(float(w)*1000, 1) for w in BLOCK_WIDTHS]} mm. "
          f"Grasp window {lo:.1f} to {hi:.1f} deg. Finger force at stall "
          f"~{STALL_TORQUE/PITCH_R/2:.1f} N each (before friction)")
    logs = {s: run_scene(s) for s in SCENES}
    results = {s: describe(s, logs[s]) for s in SCENES}

    # Expected pattern (spec label table):
    #   grasp: stops inside the window, torque stays high
    #   empty: reaches the closed command (~10 deg, 3 mm), torque falls back near zero
    #   jam:   stops outside the window, torque stays high
    high = 0.5 * STALL_TORQUE
    inside = lambda a: GRASP_WINDOW[0] <= a <= GRASP_WINDOW[1]
    checks = {
        "grasp": inside(results["grasp"][0]) and results["grasp"][1] > high,
        "empty": abs(results["empty"][0] - CLOSED_CMD) < 0.05 and results["empty"][1] < high,
        "jam":   not inside(results["jam"][0]) and results["jam"][1] > high,
    }
    for s, ok in checks.items():
        print(f"  {s}: {'matches the label table' if ok else 'DOES NOT match the label table'}")

    os.makedirs(OUT_DIR, exist_ok=True)
    fig, (ax1, ax2) = plt.subplots(2, 1, sharex=True, figsize=(7, 6))
    for s in SCENES:
        t, cmd, pos, torque, vel, gap = logs[s].T
        ax1.plot(t, gap * 1000, label=s)
        ax2.plot(t, np.abs(torque), label=s)
    ax1.axhspan(2 * PITCH_R * GRASP_WINDOW[0] * 1000, 2 * PITCH_R * GRASP_WINDOW[1] * 1000,
                color="green", alpha=0.1, label="grasp window")
    ax1.set_ylabel("finger gap (mm)")
    ax1.legend()
    ax2.set_ylabel("servo torque (N*m)")
    ax2.set_xlabel("time (s)")
    ax1.set_title("Parallel gripper sim: open, then command fully closed")
    fig.tight_layout()
    fig.savefig(f"{OUT_DIR}/gripper_scenes.png", dpi=150)
    print(f"Saved {OUT_DIR}/gripper_scenes.png and {MODEL_DIR}/gripper_<scene>.xml")
