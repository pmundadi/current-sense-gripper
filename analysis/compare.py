"""Phase 3: compare the sim to the real gripper, run by run and group by group.

    python analysis/compare.py

Reads data/real/ and data/sim/ (same CSV schema, see data/SCHEMA.md; both log current in mA,
so no rescaling is needed). Writes:
    analysis/figures/p3_traces.png    P3.1  real vs sim angle and current, per group
    analysis/figures/p3_features.png  P3.2  feature comparison, per group
    data/compare_features.csv         P3.2  one row of features per run
and prints the feature table (P3.2) and the before/after errors of the two sim fits (P3.3).

Every time is measured from the close command. Features per run:
    stop_deg   where the fingers stopped: the firmware's contact angle, or for a run with no
               contact the median angle over the last STOP_WINDOW_MS before release
    t_stop_ms  time from close command to the contact event (no-contact runs: first time the
               angle is within SETTLE_TOL_DEG of stop_deg and stays there)
    speed_dps  fastest closing speed (angle smoothed over SMOOTH_N samples)
    peak_ma    highest current (smoothed over SMOOTH_N samples, like the firmware's average)
    move_ma    mean current while the fingers sweep through MOVE_BAND_DEG with nothing touching
               (jam runs stop before the band, so they have none)
    hold_ma    MEAN current while holding: HOLD_SKIP_MS after contact up to release
               (no-contact runs: the last STOP_WINDOW_MS before release). Mean, not median: the
               real servo pulses full current on and off every 20 ms frame, so the median of a
               hold is either ~0 or ~600 mA and means nothing. The mean is the average draw.
    hold_deg   median angle over the same window
    push_deg   hold_deg - stop_deg: how far the fingers sit from the hold command (the hold command is
               the contact angle, HOLD_OFFSET_DEG = 0). The servo's current follows this error.

Provisional: all angles go through the Dec 9 pot calibration, which used the printed blocks as
gauges at their CAD widths. Until the blocks are measured with calipers, stop angles in degrees
are only as good as that assumption. Real-vs-sim differences are still fair, because both sides
use the same calibration.
"""
import csv
import glob
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                                 # noqa: E402
import numpy as np                                              # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
FIG_DIR = os.path.join(ROOT, "analysis", "figures")
OUT_CSV = os.path.join(ROOT, "data", "compare_features.csv")
OLD_SIM_SUMMARY = os.path.join(ROOT, "data", "sim_old_dec10", "summary.csv")   # sim before the finger-give fit
PRE_TUNE_DIR = os.path.join(ROOT, "data", "sim_old_dec11")   # sim before the P3.3 tune (friction, inertia, speed)

SMOOTH_N = 8            # samples (40 ms at 200 Hz); same as the firmware's CURRENT_AVG_N
STOP_WINDOW_MS = 300    # window before release used for no-contact runs
HOLD_SKIP_MS = 200      # skip the re-command transient right after contact
SETTLE_TOL_DEG = 2.0
EDGE_MS = 50            # > half the smoothing window (SMOOTH_N x 5 ms)
MOVE_BAND_DEG = (90, 70) # free-closing band for move_ma, past the start-up current spike
PLOT_MS = (-100, 1500)  # time range shown in the trace plot

# Runs kept out of the group statistics (still listed in compare_features.csv).
SUSPECT = {
    "real_grasp_015": "15 mm block but contact at 50.3 deg (others 40.3-41.0) and almost no hold current; cause unknown",
}

# Groups: (name, label, nominal width in mm or None)
GROUPS = [("empty", "empty", None), ("grasp 9 mm", "grasp", 9.0), ("grasp 15 mm", "grasp", 15.0),
          ("grasp 21 mm", "grasp", 21.0), ("jam 27 mm", "jam", None)]
FEATURES = ["stop_deg", "t_stop_ms", "speed_dps", "peak_ma", "move_ma", "hold_ma", "hold_deg", "push_deg"]


def smooth(x):
    return np.convolve(x, np.ones(SMOOTH_N) / SMOOTH_N, mode="same")


