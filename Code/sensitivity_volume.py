"""Excavated cells at the end of each sweep run (when a tunnel reaches the edge), against each swept parameter.

One figure per grid size, per N and per grid size and N together, in sweep_figures/by_grid, by_N and by_grid_and_N:
a column per swept parameter (the others at the paper's values), and the dig times, N or grid sizes as rows and lines. Lines are medians over the seeds,
bands the middle half of the runs. The same again as heat maps.
The numbers go to Results/runs/sensitivity_volume.csv.
"""
import csv
import zlib
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LogNorm
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

from helpers import count_cells
from sensitivity_analysis_sweep import baseline, dig_time_axs, grid_size_axs, n_ants_axs, sweeps, weights_text

here = Path(__file__).resolve().parent
folder = here.parent / "Results" / "sweep"

# One blue per N, light to dark, the same blues as main.py.
shades = ["#86b6ef", "#2a78d6", "#104281"]
ink, ink_soft, ink_muted, hairline, axis_line = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
titles = dict(p_pass="Passing chance P", turn_weights="Turn weights", deposit_dist="Deposit distance D")
details = dict(p_pass="0.9 = passes 9 times out of 10", turn_weights="straight ahead / 45° turn / 90° turn",
               deposit_dist="steps carrying soil")
# What the values mean, printed under every figure.
straight = ", ".join(f"{100 * w[0] / sum(w):.0f}" for w in sweeps["turn_weights"])
key = [("P", "chance a termite squeezes past another one it meets, so 0.5 = half the time and 1 = always."),
       ("", "When it doesn't pass, it turns back or starts a side branch, half and half."),
       ("Turn weights", "1/.1/.01 = weight 1 for straight ahead, .1 for each 45° turn and .01 for each 90° turn."),
       ("", f"So with all five ways open, a termite goes straight {straight}% of the time (left to right)."),
       ("D", "how many steps a termite carries soil back down the tunnel before dropping it (10 to 100)."),
       ("N", "number of termites."),
       ("Grid", "100 x 100 to 300 x 300 cells, nest in the middle. A run stops when a tunnel reaches the edge."),
       ("Dig time", "steps to dig one cell. The paper doesn't give it, main.py uses 960.")]
# Pierre's saved sweep also has runs with the 30% blocked-dig rule (p_dig_blocked = 0.3). Only runs without it are used.
blocked = 0.0


def read_runs():
    """Every run's parameters as columns, plus its excavated cells and whether a tunnel reached the edge."""
    with open(folder / "sensitivity_summary.csv", newline="") as f:
        rows = sorted(csv.DictReader(f), key=lambda r: int(r["grid_offset"]))   # file order is fastest
    cells, edge = [], []
    with open(folder / "final_grids.bin", "rb") as blobs:
        for r in rows:
            size = int(r["grid_size"])
            blobs.seek(int(r["grid_offset"]))
            bits = np.unpackbits(np.frombuffer(zlib.decompress(blobs.read(int(r["grid_bytes"]))), np.uint8))
            grid = bits[:size * size].reshape(size, size).astype(bool)
            cells.append(count_cells(grid))
            edge.append(grid[0].any() or grid[-1].any() or grid[:, 0].any() or grid[:, -1].any())
    runs = dict(turn_weights=np.array([r["turn_weights"] for r in rows]))
    for k in ("grid_size", "n_ants", "dig_time", "deposit_dist"):
        runs[k] = np.array([int(r[k]) for r in rows])
    for k in ("p_dig_blocked", "p_pass"):
        runs[k] = np.array([float(r[k]) for r in rows])
    runs["cells"], runs["edge"] = np.array(cells), np.array(edge)
    return runs


def add_key(fig, top, left, fontsize, lines=None):
    # Names in one column, what they mean in the next.
    lines = lines or key
    width = fig.get_size_inches()[0]
    fig.text(left, top, "\n".join(k for k, _ in lines), va="top", fontsize=fontsize, color=ink, fontweight="bold",
             linespacing=1.6)
    fig.text(left + fontsize * .125 / width, top, "\n".join(t for _, t in lines), va="top", fontsize=fontsize,
             color=ink_soft, linespacing=1.6)


