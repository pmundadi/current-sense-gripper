# gripper_driver: ROS 2 node for the gripper (P1.8)

One ROS 2 Jazzy node, in Docker. It talks to the gripper using the Pico's serial
protocol and gives the rest of a robot a standard interface. The data can come from
three places, chosen with one parameter:

| `backend` | What answers the serial protocol |
|---|---|
| `real` | the Pico (USB, or TCP through `serial_bridge.py` on a Mac) |
| `mock` | `hardware/firmware/mock_pico.py`: the real firmware logic + a made-up servo |
| `sim`  | the real firmware logic + the MuJoCo gripper from `sim/src/gripper_sim.py` |

mock and sim run the firmware's own state machine (`gripper_logic.py`, `config.py`) on
the laptop, so the node sends the same commands and parses the same `D,...` / `E,...`
lines in all three cases. Swapping sim for real is a parameter change, not a code change.

## Interface

| Name | Type | What |
|---|---|---|
| `/gripper/joint_states` | topic, `sensor_msgs/JointState`, 200 Hz | `position` = pinion angle in rad (0 = closed, 1.75 = open). `effort` = torque estimate in N*m |
| `/gripper/grasp_state` | topic, `std_msgs/String` | `unknown`, `closing`, `grasp`, `empty`, `jam`, `aborted` |
| `/gripper/close` | service, `std_srvs/Trigger` | start one grip cycle |
| `/gripper/open` | service, `std_srvs/Trigger` | open now (aborts a running cycle) |

Parameters: `backend` (real/mock/sim), `port` (`auto`, `/dev/ttyACM0` or `socket://host:port`),
`scene` (grasp/empty/jam, mock/sim only, read at each close), `nm_per_ma`.

## Topics vs services (why each is used where)

- **Topic** = one-way stream, many publishers/subscribers, nobody waits. Right for sensor
  data: 200 messages a second, and a logger, a plotter and a controller can all listen
  without the driver knowing about them.
- **Service** = request and reply, one caller at a time, the caller gets an answer. Right
  for commands: "close" either started or was refused (`busy`), and the caller needs to know.
- The close service returns at once ("started"); the result arrives ~1 s later on
  `grasp_state`. Blocking inside a service callback until the grip finishes would stall
  the node's executor. The textbook ROS 2 answer for a long task with feedback and
  cancel is an **action** (`control_msgs/GripperCommand`). A Trigger service + state
  topic does the same job with less code; an action is the upgrade path.
- `grasp_state` is a `String` so there's no custom message package to build.

## QoS choices

| Topic | Reliability | Durability | Depth | Why |
|---|---|---|---|---|
| `joint_states` | best effort | volatile | 10 | High rate, only the newest sample matters. Best effort never retransmits, so a slow subscriber can't back up the 200 Hz stream. A lost sample is replaced 5 ms later. |
| `grasp_state` | reliable | transient local | 1 | Rare and important: must not be lost. Transient local keeps the last message and gives it to late subscribers (ROS 1 "latched"), so a node started later still learns the current state. |

QoS must be compatible: a **reliable** subscriber gets nothing from a **best effort**
publisher. That's why the command-line echo of `grasp_state` needs both flags (below).

## Run it (Mac, Docker Desktop)

From the repo root:

```bash
cd ros2
docker compose build                                   # first time ~5 min
docker compose run --rm gripper bash /repo/ros2/smoke_test.sh   # mock + sim, all 3 scenes
```

Expected: each scene's `result:` matches its name, `joint_states` ~200 Hz.

Drive it by hand (two terminals, both in `ros2/`):

```bash
# terminal 1: the driver on the MuJoCo sim
docker compose up
# terminal 2: a shell inside the same container
docker compose exec gripper bash
ros2 service call /gripper/close std_srvs/srv/Trigger
ros2 topic echo --once --qos-durability transient_local --qos-reliability reliable /gripper/grasp_state
ros2 param set /gripper_driver scene jam              # next close hits the jam post
ros2 topic hz /gripper/joint_states
ros2 run gripper_driver check                          # one close, prints the result
```

`BACKEND=mock docker compose up` uses the fake Pico instead.

## Real hardware

**Mac.** Docker Desktop can't pass USB devices into containers. Run the bridge on the
Mac (repo `.venv`, needs pyserial), and point the driver at it:

```bash
# terminal 1 (Mac, repo root)
source .venv/bin/activate && python ros2/serial_bridge.py
# terminal 2 (ros2/)
BACKEND=real PORT=socket://host.docker.internal:7777 docker compose up
```

**Linux.** No bridge: uncomment the `devices:` lines in `docker-compose.yml`, then
`BACKEND=real docker compose up`. Or skip Docker: install ROS 2 Jazzy natively, `colcon build`
this package, set `REPO` to the repo root, `ros2 run gripper_driver gripper_driver --ros-args -p backend:=real`.

Close Thonny/mpremote first: only one program can hold the serial port.

## Known limits (be ready to defend these)

1. **No indefinite hold.** `close` runs the firmware's `run` cycle, which releases after
   `HOLD_MS` (1 s). Good for the test rig and data collection, wrong for pick-and-place.
   Fix: a firmware `grip` command that closes, holds until `open`, with the stall cutoff
   still active.
2. **The sim trips the stall cutoff while holding.** In MuJoCo, holding a block at
   `HOLD_OFFSET_DEG` = 3 deg draws ~480 mA-equivalent, above the `STALL_MA` = 450
   placeholder, so the firmware opens ~1 s into the hold. The label is still right
   (where the fingers stopped decides it), but it's a real warning: set `STALL_MA` and
   `HOLD_OFFSET_DEG` from the measured stall current, and check hold current is below the cutoff.
3. **Effort is an estimate.** Real effort = supply current x `nm_per_ma`, a placeholder
   (datasheet stall torque / mock stall current). Calibrate from the P1.1 stall test.
   The CSV logger still saves raw mA (data/SCHEMA.md); only the topic is converted.
4. **Position uses the firmware's two-point pot calibration**, not the full table from
   `calibrate.py`. Fine for state; use the logger's CSVs for analysis.
5. **Sim servo overshoots ~5 deg at the end of a fast close.** Empty: the fingers are
   commanded to 3 deg (`CLOSE_MARGIN_DEG`), coast to about -2 deg, touch, bounce. That gives a
   short effort spike, then it settles at ~0.005 N*m. The MuJoCo position actuator
   has no velocity term (a real servo's controller brakes before the target). This is
   for the sim model to fix (`gripper_sim.py`, e.g. actuator `kv`), not for the driver.
   It's also why `check` reports *settled* effort, not peak: real servos spike too,
   at the start of every move.
6. The classifier is the threshold version of P1.7 (`classifier.py`); the grasp window
   is 18-82 deg for sim, mock and `calibrate.py`, and 16-73 deg for the real backend
   (measured, see `analysis/classify_real.py`).
   `calibrate.py blocks` only checks that the real block stops fall inside it with at
   least 5 deg to spare.

## Files

```
ros2/
  Dockerfile, docker-compose.yml, entrypoint.sh
  serial_bridge.py          Mac only: USB serial <-> TCP
  smoke_test.sh             runs in the container: mock + sim, all scenes
  gripper_driver/           the ROS 2 package (ament_python)
    gripper_driver/node.py        the node: topics, services, QoS, serial reader thread
    gripper_driver/backends.py    real / mock / sim, all speaking the Pico protocol
    gripper_driver/classifier.py  grasp / empty / jam rule (no ROS, unit-tested)
    gripper_driver/check.py       test client: close once, print result
    test/test_classifier.py       python3 -m pytest ros2/gripper_driver/test
```