def load_run(json_path):
    with open(json_path) as f:
        m = json.load(f)
    with open(json_path[:-5] + ".csv") as f:
        rows = list(csv.DictReader(f))
    # real JSON stores events as dicts, sim JSON as [t_ms, name, value] lists
    ev = {}
    for e in m["events"]:
        t, name, value = (e["t_ms"], e["name"], e["value"]) if isinstance(e, dict) else e
        ev[name] = (t, value)
    t_close, t_rel = ev["close_cmd"][0], ev["release_cmd"][0]
    t = np.array([float(r["t_ms"]) for r in rows]) - t_close
    deg = np.array([float(r["meas_deg"]) for r in rows])
    ma = np.array([float(r["effort"]) for r in rows])
    t_rel -= t_close

    if "contact" in ev:
        stop = float(ev["contact"][1])
        t_stop = ev["contact"][0] - t_close
        hold = (t > t_stop + HOLD_SKIP_MS) & (t < t_rel)
    else:
        hold = (t > t_rel - STOP_WINDOW_MS) & (t < t_rel)
        stop = float(np.median(deg[hold]))
        # smoothing reaches EDGE_MS ahead, so stop checking that long before the release
        off = np.nonzero((t > 0) & (t < t_rel - EDGE_MS) & (np.abs(smooth(deg) - stop) > SETTLE_TOL_DEG))[0]
        t_stop = t[off[-1] + 1] if len(off) else 0.0    # first sample after the last one outside
    closing = (t > 0) & (t < t_rel)
    band = closing & (deg < MOVE_BAND_DEG[0]) & (deg > MOVE_BAND_DEG[1]) & (t < t_stop)
    speed = -np.gradient(smooth(deg), t / 1000.0)
    width = m.get("block_nominal_mm", m.get("width_mm")) if m["label"] == "grasp" else None
    return {"run_id": m["run_id"], "source": m["run_id"].split("_")[0], "label": m["label"],
            "width_mm": width, "result": m["result"], "t": t, "deg": deg, "ma": ma,
            "stop_deg": stop, "t_stop_ms": t_stop,
            "speed_dps": float(speed[closing][SMOOTH_N:-SMOOTH_N].max()),
            "peak_ma": float(smooth(ma)[closing].max()),
            "move_ma": float(ma[band].mean()) if m["label"] != "jam" else np.nan,
            "hold_ma": float(ma[hold].mean()), "hold_deg": float(np.median(deg[hold])),
            "push_deg": float(np.median(deg[hold])) - stop}


def in_group(r, label, width):
    return r["label"] == label and (width is None or r["width_mm"] == width)


def stats(runs, feature):
    v = np.array([r[feature] for r in runs])
    return (np.nan, np.nan) if np.isnan(v).all() else (v.mean(), v.std())


def print_table(real, sim):
    print("P3.2  mean (sd) per group.  real n / sim n.  diff = sim - real")
    for name, label, width in GROUPS:
        r = [x for x in real if in_group(x, label, width) and x["run_id"] not in SUSPECT]
        s = [x for x in sim if in_group(x, label, width)]
        print("\n%s   (real %d / sim %d)" % (name, len(r), len(s)))
        for f in FEATURES:
            (rm, rs), (sm, ss) = stats(r, f), stats(s, f)
            print("  %-10s real %7.1f (%5.1f)   sim %7.1f (%5.1f)   diff %+7.1f" % (f, rm, rs, sm, ss, sm - rm))
    print("\nLeft out of the stats:")
    for k, why in SUSPECT.items():
        x = next(r for r in real if r["run_id"] == k)
        print("  %s: stop %.1f deg, mean hold %.0f mA. %s" % (k, x["stop_deg"], x["hold_ma"], why))


def before_after(real, sim):
    """P3.3: stop-angle error of the Dec 10 sim (gear geometry only) vs the Dec 11 fit."""
    if not os.path.exists(OLD_SIM_SUMMARY):
        print("\nP3.3 skipped: %s not found" % OLD_SIM_SUMMARY)
        return
    with open(OLD_SIM_SUMMARY) as f:
        old = list(csv.DictReader(f))
    for r in old:   # old summary stores the block width in metres; snap to the nominal size
        r["width_mm"] = min([9.0, 15.0, 21.0], key=lambda w: abs(w - 1000 * float(r["block_m"] or 0)))
    print("\nP3.3  stop angle, sim minus real (deg).  Before = Dec 10 sim (gear geometry only), after = current sim")
    for name, label, width in GROUPS:
        real_mean = np.mean([x["stop_deg"] for x in real if in_group(x, label, width) and x["run_id"] not in SUSPECT])
        o = [float(x["stop_deg"]) for x in old if x["label"] == label and (width is None or x["width_mm"] == width)]
        n = np.mean([x["stop_deg"] for x in sim if in_group(x, label, width)])
        print("  %-12s real %5.1f   before %+5.1f   after %+5.1f" % (name, real_mean, np.mean(o) - real_mean, n - real_mean))


