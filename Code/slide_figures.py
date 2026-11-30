"""Slide-sized figures for the results presentation, made from sweep results that are already saved.

Reads Results/runs/sensitivity_volume.csv (sensitivity_volume.py), sweep_figures/network/sensitivity_graph.csv
(sensitivity_graph.py), sweep_figures/dimension_sweep/sensitivity_dimension.csv (sensitivity_dimension.py) and the
final grids of Pierre's sweep. Saves PNGs 1664 px wide (a 16:9 slide inside its margins) to sweep_figures/slides/.
The network example runs Ondrej's graph_pipeline.py, so it needs opencv, sknw and scikit-image 0.26.
"""
import csv
import sys
import warnings
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator, PercentFormatter
from PIL import Image

from helpers import count_cells
from main import palette
from sensitivity_analysis_sweep import baseline, load_grid, sweeps, weights_text
from sensitivity_volume import folder, shades

here = Path(__file__).resolve().parent
out = here / "sweep_figures" / "slides"
# Slide colours: background, ink, softer ink, grid lines.
paper_bg, ink, ink_soft, hairline = "#FFFFFF", "#111111", "#555555", "#DDDDDD"   # plain white slides
n_values, dig_times = (3, 9, 15), (1, 1000)
grids = (100, 125, 150, 175, 200, 225, 250, 275, 300)
reach = {g: g / 2 - 5 for g in grids}   # nest wall to the edge, nest 10 across
width_in, dpi = 1664 / 200, 200

# Readable names for graph_pipeline's metrics (its own names stay in the captions).
names = {"cells": "Cells dug", "num_nodes": "Nodes", "num_edges": "Edges (tunnels)",
         "num_self_loops": "Self-loops", "avg_degree": "Mean node degree",
         "total_network_length": "Total tunnel length (cells)", "avg_edge_length": "Mean segment length (cells)",
         "num_cycles_faces": "Loops", "meshedness_coefficient": "Meshedness", "num_chambers": "Chambers",
         "total_chamber_area": "Total chamber area (cells)", "avg_chamber_area": "Mean chamber area (cells)",
         "degree_1_frac": "Dead ends", "degree_2_frac": "2-edge nodes",
         "degree_3_frac": "3-way junctions", "degree_4_frac": "4-way junctions"}   # shares, shown in %
# The three swept parameters as columns: title, x positions, tick labels.
straight = [f"{100 * w[0] / sum(w):.0f}%" for w in sweeps["turn_weights"]]
columns = [("p_pass", "Passing chance P", list(sweeps["p_pass"]), ["0.5", "0.8", "0.9", "", "1"]),
           ("turn_weights", "Turn weights: share going straight", list(range(5)), straight),
           ("deposit_dist", "Deposit distance D", list(sweeps["deposit_dist"]),
            [str(d) for d in sweeps["deposit_dist"]])]

plt.rcParams.update({"font.family": ["Arial", "DejaVu Sans"], "font.size": 12, "axes.edgecolor": hairline,
                     "axes.labelcolor": ink, "xtick.color": ink_soft, "ytick.color": ink_soft,
                     "axes.titlesize": 14, "axes.titlecolor": ink, "figure.facecolor": paper_bg,
                     "axes.facecolor": paper_bg, "savefig.facecolor": paper_bg})


