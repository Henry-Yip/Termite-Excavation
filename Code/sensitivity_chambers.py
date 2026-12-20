"""Chamber sizes in the main sweep, one chamber at a time, from graph_pipeline.get_graph.

A get_graph chamber: open area still open after the soil grows by one cell (a cross), so at least 3 cells across,
with its area counted on what is left. Tunnels are 1 cell wide, so two tunnels crossing already give a 1-cell
chamber. The nest is always one of them, so it is kept apart here. calculate_network_metrics only counts chambers
that have a node, the per-run columns say how many have none.

Results/runs/chamber_sizes_runs.csv    one row per run (whole sweep, runs that reached the edge)
Results/runs/chamber_sizes_paper.csv   one row per chamber, paper's values only
sweep_figures/chambers/           figures, see save_* below

Needs opencv-python, sknw, networkx and scikit-image 0.26.
"""
import csv
import sys
import warnings
from multiprocessing import Pool
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent))   # graph_pipeline.py is next to this file here (repo root on GitLab)
from graph_pipeline import calculate_network_metrics, get_graph

from sensitivity_analysis_sweep import baseline, dig_time_axs, n_ants_axs, sweeps
from sensitivity_graph import read_grids, super_pixel
from sensitivity_volume import (as_column, axis_line, details, hairline, ink, ink_muted, ink_soft, shades, titles,
                                x_positions)

warnings.filterwarnings("ignore", message="Parameter `min_size` is deprecated")
warnings.filterwarnings("ignore", message="Only one label was provided")

out = here / "sweep_figures" / "chambers"
paper = {k: as_column(k, v) for k, v in baseline.items()}
# Size classes in cells (get_graph's area, 1 cell in from the walls). 1 = two tunnels crossing.
classes = [("1", 1, 1), ("2-3", 2, 3), ("4-9", 4, 9), ("10+", 10, 10 ** 9)]
fast, slow = dig_time_axs
dig_colors = {fast: "#c3c2b7", slow: "#d4622a"}   # grey = fast, orange = slow
pillar = "#8c7b62"   # soil cell get_graph removes (MIN_COLUMN_SIZE = 2)
dig_names = {fast: "fast digging (dig time 1)", slow: "slow digging (dig time 1000)"}


def at_paper(run):
    return all(run[k] == v for k, v in paper.items())


