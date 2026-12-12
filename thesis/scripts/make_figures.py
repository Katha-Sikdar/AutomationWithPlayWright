"""Data figures for Chapter 4.

Every value below is copied from the submitted paper (Table II, Fig. 1,
Fig. 2 and Section IV), which in turn was produced from the measured
result files. No value is simulated. Run:  python3 scripts/make_figures.py
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
import numpy as np

OUT = Path(__file__).resolve().parent.parent / "figures"
OUT.mkdir(exist_ok=True)

# Validated categorical slots (dataviz default palette, light mode).
BLUE, ORANGE, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
INK, INK2, GRID = "#191919", "#666666", "#e4e4e4"

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["TeX Gyre Termes", "Nimbus Roman", "Times New Roman", "DejaVu Serif"],
    "mathtext.fontset": "stix",
    "font.size": 11,
    "axes.edgecolor": INK2, "axes.labelcolor": INK, "axes.linewidth": 0.6,
    "xtick.color": INK2, "ytick.color": INK2,
    "xtick.labelcolor": INK, "ytick.labelcolor": INK,
    "axes.spines.top": False, "axes.spines.right": False,
    "pdf.fonttype": 42,
})

GROUP = {  # arm -> (group label, colour)
    "S0": ("Baseline", YELLOW), "S0rl": ("Baseline", YELLOW), "S1": ("Baseline", YELLOW),
    "S3": ("In-process", ORANGE), "S3off": ("In-process", ORANGE),
    "S4": ("Sidecar JWT", BLUE), "S4es": ("Sidecar JWT", BLUE),
    "S5": ("Sidecar + OPA", AQUA), "S6": ("Sidecar + OPA", AQUA), "S6fo": ("Sidecar + OPA", AQUA),
}

# Table II at 1.0 x lambda* (S2 excluded: environmental outlier).
P99 = {"S0": 14.35, "S0rl": 11.21, "S1": 14.03, "S3": 15.23, "S3off": 17.58,
       "S4": 8.21, "S4es": 8.19, "S5": 10.31, "S6": 16.62, "S6fo": 16.74}
DP99 = {"S0": 3.14, "S0rl": 0.00, "S1": 2.83, "S3": 4.03, "S3off": 6.37,
        "S4": -3.00, "S4es": -3.02, "S5": -0.89, "S6": 5.41, "S6fo": 5.53}
COV_S4 = 34.5  # as reported; see the note on \CovSfour in main.tex
COV = {"S0": 0.0, "S0rl": 14.6, "S1": 0.0, "S3": 85.2, "S3off": 85.2,
       "S4": COV_S4, "S4es": COV_S4, "S5": 85.2, "S6": 82.8, "S6fo": 82.8}


def legend_handles(groups):
    from matplotlib.patches import Patch
    seen, hs = set(), []
    for g, c in groups:
        if g not in seen:
            seen.add(g)
            hs.append(Patch(facecolor=c, edgecolor="none", label=g))
    return hs


def fig_p99():
    arms = list(P99)
    vals = [P99[a] for a in arms]
    cols = [GROUP[a][1] for a in arms]
    fig, ax = plt.subplots(figsize=(6.0, 3.0))
    x = np.arange(len(arms))
    ax.bar(x, vals, width=0.68, color=cols, edgecolor="white", linewidth=1.5, zorder=3)
    for xi, v in zip(x, vals):
        ax.text(xi, v + 0.35, f"{v:.2f}", ha="center", va="bottom", fontsize=9, color=INK,
                bbox=dict(facecolor="white", edgecolor="none", pad=0.6))
    ax.axhline(P99["S0rl"], color=INK2, lw=0.9, ls="--", zorder=2)
    ax.set_xticks(x, arms)
    ax.set_ylabel("$p_{99}$ latency (ms)")
    ax.set_ylim(0, 20)
    ax.yaxis.grid(True, color=GRID, lw=0.6, zorder=0)
    from matplotlib.lines import Line2D
    hs = legend_handles(GROUP[a] for a in arms) + [Line2D([], [], color=INK2, lw=0.9, ls="--", label="S0rl control")]
    ax.legend(handles=hs, frameon=False, fontsize=9, ncol=5, columnspacing=1.0, handlelength=1.4, loc="upper center", bbox_to_anchor=(0.5, 1.13))
    fig.tight_layout()
    fig.savefig(OUT / "fig_p99_by_arm.pdf")
    plt.close(fig)


def fig_heatmap():
    risks = ["API1", "API2", "API4", "API5", "API8", "A10"]
    rows = {
        "S0":    [0.00, 0.00, 0.00, 0.00, 0.00, 0.00],
        "S0rl":  [0.12, 0.07, 0.14, 0.18, 0.16, 0.17],
        "S3":    [1.00, 1.00, 0.14, 1.00, 1.00, 1.00],
        "S3off": [1.00, 1.00, 0.14, 1.00, 1.00, 1.00],
        "S4":    [0.12, 1.00, 0.14, 0.18, 1.00, 0.17],
        "S4es":  [0.12, 1.00, 0.14, 0.18, 1.00, 0.17],
        "S5":    [1.00, 1.00, 0.14, 1.00, 1.00, 1.00],
        "S6":    [1.00, 1.00, 0.00, 1.00, 1.00, 1.00],
    }
    data = np.array(list(rows.values()))
    cmap = LinearSegmentedColormap.from_list("seqblue", ["#f4f8fd", "#9dc8f7", "#257de0", "#0e3d7e"])
    fig, ax = plt.subplots(figsize=(5.6, 3.9))
    im = ax.imshow(data, cmap=cmap, vmin=0, vmax=1, aspect="auto")
    ax.set_xticks(range(len(risks)), risks)
    ax.set_yticks(range(len(rows)), list(rows))
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_xticks(np.arange(-0.5, len(risks)), minor=True)
    ax.set_yticks(np.arange(-0.5, len(rows)), minor=True)
    ax.grid(which="minor", color="white", lw=2)
    ax.tick_params(which="minor", length=0)
    for i in range(data.shape[0]):
        for j in range(data.shape[1]):
            v = data[i, j]
            ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=9,
                    color="white" if v > 0.55 else INK)
    # highlight the S0rl vs S4 comparison
    for r in (1, 4):
        ax.add_patch(plt.Rectangle((-0.5, r - 0.5), len(risks), 1, fill=False,
                                   edgecolor=ORANGE, lw=1.6))
    cb = fig.colorbar(im, ax=ax, fraction=0.04, pad=0.03)
    cb.set_label("attack block rate")
    cb.outline.set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / "fig_heatmap.pdf")
    plt.close(fig)


def fig_outage():
    risks = ["API1", "API2", "API5", "API8", "A10"]
    lo_cp = 0.692  # exact Clopper-Pearson lower bound for 10/10 trials
    closed = [1.0] * 5
    closed_ci = [(lo_cp, 1.0)] * 5
    opened = [0.389, 1.0, 0.402, 1.0, 0.401]
    opened_ci = [(0.223, 0.554), (lo_cp, 1.0), (0.227, 0.578), (lo_cp, 1.0), (0.235, 0.567)]
    x = np.arange(len(risks))
    w = 0.36
    fig, ax = plt.subplots(figsize=(5.8, 3.1))
    for off, vals, cis, col, lab in ((-w / 2, closed, closed_ci, BLUE, "S6oc (fail-closed)"),
                                     (w / 2, opened, opened_ci, ORANGE, "S6fooc (fail-open)")):
        err = np.array([[v - c[0] for v, c in zip(vals, cis)], [c[1] - v for v, c in zip(vals, cis)]])
        ax.bar(x + off, vals, width=w, color=col, edgecolor="white", linewidth=1.5, label=lab, zorder=3)
        ax.errorbar(x + off, vals, yerr=err, fmt="none", ecolor=INK, elinewidth=0.9, capsize=3, zorder=4)
        for xi, v in zip(x + off, vals):
            if v < 0.99:
                ax.text(xi, 0.04, f"{v:.3f}", ha="center", va="bottom", fontsize=9.5, color="white",
                        fontweight="bold", zorder=5)
    ax.set_xticks(x, risks)
    ax.set_ylim(0, 1.12)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.set_ylabel("attack block rate")
    ax.yaxis.grid(True, color=GRID, lw=0.6, zorder=0)
    ax.legend(frameon=False, fontsize=9.5, ncol=2, loc="upper center", bbox_to_anchor=(0.5, 1.16))
    fig.tight_layout()
    fig.savefig(OUT / "fig_outage.pdf")
    plt.close(fig)


def fig_frontier():
    fig, ax = plt.subplots(figsize=(5.8, 3.7))
    groups = {}
    for a in DP99:
        groups.setdefault((DP99[a], COV[a]), []).append(a)
    # merge near-identical points for labelling
    labels = {
        "S0, S1": (3.0, 0.0), "S0rl": (0.0, 14.6), "S3": (4.03, 85.2), "S3off": (6.37, 85.2),
        "S4, S4es": (-3.01, COV_S4), "S5": (-0.89, 85.2), "S6, S6fo": (5.47, 82.8),
    }
    for a in DP99:
        ax.scatter(DP99[a], COV[a], s=60, color=GROUP[a][1], edgecolor="white", linewidth=1.5, zorder=3)
    offsets = {"S0, S1": (6, 6), "S0rl": (6, 4), "S3": (-4, 8), "S3off": (-6, 8),
               "S4, S4es": (8, -3), "S5": (-6, 8), "S6, S6fo": (-6, -15)}
    for name, (xv, yv) in labels.items():
        dx, dy = offsets[name]
        ax.annotate(name, (xv, yv), xytext=(dx, dy), textcoords="offset points", fontsize=10,
                    color=INK, ha="left" if dx > 0 else "right")
    ax.annotate("", xy=(-0.75, 88.5), xytext=(3.85, 88.5),
                arrowprops=dict(arrowstyle="->", color=INK2, lw=0.9))
    ax.text(1.55, 90.0, "same coverage, lower cost", ha="center", fontsize=9.5, color=INK2)
    ax.axvline(0, color=INK2, lw=0.7, ls="--", zorder=1)
    ax.set_xlabel(r"$\Delta p_{99}$ against S0rl (ms)   $\leftarrow$ better")
    ax.set_ylabel("coverage (%)   better $\\rightarrow$")
    ax.set_xlim(-4.5, 8)
    ax.set_ylim(-5, 100)
    ax.grid(True, color=GRID, lw=0.6, zorder=0)
    from matplotlib.lines import Line2D
    hs = [Line2D([], [], marker="o", ls="", markersize=7, markerfacecolor=c, markeredgecolor="white", label=g)
          for g, c in (("Baseline", YELLOW), ("In-process", ORANGE), ("Sidecar JWT", BLUE), ("Sidecar + OPA", AQUA))]
    ax.legend(handles=hs, frameon=False, fontsize=9.5, loc="center right")
    fig.tight_layout()
    fig.savefig(OUT / "fig_frontier.pdf")
    plt.close(fig)


if __name__ == "__main__":
    fig_p99()
    fig_heatmap()
    fig_outage()
    fig_frontier()
    print("figures written to", OUT)
