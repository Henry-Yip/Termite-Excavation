"""Do Ondrej's new network measures (closeness, betweenness, assortativity, clustering) say more than meshedness?

Runs calculate_network_metrics from his scan_analyze.py (same get_graph as graph_pipeline.py) on N = 9, 100 x 100
grid, the 47 dig times of sweep_dig_time_fine.py, 100 seeds each. For every measure, the share of its spread over
all runs that meshedness and network size (log cells) already explain (R squared of a linear fit).

Saves Results/runs/new_metrics_runs.csv and sweep_figures/dig_time/new_metrics.png. With --sweep: the same measures
on the saved runs of Pierre's sweep, and whether the busiest node is the nest and how many of the nest's tunnels end
blind (slides 36 and 37), saved to Results/runs/new_metrics_sweep.csv.
"""
import csv
import importlib.util
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from ant_rules import simulate_light
from helpers import air, count_cells
from sweep_dig_time_fine import base_seed, baseline, dig_times, here, max_steps, n_ants, p_turn_of, world_template

ondrej_file = here / "scan_analyze.py"   # Ondrej's, next to this file
grid_size, seeds = 100, 100
runs_file = here.parent / "Results" / "runs" / "new_metrics_runs.csv"
# His key, readable name
new = [("max_closeness_centrality", "Max closeness"), ("avg_closeness_centrality", "Mean closeness"),
       ("max_betweenness_centrality", "Max betweenness"), ("avg_betweenness_centrality", "Mean betweenness"),
       ("degree_assortativity", "Degree assortativity"), ("avg_clustering_coefficient", "Mean clustering"),
       ("global_clustering_transitivity", "Transitivity")]


