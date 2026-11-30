"""Fine dig time scan: is there a sudden jump in meshedness somewhere between dig time 1 and 10,000?

49 dig times evenly spaced on a log scale (12 per tenfold) plus the 7 of sweep_dig_time.py, N = 9, the paper's P,
turn weights and D, 300 seeds each, on the 100, 200 and 300 grids. A real jump would get sharper on bigger grids,
and the seeds would spread out or split into two groups near it.

Saves Results/runs/dig_time_fine_runs.csv. Seeds as in Pierre's sweep, so grid 100 seeds 0-99 at the 7 old dig times
must give back Results/runs/dig_time_runs.csv, which is checked.
"""
import csv
import sys
import warnings
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from ant_rules import simulate_light
from helpers import air, count_cells
from sensitivity_analysis_sweep import baseline, base_seed, max_steps, p_turn_of, world_template

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent))   # graph_pipeline.py is next to this file here (repo root on GitLab)
warnings.filterwarnings("ignore", message="Parameter `min_size` is deprecated")
warnings.filterwarnings("ignore", message="Only one label was provided")
from graph_pipeline import calculate_network_metrics, get_graph

old_dig_times = (1, 3, 10, 30, 100, 300, 1000)
dig_times = tuple(sorted(set(np.round(np.logspace(0, 4, 49)).astype(int).tolist()) | set(old_dig_times)))
grid_sizes, n_ants, seeds = (100, 200, 300), 9, 300
metrics = ("num_nodes", "num_edges", "num_cycles_faces", "meshedness_coefficient", "num_chambers", "avg_degree")
runs_file = here.parent / "Results" / "runs" / "dig_time_fine_runs.csv"


def run(job):
    grid_size, dig, seed = job
    sim_args = (n_ants, np.array(baseline["turn_weights"], dtype=np.float64), p_turn_of(baseline["p_pass"]),
                baseline["p_pass"], baseline["deposit_dist"], dig)
    counts = np.zeros(4, dtype=np.int64)
    template = world_template(grid_size)
    dug_at = simulate_light(template.copy(), max_steps, base_seed + n_ants * 100000 + seed, sim_args, counts, True)
    grid = (template == air) | (dug_at >= 0)
    row = dict(grid_size=grid_size, dig_time=dig, seed=seed, cells=count_cells(grid), steps=int(dug_at.max()),
               reached_edge=bool(grid[0].any() or grid[-1].any() or grid[:, 0].any() or grid[:, -1].any()),
               busy_share=(counts[1] + counts[2]) / max(counts.sum(), 1))
    m = calculate_network_metrics(get_graph((~grid).astype(np.uint8), SUPER_PIXEL_SIZE=2)[0], SUPER_PIXEL_SIZE=2)
    row.update({k: m[k] for k in metrics})
    return row


def main():
    # Slowest jobs first so the pool doesn't end on one long run
    jobs = [(g, dig, s) for g in grid_sizes[::-1] for dig in dig_times[::-1] for s in range(seeds)]
    print(f"{len(dig_times)} dig times x {len(grid_sizes)} grids x {seeds} seeds = {len(jobs)} runs")
    with Pool() as pool:
        runs = pool.map(run, jobs, chunksize=8)
    runs_file.parent.mkdir(exist_ok=True)
    with open(runs_file, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(runs[0]))
        writer.writeheader()
        writer.writerows(runs)
    # Same seeds as sweep_dig_time.py, so the old points must come out the same
    with open(here.parent / "Results" / "runs" / "dig_time_runs.csv", newline="") as f:
        old = {(int(r["dig_time"]), int(r["seed"])): r for r in csv.DictReader(f) if int(r["n_ants"]) == n_ants}
    same = [int(old[(r["dig_time"], r["seed"])]["cells"]) == r["cells"] and
            np.isclose(float(old[(r["dig_time"], r["seed"])]["meshedness_coefficient"]), r["meshedness_coefficient"])
            for r in runs if r["grid_size"] == 100 and (r["dig_time"], r["seed"]) in old]
    print(f"{sum(same)} of {len(same)} old runs come out the same")
    print(f"runs that didn't reach the edge: {sum(not r['reached_edge'] for r in runs)}")


