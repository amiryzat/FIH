%RUN_ALL Feature extraction for every image, training, evaluation and figures.
%   Run from MATLAB with the Visio folder (or its matlab subfolder) open:
%       >> run_all
%   Needs: Image Processing Toolbox, Statistics and Machine Learning Toolbox.
%   Outputs: results/matlab/features.csv, results/matlab/results.json,
%   report/figures_matlab/*.png and models/svm_matlab.mat (used by FreshnessApp).

clear; close all;
here = fileparts(mfilename('fullpath'));
root = fileparts(here);
addpath(here);
dataDir = localDataset(fullfile(root, 'images', 'xzyx7pbr3w-1'));   % local copy, see localDataset.m
outDir = fullfile(root, 'results', 'matlab');
figDir = fullfile(root, 'report', 'figures_matlab');
if ~exist(outDir, 'dir'), mkdir(outDir); end
if ~exist(figDir, 'dir'), mkdir(figDir); end
if ~exist(fullfile(root, 'models'), 'dir'), mkdir(fullfile(root, 'models')); end
classes = {'Highly Fresh', 'Fresh', 'Not Fresh'};
SEED = 42;
modelNames = {'SVM (RBF)', 'KNN', 'Random Forest'};

%% 1. Features for all images (cached in features.csv)
featFile = fullfile(outDir, 'features.csv');
if isfile(featFile)
    T = readtable(viaTemp(featFile, 'read'), 'TextType', 'string');
else
    rows = {};
    for label = 1:3
        files = dir(fullfile(dataDir, ['Rastrelliger Faughni - ' classes{label}], '*.jpg'));
        for i = 1:numel(files)
            [~, seg, f, featNames] = processImage(imread(fullfile(files(i).folder, files(i).name)));
            tok = regexp(files(i).name, 'IMG_(\d{8})_(\d{6})', 'tokens', 'once');
            d = tok{1};
            batch = "Nov"; if d(5:6) == "10", batch = "Oct"; end
            % same capture second = same photo or burst, kept on one side of a split
            group = string(classes{label}) + "_" + d + "_" + tok{2};
            rows(end + 1, :) = [{string(files(i).name), label, string(classes{label}), ...
                string([d(1:4) '-' d(5:6) '-' d(7:8)]), batch, group, string(seg.method)}, num2cell(f)]; %#ok<SAGROW>
        end
        fprintf('features done: %s\n', classes{label});
    end
    T = cell2table(rows, 'VariableNames', [{'file', 'label', 'class', 'date', 'batch', 'group', 'seg_method'}, featNames]);
    writetable(T, viaTemp(featFile)); viaTemp(featFile, 'commit');
end
vars = T.Properties.VariableNames;
allF = vars(startsWith(vars, {'col_', 'tex_', 'shp_'}));
sets = struct('name', {'Colour only', 'Colour + texture', 'All (+ shape)'}, ...
    'cols', {allF(startsWith(allF, 'col_')), allF(startsWith(allF, {'col_', 'tex_'})), allF});
y = T.label;
groups = T.group;

res = struct();
res.n_images = height(T);
res.class_counts = containers.Map(classes, arrayfun(@(k) nnz(y == k), 1:3, 'UniformOutput', false));
res.batch_counts = struct('Oct', countMap(T, classes, "Oct"), 'Nov', countMap(T, classes, "Nov"));
res.n_groups = numel(unique(groups));
[m, ~, mi] = unique(T.seg_method);
res.seg_methods = containers.Map(cellstr(m), num2cell(accumarray(mi, 1)));
res.n_features = containers.Map({sets.name}, cellfun(@numel, {sets.cols}, 'UniformOutput', false));

%% 2. Split A: grouped, stratified 80/20 split
fold = groupedFolds(y, groups, 5, SEED);
tr = fold ~= 1; te = fold == 1;
A = struct('n_train', nnz(tr), 'n_test', nnz(te));
A.test_counts = containers.Map(classes, arrayfun(@(k) nnz(y(te) == k), 1:3, 'UniformOutput', false));
A.majority_baseline = mean(y(te) == mode(y(tr)));
abl = struct('features', {}, 'model', {}, 'cv_macro_f1', {}, 'accuracy', {}, 'macro_f1', {}, 'best_params', {});
for s = 1:numel(sets)
    X = T{:, sets(s).cols};
    for mI = 1:3
        best = gridSearch(modelNames{mI}, X(tr, :), y(tr), groups(tr), SEED);
        p = predictStd(best, X(te, :));
        [acc, f1, rep] = scores(y(te), p);
        abl(end + 1) = struct('features', sets(s).name, 'model', modelNames{mI}, ...
            'cv_macro_f1', best.cvScore, 'accuracy', acc, 'macro_f1', f1, 'best_params', best.paramText); %#ok<SAGROW>
        fprintf('%s | %s | acc %.3f | macro F1 %.3f\n', sets(s).name, modelNames{mI}, acc, f1);
        if s == 3
            tag = lower(strtok(modelNames{mI}));
            saveCM(y(te), p, classes, [modelNames{mI} ', grouped random split'], ...
                fullfile(figDir, ['cm_splitA_' tag '.png']));
            if mI == 1
                A.svm_report = reportMap(rep, classes, acc);
                svmModel = best; svmModel.featureNames = sets(s).cols; svmModel.classes = classes;
                svmModel.testFiles = T.file(te); svmModel.testClasses = T.class(te);
                mf = fullfile(root, 'models', 'svm_matlab.mat');
                save(viaTemp(mf), 'svmModel'); viaTemp(mf, 'commit');
            end
        end
    end
end
A.ablation = abl;
f = fullfile(outDir, 'ablation_splitA.csv'); writetable(struct2table(abl), viaTemp(f)); viaTemp(f, 'commit');

% repeat Split A with 5 random seeds (SVM, all features) to show the spread
X = T{:, allF};
accs = zeros(5, 1); f1s = zeros(5, 1);
for s = 0:4
    fs = groupedFolds(y, groups, 5, s);
    best = gridSearch('SVM (RBF)', X(fs ~= 1, :), y(fs ~= 1), groups(fs ~= 1), SEED);
    [accs(s + 1), f1s(s + 1)] = scores(y(fs == 1), predictStd(best, X(fs == 1, :)));
end
A.svm_5_seeds = struct('accuracy', struct('mean', mean(accs), 'sd', std(accs, 1)), ...
    'macro_f1', struct('mean', mean(f1s), 'sd', std(f1s, 1)));
res.splitA = A;

%% 3. Split B: train on one capture batch, test on the other
B = struct('train', {}, 'test', {}, 'model', {}, 'n_train', {}, 'n_test', {}, ...
    'majority_baseline', {}, 'accuracy', {}, 'macro_f1', {});
pairs = {"Nov", "Oct"; "Oct", "Nov"};
for k = 1:2
    a = T.batch == pairs{k, 1}; b = T.batch == pairs{k, 2};
    for mI = 1:3
        best = gridSearch(modelNames{mI}, X(a, :), y(a), groups(a), SEED);
        p = predictStd(best, X(b, :));
        [acc, f1] = scores(y(b), p);
        B(end + 1) = struct('train', char(pairs{k, 1}), 'test', char(pairs{k, 2}), 'model', modelNames{mI}, ...
            'n_train', nnz(a), 'n_test', nnz(b), 'majority_baseline', mean(y(b) == mode(y(a))), ...
            'accuracy', acc, 'macro_f1', f1); %#ok<SAGROW>
        if mI == 1
            saveCM(y(b), p, classes, sprintf('SVM, train %s test %s', pairs{k, 1}, pairs{k, 2}), ...
                fullfile(figDir, sprintf('cm_splitB_%s_to_%s.png', pairs{k, 1}, pairs{k, 2})));
        end
        fprintf('B %s->%s | %s | acc %.3f\n', pairs{k, 1}, pairs{k, 2}, modelNames{mI}, acc);
    end
end
res.splitB = B;
f = fullfile(outDir, 'splitB.csv'); writetable(struct2table(B), viaTemp(f)); viaTemp(f, 'commit');

%% 4. Confound check: can the features tell the capture batch apart inside one class?
bc = containers.Map();
for k = 1:3
    idx = find(y == k);
    yb = 1 + (T.batch(idx) == "Nov");
    fk = groupedFolds(yb, groups(idx), 5, SEED);
    p = zeros(size(yb));
    for f = 1:5
        params = struct('C', 10, 'ks', sqrt(numel(allF)));
        mdl = fitStd('SVM (RBF)', X(idx(fk ~= f), :), yb(fk ~= f), params, SEED);
        p(fk == f) = predictStd(mdl, X(idx(fk == f), :));
    end
    bc(classes{k}) = struct('accuracy', mean(p == yb), 'majority', max(mean(yb == 1), mean(yb == 2)));
end
res.batch_check = bc;

%% 5. Figures
F = struct2table(abl);
vals = zeros(3, 3);
for s = 1:3
    for mI = 1:3
        vals(s, mI) = F.macro_f1(strcmp(F.features, sets(s).name) & strcmp(F.model, modelNames{mI}));
    end
end
fig = newFig([100 100 650 400]);
bar(categorical({sets.name}, {sets.name}), vals);
ylim([0 1]); ylabel('Test macro F1'); title('Feature ablation, grouped random split');
legend(modelNames, 'Location', 'southoutside', 'Orientation', 'horizontal', 'Box', 'off');
saveFig(fig, fullfile(figDir, 'ablation.png'), 200);

rng(SEED);
fig = newFig([100 100 1200 620]);
tl = tiledlayout(fig, 3, 6, 'TileSpacing', 'none', 'Padding', 'none');
for k = 1:3
    idx = find(y == k);
    for i = randperm(numel(idx), 6)
        [pre, seg] = processImage(imread(imagePath(dataDir, T, idx(i))));
        nexttile(tl); drawSegmentation(pre, seg);
    end
end
saveFig(fig, fullfile(figDir, 'segmentation_samples.png'), 150);

fig = newFig([100 100 700 1350]);
tl = tiledlayout(fig, 6, 3, 'TileSpacing', 'compact', 'Padding', 'compact');
teIdx = find(te);
for k = 1:3
    pick = teIdx(y(teIdx) == k);
    for i = pick(randperm(numel(pick), 2))'
        [pre, seg, f] = processImage(imread(imagePath(dataDir, T, i)));
        pred = classes{predictStd(svmModel, f)};   % f is in the same order as allF
        nexttile(tl); imshow(pre.rgb); title(['Input (true: ' classes{k} ')'], 'FontSize', 8);
        nexttile(tl); imshow(pre.enhanced); title('CLAHE on V', 'FontSize', 8);
        nexttile(tl); drawSegmentation(pre, seg); title(['Segmented, predicted: ' pred], 'FontSize', 8);
    end
end
saveFig(fig, fullfile(figDir, 'sample_outputs.png'), 150);

% numbered grid of 60 random segmentations for the visual audit
rng(7);
fig = newFig([100 100 1500 900]);
tl = tiledlayout(fig, 6, 10, 'TileSpacing', 'none', 'Padding', 'none');
auditIdx = randperm(height(T), 60);
for j = 1:60
    [pre, seg] = processImage(imread(imagePath(dataDir, T, auditIdx(j))));
    nexttile(tl); drawSegmentation(pre, seg);
    text(4, 14, sprintf('%d', j - 1), 'Color', 'y', 'FontWeight', 'bold');
end
f = fullfile(outDir, 'segmentation_audit_sample.csv');
writetable(T(auditIdx, {'file', 'class', 'seg_method'}), viaTemp(f)); viaTemp(f, 'commit');
saveFig(fig, fullfile(figDir, 'segmentation_audit.png'), 110);

%% 6. Save results
tmp = fullfile(tempdir, 'results.json');
fid = fopen(tmp, 'w');
fprintf(fid, '%s', jsonencode(res, 'PrettyPrint', true));
fclose(fid);
copyfile(tmp, fullfile(outDir, 'results.json'));
fprintf('\nSVM (all features), Split A: accuracy %.3f, macro F1 %.3f, baseline %.3f\n', ...
    abl(7).accuracy, abl(7).macro_f1, A.majority_baseline);
fprintf('Results saved in %s\n', outDir);
figs = dir(fullfile(figDir, '*.png'));
for i = 1:numel(figs), fprintf('%s: %d bytes\n', figs(i).name, figs(i).bytes); end


%% ------------------------------------------------------------ local functions
function tmp = viaTemp(file, mode)
% Files are read and written through the local temp folder and copied to or
% from their real place (direct file access to MATLAB Drive is unreliable in
% MATLAB Online). viaTemp(f) gives the temp path to write; viaTemp(f,'commit')
% copies it back; viaTemp(f,'read') copies f to temp and returns that path.
[~, name, ext] = fileparts(file);
tmp = fullfile(tempdir, [name ext]);
if nargin > 1 && strcmp(mode, 'commit'), copyfile(tmp, file); end
if nargin > 1 && strcmp(mode, 'read')
    for k = 1:30                       % a file still syncing can copy as 0 bytes
        copyfile(file, tmp, 'f');
        d = dir(tmp);
        if d.bytes > 0, break; end
        pause(1);
    end
end
end

function fig = newFig(pos)
% Invisible figure with a white background (MATLAB Online uses a dark theme).
fig = figure('Visible', 'off', 'Position', pos, 'Color', 'w');
try, theme(fig, 'light'); catch, end
end

function saveFig(fig, file, res)
% Export to the local temp folder first, then copy to the target folder
% (writing straight to MATLAB Drive can leave empty files in MATLAB Online).
drawnow;
[~, name, ext] = fileparts(file);
tmp = fullfile(tempdir, [name ext]);
exportgraphics(fig, tmp, 'Resolution', res, 'BackgroundColor', 'white');
copyfile(tmp, file);
close(fig);
end

function p = imagePath(dataDir, T, i)
p = fullfile(dataDir, "Rastrelliger Faughni - " + T.class(i), T.file(i));
end

function m = countMap(T, classes, batch)
m = containers.Map(classes, arrayfun(@(k) nnz(T.label == k & T.batch == batch), 1:3, 'UniformOutput', false));
end

function fold = groupedFolds(y, groups, k, seed)
% Stratified grouped k-fold: within each class, whole groups are shuffled and
% each is given to the fold that currently holds the fewest images.
rng(seed);
fold = zeros(size(y));
for cl = unique(y)'
    idx = find(y == cl);
    [~, ~, gi] = unique(groups(idx));
    sizes = accumarray(gi, 1);
    load = zeros(k, 1);
    for g = randperm(numel(sizes))
        [~, f] = min(load);
        fold(idx(gi == g)) = f;
        load(f) = load(f) + sizes(g);
    end
end
end

function grid = paramGrid(name, p)
switch name
    case 'SVM (RBF)'   % KernelScale ks = 1/sqrt(gamma); sqrt(p) matches gamma = 1/p
        [C, ks] = ndgrid([0.1 1 10 100], [sqrt(p) 10 sqrt(10)]);
        grid = struct('C', num2cell(C(:)), 'ks', num2cell(ks(:)));
    case 'KNN'
        [k, w] = ndgrid([3 5 7 11 15], 1:2);
        wn = {'equal', 'inverse'};
        grid = struct('k', num2cell(k(:)), 'w', wn(w(:))');
    case 'Random Forest'
        [n, leaf] = ndgrid([200 500], [1 5]);
        grid = struct('n', num2cell(n(:)), 'leaf', num2cell(leaf(:)));
end
end

function best = gridSearch(name, X, y, groups, seed)
% Grid search with 5-fold stratified grouped CV on the training data only,
% scored by macro F1; the best setting is refitted on all training data.
grid = paramGrid(name, size(X, 2));
folds = groupedFolds(y, groups, 5, seed);
cv = zeros(numel(grid), 1);
for g = 1:numel(grid)
    p = zeros(size(y));
    for f = 1:5
        mdl = fitStd(name, X(folds ~= f, :), y(folds ~= f), grid(g), seed);
        p(folds == f) = predictStd(mdl, X(folds == f, :));
    end
    [~, cv(g)] = scores(y, p);
end
[~, g] = max(cv);
best = fitStd(name, X, y, grid(g), seed);
best.cvScore = cv(g);
best.paramText = jsonencode(grid(g));
end

function m = fitStd(name, X, y, params, seed)
% Standardise with the training mean and SD, then fit the classifier.
m.mu = mean(X, 1);
m.sd = std(X, 0, 1); m.sd(m.sd == 0) = 1;
Z = (X - m.mu) ./ m.sd;
rng(seed);
switch name
    case 'SVM (RBF)'
        w = 1 ./ accumarray(y, 1); w = w(y) / mean(w(y));     % balanced class weights
        t = templateSVM('KernelFunction', 'rbf', 'BoxConstraint', params.C, 'KernelScale', params.ks);
        m.model = fitcecoc(Z, y, 'Learners', t, 'Coding', 'onevsone', 'Weights', w);
    case 'KNN'
        m.model = fitcknn(Z, y, 'NumNeighbors', params.k, 'DistanceWeight', params.w);
    case 'Random Forest'
        m.model = TreeBagger(params.n, Z, y, 'Method', 'classification', ...
            'MinLeafSize', params.leaf, 'Prior', 'uniform');
end
end

function p = predictStd(m, X)
Z = (X - m.mu) ./ m.sd;
if isa(m.model, 'TreeBagger')
    p = str2double(predict(m.model, Z));
else
    p = predict(m.model, Z);
end
end

function [acc, f1, rep] = scores(y, p)
% Accuracy, macro F1 and per-class precision / recall / F1 (no toolbox needed).
cls = 1:3;
rep = zeros(3, 4);
for c = cls
    tp = nnz(p == c & y == c);
    prec = tp / max(nnz(p == c), 1);
    rec = tp / max(nnz(y == c), 1);
    rep(c, :) = [prec, rec, 2 * prec * rec / max(prec + rec, eps), nnz(y == c)];
end
acc = mean(p == y);
f1 = mean(rep(:, 3));
end

function m = reportMap(rep, classes, acc)
m = containers.Map();
for c = 1:3
    m(classes{c}) = containers.Map({'precision', 'recall', 'f1-score', 'support'}, num2cell(rep(c, :)));
end
m('accuracy') = acc;
m('macro avg') = containers.Map({'precision', 'recall', 'f1-score', 'support'}, ...
    num2cell([mean(rep(:, 1:3), 1), sum(rep(:, 4))]));
end

function saveCM(y, p, classes, ttl, file)
cm = zeros(3);
for i = 1:numel(y), cm(y(i), p(i)) = cm(y(i), p(i)) + 1; end
fig = newFig([100 100 460 400]);
h = heatmap(fig, classes, classes, cm, 'Colormap', parula, 'ColorbarVisible', 'off');
h.XLabel = 'Predicted label'; h.YLabel = 'True label'; h.Title = ttl;
saveFig(fig, file, 200);
end

function drawSegmentation(pre, seg)
imshow(pre.rgb); hold on;
viscircles(seg.eye(1:2), seg.eye(3), 'Color', 'g', 'LineWidth', 1);
visboundaries(seg.pupilMask, 'Color', 'r', 'LineWidth', 1);
hold off;
end
