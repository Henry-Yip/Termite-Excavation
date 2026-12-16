"""Charts for the results part of the merged talk, all in one look:
what is measured on the y axis, what is varied on the x axis with its symbol (dig time T, grid size G,
passing chance P, deposit distance D), no panel titles that repeat an axis, a legend only for two lines.
Line = mean, band = one standard deviation either side, over the runs (seeds). The midpoint chart is a fit
(point = fitted midpoint, line = 90% bootstrap range). Output: sweep_figures/slides/talk_*.png.
The deck itself is built by presentation_builder/."""
import sys
import warnings

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, Ellipse, Rectangle
from matplotlib.ticker import MaxNLocator, PercentFormatter
from PIL import Image

from main import palette
from slide_figures import (baseline, dig_colors, dig_times, here, ink, out, paper_bg, straight, style, sweeps,
                           typical_grid, valency_counts, weights_text)

# tick colour and title size as the midpoint chart was first drawn with
plt.rcParams.update({"xtick.color": "#595959", "ytick.color": "#595959", "axes.titlesize": 13})

blue = dig_colors[1000]
T, G = "Dig time T (steps per cell)", "Grid size G (cells)"
params = dict(p_pass="Passing chance P", turn_weights="Share of moves going straight",
              deposit_dist="Deposit distance D (steps)")
speeds = ((1, "Fast digging (T = 1)"), (1000, "Slow digging (T = 1000)"))
label_size, tick_size = 14, 12.5
runs_9 = pd.read_csv(here.parent / "Results" / "runs" / "sensitivity_graph_runs.csv")
base = dict(p_pass=baseline["p_pass"], turn_weights=weights_text(baseline["turn_weights"]),
            deposit_dist=baseline["deposit_dist"])


def fit_middles(path, key, levels, metric):
    """Midpoint of the S-curve fitted to the median of metric against log dig time, for each level of key,
    with a 90% bootstrap range over the runs (200 resamples, fixed seed)."""
    from sweep_dig_time_fine import fit
    runs_at = pd.read_csv(path)
    digs = sorted(runs_at.dig_time.unique())
    log_time = np.log10(digs)
    rng = np.random.default_rng(0)
    results = []
    for level in levels:
        runs = [runs_at[(runs_at[key] == level) & (runs_at.dig_time == d)][metric].to_numpy() for d in digs]
        mid = 10 ** fit(log_time, np.array([np.median(x) for x in runs]))[2]
        boot = [10 ** fit(log_time, np.array([np.median(rng.choice(x, len(x))) for x in runs]))[2]
                for _ in range(200)]
        low, high = np.percentile(boot, [5, 95])
        results.append((level, mid, low, high))
    return results


def look(ax):
    style(ax)
    ax.tick_params(labelsize=tick_size)
    ax.xaxis.label.set_size(label_size)
    ax.yaxis.label.set_size(label_size)


def speed_legend(where, **kw):
    handles = [Line2D([], [], color=dig_colors[d], linewidth=2.5, marker="o", markersize=6, label=t)
               for d, t in speeds]
    where.legend(handles=handles, loc="upper center", ncol=2, frameon=False, fontsize=12.5, labelcolor=ink, **kw)


def save(fig, name):
    fig.savefig(out / name, dpi=200)
    plt.close(fig)


def mean_line(ax, x, values, color, floor=0.):
    """Mean and one standard deviation either side of the per-run values, one list of runs per x.
    The band stops at floor (0 for counts and shares)."""
    mean = np.array([np.mean(v) for v in values])
    sd = np.array([np.std(v, ddof=1) for v in values])
    low = mean - sd if floor is None else np.maximum(mean - sd, floor)
    ax.fill_between(x, low, mean + sd, color=color, alpha=.15, linewidth=0)
    ax.plot(x, mean, color=color, linewidth=2.5, marker="o", markersize=6, markeredgecolor=paper_bg,
            markeredgewidth=1.2)
    return mean, mean + sd


