function [pre, seg, f, names] = processImage(rgb)
%PROCESSIMAGE Full per-image chain used by run_all.m and FreshnessApp.m:
%preprocess -> segment -> extract features.
pre = preprocessImage(rgb);
seg = segmentEye(pre);
[f, names] = extractFeatures(pre, seg);
end
