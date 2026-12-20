"""Shape of the tunnel network at the end of each sweep run, measured with graph_pipeline.py.

Uses the final grids of the main sweep (100, 200, 300, and 125 to 275 every 25 from Results/sweep_more_grids/),
without the runs that used the since-deleted blocked-dig rule, and only runs that reached the edge. Each grid goes through get_graph and calculate_network_metrics as they are in the repo
root, and every number plotted is one calculate_network_metrics returns, under its own name.

sweep_figures/network/, per grid size and dig time:
  grid<g>_dig<d>.png          the 11 single-number metrics
  grid<g>_dig<d>_degrees.png  degree_1_frac to degree_4_frac (96% of nodes, k goes up to 49 at big chambers)
  sensitivity_graph.csv       medians and quartiles of everything plotted
Results/runs/sensitivity_graph_runs.csv has every metric of every run, all degree_k_frac included.

Needs opencv-python, sknw, networkx and scikit-image 0.26.
"""
import csv
import sys
import warnings
import zlib
from multiprocessing import Pool
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent))   # graph_pipeline.py is next to this file here (repo root on GitLab)
from graph_pipeline import calculate_network_metrics, get_graph

from sensitivity_analysis_sweep import baseline, dig_time_axs, n_ants_axs, sweeps
from sensitivity_volume import (as_column, axis_line, details, folder, hairline, ink, ink_muted, ink_soft, shades,
                                titles, x_positions)

# skimage 0.26 warns that min_size is deprecated, graph_pipeline wants the 0.26 meaning.
warnings.filterwarnings("ignore", message="Parameter `min_size` is deprecated")
warnings.filterwarnings("ignore", message="Only one label was provided")

out = here / "sweep_figures" / "network"
folders = [folder, here.parent / "Results" / "sweep_more_grids"]
super_pixel = 2   # graph_pipeline's default, lengths come back in cells
# What each metric is, read off calculate_network_metrics.
metrics = [
    ("num_nodes", "nodes left after chambers are merged and 2-edge nodes outside chambers removed."),
    ("num_edges", "tunnels between two nodes, self-loops included."),
    ("num_self_loops", "edges that start and end at the same node."),
    ("avg_degree", "mean number of edges per node."),
    ("total_network_length", "summed edge length, in cells."),
    ("avg_edge_length", "total_network_length / num_edges."),
    ("num_cycles_faces", "loops: num_edges - num_nodes + 1."),
    ("meshedness_coefficient", "num_cycles_faces / (2 x num_nodes - 5)."),
    ("num_chambers", "areas at least 3 cells wide that have a node, the nest included."),
    ("total_chamber_area", "summed area of those chambers in cells, measured 1 cell in from their walls."),
    ("avg_chamber_area", "total_chamber_area / num_chambers."),
]
degrees = [(f"degree_{k}_frac", f"share of nodes with {k} edge{'s' * (k > 1)}.") for k in range(1, 5)]


def read_grids():
    """Every run without the deleted blocked-dig rule that reached the edge, with its final grid."""
    for where in folders:
        yield from read_folder(where)


def read_folder(where):
    with open(where / "sensitivity_summary.csv", newline="") as f:
        rows = sorted((r for r in csv.DictReader(f) if float(r["p_dig_blocked"]) == 0),
                      key=lambda r: int(r["grid_offset"]))   # file order is fastest
    with open(where / "final_grids.bin", "rb") as blobs:
        for r in rows:
            size = int(r["grid_size"])
            blobs.seek(int(r["grid_offset"]))
            bits = np.unpackbits(np.frombuffer(zlib.decompress(blobs.read(int(r["grid_bytes"]))), np.uint8))
            grid = bits[:size * size].reshape(size, size).astype(bool)
            if not (grid[0].any() or grid[-1].any() or grid[:, 0].any() or grid[:, -1].any()):
                continue
            run = dict(grid_size=size, n_ants=int(r["n_ants"]), dig_time=int(r["dig_time"]), p_pass=float(r["p_pass"]),
                       turn_weights=r["turn_weights"], deposit_dist=int(r["deposit_dist"]), seed=int(r["seed"]))
            yield run, grid


def measure(item):
    run, grid = item
    graph = get_graph((~grid).astype(np.uint8), SUPER_PIXEL_SIZE=super_pixel)[0]   # graph_pipeline wants 1 = soil
    run.update(calculate_network_metrics(graph, SUPER_PIXEL_SIZE=super_pixel))
    return run