def chambers_of(grid):
    """Every chamber of one final grid: get_graph's label array and sizes, the degrees of the nodes in it, and
    the grid as get_graph sees it (1-cell soil pillars removed)."""
    graph, image, expanded = get_graph((~grid).astype(np.uint8), SUPER_PIXEL_SIZE=super_pixel)   # 1 = soil
    labels = expanded[::super_pixel, ::super_pixel].astype(int)
    seen_open = image[::super_pixel, ::super_pixel] == 0
    ends = {}
    for node, data in graph.nodes(data=True):
        if data.get("chamber_id", 0):
            ends[data["chamber_id"]] = ends.get(data["chamber_id"], 0) + graph.degree(node)
    nest = labels[grid.shape[0] // 2, grid.shape[1] // 2]
    ids, areas = np.unique(labels[labels > 0], return_counts=True)
    found = [dict(chamber=int(c), area=int(a), nest=int(c == nest), has_node=int(c in ends),
                  tunnel_ends=ends.get(c, 0)) for c, a in zip(ids, areas)]
    return found, labels, seen_open


def measure(item):
    run, grid = item
    found = chambers_of(grid)[0]
    others = [c["area"] for c in found if not c["nest"] and c["has_node"]]
    row = dict(run, cells=int(grid.sum()), nest_area=sum(c["area"] for c in found if c["nest"]),
               tunnel_chambers=len(others), largest=max(others, default=0),
               no_node=sum(1 for c in found if not c["has_node"]))
    for name, lo, hi in classes:
        row[f"size_{name}"] = sum(1 for a in others if lo <= a <= hi)
    return row, [dict(run, **c) for c in found] if at_paper(run) else []


def write(path, rows):
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def style(ax):
    ax.grid(axis="y", color=hairline, linewidth=.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(axis_line)
    ax.tick_params(colors=ink_muted, labelcolor=ink_soft, labelsize=9)


def save_sizes(runs, g):
    """Chambers per run in each size class, fast against slow digging, one panel per N."""
    fig, axes = plt.subplots(1, len(n_ants_axs), figsize=(11, 3.8), sharey=True)
    x = np.arange(len(classes))
    for ax, n in zip(axes, n_ants_axs):
        for k, dig in enumerate(dig_time_axs):
            picked = [r for r in runs if r["grid_size"] == g and r["n_ants"] == n and r["dig_time"] == dig
                      and at_paper(r)]
            mean = [np.mean([r[f"size_{name}"] for r in picked]) for name, _, _ in classes]
            ax.bar(x + (k - .5) * .38, mean, .36, color=dig_colors[dig], label=dig_names[dig])
            for xi, m in zip(x, mean):
                ax.text(xi + (k - .5) * .38, m, f"{m:.1f}", ha="center", va="bottom", fontsize=7, color=ink_soft)
        ax.set_xticks(x, [name for name, _, _ in classes])
        ax.set_title(f"N = {n}", fontsize=10, color=ink)
        ax.set_xlabel("chamber area (cells)", fontsize=9, color=ink_soft)
        style(ax)
    axes[0].set_ylabel("chambers per run (nest left out)", fontsize=9, color=ink)
    fig.suptitle(f"Slow digging gives many more chambers, most still 1 to 3 cells ({g} x {g}, paper's values)",
                 fontsize=12, color=ink)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper center", bbox_to_anchor=(.5, .93), ncol=2,
               frameon=False, fontsize=9)
    fig.tight_layout(rect=(0, 0, 1, .86))
    fig.savefig(out / f"sizes_grid{g}.png", dpi=150)
    plt.close(fig)


def save_nest(runs, g):
    """Nest area against N, quartiles over the seeds."""
    fig, ax = plt.subplots(figsize=(5.5, 3.8))
    for dig in dig_time_axs:
        q = [np.percentile([r["nest_area"] for r in runs if r["grid_size"] == g and r["n_ants"] == n
                            and r["dig_time"] == dig and at_paper(r)], [25, 50, 75]) for n in n_ants_axs]
        ax.fill_between(n_ants_axs, [t[0] for t in q], [t[2] for t in q], color=dig_colors[dig], alpha=.2,
                        linewidth=0)
        ax.plot(n_ants_axs, [t[1] for t in q], color=dig_colors[dig], linewidth=2, marker="o", markersize=6,
                markeredgecolor="white", label=dig_names[dig])
    ax.set_xticks(n_ants_axs)
    ax.set_ylim(bottom=0)
    ax.set_xlabel("number of termites N", fontsize=9, color=ink_soft)
    ax.set_ylabel("nest area (cells)", fontsize=9, color=ink)
    ax.set_title(f"The nest is the one chamber that grows\n({g} x {g}, paper's values)", fontsize=11, color=ink)
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    style(ax)
    fig.tight_layout()
    fig.savefig(out / f"nest_grid{g}.png", dpi=150)
    plt.close(fig)


def save_map(g, n, seed):
    """One final grid with every chamber coloured by size, nest in black."""
    grid = next(grid for run, grid in read_grids() if run["grid_size"] == g and run["n_ants"] == n
                and run["dig_time"] == slow and run["seed"] == seed and at_paper(run))
    found, labels, _ = chambers_of(grid)
    image = np.ones(grid.shape + (3,))
    image[grid] = (.86, .85, .82)   # tunnels
    colors = ["#f2b38f", "#e8834f", "#c4501b", "#7a2a08"]
    for c in found:
        k = next(i for i, (_, lo, hi) in enumerate(classes) if lo <= c["area"] <= hi)
        image[labels == c["chamber"]] = (.1, .1, .1) if c["nest"] else matplotlib.colors.to_rgb(colors[k])
    ys, xs = np.nonzero(grid)   # crop to the dug part
    image = image[ys.min() - 3:ys.max() + 4, xs.min() - 3:xs.max() + 4]
    fig, ax = plt.subplots(figsize=(6.4, 6.4 * image.shape[0] / image.shape[1] + .8))
    ax.imshow(image, interpolation="nearest")
    ax.set_axis_off()
    handles = [plt.Rectangle((0, 0), 1, 1, color=(.1, .1, .1), label="nest")]
    handles += [plt.Rectangle((0, 0), 1, 1, color=c, label=f"{name} cell{'s' * (name != '1')}") for c, (name, _, _) in
                zip(colors, classes)]
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(.5, -.01), ncol=5, frameon=False, fontsize=8)
    ax.set_title(f"Chambers sit where tunnels meet (N = {n}, dig time {slow}, seed {seed})", fontsize=10, color=ink)
    fig.tight_layout()
    fig.savefig(out / f"map_grid{g}_N{n}.png", dpi=150)
    plt.close(fig)