def read(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def style(ax):
    ax.grid(axis="y", color=hairline, linewidth=.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(length=0, labelsize=11)


def legend(fig, x=.5):
    handles = [Line2D([], [], color=shades[k], linewidth=2.5, marker="o", markersize=6, label=f"N = {n} termites")
               for k, n in enumerate(n_values)]
    fig.legend(handles=handles, loc="upper center", ncol=3, frameon=False, fontsize=12, labelcolor=ink,
               bbox_to_anchor=(x, 1.0))


def same(name, text, value):
    return text == weights_text(value) if name == "turn_weights" else float(text) == float(value)


def param_grid(rows, metric, path):
    """One metric: a column per swept parameter, a row per dig time, a line per N. 100 x 100 grid."""
    fig, axes = plt.subplots(2, 3, figsize=(width_in, 3.6), sharey=True)
    for row, dig in enumerate(dig_times):
        for col, (name, title, x, labels) in enumerate(columns):
            ax = axes[row, col]
            for k, n in enumerate(n_values):
                here_rows = [r for r in rows if int(r["grid_size"]) == 100 and int(r["dig_time"]) == dig
                             and int(r["n_ants"]) == n and r["parameter"] == name
                             and r.get("metric", "cells") == metric]
                picked = [next(r for r in here_rows if same(name, r["value"], v)) for v in sweeps[name]]
                q25, med, q75 = ([float(r[c]) for r in picked] for c in ("q25", "median", "q75"))
                ax.fill_between(x, q25, q75, color=shades[k], alpha=.18, linewidth=0)
                ax.plot(x, med, color=shades[k], linewidth=2.2, marker="o", markersize=4.5,
                        markeredgecolor=paper_bg, markeredgewidth=1)
            paper = x[[same(name, weights_text(v) if name == "turn_weights" else str(v), baseline[name])
                       for v in sweeps[name]].index(True)]
            ax.axvline(paper, color=hairline, linewidth=1.2, zorder=0)
            if name == "deposit_dist":
                ax.set_xscale("log")
                ax.minorticks_off()
            ax.set_xticks(x, labels)
            style(ax)
            ax.tick_params(labelsize=9.5)
            if row == 0:
                ax.set_title(title, fontsize=11.5, pad=6)
                ax.tick_params(labelbottom=False)
                ax.text(paper, 1, "paper ", transform=ax.get_xaxis_transform(), ha="right", va="top",
                        fontsize=9, color=ink_soft)
        axes[row, 0].set_ylabel(f"{'Fast' if dig == 1 else 'Slow'} digging\n(dig time {dig})", fontsize=10.5)
    axes[0, 0].set_ylim(bottom=0)
    if metric.startswith("degree_"):
        axes[0, 0].yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    fig.text(.01, .985, names[metric], fontsize=13, fontweight="bold", color=ink, va="top")
    legend(fig, x=.62)
    fig.tight_layout(rect=(0, 0, 1, .91), h_pad=.5)
    fig.savefig(path, dpi=dpi)
    plt.close(fig)


dig_colors = {1: "#D9822B", 1000: "#1A5BB0"}   # fast orange, slow blue
dig_names = {1: "Fast digging (dig time 1)", 1000: "Slow digging (dig time 1000)"}


def median_at(rows, metric, dig, n, name, value, col="median"):
    return next(float(r[col]) for r in rows if int(r["grid_size"]) == 100 and int(r["dig_time"]) == dig
                and int(r["n_ants"]) == n and r["parameter"] == name and r.get("metric", "cells") == metric
                and same(name, r["value"], value))


def panels(sources, metrics, path):
    """A row per metric, a panel per parameter (N, then P, turning and D at N = 9), a line per dig time."""
    fig, axes = plt.subplots(len(metrics), 4, figsize=(width_in, 3.0 if len(metrics) == 1 else 3.7),
                             sharey="row", squeeze=False)
    for row, metric in enumerate(metrics):
        rows = sources[metric]
        for col in range(4):
            ax = axes[row, col]
            for dig in (1000, 1):
                if col == 0:   # N, everything else at the paper's values
                    x = list(n_values)
                    y = [median_at(rows, metric, dig, n, "p_pass", baseline["p_pass"]) for n in n_values]
                else:
                    name, title, x, labels = columns[col - 1]
                    y = [median_at(rows, metric, dig, 9, name, v) for v in sweeps[name]]
                ax.plot(x, y, color=dig_colors[dig], linewidth=2.5, marker="o", markersize=6,
                        markeredgecolor=paper_bg, markeredgewidth=1.2)
            if col == 0:
                ax.set_xticks(list(n_values), [str(n) for n in n_values])
                title = "Termites N"
            else:
                name, title, x, labels = columns[col - 1]
                paper = x[[same(name, weights_text(v) if name == "turn_weights" else str(v), baseline[name])
                           for v in sweeps[name]].index(True)]
                ax.axvline(paper, color=hairline, linewidth=1.2, zorder=0)
                if row == 0:
                    ax.text(paper, 1, "paper ", transform=ax.get_xaxis_transform(), ha="right", va="top",
                            fontsize=9, color=ink_soft)
                if name == "deposit_dist":
                    ax.set_xscale("log")
                    ax.minorticks_off()
                ax.set_xticks(x, labels)
            style(ax)
            ax.tick_params(labelsize=10)
            if row == 0:
                title = title.replace("Turn weights: share going straight", "Share going straight")
                # Panels 2 to 4 hold N at 9, the first varies it.
                ax.set_title(title + ("\n(N = 9)" if col > 0 else "\n(3, 9, 15)"), fontsize=11.5, pad=6,
                             linespacing=1.3)
            if row < len(metrics) - 1:
                ax.tick_params(labelbottom=False)
        axes[row, 0].set_ylabel(names[metric], fontsize=11)
        axes[row, 0].set_ylim(bottom=0)
        if metric.startswith("degree_"):
            axes[row, 0].yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    handles = [Line2D([], [], color=dig_colors[d], linewidth=2.5, marker="o", markersize=6, label=dig_names[d])
               for d in (1000, 1)]
    fig.legend(handles=handles, loc="upper center", ncol=2, frameon=False, fontsize=12, labelcolor=ink,
               bbox_to_anchor=(.5, 1.0))
    fig.tight_layout(rect=(0, 0, 1, .9 if len(metrics) == 1 else .93), h_pad=.6)
    fig.savefig(path, dpi=dpi)
    plt.close(fig)


def effect_map(sources, path):
    """How many times each metric changes over each parameter's range: slow digging, N = 9, others at the paper's."""
    from matplotlib.colors import LinearSegmentedColormap
    metrics = ["cells", "num_cycles_faces", "meshedness_coefficient", "num_chambers", "total_chamber_area",
               "avg_chamber_area", "num_nodes", "num_edges", "total_network_length", "avg_edge_length",
               "avg_degree", "degree_1_frac", "degree_3_frac"]
    tw = sweeps["turn_weights"]
    heads = ["Termites\nN 3 → 15", "Digging\nfast → slow", "Passing\nP 0.5 → 1", "Turning\n82% → 31% straight",
             "Deposit\nD 10 → 100"]
    folds = np.zeros((len(metrics), len(heads)))
    for i, m in enumerate(metrics):
        rows, base = sources[m], baseline["p_pass"]
        pairs = [(median_at(rows, m, 1000, 3, "p_pass", base), median_at(rows, m, 1000, 15, "p_pass", base)),
                 (median_at(rows, m, 1, 9, "p_pass", base), median_at(rows, m, 1000, 9, "p_pass", base)),
                 (median_at(rows, m, 1000, 9, "p_pass", .5), median_at(rows, m, 1000, 9, "p_pass", 1.)),
                 (median_at(rows, m, 1000, 9, "turn_weights", tw[0]), median_at(rows, m, 1000, 9, "turn_weights", tw[-1])),
                 (median_at(rows, m, 1000, 9, "deposit_dist", 10), median_at(rows, m, 1000, 9, "deposit_dist", 100))]
        folds[i] = [b / a for a, b in pairs]
    cmap = LinearSegmentedColormap.from_list("updown", ["#D9822B", paper_bg, "#1A5BB0"])
    fig, ax = plt.subplots(figsize=(width_in, 3.2))
    ax.imshow(np.log2(folds), cmap=cmap, vmin=-2, vmax=2, aspect="auto")
    for i in range(len(metrics)):
        for j in range(len(heads)):
            f = folds[i, j]
            ax.text(j, i, f"×{f:.1f}" if f >= .95 else f"×{f:.2f}", ha="center", va="center", fontsize=9.5,
                    color=paper_bg if np.log2(f) > 1.3 else ink)   # light text only on dark blue
    ax.set_xticks(range(len(heads)), heads, fontsize=10)
    ax.xaxis.tick_top()
    ax.set_yticks(range(len(metrics)), [names[m] for m in metrics], fontsize=10)
    ax.tick_params(length=0)
    for side in ax.spines.values():
        side.set_visible(False)
    ax.set_xticks(np.arange(-.5, len(heads)), minor=True)
    ax.set_yticks(np.arange(-.5, len(metrics)), minor=True)
    ax.grid(which="minor", color=paper_bg, linewidth=2)
    ax.tick_params(which="minor", length=0)
    fig.tight_layout()
    fig.savefig(path, dpi=dpi)
    plt.close(fig)
    return metrics, folds


def median_line(ax, x, values, color, **kw):
    """Median and middle half of per-run values, one list of runs per x."""
    q25, med, q75 = (np.array([np.percentile(v, q) for v in values]) for q in (25, 50, 75))
    ax.fill_between(x, q25, q75, color=color, alpha=.15, linewidth=0)
    ax.plot(x, med, color=color, linewidth=2.5, marker="o", markersize=6, markeredgecolor=paper_bg,
            markeredgewidth=1.2, **kw)
    return med


def end_labels(ax, x, y, fmt, ends=(0, -1), below=False):
    """The line's values at its ends, in bold above (or below) the points, kept inside the panel."""
    for k in ends:
        first = k == 0
        ax.annotate(fmt(y[k]), (x[k], y[k]), textcoords="offset points", xytext=(-6 if first else 6, -17 if below else 9),
                    ha="left" if first else "right", fontsize=11.5, fontweight="bold", color=ink)


def headroom(ax, share=1.15):
    """Room above the top line for its numbers."""
    ax.set_ylim(0, ax.get_ylim()[1] * share)


def dig_axis(ax, title):
    ax.set_xscale("log")
    ax.minorticks_off()
    ax.set_xticks([1, 10, 100, 1000], ["1", "10", "100", "1000"])
    ax.set_title(title, fontsize=12, pad=6)
    ax.set_ylim(bottom=0)
    style(ax)
    ax.tick_params(labelsize=10)


def mechanism_strip(path):
    """Four-step schematic of the busy-end fork, in the model's soil and tunnel colours."""
    from matplotlib.patches import Ellipse, Rectangle
    soil, tunnel, busy = (np.array(c) / 255 for c in palette[:3])
    color_a, color_b = "#B03A2E", "#1A5BB0"
    cols, rows = 7, 6

    def termite(ax, head, body, color, name, shift=0., width=.76):
        # A termite two cells long facing the tunnel end (up), thinner when two share a cell.
        (hx, hy), (bx, by) = head, body
        cx, top = min(hx, bx) + .5 + shift, min(hy, by) + .12
        length, s = abs(hy - by) + .76, width / .76
        line = dict(color=color, linewidth=1.6 * s ** .5, solid_capstyle="round", zorder=3)
        thorax = top + length * .4
        for side in (-1, 1):
            for dy, bend in ((-.13, -.12), (0, 0), (.13, .12)):   # front, middle and back leg
                knee = (cx + side * .26 * s, thorax + dy + bend)
                ax.plot([cx, knee[0], cx + side * .36 * s], [thorax + dy, knee[1], knee[1] + bend * 1.6 + .05],
                        **line)
            ax.plot([cx + side * .05 * s, cx + side * .2 * s, cx + side * .27 * s],
                    [top + .1, top - .06, top - .1], **line)   # antenna
        for cy, w, h in ((top + length * .7, .5, length * .52), (thorax, .3, length * .2),
                         (top + length * .15, .38, length * .24)):   # abdomen, thorax, head
            ax.add_patch(Ellipse((cx, cy), w * s, h, color=color, zorder=4))
        # Letter on the tunnel just behind the body, in the termite's colour.
        ax.text(cx, max(hy, by) + 1.45, name, ha="center", va="center", fontsize=12 if s > .9 else 10.5,
                fontweight="bold", color=color, zorder=4)

    pair = [((3, 2), (3, 3), color_a, "A", -.25, .44), ((3, 2), (3, 3), color_b, "B", .25, .44)]   # same cell
    steps = [("A digs the cell\nat the tunnel end", {(3, 1): busy}, [((3, 2), (3, 3), color_a, "A")]),
             ("B reaches the end:\nnothing ahead is open", {(3, 1): busy}, pair),
             ("B digs the soil\nbeside the busy cell", {(3, 1): busy, (4, 1): busy}, pair),
             ("Both cells open:\nthe tunnel has forked", {(3, 1): tunnel, (3, 0): tunnel, (4, 1): tunnel,
                                                          (5, 0): tunnel}, [])]
    fig, axes = plt.subplots(1, 4, figsize=(width_in, 3.0))
    for k, (ax, (text, cells, termites)) in enumerate(zip(axes, steps)):
        for x in range(cols):
            for y in range(rows):
                color = tunnel if (x == 3 and y >= 2) else cells.get((x, y), soil)
                ax.add_patch(Rectangle((x, y), 1, 1, facecolor=color, edgecolor=paper_bg, linewidth=1.5))
                if color is busy:
                    ax.add_patch(Rectangle((x, y), 1, 1, facecolor="none", edgecolor="#5A3A1E", hatch="///",
                                           linewidth=0))
        for t in termites:
            termite(ax, *t)
        ax.set_xlim(0, cols)
        ax.set_ylim(rows, 0)
        ax.set_aspect("equal")
        ax.set_axis_off()
        ax.text(0, -.25, str(k + 1), fontsize=16, fontweight="bold", color="#1A5BB0", va="bottom")
        ax.text(cols / 2, rows + .3, text, ha="center", va="top", fontsize=11.5, color=ink, linespacing=1.3)
    handles = [Rectangle((0, 0), 1, 1, facecolor=soil, label="Soil"),
               Rectangle((0, 0), 1, 1, facecolor=tunnel, edgecolor=hairline, label="Tunnel"),
               Rectangle((0, 0), 1, 1, facecolor=busy, hatch="///", edgecolor="#5A3A1E", label="Cell being dug")]
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False, fontsize=11, labelcolor=ink)
    fig.tight_layout(rect=(0, .2, 1, .97), w_pad=2.5)
    fig.savefig(path, dpi=dpi)
    plt.close(fig)


def dose_response(path):
    """Busy-end digs and meshedness against dig time, N = 9, paper's values (loops left out: same picture)."""
    runs = [r for r in read(here.parent / "Results" / "runs" / "dig_time_runs.csv") if int(r["n_ants"]) == 9]
    digs = sorted({int(r["dig_time"]) for r in runs})
    at = {d: [r for r in runs if int(r["dig_time"]) == d] for d in digs}
    shown = [("Digs beside a busy end", lambda r: float(r["busy_share"]), lambda v: f"{v:.{1 if v < .01 else 0}%}"),
             ("Meshedness", lambda r: float(r["meshedness_coefficient"]), "{:.3f}".format)]
    fig, axes = plt.subplots(1, 2, figsize=(width_in * .7, 2.9))
    for ax, (title, value, fmt) in zip(axes, shown):
        med = median_line(ax, digs, [[value(r) for r in at[d]] for d in digs], "#1A5BB0")
        dig_axis(ax, title)
        end_labels(ax, digs, med, fmt)
        headroom(ax)
    axes[0].yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    fig.tight_layout(rect=(0, .07, 1, 1))
    fig.text(.5, .03, "Dig time (steps per cell)", ha="center", fontsize=12)   # once, under both panels
    fig.savefig(path, dpi=dpi)
    plt.close(fig)


def knockout(path):
    """Loops and side branches after meetings with and without busy-end forks at the paper's P = 0.9.
    P = 1 is shown by knockout_animation.py next to it."""
    runs = read(here.parent / "Results" / "runs" / "busy_forks_runs.csv")
    digs = sorted({int(r["dig_time"]) for r in runs})
    off_color = "#6B7280"

    def pick(forks, d):
        return [r for r in runs if float(r["p_pass"]) == .9 and r["busy_forks"] == str(forks)
                and int(r["dig_time"]) == d]

    shown = [("Loops", "num_cycles_faces"), ("Branches after meetings", "meeting_side")]
    fig, axes = plt.subplots(1, 2, figsize=(5.8, 3.6))
    for ax, (title, metric) in zip(axes, shown):
        on = median_line(ax, digs, [[float(r[metric]) for r in pick(True, d)] for d in digs], "#1A5BB0")
        off = median_line(ax, digs, [[float(r[metric]) for r in pick(False, d)] for d in digs], off_color,
                          linestyle="--")
        dig_axis(ax, title)
        for med in (on, off):   # the lower one gets its number underneath
            end_labels(ax, digs, med, "{:.0f}".format, ends=(-1,), below=med[-1] < max(on[-1], off[-1]))
        headroom(ax)
    handles = [Line2D([], [], color="#1A5BB0", linewidth=2.5, marker="o", markersize=6, label="Model as it is"),
               Line2D([], [], color=off_color, linewidth=2.5, linestyle="--", marker="o", markersize=6,
                      label="Busy-end forks off")]
    fig.legend(handles=handles, loc="upper center", ncol=2, frameon=False, fontsize=11, labelcolor=ink,
               bbox_to_anchor=(.5, 1.0))
    fig.tight_layout(rect=(0, .06, 1, .86), w_pad=2)
    fig.text(.5, .025, "Dig time (steps per cell)", ha="center", fontsize=12)   # once for both panels
    fig.savefig(path, dpi=dpi)
    plt.close(fig)


def network_pair(path):
    """Ondrej's graph of a typical fast and a typical slow run, N = 9, paper's values."""
    sys.path.insert(0, str(here.parent))   # graph_pipeline.py is next to this file here (repo root on GitLab)
    warnings.filterwarnings("ignore", message="Parameter `min_size` is deprecated")
    warnings.filterwarnings("ignore", message="Only one label was provided")
    from graph_pipeline import get_graph
    fig, axes = plt.subplots(1, 2, figsize=(5.6, 3.05))
    for ax, dig in zip(axes, dig_times):
        grid, cells, seed = typical_grid(dig, .9)
        graph = get_graph((~grid).astype(np.uint8), SUPER_PIXEL_SIZE=2)[0]
        faded = np.where(grid[..., None], np.array([.86, .84, .80]), np.array([.96, .95, .93]))
        ax.imshow(faded, interpolation="nearest", extent=(0, 100, 100, 0))
        for u, v, data in graph.edges(data=True):
            pts = (np.asarray(data["pts"]) + .5) / 2   # 2 x 2 super pixels back to cells
            ax.plot(pts[:, 1], pts[:, 0], color="#2A78D6", linewidth=1.1)
        kinds = {"end": ([], "#8C8C8C", 14), "junction": ([], "#104281", 14), "chamber": ([], "#1B2430", 46)}
        for node, data in graph.nodes(data=True):
            kind = "chamber" if data.get("chamber_id", 0) else ("end" if graph.degree(node) == 1 else "junction")
            kinds[kind][0].append((np.asarray(data["o"]) + .5) / 2)
        for kind, (spots, color, size) in kinds.items():
            if spots:
                spots = np.array(spots)
                ax.scatter(spots[:, 1], spots[:, 0], s=size, color=color, edgecolor="white", linewidth=.6,
                           zorder=3)
        ax.set_title(f"{'Fast' if dig == 1 else 'Slow'} digging (dig time {dig})", fontsize=9.5,
                     pad=4)
        ax.set_axis_off()
    handles = [Line2D([], [], color="#2A78D6", linewidth=1.5, label="Edge (tunnel)"),
               Line2D([], [], color="#8C8C8C", marker="o", linestyle="", markersize=5, label="Dead end"),
               Line2D([], [], color="#104281", marker="o", linestyle="", markersize=5, label="Junction"),
               Line2D([], [], color="#1B2430", marker="o", linestyle="", markersize=8, label="Chamber")]
    fig.legend(handles=handles, loc="lower center", ncol=4, frameon=False, fontsize=8.5, labelcolor=ink)
    fig.tight_layout(rect=(0, .07, 1, 1))
    fig.savefig(path, dpi=dpi)
    plt.close(fig)


def neighbour_examples(path, half=11):
    """What the number of neighbours looks like: one real node of each kind from the typical slow run of slide 9
    (the same graph as network_pair), each tunnel leaving it numbered. Node ids picked by eye from that graph."""
    sys.path.insert(0, str(here.parent))   # graph_pipeline.py is next to this file here (repo root on GitLab)
    warnings.filterwarnings("ignore", message="Parameter `min_size` is deprecated")
    warnings.filterwarnings("ignore", message="Only one label was provided")
    from graph_pipeline import get_graph
    grid, cells, seed = typical_grid(1000, .9)
    graph, _, chambers = get_graph((~grid).astype(np.uint8), SUPER_PIXEL_SIZE=2)
    shown = [(0, "1 tunnel: dead end"), (12, "2 tunnels: chamber"), (7, "3 tunnels: side branch"),
             (14, "4 tunnels: crossing"), (31, "4 tunnels: chamber"), (42, "7 tunnels: the nest")]
    size = len(grid)
    core = chambers.reshape(size, 2, size, 2).max(axis=(1, 3))   # chamber ids back to cells
    pos = {n: (np.asarray(d["o"]) + .5) / 2 for n, d in graph.nodes(data=True)}
    dark, light, chamber_ink = "#104281", "#2A78D6", "#1B2430"
    fig, axes = plt.subplots(2, 3, figsize=(5.8, 4.4))
    for ax, (node, title) in zip(axes.flat, shown):
        assert graph.degree(node) == int(title.split()[0]), (node, graph.degree(node))
        r, c = pos[node]
        cid = graph.nodes[node].get("chamber_id", 0)
        pixels = np.where(grid[..., None], np.array([.80, .76, .68]), np.array([.97, .96, .94]))
        ax.imshow(pixels, interpolation="nearest", extent=(0, size, size, 0))
        if cid:   # the chamber's open area: its core (cells open on all 4 sides) and the cells around it
            inside = core == cid
            rr, cc = np.nonzero(inside)
            r, c = rr.mean() + .5, cc.mean() + .5   # centre the picture on the chamber
            area = inside.copy()
            area[1:] |= inside[:-1]
            area[:-1] |= inside[1:]
            area[:, 1:] |= inside[:, :-1]
            area[:, :-1] |= inside[:, 1:]
            area &= grid
            ax.imshow(np.ma.masked_where(~area, area), cmap=matplotlib.colors.ListedColormap([chamber_ink]),
                      interpolation="nearest", extent=(0, size, size, 0), zorder=3.5)
        for u, v, data in graph.edges(data=True):
            pts = (np.asarray(data["pts"]) + .5) / 2
            mine = node in (u, v)
            ax.plot(pts[:, 1], pts[:, 0], color=dark if mine else light, linewidth=2.4 if mine else 1,
                    solid_capstyle="round", zorder=3 if mine else 2)
        for n, data in graph.nodes(data=True):   # the other nodes, as on slide 9
            if n != node:
                kind = "#1B2430" if data.get("chamber_id", 0) else ("#8C8C8C" if graph.degree(n) == 1 else dark)
                ax.scatter(pos[n][1], pos[n][0], s=22, color=kind, edgecolor="white", linewidth=.6, zorder=4)
        if not cid:
            ax.scatter(c, r, s=90, color="#8C8C8C" if graph.degree(node) == 1 else dark, edgecolor="white",
                       linewidth=1, zorder=4)
        # Number each tunnel where it leaves the node (or its chamber), keeping the numbers apart.
        reach = 4.
        if cid:
            rr, cc = np.nonzero(area)
            reach = np.max(np.hypot(rr + .5 - r, cc + .5 - c)) + 2
        placed = []
        for u, v, data in graph.edges(node, data=True):
            pts = (np.asarray(data["pts"]) + .5) / 2
            if np.hypot(*(pts[-1] - (r, c))) < np.hypot(*(pts[0] - (r, c))):
                pts = pts[::-1]   # walk away from the node
            d = np.hypot(pts[:, 0] - r, pts[:, 1] - c)
            start = np.nonzero(d >= min(reach, .7 * d.max()))[0]
            spots = pts[start[0]:] if len(start) else pts[len(pts) // 2:]
            q = next((p for p in spots if all(np.hypot(*(p - o)) > 2.4 for o in placed)), spots[0])
            placed.append(q)
            ax.scatter(q[1], q[0], s=150, color="white", edgecolor=dark, linewidth=1.4, zorder=5)
            ax.text(q[1], q[0], str(len(placed)), ha="center", va="center", fontsize=8.5, fontweight="bold",
                    color=dark, zorder=6)
        r0 = int(np.clip(round(r) - half, 0, size - 2 * half - 1))
        c0 = int(np.clip(round(c) - half, 0, size - 2 * half - 1))
        ax.set_xlim(c0, c0 + 2 * half + 1)
        ax.set_ylim(r0 + 2 * half + 1, r0)
        ax.set_title(title, fontsize=11, fontweight="bold", color=ink, pad=5)
        ax.set_xticks([])
        ax.set_yticks([])
        for spine in ax.spines.values():
            spine.set_color(hairline)
    fig.tight_layout(h_pad=1.2, w_pad=.8)
    fig.savefig(path, dpi=dpi)
    plt.close(fig)


def valency_examples(path, half=13):
    """Backup: what a node's valency is. Five real nodes of the typical slow run of slide 9, drawn like slide 4
    (cream tunnels, brown soil), the node in blue and only its own tunnels numbered. Node ids picked by eye."""
    sys.path.insert(0, str(here.parent))   # graph_pipeline.py is next to this file here (repo root on GitLab)
    warnings.filterwarnings("ignore", message="Parameter `min_size` is deprecated")
    warnings.filterwarnings("ignore", message="Only one label was provided")
    from graph_pipeline import get_graph
    grid, cells, seed = typical_grid(1000, .9)
    graph, _, chambers = get_graph((~grid).astype(np.uint8), SUPER_PIXEL_SIZE=2)
    shown = [(0, "1 tunnel: dead end"), (12, "2 tunnels: small chamber"), (7, "3 tunnels: junction"),
             (14, "4 tunnels: crossing"), (42, "7 tunnels: the nest")]
    size = len(grid)
    core = chambers.reshape(size, 2, size, 2).max(axis=(1, 3))   # chamber ids back to cells
    pos = {n: (np.asarray(d["o"]) + .5) / 2 for n, d in graph.nodes(data=True)}
    blue = "#1A5BB0"
    faded = (.55 * np.array(palette[0]) + .45 * np.array(palette[1])).astype(int)   # tunnels the node doesn't count
    fig, axes = plt.subplots(1, 5, figsize=(11.5, 2.75))
    for ax, (node, title) in zip(axes, shown):
        assert graph.degree(node) == len(list(graph.edges(node))) == int(title.split()[0]), node
        r, c = pos[node]
        cid = graph.nodes[node].get("chamber_id", 0)
        own = np.zeros_like(grid)   # the cells of the tunnels this node counts, out to the next node
        for u, v, data in graph.edges(node, data=True):
            for pr, pc in ((np.asarray(data["pts"]) + .5) / 2).astype(int):
                own[max(pr - 1, 0):pr + 2, max(pc - 1, 0):pc + 2] = True
        own &= grid
        shown_px = np.where(own[..., None], palette[1], np.where(grid[..., None], faded, palette[0])).astype(np.uint8)
        ax.imshow(shown_px, interpolation="nearest", extent=(0, size, size, 0))
        reach, apart = 3.5, 2.6
        if cid:   # the chamber's open area is the node: its core (open on all 4 sides) and the cells around it
            inside = core == cid
            rr, cc = np.nonzero(inside)
            r, c = rr.mean() + .5, cc.mean() + .5
            area = inside.copy()
            area[1:] |= inside[:-1]
            area[:-1] |= inside[1:]
            area[:, 1:] |= inside[:, :-1]
            area[:, :-1] |= inside[:, 1:]
            area &= grid
            ax.imshow(np.ma.masked_where(~area, area), cmap=matplotlib.colors.ListedColormap(["#4F7EB9"]),
                      interpolation="nearest", extent=(0, size, size, 0), zorder=3)   # blue, a little lighter
            rr, cc = np.nonzero(area)
            reach, apart = np.max(np.hypot(rr + .5 - r, cc + .5 - c)) + 2.5, 3.4
        else:
            ax.scatter(c, r, s=110, color=blue, edgecolor="white", linewidth=1.2, zorder=4)
        placed = []   # number each tunnel a little way out from the node, keeping the numbers apart
        for u, v, data in graph.edges(node, data=True):
            pts = (np.asarray(data["pts"]) + .5) / 2
            if np.hypot(*(pts[-1] - (r, c))) < np.hypot(*(pts[0] - (r, c))):
                pts = pts[::-1]   # walk away from the node
            d = np.hypot(pts[:, 0] - r, pts[:, 1] - c)
            start = np.nonzero(d >= min(reach, .8 * d.max()))[0]
            spots = pts[start[0]:] if len(start) else pts[len(pts) // 2:]
            q = next((p for p in spots if all(np.hypot(*(p - o)) > apart for o in placed)), spots[-1])
            placed.append(q)
            ax.scatter(q[1], q[0], s=170, color="white", edgecolor=blue, linewidth=1.5, zorder=5)
            ax.text(q[1], q[0], str(len(placed)), ha="center", va="center", fontsize=9.5, fontweight="bold",
                    color=blue, zorder=6)
        r0 = int(np.clip(round(r) - half, 0, size - 2 * half - 1))
        c0 = int(np.clip(round(c) - half, 0, size - 2 * half - 1))
        ax.set_xlim(c0, c0 + 2 * half + 1)
        ax.set_ylim(r0 + 2 * half + 1, r0)
        ax.set_title(title, fontsize=12, fontweight="bold", color=ink, pad=6)
        ax.set_xticks([])
        ax.set_yticks([])
        for spine in ax.spines.values():
            spine.set_visible(False)
    fig.tight_layout(w_pad=1.0)
    fig.savefig(path, dpi=dpi)
    plt.close(fig)


def arena_pictures(path, unit=1.25, gap=.4):
    """Slide 12: the typical slow run (dig time 1000, N = 9, paper's values, dug cells closest to the median of 100
    seeds) in the 100, 200 and 300 wide arena, drawn to one scale (unit inches per 100 cells) like slide 3."""
    sizes = (100, 200, 300)
    width = .1 + sum(unit * s_ / 100 for s_ in sizes) + gap * (len(sizes) - 1) + .1
    height = .1 + unit * max(sizes) / 100 + .45
    fig = plt.figure(figsize=(width, height))
    x = .1
    for size in sizes:
        grid, cells, seed = typical_grid(1000, .9, size=size)
        side = unit * size / 100
        ax = fig.add_axes([x / width, .1 / height, side / width, side / height])   # all on one baseline
        ax.imshow(np.where(grid[..., None], palette[1], palette[0]).astype(np.uint8), interpolation="nearest")
        ax.set_title(f"{size} x {size}", fontsize=15, fontweight="bold", color=ink, pad=6)   # no per-run numbers
        ax.set_axis_off()
        print(f"arena picture {size}: seed {seed}, {cells} cells")
        x += side + gap
    fig.savefig(path, dpi=300)
    plt.close(fig)


def arena_meshedness(path):
    """Slide 12, next to the arena pictures: meshedness against arena width (9 widths, 100 to 300), fast vs slow
    digging, N = 9, paper's values. Line = median, band = middle half of 100 seeds (graph_scaling_summary.csv)."""
    rows = read(here / "sweep_figures" / "dig_time" / "graph_scaling_summary.csv")
    fig, ax = plt.subplots(figsize=(4.5, 3.4))
    for dig in dig_times:
        picked = sorted((int(r["grid_size"]), float(r["q25"]), float(r["median"]), float(r["q75"])) for r in rows
                        if int(r["n_ants"]) == 9 and int(r["dig_time"]) == dig and r["metric"] == "meshedness_coefficient")
        size, q25, med, q75 = (np.array(v) for v in zip(*picked))
        ax.fill_between(size, q25, q75, color=dig_colors[dig], alpha=.15, linewidth=0)
        ax.plot(size, med, color=dig_colors[dig], linewidth=2.5, marker="o", markersize=6, markeredgecolor=paper_bg,
                markeredgewidth=1.2)
        for k, ha in ((0, "left"), (-1, "right")):
            ax.annotate(f"{med[k]:.3f}", (size[k], med[k]), textcoords="offset points", xytext=(0, 9),
                        ha=ha, fontsize=11, fontweight="bold", color=ink)
    style(ax)
    ax.set_xticks([100, 200, 300])
    ax.set_xlim(92, 308)
    ax.set_ylim(0, .25)
    ax.set_title("Meshedness", fontsize=14, fontweight="bold", pad=24)
    ax.set_xlabel("Arena width (cells)")
    handles = [Line2D([], [], color=dig_colors[d], linewidth=2.5, marker="o", markersize=6, label=t)
               for d, t in ((1000, "Slow digging"), (1, "Fast digging"))]
    ax.legend(handles=handles, loc="lower center", bbox_to_anchor=(.5, 1.0), ncol=2, frameon=False, fontsize=11,
              labelcolor=ink, borderaxespad=0)
    fig.tight_layout()
    fig.savefig(path, dpi=dpi)
    plt.close(fig)


def route_example(path, pairs=((14, 12), (45, 50)), half=32):
    """Backup: a real example of why slow digging spreads the routes. Slide 9's typical fast and slow runs, drawn
    like slide 4, with the shortest route (by tunnel length, Ondrej's simple graph) between two nodes A and B on
    opposite sides of the nest: through the nest in the fast run, round it along a loop in the slow run. Node ids
    picked from the pairs at least 120 degrees apart round the nest, 12 to 35 cells out. Right: the busiest node's
    share of routes against dig time (max_betweenness_centrality, 100 seeds)."""
    sys.path.insert(0, str(here.parent))   # graph_pipeline.py is next to this file here (repo root on GitLab)
    warnings.filterwarnings("ignore", message="Parameter `min_size` is deprecated")
    warnings.filterwarnings("ignore", message="Only one label was provided")
    from graph_pipeline import get_graph
    from new_metrics_check import runs_file
    blue = "#1A5BB0"
    fig = plt.figure(figsize=(10.4, 3.7))
    cols = fig.add_gridspec(1, 3, width_ratios=(1, 1, 1.3), wspace=.1, left=.01, right=.98, top=.8, bottom=.16)
    titles = {1: "Fast digging: the shortest path\nfrom A to B goes through the nest",
              1000: "Slow digging: the shortest path\nfrom A to B goes round the nest"}
    for k, (dig, (a_, b_)) in enumerate(zip(dig_times, pairs)):
        ax = fig.add_subplot(cols[0, k])
        grid, cells, seed = typical_grid(dig, .9)
        graph, _, chambers = get_graph((~grid).astype(np.uint8), SUPER_PIXEL_SIZE=2)
        simple = nx.Graph()   # shortest tunnel between two nodes, lengths in cells
        for u, v, data in graph.edges(data=True):
            if u != v and (not simple.has_edge(u, v) or data["weight"] / 2 < simple[u][v]["weight"]):
                simple.add_edge(u, v, weight=data["weight"] / 2, pts=data["pts"])
        route = nx.shortest_path(simple, a_, b_, weight="weight")
        nest_id = chambers[100, 100]
        nest = next(n for n, d in graph.nodes(data=True) if d.get("chamber_id") == nest_id)
        assert (nest in route) == (dig == 1), (dig, route)
        ax.imshow(np.where(grid[..., None], palette[1], palette[0]).astype(np.uint8), interpolation="nearest",
                  extent=(0, 100, 100, 0))
        for u, v in zip(route, route[1:]):
            pts = (np.asarray(simple[u][v]["pts"]) + .5) / 2
            ax.plot(pts[:, 1], pts[:, 0], color=blue, linewidth=4, solid_capstyle="round", zorder=3)
        pos = {n: (np.asarray(d["o"]) + .5) / 2 for n, d in graph.nodes(data=True)}
        for n, letter in ((a_, "A"), (b_, "B")):
            ax.scatter(pos[n][1], pos[n][0], s=260, color="white", edgecolor=blue, linewidth=2, zorder=5)
            ax.text(pos[n][1], pos[n][0], letter, ha="center", va="center", fontsize=11, fontweight="bold",
                    color=blue, zorder=6)
        ax.text(50, 41, "nest", ha="center", va="center", fontsize=10.5, fontweight="bold", color=ink, zorder=4,
                bbox=dict(boxstyle="round,pad=.2", facecolor="white", edgecolor="none", alpha=.85))
        ax.annotate("", (50, 47), (50, 43), arrowprops=dict(arrowstyle="-|>", color=ink, linewidth=1.2), zorder=4)
        ax.set_xlim(50 - half, 50 + half)
        ax.set_ylim(50 + half, 50 - half)
        ax.set_title(titles[dig], fontsize=12, fontweight="bold", pad=6)
        ax.set_axis_off()
    runs = [r for r in read(runs_file) if int(r["dig_time"]) in (1, 3, 10, 30, 100, 300, 1000)]
    digs = sorted({int(r["dig_time"]) for r in runs})
    ax = fig.add_subplot(cols[0, 2])
    med = median_line(ax, digs, [[float(r["max_betweenness_centrality"]) for r in runs if int(r["dig_time"]) == d]
                                 for d in digs], blue)
    dig_axis(ax, "")
    ax.set_title("All 100 runs: maximum\nbetweenness, normalised", fontsize=12, fontweight="bold", pad=6)
    ax.tick_params(labelsize=11)
    end_labels(ax, digs, med, "{:.2f}".format, below=True)   # a plain 0-1 value, as networkx gives it
    ax.set_ylim(.3, .85)
    ax.set_xlabel("Dig time (steps per cell)", fontsize=11.5)
    fig.savefig(path, dpi=dpi)
    plt.close(fig)


def routes_simple(path):
    """Backup: the busiest node's share of shortest routes (Ondrej's max_betweenness_centrality) against dig time,
    N = 9, paper's values, median and middle half of 100 seeds."""
    from new_metrics_check import runs_file
    blue = "#1A5BB0"
    runs = [r for r in read(runs_file) if int(r["dig_time"]) in (1, 3, 10, 30, 100, 300, 1000)]
    digs = sorted({int(r["dig_time"]) for r in runs})
    fig, ax = plt.subplots(figsize=(6.6, 3.3))
    med = median_line(ax, digs, [[float(r["max_betweenness_centrality"]) for r in runs if int(r["dig_time"]) == d]
                                 for d in digs], blue)
    dig_axis(ax, "")
    ax.set_title("")
    ax.tick_params(labelsize=11)
    end_labels(ax, digs, med, "{:.0%}".format, below=True)
    ax.set_ylim(.3, .85)
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.set_ylabel("Routes through the busiest node")
    ax.set_xlabel("Dig time (steps per cell)")
    fig.tight_layout()
    fig.savefig(path, dpi=dpi)
    plt.close(fig)


def neighbours(path):
    """Share of nodes by how many tunnels meet there (degree_k_frac), fast vs slow digging, N = 9, paper's values.
    Bar = median of 100 seeds, line = middle half. 5 and more go in one bar (chambers)."""
    from matplotlib.patches import Patch
    runs = [r for r in read(here.parent / "Results" / "runs" / "sensitivity_graph_runs.csv")
            if int(r["grid_size"]) == 100 and int(r["n_ants"]) == 9 and float(r["p_pass"]) == baseline["p_pass"]
            and r["turn_weights"] == weights_text(baseline["turn_weights"])
            and int(r["deposit_dist"]) == baseline["deposit_dist"]]
    bins = [(1,), (2,), (3,), (4,), tuple(range(5, 51))]
    ticks = ["1\ndead end", "2\nchamber", "3\nside branch", "4\ncrossing\nor chamber", "5 or more\nchamber"]

    def share(r, ks):   # calculate_network_metrics leaves out the degrees a run doesn't have
        return sum(float(r.get(f"degree_{k}_frac") or 0) for k in ks)

    fig, ax = plt.subplots(figsize=(5.8, 3.6))
    colors = {1: "#D9822B", 1000: "#1A5BB0"}
    for j, dig in enumerate(dig_times):
        values = [[share(r, ks) for r in runs if int(r["dig_time"]) == dig] for ks in bins]
        q25, med, q75 = (np.array([np.percentile(v, q) for v in values]) for q in (25, 50, 75))
        x = np.arange(len(bins)) + (j - .5) * .4
        ax.bar(x, med, .38, color=colors[dig])
        ax.vlines(x, q25, q75, color=ink_soft, linewidth=1.2)
        for xi, m, top in zip(x, med, q75):
            ax.annotate(f"{m:.0%}", (xi, max(m, top)), textcoords="offset points", xytext=(0, 3), ha="center",
                        fontsize=10.5, fontweight="bold", color=ink)
    style(ax)
    ax.set_xticks(range(len(bins)), ticks, fontsize=10.5, color=ink)
    ax.yaxis.set_major_formatter(PercentFormatter(1, 0))
    ax.set_ylabel("Share of nodes")
    ax.set_xlabel("Tunnels meeting at the node", labelpad=8)
    ax.set_ylim(0, .62)
    handles = [Patch(color=colors[1], label="Fast digging (dig time 1)"),
               Patch(color=colors[1000], label="Slow digging (dig time 1000)")]
    fig.legend(handles=handles, loc="upper center", ncol=2, frameon=False, fontsize=11, labelcolor=ink,
               bbox_to_anchor=(.5, 1.0))
    fig.tight_layout(rect=(0, 0, 1, .92))
    fig.savefig(path, dpi=dpi)
    plt.close(fig)


def valency_counts():
    """Valency of every node but the nest in the 100 runs per dig time (N = 9, 100 x 100, paper's values), from the
    saved final grids through graph_pipeline.get_graph. The nest = every node in the chamber at the centre."""
    sys.path.insert(0, str(here.parent))   # graph_pipeline.py is next to this file here (repo root on GitLab)
    warnings.filterwarnings("ignore", message="Parameter `min_size` is deprecated")
    warnings.filterwarnings("ignore", message="Only one label was provided")
    from graph_pipeline import get_graph
    tw = weights_text(baseline["turn_weights"])
    found = {}
    for dig in dig_times:
        rows = [r for r in read(folder / "sensitivity_summary.csv")
                if int(r["grid_size"]) == 100 and int(r["n_ants"]) == 9 and int(r["dig_time"]) == dig
                and float(r["p_pass"]) == baseline["p_pass"] and float(r["p_dig_blocked"]) == 0
                and r["turn_weights"] == tw and int(r["deposit_dist"]) == baseline["deposit_dist"]]
        counts, tops = [], []
        for r in rows:
            graph, _, chambers = get_graph((~load_grid(folder, r)).astype(np.uint8), SUPER_PIXEL_SIZE=2)
            nest_id = chambers[100, 100]
            vals = [graph.degree(n) for n, d in graph.nodes(data=True) if not (nest_id and d.get("chamber_id") == nest_id)]
            counts.append(np.bincount(vals, minlength=60)[:60])
            tops.append(max(vals))
        found[dig] = np.array(counts), np.array(tops)   # one row of valency counts per run
    return found


def valency_distribution(path):
    """Distribution of the valency (tunnels meeting at a node, graph_pipeline's degree), fast vs slow digging,
    N = 9, 100 x 100, paper's values, the nest left out. Each run's share of its nodes with each valency: one line
    per digging speed through the mean of the 100 runs, error bar = one standard deviation between runs (cut at 0).
    Every valency up to the highest found. Right panel: the maximum valency, the tunnels at the busiest node of a
    run (nest left out); each run counted once, the number of the 100 runs with each maximum. It shows the rare high
    valencies, which are too small to see on the left."""
    found = valency_counts()
    top = max(tops.max() for _, tops in found.values())
    ks = np.arange(1, top + 1)
    fig, (ax, most) = plt.subplots(1, 2, figsize=(11.4, 3.7), gridspec_kw=dict(width_ratios=(2.1, 1)))
    mk = np.arange(min(tops.min() for _, tops in found.values()), top + 1)
    lo, hi = .3, top + .5
    for j, dig in enumerate(dig_times):
        counts, tops = found[dig]
        share = counts[:, 1:top + 1] / counts.sum(1, keepdims=True)
        mean, sd = share.mean(0), share.std(0)
        print(f"valency, dig {dig}: {len(counts)} runs, {int(counts.sum())} nodes, mean (sd) per run: "
              + " ".join(f"{k}: {100 * m:.2f}% ({100 * d:.2f})" for k, m, d in zip(ks, mean, sd))
              + f"; per-run maximum: median {np.median(tops):g}, middle half {np.percentile(tops, 25):g}-"
                f"{np.percentile(tops, 75):g}, highest {tops.max()}, runs with 6 or more {np.mean(tops >= 6):.0%}")
        most.plot(mk, [np.sum(tops == k) for k in mk], color=dig_colors[dig], linewidth=2.2, marker="o",
                  markersize=5.5)
        x = ks + (j - .5) * .12   # fast a little left, slow a little right, so the error bars don't hide each other
        ax.errorbar(x, mean, yerr=(np.minimum(sd, mean), sd), color=dig_colors[dig], linewidth=2.2, marker="o",
                    markersize=5.5, elinewidth=1.2, capsize=3)
        for k in (1, 3):   # the two shares in the bullets, beside their points, clear of the lines
            left = j == 0 or k == 1
            ax.annotate(f"{mean[k - 1]:.0%}", (x[k - 1], mean[k - 1]), textcoords="offset points",
                        xytext=(-8 if left else 8, 2), ha="right" if left else "left", va="bottom",
                        fontsize=10.5, fontweight="bold", color=ink)
    style(ax)
    style(most)
    names = {1: "1\ndead\nend", 3: "3\njunction"}   # what most nodes with that degree are; 2 is no kind of its own
    ax.set_xticks(ks, [names.get(k, str(k)) for k in ks], fontsize=10.5, color=ink)
    ax.yaxis.set_major_formatter(PercentFormatter(1, 0))
    ax.set_ylim(0, .7)
    ax.set_xlim(lo, hi)
    ax.set_ylabel("% of nodes")
    ax.set_xlabel("Degree: edges (tunnels) meeting at the node")
    ax.set_title("Degree of every node, mean of 100 runs", fontsize=13)
    most.set_xticks(mk, [str(k) for k in mk], fontsize=10.5, color=ink)
    most.set_ylim(0, 55)
    most.set_ylabel("Number of runs")
    most.set_xlabel("Tunnels at the run's busiest node")
    most.set_title("Maximum degree, 100 runs each", fontsize=13)
    handles = [Line2D([], [], color=dig_colors[d], linewidth=2.2, marker="o", markersize=5.5, label=t)
               for d, t in ((1, "Fast digging (dig time 1)"), (1000, "Slow digging (dig time 1000)"))]
    fig.legend(handles=handles, loc="upper center", ncol=2, frameon=False, fontsize=11.5, labelcolor=ink,
               bbox_to_anchor=(.5, 1.0))
    fig.tight_layout(rect=(0, 0, 1, .9))
    fig.savefig(path, dpi=dpi)
    plt.close(fig)


def routes(path):
    """Ondrej's betweenness and degree assortativity (scan_analyze.py): slide 9's two typical runs with each node's
    dot area = its share of shortest routes, and both measures against dig time (N = 9, paper's values, 100 seeds)."""
    from new_metrics_check import load, runs_file
    sa = load()
    fig = plt.figure(figsize=(6.0, 6.1))
    rows = fig.add_gridspec(2, 2, height_ratios=(1.45, 1), hspace=.5, wspace=.34, left=.11, right=.97, top=.95,
                            bottom=.1)
    for k, dig in enumerate(dig_times):
        ax = fig.add_subplot(rows[0, k])
        grid, cells, seed = typical_grid(dig, .9)
        graph, _, chambers = sa.get_graph((~grid).astype(np.uint8), SUPER_PIXEL_SIZE=2)
        # His simple graph, for the per-node values behind max_betweenness_centrality
        simple = nx.Graph()
        simple.add_nodes_from(graph.nodes())
        for u, v, data in graph.edges(data=True):
            if u != v and (not simple.has_edge(u, v) or data["weight"] / 2 < simple[u][v]["weight"]):
                simple.add_edge(u, v, weight=data["weight"] / 2)
        between = nx.betweenness_centrality(simple, weight="weight", normalized=True)
        assert np.isclose(max(between.values()),
                          sa.calculate_network_metrics(graph, SUPER_PIXEL_SIZE=2)["max_betweenness_centrality"])
        nest_id = chambers[100, 100]
        nest = next(n for n, d in graph.nodes(data=True) if d.get("chamber_id") == nest_id)
        faded = np.where(grid[..., None], np.array([.86, .84, .80]), np.array([.96, .95, .93]))
        ax.imshow(faded, interpolation="nearest", extent=(0, 100, 100, 0))
        for u, v, data in graph.edges(data=True):
            pts = (np.asarray(data["pts"]) + .5) / 2   # 2 x 2 super pixels back to cells
            ax.plot(pts[:, 1], pts[:, 0], color="#2A78D6", linewidth=1)
        for node, data in graph.nodes(data=True):
            color = "#1B2430" if data.get("chamber_id", 0) else ("#8C8C8C" if graph.degree(node) == 1 else "#104281")
            y, x = (np.asarray(data["o"]) + .5) / 2
            ax.scatter(x, y, s=5 + 260 * between[node], color=color, edgecolor="white", linewidth=.6, zorder=3)
        ax.set_title(f"{'Fast' if dig == 1 else 'Slow'} digging (dig time {dig})", fontsize=13, fontweight="bold",
                     pad=4)   # one typical run, so its own numbers stay off (the curves carry them)
        ax.set_axis_off()
        print(f"routes: dig {dig}, {cells} cells, nest betweenness {between[nest]:.2f}, "
              f"busiest is nest {max(between, key=between.get) == nest}, nest tunnels "
              f"{[graph.degree(v) for _, v in graph.edges(nest) if v != nest]}")
    handles = [Line2D([], [], color=c, marker="o", linestyle="", markersize=6, label=t)
               for c, t in (("#8C8C8C", "Dead end"), ("#104281", "Junction"), ("#1B2430", "Chamber"))]
    below = ax.get_position().y0
    fig.legend(handles=handles, loc="center", ncol=3, frameon=False, fontsize=11.5, labelcolor=ink,
               bbox_to_anchor=(.54, below - .03), handletextpad=.2, columnspacing=1.2)
    fig.text(.54, below - .075, "Bigger dot: more routes pass through it", ha="center", va="center", fontsize=11.5,
             color=ink)
    runs = [r for r in read(runs_file) if int(r["dig_time"]) in (1, 3, 10, 30, 100, 300, 1000)]
    digs = sorted({int(r["dig_time"]) for r in runs})
    shown = [("Busiest node's share of routes", "max_betweenness_centrality", "{:.0%}"),
             ("Degree correlation", "degree_assortativity", "{:+.2f}")]
    for k, (title, key, fmt) in enumerate(shown):
        ax = fig.add_subplot(rows[1, k])
        med = median_line(ax, digs, [[float(r[key]) for r in runs if int(r["dig_time"]) == d] for d in digs],
                          "#1A5BB0")
        dig_axis(ax, title)
        ax.set_title(title, fontsize=13.5, pad=6)
        ax.tick_params(labelsize=11.5)
        end_labels(ax, digs, med, fmt.format, below=k == 0)
        if k == 0:
            ax.set_ylim(.3, .85)
            ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
        else:
            ax.set_ylim(-.45, .25)
            ax.axhline(0, color=ink_soft, linewidth=.9)
            ax.text(1.2, .2, "hubs link to hubs", fontsize=10.5, color=ink_soft, va="center")
            ax.text(1.2, -.4, "hubs link to dead ends", fontsize=10.5, color=ink_soft, va="center")
    fig.text(.54, .015, "Dig time (steps per cell)", ha="center", fontsize=12.5)   # once for both panels
    fig.savefig(path, dpi=dpi)
    plt.close(fig)


def tuning(path, shown=(("num_cycles_faces", "Loops", 25, "{:g}"),)):
    """His metrics (a row each, loops by default) against P, turning and D, slow digging, N = 9, one line each.
    The five swept values sit evenly spaced, the paper's value is marked under its tick, both ends are labelled."""
    from matplotlib.patches import Patch
    rows = read(here / "sweep_figures" / "network" / "sensitivity_graph.csv")
    meaning = dict(p_pass="chance to pass when two meet", turn_weights="moves that go straight",
                   deposit_dist="steps carrying soil")
    ticks = dict(p_pass=["0.5", "0.8", "0.9", "0.95", "1"], turn_weights=straight,
                 deposit_dist=[str(d) for d in sweeps["deposit_dist"]])
    x = np.arange(5)
    fig, axes = plt.subplots(len(shown), 3, figsize=(width_in, 3.4 if len(shown) == 1 else 2.3 * len(shown)),
                             sharey="row", squeeze=False)
    for r, (metric, label, top, fmt) in enumerate(shown):
        last = r == len(shown) - 1
        for ax, (name, title, _, _) in zip(axes[r], columns):
            y = [median_at(rows, metric, 1000, 9, name, v) for v in sweeps[name]]
            q25, q75 = ([median_at(rows, metric, 1000, 9, name, v, col) for v in sweeps[name]]
                        for col in ("q25", "q75"))
            ax.fill_between(x, q25, q75, color="#1A5BB0", alpha=.15, linewidth=0)   # middle half of the seeds
            top = max(top, 1.15 * max(q75 + y))   # room for the numbers
            ax.plot(x, y, color="#1A5BB0", linewidth=2.5, marker="o", markersize=7, markeredgecolor=paper_bg,
                    markeredgewidth=1.2)
            end_labels(ax, x, y, fmt.format)   # the numbers at both ends
            paper = [same(name, weights_text(v) if name == "turn_weights" else str(v), baseline[name])
                     for v in sweeps[name]].index(True)
            ax.set_xticks(x, [t + "\npaper" * (k == paper) for k, t in enumerate(ticks[name])] if last else [])
            if last:
                ax.get_xticklabels()[paper].set_fontweight("bold")
                ax.set_xlabel(meaning[name], fontsize=11, color=ink_soft)
            ax.set_xlim(-.4, 4.4)
            if r == 0:
                ax.set_title(title.replace("Turn weights: share going straight", "Share going straight"),
                             fontsize=13, pad=8)
            style(ax)
            ax.tick_params(labelsize=11)
        axes[r, 0].set_ylabel(label, fontsize=12)
        axes[r, 0].set_ylim(0, top)
        axes[r, 0].yaxis.set_major_locator(MaxNLocator(nbins=5, integer=top > 2))
    handles = [Line2D([], [], color="#1A5BB0", linewidth=2.5, marker="o", markersize=7, label="median of 100 seeds"),
               Patch(color="#1A5BB0", alpha=.15, linewidth=0, label="middle half of the seeds")]
    fig.legend(handles=handles, loc="upper center", ncol=2, frameon=False, fontsize=11.5, labelcolor=ink,
               bbox_to_anchor=(.5, 1.0))
    fig.tight_layout(rect=(0, 0, 1, 1 - .45 / fig.get_figheight()))
    fig.savefig(path, dpi=dpi)
    plt.close(fig)


def arena(path):
    """Cells dug (log-log, with d), mean segment length and meshedness against reach, N = 9, paper's values."""
    rows = read(here / "sweep_figures" / "dig_time" / "graph_scaling_summary.csv")
    fig, (left, right, mesh) = plt.subplots(1, 3, figsize=(width_in, 3.0), gridspec_kw=dict(width_ratios=[1.15, 1, 1]))
    for dig in (1000, 1):
        cells = sorted((float(r["reach"]), float(r["median"]), float(r["q25"]), float(r["q75"])) for r in rows
                       if int(r["n_ants"]) == 9 and int(r["dig_time"]) == dig and r["metric"] == "cells")
        r_values, c, c25, c75 = (np.array(v) for v in zip(*cells))
        left.fill_between(r_values, c25, c75, color=dig_colors[dig], alpha=.15, linewidth=0)
        slope, intercept = np.polyfit(np.log(r_values), np.log(c), 1)
        left.plot(r_values, np.exp(intercept) * r_values ** slope, color=dig_colors[dig], linewidth=2)
        left.plot(r_values, c, "o", color=dig_colors[dig], markersize=6, markeredgecolor=paper_bg,
                  markeredgewidth=1.2)
        left.text(r_values[-1] * 1.05, c[-1], f"{slope:.2f}", va="center", fontsize=10.5, color=ink)
        seg = sorted((float(r["reach"]), float(r["median"]), float(r["q25"]), float(r["q75"])) for r in rows
                     if int(r["n_ants"]) == 9 and int(r["dig_time"]) == dig and r["metric"] == "avg_edge_length")
        reach_values, s50, s25, s75 = zip(*seg)
        right.fill_between(reach_values, s25, s75, color=dig_colors[dig], alpha=.15, linewidth=0)
        m = sorted((float(r["reach"]), float(r["median"]), float(r["q25"]), float(r["q75"])) for r in rows
                   if int(r["n_ants"]) == 9 and int(r["dig_time"]) == dig and r["metric"] == "meshedness_coefficient")
        m_reach, m50, m25, m75 = zip(*m)
        mesh.fill_between(m_reach, m25, m75, color=dig_colors[dig], alpha=.15, linewidth=0)
        mesh.plot(m_reach, m50, color=dig_colors[dig], linewidth=2.5, marker="o", markersize=6,
                  markeredgecolor=paper_bg, markeredgewidth=1.2)
        right.plot(reach_values, s50, color=dig_colors[dig], linewidth=2.5, marker="o", markersize=6,
                   markeredgecolor=paper_bg, markeredgewidth=1.2)
        end_labels(right, reach_values, s50, "{:.0f}".format, below=dig == 1000)   # slow digging: shorter
        end_labels(mesh, m_reach, m50, "{:.3f}".format, below=dig == 1)   # fast digging: less loopy
    left.set_xscale("log")
    left.set_yscale("log")
    left.set_xticks([45, 70, 100, 145], ["45", "70", "100", "145"])
    left.set_yticks([200, 500, 1000, 2000], ["200", "500", "1000", "2000"])
    left.minorticks_off()
    left.set_xlim(40, 200)
    left.set_title("Cells dug (log axes), slope = dimension", fontsize=12, pad=6)
    right.set_title("Mean segment length (cells)", fontsize=12, pad=6)
    mesh.set_title("Meshedness", fontsize=12, pad=6)
    for ax in (right, mesh):
        ax.set_xticks([45, 70, 95, 120, 145])
        ax.set_xlim(35, 155)
        headroom(ax, 1.1)
    for ax in (left, right, mesh):
        style(ax)
        ax.tick_params(labelsize=10)
    handles = [Line2D([], [], color=dig_colors[d], linewidth=2.5, marker="o", markersize=6, label=dig_names[d])
               for d in (1000, 1)]
    fig.legend(handles=handles, loc="upper center", ncol=2, frameon=False, fontsize=12, labelcolor=ink,
               bbox_to_anchor=(.5, 1.0))
    right.set_xlabel("Distance from nest to edge R (cells)", fontsize=12)   # once, under the middle panel
    fig.tight_layout(rect=(0, 0, 1, .88))
    fig.savefig(path, dpi=dpi)
    plt.close(fig)


def dig_time_curve(path):
    """Cells, loops, chambers and busy-end digs against dig time 1 to 1000, N = 9, paper's values (sweep_dig_time.py)."""
    rows = read(here / "sweep_figures" / "dig_time" / "dig_time_summary.csv")
    digs = sorted({int(r["dig_time"]) for r in rows})
    shown = [("cells", "Cells dug"), ("num_cycles_faces", "Loops"), ("num_chambers", "Chambers"),
             ("busy_share", "Digs beside a busy end")]
    fig, axes = plt.subplots(1, 4, figsize=(width_in, 2.9))
    for ax, (m, title) in zip(axes, shown):
        picked = [next(r for r in rows if int(r["n_ants"]) == 9 and int(r["dig_time"]) == d and r["metric"] == m)
                  for d in digs]
        q25, med, q75 = ([float(r[c]) for r in picked] for c in ("q25", "median", "q75"))
        ax.fill_between(digs, q25, q75, color="#1A5BB0", alpha=.15, linewidth=0)
        ax.plot(digs, med, color="#1A5BB0", linewidth=2.5, marker="o", markersize=6, markeredgecolor=paper_bg,
                markeredgewidth=1.2)
        ax.set_xscale("log")
        ax.minorticks_off()
        ax.set_xticks([1, 10, 100, 1000], ["1", "10", "100", "1000"])
        ax.set_title(title, fontsize=12, pad=6)
        ax.set_xlabel("Dig time (steps per cell)", fontsize=10)
        ax.set_ylim(bottom=0)
        if m == "busy_share":
            ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
        style(ax)
        ax.tick_params(labelsize=10)
    fig.tight_layout()
    fig.savefig(path, dpi=dpi)
    plt.close(fig)


def scaling(path):
    """Mean segment length and meshedness against reach, N = 9, paper's values (sensitivity_graph_scaling.py)."""
    rows = read(here / "sweep_figures" / "dig_time" / "graph_scaling_summary.csv")
    fig, axes = plt.subplots(1, 2, figsize=(width_in, 3.0))
    for ax, m in zip(axes, ("avg_edge_length", "meshedness_coefficient")):
        for dig in (1000, 1):
            picked = sorted((float(r["reach"]), float(r["median"])) for r in rows if int(r["n_ants"]) == 9
                            and int(r["dig_time"]) == dig and r["metric"] == m)
            ax.plot(*zip(*picked), color=dig_colors[dig], linewidth=2.5, marker="o", markersize=6,
                    markeredgecolor=paper_bg, markeredgewidth=1.2)
        ax.set_title(names[m], fontsize=12, pad=6)
        ax.set_xlabel("Distance from nest to edge R (cells)", fontsize=10)
        ax.set_xticks([45, 70, 95, 120, 145])
        ax.set_ylim(bottom=0)
        style(ax)
        ax.tick_params(labelsize=10)
    handles = [Line2D([], [], color=dig_colors[d], linewidth=2.5, marker="o", markersize=6, label=dig_names[d])
               for d in (1000, 1)]
    fig.legend(handles=handles, loc="upper center", ncol=2, frameon=False, fontsize=12, labelcolor=ink,
               bbox_to_anchor=(.5, 1.0))
    fig.tight_layout(rect=(0, 0, 1, .88))
    fig.savefig(path, dpi=dpi)
    plt.close(fig)


def dimension_map(path):
    """d of every parameter set (sensitivity_dimension.csv): a block per swept parameter, dig time 1 above 1000."""
    from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
    from matplotlib.patches import Rectangle
    rows = read(here / "sweep_figures" / "dimension_sweep" / "sensitivity_dimension.csv")
    # green below 1, purple above: blue and orange mean slow and fast digging elsewhere in the deck
    cmap = LinearSegmentedColormap.from_list("d", ["#1B7837", "#F2F2F2", "#762A83"])
    cmap.set_bad(paper_bg)
    norm = TwoSlopeNorm(1, .7, 1.3)
    blocks = [("p_pass", "Passing chance P", ["0.5", "0.8", "0.9", "0.95", "1"]),
              ("turn_weights", "Share going straight", straight),
              ("deposit_dist", "Deposit distance D", [str(d) for d in sweeps["deposit_dist"]])]
    fig, axes = plt.subplots(1, 3, figsize=(width_in, 3.7), sharey=True)
    fig.subplots_adjust(left=.17, right=.9, top=.86, bottom=.1, wspace=.06)
    cells = []   # (d, axis, row, column) of every square
    for ax, (name, title, labels) in zip(axes, blocks):
        # 3 N rows for dig time 1, a gap row, 3 N rows for dig time 1000.
        grid = np.full((7, 5), np.nan)
        for b, dig in enumerate(dig_times):
            for k, n in enumerate(n_values):
                for j, v in enumerate(sweeps[name]):
                    r = next(r for r in rows if int(r["dig_time"]) == dig and int(r["n_ants"]) == n
                             and r["parameter"] == name and same(name, r["value"], v))
                    grid[b * 4 + k, j] = float(r["d"])
        image = ax.imshow(np.ma.masked_invalid(grid), cmap=cmap, norm=norm, aspect="auto")
        cells += [(d, ax, i, j) for (i, j), d in np.ndenumerate(grid) if not np.isnan(d)]
        for (i, j), d in np.ndenumerate(grid):
            if not np.isnan(d):
                ax.text(j, i, f"{d:.2f}", ha="center", va="center", fontsize=10, color=ink)
        ax.set_xticks(range(5), labels, fontsize=10)
        paper = [same(name, weights_text(v) if name == "turn_weights" else str(v), baseline[name])
                 for v in sweeps[name]].index(True)
        ax.get_xticklabels()[paper].set_fontweight("bold")   # the paper's value
        ax.set_title(title, fontsize=12, pad=8)
        ax.set_xticks(np.arange(-.5, 5), minor=True)
        ax.set_yticks(np.arange(-.5, 7), minor=True)
        ax.grid(which="minor", color=paper_bg, linewidth=3)
        ax.tick_params(which="both", length=0)
        for side in ax.spines.values():
            side.set_visible(False)
    for d, ax, i, j in (min(cells, key=lambda c: c[0]), max(cells, key=lambda c: c[0])):
        ax.add_patch(Rectangle((j - .45, i - .45), .9, .9, fill=False, edgecolor=ink, linewidth=2.2))
    axes[0].set_yticks([0, 1, 2, 4, 5, 6], ["N = 3", "N = 9", "N = 15"] * 2, fontsize=10)
    for b, dig in enumerate(dig_times):
        fig.text(.015, 1 - (.86 - .1) * (b * 4 + 1.5) / 7 - .14, f"Dig time\n{dig}", ha="left", va="center",
                 fontsize=11.5, color=ink, linespacing=1.2)
    cax = fig.add_axes([.925, .12, .012, .72])
    bar = fig.colorbar(image, cax=cax, ticks=[.7, .85, 1, 1.15, 1.3])
    bar.set_label("Dimension  (1 = tunnels lengthen, 2 = fill the area)", fontsize=10)
    bar.ax.tick_params(labelsize=9, length=0)
    bar.outline.set_visible(False)
    fig.savefig(path, dpi=dpi)
    plt.close(fig)


def line(size):
    """Dimension 1: one straight tunnel from the centre to the edge."""
    dug = np.zeros((size, size), bool)
    dug[size // 2, size // 2:] = True
    return dug


def circle(size):
    """Dimension 2: everything dug out up to the edge."""
    y, x = np.mgrid[:size, :size] + .5
    return (y - size / 2) ** 2 + (x - size / 2) ** 2 <= (size / 2) ** 2


def dimension_meaning(path, sizes=(100, 300), big=2.6):
    """A straight line (dimension 1) and a filled circle (dimension 2) next to our model, smallest and largest
    arena, one scale. The two shapes count every cell, our model as everywhere else (count_cells)."""
    cases = [("Dimension 1: a straight line", "one tunnel from the centre to the edge", line, np.sum),
             ("Dimension 2: a filled circle", "everything dug out to the edge", circle, np.sum),
             ("Our model: 0.95", "paper's values, slow digging, 9 termites",
              lambda size: typical_grid(1000, .9, 9, size)[0], count_cells)]
    small, gap, middle, top = big * sizes[0] / sizes[1], .22, .6, .95
    group = small + gap + big
    fig = plt.figure(figsize=(3 * group + 2 * middle, big + .3 + top))
    W, H = fig.get_figwidth(), fig.get_figheight()
    for g, (title, sub, make, count) in enumerate(cases):
        x0 = g * (group + middle)
        grids = [make(size) for size in sizes]
        cells = [int(count(x)) for x in grids]
        fig.text(x0 / W, 1 - .05 / H, title, fontsize=14, fontweight="bold", color=ink, va="top")
        fig.text(x0 / W, 1 - .35 / H, sub, fontsize=11.5, color=ink, va="top")
        fig.text(x0 / W, 1 - .6 / H, f"Arena x{sizes[1] / sizes[0]:.0f} wider, cells x{cells[1] / cells[0]:.1f} "
                 f"({cells[0]:,} to {cells[1]:,})", fontsize=11.5, color=ink_soft, va="top")
        for k, (grid, side, x) in enumerate(((grids[0], small, x0), (grids[1], big, x0 + small + gap))):
            ax = fig.add_axes([x / W, 0, side / W, side / H])
            ax.imshow(np.where(grid[..., None], palette[1], palette[0]).astype(np.uint8), interpolation="nearest")
            ax.set_axis_off()
            ax.text(0 if k == 0 else .5, 1.02, f"{sizes[k]} x {sizes[k]}{chr(10) if k == 0 else ': '}{cells[k]:,} cells",
                    transform=ax.transAxes, fontsize=11, color=ink, ha="left" if k == 0 else "center", va="bottom")
    fig.savefig(path, dpi=dpi)
    plt.close(fig)


def dimension_extremes(path, sizes=(100, 300), big=3.2):
    """Lowest and highest d of all parameter sets: the typical run in the smallest and largest arena, one cell the
    same size in every picture, so the big arena really is 3 times wider."""
    rows = read(here / "sweep_figures" / "dimension_sweep" / "sensitivity_dimension.csv")
    picked = [min(rows, key=lambda r: float(r["d"])), max(rows, key=lambda r: float(r["d"]))]
    small = big * sizes[0] / sizes[1]
    gap, middle, top, label = .3, 1.0, .95, .32   # inches
    group = small + gap + big
    fig = plt.figure(figsize=(2 * group + middle, big + label + top))
    W, H = fig.get_figwidth(), fig.get_figheight()
    for g, (r, name) in enumerate(zip(picked, ("Lowest", "Highest"))):
        n, dig, parameter, value = int(r["n_ants"]), int(r["dig_time"]), r["parameter"], r["value"]
        settings = dict(p_pass=.9, turn_weights=None, deposit_dist=None)
        settings[parameter] = float(value) if parameter == "p_pass" else int(value) if parameter == "deposit_dist" else value
        if parameter == "p_pass":
            what = f"passing chance {value}"
        elif parameter == "turn_weights":
            what = f"{straight[[same(parameter, value, w) for w in sweeps[parameter]].index(True)]} of moves straight"
        else:
            what = f"soil dropped after {value} steps"
        x0 = g * (group + middle)
        fig.text(x0 / W, 1 - .05 / H, f"{name} dimension: {float(r['d']):.2f}", fontsize=15, fontweight="bold",
                 color=ink, va="top")
        fig.text(x0 / W, 1 - .36 / H, f"{n} termites, {what}, {'fast' if dig == 1 else 'slow'} digging", fontsize=12,
                 color=ink, va="top")
        counts = []
        for size, side, x in ((sizes[0], small, x0), (sizes[1], big, x0 + small + gap)):
            grid, cells, seed = typical_grid(dig, settings["p_pass"], n, size, settings["turn_weights"],
                                             settings["deposit_dist"])
            ax = fig.add_axes([x / W, 0, side / W, side / H])
            ax.imshow(np.where(grid[..., None], palette[1], palette[0]).astype(np.uint8), interpolation="nearest")
            ax.set_axis_off()
            first = size == sizes[0]   # the small one is narrow: two lines
            ax.text(0 if first else .5, 1.02, f"{size} x {size}{chr(10) if first else ': '}{cells} cells",
                    transform=ax.transAxes, fontsize=11.5, color=ink, ha="left" if first else "center", va="bottom")
            counts.append(cells)
        fig.text(x0 / W, 1 - .62 / H, f"Arena x{sizes[1] / sizes[0]:.0f} wider, cells x{counts[1] / counts[0]:.1f} "
                 f"({counts[0]:,} to {counts[1]:,})", fontsize=12, color=ink_soft, va="top")
    fig.savefig(path, dpi=dpi)
    plt.close(fig)


def dimension_fit(rows, path):
    """Cells dug against reach on log axes for the paper's values, slow digging, with the fitted d."""
    fig, ax = plt.subplots(figsize=(5.4, 3.1))
    r_values = np.array([reach[g] for g in grids])
    for k, n in enumerate(n_values):
        row = next(r for r in rows if int(r["dig_time"]) == 1000 and int(r["n_ants"]) == n
                   and r["parameter"] == "p_pass" and float(r["value"]) == .9)
        cells = np.array([float(row[f"cells_{g}"]) for g in grids])
        slope, intercept = np.polyfit(np.log(r_values), np.log(cells), 1)
        ax.plot(r_values, np.exp(intercept) * r_values ** slope, color=shades[k], linewidth=2)
        ax.plot(r_values, cells, "o", color=shades[k], markersize=6, markeredgecolor=paper_bg, markeredgewidth=1.2)
        ax.text(r_values[-1] * 1.05, cells[-1], f"N = {n}: d = {slope:.2f}", va="center", fontsize=10.5, color=ink)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xticks([45, 70, 100, 145], ["45", "70", "100", "145"])
    ax.set_yticks([200, 500, 1000, 2000], ["200", "500", "1000", "2000"])
    ax.minorticks_off()
    ax.set_xlim(40, 270)
    ax.set_xlabel("Distance from nest to edge R (cells)", fontsize=11)
    ax.set_ylabel("Cells dug (median)", fontsize=11)
    style(ax)
    fig.tight_layout()
    fig.savefig(path, dpi=dpi)
    plt.close(fig)


def typical_grid(dig, p_pass, n=9, size=100, turn_weights=None, deposit_dist=None):
    """The run (others at the paper's values) whose dug cells are closest to the median of its 100 seeds."""
    turn_weights = turn_weights or weights_text(baseline["turn_weights"])
    deposit_dist = deposit_dist or baseline["deposit_dist"]
    rows = [r for r in read(folder / "sensitivity_summary.csv")
            if int(r["grid_size"]) == size and int(r["n_ants"]) == n and int(r["dig_time"]) == dig
            and float(r["p_pass"]) == p_pass and float(r["p_dig_blocked"]) == 0
            and r["turn_weights"] == turn_weights and int(r["deposit_dist"]) == deposit_dist]
    grids_ = [load_grid(folder, r) for r in rows]
    cells = np.array([count_cells(g) for g in grids_])
    pick = int(np.argmin(np.abs(cells - np.median(cells))))
    return grids_[pick], int(cells[pick]), rows[pick]["seed"]


def save_tunnels():
    """Final tunnels of a typical run, soil and tunnel colours as in main.py, 4 pixels per cell."""
    found = {}
    for dig in dig_times:
        for p in (.9, 1.):
            grid, cells, seed = typical_grid(dig, p)
            pixels = np.where(grid[..., None], palette[1], palette[0]).astype(np.uint8)
            Image.fromarray(pixels).resize((400, 400), Image.NEAREST).save(out / f"tunnels_dig{dig}_P{p:g}.png")
            found[(dig, p)] = (cells, seed)
    return found


def network_example(path):
    """A typical slow-digging run next to the graph Ondrej's get_graph makes of it."""
    sys.path.insert(0, str(here.parent))   # graph_pipeline.py is next to this file here (repo root on GitLab)
    warnings.filterwarnings("ignore", message="Parameter `min_size` is deprecated")
    warnings.filterwarnings("ignore", message="Only one label was provided")
    from graph_pipeline import get_graph
    grid, cells, seed = typical_grid(1000, .9)
    graph = get_graph((~grid).astype(np.uint8), SUPER_PIXEL_SIZE=2)[0]
    soil, tunnel = np.array(palette[0]) / 255, np.array(palette[1]) / 255
    fig, (left, right) = plt.subplots(1, 2, figsize=(5.6, 3.05))
    left.imshow(np.where(grid[..., None], tunnel, soil), interpolation="nearest", extent=(0, 100, 100, 0))
    faded = np.where(grid[..., None], np.array([.86, .84, .80]), np.array([.96, .95, .93]))
    right.imshow(faded, interpolation="nearest", extent=(0, 100, 100, 0))
    for u, v, data in graph.edges(data=True):
        pts = (np.asarray(data["pts"]) + .5) / 2   # 2 x 2 super pixels back to cells
        right.plot(pts[:, 1], pts[:, 0], color="#2A78D6", linewidth=1.1)
    kinds = {"end": ([], "#8C8C8C", 14), "junction": ([], "#104281", 14), "chamber": ([], "#1B2430", 46)}
    for node, data in graph.nodes(data=True):
        kind = "chamber" if data.get("chamber_id", 0) else ("end" if graph.degree(node) == 1 else "junction")
        kinds[kind][0].append((np.asarray(data["o"]) + .5) / 2)
    for kind, (spots, color, size) in kinds.items():
        spots = np.array(spots)
        right.scatter(spots[:, 1], spots[:, 0], s=size, color=color, edgecolor="white", linewidth=.6, zorder=3)
    for ax, title in ((left, "Tunnels"), (right, "Network found by graph_pipeline.py")):
        ax.set_title(title, fontsize=10, pad=4)
        ax.set_axis_off()
    handles = [Line2D([], [], color="#2A78D6", linewidth=1.5, label="Edge (tunnel)"),
               Line2D([], [], color="#8C8C8C", marker="o", linestyle="", markersize=5, label="Dead end"),
               Line2D([], [], color="#104281", marker="o", linestyle="", markersize=5, label="Junction"),
               Line2D([], [], color="#1B2430", marker="o", linestyle="", markersize=8, label="Chamber")]
    fig.legend(handles=handles, loc="lower center", ncol=4, frameon=False, fontsize=8.5, labelcolor=ink)
    fig.tight_layout(rect=(0, .07, 1, 1))
    fig.savefig(path, dpi=dpi)
    plt.close(fig)
    return cells, seed


def save_dimension(rows, path):
    """Left: cells against reach for the paper's values with the fitted line. Right: d of every parameter set."""
    fig, (left, right) = plt.subplots(1, 2, figsize=(width_in, 3.6), gridspec_kw=dict(width_ratios=[1, 1.25]))
    r_values = np.array([reach[g] for g in grids])
    for k, n in enumerate(n_values):
        row = next(r for r in rows if int(r["dig_time"]) == 1000 and int(r["n_ants"]) == n
                   and r["parameter"] == "p_pass" and float(r["value"]) == .9)
        cells = np.array([float(row[f"cells_{g}"]) for g in grids])
        slope, intercept = np.polyfit(np.log(r_values), np.log(cells), 1)
        left.plot(r_values, np.exp(intercept) * r_values ** slope, color=shades[k], linewidth=2)
        left.plot(r_values, cells, "o", color=shades[k], markersize=6, markeredgecolor=paper_bg, markeredgewidth=1.2)
        left.text(r_values[-1] * 1.04, cells[-1], f"d = {slope:.2f}", va="center", fontsize=11, color=ink)
    left.set_xscale("log")
    left.set_yscale("log")
    left.set_xticks([45, 70, 100, 145], ["45", "70", "100", "145"])
    left.set_yticks([200, 500, 1000, 2000], ["200", "500", "1000", "2000"])
    left.minorticks_off()
    left.set_xlim(40, 200)
    left.set_xlabel("Distance from nest to edge R (cells)", fontsize=12)
    left.set_ylabel("Cells dug (median)", fontsize=12)
    left.set_title("Dig time 1000, paper values", pad=8)
    style(left)
    # Every parameter set once: the paper's values show up under each parameter, keep them once.
    for row_y, dig in enumerate(dig_times):
        for k, n in enumerate(n_values):
            sets = [r for r in rows if int(r["dig_time"]) == dig and int(r["n_ants"]) == n
                    and (not same(r["parameter"], r["value"], baseline[r["parameter"]])
                         or r["parameter"] == "p_pass")]
            sets.sort(key=lambda r: float(r["d"]))
            for j, r in enumerate(sets):
                y = row_y + (k - 1) * .25 + (j - len(sets) / 2) * .012
                right.plot([float(r["d_low"]), float(r["d_high"])], [y, y], color=shades[k], linewidth=1, alpha=.7)
                right.plot(float(r["d"]), y, "o", color=shades[k], markersize=4.5)
    for x, text in ((1, "1 = a line"), (2, "2 = fills the area")):
        right.axvline(x, color=ink_soft, linewidth=1, linestyle="-" if x == 1 else "--", zorder=0)
        right.text(x, -.62, f" {text}", fontsize=10, color=ink_soft, va="bottom")
    right.set_xlim(.6, 2.3)
    right.set_ylim(1.5, -.75)
    right.set_yticks([0, 1], ["Dig time 1", "Dig time 1000"])
    right.set_xlabel("Dimension d (dot) and its 95% range", fontsize=12)
    right.set_title("All 78 parameter sets", pad=8)
    style(right)
    right.grid(False)
    legend(fig)
    fig.tight_layout(rect=(0, 0, 1, .9))
    fig.savefig(path, dpi=dpi)
    plt.close(fig)


def main():
    out.mkdir(parents=True, exist_ok=True)
    graph = read(here / "sweep_figures" / "network" / "sensitivity_graph.csv")
    sources = {m: graph for m in names}
    sources["cells"] = read(here.parent / "Results" / "runs" / "sensitivity_volume.csv")
    panels(sources, ["cells"], out / "cells.png")
    panels(sources, ["num_cycles_faces"], out / "loops.png")
    # One figure per finding.
    for name, metrics in (("meshedness", ["meshedness_coefficient"]), ("chambers", ["num_chambers"]),
                          ("chamber_area", ["total_chamber_area"]), ("chamber_size", ["avg_chamber_area"]),
                          ("size", ["num_nodes", "num_edges"]), ("segments", ["avg_edge_length"]),
                          ("degrees", ["degree_1_frac", "degree_3_frac"])):
        panels(sources, metrics, out / f"{name}.png")
    dig_time_curve(out / "dig_time.png")
    scaling(out / "scaling.png")
    # The storyline: dose-response, knockout, network fast vs slow, tuning, arena size.
    mechanism_strip(out / "mechanism.png")
    dimension_map(out / "dimension_map.png")
    dimension_extremes(out / "dimension_extremes.png")
    dimension_meaning(out / "dimension_meaning.png")
    dose_response(out / "dose_response.png")
    knockout(out / "knockout.png")
    network_pair(out / "network_pair.png")
    valency_examples(out / "valency_examples.png")   # backup slides, redone 2026-11-29
    valency_distribution(out / "valency.png")   # needs Results/runs/max_valency_runs.csv (max_valency.py)
    route_example(out / "route_example.png")
    arena_pictures(out / "arena_pictures.png")
    arena_meshedness(out / "arena_meshedness.png")
    tuning(out / "tuning.png", (("num_cycles_faces", "Loops", 25, "{:g}"),
                                ("meshedness_coefficient", "Meshedness", .2, "{:.2f}")))
    tuning(out / "chamber_tuning.png", (("avg_chamber_area", "Mean chamber area (cells)", 14, "{:.1f}"),))
    arena(out / "arena.png")
    for dig in dig_times:   # big single pictures for fast vs slow
        grid, cells, seed = typical_grid(dig, .9)
        pixels = np.where(grid[..., None], palette[1], palette[0]).astype(np.uint8)
        Image.fromarray(pixels).resize((600, 600), Image.NEAREST).save(out / f"tunnels_big_dig{dig}.png")
    metrics, folds = effect_map(sources, out / "effects.png")
    for m, row in zip(metrics, folds):
        print(f"{m:24s}" + "  ".join(f"{f:5.2f}" for f in row))
    cells, seed = network_example(out / "network_example.png")
    print(f"network example: dig 1000, P 0.9, N 9, seed {seed}, {cells} cells")
    dimension = read(here / "sweep_figures" / "dimension_sweep" / "sensitivity_dimension.csv")
    dimension_fit(dimension, out / "dimension_fit.png")
    for dig in dig_times:
        d = [float(r["d"]) for r in dimension if int(r["dig_time"]) == dig]
        print(f"dig {dig}: d from {min(d):.2f} to {max(d):.2f}")
    for (dig, p), (cells, seed) in save_tunnels().items():
        print(f"tunnels dig {dig}, P {p:g}: seed {seed}, {cells} cells")
    print(f"Saved {out.relative_to(here)}/")


if __name__ == "__main__":
    main()