def as_column(name, value):
    # The CSV stores turn weights as text like 0.9-0.25-0.25-0.05-0.05.
    return weights_text(value) if name == "turn_weights" else value


def summarize(runs):
    """Quartiles of the excavated cells for every grid size, dig time, N and swept value."""
    at_baseline = {k: runs[k] == as_column(k, v) for k, v in baseline.items()}
    table = []
    for g in grid_size_axs:
        for dig in dig_time_axs:
            for n in n_ants_axs:
                common = ((runs["grid_size"] == g) & (runs["dig_time"] == dig) & (runs["p_dig_blocked"] == blocked)
                          & (runs["n_ants"] == n) & runs["edge"])
                for name, values in sweeps.items():
                    others = np.logical_and.reduce([m for k, m in at_baseline.items() if k != name])
                    for v in values:
                        picked = runs["cells"][common & others & (runs[name] == as_column(name, v))]
                        q25, median, q75 = np.percentile(picked, [25, 50, 75])
                        table.append(dict(grid_size=g, dig_time=dig, p_dig_blocked=blocked, n_ants=n,
                                          parameter=name, value=as_column(name, v), runs=len(picked),
                                          q25=q25, median=median, q75=q75, mean=round(picked.mean(), 1)))
    return table


fields = ("grid_size", "n_ants", "dig_time", "parameter", "value")
choices = dict(grid_size=grid_size_axs, n_ants=n_ants_axs, dig_time=dig_time_axs)


def layout(fixed):
    """What a figure fixes decides its lines (heat map rows) and its rows of panels (blocks of heat map rows)."""
    free = [k for k in ("n_ants", "grid_size") if k not in fixed]
    if free:
        return free[0], choices[free[0]], [{"dig_time": d} for d in dig_time_axs]
    return "dig_time", dig_time_axs, [{}]


def key_of(name, value, *parts):
    where = {k: v for part in parts for k, v in part.items()}
    return tuple(where[k] for k in fields[:3]) + (name, as_column(name, value))


def label(key, value):
    return dict(n_ants=f"N = {value}", grid_size=f"grid {value}", dig_time=f"dig time {value}")[key]


def heading(fixed):
    parts = [f"{fixed['grid_size']} x {fixed['grid_size']} grid"] if "grid_size" in fixed else []
    if "n_ants" in fixed:
        parts.append(f"N = {fixed['n_ants']} termites")
    return ", ".join(parts)


def x_positions(name):
    # Turn weights have no single number, so they get even spacing.
    if name == "turn_weights":
        labels = ["/".join(f"{w:g}".lstrip("0") for w in tw[::2]) for tw in sweeps[name]]
        return np.arange(len(labels)), labels
    return np.array(sweeps[name], float), [f"{v:g}" for v in sweeps[name]]


