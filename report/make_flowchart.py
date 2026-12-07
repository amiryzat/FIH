"""Draws the workflow as implemented in matlab/*.m.

report/figures/flowchart.png       4 boxes per row (report, slides)
report/figures/flowchart_2col.png  2 boxes per row (one column of the IEEE paper)
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

BOXES = [  # (title, body, highlighted)
    ("Input image", "Cropped mackerel\neye photograph", False),
    ("Preprocessing", "Resize 256 x 256, median 5x5\nHSV, grayscale, CLAHE on V", False),
    ("Pupil detection", "Hough circle, strongest edge\nfallback: Otsu + morphology", False),
    ("Eye segmentation", "Concentric Hough circle\nfallback: 1.8 x pupil radius", False),
    ("Feature extraction", "HSV stats (eye, iris, pupil)\nGLCM + LBP, pupil shape", True),
    ("Standardise", "Mean and SD from\ntraining data only", False),
    ("Classification", "SVM (RBF), selected\nKNN, Random Forest", True),
    ("Freshness class", "Highly fresh, fresh\nor not fresh", False),
]
EDGE, ARROW = "#4a5a6a", dict(arrowstyle="-|>", color="#4a5a6a", lw=1.6)


def draw(ncols, out, title=True):
    W, H, GX, GY = 3.0, 1.35, 0.55, 0.9
    nrows = len(BOXES) // ncols
    total_w = ncols * W + (ncols - 1) * GX
    total_h = nrows * H + (nrows - 1) * GY
    fig, ax = plt.subplots(figsize=(total_w + 0.4, total_h + (1.2 if title else 0.4)))
    ax.set_xlim(-0.2, total_w + 0.2)
    ax.set_ylim(-0.2, total_h + (0.9 if title else 0.2))
    ax.axis("off")
    if title:
        ax.text(total_w / 2, total_h + 0.45, "Implemented workflow", ha="center",
                fontsize=17, weight="bold", color="#1f2d3d")
    pos = []
    for i, (t, body, hi) in enumerate(BOXES):
        r, c = divmod(i, ncols)
        x, y = c * (W + GX), (nrows - 1 - r) * (H + GY)
        pos.append((x, y))
        ax.add_patch(FancyBboxPatch((x, y), W, H, boxstyle="round,pad=0.02,rounding_size=0.15",
                                    fc="#e3eefb" if hi else "#f5f7fa", ec=EDGE, lw=1.4))
        ax.text(x + W / 2, y + H * 0.72, t, ha="center", va="center", fontsize=13,
                weight="bold", color="#1f2d3d")
        ax.text(x + W / 2, y + H * 0.33, body, ha="center", va="center", fontsize=10.5,
                color="#3a4a5a", linespacing=1.4)
    for i in range(len(BOXES) - 1):
        (x, y), (x2, y2) = pos[i], pos[i + 1]
        if (i + 1) % ncols:          # same row: straight arrow
            ax.annotate("", (x2, y + H / 2), (x + W, y + H / 2), arrowprops=ARROW)
        else:                        # end of row: elbow to the start of the next row
            mid = y2 + H + GY / 2
            ax.plot([x + W / 2, x + W / 2, x2 + W / 2], [y, mid, mid], color=EDGE, lw=1.6)
            ax.annotate("", (x2 + W / 2, y2 + H), (x2 + W / 2, mid), arrowprops=ARROW)
    fig.savefig(Path(__file__).parent / "figures" / out, dpi=200, bbox_inches="tight")
    plt.close(fig)


draw(4, "flowchart.png")
draw(2, "flowchart_2col.png", title=False)
