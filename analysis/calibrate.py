"""Calibration helper for the real gripper (P1.4 prep).

Run from the project root. Steps, in order:

  1. python analysis/calibrate.py jog
       Type pulse widths (or +/-) and watch the pot and current. Find:
         PULSE_CLOSED_US: fingers just touch, current back near idle (not straining)
         PULSE_OPEN_US:   ~100 deg further, gap ~29 mm, still not straining
       Paste both into hardware/firmware/config.py and copy it to the Pico.

  2. python analysis/calibrate.py sweep
       Moves to 0, 10, ... 100 deg. At each stop, type the caliper gap in mm (or just
       Enter to skip). Saves the pot -> angle -> gap table to hardware/calibration/,
       prints POT_RAW_CLOSED / POT_RAW_OPEN for config.py, and the measured gear radius.

  3. python analysis/calibrate.py blocks
       Close on each printed test block (type its MEASURED width). Saves the stop
       readings to the same calibration file and warns if a stop is outside the
       fixed 18-82 deg grasp window, or within 5 deg of either edge.

Add --mock to any step to try it without hardware.
The logger reads hardware/calibration/pot_cal.json to fill meas_deg.
"""
import argparse
import csv
import json
import math
import os
import time

import numpy as np

from pico_link import PicoLink

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
CAL_DIR = os.path.join(ROOT, "hardware", "calibration")
CAL_FILE = os.path.join(CAL_DIR, "pot_cal.json")

PITCH_R_MM = 8.4            # gear pitch radius (CAD); sweep measures the real one
OPEN_DEG = 100.0
SWEEP_STEP_DEG = 10
SETTLE_S = 0.8              # wait after each move before sampling
SAMPLE_S = 0.4              # average the pot over this long
JOG_STEP_US = 10
GRASP_WINDOW_DEG = (18.0, 82.0)   # fixed; same window as the classifier and the sim
EDGE_WARN_DEG = 5.0               # warn if a block stops this close to a window edge


def theory_gap_mm(deg):
    return 2 * PITCH_R_MM * math.radians(deg)


# ---------- calibration file (also used by logger.py) ----------
def load_cal(path=None):
    path = path or CAL_FILE
    if not os.path.exists(path):
        return None
    with open(path) as f:
        return json.load(f)


