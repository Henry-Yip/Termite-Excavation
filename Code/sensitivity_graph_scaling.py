"""Ondrej's graph_pipeline.py on the paper's-values runs of all nine grid sizes (100 to 300).

Checks whether the network looks the same, only bigger, as the arena grows: segment length, loops and chambers per
cell dug against the distance from the nest to the edge. Uses Pierre's sweep (100, 200, 300) and our extra sweep
(125 to 275), N = 3, 9 and 15, dig time 1 and 1000, 100 seeds each, runs that reached the edge.

Saves Results/runs/graph_scaling_runs.csv and sweep_figures/dig_time/graph_scaling_summary.csv.
Needs opencv, sknw and scikit-image 0.26 for graph_pipeline.
"""
import csv
import sys
import warnings
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from helpers import count_cells
from sensitivity_analysis_sweep import baseline, load_grid, weights_text
from sensitivity_volume import folder

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent))   # graph_pipeline.py is next to this file here (repo root on GitLab)
warnings.filterwarnings("ignore", message="Parameter `min_size` is deprecated")
warnings.filterwarnings("ignore", message="Only one label was provided")
from graph_pipeline import calculate_network_metrics, get_graph

folders = [folder, here.parent / "Results" / "sweep_more_grids"]
metrics = ("num_nodes", "num_edges", "num_cycles_faces", "meshedness_coefficient", "num_chambers",
           "total_chamber_area", "avg_edge_length", "total_network_length")


def paper_runs():
    for where in folders:
        with open(where / "sensitivity_summary.csv", newline="") as f:
            for r in csv.DictReader(f):
                if (float(r["p_dig_blocked"]) == 0 and float(r["p_pass"]) == baseline["p_pass"]
                        and int(r["deposit_dist"]) == baseline["deposit_dist"]
                        and r["turn_weights"] == weights_text(baseline["turn_weights"])):
                    yield where, r


def measure(item):
    where, r = item
    grid = load_grid(where, r)
    row = dict(grid_size=int(r["grid_size"]), n_ants=int(r["n_ants"]), dig_time=int(r["dig_time"]),
               seed=int(r["seed"]), cells=count_cells(grid),
               reached_edge=bool(grid[0].any() or grid[-1].any() or grid[:, 0].any() or grid[:, -1].any()))
    m = calculate_network_metrics(get_graph((~grid).astype(np.uint8), SUPER_PIXEL_SIZE=2)[0], SUPER_PIXEL_SIZE=2)
    row.update({k: m[k] for k in metrics})
    return row


def main():
    with Pool() as pool:
        runs = [r for r in pool.map(measure, list(paper_runs()), chunksize=8) if r["reached_edge"]]
    (here.parent / "Results" / "runs").mkdir(exist_ok=True)
    with open(here.parent / "Results" / "runs" / "graph_scaling_runs.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(runs[0]))
        writer.writeheader()
        writer.writerows(runs)
    table = []
    for g in sorted({r["grid_size"] for r in runs}):
        for n in (3, 9, 15):
            for dig in (1, 1000):
                picked = [r for r in runs if r["grid_size"] == g and r["n_ants"] == n and r["dig_time"] == dig]
                values = {m: [r[m] for r in picked] for m in ("cells",) + metrics}
                # Per 100 cells dug: how dense the branching is, whatever the size.
                values["loops_per_100_cells"] = [100 * r["num_cycles_faces"] / r["cells"] for r in picked]
                values["chambers_per_100_cells"] = [100 * r["num_chambers"] / r["cells"] for r in picked]
                for m, v in values.items():
                    q25, median, q75 = np.percentile(v, [25, 50, 75])
                    table.append(dict(grid_size=g, reach=g / 2 - 5, n_ants=n, dig_time=dig, metric=m,
                                      runs=len(picked), q25=round(q25, 4), median=round(median, 4),
                                      q75=round(q75, 4)))
    out = here / "sweep_figures" / "dig_time"
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "graph_scaling_summary.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(table[0]))
        writer.writeheader()
        writer.writerows(table)
    print(f"{len(runs):,} runs")
    for dig in (1, 1000):
        for n in (3, 9, 15):
            print(f"dig {dig} N {n}:")
            for m in ("cells", "avg_edge_length", "loops_per_100_cells", "chambers_per_100_cells",
                      "meshedness_coefficient"):
                print(f"  {m:24s}" + "  ".join(f"{t['median']:.3g}" for t in table if t["n_ants"] == n
                                                and t["dig_time"] == dig and t["metric"] == m))


if __name__ == "__main__":
    main()
