"""Per-image pipeline: preprocessing, eye segmentation and feature extraction.

The same functions are used by the experiments (src/experiments.py) and by the
Streamlit prototype (app/app.py), so the flowchart describes both.
"""
import cv2
import numpy as np
from scipy.stats import skew
from skimage.feature import graycomatrix, graycoprops, local_binary_pattern

SIZE = 256  # every image is resized to SIZE x SIZE pixels


# ---------------------------------------------------------------- 1. preprocessing
def preprocess(bgr):
    """Resize, median denoise, convert to HSV and grayscale, CLAHE on brightness."""
    img = cv2.resize(bgr, (SIZE, SIZE), interpolation=cv2.INTER_AREA)
    img = cv2.medianBlur(img, 5)
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    hsv[..., 2] = clahe.apply(hsv[..., 2])          # equalise brightness only, keep colour
    enhanced = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
    gray = cv2.cvtColor(enhanced, cv2.COLOR_BGR2GRAY)
    return {"bgr": img, "enhanced": enhanced, "hsv": hsv, "gray": gray}


# ---------------------------------------------------------------- 2. segmentation
def _circle_mask(cx, cy, r):
    m = np.zeros((SIZE, SIZE), np.uint8)
    cv2.circle(m, (int(cx), int(cy)), int(r), 255, -1)
    return m


def _largest_central_component(binary):
    """Largest connected region, preferring regions close to the image centre."""
    n, lab, stats, cent = cv2.connectedComponentsWithStats(binary)
    best, best_score = 0, -1
    for i in range(1, n):
        d = np.hypot(*(cent[i] - SIZE / 2)) / SIZE
        score = stats[i, cv2.CC_STAT_AREA] * (1 - d)
        if score > best_score and d < 0.35:
            best, best_score = i, score
    return (lab == best).astype(np.uint8) * 255 if best else None


def _hough(blur, rmin, rmax):
    c = cv2.HoughCircles(blur, cv2.HOUGH_GRADIENT, dp=1.2, minDist=1, param1=80,
                         param2=20, minRadius=int(rmin), maxRadius=int(rmax))
    return [] if c is None else list(c[0][:15])  # 15 strongest candidates


