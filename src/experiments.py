"""Feature extraction for the whole dataset, training, evaluation and ablation.

Run from the project root:  .venv/bin/python src/experiments.py
Outputs: results/features.csv, results/results.json, results/*.csv,
report/figures/*.png and models/svm_all.joblib (used by the prototype).
"""
import json
import re
import sys
from pathlib import Path

import cv2
import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (accuracy_score, classification_report, confusion_matrix,
                             ConfusionMatrixDisplay, f1_score)
from sklearn.model_selection import GridSearchCV, StratifiedGroupKFold, cross_val_score
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

sys.path.insert(0, str(Path(__file__).parent))
from pipeline import process, preprocess, segment, overlay  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "images" / "xzyx7pbr3w-1"
OUT, FIG, MODELS = ROOT / "results", ROOT / "report" / "figures", ROOT / "models"
CLASSES = ["Highly Fresh", "Fresh", "Not Fresh"]
SEED = 42

MODEL_GRIDS = {
    "SVM (RBF)": (SVC(kernel="rbf", class_weight="balanced"),
                  {"svc__C": [0.1, 1, 10, 100], "svc__gamma": ["scale", 0.01, 0.1]}),
    "KNN": (KNeighborsClassifier(),
            {"kneighborsclassifier__n_neighbors": [3, 5, 7, 11, 15],
             "kneighborsclassifier__weights": ["uniform", "distance"]}),
    "Random Forest": (RandomForestClassifier(class_weight="balanced", random_state=SEED),
                      {"randomforestclassifier__n_estimators": [200, 500],
                       "randomforestclassifier__max_depth": [None, 10, 20]}),
}


def build_features():
    """Run the per-image pipeline on every Rastrelliger faughni image (cached)."""
    path = OUT / "features.csv"
    if path.exists():
        return pd.read_csv(path)
    rows = []
    for label, cls in enumerate(CLASSES):
        for f in sorted((DATA / f"Rastrelliger Faughni - {cls}").glob("*.jpg")):
            _, seg, feats = process(cv2.imread(str(f)))
            stamp = re.match(r"IMG_(\d{8})_(\d{6})", f.name)
            rows.append({"file": f.name, "label": label, "class": cls,
                         "date": stamp.group(1),
                         "batch": "Oct" if stamp.group(1)[4:6] == "10" else "Nov",
                         # same capture second = same photo or burst, kept on one side of a split
                         "group": f"{cls}_{stamp.group(1)}_{stamp.group(2)}",
                         "seg_method": seg["method"], **feats})
    df = pd.DataFrame(rows)
    OUT.mkdir(exist_ok=True)
    df.to_csv(path, index=False)
    return df


def feature_sets(df):
    cols = [c for c in df.columns if c[:4] in ("col_", "tex_", "shp_")]
    colour = [c for c in cols if c.startswith("col_")]
    texture = [c for c in cols if c.startswith("tex_")]
    return {"Colour only": colour, "Colour + texture": colour + texture, "All (+ shape)": cols}


def fit(X, y, groups, name):
    """Grid search with 5-fold grouped, stratified CV on the training data only."""
    est, grid = MODEL_GRIDS[name]
    cv = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
    gs = GridSearchCV(make_pipeline(StandardScaler(), est), grid, cv=cv,
                      scoring="f1_macro", n_jobs=-1)
    gs.fit(X, y, groups=groups)
    return gs


def scores(y, p):
    return {"accuracy": accuracy_score(y, p), "macro_f1": f1_score(y, p, average="macro")}


def grouped_split(df, seed=SEED):
    """Stratified 80/20 split with whole capture groups on one side."""
    sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed)
    tr, te = next(sgkf.split(df, df["label"], df["group"]))
    return df.iloc[tr], df.iloc[te]


def save_cm(y, p, title, fname):
    fig, ax = plt.subplots(figsize=(4.6, 4))
    ConfusionMatrixDisplay(confusion_matrix(y, p, labels=[0, 1, 2]),
                           display_labels=CLASSES).plot(ax=ax, cmap="Blues", colorbar=False)
    ax.set_title(title, fontsize=10)
    fig.tight_layout()
    fig.savefig(FIG / fname, dpi=200)
    plt.close(fig)


def segmentation_figure(df):
    """Grid of 4 random images per class with the segmentation drawn on."""
    rng = np.random.default_rng(SEED)
    rows = []
    for cls in CLASSES:
        files = df[df["class"] == cls]["file"].values
        tiles = []
        for f in rng.choice(files, 6, replace=False):
            pre = preprocess(cv2.imread(str(DATA / f"Rastrelliger Faughni - {cls}" / f)))
            tiles.append(cv2.resize(overlay(pre, segment(pre)), (200, 200)))
        rows.append(np.hstack(tiles))
    cv2.imwrite(str(FIG / "segmentation_samples.png"), np.vstack(rows))