def end_labels(ax, x, y, fmt, below=False):
    # the line's values at both ends, in bold
    for k in (0, -1):
        first = k == 0
        ax.annotate(fmt(y[k]), (x[k], y[k]), textcoords="offset points",
                    xytext=(-6 if first else 6, -17 if below else 9), ha="left" if first else "right",
                    fontsize=11.5, fontweight="bold", color=ink)


def t_axis(ax):
    ax.set_xscale("log")
    ax.minorticks_off()
    ax.set_xticks([1, 10, 100, 1000], ["1", "10", "100", "1000"])
    ax.set_xlabel(T)


def sweep_runs(param, dig=1000, n=9, size=100):
    """Runs with one parameter changed and the others at the paper's values."""
    q = runs_9[(runs_9.grid_size == size) & (runs_9.n_ants == n) & (runs_9.dig_time == dig)]
    for k, v in base.items():
        if k != param:
            q = q[q[k] == v]
    return q


def dig_curve(name, key, ylabel, fmt, percent=False):
    """One measure against dig time T, N = 9, G = 100, paper's values, 100 seeds per T."""
    runs = pd.read_csv(here.parent / "Results" / "runs" / "dig_time_runs.csv")
    runs = runs[runs.n_ants == 9]
    digs = sorted(runs.dig_time.unique())
    fig, ax = plt.subplots(figsize=(4.9, 4.4))
    mean, top = mean_line(ax, digs, [runs[runs.dig_time == d][key].to_numpy() for d in digs], blue)
    t_axis(ax)
    ax.set_ylabel(ylabel)
    ax.set_ylim(0, max(top) * 1.12)
    ax.yaxis.set_major_locator(MaxNLocator(nbins=5, integer=key == "num_chambers"))
    if percent:
        ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    end_labels(ax, digs, mean, fmt)
    look(ax)
    fig.tight_layout()
    save(fig, name)
    print(f"{name}: means at T = {digs[0]} and {digs[-1]}: {mean[0]:.3g} and {mean[-1]:.3g}")


def degree(name):
    """Degree of every node (share of the run's nodes, mean and SD of 100 runs) and each run's highest degree,
    nest left out, fast vs slow digging."""
    found = valency_counts()
    top = max(tops.max() for _, tops in found.values())
    ks = np.arange(1, top + 1)
    mk = np.arange(min(tops.min() for _, tops in found.values()), top + 1)
    fig, (ax, most) = plt.subplots(1, 2, figsize=(11.4, 3.9), gridspec_kw=dict(width_ratios=(2.1, 1)))
    for j, dig in enumerate(dig_times):
        counts, tops = found[dig]
        share = counts[:, 1:top + 1] / counts.sum(1, keepdims=True)
        mean, sd = share.mean(0), share.std(0)
        x = ks + (j - .5) * .12   # fast a little left, slow a little right, so the error bars stay apart
        ax.errorbar(x, mean, yerr=(np.minimum(sd, mean), sd), color=dig_colors[dig], linewidth=2.2, marker="o",
                    markersize=5.5, elinewidth=1.2, capsize=3)
        for k in (1, 3):
            left = j == 0 or k == 1
            ax.annotate(f"{mean[k - 1]:.0%}", (x[k - 1], mean[k - 1]), textcoords="offset points",
                        xytext=(-8 if left else 8, 2), ha="right" if left else "left", va="bottom",
                        fontsize=11, fontweight="bold", color=ink)
        most.plot(mk, [np.sum(tops == k) for k in mk], color=dig_colors[dig], linewidth=2.2, marker="o",
                  markersize=5.5)
    kinds = {1: "1\ndead\nend", 3: "3\njunction"}
    ax.set_xticks(ks, [kinds.get(k, str(k)) for k in ks])
    ax.yaxis.set_major_formatter(PercentFormatter(1, 0))
    ax.set_ylim(0, .7)
    ax.set_xlim(.3, top + .5)
    ax.set_ylabel("Share of nodes")
    ax.set_xlabel("Degree (tunnels meeting at a node)")
    most.set_xticks(mk, [str(k) for k in mk])
    most.set_ylim(0, 55)
    most.set_ylabel("Number of runs")
    most.set_xlabel("Highest degree in a run")
    for a in (ax, most):
        look(a)
    speed_legend(fig, bbox_to_anchor=(.5, 1.0))
    fig.tight_layout(rect=(0, 0, 1, .9))
    save(fig, name)