def save_figure(by_key, fixed, path):
    series, series_values, rows = layout(fixed)
    colors = shades if len(series_values) == len(shades) else [shades[0], shades[-1]]
    height = 1 + 3.1 * len(rows) + 1.75
    fig, axes = plt.subplots(len(rows), len(sweeps), figsize=(11, height), sharey="row", squeeze=False)
    for row, where in enumerate(rows):
        for col, name in enumerate(sweeps):
            ax = axes[row, col]
            x, labels = x_positions(name)
            paper = x[[as_column(name, v) == as_column(name, baseline[name]) for v in sweeps[name]].index(True)]
            ax.axvline(paper, color=axis_line, linewidth=1, zorder=0)
            for k, sv in enumerate(series_values):
                picked = [by_key[key_of(name, v, fixed, where, {series: sv})] for v in sweeps[name]]
                median = [t["median"] for t in picked]
                ax.fill_between(x, [t["q25"] for t in picked], [t["q75"] for t in picked],
                                color=colors[k], alpha=.15, linewidth=0)
                ax.plot(x, median, color=colors[k], linewidth=2, marker="o", markersize=5,
                        markeredgecolor="white", markeredgewidth=1, solid_capstyle="round")
                if col == len(sweeps) - 1:
                    ax.annotate(label(series, sv), (x[-1], median[-1]), xytext=(8, 0), textcoords="offset points",
                                va="center", fontsize=8, color=ink_soft)
            if name == "deposit_dist":  # D roughly doubles each step
                ax.set_xscale("log")
                ax.minorticks_off()
            ax.set_xticks(x, labels)
            ax.grid(axis="y", color=hairline, linewidth=.8)
            ax.set_axisbelow(True)
            for side in ("top", "right"):
                ax.spines[side].set_visible(False)
            for side in ("left", "bottom"):
                ax.spines[side].set_color(axis_line)
            ax.tick_params(colors=ink_muted, labelcolor=ink_soft, labelsize=8)
            if row == 0:
                ax.set_title(titles[name], fontsize=10, color=ink)
                ax.text(paper, 1, " paper", transform=ax.get_xaxis_transform(), fontsize=7, color=ink_muted,
                        va="top")
            ax.set_xlabel(f"{titles[name]} ({details[name]})", fontsize=8, color=ink_soft)
        axes[row, 0].set_ylim(bottom=0)  # after plotting, so the shared top fits every panel
        axes[row, 0].set_ylabel(f"Dig time {where['dig_time']}\n\nExcavated cells" if where else "Excavated cells",
                                fontsize=9, color=ink)
    handles = [Line2D([], [], color=colors[k], linewidth=2, marker="o", markersize=5, label=label(series, sv))
               for k, sv in enumerate(series_values)]
    handles.append(Patch(color=shades[1], alpha=.15, linewidth=0, label="middle half of the runs"))
    fig.suptitle(f"Excavated cells when a tunnel reaches the edge, {heading(fixed)}", fontsize=12,
                 color=ink, y=1 - .15 / height)
    fig.text(.5, 1 - .42 / height, "Median over 100 seeds. One parameter varies at a time, the other two stay at the "
             "paper's value.", ha="center", fontsize=8, color=ink_soft)
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(.5, 1 - .5 / height), ncol=4, frameon=False,
               fontsize=9)
    fig.tight_layout(rect=(0, 1.7 / height, .96, 1 - .85 / height))
    add_key(fig, 1.55 / height, .06, 8)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def save_heatmap(by_key, fixed, path):
    """Median excavated cells for every swept value, a row per dig time and N (or grid size)."""
    series, series_values, rows = layout(fixed)
    # One empty row between blocks and one empty column between parameters.
    block = len(series_values) + 1
    cells = np.full((len(rows) * block - 1, sum(len(v) + 1 for v in sweeps.values()) - 1), np.nan)
    top, bottom = 1.7, 3.15  # inches above and below the squares
    height = top + .34 * cells.shape[0] + bottom
    fig, ax = plt.subplots(figsize=(7.5, height))
    xticks, xlabels, paper_ticks = [], [], []
    col = 0
    for name, values in sweeps.items():
        first = col
        paper = as_column(name, baseline[name])
        for v, tick in zip(values, x_positions(name)[1]):
            for s, where in enumerate(rows):
                for k, sv in enumerate(series_values):
                    cells[s * block + k, col] = by_key[key_of(name, v, fixed, where, {series: sv})]["median"]
            if as_column(name, v) == paper:
                paper_ticks.append(len(xticks))
            xticks.append(col + .5)
            xlabels.append(tick)
            col += 1
        centre = (first + col) / 2
        ax.annotate(titles[name], (centre, 0), xytext=(0, 17), textcoords="offset points", ha="center",
                    va="bottom", fontsize=9, color=ink)
        ax.annotate(details[name], (centre, 0), xytext=(0, 5), textcoords="offset points", ha="center",
                    va="bottom", fontsize=7, color=ink_soft)
        col += 1
    # Log colors, the rows differ several times over. Yellow to blue has more visible steps than one hue.
    norm, cmap = LogNorm(np.nanmin(cells), np.nanmax(cells)), plt.get_cmap("YlGnBu")
    mesh = ax.pcolormesh(np.ma.masked_invalid(cells), cmap=cmap, norm=norm, edgecolors="white", linewidth=1)
    # The numbers carry the small differences the colors can't show.
    for r, c in zip(*np.nonzero(~np.isnan(cells))):
        red, green, blue, _ = cmap(norm(cells[r, c]))
        dark = .2126 * red + .7152 * green + .0722 * blue < .45
        ax.text(c + .5, r + .5, f"{cells[r, c]:.0f}", ha="center", va="center", fontsize=6.5,
                color="white" if dark else ink)
    ax.set_xlim(0, cells.shape[1])
    ax.set_ylim(cells.shape[0], 0)
    ax.set_xticks(xticks, xlabels, rotation=90, fontsize=8)
    for i in paper_ticks:
        ax.get_xticklabels()[i].set(color=ink, fontweight="bold")
    ax.set_yticks([s * block + k + .5 for s in range(len(rows)) for k in range(len(series_values))],
                  [label(series, sv) for _ in rows for sv in series_values], fontsize=8)
    ax.tick_params(length=0, labelcolor=ink_soft)
    for spine in ax.spines.values():
        spine.set_visible(False)
    for s, where in enumerate(rows):
        if where:
            ax.text(-.12, s * block + len(series_values) / 2, f"Dig time {where['dig_time']}",
                    transform=ax.get_yaxis_transform(), ha="right", va="center", fontsize=9, color=ink)
    fig.subplots_adjust(left=.25, right=.97, top=1 - top / height, bottom=bottom / height)
    box = ax.get_position()
    bar = fig.colorbar(mesh, cax=fig.add_axes([box.x0, 1.95 / height, box.width, .14 / height]),
                       orientation="horizontal")
    ticks = [t for t in (100, 150, 200, 300, 500, 700, 1000, 1500, 2000, 3000, 5000) if norm.vmin <= t <= norm.vmax]
    bar.set_ticks(ticks, labels=[f"{t:,}" for t in ticks])
    bar.ax.minorticks_off()
    bar.ax.tick_params(length=0, labelsize=8, labelcolor=ink_soft)
    bar.outline.set_visible(False)
    bar.set_label("Excavated cells (median of 100 seeds)", fontsize=8, color=ink_soft)
    fig.suptitle(f"Excavated cells when a tunnel reaches the edge, {heading(fixed)}", fontsize=12,
                 color=ink, y=1 - .15 / height)
    fig.text(.5, 1 - .5 / height, "Each square: median of 100 runs. One parameter varies at a time, the other two "
             "stay at the paper's value (bold).", ha="center", va="top", fontsize=8,
             color=ink_soft)
    add_key(fig, 1.4 / height, .04, 7)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main():
    runs = read_runs()
    print(f"{len(runs['cells']):,} runs, {np.count_nonzero(~runs['edge'])} never reached the edge (left out)")
    table = summarize(runs)
    (here.parent / "Results" / "runs").mkdir(exist_ok=True)
    with open(here.parent / "Results" / "runs" / "sensitivity_volume.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(table[0]))
        writer.writeheader()
        writer.writerows(table)
    by_key = {tuple(t[k] for k in fields): t for t in table}
    out = here / "sweep_figures"
    for folder_name in ("by_grid", "by_N", "by_grid_and_N"):
        (out / folder_name).mkdir(parents=True, exist_ok=True)
    for g in grid_size_axs:
        save_figure(by_key, {"grid_size": g}, out / "by_grid" / f"grid{g}_lines.png")
        save_heatmap(by_key, {"grid_size": g}, out / "by_grid" / f"grid{g}_heatmap.png")
        for n in n_ants_axs:
            both = {"grid_size": g, "n_ants": n}
            save_figure(by_key, both, out / "by_grid_and_N" / f"grid{g}_N{n}_lines.png")
            save_heatmap(by_key, both, out / "by_grid_and_N" / f"grid{g}_N{n}_heatmap.png")
    for n in n_ants_axs:
        save_figure(by_key, {"n_ants": n}, out / "by_N" / f"N{n}_lines.png")
        save_heatmap(by_key, {"n_ants": n}, out / "by_N" / f"N{n}_heatmap.png")
    print("Saved Results/runs/sensitivity_volume.csv and the figures in sweep_figures/")


if __name__ == "__main__":
    main()
