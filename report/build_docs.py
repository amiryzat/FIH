"""Builds the final report, paper (Word) and slides (PowerPoint) from results/results.json.

Run after matlab/run_all.m (MATLAB results in results/matlab):  .venv/bin/python report/build_docs.py
Every number in the documents is read from the results files, not typed by hand.
"""
import json
from pathlib import Path

import pandas as pd
import re
import subprocess
import tempfile

import pymupdf
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from pptx import Presentation
from pptx.dml.color import RGBColor as PRGB
from pptx.util import Inches as PI, Pt as PPt

from cover import add_cover

ROOT = Path(__file__).resolve().parents[1]
REP, FIG = ROOT / "report", ROOT / "report" / "figures_matlab"
FLOW = ROOT / "report" / "figures" / "flowchart.png"
R = json.loads((ROOT / "results" / "matlab" / "results.json").read_text())
A, B = R["splitA"], R["splitB"]
ABL = pd.DataFrame(A["ablation"])
SVM = ABL[(ABL.model == "SVM (RBF)") & (ABL.features == "All (+ shape)")].iloc[0]
REPORT = A["svm_report"]
SEEDS = A["svm_5_seeds"]
SEG = R["seg_methods"]
N = R["n_images"]
pct = lambda v: f"{100 * v:.1f}%"

pupil_hough = sum(v for k, v in SEG.items() if k.startswith("hough"))
eye_hough = sum(v for k, v in SEG.items() if k.split("+")[1] == "hough")
b_rows = {(r["train"], r["model"]): r for r in B}
b_svm_nov, b_svm_oct = b_rows[("Nov", "SVM (RBF)")], b_rows[("Oct", "SVM (RBF)")]
b_min = min(r["accuracy"] for r in B)
b_max = max(r["accuracy"] for r in B)
bc = R["batch_check"]

# data-driven wording (so the text stays true if the numbers change)
TARGET_TXT = ("This meets the group's own target of 70%." if SVM.accuracy >= 0.70
              else "This is just below the group's own target of 70%.")
best_by_set = {f: ABL[ABL.features == f].sort_values("accuracy").iloc[-1].model for f in ABL.features.unique()}
worst_by_set = {f: ABL[ABL.features == f].sort_values("accuracy").iloc[0].model for f in ABL.features.unique()}
if len(set(best_by_set.values())) == 1:
    BEST_TXT = f"{next(iter(best_by_set.values()))} had the highest test accuracy in every feature set"
else:
    BEST_TXT = "the best model changed with the feature set (" + ", ".join(
        f"{m} for {f.lower()}" for f, m in best_by_set.items()) + ")"
WORST_TXT = (f"{next(iter(worst_by_set.values()))} was the weakest" if len(set(worst_by_set.values())) == 1
             else "no single model was always the weakest")
svm_acc = {f: ABL[(ABL.features == f) & (ABL.model == "SVM (RBF)")].iloc[0].accuracy for f in ABL.features.unique()}
COL_GAIN = 100 * (svm_acc["All (+ shape)"] - svm_acc["Colour only"])
SEED_SD = 100 * SEEDS["accuracy"]["sd"]
ABL_TXT = (f"For the SVM, colour features alone gave {pct(svm_acc['Colour only'])}, colour plus texture "
           f"{pct(svm_acc['Colour + texture'])} and all features {pct(svm_acc['All (+ shape)'])}. "
           + (f"Adding texture and shape changed the score by {COL_GAIN:+.1f} points, which is within about "
              f"two standard deviations of the spread across seeds ({SEED_SD:.1f} points), so this experiment "
              f"does not show a clear gain from them."
              if abs(COL_GAIN) <= 2 * SEED_SD else
              f"Adding texture and shape changed the score by {COL_GAIN:+.1f} points, more than twice the "
              f"spread across seeds ({SEED_SD:.1f} points)."))
CLS_F1 = {c: REPORT[c]["f1-score"] for c in ("Highly Fresh", "Fresh", "Not Fresh")}
CLS_BEST, CLS_WORST = max(CLS_F1, key=CLS_F1.get), min(CLS_F1, key=CLS_F1.get)
bc_min = min(v["accuracy"] for v in bc.values())

# visual audit of 60 random segmentations (one rater, see results/matlab/segmentation_audit_sample.csv)
AUDIT = json.loads((REP / "segmentation_audit_matlab.json").read_text())

MEMBERS = [("Mohamad Amir Izzat bin Rosdi", "2025394889"),
           ("Muhammad Adli Fadhlan bin Azame", "2025180775"),
           ("Muhammad Izzuddin bin Izad Emi", "2025181293")]
TITLE = "Eye-Based Freshness Grading of Rastrelliger Mackerel Using Colour and Texture Features"

