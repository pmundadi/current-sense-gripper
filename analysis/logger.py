"""P1.3 real-gripper logger: runs grip cycles on the Pico and saves one CSV per run.

Run from the project root:
    python analysis/logger.py --label grasp --runs 30          # prompts before each run
    python analysis/logger.py --label empty --runs 30 --no-prompt
    python analysis/logger.py --label jam --runs 3 --mock --plot   # no hardware

Columns (shared with the sim logger, locked 2026-12-03, see data/SCHEMA.md):
    t_ms, cmd_deg, meas_deg, meas_raw, effort, effort_unit, label, run_id, source
Real runs: effort = INA219 current (mA), meas_raw = pot ADC count, both unfiltered.
meas_deg = meas_raw through the calibration table (hardware/calibration/pot_cal.json);
left blank if there's no calibration yet (it can be recomputed later from meas_raw).

Next to each CSV, <run_id>.json keeps what the CSV can't: firmware events (contact,
stall_cutoff, ...), the firmware constants used, and the calibration file's date.
"""
import argparse
import csv
import json
import os
import time

import numpy as np

import calibrate
from pico_link import PicoLink

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT_DIR = os.path.join(ROOT, "data", "real")
COLUMNS = ["t_ms", "cmd_deg", "meas_deg", "meas_raw", "effort", "effort_unit",
           "label", "run_id", "source"]            # shared with the sim logger; see data/SCHEMA.md
LABELS = ["grasp", "empty", "jam"]
MIN_RATE_HZ = 200           # spec: log at 200 Hz or faster
MAX_GAP_MS = 12             # a gap longer than ~2 loops means lines were lost
COOLDOWN_S = 3.0            # rest between runs so the servo doesn't heat up


def next_run_number(out_dir, prefix):
    """real_grasp_000, real_grasp_001, ... continuing after files already saved."""
    nums = [int(f[len(prefix):len(prefix) + 3]) for f in os.listdir(out_dir)
            if f.startswith(prefix) and f.endswith(".csv") and f[len(prefix):len(prefix) + 3].isdigit()]
    return max(nums) + 1 if nums else 0


def check_rate(rows):
    """Returns (rate in Hz, longest gap in ms) from the Pico's own timestamps."""
    t = np.array([r[0] for r in rows])
    if len(t) < 2:
        return 0.0, 0.0
    return (len(t) - 1) / ((t[-1] - t[0]) / 1000), float(np.max(np.diff(t)))


