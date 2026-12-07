#!/usr/bin/env python3
"""Render the data figures of the QPAIN paper.

Usage:
    python3 scripts/make_figures.py <replication-package-root>

Reads raw run files from <root>/data/runs/ and the generated macro files in
macros/, and writes PDF figures (fonts embedded) into figures/.
"""
import re
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

HERE = Path(__file__).resolve().parent.parent
FIG = HERE / "figures"
RP = Path(sys.argv[1]) if len(sys.argv) > 1 else None

# IEEE single column is 3.5 in wide.
COL_W = 3.45
plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["STIXGeneral", "DejaVu Serif"],
    "mathtext.fontset": "stix",
    "font.size": 7.5,
    "axes.labelsize": 7.5,
    "axes.titlesize": 7.5,
    "legend.fontsize": 6.8,
    "xtick.labelsize": 6.8,
    "ytick.labelsize": 6.8,
    "axes.linewidth": 0.6,
    "xtick.major.width": 0.6,
    "ytick.major.width": 0.6,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
    "savefig.bbox": "tight",
    "savefig.pad_inches": 0.02,
})
# Okabe-Ito, colour-blind safe.
ORANGE, BLUE, GREEN, GREY, VERM = "#E69F00", "#0072B2", "#009E73", "#8A8984", "#D55E00"


def macros() -> dict:
    out = {}
    for f in (HERE / "macros").glob("*.tex"):
        for m in re.finditer(r"\\newcommand\{\\(\w+)\}\{([^}]*)\}", f.read_text()):
            out[m.group(1)] = m.group(2)
    return out


M = macros()


def num(name: str) -> float:
    return float(M[name].replace("{,}", ""))


def clean(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(axis="y", which="major", lw=0.3, color="#DDDDDD")
    ax.set_axisbelow(True)


# ==========================================================================
# Fig. 2: discarded parse from C across OpenSSL releases
# ==========================================================================
def fig_openssl():
    run = RP / "data" / "runs" / "2026-09-24T17-10-07Z-openssl-c-probe" / "openssl_c_probe.csv"
    df = pd.read_csv(run)
    df = df[df["condition"].isin(["full", "spki_ok"])]
    per = df.groupby(["openssl_version", "condition", "invocation"])["median_us"].median()
    med = per.groupby(["openssl_version", "condition"]).median().unstack()
    q = per.groupby(["openssl_version", "condition"]).quantile([0.025, 0.975]).unstack()
    vers = sorted(med.index, key=lambda v: tuple(int(x) for x in v.split(".")))
    x = range(len(vers))
    fig, ax = plt.subplots(figsize=(COL_W, 1.75))
    for cond, col, mk, lab in [("full", VERM, "o", "failed parse of HMAC secret"),
                               ("spki_ok", BLUE, "s", "successful RSA-2048 public-key parse")]:
        y = [med.loc[v, cond] for v in vers]
        ax.plot(x, y, marker=mk, ms=3.5, lw=1.0, color=col, label=lab)
    ax.set_yscale("log")
    ax.set_xticks(list(x))
    ax.set_xticklabels(vers)
    ax.set_xlabel("OpenSSL release (built from source, one configuration)")
    ax.set_ylabel(r"time per call ($\mu$s)")
    ax.legend(frameon=False, loc="upper right")
    clean(ax)
    fig.savefig(FIG / "fig_openssl_releases.pdf")
    plt.close(fig)
    print("full 3.0.16 / 3.5.8:", med.loc["3.0.16", "full"], med.loc["3.5.8", "full"])


# ==========================================================================
# Fig. 3: what the discarded parse is made of, per runtime
# ==========================================================================
def fig_decomposition():
    rows = [("Eighteen", "Node 18"), ("Twenty", "Node 20"), ("TwentyThree", "Node 23"),
            ("TwentyTwo", "Node 22"), ("TwentyFour", "Node 24"), ("TwentySix", "Node 26")]
    labels, probe, cpar, exc = [], [], [], []
    for key, name in rows:
        labels.append(f"{name}\n{M['Rt' + key + 'Openssl']}")
        probe.append(num(f"Rt{key}Probe"))
        cpar.append(num(f"Rt{key}DecompC"))
        exc.append(num(f"Rt{key}ExcNodeLike"))
    fig, ax = plt.subplots(figsize=(COL_W, 1.85))
    w = 0.26
    xs = range(len(rows))
    ax.bar([i - w for i in xs], probe, w, color=GREY, label="probe in Node (total)")
    ax.bar(list(xs), cpar, w, color=VERM, label="same OpenSSL calls from C")
    ax.bar([i + w for i in xs], exc, w, color=BLUE, label="V8 exception alone")
    ax.set_yscale("log")
    ax.set_ylabel(r"time per call ($\mu$s)")
    ax.set_xticks(list(xs))
    ax.set_xticklabels(labels, fontsize=6.2)
    ax.set_xlabel("Node.js runtime and the OpenSSL release it bundles")
    ax.legend(frameon=False, ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.0),
              handlelength=1.0, columnspacing=0.8)
    clean(ax)
    fig.savefig(FIG / "fig_parse_decomposition.pdf")
    plt.close(fig)