REFS = [
    "E. Prasetyo, R. D. Adityo, N. Suciati and C. Fatichah, \"The Freshness of the Fish Eyes Dataset,\" "
    "Mendeley Data, V1, 2022. https://doi.org/10.17632/xzyx7pbr3w.1",
    "P.-H. Hoang, N.-T. Trinh, V.-M. Tran and T.-T.-H. Phan, \"Enhanced Fish Freshness Classification "
    "with Incremental Handcrafted Feature Fusion,\" arXiv:2510.17145, 2025.",
    "E. Prasetyo, N. Suciati, N. P. Sutramiani, Adiananda and A. P. W. K. Dewi, \"DaFiF: A complete "
    "dataset for fish's freshness problems,\" Data in Brief, vol. 57, 111016, 2024. "
    "https://doi.org/10.1016/j.dib.2024.111016",
    "P.-H. Hoang, N.-T. Trinh, V.-M. Tran and T.-T.-H. Phan, \"Deep Feature Optimization for Enhanced "
    "Fish Freshness Assessment,\" arXiv:2510.24814, 2025.",
    "M. I. Syarwani, G. S. Nugraha, R. Dwiyansaputra and Khairunnas, \"Classification of Nile Tilapia's "
    "Freshness Based on Eyes and Gills Using Support Vector Machine,\" in Proc. MIMSE-I-C 2022, Advances "
    "in Computer Science Research, vol. 102, pp. 156-168, Atlantis Press, 2022.",
    "E. Prasetyo, R. Purbaningtyas, R. D. Adityo, N. Suciati and C. Fatichah, \"Combining MobileNetV1 "
    "and Depthwise Separable Convolution Bottleneck with Expansion for Classifying the Freshness of Fish "
    "Eyes,\" Information Processing in Agriculture, 2022. https://doi.org/10.1016/j.inpa.2022.01.002",
    "R. M. Haralick, K. Shanmugam and I. Dinstein, \"Textural Features for Image Classification,\" "
    "IEEE Trans. Systems, Man, and Cybernetics, vol. SMC-3, no. 6, pp. 610-621, 1973.",
    "T. Ojala, M. Pietikainen and T. Maenpaa, \"Multiresolution Gray-Scale and Rotation Invariant "
    "Texture Classification with Local Binary Patterns,\" IEEE Trans. PAMI, vol. 24, no. 7, "
    "pp. 971-987, 2002.",
    "K. Zuiderveld, \"Contrast Limited Adaptive Histogram Equalization,\" in Graphics Gems IV, "
    "P. S. Heckbert, Ed. Academic Press, 1994, pp. 474-485.",
]


# ------------------------------------------------------------------ Word helpers
LOG = {"toc": [], "figs": [], "tabs": []}   # headings, figure and table captions, in order
ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"]


def _tnr(font_or_style_font, el, font="Arial"):
    """Set the font (Arial), removing the theme-font attributes that would override it."""
    rf = el.get_or_add_rPr().get_or_add_rFonts() if hasattr(el, "get_or_add_rPr") else el
    for k in list(rf.attrib):
        if "Theme" in k:
            del rf.attrib[k]
    for k in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rf.set(qn(k), font)


def new_doc():
    d = Document()
    st = d.styles["Normal"]
    st.font.name, st.font.size = "Arial", Pt(11)          # Arial 11, justified (Am's rule)
    _tnr(None, st.element)
    st.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    for name, size in (("Heading 1", 14), ("Heading 2", 12)):   # plain black headings
        h = d.styles[name]
        h.font.size, h.font.bold, h.font.color.rgb = Pt(size), True, RGBColor(0, 0, 0)
        h.font.name = "Arial"
        h.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        h.font.italic = False
        _tnr(None, h.element)
        h.paragraph_format.space_before, h.paragraph_format.space_after = Pt(12), Pt(6)
    for s in d.sections:
        s.left_margin = s.right_margin = Inches(1)
    return d


def heading(d, text, level):
    LOG["toc"].append((level, text))
    return d.add_heading(text, level)


def para(d, text, bold=False, italic=False, size=None, align=None):
    p = d.add_paragraph()
    r = p.add_run(text)
    r.bold, r.italic = bold, italic
    if size:
        r.font.size = Pt(size)
    if align:
        p.alignment = align
    return p


def bullets(d, items, style="List Bullet"):
    for it in items:
        d.add_paragraph(it, style=style)