def save_examples(chambers, g, n):
    """A small, medium and big chamber, each the typical one of its class, all zoomed the same."""
    picked = [c for c in chambers if int(c["grid_size"]) == g and int(c["n_ants"]) == n
              and int(c["dig_time"]) == slow and not int(c["nest"]) and int(c["has_node"])]
    examples = []
    for label, lo, hi in (("Small", 1, 1), ("Medium", 4, 9), ("Big", 10, 10 ** 9)):
        cls = [c for c in picked if lo <= int(c["area"]) <= hi]
        area, ends = (int(np.median([int(c[k]) for c in cls])) for k in ("area", "tunnel_ends"))
        # Lowest seed with the median area and median number of tunnel ends
        c = min((c for c in cls if int(c["area"]) == area and int(c["tunnel_ends"]) == ends),
                key=lambda c: (int(c["seed"]), int(c["chamber"])))
        span = "1 cell" if hi == 1 else f"{lo} to {hi} cells" if hi < 100 else f"{lo} cells or more"
        examples.append((label, c, f"{len(cls) / len(picked):.0%} of chambers are {span}"))
    seeds = {int(c["seed"]) for _, c, _ in examples}
    grids = {run["seed"]: grid for run, grid in read_grids() if run["grid_size"] == g and run["n_ants"] == n
             and run["dig_time"] == slow and run["seed"] in seeds and at_paper(run)}
    h = 11   # half window, cells
    fig, axes = plt.subplots(1, 3, figsize=(11, 5.1))
    for ax, (label, c, share) in zip(axes, examples):
        grid = grids[int(c["seed"])]
        _, labels, seen_open = chambers_of(grid)
        ys, xs = np.nonzero(labels == int(c["chamber"]))
        cy, cx = int(round(ys.mean())), int(round(xs.mean()))
        window = np.s_[cy - h:cy + h + 1, cx - h:cx + h + 1]
        image = np.zeros(grid[window].shape + (3,))
        image[:] = matplotlib.colors.to_rgb("#b9ab94")            # soil
        image[seen_open[window]] = (1, 1, 1)                       # tunnels, as get_graph sees them
        image[labels[window] == int(c["chamber"])] = matplotlib.colors.to_rgb(dig_colors[slow])
        ax.imshow(image, interpolation="nearest")
        py, px = np.nonzero(seen_open[window] & ~grid[window])   # soil pillars get_graph removes
        ax.plot(px, py, "o", color=pillar, markersize=3.5, linestyle="")
        ax.set_xticks(np.arange(-.5, 2 * h + 1), minor=True)
        ax.set_yticks(np.arange(-.5, 2 * h + 1), minor=True)
        ax.grid(which="minor", color="#a89a83", linewidth=.4)
        ax.tick_params(which="both", length=0, labelbottom=False, labelleft=False)
        for side in ax.spines.values():
            side.set_color(axis_line)
        cells = int(c["area"])
        ax.set_title(f"{label}: {cells} cell{'s' * (cells > 1)}", fontsize=12, color=ink, loc="left")
        pillars = int((seen_open & ~grid & (labels == int(c["chamber"]))).sum())
        inside = ("the cell was a soil pillar" if cells == 1 and pillars else
                  f"{pillars} of the {cells} cells {'was a soil pillar' if pillars == 1 else 'were soil pillars'}")
        ax.text(0, -.04, f"{int(c['tunnel_ends'])} tunnels lead in, {inside}\n{share}", transform=ax.transAxes,
                fontsize=9, color=ink_soft, va="top", linespacing=1.5)
    handles = [plt.Rectangle((0, 0), 1, 1, color=dig_colors[slow], label="chamber (counted 1 cell in from the walls)"),
               plt.Rectangle((0, 0), 1, 1, facecolor="white", edgecolor=axis_line, label="tunnel"),
               plt.Line2D([], [], marker="o", color=pillar, markersize=5, linestyle="",
                          label="1-cell soil pillar, counted as tunnel by the pipeline"),
               plt.Rectangle((0, 0), 1, 1, color="#b9ab94", label="soil")]
    fig.legend(handles=handles, loc="lower center", ncol=4, frameon=False, fontsize=9)
    fig.suptitle(f"A small, medium and big chamber ({g} x {g}, N = {n}, dig time {slow}, paper's values)",
                 fontsize=12, color=ink)
    fig.subplots_adjust(left=.02, right=.98, top=.84, bottom=.2, wspace=.1)
    fig.savefig(out / f"examples_grid{g}_N{n}.png", dpi=150)
    plt.close(fig)