def arena_meshedness(name):
    """Meshedness against grid size G (9 sizes), fast vs slow digging, N = 9, paper's values, 100 seeds each."""
    sizes = sorted(runs_9.grid_size.unique())
    fig, ax = plt.subplots(figsize=(5.8, 4.2))
    for dig in dig_times:
        values = [sweep_runs("p_pass", dig=dig, size=s).query("p_pass == @base['p_pass']").meshedness_coefficient
                  for s in sizes]
        mean, _ = mean_line(ax, sizes, values, dig_colors[dig])
        end_labels(ax, sizes, mean, "{:.3f}".format)
        print(f"{name}, T = {dig}: means {mean[0]:.3f} to {mean[-1]:.3f}")
    ax.set_xticks([100, 200, 300])
    ax.set_xlim(92, 308)
    ax.set_ylim(0, .25)
    ax.set_xlabel(G)
    ax.set_ylabel("Meshedness")
    look(ax)
    speed_legend(ax, bbox_to_anchor=(.5, 1.13))
    fig.tight_layout()
    save(fig, name)


def termite_pictures(name):
    """The typical run (cells dug closest to the median of 100 seeds) for N = 3, 9, 15, fast and slow digging,
    G = 100, paper's values. Backup slide."""
    ns = (3, 9, 15)
    fig, axes = plt.subplots(2, 3, figsize=(9.0, 6.4))
    for row, (dig, label) in enumerate(speeds):
        for col, n in enumerate(ns):
            grid, cells, seed = typical_grid(dig, .9, n=n)
            ax = axes[row, col]
            ax.imshow(np.where(grid[..., None], palette[1], palette[0]).astype(np.uint8), interpolation="nearest")
            ax.set_xticks([]); ax.set_yticks([])
            for side in ax.spines.values():
                side.set_visible(False)
            if row == 0:
                ax.set_title(f"N = {n}", fontsize=15, color=ink, pad=8)
            if col == 0:
                ax.set_ylabel(label, fontsize=13.5, color=dig_colors[dig], labelpad=10)
            print(f"{name}: N = {n}, T = {dig}, seed {seed}, {cells} cells")
    fig.tight_layout(h_pad=1.2, w_pad=.8)
    save(fig, name)


def arena_pictures(name, unit=1.25, gap=.4):
    """The typical slow run (T = 1000, N = 9) for G = 100, 200 and 300, drawn to one scale."""
    sizes = (100, 200, 300)
    width = .1 + sum(unit * s / 100 for s in sizes) + gap * (len(sizes) - 1) + .1
    height = .1 + unit * max(sizes) / 100 + .5
    fig = plt.figure(figsize=(width, height))
    x = .1
    for size in sizes:
        grid, cells, seed = typical_grid(1000, .9, size=size)
        side = unit * size / 100
        ax = fig.add_axes([x / width, .1 / height, side / width, side / height])
        ax.imshow(np.where(grid[..., None], palette[1], palette[0]).astype(np.uint8), interpolation="nearest")
        ax.set_title(f"G = {size}", fontsize=17, color=ink, pad=6)
        ax.set_axis_off()
        x += side + gap
    fig.savefig(out / name, dpi=300)
    plt.close(fig)