def shade(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    tcPr.append(tcPr.makeelement(qn("w:shd"), {qn("w:val"): "clear", qn("w:color"): "auto",
                                               qn("w:fill"): fill}))


def table(d, caption, header, rows, widths=None):
    """Template table style: caption above (TABLE I. Title), black borders, grey bold header row."""
    LOG["tabs"].append(caption)
    cap = d.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.keep_with_next = True
    cap.paragraph_format.space_before = Pt(6)
    r = cap.add_run(f"TABLE {ROMAN[len(LOG['tabs']) - 1]}.    ")
    r.font.size = Pt(10)
    r = cap.add_run(caption)
    r.font.size, r.font.small_caps = Pt(10), True
    t = d.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for c, h in zip(t.rows[0].cells, header):
        shade(c, "D9D9D9")
        c.paragraphs[0].add_run(h).bold = True
    for row in rows:
        for c, v in zip(t.add_row().cells, row):
            c.paragraphs[0].add_run(str(v))
    for row in t.rows:
        for c in row.cells:
            for p in c.paragraphs:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.space_after = Pt(2)
                for r in p.runs:
                    r.font.size = Pt(10)
    d.add_paragraph()
    return t


def figure(d, path, caption, width=6.0):
    LOG["figs"].append(caption)
    d.add_picture(str(path), width=Inches(width))
    d.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    d.paragraphs[-1].paragraph_format.keep_with_next = True
    p = para(d, caption, italic=True, size=10, align=WD_ALIGN_PARAGRAPH.CENTER)
    return p


def code_block(d, path):
    para(d, str(path.relative_to(ROOT)), bold=True)
    for line in path.read_text().splitlines():
        p = d.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.space_before = Pt(0)
        r = p.add_run(line if line else " ")
        r.font.name, r.font.size = "Courier New", Pt(7.5)


def ablation_rows():
    out = []
    for _, r in ABL.iterrows():
        out.append([r.features, r.model, f"{r.cv_macro_f1:.3f}", pct(r.accuracy), f"{r.macro_f1:.3f}"])
    return out


def per_class_rows():
    return [[c, f"{REPORT[c]['precision']:.3f}", f"{REPORT[c]['recall']:.3f}",
             f"{REPORT[c]['f1-score']:.3f}", int(REPORT[c]["support"])]
            for c in ("Highly Fresh", "Fresh", "Not Fresh")]


def splitb_rows():
    return [[f"{r['train']} ({r['n_train']})", f"{r['test']} ({r['n_test']})", r["model"],
             pct(r["accuracy"]), f"{r['macro_f1']:.3f}", pct(r["majority_baseline"])] for r in B]


FEATURE_ROWS = [
    ["Colour (27)", "Mean, SD and skewness of H, S and V in the whole eye, the iris ring and the pupil",
     "Fading, reddening and clouding of the eye"],
    ["Texture, GLCM (4)", "Contrast, correlation, energy, homogeneity on 32 grey levels, distance 1, "
     "averaged over 0, 45, 90 and 135 degrees", "Cloudiness and surface roughness [7]"],
    ["Texture, LBP (10)", "Uniform LBP histogram, P = 8, R = 1, inside the eye mask", "Local micro-texture [8]"],
    ["Shape (2)", "Pupil circularity (4 pi A / P squared) and pupil-to-eye area ratio", "Pupil deformation"],
]

LIMITATIONS = [
    f"Each freshness class was photographed on its own days (Highly fresh on 14, 15 Oct and 10, 11 Nov 2019, "
    f"Fresh on 16, 17 Oct and 12, 13 Nov, Not fresh on 18, 19 Oct and 14, 15 Nov). Freshness and capture "
    f"session are therefore confounded, and the batch experiment shows the model does not transfer across "
    f"sessions.",
    "Images from the same capture second were treated as one group. The dataset has no fish ID, so the same "
    "fish photographed on different days can still appear on both sides of the split.",
    "The dataset page does not give the camera, resolution or lighting, so no claim is made about market "
    "conditions or other cameras.",
    f"Segmentation was audited by eye on {AUDIT['n']} images by one person; the audit is a rough check, "
    f"not a measured segmentation accuracy.",
]


# ------------------------------------------------------------------ report
def build_report(pages=None):
    pages = pages or {}
    for k in LOG:
        LOG[k].clear()
    d = new_doc()
    first = d.add_paragraph()
    add_cover(d, first, "A Project Report Submitted in Fulfillment of the Requirements for CSC566 Image "
                        "Processing", "[DATE]", page_break=False)
    first._p.getparent().remove(first._p)
    d.add_section(WD_SECTION.NEW_PAGE)          # front matter: contents and lists
    front = d.add_paragraph()
    d.add_section(WD_SECTION.NEW_PAGE)          # body

    heading(d, "1. Introduction and problem statement", 1)
    para(d, "Buyers usually judge fish freshness by eye, and the result depends on experience [2, 3]. The "
            "appearance of a fish eye changes with storage time [2], so a photograph of the eye can carry "
            "freshness information. This project builds an image processing pipeline that grades "
            "a photograph of the eye of the short mackerel Rastrelliger faughni into three classes: highly "
            "fresh (day 1 to 2), fresh (day 3 to 4) and not fresh (day 5 to 6).")
    para(d, "The scope is deliberately narrow: one species, one body part and three classes, so every step "
            "(preprocessing, segmentation, colour and texture features, classifier) can be shown and "
            "explained. Handcrafted features on the full Freshness of the Fish Eyes (FFE) dataset have been "
            "studied before [2], so this work is not the first on the topic. Its contribution is a focused "
            "single-species pipeline with eye segmentation, a feature ablation, a check of how far the "
            "result depends on capture conditions, and a prototype that shows each step.")

    heading(d, "2. Objectives", 1)
    bullets(d, [
        "To preprocess and segment the eye region (pupil and iris) of Rastrelliger faughni images so that "
        "features come from the eye and not the background.",
        "To extract HSV colour statistics, GLCM and LBP texture features and pupil shape features, and to "
        "measure what each feature group adds.",
        "To train and compare SVM, KNN and Random Forest classifiers and report accuracy, macro F1 and a "
        "confusion matrix on unseen test images.",
    ], "List Number")

    heading(d, "3. Dataset", 1)
    para(d, f"The project uses the Rastrelliger faughni subset of the Freshness of the Fish Eyes (FFE) dataset "
            f"[1], introduced by Prasetyo et al. [6] (Mendeley Data, DOI 10.17632/xzyx7pbr3w.1, version 1, "
            f"CC BY 4.0). The full dataset has eight species; this subset has {N} cropped eye images. The "
            f"counts below were taken from the downloaded class folders.")
    bcnt = R["batch_counts"]
    table(d, "Rastrelliger faughni Subset of the FFE Dataset", ["Class", "Storage time", "Images", "Oct 2019 batch", "Nov 2019 batch"],
          [[c, t, R["class_counts"][c], bcnt["Oct"][c], bcnt["Nov"][c]]
           for c, t in (("Highly Fresh", "Day 1 to 2"), ("Fresh", "Day 3 to 4"), ("Not Fresh", "Day 5 to 6"))])
    para(d, f"File names hold the capture date and time (for example IMG_20191110_055538_3.jpg). Several "
            f"images share the same second and differ only by a suffix, which means they are crops or burst "
            f"shots from the same photograph. These were grouped, giving {R['n_groups']} capture groups, and a "
            f"whole group always stays on one side of a train and test split. The dates also show that every "
            f"class was shot on its own two days in each month. This matters for the evaluation in Section 6.")
    figure(d, ROOT / "images" / "media" / "samples.png",
           "Figure 1. Labelled sample images from the dataset [1], two per class.", 4.3)

    heading(d, "4. Methodology", 1)
    figure(d, FLOW, "Figure 2. Workflow as implemented. Feature extraction and classification "
                                     "are highlighted.", 6.4)
    para(d, "Training and test images go through exactly the same steps, implemented once as MATLAB "
            "functions (preprocessImage, segmentEye, extractFeatures) and used by both the experiments and "
            "the prototype.")
    heading(d, "4.1 Preprocessing", 2)
    para(d, "Each image is resized to 256 x 256 pixels, filtered with a 5 x 5 median filter to remove noise, "
            "and converted to HSV and grayscale. CLAHE [9] (adapthisteq, clip limit 0.01, 8 x 8 tiles) is applied to the V "
            "(brightness) channel only, which evens out lighting while leaving hue and saturation unchanged.")
    heading(d, "4.2 Eye segmentation", 2)
    para(d, "The proposal located the whole eye first with a Hough circle transform. In testing, a single "
            "Hough pass often locked onto the eye socket or onto the pupil, because the image contains several "
            "concentric circles. The implemented method therefore finds the pupil first and then the eye:")
    bullets(d, [
        "Pupil: circular Hough transform (imfindcircles) for dark circles of radius 7% to 25% of the image "
        "near the centre. Of the 15 strongest candidates, the one with the strongest edge (the largest "
        "brightness step from inside the circle to a thin ring just outside it) is taken as the pupil. If no candidate is "
        "found, Otsu thresholding, morphological opening and closing, and the largest dark region near the "
        "centre are used instead.",
        "Eye: a second Hough transform searches for bright and dark circles concentric with the pupil (centre "
        "within half a pupil radius) with radius 1.3 to 2.6 times the pupil radius, and keeps the one with "
        "the strongest edge, which is the outer edge of the iris ring. If none is found, the eye radius is set to 1.8 times the pupil radius.",
        "Pupil mask: Otsu thresholding inside the eye circle keeps the real outline of the dark pupil for the "
        "shape features. If the threshold does not isolate it, the Hough pupil circle is used.",
    ])
    para(d, f"Over all {N} images, the pupil was found by Hough in {pupil_hough} and by the Otsu fallback in "
            f"{N - pupil_hough}; the eye circle came from Hough in {eye_hough} and from the radius fallback in "
            f"{N - eye_hough}. No image failed completely.")
    heading(d, "4.3 Feature extraction", 2)
    para(d, "Forty-three features are extracted from each segmented image. Colour statistics are computed "
            "separately in the whole eye, the iris ring (eye minus pupil) and the pupil, because cloudiness "
            "shows mainly in the pupil and discolouration in the iris.")
    table(d, "Extracted Features", ["Group (count)", "Features", "What it captures"], FEATURE_ROWS)
    heading(d, "4.4 Classification", 2)
    para(d, "Features are standardised with the mean and standard deviation of the training data only; the "
            "scaling is refitted inside every cross-validation fold. Three classifiers from the Statistics and "
            "Machine Learning Toolbox are compared: SVM with RBF kernel (fitcecoc, one-versus-one, balanced "
            "class weights; box constraint 0.1 to 100, kernel scale sqrt(43), 10 or sqrt(10)), KNN (fitcknn, "
            "k from 3 to 15, equal or inverse-distance weights) and Random Forest (TreeBagger, uniform class "
            "prior, 200 or 500 trees, minimum leaf size 1 or 5). Hyperparameters are chosen "
            "by grid search with 5-fold stratified grouped cross-validation on the training set, scored by "
            "macro F1. The test set is used once, after model selection.")
    heading(d, "4.5 Evaluation design", 2)
    bullets(d, [
        f"Split A (grouped random split): stratified 80/20 split by capture group, {A['n_train']} training "
        f"and {A['n_test']} test images. Used for the model comparison, the feature ablation (colour only, "
        f"colour plus texture, all features) and the confusion matrix. Repeated with five random seeds for "
        f"the SVM to show how much the score moves.",
        "Split B (batch split): train on the November 2019 images and test on the October 2019 images, and "
        "the reverse. Because each class was shot on separate days, this tests whether the model recognises "
        "freshness or the conditions of a capture session.",
        "Confound check: inside each class, an SVM is trained to tell the October batch from the November "
        "batch. High accuracy means the features carry strong session information.",
        f"Baseline: always predicting the most frequent training class ({pct(A['majority_baseline'])} on the "
        f"Split A test set).",
    ])

    heading(d, "5. Implementation and prototype", 1)
    table(d, "MATLAB Files of the System", ["File", "Purpose"], [
        ["matlab/preprocessImage.m", "Step 1: resize, median filter, HSV and grayscale, CLAHE"],
        ["matlab/segmentEye.m", "Step 2: pupil and eye circles (Hough with Otsu fallbacks), pupil mask"],
        ["matlab/extractFeatures.m", "Step 3: 43 colour, texture and shape features"],
        ["matlab/processImage.m", "Runs steps 1 to 3 for one image"],
        ["matlab/run_all.m", "Feature table, splits, grid search, ablation, batch experiment, figures"],
        ["matlab/FreshnessApp.m", "Prototype app"],
        ["results/matlab/", "features.csv, results.json, ablation_splitA.csv, splitB.csv"],
        ["models/svm_matlab.mat", "Selected SVM (all features) trained on the Split A training set"],
    ])
    para(d, "The system was built and run in MATLAB R2026b (MATLAB Online) with the Image Processing Toolbox and "
            "the Statistics and Machine Learning Toolbox. run_all.m produces every result and figure in this "
            "report in about four minutes. The prototype is started with: FreshnessApp. On the first tab the "
            "user picks one of the held-out test images (or loads a cropped eye photo). The app shows the resized image, the CLAHE result, the "
            "segmentation overlay with the method used, the 43 feature values and the predicted class, and "
            "warns when a fallback segmentation step was used. The second tab shows the test accuracy, macro "
            "F1, confusion matrix, ablation and the batch-split results.")
    figure(d, FIG / "sample_outputs.png", "Figure 3. Sample inputs and outputs on held-out test images: input, "
                                          "CLAHE result, segmentation (green eye circle, red pupil) and "
                                          "prediction (true class in the first column).", 3.4)

    figure(d, FIG / "app_grade.jpg", "Figure 4. The MATLAB prototype (FreshnessApp) grading a held-out test "
                                     "image: each pipeline step, the feature values and the prediction.", 6.2)
    figure(d, FIG / "app_results.jpg", "Figure 5. The results tab of the prototype.", 6.2)

    heading(d, "6. Results", 1)
    heading(d, "6.1 Segmentation check", 2)
    para(d, f"A random sample of {AUDIT['n']} segmented images was inspected by eye. The pupil outline was "
            f"acceptable in {AUDIT['pupil_ok']}, the eye circle in {AUDIT['eye_ok']}, and both in "
            f"{AUDIT['both_ok']}. Typical errors were an eye circle that also covers skin around the eye, and a "
            f"pupil mask that follows a reflection or a dark iris edge. The audit list is saved in "
            f"results/matlab/segmentation_audit_sample.csv.")
    figure(d, FIG / "segmentation_samples.png", "Figure 6. Segmentation on random images, one row per class "
                                                "(highly fresh, fresh, not fresh).", 6.2)
    heading(d, "6.2 Model comparison and feature ablation (Split A)", 2)
    table(d, "Model Comparison and Feature Ablation (Split A)", ["Features", "Model", "CV macro F1", "Test accuracy", "Test macro F1"], ablation_rows())
    para(d, f"The SVM with all 43 features had the best cross-validation score and was selected. On the "
            f"{A['n_test']} unseen test images it reached {pct(SVM.accuracy)} accuracy and a macro F1 of "
            f"{SVM.macro_f1:.3f}, against a majority-class baseline of {pct(A['majority_baseline'])}. "
            f"{TARGET_TXT} Over five different random grouped splits the SVM scored "
            f"{pct(SEEDS['accuracy']['mean'])} (SD {100 * SEEDS['accuracy']['sd']:.1f} points) accuracy and "
            f"{SEEDS['macro_f1']['mean']:.3f} macro F1.")
    para(d, f"{ABL_TXT} Earlier work also found colour statistics to be the strongest single feature group "
            f"[2]. Across the three feature sets, {BEST_TXT}; {WORST_TXT}.")
    figure(d, FIG / "ablation.png", "Figure 7. Test macro F1 by feature set and model, Split A.", 5.2)
    table(d, "Per-Class Results of the SVM (Split A)", ["Class", "Precision", "Recall", "F1", "Test images"], per_class_rows())
    figure(d, FIG / "cm_splitA_svm.png", "Figure 8. Confusion matrix of the selected SVM on the Split A test "
                                         "set.", 3.6)
    para(d, f"{CLS_BEST} eyes were recognised best (F1 {CLS_F1[CLS_BEST]:.2f}) and {CLS_WORST} eyes worst "
            f"(F1 {CLS_F1[CLS_WORST]:.2f}). Figure 8 shows where the errors fall between the three grades.")
    heading(d, "6.3 Batch split (Split B) and confound check", 2)
    table(d, "Results When Training and Testing on Different Months (Split B)", ["Train batch (n)", "Test batch (n)", "Model", "Accuracy", "Macro F1", "Majority baseline"],
          splitb_rows())
    para(d, f"When the model is trained on one month and tested on the other, accuracy falls to between "
            f"{pct(b_min)} and {pct(b_max)}, close to chance for three classes and far below Split A. "
            f"Figure 9 shows how the SVM predictions on the new batch are spread over the classes. Inside a single class, the same features tell the October batch from "
            f"the November batch with at least {pct(bc_min)} accuracy.")
    d.add_picture(str(FIG / "cm_splitB_Nov_to_Oct.png"), width=Inches(3.0))
    d.add_picture(str(FIG / "cm_splitB_Oct_to_Nov.png"), width=Inches(3.0))
    LOG["figs"].append("Figure 9. SVM confusion matrices for the batch split.")
    para(d, "Figure 9. SVM confusion matrices for the batch split.", italic=True, size=9.5,
         align=WD_ALIGN_PARAGRAPH.CENTER)

    heading(d, "7. Discussion", 1)
    para(d, f"The two splits answer different questions. Split A asks whether the pipeline can grade new photos "
            f"taken in the same sessions as the training photos, and the answer is yes, at about "
            f"{pct(SEEDS['accuracy']['mean'])}. Split B asks whether it can grade photos from a new session, "
            f"and the answer is no. Since each class was always photographed on its own days, a part of what "
            f"the classifier learns in Split A is likely the look of each session (light, white balance, "
            f"background, the batch of fish) rather than freshness alone. The Split A accuracy should "
            f"therefore be read as an upper bound, not as expected performance on new fish.")
    para(d, "Earlier results on the full FFE dataset (77.56% for fused handcrafted features with LightGBM [2] "
            "and 85.99% for an optimised deep model [4]) pool all eight species and use different splits, so "
            "they are not directly comparable with the numbers here. It is not known from those reports "
            "whether they would show the same session effect.")
    para(d, "Limitations:", bold=True)
    bullets(d, LIMITATIONS)
    para(d, "Changes from the proposal: the segmentation order was changed to pupil first (Section 4.2); shape "
            "features were computed for all images because every image produced a pupil mask; colour "
            "statistics were split into eye, iris and pupil regions; and the batch split and confound check "
            "were added after the capture dates were found in the file names.")

    heading(d, "8. Conclusion", 1)
    para(d, f"The project built a complete, explainable pipeline for grading Rastrelliger faughni eye images: "
            f"CLAHE preprocessing, a two-stage Hough segmentation of pupil and eye, 43 colour, texture and shape "
            f"features, and an RBF SVM chosen by grouped cross-validation. On unseen images from the same "
            f"capture sessions it reached {pct(SVM.accuracy)} accuracy and {SVM.macro_f1:.3f} macro F1, well "
            f"above the {pct(A['majority_baseline'])} baseline. "
            f"On images from a different capture month it fell to {pct(b_min)} to {pct(b_max)}, close to chance, "
            f"because freshness and capture session are confounded in this dataset. Future work needs images where every freshness grade is "
            f"photographed in the same session, ideally the same fish followed over days under fixed lighting, "
            f"before the result can be trusted on new fish.")

    heading(d, "References", 1)
    for i, r in enumerate(REFS, 1):
        para(d, f"[{i}] {r}", size=10)

    d.add_page_break()
    heading(d, "Appendix A. Source code", 1)
    para(d, "preprocessImage.m, segmentEye.m and extractFeatures.m hold the per-image steps, each matching "
            "one box of the flowchart, and processImage.m runs them in order. run_all.m builds the feature "
            "table for all images, runs the grid searches, splits, ablation and batch experiment, and saves "
            "the figures, results and the trained SVM. FreshnessApp.m is the prototype, which calls the same "
            "functions and the saved SVM.")
    for f in ("matlab/preprocessImage.m", "matlab/segmentEye.m", "matlab/extractFeatures.m",
              "matlab/processImage.m", "matlab/run_all.m", "matlab/FreshnessApp.m"):
        code_block(d, ROOT / f)
    front_matter(d, front, pages)
    front._p.getparent().remove(front._p)
    page_numbers(d)
    return d


ABBREVIATIONS = [
    ("CLAHE", "Contrast-Limited Adaptive Histogram Equalisation"), ("CV", "Cross-Validation"),
    ("FFE", "Freshness of the Fish Eyes (dataset)"), ("GLCM", "Grey-Level Co-occurrence Matrix"),
    ("HSV", "Hue, Saturation, Value (colour space)"), ("KNN", "K-Nearest Neighbours"),
    ("LBP", "Local Binary Pattern"), ("RBF", "Radial Basis Function"), ("SD", "Standard Deviation"),
    ("SVM", "Support Vector Machine"),
]


def front_matter(d, anchor, pages):
    """Table of contents, list of figures, list of tables and abbreviations, one page each."""
    def title(text):
        p = anchor.insert_paragraph_before("")
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(18)
        r = p.add_run(text)
        r.bold, r.font.size = True, Pt(16)

    def entry(text, page, indent=0.0, dots=True):
        p = anchor.insert_paragraph_before("")
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf = p.paragraph_format
        pf.left_indent, pf.space_after = Inches(indent), Pt(4)
        pf.tab_stops.add_tab_stop(Inches(6.4), WD_TAB_ALIGNMENT.RIGHT,
                                  WD_TAB_LEADER.DOTS if dots else WD_TAB_LEADER.SPACES)
        p.add_run(f"{text}\t{page}").font.size = Pt(11)

    def page_break():
        anchor.insert_paragraph_before("").add_run().add_break(WD_BREAK.PAGE)

    title("Table of Contents")
    for level, text in LOG["toc"]:
        entry(text, pages.get(("h", text), ""), indent=0.0 if level == 1 else 0.3)
    page_break()
    title("List of Figures")
    for cap in LOG["figs"]:
        entry(cap.split(". ", 1)[0] + ".  " + cap.split(". ", 1)[1].rstrip("."), pages.get(("f", cap), ""),
              dots=False)
    page_break()
    title("List of Tables")
    for i, cap in enumerate(LOG["tabs"]):
        entry(f"Table {ROMAN[i]}.  {cap}", pages.get(("t", cap), ""), dots=False)
    page_break()
    title("List of Abbreviations")
    for ab, full in ABBREVIATIONS:
        p = anchor.insert_paragraph_before("")
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.tab_stops.add_tab_stop(Inches(1.2))
        p.add_run(f"{ab}\t{full}").font.size = Pt(11)


def page_numbers(d):
    """Cover: none; front matter: i, ii, ...; body: 1, 2, ... (centred at the bottom)."""
    for i, sect in enumerate(d.sections):
        sect.footer.is_linked_to_previous = False
        p = sect.footer.paragraphs[0]
        for r in list(p.runs):
            r._r.getparent().remove(r._r)
        if i == 0:
            continue
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        fld = p._p.makeelement(qn("w:fldSimple"), {qn("w:instr"): "PAGE"})
        r = p._p.makeelement(qn("w:r"), {})
        t = p._p.makeelement(qn("w:t"), {})
        t.text = "1"
        r.append(t)
        fld.append(r)
        p._p.append(fld)
        sp = sect._sectPr
        sp.append(sp.makeelement(qn("w:pgNumType"), {qn("w:fmt"): "lowerRoman" if i == 1 else "decimal",
                                                     qn("w:start"): "1"}))


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def find_pages(pdf):
    """Body page numbers of headings, figure captions and table captions, from a built PDF."""
    texts = [_norm(p.get_text()) for p in pymupdf.open(pdf)]
    start = max(i for i, t in enumerate(texts) if "listofabbreviations" in t) + 1
    out, cur = {}, start
    for level, text in LOG["toc"]:
        for i in range(cur, len(texts)):
            if _norm(text) in texts[i]:
                out[("h", text)], cur = i - start + 1, i
                break
    for key, items in (("f", LOG["figs"]), ("t", LOG["tabs"])):
        for cap in items:
            k = _norm(cap)[:40]
            for i in range(start, len(texts)):
                if k in texts[i]:
                    out[(key, cap)] = i - start + 1
                    break
    return out


def save_report():
    tmp = Path(tempfile.mkdtemp())
    build_report().save(tmp / "pass1.docx")
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(tmp), str(tmp / "pass1.docx")],
                   check=True, capture_output=True)
    pages = find_pages(tmp / "pass1.pdf")
    missing = [t for _, t in LOG["toc"] if ("h", t) not in pages]
    out = ROOT / "final_report" / "CSC566_Final_Report.docx"
    build_report(pages).save(out)
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(out.parent), str(out)],
                   check=True, capture_output=True)
    print("saved", out, "| headings without a page:", missing)