def save_metrics_view(g):
    """Example plot (chambers_expanded, edges blue, chamber nodes orange, other nodes red) on our grids.
    One run per N and dig time, the lowest seed whose num_chambers is the median, paper's values."""
    with open(here.parent / "Results" / "runs" / "sensitivity_graph_runs.csv", newline="") as f:
        rows = [r for r in csv.DictReader(f) if int(r["grid_size"]) == g and float(r["p_pass"]) == paper["p_pass"]
                and r["turn_weights"] == paper["turn_weights"] and int(r["deposit_dist"]) == paper["deposit_dist"]]
    seeds = {}
    for dig in dig_time_axs:
        for n in n_ants_axs:
            these = [r for r in rows if int(r["dig_time"]) == dig and int(r["n_ants"]) == n]
            median = np.median([int(r["num_chambers"]) for r in these])
            # lowest seed at the median, or just above it when the median falls between two runs
            seeds[(dig, n)] = min((int(r["num_chambers"]) - median, int(r["seed"])) for r in these
                                  if int(r["num_chambers"]) >= median)[1]
    grids = {(run["dig_time"], run["n_ants"]): grid for run, grid in read_grids()
             if run["grid_size"] == g and at_paper(run) and seeds.get((run["dig_time"], run["n_ants"])) == run["seed"]}
    fig, axes = plt.subplots(2, 3, figsize=(12, 9.4))
    for (dig, n), grid in sorted(grids.items()):
        ax = axes[dig_time_axs.index(dig), n_ants_axs.index(n)]
        graph, image, chambers = get_graph((~grid).astype(np.uint8), SUPER_PIXEL_SIZE=super_pixel)
        metrics = calculate_network_metrics(graph, SUPER_PIXEL_SIZE=super_pixel)
        picture = np.ones(image.shape + (3,))
        picture[image == 1] = matplotlib.colors.to_rgb("#d9d2c5")   # soil
        picture[chambers > 0] = matplotlib.colors.to_rgb("#7fc8a9")   # chambers_expanded
        ax.imshow(picture, interpolation="nearest")
        for u, v, k, data in graph.edges(keys=True, data=True):
            ax.plot(data["pts"][:, 1], data["pts"][:, 0], color="#2a78d6", linewidth=.7)
        labelled = set()
        for node, data in graph.nodes(data=True):
            y, x = data["o"]
            if data.get("chamber_id", 0):
                ax.plot(x, y, "o", color="orange", markersize=4.5, markeredgecolor="#7a4a00", markeredgewidth=.5)
                if data["chamber_id"] not in labelled:   # chamber_size once per chamber
                    labelled.add(data["chamber_id"])
                    ax.text(x + 4, y - 4, f"{data['chamber_size']:g}", fontsize=6.5, color="#5a3500",
                            fontweight="bold")
            else:
                ax.plot(x, y, "o", color="red", markersize=2)
        ax.set_xticks([])
        ax.set_yticks([])
        for side in ax.spines.values():
            side.set_color(axis_line)
        ax.set_title(f"N = {n}, dig time {dig}, seed {seeds[(dig, n)]}\nnum_chambers {metrics['num_chambers']}, "
                     f"total_chamber_area {metrics['total_chamber_area']:g}\navg_chamber_area "
                     f"{metrics['avg_chamber_area']:.1f}", fontsize=9, color=ink, loc="left", linespacing=1.4)
    handles = [plt.Rectangle((0, 0), 1, 1, color="#7fc8a9", label="chambers_expanded > 0"),
               plt.Line2D([], [], color="#2a78d6", linewidth=1.5, label="edges"),
               plt.Line2D([], [], marker="o", color="orange", markeredgecolor="#7a4a00", linestyle="",
                          label="chamber nodes (chamber_id != 0), number = chamber_size"),
               plt.Line2D([], [], marker="o", color="red", markersize=3, linestyle="", label="other nodes"),
               plt.Rectangle((0, 0), 1, 1, color="#d9d2c5", label="soil (image_expanded == 1)")]
    fig.legend(handles=handles, loc="lower center", ncol=5, frameon=False, fontsize=9)
    fig.suptitle(f"Chambers: get_graph and calculate_network_metrics on our final grids "
                 f"({g} x {g}, paper's values)", fontsize=12, color=ink)
    fig.tight_layout(rect=(0, .04, 1, .97))
    fig.savefig(out / f"pipeline_chambers_grid{g}.png", dpi=150)
    plt.close(fig)


