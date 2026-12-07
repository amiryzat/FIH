# CLAUDE.md

Project memory for the CSC566 Image Processing final project. Read this first in every session.
State as of 6 December 2026.

## Who and what

- User goes by "Am" (Mohamad Amir Izzat bin Rosdi, student ID 2025394889), final-year Computer Science, UiTM Perak, Tapah Campus. Programme code CDCS230.
- Course: CSC566 Image Processing. Final group project is 40% of the course. Lecturer: **Ts. Dr. Zaaba bin Ahmad**.
- Group name: **Phishr** (was Visio; the folder is still called Visio), class **A4CDCS2306B** (written "A4CDCS230 6B"; group "6B" on the cover table). The Word documents built before 6 Dec 2026 07:13 still say 5B; Am said not to touch the Word files, so they were not rebuilt. `report/cover.py` and `report/build_docs.py` already use 6B for the next build.
- Members (3): Mohamad Amir Izzat bin Rosdi (2025394889), Muhammad Adli Fadhlan bin Azame (2025180775), Muhammad Izzuddin bin Izad Emi (2025181293).
  Mohamad Haaziq Aariz bin Kamarulnizam (2025366927) is **removed until confirmed**. Keep him out of every document unless Am says otherwise.
- The user mixes Bahasa Malaysia and English casually. Reply in English unless they switch.

## Working rules (apply to everything)

