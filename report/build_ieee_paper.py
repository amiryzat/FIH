"""Builds the paper (paper/CSC566_Paper_IEEE.docx) in the IEEE conference template
(paper/IEEE Template.docx) with figures.

Run after matlab/run_all.m has produced results/matlab/results.json and
report/figures_matlab/*.png:   .venv/bin/python report/build_ieee_paper.py
The template is the group's own file; it is saved in Strict Open XML, so it is
first converted to standard .docx with LibreOffice (soffice).
"""
import copy
import json
import subprocess
import tempfile
from pathlib import Path

import cv2
import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
REP = ROOT / "report"
import sys
DRAFT = "--python-draft" in sys.argv   # layout check with the Python results before MATLAB has run
FIGM = REP / ("figures" if DRAFT else "figures_matlab")
R = json.loads((ROOT / "results" / ("" if DRAFT else "matlab") / "results.json").read_text())
AUDIT = ({"n": 60, "pupil_ok": 52, "eye_ok": 50, "both_ok": 45} if DRAFT
         else json.loads((REP / "segmentation_audit_matlab.json").read_text()))
A, B = R["splitA"], R["splitB"]
SVM = next(r for r in A["ablation"] if r["model"] == "SVM (RBF)" and r["features"] == "All (+ shape)")
REPORT, SEEDS, SEG, N = A["svm_report"], A["svm_5_seeds"], R["seg_methods"], R["n_images"]
pct = lambda v: f"{100 * v:.1f}%"
pupil_hough = sum(v for k, v in SEG.items() if k.startswith("hough"))
eye_hough = sum(v for k, v in SEG.items() if k.split("+")[1] == "hough")
b_min, b_max = min(r["accuracy"] for r in B), max(r["accuracy"] for r in B)
bc_min = min(v["accuracy"] for v in R["batch_check"].values())
svm_acc = {r["features"]: r["accuracy"] for r in A["ablation"] if r["model"] == "SVM (RBF)"}
GAIN = 100 * (svm_acc["All (+ shape)"] - svm_acc["Colour only"])
SEED_SD = 100 * SEEDS["accuracy"]["sd"]
BEST_CV = max(A["ablation"], key=lambda r: r["cv_macro_f1"])
CLS_F1 = {c: REPORT[c]["f1-score"] for c in ("Highly Fresh", "Fresh", "Not Fresh")}
CLS_BEST, CLS_WORST = max(CLS_F1, key=CLS_F1.get), min(CLS_F1, key=CLS_F1.get)
COLW = 3.3  # inches, one column of the two-column body

# (name, student ID, email); emails as given in the group's previous CSC649 report
MEMBERS = [("Mohamad Amir Izzat bin Rosdi", "2025394889", "amirmzat@gmail.com"),
           ("Muhammad Adli Fadhlan bin Azame", "2025180775", "adlifadhlan04@gmail.com"),
           ("Muhammad Izzuddin bin Izad Emi", "2025181293", "muhdizzuddin492@gmail.com")]
TITLE = "Eye-Based Freshness Grading of Rastrelliger Mackerel Using Colour and Texture Features"
REFS = [
    "E. Prasetyo, R. D. Adityo, N. Suciati, and C. Fatichah, “The Freshness of the Fish Eyes Dataset,” "
    "Mendeley Data, V1, 2022, doi: 10.17632/xzyx7pbr3w.1.",
    "P.-H. Hoang, N.-T. Trinh, V.-M. Tran, and T.-T.-H. Phan, “Enhanced fish freshness classification "
    "with incremental handcrafted feature fusion,” 2025, arXiv:2510.17145.",
    "E. Prasetyo, N. Suciati, N. P. Sutramiani, Adiananda, and A. P. W. K. Dewi, “DaFiF: A complete "
    "dataset for fish’s freshness problems,” Data in Brief, vol. 57, Art. no. 111016, 2024.",
    "P.-H. Hoang, N.-T. Trinh, V.-M. Tran, and T.-T.-H. Phan, “Deep feature optimization for enhanced "
    "fish freshness assessment,” 2025, arXiv:2510.24814.",
    "M. I. Syarwani, G. S. Nugraha, R. Dwiyansaputra, and Khairunnas, “Classification of Nile tilapia’s "
    "freshness based on eyes and gills using support vector machine,” in Proc. MIMSE-I-C 2022, Adv. "
    "Comput. Sci. Res., vol. 102, Atlantis Press, 2022, pp. 156–168.",
    "E. Prasetyo, R. Purbaningtyas, R. D. Adityo, N. Suciati, and C. Fatichah, “Combining MobileNetV1 "
    "and depthwise separable convolution bottleneck with expansion for classifying the freshness of fish "
    "eyes,” Inf. Process. Agric., 2022, doi: 10.1016/j.inpa.2022.01.002.",
    "R. M. Haralick, K. Shanmugam, and I. Dinstein, “Textural features for image classification,” "
    "IEEE Trans. Syst., Man, Cybern., vol. SMC-3, no. 6, pp. 610–621, 1973.",
    "T. Ojala, M. Pietikäinen, and T. Mäenpää, “Multiresolution gray-scale and rotation "
    "invariant texture classification with local binary patterns,” IEEE Trans. Pattern Anal. Mach. "
    "Intell., vol. 24, no. 7, pp. 971–987, 2002.",
    "K. Zuiderveld, “Contrast limited adaptive histogram equalization,” in Graphics Gems IV, "
    "P. S. Heckbert, Ed. San Diego, CA: Academic Press, 1994, pp. 474–485.",
]