def save_metrics_areas(g):
    """Chamber area numbers at the paper's values: total_chamber_area and avg_chamber_area per run
    (calculate_network_metrics), and chamber_size of every chamber that counts (has a node)."""
    with open(here.parent / "Results" / "runs" / "sensitivity_graph_runs.csv", newline="") as f:
        runs = [r for r in csv.DictReader(f) if int(r["grid_size"]) == g and float(r["p_pass"]) == paper["p_pass"]
                and r["turn_weights"] == paper["turn_weights"] and int(r["deposit_dist"]) == paper["deposit_dist"]]
    with open(here.parent / "Results" / "runs" / "chamber_sizes_paper.csv", newline="") as f:
        chambers = [c for c in csv.DictReader(f) if int(c["grid_size"]) == g and int(c["has_node"])]
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.3))
    for ax, m in zip(axes[:2], ("total_chamber_area", "avg_chamber_area")):
        qs = {dig: [np.percentile([float(r[m]) for r in runs if int(r["dig_time"]) == dig and int(r["n_ants"]) == n],
                                  [25, 50, 75]) for n in n_ants_axs] for dig in dig_time_axs}
        for dig, q in qs.items():
            ax.fill_between(n_ants_axs, [t[0] for t in q], [t[2] for t in q], color=dig_colors[dig], alpha=.2,
                            linewidth=0)
            ax.plot(n_ants_axs, [t[1] for t in q], color=dig_colors[dig], linewidth=2, marker="o", markersize=6,
                    markeredgecolor="white", label=dig_names[dig])
            other = qs[fast if dig == slow else slow]
            for n, t, o in zip(n_ants_axs, q, other):   # label on the side away from the other line
                ax.annotate(f"{t[1]:.0f}", (n, t[1]), textcoords="offset points", ha="center",
                            xytext=(0, 7) if t[1] >= o[1] else (0, -14), fontsize=8, color=ink_soft)
        ax.set_xticks(n_ants_axs)
        ax.set_ylim(bottom=0)
        ax.set_xlabel("number of termites N", fontsize=9, color=ink_soft)
        ax.set_title(f"{m} per run (cells)", fontsize=10, color=ink)
        style(ax)
    axes[0].legend(frameon=False, fontsize=8, loc="upper left")
    # chamber_size of each chamber, jittered on a log axis
    ax = axes[2]
    rng = np.random.default_rng(0)
    ticks = []
    for i, (dig, n) in enumerate((d, n) for d in dig_time_axs for n in n_ants_axs):
        sizes = np.array([float(c["chamber_size"] if "chamber_size" in c else c["area"]) for c in chambers
                          if int(c["dig_time"]) == dig and int(c["n_ants"]) == n])
        ax.scatter(i + rng.uniform(-.3, .3, len(sizes)), sizes * np.exp(rng.uniform(-.12, .12, len(sizes))), s=3,
                   color=dig_colors[dig], alpha=.25, linewidths=0)
        ax.plot([i - .35, i + .35], [np.median(sizes)] * 2, color=ink, linewidth=2)
        ticks.append(f"N = {n}\n{'fast' if dig == fast else 'slow'}")
    ax.set_yscale("log")
    ax.set_yticks([1, 2, 5, 10, 20, 50, 100, 200], ["1", "2", "5", "10", "20", "50", "100", "200"])
    ax.minorticks_off()
    ax.set_xticks(range(len(ticks)), ticks, fontsize=8)
    ax.set_title("chamber_size of every chamber (line = median)", fontsize=10, color=ink)
    style(ax)
    fig.suptitle(f"Chamber area, in cells counted 1 cell in from the walls ({g} x {g}, paper's values, "
                 f"100 seeds)", fontsize=12, color=ink)
    fig.tight_layout(rect=(0, 0, 1, .93))
    fig.savefig(out / f"pipeline_chamber_area_grid{g}.png", dpi=150)
    plt.close(fig)


