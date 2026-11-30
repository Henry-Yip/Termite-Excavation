"""Knockout test: does slow digging still branch when termites can't dig beside a busy tunnel end?

With busy_forks=False (ant_rules.simulate_light), a termite that finds nothing open ahead because the tunnel end is
being dug turns back instead of digging beside it. Everything else, seeds included, is as in sweep_dig_time.py:
100 x 100 grid, N = 9, the paper's turn weights and D, dig time 1, 10, 100 and 1000, P = 0.9 (paper) and 1,
100 seeds, forks on and off.

Saves Results/runs/busy_forks_runs.csv and sweep_figures/dig_time/busy_forks_summary.csv.
"""
import csv
from functools import partial
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from sweep_dig_time import run

here = Path(__file__).resolve().parent
dig_times, p_values, seeds = (1, 10, 100, 1000), (.9, 1.), 100


def main():
    runs = []
    with Pool() as pool:
        for p in p_values:
            for forks in (True, False):
                jobs = [(9, dig, s) for dig in dig_times for s in range(seeds)]
                runs += [r for r, _ in pool.map(partial(run, p=p, busy_forks=forks), jobs, chunksize=4)]
    for r in runs:
        r["loops_per_100_cells"] = 100 * r["num_cycles_faces"] / r["cells"]
    (here.parent / "Results" / "runs").mkdir(exist_ok=True)
    with open(here.parent / "Results" / "runs" / "busy_forks_runs.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(runs[0]))
        writer.writeheader()
        writer.writerows(runs)
    table = []
    for p in p_values:
        for forks in (True, False):
            for dig in dig_times:
                picked = [r for r in runs if r["p_pass"] == p and r["busy_forks"] == forks and r["dig_time"] == dig]
                for m in ("cells", "busy_share", "num_cycles_faces", "loops_per_100_cells", "num_chambers",
                          "meshedness_coefficient", "steps"):
                    q25, median, q75 = np.percentile([r[m] for r in picked], [25, 50, 75])
                    table.append(dict(p_pass=p, busy_forks=forks, dig_time=dig, metric=m, runs=len(picked),
                                      reached_edge=sum(r["reached_edge"] for r in picked),
                                      q25=round(q25, 4), median=round(median, 4), q75=round(q75, 4)))
    out = here / "sweep_figures" / "dig_time"
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "busy_forks_summary.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(table[0]))
        writer.writeheader()
        writer.writerows(table)
    for p in p_values:
        for forks in (True, False):
            print(f"P = {p}, busy forks {'on' if forks else 'off'}:")
            for m in ("cells", "busy_share", "num_cycles_faces", "loops_per_100_cells", "num_chambers", "steps"):
                print(f"  {m:20s}" + "  ".join(f"{t['dig_time']}:{t['median']:.3g}" for t in table
                                               if t["p_pass"] == p and t["busy_forks"] == forks and t["metric"] == m))
    print(f"runs that didn't reach the edge: {sum(not r['reached_edge'] for r in runs)}")


if __name__ == "__main__":
    main()