def before_after_tune(real, sim):
    """P3.3: every feature, sim minus real, before and after the gearbox friction / inertia / speed tune."""
    if not os.path.isdir(PRE_TUNE_DIR):
        print("\nP3.3 tune table skipped: %s not found" % PRE_TUNE_DIR)
        return
    old = [load_run(p) for p in sorted(glob.glob(os.path.join(PRE_TUNE_DIR, "sim_*.json")))]
    print("\nP3.3  sim minus real, before -> after the tune (GEAR_DAMPING, ARMATURE, NO_LOAD_SPEED)")
    print("  %-12s" % "" + "".join("%17s" % f for f in FEATURES))
    for name, label, width in GROUPS:
        r = [x for x in real if in_group(x, label, width) and x["run_id"] not in SUSPECT]
        cells = []
        for f in FEATURES:
            rm = stats(r, f)[0]
            b, a = (stats([x for x in runs if in_group(x, label, width)], f)[0] - rm for runs in (old, sim))
            cells.append("" if np.isnan(rm) else "%+7.1f ->%+7.1f" % (b, a))
        print("  %-12s" % name + "".join("%17s" % c for c in cells))


def plot_traces(real, sim):
    fig, ax = plt.subplots(len(GROUPS), 2, figsize=(11, 2.3 * len(GROUPS)), sharex=True)
    for i, (name, label, width) in enumerate(GROUPS):
        for runs, color in [(sim, "tab:orange"), (real, "tab:blue")]:
            for r in runs:
                if in_group(r, label, width):
                    style = dict(color="red", lw=1.2) if r["run_id"] in SUSPECT else dict(color=color, lw=0.6, alpha=0.5)
                    ax[i, 0].plot(r["t"], r["deg"], **style)
                    ax[i, 1].plot(r["t"], r["ma"], **style)
        ax[i, 0].set_ylabel("%s\nangle (deg)" % name)
        ax[i, 1].set_ylabel("current (mA)")
    for a in ax.flat:
        a.set_xlim(*PLOT_MS)
        a.grid(alpha=0.3)
    for a in ax[-1]:
        a.set_xlabel("ms since close command")
    ax[0, 0].plot([], [], color="tab:blue", label="real")
    ax[0, 0].plot([], [], color="tab:orange", label="sim")
    ax[0, 0].plot([], [], color="red", label="suspect real run")
    ax[0, 0].legend(fontsize=8, loc="upper right")
    fig.suptitle("P3.1  Real vs sim, raw (unscaled) angle and current")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, "p3_traces.png"), dpi=120)


def plot_features(real, sim):
    fig, ax = plt.subplots(1, len(FEATURES), figsize=(3 * len(FEATURES), 3.6))
    x = np.arange(len(GROUPS))
    for j, f in enumerate(FEATURES):
        for k, (runs, color, dx) in enumerate([(real, "tab:blue", -0.15), (sim, "tab:orange", 0.15)]):
            for i, (name, label, width) in enumerate(GROUPS):
                g = [r for r in runs if in_group(r, label, width) and r["run_id"] not in SUSPECT]
                m, s = stats(g, f)
                ax[j].errorbar(i + dx, m, yerr=s, fmt="o", color=color, capsize=3,
                               label=("real", "sim")[k] if i == 0 else None)
        ax[j].set_xticks(x, [g[0] for g in GROUPS], rotation=45, ha="right", fontsize=8)
        ax[j].set_title(f)
        ax[j].grid(alpha=0.3)
    ax[0].legend(fontsize=8)
    fig.suptitle("P3.2  Features, mean +/- sd (suspect runs left out)")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, "p3_features.png"), dpi=120)


def save_features(runs):
    cols = ["run_id", "source", "label", "width_mm", "result"] + FEATURES + ["suspect"]
    with open(OUT_CSV, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in runs:
            row = [r[c] for c in cols[:-1]] + [r["run_id"] in SUSPECT]
            w.writerow([("%.1f" % v) if isinstance(v, float) else v for v in row])


def main():
    real = [load_run(p) for p in sorted(glob.glob(os.path.join(ROOT, "data", "real", "real_*.json")))]
    sim = [load_run(p) for p in sorted(glob.glob(os.path.join(ROOT, "data", "sim", "sim_*.json")))]
    os.makedirs(FIG_DIR, exist_ok=True)
    print_table(real, sim)
    before_after(real, sim)
    before_after_tune(real, sim)
    save_features(real + sim)
    plot_traces(real, sim)
    plot_features(real, sim)
    print("\nwrote %s, analysis/figures/p3_traces.png, analysis/figures/p3_features.png" % os.path.relpath(OUT_CSV, ROOT))


if __name__ == "__main__":
    main()
