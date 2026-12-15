"""Checks the firmware state machine against the fake gripper (no hardware needed).

Run from the project root:
    python hardware/firmware/test_logic.py
Every check prints PASS/FAIL; the script exits non-zero if any fail.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as C              # noqa: E402
import mock_pico                # noqa: E402

failures = 0


def check(name, ok, detail=""):
    global failures
    print(("PASS " if ok else "FAIL ") + name + ("  (" + detail + ")" if detail else ""))
    failures += 0 if ok else 1


def run_cycle(label, seed=0, width_mm=None, **plant_overrides):
    """One `run` on the fake board. Returns (data rows, {event: (t_ms, value)})."""
    s = mock_pico.FakeSerial(seed=seed)
    s.plant.set_scene(label, width_mm)
    for k, v in plant_overrides.items():
        setattr(s.plant, k, v)
    s.write(b"stream 1\n")
    s.reset_input_buffer()
    s.write(b"run\n")
    rows, events = [], {}
    for _ in range(5000):
        f = s.readline().decode().strip().split(",")
        if f[0] == "D":
            rows.append((float(f[1]), float(f[2]), int(f[3]), float(f[4]), f[5]))
        elif f[0] == "E":
            events[f[2]] = (float(f[1]), f[3] if len(f) > 3 else "")
            if f[2] == "run_end":
                break
    return rows, events


def rate_hz(rows):
    return (len(rows) - 1) / ((rows[-1][0] - rows[0][0]) / 1000)


# 1. Empty: no contact, fingers reach closed
rows, ev = run_cycle("empty")
check("empty: no contact", "contact" not in ev, str(list(ev)))
check("empty: run ends with no_contact", ev.get("run_end", ("", ""))[1] == "no_contact")
check("empty: logs at >= 200 Hz", rate_hz(rows) >= 199.9, "%.1f Hz" % rate_hz(rows))

# 2. Grasp: contact near the block's angle, then hold command = stop - offset
for w in [9.0, 15.0, 21.0]:   # test blocks A, B, C (hardware/cad/dimensions.md)
    rows, ev = run_cycle("grasp", width_mm=w)
    expect = mock_pico.gap_to_deg(w)
    ok = "contact" in ev and abs(float(ev["contact"][1]) - expect) < 2.0
    check("grasp %.1f mm: contact at ~%.1f deg" % (w, expect), ok, str(ev.get("contact")))
    if ok:
        hold = float(ev["hold_cmd"][1])
        check("grasp %.1f mm: hold = stop - %.0f deg" % (w, C.HOLD_OFFSET_DEG),
              abs(hold - (float(ev["contact"][1]) - C.HOLD_OFFSET_DEG)) < 0.01)
        t_c = ev["contact"][0]
        hold_ma = [r[3] for r in rows if t_c + 200 < r[0] < t_c + C.HOLD_MS - 50]
        mean_hold = sum(hold_ma) / len(hold_ma)
        check("grasp %.1f mm: holding current below STALL_MA" % w, mean_hold < C.STALL_MA,
              "%.0f mA" % mean_hold)
    check("grasp %.1f mm: no stall cutoff" % w, "stall_cutoff" not in ev)

# 3. Jam near open: contact detected even though the fingers barely moved
rows, ev = run_cycle("jam", seed=3)
check("jam: contact detected", "contact" in ev, str(ev.get("contact")))
check("jam: stop angle near open (> 80 deg)", "contact" in ev and float(ev["contact"][1]) > 80)

# 4. Stall cutoff: hold disabled = keep pushing at stall -> opens after ~1 s
C.HOLD_ENABLED = False
rows, ev = run_cycle("grasp", width_mm=15.0)
C.HOLD_ENABLED = True
ok = "stall_cutoff" in ev
check("stall cutoff fires when holding at full stall", ok, str(list(ev)))
if ok:
    # Time from when filtered current first passed STALL_MA to the cutoff
    t_over = next(r[0] for r in rows if r[0] > ev["close_cmd"][0] + 100 and r[3] > C.STALL_MA)
    dt = ev["stall_cutoff"][0] - t_over
    check("stall cutoff after ~STALL_CUTOFF_MS", abs(dt - C.STALL_CUTOFF_MS) < 100, "%.0f ms" % dt)
    after = [r[1] for r in rows if r[0] > ev["stall_cutoff"][0]]
    check("stall cutoff commands open", after and after[0] == C.OPEN_DEG)
    check("run_end result is stall_cutoff", ev["run_end"][1] == "stall_cutoff")

# 5. Hard max: e.g. a shorted motor -> opens immediately, no 1 s wait
s = mock_pico.FakeSerial(seed=0)
s.plant.set_scene("grasp", 15.0)
s.plant.step = lambda pulse_us, dt_ms: 3000.0       # fake plant always draws 3 A
s.write(b"run\n")
s.wait_ms(C.SETTLE_MS + 100)
check("hard max trips within 100 ms of closing", s.g.result == "hard_max", s.g.result)

# 6. Stalled while already commanding open (e.g. PULSE_OPEN_US past the mechanical end)
#    -> opening can't help, so the servo goes limp (no pulse)
s = mock_pico.FakeSerial(seed=0)
s.plant.step = lambda pulse_us, dt_ms: 650.0 if pulse_us > 0 else mock_pico.IDLE_MA
s.write(b"open\n")
s.wait_ms(C.STALL_CUTOFF_MS + 200)
check("stalled while open -> limp", s.g.limp and s.g.pulse_us() == 0)

# 7. Busy / bad commands
s = mock_pico.FakeSerial(seed=0)
s.write(b"run\n"); s.reset_input_buffer()
s.write(b"goto 10\n")
check("motion command refused during a run", b"busy" in s.readline())
s.write(b"stop\n")
check("stop aborts the run", s.g.state == "release" and s.g.result == "abort")
s = mock_pico.FakeSerial(seed=0)
s.reset_input_buffer()
s.write(b"goto abc\n")
check("bad argument is rejected", b"bad_args" in s.readline())
s.write(b"pulse 9000\n"); s.readline()
check("pulse clamped to hard limit", s.g.pulse_us() == C.PULSE_HARD_MAX_US)
g = mock_pico.Gripper(sensor_ok=False)
check("run refused without INA219", "no_current_sensor" in g.handle_command("run")[0])
check("servo limp at power-up", mock_pico.Gripper().pulse_us() == 0)

print("\n%s: %d failure(s)" % ("OK" if failures == 0 else "FAILED", failures))
sys.exit(1 if failures else 0)
