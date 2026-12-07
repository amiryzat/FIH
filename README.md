# CSC566 group Phishr: eye-based freshness grading of Rastrelliger mackerel (MATLAB)

Needs MATLAB with the Image Processing Toolbox and the Statistics and Machine Learning Toolbox
(MATLAB Online works; the copy in MATLAB Drive is in the `Visio` folder).

1. In MATLAB, `cd matlab` then `run_all`: features, training, results, figures, `models/svm_matlab.mat`
   (about 15 minutes in MATLAB Online the first time, about 4 minutes once `results/matlab/features.csv` exists).
2. `FreshnessApp`: the prototype.
3. On the Mac, after copying `results/matlab` and `report/figures_matlab` back:
   `.venv/bin/python report/build_ieee_paper.py` (IEEE paper, saved in `paper/`) and
   `.venv/bin/python report/build_docs.py` (final report in `final_report/`, slides in `report/`) and
   `.venv/bin/python report/add_cover_to_proposal.py` (proposal with cover, in `proposal/`).

Dataset: images/xzyx7pbr3w-1/ (only the three "Rastrelliger Faughni" folders are used).
The older Python version (src/, app/) was the first draft and is not part of the submission.

See CLAUDE.md for the project state, document formats and open items, and PRESENTATION_GUIDE.md for the demo.
