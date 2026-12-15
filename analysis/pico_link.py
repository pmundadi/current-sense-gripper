"""Talks to the Pico over USB serial (or to the fake Pico with mock=True).

Shared by logger.py and calibrate.py. Protocol is described in
hardware/firmware/gripper_logic.py.
"""
import glob
import os
import sys
import time

FIRMWARE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hardware", "firmware")
RUN_TIMEOUT_S = 10          # a grip cycle is ~4 s; give up after this
READ_TIMEOUT_S = 0.5


def find_port():
    """The Pico shows up as /dev/cu.usbmodem* on a Mac (/dev/ttyACM* on Linux)."""
    ports = sorted(glob.glob("/dev/cu.usbmodem*") + glob.glob("/dev/ttyACM*"))
    if not ports:
        sys.exit("No Pico found. Is it plugged in with a DATA cable, and is mpremote/Thonny closed?")
    if len(ports) > 1:
        print("Several serial ports, using %s (pass --port to choose): %s" % (ports[0], ports))
    return ports[0]


class PicoLink:
    def __init__(self, port=None, mock=False, seed=None):
        self.mock = mock
        if mock:
            sys.path.insert(0, FIRMWARE_DIR)
            import mock_pico
            self.ser = mock_pico.FakeSerial(seed=seed)
            self.port = "mock"
        else:
            import serial                       # pip install pyserial
            self.port = port or find_port()
            # USB serial ignores the baud rate; any value works
            self.ser = serial.Serial(self.port, 115200, timeout=READ_TIMEOUT_S)
        self.send("stream 0")
        time.sleep(0 if mock else 0.1)
        self.ser.reset_input_buffer()

    # ---------- low level ----------
    def send(self, cmd):
        self.ser.write((cmd + "\n").encode())

    def readline(self):
        """One line as a list of fields, or [] on timeout."""
        line = self.ser.readline().decode(errors="replace").strip()
        return line.split(",") if line else []

    def wait(self, seconds):
        """Let time pass. In mock mode this advances simulated time instead of sleeping."""
        if self.mock:
            self.ser.wait_ms(seconds * 1000)
        else:
            time.sleep(seconds)

    def set_mock_scene(self, label, width_mm=None):
        if self.mock:
            self.ser.plant.set_scene(label, width_mm)

    def close(self):
        try:
            self.send("stream 0")
            self.send("open")
        finally:
            self.ser.close()

    # ---------- higher level ----------
    def info(self):
        """Firmware constants as a dict (saved with every run)."""
        kv = self._ask_info()
        if kv is None and not self.mock:
            # After a replug main.py sometimes doesn't answer (cause unknown, seen 2026-12-09).
            # Ctrl-C then Ctrl-D restarts it; it boots with the servo limp, so nothing moves.
            print("No reply from the Pico, restarting its program once...")
            self.ser.write(b"\r\x03\x03"); time.sleep(0.4)
            self.ser.write(b"\x04"); time.sleep(2.0)
            kv = self._ask_info()
        if kv is None:
            raise RuntimeError("No reply to `info`. Is main.py running on the Pico?")
        return kv

    def _ask_info(self):
        self.send("stream 0")
        self.ser.reset_input_buffer()
        self.send("info")
        for _ in range(20):
            f = self.readline()
            if f and f[0] == "I" and "LOOP_HZ" in ",".join(f):
                return dict(kv.split("=", 1) for kv in f[1:])
        return None

    def command(self, cmd):
        """Send a non-run command and wait for its ok/error reply."""
        self.send(cmd)
        for _ in range(20):
            f = self.readline()
            if f and f[0] == "E" and f[2] in ("ok", "error", "abort"):
                if f[2] == "error":
                    raise RuntimeError("Pico refused `%s`: %s" % (cmd, ",".join(f[3:])))
                return
        raise RuntimeError("No reply to `%s`" % cmd)

    def sample(self, seconds):
        """Stream for a while; returns lists of (pot_raw, current_mA) and any events."""
        self.send("stream 1")
        raws, mas, events = [], [], []
        n = 0
        if self.mock:
            want = int(seconds * 200)
            while n < want:
                f = self.readline()
                if f and f[0] == "D":
                    raws.append(int(f[3])); mas.append(float(f[4])); n += 1
                elif f and f[0] == "E":
                    events.append(f)
        else:
            end = time.time() + seconds
            while time.time() < end:
                f = self.readline()
                if f and f[0] == "D":
                    raws.append(int(f[3])); mas.append(float(f[4]))
                elif f and f[0] == "E":
                    events.append(f)
        self.send("stream 0")
        return raws, mas, events

    def run_cycle(self):
        """One grip cycle. Returns (rows, events, result).

        rows:   [t_ms, cmd_deg, pot_raw, current_mA] from run_start to run_end, unfiltered
        events: [(t_ms, name, value), ...]
        """
        self.send("stream 1")
        self.wait(0.05)
        self.ser.reset_input_buffer()           # drop idle samples from before the run
        self.send("run")
        rows, events, started = [], [], False
        deadline = time.time() + RUN_TIMEOUT_S
        while time.time() < deadline:
            f = self.readline()
            if not f:
                continue
            if f[0] == "E":
                if f[2] == "error":
                    raise RuntimeError("Pico refused the run: " + ",".join(f[3:]))
                if f[2] == "run_start":
                    started = True
                    rows = []
                if started:
                    events.append((float(f[1]), f[2], f[3] if len(f) > 3 else ""))
                if f[2] == "run_end":
                    self.send("stream 0")
                    return rows, events, events[-1][2]
            elif f[0] == "D" and started and len(f) >= 5:
                try:
                    rows.append([float(f[1]), float(f[2]), int(f[3]), float(f[4])])
                except ValueError:
                    pass                        # a garbled line; the rate check will show it
        self.send("stop")
        raise RuntimeError("Run timed out after %d s (sent `stop`)" % RUN_TIMEOUT_S)