def sample_outputs_figure(df):
    """Two held-out test images per class: input, CLAHE, segmentation, prediction."""
    bundle = joblib.load(MODELS / "svm_all.joblib")
    _, te = grouped_split(df)
    rng = np.random.default_rng(SEED)
    picks = [f for cls in CLASSES for f in rng.choice(te[te["class"] == cls]["file"].values, 2, replace=False)]
    fig, axes = plt.subplots(len(picks), 3, figsize=(6.6, 2.2 * len(picks)))
    for row, f in zip(axes, picks):
        cls = te[te["file"] == f]["class"].iloc[0]
        pre, seg, feats = process(cv2.imread(str(DATA / f"Rastrelliger Faughni - {cls}" / f)))
        pred = CLASSES[int(bundle["model"].predict(pd.DataFrame([feats])[bundle["features"]])[0])]
        for ax, im, t in zip(row, (pre["bgr"], pre["enhanced"], overlay(pre, seg)),
                             (f"Input (true: {cls})", "CLAHE on V", f"Segmented, predicted: {pred}")):
            ax.imshow(cv2.cvtColor(im, cv2.COLOR_BGR2RGB)); ax.set_title(t, fontsize=8); ax.axis("off")
    fig.tight_layout()
    fig.savefig(FIG / "sample_outputs.png", dpi=150)
    plt.close(fig)


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    MODELS.mkdir(exist_ok=True)
    df = build_features()
    sets = feature_sets(df)
    res = {"n_images": len(df), "class_counts": df["class"].value_counts().to_dict(),
           "batch_counts": df.groupby(["class", "batch"]).size().unstack().to_dict(),
           "n_groups": int(df["group"].nunique()),
           "seg_methods": df["seg_method"].value_counts().to_dict(),
           "n_features": {k: len(v) for k, v in sets.items()}}

    # ---------------- Split A: grouped random 80/20
    tr, te = grouped_split(df)
    res["splitA"] = {"n_train": len(tr), "n_test": len(te),
                     "test_counts": te["class"].value_counts().to_dict(),
                     "majority_baseline": float((te["label"] == tr["label"].mode()[0]).mean())}
    ablation = []
    for set_name, cols in sets.items():
        for model in MODEL_GRIDS:
            gs = fit(tr[cols], tr["label"], tr["group"], model)
            p = gs.predict(te[cols])
            ablation.append({"features": set_name, "model": model,
                             "cv_macro_f1": gs.best_score_, **scores(te["label"], p),
                             "best_params": str(gs.best_params_)})
            if set_name == "All (+ shape)":
                save_cm(te["label"], p, f"{model}, grouped random split",
                        f"cm_splitA_{model.split()[0].lower()}.png")
                if model == "SVM (RBF)":
                    res["splitA"]["svm_report"] = classification_report(
                        te["label"], p, target_names=CLASSES, output_dict=True)
                    joblib.dump({"model": gs.best_estimator_, "features": cols,
                                 "classes": CLASSES}, MODELS / "svm_all.joblib")
            print(set_name, model, ablation[-1]["accuracy"], ablation[-1]["macro_f1"])
    pd.DataFrame(ablation).to_csv(OUT / "ablation_splitA.csv", index=False)
    res["splitA"]["ablation"] = ablation

    # repeat Split A with 5 different seeds (SVM, all features) to show spread
    rep = []
    for s in range(5):
        a, b = grouped_split(df, seed=s)
        gs = fit(a[sets["All (+ shape)"]], a["label"], a["group"], "SVM (RBF)")
        rep.append(scores(b["label"], gs.predict(b[sets["All (+ shape)"]])))
    res["splitA"]["svm_5_seeds"] = {
        k: {"mean": float(np.mean([r[k] for r in rep])), "sd": float(np.std([r[k] for r in rep]))}
        for k in rep[0]}

    # ---------------- Split B: train on one capture batch, test on the other
    res["splitB"] = []
    for train_b, test_b in (("Nov", "Oct"), ("Oct", "Nov")):
        a, b = df[df["batch"] == train_b], df[df["batch"] == test_b]
        for model in MODEL_GRIDS:
            gs = fit(a[sets["All (+ shape)"]], a["label"], a["group"], model)
            p = gs.predict(b[sets["All (+ shape)"]])
            res["splitB"].append({"train": train_b, "test": test_b, "model": model,
                                  "n_train": len(a), "n_test": len(b),
                                  "majority_baseline": float((b["label"] == a["label"].mode()[0]).mean()),
                                  **scores(b["label"], p)})
            if model == "SVM (RBF)":
                save_cm(b["label"], p, f"SVM, train {train_b} test {test_b}",
                        f"cm_splitB_{train_b}_to_{test_b}.png")
            print("B", train_b, test_b, model, res["splitB"][-1]["accuracy"])
    pd.DataFrame(res["splitB"]).to_csv(OUT / "splitB.csv", index=False)

    # ---------------- confound check: can the features tell the capture batch apart
    # inside one freshness class? If yes, the features also carry session conditions.
    res["batch_check"] = {}
    cv = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
    for cls in CLASSES:
        d = df[df["class"] == cls]
        acc = cross_val_score(make_pipeline(StandardScaler(), SVC(C=10)), d[sets["All (+ shape)"]],
                              d["batch"], groups=d["group"], cv=cv).mean()
        res["batch_check"][cls] = {"accuracy": float(acc),
                                   "majority": float(d["batch"].value_counts().max() / len(d))}

    # ---------------- figures
    abl = pd.DataFrame(ablation).pivot(index="features", columns="model", values="macro_f1")
    abl = abl.loc[list(sets)]
    ax = abl.plot.bar(figsize=(6.5, 4.0), rot=0)
    ax.set_ylabel("Test macro F1"); ax.set_ylim(0, 1); ax.set_xlabel("")
    ax.legend(title="", loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=3, frameon=False)
    ax.set_title("Feature ablation, grouped random split")
    plt.tight_layout(); plt.savefig(FIG / "ablation.png", dpi=200); plt.close()
    segmentation_figure(df)
    sample_outputs_figure(df)

    (OUT / "results.json").write_text(json.dumps(res, indent=2, default=float))
    print(json.dumps({k: v for k, v in res.items() if k not in ("splitA",)}, indent=1, default=float))


if __name__ == "__main__":
    main()
