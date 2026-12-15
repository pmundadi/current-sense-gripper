"""Gripper state machine: everything the firmware decides (P1.2).

No hardware in this file, so the same code runs on the Pico (MicroPython) and on the
laptop (mock_pico.py, test_logic.py). main.py feeds it one sensor reading every 5 ms
and applies the servo pulse it asks for.

One grip cycle (`run`):
  settle   -> hold open for SETTLE_MS
  closing  -> command fully closed. Watch for contact: current high AND pot stopped.
              On contact, re-command to (stop angle - HOLD_OFFSET_DEG): a small position
              error means a small, steady push. That's the grip-force knob.
  holding  -> keep that command for HOLD_MS
  release  -> command open for RELEASE_MS, then the run ends
Safety runs in every state: filtered current above STALL_MA for STALL_CUTOFF_MS, or
above HARD_MAX_MA at all, opens the gripper and ends the run.

Serial protocol (one text line each way; the laptop sends commands):
  laptop -> Pico:  run | stop | open | goto <deg> | pulse <us> | stream 0|1 | info | ping
  Pico -> laptop:  D,t_ms,cmd_deg,pot_raw,current_mA,state   data, every loop when streaming
                   E,t_ms,name,value                         events (run_start, contact, ...)
                   I,key=value,...                           replies to info / ping
"""
import config as C


def deg_to_pulse_us(deg):
    # A hobby servo's angle is linear in pulse width, so two calibrated ends define it.
    return C.PULSE_CLOSED_US + (C.PULSE_OPEN_US - C.PULSE_CLOSED_US) * deg / C.OPEN_DEG


def pulse_us_to_deg(us):
    return (us - C.PULSE_CLOSED_US) * C.OPEN_DEG / (C.PULSE_OPEN_US - C.PULSE_CLOSED_US)


def raw_to_deg(raw):
    # Two-point linear pot calibration. Good enough for decisions; the logger uses the table.
    return (raw - C.POT_RAW_CLOSED) * C.OPEN_DEG / (C.POT_RAW_OPEN - C.POT_RAW_CLOSED)