def s_curve(x, low, high, mid, width):
    """Smooth rise from low to high around dig time 10**mid, 10 to 90% of it within width tenfolds."""
    return low + (high - low) / (1 + np.exp(-(x - mid) * 2 * np.log(9) / width))


def fit(x, y):
    from scipy.optimize import curve_fit
    return curve_fit(s_curve, x, y, p0=(y[:5].mean(), y[-5:].mean(), 2, 2), maxfev=20000)[0]


def plot(metric="meshedness_coefficient", label="Meshedness"):
    import matplotlib.pyplot as plt
    with open(runs_file, newline="") as f:
        rows = list(csv.DictReader(f))
    values = {}
    for r in rows:
        values.setdefault((int(r["grid_size"]), int(r["dig_time"])), []).append(float(r[metric]))
    x = np.log10(dig_times)
    blues = {100: "#8FB3E3", 200: "#4A82CC", 300: "#1A5BB0"}   # light to dark = small to big arena
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.4))
    rng = np.random.default_rng(0)
    for g in grid_sizes:
        v = [np.array(values[(g, d)]) for d in dig_times]
        q25, med, q75 = np.array([np.percentile(a, [25, 50, 75]) for a in v]).T
        axes[0].fill_between(dig_times, q25, q75, color=blues[g], alpha=.18, lw=0)
        axes[0].plot(dig_times, med, "o-", color=blues[g], ms=3, lw=1.6, label=f"{g} x {g} grid")
        p = fit(x, med)
        # Bootstrap the seeds for the spread of the fitted width
        boot = [fit(x, np.array([np.median(rng.choice(a, len(a))) for a in v])) for _ in range(200)]
        lo, hi = np.percentile([b[3] for b in boot], [5, 95])
        mid_lo, mid_hi = np.percentile([10 ** b[2] for b in boot], [5, 95])
        print(f"grid {g}: {label} {p[0]:.3f} -> {p[1]:.3f}, middle at dig time {10 ** p[2]:.0f} "
              f"({mid_lo:.0f} to {mid_hi:.0f}), 10-90% of the rise over {p[3]:.2f} tenfolds ({lo:.2f} to {hi:.2f})")
        axes[1].plot(dig_times, [a.std() for a in v], "o-", color=blues[g], ms=3, lw=1.6)
        print(f"  largest seed spread (sd) {max(a.std() for a in v):.3f} at dig time "
              f"{dig_times[int(np.argmax([a.std() for a in v]))]}")
    # Every seed at the biggest grid: one group or two?
    v = [np.array(values[(300, d)]) for d in dig_times]
    edges = np.linspace(min(a.min() for a in v), max(a.max() for a in v), 41)
    hist = np.array([np.histogram(a, edges)[0] / len(a) for a in v]).T
    axes[2].pcolormesh(np.r_[x - np.diff(x, prepend=x[0] - .08) / 2, x[-1] + .04], edges, hist, cmap="Blues")
    axes[2].plot(x, [np.median(a) for a in v], color="#D9822B", lw=1.4, label="median")
    axes[2].set_xticks(range(5), ["1", "10", "100", "1000", "10000"])
    for ax in axes[:2]:
        ax.set_xscale("log")
    axes[0].set(title=f"{label}: median, band = middle half", xlabel="Dig time (steps per cell)")
    axes[1].set(title="Spread over seeds (sd)", xlabel="Dig time (steps per cell)")
    axes[2].set(title="All seeds, 300 x 300 grid", xlabel="Dig time (steps per cell)", ylabel=label)
    axes[0].legend(frameon=False)
    axes[2].legend(frameon=False, loc="upper left")
    fig.tight_layout()
    out = here / "sweep_figures" / "dig_time" / f"{metric}_fine.png"
    fig.savefig(out, dpi=150)
    print(f"Saved {out.relative_to(here)}")


if __name__ == "__main__":
    if not runs_file.exists():
        main()
    plot()
    plot("num_cycles_faces", "Loops")
    plot("busy_share", "Digs beside a busy end")