def midpoint(name):
    """Fitted midpoint of the meshedness rise for each grid size G and deposit distance D (N = 9)."""
    sets = [(fit_middles(here.parent / "Results" / "runs" / "dig_time_fine_runs.csv", "grid_size", [100, 200, 300],
                         "meshedness_coefficient"), "Grid size G"),
            (fit_middles(here.parent / "Results" / "runs" / "dig_time_by_D_runs.csv", "deposit_dist", [10, 15, 30, 60, 100],
                         "meshedness"), "Deposit distance D")]
    fig, axes = plt.subplots(1, 2, figsize=(11.0, 3.2), sharex=True)
    for ax, (results, ylabel) in zip(axes, sets):
        pos = np.arange(len(results))
        mids = np.array([r[1] for r in results])
        lo, hi = np.array([r[2] for r in results]), np.array([r[3] for r in results])
        ax.errorbar(mids, pos, xerr=(mids - lo, hi - mids), fmt="o", color=blue, ecolor=blue, elinewidth=2.2,
                    capsize=4, markersize=7, markeredgecolor="white", markeredgewidth=1)
        ax.set_yticks(pos, [str(r[0]) for r in results])
        ax.invert_yaxis()
        ax.set_xlim(15, 100)
        ax.set_xticks([20, 40, 60, 80, 100])
        ax.set_ylabel(ylabel)
        ax.set_xlabel("Midpoint T (steps per cell)")
        look(ax)
        ax.grid(axis="x", color="#DDDDDD", linewidth=.8)
        ax.grid(axis="y", visible=False)
        print(f"{ylabel}: " + ", ".join(f"{r[0]}: {r[1]:.0f}" for r in results))
    fig.tight_layout()
    save(fig, name)


def tuning(name, metric, ylabel, fmt, top):
    """One measure against P, share going straight and D, slow digging, N = 9, G = 100, 100 seeds each.
    The paper's value is marked under its tick, both ends are labelled."""
    ticks = dict(p_pass=["0.5", "0.8", "0.9", "0.95", "1"], turn_weights=straight,
                 deposit_dist=[str(d) for d in sweeps["deposit_dist"]])
    x = np.arange(5)
    fig, axes = plt.subplots(1, 3, figsize=(11.0, 3.4), sharey=True)
    for ax, param in zip(axes, params):
        runs = sweep_runs(param)
        keys = [weights_text(v) if param == "turn_weights" else v for v in sweeps[param]]
        mean, _ = mean_line(ax, x, [runs[runs[param] == k][metric].to_numpy() for k in keys], blue)
        end_labels(ax, x, mean, fmt.format)
        paper = keys.index(base[param])
        ax.set_xticks(x, [t + "\npaper" * (k == paper) for k, t in enumerate(ticks[param])])
        ax.set_xlim(-.4, 4.4)
        ax.set_xlabel(params[param])
        look(ax)
        ax.get_xticklabels()[paper].set_fontweight("bold")
        print(f"{name}, {param}: means {mean[0]:.3g} ... {mean[-1]:.3g}")
    axes[0].set_ylabel(ylabel)
    axes[0].set_ylim(0, top)
    axes[0].yaxis.set_major_locator(MaxNLocator(nbins=5))
    fig.tight_layout()
    save(fig, name)


