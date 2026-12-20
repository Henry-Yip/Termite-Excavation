"""Model column of the calibration slide: mean and SD of three network measures over 1,800 runs.

Reads the network measures of the more-grids sweep (scan_analyze.py, made with scikit-image 0.25) from
Results/sweep_more_grids/network_metrics.csv. Paper's values, slow digging (T = 1000), N = 3, 9 and 15,
grid sizes 125, 150, 175, 225, 250 and 275 (no 200 in that file), 100 seeds each.
"""
from pathlib import Path

import pandas as pd

here = Path(__file__).resolve().parent
runs = pd.read_csv(here.parent / "Results" / "sweep_more_grids" / "network_metrics.csv")

# Paper's values, slow digging
runs = runs.query("dig_time == 1000 and p_pass == 0.9 and deposit_dist == 30"
                  " and turn_weights == '0.9-0.25-0.25-0.05-0.05'")
print(f"{len(runs)} runs, N = {sorted(runs.n_ants.unique().tolist())}, G = {sorted(runs.grid_size.unique().tolist())}")
for key, name in [("meshedness_coefficient", "Meshedness"), ("max_betweenness_centrality", "Max betweenness"),
                  ("degree_assortativity", "Degree assortativity")]:
    print(f"{name}: {runs[key].mean():.2f} ± {runs[key].std():.2f}")