def load():
    spec = importlib.util.spec_from_file_location("scan_analyze", ondrej_file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(job):
    dig, seed = job
    sa = load()
    sim_args = (n_ants, np.array(baseline["turn_weights"], dtype=np.float64), p_turn_of(baseline["p_pass"]),
                baseline["p_pass"], baseline["deposit_dist"], dig)
    template = world_template(grid_size)
    dug_at = simulate_light(template.copy(), max_steps, base_seed + n_ants * 100000 + seed, sim_args,
                            np.zeros(4, dtype=np.int64), True)
    grid = (template == air) | (dug_at >= 0)
    m = sa.calculate_network_metrics(sa.get_graph((~grid).astype(np.uint8), SUPER_PIXEL_SIZE=2)[0],
                                     SUPER_PIXEL_SIZE=2)
    row = dict(dig_time=dig, seed=seed, cells=count_cells(grid))
    row.update({k: v for k, v in m.items() if not k.startswith("degree_") or k == "degree_assortativity"})
    return row


def sweep_run(row):
    """His measures on one saved run of Pierre's sweep, plus two checks of what they mean: is the busiest node
    the nest, and how many of the nest's tunnels lead to a dead end."""
    import networkx as nx
    from sensitivity_analysis_sweep import load_grid
    from sensitivity_volume import folder
    sa = load()
    grid = load_grid(folder, row)
    g, _, chambers = sa.get_graph((~grid).astype(np.uint8), SUPER_PIXEL_SIZE=2)
    m = sa.calculate_network_metrics(g, SUPER_PIXEL_SIZE=2)
    size = int(row["grid_size"])
    nest_id = chambers[size, size]   # chamber label at the middle of the expanded image
    nest = [n for n, d in g.nodes(data=True) if nest_id and d.get("chamber_id") == nest_id]
    # His simple graph again, for the node behind max_betweenness_centrality
    s = nx.Graph()
    s.add_nodes_from(g.nodes())
    for u, v, d in g.edges(data=True):
        if u != v and (not s.has_edge(u, v) or d["weight"] / 2 < s[u][v]["weight"]):
            s.add_edge(u, v, weight=d["weight"] / 2)
    between = nx.betweenness_centrality(s, weight="weight", normalized=True)
    out = {k: row[k] for k in ("grid_size", "n_ants", "dig_time", "p_pass", "turn_weights", "deposit_dist", "seed")}
    out.update(cells=count_cells(grid), nest_found=bool(nest))
    out.update({k: v for k, v in m.items() if not k.startswith("degree_") or k == "degree_assortativity"})
    if nest:
        tunnels = [v for _, v in g.edges(nest[0]) if v != nest[0]]
        out.update(busiest_is_nest=max(between, key=between.get) == nest[0], nest_betweenness=between[nest[0]],
                   nest_tunnels=len(tunnels), nest_to_dead_ends=sum(g.degree(v) == 1 for v in tunnels) / len(tunnels)
                   if tunnels else np.nan)
    return out


def sweep():
    """Grid 100: every saved setting. Grids 200 and 300: the paper's values with N = 9."""
    from sensitivity_analysis_sweep import weights_text
    from sensitivity_volume import folder
    with open(folder / "sensitivity_summary.csv", newline="") as f:
        rows = [r for r in csv.DictReader(f) if float(r["p_dig_blocked"]) == 0 and (
            r["grid_size"] == "100" or (r["n_ants"] == "9" and float(r["p_pass"]) == baseline["p_pass"]
                                        and r["turn_weights"] == weights_text(baseline["turn_weights"])
                                        and int(r["deposit_dist"]) == baseline["deposit_dist"]))]
    with Pool() as pool:
        runs = pool.map(sweep_run, sorted(rows, key=lambda r: -int(r["grid_size"])), chunksize=8)
    with open(here.parent / "Results" / "runs" / "new_metrics_sweep.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(runs[-1]), restval="")
        writer.writeheader()
        writer.writerows(runs)
    print(f"{len(runs)} saved runs, nest found in {sum(r['nest_found'] for r in runs)}")
    # Slides 36 and 37: G = 100, N = 9, the paper's values, 100 seeds each
    for dig in (1, 1000):
        base = [r for r in runs if r["grid_size"] == "100" and r["n_ants"] == "9" and int(r["dig_time"]) == dig
                and float(r["p_pass"]) == baseline["p_pass"]
                and r["turn_weights"] == weights_text(baseline["turn_weights"])
                and int(r["deposit_dist"]) == baseline["deposit_dist"]]
        tunnels = np.array([r.get("nest_tunnels", np.nan) for r in base], float)
        blind = tunnels * np.array([r.get("nest_to_dead_ends", np.nan) for r in base], float)
        busiest = np.mean([r.get("busiest_is_nest", False) for r in base])
        print(f"T = {dig}: the busiest node is the nest in {busiest:.0%} of {len(base)} runs; median "
              f"{np.nanmedian(blind):.0f} of the nest's {np.nanmedian(tunnels):.0f} tunnels end blind")


def main():
    if not runs_file.exists():
        with Pool() as pool:
            runs = pool.map(run, [(d, s) for d in dig_times[::-1] for s in range(seeds)], chunksize=8)
        with open(runs_file, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(runs[0]))
            writer.writeheader()
            writer.writerows(runs)
    import matplotlib.pyplot as plt
    with open(runs_file, newline="") as f:
        rows = list(csv.DictReader(f))
    col = {k: np.array([float(r[k]) if r[k] != "" else np.nan for r in rows]) for k in rows[0]}
    mesh, size = col["meshedness_coefficient"], np.log(col["cells"])
    fig, axes = plt.subplots(2, 4, figsize=(17, 7.6))
    for ax, (key, name) in zip(axes.flat, [("meshedness_coefficient", "Meshedness (for comparison)")] + new):
        y = col[key]
        ok = ~np.isnan(y)
        x = np.column_stack([np.ones(ok.sum()), mesh[ok], size[ok]])
        r2 = 1 - np.var(y[ok] - x @ np.linalg.lstsq(x, y[ok], rcond=None)[0]) / np.var(y[ok])
        r_mesh, r_size = np.corrcoef(y[ok], mesh[ok])[0, 1], np.corrcoef(y[ok], size[ok])[0, 1]
        q = np.array([np.nanpercentile(y[col["dig_time"] == d], [25, 50, 75]) for d in dig_times])
        ax.fill_between(dig_times, q[:, 0], q[:, 2], color="#1A5BB0", alpha=.15, lw=0)
        ax.plot(dig_times, q[:, 1], color="#1A5BB0", lw=1.8)
        ax.set_xscale("log")
        ax.set_title(f"{name}\n{key}", fontsize=11)
        if key != "meshedness_coefficient":
            ax.text(.03, .95, f"explained by meshedness + size: {r2:.0%}", transform=ax.transAxes, fontsize=9,
                    va="top", color="#555555")
        k1000 = dig_times.index(1000)
        print(f"{key:32s} dig 1: {q[0, 1]:.4f}  dig 1000: {q[k1000, 1]:.4f}  dig 10000: {q[-1, 1]:.4f}  "
              f"R2 {r2:.2f}  r(meshedness) {r_mesh:+.2f}  r(log cells) {r_size:+.2f}  nan {int((~ok).sum())}")
    for ax in axes[1]:
        ax.set_xlabel("Dig time (steps per cell)")
    fig.suptitle("Ondrej's new measures against dig time: 100 x 100 grid, N = 9, median and middle half of 100 seeds",
                 fontsize=13)
    fig.tight_layout()
    out = here / "sweep_figures" / "dig_time" / "new_metrics.png"
    fig.savefig(out, dpi=130)
    print(f"Saved {out.relative_to(here)}")


if __name__ == "__main__":
    sweep() if sys.argv[1:] == ["--sweep"] else main()