def mechanism(name):
    """Four-step schematic of the busy-end fork, soil grains drawn as circles."""
    soil, tunnel, busy = (np.array(c) / 255 for c in palette[:3])
    color_a, color_b = "#B03A2E", "#1A5BB0"
    cols, rows = 7, 6

    def termite(ax, head, body, color, letter, shift=0., width=.76):
        # a termite two cells long facing the tunnel end (up), thinner when two share a cell
        (hx, hy), (bx, by) = head, body
        cx, top = min(hx, bx) + .5 + shift, min(hy, by) + .12
        length, s = abs(hy - by) + .76, width / .76
        line = dict(color=color, linewidth=1.6 * s ** .5, solid_capstyle="round", zorder=3)
        thorax = top + length * .4
        for side in (-1, 1):
            for dy, bend in ((-.13, -.12), (0, 0), (.13, .12)):
                knee = (cx + side * .26 * s, thorax + dy + bend)
                ax.plot([cx, knee[0], cx + side * .36 * s], [thorax + dy, knee[1], knee[1] + bend * 1.6 + .05],
                        **line)
            ax.plot([cx + side * .05 * s, cx + side * .2 * s, cx + side * .27 * s],
                    [top + .1, top - .06, top - .1], **line)
        for cy, w, h in ((top + length * .7, .5, length * .52), (thorax, .3, length * .2),
                         (top + length * .15, .38, length * .24)):
            ax.add_patch(Ellipse((cx, cy), w * s, h, color=color, zorder=4))
        ax.text(cx, max(hy, by) + 1.45, letter, ha="center", va="center", fontsize=12 if s > .9 else 10.5,
                fontweight="bold", color=color, zorder=4)

    pair = [((3, 2), (3, 3), color_a, "A", -.25, .44), ((3, 2), (3, 3), color_b, "B", .25, .44)]
    steps = [("A digs the grain\nat the tunnel end", {(3, 1): busy}, [((3, 2), (3, 3), color_a, "A")]),
             ("B reaches the end:\nnothing ahead is open", {(3, 1): busy}, pair),
             ("B digs the grain\nbeside the busy one", {(3, 1): busy, (4, 1): busy}, pair),
             ("Both dug out:\nthe tunnel has forked", {(3, 1): tunnel, (3, 0): tunnel, (4, 1): tunnel,
                                                       (5, 0): tunnel}, [])]
    fig, axes = plt.subplots(1, 4, figsize=(11.0, 3.6))
    for k, (ax, (text, cells, termites)) in enumerate(zip(axes, steps)):
        for x in range(cols):
            for y in range(rows):
                kind = tunnel if (x == 3 and y >= 2) else cells.get((x, y), soil)
                if kind is tunnel:
                    ax.add_patch(Rectangle((x, y), 1, 1, facecolor=tunnel, linewidth=0))
                else:
                    ax.add_patch(Circle((x + .5, y + .5), .44, facecolor=kind, linewidth=0))
                    if kind is busy:
                        ax.add_patch(Circle((x + .5, y + .5), .44, facecolor="none", edgecolor="#5A3A1E",
                                            hatch="///", linewidth=1))
        for t in termites:
            termite(ax, *t)
        ax.set_xlim(0, cols)
        ax.set_ylim(rows, 0)
        ax.set_aspect("equal")
        ax.set_axis_off()
        ax.text(0, -.25, str(k + 1), fontsize=16, fontweight="bold", color=blue, va="bottom")
        ax.text(cols / 2, rows + .3, text, ha="center", va="top", fontsize=12.5, color=ink, linespacing=1.3)
    handles = [Line2D([], [], marker="o", linestyle="", markersize=13, markerfacecolor=soil, markeredgewidth=0,
                      label="Soil grain"),
               Rectangle((0, 0), 1, 1, facecolor=tunnel, label="Tunnel"),
               Circle((0, 0), 1, facecolor=busy, hatch="///", edgecolor="#5A3A1E", label="Grain being dug")]
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False, fontsize=12.5, labelcolor=ink)
    fig.tight_layout(rect=(0, .14, 1, .97), w_pad=2.5)
    save(fig, name)