def summarize(runs, names):
    """Quartiles of every metric for each grid size, dig time, N and swept value."""
    table = []
    for g in sorted({r["grid_size"] for r in runs}):
        for dig in dig_time_axs:
            for n in n_ants_axs:
                here_runs = [r for r in runs if r["grid_size"] == g and r["dig_time"] == dig and r["n_ants"] == n]
                for name, values in sweeps.items():
                    others = [r for r in here_runs if all(r[k] == as_column(k, v) for k, v in baseline.items()
                                                          if k != name)]
                    for v in values:
                        picked = [r for r in others if r[name] == as_column(name, v)]
                        for m in names:
                            q25, median, q75 = np.percentile([r[m] for r in picked], [25, 50, 75])
                            table.append(dict(grid_size=g, dig_time=dig, n_ants=n, parameter=name,
                                              value=as_column(name, v), metric=m, runs=len(picked),
                                              q25=round(q25, 4), median=round(median, 4), q75=round(q75, 4)))
    return table


def save_figure(by_key, rows, g, dig, what, path):
    row_h, key_h = 2.1, .18 * len(rows) + .2
    height = 1 + row_h * len(rows) + key_h + .4
    fig, axes = plt.subplots(len(rows), len(sweeps), figsize=(11, height), sharey="row", squeeze=False)
    for row, (m, _) in enumerate(rows):
        for col, name in enumerate(sweeps):
            ax = axes[row, col]
            x, labels = x_positions(name)
            paper = x[[as_column(name, v) == as_column(name, baseline[name]) for v in sweeps[name]].index(True)]
            ax.axvline(paper, color=axis_line, linewidth=1, zorder=0)
            for k, n in enumerate(n_ants_axs):
                picked = [by_key[(g, dig, n, name, as_column(name, v), m)] for v in sweeps[name]]
                ax.fill_between(x, [t["q25"] for t in picked], [t["q75"] for t in picked], color=shades[k],
                                alpha=.15, linewidth=0)
                ax.plot(x, [t["median"] for t in picked], color=shades[k], linewidth=2, marker="o", markersize=5,
                        markeredgecolor="white", markeredgewidth=1)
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
            if row == len(rows) - 1:
                ax.set_xlabel(f"{titles[name]} ({details[name]})", fontsize=8, color=ink_soft)
        axes[row, 0].set_ylim(bottom=0)  # after plotting, so the shared top fits every panel
        axes[row, 0].set_ylabel(m, fontsize=9, color=ink)
    handles = [Line2D([], [], color=shades[k], linewidth=2, marker="o", markersize=5, label=f"N = {n}")
               for k, n in enumerate(n_ants_axs)]
    handles.append(Patch(color=shades[1], alpha=.15, linewidth=0, label="middle half of the runs"))
    fig.suptitle(f"graph_pipeline.calculate_network_metrics, {what}, {g} x {g} grid, dig time {dig}",
                 fontsize=12, color=ink, y=1 - .15 / height)
    fig.text(.5, 1 - .42 / height, "When a tunnel first reaches the edge. Median over 100 seeds. One parameter varies "
             "at a time, the other two stay at the paper's value.", ha="center", fontsize=8, color=ink_soft)
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(.5, 1 - .5 / height), ncol=4, frameon=False,
               fontsize=9)
    fig.tight_layout(rect=(0, (key_h + .35) / height, .97, 1 - .85 / height))
    # Key: the pipeline's names in one column, what they mean in the next. Wider gap than add_key, the names are long.
    fig.text(.06, key_h / height, "\n".join(m for m, _ in rows), va="top", fontsize=8, color=ink, fontweight="bold",
             linespacing=1.6)
    fig.text(.06 + 1.6 / 11, key_h / height, "\n".join(t for _, t in rows), va="top", fontsize=8, color=ink_soft,
             linespacing=1.6)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main():
    with Pool() as pool:
        runs = list(pool.imap(measure, read_grids(), chunksize=50))
    # calculate_network_metrics only lists the degrees a run has, so a missing degree_k_frac is 0.
    top = max(int(k.split("_")[1]) for r in runs for k in r if k.startswith("degree_"))
    for r in runs:
        for k in range(1, top + 1):
            r.setdefault(f"degree_{k}_frac", 0.)
    (here.parent / "Results" / "runs").mkdir(exist_ok=True)
    with open(here.parent / "Results" / "runs" / "sensitivity_graph_runs.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(runs[0]))
        writer.writeheader()
        writer.writerows(runs)
    table = summarize(runs, [m for m, _ in metrics + degrees])
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "sensitivity_graph.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(table[0]))
        writer.writeheader()
        writer.writerows(table)
    by_key = {(t["grid_size"], t["dig_time"], t["n_ants"], t["parameter"], t["value"], t["metric"]): t for t in table}
    for g in sorted({r["grid_size"] for r in runs}):
        for dig in dig_time_axs:
            save_figure(by_key, metrics, g, dig, "all single-number metrics", out / f"grid{g}_dig{dig}.png")
            save_figure(by_key, degrees, g, dig, "degree shares", out / f"grid{g}_dig{dig}_degrees.png")
    print(f"{len(runs):,} runs, degrees up to {top}. Saved sweep_figures/network/ and "
          f"Results/runs/sensitivity_graph_runs.csv")


if __name__ == "__main__":
    main()
