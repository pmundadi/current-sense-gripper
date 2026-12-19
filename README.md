# Current-sensing gripper: build, simulate, compare

A small two-finger robot gripper that can tell, from motor current and finger position alone, whether it is holding something (**grasp**), closed on nothing (**empty**), or blocked by something it shouldn't be (**jam**). The same gripper is also modeled in MuJoCo, and the last phase compares the simulated data with the real data (sim-to-real).

![Gripper demo](media/gripper.gif)

**Status (2026-12-14).** Built and working. 35 real grip cycles (10 empty, 15 grasps on 9 / 15 / 21 mm blocks, 10 jams) are all labelled correctly by a simple threshold classifier, including 5 grasps on a 15 mm block it was never tuned on. After fitting, the MuJoCo sim's contact angles are within 1.4 deg of the real ones and contact timing within about 40 ms. Caveat: the sim was fitted on these same runs, so that is a fit, not a validation, and absolute angles wait on a caliper check (section 7).

---

## 1. The idea in one paragraph

A hobby servo draws more current the harder it pushes. If you close the fingers and watch the current and the finger angle together, three things can happen. The fingers stop partway and the current rises: something is between them (grasp). The fingers close all the way and the current stays low: nothing was there (empty). The fingers stop somewhere no test object could stop them, or the servo stalls before contact is confirmed: jam. Where the fingers stop decides the label; the current tells you that they stopped.

---

## 2. Hardware

| Part | What it does |
|---|---|
| Adafruit #1450 servo | Analog-feedback micro servo. Its 4th (white) wire exposes the internal position pot, so the finger angle can be read directly. 22-tooth spline. |
| Raspberry Pi Pico (MicroPython) | Runs the 200 Hz control loop and streams data over USB. |
| INA219 breakout (Adafruit STEMMA QT) | Measures servo supply current through a 0.1 ohm shunt (range +/-3.2 A), over I2C. Wired high side: supply + -> VIN+ -> VIN- -> servo red. |
| 5 V supply (4 A used) | Separate from USB so stall current can't brown out the Pico. Grounds are shared. |
| 2x 11 k resistors | Feedback divider: servo white -> 11 k -> GP26, 11 k from GP26 to GND. Halves the pot voltage for the 3.3 V ADC. |

### Pin map (`hardware/firmware/config.py`, `hardware/wiring/WIRING.md`)

| Signal | Pico pin |
|---|---|
| Servo PWM (orange) | GP15, physical pin 20 |
| Feedback pot (white), through the 11k/11k divider | GP26 / ADC0, physical pin 31 |
| INA219 SDA | GP16, physical pin 21 (I2C0, 400 kHz) |
| INA219 SCL | GP17, physical pin 22 |
| INA219 address | 0x40 (A0, A1 open) |
| INA219 VCC | 3V3(OUT), physical pin 36 |
| Abort button (optional, to GND) | GP14, physical pin 19, internal pull-up |
| Status | onboard LED |

The feedback wire goes through an 11k/11k divider (`FEEDBACK_DIVIDER = 2.0`). There is no bulk capacitor on the servo supply; add 470-1000 uF across it only if the Pico resets or the servo rail drops below 4.7 V. The PCB in `hardware/pcb/` (rev C, not built) matches this: 11k/11k divider, no C1.

---

## 3. Gripper mechanics

Two-finger **rack and pinion** parallel gripper. The servo turns one 24-tooth spur gear (module ~0.7, outside diameter 18.2 mm). The gear drives two racks, one per finger, in opposite directions, so both fingers move the same amount and the object stays centered.

The one formula to remember:

```
gap = 2 x pitch radius x servo angle (radians) = 2 x 8.4 mm x angle
0 deg = fingers touching, 100 deg = fully open
```

