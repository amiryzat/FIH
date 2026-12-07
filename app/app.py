"""Streamlit prototype: run with  .venv/bin/streamlit run app/app.py"""
import json
import sys
from pathlib import Path

import cv2
import joblib
import numpy as np
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from pipeline import process, overlay  # noqa: E402
from experiments import DATA, grouped_split  # noqa: E402

st.set_page_config(page_title="Mackerel eye freshness grader", layout="wide")
bundle = joblib.load(ROOT / "models" / "svm_all.joblib")
results = json.loads((ROOT / "results" / "results.json").read_text())
FIG = ROOT / "report" / "figures"

st.title("Eye-based freshness grading of Rastrelliger mackerel")
tab_pred, tab_res = st.tabs(["Grade an image", "Test results"])

with tab_pred:
    # held-out test images (same split as the reported results) for the demo
    _, test = grouped_split(pd.read_csv(ROOT / "results" / "features.csv"))
    options = ["(upload my own)"] + [f"{r['class']} / {r['file']}" for _, r in test.iterrows()]
    choice = st.selectbox("Pick an unseen test image, or upload one", options)
    up = st.file_uploader("Cropped mackerel eye photo", type=["jpg", "jpeg", "png"]) \
        if choice == options[0] else None
    bgr = None
    if up:
        bgr = cv2.imdecode(np.frombuffer(up.read(), np.uint8), cv2.IMREAD_COLOR)
    elif choice != options[0]:
        cls, fname = choice.split(" / ")
        bgr = cv2.imread(str(DATA / f"Rastrelliger Faughni - {cls}" / fname))
        st.write(f"True class: **{cls}**")
    if bgr is not None:
        pre, seg, feats = process(bgr)
        rgb = lambda im: cv2.cvtColor(im, cv2.COLOR_BGR2RGB)
        c1, c2, c3 = st.columns(3)
        c1.image(rgb(pre["bgr"]), caption="1. Resized and denoised", width="stretch")
        c2.image(rgb(pre["enhanced"]), caption="2. CLAHE on brightness", width="stretch")
        c3.image(rgb(overlay(pre, seg)), caption=f"3. Segmentation ({seg['method']})",
                 width="stretch")
        if "hough+hough" not in seg["method"]:
            st.warning("Segmentation used a fallback step, so treat the result with care.")

        x = pd.DataFrame([feats])[bundle["features"]]
        pred = bundle["classes"][int(bundle["model"].predict(x)[0])]
        st.subheader(f"Predicted class: {pred}")
        st.caption("Highly fresh = day 1 to 2, fresh = day 3 to 4, not fresh = day 5 to 6. "
                   "The model was trained on the FFE dataset photos only and is not "
                   "validated for other cameras or lighting.")
        with st.expander("4. Extracted feature values"):
            st.dataframe(x.T.rename(columns={0: "value"}), width="stretch")

with tab_res:
    a = results["splitA"]
    st.subheader("Grouped random split (80/20, burst photos kept together)")
    m1, m2, m3 = st.columns(3)
    svm = next(r for r in a["ablation"] if r["model"] == "SVM (RBF)" and r["features"] == "All (+ shape)")
    m1.metric("SVM test accuracy", f"{svm['accuracy']:.1%}")
    m2.metric("SVM macro F1", f"{svm['macro_f1']:.3f}")
    m3.metric("Majority baseline", f"{a['majority_baseline']:.1%}")
    c1, c2 = st.columns(2)
    c1.image(str(FIG / "cm_splitA_svm.png"), caption="Confusion matrix, SVM")
    c2.image(str(FIG / "ablation.png"), caption="Feature ablation")
    st.dataframe(pd.DataFrame(a["ablation"])[["features", "model", "accuracy", "macro_f1"]],
                 width="stretch")

    st.subheader("Batch split (train on one month, test on the other)")
    st.dataframe(pd.DataFrame(results["splitB"])[["train", "test", "model", "accuracy", "macro_f1"]],
                 width="stretch")
    st.info("Each freshness class was photographed on its own days. Across capture "
            "batches the accuracy falls to chance, so part of the random-split accuracy "
            "comes from recognising capture conditions, not freshness.")
