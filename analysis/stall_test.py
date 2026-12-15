"""P1.1 stall test: measures the currents that set CONTACT_MA, STALL_MA and HARD_MAX_MA.

    python analysis/stall_test.py            # prompts for each setup, press Enter to go
    python analysis/stall_test.py --mock     # no hardware

empty: full close with nothing in the gripper (free-motion current).
21 mm and 9 mm block: move until almost touching, then push for PUSH_S and reopen.
Pushes are short (0.3 s) so the servo doesn't heat up. The firmware's own limits stay active.
Currents are averaged over CURRENT_AVG_N samples, the same way the firmware decides.
Saves everything to hardware/calibration/stall_test.json (mock: .../mock/).
"""
import argparse
import json
import os
import time

import numpy as np

from pico_link import PicoLink

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
PUSH_S = 0.3
REPEATS = 3
REST_S = 2.0
CLEAR_MM = 1.5          # gap left on each approach before pushing
SCENES = [("empty", None), ("21mm", 21.0), ("9mm", 9.0)]


def stream(link, pulse, seconds):
    """Send one pulse and record [t_ms, pot_raw, mA] for `seconds`, plus trip events."""
    link.ser.reset_input_buffer()       # drop lines streamed while resting
    link.send("pulse %d" % pulse)
    rows, trips = [], []
    for _ in range(600):                # record only from the Pico's reply onward
        f = link.readline()
        if len(f) >= 4 and f[0] == "E" and f[2] == "ok" and f[3].startswith("pulse"):
            break
    else:
        raise RuntimeError("The Pico didn't confirm the move. Stopping.")
    end, n_want = time.time() + seconds, int(seconds * 200)
    while (len(rows) < n_want) if link.mock else (time.time() < end):
        f = link.readline()
        if f and f[0] == "D" and len(f) >= 5:
            try:
                rows.append([float(f[1]), int(f[3]), float(f[4])])
            except ValueError:
                pass
        elif f and f[0] == "E" and f[2] in ("stall_cutoff", "hard_max", "limp", "error"):
            trips.append(f[2:])
    return rows, trips


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port")
    ap.add_argument("--mock", action="store_true")
    a = ap.parse_args()
    link = PicoLink(a.port, mock=a.mock)
    out = {"date": time.strftime("%Y-%m-%d %H:%M:%S"), "push_s": PUSH_S, "pushes": []}
    try:
        info = link.info()
        if info.get("sensor_ok") != "True":
            raise SystemExit("The current sensor isn't answering. Check its wiring.")
        n_avg = int(info["CURRENT_AVG_N"])
        closed, opened = float(info["PULSE_CLOSED_US"]), float(info["PULSE_OPEN_US"])
        us_of = lambda mm: closed + (opened - closed) * np.degrees(mm / 16.8) / float(info["OPEN_DEG"])
        out["firmware"] = info
        link.send("stream 1")
        rows, _ = stream(link, opened, 1.0)
        if not a.mock and np.median([r[1] for r in rows]) < 150:
            raise SystemExit("No position reading. Is the servo supply on?")
        for name, width in SCENES:
            what = "Take everything OUT of the gripper" if width is None else \
                "Put the %s block in, big faces toward the fingers" % name.replace("mm", " mm")
            link.send("stream 0")
            if not a.mock:
                input("\n%s. Hands off, then Enter: " % what)
                link.ser.reset_input_buffer()
            link.set_mock_scene("empty" if width is None else "grasp", width)
            link.send("stream 1")
            for k in range(REPEATS):
                start = opened if width is None else us_of(width + CLEAR_MM)
                stream(link, start, 0.6)
                # Empty: the whole stroke. Block: 400 us past contact = full push.
                target = 500 if width is None else max(500, us_of(width) - 400)
                rows, trips = stream(link, target, 0.8 if width is None else PUSH_S)
                stream(link, opened, 0.6)
                ma = np.convolve([r[2] for r in rows], np.ones(n_avg) / n_avg, "valid")
                raw = [r[1] for r in rows]
                res = {"scene": name, "peak_mA": float(max(ma)), "end_mA": float(np.mean(ma[-12:])),
                       "raw_start": raw[0], "raw_end": float(np.median(raw[-20:])),
                       "trips": trips, "rows": rows}
                out["pushes"].append(res)
                print("  %-5s #%d  peak %4.0f mA   at the end %4.0f mA   pot %4.0f -> %4.0f %s" % (
                    name, k + 1, res["peak_mA"], res["end_mA"], raw[0], res["raw_end"], trips or ""))
                link.wait(REST_S)
        p = out["pushes"]
        free_end = max(x["end_mA"] for x in p if x["scene"] == "empty")
        free_peak = max(x["peak_mA"] for x in p if x["scene"] == "empty")
        stall = [x["end_mA"] for x in p if x["scene"] != "empty"]
        print("\nFree: peak %.0f mA while moving, %.0f mA once stopped.  Pushing: %.0f to %.0f mA." % (
            free_peak, free_end, min(stall), max(stall)))
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        link.close()                # reopens the gripper
        d = os.path.join(ROOT, "hardware", "calibration", "mock" if a.mock else "")
        if out["pushes"]:
            with open(os.path.join(d, "stall_test.json"), "w") as f:
                json.dump(out, f)
            print("Saved stall_test.json")


if __name__ == "__main__":
    main()