his_rows = ["avg_chamber_area", "num_chambers", "total_chamber_area"]
ramp = ["#f9d2b8", "#f2a578", "#e2763f", "#b84c18", "#6e2606"]   # one hue, light to dark, for swept values


def metric_runs():
    """Every run of Results/runs/sensitivity_graph_runs.csv (all grid sizes), numbers as numbers."""
    with open(here.parent / "Results" / "runs" / "sensitivity_graph_runs.csv", newline="") as f:
        runs = list(csv.DictReader(f))
    for r in runs:
        r.update(grid_size=int(r["grid_size"]), p_pass=float(r["p_pass"]), deposit_dist=int(r["deposit_dist"]),
                 n_ants=int(r["n_ants"]), dig_time=int(r["dig_time"]), **{m: float(r[m]) for m in his_rows})
    return runs


def save_metrics_by_grid(runs):
    """Chamber metrics against arena size, paper's values, N = 3/9/15, slow and fast digging."""
    sizes = sorted({r["grid_size"] for r in runs})
    fig, axes = plt.subplots(1, 3, figsize=(13, 4))
    for ax, m in zip(axes, his_rows):
        for dig in dig_time_axs:
            for k, n in enumerate(n_ants_axs):
                med = [np.median([r[m] for r in runs if r["grid_size"] == g and r["n_ants"] == n
                                  and r["dig_time"] == dig and at_paper(r)]) for g in sizes]
                ax.plot(sizes, med, color=shades[k], linewidth=2 if dig == slow else 1.2,
                        linestyle="-" if dig == slow else ":", marker="o" if dig == slow else None, markersize=4,
                        markeredgecolor="white")
        ax.set_xticks(sizes[::2])
        ax.set_ylim(bottom=0)
        ax.set_xlabel("grid size (cells across)", fontsize=9, color=ink_soft)
        ax.set_title(m, fontsize=10, color=ink)
        style(ax)
    handles = [plt.Line2D([], [], color=shades[k], linewidth=2, label=f"N = {n}") for k, n in enumerate(n_ants_axs)]
    handles += [plt.Line2D([], [], color=ink_muted, linewidth=2, marker="o", label="slow (dig time 1000)"),
                plt.Line2D([], [], color=ink_muted, linewidth=1.2, linestyle=":", label="fast (dig time 1)")]
    fig.suptitle(f"Chamber metrics against arena size ({len(sizes)} grid sizes, paper's values, median "
                 f"over 100 seeds)", fontsize=12, color=ink)
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(.5, .93), ncol=5, frameon=False, fontsize=9)
    fig.tight_layout(rect=(0, 0, 1, .86))
    fig.savefig(out / "metrics_by_grid.png", dpi=150)
    plt.close(fig)