| Quantity | Value | Where it comes from |
|---|---|---|
| Pitch radius | 8.4 mm | CAD; `PITCH_R` in `sim/src/gripper_sim.py` |
| Servo travel used | 100 deg | `OPEN_DEG` in `config.py` |
| Pulse to gap | ~42 us per mm of gap (12.2 us per deg), measured 2026-12-09 with the test blocks as gauges | `hardware/calibration/` |
| Max gap | 29.3 mm (2 x 8.4 mm x 1.745 rad) | |
| Stroke per finger | 14.7 mm | |
| Squeeze force | ~10.7 N per finger at 6 V (0.18 N*m / 8.4 mm / 2), roughly 9 N at 5 V, minus rack friction | datasheet stall torque; `STALL_TORQUE` in the sim. Not measured yet. |
| Rack friction | 0.3 N per rack (guess) | `RAIL_FRICTION` in the sim |

The printed CAD fingers could open to 46 mm (156 deg); the firmware limits this build to 100 deg, a 29.3 mm gap.

**Gear fix.** The original gear printed 0.3 mm undersize and could skip on the racks. `hardware/cad/spur_gear_shifted.py` generates a replacement with the same module and tooth count but a positive profile shift, so the teeth reach deeper into the racks. `hardware/cad/servo_housing.py` is a screwless housing for the #1450.

### Third-party parts (not in this repo)