# ==========================================================================
# Fig. 4: raw-secret penalty across seven libraries
# ==========================================================================
def fig_xlib():
    rows = [("JsonwebtokenOldSsl", "jsonwebtoken (OpenSSL 3.0)", True),
            ("JsonwebtokenNewSsl", "jsonwebtoken (OpenSSL 3.5)", True),
            ("JoseOldSsl", "jose (OpenSSL 3.0)", False),
            ("JoseNewSsl", "jose (OpenSSL 3.5)", False),
            ("FastjwtOldSsl", "fast-jwt (OpenSSL 3.0)", False),
            ("FastjwtNewSsl", "fast-jwt (OpenSSL 3.5)", False),
            ("Pyjwt", "PyJWT", False), ("Golangjwt", "golang-jwt", False),
            ("Nimbus", "nimbus-jose-jwt", False), ("Jjwt", "jjwt", False)]
    names, ratio, cols = [], [], []
    for key, name, asym in rows:
        s, p = num(f"Xlib{key}String"), num(f"Xlib{key}Preparsed")
        lo = num(f"Xlib{key}PenaltyCiLo")
        hi = num(f"Xlib{key}PenaltyCiHi")
        names.append(name)
        ratio.append(s / p)
        sig = lo > 0 or hi < 0
        cols.append(VERM if asym else (ORANGE if sig else GREY))
    fig, ax = plt.subplots(figsize=(COL_W, 2.0))
    ys = list(range(len(rows)))[::-1]
    ax.barh(ys, ratio, color=cols, height=0.62)
    ax.axvline(1.0, color="black", lw=0.6, ls=(0, (4, 2)))
    ax.set_xscale("log")
    ax.set_yticks(ys)
    ax.set_yticklabels(names, fontsize=6.4)
    ax.set_xlabel("cost with raw secret / cost with pre-parsed key (log)")
    for y, r in zip(ys, ratio):
        ax.text(r * 1.08, y, f"{r:.1f}", va="center", fontsize=6.0)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(axis="x", lw=0.3, color="#DDDDDD")
    ax.set_axisbelow(True)
    ax.set_xlim(0.7, max(ratio) * 2.2)
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=VERM, label="failing asymmetric parse"),
                       Patch(color=ORANGE, label="penalty, no failing parse"),
                       Patch(color=GREY, label="no measurable penalty")],
              frameon=False, loc="lower right", fontsize=6.0)
    fig.savefig(FIG / "fig_xlib_ratio.pdf")
    plt.close(fig)


if __name__ == "__main__":
    if RP is None:
        sys.exit("usage: make_figures.py <replication-package-root>")
    fig_openssl()
    fig_decomposition()
    fig_xlib()
    print("figures written to", FIG)
