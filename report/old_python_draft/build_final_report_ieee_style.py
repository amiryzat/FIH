"""Builds the final report: the cover page and table layout of the group's previous report
("Final report template.pdf"), front matter (table of contents, lists of figures, tables and
abbreviations), the body in the IEEE two-column layout, and the source code as an appendix.

Plain black and white. Every number is read from results/matlab/results.json.
Run:  .venv/bin/python report/build_final_report.py
Page numbers in the contents and lists are found by building the report twice: the first
build is converted to PDF and searched for each heading and caption.
"""
import copy
import json
import re
import subprocess
import tempfile
from pathlib import Path

import pymupdf
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

from build_ieee_paper import (A, AUDIT, B, BEST_CV, CLS_BEST, CLS_F1, CLS_WORST, FIGM, MEMBERS, N, R,
                              REFS, REPORT, ROOT, SEEDS, SEED_SD, SVM, TITLE, Body, b_max, b_min,
                              bc_min, clear_runs, crop_rows, eye_hough, load_template, pct, pupil_hough,
                              setup_front, svm_acc)

REP = ROOT / "report"
FIG = REP / "figures"
LECTURER = "TS. DR. ZAABA BIN AHMAD"
SUBMISSION_DATE = "[DATE]"
GROUP = "5B"
CLASSES = ("Highly Fresh", "Fresh", "Not Fresh")
ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"]
TEXT_W = 7.03  # inches between margins (A4, template margins)

ABBREVIATIONS = [
    ("CLAHE", "Contrast-Limited Adaptive Histogram Equalisation"),
    ("CSC566", "Image Processing (course code)"),
    ("CV", "Cross-Validation"),
    ("F1", "Harmonic mean of precision and recall"),
    ("FFE", "Freshness of the Fish Eyes (dataset)"),
    ("GLCM", "Grey-Level Co-occurrence Matrix"),
    ("HSV", "Hue, Saturation, Value (colour space)"),
    ("IEEE", "Institute of Electrical and Electronics Engineers"),
    ("KNN", "K-Nearest Neighbours"),
    ("LBP", "Local Binary Pattern"),
    ("RBF", "Radial Basis Function"),
    ("RF", "Random Forest"),
    ("SD", "Standard Deviation"),
    ("SVM", "Support Vector Machine"),
]


# ------------------------------------------------------------------ small helpers
def run(p, text, bold=False, italic=False, size=None, caps=False):
    r = p.add_run(text)
    r.bold, r.italic = bold, italic
    r.font.name = "Times New Roman"
    r._r.rPr.rFonts.set(qn("w:cs"), "Times New Roman")
    if size:
        r.font.size = Pt(size)
    if caps:
        r.font.all_caps = True
    return r


def centred(anchor, text="", bold=False, size=12, space_after=6, italic=False):
    p = anchor.insert_paragraph_before("", style="Normal")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(space_after)
    if text:
        run(p, text, bold=bold, size=size, italic=italic)
    return p


def borders(tbl, shade_header=None):
    """Single black lines on every cell edge; optional grey header row (cover table)."""
    tblPr = tbl._tbl.tblPr
    b = tblPr.makeelement(qn("w:tblBorders"), {})
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        b.append(b.makeelement(qn(f"w:{side}"), {qn("w:val"): "single", qn("w:sz"): "4",
                                                 qn("w:space"): "0", qn("w:color"): "000000"}))
    tblPr.append(b)
    if shade_header:
        for c in tbl.rows[0].cells:
            tcPr = c._tc.get_or_add_tcPr()
            tcPr.append(tcPr.makeelement(qn("w:shd"), {qn("w:val"): "clear", qn("w:color"): "auto",
                                                       qn("w:fill"): shade_header}))


def section_break(anchor, sect_template, num_fmt=None, start=None, cols=1):
    """Paragraph ending a section, based on a copy of the template's page settings."""
    p = anchor.insert_paragraph_before("", style="Normal")
    sp = copy.deepcopy(sect_template)
    for tag in ("w:footerReference", "w:headerReference", "w:titlePg", "w:pgNumType", "w:cols"):
        for el in sp.findall(qn(tag)):
            sp.remove(el)
    t = sp.find(qn("w:type"))
    if t is None:
        t = sp.makeelement(qn("w:type"), {})
        sp.insert(0, t)
    t.set(qn("w:val"), "nextPage")
    if num_fmt:
        attrs = {qn("w:fmt"): num_fmt}
        if start:
            attrs[qn("w:start")] = str(start)
        sp.append(sp.makeelement(qn("w:pgNumType"), attrs))
    sp.append(sp.makeelement(qn("w:cols"), {qn("w:num"): str(cols), qn("w:space"): "720"}))
    p._p.get_or_add_pPr().append(sp)
    return p