# ------------------------------------------------------------------ template handling
def load_template():
    tmp = Path(tempfile.mkdtemp())
    subprocess.run(["soffice", "--headless", "--convert-to", "docx:MS Word 2007 XML", "--outdir",
                    str(tmp), str(ROOT / "paper" / "IEEE Template.docx")], check=True, capture_output=True)
    return docx.Document(str(tmp / "IEEE Template.docx"))


def clear_runs(p, keep_breaks=False):
    for r in list(p.runs):
        if keep_breaks and r._r.find(qn("w:br")) is not None and not r.text:
            continue
        r._r.getparent().remove(r._r)


def set_author(p, name, email, size):
    """Author block in the layout of the group's previous report."""
    clear_runs(p, keep_breaks=True)
    lines = [(name, False), ("College of Computing, Informatics and Media", False),
             ("Universiti Teknologi MARA (UiTM), Kampus Tapah", False),
             ("Tapah, Perak Darul Ridzuan, Malaysia", False), (f"[{email}]", False)]
    for i, (text, ital) in enumerate(lines):
        r = p.add_run(text)
        r.italic, r.font.size = ital, size
        if i < len(lines) - 1:
            r.add_break()


class Body:
    """Adds content in order before the paragraph that closes the two-column section."""

    def __init__(self, doc, anchor):
        self.doc, self.anchor = doc, anchor
        self.eq = 0

    def p(self, text="", style="Body Text"):
        par = self.anchor.insert_paragraph_before(text, style=style)
        return par

    def h1(self, t):
        return self.p(t, "Heading 1")

    def h2(self, t):
        return self.p(t, "Heading 2")

    def bullets(self, items):
        for it in items:
            self.p(it, "bullet list")

    def equation(self, parts):
        """parts: list of (text, is_subscript); the template's equation style uses the Symbol
        font, so every run is set back to Times New Roman."""
        self.eq += 1
        par = self.p("", "equation")
        for text, sub in [("\t", False)] + parts + [(f"\t({self.eq})", False)]:
            r = par.add_run(text)
            r.font.name = "Times New Roman"
            r._r.rPr.rFonts.set(qn("w:cs"), "Times New Roman")
            r.italic = text.strip() not in ("", f"({self.eq})")
            r.font.subscript = sub

    def figure(self, path, caption, width=COLW):
        par = self.p("", "Normal")
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        par.paragraph_format.space_before = Pt(6)
        par.add_run().add_picture(str(path), width=Inches(width))
        self.p(caption, "figure caption")

    def table(self, caption, header, rows, widths):
        self.p(caption, "table head")
        t = self.doc.add_table(rows=1, cols=len(header))
        tblPr = t._tbl.tblPr
        borders = tblPr.makeelement(qn("w:tblBorders"), {})
        for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
            borders.append(borders.makeelement(qn(f"w:{side}"), {qn("w:val"): "single", qn("w:sz"): "4",
                                                                  qn("w:space"): "0", qn("w:color"): "000000"}))
        tblPr.append(borders)
        jc = tblPr.makeelement(qn("w:jc"), {qn("w:val"): "center"})
        tblPr.append(jc)
        for c, h in zip(t.rows[0].cells, header):
            c.paragraphs[0].style = self.doc.styles["table col head"]
            r = c.paragraphs[0].add_run(h)
            r.bold, r.font.size = True, Pt(8)
        for row in rows:
            for c, v in zip(t.add_row().cells, row):
                c.paragraphs[0].style = self.doc.styles["table copy"]
                c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT
                c.paragraphs[0].add_run(str(v)).font.size = Pt(8)
        t.autofit = False
        tblPr.append(tblPr.makeelement(qn("w:tblLayout"), {qn("w:type"): "fixed"}))
        for col, w in zip(t.columns, widths):
            col.width = Inches(w)
        for row in t.rows:
            for c, w in zip(row.cells, widths):
                c.width = Inches(w)
        self.anchor._p.addprevious(t._tbl)
        self.p("", "Normal").paragraph_format.space_after = Pt(4)


