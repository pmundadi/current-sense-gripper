"""Fake Pico for testing without hardware (runs on the laptop, normal Python).

It runs the REAL gripper_logic.py and config.py against a simple simulated servo +
gripper, and talks through a fake serial port with the same line protocol as main.py.
So the logger, calibration helper and state machine can all be tested before parts arrive.

Time is simulated: a 3 s grip cycle takes milliseconds of wall time.

The fake plant (made-up but plausible numbers, NOT measured):
  - The servo's internal controller pushes in proportion to position error (saturating).
  - A DC motor's current ~ drive - back-EMF: high when pushing but not moving (stall),
    low when moving freely, near idle when on target.
  - Scenes: empty (fingers close fully), grasp (a block stops them), jam (a post stops
    them early, near open).
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as C                      # noqa: E402
from gripper_logic import Gripper       # noqa: E402

# ---- fake plant constants ----
PLANT_DT_MS = 1.0           # physics step (5 per control loop)
MAX_SPEED_DEG_S = 600.0     # ~0.1 s per 60 deg, typical micro servo
FULL_DRIVE_ERR_DEG = 8.0    # the servo's controller saturates at this position error
DEADBAND_DEG = 1.5          # within this error the servo stops driving (real servos have a deadband)
FRICTION_DRIVE = 0.15       # fraction of full drive used up by friction while moving
IDLE_MA = 12.0
STALL_MA_PLANT = 700.0      # pretend stall current (measure the real one in P1.1)
CURRENT_NOISE_MA = 12.0
RIPPLE_MA = 25.0            # 50 Hz ripple from the servo's 20 ms pulse frame
POT_NOISE_COUNTS = 4.0
CLOSED_STOP_DEG = -2.0      # fingers physically touch slightly past commanded 0
BLOCK_COMPLIANCE_DEG = 0.6  # fingers sink this far into a block at full drive
PITCH_R_MM = 8.4


def gap_to_deg(gap_mm):
    return math.degrees(gap_mm / (2 * PITCH_R_MM))


class FakePlant:
    def __init__(self, seed=None):
        self.rng = random.Random(seed)
        self.angle = C.OPEN_DEG
        self.stop_deg = CLOSED_STOP_DEG     # angle where something blocks closing
        self.label = "empty"

    def set_scene(self, label, width_mm=None):
        """empty / grasp (optional block width) / jam (post near open)."""
        self.label = label
        if label == "grasp":
            if width_mm is None:
                width_mm = self.rng.choice([9.0, 15.0, 21.0]) + self.rng.uniform(-0.3, 0.3)   # blocks A/B/C
            self.stop_deg = gap_to_deg(width_mm)
        elif label == "jam":
            self.stop_deg = self.rng.uniform(85.0, 95.0)
        else:
            self.stop_deg = CLOSED_STOP_DEG

    def step(self, pulse_us, dt_ms):
        """Advance the physics; returns the instantaneous supply current in mA."""
        if pulse_us <= 0:
            drive = 0.0                                      # limp: no pulse, motor off
        else:
            target = C.OPEN_DEG * (pulse_us - C.PULSE_CLOSED_US) / (C.PULSE_OPEN_US - C.PULSE_CLOSED_US)
            err = target - self.angle
            drive = 0.0 if abs(err) < DEADBAND_DEG else max(-1.0, min(1.0, err / FULL_DRIVE_ERR_DEG))
        free = max(0.0, abs(drive) - FRICTION_DRIVE) / (1 - FRICTION_DRIVE)
        speed = math.copysign(free * MAX_SPEED_DEG_S, drive)
        new = self.angle + speed * dt_ms / 1000
        blocked = False
        floor = self.stop_deg - BLOCK_COMPLIANCE_DEG * abs(drive)   # pushes in a bit when squeezing
        if drive < 0 and new <= floor:
            new = floor                     # something is in the way
            blocked = True
        self.angle = min(new, C.OPEN_DEG + 10)
        back_emf = 0.0 if blocked else abs(speed) / MAX_SPEED_DEG_S
        i = max(0.0, abs(drive) - back_emf)                 # motor current ~ drive - back-EMF
        return IDLE_MA + STALL_MA_PLANT * i

    def pot_raw(self):
        raw = C.POT_RAW_CLOSED + (C.POT_RAW_OPEN - C.POT_RAW_CLOSED) * self.angle / C.OPEN_DEG
        return int(max(0, min(4095, round(raw + self.rng.gauss(0, POT_NOISE_COUNTS)))))


class FakeSerial:
    """Looks like a pyserial Serial: write(bytes), readline() -> bytes."""

    def __init__(self, seed=None):
        self.plant = FakePlant(seed)
        self.g = Gripper(sensor_ok=True)
        self.t_ms = 0.0
        self.last_ma = IDLE_MA
        self.out = []
        self.out.append(b"E,0,boot,sensor_ok=True\n")
        self.is_open = True

    def _tick(self):
        """One 5 ms control loop: physics, sense, decide, report (same order as main.py)."""
        period = 1000.0 / C.LOOP_HZ
        n = int(round(period / PLANT_DT_MS))
        currents = [self.plant.step(self.g.pulse_us(), PLANT_DT_MS) for _ in range(n)]
        self.t_ms += period
        # INA219 averages 8 samples over ~4.3 ms: use the mean of this tick's physics steps
        ma = sum(currents) / len(currents)
        ma += RIPPLE_MA * math.sin(2 * math.pi * 50 * self.t_ms / 1000)
        ma += self.plant.rng.gauss(0, CURRENT_NOISE_MA)
        # Like the real board: motor current shifts the pot, and the matching current
        # reading arrives one loop later
        raw = int(round(self.plant.pot_raw() + C.POT_COUNTS_PER_MA * ma))
        ma, self.last_ma = self.last_ma, ma
        events = self.g.update(self.t_ms, raw, ma)
        if self.g.streaming:
            self.out.append(self.g.data_line().encode())
        self.out.extend(e.encode() for e in events)

    # ---- pyserial-like API ----
    def write(self, data):
        for line in data.decode().splitlines():
            self.out.extend(r.encode() for r in self.g.handle_command(line))
        return len(data)

    def readline(self):
        for _ in range(200):            # like a 1 s read timeout
            if self.out:
                return self.out.pop(0)
            self._tick()
        return b""

    def reset_input_buffer(self):
        self.out.clear()

    def wait_ms(self, ms):
        """Let simulated time pass (the logger calls this instead of time.sleep in mock mode)."""
        for _ in range(int(ms * C.LOOP_HZ / 1000)):
            self._tick()

    def close(self):
        self.is_open = False


if __name__ == "__main__":
    # Quick look: one cycle per scene, print the events
    for label in ["empty", "grasp", "jam"]:
        s = FakeSerial(seed=1)
        s.plant.set_scene(label)
        s.write(b"run\n")
        while True:
            line = s.readline().decode()
            if line.startswith("E"):
                print(label, line.strip())
            if "run_end" in line or not line:
                break
