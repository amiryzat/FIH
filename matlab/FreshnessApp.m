function FreshnessApp
%FRESHNESSAPP Prototype: grade a mackerel eye photo step by step.
%   Run run_all.m once first (it saves models/svm_matlab.mat), then:
%       >> FreshnessApp
%   Tab 1 shows each pipeline step for a held-out test image or a loaded
%   photo: resized input, CLAHE result, segmentation, features, prediction.
%   Tab 2 shows the test results saved by run_all.m.

here = fileparts(mfilename('fullpath'));
root = fileparts(here);
addpath(here);
S = load(localCopy(fullfile(root, 'models', 'svm_matlab.mat')));
M = S.svmModel;
dataDir = localDataset(fullfile(root, 'images', 'xzyx7pbr3w-1'));
figDir = fullfile(root, 'report', 'figures_matlab');
res = jsondecode(fileread(localCopy(fullfile(root, 'results', 'matlab', 'results.json'))));

fig = uifigure('Name', 'Mackerel eye freshness grader', 'Position', [80 80 1180 720]);
tabs = uitabgroup(fig, 'Position', [0 0 1180 720]);

% ---------------------------------------------------------------- tab 1
t1 = uitab(tabs, 'Title', 'Grade an image');
items = [{'(choose a held-out test image)'}; cellstr(M.testClasses + " / " + M.testFiles)];
uilabel(t1, 'Position', [20 650 200 22], 'Text', 'Unseen test image:');
dd = uidropdown(t1, 'Position', [150 650 420 22], 'Items', items, 'ValueChangedFcn', @pickTest);
uibutton(t1, 'Position', [590 650 160 24], 'Text', 'Load my own photo...', 'ButtonPushedFcn', @loadOwn);
axs = gobjects(1, 3);
caps = {'1. Resized and denoised', '2. CLAHE on brightness', '3. Segmentation'};
for k = 1:3
    axs(k) = uiaxes(t1, 'Position', [20 + (k - 1) * 290, 320, 280, 300]);
    title(axs(k), caps{k}); axis(axs(k), 'off');
end
lblTrue = uilabel(t1, 'Position', [20 280 560 22], 'Text', '');
lblPred = uilabel(t1, 'Position', [20 245 860 30], 'Text', 'Predicted class: -', ...
    'FontSize', 20, 'FontWeight', 'bold');
lblSeg = uilabel(t1, 'Position', [20 215 860 22], 'Text', '');
uilabel(t1, 'Position', [20 20 860 40], 'WordWrap', 'on', 'Text', ['Highly fresh = day 1 to 2, ', ...
    'fresh = day 3 to 4, not fresh = day 5 to 6. Trained on FFE dataset photos only; ', ...
    'not validated for other cameras or lighting.']);
tbl = uitable(t1, 'Position', [890 20 270 600], 'ColumnName', {'Feature', 'Value'}, ...
    'ColumnWidth', {160, 90});
uilabel(t1, 'Position', [890 625 270 22], 'Text', '4. Extracted feature values');

% ---------------------------------------------------------------- tab 2
t2 = uitab(tabs, 'Title', 'Test results');
A = res.splitA;
svm = A.ablation(strcmp({A.ablation.model}, 'SVM (RBF)') & strcmp({A.ablation.features}, 'All (+ shape)'));
uilabel(t2, 'Position', [20 640 1100 30], 'FontSize', 16, 'Text', sprintf( ...
    'Grouped random split: SVM accuracy %.1f%%, macro F1 %.3f, majority baseline %.1f%%', ...
    100 * svm.accuracy, svm.macro_f1, 100 * A.majority_baseline));
showImage(t2, fullfile(figDir, 'cm_splitA_svm.png'), [20 300 400 330]);
showImage(t2, fullfile(figDir, 'ablation.png'), [440 300 520 330]);
B = struct2table(res.splitB);
uitable(t2, 'Position', [20 60 700 220], 'Data', B(:, {'train', 'test', 'model', 'accuracy', 'macro_f1'}));
uilabel(t2, 'Position', [740 60 420 220], 'WordWrap', 'on', 'Text', ['Batch split: trained on one ', ...
    'capture month and tested on the other. Each freshness class was photographed on its own ', ...
    'days, so across batches accuracy falls to chance: part of the random-split accuracy comes ', ...
    'from capture conditions, not freshness.']);

% ---------------------------------------------------------------- callbacks
    function pickTest(~, ~)
        if dd.Value == string(items{1}), return; end
        parts = split(string(dd.Value), " / ");
        lblTrue.Text = "True class: " + parts(1);
        gradeImage(imread(fullfile(dataDir, "Rastrelliger Faughni - " + parts(1), parts(2))));
    end

    function loadOwn(~, ~)
        [f, p] = uigetfile({'*.jpg;*.jpeg;*.png', 'Images'});
        figure(fig);
        if isequal(f, 0), return; end
        lblTrue.Text = "File: " + f;
        gradeImage(imread(fullfile(p, f)));
    end

    function gradeImage(rgb)
        [pre, seg, f, names] = processImage(rgb);
        imshow(pre.rgb, 'Parent', axs(1));
        imshow(pre.enhanced, 'Parent', axs(2));
        imshow(pre.rgb, 'Parent', axs(3)); hold(axs(3), 'on');
        viscircles(axs(3), seg.eye(1:2), seg.eye(3), 'Color', 'g', 'LineWidth', 1);
        visboundaries(axs(3), seg.pupilMask, 'Color', 'r', 'LineWidth', 1);
        hold(axs(3), 'off');
        Z = (f - M.mu) ./ M.sd;
        lblPred.Text = "Predicted class: " + M.classes{predict(M.model, Z)};
        lblSeg.Text = "Segmentation steps used: " + seg.method;
        if ~startsWith(seg.method, 'hough+hough')
            lblSeg.Text = lblSeg.Text + "  (a fallback step was used, treat with care)";
        end
        tbl.Data = table(names(:), round(f(:), 4));
    end
end


function showImage(parent, file, pos)
if isfile(file)
    uiimage(parent, 'ImageSource', localCopy(file), 'Position', pos);
end
end


function tmp = localCopy(file)
% Read MATLAB Drive files through a local temp copy (more reliable in MATLAB Online).
% A file that MATLAB Drive is still syncing can copy as 0 bytes, so retry.
[~, name, ext] = fileparts(file);
tmp = fullfile(tempdir, [name ext]);
for k = 1:30
    copyfile(file, tmp, 'f');
    d = dir(tmp);
    if d.bytes > 0, return; end
    pause(1);
end
error('Could not read %s', file);
end
