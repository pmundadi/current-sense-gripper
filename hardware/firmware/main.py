"""Pico firmware entry point (MicroPython). Runs automatically at power-up.

Hardware only: read the sensors, hand the readings to gripper_logic.Gripper, apply the
servo pulse it asks for, stream one line over USB serial. All decisions live in
gripper_logic.py; all numbers live in config.py.

Why MicroPython and not the C SDK: 200 Hz is a 5 ms budget, and one loop here takes
~1-1.5 ms (I2C read ~0.1 ms, ADC ~2 us, formatting + USB write the rest). C would be
faster but isn't needed, and the same state machine can then be tested on the laptop.
"""
import sys
import select
import time
from machine import Pin, PWM, ADC, I2C

import config as C
from gripper_logic import Gripper
from ina219 import INA219

# ---------- hardware setup ----------
servo = PWM(Pin(C.SERVO_PIN))
servo.freq(C.SERVO_FREQ_HZ)
pot = ADC(Pin(C.POT_ADC_PIN))
led = Pin("LED", Pin.OUT)
abort_btn = Pin(C.ABORT_PIN, Pin.IN, Pin.PULL_UP)   # reads 1 if no button is wired
i2c = I2C(C.I2C_ID, sda=Pin(C.I2C_SDA_PIN), scl=Pin(C.I2C_SCL_PIN), freq=C.I2C_FREQ)

ina = None
if C.INA219_ADDR in i2c.scan():
    ina = INA219(i2c, C.INA219_ADDR, C.SHUNT_OHMS, C.INA219_CONFIG)

# Without the current sensor there's no stall protection, so `run` is refused.
# goto/pulse still work (for checking the pot before the INA219 is wired, P1.1).
g = Gripper(sensor_ok=ina is not None)

# ---------- non-blocking USB serial input ----------
poller = select.poll()
poller.register(sys.stdin, select.POLLIN)
rx = ""


def read_commands():
    """Collect whole lines from USB without ever waiting."""
    global rx
    lines = []
    while poller.poll(0):
        ch = sys.stdin.read(1)
        if ch in "\r\n":
            if rx:
                lines.append(rx)
                rx = ""
        else:
            rx += ch
    return lines


def write(s):
    sys.stdout.write(s)


def adc_count():
    return pot.read_u16() >> 4      # read_u16 scales the 12-bit ADC to 16 bits; undo that


# ---------- fixed-rate loop ----------
PERIOD_US = 1_000_000 // C.LOOP_HZ
write("E,0,boot,sensor_ok=%s\n" % g.sensor_ok)
t_us = 0                            # microseconds since boot, never wraps (unlike ticks_us)
last = time.ticks_us()
next_tick = time.ticks_add(last, PERIOD_US)
overruns = 0

while True:
    # Wait for the next 5 ms tick (busy-wait: nothing else to do, and it's precise)
    while time.ticks_diff(next_tick, time.ticks_us()) > 0:
        pass
    now = time.ticks_us()
    if time.ticks_diff(now, next_tick) > PERIOD_US:
        overruns += 1                           # fell a whole tick behind: resync
        next_tick = now
    next_tick = time.ticks_add(next_tick, PERIOD_US)
    t_us += time.ticks_diff(now, last)
    last = now

    # 1. Sense
    raw = adc_count()
    ma = ina.current_ma() if ina else 0.0

    # 2. Decide
    events = g.update(t_us / 1000, raw, ma)
    if abort_btn.value() == 0 and g.state != "idle":
        events += g.handle_command("stop")

    # 3. Act
    us = g.pulse_us()
    servo.duty_ns(int(us * 1000))               # 0 = no pulse = servo limp
    led.value(g.state != "idle")

    # 4. Report
    if g.streaming:
        write(g.data_line())
    for e in events:
        write(e)

    # 5. Listen
    for line in read_commands():
        if line.strip() == "overruns":
            write("I,overruns=%d\n" % overruns)
        else:
            for reply in g.handle_command(line):
                write(reply)
