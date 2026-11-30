"""One-at-a-time sensitivity sweep for the Seo et al. 2018 termite tunnel model.

Each run varies one parameter (P, turn weights or D) away from the baseline, for every
combination of grid size, N and dig time, over many seeds.

Output, in Results/sweep/:
  sensitivity_summary.csv      one row per run: its key, its parameters and where its grid is stored.
                               Nothing else is saved (no tips, step counts or dig times). Appended as runs
                               finish. Re-running the script skips keys already in the file, so an
                               interrupted sweep resumes.
  final_grids.bin              the final open-cell grid (cell_grid == air, nest included) of EVERY run,
                               bit-packed (np.packbits) and zlib-compressed, appended as runs finish.
                               The CSV columns grid_offset and grid_bytes locate each run's blob. Read one with:
                                   from sensitivity_analysis_sweep_v2 import load_grid
                                   grid = load_grid("Results/sweep", row)    # row = a dict or pandas row, bool (size, size)
                               The step at which each cell was dug is not stored.
  sweep_config.json            the fixed settings, used to refuse resuming with different ones.

Quick look at the summary:  pandas.read_csv("Results/sweep/sensitivity_summary.csv")
"""
import argparse
import csv
import hashlib
import itertools
import json
import os
import time
import zlib
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from tqdm import tqdm

from ant_rules import simulate_light
from helpers import air, make_world

here = Path(__file__).resolve().parent

# ---- Fixed settings (changing these makes old results incomparable) ----------------------
nest_size = 10          # nest diameter of make_world
base_seed = 20261109    # same convention as main.py: seed = base_seed + N * 100000 + run number
max_steps = 3_000_000   # runs that hit this are flagged reached_edge = 0 (slowest seen finished near 1M)
max_ants = 15           # place_ants hangs above this (tested: 15 places over 100 seeds, 18 hangs)

# ---- Design ---------------------------------------------------------------------------
grid_size_axs = [100, 200, 300]
n_ants_axs = [3, 9, 15]
dig_time_axs = [1, 1000]
n_seeds = 100

baseline = dict(p_pass=.9, turn_weights=(.9, .25, .25, .05, .05), deposit_dist=30)
sweeps = dict(
    p_pass=[.5, .8, .9, .95, 1.],
    turn_weights=[(1., .1, .1, .01, .01),
                  (.9, .15, .15, .03, .03),
                  (.9, .25, .25, .05, .05),
                  (.7, .35, .35, .10, .10),
                  (.5, .40, .40, .15, .15)],
    deposit_dist=[10, 15, 30, 60, 100],
)

columns = ["key", "grid_size", "n_ants", "dig_time", "p_dig_blocked", "p_pass", "p_turn", "turn_weights",
           "deposit_dist", "seed", "sim_seed", "grid_offset", "grid_bytes"]


def p_turn_of(p_pass):
    """Chance of turning back on an encounter. The paper splits what P leaves between turning and branching."""
    return (1 - p_pass) / 2


def weights_text(turn_weights):
    return "-".join(f"{w:g}" for w in turn_weights)


def make_key(grid_size, n_ants, dig_time, p_dig_blocked, p_pass, turn_weights, deposit_dist, seed,
             readable=True):
    """Name one run from its parameters.

    readable=True:  g100_n9_dt1000_pb0.3_pp0.9_pt0.05_tw0.9-0.25-0.25-0.05-0.05_dd30_s7
    readable=False: k + 12 hex characters (a hash of the text above), short and uniform.
    The same parameters always give the same key, which is what resuming relies on.
    """
    text = (f"g{grid_size}_n{n_ants}_dt{dig_time}_pb{p_dig_blocked:g}_pp{p_pass:g}_pt{p_turn_of(p_pass):g}"
            f"_tw{weights_text(turn_weights)}_dd{deposit_dist}_s{seed}")
    return text if readable else "k" + hashlib.sha1(text.encode()).hexdigest()[:12]


def build_jobs(grids, ants, dig_times, seeds, readable):
    variants = [dict(baseline)]
    for name, values in sweeps.items():
        variants += [{**baseline, name: v} for v in values]
    jobs, seen = [], set()
    # Seeds outermost, so an interrupted sweep still has complete designs for the early seeds.
    for seed, grid, n, dig in itertools.product(range(seeds), grids, ants, dig_times):
        for v in variants:
            # p_dig_blocked is always 0: the blocked-dig rule was deleted, the column stays so old
            # results (which also have 0.3 runs) can still be read and resumed.
            job = dict(grid_size=grid, n_ants=n, dig_time=dig, p_dig_blocked=0.0, seed=seed, **v)
            key = make_key(readable=readable, **job)
            if key in seen:  # the baseline shows up once per swept parameter, run it once
                continue
            seen.add(key)
            job.update(key=key, sim_seed=base_seed + n * 100000 + seed, max_steps=max_steps)
            jobs.append(job)
    return jobs


@lru_cache(maxsize=None)
def world_template(grid_size):
    return make_world(grid_size, nest_size)


def warm_up():
    """Compile simulate_light, or load it from the on-disk cache, before any timing or forking."""
    simulate_light(world_template(100).copy(), 10, 0,
                   (3, np.array(baseline["turn_weights"], dtype=np.float64), p_turn_of(.9), .9, 30, 1))


