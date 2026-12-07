import csv
import os
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# Makes the figures for the report and the slides from the CSV files:
#   results/tuning.csv     -> results/tuning.png
#   results/comparison.csv -> results/quality.png, results/time.png
# Run from the project root:  python3 code/make_plots.py

# Colour + marker per method (fixed, so a method looks the same everywhere)
STYLE = {
    "cplex":  ("CPLEX",           "#2a78d6", "o"),
    "greedy": ("Greedy",          "#eb6834", "s"),
    "ls":     ("Greedy + LS",     "#1baf7a", "^"),
    "grasp":  ("GRASP",           "#eda100", "D"),
}
TEXT = "#52514e"
GRID = "#e4e3df"

plt.rcParams.update({
    "font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": TEXT,
    "xtick.color": TEXT, "ytick.color": TEXT, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.8, "axes.spines.top": False,
    "axes.spines.right": False, "legend.frameon": False,
    "figure.facecolor": "white", "savefig.dpi": 200,
})


def read(path):
    with open(path) as f:
        return list(csv.DictReader(f))


def num(x):
    return None if x in ("", None) else float(x)


def plot_tuning(rows, out):
    # Relative deviation (%) from the best energy found for that instance,
    # so instances of different size can be averaged.
    best = defaultdict(lambda: float("inf"))
    for r in rows:
        best[r["instance"]] = min(best[r["instance"]], float(r["energy"]))
    dev = defaultdict(list)
    for r in rows:
        b = best[r["instance"]]
        dev[float(r["alpha"])].append(100 * (float(r["energy"]) - b) / b)

    alphas = sorted(dev)
    xs = range(len(alphas))
    fig, ax = plt.subplots(figsize=(6, 3.5))
    for x, a in zip(xs, alphas):        # one light dot per instance
        ax.scatter([x] * len(dev[a]), dev[a], s=14, color="#2a78d6",
                   alpha=0.3, linewidths=0)
    mean = [sum(dev[a]) / len(dev[a]) for a in alphas]
    ax.plot(xs, mean, color="#2a78d6", linewidth=2, marker="o", markersize=7,
            label="mean over instances")
    ax.set_xticks(list(xs), [f"{a:g}" for a in alphas])
    ax.set_xlabel("α")
    ax.set_ylabel("deviation from best found (%)")
    ax.set_title("GRASP: tuning of α", color="#0b0b0b", loc="left")
    ax.legend()
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def series(rows, m, key, sign=1):
    """(N in thousands, value) for method m, skipping missing values."""
    pts = []
    for r in rows:
        v = num(r.get(f"{m}_{key}"))
        if v is not None:
            pts.append((int(r["N"]) / 1000, sign * v))
    return pts


def draw(ax, pts, m, **kw):
    label, color, marker = STYLE[m]
    if pts:
        ax.plot(*zip(*pts), color=color, marker=marker, markersize=7,
                linewidth=2, label=label, **kw)


def plot_quality(rows, out):
    # Left: instances CPLEX solved to optimality -> gap to the optimum.
    # Right: instances where CPLEX hit the time limit -> how much LESS energy
    #        the heuristic needs than the best CPLEX solution (higher = better).
    rows = sorted(rows, key=lambda r: int(r["N"]))
    opt = [r for r in rows if r.get("cplex_optimal") == "True"]
    lim = [r for r in rows if r.get("cplex_optimal") == "False"]
    # (rows, sign, y label, title, connect points with lines?)
    panels = [(opt, 1, "gap to CPLEX optimum (%)",
               "CPLEX optimal (lower is better)", True)]
    if lim:
        # No lines here: the differences between sizes come from how far
        # CPLEX got before the limit, not from a trend in N
        panels.append((lim, -1, "less energy than CPLEX (%)",
                       "CPLEX hit 30 min limit (higher is better)", False))
    fig, axes = plt.subplots(1, len(panels), figsize=(5 * len(panels), 3.6),
                             squeeze=False)
    for ax, (rs, sign, ylabel, title, lines) in zip(axes[0], panels):
        for m in ("greedy", "ls", "grasp"):
            draw(ax, series(rs, m, "gap_pct", sign), m,
                 linestyle="-" if lines else "none")
        if not lines:
            spread = max(max(v) - min(v) for v in
                         ([num(r[f"{m}_gap_pct"]) for m in ("greedy", "ls", "grasp")
                           if num(r.get(f"{m}_gap_pct")) is not None] for r in rs) if v)
            ax.text(0.02, 0.04, "the three methods overlap\n"
                    f"(within {spread:.3f} % of each other)",
                    transform=ax.transAxes, color=TEXT, fontsize=8)
        ax.set_xlabel("instance size N (thousands)")
        ax.set_ylabel(ylabel)
        ax.set_title(title, color="#0b0b0b", loc="left", fontsize=10)
        ax.set_ylim(bottom=0)
    axes[0][0].legend()
    fig.suptitle("Solution quality", color="#0b0b0b", x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def plot_time(rows, out):
    rows = sorted(rows, key=lambda r: int(r["N"]))
    fig, ax = plt.subplots(figsize=(6.5, 3.8))
    for m in ("greedy", "ls", "grasp"):
        draw(ax, series(rows, m, "time_s"), m)
    # CPLEX: filled marker = optimal, hollow marker = stopped at the time limit
    label, color, marker = STYLE["cplex"]
    pts = series(rows, "cplex", "time_s")
    ax.plot(*zip(*pts), color=color, linewidth=2, marker=marker, markersize=7,
            label=label)
    for r, (x, y) in zip([r for r in rows if num(r.get("cplex_time_s")) is not None], pts):
        hit = r.get("cplex_optimal") == "False"
        ax.plot(x, y, marker=marker, markersize=7, color=color,
                markerfacecolor="white" if hit else color, markeredgewidth=2)
    ax.axhline(1800, color=TEXT, linewidth=1, linestyle="--")
    ax.text(ax.get_xlim()[0], 1800 * 1.12, "CPLEX time limit (30 min), "
            "hollow = not proved optimal", color=TEXT, fontsize=8)
    ax.set_yscale("log")
    ax.set_xlabel("instance size N (thousands)")
    ax.set_ylabel("time (s, log scale)")
    ax.set_title("Computation time", color="#0b0b0b", loc="left")
    ax.legend(loc="lower right")
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


if __name__ == "__main__":
    if os.path.exists("results/tuning.csv"):
        plot_tuning(read("results/tuning.csv"), "results/tuning.png")
        print("Saved results/tuning.png")
    if os.path.exists("results/comparison.csv"):
        rows = read("results/comparison.csv")
        plot_quality(rows, "results/quality.png")
        plot_time(rows, "results/time.png")
        print("Saved results/quality.png and results/time.png")
