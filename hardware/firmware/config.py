"""Every tunable number in the firmware, in one place (P1.2).

Values marked PLACEHOLDER must be replaced with measured ones:
  - PULSE_* and POT_RAW_*: from `python analysis/calibrate.py jog` and `sweep` (P1.4)
  - *_MA thresholds: from the P1.1 stall test (hand-stall on the bench supply)
This file is copied to the Pico next to main.py. The laptop mock imports it too, so
the mock and the real board always run with the same numbers.
"""

# ---------------- Pins (match the wiring diagram) ----------------
SERVO_PIN = 15          # GP15, physical pin 20: servo signal (PWM)
POT_ADC_PIN = 26        # GP26 / ADC0, physical pin 31: servo feedback pot (white wire)
I2C_ID = 0              # I2C0
I2C_SDA_PIN = 16        # GP16, physical pin 21
I2C_SCL_PIN = 17        # GP17, physical pin 22
I2C_FREQ = 400_000      # Hz. Fast mode: one INA219 read takes ~0.1 ms
ABORT_PIN = 14          # GP14, physical pin 19: optional button to GND (internal pull-up)

# ---------------- INA219 current sensor ----------------
INA219_ADDR = 0x40      # A0 and A1 pads open
SHUNT_OHMS = 0.1        # the shunt resistor on the breakout
# Config register, built from its fields (INA219 datasheet, "Configuration Register"):
#   BRNG = 0     bus range 16 V (the servo supply is 5-6 V)
#   PG   = 0b11  shunt gain /8: +/-320 mV across 0.1 ohm = +/-3.2 A range
#   BADC = 0b0011 bus voltage: one 12-bit sample
#   SADC = 0b1011 shunt voltage: average of 8 x 12-bit samples = 4.26 ms per reading.
#        Fits inside one 5 ms loop, so each loop gets a fresh value, and it smooths the
#        motor's switching spikes (anti-aliasing). This is the sensor's own averaging;
#        the logged value is otherwise raw.
#   MODE = 0b111 shunt and bus, continuous
INA219_CONFIG = (0 << 13) | (0b11 << 11) | (0b0011 << 7) | (0b1011 << 3) | 0b111   # = 0x19DF

# ---------------- Loop ----------------
LOOP_HZ = 200           # sensor read + control + one serial line per loop (spec: >= 200 Hz)

# ---------------- Servo pulse <-> gripper angle ----------------
# Gripper angle convention (same as the sim): 0 deg = fingers closed, OPEN_DEG = fully open.
# Finger gap = 2 x 8.4 mm x angle in radians (data/SCHEMA.md), so 100 deg = 29.3 mm.
OPEN_DEG = 100.0
CLOSED_DEG = 0.0
# A grip cycle commands CLOSE_MARGIN_DEG, not 0: stop just short of finger-to-finger
# contact. Commanding exactly the touch point slams the fingers together when empty
# (in the sim they hit, bounce and the servo pushes at full torque), which reads like a
# grasp on the current sensor. 3 deg = 0.9 mm gap, too small to matter for any object.
# Re-check once PULSE_CLOSED_US is calibrated: the gap must stay > 0 when empty.
CLOSE_MARGIN_DEG = 3.0
SERVO_FREQ_HZ = 50      # standard hobby servo frame: one pulse every 20 ms
PULSE_HARD_MIN_US = 500     # never send a pulse outside these (servo's own limits)
PULSE_HARD_MAX_US = 2500
# Measured 2026-12-09 from contact on the 21/15/9 mm blocks at 1250/1000/750 us:
# 41.7 us per mm of gap = 12.2 us/deg. Assumes nominal block widths; re-check with calipers.
# 0 deg (fingers touching) works out to 375 us, below PULSE_HARD_MIN_US, so the fingers
# really stop at 500 us = ~10 deg = ~3 mm. 100 deg = 29.3 mm = 1597 us.
PULSE_CLOSED_US = 375    # extrapolated; the hard minimum stops the servo before this
PULSE_OPEN_US = 1597

# ---------------- Feedback pot ----------------
# PLACEHOLDER. Pot ADC counts (0-4095) at the closed and open ends, from `calibrate.py sweep`.
# The firmware only uses these for contact/hold decisions; the logger converts with the
# full calibration table instead.
POT_RAW_CLOSED = 313     # extrapolated from the 2026-12-09 block run
POT_RAW_OPEN = 1083
FEEDBACK_DIVIDER = 2.0  # 11k/11k divider fitted on the feedback line
ADC_VREF = 3.3
# Motor current shifts the pot reading: the servo's ground wire carries the motor current, so
# its ground (and the pot signal) rises. Measured 2026-12-10 inside 9 mm stalls: +99 counts
# (~13 deg) at ~610 mA. The INA219 value that matches a pot sample arrives one loop later.
POT_COUNTS_PER_MA = 0.162

# ---------------- Filters used for decisions (logged data stays raw) ----------------
CURRENT_AVG_N = 8       # samples = 40 ms = two servo frames, so the 50 Hz ripple averages out
POT_SPEED_N = 16        # samples = 80 ms: two halves of 2 servo frames, so the motor's 20 ms pulsing cancels

# ---------------- Contact detection: current high AND pot stopped ----------------
CONTACT_MA = 280            # measured 2026-12-10: stopped with nothing held <= 127 mA, stalled on a block >= 445 mA
STOPPED_DEG_PER_S = 100     # measured 2026-12-11: stalled reads up to ~82 (noise), free motion is ~550 deg/s
CONTACT_BLANK_MS = 120      # ignore the first 120 ms of closing: current spikes before the pot moves
CONTACT_CONFIRM_MS = 60     # both conditions must hold this long

# ---------------- Holding (force control with a position-only servo) ----------------
HOLD_ENABLED = True         # False = keep commanding "closed" (pure stall), stall cutoff still protects
# 0 already squeezes: at full push the fingers stop ~6-8 deg past first touch (they flex), so
# holding that angle keeps pushing, at an expected ~160-230 mA. Stays under STALL_MA.
HOLD_OFFSET_DEG = 0.0       # command this far past the stop angle. Bigger = squeezes harder

# ---------------- Safety ----------------
STALL_MA = 350              # ~75% of the lowest measured stall (457 mA on the 9 mm block; 590 on 21 mm)
STALL_CUTOFF_MS = 300       # spec allows up to 1000; kept short because there is only one servo
HARD_MAX_MA = 900           # highest measured: 615 mA filtered

# ---------------- One grip cycle (the `run` command) ----------------
SETTLE_MS = 500             # hold open before closing
CLOSE_MS = 1500             # give up waiting for contact after this
HOLD_MS = 1000
RELEASE_MS = 800            # time to reopen before the run ends