def page_number_footer(footer):
    """Centred PAGE field, the only footer content (as in the template report)."""
    for p in footer.paragraphs[1:]:
        p._p.getparent().remove(p._p)
    p = footer.paragraphs[0]
    clear_runs(p)
    for el in p._p.findall(qn("w:fldSimple")):
        p._p.remove(el)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fld = p._p.makeelement(qn("w:fldSimple"), {qn("w:instr"): "PAGE"})
    r = p._p.makeelement(qn("w:r"), {})
    t = p._p.makeelement(qn("w:t"), {})
    t.text = "1"
    r.append(t)
    fld.append(r)
    p._p.append(fld)


def dotted_entry(anchor, left, page, indent=0.0, italic=False, size=10):
    p = anchor.insert_paragraph_before("", style="Normal")
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.left_indent = Inches(indent)
    pf.space_after = Pt(4)
    pf.tab_stops.add_tab_stop(Inches(TEXT_W - 0.4), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
    run(p, left, italic=italic, size=size)
    run(p, f"\t{page}", italic=italic, size=size)
    return p


def plain_entry(anchor, left, page, size=10):
    p = anchor.insert_paragraph_before("", style="Normal")
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.space_after = Pt(1)
    pf.left_indent = Inches(1.1)
    pf.first_line_indent = Inches(-0.8)
    pf.right_indent = Inches(0.4)
    pf.tab_stops.add_tab_stop(Inches(TEXT_W - 0.6), WD_TAB_ALIGNMENT.RIGHT)
    run(p, f"{left}\t{page}", size=size)


# ------------------------------------------------------------------ body with a record of headings
class ReportBody(Body):
    """Body that also records headings, figure captions and table captions in order."""

    def __init__(self, doc, anchor):
        super().__init__(doc, anchor)
        self.toc, self.figs, self.tabs = [], [], []
        self.n1 = self.n2 = 0

    def h1(self, t):
        self.n1 += 1
        self.n2 = 0
        self.toc.append((1, f"{ROMAN[self.n1 - 1]}.", t))
        return super().h1(t)

    def h2(self, t):
        self.n2 += 1
        self.toc.append((2, f"{chr(64 + self.n2)}.", t))
        return super().h2(t)

    def figure(self, path, caption, width=3.3):
        self.figs.append(caption)
        super().figure(path, caption, width)

    def table(self, caption, header, rows, widths):
        self.tabs.append(caption)
        super().table(caption, header, rows, widths)

    def formula(self, title, lines):
        p = self.p("", "Body Text")
        run(p, title, bold=True, size=10)
        for ln in lines:
            self.p(ln, "bullet list")


# ------------------------------------------------------------------ numbers for the formulas
SUP = {c: int(REPORT[c]["support"]) for c in CLASSES}
TP = {c: round(REPORT[c]["recall"] * SUP[c]) for c in CLASSES}
PRED = {c: round(TP[c] / REPORT[c]["precision"]) if REPORT[c]["precision"] else 0 for c in CLASSES}
N_TEST = sum(SUP.values())
assert abs(sum(TP.values()) / N_TEST - SVM["accuracy"]) < 1e-9, "per-class counts do not match accuracy"
PARAMS = json.loads(SVM["best_params"])


def body(b):
    s = lambda c: c.lower()
    b.h1("Introduction")
    b.p("Freshness is one of the main quality factors of fish, and buyers at markets usually judge it by "
        "looking at the fish [2], [3]. The appearance of the eye changes with storage time [2], so a "
        "photograph of the eye can carry information about freshness. This project builds an image "
        "processing system in MATLAB that grades a photograph of the eye of the short mackerel "
        "Rastrelliger faughni into three classes, and shows every processing step so that the result can "
        "be explained.")
    b.h2("Problem Statement")
    b.p("Visual freshness grading depends on the experience of the person judging, and two buyers can grade "
        "the same fish differently. Published image-based work on fish eyes either pools many species or "
        "uses deep networks whose decisions are hard to explain [2], [4], [6]. There is no simple, "
        "step-by-step system for a single local species that shows how the eye is found, which colour and "
        "texture measurements are used and how reliable the result is on new photographs.")
    b.h2("Project Objectives")
    b.p("The project was developed to achieve the following objectives:")
    b.bullets([
        "To preprocess and segment the eye region (pupil and iris) of Rastrelliger faughni images so that "
        "features come from the eye and not the background.",
        "To extract HSV colour statistics, GLCM and LBP texture features and pupil shape features, and to "
        "measure what each feature group adds.",
        "To train and compare SVM, KNN and Random Forest classifiers and report accuracy, macro F1 and a "
        "confusion matrix on unseen test images.",
    ])
    b.h2("Project Scope")
    b.p(f"The system works on cropped eye photographs from the public Freshness of the Fish Eyes (FFE) "
        f"dataset [1] and uses only its Rastrelliger faughni subset of {N} images in three classes: highly "
        f"fresh (day 1 to 2), fresh (day 3 to 4) and not fresh (day 5 to 6). It is implemented in MATLAB "
        f"with the Image Processing Toolbox and the Statistics and Machine Learning Toolbox, and includes "
        f"a MATLAB app as a working prototype. Live camera capture, other species and other body parts "
        f"such as gills are outside the scope.")
    b.h2("Project Significance")
    b.p("Every step of the system can be shown and checked: the enhanced image, the segmented eye, the "
        "feature values and the final class. This makes it suitable for teaching and for checking why a "
        "decision was made. The project also tests the result more strictly than a plain random split, "
        "which shows how far the dataset itself limits what any model trained on it can claim.")

    b.h1("Model Design and Development")
    b.h2("System Architecture")
    b.p("The system is a set of MATLAB functions, one for each step of the flowchart, so that the "
        "experiment script and the prototype use exactly the same code. preprocessImage.m performs step "
        "1, segmentEye.m step 2 and extractFeatures.m step 3; processImage.m runs the three in order for "
        "one image. run_all.m builds the feature table for all images, runs the experiments and saves the "
        "results, figures and trained model, and FreshnessApp.m is the prototype application.")
    b.h2("Preprocessing and Segmentation")
    b.p("Each image is resized to 256 × 256 pixels, filtered with a 5 × 5 median filter and "
        "converted to HSV and grayscale. Contrast-limited adaptive histogram equalisation (CLAHE) [9] is "
        "applied to the V channel only, which evens out lighting while keeping hue and saturation.")
    b.p(f"Segmentation finds the pupil first and then the eye. The circular Hough transform (imfindcircles) "
        f"searches for dark circles near the image centre, and the candidate with the strongest edge, the "
        f"largest brightness step from inside the circle to a ring just outside it, is taken as the pupil. "
        f"A second Hough transform searches for circles concentric with the pupil and 1.3 to 2.6 times its "
        f"radius, the outer edge of the iris. If no pupil circle is found, Otsu thresholding with "
        f"morphological opening and closing and the largest central dark region are used; if no eye circle "
        f"is found, its radius is set to 1.8 times the pupil radius. The pupil outline is refined by a "
        f"second Otsu threshold inside the eye. Hough found the pupil in {pupil_hough} of {N} images and the "
        f"eye circle in {eye_hough}.")
    b.h2("Features and Parameters")
    b.p("Forty-three features are extracted from each segmented image. Colour statistics are computed "
        "separately in the whole eye, the iris ring and the pupil, because clouding shows mainly in the "
        "pupil and discolouration in the iris. Texture uses the grey-level co-occurrence matrix (GLCM) [7] "
        "and a rotation-invariant uniform local binary pattern (LBP) histogram [8]. Pupil circularity C is "
        "computed from the pupil area A and perimeter P:")
    b.equation([("C = 4πA / P²", False)])
    b.table("Extracted Features",
            ["Group", "Features", "No."],
            [["Colour", "Mean, SD, skewness of H, S, V in eye, iris and pupil", 27],
             ["GLCM", "Contrast, correlation, energy, homogeneity", 4],
             ["LBP", "Uniform rotation-invariant histogram", 10],
             ["Shape", "Pupil circularity, pupil-to-eye area ratio", 2]],
            [0.6, 2.2, 0.4])
    b.p("Table II lists the main parameters of the pipeline and the values used. Classifier settings were "
        "chosen by grid search on the training data only.")
    b.table("Key Processing and Classifier Parameters",
            ["Parameter", "Value", "Purpose"],
            [["Image size", "256 × 256", "Same scale for every image"],
             ["Median filter", "5 × 5", "Remove noise, keep edges"],
             ["CLAHE", "Clip 0.01, 8 × 8 tiles", "Even out lighting on V"],
             ["Pupil radius", "7% to 25% of image", "Hough search range"],
             ["Eye radius", "1.3 to 2.6 × pupil", "Concentric Hough search"],
             ["GLCM", "32 levels, distance 1, 4 angles", "Texture of the eye region"],
             ["LBP", "8 neighbours, radius 1", "Local micro-texture"],
             ["SVM (selected)", f"RBF, C = {PARAMS['C']:g}, kernel scale {PARAMS['ks']:.2f}",
              "Main classifier"],
             ["KNN grid", "k = 3 to 15", "Comparison classifier"],
             ["Random Forest grid", "200 or 500 trees", "Comparison classifier"],
             ["Validation", "5-fold grouped CV", "Choose settings by macro F1"]],
            [0.95, 1.35, 1.0])
    b.h2("Dataset")
    bc = R["batch_counts"]
    b.p(f"The Rastrelliger faughni subset of FFE [1] (Mendeley Data, CC BY 4.0) has {N} cropped eye images "
        f"(Table III). File names contain the capture date and time; images taken in the same second are "
        f"crops or bursts of one photograph, so they were merged into {R['n_groups']} capture groups that "
        f"never cross the train and test split. Every class was photographed on its own two days in each "
        f"of two batches, October and November 2019. Fig. 1 shows labelled samples.")
    b.table("Rastrelliger faughni Subset of FFE",
            ["Class", "Storage", "Images", "Oct", "Nov"],
            [[c, t, R["class_counts"][c], bc["Oct"][c], bc["Nov"][c]]
             for c, t in zip(CLASSES, ("Day 1-2", "Day 3-4", "Day 5-6"))],
            [1.0, 0.7, 0.55, 0.45, 0.45])
    b.figure(ROOT / "images" / "media" / "samples.png",
             "Labelled sample eye images from the dataset [1], two per class (columns: highly fresh, fresh, "
             "not fresh).")
    b.h2("Target and Labels")
    b.p("Each image has exactly one label, taken from the class folder of the dataset. The label is the "
        "target the classifier predicts, and Table IV summarises the three classes.")
    b.table("Target Classes and Labels",
            ["Label", "Class", "Meaning"],
            [["1", "Highly fresh", "Stored 1 to 2 days"],
             ["2", "Fresh", "Stored 3 to 4 days"],
             ["3", "Not fresh", "Stored 5 to 6 days"]],
            [0.5, 1.1, 1.7])
    b.h2("Flowchart")
    b.p("Fig. 2 shows the flowchart of the system. Feature extraction and classification are highlighted.")
    b.figure(FIG / "flowchart_2col.png",
             "Flowchart of the system, from the input image to the freshness class.", 3.0)

    b.h1("Results")
    b.h2("Experimental Setup")
    b.p(f"Split A is a stratified grouped 80/20 split ({A['n_train']} training and {A['n_test']} test "
        f"images). The test images are used once, after the classifier settings are chosen by 5-fold "
        f"grouped cross-validation on the training images. Split B trains on one capture month and tests "
        f"on the other. The baseline always predicts the most frequent training class. The measures are "
        f"computed as follows for the selected SVM on the Split A test set:")
    b.formula("Accuracy", [
        "Formula: Accuracy = (Number of Correct Predictions ÷ Total Test Images) × 100",
        f"Calculation: Accuracy = {sum(TP.values())}/{N_TEST} × 100 = {pct(SVM['accuracy'])}"])
    b.formula("Precision (per class)", [
        "Formula: Precision = (Correct Predictions of the Class ÷ All Predictions of the Class) "
        "× 100"] + [
        f"{c}: {TP[c]}/{PRED[c]} × 100 = {pct(REPORT[c]['precision'])}" for c in CLASSES])
    b.formula("Recall (per class)", [
        "Formula: Recall = (Correct Predictions of the Class ÷ Test Images of the Class) × 100"] + [
        f"{c}: {TP[c]}/{SUP[c]} × 100 = {pct(REPORT[c]['recall'])}" for c in CLASSES])
    b.formula("F1 Score and Macro F1", [
        "Formula: F1 = 2 × Precision × Recall ÷ (Precision + Recall); Macro F1 = mean "
        "of the three class F1 scores",
        "Calculation: Macro F1 = (" + " + ".join(f"{CLS_F1[c]:.3f}" for c in CLASSES) +
        f") ÷ 3 = {SVM['macro_f1']:.3f}"])
    b.formula("Majority Baseline", [
        "Formula: Baseline = (Test Images of the Most Frequent Training Class ÷ Total Test Images) "
        "× 100",
        f"Calculation: Baseline = {SUP['Highly Fresh']}/{N_TEST} × 100 = {pct(A['majority_baseline'])}"])
    b.h2("Segmentation Results")
    b.p(f"Fig. 3 shows segmentations of random images. A visual check of {AUDIT['n']} random images found "
        f"the pupil outline acceptable in {AUDIT['pupil_ok']}, the eye circle in {AUDIT['eye_ok']} and both "
        f"in {AUDIT['both_ok']}. Typical errors were an eye circle that also covers skin and a pupil mask "
        f"that follows a reflection. This check was made by one person and is approximate.")
    b.figure(crop_rows(FIGM / "segmentation_samples.png", 3, 3, Path(tempfile.mkdtemp()) / "seg.png"),
             "Segmentation of random images (green: eye circle, red: pupil). Rows from top: highly fresh, "
             "fresh, not fresh.")
    b.h2("Classification Performance")
    rows = [[r["features"].replace("All (+ shape)", "All"), r["model"].replace(" (RBF)", ""),
             f"{r['cv_macro_f1']:.3f}", pct(r["accuracy"]), f"{r['macro_f1']:.3f}"] for r in A["ablation"]]
    b.table("Results on the Grouped Random Split (Split A)",
            ["Features", "Model", "CV F1", "Test acc.", "Test F1"], rows, [1.05, 0.75, 0.5, 0.55, 0.5])
    cv_note = ("which also had the highest cross-validation macro F1" if BEST_CV is SVM else
               f"although {BEST_CV['model']} with {BEST_CV['features'].lower()} had the highest "
               f"cross-validation macro F1")
    b.p(f"Table V compares the three classifiers on three feature sets. The SVM with all features is the "
        f"main model, {cv_note} ({BEST_CV['cv_macro_f1']:.3f}). On the {A['n_test']} unseen test images it "
        f"reached {pct(SVM['accuracy'])} accuracy and {SVM['macro_f1']:.3f} macro F1, against a majority "
        f"baseline of {pct(A['majority_baseline'])}. Over five random grouped splits it scored "
        f"{pct(SEEDS['accuracy']['mean'])} ± {SEED_SD:.1f}. For the SVM, colour alone gave "
        f"{pct(svm_acc['Colour only'])}, colour plus texture {pct(svm_acc['Colour + texture'])} and all "
        f"features {pct(svm_acc['All (+ shape)'])} (Fig. 4).")
    b.figure(FIGM / "ablation.png", "Test macro F1 by feature set and classifier on Split A.")
    b.table("Per-Class Results of the SVM (Split A)",
            ["Class", "Precision", "Recall", "F1", "Images"],
            [[c, f"{REPORT[c]['precision']:.3f}", f"{REPORT[c]['recall']:.3f}", f"{CLS_F1[c]:.3f}", SUP[c]]
             for c in CLASSES], [1.0, 0.6, 0.55, 0.5, 0.5])
    b.p(f"{CLS_BEST} eyes were recognised best (F1 {CLS_F1[CLS_BEST]:.2f}) and {s(CLS_WORST)} eyes worst "
        f"(F1 {CLS_F1[CLS_WORST]:.2f}). Fig. 5 shows how the errors fall between the three grades.")
    b.figure(FIGM / "cm_splitA_svm.png", "Confusion matrix of the selected SVM on the Split A test set.", 2.8)
    b.h2("Cross-Session Test")
    rows = [[f"{r['train']} ({r['n_train']})", f"{r['test']} ({r['n_test']})", r["model"].replace(" (RBF)", ""),
             pct(r["accuracy"]), f"{r['macro_f1']:.3f}"] for r in B]
    b.table("Results When Training and Testing on Different Months (Split B)",
            ["Train (n)", "Test (n)", "Model", "Acc.", "F1"], rows, [0.75, 0.75, 0.85, 0.5, 0.45])
    b.p(f"When the models were trained on one capture month and tested on the other, accuracy fell to "
        f"{pct(b_min)} to {pct(b_max)} (Table VII), close to chance for three classes and far below Split A "
        f"(Fig. 6). Inside each class, an SVM separated the October photos from the November photos with "
        f"at least {pct(bc_min)} accuracy.")
    b.figure(FIGM / "cm_splitB_Nov_to_Oct.png",
             "SVM confusion matrix when trained on November and tested on October images.", 2.8)
    b.h2("Prototype Application")
    b.p("The MATLAB app (FreshnessApp) lets the user pick a held-out test image or load a photograph, and "
        "shows the resized input, the CLAHE result, the segmentation, the 43 feature values and the "
        "predicted class, with a warning when a fallback segmentation step was used (Fig. 7). A second tab "
        "shows the saved test results (Fig. 8).")
    b.figure(FIGM / "app_grade.jpg", "Prototype app grading a held-out test image step by step.")
    b.figure(FIGM / "app_results.jpg", "Results tab of the prototype app.")

    b.h1("Discussion")
    b.h2("Analysis of Results")
    b.p(f"On new photographs from the same capture sessions, the system grades freshness well above the "
        f"baseline, at about {pct(SEEDS['accuracy']['mean'])} over five splits. The highly fresh grade, "
        f"with its clear and glossy eye, is the easiest. The fresh and not fresh grades are confused more "
        f"often, which matches how similar day 3 to 4 and day 5 to 6 eyes look. The three classifiers "
        f"perform within a few points of each other, so the features matter more than the choice of "
        f"classifier.")
    b.h2("Strengths and Limitations")
    b.p("The main strength is that each step is visible and checkable, and the evaluation keeps burst "
        "photographs together so that the same photograph cannot appear in both training and testing.")
    b.p("The main limitation is the dataset. Each freshness class was photographed on its own days, and "
        "the cross-session test shows that the model does not transfer to a new capture month. Part of "
        "the Split A accuracy therefore comes from recognising the look of a session (lighting, white "
        "balance, background, batch of fish) and is best read as an upper bound. The dataset has no fish "
        "identifier, so the same fish photographed on different days may appear in both training and "
        "test sets. The camera, resolution and lighting are not stated, so no claim is made for market "
        "conditions. The segmentation check was made by one person on 60 images.")
    b.h2("Comparison")
    b.p("Earlier work on the full FFE dataset reported 77.56% accuracy for fused handcrafted features with "
        "LightGBM [2] and 85.99% for an optimised deep model [4]. Those results pool all eight species and "
        "use random splits, so they are not directly comparable with this single-species study. It is not "
        "known whether they are affected by the same session effect. As in [2], colour statistics were the "
        "core features here.")
    b.h2("Findings")
    b.p("Three findings stand out. First, finding the pupil before the eye, and choosing circles by edge "
        "strength, made the segmentation reliable enough for the features to work. Second, colour "
        "statistics of the segmented eye carry most of the information, with texture and shape adding "
        "little. Third, a session-level test is necessary on this dataset: without it, the random-split "
        "accuracy would overstate how well the model grades fish it has never seen.")

    b.h1("Conclusion and Recommendations")
    b.h2("Project Conclusion")
    b.p(f"The project met its three objectives. It built an explainable MATLAB system that segments the eye "
        f"of Rastrelliger faughni, extracts 43 colour, texture and shape features, and grades freshness "
        f"with an SVM at {pct(SVM['accuracy'])} accuracy and {SVM['macro_f1']:.3f} macro F1 on unseen "
        f"images from the training sessions, with a working prototype app. The cross-session test showed "
        f"that freshness and capture session are confounded in the dataset, which limits how far the "
        f"result can be trusted on new fish.")
    b.h2("Future Improvements and Future Work")
    b.p("The following directions were identified during development and testing but were not part of the "
        "scope of this project:")
    b.bullets([
        "Collect new data in which every freshness grade is photographed in each session, ideally the "
        "same fish followed over several days under fixed lighting.",
        "Add a colour reference card to each photograph so that white balance can be corrected.",
        "Improve the eye circle for images where the iris edge is weak, for example with an ellipse fit.",
        "Test on photographs taken with phones at a real market.",
    ])
    b.h1("References")
    for ref in REFS:
        b.p(ref, "references")


def appendix(doc, after):
    """Source code after the two-column body, starting on a new page."""
    code_files = ["preprocessImage.m", "segmentEye.m", "extractFeatures.m", "processImage.m",
                  "run_all.m", "FreshnessApp.m", "localDataset.m"]
    nxt = after._p.getnext()
    holder = doc.add_paragraph()            # temporary, moved below
    paras = []

    def add(text, bold=False, size=10, mono=False, before=False):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_after = Pt(0 if mono else 6)
        r = run(p, text if text else " ", bold=bold, size=size)
        if mono:
            r.font.name = "Courier New"
            r._r.rPr.rFonts.set(qn("w:cs"), "Courier New")
        if before:
            p.paragraph_format.page_break_before = True
        paras.append(p)

    add("Appendix A. Source Code", bold=True, size=12, before=True)
    add("The MATLAB source code of the system follows. Each file starts with comments that explain what it "
        "does; the code is also provided in the matlab folder of the project.")
    for f in code_files:
        add(f"matlab/{f}", bold=True)
        for line in (ROOT / "matlab" / f).read_text().splitlines():
            add(line, size=7, mono=True)
    holder._p.getparent().remove(holder._p)
    for p in paras:
        nxt.addprevious(p._p)


def front_matter(doc, anchor, toc, figs, tabs, pages):
    """Cover page, then contents, figures, tables and abbreviations (one page each)."""
    # cover
    p = anchor.insert_paragraph_before("", style="Normal")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(FIG / "uitm_logo_gray.png"), width=Inches(1.9))
    centred(anchor, "", size=6)
    centred(anchor, "UNIVERSITI TEKNOLOGI MARA (UiTM), TAPAH", bold=True, size=16, space_after=4)
    centred(anchor, "CAMPUS, PERAK BRANCH", bold=True, size=16, space_after=24)
    centred(anchor, "BACHELOR IN COMPUTER SCIENCE (HONS.) (CDCS230)", bold=True, size=16, space_after=24)
    centred(anchor, "IMAGE PROCESSING (CSC566)", bold=True, size=16, space_after=36)
    centred(anchor, TITLE, bold=True, size=16, space_after=6)
    centred(anchor, "A Project Report Submitted in Fulfillment of the Requirements for CSC566 Image "
                    "Processing", size=12, space_after=36)
    centred(anchor, "PREPARED BY:", bold=True, size=13, space_after=8)
    t = doc.add_table(rows=1, cols=3)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for c, h in zip(t.rows[0].cells, ("STUDENT NAME", "STUDENT ID", "GROUP")):
        c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        run(c.paragraphs[0], h, bold=True, size=12)
    for name, sid, _ in MEMBERS:
        for c, v in zip(t.add_row().cells, (name.upper(), sid, GROUP)):
            c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
            c.paragraphs[0].paragraph_format.space_before = Pt(4)
            c.paragraphs[0].paragraph_format.space_after = Pt(4)
            run(c.paragraphs[0], v, size=12)
    borders(t, shade_header="D0CECE")
    t.autofit = False
    t._tbl.tblPr.append(t._tbl.tblPr.makeelement(qn("w:tblLayout"), {qn("w:type"): "fixed"}))
    for col, w in zip(t.columns, (3.7, 1.6, 0.9)):
        col.width = Inches(w)
    for row in t.rows:
        for c, w in zip(row.cells, (3.7, 1.6, 0.9)):
            c.width = Inches(w)
    anchor._p.addprevious(t._tbl)
    centred(anchor, "", size=6)
    centred(anchor, "PREPARED FOR:", bold=True, size=13, space_after=4)
    centred(anchor, LECTURER, bold=True, size=13, space_after=18)
    centred(anchor, "SUBMISSION DATE:", bold=True, size=13, space_after=4)
    centred(anchor, SUBMISSION_DATE, bold=True, size=13, space_after=0)
    sect0 = doc.sections[0]._sectPr
    section_break(anchor, sect0)                                   # cover: no page number

    # table of contents
    centred(anchor, "Table of Contents", bold=True, size=16, space_after=18)
    for level, num, text in toc:
        pg = pages.get(("h", num, text), "")
        if level == 1:
            dotted_entry(anchor, f"{num} {text}", pg, italic=True)
        else:
            dotted_entry(anchor, f"{num} {text}", pg, indent=0.25)
    dotted_entry(anchor, "Appendix A. Source Code", pages.get(("appendix",), ""), italic=True)
    anchor.insert_paragraph_before("").add_run().add_break(WD_BREAK.PAGE)
    # figures
    centred(anchor, "List of Figures", bold=True, size=16, space_after=18)
    for i, cap in enumerate(figs, 1):
        plain_entry(anchor, f"Fig. {i}.  {cap.rstrip('.')}", pages.get(("f", i), ""))
    anchor.insert_paragraph_before("").add_run().add_break(WD_BREAK.PAGE)
    # tables
    centred(anchor, "List of Tables", bold=True, size=16, space_after=18)
    for i, cap in enumerate(tabs, 1):
        plain_entry(anchor, f"Table {ROMAN[i - 1]}.  {cap}", pages.get(("t", i), ""))
    anchor.insert_paragraph_before("").add_run().add_break(WD_BREAK.PAGE)
    # abbreviations
    centred(anchor, "List of Abbreviations", bold=True, size=16, space_after=18)
    for ab, full in ABBREVIATIONS:
        p = anchor.insert_paragraph_before("", style="Normal")
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.left_indent = Inches(0.3)
        p.paragraph_format.space_after = Pt(1)
        p.paragraph_format.tab_stops.add_tab_stop(Inches(1.4))
        run(p, f"{ab}\t{full}", size=11)
    section_break(anchor, sect0, num_fmt="lowerRoman", start=1)   # front matter: i, ii, ...