- **Proposal and final report: Arial 11, justified body text.** The cover keeps the template look (Times New Roman headings, coloured banner).
- **Cover banner is in colour**, as in Am's template: UiTM logo, purple `CSC566` box (#B0A3C4), navy faculty bar (#000062) with white text. Not black and white. Cover shows GROUP NAME: PHISHR.
- Never use em dashes. Use commas, periods or parentheses. (The IEEE paper uses "Abstract - " and "Keywords - " with a plain dash, as in Am's own template.)
- **Change only what is asked.** When Am points to a template for one part (for example the cover or the table style), copy that part only and keep the rest of the document's layout. Restructuring the final report into IEEE format without being asked upset Am.
- Give one step at a time, not long walkthroughs. Give code as files, not zip packages.
- Be direct. Push back on inflated claims or vague framing. Hold a firm recommendation.
- In report code explanations: one brief, simple paragraph on what the code does, no line-by-line table, no first person ("I").
- Do not open a browser unless the user asks (Am has asked for MATLAB Online, see below).
- Do not invent facts, references, results or numbers. Mark anything unverified.
- **Code must be MATLAB** (course requirement). The Python version in `src/` and `app/` was a first draft and is not for submission.

## Chosen project

**Title:** Eye-Based Freshness Grading of Rastrelliger Mackerel Using Colour and Texture Features

**Task:** classify a mackerel (*Rastrelliger faughni*) eye photo into 3 classes: highly fresh (day 1 to 2), fresh (day 3 to 4), not fresh (day 5 to 6).

## Assignment requirements (from the lecturer)

Proposal template: 1 Cover details, 2 Problem statement, 3 Objectives (2 to 3), 4 Dataset, 5 Methodology, 6 Evaluation plan, 7 Expected output, 8 References.

Final project rubric (40%):
- Presentation: working prototype demo, clear workflow and results, effective delivery.
- Report: objectives, dataset description, flowchart matching the implementation, feature extraction and classification, sample inputs and outputs, test results, commented source code, conclusion.
- Paper: abstract, introduction, methodology, results and discussion, conclusion, references.

## Dataset (verified)

- The Freshness of the Fish Eyes Dataset (FFE), https://data.mendeley.com/datasets/xzyx7pbr3w, DOI 10.17632/xzyx7pbr3w.1, CC BY 4.0. Full set 8 species; we use only *Rastrelliger faughni*: 769 images.
- Counts from the folders: Highly Fresh 336, Fresh 216, Not Fresh 217. Location: `images/xzyx7pbr3w-1/Rastrelliger Faughni - <class>/`.
- File names carry capture date and time. Images from the same second are crops or bursts of one photo: 544 capture groups, kept on one side of every split.
- Each class was photographed on its own days (Oct 2019 batch: 80 per class; Nov 2019 batch: 256/136/137). This confounds freshness with capture session.
- The page does not state camera, resolution or lighting. Do not claim performance under market conditions.

## Implemented method (MATLAB, matches the flowchart)

1. `preprocessImage.m`: resize 256 x 256, 5x5 median filter, HSV and grayscale, CLAHE (adapthisteq, clip 0.01, 8x8 tiles) on V.
2. `segmentEye.m`: pupil first (imfindcircles, dark circles near centre, strongest-edge candidate; fallback Otsu + morphology), then concentric eye circle 1.3 to 2.6 x pupil radius (strongest edge; fallback 1.8 x pupil radius), pupil mask by a second Otsu threshold.
3. `extractFeatures.m`: 43 features: HSV mean/SD/skewness in eye, iris ring and pupil (27), GLCM 4, uniform LBP 10, pupil circularity and pupil-to-eye area ratio (2).
4. `run_all.m`: grouped stratified 80/20 split (615/154), standardise on training data, grid search with 5-fold grouped CV (macro F1) for SVM (RBF, fitcecoc), KNN (fitcknn), Random Forest (TreeBagger); ablation (colour, colour + texture, all); 5 seeds; Split B (train one month, test the other); confound check; all figures.
5. `FreshnessApp.m`: prototype app (grade a held-out test image step by step; results tab).
6. `localDataset.m`: copies images to tempdir (MATLAB Drive file reads are unreliable in MATLAB Online).

## Results (MATLAB, results/matlab/results.json; quote from the file)

- Split A (grouped random): **SVM 76.6% accuracy, macro F1 0.758**; Random Forest 77.9%; KNN 76.0%; majority baseline 43.5%; SVM over 5 seeds 75.2% +- 2.7.
- Split B (train on one month, test on the other): 35.0% to 44.2%. Within a class, Oct vs Nov photos are separable at >= 95.4%. So part of the Split A score is session recognition. Always report this honestly.
- Segmentation: pupil by Hough 768/769, eye by Hough 602/769. Visual check of 60: pupil ok 50, eye ok 47, both 42 (one person, approximate).

## Things not to overclaim

- Not the first work on FFE. Hoang et al. (arXiv 2510.17145) reported 77.56% (LightGBM, fused handcrafted, all 8 species); a deep model reached 85.99% (arXiv 2510.24814). Not comparable with our single-species results.
- Colour statistics carry most of the result; do not claim texture or shape add much.

## References used

1 to 6 as in the proposal (Prasetyo et al. FFE dataset; Hoang et al. 2510.17145; DaFiF, Data in Brief 2024; Hoang et al. 2510.24814; Syarwani et al. 2022; Prasetyo et al. 2022, Inf. Process. Agric.). Checked against source pages on 5 Dec 2026.
7 Haralick 1973 (GLCM), 8 Ojala 2002 (LBP), 9 Zuiderveld 1994 (CLAHE) were added from memory and **still need checking**.
The proposal Word file also cites Madhu et al. 2026 (Sci Rep 16, 24875) for the counts; not yet checked by Claude.

## Documents and their formats

| Document | File | Built by | Format |
|---|---|---|---|
| Final report | `final_report/CSC566_Final_Report.docx` / `.pdf` | `report/build_docs.py` | **Single column (not IEEE), Arial 11 justified.** Cover copied from Am's final report template (`report/cover.py`, coloured banner, group name), Table of Contents, List of Figures, List of Tables, List of Abbreviations, black headings, tables in the template style ("TABLE I." caption above, black borders, grey bold header), appendix with MATLAB code |
| Paper | `paper/CSC566_Paper_IEEE.docx` / `.pdf` | `report/build_ieee_paper.py` | Am's `paper/IEEE Template.docx`, two columns, 3 authors in 3 columns, **no table of contents** |
| Proposal | `proposal/CSC566_Fish_Freshness_Proposal_Revised.docx` / `.pdf` (plus `proposal/CSC566_Final_Project_Proposal.md`) | `report/add_cover_to_proposal.py` | Same cover as the report (date 6th December 2026). The old "Cover details" section is removed and sections renumbered 1 to 7; Arial 11 justified. Built from `backups/..._no_cover.docx` |
| Slides | `report/CSC566_Slides.pptx` / `.pdf` | `report/build_docs.py` | 12 slides |
| Presentation guide | `PRESENTATION_GUIDE.md` / `.pdf` | by hand | where files are, demo script, likely questions |

All numbers in the documents are read from `results/matlab/results.json`; figures from `report/figures_matlab/` (flowcharts and logo in `report/figures/`). Rebuild with `.venv/bin/python report/<script>.py`.

## Where things live

- Local: `VsCode Project/Visio` (Mac). Documents: `proposal/`, `final_report/`, `paper/`; slides, builder scripts and figures in `report/`. MATLAB code in `matlab/`, results in `results/matlab/`, model in `models/svm_matlab.mat`, dataset in `images/`.
- MATLAB: the Mac's desktop MATLAB is an expired trial. Runs happen in **Am's MATLAB Online** (basic plan, 20 h/month), folder `MATLAB Drive/Visio` (same code and images). Results come back as `visio_out.zip` downloaded to ~/Downloads.
- Claude Doc master copy of the proposal (https://claude.ai/artifact/1iJrpydKNS3MYwVwFErnZb) is outdated: it still lists Haaziq and has no new cover.
- `backups/`: proposal with Haaziq, proposal without cover. `report/old_python_draft/`: superseded Python paper and the IEEE-style report builder (not to be used).

## Open items

- Submission date for the final report cover (currently "[DATE]").
- Am to confirm: cover spellings UNIVERSITI and CDCS230 (template had "UNIVERSITY" and "CSCD230"); email `amirmzat@gmail.com` used in the paper (from the template); whether charts should be greyscale.
- Check references 7 to 9 (and Madhu et al. in the proposal).
- Haaziq's membership: add back to cover, author list and tables only if Am confirms.
- Practise the MATLAB Online demo (`cd Visio/matlab`, `FreshnessApp`), see PRESENTATION_GUIDE.md.
