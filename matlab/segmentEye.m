function seg = segmentEye(pre)
%SEGMENTEYE Step 2 of the flowchart: find the pupil, then the eye.
%   1. Pupil circle: imfindcircles for dark circles near the image centre,
%      keeping the candidate with the strongest edge (largest brightness step
%      from inside the circle to the ring just outside it). Fallback: Otsu
%      threshold, morphological opening and closing, largest central region.
%   2. Eye circle: imfindcircles (bright and dark polarity) for circles
%      concentric with the pupil and 1.3 to 2.6 times its radius, keeping the
%      one with the strongest edge (outer edge of the iris ring).
%      Fallback: 1.8 times the pupil radius.
%   3. Pupil mask: Otsu threshold inside the eye circle, keeping the dark
%      region that overlaps the pupil circle (real outline for shape features).
%   seg has fields eye [x y r], pupilCircle [x y r], eyeMask, pupilMask
%   (logical S x S) and method (text naming the steps that were used).

S = size(pre.gray, 1);
blur = imgaussfilt(pre.gray, 2);
ctr = (S + 1) / 2;
method = {};
warning('off', 'images:imfindcircles:warnForLargeRadiusRange');
warning('off', 'images:imfindcircles:warnForSmallRadius');

% ---- 1. pupil circle
[c, r] = imfindcircles(blur, round([0.07 0.25] * S), ...
    'ObjectPolarity', 'dark', 'Sensitivity', 0.92);
if isempty(r), c = zeros(0, 2); r = zeros(0, 1); end
keep = hypot(c(:, 1) - ctr, c(:, 2) - ctr) < 0.22 * S;
c = c(keep, :); r = r(keep);
c = c(1:min(15, end), :); r = r(1:min(15, end));      % 15 strongest
if ~isempty(r)
    % edge strength: ring just outside the circle minus the inside (pupil is dark)
    score = arrayfun(@(i) edgeStep(blur, S, c(i, :), r(i)), 1:numel(r));
    [~, k] = max(score);
    pupil = [c(k, :) r(k)];
    method{end + 1} = 'hough';
else
    central = circleMask(S, ctr, ctr, 0.35 * S);
    dark = blur < graythresh(blur(central)) & central;
    dark = imclose(imopen(dark, strel('disk', 4)), strel('disk', 4));
    comp = largestCentralComponent(dark);
    if any(comp(:))
        [yy, xx] = find(comp);
        cx = mean(xx); cy = mean(yy);
        pupil = [cx cy min(max(hypot(xx - cx, yy - cy)), 0.25 * S)];
        method{end + 1} = 'otsu';
    else
        pupil = [ctr ctr 0.15 * S];                  % centre guess, a failure
        method{end + 1} = 'failed';
    end
end
px = pupil(1); py = pupil(2); pr = pupil(3);

% ---- 2. eye circle, concentric with the pupil
rmin = max(round(1.3 * pr), 6);
rmax = round(min(2.6 * pr, 0.48 * S));
eye = [];
if rmax > rmin
    [c1, r1] = imfindcircles(blur, [rmin rmax], 'ObjectPolarity', 'bright', 'Sensitivity', 0.92);
    [c2, r2] = imfindcircles(blur, [rmin rmax], 'ObjectPolarity', 'dark', 'Sensitivity', 0.92);
    c = [reshape(c1, [], 2); reshape(c2, [], 2)]; r = [r1(:); r2(:)];
    keep = hypot(c(:, 1) - px, c(:, 2) - py) < 0.5 * pr;
    if any(keep)
        c = c(keep, :); r = r(keep);
        % the iris edge can be brighter or darker than the skin, so use the step size
        score = arrayfun(@(i) abs(edgeStep(blur, S, c(i, :), r(i))), 1:numel(r));
        [~, k] = max(score);
        eye = [c(k, :) r(k)];
        method{end + 1} = 'hough';
    end
end
if isempty(eye)
    eye = [px py min(1.8 * pr, 0.48 * S)];
    method{end + 1} = 'ratio';
end
eyeMask = circleMask(S, eye(1), eye(2), eye(3));

% ---- 3. pupil mask from a second Otsu threshold inside the eye
dark = blur < graythresh(blur(eyeMask)) & circleMask(S, px, py, 1.15 * pr);
dark = imclose(imopen(dark, strel('disk', 2)), strel('disk', 2));
cc = bwconncomp(dark);
areas = cellfun(@numel, cc.PixelIdxList);
if ~isempty(areas) && max(areas) > 0.3 * pi * pr ^ 2
    [~, k] = max(areas);
    pupilMask = false(S);
    pupilMask(cc.PixelIdxList{k}) = true;
else
    pupilMask = circleMask(S, px, py, pr);           % threshold failed, use circle
    method{end + 1} = 'pupilcircle';
end

seg.eye = eye;
seg.pupilCircle = pupil;
seg.eyeMask = eyeMask;
seg.pupilMask = pupilMask;
seg.method = strjoin(method, '+');
end


function d = edgeStep(img, S, c, r)
% Mean brightness of a thin ring just outside the circle minus a thin ring
% just inside it: large and positive for a dark disc on a brighter background.
inside = circleMask(S, c(1), c(2), r) & ~circleMask(S, c(1), c(2), 0.8 * r);
outside = circleMask(S, c(1), c(2), 1.2 * r) & ~circleMask(S, c(1), c(2), r);
d = mean(img(outside)) - mean(img(inside));
end


function m = circleMask(S, x, y, r)
[X, Y] = meshgrid(1:S, 1:S);
m = (X - x) .^ 2 + (Y - y) .^ 2 <= r ^ 2;
end


function out = largestCentralComponent(bw)
% Largest region weighted by closeness to the centre; empty if none is central.
S = size(bw, 1);
out = false(size(bw));
st = regionprops(bwconncomp(bw), 'Area', 'Centroid', 'PixelIdxList');
best = 0; bestScore = -1;
for i = 1:numel(st)
    d = hypot(st(i).Centroid(1) - S / 2, st(i).Centroid(2) - S / 2) / S;
    score = st(i).Area * (1 - d);
    if d < 0.35 && score > bestScore
        best = i; bestScore = score;
    end
end
if best > 0
    out(st(best).PixelIdxList) = true;
end
end
