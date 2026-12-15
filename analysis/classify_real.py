"""P1.7 on real data: set the grasp window from the training runs, test it on the held-out block.

    python analysis/classify_real.py          # prints the results, saves analysis/figures/*.png

Training: empty, jam, and grasps on the 9 and 21 mm blocks.
Held out: every 15 mm grasp. It is never used to pick a threshold.
The classifier sees only what the firmware reports: the contact angle and the run result.
Window edges are the midpoints between neighbouring groups:
    low  = between where an empty close ends and the smallest 9 mm contact angle
    high = between the largest 21 mm contact angle and the smallest jam contact angle
"""
import csv
import glob
import json
import os
import sys

import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "ros2", "gripper_driver", "gripper_driver"))
import classifier                                               # noqa: E402

HELD_OUT_MM = 15.0
LABELS = ["grasp", "empty", "jam"]


def load():
    runs = []
    for p in sorted(glob.glob(os.path.join(ROOT, "data", "real", "real_*.json"))):
        with open(p) as f:
            m = json.load(f)
        with open(p[:-5] + ".csv") as f:
            rows = list(csv.DictReader(f))
        t, deg, ma = (np.array([float(r[k]) for r in rows]) for k in ("t_ms", "meas_deg", "effort"))
        ev = {e["name"]: e for e in m["events"]}
        t_close, t_rel = ev["close_cmd"]["t_ms"], ev["release_cmd"]["t_ms"]
        contact = float(ev["contact"]["value"]) if "contact" in ev else None
        # Current just before the decision: 60 ms up to contact, or once stopped if there was none
        t_dec = ev["contact"]["t_ms"] if contact is not None else t_rel
        runs.append({"id": m["run_id"], "label": m["label"], "width": m.get("width_mm"),
                     "result": m["result"], "contact": contact, "t": t - t_close, "ma": ma,
                     "push_ma": float(ma[(t > t_dec - 60) & (t <= t_dec)].mean()),
                     "stop": contact if contact is not None else
                     float(np.median(deg[(t > t_rel - 300) & (t < t_rel)]))})
    return runs


def window(train):
    g = [r["contact"] for r in train if r["label"] == "grasp"]
    return ((max(r["stop"] for r in train if r["label"] == "empty") + min(g)) / 2,
            (max(g) + min(r["contact"] for r in train if r["label"] == "jam")) / 2)


def main():
    runs = load()
    test = [r for r in runs if r["label"] == "grasp" and r["width"] == HELD_OUT_MM]
    train = [r for r in runs if r not in test]
    lo, hi = window(train)
    print("%d training runs, %d held-out runs" % (len(train), len(test)))
    for name, sel in [("empty (end of stroke)", lambda r: r["label"] == "empty"),
                      ("grasp 9 mm", lambda r: r["label"] == "grasp" and r["width"] == 9),
                      ("grasp 15 mm (held out)", lambda r: r in test),
                      ("grasp 21 mm", lambda r: r["label"] == "grasp" and r["width"] == 21),
                      ("jam 27 mm", lambda r: r["label"] == "jam")]:
        s = [r for r in runs if sel(r)]
        a, c = [r["stop"] for r in s], [r["push_ma"] for r in s]
        print("  %-23s n=%2d  stop %5.1f to %5.1f deg   current %4.0f to %4.0f mA" % (
            name, len(s), min(a), max(a), min(c), max(c)))
    print("window from training runs: %.1f to %.1f deg" % (lo, hi))

    ok = lambda r, w: classifier.classify(r["result"], r["contact"], *w) == r["label"]
    # Leave one out: re-pick the window without each training run, then classify that run
    loo = [ok(r, window([x for x in train if x is not r])) for r in train]
    print("training runs, leave-one-out: %d/%d" % (sum(loo), len(loo)))
    print("held-out 15 mm grasps:        %d/%d" % (sum(ok(r, (lo, hi)) for r in test), len(test)))
    used = (classifier.REAL_GRASP_MIN_DEG, classifier.REAL_GRASP_MAX_DEG)
    print("window in classifier.py: %g to %g deg -> %d/%d of all runs" % (
        *used, sum(ok(r, used) for r in runs), len(runs)))
    plot(runs, test, used)


def plot(runs, test, win):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ink, ink2, grid = "#191919", "#666666", "#e7e7e7"
    color = {"grasp": "#257de0", "empty": "#f47230", "jam": "#00b894"}
    mark = {"grasp": "o", "empty": "s", "jam": "^"}
    plt.rcParams.update({"font.family": "sans-serif", "font.size": 10, "text.color": ink,
                         "axes.labelcolor": ink2, "xtick.color": ink2, "ytick.color": ink2,
                         "axes.edgecolor": "#c2c2c2"})
    fig, (a, b) = plt.subplots(1, 2, figsize=(11.5, 4.6), gridspec_kw={"width_ratios": [1.15, 1]})
    for lab in LABELS:
        for held in (False, True):
            s = [r for r in runs if r["label"] == lab and (r in test) == held]
            if s:
                a.scatter([r["stop"] for r in s], [r["push_ma"] for r in s], s=70, marker=mark[lab],
                          facecolor="white" if held else color[lab],
                          edgecolor=color[lab] if held else "white", linewidth=1.8 if held else 1, zorder=3,
                          label=lab + (", held-out 15 mm block" if held else ""))
    a.axvspan(*win, color="#f4f4f4", zorder=0)
    a.text(sum(win) / 2, 715, "grasp window %g to %g deg" % win, ha="center", color=ink2, fontsize=9)
    for x, y, s in [(22, 365, "9 mm"), (44, 665, "15 mm"), (62, 665, "21 mm"), (84, 665, "27 mm"), (11, 45, "empty")]:
        a.text(x, y, s, ha="center", color=ink, fontsize=9)
    a.set(xlim=(0, 100), ylim=(0, 750), xlabel="angle where the fingers stopped (deg, 0 = closed)",
          ylabel="current just before the decision (mA)")
    a.set_title("Where the fingers stop separates the labels", loc="left", fontsize=11, color=ink)
    a.legend(frameon=False, fontsize=9, loc="center right", bbox_to_anchor=(1.0, 0.28))
    pick = {"grasp": "real_grasp_005", "empty": "real_empty_005", "jam": "real_jam_005"}
    end = {"grasp": ("grasp, 21 mm block", 245), "empty": ("empty", 30), "jam": ("jam", 345)}
    for lab in LABELS:
        r = next(x for x in runs if x["id"] == pick[lab])
        m = np.convolve(r["ma"], np.ones(8) / 8, "same")        # 40 ms average, for display only
        k = (r["t"] > -100) & (r["t"] < 900)
        b.plot(r["t"][k], m[k], color=color[lab], lw=2)
        b.text(915, end[lab][1] - 12, end[lab][0], color=ink, fontsize=9)
    b.set(xlim=(-100, 1330), ylim=(0, 750), xlabel="time since the close command (ms)",
          ylabel="current, 40 ms average (mA)")
    b.set_xticks([0, 300, 600, 900])
    b.set_title("One run of each", loc="left", fontsize=11, color=ink)
    for x in (a, b):
        x.grid(color=grid, lw=0.8); x.set_axisbelow(True)
        x.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    d = os.path.join(ROOT, "analysis", "figures")
    os.makedirs(d, exist_ok=True)
    fig.savefig(os.path.join(d, "real_classifier.png"), dpi=200)
    print("Saved analysis/figures/real_classifier.png")


if __name__ == "__main__":
    main()
