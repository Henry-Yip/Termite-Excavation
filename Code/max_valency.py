"""Maximum valency: the most tunnels that meet at one node, with the nest left out.

Valency = degree, counted the way calculate_network_metrics counts it (graph.degree on get_graph's multigraph, so a
self-loop counts twice). The nest is the chamber at the centre (chamber id at the middle of get_graph's expanded
chamber map), found as in new_metrics_check.py. Every saved run of the main sweep (grids 100, 200, 300, the 78
settings, 100 seeds, runs that reached the edge), like sensitivity_graph.py.

Per run: max_valency (all nodes), nest_valency, max_valency_no_nest, and the latter split by kind of node: the most
at a plain junction (outside any chamber) and at a chamber other than the nest.

Saves Results/runs/max_valency_runs.csv (written as it goes, picks up where it stopped), sweep_figures/network/
max_valency.csv and sweep_figures/network/grid<g>_dig<d>_max_valency.png.
"""
import csv
from multiprocessing import Pool

import numpy as np

from sensitivity_graph import here, out, read_folder, save_figure, summarize, super_pixel   # first: puts the repo root on the path
from graph_pipeline import get_graph
from sensitivity_analysis_sweep import baseline, dig_time_axs, n_ants_axs, weights_text
from sensitivity_volume import folder

runs_file = here.parent / "Results" / "runs" / "max_valency_runs.csv"
keys = ["grid_size", "n_ants", "dig_time", "p_pass", "turn_weights", "deposit_dist", "seed"]
metrics = [
    ("max_valency", "most tunnels at any node, nest included."),
    ("nest_valency", "tunnels leaving the nest."),
    ("max_valency_no_nest", "most tunnels at any node but the nest."),
    ("max_junction_valency", "most tunnels at a node outside every chamber."),
    ("max_chamber_valency", "most tunnels at a chamber other than the nest (0: none)."),
]
fields = keys + ["nodes", "nest_nodes"] + [m for m, _ in metrics]


def measure(item):
    run, grid = item
    graph, _, chambers = get_graph((~grid).astype(np.uint8), SUPER_PIXEL_SIZE=super_pixel)
    nest_id = chambers[run["grid_size"], run["grid_size"]]   # middle of the expanded map
    valency = dict(graph.degree())
    room = {n: d.get("chamber_id", 0) for n, d in graph.nodes(data=True)}
    nest = [n for n in graph if nest_id and room[n] == nest_id]
    rest = [n for n in graph if n not in nest]
    run.update(nodes=graph.number_of_nodes(), nest_nodes=len(nest),
               max_valency=max(valency.values(), default=0),
               nest_valency=max((valency[n] for n in nest), default=0),
               max_valency_no_nest=max((valency[n] for n in rest), default=0),
               max_junction_valency=max((valency[n] for n in rest if room[n] == 0), default=0),
               max_chamber_valency=max((valency[n] for n in rest if room[n] != 0), default=0))
    return run


def key_of(r):
    return (int(r["grid_size"]), int(r["n_ants"]), int(r["dig_time"]), float(r["p_pass"]), r["turn_weights"],
            int(r["deposit_dist"]), int(r["seed"]))


def load_runs():
    with open(runs_file, newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["max_chamber_valency"]]   # drop a half-written last line
    for r in rows:
        for k in ("grid_size", "n_ants", "dig_time", "deposit_dist", "seed", "nodes", "nest_nodes"):
            r[k] = int(r[k])
        r["p_pass"] = float(r["p_pass"])
        for m, _ in metrics:
            r[m] = int(r[m])
    return rows


def main():
    done = load_runs() if runs_file.exists() else []
    with open(runs_file, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(done)
    seen = {key_of(r) for r in done}
    todo = ((run, grid) for run, grid in read_folder(folder) if key_of(run) not in seen)
    with Pool() as pool, open(runs_file, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        for row in pool.imap_unordered(measure, todo, chunksize=20):
            writer.writerow(row)
            f.flush()
    runs = load_runs()
    print(f"{len(runs):,} runs, nest found as one node in {sum(r['nest_nodes'] == 1 for r in runs):,}")

    table = summarize(runs, [m for m, _ in metrics])
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "max_valency.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(table[0]))
        writer.writeheader()
        writer.writerows(table)
    by_key = {(t["grid_size"], t["dig_time"], t["n_ants"], t["parameter"], t["value"], t["metric"]): t for t in table}
    for g in sorted({r["grid_size"] for r in runs}):
        for dig in dig_time_axs:
            save_figure(by_key, metrics, g, dig, "maximum valency (from get_graph)", out / f"grid{g}_dig{dig}_max_valency.png")

    # Paper's values: fast against slow digging for every N and grid
    tw = weights_text(baseline["turn_weights"])
    for g in sorted({r["grid_size"] for r in runs}):
        for n in n_ants_axs:
            for dig in dig_time_axs:
                picked = [r for r in runs if (r["grid_size"], r["n_ants"], r["dig_time"]) == (g, n, dig)
                          and r["p_pass"] == baseline["p_pass"] and r["turn_weights"] == tw
                          and r["deposit_dist"] == baseline["deposit_dist"]]
                text = "  ".join(f"{m} {np.median([r[m] for r in picked]):4.1f} "
                                 f"({np.percentile([r[m] for r in picked], 25):.0f}-"
                                 f"{np.percentile([r[m] for r in picked], 75):.0f})" for m, _ in metrics)
                at_junction = np.mean([r["max_junction_valency"] >= r["max_chamber_valency"] for r in picked])
                print(f"grid {g} N {n:2d} dig {dig:4d} ({len(picked)} runs): {text}  "
                      f"top non-nest node is a plain junction in {at_junction:.0%}")


if __name__ == "__main__":
    main()
