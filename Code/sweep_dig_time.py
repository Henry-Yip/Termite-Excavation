"""Dig time between the sweep's two values: 1, 3, 10, 30, 100, 300 and 1000 steps per cell.

100 x 100 grid, N = 3, 9 and 15, the paper's P, turn weights and D, 100 seeds each, with the same seeds as
Pierre's sweep (so dig time 1 and 1000 must give his saved grids back, which is checked). Each run also counts why
every cell was dug (simulate_light's dig_counts) and goes through Ondrej's graph_pipeline.py.

Saves Results/runs/dig_time_runs.csv (every run) and sweep_figures/dig_time/dig_time_summary.csv (medians and
quartiles). Needs opencv, sknw and scikit-image 0.26 for graph_pipeline.
"""
import csv
import sys
import warnings
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from ant_rules import simulate_light
from helpers import air, count_cells
from sensitivity_analysis_sweep import baseline, base_seed, load_grid, max_steps, p_turn_of, weights_text, world_template
from sensitivity_volume import folder

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent))   # graph_pipeline.py is next to this file here (repo root on GitLab)
warnings.filterwarnings("ignore", message="Parameter `min_size` is deprecated")
warnings.filterwarnings("ignore", message="Only one label was provided")
from graph_pipeline import calculate_network_metrics, get_graph

dig_times = (1, 3, 10, 30, 100, 300, 1000)
n_values, seeds, grid_size = (3, 9, 15), 100, 100
causes = ("meeting_side", "busy_tip_overlap", "busy_tip_no_overlap", "ordinary_tip")
metrics = ("num_nodes", "num_edges", "num_cycles_faces", "meshedness_coefficient", "num_chambers",
           "total_chamber_area", "avg_chamber_area", "avg_edge_length", "avg_degree", "total_network_length")


def run(job, p=baseline["p_pass"], busy_forks=True):
    """One run at the paper's turn weights and D, with its dig causes and graph_pipeline metrics."""
    n, dig, seed = job
    sim_args = (n, np.array(baseline["turn_weights"], dtype=np.float64), p_turn_of(p), p, baseline["deposit_dist"], dig)
    counts = np.zeros(4, dtype=np.int64)
    template = world_template(grid_size)
    dug_at = simulate_light(template.copy(), max_steps, base_seed + n * 100000 + seed, sim_args, counts, busy_forks)
    grid = (template == air) | (dug_at >= 0)
    row = dict(n_ants=n, dig_time=dig, seed=seed, p_pass=p, busy_forks=busy_forks, cells=count_cells(grid),
               steps=int(dug_at.max()),
               reached_edge=bool(grid[0].any() or grid[-1].any() or grid[:, 0].any() or grid[:, -1].any()))
    row.update(zip(causes, counts.tolist()))
    row["busy_share"] = (counts[1] + counts[2]) / max(counts.sum(), 1)
    m = calculate_network_metrics(get_graph((~grid).astype(np.uint8), SUPER_PIXEL_SIZE=2)[0], SUPER_PIXEL_SIZE=2)
    row.update({k: m[k] for k in metrics})
    return row, grid


def main():
    jobs = [(n, dig, s) for n in n_values for dig in dig_times for s in range(seeds)]
    with Pool() as pool:
        results = pool.map(run, jobs, chunksize=4)
    runs = [r for r, _ in results]
    # Same seeds as Pierre's sweep: dig time 1 and 1000 must come out the same.
    with open(folder / "sensitivity_summary.csv", newline="") as f:
        saved = {(int(r["n_ants"]), int(r["dig_time"]), int(r["seed"])): r for r in csv.DictReader(f)
                 if int(r["grid_size"]) == grid_size and float(r["p_dig_blocked"]) == 0
                 and float(r["p_pass"]) == baseline["p_pass"] and int(r["deposit_dist"]) == baseline["deposit_dist"]
                 and r["turn_weights"] == weights_text(baseline["turn_weights"])}
    checked = [np.array_equal(grid, load_grid(folder, saved[(r["n_ants"], r["dig_time"], r["seed"])]))
               for r, grid in results if r["dig_time"] in (1, 1000)]
    print(f"{sum(checked)} of {len(checked)} runs at dig time 1 and 1000 match Pierre's saved grids")
    (here.parent / "Results" / "runs").mkdir(exist_ok=True)
    with open(here.parent / "Results" / "runs" / "dig_time_runs.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(runs[0]))
        writer.writeheader()
        writer.writerows(runs)
    out = here / "sweep_figures" / "dig_time"
    out.mkdir(parents=True, exist_ok=True)
    table = []
    for n in n_values:
        for dig in dig_times:
            picked = [r for r in runs if r["n_ants"] == n and r["dig_time"] == dig]
            for m in ("cells", "busy_share") + metrics:
                q25, median, q75 = np.percentile([r[m] for r in picked], [25, 50, 75])
                table.append(dict(n_ants=n, dig_time=dig, metric=m, runs=len(picked),
                                  reached_edge=sum(r["reached_edge"] for r in picked),
                                  q25=round(q25, 4), median=round(median, 4), q75=round(q75, 4)))
    with open(out / "dig_time_summary.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(table[0]))
        writer.writeheader()
        writer.writerows(table)
    for n in n_values:
        print(f"N = {n}:")
        for m in ("cells", "busy_share", "num_cycles_faces", "num_chambers", "avg_edge_length"):
            print(f"  {m:18s}" + "  ".join(f"{dig}:{t['median']:.3g}" for dig in dig_times
                                             for t in table if t["n_ants"] == n and t["dig_time"] == dig
                                             and t["metric"] == m))
    print(f"runs that didn't reach the edge: {sum(not r['reached_edge'] for r in runs)}")


if __name__ == "__main__":
    main()