- **Gripper mechanism.** The rail base, base plate, fingers and original spur gear are from the SG90 parallel gripper by techniccontroller (https://techniccontroller.com/, CAD on GrabCAD: https://grabcad.com/library/micro-servo-parallel-gripper-1). It has no stated license, so none of its STL/STEP files, or meshes derived from them, are committed. To see them in the sim, download them and put them in `sim/models/meshes/` as `rail_base.stl`, `base_plate.stl`, `gear.stl`, `finger.stl`. Without them the sim runs the same physics and just draws simple shapes.
- **Arm model.** `sim/src/load_model.py`, `fk.py` and `ik.py` were written against a 6-DOF SO-101-based arm model that isn't redistributable, so it isn't included. They load `sim/models/arm/arm.xml`; any MuJoCo arm model works there after changing the joint and site names. The SO-101 model in MuJoCo Menagerie (`robotstudio_so101`, Apache-2.0) is the closest open option.

Everything else (firmware, sim, analysis, ROS 2 node, PCB, wiring, the gear and housing CAD, the data) is this project's own work.

### Test objects (`hardware/cad/dimensions.md`)

Rectangular PLA blocks, 100% infill. The first number is the grip width; the 30 x 30 mm face sits against the jaw.

| Object | Size (mm) | Stops at (gear geometry) | Stops at (real, 2026-12-11) | Label | Use |
|---|---|---|---|---|---|
| Block A | 9 x 30 x 30 | ~31 deg | 21.8 deg | grasp | train |
| Block B | 15 x 30 x 30 | ~51 deg | 40.7 deg | grasp | **held out** (tests sizes it never saw) |
| Block C | 21 x 30 x 30 | ~72 deg | 61.7 deg | grasp | train |
| Jam spacer | taped spacer, stops the fingers at a 27 mm gap | ~92 deg | 84.0 deg | jam | |
| Nothing | | 0 deg (3 deg commanded, see below) | | empty | |

The real fingers stop ~10 deg earlier than the gear geometry says because the printed fingers flex and have slack. **Grasp window: 16 to 73 deg on the real gripper** (set from the real runs); the original geometry-based window was 18 to 82 deg.

---

## 4. How the data flows

```
            Pico firmware (200 Hz)                     MuJoCo gripper sim
 pot ADC + INA219 current -> state machine         sim/src/gripper_sim.py
               |  USB serial text lines                       |
               |  D,t_ms,cmd_deg,pot_raw,current_mA,state     |
               |  E,t_ms,event,value                          |
       +-------+---------------+                              |
       v                       v                              v
 analysis/logger.py      ros2 gripper_driver            sim/src/sim_logger.py
 (one CSV per run)       (topics + services)            (one CSV per run)
       |                       |                              |
       +---------> same CSV columns (data/SCHEMA.md) <--------+
                               |
                               v
               classifier (grasp / empty / jam)
                  then Phase 3: compare sim vs real
```

**CSV columns** (`data/SCHEMA.md`, locked 2026-12-03), identical for sim and real:

`t_ms, cmd_deg, meas_deg, meas_raw, effort, effort_unit, label, run_id, source`

- Real: `effort` = INA219 current in `mA`, `meas_raw` = pot ADC count, `meas_deg` = pot through the calibration table.
- Sim: `effort` = modeled supply current in `mA`, `meas_raw` = simulated pot count (including the shift motor current causes), `meas_deg` = that count through the same conversion as the real logger.
- Both sources log current in mA, so Phase 3 compares them directly. The sim runs the real firmware logic (`gripper_logic.py` + `config.py`) in the loop.
- Logged at 200 Hz, never filtered before saving.

**One grip cycle** (the firmware `run` command, timings in `config.py`): hold open 500 ms, close for up to 1500 ms, detect contact, hold 1000 ms, reopen over 800 ms.

- The close goes to 3 deg, not 0 (`CLOSE_MARGIN_DEG`), so the fingers don't slam into each other when empty, which looks like a grasp on the current sensor.
- **Contact** = averaged current above `CONTACT_MA` **and** the pot has stopped moving (`STOPPED_DEG_PER_S`), both for 60 ms. The first 120 ms of a close are ignored because current spikes before the pot moves.
- **Hold**: command the stop angle (`HOLD_OFFSET_DEG` = 0). The fingers flex 6-10 deg at full push, so holding that angle keeps squeezing. This is force control with a position-only servo: the gap between command and real position sets how hard it squeezes.
- **Safety**: current above `STALL_MA` for 300 ms -> open. Current above `HARD_MAX_MA` -> open immediately. Abort button -> open.

**Classifier** (P1.7, threshold version, `ros2/gripper_driver/gripper_driver/classifier.py`):

| What happened | Label |
|---|---|
| Contact inside the grasp window | grasp |
| Contact outside the grasp window | jam |
| No contact, but a stall or hard-max trip | jam |
| No contact, no trip | empty |

The window is 18-82 deg in sim and mock. On the real gripper it is 16-73 deg, set from the 2026-12-11 runs (`analysis/classify_real.py`), because the real fingers flex.

Real result (2026-12-11): 30 training runs (10 empty, 10 grasps on 9 and 21 mm, 10 jams) and 5 held-out grasps on the 15 mm block, **35/35 classified correctly** (`analysis/classify_real.py`, `analysis/figures/real_classifier.png`). It is one session on one gripper, the jams used a 27 mm spacer that blocks both fingers, and the window was set from the same runs, so the 15 mm block is the only held-out check. All 90 sim runs are also classified correctly with the same window.

Measured thresholds (stall test, `hardware/calibration/stall_test.json`): contact 280 mA, stall cutoff 350 mA for 0.3 s, hard max 900 mA. Motor current shifts the pot reading (~13 deg at stall); the firmware and logger correct for it (`POT_COUNTS_PER_MA`).

A stall trip after contact does not change the label: squeezing too hard is a force problem, not a different object.

**ROS 2 interface** (`ros2/README.md`):

| Name | Type | Notes |
|---|---|---|
| `/gripper/joint_states` | topic, JointState, 200 Hz | best effort, volatile, depth 10 |
| `/gripper/grasp_state` | topic, String | reliable, transient local, depth 1 (late joiners get the last state) |
| `/gripper/close` | service, Trigger | starts a cycle, returns at once; result arrives on `grasp_state` |
| `/gripper/open` | service, Trigger | opens now (aborts a running cycle) |

One parameter, `backend`, picks the data source: `real` (the Pico), `mock` (the real firmware logic with a fake servo), or `sim` (the real firmware logic driving the MuJoCo gripper). All three speak the same serial protocol, so swapping sim for real is a parameter change, not a code change.

---

## 5. Folder map

```
robotics-learning/
  README.md                      this file
  media/gripper.gif                 the gripper running grasp / empty / jam
  analysis/
    pico_link.py                 talks to the Pico over USB serial (or to the fake Pico)
    logger.py                    runs grip cycles, saves data/real/real_<label>_NNN.csv + event .json
    calibrate.py                 jog (find pulse limits), sweep (pot -> angle -> gap), blocks (grasp window)
    servo_test.py, stall_test.py first bring-up and the stall test that set the current thresholds
    classify_real.py             threshold classifier on the real runs -> figures/real_classifier.png
    compare.py                   Phase 3: sim vs real features and plots
    plot_sim_vs_real.py          one sim-vs-real figure for a 21 mm grasp
    P3_RESULTS.md                Phase 3 write-up: what matches, what doesn't, and why
    figures/
  data/
    SCHEMA.md                    the shared CSV columns
    real/                        35 real runs (CSV + event JSON)
    real_rejected/               3 runs left out, with the reason in README.txt
    demo_runs/                   9 runs recorded while filming the demo (not used in any result)
    sim/                         90 sim runs (30 per label) + summary.csv
    compare_features.csv         per-run features from compare.py
  hardware/
    firmware/                    MicroPython for the Pico
      config.py                  every pin, threshold and timing; the only file you edit
      gripper_logic.py           state machine (grip cycle, contact, hold, stall cutoff); no hardware code
      main.py                    hardware setup + 200 Hz loop; auto-runs at power-up
      ina219.py                  minimal INA219 driver
      mock_pico.py               fake Pico on the laptop: real logic + simulated servo
      test_logic.py              checks of the state machine on the fake Pico
      README.md                  bring-up order
    calibration/                 measured pot calibration, block contacts, stall test (mock/ = fake-Pico output)
    wiring/                      WIRING.md (pin table, build checklist), schematic and breadboard diagrams, src/ generators
    pcb/                         KiCad carrier board (README, kicad/, fab/ gerbers + BOM, docs/ PDFs + ERC/DRC). Not ordered.
    cad/
      dimensions.md              gripper, block and spacer sizes, angle-to-gap table
      spur_gear_shifted.py/.stl  profile-shifted replacement pinion
      servo_housing.py/.stl      screwless servo housing
  sim/
    src/
      load_model.py              load an arm model, print joints and actuators (needs sim/models/arm/, see section 3)
      fk.py                      forward kinematics, sweeps one joint, saves sim/out/fk_sweep.png
      ik.py                      inverse kinematics with the Jacobian + damped least squares, saves sim/out/ik_results.csv
      gripper_sim.py             rack-and-pinion gripper model with finger give and a servo current model; grasp / empty / jam scenes
      sim_logger.py              runs the real firmware logic against the sim, 30 varied runs per label -> data/sim/
    models/                      generated gripper XMLs and the third-party models go here (not committed)
    out/                         plots and CSVs written by the sim scripts
  ros2/
    Dockerfile, docker-compose.yml   ROS 2 Jazzy image that runs on a Mac
    gripper_driver/              the node: node.py, backends.py (real/mock/sim), classifier.py, check.py, tests
    serial_bridge.py             Mac only: forwards the Pico's USB port to TCP 7777 (Docker Desktop can't pass USB)
    smoke_test.sh                mock + sim, all 3 scenes
    README.md                    interface, topics vs services, QoS choices
```

---

## 6. Status by phase

**Phase 1: build (hardware)**

| Step | What | Status |
|---|---|---|
| P1.1 | Wire servo + INA219 + Pico, measure stall current | Done on a breadboard. Stall test set the thresholds. |
| P1.2 | Pico firmware, 200 Hz stream | Running on the Pico. |
| P1.3 | Laptop logger, one CSV per run | Done; 35 real runs logged. |
| P1.4 | Calibrate pot -> angle -> gap, collect runs | Calibrated with the test blocks as gauges; 10 runs per label. Caliper check still to do. |
| P1.5 | Print gripper, blocks, spacer | Printed and working, with the shifted gear and own servo housing. |
| P1.6 | PCB | Designed, ERC/DRC clean. Not ordered on purpose: the breadboard works. |
| P1.7 | Classifier | Threshold version: 35/35 on real data, 90/90 on sim. Learned (PyTorch) version not started. |
| P1.8 | ROS 2 node in Docker | Smoke test passes (mock + sim, all 3 scenes). Real backend tested only against a fake serial device so far. |

**Phase 2: simulate (MuJoCo)**

| Step | What | Status |
|---|---|---|
| P2.1-P2.3 | Load arm model, forward and inverse kinematics | Done (needs an arm model, see section 3) |
| P2.4 | Gripper sim (pinion + two coupled sliders, finger give, servo current model) | Done, fitted to the real runs |
| P2.5 | Sim logger (real firmware logic in the loop) | Done, 90 runs |

**Phase 3: sim-to-real.** Done 2026-12-11 (`analysis/compare.py`, write-up in `analysis/P3_RESULTS.md`). After fitting finger give (slack + spring) and then gearbox friction, motor inertia and speed, sim contact angles match the real ones within 1.4 deg and contact timing within ~40 ms, and the sim's closing current is within 15 mA. Every parameter was fitted on these same runs, so this is a fit, not a validation. Still off: hold current trend (sim falls with block width, real rises), 20 ms current pulses not modeled, no servo deadband. Domain randomization was cut for time.

---

## 7. Known limits and open items

1. **Angles are provisional.** The pot calibration treated the printed blocks as exactly their CAD widths. The open end (29.3 mm) and closed end (~3 mm) are extrapolated. Caliper measurements of the blocks and a sweep gap table are still to do.
2. **One session, one gripper, one servo.** 10 runs per label. Hundreds of stall cycles can wear the servo out.
3. **The sim was fitted, not validated.** A real check needs new runs the fit never saw.
4. **One suspect run.** `real_grasp_015` (15 mm) made contact ~10 deg later than the other four and drew almost no hold current. It is kept in the data, left out of the Phase 3 statistics, and still classified correctly.
5. **No indefinite hold.** `run` releases after `HOLD_MS`. Holding an object needs a new firmware `grip` command.
6. **Close is a service, not an action.** It returns at once and the result comes on `grasp_state`. The standard ROS 2 way for a long task with feedback and cancel is an action (`control_msgs/GripperCommand`); that is the upgrade path.
7. **The ROS sim backend uses its own current scale** (712 mA at stall vs 610 mA in `sim_logger.py`).
8. **PCB not ordered.** It has no reverse-polarity protection, and its status LED on GP13 isn't used by the firmware yet.

---

## 8. Commands

Everything runs from the repo root:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install mujoco numpy matplotlib pyserial mpremote
```

**Without hardware**

```bash
python hardware/firmware/test_logic.py                    # firmware checks on the fake Pico
python analysis/calibrate.py sweep --mock                 # fake calibration -> hardware/calibration/mock/
python analysis/logger.py --label grasp --runs 5 --no-prompt --mock --plot   # -> data/mock/

python sim/src/gripper_sim.py                             # 3 scenes + plot in sim/out/
python sim/src/sim_logger.py                              # -> data/sim/
python analysis/classify_real.py                          # classifier on the real runs
python analysis/compare.py                                # Phase 3 sim vs real
mjpython -m mujoco.viewer --mjcf=sim/models/gripper_grasp.xml   # look at the gripper (Mac needs mjpython)

python sim/src/fk.py                                      # needs sim/models/arm/arm.xml
python sim/src/ik.py

cd ros2
docker compose build                                      # first time ~5 min
docker compose run --rm gripper bash /repo/ros2/smoke_test.sh   # mock + sim, all 3 scenes
```

**With hardware (full checklists in `hardware/wiring/WIRING.md` and `hardware/firmware/README.md`)**

```bash
# 1. Copy the firmware to the Pico
mpremote cp hardware/firmware/{config,gripper_logic,ina219,main}.py : + reset
# 2. Calibrate, put the numbers into config.py, copy config.py again
python analysis/calibrate.py jog
python analysis/calibrate.py sweep
python analysis/calibrate.py blocks
mpremote cp hardware/firmware/config.py : + reset
# 3. Collect runs (close mpremote/Thonny first: one program per serial port)
python analysis/logger.py --label grasp --runs 10
python analysis/logger.py --label empty --runs 10
python analysis/logger.py --label jam --runs 10

# ROS 2 on the real Pico from a Mac (Docker Desktop can't pass USB, so bridge it to TCP)
python ros2/serial_bridge.py                              # terminal 1, repo root
cd ros2 && BACKEND=real PORT=socket://host.docker.internal:7777 docker compose up   # terminal 2
```