def run_one(job):
    """Run one simulation. Returns its CSV row, the compressed final grid and whether it reached the edge."""
    template = world_template(job["grid_size"])
    p_pass = float(job["p_pass"])
    sim_args = (int(job["n_ants"]), np.array(job["turn_weights"], dtype=np.float64), p_turn_of(p_pass),
                p_pass, int(job["deposit_dist"]), int(job["dig_time"]))
    dug_at = simulate_light(template.copy(), job["max_steps"], job["sim_seed"], sim_args)
    # The dig times are dropped here, only the final open cells are kept.
    open_cells = (template == air) | (dug_at >= 0)
    reached = bool(open_cells[0].any() or open_cells[-1].any() or open_cells[:, 0].any() or open_cells[:, -1].any())
    row = dict(
        key=job["key"], grid_size=job["grid_size"], n_ants=job["n_ants"], dig_time=job["dig_time"],
        p_dig_blocked=job["p_dig_blocked"], p_pass=p_pass, p_turn=round(p_turn_of(p_pass), 10),
        turn_weights=weights_text(job["turn_weights"]), deposit_dist=job["deposit_dist"],
        seed=job["seed"], sim_seed=job["sim_seed"])
    # Tunnels are sparse, so packing 8 cells per byte and then compressing is a few hundred bytes to ~2 KB per run.
    blob = zlib.compress(np.packbits(open_cells).tobytes(), 9)
    return row, blob, reached


def load_grid(out_dir, row, size=None):
    """Final open-cell map of one run as a bool (size, size) array. `row` needs grid_offset, grid_bytes, grid_size."""
    size = int(size or row["grid_size"])
    with open(Path(out_dir) / "final_grids.bin", "rb") as f:
        f.seek(int(row["grid_offset"]))
        blob = f.read(int(row["grid_bytes"]))
    bits = np.unpackbits(np.frombuffer(zlib.decompress(blob), dtype=np.uint8))
    return bits[:size * size].reshape(size, size).astype(bool)


def read_done_keys(csv_path):
    if not csv_path.exists():
        return set()
    with open(csv_path, newline="") as f:
        # Skip a half-written last row left by a hard kill, it will simply be run again.
        return {r["key"] for r in csv.DictReader(f) if all(v not in (None, "") for v in r.values())}


def check_config(out_dir, resuming):
    path = out_dir / "sweep_config.json"
    fixed = dict(nest_size=nest_size, base_seed=base_seed, max_steps=max_steps)
    if resuming and path.exists():
        old = json.loads(path.read_text())["fixed"]
        if old != fixed:
            raise SystemExit(f"{path.name} says the earlier runs used {old}, but this script uses {fixed}. "
                             f"Use another --out folder or delete the old results.")
    path.write_text(json.dumps(dict(fixed=fixed, baseline=baseline, sweeps=sweeps,
                                    last_started=time.ctime()), indent=2))


def main():
    parser = argparse.ArgumentParser(description="Termite model sensitivity sweep.")
    parser.add_argument("--seeds", type=int, default=n_seeds)
    parser.add_argument("--grids", type=int, nargs="+", default=grid_size_axs)
    parser.add_argument("--ants", type=int, nargs="+", default=n_ants_axs)
    parser.add_argument("--dig-times", type=int, nargs="+", default=dig_time_axs)
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    parser.add_argument("--hashed-keys", action="store_true", help="short hashed keys instead of readable ones")
    parser.add_argument("--out", type=Path, default=here.parent / "Results" / "sweep")
    args = parser.parse_args()
    if max(args.ants) > max_ants:
        raise SystemExit(f"N above {max_ants} hangs place_ants: the start area only fits about that many termites.")

    args.out.mkdir(parents=True, exist_ok=True)
    csv_path = args.out / "sensitivity_summary.csv"
    resuming = csv_path.exists() and csv_path.stat().st_size > 0
    if resuming:
        with open(csv_path, newline="") as f:
            if next(csv.reader(f), None) != columns:
                raise SystemExit(f"{csv_path} has different columns from this script. "
                                 f"Use another --out folder or delete the old results.")
    check_config(args.out, resuming)
    done = read_done_keys(csv_path)
    jobs = [j for j in build_jobs(args.grids, args.ants, args.dig_times, args.seeds, not args.hashed_keys)
            if j["key"] not in done]
    total = len(jobs)
    print(f"{total:,} runs to do, {len(done):,} already in {csv_path.name}, {args.workers} worker(s)")
    if not jobs:
        return

    warm_up()
    if resuming and not csv_path.read_bytes().endswith(b"\n"):
        with open(csv_path, "a") as f:
            f.write("\n")
    not_finished = 0
    pool = Pool(args.workers, initializer=warm_up) if args.workers > 1 else None
    try:
        # The blob file is unbuffered, so a grid is always on disk before the CSV row that points to it.
        # After a crash it can hold a few unreferenced blobs, which are harmless.
        grid_path = args.out / "final_grids.bin"
        with open(csv_path, "a", newline="") as f, open(grid_path, "ab", buffering=0) as gf:
            offset = grid_path.stat().st_size
            writer = csv.DictWriter(f, fieldnames=columns, lineterminator="\n")
            if not resuming:
                writer.writeheader()
            results = pool.imap_unordered(run_one, jobs, chunksize=4) if pool else map(run_one, jobs)
            bar = tqdm(results, total=total, unit="run", smoothing=0.05, dynamic_ncols=True)
            for i, (row, blob, reached) in enumerate(bar, 1):
                gf.write(blob)
                row["grid_offset"], row["grid_bytes"] = offset, len(blob)
                offset += len(blob)
                writer.writerow(row)
                not_finished += not reached
                if i % 200 == 0:
                    f.flush()
                    bar.set_postfix(unfinished=not_finished)
            bar.close()
    finally:
        if pool:
            pool.terminate()
    print(f"Done. {not_finished:,} of {total:,} runs did not reach the edge within {max_steps:,} steps.")


if __name__ == "__main__":
    main()