def save_metrics_params_by_grid(runs, n):
    """Each swept parameter against arena size: the chamber metrics, slow digging, one line per value."""
    sizes = sorted({r["grid_size"] for r in runs})
    fig, axes = plt.subplots(len(his_rows), len(sweeps), figsize=(12, 9), sharey="row", squeeze=False)
    for col, name in enumerate(sweeps):
        _, labels = x_positions(name)
        others = [r for r in runs if r["n_ants"] == n and r["dig_time"] == slow
                  and all(r[k] == v for k, v in paper.items() if k != name)]
        for row, m in enumerate(his_rows):
            ax = axes[row, col]
            for k, (v, label) in enumerate(zip(sweeps[name], labels)):
                is_paper = as_column(name, v) == paper[name]
                med = [np.median([r[m] for r in others if r["grid_size"] == g and r[name] == as_column(name, v)])
                       for g in sizes]
                ax.plot(sizes, med, color=ramp[k], linewidth=2.6 if is_paper else 1.6, marker="o", markersize=3.5,
                        markeredgecolor="white", label=label + (" (paper)" if is_paper else ""))
            ax.set_xticks(sizes[::2])
            style(ax)
            if row == 0:
                ax.set_title(titles[name], fontsize=10, color=ink)
                ax.legend(frameon=False, fontsize=7.5, loc="upper right", ncol=2)
            if row == len(his_rows) - 1:
                ax.set_xlabel("grid size (cells across)", fontsize=9, color=ink_soft)
            axes[row, 0].set_ylabel(m, fontsize=9, color=ink)
    for row in range(len(his_rows)):
        axes[row, 0].set_ylim(bottom=0)
    fig.suptitle(f"Chamber metrics: each swept parameter at every arena size (N = {n}, dig time {slow}, "
                 f"median over 100 seeds)", fontsize=12, color=ink)
    fig.text(.5, .012, "Light to dark = the swept values in order. avg_chamber_area = total_chamber_area / "
             "num_chambers. Areas in cells, counted 1 cell in from the walls. The nest is one of the chambers.",
             ha="center", fontsize=8, color=ink_soft)
    fig.tight_layout(rect=(0, .03, 1, .96))
    fig.savefig(out / f"metrics_params_by_grid_N{n}.png", dpi=150)
    plt.close(fig)


def save_metrics_sweep(runs, g):
    """The three chamber metrics against every swept parameter, N = 3/9/15, slow and fast digging."""
    runs = [r for r in runs if r["grid_size"] == g]
    rows = his_rows
    fig, axes = plt.subplots(len(rows), len(sweeps), figsize=(11, 8.6), sharey="row", squeeze=False)
    for col, name in enumerate(sweeps):
        x, labels = x_positions(name)
        others = [r for r in runs if all(r[k] == v for k, v in paper.items() if k != name)]
        for row, m in enumerate(rows):
            ax = axes[row, col]
            for dig in dig_time_axs:
                for k, n in enumerate(n_ants_axs):
                    med = [np.median([r[m] for r in others if r["dig_time"] == dig and r["n_ants"] == n
                                      and r[name] == as_column(name, v)]) for v in sweeps[name]]
                    ax.plot(x, med, color=shades[k], linewidth=2 if dig == slow else 1.2,
                            linestyle="-" if dig == slow else ":", marker="o" if dig == slow else None,
                            markersize=4, markeredgecolor="white")
            if name == "deposit_dist":  # D roughly doubles each step
                ax.set_xscale("log")
                ax.minorticks_off()
            ax.set_xticks(x, labels)
            style(ax)
            if row == 0:
                ax.set_title(titles[name], fontsize=10, color=ink)
            if row == len(rows) - 1:
                ax.set_xlabel(f"{titles[name]} ({details[name]})", fontsize=8, color=ink_soft)
            axes[row, 0].set_ylabel(m, fontsize=9, color=ink)
    for row in range(len(rows)):
        axes[row, 0].set_ylim(bottom=0)
    handles = [plt.Line2D([], [], color=shades[k], linewidth=2, label=f"N = {n}") for k, n in enumerate(n_ants_axs)]
    handles += [plt.Line2D([], [], color=ink_muted, linewidth=2, marker="o", label="slow (dig time 1000)"),
                plt.Line2D([], [], color=ink_muted, linewidth=1.2, linestyle=":", label="fast (dig time 1)")]
    fig.suptitle(f"Chamber metrics for every swept parameter ({g} x {g}, median over 100 seeds)",
                 fontsize=12, color=ink)
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(.5, .955), ncol=5, frameon=False, fontsize=9)
    fig.text(.5, .015, "avg_chamber_area = total_chamber_area / num_chambers. Areas in cells, counted 1 cell in "
             "from the walls. The nest is one of the chambers.", ha="center", fontsize=8, color=ink_soft)
    fig.tight_layout(rect=(0, .03, 1, .92))
    fig.savefig(out / f"metrics_sweep_grid{g}.png", dpi=150)
    plt.close(fig)


