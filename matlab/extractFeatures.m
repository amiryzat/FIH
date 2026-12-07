function [f, names] = extractFeatures(pre, seg)
%EXTRACTFEATURES Step 3 of the flowchart: 43 colour, texture and shape features.
%   Colour (27): mean, SD and skewness of H, S and V in the whole eye, the
%                iris ring (eye minus pupil) and the pupil.
%   Texture (14): GLCM contrast, correlation, energy and homogeneity
%                 (32 grey levels, distance 1, 4 angles averaged) and a
%                 10-bin uniform rotation-invariant LBP histogram (P=8, R=1).
%   Shape (2): pupil circularity (4*pi*A/P^2) and pupil-to-eye area ratio.
%   Returns a 1x43 row vector f and the matching feature names.

eyeM = seg.eyeMask;
pupM = seg.pupilMask;
irisM = eyeM & ~pupM;
f = []; names = {};

% ---- colour
regions = {eyeM, irisM, pupM};
regionNames = {'eye', 'iris', 'pupil'};
chan = 'hsv';
for k = 1:3
    for ch = 1:3
        band = pre.hsv(:, :, ch);
        v = band(regions{k});
        if isempty(v), v = 0; end
        f = [f, mean(v), std(v, 1), skew(v)]; %#ok<AGROW>
        names = [names, strcat('col_', regionNames{k}, '_', chan(ch), {'_mean', '_std', '_skew'})]; %#ok<AGROW>
    end
end

% ---- texture: GLCM on the bounding box of the eye circle
S = size(pre.gray, 1);
x0 = max(round(seg.eye(1) - seg.eye(3)), 1); x1 = min(round(seg.eye(1) + seg.eye(3)), S);
y0 = max(round(seg.eye(2) - seg.eye(3)), 1); y1 = min(round(seg.eye(2) + seg.eye(3)), S);
patch = pre.gray(y0:y1, x0:x1);
glcm = graycomatrix(patch, 'NumLevels', 32, 'GrayLimits', [0 1], ...
    'Offset', [0 1; -1 1; -1 0; -1 -1], 'Symmetric', true);
p = graycoprops(glcm, {'Contrast', 'Correlation', 'Energy', 'Homogeneity'});
g = [mean(p.Contrast), mean(p.Correlation, 'omitnan'), mean(p.Energy), mean(p.Homogeneity)];
g(isnan(g)) = 0;
f = [f, g];
names = [names, {'tex_glcm_contrast', 'tex_glcm_correlation', 'tex_glcm_energy', 'tex_glcm_homogeneity'}];

% ---- texture: uniform LBP histogram inside the eye mask
codes = lbpUniform(pre.gray);
h = histcounts(codes(eyeM), -0.5:1:9.5);
f = [f, h / max(sum(h), 1)];
names = [names, arrayfun(@(i) sprintf('tex_lbp_%d', i), 0:9, 'UniformOutput', false)];

% ---- shape
st = regionprops(pupM, 'Area', 'Perimeter');
if isempty(st)
    circ = 0;
else
    [~, k] = max([st.Area]);
    circ = 4 * pi * st(k).Area / max(st(k).Perimeter, eps) ^ 2;
end
f = [f, circ, nnz(pupM) / max(nnz(eyeM), 1)];
names = [names, {'shp_pupil_circularity', 'shp_pupil_eye_ratio'}];
end


function s = skew(v)
% Sample skewness (third standardised moment), no toolbox needed.
sd = std(v, 1);
if sd == 0, s = 0; else, s = mean((v - mean(v)) .^ 3) / sd ^ 3; end
end


function codes = lbpUniform(img)
% Rotation-invariant uniform LBP, P = 8 neighbours on a circle of radius 1
% (bilinear interpolation for the diagonal neighbours). Codes 0..8 are the
% number of 1-bits of a uniform pattern; 9 means non-uniform.
[X, Y] = meshgrid(1:size(img, 2), 1:size(img, 1));
P = 8; bits = false([size(img), P]);
for q = 0:P - 1
    a = 2 * pi * q / P;
    nb = interp2(X, Y, img, X + cos(a), Y - sin(a), 'linear', 0);
    bits(:, :, q + 1) = nb >= img;
end
U = sum(abs(diff(cat(3, bits, bits(:, :, 1)), 1, 3)), 3);   % 0/1 transitions
codes = sum(bits, 3);
codes(U > 2) = 9;
end