# ------------------------------------------------------------------ slides
NAVY, GREY = PRGB(0x1F, 0x2D, 0x3D), PRGB(0x4A, 0x5A, 0x6A)


def build_slides():
    prs = Presentation()
    prs.slide_width, prs.slide_height = PI(13.333), PI(7.5)
    blank = prs.slide_layouts[6]

    def slide(title, lines=(), img=None, img_w=6.2, img_left=None, notes=None, img_h=None):
        s = prs.slides.add_slide(blank)
        bar = s.shapes.add_shape(1, 0, 0, prs.slide_width, PI(0.18))  # 1 = rectangle
        bar.fill.solid(); bar.fill.fore_color.rgb = NAVY; bar.line.fill.background()
        tb = s.shapes.add_textbox(PI(0.6), PI(0.4), PI(12), PI(0.9)).text_frame
        tb.text = title
        r = tb.paragraphs[0].runs[0]
        r.font.size, r.font.bold, r.font.color.rgb = PPt(30), True, NAVY
        if lines:
            w = 12 if img is None else 12.1 - img_w - 0.4
            tf = s.shapes.add_textbox(PI(0.6), PI(1.5), PI(w), PI(5.5)).text_frame
            tf.word_wrap = True
            for i, ln in enumerate(lines):
                p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                p.text = ln
                p.space_after = PPt(10)
                p.runs[0].font.size, p.runs[0].font.color.rgb = PPt(19), GREY
        if img:
            left = img_left if img_left is not None else (13.333 - img_w - 0.5 if lines else (13.333 - img_w) / 2)
            if img_h:
                s.shapes.add_picture(str(img), PI(left), PI(1.4), height=PI(img_h))
            else:
                s.shapes.add_picture(str(img), PI(left), PI(1.5), width=PI(img_w))
        if notes:
            s.notes_slide.notes_text_frame.text = notes
        return s

    s = slide(TITLE, ["Group Phishr, A4CDCS2306B, CSC566 Image Processing", "Lecturer: Ts. Dr. Zaaba bin Ahmad"] +
              [f"{n} ({sid})" for n, sid in MEMBERS])
    slide("Problem and objectives", [
        "Freshness of fish is judged by eye, which depends on experience",
        "Task: grade a Rastrelliger faughni eye photo as highly fresh (day 1 to 2), fresh (day 3 to 4) "
        "or not fresh (day 5 to 6)",
        "1. Segment the pupil and eye so features come from the eye only",
        "2. Extract colour, texture and shape features and test what each adds",
        "3. Compare SVM, KNN and Random Forest on unseen images",
    ])
    slide("Dataset", [
        f"Freshness of the Fish Eyes (FFE), Mendeley Data, CC BY 4.0 [1]",
        f"Rastrelliger faughni subset: {N} images",
        "Highly fresh 336, fresh 216, not fresh 217",
        f"Burst shots grouped by capture time: {R['n_groups']} groups",
        "Two capture batches: October and November 2019",
        "Each class shot on its own days",
    ], img=ROOT / "images" / "media" / "samples.png", img_w=5.0)
    slide("Workflow", img=FLOW, img_w=12.2)
    slide("Preprocessing and segmentation", [
        "Resize 256 x 256, median 5x5, HSV and grayscale, CLAHE on V",
        "Pupil: imfindcircles, strongest-edge candidate; Otsu fallback",
        "Eye: concentric imfindcircles circle, 1.3 to 2.6 x pupil radius",
        f"Hough found pupil in {pupil_hough}/{N}, eye in {eye_hough}/{N}",
        f"Visual check of {AUDIT['n']}: both outlines acceptable in {AUDIT['both_ok']}",
    ], img=FIG / "segmentation_samples.png", img_w=6.4)
    slide("Features and classifiers", [
        "Colour (27): mean, SD, skewness of H, S, V in eye, iris ring and pupil",
        "Texture (14): GLCM contrast, correlation, energy, homogeneity; LBP histogram",
        "Shape (2): pupil circularity, pupil-to-eye area ratio",
        "Standardised on training data only",
        "SVM (RBF), KNN, Random Forest (MATLAB Statistics and ML Toolbox)",
        "Grid search with 5-fold grouped CV, scored by macro F1",
    ])
    slide("Results: grouped random split", [
        f"Selected: SVM, all features",
        f"Test accuracy {pct(SVM.accuracy)}, macro F1 {SVM.macro_f1:.3f}",
        f"Majority baseline {pct(A['majority_baseline'])}",
        f"Five seeds: {pct(SEEDS['accuracy']['mean'])} +/- {100 * SEEDS['accuracy']['sd']:.1f}",
        f"Best class: {CLS_BEST} (F1 {CLS_F1[CLS_BEST]:.2f}); weakest: {CLS_WORST} (F1 {CLS_F1[CLS_WORST]:.2f})",
    ], img=FIG / "cm_splitA_svm.png", img_w=5.2)
    slide("Feature ablation", [
        f"SVM: colour only {pct(svm_acc['Colour only'])}, + texture {pct(svm_acc['Colour + texture'])}, "
        f"all {pct(svm_acc['All (+ shape)'])}",
        f"Spread across 5 seeds: {SEED_SD:.1f} points",
        BEST_TXT[0].upper() + BEST_TXT[1:],
    ], img=FIG / "ablation.png", img_w=7.0)
    slide("Results: train on one month, test on the other", [
        f"Accuracy falls to {pct(b_min)} to {pct(b_max)}, close to chance",
        "Far below the grouped random split",
        f"Within a class, features tell October from November with at least {pct(bc_min)} accuracy",
        "So part of the random-split score is session appearance, not freshness",
    ], img=FIG / "cm_splitB_Nov_to_Oct.png", img_w=5.0)
    slide("Prototype demo", [
        "MATLAB app: >> FreshnessApp",
        "Pick a held-out test image or load a photo",
        "Shows resized image, CLAHE, segmentation overlay, 43 features, predicted class",
        "Results tab: accuracy, macro F1, confusion matrix, ablation, batch split",
    ], img=FIG / "app_grade.jpg", img_w=6.6)
    slide("Conclusion", [
        f"Complete explainable pipeline: {pct(SVM.accuracy)} accuracy on unseen images from the same sessions",
        "Colour statistics of the segmented eye are the core features",
        "Does not transfer to a new capture month: freshness and session are confounded in the data",
        "Next: photograph all grades in each session, same fish over days, fixed lighting",
    ])
    slide("References", [f"[{i}] {r}" for i, r in enumerate(REFS[:6], 1)])
    for p in prs.slides[-1].shapes[1].text_frame.paragraphs:
        p.runs[0].font.size = PPt(12)
    prs.save(REP / "CSC566_Slides.pptx")


if __name__ == "__main__":
    save_report()
    build_slides()   # the paper is built in the IEEE template by build_ieee_paper.py
    print("built report, paper and slides in", REP)