def routes(name, pairs=((14, 12), (45, 50)), half=32):
    """Backup: the typical fast and slow run with the shortest path between two nodes A and B on opposite sides
    of the nest (through the nest when fast, round it when slow), and the maximum betweenness against T."""
    sys.path.insert(0, str(here.parent))   # graph_pipeline.py is next to this file here (repo root on GitLab)
    warnings.filterwarnings("ignore", message="Parameter `min_size` is deprecated")
    warnings.filterwarnings("ignore", message="Only one label was provided")
    from graph_pipeline import get_graph
    from new_metrics_check import runs_file
    fig = plt.figure(figsize=(10.4, 3.8))
    cols = fig.add_gridspec(1, 3, width_ratios=(1, 1, 1.3), wspace=.12, left=.01, right=.98, top=.82, bottom=.17)
    titles = {1: "Fast digging (T = 1): the shortest\npath from A to B goes through the nest",
              1000: "Slow digging (T = 1000): the shortest\npath from A to B goes round the nest"}
    for k, (dig, (a_, b_)) in enumerate(zip(dig_times, pairs)):
        ax = fig.add_subplot(cols[0, k])
        grid, cells, seed = typical_grid(dig, .9)
        graph, _, chambers = get_graph((~grid).astype(np.uint8), SUPER_PIXEL_SIZE=2)
        simple = nx.Graph()
        for u, v, data in graph.edges(data=True):
            if u != v and (not simple.has_edge(u, v) or data["weight"] / 2 < simple[u][v]["weight"]):
                simple.add_edge(u, v, weight=data["weight"] / 2, pts=data["pts"])
        path = nx.shortest_path(simple, a_, b_, weight="weight")
        ax.imshow(np.where(grid[..., None], palette[1], palette[0]).astype(np.uint8), interpolation="nearest",
                  extent=(0, 100, 100, 0))
        for u, v in zip(path, path[1:]):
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
        ax.set_title(titles[dig], fontsize=12, pad=6)
        ax.set_axis_off()
    runs = pd.read_csv(runs_file)
    digs = [d for d in (1, 3, 10, 30, 100, 300, 1000) if d in set(runs.dig_time)]
    ax = fig.add_subplot(cols[0, 2])
    mean, _ = mean_line(ax, digs, [runs[runs.dig_time == d].max_betweenness_centrality.to_numpy() for d in digs],
                        blue)
    t_axis(ax)
    ax.set_ylabel("Maximum betweenness")
    ax.set_ylim(0, 1)
    end_labels(ax, digs, mean, "{:.2f}".format, below=True)
    look(ax)
    ax.tick_params(labelsize=11)
    ax.xaxis.label.set_size(12.5)
    ax.yaxis.label.set_size(12.5)
    print(f"{name}: max betweenness means {mean[0]:.3f} to {mean[-1]:.3f}")
    save(fig, name)


def pictures():
    """The typical fast and slow colony (G = 100, N = 9, paper's values) and their tunnel graphs."""
    from slide_figures import network_pair
    for dig in dig_times:
        grid, cells, seed = typical_grid(dig, .9)
        pixels = np.where(grid[..., None], palette[1], palette[0]).astype(np.uint8)
        Image.fromarray(pixels).resize((600, 600), Image.NEAREST).save(out / f"tunnels_big_dig{dig}.png")
    network_pair(out / "network_pair.png")


if __name__ == "__main__":
    out.mkdir(parents=True, exist_ok=True)
    pictures()
    dig_curve("talk_busy_end.png", "busy_share", "Digs beside a busy end",
              lambda v: f"{v:.{1 if v < .01 else 0}%}", percent=True)
    dig_curve("talk_chambers.png", "num_chambers", "Chambers", "{:.0f}".format)
    dig_curve("talk_meshedness.png", "meshedness_coefficient", "Meshedness", "{:.3f}".format)
    degree("talk_degree.png")
    arena_meshedness("talk_arena_meshedness.png")
    arena_pictures("talk_arena_pictures.png")
    midpoint("talk_midpoint.png")
    tuning("talk_tuning_meshedness.png", "meshedness_coefficient", "Meshedness", "{:.2f}", .24)
    tuning("talk_chamber_count_tuning.png", "num_chambers", "Chambers", "{:.1f}", 30)
    tuning("talk_chamber_tuning.png", "avg_chamber_area", "Mean chamber area (cells)", "{:.1f}", 20)
    mechanism("talk_mechanism.png")
    routes("talk_routes.png")
    termite_pictures("talk_termite_pictures.png")