def build(pages):
    doc = load_template()
    anchor_body = setup_front(doc)
    b = ReportBody(doc, anchor_body)
    body(b)
    appendix(doc, anchor_body)

    # page settings: body numbered 1, 2, ... in every section; no IEEE first-page footer
    title_para = doc.paragraphs[0]
    for sect in doc.sections:
        sp = sect._sectPr
        for el in sp.findall(qn("w:titlePg")):
            sp.remove(el)
    pg = doc.sections[0]._sectPr.find(qn("w:pgNumType"))
    pg.set(qn("w:start"), "1")
    page_number_footer(doc.sections[0].footer)
    settings = doc.settings.element
    for el in settings.findall(qn("w:evenAndOddHeaders")):
        settings.remove(el)

    front_matter(doc, title_para, b.toc, b.figs, b.tabs, pages)
    # the cover and front-matter sections are now sections 0 and 1
    cover, fm = doc.sections[0], doc.sections[1]
    cover.footer.is_linked_to_previous = False
    clear_runs(cover.footer.paragraphs[0])
    fm.footer.is_linked_to_previous = False
    page_number_footer(fm.footer)
    body_first = doc.sections[2]
    body_first.footer.is_linked_to_previous = False
    page_number_footer(body_first.footer)
    return doc, b


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def find_pages(pdf, b):
    """Page numbers (body pages counted from 1) of headings, captions and the appendix."""
    d = pymupdf.open(pdf)
    texts = [norm(p.get_text()) for p in d]
    lines = [{norm(l) for l in p.get_text().splitlines()} for p in d]
    start = next(i for i, t in enumerate(texts) if norm(TITLE[:40]) in t and "tableofcontents" not in t
                 and "preparedby" not in t)
    out, cur = {}, start
    def locate(key, text, cur):
        k = norm(text)[:45]
        for i in range(cur, len(texts)):
            if k in texts[i]:
                out[key] = i - start + 1
                return i
        return cur
    for level, num, text in b.toc:          # a heading is a whole line such as "E. Dataset"
        target = norm(num + text)
        for i in range(cur, len(lines)):
            if target in lines[i]:
                out[("h", num, text)] = i - start + 1
                cur = i
                break
    for i, cap in enumerate(b.figs, 1):
        locate(("f", i), cap, start)
    for i, cap in enumerate(b.tabs, 1):
        locate(("t", i), cap, start)
    locate(("appendix",), "Appendix A. Source Code The MATLAB", start)
    return out


def main():
    tmp = Path(tempfile.mkdtemp())
    doc, b = build({})
    doc.save(tmp / "pass1.docx")
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(tmp),
                    str(tmp / "pass1.docx")], check=True, capture_output=True)
    pages = find_pages(tmp / "pass1.pdf", b)
    missing = [k for k in [("h", n, t) for _, n, t in b.toc] if k not in pages]
    doc, b = build(pages)
    out = REP / "CSC566_Final_Report.docx"
    doc.save(out)
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(REP), str(out)],
                   check=True, capture_output=True)
    print("saved", out, "| headings without a page:", missing)


if __name__ == "__main__":
    main()
