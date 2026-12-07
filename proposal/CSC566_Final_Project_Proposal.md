# CSC566 Final Project Proposal: Fish Freshness Classification

6 December 2026

## 1. Problem statement

This project classifies the freshness of the mackerel *Rastrelliger faughni* from a photograph of its eye into three classes: highly fresh, fresh and not fresh.

Buyers often judge fish freshness visually, and those judgments depend on experience \[2, 3\]. Eye appearance changes with storage time \[2\]. A photo-based prototype can test how consistently those visual changes distinguish the dataset’s three freshness grades.

The scope is deliberately narrow: one species, one body part, three classes. This keeps the pipeline explainable, since every step (segmentation, colour, texture) can be shown and justified in the report.

## 2. Objectives

1.  Preprocess and segment the eye region in *Rastrelliger faughni* images so that features come from the eye and not the background.

2.  Extract HSV colour statistics and GLCM and LBP texture features. Evaluate whether pupil circularity and pupil-to-eye area ratio add value when the pupil can be segmented.

3.  Train and compare SVM, KNN and Random Forest classifiers, and report accuracy, macro F1 and a confusion matrix on unseen test images.

## 3. Dataset

The project uses the *Rastrelliger faughni* subset of the [Freshness of the Fish Eyes (FFE) dataset](https://data.mendeley.com/datasets/xzyx7pbr3w) \[1\]. The dataset was introduced by Prasetyo et al. \[6\]. The full dataset holds 4,392 fish-eye images from eight species. The mackerel subset has 769 images.

| Item        | Details                                                      |
|-------------|--------------------------------------------------------------|
| Name        | The Freshness of the Fish Eyes Dataset                       |
| Link        | <https://data.mendeley.com/datasets/xzyx7pbr3w/1>            |
| DOI         | 10.17632/xzyx7pbr3w.1 (version 1, published 31 January 2022) |
| Licence     | CC BY 4.0                                                    |
| Subset used | *Rastrelliger faughni*, 769 images                           |

| Class        | Storage time | Images |
|--------------|--------------|--------|
| Highly fresh | Day 1 to 2   | 336    |
| Fresh        | Day 3 to 4   | 216    |
| Not fresh    | Day 5 to 6   | 217    |

The class counts were confirmed by counting the images in the downloaded dataset folders \[1\], and they match the published breakdown for Rastrelliger faughni \[7, Table 1\]. Highly fresh is the largest class and accounts for 43.7% of the subset.

The dataset contains cropped fish-eye photographs. Evaluation will use this type of input.

**Labelled sample images**

<img src="../images/media/samples.png" style="width:4.3in" alt="Two labelled Rastrelliger faughni eye images per class: highly fresh, fresh, not fresh." />

Figure 1. Labelled *Rastrelliger faughni* eye images from the FFE dataset \[1\], two per freshness class (columns: highly fresh, fresh, not fresh).

## 4. Proposed methodology

<img src="../images/media/image1.png" style="width:6in;height:2.04167in" alt="Input, preprocessing, eye segmentation, eye region, colour and texture features, scaling, classification and freshness class." />

Figure 2. Image processing and classification workflow.

Training and test images follow the same processing steps. During cross-validation, fit feature scaling and the classifier on each training fold. Refit them on the full training split before the final holdout test.

The main prototype extracts colour and texture from the eye region. Pupil shape is assessed in a separate feature comparison.

**Preprocessing.** Each image is resized to a fixed size, denoised with a median filter, and converted to HSV and grayscale. CLAHE is applied to the brightness channel to reduce the effect of uneven lighting.

**Eye segmentation.** Locate the eye in the grayscale image with a Hough circle transform. If it returns no usable circle, apply Otsu thresholding, morphological opening and closing, and select the largest plausible connected region. If neither method identifies an eye, use the central crop of the original eye image for colour and texture and log the fallback. For the separate shape experiment, apply a second threshold within the eye region to isolate the pupil.

**Feature extraction.**

| Feature group | Features | What it captures |
|----|----|----|
| Colour | Mean, standard deviation and skewness of H, S and V inside the eye region | Fading and discolouration. Colour statistics were the strongest single feature group in earlier work on this dataset \[2\]. |
| Texture | GLCM (contrast, correlation, energy, homogeneity) and an LBP histogram | Cloudiness and surface roughness of the eye |
| Shape | Pupil circularity and pupil-to-eye area ratio | Pupil deformation. Evaluated only on images with usable pupil masks. |

Standardise features using the training data statistics for the current fold or final fit.

**Classification.** Compare an RBF-kernel SVM, KNN and Random Forest on the same colour and texture features. The SVM follows prior work pairing HSV with GLCM \[5\]. Use a grid search with five-fold cross-validation on the training split and select the model by validation macro F1.

Handcrafted features have already been tried on the full FFE dataset across all eight species \[2\]. This project differs by focusing on one species with eye segmentation, an ablation and a prototype that shows each step.

## 5. Evaluation plan

Reserve approximately 20% of the images for a stratified holdout test (about 154 test and 615 training images). Use the training split for model selection and feature comparisons. Where fish identifiers are available, keep images of the same fish together and preserve class proportions as closely as grouping permits.

- **Unseen-image test:** the final model predicts every test image, and its labels are compared with the dataset labels.

- **Metrics:** overall accuracy, per-class precision, recall and F1, macro F1 (because the classes are unequal), and a confusion matrix.

- **Model comparison:** compare SVM, KNN and Random Forest using the same five training folds. Evaluate the selected model once on the held-out test set.

- **Feature ablation:** compare colour alone with colour plus texture on the same training folds. For shape, compare colour plus texture with and without shape on identical folds restricted to images with usable pupil masks. Report how many images qualify.

- **Reference point:** predict the most frequent training class for every test image and report its measured test accuracy. Highly fresh accounts for 43.7% of the full subset.

- **Leakage check:** use specimen IDs where available to group images in both the holdout split and training folds. Check for duplicate images before splitting and keep duplicates in the same group.

- **Segmentation check:** report central-crop fallback frequency and visually audit a sample of masks. Include all held-out images in the prototype’s test results.

## 6. Expected output

The prototype is a simple interface where the user loads a mackerel eye image and sees each stage of the pipeline.

1.  The original image and the preprocessed image side by side.

2.  The segmented eye drawn over the original, or the crop used when segmentation fails.

3.  The colour and texture features used by the prototype.

4.  The predicted class (highly fresh, fresh or not fresh).

5.  A results page with the test-set accuracy, macro F1 and confusion matrix.

Prior work on the full eight-species dataset reported 77.56% accuracy for handcrafted feature fusion \[2\] and 85.99% for a deep-feature approach \[4\]. The target for this single-species prototype is at least 70% held-out accuracy. The report will give the measured result.

Most errors are expected between neighbouring classes (for example fresh and not fresh), since freshness changes gradually. The confusion matrix will show whether this holds.

## 7. References

1.  Prasetyo, E., Adityo, R. D., Suciati, N., and Fatichah, C. (2022). *The Freshness of the Fish Eyes Dataset*, Version 1. Mendeley Data. <https://doi.org/10.17632/xzyx7pbr3w.1> (dataset, CC BY 4.0).

2.  Hoang, P.-H., Trinh, N.-T., Tran, V.-M., and Phan, T.-T.-H. *Enhanced Fish Freshness Classification with Incremental Handcrafted Feature Fusion*. arXiv:2510.17145. <https://arxiv.org/abs/2510.17145>

3.  Prasetyo, E., Suciati, N., Sutramiani, N. P., Adiananda, and Dewi, A. P. W. K. (2024). DaFiF: A complete dataset for fish's freshness problems. *Data in Brief*, 57, 111016. <https://doi.org/10.1016/j.dib.2024.111016>

4.  Hoang, P.-H., Trinh, N.-T., Tran, V.-M., and Phan, T.-T.-H. *Deep Feature Optimization for Enhanced Fish Freshness Assessment*. arXiv:2510.24814. <https://arxiv.org/abs/2510.24814>

5.  Syarwani, M. I., Nugraha, G. S., Dwiyansaputra, R., and Khairunnas (2022). Classification of Nile Tilapia's Freshness Based on Eyes and Gills Using Support Vector Machine. In *Proceedings of MIMSE-I-C 2022*, Advances in Computer Science Research, vol. 102, pp. 156 to 168. Atlantis Press. <https://www.atlantis-press.com/article/125980156.pdf>

6.  Prasetyo, E., Purbaningtyas, R., Adityo, R. D., Suciati, N., and Fatichah, C. (2022). Combining MobileNetV1 and Depthwise Separable Convolution Bottleneck with Expansion for Classifying the Freshness of Fish Eyes. *Information Processing in Agriculture*. <https://doi.org/10.1016/j.inpa.2022.01.002>

7.  Madhu P. K., R., Sidharthan, R. K., Srinivaas, A., and Raju, G. (2026). LLM-guided expert feature extraction with fusion-based complementary learning network for fish freshness classification using eye images. Scientific Reports, 16, 24875. <https://doi.org/10.1038/s41598-026-55139-y>