def save_run(out_dir, run_id, label, rows, events, result, info, cal, source, width_mm=None):
    raw = np.array([r[2] for r in rows])
    fixed = calibrate.fix_pot(raw, [r[3] for r in rows], float(info.get("POT_COUNTS_PER_MA", 0)))
    meas = calibrate.raw_to_deg(cal, fixed) if cal else [None] * len(rows)
    with open(os.path.join(out_dir, run_id + ".csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(COLUMNS)
        for (t, cmd, r, ma), m in zip(rows, meas):
            w.writerow([t, cmd, "" if m is None else round(float(m), 3), r, ma, "mA",
                        label, run_id, source])
    rate, gap = check_rate(rows)
    meta = {"run_id": run_id, "label": label, "width_mm": width_mm, "result": result,
            "saved": time.strftime("%Y-%m-%d %H:%M:%S"),
            "events": [{"t_ms": t, "name": n, "value": v} for t, n, v in events],
            "rate_hz": round(rate, 1), "max_gap_ms": gap, "samples": len(rows),
            "firmware": info, "calibration_updated": cal.get("updated") if cal else None}
    with open(os.path.join(out_dir, run_id + ".json"), "w") as f:
        json.dump(meta, f, indent=2)
    return meta


def summarize(run_id, rows, events, result, cal, info):
    ev = {n: (t, v) for t, n, v in events}
    t_close = ev.get("close_cmd", (0, ""))[0]
    ma = np.array([r[3] for r in rows])
    after = np.array([r[0] for r in rows]) > t_close
    peak = ma[after].max() if after.any() else float("nan")
    stop = ""
    if "contact" in ev:
        stop = "stop %5.1f deg (firmware)" % float(ev["contact"][1])
        if cal and "grasp_window_deg" in cal:
            lo, hi = cal["grasp_window_deg"]
            fixed = calibrate.fix_pot([r[2] for r in rows], ma, float(info.get("POT_COUNTS_PER_MA", 0)))
            hold_raw = [x for r, x in zip(rows, fixed) if ev["contact"][0] + 100 < r[0] < ev.get("release_cmd", (1e9,))[0]]
            if hold_raw:
                d = float(calibrate.raw_to_deg(cal, np.mean(hold_raw)))
                stop += ", %5.1f deg (table) %s" % (d, "IN grasp window" if lo <= d <= hi else "outside window")
    rate, gap = check_rate(rows)
    warn = ""
    if rate < MIN_RATE_HZ * 0.99:
        warn += "  !! rate below %d Hz" % MIN_RATE_HZ
    if gap > MAX_GAP_MS:
        warn += "  !! %.0f ms gap (lost lines)" % gap
    if np.median(ma) < 0:
        warn += "  !! current is negative: INA219 VIN+/VIN- swapped?"
    print("%s  %-12s peak %5.0f mA  %s  [%d samples, %.0f Hz]%s" % (
        run_id, result, peak, stop, len(rows), rate, warn))


def plot_run(out_dir, run_id):
    import matplotlib.pyplot as plt
    with open(os.path.join(out_dir, run_id + ".csv")) as f:
        r = list(csv.DictReader(f))
    with open(os.path.join(out_dir, run_id + ".json")) as f:
        meta = json.load(f)
    t = [float(x["t_ms"]) for x in r]
    fig, (a1, a2) = plt.subplots(2, 1, sharex=True, figsize=(8, 5))
    a1.plot(t, [float(x["effort"]) for x in r], lw=0.8)
    a1.set_ylabel("current (mA)")
    deg = [float(x["meas_deg"]) if x["meas_deg"] else None for x in r]
    if deg[0] is not None:
        a2.plot(t, deg, lw=0.8, label="measured (pot)")
    else:
        a2.plot(t, [int(x["meas_raw"]) for x in r], lw=0.8, label="pot raw (no calibration)")
    a2.plot(t, [float(x["cmd_deg"]) for x in r], lw=0.8, ls="--", label="commanded")
    a2.set_ylabel("angle (deg)"); a2.set_xlabel("t (ms)"); a2.legend()
    for e in meta["events"]:
        if e["name"] in ("close_cmd", "contact", "stall_cutoff", "hard_max", "release_cmd"):
            for a in (a1, a2):
                a.axvline(e["t_ms"], color="gray", lw=0.6)
            a1.text(e["t_ms"], a1.get_ylim()[1], e["name"], fontsize=7, rotation=90, va="top")
    a1.set_title(run_id + "  (" + meta["result"] + ")")
    fig.tight_layout()
    plt.show()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Log real grip cycles (P1.3)")
    ap.add_argument("--label", required=True, choices=LABELS)
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--width", type=float, help="object width in mm, saved in the run's JSON")
    ap.add_argument("--port", help="serial port (default: auto-detect)")
    ap.add_argument("--no-prompt", action="store_true", help="don't wait for Enter between runs")
    ap.add_argument("--mock", action="store_true", help="fake Pico, no hardware; saves to data/mock/")
    ap.add_argument("--plot", action="store_true", help="plot the last run when done")
    a = ap.parse_args()

    out_dir = os.path.join(ROOT, "data", "mock") if a.mock else OUT_DIR
    os.makedirs(out_dir, exist_ok=True)
    if a.mock:
        calibrate.CAL_FILE = os.path.join(ROOT, "hardware", "calibration", "mock", "pot_cal.json")
    cal = calibrate.load_cal()
    if cal is None:
        print("No calibration file yet: meas_deg will be blank (meas_raw is still saved).")
    source = "mock" if a.mock else "real"      # mock runs never get mixed into real data

    link = PicoLink(a.port, mock=a.mock, seed=None)
    info = link.info()
    if info.get("sensor_ok") != "True":
        raise SystemExit("Pico says the INA219 isn't answering. Check SDA/SCL/3V3/GND wiring.")
    print("Pico on %s, loop %s Hz. Saving to %s" % (link.port, info["LOOP_HZ"], out_dir))

    prefix = "%s_%s_" % (source, a.label)
    last = None
    try:
        for _ in range(a.runs):
            run_id = prefix + "%03d" % next_run_number(out_dir, prefix)
            if not a.no_prompt:
                s = input("Set up the rig for '%s', then Enter to run %s (q = quit): " % (a.label, run_id))
                if s.strip().lower() == "q":
                    break
            link.set_mock_scene(a.label, a.width)
            rows, events, result = link.run_cycle()
            save_run(out_dir, run_id, a.label, rows, events, result, info, cal, source, a.width)
            summarize(run_id, rows, events, result, cal, info)
            last = run_id
            link.wait(COOLDOWN_S)
    except KeyboardInterrupt:
        print("\nStopped. Sending `stop` (gripper opens).")
        link.send("stop")
    finally:
        link.close()
    if a.plot and last:
        plot_run(out_dir, last)