def save_cal(cal, path=None):
    path = path or CAL_FILE
    os.makedirs(os.path.dirname(path), exist_ok=True)
    cal["updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
    with open(path, "w") as f:
        json.dump(cal, f, indent=2)


def fix_pot(raw, ma, counts_per_ma):
    """Remove the motor-current shift from pot counts (see POT_COUNTS_PER_MA in config.py).

    The current that belongs to a pot sample is the NEXT INA219 reading.
    """
    raw, ma = np.asarray(raw, dtype=float), np.asarray(ma, dtype=float)
    return raw - counts_per_ma * np.append(ma[1:], ma[-1:])


def raw_to_deg(cal, raw):
    """Pot ADC count -> servo angle through the sweep table.

    Inside the measured range: straight lines between table points (np.interp).
    Outside it: the least-squares line through all points, so nothing gets clipped.
    """
    raw = np.asarray(raw, dtype=float)
    pts = sorted(cal["table"], key=lambda p: p["pot_raw"])
    xs = np.array([p["pot_raw"] for p in pts])
    ys = np.array([p["deg"] for p in pts])
    out = np.interp(raw, xs, ys)
    fit = cal["fit"]
    outside = (raw < xs[0]) | (raw > xs[-1])
    out = np.where(outside, fit["deg_per_count"] * raw + fit["deg_at_zero"], out)
    return out


# ---------- step 1: jog ----------
def jog(link):
    info = link.info()
    global C_ADC_VREF, C_FEEDBACK_DIVIDER
    C_ADC_VREF, C_FEEDBACK_DIVIDER = 3.3, float(info.get("FEEDBACK_DIVIDER", 1.0))
    print(__doc__.split("2.")[0])
    print("Commands: a number = pulse in us, + / - = step %d us, d <deg> = go to angle "
          "(uses config.py), o = open, q = quit" % JOG_STEP_US)
    us = 1500.0
    while True:
        s = input("pulse %s us > " % ("%.0f" % us if us else "-")).strip()
        if s == "q":
            break
        try:
            if s in ("+", "-") and us is None:
                us = 1500.0                     # after a goto: restart stepping from center
            if s == "+":
                us += JOG_STEP_US
            elif s == "-":
                us -= JOG_STEP_US
            elif s == "o":
                link.command("open"); us = None
            elif s.startswith("d "):
                link.command("goto " + s[2:]); us = None
            elif s:
                us = float(s)
            if us is not None:
                link.command("pulse %.0f" % us)
        except (ValueError, RuntimeError) as e:
            print("  ", e)
            continue
        link.wait(SETTLE_S)
        raws, mas, events = link.sample(SAMPLE_S)
        for e in events:
            if e[2] != "ok":                    # show safety events (stall_cutoff, limp, ...)
                print("   event:", ",".join(e))
        volts = np.mean(raws) / 4095 * C_ADC_VREF * C_FEEDBACK_DIVIDER
        print("   pot %6.0f +/- %3.0f counts (%.2f V at the servo)   current %6.0f mA" % (
            np.mean(raws), np.std(raws), volts, np.mean(mas)))
    print("\nPaste the pulse widths you found into hardware/firmware/config.py:\n"
          "  PULSE_CLOSED_US = ...\n  PULSE_OPEN_US = ...\nthen copy config.py to the Pico.")


# ---------- step 2: sweep ----------
def sweep(link, mock):
    rows = []
    for deg in range(0, int(OPEN_DEG) + 1, SWEEP_STEP_DEG):
        link.command("goto %d" % deg)
        link.wait(SETTLE_S)
        raws, mas, _ = link.sample(SAMPLE_S)
        r, sd = float(np.mean(raws)), float(np.std(raws))
        prompt = "%3d deg: pot %.0f +/- %.1f, current %.0f mA. Caliper gap mm (Enter = skip): " % (
            deg, r, sd, np.mean(mas))
        if mock:
            # Fake plant: true gap from its true angle, plus caliper error
            gap = round(theory_gap_mm(link.ser.plant.angle) + np.random.normal(0, 0.05), 2)
            print(prompt + str(gap))
        else:
            s = input(prompt).strip()
            gap = float(s) if s else None
        rows.append({"deg": deg, "pot_raw": r, "pot_std": sd, "gap_mm": gap,
                     "gap_mm_theory": round(theory_gap_mm(deg), 2)})
    link.command("open")

    raw = np.array([p["pot_raw"] for p in rows])
    deg = np.array([p["deg"] for p in rows], dtype=float)
    slope, intercept = np.polyfit(raw, deg, 1)          # deg = slope * raw + intercept
    resid = deg - (slope * raw + intercept)
    cal = load_cal() or {}
    cal["table"] = rows
    cal["fit"] = {"deg_per_count": float(slope), "deg_at_zero": float(intercept),
                  "max_residual_deg": float(np.max(np.abs(resid)))}
    # Each point is approached from the same side (counting up), so the servo's deadband
    # shifts every point about the same way instead of adding random error.
    print("\nStraight-line fit, max residual %.2f deg (pot nonlinearity + servo deadband)."
          % cal["fit"]["max_residual_deg"])

    measured = [p for p in rows if p["gap_mm"] is not None]
    if len(measured) >= 2:
        # gap = 2 * r * angle(rad)  ->  slope of gap vs angle(rad) = 2r
        k, _ = np.polyfit([math.radians(p["deg"]) for p in measured], [p["gap_mm"] for p in measured], 1)
        cal["pitch_r_mm_measured"] = float(k / 2)
        print("Measured gear radius %.2f mm (CAD %.1f). If it's off, the commanded angles "
              "aren't the real ones: re-check PULSE_* in jog." % (k / 2, PITCH_R_MM))

    save_cal(cal)
    with open(os.path.join(CAL_DIR, "sweep.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    closed = (0 - intercept) / slope
    opened = (OPEN_DEG - intercept) / slope
    print("\nPaste into hardware/firmware/config.py:\n  POT_RAW_CLOSED = %.0f\n  POT_RAW_OPEN = %.0f"
          % (closed, opened))
    print("Saved %s and sweep.csv" % CAL_FILE)


# ---------- step 3: blocks ----------
def blocks(link, mock):
    cal = load_cal()
    if not cal or "table" not in cal:
        raise SystemExit("Run `calibrate.py sweep` first.")
    results = []
    widths = iter([9.0, 15.0, 21.0]) if mock else None
    while True:
        if mock:
            w = next(widths, None)
            if w is None:
                break
            link.set_mock_scene("grasp", w)
        else:
            s = input("Put a block in, type its MEASURED width in mm (Enter = done): ").strip()
            if not s:
                break
            w = float(s)
        rows, events, result = link.run_cycle()
        ev = {name: t for t, name, _ in events}
        if result != "contact":
            print("   no contact detected (%s); check CONTACT_MA. Skipped." % result)
            continue
        # Stop reading: mean raw pot over the hold phase (fingers squeezing the block)
        hold = [r[2] for r in rows if ev["contact"] + 100 < r[0] < ev.get("release_cmd", 1e9)]
        raw = float(np.mean(hold))
        deg = float(raw_to_deg(cal, raw))
        results.append({"width_mm": w, "pot_raw": raw, "deg": deg, "gap_theory_mm": theory_gap_mm(deg)})
        print("   stop: pot %.0f = %.1f deg = %.1f mm by the gear formula (block %.2f mm)" % (
            raw, deg, theory_gap_mm(deg), w))
        link.wait(1.0)
    if not results:
        return
    # The window is fixed, not fitted to these stops. This step only checks that every
    # real block lands safely inside it.
    lo, hi = GRASP_WINDOW_DEG
    cal["blocks"] = results
    cal["grasp_window_deg"] = [lo, hi]
    save_cal(cal)
    print("\nGrasp window (fixed): %.0f to %.0f deg" % (lo, hi))
    ok = True
    for r in results:
        d = r["deg"]
        if not lo <= d <= hi:
            print("   !! %.2f mm block stops at %.1f deg: OUTSIDE the window" % (r["width_mm"], d))
            ok = False
        elif min(d - lo, hi - d) < EDGE_WARN_DEG:
            print("   !! %.2f mm block stops at %.1f deg: within %.0f deg of an edge" % (
                r["width_mm"], d, EDGE_WARN_DEG))
            ok = False
    print("All block stops are safely inside." if ok else "Check the blocks or jam post above.")
    print("Saved to %s" % CAL_FILE)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Gripper calibration (P1.4)")
    ap.add_argument("step", choices=["jog", "sweep", "blocks"])
    ap.add_argument("--port", help="serial port (default: auto-detect)")
    ap.add_argument("--mock", action="store_true", help="use the fake Pico, no hardware")
    a = ap.parse_args()
    if a.mock:
        CAL_DIR = os.path.join(ROOT, "hardware", "calibration", "mock")
        CAL_FILE = os.path.join(CAL_DIR, "pot_cal.json")
        np.random.seed(0)
    link = PicoLink(a.port, mock=a.mock, seed=0)
    try:
        {"jog": lambda: jog(link), "sweep": lambda: sweep(link, a.mock),
         "blocks": lambda: blocks(link, a.mock)}[a.step]()
    finally:
        link.close()