def crop_rows(src, n_rows_total, keep, out):
    img = cv2.imread(str(src))
    h = img.shape[0] * keep // n_rows_total
    cv2.imwrite(str(out), img[:h])
    return out


# ------------------------------------------------------------------ content
def setup_front(doc, label_sep=" - "):
    """Title, three authors (one per column), abstract and keywords; clears the template's
    sample body and returns the paragraph before which body content is inserted."""
    # the first-page footer holds IEEE's placeholder copyright line (XXX-X-XXXX...); this is a
    # course paper, not an IEEE publication, so the line is left blank
    for sect in doc.sections:
        for p in sect.first_page_footer.paragraphs:
            if "XXX" in p.text:
                clear_runs(p)
    paras = doc.paragraphs
    # title, sub-title note and authors (template paragraphs 0 to 13)
    clear_runs(paras[0]); paras[0].add_run(TITLE)
    paras[1]._p.getparent().remove(paras[1]._p)
    paras = doc.paragraphs
    authors = [p for p in paras[:12] if p.style.name == "Author" and "line 1" in p.text]
    size = authors[0].runs[0].font.size
    # the template has six author blocks in three columns, in the order
    # [1st, 4th | 2nd, 5th | 3rd, 6th]; three authors use the top block of each column
    for p, (n, sid, email) in zip(authors[0::2], MEMBERS):
        set_author(p, n, email, size)
    for p in authors[1::2]:
        p._p.getparent().remove(p._p)
    for p in authors[2::2]:   # each later column must start with a column break
        if p._p.find(f".//{qn('w:br')}[@{qn('w:type')}='column']") is None:
            p.runs[0]._r.addprevious(copy.deepcopy(p.runs[0]._r))
            p.runs[0].text = ""
            p.runs[0].add_break(WD_BREAK.COLUMN)

    paras = doc.paragraphs
    start = next(i for i, p in enumerate(paras) if p.style.name == "Abstract")
    end = max(i for i, p in enumerate(paras) if p._p.find(f"{qn('w:pPr')}/{qn('w:sectPr')}") is not None)
    abstract, keywords = paras[start], paras[start + 1]
    for p in paras[start + 2:end]:
        p._p.getparent().remove(p._p)
    for t in doc.tables:
        t._tbl.getparent().remove(t._tbl)
    anchor = doc.paragraphs[[i for i, p in enumerate(doc.paragraphs)
                             if p._p.find(f"{qn('w:pPr')}/{qn('w:sectPr')}") is not None][-1]]

    clear_runs(abstract)
    r = abstract.add_run("Abstract"); r.italic = True
    abstract.add_run(
        f"{label_sep}Fish freshness is usually judged by eye, which is subjective. This paper presents an "
        f"explainable image processing pipeline, implemented in MATLAB, that grades eye photographs of the "
        f"mackerel Rastrelliger faughni into highly fresh, fresh and not fresh, using the {N}-image subset "
        f"of the public Freshness of the Fish Eyes dataset. Images are enhanced with CLAHE, the pupil and eye "
        f"are segmented with a two-stage circular Hough transform with Otsu fallbacks, and 43 colour (HSV "
        f"statistics), texture (GLCM, LBP) and shape features are classified with SVM, KNN and Random Forest "
        f"tuned by grouped cross-validation. On a grouped random split, the RBF SVM reached "
        f"{pct(SVM['accuracy'])} accuracy and {SVM['macro_f1']:.3f} macro F1 against a "
        f"{pct(A['majority_baseline'])} majority baseline. However, each freshness class in the dataset was "
        f"photographed on its own days; when the model was trained on one capture month and tested on the "
        f"other, accuracy fell to {pct(b_min)} to {pct(b_max)}. Random-split scores on this dataset therefore "
        f"partly reflect capture conditions and should be reported with a session-level test.")
    clear_runs(keywords)
    keywords.add_run(f"Keywords{label_sep}fish freshness, fish eye, image segmentation, colour features, GLCM, "
                     "LBP, support vector machine, dataset bias")
    return anchor


