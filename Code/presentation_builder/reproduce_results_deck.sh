#!/bin/sh
# Rebuilds the results deck from Code/ and Results/: data (optional, many hours), figures, deck, PDF.
#   sh Code/presentation_builder/reproduce_results_deck.sh          figures, deck, PDF from the saved results
#   sh Code/presentation_builder/reproduce_results_deck.sh --data   also reruns every sweep behind them first
# Needs the packages in Code/requirements.txt, Node with npm, and LibreOffice (soffice) for the PDF.
# Writes Slides/Presentation_Results_Ants_Digging.pptx and .pdf, a script-built deck of the results slides;
# the talk we gave, Slides/Termite_Presentation.pptx, was put together by hand from the same pictures and
# is left as it is.
set -e
cd "$(dirname "$0")/../.."
PY=${PYTHON:-python3}

if [ "$1" = "--data" ]; then
  # Pierre's sweep, Results/sweep/, is in the repo; rerun it with
  # $PY Code/sensitivity_analysis_sweep.py --out <new folder> (several hours; into Results/sweep/ it only resumes).
  # These four only replot when their CSV is there, so remove it to rerun them.
  rm -f Results/runs/dig_time_fine_runs.csv Results/runs/dig_time_by_D_runs.csv Results/runs/max_valency_runs.csv \
        Results/runs/new_metrics_runs.csv
  $PY Code/sensitivity_graph.py          # Results/runs/sensitivity_graph_runs.csv: graph of every saved run
  $PY Code/sweep_dig_time.py             # Results/runs/dig_time_runs.csv: T from 1 to 1000
  $PY Code/sweep_dig_time_fine.py        # Results/runs/dig_time_fine_runs.csv: midpoint against grid size
  $PY Code/sweep_dig_time_by_D.py        # Results/runs/dig_time_by_D_runs.csv: midpoint against D
  $PY Code/sweep_busy_forks.py           # Results/runs/busy_forks_runs.csv: knockout numbers
  $PY Code/max_valency.py                # Results/runs/max_valency_runs.csv: nest degree
  $PY Code/sensitivity_chambers.py       # Results/runs/chamber_sizes_runs.csv: nest area
  $PY Code/new_metrics_check.py          # Results/runs/new_metrics_runs.csv: Ondrej's scan_analyze.py measures
  $PY Code/new_metrics_check.py --sweep  # Results/runs/new_metrics_sweep.csv: busiest node, nest tunnels
  $PY Code/sensitivity_graph_scaling.py  # Results/runs/graph_scaling_runs.csv: meshedness against grid size
  $PY Code/paper_table.py                # Results/runs/paper_table.csv: comparison with the paper's Fig. 5
fi

$PY Code/trap_experiment.py              # two trapped termites: animations and Results/runs/trap_runs.csv
$PY Code/knockout_animation.py           # knockout animation
$PY Code/talk_figures.py                 # every chart and picture of the talk
$PY Code/model_figures.py                # title, model and observables pictures
$PY Code/slide_figures.py                # busy-end diagram (slide 17, wording; restyled by hand)
$PY Code/calibration_table.py            # calibration slide, model column
$PY Code/validation/validate.py          # calibration slide, real nests against the model
$PY Code/presentation_builder/build_thumbnails.py

cd Code/presentation_builder
npm ci
node build_talk.js                            # -> Slides/Presentation_Results_Ants_Digging.pptx
STATIC=1 node build_talk.js                   # same deck, animations as their last frame, for the PDF
cd static
soffice --headless --convert-to pdf Presentation_Results_Ants_Digging.pptx
cp Presentation_Results_Ants_Digging.pdf ../../../Slides/
