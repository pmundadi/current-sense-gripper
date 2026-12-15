"""Three sources of the same Pico serial stream. The ROS node can't tell them apart.

Every backend has the same two methods:
    send("run")   -> one command line to the Pico (protocol: hardware/firmware/gripper_logic.py)
    readline()    -> one reply line split on commas, e.g. ["D","512.0","40.00","1800","310.2","c"],
                     or [] if nothing arrived

  real  the actual Pico over USB serial, or over TCP (socket://...) when the node runs in
        Docker on a Mac and serial_bridge.py forwards the USB port (see ros2/README.md)
  mock  mock_pico.FakeSerial: the REAL firmware logic + a made-up servo model
  sim   the REAL firmware logic + the MuJoCo gripper from sim/src/gripper_sim.py

mock and sim run the firmware's state machine on the laptop, so the node sends the same
commands and gets the same D/E lines as from the Pico. That's what makes sim and real
swap with one parameter.
"""
import glob
import math
import os
import random
import sys
import time

# The firmware and sim code live in the repo, mounted at /repo in Docker.
REPO = os.environ.get("REPO", os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "hardware", "firmware"))
sys.path.insert(0, os.path.join(REPO, "sim", "src"))

import config as C                      # noqa: E402  firmware constants (same file the Pico runs)
import mock_pico                        # noqa: E402

# Servo current per unit of output torque. PLACEHOLDER: datasheet stall torque (0.18 N*m)
# over the mock's stall current (700 mA). Measure the real stall current in P1.1.
NM_PER_MA = 0.18 / 700.0


class RealBackend:
    def __init__(self, port=""):
        import serial                   # pyserial
        if port in ("", "auto"):
            ports = sorted(glob.glob("/dev/ttyACM*") + glob.glob("/dev/cu.usbmodem*"))
            if not ports:
                raise RuntimeError("No Pico found. Pass -p port:=/dev/ttyACM0 or socket://host:port")
            port = ports[0]
        # serial_for_url accepts a device path or a URL like socket://host.docker.internal:7777
        self.ser = serial.serial_for_url(port, baudrate=115200, timeout=0.5)
        self.port = port

    def send(self, cmd):
        self.ser.write((cmd + "\n").encode())

    def readline(self):
        line = self.ser.readline().decode(errors="replace").strip()
        return line.split(",") if line else []

    def set_scene(self, label):
        pass                            # the real world sets its own scene


class FakeBackend:
    """Shared by mock and sim: a FakeSerial, slowed down to real time.

    FakeSerial runs as fast as the CPU allows (a 3 s cycle in milliseconds). A ROS node
    should publish at the Pico's real rate, so each data line waits for its 5 ms tick.
    """

    def __init__(self, fake):
        self.ser = fake
        self.period = 1.0 / C.LOOP_HZ
        self.next_tick = time.monotonic()

    def send(self, cmd):
        self.ser.write((cmd + "\n").encode())

    def readline(self):
        line = self.ser.readline().decode().strip()
        if line.startswith("D"):
            self.next_tick += self.period
            time.sleep(max(0.0, self.next_tick - time.monotonic()))
        return line.split(",") if line else []

    def set_scene(self, label):
        self.ser.plant.set_scene(label)


class MujocoPlant:
    """Drop-in for mock_pico.FakePlant, but the physics is the MuJoCo gripper model.

    The firmware sees a pot reading and a supply current, like on the real board:
      pot     = pinion angle mapped onto the pot's ADC range
      current = idle current + motor torque / NM_PER_MA

    Motor torque is NOT MuJoCo's actuator_force alone. The sim models the motor's
    back-EMF as joint damping: the actuator pushes at full stall torque while moving and
    the damping eats most of it. A real motor at speed draws LESS current because back-EMF
    cuts it (torque = stall x (1 - speed/no-load speed)). So the torque that matches
    current is actuator_force minus what the damping takes: actuator_force - damping*vel.
    Moving freely -> near 0; pushing on a block (vel 0) -> the full actuator force.
    """

    def __init__(self, scene="grasp", seed=None):
        import mujoco
        import gripper_sim as gs        # P2.4 model builder
        self.mujoco, self.gs = mujoco, gs
        self.rng = random.Random(seed)  # FakeSerial adds sensor noise with this
        self.set_scene(scene)

    def set_scene(self, label, width_mm=None):
        # A fresh model per cycle: the block is a free body and may have been pushed around
        self.model = self.mujoco.MjModel.from_xml_string(self.gs.build_xml(label))
        self.data = self.mujoco.MjData(self.model)   # loads fully open
        self.qadr = self.model.joint("pinion").qposadr[0]
        self.dadr = self.model.joint("pinion").dofadr[0]
        self.damping = self.model.dof_damping[self.dadr]
        self.data.ctrl[0] = self.gs.OPEN_ANGLE
        self.label = label

    def angle_deg(self):
        return math.degrees(self.data.qpos[self.qadr])

    def step(self, pulse_us, dt_ms):
        if pulse_us > 0:
            # Same pulse -> angle map the real servo has (config.PULSE_*)
            deg = C.OPEN_DEG * (pulse_us - C.PULSE_CLOSED_US) / (C.PULSE_OPEN_US - C.PULSE_CLOSED_US)
            self.data.ctrl[0] = math.radians(max(C.CLOSED_DEG, min(C.OPEN_DEG, deg)))
        else:
            self.data.ctrl[0] = self.data.qpos[self.qadr]   # limp: no error, no push
        for _ in range(round(dt_ms / 1000 / self.model.opt.timestep)):
            self.gs.step(self.model, self.data)     # gripper_sim.step: adds the finger give force
        motor_nm = self.data.actuator_force[0] - self.damping * self.data.qvel[self.dadr]
        return mock_pico.IDLE_MA + abs(motor_nm) / NM_PER_MA

    def pot_raw(self):
        raw = C.POT_RAW_CLOSED + (C.POT_RAW_OPEN - C.POT_RAW_CLOSED) * self.angle_deg() / C.OPEN_DEG
        return int(max(0, min(4095, round(raw + self.rng.gauss(0, mock_pico.POT_NOISE_COUNTS)))))


def make_backend(kind, port="", scene="grasp"):
    if kind == "real":
        return RealBackend(port)
    fake = mock_pico.FakeSerial()
    if kind == "sim":
        fake.plant = MujocoPlant(scene)
    elif kind != "mock":
        raise ValueError("backend must be real, mock or sim, not %r" % kind)
    fake.plant.set_scene(scene)
    return FakeBackend(fake)
