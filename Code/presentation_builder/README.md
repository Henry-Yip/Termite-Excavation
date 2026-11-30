# Presentation builder

Builds `Slides/Presentation_Results_Ants_Digging.pptx` and its PDF from the results in `Results/`. The whole
chain is `sh Code/presentation_builder/reproduce_results_deck.sh` (add `--data` to rerun the sweeps too),
after `pip install -r Code/requirements.txt`.

- `build_talk.js`: the slides, text and notes (pptxgenjs 3.12.0, see `package.json`).
- `build_thumbnails.py`: the small pictures on the outline, summary, limitations and further work, and the
  cropped trapped-termite animations, into `static/figures/`.

The charts come from `Code/talk_figures.py`, the animations from `Code/trap_experiment.py` and
`Code/knockout_animation.py`. `static/` and `node_modules/` are made by the build and not kept in git.
The network measures use Ondrej's `graph_pipeline.py` (and his `scan_analyze.py` for closeness,
betweenness, assortativity and clustering).