def save_sweep(runs, g):
    """Nest area, chambers per run and largest chamber against every swept parameter."""
    rows = [("nest_area", "nest area"), ("tunnel_chambers", "chambers (no nest)"),
            ("size_10+", "chambers of 10+ cells"), ("largest", "largest chamber")]
    fig, axes = plt.subplots(len(rows), len(sweeps), figsize=(11, 9), sharey="row", squeeze=False)
    for col, name in enumerate(sweeps):
        x, labels = x_positions(name)
        others = [r for r in runs if r["grid_size"] == g and all(r[k] == v for k, v in paper.items() if k != name)]
        for row, (m, label) in enumerate(rows):
            ax = axes[row, col]
            for dig in dig_time_axs:
                for k, n in enumerate(n_ants_axs):
                    q = [np.percentile([r[m] for r in others if r["dig_time"] == dig and r["n_ants"] == n
                                        and r[name] == as_column(name, v)], [25, 50, 75]) for v in sweeps[name]]
                    ax.plot(x, [t[1] for t in q], color=shades[k], linewidth=2 if dig == slow else 1.2,
                            linestyle="-" if dig == slow else ":", marker="o" if dig == slow else None,
                            markersize=4, markeredgecolor="white")
            if name == "deposit_dist":  # D roughly doubles each step
                ax.set_xscale("log")
                ax.minorticks_off()
            ax.set_xticks(x, labels)
            style(ax)
            if row == 0:
                ax.set_title(titles[name], fontsize=10, color=ink)
            if row == len(rows) - 1:
                ax.set_xlabel(f"{titles[name]} ({details[name]})", fontsize=8, color=ink_soft)
            axes[row, 0].set_ylabel(label, fontsize=9, color=ink)
        axes[0, col].set_ylim(bottom=0)
    for row in range(len(rows)):
        axes[row, 0].set_ylim(bottom=0)
    handles = [plt.Line2D([], [], color=shades[k], linewidth=2, label=f"N = {n}") for k, n in enumerate(n_ants_axs)]
    handles += [plt.Line2D([], [], color=ink_muted, linewidth=2, marker="o", label="slow (dig time 1000)"),
                plt.Line2D([], [], color=ink_muted, linewidth=1.2, linestyle=":", label="fast (dig time 1)")]
    fig.suptitle(f"Chamber sizes for every swept parameter ({g} x {g}, median over 100 seeds)", fontsize=12,
                 color=ink)
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(.5, .96), ncol=5, frameon=False, fontsize=9)
    fig.tight_layout(rect=(0, 0, 1, .93))
    fig.savefig(out / f"sweep_grid{g}.png", dpi=150)
    plt.close(fig)


def main():
    with Pool() as pool:
        results = list(pool.imap(measure, read_grids(), chunksize=50))
    runs = [r for r, _ in results]
    chambers = [c for _, found in results for c in found]
    (here.parent / "Results" / "runs").mkdir(exist_ok=True)
    write(here.parent / "Results" / "runs" / "chamber_sizes_runs.csv", runs)
    write(here.parent / "Results" / "runs" / "chamber_sizes_paper.csv", chambers)
    out.mkdir(parents=True, exist_ok=True)
    save_sizes(runs, 200)
    save_nest(runs, 200)
    save_map(200, 15, 4)
    save_examples(chambers, 200, 15)
    save_metrics_view(100)
    save_metrics_areas(100)
    metric_rows = metric_runs()
    for g in sorted({r["grid_size"] for r in metric_rows}):
        save_metrics_sweep(metric_rows, g)
    save_metrics_by_grid(metric_rows)
    for n in (9, 15):
        save_metrics_params_by_grid(metric_rows, n)
    save_sweep(runs, 200)
    print(f"{len(runs):,} runs, {len(chambers):,} chambers at the paper's values. Saved sweep_figures/chambers/ "
          f"and Results/runs/chamber_sizes_*.csv")


if __name__ == "__main__":
    main()
