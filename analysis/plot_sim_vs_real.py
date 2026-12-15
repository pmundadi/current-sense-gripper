"""One clean sim-vs-real figure for a single grasp (21 mm block): finger angle and closing current.

    python analysis/plot_sim_vs_real.py     # writes analysis/figures/sim_vs_real_grasp.png

Picks the real and sim 21 mm runs whose contact angle is the median of their group, so neither
is cherry-picked. Current is shown only up to contact: while holding, the real servo pulses
0/600 mA every 20 ms and the sim's hold current doesn't match (see P3_RESULTS.md).
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                                 # noqa: E402
import numpy as np                                              # noqa: E402

import compare                                                  # same loader and features as P3

BLOCK_MM = 21.0
T_RANGE_MS = (-50, 450)        # around the close: start of motion to well after contact
CURRENT_AFTER_CONTACT_MS = 20  # stop the current trace just after contact
OUT = os.path.join(compare.FIG_DIR, "sim_vs_real_grasp.png")
REAL_C, SIM_C = "#1f5fa8", "#e07b1a"


def trailing_mean(x):
    """Average of the last SMOOTH_N samples, like the firmware: uses only past samples, so the
    plotted current never rises before the real one does."""
    n = compare.SMOOTH_N
    return np.convolve(x, np.ones(n) / n)[:len(x)]


def median_run(source):
    import glob
    runs = [compare.load_run(p) for p in sorted(glob.glob(os.path.join(
        compare.ROOT, "data", source, source + "_grasp_*.json")))]
    runs = [r for r in runs if r["width_mm"] == BLOCK_MM and r["run_id"] not in compare.SUSPECT]
    order = sorted(runs, key=lambda r: r["stop_deg"])
    return order[len(order) // 2]


def main():
    real, sim = median_run("real"), median_run("sim")
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(6.4, 5.2), sharex=True,
                                 gridspec_kw=dict(height_ratios=[3, 2]))
    for r, c, name in [(real, REAL_C, "real"), (sim, SIM_C, "sim (MuJoCo)")]:
        a1.plot(r["t"], r["deg"], color=c, lw=1.8, label=name)
        a1.axvline(r["t_stop_ms"], color=c, lw=1, ls=":")
        keep = r["t"] <= r["t_stop_ms"] + CURRENT_AFTER_CONTACT_MS
        a2.plot(r["t"][keep], trailing_mean(r["ma"])[keep], color=c, lw=1.8)
    a1.set_ylabel("finger angle (deg)")
    a1.set_title("Closing on a 21 mm block: real gripper vs simulation", fontsize=12)
    a1.plot([], [], color="0.4", lw=1, ls=":", label="contact detected")
    a1.legend(frameon=False, loc="upper right")
    a2.set_ylabel("servo current (mA)")
    a2.set_xlabel("time since close command (ms)")
    a2.text(0.98, 0.08, "40 ms trailing average, shown until contact", transform=a2.transAxes,
            fontsize=8, color="0.35", ha="right")
    for a in (a1, a2):
        a.grid(alpha=0.3)
        a.spines[["top", "right"]].set_visible(False)
    a2.set_xlim(*T_RANGE_MS)
    a2.set_ylim(0, 700)
    fig.text(0.01, 0.005, "Median run of each (5 real, 10 sim). Sim friction, inertia and finger "
             "compliance were fitted to the real runs.", fontsize=7, color="0.4")
    fig.tight_layout(rect=(0, 0.02, 1, 1))
    fig.savefig(OUT, dpi=200)
    print("contact: real %.1f deg at %.0f ms, sim %.1f deg at %.0f ms" % (
        real["stop_deg"], real["t_stop_ms"], sim["stop_deg"], sim["t_stop_ms"]))
    print("wrote", os.path.relpath(OUT, compare.ROOT))


if __name__ == "__main__":
    main()
