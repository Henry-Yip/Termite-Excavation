"""Does the middle of the meshedness rise with dig time move with the deposit distance D? (Ondrej's question)

Carrying soil away takes D steps out and some back, so if crowding at tunnel ends starts once digging takes as long
as that trip, the middle should move with D. 24 dig times from 1 to 10,000 (every other one of
sweep_dig_time_fine.py), D = 10, 15, 30, 60 and 100, N = 9, 100 x 100 grid, paper's P and turn weights, 200 seeds.

Saves Results/runs/dig_time_by_D_runs.csv and sweep_figures/dig_time/dig_time_by_D.png.
"""
import csv
from multiprocessing import Pool

import numpy as np

from ant_rules import simulate_light
from helpers import air, count_cells
from sweep_dig_time_fine import (base_seed, baseline, calculate_network_metrics, dig_times as all_digs, fit,
                                 get_graph, here, max_steps, n_ants, p_turn_of, world_template)

dig_times = all_digs[::2]
d_values, seeds, grid_size = (10, 15, 30, 60, 100), 200, 100
runs_file = here.parent / "Results" / "runs" / "dig_time_by_D_runs.csv"


def run(job):
    d, dig, seed = job
    sim_args = (n_ants, np.array(baseline["turn_weights"], dtype=np.float64), p_turn_of(baseline["p_pass"]),
                baseline["p_pass"], d, dig)
    counts = np.zeros(4, dtype=np.int64)
    template = world_template(grid_size)
    dug_at = simulate_light(template.copy(), max_steps, base_seed + n_ants * 100000 + seed, sim_args, counts, True)
    grid = (template == air) | (dug_at >= 0)
    m = calculate_network_metrics(get_graph((~grid).astype(np.uint8), SUPER_PIXEL_SIZE=2)[0], SUPER_PIXEL_SIZE=2)
    return dict(deposit_dist=d, dig_time=dig, seed=seed, cells=count_cells(grid), steps=int(dug_at.max()),
                busy_share=(counts[1] + counts[2]) / max(counts.sum(), 1), loops=m["num_cycles_faces"],
                meshedness=m["meshedness_coefficient"])


def main():
    if not runs_file.exists():
        jobs = [(d, dig, s) for dig in dig_times[::-1] for d in d_values for s in range(seeds)]
        with Pool() as pool:
            runs = pool.map(run, jobs, chunksize=8)
        with open(runs_file, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(runs[0]))
            writer.writeheader()
            writer.writerows(runs)
    import matplotlib.pyplot as plt
    with open(runs_file, newline="") as f:
        rows = list(csv.DictReader(f))
    x = np.log10(dig_times)
    rng = np.random.default_rng(0)
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.4))
    blues = dict(zip(d_values, ("#C6DBEF", "#8FB3E3", "#4A82CC", "#1A5BB0", "#0B2E6B")))
    for ax, (metric, label) in zip(axes, (("meshedness", "Meshedness"), ("loops", "Loops"),
                                          ("busy_share", "Digs beside a busy end"))):
        for d in d_values:
            v = [np.array([float(r[metric]) for r in rows if int(r["deposit_dist"]) == d and int(r["dig_time"]) == dig])
                 for dig in dig_times]
            med = np.array([np.median(a) for a in v])
            p = fit(x, med)
            boot = [fit(x, np.array([np.median(rng.choice(a, len(a))) for a in v]))[2] for _ in range(200)]
            lo, hi = np.percentile(10 ** np.array(boot), [5, 95])
            ax.plot(dig_times, med, "o-", color=blues[d], ms=3, lw=1.6, label=f"D = {d}")
            ax.axvline(10 ** p[2], color=blues[d], lw=.8, ls=":")
            print(f"{label:24s} D = {d:3d}: {p[0]:.3f} -> {p[1]:.3f}, middle at dig time {10 ** p[2]:5.0f} "
                  f"({lo:.0f} to {hi:.0f}), rise over {p[3]:.2f} tenfolds")
        ax.set(xscale="log", title=f"{label} (dotted: fitted middle)", xlabel="Dig time (steps per cell)")
    axes[0].legend(frameon=False)
    fig.tight_layout()
    out = here / "sweep_figures" / "dig_time" / "dig_time_by_D.png"
    fig.savefig(out, dpi=150)
    print(f"Saved {out.relative_to(here)}")


if __name__ == "__main__":
    main()