def clamp(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


class Gripper:
    def __init__(self, sensor_ok=True):
        self.sensor_ok = sensor_ok      # False if the INA219 didn't answer at boot
        self.state = "idle"
        self.cmd_deg = C.OPEN_DEG
        self.pulse_override = None      # set by `pulse <us>` during calibration only
        # True = PWM off, servo not driven. Starts True so the servo doesn't jump to
        # "open" at power-up before PULSE_* are calibrated; the first motion command enables it.
        self.limp = True
        self.streaming = False
        self.now = 0.0                  # ms since boot
        self.t0 = 0.0                   # ms at run start; logged times are relative to it
        self.t_state = 0.0              # ms when the current state started
        self.result = ""
        self.cur_hist = []              # last CURRENT_AVG_N current readings
        self.pot_hist = []              # last POT_SPEED_N pot angles
        self.pot_raw = 0
        self.current_ma = 0.0
        self.i_filt = 0.0
        self.pot_deg = 0.0
        self.speed = 0.0
        self.over_stall_since = None
        self.contact_since = None
        self.events = []

    # ---------- outputs ----------
    def pulse_us(self):
        """Pulse to send in us. 0 means no pulse at all (servo goes limp)."""
        if self.limp:
            return 0
        us = self.pulse_override if self.pulse_override is not None else deg_to_pulse_us(self.cmd_deg)
        return clamp(us, C.PULSE_HARD_MIN_US, C.PULSE_HARD_MAX_US)

    def data_line(self):
        # cmd_deg comes back from the pulse actually sent, so the log shows what the servo got
        us = self.pulse_us() if not self.limp else deg_to_pulse_us(self.cmd_deg)
        return "D,%.1f,%.2f,%d,%.1f,%s\n" % (self.now - self.t0, pulse_us_to_deg(us),
                                             self.pot_raw, self.current_ma, self.state[0])

    def _event(self, name, value=""):
        self.events.append("E,%.1f,%s,%s\n" % (self.now - self.t0, name, value))

    def _enter(self, state):
        self.state = state
        self.t_state = self.now

    # ---------- one control step, called every loop ----------
    def update(self, now_ms, pot_raw, current_ma):
        """Feed one reading. Returns the event lines produced this step."""
        self.events = []
        self.now = now_ms
        # Undo the motor-current shift: the current read now belongs to the previous pot sample
        pot_fixed = (self.pot_raw or pot_raw) - C.POT_COUNTS_PER_MA * current_ma
        self.pot_raw = pot_raw          # logged raw, uncorrected
        self.current_ma = current_ma

        # Filtered current: moving average over two servo frames
        self.cur_hist.append(current_ma)
        if len(self.cur_hist) > C.CURRENT_AVG_N:
            self.cur_hist.pop(0)
        self.i_filt = sum(self.cur_hist) / len(self.cur_hist)

        # Pot speed: mean of the newer half of the window minus mean of the older half
        self.pot_hist.append(raw_to_deg(pot_fixed))
        if len(self.pot_hist) > C.POT_SPEED_N:
            self.pot_hist.pop(0)
        self.pot_deg = sum(self.pot_hist) / len(self.pot_hist)
        h = len(self.pot_hist) // 2
        if h > 0:
            old = sum(self.pot_hist[:h]) / h
            new = sum(self.pot_hist[-h:]) / h
            dt_s = (len(self.pot_hist) - h) / C.LOOP_HZ     # time between the two halves' centers
            self.speed = (new - old) / dt_s
        else:
            self.speed = 0.0

        self._safety()
        self._step_state()
        return self.events

    def _safety(self):
        over = self.i_filt > C.STALL_MA
        if over:
            if self.over_stall_since is None:
                self.over_stall_since = self.now
        else:
            self.over_stall_since = None
        stalled_too_long = over and self.now - self.over_stall_since >= C.STALL_CUTOFF_MS
        if self.i_filt > C.HARD_MAX_MA:
            self._trip("hard_max")
        elif stalled_too_long:
            self._trip("stall_cutoff")

    def _trip(self, reason):
        self._event(reason, "%.0f" % self.i_filt)
        self.over_stall_since = None
        if self.cmd_deg == C.OPEN_DEG and self.pulse_override is None:
            # Already commanding open and still stalled (e.g. PULSE_OPEN_US is past the
            # mechanical end). Opening can't help, so stop driving the servo at all.
            self.limp = True
            self._event("limp")
        self.cmd_deg = C.OPEN_DEG
        self.pulse_override = None
        if self.state not in ("idle", "release"):
            self.result = reason
            self._enter("release")

    def _step_state(self):
        t = self.now - self.t_state
        if self.state == "settle":
            if t >= C.SETTLE_MS:
                # Command (almost) fully closed: just short of the fingers touching (config.py)
                self.cmd_deg = C.CLOSED_DEG + C.CLOSE_MARGIN_DEG
                self._event("close_cmd")
                self.contact_since = None
                self._enter("closing")

        elif self.state == "closing":
            pushing = self.i_filt > C.CONTACT_MA
            stopped = abs(self.speed) < C.STOPPED_DEG_PER_S
            if t >= C.CONTACT_BLANK_MS and pushing and stopped:
                if self.contact_since is None:
                    self.contact_since = self.now
                elif self.now - self.contact_since >= C.CONTACT_CONFIRM_MS:
                    stop = self.pot_deg
                    self._event("contact", "%.2f" % stop)
                    self.result = "contact"
                    if C.HOLD_ENABLED:
                        # "Past" the stop = further closed = smaller angle
                        self.cmd_deg = clamp(stop - C.HOLD_OFFSET_DEG, C.CLOSED_DEG, C.OPEN_DEG)
                        self._event("hold_cmd", "%.2f" % self.cmd_deg)
                    self._enter("holding")
                    return
            else:
                self.contact_since = None
            if t >= C.CLOSE_MS:
                self.result = "no_contact"
                self._enter("holding")

        elif self.state == "holding":
            if t >= C.HOLD_MS:
                self.cmd_deg = C.OPEN_DEG
                self._event("release_cmd")
                self._enter("release")

        elif self.state == "release":
            if t >= C.RELEASE_MS:
                self._event("run_end", self.result)
                self._enter("idle")

    # ---------- commands from the laptop ----------
    def handle_command(self, line):
        """Returns reply lines. Motion commands other than `stop` only work while idle."""
        parts = line.strip().split()
        if not parts:
            return []
        cmd = parts[0].lower()
        self.events = []
        try:
            if cmd == "ping":
                return ["I,pong\n"]
            if cmd == "info":
                return [self.info_line()]
            if cmd == "stream":
                self.streaming = len(parts) > 1 and parts[1] == "1"
                return ["E,%.1f,ok,stream %d\n" % (self.now - self.t0, self.streaming)]
            if cmd == "stop":
                self.cmd_deg = C.OPEN_DEG
                self.pulse_override = None
                if self.state != "idle":
                    self.result = "abort"
                    self._enter("release")
                self._event("abort")
                return self.events
            if self.state != "idle":
                return ["E,%.1f,error,busy\n" % (self.now - self.t0)]
            self.limp = False                   # any motion command re-enables the servo
            if cmd == "run":
                if not self.sensor_ok:
                    return ["E,%.1f,error,no_current_sensor\n" % (self.now - self.t0)]
                self.t0 = self.now
                self.result = ""
                self.cmd_deg = C.OPEN_DEG
                self.pulse_override = None
                self._event("run_start")
                self._enter("settle")
                return self.events
            if cmd == "open":
                self.cmd_deg = C.OPEN_DEG
                self.pulse_override = None
            elif cmd == "goto":
                self.cmd_deg = clamp(float(parts[1]), C.CLOSED_DEG, C.OPEN_DEG)
                self.pulse_override = None
            elif cmd == "pulse":
                # Raw pulse for calibration (finding PULSE_CLOSED_US / PULSE_OPEN_US).
                # Hard limits still apply, and so does the stall cutoff.
                self.pulse_override = clamp(float(parts[1]), C.PULSE_HARD_MIN_US, C.PULSE_HARD_MAX_US)
            else:
                return ["E,%.1f,error,unknown %s\n" % (self.now - self.t0, cmd)]
            return ["E,%.1f,ok,%s\n" % (self.now - self.t0, " ".join(parts))]
        except (IndexError, ValueError):
            return ["E,%.1f,error,bad_args %s\n" % (self.now - self.t0, cmd)]

    def info_line(self):
        keys = ["LOOP_HZ", "OPEN_DEG", "PULSE_CLOSED_US", "PULSE_OPEN_US", "POT_RAW_CLOSED",
                "POT_RAW_OPEN", "POT_COUNTS_PER_MA", "FEEDBACK_DIVIDER", "CLOSE_MARGIN_DEG", "CONTACT_MA", "STOPPED_DEG_PER_S",
                "CONTACT_BLANK_MS", "CONTACT_CONFIRM_MS", "HOLD_ENABLED", "HOLD_OFFSET_DEG",
                "STALL_MA", "STALL_CUTOFF_MS", "HARD_MAX_MA", "SETTLE_MS", "CLOSE_MS", "HOLD_MS",
                "RELEASE_MS", "CURRENT_AVG_N", "POT_SPEED_N", "INA219_CONFIG", "SHUNT_OHMS"]
        return "I," + ",".join("%s=%s" % (k, getattr(C, k)) for k in keys) + \
               ",sensor_ok=%s\n" % self.sensor_ok
