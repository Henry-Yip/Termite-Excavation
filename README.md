# Termite-Excavation
Complex Social Systems (Henry Yip, Pierre Naguib, Ondrej Skrna)

An agent-based model of termites digging tunnels, after Seo, Baik and Lee 2018
(https://doi.org/10.1016/j.ecoinf.2018.02.003). We ask how the time a termite needs to dig one grain, the dig time
T, shapes the tunnel network: the slower termites dig, the more meshed their tunnels become.

## Folders

| Folder | What is in it |
|---|---|
| `Slides/` | The slides of our talk (`Termite_Presentation.pptx`) |
| `Code/` | The model, the experiments, the network pipeline and the scripts that build the slides |
| `Results/runs/` | Raw results, one row per run |
| `Results/sweep/`, `Results/sweep_more_grids/` | Pierre's sweep: every final grid (`final_grids.bin`), one row per run (`sensitivity_summary.csv`) and the settings; `sweep_more_grids` adds the grid sizes 125 to 275, and `network_metrics.csv` has Ondrej's network measures of those runs |

## Code

| File | What it does |
|---|---|
| `ant_rules.py`, `helpers.py`, `main.py` | The model (numba): moving, turning, passing, digging and depositing grains |
| `sensitivity_analysis_sweep.py`, `sensitivity_volume.py` | Pierre's sweep over passing, turning and deposit distance, 100 seeds per setting |
| `graph_pipeline.py`, `scan_analyze.py` | Ondrej's network pipeline: tunnels to a graph, then faces, meshedness, chambers, degrees and more |
| `sweep_*.py`, `sensitivity_graph*.py`, `sensitivity_chambers.py`, `max_valency.py`, `new_metrics_check.py`, `paper_table.py`, `trap_experiment.py` | The experiments; each writes one CSV in `Results/runs/` |
| `calibration_table.py` | The model numbers on the calibration slide, from Ondrej's network measures |
| `model_figures.py` | The pictures of the title, model and observables slides |
| `talk_figures.py`, `slide_figures.py`, `knockout_animation.py`, `presentation_builder/` | The charts, pictures and animations, and the deck built from them |

## What each slide is made from

| Slide | Script | Data in `Results/` |
|---|---|---|
| Title, model (environment, behaviour, encounters, simulation), analysis pipeline, metrics | `model_figures.py` | none, it reruns the runs |
| Slow digging gives far more connected tunnels | `talk_figures.py` | `sweep/`, the typical run of 100 |
| Two trapped termites fork when digging is slow | `trap_experiment.py` | `runs/trap_runs.csv` |
| They fork because the tunnel end is still busy | `talk_figures.py` | diagram of the model rule |
| Digs beside busy ends give forks and chambers | `sweep_dig_time.py` | `runs/dig_time_runs.csv` |
| Knockout test: no forks at busy ends, no faces | `sweep_busy_forks.py`, `knockout_animation.py` | `runs/busy_forks_runs.csv` |
| Slow digging also makes more chambers | `sweep_dig_time.py` | `runs/dig_time_runs.csv` |
| Slow digging turns dead ends into junctions | `talk_figures.py`, `max_valency.py` | `sweep/`, `runs/max_valency_runs.csv` |
| Slow digging nearly doubles the meshedness | `sweep_dig_time.py` | `runs/dig_time_runs.csv` |
| Slow digging stays more meshed in bigger grids | `sensitivity_graph.py`, `sensitivity_graph_scaling.py` | `runs/sensitivity_graph_runs.csv`, `runs/graph_scaling_runs.csv` |
| With 9 termites, meshedness rises at dig time 40 | `sweep_dig_time_fine.py`, `sweep_dig_time_by_D.py` | `runs/dig_time_fine_runs.csv`, `runs/dig_time_by_D_runs.csv` |
| More turning and less passing raise meshedness | `sensitivity_graph.py` | `runs/sensitivity_graph_runs.csv` |
| More turning and less passing add chambers | `sensitivity_graph.py` | `runs/sensitivity_graph_runs.csv` |
| Passing less makes the nest bigger | `sensitivity_graph.py`, `sensitivity_chambers.py`, `max_valency.py` | `runs/sensitivity_graph_runs.csv`, `runs/chamber_sizes_runs.csv`, `runs/max_valency_runs.csv` |
| A calibration problem (model column) | `calibration_table.py` | `sweep_more_grids/network_metrics.csv` |
| Backup: slow digging gives more faces for every N | `talk_figures.py` | `sweep/` |
| Limitations (comparison with the paper, in the notes) | `paper_table.py` | `runs/paper_table.csv` |
| Backup: shortest paths and closeness | `new_metrics_check.py` (with `scan_analyze.py`) | `runs/new_metrics_runs.csv` |

The model numbers on the calibration slide were measured by Ondrej with scikit-image 0.25; the other slides use
0.26, which leaves out 1- and 2-cell soil pillars and so gives slightly different numbers.

`model_figures.py` reruns the same runs as the title picture (G = 300, N = 9, T = 100) and the four runs of the
simulation slide (N = 5, T = 100); they match the slides cell for cell. The rule diagrams and the pipeline steps
are redrawn: the pipeline run on the slides came from an older model version, here it is the typical slow run.

Not in the repo yet: the real-nest numbers on the calibration slide, measured on images edited by hand.

## Reproduce

```sh
pip install -r Code/requirements.txt     # Python 3.15; scikit-image must be 0.26
sh Code/presentation_builder/reproduce_results_deck.sh          # figures, deck and PDF from the saved results
sh Code/presentation_builder/reproduce_results_deck.sh --data   # also reruns every experiment first (many hours)
```

The deck build needs Node with npm, and LibreOffice (`soffice`) for the PDF; it writes the deck into `Slides/`.
Pierre's sweep itself is rerun with `python Code/sensitivity_analysis_sweep.py` (several hours). Every run is
seeded, so the results come out the same.

## Licence

The code and results are under the MIT licence (`LICENSE`). Pictures in the slides taken from other sources keep
their own licences, given in each caption.
