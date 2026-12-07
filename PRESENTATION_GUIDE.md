# CSC566 group Phishr: where everything is, and how to demo it

Group Phishr (A4CDCS2306B): Mohamad Amir Izzat bin Rosdi, Muhammad Adli Fadhlan bin Azame, Muhammad Izzuddin bin Izad Emi. Lecturer: Ts. Dr. Zaaba bin Ahmad.

## 1. Where the files are

The project exists in two places with the same contents:

- **Your Mac:** `VsCode Project/Visio`
- **MATLAB Drive (MATLAB Online):** the `Visio` folder. This is the copy you run for the demo.

| What | Where | What it is |
|---|---|---|
| **Data** | `images/xzyx7pbr3w-1/Rastrelliger Faughni - Highly Fresh`, `- Fresh`, `- Not Fresh` | The 769 mackerel eye photos (336 / 216 / 217). The other species' folders are not used. |
| **Code (submit this)** | `matlab/` | `preprocessImage.m` (step 1), `segmentEye.m` (step 2), `extractFeatures.m` (step 3), `processImage.m` (runs steps 1 to 3), `run_all.m` (all experiments), `FreshnessApp.m` (prototype), `localDataset.m` (copies the images to fast local storage) |
| **Trained model** | `models/svm_matlab.mat` | The SVM used by the app |
| **Test results** | `results/matlab/` | `results.json` (every number), `ablation_splitA.csv` (model and feature comparison), `splitB.csv` (month test), `features.csv` (43 features for every image) |
| **Result figures** | `report/figures_matlab/` | Confusion matrices, ablation chart, segmentation examples, app screenshots |
| **Final report** | `final_report/` | `CSC566_Final_Report` (docx + pdf) |
| **Paper** | `paper/` | `CSC566_Paper_IEEE` (docx + pdf) |
| **Slides** | `report/` | `CSC566_Slides` (pptx + pdf) |
| **Proposal** | `proposal/` | `CSC566_Fish_Freshness_Proposal_Revised` (docx + pdf), with the same cover as the report |
| **Flowchart** | `report/figures/flowchart.png` | The workflow diagram |

These are **not** part of the submission: `src/`, `app/`, `results/*.csv` outside `matlab/`, `models/svm_all.joblib` and `report/old_python_draft/`. They hold the first Python draft. The `*.zip` files in MATLAB Drive are upload leftovers and can be deleted.

## 2. The numbers to know

| Test | Result |
|---|---|
| Grouped random split, 615 train / 154 test, SVM (main model) | **76.6% accuracy**, macro F1 0.758 |
| Same split, Random Forest / KNN | 77.9% / 76.0% |
| Guessing the biggest class every time (baseline) | 43.5% |
| SVM over 5 different random splits | 75.2% ± 2.7 |
| Train on one month, test on the other | 35.0% to 44.2% |
| Telling October photos from November photos inside one class | at least 95.4% |
| Segmentation: pupil found by Hough | 768 of 769 images |

## 3. Live demo in MATLAB Online (about 5 minutes)

**Before class:**
1. Sign in at matlab.mathworks.com and click **Open MATLAB Online**.
2. In the Command Window, type `cd Visio/matlab` and press Enter.
3. Run `FreshnessApp` once to check that it opens. The first open in a session copies the images to local storage, which can take up to a minute. After that it's fast.

You do **not** need to run `run_all` during the demo. The results are already saved.

**During the demo:**

1. **Show the flowchart** (the slides, or `report/figures/flowchart.png`). Say: preprocessing, then segmentation, then feature extraction, then classification.
2. **Type `FreshnessApp`.** On the **Grade an image** tab, open the drop-down. It lists only test images the model has never seen.
   - Pick a *Highly Fresh* image. Point at the three panels: (1) resized and median filtered, (2) CLAHE on brightness, (3) green eye circle and red pupil outline.
   - Point at the feature table on the right: 27 colour, 14 texture and 2 shape values.
   - Point at **True class** and **Predicted class**.
   - Repeat with a *Fresh* image and a *Not Fresh* image. If one is predicted wrong, that's fine: say the test accuracy is about 77%, so some mistakes are expected.
3. **Open the Test results tab.**
   - The heading shows the SVM accuracy, the macro F1 and the baseline.
   - **Confusion matrix:** the diagonal holds the correct predictions. Highly fresh is recognised best. Most errors involve the middle grade, fresh: highly fresh or not fresh eyes predicted as fresh, and some fresh eyes predicted as not fresh.
   - **Ablation chart:** colour features alone already reach about 74%. Texture and shape add a little. SVM, KNN and Random Forest are close.
   - **Table at the bottom:** the month test. Use it for the question in section 4.
4. *(Optional, if asked how the results were made.)* Type `edit run_all` to show the code, and explain that it extracts features for all 769 images, does a grouped 80/20 split, runs a grid search with 5-fold cross-validation, then tests once. A full run takes about 4 minutes in MATLAB Online because the features are cached. Don't run it live unless there's time.

## 4. The question you will probably get: "Why does it fail across months?"

Short answer:

> "Each freshness class was photographed on its own days. If we train on November photos and test on October photos, accuracy drops to around 35 to 44%, close to guessing. Inside one class, our features can tell an October photo from a November photo 95% of the time. So part of the 77% comes from recognising the photo session (lighting, background, batch of fish), not only freshness. The 77% is an upper bound for photos from the same sessions. To fix it, the dataset would need every freshness grade photographed in the same session, ideally the same fish followed over several days."

Present this as a finding, not a failure: you tested more strictly than the usual random split and showed why the dataset limits what any model can claim.

## 5. Other questions you might get

- **Why SVM?** It was planned as the main model and it had the best cross-validation score. Random Forest scored slightly higher on the test set (77.9% vs 76.6%), which is within the normal spread of about 2.7 points.
- **Why group burst photos?** Several crops come from the same photo, taken in the same second. If one copy is in training and another in testing, the score is inflated, so the 544 capture groups never cross the split.
- **How good is the segmentation?** In a visual check of 60 random images, the pupil outline was acceptable in 50, the eye circle in 47, and both in 42. The examples are in `report/figures_matlab/segmentation_audit.png`.
- **What features matter most?** Colour (HSV mean, standard deviation and skewness in the eye, the iris and the pupil). Earlier work on this dataset found the same.

## 6. Slides

`report/CSC566_Slides.pptx` follows this order: problem, dataset, workflow, segmentation, features, results, ablation, month test, prototype, conclusion. Every figure in it comes from the MATLAB run.