def segment(pre):
    """Find the pupil and the eye (pupil plus iris ring).

    1. Pupil circle: Hough circle transform for small circles near the image
       centre, keeping the candidate with the darkest inside (the pupil is the
       darkest disc of the eye). Fallback: Otsu threshold, morphology and the
       largest central dark region.
    2. Eye circle: second Hough transform for circles concentric with the
       pupil and 1.3 to 2.6 times its radius (the outer edge of the bright
       iris ring). Fallback: 1.8 times the pupil radius.
    3. Pupil mask: Otsu threshold inside the eye circle, keeping the dark
       region that overlaps the pupil circle, so its real outline is kept for
       the shape features.
    """
    gray = pre["gray"]
    blur = cv2.GaussianBlur(gray, (7, 7), 2)
    ctr = SIZE / 2
    method = []

    # 1. pupil circle
    cands = [c for c in _hough(blur, SIZE * 0.07, SIZE * 0.25)
             if np.hypot(c[0] - ctr, c[1] - ctr) < SIZE * 0.22]
    if cands:
        px, py, pr = min(cands, key=lambda c: blur[_circle_mask(*c) > 0].mean())
        method.append("hough")
    else:
        central = _circle_mask(ctr, ctr, SIZE * 0.35)
        t, _ = cv2.threshold(blur[central > 0].reshape(-1, 1), 0, 255,
                             cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        dark = ((blur < t) & (central > 0)).astype(np.uint8) * 255
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
        dark = cv2.morphologyEx(cv2.morphologyEx(dark, cv2.MORPH_OPEN, k), cv2.MORPH_CLOSE, k)
        comp = _largest_central_component(dark)
        if comp is None:
            px, py, pr = ctr, ctr, SIZE * 0.15
            method.append("failed")       # centre guess, counted as a failure
        else:
            (px, py), pr = cv2.minEnclosingCircle(cv2.findNonZero(comp))
            pr = min(pr, SIZE * 0.25)
            method.append("otsu")

    # 2. eye circle concentric with the pupil
    cands = [c for c in _hough(blur, pr * 1.3, min(pr * 2.6, SIZE * 0.48))
             if np.hypot(c[0] - px, c[1] - py) < pr * 0.5]
    if cands:
        eye = tuple(float(v) for v in cands[0])
        method.append("hough")
    else:
        eye = (float(px), float(py), float(min(pr * 1.8, SIZE * 0.48)))
        method.append("ratio")
    eye_mask = _circle_mask(*eye)

    # 3. pupil mask: dark pixels inside the eye, the region overlapping the pupil circle
    t, _ = cv2.threshold(blur[eye_mask > 0].reshape(-1, 1), 0, 255,
                         cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    dark = ((blur < t) & (_circle_mask(px, py, pr * 1.15) > 0)).astype(np.uint8) * 255
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    dark = cv2.morphologyEx(cv2.morphologyEx(dark, cv2.MORPH_OPEN, k), cv2.MORPH_CLOSE, k)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(dark)
    if n > 1 and stats[1:, cv2.CC_STAT_AREA].max() > 0.3 * np.pi * pr ** 2:
        pupil = (lab == 1 + stats[1:, cv2.CC_STAT_AREA].argmax()).astype(np.uint8) * 255
    else:
        pupil = _circle_mask(px, py, pr)   # threshold did not isolate it, use the circle
        method.append("pupilcircle")
    return {"eye": eye, "pupil_circle": (px, py, pr), "eye_mask": eye_mask,
            "pupil_mask": pupil, "method": "+".join(method)}


def overlay(pre, seg):
    """Drawing of the segmentation for display: eye circle green, pupil outline red."""
    out = pre["bgr"].copy()
    x, y, r = seg["eye"]
    cv2.circle(out, (int(x), int(y)), int(r), (0, 255, 0), 2)
    cnts, _ = cv2.findContours(seg["pupil_mask"], cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(out, cnts, -1, (0, 0, 255), 2)
    return out


# ---------------------------------------------------------------- 3. features
def _hsv_stats(hsv, mask, prefix):
    px = hsv[mask > 0].astype(float)
    f = {}
    for i, ch in enumerate("hsv"):
        v = px[:, i]
        f[f"{prefix}_{ch}_mean"] = v.mean()
        f[f"{prefix}_{ch}_std"] = v.std()
        f[f"{prefix}_{ch}_skew"] = skew(v) if v.std() > 0 else 0.0
    return f


def extract_features(pre, seg):
    """Colour, texture and shape features, returned as an ordered dict."""
    hsv, gray = pre["hsv"], pre["gray"]
    eye_m, pup_m = seg["eye_mask"], seg["pupil_mask"]
    iris_m = cv2.subtract(eye_m, pup_m)

    # colour: HSV mean, SD and skewness in the whole eye, the iris ring and the pupil
    f = {}
    f.update(_hsv_stats(hsv, eye_m, "col_eye"))
    f.update(_hsv_stats(hsv, iris_m, "col_iris"))
    f.update(_hsv_stats(hsv, pup_m, "col_pupil"))

    # texture: GLCM on the eye bounding box (32 grey levels, distance 1, 4 angles averaged)
    x, y, r = (int(v) for v in seg["eye"])
    x0, y0, x1, y1 = max(x - r, 0), max(y - r, 0), min(x + r, SIZE), min(y + r, SIZE)
    patch = (gray[y0:y1, x0:x1] // 8).astype(np.uint8)
    glcm = graycomatrix(patch, [1], [0, np.pi / 4, np.pi / 2, 3 * np.pi / 4],
                        levels=32, symmetric=True, normed=True)
    for p in ("contrast", "correlation", "energy", "homogeneity"):
        f[f"tex_glcm_{p}"] = graycoprops(glcm, p).mean()

    # texture: uniform LBP histogram (P=8, R=1, 10 bins) inside the eye mask
    lbp = local_binary_pattern(gray, 8, 1, "uniform")
    hist, _ = np.histogram(lbp[eye_m > 0], bins=10, range=(0, 10), density=True)
    for i, h in enumerate(hist):
        f[f"tex_lbp_{i}"] = h

    # shape: pupil circularity and pupil-to-eye area ratio
    cnts, _ = cv2.findContours(pup_m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    c = max(cnts, key=cv2.contourArea)
    area, per = cv2.contourArea(c), cv2.arcLength(c, True)
    f["shp_pupil_circularity"] = 4 * np.pi * area / per ** 2 if per else 0.0
    f["shp_pupil_eye_ratio"] = (pup_m > 0).sum() / max((eye_m > 0).sum(), 1)
    return f


def process(bgr):
    """Full per-image chain: preprocess, segment, extract features."""
    pre = preprocess(bgr)
    seg = segment(pre)
    return pre, seg, extract_features(pre, seg)


if __name__ == "__main__":  # self-check on a synthetic eye
    img = np.full((300, 300, 3), 180, np.uint8)
    cv2.circle(img, (150, 150), 90, (40, 90, 160), -1)
    cv2.circle(img, (150, 150), 45, (10, 10, 10), -1)
    pre, seg, f = process(img)
    assert seg["method"].startswith("hough"), seg["method"]
    assert 0.15 < f["shp_pupil_eye_ratio"] < 0.4, f["shp_pupil_eye_ratio"]
    assert f["shp_pupil_circularity"] > 0.8
    print("ok", seg["method"], len(f), "features")
