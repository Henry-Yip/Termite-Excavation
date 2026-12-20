"""Comparison with the paper's Fig. 5 (not on the final slides): medians of 1,000 runs for N = 3, 5, 7 and 9.

Uses main.py's settings (paper's P, D and turn weights, dig time 960) and the same seeds as our CNN data
script (not in this repo), so run s of N is its sample s. Prints the table rows and saves every run to
Results/runs/paper_table.csv.
"""
import argparse
import csv
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from ant_rules import simulate_light
from helpers import air, count_cells, count_tips, make_world

here = Path(__file__).resolve().parent
turn_weights = np.array([.9, .25, .25, .05, .05])
measures = ["cells", "tips", "steps"]


def final_grid(job):
    """Open cells (nest included) at the end of one run, and the step it ended on."""
    n, s, seed, dig_time, max_steps = job
    world = make_world()
    dug_at = simulate_light(world, max_steps, seed + n * 100000 + s, (n, turn_weights, .05, .9, 30, dig_time))
    return (make_world() == air) | (dug_at >= 0), int(dug_at.max())


def run(job):
    n, s = job[:2]
    open_cells, steps = final_grid(job)
    return dict(n=n, sample=s, cells=count_cells(open_cells), tips=count_tips(open_cells), steps=steps,
                edge=bool(open_cells[0].any() or open_cells[-1].any() or open_cells[:, 0].any()
                          or open_cells[:, -1].any()))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=20261109)
    parser.add_argument("--dig-time", type=int, default=960)
    parser.add_argument("--steps", type=int, default=3_000_000)
    args = parser.parse_args()
    jobs = [(n, s, args.seed, args.dig_time, args.steps) for n in (3, 5, 7, 9) for s in range(args.samples)]
    with Pool() as pool:
        rows = pool.map(run, jobs, chunksize=20)
    (here.parent / "Results" / "runs").mkdir(exist_ok=True)
    with open(here.parent / "Results" / "runs" / "paper_table.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"{sum(not r['edge'] for r in rows)} of {len(rows)} runs didn't reach the edge (left out)")
    print("| N | " + " | ".join(str(n) for n in (3, 5, 7, 9)) + " |")
    for m in measures:
        meds = [np.median([r[m] for r in rows if r["n"] == n and r["edge"]]) for n in (3, 5, 7, 9)]
        print(f"| {m}, model | " + " | ".join(f"{v:,.0f}" for v in meds) + " |")


if __name__ == "__main__":
    main()
