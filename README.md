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
| `validation/validate.py` | Ondrej's check against real nests: the two tunnel pictures edited by hand, their network measures next to the model's |
| `model_figures.py` | The pictures of the title, model and observables slides |
| `talk_figures.py`, `slide_figures.py`, `knockout_animation.py`, `presentation_builder/` | The charts, pictures and animations, and the deck built from them |

## What each slide is made from

Slide numbers and titles as in `Slides/Termite_Presentation.pptx`.

| Slide | Script | Data in `Results/` |
|---|---|---|
| 3. Title | `model_figures.py` | none, it reruns the run |
| 6. Model: Environment | `model_figures.py` | none, it reruns the run |
| 7. Model: Termite behaviour | `model_figures.py` | diagrams of the model rules |
| 8. Model: Termite encounters | `model_figures.py` | diagrams of the model rules |
| 9. Model: Simulation | `model_figures.py` | none, it reruns the runs |
| 11. Observables: Analysis pipeline | `model_figures.py` (with `scan_analyze.py`) | none, it reruns the run |
| 12–13. Observables: What are the metrics? | `model_figures.py` | example graph and formulas |
| 14. Observables: A calibration problem | `calibration_table.py` (model column), `validation/validate.py` (both columns) | `sweep_more_grids/network_metrics.csv`, the two pictures in `Code/validation/` |
| 15. Results: Dig time | `talk_figures.py`, `presentation_builder/build_thumbnails.py` | `sweep/`, the typical run of 100 |
| 16. Results: Simplest setting | `trap_experiment.py` | `runs/trap_runs.csv` |
| 17. Results: Digs beside busy ends (diagram) | `talk_figures.py` | diagram of the model rule |
| 18. Results: Digs beside busy ends (chart) | `sweep_dig_time.py`, `talk_figures.py` | `runs/dig_time_runs.csv` |
| 19. Results: Slow digging adds chambers | `sweep_dig_time.py`, `talk_figures.py` | `runs/dig_time_runs.csv` |
| 20. Results: Slow digging increases meshedness | `sweep_dig_time.py`, `talk_figures.py` | `runs/dig_time_runs.csv`, `sweep/` for the pictures |
| 21. Results: Meshedness | `sensitivity_graph.py`, `talk_figures.py` | `runs/sensitivity_graph_runs.csv` |
| 22. Results: Chambers | `sensitivity_graph.py`, `sensitivity_chambers.py`, `max_valency.py`, `talk_figures.py` | `runs/sensitivity_graph_runs.csv`, `runs/chamber_sizes_runs.csv`, `runs/max_valency_runs.csv` |
| 23. Conclusion: Summary of results | `talk_figures.py`, `presentation_builder/build_thumbnails.py` | `sweep/`, the typical runs |
| 30. Backup: Results outline | `presentation_builder/build_thumbnails.py` | small copies of the pictures above |
| 31. Backup: Knockout test | `sweep_busy_forks.py`, `knockout_animation.py` | `runs/busy_forks_runs.csv` |
| 32. Backup: Slow digging adds junctions | `max_valency.py`, `talk_figures.py` | `sweep/`, `runs/max_valency_runs.csv` |
| 33. Backup: Slow digging increases meshedness (grid size) | `sensitivity_graph.py`, `sensitivity_graph_scaling.py`, `talk_figures.py` | `runs/sensitivity_graph_runs.csv`, `runs/graph_scaling_runs.csv` |
| 34. Backup: Slow digging increases meshedness (midpoint) | `sweep_dig_time_fine.py`, `sweep_dig_time_by_D.py`, `talk_figures.py` | `runs/dig_time_fine_runs.csv`, `runs/dig_time_by_D_runs.csv` |
| 35. Backup: Slow digging gives more faces for every N | `talk_figures.py` | `sweep/` |
| 36. Backup: Loops let routes go round the nest | `new_metrics_check.py` (with `scan_analyze.py`), `talk_figures.py` | `runs/new_metrics_runs.csv`, `sweep/` |
| 37. Backup: Closeness and clustering add little new | `new_metrics_check.py` (with `scan_analyze.py`) | `runs/new_metrics_runs.csv` |

The other slides (1–2, 4–5, 10, 24–29) are text, or pictures from the cited sources.

The model numbers on the calibration slide were measured by Ondrej with scikit-image 0.25; the other slides use
0.26, which leaves out 1- and 2-cell soil pillars and so gives slightly different numbers.

`model_figures.py` reruns the same runs as the title picture (G = 300, N = 9, T = 100) and the four runs of the
simulation slide (N = 5, T = 100); they match the slides cell for cell. The rule diagrams and the pipeline steps
are redrawn: the pipeline run on the slides came from an older model version, here it is the typical slow run.

The real nests on the calibration slide are Fig. 1 of Su et al. 2004 [17] (`validation/paper_image_I.png`) and
Fig. 7 of Seo et al. 2018 [11] (`validation/paper_image_II.png`, the picture on the slide), both edited by hand.
`validate.py` gives meshedness 0.124 ± 0.0003, max betweenness 0.64 ± 0.04 and degree assortativity 0.030 ± 0.001
(mean of the two ± half their difference), with scikit-image 0.25 or 0.26 alike. The slide shows 0.13 ± 0.002,
0.63 ± 0.04 and 0.02 ± 0.01, slightly different; the model column is the same both ways.

## Reproduce

```sh
pip install -r Code/requirements.txt     # Python 3.15; scikit-image must be 0.26
sh Code/presentation_builder/reproduce_results_deck.sh          # figures, deck and PDF from the saved results
sh Code/presentation_builder/reproduce_results_deck.sh --data   # also reruns every experiment first (many hours)
```

The deck build needs Node with npm, and LibreOffice (`soffice`) for the PDF. It writes
`Slides/Presentation_Results_Ants_Digging.pptx`, a script-built deck of the results slides; the talk we gave,
`Slides/Termite_Presentation.pptx`, was put together by hand from the same pictures and is not touched.
Pierre's sweep itself is rerun with `python Code/sensitivity_analysis_sweep.py` (several hours). Every run is
seeded, so the results come out the same.

## Licence

The code and results are under the MIT licence (`LICENSE`). Pictures in the slides and in `Code/validation/`
taken from other sources keep their own licences, given in each caption and above.