def build():
    doc = load_template()
    anchor = setup_front(doc)
    b = Body(doc, anchor)
    b.h1("Introduction")
    b.p("Freshness is a main quality factor for fish, and buyers commonly judge it from appearance [2], [3]. "
        "The appearance of the eye changes with storage time [2], so a photograph of the eye can carry "
        "freshness information. Visual judgement, however, depends on the experience of the buyer, and an "
        "image processing system can make it repeatable.")
    b.p("This paper grades the eye of one species, Rastrelliger faughni (short mackerel), into three classes: "
        "highly fresh (day 1 to 2), fresh (day 3 to 4) and not fresh (day 5 to 6). The scope is kept narrow "
        "so that every step can be shown and explained. The contributions are: (i) a pupil-then-eye "
        "segmentation so that features come from the eye only; (ii) an ablation of colour, texture and shape "
        "features with three classifiers; and (iii) an evaluation that keeps burst photographs together and "
        "tests across capture sessions, which reveals a strong session confound in the data.")
    b.h1("Related Work")
    b.p("Prasetyo et al. published the Freshness of the Fish Eyes (FFE) dataset of eight species in three "
        "freshness grades [1] and classified it with a lightweight convolutional network [6]; a larger "
        "dataset of fish freshness images was later released [3]. Hoang et al. fused handcrafted colour and "
        "texture features and reported 77.56% accuracy with LightGBM on FFE [2], and an optimised deep "
        "feature model reached 85.99% [4]. On Nile tilapia, HSV colour and GLCM texture with an SVM were "
        "used to grade eye and gill freshness [5]. Colour statistics were the strongest single handcrafted "
        "group in earlier work [2]. These results pool all eight species and use random splits, so they are "
        "not directly comparable with the single-species results here.")

    b.h1("Materials and Methods")
    b.h2("Dataset")
    bc = R["batch_counts"]
    b.p(f"The Rastrelliger faughni subset of FFE [1] (CC BY 4.0) has {N} cropped eye images (Table I). File "
        f"names contain the capture date and time; images taken in the same second are crops or bursts of "
        f"one photograph and were merged into one of {R['n_groups']} groups that never cross a train and "
        f"test split. Every class was photographed on its own two days in each of two batches, October and "
        f"November 2019. Fig. 1 shows labelled samples.")
    b.table("Rastrelliger faughni Subset of FFE",
            ["Class", "Storage", "Images", "Oct", "Nov"],
            [[c, s, R["class_counts"][c], bc["Oct"][c], bc["Nov"][c]]
             for c, s in (("Highly Fresh", "Day 1-2"), ("Fresh", "Day 3-4"), ("Not Fresh", "Day 5-6"))],
            [1.0, 0.7, 0.55, 0.45, 0.45])
    b.figure(ROOT / "images" / "media" / "samples.png",
             "Labelled sample eye images from the dataset [1], two per class (columns: highly fresh, fresh, "
             "not fresh).")
    b.h2("Workflow")
    b.p("Fig. 2 shows the workflow. Training and test images pass through the same MATLAB functions "
        "(preprocessImage, segmentEye and extractFeatures), which are also used by the prototype.")
    b.figure(REP / "figures" / "flowchart_2col.png",
             "Workflow of the proposed system. Feature extraction and classification are highlighted.", 3.0)
    b.h2("Preprocessing")
    b.p("Each image is resized to 256 × 256 pixels, filtered with a 5 × 5 median filter and "
        "converted to HSV and grayscale. Contrast-limited adaptive histogram equalisation (CLAHE) [9] "
        "(adapthisteq, 8 × 8 tiles, clip limit 0.01) is applied to the V channel only, which evens out "
        "lighting while leaving hue and saturation unchanged.")
    b.h2("Eye Segmentation")
    b.p(f"The circular Hough transform (imfindcircles) first searches for dark circles of radius 7% to 25% "
        f"of the image near its centre; of the 15 strongest candidates, the one with the darkest interior is "
        f"taken as the pupil. A second transform searches for bright circles concentric with the pupil and "
        f"1.3 to 2.6 times its radius, the outer edge of the iris. If no pupil circle is found, Otsu "
        f"thresholding with morphological opening and closing and the largest central dark region are used; "
        f"if no eye circle is found, its radius is set to 1.8 times the pupil radius. The pupil outline is "
        f"refined by a second Otsu threshold inside the eye. Hough found the pupil in {pupil_hough} of {N} "
        f"images and the eye in {eye_hough}.")
    b.h2("Feature Extraction")
    b.p("Forty-three features are extracted (Table II). Colour statistics are computed separately in the "
        "whole eye, the iris ring and the pupil, because clouding shows mainly in the pupil and "
        "discolouration in the iris. Texture uses the grey-level co-occurrence matrix (GLCM) [7] on 32 grey "
        "levels at distance 1, averaged over four angles, and a 10-bin rotation-invariant uniform local "
        "binary pattern (LBP) histogram [8] with 8 neighbours at radius 1. Pupil circularity C is computed "
        "from the pupil area A and perimeter P:")
    b.equation([("C = 4πA / P²", False)])
    b.table("Extracted Features",
            ["Group", "Features", "No."],
            [["Colour", "Mean, SD, skewness of H, S, V in eye, iris, pupil", 27],
             ["GLCM", "Contrast, correlation, energy, homogeneity", 4],
             ["LBP", "Uniform rotation-invariant histogram", 10],
             ["Shape", "Pupil circularity, pupil-to-eye area ratio", 2]],
            [0.6, 2.2, 0.4])
    b.h2("Classification and Evaluation")
    b.p("Each feature x is standardised with the mean μ and standard deviation σ of the training "
        "data only:")
    b.equation([("z = (x − μ) / σ", False)])
    b.p("An RBF support vector machine (fitcecoc, one-versus-one, balanced class weights), k-nearest "
        "neighbours (fitcknn) and a random forest (TreeBagger, uniform prior) are compared. Hyperparameters "
        "are chosen by grid search with 5-fold stratified grouped cross-validation on the training set, "
        "scored by the macro F1 over the three classes:")
    b.equation([("F1", False), ("macro", True), (" = (1/3) Σ", False), ("c", True),
                (" 2P", False), ("c", True), ("R", False), ("c", True), (" / (P", False), ("c", True),
                (" + R", False), ("c", True), (")", False)])
    b.p(f"where P and R are the precision and recall of class c. Split A is a stratified grouped 80/20 "
        f"split ({A['n_train']} training and {A['n_test']} test images), repeated over five seeds for the "
        f"SVM. Split B trains on one capture month and tests on the other. A confound check trains an SVM to "
        f"separate the two months within each class. The baseline always predicts the most frequent "
        f"training class.")

    b.h1("Results and Discussion")
    b.h2("Segmentation")
    b.p(f"Fig. 3 shows segmentations of random images. A visual check of {AUDIT['n']} random images found "
        f"the pupil outline acceptable in {AUDIT['pupil_ok']}, the eye circle in {AUDIT['eye_ok']} and both "
        f"in {AUDIT['both_ok']}. Typical errors were an eye circle that also covers skin and a pupil mask "
        f"that follows a reflection. This check was made by one person and is approximate.")
    b.figure(crop_rows(FIGM / "segmentation_samples.png", 3, 3, Path(tempfile.mkdtemp()) / "seg.png"),
             "Segmentation of random images (green: eye circle, red: pupil). Rows from top: highly fresh, "
             "fresh, not fresh.")
    b.h2("Model Comparison and Feature Ablation")
    rows = [[r["features"].replace("All (+ shape)", "All"), r["model"].replace(" (RBF)", ""),
             f"{r['cv_macro_f1']:.3f}", pct(r["accuracy"]), f"{r['macro_f1']:.3f}"] for r in A["ablation"]]
    b.table("Results on the Grouped Random Split (Split A)",
            ["Features", "Model", "CV F1", "Test acc.", "Test F1"], rows, [1.05, 0.75, 0.5, 0.55, 0.5])
    cv_note = ("which also had the highest cross-validation macro F1 "
               f"({BEST_CV['cv_macro_f1']:.3f})" if BEST_CV is SVM else
               f"although the highest cross-validation macro F1 ({BEST_CV['cv_macro_f1']:.3f}) was for "
               f"{BEST_CV['model']} with {BEST_CV['features'].lower()}")
    b.p(f"Table III gives the Split A results. The SVM with all features is the main model of this study, "
        f"{cv_note}. On the {A['n_test']} unseen test images it reached {pct(SVM['accuracy'])} accuracy and "
        f"{SVM['macro_f1']:.3f} macro F1, against a majority baseline of {pct(A['majority_baseline'])}; over "
        f"five random grouped splits it scored {pct(SEEDS['accuracy']['mean'])} ± "
        f"{SEED_SD:.1f}. Fig. 4 compares the feature sets. For the SVM, colour alone gave "
        f"{pct(svm_acc['Colour only'])} and all features {pct(svm_acc['All (+ shape)'])} ({GAIN:+.1f} points); "
        f"differences within about twice the seed-to-seed spread should not be read as gains.")
    b.figure(FIGM / "ablation.png", "Test macro F1 by feature set and classifier on Split A.")
    b.h2("Per-Class Results")
    b.p(f"Per-class F1 was {REPORT['Highly Fresh']['f1-score']:.2f} for highly fresh, "
        f"{REPORT['Fresh']['f1-score']:.2f} for fresh and {REPORT['Not Fresh']['f1-score']:.2f} for not fresh "
        f"(Fig. 5): {CLS_BEST.lower()} eyes were recognised best and {CLS_WORST.lower()} eyes worst.")
    b.figure(FIGM / "cm_splitA_svm.png", "Confusion matrix of the selected SVM on the Split A test set.", 2.8)
    b.h2("Generalisation Across Capture Sessions")
    rows = [[f"{r['train']} ({r['n_train']})", f"{r['test']} ({r['n_test']})", r["model"].replace(" (RBF)", ""),
             pct(r["accuracy"]), f"{r['macro_f1']:.3f}"] for r in B]
    b.table("Results When Training and Testing on Different Months (Split B)",
            ["Train (n)", "Test (n)", "Model", "Acc.", "F1"], rows, [0.75, 0.75, 0.85, 0.5, 0.45])
    b.p(f"Across capture months every model fell to {pct(b_min)} to {pct(b_max)} accuracy (Table IV), at or "
        f"near chance for three classes and far below Split A (Fig. 6), and within each class the features separated the two months with at least "
        f"{pct(bc_min)} accuracy. Because each grade was captured on its own days, the Split A accuracy "
        f"partly reflects the appearance of a session (lighting, white balance, background, batch of fish) "
        f"and is best read as an upper bound. It is not known whether published FFE results [2], [4] are "
        f"affected in the same way.")
    b.figure(FIGM / "cm_splitB_Nov_to_Oct.png", "SVM confusion matrix when trained on November and tested on "
                                                "October images.", 2.8)
    b.h2("Prototype")
    b.p("A MATLAB app shows, for a held-out test image or a loaded photograph, the resized input, the CLAHE "
        "result, the segmentation, the 43 feature values and the predicted class, and warns when a fallback "
        "segmentation step was used. Fig. 7 shows outputs of the pipeline on test images.")
    b.figure(crop_rows(FIGM / "sample_outputs.png", 6, 3, Path(tempfile.mkdtemp()) / "samples.png"),
             "Pipeline outputs on held-out test images: input, CLAHE result and segmentation with the "
             "predicted class.")
    b.h2("Limitations")
    b.p("The dataset has no fish identifier, so the same fish photographed on different days may appear in "
        "both training and test sets. The camera, resolution and lighting are not stated, so no claim is "
        "made for market conditions or other cameras.")

    b.h1("Conclusion")
    b.p(f"An explainable, MATLAB-based freshness grader for Rastrelliger faughni eyes reached "
        f"{pct(SVM['accuracy'])} accuracy on unseen images from the training sessions, using HSV colour "
        f"statistics, texture and pupil shape of the segmented eye, but did not generalise to a new capture month. Freshness "
        f"and capture session are confounded in the dataset, so future data should photograph all grades in "
        f"each session, ideally the same fish across days under fixed lighting, and studies on this dataset "
        f"should report a session-level split.")
    b.p("References", "Heading 5")
    for ref in REFS:
        b.p(ref, "references")
    out = Path(tempfile.mkdtemp()) / "draft.docx" if DRAFT else ROOT / "paper" / "CSC566_Paper_IEEE.docx"
    doc.save(out)
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(out.parent), str(out)],
                   check=True, capture_output=True)
    print("saved", out)


if __name__ == "__main__":
    build()
